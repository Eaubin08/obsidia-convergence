//! Gestionnaire de sessions. Quatre objets séparés : le processus du terminal (ConPTY), son journal sur disque,
//! sa fiche, et l'affichage — qui n'est qu'un abonné. Fermer l'interface ne touche à aucun processus.
use crate::{sys, util::{cut, fail, now, random_hex, read_json, s, uuid4, write_atomic, Fail, Lock, Res}};
use portable_pty::{native_pty_system, CommandBuilder, MasterPty, PtySize};
use regex::Regex;
use serde_json::{json, Value};
use std::{collections::{HashMap, HashSet}, fs, io::{Read, Seek, SeekFrom, Write}, path::{Path, PathBuf}, sync::{atomic::{AtomicBool, AtomicU64, Ordering::Relaxed}, Arc, LazyLock, Mutex}, time::Duration};
use tokio::sync::{broadcast, Notify};

const REPLAY: usize = 1 << 20; // sortie gardée en mémoire par terminal ; le reste est dans le journal
const JOURNAL: u64 = 64 << 20;
macro_rules! rx { ($n:ident, $r:expr) => { static $n: LazyLock<Regex> = LazyLock::new(|| Regex::new($r).unwrap()); } }
rx!(ASK, r"(?i)(trust (this|the files in this) folder|do you trust|enter to confirm|press enter to continue|do you want to (proceed|allow|make this edit|run)|allow (this )?command|\[y/n\]|\(y/n\)|yes, (proceed|allow))[^\n]*");
rx!(OSC, "\x1b\\][^\x07\x1b]*(\x07|\x1b\\\\)");
rx!(MOVE_X, "\x1b\\[\\d*[CG]");
rx!(MOVE_Y, "\x1b\\[\\d*(;\\d*)?[Hf]");
rx!(CTRL, "\x1b(\\[[0-?]*[ -/]*[@-~]|[@-Z\\\\-_=>78]|\\(.)|[\x00-\x08\x0b-\x1f]");
rx!(NATIVE_ID, r"^[A-Za-z0-9][A-Za-z0-9_-]{5,80}$");
rx!(SSH_DEST, r"^[A-Za-z0-9][A-Za-z0-9._-]*(@[A-Za-z0-9][A-Za-z0-9._-]*)?$");
rx!(MODEL, r"^[A-Za-z0-9][A-Za-z0-9._:/\[\]-]{0,80}$");
rx!(SHIM, r#"(?i)"%(?:~?dp0)%?\\([^"]+\.(?:js|cjs|mjs|exe))""#);

pub fn plain(t: &str) -> String { let t = OSC.replace_all(t, ""); let t = MOVE_X.replace_all(&t, " "); let t = MOVE_Y.replace_all(&t, "\n"); CTRL.replace_all(&t, "").into_owned() }

// -- outils ----------------------------------------------------------------------------------------------
#[derive(Clone)]
pub struct Kind { pub id: String, pub label: String, pub exe: String, pub args: Vec<String>, pub agent: bool, esc: bool, modes: &'static [&'static str], flag: &'static str, resume: &'static [&'static str], pub origin: &'static str, pub path: Option<PathBuf> }
type K = (&'static str, &'static str, &'static str, bool, bool, &'static [&'static str], &'static str, &'static [&'static str]);
const KNOWN: &[K] = &[
    ("claude", "Claude Code", "claude", true, true, &["default", "plan", "acceptEdits"], "--permission-mode", &["--resume"]), ("codex", "Codex", "codex", true, true, &["read-only", "workspace-write"], "--sandbox", &["resume"]), ("agy", "AGY", "agy", true, true, &["plan", "accept-edits"], "--mode", &["--conversation"]),
    ("gemini", "Gemini CLI", "gemini", true, true, &[], "", &[]), ("opencode", "OpenCode", "opencode", true, true, &[], "", &[]), ("hermes", "Hermes", "hermes", true, false, &[], "", &[]), ("ollama", "Ollama", "ollama", true, false, &[], "", &[]),
    ("powershell", "PowerShell", "powershell", false, false, &[], "", &[]), ("cmd", "Invite de commandes", "cmd", false, false, &[], "", &[]), ("gitbash", "Git Bash", "bash", false, false, &[], "", &[]), ("wsl", "WSL", "wsl", false, false, &[], "", &[]), ("python", "Python", "python", false, false, &[], "", &[]), ("ssh", "SSH", "ssh", false, false, &[], "", &[]),
];
/// Outils interactifs proposés seulement s'ils sont trouvés dans le PATH de Windows.
const FOUND: &[(&str, &str, bool)] = &[("pwsh", "PowerShell 7", false), ("aider", "Aider", true), ("goose", "Goose", true), ("qwen", "Qwen Code", true), ("copilot", "GitHub Copilot CLI", true), ("cursor-agent", "Cursor Agent", true), ("amp", "Amp", true), ("crush", "Crush", true), ("kimi", "Kimi CLI", true), ("node", "Node.js", false), ("bun", "Bun", false), ("deno", "Deno", false), ("nu", "Nushell", false), ("sqlite3", "SQLite", false), ("psql", "PostgreSQL", false), ("julia", "Julia", false)];

fn locate(id: &str, exe: &str) -> Option<PathBuf> {
    if id == "gitbash" { return which::which("git").ok().and_then(|g| g.ancestors().map(|a| a.join("bin").join("bash.exe")).find(|p| p.is_file())); }
    which::which(exe).ok()
}
/// Un lanceur npm « .cmd » est ouvert par son vrai programme : les arguments ne repassent pas par l'interpréteur cmd.
fn real(p: &Path) -> (PathBuf, Vec<String>) {
    if p.extension().is_some_and(|e| e.eq_ignore_ascii_case("cmd")) { if let (Ok(t), Some(dir)) = (fs::read_to_string(p), p.parent()) {
        if let Some(target) = SHIM.captures_iter(&t).map(|c| dir.join(&c[1])).filter(|x| x.is_file() && x.file_name().is_none_or(|n| n != "node.exe")).last() {
            if target.extension().is_some_and(|e| e.eq_ignore_ascii_case("exe")) { return (target, vec![]); }
            let node = Some(dir.join("node.exe")).filter(|n| n.is_file()).or_else(|| which::which("node").ok()); if let Some(n) = node { return (n, vec![target.to_string_lossy().into_owned()]); }
        }
    } }
    (p.into(), vec![])
}

impl Kind { pub fn modes(&self) -> &'static [&'static str] { self.modes } pub fn can_resume(&self) -> bool { !self.resume.is_empty() } }

