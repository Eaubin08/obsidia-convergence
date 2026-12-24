//! Cartographie : familles, projets et chantiers connus, et leur rapprochement avec ce qui est relevé sur la machine.
//! Le registre est compris dans le programme. Un rattachement dit toujours le fait qui le fonde ; sans fait, il n'y en a pas.
use crate::{organisation::{norm, View}, sys, util::{cut, fail, now, read_json, s, write_atomic, Fail, Res}};
use regex::Regex;
use serde_json::{json, Value};
use std::{collections::{HashMap, HashSet}, path::{Path, PathBuf}, sync::LazyLock};

pub static DATA: LazyLock<Value> = LazyLock::new(|| serde_json::from_str(include_str!("cartographie.json")).unwrap_or_default());
fn arr<'a>(v: &'a Value, k: &str) -> impl Iterator<Item = &'a Value> { v[k].as_array().into_iter().flatten() }
fn texts<'a>(v: &'a Value, k: &str) -> impl Iterator<Item = &'a str> { arr(v, k).filter_map(Value::as_str) }
pub fn project(id: &str) -> Option<&'static Value> { arr(&DATA, "projects").find(|p| s(p, "id") == id) }
fn family(id: &str) -> &'static str { arr(&DATA, "families").find(|f| s(f, "id") == id).map(|f| s(f, "name")).unwrap_or("") }
/// Nom court du dépôt distant s'il fait partie du relevé GitHub du fondateur ; les clones de dépôts tiers sont tenus à part.
pub fn ours(remote: &str) -> Option<&'static str> { let b = remote.rsplit('/').next().unwrap_or(""); DATA["github"].as_object()?.keys().find(|k| k.eq_ignore_ascii_case(b)).map(String::as_str) }
/// Le motif trouvé le plus loin dans le chemin est le plus précis.
fn deep<'a>(path: &str, items: impl Iterator<Item = &'a Value>) -> Option<(&'a Value, &'a str)> { let p = format!("{path}\\"); items.flat_map(|x| texts(x, "paths").filter_map(|m| p.rfind(m).map(|i| (i + m.len(), x, m))).collect::<Vec<_>>()).max_by_key(|x| x.0).map(|x| (x.1, x.2)) }
fn branch_of<'a>(repo: &str, branch: &str, items: impl Iterator<Item = &'a Value>) -> Vec<(&'a Value, String)> { let b = branch.to_lowercase(); if b.is_empty() || b == "head" || repo.is_empty() { return vec![]; } items.filter_map(|x| x["branches"][repo].as_array()?.iter().filter_map(Value::as_str).find(|m| b.contains(m)).map(|m| (x, m.to_string()))).collect() }
/// Un nom cité dans un titre ne prouve rien : le rattachement est proposé, jamais confirmé.
fn cited(text: &str) -> Option<(&'static Value, &'static str)> {
    static WORDS: LazyLock<Vec<(&'static Value, &'static str, Regex)>> = LazyLock::new(|| arr(&DATA, "projects").flat_map(|p| texts(p, "alias").map(move |a| (p, a, Regex::new(&format!(r"(?i)(^|[^\p{{L}}\p{{N}}]){}{}", regex::escape(a), if a.chars().count() < 5 && !a.ends_with('-') && a != "UI-R" { r"($|[^\p{L}\p{N}])" } else { "" })).unwrap()))).collect());
    if text.trim().is_empty() { return None; } WORDS.iter().filter(|x| x.2.is_match(text)).max_by_key(|x| x.1.chars().count()).map(|x| (x.0, x.1))
}
fn tag(p: &Value, basis: &str, ev: String) -> Value { json!({"id": p["id"], "name": p["name"], "family": p["family"], "family_name": family(s(p, "family")), "basis": basis, "evidence": ev, "sure": basis != "CITATION"}) }

/// Projets et chantiers d'un emplacement : dossier précis, puis branche, puis dépôt, puis simple contenant.
pub fn place(path: &str, remote: &str, branch: &str, text: &str) -> (Vec<Value>, Vec<Value>) {
    let n = norm(path); let repo = ours(remote).unwrap_or(""); let mut out: Vec<Value> = vec![]; let put = |out: &mut Vec<Value>, p: &Value, b: &str, ev: String| if !out.iter().any(|x| x["id"] == p["id"]) { out.push(tag(p, b, ev)); };
    let at = if n.is_empty() { None } else { deep(&n, arr(&DATA, "projects")) }; let own = arr(&DATA, "projects").find(|p| !repo.is_empty() && texts(p, "repos").any(|r| r == repo)); let weak = |p: &Value| p["weak"] == true;
    if let Some((p, m)) = at.filter(|x| !weak(x.0)) { put(&mut out, p, "DOSSIER", format!("Dossier « {} »", m.trim_matches('\\'))); }
    for (p, _) in branch_of(repo, branch, arr(&DATA, "projects")) { put(&mut out, p, "BRANCHE", format!("Branche {branch}")); }
    if let Some(p) = own { if !weak(p) || out.is_empty() { put(&mut out, p, "DEPOT", format!("Dépôt {repo}")); } }
    if out.is_empty() { if let Some((p, m)) = at { put(&mut out, p, "DOSSIER", format!("Dossier « {} »", m.trim_matches('\\'))); } }
    if out.is_empty() { if let Some((p, a)) = cited(text) { put(&mut out, p, "CITATION", format!("Son titre cite « {a} »")); } }
    let mut works: Vec<Value> = vec![]; let mut add = |x: &Value, ev: String| if !works.iter().any(|y| y["id"] == x["id"]) { works.push(json!({"id": x["id"], "name": x["name"], "project": x["project"], "evidence": ev})); };
    if !n.is_empty() { if let Some((x, m)) = deep(&n, arr(&DATA, "works")) { add(x, format!("Dossier « {} »", m.trim_matches('\\'))); } } for (x, _) in branch_of(repo, branch, arr(&DATA, "works")) { add(x, format!("Branche {branch}")); }
    (out, works)
}

/// Dossiers de premier niveau reconnus par leur nom, qu'ils soient ou non des dépôts.
pub fn folders() -> Vec<String> {
    let h = PathBuf::from(std::env::var("USERPROFILE").unwrap_or_default()); let mut v = vec![]; let list = |d: PathBuf| std::fs::read_dir(d).into_iter().flatten().flatten().filter(|e| e.file_type().is_ok_and(|t| t.is_dir())).map(|e| e.path()).collect::<Vec<_>>();
    let re = h.join("Desktop").join("OBSIDIA_REORGANISATION"); let mut all: Vec<PathBuf> = [h.clone(), h.join("Desktop"), h.join("Downloads"), h.join("Documents"), re.clone()].into_iter().flat_map(list).collect(); for d in ["EDUCATION", "STUDIO"] { all.extend(list(re.join(d))); }
    for d in all { let p = d.to_string_lossy().into_owned(); let n = norm(&p); if arr(&DATA, "projects").flat_map(|x| texts(x, "paths")).any(|m| format!("{n}\\").ends_with(&format!("{}\\", m.trim_end_matches('\\'))) || n.rsplit('\\').next().is_some_and(|b| format!("\\{b}").starts_with(m))) { v.push(p); } } v
}

// -- programmes ouverts hors d'Obsidia ---------------------------------------------------------------------
const AGENTS: &[&str] = &["claude", "codex", "agy", "gemini", "opencode", "hermes", "qwen", "aider", "goose", "crush", "amp", "copilot", "cursor-agent", "kimi"]; const SHELLS: &[&str] = &["powershell", "pwsh", "cmd", "wsl"]; const WINDOWS: &[&str] = &["windowsterminal", "explorer", "conhost", "openconsole", "wezterm-gui", "alacritty", "code"];
fn stem(n: &str) -> String { n.to_lowercase().trim_end_matches(".exe").to_string() }
/// Ce que Windows laisse voir : outil, dossier de lancement, conversation nommée dans la commande. La commande elle-même n'est jamais rendue.
pub fn outside() -> Vec<Value> {
    static ID: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"(?:--conversation|--resume|--session-id|\bresume)[= ]+\x22?([A-Za-z0-9][A-Za-z0-9_-]{7,80})").unwrap()); static NODE: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"(?i)[\\/](gemini|qwen|opencode|codex|copilot|kimi)[a-z-]*[\\/ .]").unwrap());
    let all = sys::snapshot(); let mut tool: HashMap<u32, String> = HashMap::new(); let mut cmd: HashMap<u32, String> = HashMap::new();
    for (pid, p) in &all { let n = stem(&p.name); if AGENTS.contains(&n.as_str()) || SHELLS.contains(&n.as_str()) { tool.insert(*pid, n); } else if n == "node" { if let Some((_, c)) = sys::place_of(*pid) { if let Some(m) = NODE.captures(&c) { tool.insert(*pid, m[1].to_lowercase()); cmd.insert(*pid, c); } } } }
    let up = |pid: u32| -> Vec<u32> { let mut v = vec![]; let mut c = pid; while let Some(p) = all.get(&c) { let Some(q) = all.get(&p.ppid) else { break }; if q.created > p.created || v.contains(&p.ppid) || v.len() > 12 { break; } v.push(p.ppid); c = p.ppid; } v }; let is_agent = |t: &str| AGENTS.contains(&t);
    let chains: HashMap<u32, Vec<u32>> = tool.keys().map(|p| (*p, up(*p))).collect(); let hosting: HashSet<u32> = chains.iter().filter(|(p, _)| is_agent(&tool[*p])).flat_map(|(_, c)| c.iter().copied()).collect(); let mut out = vec![];
    for (pid, t) in &tool {
        let c = &chains[pid]; let agent = is_agent(t); if c.iter().any(|x| all.get(x).is_some_and(|p| stem(&p.name).starts_with("obsidia"))) || c.iter().any(|x| tool.get(x).is_some_and(|y| is_agent(y) || !agent && y == t)) { continue; }
        let first = c.first().and_then(|x| all.get(x)).map(|p| stem(&p.name)).unwrap_or_default(); if !agent && (hosting.contains(pid) || !WINDOWS.contains(&first.as_str())) { continue; }
        let seen = sys::place_of(*pid); let line = cmd.get(pid).cloned().or(seen.as_ref().map(|x| x.1.clone())).unwrap_or_default(); let server = line.contains("app-server") || line.contains("mcp-server"); let started = all[pid].created as f64 / 1e7 - 11_644_473_600.0;
        out.push(json!({"pid": pid, "tool": t, "agent": agent, "started_at": started, "cwd": seen.map(|x| x.0.trim_end_matches('\\').to_string()).unwrap_or_default(), "session": ID.captures(&line).map(|m| m[1].to_string()).unwrap_or_default(), "service": server, "window": c.iter().filter_map(|x| all.get(x)).map(|p| p.name.clone()).find(|n| WINDOWS.contains(&stem(n).as_str())).unwrap_or_default()}));
    }
    out.sort_by_key(|x| x["pid"].as_u64()); out
}

