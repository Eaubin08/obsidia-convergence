//! Processus et mesures de la machine. Un seul appel Windows pour tous les processus, sans ouvrir chacun d'eux.
use crate::util::{now, Lock};
use serde_json::{json, Value};
use std::{collections::HashMap, sync::Mutex, time::Duration};
use windows_sys::Win32::{Foundation::{CloseHandle, FILETIME, HANDLE}, System::{Performance::*, SystemInformation::{GlobalMemoryStatusEx, MEMORYSTATUSEX}, Threading::*}};

#[link(name = "ntdll")]
unsafe extern "system" {
    fn NtQuerySystemInformation(class: u32, buf: *mut u8, len: u32, need: *mut u32) -> i32;
    fn NtSuspendProcess(h: HANDLE) -> i32;
    fn NtResumeProcess(h: HANDLE) -> i32;
    fn NtQueryInformationProcess(h: HANDLE, class: u32, out: *mut u8, len: u32, need: *mut u32) -> i32;
}
#[link(name = "iphlpapi")]
unsafe extern "system" { fn GetExtendedTcpTable(t: *mut u8, len: *mut u32, order: i32, af: u32, class: u32, r: u32) -> u32; }
/// Programme qui écoute sur ce port local, d'après Windows et non d'après sa réponse.
pub fn ecoute(port: u16) -> Option<u32> {
    let mut n = 0u32; unsafe { GetExtendedTcpTable(std::ptr::null_mut(), &mut n, 0, 2, 3, 0) }; let mut b = vec![0u8; n as usize + 4096]; n = b.len() as u32;
    // SAFETY : le tampon a la taille annoncée ; les lignes font 24 octets et sont lues dans ses bornes.
    if unsafe { GetExtendedTcpTable(b.as_mut_ptr(), &mut n, 0, 2, 3, 0) } != 0 { return None; } let w = |o: usize| u32::from_le_bytes(b[o..o + 4].try_into().unwrap());
    (0..w(0) as usize).map(|i| 4 + i * 24).find(|o| u16::from_be_bytes([b[o + 8], b[o + 9]]) == port).map(|o| w(o + 20))
}
/// Fichier exécutable d'un programme.
pub fn image(pid: u32) -> Option<String> { with(pid, PROCESS_QUERY_LIMITED_INFORMATION, |h| { let mut b = [0u16; 2048]; let mut n = b.len() as u32; (unsafe { QueryFullProcessImageNameW(h, 0, b.as_mut_ptr(), &mut n) } != 0).then(|| String::from_utf16_lossy(&b[..n as usize])) }).flatten() }
#[link(name = "kernel32")]
unsafe extern "system" { fn ReadProcessMemory(h: HANDLE, at: *const u8, out: *mut u8, len: usize, done: *mut usize) -> i32; }
/// Dossier et commande d'un programme du même utilisateur, lus dans ses paramètres de lancement. None : Windows ne le permet pas.
pub fn place_of(pid: u32) -> Option<(String, String)> {
    with(pid, PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, |h| {
        // SAFETY : chaque lecture vise un tampon local de la taille demandée ; une adresse invalide fait seulement échouer l'appel.
        let read = |at: usize, len: usize| -> Option<Vec<u8>> { let mut b = vec![0u8; len]; let mut n = 0; (at != 0 && unsafe { ReadProcessMemory(h, at as *const u8, b.as_mut_ptr(), len, &mut n) } != 0 && n == len).then_some(b) };
        let word = |b: &[u8], o: usize| usize::from_le_bytes(b[o..o + 8].try_into().unwrap()); let text = |b: &[u8], o: usize| -> Option<String> { let n = (u16::from_le_bytes([b[o], b[o + 1]]) as usize).min(8192) & !1; let x = read(word(b, o + 8), n)?; Some(String::from_utf16_lossy(&x.chunks_exact(2).map(|c| u16::from_le_bytes([c[0], c[1]])).collect::<Vec<_>>())) };
        let mut i = [0u8; 48]; let mut n = 0; if unsafe { NtQueryInformationProcess(h, 0, i.as_mut_ptr(), 48, &mut n) } != 0 { return None; }
        let p = read(word(&read(word(&i, 8) + 0x20, 8)?, 0), 0x80)?; Some((text(&p, 0x38)?, text(&p, 0x70).unwrap_or_default()))
    }).flatten()
}
#[derive(Clone)]
pub struct Proc { pub ppid: u32, pub name: String, pub cpu: f64, pub mem: u64, pub created: i64 }