// -- un terminal vivant ----------------------------------------------------------------------------------
#[derive(Clone)]
pub enum Out { Data(Arc<str>), End }
struct Screen { text: String, file: Option<fs::File>, written: u64, tx: broadcast::Sender<Out> }
pub struct Term { pub pid: u32, kind: String, agent: bool, master: Mutex<Option<Box<dyn MasterPty + Send>>>, writer: Mutex<Option<Box<dyn Write + Send>>>, screen: Mutex<Screen>, out_ms: AtomicU64, in_ms: AtomicU64, stopped: AtomicBool, paused: AtomicBool }
impl Term {
    /// Écran déjà produit et suite du flux, sans trou ni doublon.
    pub fn subscribe(&self) -> (String, broadcast::Receiver<Out>) { let g = self.screen.get(); (g.text.clone(), g.tx.subscribe()) }
    fn feed(&self, t: &str) {
        let mut g = self.screen.get(); g.text.push_str(t);
        if g.text.len() > REPLAY + (REPLAY >> 2) { let mut c = g.text.len() - REPLAY; while !g.text.is_char_boundary(c) { c += 1; } if let Some(n) = g.text[c..].find('\n') { c += n + 1; } g.text.drain(..c); }
        g.written += t.len() as u64; if let Some(f) = g.file.as_mut() { let _ = f.write_all(t.as_bytes()); }
        self.out_ms.store((now() * 1000.0) as u64, Relaxed); let _ = g.tx.send(Out::Data(t.into()));
    }
    fn write(&self, t: &str) -> Res<()> { let mut g = self.writer.get(); let w = g.as_mut().ok_or(Fail(409, "SESSION_NOT_RUNNING".into()))?; w.write_all(t.as_bytes()).and_then(|_| w.flush()).map_err(|_| Fail(409, "SESSION_NOT_RUNNING".into())) }
}

pub struct Manager { dir: PathBuf, file: PathBuf, tools: PathBuf, relay: PathBuf, recs: Mutex<HashMap<String, Value>>, live: Mutex<HashMap<String, Arc<Term>>>, kinds: Mutex<(f64, Vec<Kind>)>, reprise: Mutex<()>, pub changed: Notify }
type Me = Arc<Manager>;

impl Manager {
    /// `history` : fiches de sessions d'une version précédente, reprises seulement si ce poste n'en a pas encore.
    pub fn new(data: &Path, relay: PathBuf, history: Value) -> Me {
        // Un lanceur peut transmettre « ignorer Ctrl+C » : on rétablit le comportement normal pour les terminaux ouverts ici.
        unsafe { windows_sys::Win32::System::Console::SetConsoleCtrlHandler(None, 0); }
        let file = data.join("sessions.json"); let src = if file.exists() { read_json(&file) } else { history }; let mut recs = HashMap::new();
        for mut r in src.as_array().cloned().unwrap_or_default() { if s(&r, "id").is_empty() { continue; } if s(&r, "state") == "RUNNING" { r["state"] = json!("INTERRUPTED"); r["end_reason"] = json!("HOST_STOPPED"); if r["ended_at"].is_null() { r["ended_at"] = json!(now()); } } recs.insert(s(&r, "id").to_string(), r); }
        let m = Arc::new(Self { dir: data.join("sessions"), file, tools: data.join("tools.json"), relay, recs: Mutex::new(recs), live: Mutex::default(), kinds: Mutex::default(), reprise: Mutex::default(), changed: Notify::new() }); let _ = fs::create_dir_all(&m.dir); m.save(); m
    }
    fn save(&self) { let mut v: Vec<Value> = self.recs.get().values().cloned().collect(); v.sort_by(|a, b| b["created_at"].as_f64().unwrap_or(0.0).total_cmp(&a["created_at"].as_f64().unwrap_or(0.0))); v.truncate(600); let _ = write_atomic(&self.file, &serde_json::to_vec(&v).unwrap_or_default()); self.changed.notify_waiters(); }
    fn edit(&self, id: &str, f: impl FnOnce(&mut Value)) { if let Some(r) = self.recs.get().get_mut(id) { f(r); } self.save(); }

