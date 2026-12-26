//! Adresses locales de l'hôte. Mêmes contrats que `backend/workstation/routes.py` ; tout ce qui n'est pas ici est relayé au service P1.
use crate::{access::{same_origin, Access}, files, logs::Logs, organisation::{self, Org, View}, p1::P1, sys, term::{Manager, Out}, util::{cut, fail, now, random_hex, read_json, s, write_atomic, Fail, Lock, Res}};
use axum::{body::Body, extract::{ws::{Message, WebSocket}, Path as At, Query, Request, State, WebSocketUpgrade}, http::{header, HeaderMap, HeaderValue}, middleware::{self, Next}, response::{IntoResponse, Redirect, Response}, routing::{get, post}, Json, Router};
use futures_util::{SinkExt, StreamExt};
use notify::Watcher;
use serde_json::{json, Value};
use std::{collections::{HashMap, HashSet}, path::{Path, PathBuf}, sync::{atomic::Ordering, Arc, Mutex}, time::Duration};
use tower::ServiceExt;
use tower_http::services::{ServeDir, ServeFile};

pub struct Host { pub access: Access, pub terms: Arc<Manager>, pub logs: Logs, pub p1: Arc<P1>, pub data: PathBuf, pub dist: PathBuf, pub port: u16, pub started: f64, jobs: Mutex<HashMap<String, Arc<files::Job>>>, waiting: Mutex<(f64, Vec<Value>)>, legacy: Mutex<Vec<String>>, store: Mutex<()>, pub org: Org, pub assist: crate::assistants::Assistants, pub inv: crate::inventaire::Inventaire, pub pat: crate::patrimoine::Patrimoine, org_nat: crate::organes::Organes, pub gouv: Arc<crate::gouvernance::Gouvernance>, pub moi: Value, pub quit: tokio::sync::Notify }
type App = Arc<Host>;
type Q = Query<HashMap<String, String>>;
type R = Res<Json<Value>>;
/// Familles que l'on peut rendre au service Python sans redémarrer (retour arrière). Les terminaux ont leur propre procédure.
const FAMILIES: &[(&str, &str)] = &[("fichiers", "/api/ws/files"), ("journaux", "/api/ws/sessions/native"), ("processus", "/api/ws/system/processes"), ("corbeille", "/api/ws/trash")];
/// Objets que l'hôte observe lui-même ; tous les autres viennent du service P1, sans réinterprétation.
const OWN: &[&str] = &["PERMISSION_OUTIL", "REPONSE_ATTENDUE", "ECHEC_SESSION", "AGENT_EN_ATTENTE", "AUTHENTIFICATION", "STOCKAGE"];
const TOOL_ONLY: &str = "Permission interne à l’outil. Elle n’est pas une autorisation KX108.";

async fn work<T: Send + 'static>(f: impl FnOnce() -> T + Send + 'static) -> Res<T> { tokio::task::spawn_blocking(f).await.map_err(|_| Fail(500, "INTERNAL_ERROR".into())) }
fn qs<'a>(q: &'a HashMap<String, String>, k: &str) -> &'a str { q.get(k).map(String::as_str).unwrap_or("") }

impl Host {
    /// Au démarrage, en arrière-plan : outils installés et fiches de conversation, prêts avant la première demande.
    pub fn warm(self: &App) { let me = self.clone(); std::thread::spawn(move || { let k = me.clone(); std::thread::spawn(move || k.terms.kinds()); me.logs.sessions(); }); }
    pub fn new(access: Access, terms: Arc<Manager>, p1: Arc<P1>, data: PathBuf, dist: PathBuf, port: u16, identite: &str) -> App {
        let l = read_json(&data.join("prefs.json"))["legacy"].as_array().into_iter().flatten().filter_map(Value::as_str).map(String::from).collect(); let w = read_json(&data.join("p1_waiting.json")).as_array().cloned().unwrap_or_default();
        Arc::new(Self { access, terms, logs: Logs::stored(data.join("session_cards.json")), org: Org::new(&data), assist: crate::assistants::Assistants::new(&data), inv: crate::inventaire::Inventaire::new(&data), org_nat: crate::organes::Organes::new(&data), pat: crate::patrimoine::Patrimoine::new(), gouv: Arc::new(crate::gouvernance::Gouvernance::new(&data)), moi: crate::arret::fiche(port, identite, &crate::util::uuid4(), &data), p1, data, dist, port, started: now(), jobs: Mutex::default(), waiting: Mutex::new((0.0, w)), legacy: Mutex::new(l), store: Mutex::default(), quit: Default::default() })
    }
    fn interventions(&self) -> Vec<Value> {
        let seen = read_json(&self.data.join("seen.json")); let mut v: Vec<Value> = vec![]; let list = self.terms.list();
        let mut add = |id: String, kind: &str, level: &str, title: String, source: &str, at: Value, target: String, auth: &str, extra: Value| { let mut r = json!({"id": id, "kind": kind, "level": level, "title": title, "source": source, "at": at, "target": target, "authority": auth, "seen": seen.get(&id).is_some()}); if let Value::Object(e) = extra { for (k, x) in e { r[k] = x; } } v.push(r); };
        for t in &list {
            let (id, label) = (s(t, "id"), s(t, "label")); let ctx = json!({"session": t["title"], "session_id": id, "cwd": t["cwd"], "project_id": t["project_id"], "mission_id": t["mission_id"], "actor": label}); let go = format!("/session/obsidia/{id}"); let w = &t["waiting"]; let at = w["at"].as_f64().unwrap_or(0.0);
            if w["kind"] == "PERMISSION" { let tool = s(w, "tool"); let mut c = ctx.clone(); c["detail"] = json!(if s(w, "subject").is_empty() { s(w, "message") } else { s(w, "subject") }); c["basis"] = t["basis"].clone(); add(format!("term:{id}:perm:{at:.0}"), "PERMISSION_OUTIL", "action", format!("{label} demande une permission{}", if tool.is_empty() { String::new() } else { format!(" : {tool}") }), label, w["at"].clone(), go.clone(), TOOL_ONLY, c); }
            else if w.is_object() { add(format!("term:{id}:msg:{at:.0}"), "REPONSE_ATTENDUE", "info", format!("{label} a terminé son tour et attend votre message"), label, w["at"].clone(), go.clone(), "Aucune", ctx.clone()); }
            if t["state"] == "FAILED" && now() - t["ended_at"].as_f64().unwrap_or(0.0) < 86400.0 { add(format!("term:{id}:fail"), "ECHEC_SESSION", "alert", format!("Session terminée en erreur (code {})", t["exit_code"]), label, t["ended_at"].clone(), go, "Aucune", ctx); }
        }
        let alias = self.org.read()["alias"].take(); let here: HashSet<&str> = list.iter().filter(|t| t["alive"] == true).map(|t| s(t, "native_id")).collect();
        for c in self.logs.sessions().iter() { let st = s(c, "live_state"); if s(c, "tool") == "claude" && !here.contains(s(c, "id")) && ["blocked", "waiting", "needs_input"].contains(&st) { add(format!("claude:{}:{st}", s(c, "id")), "AGENT_EN_ATTENTE", "action", "Session Claude Code en attente d’une réponse".into(), "Claude Code", c["updated_at"].clone(), format!("/session/claude/{}", s(c, "id")), TOOL_ONLY, json!({"session": organisation::name_of(alias[format!("session:claude:{}", s(c, "id"))]["name"].as_str(), "claude", s(c, "title"), s(c, "cwd"), s(c, "id")).0, "session_id": c["id"], "actor": "Claude Code", "detail": format!("État rendu par l’outil : {st}"), "cwd": c["cwd"]})); } }
        if let Value::Object(m) = read_json(&PathBuf::from(std::env::var("USERPROFILE").unwrap_or_default()).join(".claude").join("mcp-needs-auth-cache.json")) { if !m.is_empty() { let mut l: Vec<&str> = m.keys().map(|n| n.rsplit(':').next().unwrap_or(n)).collect(); l.sort(); l.dedup(); add("auth:claude".into(), "CONNEXIONS_FACULTATIVES", "info", format!("{} connexion(s) facultative(s) de Claude Code non ouverte(s)", l.len()), "Claude Code", Value::Null, "/ressources?famille=mcp".into(), "Aucune", json!({"actor": "Claude Code", "detail": l.join(", ")})); } }
        for d in files::disks() { if d["kind"] == "fixed" && d["percent"].as_f64().unwrap_or(0.0) >= 95.0 { add(format!("disk:{}", s(&d, "mount")), "STOCKAGE", "alert", format!("Disque {} occupé à {} %", s(&d, "mount"), d["percent"].to_string().replace('.', ",")), "Machine locale", Value::Null, "/systeme/stockage".into(), "Aucune", json!({})); } }
        v.extend(self.waiting.get().1.iter().cloned());
        let rank = |r: &Value| (r["seen"] == true, match s(r, "level") { "action" => 0, "alert" => 1, _ => 2 }); v.sort_by(|a, b| rank(a).cmp(&rank(b)).then(b["at"].as_f64().unwrap_or(0.0).total_cmp(&a["at"].as_f64().unwrap_or(0.0)))); v
    }
    /// Attentes P1 : relues au service quand il tourne ; service arrêté, le dernier relevé reste valable car rien n'y change.
    /// Un service lent ne retient jamais l’affichage : au-delà de 400 ms, la relecture finit seule et le dernier relevé est rendu.
    async fn pull(self: &App, age: f64) { if self.p1.running() && now() - self.waiting.get().0 > age { self.waiting.get().0 = now(); let me = self.clone(); let job = tokio::spawn(async move { if let Some(v) = me.p1.get("/api/ws/interventions", None).await { let r: Vec<Value> = v["items"].as_array().into_iter().flatten().filter(|i| !OWN.contains(&s(i, "kind"))).cloned().collect(); let _ = write_atomic(&me.data.join("p1_waiting.json"), &serde_json::to_vec(&r).unwrap_or_default()); *me.waiting.get() = (now(), r); } }); let _ = tokio::time::timeout(std::time::Duration::from_millis(400), job).await; } }
    fn live(&self) -> Value {
        self.terms.link(&self.logs); let r = self.interventions(); let fresh = |i: &&Value| i["seen"] != true && i["at"].as_f64().is_none_or(|t| now() - t < 3.0 * 86400.0); let n = |l: &str| r.iter().filter(|i| i["level"] == l).filter(fresh).count();
        json!({"telemetry": sys::telemetry(), "sessions": self.terms.recent(), "interventions": {"action": n("action"), "alert": n("alert"), "info": n("info"), "latest": r.iter().filter(fresh).take(6).collect::<Vec<_>>()}, "p1": self.p1.state()["state"]})
    }
    /// Vue commune aux agents, aux chantiers et au rangement. Elle ne réveille pas le service P1 : ses projets viennent du dernier relevé.
    fn view<T>(&self, fresh: bool, f: impl FnOnce(&View) -> T) -> T {
        self.terms.link(&self.logs); let sessions = self.logs.sessions(); let extra: Vec<String> = sessions.iter().map(|c| s(c, "cwd").to_string()).filter(|c| !c.is_empty()).collect::<HashSet<_>>().into_iter().collect();

        f(&View { state: self.org.read(), projects: self.projects(), sessions: &sessions, terminals: self.terms.list(), repos: self.org.repos(&extra, fresh), outside: crate::carte::outside() })
    }
    fn projects(&self) -> Vec<Value> { read_json(&self.data.join("p1_projects.json"))["items"].as_array().cloned().unwrap_or_default() }
    fn marks(&self) -> Value { let v = read_json(&self.data.join("marks.json")); if v.is_array() { v } else { json!([]) } }
}

