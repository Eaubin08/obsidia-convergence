//! Lecture seule des journaux de Claude Code, Codex et AGY. Même forme que `backend/workstation/agents.py` (comparée par `parity.py`).
//! Différence voulue : les événements ne restent pas en mémoire. On garde la position des lignes et un bilan tenu au fil de la lecture.
use crate::util::{cut, now, read_json, run, s, secs, Lock};
use regex::Regex;
use serde_json::{json, Map, Value};
use std::{collections::{HashMap, HashSet}, fs, io::{BufRead, BufReader, Read, Seek, SeekFrom}, path::{Path, PathBuf}, sync::{atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed}, Arc, LazyLock, Mutex}, time::Duration};

const MAX_TEXT: usize = 6000;
macro_rules! rx { ($n:ident, $r:expr) => { static $n: LazyLock<Regex> = LazyLock::new(|| Regex::new($r).unwrap()); } }
rx!(SECRETS, concat!(r"(sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{30,}|ya29\.[0-9A-Za-z_-]{20,}", r"|xox[abpr]-[A-Za-z0-9-]{10,}|eyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}|-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|\z))"));
rx!(ASSIGN, r#"(?i)((?:api[_-]?key|secret|passw(?:or)?d|access[_-]?token|refresh[_-]?token|client[_-]?secret|authorization)["']?\s*[:=]\s*["']?(?:bearer\s+)?)([^\s"',;}{]{8,})"#);
rx!(TEST_CMD, r"(?i)\b(pytest|unittest|vitest|jest|playwright test|npm (?:run )?test|pnpm test|yarn test|cargo test|go test|lake (?:build|test)|tsc --noEmit)\b");
rx!(PATCHED, r"(?m)^\*\*\* (?:Update|Add|Delete) File: (.+)$");
rx!(EXIT, r#"(?i)(?:exit[_ ]code"?[:=]?|exited with code)\s*(-?\d+)"#);
rx!(SPACES, r"\s+");
rx!(PARENT, r#""parent_thread_id":\s*"([^"]+)""#);
rx!(FILE_URI, r#"file:[^"',\]\s]+"#);
rx!(SAFE_ID, r"^[A-Za-z0-9_-]{6,90}$");
const FILE_TOOLS: &[&str] = &["Edit", "Write", "MultiEdit", "NotebookEdit", "write_to_file", "replace_file_content", "multi_replace_file_content"];

fn home() -> PathBuf { PathBuf::from(std::env::var("USERPROFILE").unwrap_or_default()) }
pub fn redact(t: &str) -> String { ASSIGN.replace_all(&SECRETS.replace_all(t, "[secret masqué]"), "${1}[masqué]").into_owned() }

/// JSON écrit comme par Python (« , » et « : » suivis d'une espace), pour des textes identiques.
struct Py;
impl serde_json::ser::Formatter for Py {
    fn begin_array_value<W: ?Sized + std::io::Write>(&mut self, w: &mut W, first: bool) -> std::io::Result<()> { if first { Ok(()) } else { w.write_all(b", ") } }
    fn begin_object_key<W: ?Sized + std::io::Write>(&mut self, w: &mut W, first: bool) -> std::io::Result<()> { if first { Ok(()) } else { w.write_all(b", ") } }
    fn begin_object_value<W: ?Sized + std::io::Write>(&mut self, w: &mut W) -> std::io::Result<()> { w.write_all(b": ") }
}
fn dumps(v: &Value) -> String { let mut b = vec![]; let _ = serde::Serialize::serialize(v, &mut serde_json::Serializer::with_formatter(&mut b, Py)); String::from_utf8(b).unwrap_or_default() }
fn truthy(v: Option<&Value>) -> bool { match v { None | Some(Value::Null) => false, Some(Value::Bool(b)) => *b, Some(Value::Number(n)) => n.as_f64() != Some(0.0), Some(Value::String(t)) => !t.is_empty(), Some(Value::Array(a)) => !a.is_empty(), Some(Value::Object(o)) => !o.is_empty() } }
fn text_of(v: Option<&Value>) -> String { match v { None | Some(Value::Null) => String::new(), Some(Value::String(t)) => t.clone(), Some(v) => dumps(v) } }
fn first<'a>(o: &'a Value, keys: &[&str]) -> Option<&'a Value> { keys.iter().map(|k| o.get(k)).find(|v| truthy(*v)).flatten() }
fn clip(t: &str, limit: usize) -> String {
    let t = redact(t); let n = t.chars().count();
    if n <= limit { t } else { format!("{}\n… ({} caractères non affichés)", cut(&t, limit), n - limit) }
}

pub fn ts(v: Option<&Value>) -> Option<f64> {
    match v? { Value::Number(n) => n.as_f64().map(|x| if x > 1e11 { x / 1000.0 } else { x }), Value::String(t) => iso(t), _ => None }
}
fn iso(t: &str) -> Option<f64> {
    let n = |a: usize, b: usize| t.get(a..b)?.parse::<i64>().ok();
    let (y, m, d) = (n(0, 4)?, n(5, 7)?, n(8, 10)?); let (hh, mm, ss) = if t.len() > 10 { (n(11, 13)?, n(14, 16)?, n(17, 19).unwrap_or(0)) } else { (0, 0, 0) };
    let (y2, m2) = if m > 2 { (y, m - 3) } else { (y - 1, m + 9) }; let era = y2.div_euclid(400); let yoe = y2 - era * 400; let doe = yoe * 365 + yoe / 4 - yoe / 100 + (153 * m2 + 2) / 5 + d - 1;
    let mut out = ((era * 146097 + doe - 719468) * 86400 + hh * 3600 + mm * 60 + ss) as f64;
    let mut rest = t.get(19..).unwrap_or("");
    if let Some(f) = rest.strip_prefix('.') { let e = f.find(|c: char| !c.is_ascii_digit()).unwrap_or(f.len()); out += format!("0.{}", &f[..e.min(6)]).parse::<f64>().ok()?; rest = &f[e..]; }
    if rest.starts_with(['+', '-']) { let sign = if rest.starts_with('-') { -1.0 } else { 1.0 }; let h: f64 = rest.get(1..3)?.parse().ok()?; let m: f64 = rest.get(rest.len().max(5) - 2..)?.parse().unwrap_or(0.0); out -= sign * (h * 3600.0 + m * 60.0); }
    Some(out)
}

// -- vers une forme commune ------------------------------------------------------------------------------
type Ev = Map<String, Value>;
fn ev(v: Value) -> Ev { match v { Value::Object(o) => o, _ => Ev::new() } }
fn with(mut a: Ev, b: Value) -> Ev { a.extend(ev(b)); a }
fn tool(name: &str, input: Option<&Value>, call: &str) -> Value {
    let parsed = match input { Some(Value::String(t)) => serde_json::from_str(t).unwrap_or_else(|_| json!({"input": t})), Some(v) => v.clone(), None => json!({}) };
    let data = if parsed.is_object() { parsed } else { json!({}) };
    let command = match first(&data, &["command", "cmd", "CommandLine"]) { Some(Value::Array(a)) => a.iter().map(|x| text_of(Some(x))).collect::<Vec<_>>().join(" "), v => text_of(v) };
    let path = text_of(first(&data, &["file_path", "notebook_path", "path", "TargetFile", "AbsolutePath"]));
    let files: Vec<String> = if !path.is_empty() && FILE_TOOLS.contains(&name) { vec![path.clone()] } else { PATCHED.captures_iter(&text_of(first(&data, &["input", "patch"]))).map(|c| c[1].to_string()).collect() };
    json!({"kind": "tool_call", "tool": name, "call_id": call, "command": clip(&command, 2000), "path": path, "files": files, "skill": if name == "Skill" { text_of(data.get("skill")) } else { String::new() }, "text": clip(&dumps(&data), 3000), "is_test": TEST_CMD.is_match(&command)})
}
fn claude(o: &Value) -> Vec<Ev> {
    let t = s(o, "type"); let base = ev(json!({"at": ts(o.get("timestamp")), "sidechain": truthy(o.get("isSidechain"))}));
    if t == "system" { let text = o.get("content").and_then(Value::as_str).unwrap_or(s(o, "subtype")); return vec![with(base, json!({"kind": "system", "text": clip(text, MAX_TEXT), "duration_ms": o.get("durationMs")}))]; }
    let Some(m) = o.get("message").filter(|m| m.is_object() && ["user", "assistant"].contains(&t)) else { return vec![] };
    let blocks = match m.get("content") { Some(Value::String(c)) => vec![json!({"type": "text", "text": c})], Some(Value::Array(a)) => a.clone(), _ => vec![] };
    let mut out = vec![];
    for b in &blocks {
        match s(b, "type") {
            "text" if !s(b, "text").trim().is_empty() => {
                let origin = o.get("origin").map(|x| s(x, "kind")).unwrap_or("");
                let kind = if t == "assistant" { "assistant" } else if truthy(o.get("isMeta")) || !["", "human", "user"].contains(&origin) { "system" } else { "user" };
                out.push(with(base.clone(), json!({"kind": kind, "text": clip(s(b, "text"), 20000)})));
            }
            "thinking" if !s(b, "thinking").trim().is_empty() => out.push(with(base.clone(), json!({"kind": "thinking", "text": clip(s(b, "thinking"), MAX_TEXT)}))),
            "tool_use" | "server_tool_use" => out.push(with(base.clone(), tool(s(b, "name"), b.get("input"), s(b, "id")))),
            "tool_result" => {
                let text = match b.get("content") { Some(Value::Array(a)) => a.iter().filter(|x| x.is_object()).map(|x| if s(x, "text").is_empty() { format!("[{}]", s(x, "type")) } else { s(x, "text").into() }).collect::<Vec<_>>().join("\n"), v => text_of(v) };
                out.push(with(base.clone(), json!({"kind": "tool_result", "call_id": s(b, "tool_use_id"), "is_error": truthy(b.get("is_error")), "text": clip(&text, MAX_TEXT)})));
            }
            "image" => out.push(with(base.clone(), json!({"kind": "user", "text": "[image jointe]"}))),
            _ => {}
        }
    }
    if t == "assistant" { if let Some(f) = out.first_mut() {
        f.extend(ev(json!({"model": m.get("model"), "usage": m.get("usage").filter(|u| u.is_object()), "message_id": m.get("id")})));
        if truthy(o.get("isApiErrorMessage")) { f.insert("kind".into(), json!("error")); }
    } }
    out
}
fn codex(o: &Value) -> Vec<Ev> {
    let empty = json!({}); let p = o.get("payload").filter(|p| p.is_object()).unwrap_or(&empty); let pt = s(p, "type"); let at = json!(ts(o.get("timestamp")));
    let one = |v: Value| vec![with(ev(json!({"at": at})), v)];
    match (s(o, "type"), pt) {
        ("event_msg", "user_message") => one(json!({"kind": "user", "text": clip(&text_of(p.get("message")), 20000)})),
        ("event_msg", "agent_message") => one(json!({"kind": "assistant", "text": clip(&text_of(p.get("message")), 20000)})),
        ("event_msg", "error" | "stream_error" | "turn_aborted") => one(json!({"kind": "error", "text": clip(&first(p, &["message", "reason", "type"]).map(|v| text_of(Some(v))).unwrap_or_default(), MAX_TEXT)})),
        ("event_msg", "token_count") => one(json!({"kind": "usage", "text": "", "codex_usage": p.get("info"), "rate_limits": p.get("rate_limits")})),
        ("turn_context", _) => one(json!({"kind": "usage", "text": "", "model": p.get("model")})),
        ("response_item", "reasoning") => { let t = p.get("summary").and_then(Value::as_array).map(|a| a.iter().filter(|x| x.is_object()).map(|x| s(x, "text")).collect::<Vec<_>>().join("\n")).unwrap_or_default(); if t.is_empty() { vec![] } else { one(json!({"kind": "thinking", "text": clip(&t, MAX_TEXT)})) } }
        ("response_item", "function_call" | "custom_tool_call" | "local_shell_call" | "web_search_call") => one(tool(if s(p, "name").is_empty() { pt } else { s(p, "name") }, first(p, &["arguments", "input", "action"]), s(p, "call_id"))),
        ("response_item", "function_call_output" | "custom_tool_call_output") => {
            let t = match p.get("output") { Some(Value::String(t)) => t.clone(), v => dumps(v.unwrap_or(&Value::Null)) };
            one(json!({"kind": "tool_result", "call_id": s(p, "call_id"), "is_error": EXIT.captures(&t).is_some_and(|c| &c[1] != "0"), "text": clip(&t, MAX_TEXT)}))
        }
        _ => vec![],
    }
}
fn agy(o: &Value) -> Vec<Ev> {
    let at = json!(ts(o.get("created_at"))); let t = s(o, "type"); let content = || text_of(o.get("content")); let mut out: Vec<Ev> = vec![]; let mut add = |v: Value| out.push(with(ev(json!({"at": at})), v));
    if s(o, "status") == "ERROR" { add(json!({"kind": "error", "text": clip(&first(o, &["error", "content"]).map(|v| text_of(Some(v))).unwrap_or_default(), MAX_TEXT)})); return out; }
    match t {
        "USER_INPUT" => add(json!({"kind": "user", "text": clip(&content(), 20000)})),
        "PLANNER_RESPONSE" => {
            if truthy(o.get("thinking")) { add(json!({"kind": "thinking", "text": clip(&text_of(o.get("thinking")), MAX_TEXT)})); }
            if truthy(o.get("content")) { add(json!({"kind": "assistant", "text": clip(&content(), 20000)})); }
            for c in o.get("tool_calls").and_then(Value::as_array).into_iter().flatten().filter(|c| c.is_object()) { add(tool(if s(c, "name").is_empty() { "outil" } else { s(c, "name") }, first(c, &["args", "arguments", "input"]), s(c, "id"))); }
            if let Some(f) = out.first_mut() { f.extend(ev(json!({"model": o.get("model"), "usage": {"input_tokens": o.get("input_tokens"), "cache_read_input_tokens": o.get("cache_read_tokens"), "output_tokens": o.get("output_tokens")}, "message_id": format!("s{}", text_of(o.get("step_index")))}))); }
        }
        "SYSTEM_MESSAGE" => add(json!({"kind": "system", "text": clip(&content(), MAX_TEXT)})),
        "CHECKPOINT" => {}
        _ if truthy(o.get("content")) => add(json!({"kind": "tool_result", "call_id": "", "is_error": false, "text": clip(&content(), MAX_TEXT)})),
        _ => {}
    }
    out
}
fn parse(t: &str, line: &[u8]) -> Vec<Ev> {
    let Ok(o) = serde_json::from_slice::<Value>(line) else { return vec![] };
    if !o.is_object() { return vec![]; }
    match t { "claude" => claude(&o), "codex" => codex(&o), "agy" => agy(&o), _ => vec![] }
}

// -- fiches ----------------------------------------------------------------------------------------------
fn ends(p: &Path, head: u64, tail: u64) -> std::io::Result<(Vec<Value>, Vec<Value>)> {
    let mut f = fs::File::open(p)?; let size = f.metadata()?.len(); let mut a = vec![]; f.by_ref().take(head).read_to_end(&mut a)?;
    let rows = |b: &[u8]| b.split(|c| *c == b'\n').filter_map(|l| serde_json::from_slice::<Value>(l).ok()).filter(Value::is_object).collect::<Vec<_>>();
    if size <= head { return Ok((rows(&a), vec![])); }
    let end = a.iter().rposition(|c| *c == b'\n').unwrap_or(0); let mut b = vec![];
    if tail > 0 { f.seek(SeekFrom::Start(head.max(size - tail.min(size))))?; f.read_to_end(&mut b)?; }
    let start = b.iter().position(|c| *c == b'\n').unwrap_or(b.len()); Ok((rows(&a[..end]), rows(&b[start..])))
}
fn first_text(e: &[Ev]) -> String { e.iter().filter(|e| e["kind"] == "user").map(|e| e["text"].as_str().unwrap_or("")).find(|t| !t.trim_start().starts_with('<')).map(|t| SPACES.replace_all(t, " ").trim().to_string()).unwrap_or_default() }
fn subs_dir(p: &Path) -> PathBuf { p.with_extension("").join("subagents") }
fn sub_files(p: &Path) -> Vec<PathBuf> { let mut v: Vec<_> = fs::read_dir(subs_dir(p)).into_iter().flatten().flatten().map(|e| e.path()).filter(|p| p.extension().is_some_and(|e| e == "jsonl") && p.file_name().is_some_and(|n| n.to_string_lossy().starts_with("agent-"))).collect(); v.sort(); v }
fn card(t: &str, p: &Path, m: &fs::Metadata) -> Option<Value> {
    let (head, tail) = ends(p, 200_000, 400_000).ok()?; let rows: Vec<&Value> = head.iter().chain(&tail).collect(); let stem = p.file_stem()?.to_string_lossy().into_owned();
    let updated = json!(m.modified().map(secs).unwrap_or(0.0)); let path = p.to_string_lossy();
    if t == "claude" {
        let latest = |k: &str| rows.iter().rev().find(|o| truthy(o.get(k))).map(|o| text_of(o.get(k))).unwrap_or_default();
        let events: Vec<Ev> = head.iter().flat_map(claude).collect(); let obj = first_text(&events);
        let title = [latest("customTitle"), latest("aiTitle"), obj.clone()].into_iter().find(|x| !x.is_empty()).unwrap_or_default();
        let model = rows.iter().rev().filter_map(|o| o.get("message")).map(|m| s(m, "model")).find(|m| !m.is_empty() && *m != "<synthetic>").unwrap_or("");
        return Some(json!({"id": stem, "tool": "claude", "title": cut(&redact(&title), 160), "objective": cut(&obj, 400), "cwd": rows.iter().map(|o| s(o, "cwd")).find(|c| !c.is_empty()).unwrap_or(""), "branch": latest("gitBranch"), "model": model, "version": latest("version"), "permission_mode": latest("permissionMode"),
            "started_at": rows.iter().find_map(|o| ts(o.get("timestamp"))), "updated_at": updated, "subagents": sub_files(p).len(), "size": m.len(), "path": path, "parent_id": ""}));
    }
    let meta = head.iter().find(|o| s(o, "type") == "session_meta").and_then(|o| o.get("payload")).filter(|p| p.is_object())?;
    let events: Vec<Ev> = head.iter().flat_map(codex).collect(); let obj = first_text(&events);
    let parent = meta.get("source").filter(|x| x.is_object()).and_then(|x| PARENT.captures(&dumps(x)).map(|c| c[1].to_string())).unwrap_or_default();
    let model = rows.iter().rev().find(|o| s(o, "type") == "turn_context" && o["payload"].is_object()).map(|o| s(&o["payload"], "model")).unwrap_or("");
    let id = s(meta, "id"); Some(json!({"id": if id.is_empty() { &stem } else { id }, "tool": "codex", "title": cut(&obj, 160), "objective": cut(&obj, 400), "cwd": s(meta, "cwd"), "branch": meta.get("git").map(|g| s(g, "branch")).unwrap_or(""), "model": model, "version": s(meta, "cli_version"),
        "started_at": ts(meta.get("timestamp")), "updated_at": updated, "subagents": 0, "size": m.len(), "path": path, "parent_id": parent}))
}
fn unquote(t: &str) -> String { let b = t.as_bytes(); let mut o = vec![]; let mut i = 0; while i < b.len() { if b[i] == b'%' { if let Some(x) = t.get(i + 1..i + 3).and_then(|h| u8::from_str_radix(h, 16).ok()) { o.push(x); i += 3; continue; } } o.push(b[i]); i += 1; } String::from_utf8_lossy(&o).into_owned() }
fn agy_list() -> Vec<Value> {
    let base = home().join(".gemini").join("antigravity-cli"); let db = base.join("conversation_summaries.db"); if !db.exists() { return vec![]; }
    let read = || -> rusqlite::Result<Vec<Value>> {
        let c = rusqlite::Connection::open_with_flags(&db, rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY | rusqlite::OpenFlags::SQLITE_OPEN_NO_MUTEX)?; c.busy_timeout(Duration::from_secs(2))?;
        let mut q = c.prepare("select conversation_id,title,preview,step_count,last_modified_time,workspace_uris,status,agent_name,parent_conversation_id from conversation_summaries")?;
        let rows = q.query_map([], |r| {
            use rusqlite::types::ValueRef as V;
            let g = |i: usize| -> Value { match r.get_ref(i) { Ok(V::Integer(n)) => json!(n), Ok(V::Real(n)) => json!(n), Ok(V::Text(t)) => json!(String::from_utf8_lossy(t)), _ => Value::Null } }; let t = |i| text_of(Some(&g(i)));
            let (id, title, preview, uris) = (t(0), t(1), t(2), t(5)); let p = base.join("brain").join(&id).join(".system_generated").join("logs").join("transcript.jsonl"); let m = fs::metadata(&p).ok();
            let cwd = FILE_URI.find(&uris).map(|u| { let u = u.as_str().trim_start_matches("file:"); let u = u.strip_prefix("//").map(|r| &r[r.find('/').unwrap_or(0)..]).unwrap_or(u); unquote(u).trim_start_matches('/').replace('/', "\\") }).unwrap_or_default();
            let clean = |x: &str| redact(&SPACES.replace_all(x, " "));
            Ok(json!({"id": id, "tool": "agy", "title": cut(&clean(if title.is_empty() { &preview } else { &title }), 160), "objective": cut(&clean(&preview), 400), "cwd": cwd, "branch": "", "model": "", "version": "", "started_at": null,
                "updated_at": m.as_ref().and_then(|m| m.modified().ok()).map(secs).or_else(|| ts(Some(&g(4)))), "subagents": 0, "steps": g(3), "native_status": g(6), "agent_name": g(7), "size": m.as_ref().map(|m| m.len()).unwrap_or(0), "path": if m.is_some() { p.to_string_lossy().into_owned() } else { String::new() }, "parent_id": t(8)}))
        })?; rows.collect()
    };
    let mut v = read().unwrap_or_default(); count_children(&mut v); v
}
fn count_children(v: &mut [Value]) { let mut n: HashMap<String, u64> = HashMap::new(); for r in v.iter() { if !s(r, "parent_id").is_empty() { *n.entry(s(r, "parent_id").into()).or_default() += 1; } } for r in v.iter_mut() { let c = n.get(s(r, "id")).copied().unwrap_or(0); r["subagents"] = json!(c); } }
fn walk(d: &Path, depth: u8, out: &mut Vec<PathBuf>) { for e in fs::read_dir(d).into_iter().flatten().flatten() { let p = e.path(); if e.file_type().is_ok_and(|t| t.is_dir()) { if depth > 0 { walk(&p, depth - 1, out); } } else if p.extension().is_some_and(|x| x == "jsonl") { out.push(p); } } }

type Stamp = (u64, u64);
#[derive(Default)] struct LiveAgents { at: f64, rows: Option<Vec<Value>>, busy: bool }
#[derive(Default)]
pub struct Logs { cards: Mutex<HashMap<PathBuf, (Stamp, Option<Value>)>>, live: Arc<Mutex<LiveAgents>>, list: Mutex<(f64, Arc<Vec<Value>>)>, open: Mutex<HashMap<PathBuf, Arc<Mutex<Log>>>>, store: Option<PathBuf>, saved: Mutex<f64>, build: Mutex<()> }
/// Fait `n` tâches indépendantes sur quelques fils : la première lecture des journaux est faite de petites lectures dispersées.
fn spread(n: usize, threads: usize, job: impl Fn(usize) + Sync) { let next = AtomicUsize::new(0); std::thread::scope(|s| { for _ in 0..threads.min(n) { s.spawn(|| loop { let i = next.fetch_add(1, Relaxed); if i >= n { break; } job(i); }); } }); }
struct Hunt { rx: regex::bytes::Regex, words: Regex }
/// Accents, casse et retours à la ligne ne comptent pas. Le texte cherché reste une suite de caractères, jamais une expression.
fn hunt(q: &str) -> Option<Hunt> {
    let q = q.trim(); if q.chars().count() < 3 || q.chars().count() > 200 { return None; }
    let make = |raw: bool| { let mut p = String::from("(?i)"); let mut gap = false; for c in q.to_lowercase().chars() { if c.is_whitespace() { if !gap { p.push_str(if raw { r"(?:\s|\\n|\\r|\\t)+" } else { r"\s+" }); } gap = true; continue; } gap = false; if raw { if let Some(x) = match c { 'a' | 'à' | 'â' | 'ä' => Some(r"(?:[aàâä]|\\u00e[024])"), 'e' | 'é' | 'è' | 'ê' | 'ë' => Some(r"(?:[eéèêë]|\\u00e[89ab])"), 'c' | 'ç' => Some(r"(?:[cç]|\\u00e7)"), _ => None } { p.push_str(x); continue; } } p.push_str(match c { 'a' | 'à' | 'â' | 'ä' => "[aàâä]", 'e' | 'é' | 'è' | 'ê' | 'ë' => "[eéèêë]", 'i' | 'î' | 'ï' => "[iîï]", 'o' | 'ô' | 'ö' => "[oôö]", 'u' | 'ù' | 'û' | 'ü' => "[uùûü]", 'c' | 'ç' => "[cç]", '\'' | '’' => "['’]", '"' if raw => r#"\\""#, '\\' if raw => r"\\\\", _ => { p.push_str(&regex::escape(&c.to_string())); continue; } }); } p };
    Some(Hunt { rx: regex::bytes::Regex::new(&make(true)).ok()?, words: Regex::new(&make(false)).ok()? })
}
fn around(t: &str, m: regex::Match) -> String { let a = t[..m.start()].char_indices().rev().take(90).last().map(|x| x.0).unwrap_or(m.start()); let b = t[m.end()..].char_indices().take(150).last().map(|x| m.end() + x.0 + x.1.len_utf8()).unwrap_or(m.end()); format!("{}{}{}", if a > 0 { "… " } else { "" }, SPACES.replace_all(&t[a..b], " ").trim(), if b < t.len() { " …" } else { "" }) }

impl Logs {
    /// Les fiches déjà lues sont gardées d'un démarrage à l'autre, avec la date et la taille du journal : un journal inchangé n'est pas relu.
    pub fn stored(file: PathBuf) -> Self { let mut m = HashMap::new(); if let Value::Object(o) = read_json(&file) { for (k, v) in o { if let (Some(a), Some(b)) = (v[0].as_u64(), v[1].as_u64()) { m.insert(PathBuf::from(k), ((a, b), Some(v[2].clone()).filter(|c| c.is_object()))); } } } Self { cards: Mutex::new(m), store: Some(file), ..Self::default() } }
    fn persist(&self) { let Some(f) = &self.store else { return }; { let mut g = self.saved.get(); if now() - *g < 20.0 { return; } *g = now(); } let v: Map<String, Value> = self.cards.get().iter().map(|(k, (s, c))| (k.to_string_lossy().into_owned(), json!([s.0, s.1, c]))).collect(); let _ = crate::util::write_atomic(f, &serde_json::to_vec(&v).unwrap_or_default()); }
    /// Cherche dans le texte des conversations, sur cette machine, sans index ni copie : les résultats sortent au fil de la lecture, les plus récentes d'abord.
    pub fn content(&self, q: &str, tool: &str, all: bool, stop: &AtomicBool, found: impl Fn(Value) -> bool + Sync) -> Value {
        let Some(h) = hunt(q) else { return json!({"reason": "QUERY_TOO_SHORT", "files": 0, "hits": 0}) }; let cards = self.sessions(); let list: Vec<&Value> = cards.iter().filter(|c| !s(c, "path").is_empty() && (tool.is_empty() || s(c, "tool") == tool)).collect();
        let (hits, files, skipped) = (AtomicUsize::new(0), AtomicUsize::new(0), AtomicUsize::new(0)); let quit = AtomicBool::new(false);
        spread(list.len(), 4, |i| {
            if stop.load(Relaxed) || quit.load(Relaxed) { return; } let c = list[i]; let t = s(c, "tool"); let Ok(f) = fs::File::open(s(c, "path")) else { skipped.fetch_add(1, Relaxed); return }; let mut r = BufReader::with_capacity(1 << 20, f); let (mut line, mut pos, mut mine) = (vec![], 0u64, 0);
            loop {
                line.clear(); let n = match r.read_until(b'\n', &mut line) { Ok(0) | Err(_) => break, Ok(n) => n as u64 }; if stop.load(Relaxed) || quit.load(Relaxed) { return; }
                if h.rx.is_match(&line) { for e in parse(t, &line) { let k = text_of(e.get("kind")); if !(all || ["user", "assistant"].contains(&k.as_str())) { continue; } let x = text_of(e.get("text")); if let Some(m) = h.words.find(&x) { mine += 1; hits.fetch_add(1, Relaxed); if !found(json!({"key": format!("session:{t}:{}", s(c, "id")), "tool": t, "id": c["id"], "title": c["title"], "cwd": c["cwd"], "parent_id": c["parent_id"], "kind": k, "at": e.get("at"), "pos": pos, "excerpt": around(&x, m)})) || hits.load(Relaxed) >= 400 { quit.store(true, Relaxed); return; } } } }
                pos += n; if mine >= 5 { break; }
            }
            files.fetch_add(1, Relaxed);
        });
        json!({"files": files.load(Relaxed), "total": list.len(), "unreadable": skipped.load(Relaxed), "hits": hits.load(Relaxed), "complete": !quit.load(Relaxed) && !stop.load(Relaxed)})
    }
    /// Rang de l'événement écrit à cette position du journal, pour ouvrir la conversation au bon endroit.
    pub fn at(&self, card: &Value, pos: u64) -> Option<u32> { let l = self.log(card, "")?; let g = l.get(); let i = g.index.partition_point(|x| x.0 < pos); g.index.get(i).or(g.index.last()).map(|x| x.1) }
    fn cached(&self, t: &str, p: &Path) -> Option<Value> {
        let m = fs::metadata(p).ok()?; let st = ((m.modified().map(secs).unwrap_or(0.0) * 1e6) as u64, m.len());
        if let Some((a, c)) = self.cards.get().get(p) { if *a == st { return c.clone(); } }
        let c = card(t, p, &m); self.cards.get().insert(p.into(), (st, c.clone())); c
    }
    /// Sessions vivantes selon la commande officielle « claude agents --json ». None : non observable.
    pub fn claude_live(&self) -> Option<Vec<Value>> {
        let mut g = self.live.get(); let first = g.at == 0.0; let rows = g.rows.clone();
        if g.busy || now() - g.at < 30.0 { return rows; }
        g.busy = true; drop(g); let me = self.live.clone();
        let job = move || {
            let r = which::which("claude").ok().and_then(|e| run(&e, &["agents", "--json"], None, Duration::from_secs(180), &[])).filter(|r| r.0 == 0).and_then(|r| serde_json::from_slice::<Value>(&r.1).ok()).and_then(|v| v.as_array().map(|a| a.iter().filter(|x| x.is_object()).cloned().collect()));
            *me.get() = LiveAgents { at: now(), rows: r, busy: false };
        };
        std::thread::spawn(job); if first { None } else { rows }
    }
    pub fn sessions(&self) -> Arc<Vec<Value>> {
        { let g = self.list.get(); if now() - g.0 < 2.5 { return g.1.clone(); } }
        // Deux demandes simultanées au démarrage partagent la même lecture.
        let _b = self.build.get(); { let g = self.list.get(); if now() - g.0 < 2.5 { return g.1.clone(); } }
        let v = Arc::new(self.build()); *self.list.get() = (now(), v.clone()); v
    }
    fn build(&self) -> Vec<Value> {
        let (mut a, mut b) = (vec![], vec![]); let root = home().join(".claude").join("projects");
        for d in fs::read_dir(root).into_iter().flatten().flatten() { walk(&d.path(), 0, &mut a); } walk(&home().join(".codex").join("sessions"), 8, &mut b);
        let keep: HashSet<&PathBuf> = a.iter().chain(&b).collect(); { let mut g = self.cards.get(); g.retain(|k, _| keep.contains(k)); }
        let work: Vec<(&str, &PathBuf)> = a.iter().map(|p| ("claude", p)).chain(b.iter().map(|p| ("codex", p))).collect(); let fresh = AtomicBool::new(false); let stamp = |p: &Path| self.cards.get().get(p).map(|x| x.0); spread(work.len(), 6, |i| { let (t, p) = work[i]; let old = stamp(p); self.cached(t, p); if stamp(p) != old { fresh.store(true, Relaxed); } }); if fresh.load(Relaxed) { self.persist(); }
        let mut cl: Vec<Value> = a.iter().filter_map(|p| self.cached("claude", p)).collect(); let mut cx: Vec<Value> = b.iter().filter_map(|p| self.cached("codex", p)).collect();
        let live = self.claude_live(); let state = |x: &Value| text_of(first(x, &["status", "state"])); let mut known = HashSet::new();
        for c in &mut cl {
            let id = s(c, "id").to_string(); c["live_known"] = json!(live.is_some());
            match live.iter().flatten().find(|x| s(x, "sessionId") == id) {
                Some(x) => { c["live"] = json!(s(x, "kind") != "background" || truthy(x.get("pid"))); c["live_kind"] = x["kind"].clone(); c["live_state"] = json!(state(x)); c["live_id"] = json!(s(x, "id")); c["pid"] = x["pid"].clone(); if s(c, "title").is_empty() { c["title"] = json!(s(x, "name")); } }
                None => c["live"] = json!(false),
            }
            known.insert(id);
        }
        for x in live.iter().flatten() { let id = s(x, "sessionId"); if !id.is_empty() && !known.contains(id) { cl.push(json!({"id": id, "tool": "claude", "title": s(x, "name"), "objective": "", "cwd": s(x, "cwd"), "branch": "", "model": "", "version": "", "started_at": ts(x.get("startedAt")), "updated_at": ts(x.get("startedAt")), "subagents": 0, "size": 0, "path": "", "parent_id": "", "live": truthy(x.get("pid")), "live_known": true, "live_kind": x["kind"], "live_state": state(x), "live_id": s(x, "id"), "pid": x["pid"]})); } }
        count_children(&mut cx); let mut ag = agy_list(); for c in cx.iter_mut().chain(ag.iter_mut()) { c["live"] = Value::Null; c["live_known"] = json!(false); }
        cl.extend(cx); cl.extend(ag); let k = |v: &Value| v["updated_at"].as_f64().unwrap_or(0.0); cl.sort_by(|a, b| k(b).total_cmp(&k(a))); cl
    }
    pub fn find(&self, t: &str, id: &str) -> Option<Value> { if !SAFE_ID.is_match(id) { return None; } self.sessions().iter().find(|c| s(c, "tool") == t && s(c, "id") == id).cloned() }
    fn log(&self, card: &Value, sub: &str) -> Option<Arc<Mutex<Log>>> {
        if s(card, "path").is_empty() { return None; } let mut p = PathBuf::from(s(card, "path"));
        if !sub.is_empty() { if s(card, "tool") != "claude" || !SAFE_ID.is_match(sub) { return None; } p = subs_dir(&p).join(format!("agent-{sub}.jsonl")); }
        if !p.exists() { return None; }
        let l = { let mut g = self.open.get(); if g.len() > 24 && !g.contains_key(&p) { let old = g.iter().min_by(|a, b| a.1.get().used.total_cmp(&b.1.get().used)).map(|x| x.0.clone()); if let Some(k) = old { g.remove(&k); } } g.entry(p.clone()).or_insert_with(|| Arc::new(Mutex::new(Log::new(p, s(card, "tool"))))).clone() };
        let _ = l.get().advance(); Some(l)
    }
    pub fn page(&self, card: &Value, sub: &str, after: i64, before: i64, limit: i64) -> Value {
        let Some(l) = self.log(card, sub) else { return json!({"total": 0, "items": []}) }; let g = l.get(); let n = g.count as i64; let k = limit.clamp(1, 2000);
        let (a, b) = if after >= 0 { (after + 1, after + 1 + k) } else if before >= 0 { (before - k, before) } else { (n - k, n) };
        json!({"total": n, "items": g.range(a.clamp(0, n) as usize, b.clamp(0, n) as usize)})
    }
    pub fn digest(&self, card: &Value, sub: &str) -> Value { match self.log(card, sub) { Some(l) => l.get().digest(), None => Log::new(PathBuf::new(), "").digest() } }
    pub fn subagents(&self, card: &Value) -> Vec<Value> {
        if s(card, "tool") != "claude" { return self.sessions().iter().filter(|c| c["tool"] == card["tool"] && c["parent_id"] == card["id"]).map(|c| { let name = s(c, "agent_name"); json!({"id": c["id"], "title": ([s(c, "title"), name, s(c, "id")].into_iter().find(|x| !x.is_empty())), "type": if name.is_empty() { s(c, "tool") } else { name }, "started_at": c["started_at"], "updated_at": c["updated_at"], "session": true}) }).collect(); }
        if s(card, "path").is_empty() { return vec![]; }
        sub_files(Path::new(s(card, "path"))).iter().map(|p| {
            let meta = read_json(&p.with_extension("meta.json")); let stem = p.file_stem().unwrap_or_default().to_string_lossy().into_owned(); let head = ends(p, 60_000, 0).map(|x| x.0).unwrap_or_default(); let t = cut(&redact(s(&meta, "description")), 160);
            json!({"id": stem.trim_start_matches("agent-"), "title": if t.is_empty() { &stem } else { &t }, "type": s(&meta, "agentType"), "started_at": head.iter().find_map(|o| ts(o.get("timestamp"))), "updated_at": fs::metadata(p).ok().and_then(|m| m.modified().ok()).map(secs), "session": false})
        }).collect()
    }
    /// Relie un terminal lancé ici à la conversation que l'outil vient de créer : même dossier, créée après, et une seule candidate.
    pub fn discover(&self, t: &str, cwd: &str, since: f64, taken: &HashSet<String>) -> Option<String> {
        let n = |p: &str| p.replace('/', "\\").trim_end_matches('\\').to_lowercase(); let all = self.sessions();
        let f: Vec<&str> = all.iter().filter(|c| s(c, "tool") == t && !taken.contains(s(c, "id")) && s(c, "parent_id").is_empty() && !s(c, "cwd").is_empty() && n(s(c, "cwd")) == n(cwd) && c["started_at"].as_f64().or(c["updated_at"].as_f64()).unwrap_or(0.0) >= since - 3.0).map(|c| s(c, "id")).collect();
        if f.len() == 1 { Some(f[0].into()) } else { None }
    }
}

/// Un journal ouvert : positions des lignes utiles et bilan courant. Quelques octets par ligne, quelle que soit la taille du fichier.
struct Log { path: PathBuf, tool: String, pos: u64, count: usize, index: Vec<(u64, u32)>, used: f64, calls: HashMap<String, (String, Option<usize>, bool)>, tools: Map<String, Value>, files: Map<String, Value>, skills: Map<String, Value>, tests: Vec<Value>, errors: u64, last: Map<String, Value>, models: Map<String, Value>, seen: Map<String, Value>, codex: Value, limits: Value }
fn bump(m: &mut Map<String, Value>, k: &str) { let n = m.get(k).and_then(Value::as_u64).unwrap_or(0) + 1; m.insert(k.into(), json!(n)); }
impl Log {
    fn new(path: PathBuf, tool: &str) -> Self { Self { path, tool: tool.into(), pos: 0, count: 0, index: vec![], used: now(), calls: HashMap::new(), tools: Map::new(), files: Map::new(), skills: Map::new(), tests: vec![], errors: 0, last: Map::new(), models: Map::new(), seen: Map::new(), codex: Value::Null, limits: Value::Null } }
    fn advance(&mut self) -> std::io::Result<()> {
        self.used = now(); let mut f = fs::File::open(&self.path)?; let size = f.metadata()?.len();
        if size < self.pos { *self = Self::new(self.path.clone(), &self.tool.clone()); } if size == self.pos { return Ok(()); }
        f.seek(SeekFrom::Start(self.pos))?; let mut r = BufReader::with_capacity(1 << 18, f); let mut line = vec![];
        loop {
            line.clear(); let n = r.read_until(b'\n', &mut line)?; if n == 0 || line.last() != Some(&b'\n') { break; }
            let evs = parse(&self.tool, &line); if !evs.is_empty() { self.index.push((self.pos, self.count as u32)); }
            for e in evs { self.note(e); self.count += 1; } self.pos += n as u64;
        }
        Ok(())
    }
    fn note(&mut self, mut e: Ev) {
        let i = self.count; let get = |e: &Ev, k: &str| e.get(k).cloned().unwrap_or(Value::Null); let kind = text_of(e.get("kind")); let call = text_of(e.get("call_id"));
        if let Some(m) = e.get("model").and_then(Value::as_str).filter(|m| !m.is_empty() && *m != "<synthetic>") { bump(&mut self.models, m); }
        if truthy(e.get("usage")) { let id = text_of(e.get("message_id")); let u = &e["usage"]; let slim = json!([u["input_tokens"], u["cache_read_input_tokens"], u["cache_creation_input_tokens"], u["output_tokens"]]); self.seen.insert(if id.is_empty() { i.to_string() } else { id }, slim); }
        if truthy(e.get("codex_usage")) { self.codex = get(&e, "codex_usage"); } if truthy(e.get("rate_limits")) { self.limits = get(&e, "rate_limits"); }
        if kind == "error" || truthy(e.get("is_error")) { self.errors += 1; }
        if kind == "tool_result" && !call.is_empty() {
            let err = truthy(e.get("is_error"));
            if let Some((tool, test, was)) = self.calls.get_mut(&call) {
                if err != *was { let n = self.tools[tool.as_str()]["errors"].as_i64().unwrap_or(0) + if err { 1 } else { -1 }; self.tools[tool.as_str()]["errors"] = json!(n); *was = err; }
                if let Some(t) = test { let x = text_of(e.get("text")); let n = x.chars().count(); self.tests[*t]["result"] = json!(if err { "ERROR" } else { "RETURNED" }); self.tests[*t]["output"] = json!(x.chars().skip(n.saturating_sub(1500)).collect::<String>()); }
            }
        }
        if kind == "tool_call" {
            let name = text_of(e.get("tool")); let row = self.tools.entry(name.clone()).or_insert_with(|| json!({"calls": 0, "errors": 0})); row["calls"] = json!(row["calls"].as_u64().unwrap_or(0) + 1);
            for f in e.get("files").and_then(Value::as_array).into_iter().flatten() { let k = text_of(Some(f)); let x = self.files.entry(k.clone()).or_insert_with(|| json!({"path": k, "changes": 0, "last_at": null})); x["changes"] = json!(x["changes"].as_u64().unwrap_or(0) + 1); x["last_at"] = get(&e, "at"); }
            let sk = text_of(e.get("skill")); if !sk.is_empty() { bump(&mut self.skills, &sk); }
            let test = truthy(e.get("is_test")).then(|| { self.tests.push(json!({"i": i, "at": get(&e, "at"), "command": get(&e, "command"), "result": "NO_RESULT", "output": ""})); self.tests.len() - 1 });
            if !call.is_empty() { self.calls.insert(call, (name, test, false)); }
        }
        if ["user", "assistant", "tool_call"].contains(&kind.as_str()) && !truthy(e.get("sidechain")) { e.insert("i".into(), json!(i)); self.last.insert(kind, Value::Object(e)); }
    }
    fn range(&self, a: usize, b: usize) -> Vec<Value> {
        if a >= b { return vec![]; } let start = self.index.partition_point(|x| x.1 as usize <= a).saturating_sub(1); let Ok(mut f) = fs::File::open(&self.path) else { return vec![] };
        let mut out = vec![]; if f.seek(SeekFrom::Start(self.index[start].0)).is_err() { return out; } let mut r = BufReader::with_capacity(1 << 17, f.take(self.pos - self.index[start].0)); let (mut n, mut line) = (self.index[start].1 as usize, vec![]);
        while n < b { line.clear(); if r.read_until(b'\n', &mut line).unwrap_or(0) == 0 { break; } for mut e in parse(&self.tool, &line) { if n >= a && n < b { e.insert("i".into(), json!(n)); out.push(Value::Object(e)); } n += 1; } }
        out
    }
    fn usage(&self) -> Value {
        let mut out = json!({"models": self.models, "rate_limits": self.limits, "observable": true}); let null = json!({});
        if truthy(Some(&self.codex)) { let g = |k: &str| self.codex.get(k).filter(|v| v.is_object()).unwrap_or(&null).clone(); let (t, l) = (g("total_token_usage"), g("last_token_usage")); for (k, v) in [("input_tokens", t.get("input_tokens")), ("cache_read_tokens", t.get("cached_input_tokens")), ("output_tokens", t.get("output_tokens")), ("context_tokens", l.get("input_tokens")), ("context_window", self.codex.get("model_context_window"))] { out[k] = json!(v); } return out; }
        if self.seen.is_empty() { return json!({"observable": false, "models": self.models, "rate_limits": self.limits}); }
        let sum = |i: usize| self.seen.values().map(|u| u[i].as_i64().unwrap_or(0)).sum::<i64>(); let l = self.seen.values().last().unwrap();
        for (k, v) in [("input_tokens", sum(0)), ("cache_read_tokens", sum(1)), ("cache_write_tokens", sum(2)), ("output_tokens", sum(3)), ("requests", self.seen.len() as i64), ("context_tokens", (0..3).map(|i| l[i].as_i64().unwrap_or(0)).sum())] { out[k] = json!(v); } out["context_window"] = Value::Null; out
    }
    fn digest(&self) -> Value {
        let mut tools: Vec<Value> = self.tools.iter().map(|(k, v)| json!({"name": k, "calls": v["calls"], "errors": v["errors"]})).collect(); tools.sort_by_key(|t| -t["calls"].as_i64().unwrap_or(0));
        let mut files: Vec<Value> = self.files.values().cloned().collect(); let k = |v: &Value| v["last_at"].as_f64().unwrap_or(0.0); files.sort_by(|a, b| k(b).total_cmp(&k(a))); let l = |k: &str| self.last.get(k).cloned().unwrap_or(Value::Null);
        json!({"tools": tools, "files": files, "tests": self.tests.iter().rev().take(60).collect::<Vec<_>>(), "skills": self.skills.iter().map(|(k, v)| json!({"name": k, "calls": v})).collect::<Vec<_>>(), "errors": self.errors, "last_user": l("user"), "last_assistant": l("assistant"), "last_tool": l("tool_call"), "events": self.count, "usage": self.usage()})
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Write;
    #[test]
    fn secrets_masques() {
        // Valeurs synthétiques fabriquées ici : aucun littéral en forme de clé dans les sources.
        let (jeton, valeur) = (format!("sk-{}", "Z".repeat(24)), "x".repeat(16)); let t = redact(&format!("clé {jeton} et password: \"{valeur}\""));
        assert!(!t.contains(&jeton) && !t.contains(&valeur) && t.contains("[secret masqué]") && t.contains("[masqué]"));
    }
    #[test]
    fn dates() { assert_eq!(iso("1970-01-02T00:00:01.5Z"), Some(86401.5)); assert_eq!(iso("2026-12-22T01:00:00+01:00"), iso("2026-12-22T00:00:00Z")); assert_eq!(iso("n'importe quoi"), None); }
    #[test]
    fn journal_incremental_pagine_et_bilan() {
        let p = std::env::temp_dir().join(format!("obsidia-log-{}.jsonl", crate::util::random_hex(4))); let mut f = fs::File::create(&p).unwrap();
        for i in 0..200 { writeln!(f, "{}", json!({"type": "assistant", "timestamp": "2026-12-22T00:00:00Z", "message": {"id": format!("m{i}"), "model": "x", "usage": {"input_tokens": 2, "output_tokens": 3}, "content": [{"type": "text", "text": format!("message {i}")}, {"type": "tool_use", "id": format!("c{i}"), "name": "Bash", "input": {"command": "cargo test"}}]}})).unwrap(); }
        let logs = Logs::default(); let c = json!({"tool": "claude", "path": p.to_string_lossy()}); let r = logs.page(&c, "", -1, -1, 3); assert_eq!(r["total"], 400); assert_eq!(r["items"][0]["i"], 397); assert_eq!(r["items"][1]["text"], "message 199");
        assert_eq!(logs.page(&c, "", -1, 10, 4)["items"][0]["i"], 6); assert_eq!(logs.page(&c, "", 398, -1, 50)["items"].as_array().unwrap().len(), 1);
        write!(f, "{{\"type\":\"user\",\"message\":").unwrap(); assert_eq!(logs.page(&c, "", -1, -1, 1)["total"], 400); // ligne inachevée ignorée
        writeln!(f, "{}", "{\"content\":[{\"type\":\"tool_result\",\"tool_use_id\":\"c1\",\"is_error\":true,\"content\":\"échec\"}]}}").unwrap();
        let d = logs.digest(&c, ""); assert_eq!((d["events"].as_u64(), d["errors"].as_u64(), d["tools"][0]["errors"].as_i64(), d["usage"]["output_tokens"].as_i64()), (Some(401), Some(1), Some(1), Some(600))); fs::remove_file(p).unwrap();
    }
    #[test]
    fn recherche_dans_le_texte_sans_accents_ni_index() {
        let p = std::env::temp_dir().join(format!("obsidia-cherche-{}.jsonl", crate::util::random_hex(4))); let mut f = fs::File::create(&p).unwrap(); let say = |t: &str, x: &str| json!({"type": t, "timestamp": "2026-12-22T00:00:00Z", "message": {"content": [{"type": "text", "text": x}]}});
        writeln!(f, "{}", say("user", "première ligne")).unwrap(); writeln!(f, "{}", say("assistant", "La « Clé »\nétait\n\nPRÉVUE ici")).unwrap(); writeln!(f, "{}", json!({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "a", "name": "Bash", "input": {"command": "echo prevue"}}]}})).unwrap();
        let logs = Logs::default(); *logs.list.get() = (now() + 1e6, Arc::new(vec![json!({"tool": "claude", "id": "essai-1", "title": "T", "path": p.to_string_lossy()})])); let run = |q: &str, all: bool| { let v = Mutex::new(vec![]); let d = logs.content(q, "", all, &AtomicBool::new(false), |x| { v.get().push(x); true }); (v.into_inner().unwrap(), d) };
        let (v, d) = run("ETAIT prevue", false); assert_eq!((v.len(), d["files"].as_u64(), d["complete"].as_bool()), (1, Some(1), Some(true))); assert!(v[0]["excerpt"].as_str().unwrap().contains("était PRÉVUE")); assert_eq!(logs.at(&json!({"tool": "claude", "path": p.to_string_lossy()}), v[0]["pos"].as_u64().unwrap()), Some(1));
        assert_eq!(run("echo prevue", false).0.len(), 0); assert_eq!(run("echo prevue", true).0.len(), 1); assert_eq!(run("a.b|c(", false).0.len(), 0); assert_eq!(run("ab", false).1["reason"], "QUERY_TOO_SHORT"); fs::remove_file(p).unwrap();
    }
}
