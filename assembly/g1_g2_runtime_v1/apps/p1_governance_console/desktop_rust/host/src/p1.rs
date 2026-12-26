//! Service P1 existant (Python), lancé seulement quand une fonction P1 est demandée. Ce module transporte : il n'interprète aucune décision.
use crate::{access::Access, util::{fail, now, Fail, Lock, Res, NO_WINDOW}};
use axum::{body::Body, extract::Request, http::{header, HeaderMap, HeaderValue, Method, Uri}, response::{IntoResponse, Response}};
use hyper_util::{client::legacy::{connect::HttpConnector, Client}, rt::TokioExecutor};
use serde_json::{json, Value};
use std::{fs, os::windows::{io::AsRawHandle, process::CommandExt}, path::PathBuf, process::{Command, Stdio}, sync::{atomic::{AtomicU16, AtomicU32, Ordering::Relaxed}, Arc, Mutex}, time::Duration};
use windows_sys::Win32::System::JobObjects::*;

pub struct P1 { pub root: PathBuf, pub python: PathBuf, pub data: PathBuf, pub db: PathBuf, pub key: PathBuf, pub socle: Arc<crate::socle::Socle>, native: Mutex<Option<PathBuf>>, pub port: AtomicU16, pid: AtomicU32, since: Mutex<f64>, job: Mutex<isize>, gate: tokio::sync::Mutex<()>, http: Client<HttpConnector, Body> }

/// Le service Python ferme une connexion restée 5 secondes sans usage. On cesse de la réutiliser bien avant : une demande partie à cet instant précis serait perdue.
const INACTIVITE: Duration = Duration::from_secs(2);
fn client() -> Client<HttpConnector, Body> { Client::builder(TokioExecutor::new()).pool_idle_timeout(INACTIVITE).build_http() }
/// Copie d'une lecture, pour la refaire une fois si la connexion se coupe. Une écriture n'est jamais refaite : elle a pu être reçue.
fn relisible(q: &Request) -> Option<Request> { if !matches!(*q.method(), Method::GET | Method::HEAD) { return None; } let mut c = Request::new(Body::empty()); *c.method_mut() = q.method().clone(); *c.uri_mut() = q.uri().clone(); *c.headers_mut() = q.headers().clone(); Some(c) }