pub fn router(app: App) -> Router {
    let ws = Router::new()
        .route("/live", get(|State(a): State<App>| async move { a.pull(10.0).await; work(move || Json(a.live())).await })).route("/events", get(events)).route("/interventions", get(waiting)).route("/interventions/seen", post(seen))
        .route("/sessions", get(sessions).post(|State(a): State<App>, Json(b): Json<Value>| async move { work(move || a.terms.create(&b)).await?.map(Json) }))
        .route("/sessions/find", get(|State(a): State<App>, Query(q): Q| async move { work(move || Json(a.terms.find("", qs(&q, "q")))).await }))
        .route("/sessions/here/{id}", get(|State(a): State<App>, At(id): At<String>| async move { a.terms.describe(&id).map(Json) }).post(|State(a): State<App>, At(id): At<String>, Json(b): Json<Value>| async move { a.terms.rename(&id, &b).map(Json) }))
        .route("/sessions/here/{id}/{action}", get(session_read).post(session_act)).route("/sessions/here/{id}/attachments/add", post(attach)).route("/terminal/{id}", get(terminal))
        .route("/sessions/native/{tool}/{id}", get(|State(a): State<App>, At((t, i)): At<(String, String)>| async move { native(a, t, i, |_, c| c).await })).route("/sessions/native/{tool}/{id}/{view}", get(native_view))
        .route("/tools", get(tools).post(|State(a): State<App>, Json(b): Json<Value>| async move { a.terms.declare(&b).map(|_| Json(json!({"ok": true}))) }))
        .route("/files/roots", get(|| async { work(|| Json(files::roots(&places()))).await })).route("/files/list", get(list_dir)).route("/files/info", get(|Query(q): Q| async move { work(move || files::info(qs(&q, "path"))).await?.map(Json) })).route("/files/text", get(|Query(q): Q| async move { work(move || files::text(qs(&q, "path"))).await?.map(Json) }))
        .route("/files/raw", get(raw)).route("/files/thumb", get(thumb)).route("/files/search", get(search_files)).route("/files/search/stream", get(search_stream)).route("/files/open", post(open)).route("/files/{op}", post(file_op)).route("/files/job/{id}", get(job).post(job_stop)).route("/trash", get(|| async { work(|| Json(files::trash_list())).await })).route("/trash/restore", post(|Json(b): Json<Value>| async move { work(move || files::restore(s(&b, "id"))).await?.map(Json) }))
        .route("/projects", get(projects).post(projects_edit)).route("/projects/{id}/links", post(projects_edit)).route("/marks", get(|State(a): State<App>| async move { Json(json!({"items": a.marks()})) }).post(mark)).route("/search", get(search)).route("/system/processes", get(|| async { work(|| Json(sys::processes(80))).await }))
        .route("/agents", get(|State(a): State<App>| async move { work(move || a.view(false, |v| Json(json!({"items": v.agents(), "claude_live_observable": a.logs.claude_live().is_some()})))).await }))
        .route("/organisation", get(|State(a): State<App>| async move { work(move || a.view(false, |v| { let g = v.agents(); let n = v.sort_out(&g); Json(json!({"chantiers": v.chantiers(&g), "history": organisation::history(&v.state), "to_sort": {"families": n["families"].as_array().map(Vec::len), "sessions": n["sessions"].as_array().map(Vec::len), "folders": n["folders"].as_array().map(Vec::len)}, "projects_known": a.data.join("p1_projects.json").exists()})) })).await })
            .post(|State(a): State<App>, Json(b): Json<Value>| async move { work(move || { let known = a.projects().iter().map(|p| s(p, "id").to_string()).collect(); a.org.apply(&b, &known).map(Json) }).await? }))
        .route("/organisation/undo", post(|State(a): State<App>, Json(b): Json<Value>| async move { work(move || a.org.undo(s(&b, "id")).map(Json)).await? }))
        .route("/organisation/ranger", get(|State(a): State<App>, Query(q): Q| async move { work(move || a.view(qs(&q, "frais") == "1", |v| { let g = v.agents(); let mut r = v.sort_out(&g); r["chantiers"] = v.chantiers(&g).iter().filter(|c| c["archived"] != true).map(|c| json!({"id": c["id"], "name": c["name"], "parent": c["parent"]})).collect(); r["history"] = json!(organisation::history(&v.state)); Json(r) })).await }))
        .route("/organisation/chantier/{id}", get(|State(a): State<App>, At(id): At<String>| async move { work(move || a.view(false, |v| -> R { let g = v.agents(); let all = v.chantiers(&g); let c = all.iter().find(|c| s(c, "id") == id).cloned().ok_or(Fail(404, "CHANTIER_UNKNOWN".into()))?; let has = |x: &Value| x["chantiers"].as_array().into_iter().flatten().any(|y| s(y, "id") == id); let up = all.iter().find(|x| s(x, "id") == s(&c, "parent")).map(|x| json!({"id": x["id"], "name": x["name"]}));
            Ok(Json(json!({"chantier": c, "parent": up, "children": all.iter().filter(|x| s(x, "parent") == id).collect::<Vec<_>>(), "agents": g.iter().filter(|x| has(x)).collect::<Vec<_>>()}))) })).await? }))
        .route("/organisation/inventaire", get(|State(a): State<App>, Query(q): Q| async move { work(move || { let f = qs(&q, "frais") == "1"; a.view(f, |v| Json(a.inv.lire(v, &v.agents(), f))) }).await }))
        .route("/organisation/proposition", post(|State(a): State<App>, Json(b): Json<Value>| async move { work(move || a.inv.noter(&b)).await?.map(Json) }))
        .route("/cartographie", get(|State(a): State<App>, Query(q): Q| async move { work(move || a.view(qs(&q, "frais") == "1", |v| Json(v.carte(&v.agents(), &a.data, "")))).await }))
        .route("/cartographie/projet/{id}", get(|State(a): State<App>, At(id): At<String>| async move { work(move || -> R { if crate::carte::project(&id).is_none() { return fail(404, "PROJECT_UNKNOWN"); } Ok(a.view(false, |v| Json(v.carte(&v.agents(), &a.data, &id)))) }).await? }))
        .route("/cartographie/releve", get(|State(a): State<App>| async move { work(move || a.view(true, |v| Json(v.releve()))).await }).post(|State(a): State<App>, Json(b): Json<Value>| async move { work(move || crate::carte::import(&a.data, &b).map(Json)).await? }))
        .route("/assistants", get(|State(a): State<App>| async move { work(move || { let c = a.logs.sessions(); Json(a.assist.inventaire(&a.terms, &c)) }).await }))
        .route("/quotas", get(|State(a): State<App>| async move { work(move || Json(a.assist.quotas(&a.logs.sessions()))).await }).post(|State(a): State<App>, Json(b): Json<Value>| async move { work(move || a.assist.saisir(&b)).await?.map(Json) }))
        .route("/relais", get(|State(a): State<App>| async move { work(move || Json(a.assist.relais())).await }).post(|State(a): State<App>, Json(b): Json<Value>| async move { work(move || a.assist.relayer(&a.terms, &b)).await?.map(Json) }))
        .route("/relais/controle", post(|Json(b): Json<Value>| async move { work(move || crate::assistants::Assistants::controler(&b)).await?.map(Json) }))
        .route("/dossier/depot", get(|Query(q): Q| async move { work(move || crate::dossier::depot(qs(&q, "path"))).await?.map(Json) }))
        .route("/dossier/ressources", get(|Query(q): Q| async move { work(move || crate::dossier::ressources(qs(&q, "path"))).await?.map(Json) }))
        .route("/repos", get(|State(a): State<App>, Query(q): Q| async move { work(move || a.view(qs(&q, "frais") == "1", |v| Json(json!({"items": &*v.repos})))).await }))
        .route("/search/content", get(search_content)).route("/sessions/native/{tool}/{id}/at/{pos}", get(|State(a): State<App>, At((t, i, p)): At<(String, String, u64)>| async move { native(a, t, i, move |a, c| json!({"i": a.logs.at(&c, p)})).await }))
        .route("/convergence", get(|State(a): State<App>| async move { work(move || { let k = a.p1.socle.check(); let r = a.org_nat.registre(&a.p1.state(), a.p1.port.load(Ordering::Relaxed), &k); Json(crate::convergence::vue(&stack(), &r, &a.org_nat.echanges())) }).await }))
        .route("/patrimoine/index", get(|State(a): State<App>, Query(q): Q| async move { work(move || Json(a.pat.chercher(qs(&q, "q"), qs(&q, "type"), qs(&q, "statut"), qs(&q, "zone"), qs(&q, "projet"), qs(&q, "depuis").parse().unwrap_or(0), qs(&q, "frais") == "1"))).await }))
        .route("/patrimoine/controler", post(|State(a): State<App>, Json(b): Json<Value>| async move { work(move || a.pat.controler(s(&b, "path")).map(Json)).await? }))
        .route("/patrimoine/vision", get(|State(a): State<App>| async move { work(move || Json(a.pat.vision())).await }))
        .route("/organes", get(|State(a): State<App>| async move { work(move || { let k = a.p1.socle.check(); Json(a.org_nat.registre(&a.p1.state(), a.p1.port.load(Ordering::Relaxed), &k)) }).await }))
        .route("/organes/echanges", get(|State(a): State<App>, Query(q): Q| async move { Json(a.org_nat.journal(qs(&q, "espace"), qs(&q, "organe"))) }).post(|State(a): State<App>, Json(b): Json<Value>| async move { Json(a.org_nat.effacer(s(&b, "espace"), s(&b, "id"))) }))
        .route("/organes/{organe}/{capacite}", post(organe_appel))
        .route("/gouvernance", get(|State(a): State<App>, Query(q): Q| async move { Json(a.gouv.liste(qs(&q, "espace"))) }).post(|State(a): State<App>, Json(b): Json<Value>| async move { a.gouv.creer(&b).map(Json) }))
        .route("/gouvernance/rails", get(rails))
        .route("/gouvernance/{id}", get(|State(a): State<App>, At(id): At<String>| async move { a.gouv.un(&id).map(Json) }).post(|State(a): State<App>, At(id): At<String>, Json(b): Json<Value>| async move { a.gouv.reviser(&id, &b).map(Json) }))
        .route("/gouvernance/{id}/ranger", post(|State(a): State<App>, At(id): At<String>, Json(b): Json<Value>| async move { a.gouv.ranger(&id, s(&b, "espace"), b["oui"] != false).map(Json) }))
        .route("/gouvernance/{id}/etape/{etape}", post(gouv_etape))
        .route("/stack/native", get(|| async { work(|| Json(stack())).await }))
        .route("/socle", get(|State(a): State<App>| async move { work(move || Json(a.p1.socle.check())).await })).route("/socle/commandes", get(|State(a): State<App>| async move { work(move || a.p1.socle.commands().map(Json)).await? })).route("/socle/document/{nom}", get(|State(a): State<App>, At(n): At<String>| async move { work(move || a.p1.socle.doc(&n).map(|v| Json((*v).clone()))).await? }))
        .route("/socle/executions", get(|State(a): State<App>| async move { work(move || Json(a.p1.socle.list())).await }).post(|State(a): State<App>, Json(b): Json<Value>| async move { work(move || a.p1.socle.launch(&b).map(Json)).await? })).route("/socle/executions/{id}", get(|State(a): State<App>, At(id): At<String>| async move { work(move || a.p1.socle.one(&id).map(Json)).await? })).route("/socle/executions/{id}/arreter", post(|State(a): State<App>, At(id): At<String>| async move { work(move || a.p1.socle.stop(&id).map(Json)).await? }))
        .route("/socle/ligne", post(|State(a): State<App>, Json(b): Json<Value>| async move { work(move || a.p1.socle.argv(s(&b, "zone"), s(&b, "commande"), &b["valeurs"]).map(|l| Json(json!({"argv": l})))).await? })).route("/socle/laboratoire", get(|State(a): State<App>| async move { work(move || Json(a.p1.socle.files())).await }).post(|State(a): State<App>, Json(b): Json<Value>| async move { work(move || a.p1.socle.deposit(&b).map(Json)).await? }))
        .route("/host", get(|State(a): State<App>| async move { Json(host(&a)) })).route("/host/p1", post(p1_action)).route("/compute", get(|State(a): State<App>| async move { work(move || crate::compute::ask(&a.data, &["devices", "profile"], 300)).await?.map(|v| Json(json!({"devices": v[0], "profile": v[1]}))).map_err(|e| Fail(503, e)) }).post(|State(a): State<App>| async move { work(move || crate::compute::ask(&a.data, &["calibrate"], 900)).await?.map(|v| Json(v[0].clone())).map_err(|e| Fail(503, e)) })).route("/host/legacy", post(legacy)).route("/host/stop", post(stop))
        .fallback(relay).layer(middleware::from_fn_with_state(app.clone(), founder_only));
    let dist = app.dist.clone(); let index = dist.join("index.html");
    let page = Router::new().fallback_service(ServeDir::new(&dist).fallback(ServeFile::new(&index))).layer(middleware::from_fn(|r: Request, n: Next| async move { let mut r = n.run(r).await; r.headers_mut().insert(header::CACHE_CONTROL, HeaderValue::from_static("no-cache")); r }));
    Router::new().route("/", get(|| async { Redirect::temporary("/product/") })).route("/product", get(|| async { Redirect::temporary("/product/") })).nest("/product/", page).nest_service("/product-assets", ServeDir::new(&dist))
        .route("/api/health", get(|State(a): State<App>| async move { Json(json!({"status": "OK", "engine": "rust", "p1": a.p1.state()["state"]})) })).route("/api/host/health", get(|State(a): State<App>| async move { Json(json!({"app": "obsidia-host", "release": RELEASE, "commit": env!("OBSIDIA_COMMIT"), "version": env!("CARGO_PKG_VERSION"), "pid": std::process::id(), "started_at": a.started, "identite": a.moi["identite"], "instance": a.moi["instance"]})) }))
        .route("/api/access/state", get(|State(a): State<App>, h: HeaderMap| async move { let f = a.access.valid(&h); Json(json!({"enforced": true, "founder": f, "terminal": if f { Some(true) } else { None }, "engine": "rust"})) })).route("/api/access/open", post(access_open)).route("/api/access/close", post(access_close))
        // Lisible depuis l'espace Client : quinze lignes d'état, sans chemin ni commande.
        .route("/api/socle/fonctionnalites", get(|State(a): State<App>| async move { work(move || a.p1.socle.public().map(Json)).await? }))
        .nest("/api/ws", ws).fallback(outside).layer(middleware::from_fn(origin)).with_state(app)
}
async fn origin(r: Request, n: Next) -> Response { if !same_origin(r.headers()) { return Fail(403, "ORIGIN_REFUSED".into()).into_response(); } let mut r = n.run(r).await; let h = r.headers_mut(); h.insert("x-content-type-options", HeaderValue::from_static("nosniff")); h.insert("referrer-policy", HeaderValue::from_static("no-referrer")); h.entry("x-frame-options").or_insert(HeaderValue::from_static("SAMEORIGIN")); r }
async fn founder_only(State(a): State<App>, r: Request, n: Next) -> Response {
    if !a.access.founder(r.headers()) { return Fail(403, "FOUNDER_SPACE_ONLY".into()).into_response(); }
    let full = format!("/api/ws{}", r.uri().path()); if FAMILIES.iter().any(|(k, p)| full.starts_with(p) && a.legacy.get().iter().any(|l| l == k)) { let mut r = r; restore_path(&mut r); return a.p1.clone().relay(&a.access, r).await; } n.run(r).await
}
/// `nest` retire le préfixe ; le service P1 attend l'adresse complète.
fn restore_path(r: &mut Request) { if let Some(o) = r.extensions().get::<axum::extract::OriginalUri>().cloned() { *r.uri_mut() = o.0; } }
async fn relay(State(a): State<App>, mut r: Request) -> Response { restore_path(&mut r); a.p1.clone().relay(&a.access, r).await }
async fn outside(State(a): State<App>, r: Request) -> Response { let p = r.uri().path().to_string(); if p.starts_with("/api/") { return a.p1.clone().relay(&a.access, r).await; } if OLD.iter().any(|x| p == *x || p.starts_with(&format!("{x}/"))) { return old_console(a, r, &p).await; } Fail(404, "NOT_FOUND".into()).into_response() }
/// Consoles historiques V1 et V12 : pages et fichiers d'origine, servis tels quels par le service P1, pour le seul Fondateur identifié.
const OLD: &[&str] = &["/v1", "/v12", "/static", "/static_v12"];
async fn old_console(a: App, mut r: Request, p: &str) -> Response {
    if !a.access.founder(r.headers()) { return Fail(403, "FOUNDER_SPACE_ONLY".into()).into_response(); } if r.method() != axum::http::Method::GET { return Fail(405, "METHOD_NOT_ALLOWED".into()).into_response(); }
    if p.trim_end_matches('/') == "/v1" { *r.uri_mut() = "/".parse().unwrap(); } let page = !p.starts_with("/static"); let x = a.p1.clone().relay(&a.access, r).await; if !page || x.status() != 200 { return x; }
    // Seule retouche : le lien de la V12 vers la V1, dont l'adresse « / » est celle de l'application.
    let (mut h, b) = x.into_parts(); let Ok(b) = axum::body::to_bytes(b, 8 << 20).await else { return Fail(502, "P1_SERVICE_NOT_REACHABLE".into()).into_response() }; h.headers.remove(header::CONTENT_LENGTH); h.headers.remove(header::ETAG); h.headers.insert(header::CACHE_CONTROL, HeaderValue::from_static("no-cache")); Response::from_parts(h, Body::from(String::from_utf8_lossy(&b).replace("href=\"/\"", "href=\"/v1\"")))
}
/// Étape d'un dossier. Elle va à son terme même si la page change : la réponse reste dans le dossier, et l'espace, qui l'ont demandée.
async fn gouv_etape(State(a): State<App>, At((id, e)): At<(String, String)>, Json(b): Json<Value>) -> R { tokio::spawn(async move { a.gouv.avancer(&a.p1, &id, &e, &b).await }).await.map_err(|_| Fail(500, "INTERNAL_ERROR".into()))?.map(Json) }
/// Situation de la chaîne native, telle que P1 la rend. Une lecture qui échoue reste vide et se voit.
async fn rails(State(a): State<App>) -> R {
    let mut o = json!({"at": now(), "autorite": "KX108_ONLY", "erreurs": []}); for (k, r) in [("preconditions", "/api/v16/build09/preconditions"), ("chaine", "/api/build07/authority-chain"), ("noyau", "/api/v16/kx108/status"), ("blocages", "/api/v8/blockers")] { match a.p1.appeler(&crate::organes::Demande { methode: "GET".into(), route: r.into(), corps: None, delai: 60 }).await { Ok(v) => o[k] = v, Err((c, m)) => o["erreurs"].as_array_mut().unwrap().push(json!({"quoi": k, "code": c, "raison": m})) } }
    let st = &o["preconditions"]["status"]; o["conditions"] = json!(["C132", "EAH", "BINDER"].iter().map(|k| { let x = st[*k].as_str().unwrap_or(""); json!({"id": k, "etat": if x == "READY" { "FAIT" } else if x.is_empty() { "ERREUR" } else { "HOLD" }, "blocage": if x == "READY" { Value::Null } else { crate::gouvernance::blocage(x, k, "obsidia_product_engineering_governance_v1.precondition_status") }}) }).collect::<Vec<_>>()); Ok(Json(o))
}
/// Appel d'un organe. Il va à son terme même si la page change d'espace ou se ferme : la réponse reste attachée à l'espace qui l'a demandée.
async fn organe_appel(State(a): State<App>, At((o, c)): At<(String, String)>, Json(b): Json<Value>) -> R {
    let ctx = crate::organes::references(&b["contexte"]); let d = crate::organes::preparer(&o, &c, s(&b, "espace"), &b["entree"], &ctx)?; let e = a.org_nat.ouvrir(&o, &c, &b, &ctx); let id = s(&e, "id").to_string();
    tokio::spawn(async move { let r = a.p1.appeler(&d).await; let x = a.clone(); tokio::task::spawn_blocking(move || x.org_nat.fermer(&id, r)).await.unwrap_or(Value::Null) }).await.map(Json).map_err(|_| Fail(500, "INTERNAL_ERROR".into()))
}
/// Relevé de la Stack compris dans le programme, avec l'état actuel de chaque source : inchangée, modifiée depuis, ou absente.
fn stack() -> Value {
    static DATA: std::sync::LazyLock<Value> = std::sync::LazyLock::new(|| serde_json::from_str(include_str!("stack_native.json")).unwrap_or_default()); let mut v = DATA.clone(); let home = PathBuf::from(std::env::var("USERPROFILE").unwrap_or_default());
    if let Some(o) = v["sources"].as_object_mut() { for (_, x) in o.iter_mut() { let st = match std::fs::metadata(home.join(s(x, "path"))) { Err(_) => "ABSENTE", Ok(m) if Some(m.len()) != x["size"].as_u64() => "MODIFIEE", Ok(_) => "MEME_TAILLE" }; x["state"] = json!(st); } }
    if let Some(l) = v["capabilities"].as_array_mut() { for c in l { let p = home.join(s(c, "folder")); c["present"] = json!(p.is_dir()); c["adapter"] = json!(p.join("adapter_p1.py").is_file()); let t = read_json(&p.join("STATUS.json")); if t.is_object() { for (k, j) in [("tested_at", "when"), ("passed", "passed"), ("failed", "failed")] { c[k] = t[j].clone(); } } } }
    v["home"] = json!(home); v
}
async fn search_content(State(a): State<App>, Query(q): Q) -> Response {
    let (tx, rx) = tokio::sync::mpsc::channel::<Result<String, std::io::Error>>(64); let stop = Arc::new(std::sync::atomic::AtomicBool::new(false));
    // Fermer la page ferme le canal, et arrête la lecture des journaux.
    { let (g, st) = (tx.clone(), Arc::downgrade(&stop)); tokio::spawn(async move { tokio::select! { _ = g.closed() => {}, _ = async { while st.strong_count() > 0 { tokio::time::sleep(Duration::from_millis(200)).await; } } => {} } if let Some(s) = st.upgrade() { s.store(true, Ordering::Relaxed); } }); }
    tokio::task::spawn_blocking(move || { let names = a.org.read(); let r = a.logs.content(qs(&q, "q"), qs(&q, "outil"), qs(&q, "tout") == "1", &stop, |mut f| { let n = organisation::name_of(names["alias"][s(&f, "key")]["name"].as_str(), s(&f, "tool"), s(&f, "title"), s(&f, "cwd"), s(&f, "id")); f["name"] = json!(n.0); f["name_kind"] = json!(n.1); tx.blocking_send(Ok(format!("{}\n", json!({"f": f})))).is_ok() }); drop(stop); let _ = tx.blocking_send(Ok(format!("{}\n", json!({"done": r})))); });
    ([(header::CONTENT_TYPE, "application/x-ndjson")], Body::from_stream(futures_util::stream::unfold(rx, |mut r| async move { r.recv().await.map(|x| (x, r)) }))).into_response()
}