// -- vue d'ensemble ------------------------------------------------------------------------------------------
const DAY: f64 = 86400.0;
/// État lisible d'un projet ou d'un chantier. Une modification Git récente ne devient jamais un agent au travail.
fn life(agents: &[&Value], git: f64) -> Value {
    let has = |e: &str| agents.iter().any(|a| s(a, "etat") == e); let talk = agents.iter().filter(|a| a["agent"] == true).filter_map(|a| a["updated_at"].as_f64()).fold(0.0, f64::max); let (t, g) = (now() - talk, now() - git); let back = agents.iter().any(|a| s(a, "etat") == "REPRENDRE" && a["resume"] == true);
    let (etat, phrase) = if has("TRAVAILLE") { ("TRAVAILLE", "Un agent travaille") } else if has("ATTEND") { ("ATTEND", "Un agent vous attend") } else if t < 7.0 * DAY && back { ("REPRENDRE", "Utilisé récemment, à reprendre") } else if t < 7.0 * DAY { ("OUVERT", "Utilisé récemment") } else if git > 0.0 && g < 14.0 * DAY { ("OUVERT", "En développement : Git modifié récemment, aucun agent observé") } else if back && t < 45.0 * DAY { ("REPRENDRE", "Conversation à reprendre") } else if talk > 0.0 || git > 0.0 { ("OUVERT", "Sans activité récente") } else { ("INCONNU", "Aucune activité observée sur cet ordinateur") };
    let last = talk.max(git); json!({"etat": etat, "phrase": phrase, "last_at": if last > 0.0 { json!(last) } else { Value::Null }, "talk_at": if talk > 0.0 { json!(talk) } else { Value::Null }, "git_at": if git > 0.0 { json!(git) } else { Value::Null }})
}
fn slim(r: &Value, here: bool) -> Value { let mut v = json!({}); for k in ["path", "name", "worktree", "branch", "head", "remote", "last_at", "last_what"] { v[k] = r[k].clone(); } v["present"] = json!(here); v }