    pub fn kinds(&self) -> Vec<Kind> {
        { let g = self.kinds.get(); if now() - g.0 < 60.0 { return g.1.clone(); } }
        let mut v: Vec<Kind> = KNOWN.iter().map(|k| Kind { id: k.0.into(), label: k.1.into(), exe: k.2.into(), args: if k.0 == "gitbash" { vec!["--login".into(), "-i".into()] } else { vec![] }, agent: k.3, esc: k.4, modes: k.5, flag: k.6, resume: k.7, origin: "connu", path: locate(k.0, k.2) }).collect();
        let extra = |id: &str, label: &str, exe: &str, agent, origin, path| Kind { id: id.into(), label: label.into(), exe: exe.into(), args: vec![], agent, esc: false, modes: &[], flag: "", resume: &[], origin, path };
        for (e, l, a) in FOUND { if let Ok(p) = which::which(e) { v.push(extra(e, l, e, *a, "découvert", Some(p))); } }
        for t in read_json(&self.tools).as_array().into_iter().flatten() { let mut k = extra(s(t, "id"), s(t, "label"), s(t, "exe"), t["agent"].as_bool().unwrap_or(false), "déclaré", which::which(s(t, "exe")).ok()); k.args = t["args"].as_array().into_iter().flatten().filter_map(Value::as_str).map(String::from).collect(); v.push(k); }
        *self.kinds.get() = (now(), v.clone()); v
    }
    pub fn declare(&self, b: &Value) -> Res<()> {
        let mut v = read_json(&self.tools).as_array().cloned().unwrap_or_default();
        if let Some(id) = b["remove"].as_str() { v.retain(|t| s(t, "id") != id); } else {
            let (label, exe) = (s(b, "label").trim(), s(b, "exe").trim()); if label.is_empty() || exe.is_empty() { return fail(422, "TOOL_NAME_AND_PROGRAM_REQUIRED"); }
            let p = which::which(exe).map_err(|_| Fail(404, "EXECUTABLE_NOT_FOUND".into()))?; if !p.extension().is_some_and(|e| ["exe", "cmd", "bat", "com"].contains(&e.to_string_lossy().to_lowercase().as_str())) { return fail(422, "NOT_A_PROGRAM"); }
            v.push(json!({"id": format!("perso-{}", random_hex(3)), "label": cut(label, 60), "exe": exe, "args": b["args"].as_array().map(|a| a.iter().filter_map(Value::as_str).take(20).collect::<Vec<_>>()).unwrap_or_default(), "agent": b["agent"].as_bool().unwrap_or(false)}));
        }
        write_atomic(&self.tools, &serde_json::to_vec_pretty(&v).unwrap_or_default()).map_err(|_| Fail(500, "NOT_SAVED".into()))?; self.kinds.get().0 = 0.0; Ok(())
    }
    fn kind(&self, id: &str) -> Res<Kind> { self.kinds().into_iter().find(|k| k.id == id).ok_or(Fail(422, "SESSION_KIND_UNKNOWN".into())) }