async fn access_open(State(a): State<App>, Json(b): Json<Value>) -> Response {
    match a.access.open(s(&b, "key")) { Some(w) => ([(header::SET_COOKIE, format!("{}={w}; HttpOnly; SameSite=Strict; Path=/; Max-Age=2592000", a.access.cookie))], Json(json!({"founder": true}))).into_response(), None => { tokio::time::sleep(Duration::from_millis(600)).await; Fail(403, "FOUNDER_KEY_REFUSED".into()).into_response() } }
}
async fn access_close(State(a): State<App>, h: HeaderMap) -> Response { a.access.close(&h); ([(header::SET_COOKIE, format!("{}=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0", a.access.cookie))], Json(json!({"founder": false}))).into_response() }

/// Nom de livraison, comparé par l'interface au sien : un hôte et une interface de versions différentes se voient tout de suite.
pub const RELEASE: &str = "UI-R08 BUILD 08";
// -- hôte ------------------------------------------------------------------------------------------------
fn host(a: &App) -> Value { let me = sys::snapshot().get(&std::process::id()).map(|p| p.mem); json!({"engine": "rust", "release": RELEASE, "commit": env!("OBSIDIA_COMMIT"), "exe": std::env::current_exe().ok(), "root": a.p1.root, "python": a.p1.python, "dist": a.dist, "p1_port": a.p1.port.load(Ordering::Relaxed), "version": env!("CARGO_PKG_VERSION"), "pid": std::process::id(), "started_at": a.started, "port": a.port, "memory_bytes": me, "p1": a.p1.state(), "running": a.terms.running(), "data": a.data, "families": FAMILIES.iter().map(|f| json!({"id": f.0, "path": f.1, "engine": if a.legacy.get().iter().any(|l| l == f.0) { "python" } else { "rust" }})).collect::<Vec<_>>()}) }
async fn p1_action(State(a): State<App>, Json(b): Json<Value>) -> R { match s(&b, "action") { "start" => { a.p1.ensure().await?; } "stop" => a.p1.stop(), _ => return fail(422, "ACTION_UNKNOWN") } Ok(Json(host(&a))) }
async fn legacy(State(a): State<App>, Json(b): Json<Value>) -> R {
    let f = s(&b, "family").to_string(); if !FAMILIES.iter().any(|x| x.0 == f) { return fail(422, "FAMILY_UNKNOWN"); }
    { let mut l = a.legacy.get(); l.retain(|x| *x != f); if b["engine"] == "python" { l.push(f); } write_atomic(&a.data.join("prefs.json"), &serde_json::to_vec_pretty(&json!({"legacy": *l})).unwrap_or_default()).map_err(|_| Fail(500, "NOT_SAVED".into()))?; } Ok(Json(host(&a)))
}
async fn stop(State(a): State<App>, Json(b): Json<Value>) -> R { if let Err(e) = crate::arret::accepter(&a.moi, &b["attendu"]) { return fail(409, e); } let n = a.terms.running(); if n > 0 && b["force"] != true { return fail(409, "SESSIONS_STILL_RUNNING"); } let x = a.clone(); tokio::spawn(async move { tokio::time::sleep(Duration::from_millis(200)).await; x.quit.notify_one(); }); Ok(Json(json!({"stopping": true, "sessions": n}))) }
fn places() -> Value {
    let mut v = vec![]; for (k, l) in [("OneDrive", "OneDrive"), ("OneDriveCommercial", "OneDrive (organisation)")] { if let Ok(p) = std::env::var(k) { if Path::new(&p).is_dir() && !v.iter().any(|x: &Value| x["path"] == p.as_str()) { v.push(json!({"label": l, "path": p, "kind": "nuage"})); } } }
    if let Ok(k) = winreg::RegKey::predef(winreg::enums::HKEY_CURRENT_USER).open_subkey(r"Software\Microsoft\Windows\CurrentVersion\Lxss") { for n in k.enum_keys().flatten() { if let Ok(d) = k.open_subkey(&n).and_then(|s| s.get_value::<String, _>("DistributionName")) { v.push(json!({"label": format!("Linux (WSL) · {d}"), "path": format!(r"\\wsl.localhost\{d}"), "kind": "wsl"})); } } }
    json!(v)
}

