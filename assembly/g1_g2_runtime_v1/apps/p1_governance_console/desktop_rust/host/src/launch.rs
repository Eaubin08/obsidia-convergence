//! Emplacements, premier démarrage et lancement détaché. Commun à l'hôte et à l'application de bureau.
use crate::util::{now, read_json, write_atomic};
use serde_json::{json, Value};
use std::{io::{Read, Write}, net::TcpStream, path::{Path, PathBuf}, time::Duration};

pub struct Config { pub root: PathBuf, pub python: PathBuf, pub dist: PathBuf, pub data: PathBuf, pub db: PathBuf, pub key: PathBuf, pub port: u16, pub socle: Option<PathBuf>, pub commit: Option<String> }
pub struct Ready { pub port: u16, pub key: String }

/// Ordre : variables d'environnement, fichier `obsidia.json` à côté du programme, puis dossier de la console retrouvé en remontant.
pub fn config() -> Config {
    let exe = std::env::current_exe().unwrap_or_default(); let here = exe.parent().map(Path::to_path_buf).unwrap_or_default(); let f = read_json(&here.join("obsidia.json"));
    let get = |e: &str, k: &str| std::env::var(e).ok().or_else(|| f[k].as_str().map(String::from)).filter(|x| !x.is_empty()).map(|x| { let p = PathBuf::from(&x); if p.is_absolute() { p } else { here.join(p) } });
    let root = get("OBSIDIA_HOST_ROOT", "racine").or_else(|| here.ancestors().find(|a| a.join("backend").join("server.py").is_file()).map(Path::to_path_buf)).unwrap_or(here.clone());
    let data = get("OBSIDIA_HOST_DATA", "donnees").unwrap_or_else(|| PathBuf::from(std::env::var("LOCALAPPDATA").unwrap_or_default()).join("ObsidiaUiR03"));
    let python = get("OBSIDIA_HOST_PYTHON", "python").unwrap_or_else(|| root.join(".venv").join("Scripts").join("python.exe")); let port = std::env::var("OBSIDIA_HOST_PORT").ok().and_then(|p| p.parse().ok()).or(f["port"].as_u64().map(|p| p as u16)).unwrap_or(8440);
    Config { dist: get("OBSIDIA_HOST_DIST", "interface").unwrap_or_else(|| root.join("frontend_product").join("dist")), key: data.join("founder_access.local"), db: data.join("registry.db"), root, python, data, port, socle: get("OBSIDIA_HOST_SOCLE", "socle"), commit: std::env::var("OBSIDIA_HOST_SOCLE_COMMIT").ok().or_else(|| f["socle_commit"].as_str().map(String::from)).filter(|x| !x.is_empty()) }
}
/// Reprise du registre de R02 par copie, une seule fois. L'original est ouvert en lecture seule et n'est jamais modifié.
pub fn first_run(c: &Config) {
    let Ok(old) = std::env::var("OBSIDIA_HOST_IMPORT").map(PathBuf::from) else { return }; if c.db.exists() || !old.is_file() { return; }
    if let Ok(k) = rusqlite::Connection::open_with_flags(&old, rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY) { let r = k.execute("VACUUM INTO ?1", [c.db.to_string_lossy()]); if let Err(e) = r { eprintln!("Registre précédent non repris : {e}"); let _ = std::fs::remove_file(&c.db); } }
}
pub fn register(c: &Config) { let _ = write_atomic(&c.data.join("host.json"), json!({"pid": std::process::id(), "port": c.port, "started_at": now(), "version": env!("CARGO_PKG_VERSION")}).to_string().as_bytes()); }

fn call(port: u16, method: &str, path: &str, key: &str, body: &str) -> Option<(u16, Value)> {
    let mut t = TcpStream::connect_timeout(&([127, 0, 0, 1], port).into(), Duration::from_millis(400)).ok()?; t.set_read_timeout(Some(Duration::from_secs(120))).ok()?;
    write!(t, "{method} {path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nConnection: close\r\nContent-Type: application/json\r\nX-Obsidia-Environment: FOUNDER\r\nX-Obsidia-Founder-Key: {key}\r\nContent-Length: {}\r\n\r\n{body}", body.len()).ok()?;
    let mut b = String::new(); t.read_to_string(&mut b).ok()?; let (h, b) = b.split_once("\r\n\r\n")?; Some((h.split(' ').nth(1)?.parse().ok()?, serde_json::from_str(b).unwrap_or(Value::Null)))
}
fn ours(port: u16) -> bool { call(port, "GET", "/api/host/health", "", "").is_some_and(|r| r.1["app"] == "obsidia-host") }
fn key(c: &Config) -> String { std::fs::read_to_string(&c.key).unwrap_or_default().trim().to_string() }

