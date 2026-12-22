//! Outils communs : erreurs au format attendu par l'interface, horloge, écriture atomique, exécution sans fenêtre.
use axum::{http::StatusCode, response::{IntoResponse, Response}, Json};
use serde_json::{json, Value};
use std::{io, os::windows::process::CommandExt, path::Path, process::{Command, Stdio}, sync::{Mutex, MutexGuard}, time::{Duration, Instant, SystemTime, UNIX_EPOCH}};

#[derive(Debug, Clone)]
pub struct Fail(pub u16, pub String);
pub type Res<T> = Result<T, Fail>;
pub fn fail<T>(status: u16, reason: &str) -> Res<T> { Err(Fail(status, reason.to_string())) }

impl IntoResponse for Fail {
    fn into_response(self) -> Response {
        (StatusCode::from_u16(self.0).unwrap_or(StatusCode::INTERNAL_SERVER_ERROR), Json(json!({"detail": {"reason": self.1}}))).into_response()
    }
}

pub fn now() -> f64 { secs(SystemTime::now()) }
pub fn secs(t: SystemTime) -> f64 { t.duration_since(UNIX_EPOCH).map(|d| d.as_secs_f64()).unwrap_or(0.0) }

/// Un verrou empoisonné par une panique isolée ne doit pas arrêter le poste de travail.
pub trait Lock<T> { fn get(&self) -> MutexGuard<'_, T>; }
impl<T> Lock<T> for Mutex<T> { fn get(&self) -> MutexGuard<'_, T> { self.lock().unwrap_or_else(|e| e.into_inner()) } }

pub fn write_atomic(path: &Path, data: &[u8]) -> io::Result<()> {
    if let Some(d) = path.parent() { std::fs::create_dir_all(d)?; }
    let tmp = path.with_extension("tmp");
    std::fs::write(&tmp, data)?;
    std::fs::rename(&tmp, path)
}
pub fn read_json(path: &Path) -> Value { std::fs::read(path).ok().and_then(|b| serde_json::from_slice(&b).ok()).unwrap_or(Value::Null) }

pub fn random_hex(bytes: usize) -> String {
    let mut b = vec![0u8; bytes];
    getrandom::fill(&mut b).expect("générateur aléatoire du système indisponible");
    b.iter().map(|x| format!("{x:02x}")).collect()
}
pub fn uuid4() -> String {
    let mut b = [0u8; 16];
    getrandom::fill(&mut b).expect("générateur aléatoire du système indisponible");
    b[6] = (b[6] & 0x0f) | 0x40; b[8] = (b[8] & 0x3f) | 0x80;
    let h: String = b.iter().map(|x| format!("{x:02x}")).collect();
    format!("{}-{}-{}-{}-{}", &h[..8], &h[8..12], &h[12..16], &h[16..20], &h[20..])
}

pub const NO_WINDOW: u32 = 0x0800_0000;
/// Exécute un programme sans console visible, avec limite de temps. Rend (code, sortie, erreur).
pub fn run(exe: &Path, args: &[&str], cwd: Option<&Path>, timeout: Duration, env: &[(&str, &str)]) -> Option<(i32, Vec<u8>, String)> {
    let mut c = Command::new(exe);
    c.args(args).stdin(Stdio::null()).stdout(Stdio::piped()).stderr(Stdio::piped()).creation_flags(NO_WINDOW);
    for (k, v) in env { c.env(k, v); }
    if let Some(d) = cwd { c.current_dir(d); }
    let mut child = c.spawn().ok()?;
    let (mut o, mut e) = (child.stdout.take()?, child.stderr.take()?);
    let out = std::thread::spawn(move || { let mut b = vec![]; let _ = io::Read::read_to_end(&mut o, &mut b); b });
    let err = std::thread::spawn(move || { let mut b = vec![]; let _ = io::Read::read_to_end(&mut e, &mut b); b });
    let end = Instant::now() + timeout;
    let code = loop {
        match child.try_wait().ok()? { Some(s) => break s.code().unwrap_or(-1), None if Instant::now() > end => { let _ = child.kill(); let _ = child.wait(); return None; } None => std::thread::sleep(Duration::from_millis(15)) }
    };
    Some((code, out.join().ok()?, String::from_utf8_lossy(&err.join().ok()?).into_owned()))
}

pub fn s<'a>(v: &'a Value, k: &str) -> &'a str { v.get(k).and_then(Value::as_str).unwrap_or("") }
pub fn cut(t: &str, n: usize) -> String { t.chars().take(n).collect() }