// -- demandes et relevé continu ---------------------------------------------------------------------------
async fn waiting(State(a): State<App>) -> R { let me = a.clone(); let wake = tokio::spawn(async move { me.p1.ensure().await.ok(); me.pull(2.0).await; me.terms.changed.notify_waiters(); }); let _ = tokio::time::timeout(std::time::Duration::from_millis(500), wake).await; let p = a.p1.running(); work(move || { let at = std::fs::metadata(a.data.join("p1_waiting.json")).and_then(|m| m.modified()).ok().and_then(|t| t.duration_since(std::time::UNIX_EPOCH).ok()).map(|d| d.as_secs_f64()); Json(json!({"items": a.interventions(), "p1_observed": p, "p1_at": at})) }).await }
async fn seen(State(a): State<App>, Json(b): Json<Value>) -> R {
    let id = cut(s(&b, "id"), 200); let on = b["seen"].as_bool().unwrap_or(true); let from_p1 = a.waiting.get().1.iter().any(|i| i["id"] == id.as_str());
    if from_p1 { a.p1.ensure().await?; a.p1.get("/api/ws/interventions/seen", Some(json!({"id": id, "seen": on}))).await.ok_or(Fail(502, "P1_SERVICE_NOT_REACHABLE".into()))?; a.pull(0.0).await; }
    else { let _g = a.store.get(); let p = a.data.join("seen.json"); let mut v = read_json(&p); if !v.is_object() { v = json!({}); } let o = v.as_object_mut().unwrap(); if on { o.insert(id, json!(now())); } else { o.shift_remove(&id); } while o.len() > 600 { let k = o.keys().next().unwrap().clone(); o.shift_remove(&k); } let _ = write_atomic(&p, v.to_string().as_bytes()); }
    a.terms.changed.notify_waiters(); Ok(Json(json!({"ok": true, "meaning": "Marqué comme lu. L’objet d’origine n’est pas modifié."})))
}
/// Un seul lien par fenêtre : l'hôte pousse les changements, l'interface ne scrute plus.
async fn events(State(a): State<App>, up: WebSocketUpgrade) -> Response { up.on_upgrade(move |w| push(a, w)) }
async fn push(a: App, socket: WebSocket) {
    let (mut tx, mut rx) = socket.split(); let (live_tx, mut live_rx) = tokio::sync::mpsc::channel::<Option<Value>>(1); let (mut busy, mut again) = (false, false); let (fs_tx, mut fs_rx) = tokio::sync::mpsc::channel::<PathBuf>(256); let mut watch: Option<notify::RecommendedWatcher> = None; let mut every = Duration::from_secs(3); let mut last = tokio::time::Instant::now() - every;
    loop {
        let due = last + every; let kick = a.terms.changed.notified();
        tokio::select! {
            m = rx.next() => match m { Some(Ok(Message::Text(t))) => { let v: Value = serde_json::from_str(&t).unwrap_or_default();
                    if let Some(n) = v["every"].as_u64() { every = Duration::from_millis(n.clamp(1000, 60000)); }
                    if let Some(p) = v["watch"].as_array() { let t = fs_tx.clone(); watch = notify::recommended_watcher(move |e: notify::Result<notify::Event>| if let Ok(e) = e { if !matches!(e.kind, notify::EventKind::Access(_)) { if let Some(d) = e.paths.first().and_then(|p| p.parent()) { let _ = t.try_send(d.into()); } } }).ok(); if let Some(w) = watch.as_mut() { for d in p.iter().filter_map(Value::as_str).take(16) { if let Ok(d) = files::resolve(d) { let _ = w.watch(&d, notify::RecursiveMode::NonRecursive);
                        // Un changement survenu entre l'affichage du dossier et le début de la surveillance est signalé aussi.
                        if d.metadata().and_then(|m| m.modified()).ok().and_then(|m| m.elapsed().ok()).is_some_and(|e| e < Duration::from_secs(4)) { let _ = fs_tx.try_send(d); } } } } }
                } Some(Ok(Message::Close(_))) | Some(Err(_)) | None => break, _ => {} },
            Some(d) = fs_rx.recv() => { let mut all = HashSet::from([d]); tokio::time::sleep(Duration::from_millis(250)).await; while let Ok(x) = fs_rx.try_recv() { all.insert(x); } for d in all { if tx.send(Message::Text(json!({"t": "fs", "p": files::show(&d)}).to_string().into())).await.is_err() { return; } } }
            _ = async { tokio::select! { _ = tokio::time::sleep_until(due) => {}, _ = kick => tokio::time::sleep(Duration::from_millis(60)).await } } => {
                // Un relevé lent (journaux, service P1) ne retarde jamais les changements de dossier : il se fait à côté.
                last = tokio::time::Instant::now(); if busy { again = true; } else { busy = true; let (x, o) = (a.clone(), live_tx.clone()); tokio::spawn(async move { let y = x.clone(); tokio::spawn(async move { y.pull(12.0).await }); let _ = o.send(work(move || x.live()).await.ok()).await; }); } }
            Some(v) = live_rx.recv() => { busy = false; if again { again = false; last = tokio::time::Instant::now() - every; } if let Some(v) = v { if tx.send(Message::Text(json!({"t": "live", "d": v}).to_string().into())).await.is_err() { break; } } }
        }
    }
    drop(watch);
}