    fn argv(&self, k: &Kind, b: &Value, r: &mut Value) -> Res<Vec<String>> {
        let g = |n: &str| s(b, n).trim().to_string(); let (resume, attach, model, mode, prompt) = (g("resume"), g("attach"), g("model"), g("mode"), cut(&g("prompt"), 8000)); let id = k.id.as_str(); let mut a = k.args.clone(); let mut put = |v: &[&str]| a.extend(v.iter().map(|x| x.to_string()));
        if !model.is_empty() && !MODEL.is_match(&model) { return fail(422, "MODEL_NAME_INVALID"); } if !mode.is_empty() && !k.modes.contains(&mode.as_str()) { return fail(422, "SESSION_MODE_NOT_SUPPORTED"); }
        for x in [&resume, &attach] { if !x.is_empty() && !NATIVE_ID.is_match(x) { return fail(422, "NATIVE_SESSION_ID_INVALID"); } }
        if !attach.is_empty() { if id != "claude" { return fail(409, "ATTACH_NOT_SUPPORTED_BY_THIS_TOOL"); } r["native_id"] = json!(g("native_id")); r["attached"] = json!(true); put(&["attach", &attach]); return Ok(a); }
        if !resume.is_empty() {
            if k.resume.is_empty() { return fail(409, "RESUME_NOT_SUPPORTED_BY_THIS_TOOL"); } put(k.resume); put(&[&resume]);
            if b["fork"].as_bool().unwrap_or(false) { if id != "claude" { return fail(409, "FORK_NOT_SUPPORTED_HERE"); } put(&["--fork-session"]); } else { r["native_id"] = json!(resume); }
        } else if id == "claude" { let u = uuid4(); put(&["--session-id", &u]); r["native_id"] = json!(u); }
        if id == "claude" { let p = self.hooks(s(r, "id"))?; put(&["--settings", &p.to_string_lossy()]); }
        if !model.is_empty() && ["claude", "codex", "agy", "gemini"].contains(&id) { put(&["--model", &model]); } if !mode.is_empty() && mode != "default" { put(&[k.flag, &mode]); }
        match id {
            "ollama" => { if model.is_empty() { return fail(422, "OLLAMA_MODEL_REQUIRED"); } put(&["run", &model]) }
            "powershell" | "pwsh" => { put(&["-NoLogo"]); if !prompt.is_empty() { put(&["-NoExit", "-Command", &prompt]); } }
            "ssh" => { let d = g("destination"); if !SSH_DEST.is_match(&d) { return fail(422, "SSH_DESTINATION_INVALID"); } put(&[&d]) }
            "claude" | "codex" if !prompt.is_empty() => put(&["--", &prompt]), "agy" if !prompt.is_empty() => put(&["--prompt-interactive", &prompt]), _ => {}
        }
        Ok(a)
    }
    /// Événements officiels de Claude Code recopiés vers un journal. Le relais ne répond rien : il n'autorise et ne refuse rien.
    fn hooks(&self, id: &str) -> Res<PathBuf> {
        let q = |p: &Path| format!("\"{}\"", p.to_string_lossy().replace('\\', "/")); let e = json!([{"hooks": [{"type": "command", "command": format!("{} hook {}", q(&self.relay), q(&self.spool(id))), "timeout": 5}]}]);
        let h: serde_json::Map<String, Value> = ["SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "PostToolUseFailure", "PermissionRequest", "Notification", "SubagentStart", "SubagentStop", "Stop", "SessionEnd"].iter().map(|n| (n.to_string(), e.clone())).collect();
        let p = self.dir.join(format!("{id}.settings.json")); write_atomic(&p, &serde_json::to_vec(&json!({"hooks": h})).unwrap_or_default()).map_err(|_| Fail(500, "NOT_SAVED".into()))?; Ok(p)
    }
    fn spool(&self, id: &str) -> PathBuf { self.dir.join(format!("{id}.events.jsonl")) }
    fn journal(&self, id: &str) -> PathBuf { self.dir.join(format!("{id}.out")) }

    pub fn create(self: &Arc<Self>, b: &Value) -> Res<Value> {
        let k = self.kind(s(b, "kind"))?; let path = k.path.clone().ok_or(Fail(409, "EXECUTABLE_NOT_FOUND".into()))?;
        let cwd = PathBuf::from(if s(b, "cwd").is_empty() { std::env::var("USERPROFILE").unwrap_or_default() } else { s(b, "cwd").to_string() }); if !cwd.is_absolute() || !cwd.is_dir() { return fail(422, "WORKING_DIRECTORY_NOT_FOUND"); }
        // Deux clics rapprochés ne doivent pas ouvrir deux programmes sur la même conversation : une reprise à la fois, du contrôle à l'enregistrement.
        let resume = s(b, "resume"); let _une = (!resume.is_empty()).then(|| self.reprise.get()); if !resume.is_empty() && !b["fork"].as_bool().unwrap_or(false) { let live = self.live.get(); if self.recs.get().values().any(|r| s(r, "native_id") == resume && live.contains_key(s(r, "id"))) { return fail(409, "SESSION_ALREADY_OPEN_HERE"); } }
        let id = random_hex(6); let title = cut(s(b, "title").trim(), 160);
        let mut r = json!({"id": id, "kind": k.id, "agent": k.agent, "label": k.label, "title": if title.is_empty() { &k.label } else { &title }, "project_id": cut(s(b, "project_id"), 200), "mission_id": cut(s(b, "mission_id"), 80), "objective": cut(s(b, "prompt").trim(), 500), "model": s(b, "model"), "mode": s(b, "mode"), "cwd": cwd.to_string_lossy(), "created_at": now(), "ended_at": null, "exit_code": null, "state": "RUNNING", "native_id": "", "resumed_from": resume, "machine": std::env::var("COMPUTERNAME").unwrap_or_default(), "engine": "rust"});
        let args = self.argv(&k, b, &mut r)?; let (exe, mut full) = real(&path); full.extend(args);
        if exe.extension().is_some_and(|e| ["cmd", "bat"].contains(&e.to_string_lossy().to_lowercase().as_str())) && full.iter().any(|a| a.contains(['"', '&', '|', '<', '>', '^', '%', '\n'])) { return fail(422, "TEXT_NOT_SAFE_FOR_THIS_LAUNCHER"); }
        let pair = native_pty_system().openpty(dims(b.get("cols"), b.get("rows"))).map_err(|_| Fail(503, "TERMINAL_COMPONENT_NOT_AVAILABLE".into()))?;
        let mut c = CommandBuilder::new(&exe); c.args(&full); c.cwd(&cwd); for (n, _) in std::env::vars_os() { let u = n.to_string_lossy().to_uppercase(); if ["OBSIDIA_FOUNDER", "OBSIDIA_HOST", "CLAUDECODE", "CLAUDE_CODE_"].iter().any(|p| u.starts_with(p)) { c.env_remove(&n); } } c.env("TERM", "xterm-256color"); c.env("COLORTERM", "truecolor");
        let bad = |e: String| Fail(502, format!("SPAWN_FAILED: {}", cut(&e, 200)));
        let mut child = pair.slave.spawn_command(c).map_err(|e| bad(e.to_string()))?; drop(pair.slave); let mut reader = pair.master.try_clone_reader().map_err(|e| bad(e.to_string()))?; let writer = pair.master.take_writer().map_err(|e| bad(e.to_string()))?;
        let pid = child.process_id().unwrap_or(0); r["pid"] = json!(pid); let t0 = (now() * 1000.0) as u64;
        let term = Arc::new(Term { pid, kind: k.id.clone(), agent: k.agent, master: Mutex::new(Some(pair.master)), writer: Mutex::new(Some(writer)), screen: Mutex::new(Screen { text: String::new(), file: fs::File::create(self.journal(&id)).ok(), written: 0, tx: broadcast::channel(2048).0 }), out_ms: AtomicU64::new(t0), in_ms: AtomicU64::new(0), stopped: AtomicBool::new(false), paused: AtomicBool::new(false) });
        self.recs.get().insert(id.clone(), r); self.live.get().insert(id.clone(), term.clone()); self.save();
        let (t, me, sid) = (term.clone(), self.clone(), id.clone());
        let pump = std::thread::spawn(move || {
            let (mut buf, mut keep, mut asked) = (vec![0u8; 65536], Vec::<u8>::new(), false);
            while let Ok(n) = reader.read(&mut buf) {
                if n == 0 { break; } keep.extend_from_slice(&buf[..n]);
                // Une lettre accentuée peut être coupée entre deux lectures : on garde les octets incomplets.
                let ok = match std::str::from_utf8(&keep) { Ok(_) => keep.len(), Err(e) if e.error_len().is_none() => e.valid_up_to(), Err(_) => keep.len() };
                let mut x = String::from_utf8_lossy(&keep[..ok]).into_owned(); keep.drain(..ok);
                // Au démarrage, ConPTY demande la position du curseur et attend la réponse : l'hôte répond, même sans affichage ouvert.
                if !asked { if let Some(i) = x.find("\x1b[6n") { x.replace_range(i..i + 4, ""); asked = true; let _ = t.write("\x1b[1;1R"); } }
                if !x.is_empty() { t.feed(&x); if t.screen.get().written > JOURNAL { me.rotate(&sid, &t); } }
            }
        });
        let (me, sid) = (self.clone(), id.clone());
        std::thread::spawn(move || {
            let code = child.wait().map(|c| c.exit_code() as i32).unwrap_or(-1); std::thread::sleep(Duration::from_millis(120)); term.writer.get().take(); let m = term.master.get().take(); drop(m); let _ = pump.join();
            let state = if term.stopped.load(Relaxed) { "STOPPED" } else if code == 0 { "COMPLETED" } else { "FAILED" };
            if let Some(r) = me.recs.get().get_mut(&sid) { r["ended_at"] = json!(now()); r["exit_code"] = json!(code); r["state"] = json!(state); }
            me.live.get().remove(&sid); let _ = term.screen.get().tx.send(Out::End); me.save();
        });
        self.describe(&id)
    }
    fn rotate(&self, id: &str, t: &Term) { let mut g = t.screen.get(); g.file = None; let p = self.journal(id); let _ = fs::rename(&p, p.with_extension("out.1")); g.file = fs::File::create(&p).ok(); g.written = 0; }

    // -- lecture -----------------------------------------------------------------------------------------
    pub fn get(&self, id: &str) -> Option<Arc<Term>> { self.live.get().get(id).cloned() }
    fn need(&self, id: &str) -> Res<Arc<Term>> { self.get(id).ok_or(Fail(409, "SESSION_NOT_RUNNING".into())) }
    pub fn has(&self, id: &str) -> bool { self.recs.get().contains_key(id) }
    pub fn tail(&self, id: &str) -> String { let Ok(mut f) = fs::File::open(self.journal(id)) else { return String::new() }; let n = f.metadata().map(|m| m.len()).unwrap_or(0); let _ = f.seek(SeekFrom::Start(n.saturating_sub(REPLAY as u64))); let mut b = vec![]; let _ = f.read_to_end(&mut b); String::from_utf8_lossy(&b).into_owned() }
    /// Page de l'historique complet, en texte lisible, à reculons depuis `before` (octets).
    pub fn history(&self, id: &str, before: Option<u64>) -> Res<Value> {
        if !self.has(id) { return fail(404, "SESSION_NOT_FOUND"); } let Ok(mut f) = fs::File::open(self.journal(id)) else { return Ok(json!({"total": 0, "from": 0, "text": ""})) };
        let n = f.metadata().map(|m| m.len()).unwrap_or(0); let end = before.unwrap_or(n).min(n); let from = end.saturating_sub(200_000); let _ = f.seek(SeekFrom::Start(from)); let mut b = vec![]; let _ = f.take(end - from).read_to_end(&mut b);
        Ok(json!({"total": n, "from": from, "text": crate::logs::redact(&plain(&String::from_utf8_lossy(&b)))}))
    }
    /// Recherche dans les journaux des terminaux ouverts ici. Limitée en temps ; l'arrêt anticipé est signalé.
    pub fn find(&self, id: &str, q: &str) -> Value {
        let q = q.trim().to_lowercase(); if q.chars().count() < 2 { return json!({"items": [], "complete": true}); } let end = now() + 4.0; let mut out = vec![]; let mut complete = true;
        let mut ids: Vec<(f64, String, String)> = self.recs.get().values().filter(|r| id.is_empty() || s(r, "id") == id).map(|r| (r["created_at"].as_f64().unwrap_or(0.0), s(r, "id").into(), s(r, "title").into())).collect(); ids.sort_by(|a, b| b.0.total_cmp(&a.0));
        'all: for (_, i, title) in ids { let Ok(f) = fs::File::open(self.journal(&i)) else { continue }; let mut r = std::io::BufReader::new(f); let (mut l, mut n) = (vec![], 0u64); loop { l.clear(); match std::io::BufRead::read_until(&mut r, b'\n', &mut l) { Ok(0) | Err(_) => break, _ => {} } n += 1; if out.len() >= 200 || now() > end { complete = false; break 'all; } let t = plain(&String::from_utf8_lossy(&l)); if t.to_lowercase().contains(&q) { out.push(json!({"id": i, "title": title, "line": n, "text": cut(crate::logs::redact(t.trim()).as_str(), 300)})); } } }
        json!({"items": out, "complete": complete})
    }
    pub fn events(&self, id: &str, limit: usize) -> Vec<Value> {
        let Ok(mut f) = fs::File::open(self.spool(id)) else { return vec![] }; let n = f.metadata().map(|m| m.len()).unwrap_or(0); let from = n.saturating_sub(limit as u64 * 700); let _ = f.seek(SeekFrom::Start(from)); let mut b = vec![]; let _ = f.read_to_end(&mut b);
        let v: Vec<Value> = b.split(|c| *c == b'\n').skip((from > 0) as usize).filter_map(|l| serde_json::from_slice(l).ok()).collect(); v[v.len().saturating_sub(limit)..].to_vec()
    }
    fn activity(&self, id: &str, t: Option<&Arc<Term>>) -> Value {
        let a = |x: &str, b: &str, w: Value| json!({"activity": x, "basis": b, "waiting": w}); let Some(t) = t else { return a("ENDED", "process", Value::Null) }; if t.paused.load(Relaxed) { return a("PAUSED", "process", Value::Null); }
        let (o, i) = (t.out_ms.load(Relaxed) as f64 / 1000.0, t.in_ms.load(Relaxed) as f64 / 1000.0); let quiet = now() - o; let ev = if t.kind == "claude" { self.events(id, 60) } else { vec![] }; let name = |e: &Value| s(e, "hook_event_name").to_string();
        if let Some(last) = ev.last() {
            for e in ev.iter().rev() {
                let n = name(e); if n == "PermissionRequest" || n == "Notification" && ["permission_prompt", "elicitation_dialog"].contains(&s(e, "notification_type")) { if e["at"].as_f64().unwrap_or(0.0) >= i { return a("WAITING", "hook", json!({"kind": "PERMISSION", "at": e["at"], "tool": s(e, "tool_name"), "subject": s(e, "subject"), "message": s(e, "message")})); } break; }
                if ["PostToolUse", "PostToolUseFailure", "UserPromptSubmit", "Stop", "SessionStart"].contains(&n.as_str()) { break; }
            }
            let n = name(last); if n == "SessionStart" { return a("IDLE", "hook", Value::Null); } if n == "Stop" || n == "Notification" && s(last, "notification_type") == "idle_prompt" { return a("IDLE", "hook", json!({"kind": "MESSAGE", "at": last["at"]})); }
            return a("WORKING", "hook", Value::Null);
        }
        if t.agent && quiet > 1.5 && o >= i { let r = { let g = t.screen.get(); let mut c = g.text.len().saturating_sub(6000); while !g.text.is_char_boundary(c) { c += 1; } g.text[c..].to_string() }; if let Some(m) = ASK.find(&plain(&r)) { return a("WAITING", "screen", json!({"kind": "PERMISSION", "at": o, "tool": "", "subject": "", "message": cut(&m.as_str().split_whitespace().collect::<Vec<_>>().join(" "), 200)})); } }
        a(if quiet < 4.0 { "WORKING" } else { "QUIET" }, "output", Value::Null)
    }
    pub fn describe(&self, id: &str) -> Res<Value> {
        let mut r = self.recs.get().get(id).cloned().ok_or(Fail(404, "SESSION_NOT_FOUND".into()))?; let t = self.get(id); let alive = t.is_some(); let paused = t.as_ref().is_some_and(|t| t.paused.load(Relaxed)); let kind = s(&r, "kind").to_string(); let native = !s(&r, "native_id").is_empty(); let resume = KNOWN.iter().any(|k| k.0 == kind && !k.7.is_empty());
        r["alive"] = json!(alive); r["origin"] = json!("OBSIDIA"); r["last_output_at"] = t.as_ref().map(|t| json!(t.out_ms.load(Relaxed) as f64 / 1000.0)).unwrap_or(r["ended_at"].clone()); if let Value::Object(a) = self.activity(id, t.as_ref()) { for (k, v) in a { r[k] = v; } }
        r["can"] = json!({"type": alive, "interrupt": alive, "pause": alive && !paused, "resume_process": alive && paused, "stop": alive, "resume": !alive && native && resume, "handoff": native && resume, "attach_file": alive && r["agent"] == true && kind != "ollama"}); Ok(r)
    }
    pub fn list(&self) -> Vec<Value> { let mut v: Vec<(f64, String)> = self.recs.get().values().map(|r| (r["created_at"].as_f64().unwrap_or(0.0), s(r, "id").into())).collect(); v.sort_by(|a, b| b.0.total_cmp(&a.0)); v.iter().filter_map(|x| self.describe(&x.1).ok()).collect() }
    pub fn running(&self) -> usize { self.live.get().len() }
    /// Sessions vivantes, plus celles terminées depuis peu : c'est tout ce que l'enveloppe affiche en continu.
    pub fn recent(&self) -> Vec<Value> { let ids: Vec<String> = self.recs.get().values().filter(|r| r["hidden"] != true).filter(|r| r["ended_at"].is_null() || now() - r["ended_at"].as_f64().unwrap_or(0.0) < 900.0).map(|r| s(r, "id").into()).collect(); let mut v: Vec<Value> = ids.iter().filter_map(|i| self.describe(i).ok()).collect(); v.sort_by(|a, b| b["created_at"].as_f64().unwrap_or(0.0).total_cmp(&a["created_at"].as_f64().unwrap_or(0.0))); v }

    // -- actions -----------------------------------------------------------------------------------------
    pub fn write(&self, id: &str, t: &str) -> Res<()> { let x = self.need(id)?; x.in_ms.store((now() * 1000.0) as u64, Relaxed); x.write(t) }
    pub fn resize(&self, id: &str, c: Option<&Value>, r: Option<&Value>) -> Res<()> { if let Some(m) = self.need(id)?.master.get().as_ref() { let _ = m.resize(dims(c, r)); } Ok(()) }
    pub fn interrupt(&self, id: &str) -> Res<()> { let k = self.need(id)?.kind.clone(); let esc = self.kind(&k).map(|k| k.esc).unwrap_or(false); self.write(id, if esc { "\x1b" } else { "\x03" }) }
    pub fn pause(&self, id: &str, on: bool) -> Res<()> { let t = self.need(id)?; for p in sys::tree(t.pid, &sys::snapshot()) { sys::suspend(p, on); } t.paused.store(on, Relaxed); self.changed.notify_waiters(); Ok(()) }
    /// Arrête uniquement l'arbre de processus créé par cette session.
    pub fn stop(&self, id: &str) -> Res<()> {
        let t = self.need(id)?; t.stopped.store(true, Relaxed); if t.paused.load(Relaxed) { self.pause(id, false)?; }
        for p in sys::tree(t.pid, &sys::snapshot()).into_iter().rev() { sys::terminate(p); } let end = now() + 8.0; while self.get(id).is_some() && now() < end { std::thread::sleep(Duration::from_millis(30)); } Ok(())
    }
    pub fn rename(&self, id: &str, b: &Value) -> Res<Value> { if !self.has(id) { return fail(404, "SESSION_NOT_FOUND"); } self.edit(id, |r| for (k, n) in [("title", 160), ("project_id", 200), ("mission_id", 80)] { if let Some(v) = b.get(k) { r[k] = json!(cut(v.as_str().unwrap_or("").trim(), n)); } }); self.describe(id) }
    /// Retire une entrée terminée des listes. Son journal reste sur le disque, et l'entrée peut être rétablie.
    pub fn forget(&self, id: &str, on: bool) -> Res<Value> { if !self.has(id) { return fail(404, "SESSION_NOT_FOUND"); } if self.get(id).is_some() { return fail(409, "SESSION_STILL_RUNNING"); } self.edit(id, |r| r["hidden"] = json!(on)); self.describe(id) }
    pub fn link(&self, logs: &crate::logs::Logs) {
        let open: Vec<Value> = { let l = self.live.get(); self.recs.get().values().filter(|r| l.contains_key(s(r, "id")) && s(r, "native_id").is_empty() && ["codex", "agy"].contains(&s(r, "kind")) && now() - r["created_at"].as_f64().unwrap_or(0.0) < 3600.0).cloned().collect() }; if open.is_empty() { return; }
        let taken: HashSet<String> = self.recs.get().values().map(|r| s(r, "native_id").to_string()).collect(); for r in open { if let Some(n) = logs.discover(s(&r, "kind"), s(&r, "cwd"), r["created_at"].as_f64().unwrap_or(0.0), &taken) { self.edit(s(&r, "id"), |x| x["native_id"] = json!(n)); } }
    }
    /// Rend la conversation à une vraie fenêtre de terminal : le processus intégré est d'abord arrêté, jamais dupliqué.
    pub fn handoff(&self, id: &str) -> Res<Value> {
        let d = self.describe(id)?; if d["can"]["handoff"] != true { return fail(409, "HANDOFF_REQUIRES_NATIVE_SESSION_ID"); } let k = self.kind(s(&d, "kind"))?; let (exe, mut a) = real(&k.path.clone().ok_or(Fail(409, "EXECUTABLE_NOT_FOUND".into()))?); if d["alive"] == true { self.stop(id)?; if self.get(id).is_some() { return fail(409, "SESSION_STILL_RUNNING"); } }
        a.extend(k.resume.iter().map(|x| x.to_string())); a.push(s(&d, "native_id").into()); use std::os::windows::process::CommandExt; let c = std::process::Command::new(exe).args(a).current_dir(s(&d, "cwd")).creation_flags(0x10).spawn().map_err(|e| Fail(502, format!("SPAWN_FAILED: {}", e.kind())))?;
        self.edit(id, |r| { r["state"] = json!("HANDED_OFF"); r["external_pid"] = json!(c.id()); }); self.describe(id)
    }
    pub fn close_all(&self) { let ids: Vec<String> = self.live.get().keys().cloned().collect(); for i in ids { let _ = self.stop(&i); } }
}
fn dims(c: Option<&Value>, r: Option<&Value>) -> PtySize { let g = |v: Option<&Value>, d: u64| v.and_then(Value::as_u64).filter(|n| *n > 0).unwrap_or(d); PtySize { cols: g(c, 120).clamp(20, 500) as u16, rows: g(r, 32).clamp(5, 200) as u16, pixel_width: 0, pixel_height: 0 } }