pub fn machine() -> String { std::env::var("COMPUTERNAME").unwrap_or_default() }
/// Relevés apportés d'un autre ordinateur du fondateur, par un fichier qu'il a lui-même exporté.
fn others(data: &Path) -> Vec<Value> { let me = machine(); std::fs::read_dir(data.join("releves")).into_iter().flatten().flatten().map(|e| read_json(&e.path())).filter(|v| s(v, "schema") == "obsidia.releve/1" && s(v, "machine") != me).collect() }
pub fn import(data: &Path, b: &Value) -> Res<Value> {
    let m = s(b, "machine"); if s(b, "schema") != "obsidia.releve/1" || m.is_empty() || m.len() > 60 || !m.chars().all(|c| c.is_alphanumeric() || "-_ .".contains(c)) || !b["places"].is_array() { return fail(422, "RELEVE_INVALID"); } if m == machine() { return fail(409, "RELEVE_OF_THIS_MACHINE"); }
    let places: Vec<Value> = arr(b, "places").take(5000).map(|p| json!({"path": cut(s(p, "path"), 400), "name": cut(s(p, "name"), 200), "branch": cut(s(p, "branch"), 300), "remote": cut(s(p, "remote"), 300), "worktree": p["worktree"] == true, "last_at": p["last_at"].as_f64()})).collect(); let n = places.len();
    write_atomic(&data.join("releves").join(format!("{}.json", m.replace([' ', '.'], "_"))), json!({"schema": "obsidia.releve/1", "machine": m, "at": b["at"].as_f64(), "imported_at": now(), "places": places}).to_string().as_bytes()).map_err(|_| Fail(500, "NOT_SAVED".into()))?; Ok(json!({"ok": true, "machine": m, "places": n}))
}