// -- outils : lecture légère, sans toucher aux journaux ----------------------------------------------------
fn kinds(a: &App) -> Vec<Value> { let sup = |id: &str| { let term = "Terminal intégré (ConPTY)"; let screen = "Question reconnue à l’écran du terminal";
        let (transport, waiting, quota, native) = match id {
            "claude" => ("Terminal intégré (ConPTY), journal local, événements officiels (hooks)", "Événement officiel", "Non exposé par la commande ; /usage dans la session", true),
            "codex" => ("Terminal intégré (ConPTY), journal local", "Question reconnue à l’écran ; à défaut, lire le terminal", "Affiché si le journal contient rate_limits", true),
            "agy" => ("Terminal intégré (ConPTY), journal local", "Question reconnue à l’écran ; à défaut, lire le terminal", "Commande « agy usage », à la demande", true),
            "gemini" | "opencode" | "hermes" => (term, screen, "Inconnu", false), "ollama" => (term, "Sans objet", "Sans objet (local)", false), _ => (term, "", "", false) };
        json!({"terminal": true, "transport": transport, "waiting": waiting, "quota": quota, "history": native, "resume": native}) }; a.terms.kinds().iter().map(|k| json!({"id": k.id, "label": k.label, "agent": k.agent, "modes": k.modes(), "present": k.path.is_some(), "resume": k.can_resume(), "origin": k.origin, "path": k.path, "support": sup(&k.id)})).collect::<Vec<_>>() }
