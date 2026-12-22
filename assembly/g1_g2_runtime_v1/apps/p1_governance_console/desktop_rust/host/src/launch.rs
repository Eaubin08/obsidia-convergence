//! Emplacements, premier démarrage et lancement détaché. Commun à l'hôte et à l'application de bureau.
use crate::util::{now, read_json, write_atomic};
use serde_json::{json, Value};
use std::{io::{Read, Write}, net::TcpStream, os::windows::process::CommandExt, path::{Path, PathBuf}, process::{Command, Stdio}, time::Duration};

pub struct Config { pub root: PathBuf, pub python: PathBuf, pub dist: PathBuf, pub data: PathBuf, pub db: PathBuf, pub key: PathBuf, pub port: u16 }
pub struct Ready { pub port: u16, pub key: String }

/// Ordre : variables d'environnement, fichier `obsidia.json` à côté du programme, puis dossier de la console retrouvé en remontant.
pub fn config() -> Config {
    let exe = std::env::current_exe().unwrap_or_default(); let here = exe.parent().map(Path::to_path_buf).unwrap_or_default(); let f = read_json(&here.join("obsidia.json"));
    let get = |e: &str, k: &str| std::env::var(e).ok().or_else(|| f[k].as_str().map(String::from)).filter(|x| !x.is_empty()).map(|x| { let p = PathBuf::from(&x); if p.is_absolute() { p } else { here.join(p) } });
    let root = get("OBSIDIA_HOST_ROOT", "racine").or_else(|| here.ancestors().find(|a| a.join("backend").join("server.py").is_file()).map(Path::to_path_buf)).unwrap_or(here.clone());
    let data = get("OBSIDIA_HOST_DATA", "donnees").unwrap_or_else(|| PathBuf::from(std::env::var("LOCALAPPDATA").unwrap_or_default()).join("ObsidiaUiR03"));
    let python = get("OBSIDIA_HOST_PYTHON", "python").unwrap_or_else(|| root.join(".venv").join("Scripts").join("python.exe")); let port = std::env::var("OBSIDIA_HOST_PORT").ok().and_then(|p| p.parse().ok()).or(f["port"].as_u64().map(|p| p as u16)).unwrap_or(8440);
    Config { dist: get("OBSIDIA_HOST_DIST", "interface").unwrap_or_else(|| root.join("frontend_product").join("dist")), key: data.join("founder_access.local"), db: data.join("registry.db"), root, python, data, port }
}
/// Reprise du registre de R02 par copie, une seule fois. L'original est ouvert en lecture seule et n'est jamais modifié.
pub fn first_run(c: &Config) {
    let Ok(old) = std::env::var("OBSIDIA_HOST_IMPORT").map(PathBuf::from) else { return }; if c.db.exists() || !old.is_file() { return; }
    if let Ok(k) = rusqlite::Connection::open_with_flags(&old, rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY) { let r = k.execute("VACUUM INTO ?1", [c.db.to_string_lossy()]); if let Err(e) = r { eprintln!("Registre précédent non repris : {e}"); let _ = std::fs::remove_file(&c.db); } }
}
pub fn register(c: &Config) { let _ = write_atomic(&c.data.join("host.json"), json!({"pid": std::process::id(), "port": c.port, "started_at": now(), "version": env!("CARGO_PKG_VERSION")}).to_string().as_bytes()); }

fn call(port: u16, method: &str, path: &str, key: &str, body: &str) -> Option<(u16, Value)> {
    let mut t = TcpStream::connect_timeout(&([127, 0, 0, 1], port).into(), Duration::from_millis(400)).ok()?; t.set_read_timeout(Some(Duration::from_secs(20))).ok()?;
    write!(t, "{method} {path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nConnection: close\r\nContent-Type: application/json\r\nX-Obsidia-Environment: FOUNDER\r\nX-Obsidia-Founder-Key: {key}\r\nContent-Length: {}\r\n\r\n{body}", body.len()).ok()?;
    let mut b = String::new(); t.read_to_string(&mut b).ok()?; let (h, b) = b.split_once("\r\n\r\n")?; Some((h.split(' ').nth(1)?.parse().ok()?, serde_json::from_str(b).unwrap_or(Value::Null)))
}
fn ours(port: u16) -> bool { call(port, "GET", "/api/host/health", "", "").is_some_and(|r| r.1["app"] == "obsidia-host") }
fn key(c: &Config) -> String { std::fs::read_to_string(&c.key).unwrap_or_default().trim().to_string() }

/// Assure que l'hôte tourne, détaché : il survit à la fermeture de la fenêtre qui l'a demandé.
pub fn ensure() -> Result<Ready, String> {
    let c = config(); if ours(c.port) { return Ok(Ready { port: c.port, key: key(&c) }); } if TcpStream::connect_timeout(&([127, 0, 0, 1], c.port).into(), Duration::from_millis(300)).is_ok() { return Err(format!("Le port {} est utilisé par un autre programme. Rien n'a été modifié. Choisissez un autre port dans obsidia.json.", c.port)); }
    if !c.dist.join("index.html").is_file() { return Err(format!("Interface absente : {}", c.dist.display())); } std::fs::create_dir_all(&c.data).map_err(|e| e.to_string())?;
    let me = std::env::current_exe().map_err(|e| e.to_string())?; let exe = me.with_file_name("obsidia-host.exe"); if !exe.is_file() { return Err(format!("Programme absent : {}", exe.display())); } let log = std::fs::File::create(c.data.join("host.log")).map_err(|e| e.to_string())?;
    // DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP, et sortie du groupe de processus du lanceur quand Windows le permet.
    let go = |flags: u32| -> std::io::Result<()> { Command::new(&exe).arg("serve").current_dir(&c.data).stdin(Stdio::null()).stdout(log.try_clone()?).stderr(log.try_clone()?).creation_flags(flags).spawn().map(|_| ()) }; go(0x0100_0208).or_else(|_| go(0x208)).map_err(|e| e.to_string())?;
    for _ in 0..150 { if ours(c.port) { return Ok(Ready { port: c.port, key: key(&c) }); } std::thread::sleep(Duration::from_millis(60)); } Err(format!("L'hôte ne répond pas. Voir {}", c.data.join("host.log").display()))
}
pub fn status() -> String { let c = config(); match call(c.port, "GET", "/api/ws/host", &key(&c), "") { Some((200, v)) => serde_json::to_string_pretty(&v).unwrap_or_default(), _ => format!("Obsidia est arrêté (port {}).", c.port) } }
pub fn stop(force: bool) -> Result<String, String> {
    let c = config(); if !ours(c.port) { return Ok("Obsidia est déjà arrêté.".into()); }
    match call(c.port, "POST", "/api/ws/host/stop", &key(&c), &json!({"force": force}).to_string()) { Some((200, v)) => { for _ in 0..300 { if !ours(c.port) { break; } std::thread::sleep(Duration::from_millis(50)); } Ok(format!("Obsidia est arrêté. Terminaux fermés : {}.", v["sessions"])) } Some((409, _)) => Err("Des terminaux sont encore ouverts. Fermez-les, ou relancez avec --force pour les arrêter.".into()), _ => Err("Arrêt refusé.".into()) }
}