impl P1 {
    pub fn new(root: PathBuf, python: PathBuf, data: PathBuf, db: PathBuf, key: PathBuf, socle: Arc<crate::socle::Socle>) -> Self { Self { root, python, data, db, key, socle, native: Mutex::new(None), port: AtomicU16::new(0), pid: AtomicU32::new(0), since: Mutex::new(0.0), job: Mutex::new(0), gate: Default::default(), http: client() } }
    pub fn running(&self) -> bool { let p = self.pid.load(Relaxed); p != 0 && self.port.load(Relaxed) != 0 && crate::sys::alive(p) }
    pub fn state(&self) -> Value { let r = self.running(); json!({"state": if r { "RUNNING" } else { "STOPPED" }, "pid": if r { Some(self.pid.load(Relaxed)) } else { None }, "since": if r { Some(*self.since.get()) } else { None }, "modules_natifs": if r { json!(*self.native.get()) } else { Value::Null }}) }
    /// Le démarrage va toujours à son terme : une page quittée pendant ce temps abandonne sa demande, et ne doit pas faire oublier un service déjà lancé.
    pub async fn ensure(self: &Arc<Self>) -> Res<u16> {
        if self.running() { return Ok(self.port.load(Relaxed)); } let me = self.clone();
        tokio::spawn(async move { me.start().await }).await.unwrap_or_else(|_| fail(503, "P1_SERVICE_NOT_STARTED"))
    }
    async fn start(&self) -> Res<u16> {
        let _g = self.gate.lock().await; if self.running() { return Ok(self.port.load(Relaxed)); }
        if !self.python.is_file() { return fail(503, "P1_SERVICE_PYTHON_NOT_FOUND"); }
        let port = std::net::TcpListener::bind("127.0.0.1:0").and_then(|l| l.local_addr()).map_err(|_| Fail(503, "P1_SERVICE_NO_PORT".into()))?.port();
        let cfg = self.data.join("p1_config.json"); let w = |e: std::io::Error| Fail(503, format!("P1_SERVICE_NOT_STARTED: {}", e.kind()));
        fs::write(&cfg, serde_json::to_vec_pretty(&json!({"port": port, "paths": {"database_path": self.db}})).unwrap()).map_err(w)?; let log = fs::File::create(self.data.join("p1_service.log")).map_err(w)?;
        // Modules natifs du socle transmis, seulement si son dossier est conforme ; sinon ceux de ce dépôt, comme avant.
        let native = { let k = self.socle.clone(); tokio::task::spawn_blocking(move || k.assembly()).await.unwrap_or(None) }; *self.native.get() = native.clone();
        let child = Command::new(&self.python).arg("-B").arg(self.root.join("backend").join("server.py")).args(["--host", "127.0.0.1", "--port", &port.to_string()]).current_dir(&self.root)
            .env("OBSIDIA_P1_CONFIG", &cfg).env("OBSIDIA_FOUNDER_ACCESS_FILE", &self.key).env("OBSIDIA_HOST_SESSIONS", self.data.join("sessions.json")).env("PYTHONIOENCODING", "utf-8").env_remove("PYTHONUTF8").env("OBSIDIA_P1_ASSEMBLY", native.unwrap_or_default())
            .stdin(Stdio::null()).stdout(log.try_clone().map_err(w)?).stderr(log).creation_flags(NO_WINDOW).spawn().map_err(w)?;
        // Le service P1 s'arrête avec l'hôte ; les terminaux, eux, ne dépendent pas de lui.
        unsafe { let mut j = self.job.get(); if *j == 0 { let h = CreateJobObjectW(std::ptr::null(), std::ptr::null()); let mut i: JOBOBJECT_EXTENDED_LIMIT_INFORMATION = std::mem::zeroed(); i.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE; SetInformationJobObject(h, JobObjectExtendedLimitInformation, (&raw const i).cast(), size_of_val(&i) as u32); *j = h as isize; } AssignProcessToJobObject(*j as _, child.as_raw_handle() as _); }
        let pid = child.id(); drop(child); self.pid.store(pid, Relaxed); *self.since.get() = now();
        // Le service qui vit encore a droit à cinq minutes ; s'il s'arrête, l'erreur est immédiate.
        let end = std::time::Instant::now() + Duration::from_secs(300);
        while std::time::Instant::now() < end {
            if !crate::sys::alive(pid) { return fail(503, "P1_SERVICE_STOPPED_AT_START"); }
            if let Ok(Ok(r)) = tokio::time::timeout(Duration::from_secs(15), self.http.get(format!("http://127.0.0.1:{port}/api/health").parse().unwrap())).await { if r.status() == 200 { self.port.store(port, Relaxed); return Ok(port); } }
            tokio::time::sleep(Duration::from_millis(100)).await;
        }
        self.stop(); fail(503, "P1_SERVICE_TIMEOUT")
    }
    pub fn stop(&self) { let p = self.pid.swap(0, Relaxed); self.port.store(0, Relaxed); if p != 0 { for x in crate::sys::tree(p, &crate::sys::snapshot()).into_iter().rev() { crate::sys::terminate(x); } } }
    /// Appel interne avec la clé locale, seulement si le service tourne déjà.
    pub async fn get(&self, path: &str, body: Option<Value>) -> Option<Value> {
        if !self.running() { return None; } let key = fs::read_to_string(&self.key).ok()?; let b = Request::builder().method(if body.is_some() { "POST" } else { "GET" }).uri(format!("http://127.0.0.1:{}{path}", self.port.load(Relaxed))).header("x-obsidia-founder-key", key.trim()).header("x-obsidia-environment", "FOUNDER").header("content-type", "application/json");
        let r = tokio::time::timeout(Duration::from_secs(25), self.http.request(b.body(body.map(|b| Body::from(b.to_string())).unwrap_or(Body::empty())).ok()?)).await.ok()?.ok()?; if !r.status().is_success() { return None; }
        serde_json::from_slice(&axum::body::to_bytes(Body::new(r.into_body()), 64 << 20).await.ok()?).ok()
    }
    /// Appel d'un organe, à la demande de la personne : démarre le service si besoin et rapporte l'erreur telle qu'elle est.
    pub async fn appeler(self: &Arc<Self>, d: &crate::organes::Demande) -> Result<Value, (u16, String)> {
        let port = self.clone().ensure().await.map_err(|e| (e.0, e.1))?; let key = fs::read_to_string(&self.key).map_err(|_| (503, "FOUNDER_KEY_NOT_READABLE".to_string()))?;
        let q = Request::builder().method(d.methode.as_str()).uri(format!("http://127.0.0.1:{port}{}", d.route)).header("x-obsidia-founder-key", key.trim()).header("x-obsidia-environment", "FOUNDER").header("content-type", "application/json").body(d.corps.as_ref().map(|c| Body::from(c.to_string())).unwrap_or(Body::empty())).map_err(|_| (400, "PATH_INVALID".to_string()))?;
        let r = tokio::time::timeout(Duration::from_secs(d.delai), self.http.request(q)).await.map_err(|_| (504, "DELAI_DEPASSE".to_string()))?.map_err(|_| (502, "P1_SERVICE_NOT_REACHABLE".to_string()))?; let st = r.status().as_u16();
        let b = tokio::time::timeout(Duration::from_secs(30), axum::body::to_bytes(Body::new(r.into_body()), 32 << 20)).await.map_err(|_| (504, "DELAI_DEPASSE".to_string()))?.map_err(|_| (502, "REPONSE_ILLISIBLE".to_string()))?;
        let v: Value = serde_json::from_slice(&b).map_err(|_| (502, "REPONSE_ILLISIBLE".to_string()))?; if (200..300).contains(&st) { return Ok(v); }
        Err((st, v["detail"]["reason"].as_str().map(str::to_string).unwrap_or_else(|| if v["detail"].is_array() { "DEMANDE_INVALIDE".into() } else { format!("HTTP_{st}") })))
    }
    /// Relais. La clé n'est ajoutée que pour le Fondateur identifié ; pour l'espace Client, le service P1 applique sa propre liste fermée.
    pub async fn relay(self: Arc<Self>, access: &Access, mut req: Request) -> Response {
        let port = match self.ensure().await { Ok(p) => p, Err(e) => return e.into_response() }; let founder = access.founder(req.headers());
        let pq = req.uri().path_and_query().map(|p| p.as_str().to_string()).unwrap_or("/".into()); *req.uri_mut() = match format!("http://127.0.0.1:{port}{pq}").parse::<Uri>() { Ok(u) => u, Err(_) => return Fail(400, "PATH_INVALID".into()).into_response() };
        let h = req.headers_mut(); for k in ["host", "cookie", "origin", "referer", "x-obsidia-founder-key", "connection", "upgrade", "accept-encoding"] { h.remove(k); }
        if founder { h.insert("x-obsidia-founder-key", HeaderValue::from_str(access.key()).unwrap()); } else { h.insert("x-obsidia-environment", HeaderValue::from_static("CLIENT")); }
        let (encore, route) = (relisible(&req), req.uri().path().to_string());
        let e = match self.http.request(req).await { Ok(r) => return rendre(r), Err(e) => e }; eprintln!("Service P1 injoignable, {route} : {e:?}");
        // Seconde et dernière tentative, sur une connexion neuve. Si le service s'est arrêté, il est relancé comme à la première demande.
        if let Some(mut q) = encore { if let Ok(p) = self.ensure().await { if let Ok(u) = format!("http://127.0.0.1:{p}{pq}").parse() { *q.uri_mut() = u; match self.http.request(q).await { Ok(r) => return rendre(r), Err(e) => eprintln!("Service P1 toujours injoignable, {route} : {e:?}") } } } }
        Fail(502, "P1_SERVICE_NOT_REACHABLE".into()).into_response()
    }
}
fn rendre<B>(r: axum::http::Response<B>) -> Response where B: axum::body::HttpBody<Data = axum::body::Bytes> + Send + 'static, B::Error: Into<axum::BoxError> { let mut r = r.map(Body::new); clean(r.headers_mut()); r }
fn clean(h: &mut HeaderMap) { for k in [header::CONNECTION, header::TRANSFER_ENCODING, header::SET_COOKIE] { h.remove(k); } }