/// Sous-commande `hook` : recopie un événement reçu sur l'entrée standard. Aucune sortie, code 0.
pub fn hook(spool: &str) {
    let mut b = vec![]; let _ = std::io::stdin().read_to_end(&mut b); let Ok(e) = serde_json::from_slice::<Value>(&b) else { return }; let mut k = json!({});
    for n in ["hook_event_name", "session_id", "tool_name", "tool_use_id", "notification_type", "message", "agent_id", "agent_type", "source", "reason"] { if e.get(n).is_some_and(|v| !v.is_null() && v != "") { k[n] = e[n].clone(); } }
    let i = &e["tool_input"]; k["at"] = json!(now()); k["subject"] = json!(cut(["file_path", "command", "description"].iter().map(|n| s(i, n)).find(|v| !v.is_empty()).unwrap_or(""), 300));
    if let Ok(mut f) = fs::OpenOptions::new().create(true).append(true).open(spool) { let _ = f.write_all(format!("{k}\n").as_bytes()); }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn lab() -> (Me, PathBuf) { let d = std::env::temp_dir().join(format!("obsidia-term-{}", random_hex(4))); fs::create_dir_all(&d).unwrap(); (Manager::new(&d, PathBuf::from("hôte.exe"), Value::Null), d) }
    fn until(f: impl Fn() -> bool) -> bool { let end = now() + 20.0; while now() < end { if f() { return true; } std::thread::sleep(Duration::from_millis(40)); } false }
    #[test]
    fn terminal_reel_dossier_accents_arret_et_historique() {
        let (m, d) = lab(); let r = m.create(&json!({"kind": "cmd", "cwd": d.to_string_lossy()})).unwrap(); let id = s(&r, "id").to_string(); let t = m.get(&id).unwrap();
        m.write(&id, "echo %CD% & echo marqueur-42\r").unwrap(); let name = d.file_name().unwrap().to_string_lossy().into_owned();
        assert!(until(|| { let x = plain(&t.subscribe().0); x.matches("marqueur-42").count() >= 2 && x.contains(&name) }), "{}", plain(&t.subscribe().0));
        assert_eq!(m.describe(&id).unwrap()["alive"], true); m.stop(&id).unwrap(); let e = m.describe(&id).unwrap(); assert_eq!((e["alive"].clone(), s(&e, "state")), (json!(false), "STOPPED")); assert!(!sys::alive(t.pid));
        assert!(!m.find(&id, "marqueur-42")["items"].as_array().unwrap().is_empty()); let again = Manager::new(&d, PathBuf::new(), Value::Null); assert!(again.has(&id) && again.tail(&id).contains("marqueur-42")); let _ = fs::remove_dir_all(d);
    }
    #[test]
    fn lancements_invalides_refuses() {
        let (m, d) = lab(); let e = |b: Value| m.create(&b).unwrap_err().1; assert_eq!(e(json!({"kind": "inconnu"})), "SESSION_KIND_UNKNOWN"); assert_eq!(e(json!({"kind": "cmd", "cwd": "Z:\\absent"})), "WORKING_DIRECTORY_NOT_FOUND"); assert_eq!(e(json!({"kind": "cmd", "mode": "bypassPermissions"})), "SESSION_MODE_NOT_SUPPORTED"); assert_eq!(e(json!({"kind": "cmd", "model": "a b;c"})), "MODEL_NAME_INVALID"); assert_eq!(m.running(), 0);
        assert!(m.declare(&json!({"label": "x", "exe": "programme-absent-xyz"})).is_err()); m.declare(&json!({"label": "Mon outil", "exe": "cmd"})).unwrap(); assert!(m.kinds().iter().any(|k| k.origin == "déclaré" && k.path.is_some())); let _ = fs::remove_dir_all(d);
    }
    #[test]
    fn retirer_ne_touche_que_l_entree_terminee_choisie() {
        let (m, d) = lab(); let new = || s(&m.create(&json!({"kind": "cmd", "cwd": d.to_string_lossy()})).unwrap(), "id").to_string(); let (a, b) = (new(), new()); assert_eq!(m.forget(&a, true).unwrap_err().1, "SESSION_STILL_RUNNING"); m.stop(&a).unwrap();
        assert_eq!(m.forget(&a, true).unwrap()["hidden"], true); assert_eq!(m.describe(&b).unwrap()["alive"], true); assert!(!m.recent().iter().any(|r| s(r, "id") == a) && m.recent().iter().any(|r| s(r, "id") == b)); assert!(m.has(&a) && d.join("sessions").join(format!("{a}.out")).exists());
        assert_eq!(m.forget(&a, false).unwrap()["hidden"], false); assert_eq!(m.forget("absent", true).unwrap_err().1, "SESSION_NOT_FOUND"); m.stop(&b).unwrap(); let _ = fs::remove_dir_all(d);
    }
    #[test]
    fn question_reconnue_a_l_ecran() { assert!(ASK.is_match(&plain("\x1b[2J\x1b[3;1HDo you\x1b[1Ctrust\x1b[1Cthis folder?"))); }
}