async fn tools(State(a): State<App>) -> R { work(move || Json(json!({"kinds": kinds(&a)}))).await }

// -- sessions --------------------------------------------------------------------------------------------
async fn sessions(State(a): State<App>) -> R { work(move || {
    a.terms.link(&a.logs); let here = a.terms.list(); let native: HashSet<String> = here.iter().filter(|t| t["alive"] == true).map(|t| s(t, "native_id").to_string()).collect();
    let seen: Vec<Value> = a.logs.sessions().iter().map(|c| { let mut c = c.clone(); c["open_here"] = json!(native.contains(s(&c, "id"))); c }).collect();
    Json(json!({"terminal_available": true, "here": here, "observed": seen, "claude_live_observable": a.logs.claude_live().is_some(), "kinds": kinds(&a)}))
}).await }
async fn session_read(State(a): State<App>, At((id, view)): At<(String, String)>, Query(q): Q) -> R { work(move || Ok(Json(match view.as_str() {
    "resources" => match a.terms.get(&id) { Some(t) => sys::resources(t.pid), None => json!({"observable": false, "reason": "PROCESS_ENDED"}) }, "hooks" => { a.terms.describe(&id)?; json!({"items": a.terms.events(&id, 4000)}) }
    "history" => a.terms.history(&id, qs(&q, "before").parse().ok())?, "find" => a.terms.find(&id, qs(&q, "q")), _ => return fail(404, "SESSION_VIEW_UNKNOWN") }))).await? }