/// Aucun héritage de canal : sinon l'hôte garderait ouverte la sortie du lanceur, qui attendrait sans fin.
fn spawn_detached(exe: &Path, dir: &Path) -> std::io::Result<u32> {
    use windows_sys::Win32::{Foundation::CloseHandle, System::Threading::{CreateProcessW, PROCESS_INFORMATION, STARTUPINFOW}};
    let w = |s: String| -> Vec<u16> { s.encode_utf16().chain([0]).collect() }; let (app, cwd) = (w(exe.display().to_string()), w(dir.display().to_string()));
    let go = |flags: u32| -> std::io::Result<u32> { let mut line = w(format!("\"{}\" serve --detached", exe.display())); let mut si: STARTUPINFOW = unsafe { std::mem::zeroed() }; si.cb = std::mem::size_of::<STARTUPINFOW>() as u32; let mut pi: PROCESS_INFORMATION = unsafe { std::mem::zeroed() };
        if unsafe { CreateProcessW(app.as_ptr(), line.as_mut_ptr(), std::ptr::null(), std::ptr::null(), 0, flags, std::ptr::null(), cwd.as_ptr(), &si, &mut pi) } == 0 { return Err(std::io::Error::last_os_error()); } unsafe { CloseHandle(pi.hThread); CloseHandle(pi.hProcess); } Ok(pi.dwProcessId) };
    // DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP, et sortie du groupe de processus du lanceur quand Windows le permet.
    go(0x0100_0208).or_else(|_| go(0x208))
}
/// L'hôte détaché n'a pas de console : ses messages vont dans `host.log`.
pub fn log_to_file(c: &Config) {
    use {std::os::windows::io::IntoRawHandle, windows_sys::Win32::System::Console::{SetStdHandle, STD_ERROR_HANDLE, STD_OUTPUT_HANDLE}};
    if let Ok(f) = std::fs::File::create(c.data.join("host.log")) { let h = f.into_raw_handle(); unsafe { SetStdHandle(STD_OUTPUT_HANDLE, h as _); SetStdHandle(STD_ERROR_HANDLE, h as _); } }
}
/// Assure que l'hôte tourne, détaché : il survit à la fermeture de la fenêtre qui l'a demandé.
pub fn ensure() -> Result<Ready, String> {
    let c = config(); if ours(c.port) { return Ok(Ready { port: c.port, key: key(&c) }); } if TcpStream::connect_timeout(&([127, 0, 0, 1], c.port).into(), Duration::from_millis(300)).is_ok() { return Err(format!("Le port {} est utilisé par un autre programme. Rien n'a été modifié. Choisissez un autre port dans obsidia.json.", c.port)); }
    if !c.dist.join("index.html").is_file() { return Err(format!("Interface absente : {}", c.dist.display())); } std::fs::create_dir_all(&c.data).map_err(|e| e.to_string())?;
    let me = std::env::current_exe().map_err(|e| e.to_string())?; let exe = me.with_file_name("obsidia-host.exe"); if !exe.is_file() { return Err(format!("Programme absent : {}", exe.display())); }
    let pid = spawn_detached(&exe, &c.data).map_err(|e| e.to_string())?; let mut left = 25;
    // Machine chargée : on attend tant que le programme vit, jusqu'à cinq minutes. S'il s'arrête, on le dit vite.
    let end = std::time::Instant::now() + Duration::from_secs(300);
    while left > 0 && std::time::Instant::now() < end { if ours(c.port) { return Ok(Ready { port: c.port, key: key(&c) }); } if !crate::sys::alive(pid) { left -= 1; } std::thread::sleep(Duration::from_millis(60)); } Err(format!("L'hôte ne répond pas. Voir {}", c.data.join("host.log").display()))
}
pub fn status() -> String { let c = config(); match call(c.port, "GET", "/api/ws/host", &key(&c), "") { Some((200, v)) => serde_json::to_string_pretty(&v).unwrap_or_default(), _ => format!("Obsidia est arrêté (port {}).", c.port) } }
pub fn stop(force: bool) -> Result<String, String> {
    let c = config(); if !ours(c.port) { return Ok("Obsidia est déjà arrêté.".into()); }
    match call(c.port, "POST", "/api/ws/host/stop", &key(&c), &json!({"force": force}).to_string()) { Some((200, v)) => { for _ in 0..2400 { if !ours(c.port) { break; } std::thread::sleep(Duration::from_millis(50)); } Ok(format!("Obsidia est arrêté. Terminaux fermés : {}.", v["sessions"])) } Some((409, _)) => Err("Des terminaux sont encore ouverts. Fermez-les, ou relancez avec --force pour les arrêter.".into()), _ => Err("Arrêt refusé.".into()) }
}