#[cfg(test)]
mod tests {
    use super::*; use std::{io::{Read, Write}, net::TcpListener};
    /// Faux service : répond à la première demande d'une connexion, puis la coupe en recevant la suivante, comme le vrai au bout de son délai. Compte les demandes reçues.
    fn faux() -> (u16, Arc<AtomicU32>) {
        let l = TcpListener::bind("127.0.0.1:0").unwrap(); let port = l.local_addr().unwrap().port(); let n = Arc::new(AtomicU32::new(0)); let m = n.clone();
        std::thread::spawn(move || for c in l.incoming() { let (mut c, m) = (c.unwrap(), m.clone()); std::thread::spawn(move || { let mut b = [0u8; 4096]; if c.read(&mut b).unwrap_or(0) == 0 { return; } m.fetch_add(1, Relaxed); let _ = c.write_all(b"HTTP/1.1 200 OK\r\ncontent-length: 2\r\n\r\nok"); if c.read(&mut b).unwrap_or(0) > 0 { m.fetch_add(1, Relaxed); } }); }); (port, n)
    }
    fn q(m: &str, port: u16) -> Request { Request::builder().method(m).uri(format!("http://127.0.0.1:{port}/x")).body(Body::empty()).unwrap() }
    async fn va(h: &Client<HttpConnector, Body>, q: Request) -> bool { match h.request(q).await { Ok(r) => { let _ = axum::body::to_bytes(Body::new(r.into_body()), 99).await; true } Err(_) => false } }
    #[tokio::test]
    async fn une_connexion_ancienne_n_est_plus_reprise() { let (p, n) = faux(); let h = client(); assert!(va(&h, q("GET", p)).await); tokio::time::sleep(INACTIVITE + Duration::from_millis(200)).await; assert!(va(&h, q("POST", p)).await); assert_eq!(n.load(Relaxed), 2); }
    #[tokio::test]
    async fn l_ancien_reglage_perdait_la_demande() { let (p, _) = faux(); let h: Client<HttpConnector, Body> = Client::builder(TokioExecutor::new()).build_http(); assert!(va(&h, q("GET", p)).await); tokio::time::sleep(INACTIVITE + Duration::from_millis(200)).await; assert!(!va(&h, q("GET", p)).await); }
    #[tokio::test]
    async fn seule_une_lecture_se_refait() { let (p, n) = faux(); let h = client(); assert!(va(&h, q("GET", p)).await); let g = q("GET", p); let e = relisible(&g).unwrap(); assert!(!va(&h, g).await); assert!(va(&h, e).await); assert_eq!(n.load(Relaxed), 3); assert!(relisible(&q("POST", p)).is_none() && relisible(&q("DELETE", p)).is_none() && relisible(&q("PUT", p)).is_none()); }
}