async fn session_act(State(a): State<App>, At((id, act)): At<(String, String)>) -> R { work(move || { let t = &a.terms; match act.as_str() { "interrupt" => t.interrupt(&id)?, "pause" => t.pause(&id, true)?, "resume" => t.pause(&id, false)?, "stop" => t.stop(&id)?, "handoff" => { t.handoff(&id)?; } "forget" => { t.forget(&id, true)?; } "remember" => { t.forget(&id, false)?; } _ => return fail(404, "SESSION_ACTION_UNKNOWN") } t.describe(&id).map(Json) }).await? }
async fn attach(State(a): State<App>, At(id): At<String>, Query(q): Q, body: Body) -> R {
    let d = a.terms.describe(&id)?; if d["can"]["attach_file"] != true { return fail(409, "ATTACHMENT_NOT_SUPPORTED"); } let b = axum::body::to_bytes(body, 25_000_000).await.map_err(|_| Fail(413, "ATTACHMENT_TOO_LARGE".into()))?;
    let raw = qs(&q, "name").rsplit(['/', '\\']).next().unwrap_or("").to_string(); let safe: String = raw.chars().map(|c| if c.is_alphanumeric() || ".-_".contains(c) { c } else { '_' }).collect(); let skip = safe.chars().count().saturating_sub(80); let safe: String = safe.chars().skip(skip).collect();
    let p = a.data.join("attachments").join(&id).join(format!("{}-{}", random_hex(3), if safe.is_empty() { "fichier" } else { &safe })); write_file(&p, &b)?; let (t, n) = (format!("\"{}\" ", p.display()), b.len()); work(move || a.terms.write(&id, &t)).await??; Ok(Json(json!({"path": p, "size": n, "sent": "PATH_TYPED_NOT_SUBMITTED"})))
}
fn write_file(p: &Path, b: &[u8]) -> Res<()> { let e = |_| Fail(500, "NOT_SAVED".to_string()); if let Some(d) = p.parent() { std::fs::create_dir_all(d).map_err(e)?; } std::fs::write(p, b).map_err(e) }
async fn native(a: App, t: String, i: String, f: impl FnOnce(&App, Value) -> Value + Send + 'static) -> R { work(move || { let c = a.logs.find(&t, &i).ok_or(Fail(404, "SESSION_NOT_FOUND".into()))?; Ok(Json(f(&a, c))) }).await? }
async fn native_view(State(a): State<App>, At((t, i, view)): At<(String, String, String)>, Query(q): Q) -> R {
    let n = |k: &str, d: i64| qs(&q, k).parse().unwrap_or(d); let (after, before, limit, sub) = (n("after", -1), n("before", -1), n("limit", 300), qs(&q, "subagent").to_string());
    match view.as_str() { "log" => native(a, t, i, move |a, c| a.logs.page(&c, &sub, after, before, limit)).await, "digest" => native(a, t, i, move |a, c| a.logs.digest(&c, &sub)).await, "subagents" => native(a, t, i, |a, c| json!({"items": a.logs.subagents(&c)})).await, _ => fail(404, "SESSION_VIEW_UNKNOWN") }
}
/// Flux du terminal. Fermer le flux ne touche pas au processus ; plusieurs fenêtres peuvent suivre la même session.
async fn terminal(State(a): State<App>, At(id): At<String>, up: WebSocketUpgrade) -> Response { up.on_upgrade(move |w| stream(a, id, w)) }
async fn stream(a: App, id: String, socket: WebSocket) {
    let (mut tx, mut rx) = socket.split(); let o = |d: &str| Message::Text(json!({"t": "o", "d": d}).to_string().into()); let end = || Message::Text("{\"t\":\"end\"}".into());
    let Some(t) = a.terms.get(&id) else { let x = if a.terms.has(&id) { a.terms.tail(&id) } else { String::new() }; let _ = tx.send(o(&x)).await; let _ = tx.send(end()).await; let _ = tx.close().await; return };
    let (replay, mut sub) = t.subscribe(); if tx.send(o(&replay)).await.is_err() { return; }
    loop { tokio::select! {
        m = sub.recv() => {
            let (mut text, mut done) = (String::new(), false); match m { Ok(Out::Data(d)) => text.push_str(&d), Ok(Out::End) | Err(tokio::sync::broadcast::error::RecvError::Closed) => done = true, Err(_) => { let (r, s) = t.subscribe(); sub = s; text = format!("\x1bc{r}"); } }
            while !done && text.len() < 1 << 18 { match sub.try_recv() { Ok(Out::Data(d)) => text.push_str(&d), Ok(Out::End) => done = true, Err(_) => break } }
            if !text.is_empty() && tx.send(o(&text)).await.is_err() { break; } if done { let _ = tx.send(end()).await; let _ = tx.close().await; break; }
        }
        m = rx.next() => match m { Some(Ok(Message::Text(x))) => { let v: Value = serde_json::from_str(&x).unwrap_or_default(); let (a, id) = (a.clone(), id.clone()); let r = work(move || match s(&v, "t") { "i" => a.terms.write(&id, &cut(s(&v, "d"), 200_000)), "r" => a.terms.resize(&id, v.get("c"), v.get("r")), _ => Ok(()) }).await; if !matches!(r, Ok(Ok(()))) { /* fin signalée par le flux */ } } Some(Ok(Message::Close(_))) | Some(Err(_)) | None => break, _ => {} }
    } }
}

async fn list_dir(Query(q): Q) -> R { work(move || { let mut v = files::listing(qs(&q, "path"))?; if qs(&q, "dirs") == "1" { if let Some(i) = v["items"].as_array_mut() { i.retain(|x| x["dir"] == true); } } Ok(Json(v)) }).await? }

// -- fichiers --------------------------------------------------------------------------------------------
async fn raw(Query(q): Q, req: Request) -> Response {
    let (p, m) = match work(move || files::raw_file(qs(&q, "path"))).await.and_then(|r| r) { Ok(x) => x, Err(e) => return e.into_response() }; let mut r = ServeFile::new(&p).oneshot(req).await.unwrap().map(Body::new).into_response(); let h = r.headers_mut();
    h.insert(header::CONTENT_TYPE, HeaderValue::from_static(m)); h.insert(header::CACHE_CONTROL, HeaderValue::from_static("private, no-store")); h.insert(header::CONTENT_SECURITY_POLICY, HeaderValue::from_static(if m == "application/pdf" { "default-src 'none'; style-src 'unsafe-inline'; img-src data:" } else { "default-src 'none'; style-src 'unsafe-inline'; img-src data:; sandbox" })); r
}
/// Deux miniatures à la fois au plus : la grille d'un grand dossier ne sature pas la machine.
async fn thumb(Query(q): Q) -> Response { static G: tokio::sync::Semaphore = tokio::sync::Semaphore::const_new(2); let _p = G.acquire().await; match work(move || files::thumb(qs(&q, "path"))).await.and_then(|r| r) { Ok(b) => { let m = if b.starts_with(&[0x89, b'P']) { "image/png" } else { "image/jpeg" }; ([(header::CONTENT_TYPE, m), (header::CACHE_CONTROL, "private, max-age=300")], b).into_response() } Err(e) => e.into_response() } }
async fn search_files(Query(q): Q) -> R { work(move || { let mut v = vec![]; let mut r = files::search(qs(&q, "root"), qs(&q, "q"), qs(&q, "kind"), 500, Duration::from_secs(60), &Default::default(), |f| { v.push(f); true })?; r["items"] = json!(v); Ok(Json(r)) }).await? }
async fn search_stream(Query(q): Q) -> Response {
    let (tx, rx) = tokio::sync::mpsc::channel::<Result<String, std::io::Error>>(64);
    // L'abandon de la page ferme le canal : le parcours s'arrête au fichier suivant.
    tokio::task::spawn_blocking(move || { let stop = Arc::new(std::sync::atomic::AtomicBool::new(false)); let (t, st) = (tx.clone(), stop.clone()); let g = tx.clone(); let sent = std::thread::spawn(move || { while !g.is_closed() && Arc::strong_count(&st) > 1 { std::thread::sleep(Duration::from_millis(100)); } st.store(true, Ordering::Relaxed); }); let r = files::search(qs(&q, "root"), qs(&q, "q"), qs(&q, "kind"), 5000, Duration::from_secs(300), &stop, |f| t.blocking_send(Ok(format!("{}\n", json!({"f": f})))).is_ok()); drop(stop); let _ = sent.join(); let _ = tx.blocking_send(Ok(match r { Ok(v) => format!("{}\n", json!({"done": v})), Err(e) => format!("{}\n", json!({"error": e.1})) })); });
    ([(header::CONTENT_TYPE, "application/x-ndjson")], Body::from_stream(futures_util::stream::unfold(rx, |mut r| async move { r.recv().await.map(|x| (x, r)) }))).into_response()
}
async fn open(Json(b): Json<Value>) -> R { work(move || { let p = s(&b, "path"); if b["editor"] == true { let e = which::which("code").map_err(|_| Fail(409, "EDITOR_NOT_INSTALLED".into()))?; let p = files::resolve(p)?; use std::os::windows::process::CommandExt; std::process::Command::new(e).arg(p).creation_flags(crate::util::NO_WINDOW).stdin(std::process::Stdio::null()).spawn().map_err(|_| Fail(409, "EDITOR_NOT_STARTED".into()))?; } else { files::open_native(p, b["reveal"] == true)?; } Ok(Json(json!({"requested": true}))) }).await? }
async fn file_op(State(a): State<App>, At(op): At<String>, Json(b): Json<Value>) -> R {
    let id = cut(s(&b, "job"), 40); let j: Arc<files::Job> = Default::default(); if !id.is_empty() { a.jobs.get().insert(id.clone(), j.clone()); }
    let r = work(move || { let paths: Vec<String> = b["paths"].as_array().into_iter().flatten().filter_map(Value::as_str).map(String::from).take(5000).collect(); match op.as_str() { "create" => files::create(s(&b, "dir"), s(&b, "name"), b["folder"] == true), "rename" => files::rename(s(&b, "path"), s(&b, "name")), "transfer" => files::transfer(&paths, s(&b, "dest"), b["move"] == true, &j), "trash" => files::trash(&paths), _ => fail(404, "FILE_ACTION_UNKNOWN") } }).await?; a.jobs.get().remove(&id); r.map(Json)
}
async fn job(State(a): State<App>, At(id): At<String>) -> R { a.jobs.get().get(&id).map(|j| Json(json!({"done": j.done.load(Ordering::Relaxed), "total": j.total.load(Ordering::Relaxed)}))).ok_or(Fail(404, "JOB_NOT_FOUND".into())) }
async fn job_stop(State(a): State<App>, At(id): At<String>) -> R { a.jobs.get().get(&id).map(|j| { j.stop.store(true, Ordering::Relaxed); Json(json!({"stopping": true})) }).ok_or(Fail(404, "JOB_NOT_FOUND".into())) }

// -- projets ---------------------------------------------------------------------------------------------
/// Le registre des projets appartient au service P1. Service arrêté, sa dernière réponse est rendue et marquée comme telle ; `frais=1` le réveille.
async fn projects(State(a): State<App>, Query(q): Q, r: Request) -> Response {
    let file = a.data.join("p1_projects.json");
    if qs(&q, "frais") != "1" && !a.p1.running() { let v = read_json(&file); if v.is_object() { let mut v = v; v["p1_stopped"] = json!(true); return Json(v).into_response(); } }
    let r = relay(State(a.clone()), r).await; if r.status() != 200 { return r; }
    let (h, b) = r.into_parts(); match axum::body::to_bytes(b, 32 << 20).await { Ok(b) => { let _ = write_atomic(&file, &b); Response::from_parts(h, Body::from(b)) } Err(_) => Fail(502, "P1_SERVICE_NOT_REACHABLE".into()).into_response() }
}
async fn projects_edit(State(a): State<App>, r: Request) -> Response { let _ = std::fs::remove_file(a.data.join("p1_projects.json")); relay(State(a), r).await }

// -- repères et recherche ---------------------------------------------------------------------------------
async fn mark(State(a): State<App>, Json(b): Json<Value>) -> R {
    let r = cut(s(&b, "ref"), 600); if r.is_empty() { return fail(422, "REFERENCE_REQUIRED"); } let _g = a.store.get(); let mut v = a.marks().as_array().cloned().unwrap_or_default(); let old = v.iter().find(|i| s(i, "ref") == r).cloned().unwrap_or(json!({"tags": [], "favorite": false})); v.retain(|i| s(i, "ref") != r);
    let mut tags: Vec<String> = b.get("tags").filter(|t| t.is_array()).unwrap_or(&old["tags"]).as_array().into_iter().flatten().filter_map(Value::as_str).map(|t| cut(t.trim(), 40)).filter(|t| !t.is_empty()).collect(); tags.sort(); tags.dedup(); tags.truncate(20); let pick = |k: &str, n: usize| cut([s(&b, k), s(&old, k)].into_iter().find(|x| !x.is_empty()).unwrap_or(""), n);
    let label = pick("label", 200); let fav = b["favorite"].as_bool().unwrap_or(old["favorite"] == true); if fav || !tags.is_empty() { v.insert(0, json!({"ref": r, "label": if label.is_empty() { cut(&r, 200) } else { label }, "path": pick("path", 900), "favorite": fav, "tags": tags, "at": now()})); } v.truncate(1000); write_atomic(&a.data.join("marks.json"), &serde_json::to_vec(&v).unwrap_or_default()).map_err(|_| Fail(500, "NOT_SAVED".into()))?; Ok(Json(json!({"items": v})))
}
fn enc(t: &str) -> String { t.bytes().map(|b| if b.is_ascii_alphanumeric() { (b as char).to_string() } else { format!("%{b:02X}") }).collect() }
async fn search(State(a): State<App>, Query(q): Q) -> R {
    let raw = qs(&q, "q").trim().to_string(); let n = raw.to_lowercase(); if n.chars().count() < 2 { return Ok(Json(json!({"items": []}))); } let x = a.clone();
    let mut out = work(move || { let mut o = vec![]; let has = |v: &Value, k: &[&str]| k.iter().map(|k| s(v, k)).collect::<Vec<_>>().join(" ").to_lowercase().contains(&n); let mut add = |k: &str, l: &str, d: &str, t: String| o.push(json!({"kind": k, "label": cut(l, 160), "detail": cut(d, 200), "target": t}));
        for t in x.terms.list() { if has(&t, &["title", "label", "cwd"]) { add("Session ouverte ici", s(&t, "title"), s(&t, "cwd"), format!("/session/obsidia/{}", s(&t, "id"))); } }
        let st = x.org.read(); for (id, c) in st["chantiers"].as_object().into_iter().flatten() { if has(c, &["name", "description", "notes"]) { add("Chantier", s(c, "name"), s(c, "description"), format!("/chantier/{id}")); } }
        for r in x.org.repos(&[], false).iter() { if has(r, &["name", "branch", "remote"]) { add("Dépôt", s(r, "name"), &format!("{} · {}", s(r, "branch"), s(r, "path")), format!("/git?repo={}", enc(s(r, "path")))); } }
        for c in x.logs.sessions().iter() { let al = st["alias"][format!("session:{}:{}", s(c, "tool"), s(c, "id"))]["name"].as_str(); if has(c, &["title", "objective", "cwd", "id"]) || al.is_some_and(|l| l.to_lowercase().contains(&n)) { add("Session", &organisation::name_of(al, s(c, "tool"), s(c, "title"), s(c, "cwd"), s(c, "id")).0, &format!("{} · {}", s(c, "tool"), s(c, "cwd")), format!("/session/{}/{}", s(c, "tool"), s(c, "id"))); } }
        for m in x.marks().as_array().into_iter().flatten() { let t = m["tags"].as_array().into_iter().flatten().filter_map(Value::as_str).collect::<Vec<_>>().join(", "); if format!("{} {t}", s(m, "label")).to_lowercase().contains(&n) { add("Favori ou tag", s(m, "label"), &t, s(m, "path").into()); } } o.truncate(120); o }).await?;
    let p1 = a.p1.running(); if p1 { let e = enc(&raw); if let Some(v) = a.p1.get(&format!("/api/ws/search?q={e}"), None).await { out.extend(v["items"].as_array().into_iter().flatten().filter(|i| !["Session ouverte ici", "Session", "Favori ou tag"].contains(&s(i, "kind"))).cloned()); } } else { let b = a.clone(); tokio::spawn(async move { let _ = b.p1.ensure().await; }); }
    Ok(Json(json!({"items": out, "partial": !p1})))
}
