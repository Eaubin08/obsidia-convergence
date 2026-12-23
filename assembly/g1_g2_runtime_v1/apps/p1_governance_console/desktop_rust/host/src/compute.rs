//! Accès au moteur de calcul `obsidia-compute`, toujours dans un processus séparé et limité dans le temps : une panne de pilote graphique n'atteint pas les terminaux.
use serde_json::{json, Value};
use std::{io::{Read, Write}, os::windows::process::CommandExt, path::Path, process::{Command, Stdio}, sync::Mutex, time::{Duration, Instant}};
static ONE: Mutex<()> = Mutex::new(());
pub fn ask(data: &Path, ops: &[&str], secs: u64) -> Result<Vec<Value>, String> {
    let _one = ONE.lock().unwrap_or_else(|e| e.into_inner()); let exe = std::env::current_exe().unwrap_or_default().with_file_name("obsidia-compute.exe"); if !exe.is_file() { return Err("COMPUTE_NOT_INSTALLED".into()); }
    // CREATE_NO_WINDOW | BELOW_NORMAL_PRIORITY_CLASS : une mesure ne doit pas gêner le travail en cours.
    let mut c = Command::new(exe).env("OBSIDIA_COMPUTE_PROFILE", data.join("compute.json")).stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::null()).creation_flags(0x0800_4000).spawn().map_err(|e| e.to_string())?;
    if let Some(mut i) = c.stdin.take() { for o in ops { let _ = writeln!(i, "{}", json!({"op": o})); } }
    let mut o = c.stdout.take().unwrap(); let read = std::thread::spawn(move || { let mut s = String::new(); let _ = o.read_to_string(&mut s); s }); let end = Instant::now() + Duration::from_secs(secs);
    loop { match c.try_wait() { Ok(Some(_)) => break, Ok(None) if Instant::now() < end => std::thread::sleep(Duration::from_millis(40)), _ => { let _ = c.kill(); let _ = c.wait(); return Err("COMPUTE_TIMEOUT".into()); } } }
    let v: Vec<Value> = read.join().unwrap_or_default().lines().filter_map(|l| serde_json::from_str(l).ok()).collect(); if v.len() != ops.len() { return Err("COMPUTE_STOPPED".into()); }
    v.into_iter().map(|r| if r["ok"] == true { Ok(r["result"].clone()) } else { Err(r["error"].as_str().unwrap_or("COMPUTE_FAILED").to_string()) }).collect()
}