pub fn snapshot() -> HashMap<u32, Proc> {
    let mut buf: Vec<u64> = vec![0; 1 << 17]; let mut need = 0u32;
    loop {
        let r = unsafe { NtQuerySystemInformation(5, buf.as_mut_ptr().cast(), (buf.len() * 8) as u32, &mut need) };
        if r as u32 == 0xC000_0004 { buf = vec![0; need as usize / 8 + (1 << 14)]; continue; }
        if r != 0 { return HashMap::new(); } break;
    }
    let base = buf.as_ptr() as *const u8; let size = buf.len() * 8; let mut off = 0; let mut out = HashMap::new();
    // SAFETY : décalages de SYSTEM_PROCESS_INFORMATION (64 bits), bornés par la taille du tampon.
    while off + 256 <= size { unsafe {
        let q = |o: usize| base.add(off + o).cast::<i64>().read_unaligned(); let len = base.add(off + 56).cast::<u16>().read_unaligned() as usize; let ptr = q(64) as usize;
        let name = if ptr >= base as usize && ptr + len <= base as usize + size { String::from_utf16_lossy(std::slice::from_raw_parts(ptr as *const u16, len / 2)) } else { String::new() };
        out.insert(q(80) as u32, Proc { ppid: q(88) as u32, name, cpu: (q(40) + q(48)) as f64 / 1e7, mem: q(144) as u64, created: q(32) });
        let next = base.add(off).cast::<u32>().read_unaligned() as usize; if next == 0 { break; } off += next;
    } }
    out
}
/// Arbre d'un processus. Un numéro réutilisé par Windows est écarté : un enfant ne peut pas être plus ancien que son parent.
pub fn tree(root: u32, all: &HashMap<u32, Proc>) -> Vec<u32> {
    let mut v = if all.contains_key(&root) { vec![root] } else { return vec![] }; let mut i = 0;
    while i < v.len() { let p = v[i]; let born = all[&p].created; for (k, x) in all { if x.ppid == p && *k != p && x.created >= born && !v.contains(k) { v.push(*k); } } i += 1; }
    v
}
fn with<T>(pid: u32, rights: u32, f: impl FnOnce(HANDLE) -> T) -> Option<T> { unsafe { let h = OpenProcess(rights, 0, pid); if h.is_null() { return None; } let r = f(h); CloseHandle(h); Some(r) } }
pub fn terminate(pid: u32) { with(pid, PROCESS_TERMINATE, |h| unsafe { TerminateProcess(h, 1) }); }
pub fn suspend(pid: u32, on: bool) { with(pid, PROCESS_SUSPEND_RESUME, |h| unsafe { if on { NtSuspendProcess(h) } else { NtResumeProcess(h) } }); }
pub fn alive(pid: u32) -> bool { with(pid, PROCESS_QUERY_LIMITED_INFORMATION, |h| unsafe { let mut c = 0; GetExitCodeProcess(h, &mut c) != 0 && c == 259 }).unwrap_or(false) }
fn threads() -> f64 { std::thread::available_parallelism().map(|n| n.get()).unwrap_or(1) as f64 }
fn r1(x: f64) -> f64 { (x * 10.0).round() / 10.0 }

pub fn resources(root: u32) -> Value {
    let a = snapshot(); std::thread::sleep(Duration::from_millis(250)); let b = snapshot(); let t = tree(root, &b); if t.is_empty() { return json!({"observable": false, "reason": "PROCESS_NOT_READABLE"}); }
    let rows: Vec<Value> = t.iter().map(|p| { let x = &b[p]; let old = a.get(p).map(|o| o.cpu).unwrap_or(x.cpu); json!({"pid": p, "name": x.name, "cpu_percent": r1((x.cpu - old).max(0.0) / 0.25 / threads() * 100.0), "memory_bytes": x.mem}) }).collect();
    json!({"observable": true, "cpu_percent": r1(rows.iter().filter_map(|r| r["cpu_percent"].as_f64()).sum()), "memory_bytes": rows.iter().filter_map(|r| r["memory_bytes"].as_u64()).sum::<u64>(), "processes": rows})
}
pub fn processes(limit: usize) -> Value {
    let a = snapshot(); let t = now(); std::thread::sleep(Duration::from_millis(500)); let b = snapshot(); let dt = (now() - t).max(0.05);
    let mut v: Vec<Value> = b.iter().filter(|x| *x.0 != 0).map(|(k, x)| json!({"pid": k, "ppid": x.ppid, "name": x.name, "cpu_percent": a.get(k).map(|o| r1((x.cpu - o.cpu).max(0.0) / dt / threads() * 100.0)), "memory_bytes": x.mem, "started_at": if x.created > 0 { Some(x.created as f64 / 1e7 - 11_644_473_600.0) } else { None }})).collect();
    let k = |v: &Value| (v["cpu_percent"].as_f64().unwrap_or(0.0), v["memory_bytes"].as_f64().unwrap_or(0.0)); v.sort_by(|a, b| k(b).partial_cmp(&k(a)).unwrap()); let n = v.len(); v.truncate(limit); json!({"total": n, "items": v})
}