impl View<'_> {
    pub fn releve(&self) -> Value { json!({"schema": "obsidia.releve/1", "machine": machine(), "at": now(), "places": self.repos.iter().map(|r| slim(r, true)).collect::<Vec<_>>()}) }
    /// `one` : fiche complète d'un projet. Sinon, la liste avec des comptes seulement.
    pub fn carte(&self, agents: &[Value], data: &Path, one: &str) -> Value {
        let mut repos: HashMap<String, Vec<Value>> = HashMap::new(); let mut wrepo: HashMap<String, Vec<Value>> = HashMap::new(); let mut lost = vec![]; let mut known: HashSet<String> = HashSet::new();
        for r in self.repos.iter() {
            known.insert(norm(s(r, "path"))); let mine = ours(s(r, "remote")).is_some(); let (p, w) = place(s(r, "path"), s(r, "remote"), s(r, "branch"), ""); let third = !mine && !s(r, "remote").is_empty(); let mut v = slim(r, true); v["third"] = json!(third); v["machine"] = json!(machine());
            if p.is_empty() { if !third { lost.push(v); } continue; } for (i, x) in p.iter().enumerate() { let mut v = v.clone(); v["evidence"] = x["evidence"].clone(); v["main"] = json!(i == 0); repos.entry(s(x, "id").into()).or_default().push(v); } if !third { for x in w { wrepo.entry(s(&x, "id").into()).or_default().push(v.clone()); } }
        }
        let away = others(data); for m in &away { for r in arr(m, "places") { if ours(s(r, "remote")).is_none() { continue; } let (p, _) = place(s(r, "path"), s(r, "remote"), s(r, "branch"), ""); for x in p { let mut v = slim(r, false); v["machine"] = m["machine"].clone(); v["seen_at"] = m["at"].clone(); v["evidence"] = x["evidence"].clone(); repos.entry(s(&x, "id").into()).or_default().push(v); } } }
        let mut dirs: HashMap<String, Vec<Value>> = HashMap::new(); for d in folders() { if known.contains(&norm(&d)) { continue; } if let Some(p) = place(&d, "", "", "").0.first() { dirs.entry(s(p, "id").into()).or_default().push(json!({"path": d, "evidence": p["evidence"]})); } }
        let of = |k: &str, id: &str| -> Vec<&Value> { agents.iter().filter(|a| arr(a, k).any(|x| s(x, "id") == id)).collect() }; let git = |l: &[Value]| l.iter().filter(|r| r["third"] != true && r["present"] == true).filter_map(|r| r["last_at"].as_f64()).fold(0.0, f64::max); let hand = |id: &str| -> Vec<Value> { self.state["chantiers"].as_object().into_iter().flatten().filter(|(_, c)| s(c, "project") == id && c["archived"] != true).map(|(k, c)| json!({"id": k, "name": c["name"], "founder": true})).collect() };
        let none = vec![]; let works: Vec<Value> = arr(&DATA, "works").map(|w| { let id = s(w, "id"); let r = wrepo.get(id).unwrap_or(&none); let a = of("works", id); let mut v = json!({"id": id, "name": w["name"], "project": w["project"], "also": w["also"], "source": w["source"], "repos": r.len(), "agents": a.iter().filter(|a| a["agent"] == true).count(), "life": life(&a, git(r))}); if s(w, "project") == one || arr(w, "also").any(|x| x == one) { v["places"] = json!(r.iter().take(60).collect::<Vec<_>>()); } v }).collect();
        let projects: Vec<Value> = arr(&DATA, "projects").filter(|p| one.is_empty() || s(p, "id") == one).map(|p| {
            let id = s(p, "id"); let a = of("projects", id); let mut r = repos.remove(id).unwrap_or_default(); r.sort_by(|x, y| y["last_at"].as_f64().unwrap_or(0.0).total_cmp(&x["last_at"].as_f64().unwrap_or(0.0))); let main: Vec<Value> = r.iter().filter(|x| x["third"] != true).cloned().collect(); let d = dirs.remove(id).unwrap_or_default();
            let mut on: Vec<&str> = main.iter().map(|x| s(x, "machine")).chain((!d.is_empty()).then_some("ici")).collect(); let me = machine(); for m in &mut on { if *m == "ici" { *m = &me; } } on.sort(); on.dedup();
            let mut v = p.clone(); v["family_name"] = json!(family(s(p, "family"))); v["life"] = life(&a, git(&main)); v["count"] = json!({"places": main.iter().filter(|x| x["present"] == true).count(), "elsewhere": main.iter().filter(|x| x["present"] != true).count(), "third": r.len() - main.len(), "folders": d.len(), "agents": a.iter().filter(|x| x["agent"] == true).count()}); v["seen_on"] = json!(on); v["works"] = json!(works.iter().filter(|w| s(w, "project") == id || arr(w, "also").any(|x| x == id)).cloned().chain(hand(id)).collect::<Vec<_>>());
            /* Dossier de référence : donné seulement quand un seul lieu convient. Plusieurs copies : à la personne de choisir. */ let lieux: Vec<&str> = main.iter().filter(|x| x["present"] == true).chain(d.iter()).map(|x| s(x, "path")).collect(); v["reference"] = if let [un] = lieux[..] { json!(un) } else { Value::Null };
            for k in ["paths", "branches", "weak"] { v.as_object_mut().unwrap().shift_remove(k); }
            v["github"] = json!(texts(p, "repos").map(|n| { let mut g = DATA["github"][n].clone(); g["name"] = json!(n); g }).collect::<Vec<_>>()); if !one.is_empty() { v["places"] = json!(main.iter().take(300).collect::<Vec<_>>()); v["third"] = json!(r.iter().filter(|x| x["third"] == true).take(60).collect::<Vec<_>>()); v["dirs"] = json!(d); v["agents"] = json!(a); v["relations"] = json!(arr(&DATA, "relations").filter(|x| s(x, "from") == id || s(x, "to") == id).collect::<Vec<_>>()); } v
        }).collect();
        let free: Vec<Value> = agents.iter().filter(|a| a["agent"] == true && !arr(a, "projects").any(|p| p["sure"] == true)).map(|a| { let mut v = json!({}); for k in ["key", "name", "label", "cwd", "updated_at", "target", "projects", "etat"] { v[k] = a[k].clone(); } v }).collect();
        json!({"at": DATA["at"], "machine": machine(), "machines": away.iter().map(|m| json!({"name": m["machine"], "at": m["at"], "places": m["places"].as_array().map(Vec::len)})).collect::<Vec<_>>(), "families": DATA["families"], "projects": projects, "relations": DATA["relations"], "unsure": DATA["unsure"], "unplaced": {"repos": lost, "agents": free}, "repos": self.repos.len()})
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn ids(path: &str, remote: &str, branch: &str, text: &str) -> Vec<String> { place(path, remote, branch, text).0.iter().map(|p| s(p, "id").to_string()).collect() }
    const X: &str = "github.com/eaubin08/obsidia-x108-proofs"; const C: &str = "github.com/eaubin08/obsidia-convergence";
    #[test]
    fn registre_coherent() { assert!(arr(&DATA, "projects").count() > 30); assert_eq!(DATA["github"].as_object().unwrap().len(), 36); assert_eq!(project("world-physique").unwrap()["family"], "education"); assert_eq!(project("uwg").unwrap()["family"], "memoire"); assert_eq!(project("traducteur").unwrap()["family"], "intelligence"); }
    #[test]
    fn x108_partage_entre_organes() {
        assert_eq!(ids("C:\\w\\a", X, "codex/native-memory-m1-v2", ""), ["memoire"]); assert_eq!(ids("C:\\w\\a", X, "codex/obsidure-f7-r10-isolated", ""), ["obsidure"]); assert_eq!(ids("C:\\w\\a", X, "publish/kx108-p0-authority-runtime-v1", ""), ["kx108"]); assert_eq!(ids("C:\\w\\a", X, "feat/claude-linguistic-repair-m42-v0", ""), ["linguistique"]); assert_eq!(ids("C:\\w\\a", X, "recovery/a-shazam-34-trees-v0", ""), ["arbres"]);
        // Une branche au nom muet reste au dépôt transversal, jamais au noyau.
        assert_eq!(ids("C:\\w\\a", X, "feat/build-b9557f11", ""), ["x108"]); assert_eq!(ids("C:\\U\\Desktop\\CAPABILITY_PILOT\\parallel_claude\\integration\\cand", X, "claude/sigma-canonique-v1", ""), ["capability-pilot", "sigma"]);
    }
    #[test]
    fn dossiers_p1_une_seule_famille() {
        for (d, b) in [("obsidia-p1-native-build10", "p1-native-build10"), ("obsidia-p1-native-build11", "p1-native-build11"), ("obsidia-p1-product-engineering", "p1-product-engineering"), ("obsidia-convergence-p1-build-repair", "repair/x")] { assert_eq!(ids(&format!("C:\\Users\\U\\{d}"), C, b, ""), ["p1"], "{d}"); }
        assert_eq!(ids("C:\\Users\\U\\obsidia-ui-r04-refoundation", C, "ui-r04-refoundation", ""), ["application", "p1"]); assert_eq!(ids("C:\\Users\\U\\obsidia-convergence-p1-build-repair", C, "codex1/persistent-structural-learning-20261216", ""), ["p1", "traducteur"]);
    }
    #[test]
    fn contenant_moins_fort_que_le_depot() { assert_eq!(ids("C:\\U\\Desktop\\OBSIDIA_REORGANISATION\\MONDE_CSSA\\DEPOTS\\monde-obsidia-git", "github.com/eaubin08/monde-obsidia", "main", ""), ["monde"]); assert_eq!(ids("C:\\U\\Desktop\\zone tampon obsidia\\Demo-obsidia-x108-proof", "github.com/eaubin08/Demo-obsidia-x108-proof", "main", ""), ["demonstrateurs"]); assert_eq!(ids("C:\\U\\Desktop\\OBSIDIA_REORGANISATION\\CRAFT", "", "", ""), ["reorganisation"]); }
    #[test]
    fn citation_proposee_jamais_confirmee() { let (p, _) = place("C:\\Users\\U", "", "", "Fondations linguistiques Brody"); assert_eq!((s(&p[0], "id"), &p[0]["sure"]), ("linguistique", &json!(false))); assert!(ids("C:\\Users\\U", "", "", "Recette de cuisine").is_empty()); assert!(ids("C:\\Users\\U", "", "", "").is_empty()); }
    #[test]
    fn mega_est_un_chantier_de_brody() { let (p, w) = place("C:\\U\\Desktop\\AGY_CHECKPOINTS\\MERGE04_MEGA09", "", "", ""); assert_eq!((s(&p[0], "id"), s(&w[0], "id")), ("brody", "merge04")); }
    #[test]
    fn git_recent_n_est_pas_un_agent() { let l = life(&[], now() - 3600.0); assert_eq!(l["etat"], "OUVERT"); assert!(s(&l, "phrase").contains("aucun agent")); assert_eq!(life(&[], 0.0)["etat"], "INCONNU"); }
    #[test]
    fn programme_lu_par_windows() { let (d, c) = sys::place_of(std::process::id()).unwrap(); assert_eq!(norm(&d), norm(&std::env::current_dir().unwrap().to_string_lossy())); assert!(!c.is_empty()); }
}