struct Gpu { query: PDH_HQUERY, counter: PDH_HCOUNTER, at: f64, value: Option<f64>, failed: bool }
unsafe impl Send for Gpu {}
static GPU: Mutex<Gpu> = Mutex::new(Gpu { query: std::ptr::null_mut(), counter: std::ptr::null_mut(), at: 0.0, value: None, failed: false });
static CPU: Mutex<(f64, u64, u64, Option<f64>)> = Mutex::new((0.0, 0, 0, None));

fn gpu() -> Value {
    let mut g = GPU.get();
    if !g.failed && now() - g.at > 1.5 { unsafe {
        if g.query.is_null() { let p: Vec<u16> = "\\GPU Engine(*)\\Utilization Percentage\0".encode_utf16().collect(); let (mut q, mut c) = (std::ptr::null_mut(), std::ptr::null_mut()); if PdhOpenQueryW(std::ptr::null(), 0, &mut q) != 0 || PdhAddEnglishCounterW(q, p.as_ptr(), 0, &mut c) != 0 { g.failed = true; } g.query = q; g.counter = c; }
        if !g.failed && PdhCollectQueryData(g.query) == 0 {
            let (mut size, mut n) = (0u32, 0u32); PdhGetFormattedCounterArrayW(g.counter, PDH_FMT_DOUBLE, &mut size, &mut n, std::ptr::null_mut());
            if size > 0 { let mut b = vec![0u64; size as usize / 8 + 1]; if PdhGetFormattedCounterArrayW(g.counter, PDH_FMT_DOUBLE, &mut size, &mut n, b.as_mut_ptr().cast()) == 0 {
                let mut per: HashMap<String, f64> = HashMap::new();
                for x in std::slice::from_raw_parts(b.as_ptr() as *const PDH_FMT_COUNTERVALUE_ITEM_W, n as usize) { let mut l = 0; while *x.szName.add(l) != 0 { l += 1; } let name = String::from_utf16_lossy(std::slice::from_raw_parts(x.szName, l)); let e = name.splitn(3, '_').nth(2).unwrap_or("").to_string(); if x.FmtValue.CStatus <= 1 { *per.entry(e).or_default() += x.FmtValue.Anonymous.doubleValue; } }
                g.value = Some(r1(per.values().cloned().fold(0.0, f64::max).min(100.0)));
            } }
        }
        g.at = now();
    } }
    json!({"observable": g.value.is_some(), "percent": g.value})
}
pub fn telemetry() -> Value {
    let f = |t: &FILETIME| (t.dwHighDateTime as u64) << 32 | t.dwLowDateTime as u64;
    let cpu = { let mut c = CPU.get(); if now() - c.0 > 0.9 { unsafe { let (mut i, mut k, mut u) = (std::mem::zeroed(), std::mem::zeroed(), std::mem::zeroed()); if GetSystemTimes(&mut i, &mut k, &mut u) != 0 { let (idle, total) = (f(&i), f(&k) + f(&u)); if c.1 > 0 && total > c.1 { c.3 = Some(r1(100.0 * (1.0 - (idle - c.2) as f64 / (total - c.1) as f64)).clamp(0.0, 100.0)); } c.1 = total; c.2 = idle; } } c.0 = now(); } c.3 };
    let m = unsafe { let mut m: MEMORYSTATUSEX = std::mem::zeroed(); m.dwLength = size_of::<MEMORYSTATUSEX>() as u32; GlobalMemoryStatusEx(&mut m); m }; let used = m.ullTotalPhys - m.ullAvailPhys;
    json!({"at": now(), "cpu_percent": cpu, "memory": {"percent": r1(used as f64 / m.ullTotalPhys.max(1) as f64 * 100.0), "used": used, "total": m.ullTotalPhys}, "gpu": gpu()})
}
