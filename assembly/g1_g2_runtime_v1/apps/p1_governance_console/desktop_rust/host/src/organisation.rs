//! Organisation du travail : noms donnés aux conversations, chantiers, rattachements confirmés, suggestions tirées de faits observables.
//! Tout tient dans `organisation.json`. Aucun fichier du disque n'est déplacé, aucun journal d'agent n'est modifié, aucun droit n'est accordé.
use crate::{logs::redact, util::{cut, fail, now, random_hex, read_json, s, secs, write_atomic, Fail, Lock, Res}};
use serde_json::{json, Map, Value};
use std::{collections::{BTreeMap, HashMap, HashSet}, fs, path::{Path, PathBuf}, sync::{Arc, Mutex}};

pub struct Org { file: PathBuf, lock: Mutex<()>, repos: Mutex<(f64, Arc<Vec<Value>>)> }
const KEEP: usize = 30;

/// Copies de travail inscrites dans un dépôt : lues dans .git, sans parcourir le disque.
fn worktrees(common: &str) -> Vec<PathBuf> { fs::read_dir(Path::new(common).join("worktrees")).into_iter().flatten().flatten().filter_map(|e| Path::new(text(&e.path().join("gitdir")).trim()).parent().map(Path::to_path_buf)).filter(|p| p.is_dir()).collect() }
pub fn norm(p: &str) -> String { p.replace('/', "\\").trim_end_matches('\\').to_lowercase() }
pub fn under(child: &str, parent: &str) -> bool { let (c, p) = (norm(child), norm(parent)); !p.is_empty() && (c == p || c.starts_with(&format!("{p}\\"))) }
fn base(p: &str) -> String { p.trim_end_matches(['\\', '/']).rsplit(['\\', '/']).next().unwrap_or("").to_string() }
fn home() -> String { std::env::var("USERPROFILE").unwrap_or_default() }
fn obj<'a>(v: &'a mut Value, k: &str) -> &'a mut Map<String, Value> { if !v[k].is_object() { v[k] = json!({}); } v[k].as_object_mut().unwrap() }
/// Une référence de chemin est comparée sans tenir compte de la casse ni du sens des barres.
fn key(r: &str) -> Res<String> {
    let r = r.trim(); let ok = |k: &str| r.strip_prefix(k).is_some_and(|x| !x.trim().is_empty());
    if let Some(p) = r.strip_prefix("path:") { let n = norm(p); if n.len() < 4 { return fail(422, "PATH_TOO_WIDE"); } return Ok(format!("path:{n}")); }
    if r.len() <= 600 && ["session:", "mission:", "res:", "doc:", "terminal:"].iter().any(|k| ok(k)) { Ok(r.into()) } else { fail(422, "REFERENCE_UNKNOWN") }
}

/// Nom affiché : alias choisi, sinon titre natif utilisable, sinon titre proposé et signalé comme tel.
pub fn name_of(alias: Option<&str>, tool: &str, title: &str, cwd: &str, id: &str) -> (String, &'static str) {
    if let Some(a) = alias.filter(|a| !a.trim().is_empty()) { return (a.trim().into(), "ALIAS"); }
    let t = title.trim(); let low = t.to_lowercase();
    let auto = t.is_empty() || low == id.to_lowercase() || ["below is a conversation log", "caveat: the messages below", "you are ", "# agents.md", "tool loaded", "this session is being continued"].iter().any(|x| low.starts_with(x));
    if !auto { return (t.into(), "NATIF"); }
    let place = if cwd.is_empty() || norm(cwd) == norm(&home()) { "dossier personnel".to_string() } else { base(cwd) };
    (format!("{} dans {place}", match tool { "claude" => "Claude Code", "codex" => "Codex", "agy" => "AGY", t => t }), "PROPOSE")
}

// -- dépôts : lecture directe de .git, sans lancer git -----------------------------------------------------
fn text(p: &Path) -> String { fs::read_to_string(p).unwrap_or_default() }
/// Adresse sans identifiant ni jeton, réduite à « hôte/organisation/dépôt ».
fn clean_url(u: &str) -> String { let u = u.trim().trim_end_matches('/').trim_end_matches(".git"); let u = u.split("://").last().unwrap_or(u); let u = u.rsplit('@').next().unwrap_or(u); u.replacen(':', "/", if u.contains('/') && !u.split('/').next().unwrap_or("").contains(':') { 0 } else { 1 }) }
pub fn repo(dir: &Path) -> Option<Value> {
    let g = dir.join(".git"); let worktree = g.is_file();
    let git = if worktree { let t = text(&g); let p = PathBuf::from(t.strip_prefix("gitdir:")?.trim()); if p.is_absolute() { p } else { dir.join(p) } } else if g.is_dir() { g } else { return None };
    let common = { let t = text(&git.join("commondir")); let t = t.trim(); if t.is_empty() { git.clone() } else { let p = PathBuf::from(t); if p.is_absolute() { p } else { git.join(p) } } }; let common = dunce::canonicalize(&common).unwrap_or(common);
    let head = text(&git.join("HEAD")); let branch = head.trim().strip_prefix("ref: refs/heads/").unwrap_or("").to_string();
    let mut remote = String::new(); let mut on = false; for l in text(&common.join("config")).lines() { let l = l.trim(); if l.starts_with('[') { on = l == "[remote \"origin\"]" || (remote.is_empty() && l.starts_with("[remote ")); } else if on && remote.is_empty() { if let Some(u) = l.strip_prefix("url") { remote = clean_url(u.trim_start().trim_start_matches('=')); } } }
    let last = text(&git.join("logs").join("HEAD")); let last = last.lines().last().unwrap_or(""); let (who, what) = last.split_once('\t').unwrap_or((last, "")); let at = who.rsplit(' ').nth(1).and_then(|x| x.parse::<f64>().ok()).or_else(|| git.join("HEAD").metadata().and_then(|m| m.modified()).ok().map(secs));
    let family = if remote.is_empty() { let c = common.parent().map(|p| base(&p.to_string_lossy())).unwrap_or_default(); (format!("local/{}", norm(&common.to_string_lossy())), c) } else { (remote.to_lowercase(), base(&remote)) };
    let p = dir.to_string_lossy().into_owned(); Some(json!({"path": p, "name": base(&p), "worktree": worktree, "branch": branch, "head": if branch.is_empty() { cut(head.trim(), 12) } else { String::new() }, "remote": remote, "family": family.0, "family_name": family.1, "last_at": at, "last_what": cut(&redact(what), 160), "common": common.to_string_lossy()}))
}
fn scan(d: &Path, depth: u8, out: &mut Vec<Value>, seen: &mut HashSet<String>) {
    if !seen.insert(norm(&d.to_string_lossy())) { return; } if let Some(r) = repo(d) { out.push(r); if depth < 2 { return; } } if depth == 0 { return; }
    for e in fs::read_dir(d).into_iter().flatten().flatten() { let n = e.file_name().to_string_lossy().to_lowercase(); if e.file_type().is_ok_and(|t| t.is_dir()) && !n.starts_with(['.', '$']) && !["node_modules", "appdata", "target", ".venv", "venv", "__pycache__"].contains(&n.as_str()) { scan(&e.path(), depth - 1, out, seen); } }
}
/// Dépôts à l’intérieur d’un dossier, deux niveaux au plus.
pub fn dedans(d: &Path) -> Vec<Value> { let mut v = vec![]; scan(d, 2, &mut v, &mut HashSet::new()); v }

impl Org {
    pub fn new(data: &Path) -> Self { Self { file: data.join("organisation.json"), lock: Mutex::default(), repos: Mutex::default() } }
    pub fn read(&self) -> Value { let mut v = read_json(&self.file); if !v.is_object() { v = json!({"version": 1}); } for k in ["alias", "chantiers", "links", "refused", "done", "places"] { obj(&mut v, k); } if !v["history"].is_array() { v["history"] = json!([]); } v }
    /// Dépôts du dossier personnel, du Bureau, de Documents et des dossiers de travail connus. Relevé gardé une minute.
    pub fn repos(&self, extra: &[String], fresh: bool) -> Arc<Vec<Value>> {
        { let g = self.repos.get(); if !fresh && now() - g.0 < 60.0 { return g.1.clone(); } }
        let (mut out, mut seen) = (vec![], HashSet::new()); let h = PathBuf::from(home()); for (d, n) in [(h.join("Desktop"), 2), (h.join("Documents"), 2), (h.clone(), 1)] { scan(&d, n, &mut out, &mut seen); }
        let mut have: HashSet<String> = out.iter().map(|r| norm(s(r, "path"))).collect(); let own: HashSet<&String> = extra.iter().collect();
        for c in own { if let Some(d) = crate::files::repo_of(Path::new(c)) { if have.insert(norm(&d.to_string_lossy())) { if let Some(r) = repo(&d) { out.push(r); } } } }
        // Emplacements plus profonds connus de la cartographie, puis copies de travail inscrites dans chaque dépôt.
        let n = out.len(); for (d, k) in [(h.join("Desktop").join("OBSIDIA_REORGANISATION"), 3), (h.join("Desktop").join("OBSIDIA_R&D"), 3), (h.join("Desktop").join("zone tampon obsidia"), 2), (h.join("source"), 2), (h.join("ObsidiaCorpus").join("github"), 1)] { for e in fs::read_dir(d).into_iter().flatten().flatten() { if e.file_type().is_ok_and(|t| t.is_dir()) { scan(&e.path(), k, &mut out, &mut seen); } } }
        for r in &out[n..] { have.insert(norm(s(r, "path"))); } let commons: HashSet<String> = out.iter().map(|r| s(r, "common").to_string()).collect(); for c in commons { for w in worktrees(&c) { if have.insert(norm(&w.to_string_lossy())) { if let Some(r) = repo(&w) { out.push(r); } } } } for r in &mut out[n..] { r["deep"] = json!(true); }
        out.sort_by(|a, b| b["last_at"].as_f64().unwrap_or(0.0).total_cmp(&a["last_at"].as_f64().unwrap_or(0.0))); let v = Arc::new(out); *self.repos.get() = (now(), v.clone()); v
    }

    // -- écriture : un lot entier ou rien, avec l'état précédent gardé pour l'annulation ------------------------
    pub fn apply(&self, b: &Value, known: &HashSet<String>) -> Res<Value> {
        let ops = b["actions"].as_array().filter(|a| !a.is_empty() && a.len() <= 800).ok_or(Fail(422, "ACTIONS_REQUIRED".into()))?; let _g = self.lock.get(); let mut st = self.read(); let mut before = st.clone(); before.as_object_mut().unwrap().shift_remove("history");
        let mut made = Map::new(); for o in ops { one(&mut st, o, known, &mut made)?; }
        let label = cut(s(b, "label").trim(), 200); let entry = json!({"id": random_hex(5), "at": now(), "label": if label.is_empty() { "Organisation modifiée".into() } else { label }, "count": ops.len(), "before": before});
        let h = st["history"].as_array_mut().unwrap(); h.insert(0, entry); h.truncate(KEEP); self.save(&st)?; Ok(json!({"ok": true, "made": made}))
    }
    /// Annule la dernière opération encore présente dans l'historique, et elle seule.
    pub fn undo(&self, id: &str) -> Res<Value> {
        let _g = self.lock.get(); let mut st = self.read(); let h = st["history"].as_array_mut().unwrap(); if h.is_empty() { return fail(409, "NOTHING_TO_UNDO"); } if !id.is_empty() && s(&h[0], "id") != id { return fail(409, "ONLY_LAST_CAN_BE_UNDONE"); }
        let mut first = h.remove(0); let rest = json!(h); let mut b = first["before"].take(); b["history"] = rest; self.save(&b)?; Ok(json!({"ok": true, "undone": first["label"]}))
    }
    fn save(&self, v: &Value) -> Res<()> { write_atomic(&self.file, &serde_json::to_vec(v).unwrap_or_default()).map_err(|_| Fail(500, "NOT_SAVED".into())) }
}
fn one(st: &mut Value, o: &Value, known: &HashSet<String>, made: &mut Map<String, Value>) -> Res<()> {
    // « @nom » désigne un chantier créé plus haut dans le même lot.
    let who = |k: &str| -> Res<String> { let r = s(o, k); let id = match r.strip_prefix('@') { Some(t) => made.get(t).and_then(Value::as_str).unwrap_or("").to_string(), None => r.to_string() }; if id.is_empty() || (st["chantiers"].get(&id).is_none() && !known.contains(&id)) { return fail(404, "CHANTIER_UNKNOWN"); } Ok(id) };
    match s(o, "op") {
        "chantier" => {
            let new = s(o, "id").is_empty(); let id = if new { format!("CH-{}", random_hex(4)) } else { who("id")? };
            let parent = match o.get("parent").and_then(Value::as_str) { None => None, Some("") => Some(String::new()), Some(_) => Some(who("parent")?) };
            if let Some(p) = &parent { let mut up = p.clone(); for _ in 0..40 { if up == id { return fail(422, "PARENT_CYCLE"); } up = s(&st["chantiers"][&up], "parent").to_string(); if up.is_empty() { break; } } }
            if new && s(o, "name").trim().is_empty() { return fail(422, "NAME_REQUIRED"); }
            let c = obj(st, "chantiers").entry(id.clone()).or_insert_with(|| json!({"created_at": now()})); if let Some(p) = parent { c["parent"] = json!(p); }
            for (k, n) in [("name", 160), ("description", 2000), ("notes", 8000)] { if let Some(v) = o.get(k).and_then(Value::as_str) { if k == "name" && v.trim().is_empty() { return fail(422, "NAME_REQUIRED"); } c[k] = json!(cut(v.trim(), n)); } }
            if let Some(v) = o.get("project").and_then(Value::as_str) { if !v.is_empty() && crate::carte::project(v).is_none() { return fail(422, "PROJECT_UNKNOWN"); } c["project"] = json!(v); }
            if let Some(b) = o.get("archived").and_then(Value::as_bool) { c["archived"] = json!(b); }
            if let Some(n) = o.get("next").and_then(Value::as_array) { c["next"] = n.iter().filter(|x| !s(x, "text").trim().is_empty()).take(60).map(|x| json!({"id": if s(x, "id").is_empty() { random_hex(4) } else { cut(s(x, "id"), 20) }, "text": cut(s(x, "text").trim(), 400), "done": x["done"] == true, "at": x["at"].as_f64().unwrap_or_else(now)})).collect(); }
            if !s(o, "tmp").is_empty() { made.insert(s(o, "tmp").into(), json!(id)); } else if new { made.insert(id.clone(), json!(id)); }
        }
        "supprimer" => { let id = who("id")?; if known.contains(&id) { return fail(409, "P1_PROJECT_NOT_REMOVABLE_HERE"); } if st["chantiers"].as_object().unwrap().values().any(|c| s(c, "parent") == id) { return fail(409, "HAS_SUBPROJECTS"); } obj(st, "chantiers").shift_remove(&id); for (_, l) in obj(st, "links").iter_mut() { obj(l, "to").shift_remove(&id); } obj(st, "links").retain(|_, l| l["to"].as_object().is_some_and(|t| !t.is_empty())); }
        "alias" => { let r = key(s(o, "ref"))?; let n = cut(s(o, "name").trim(), 160); if n.is_empty() { obj(st, "alias").shift_remove(&r); } else { obj(st, "alias").insert(r, json!({"name": n, "at": now()})); } }
        // Projet choisi par le fondateur pour une conversation : il l'emporte sur ce qui est déduit.
        "situer" => { let r = key(s(o, "ref"))?; let p = s(o, "project"); if p.is_empty() { obj(st, "places").shift_remove(&r); } else { if crate::carte::project(p).is_none() { return fail(422, "PROJECT_UNKNOWN"); } obj(st, "places").insert(r, json!({"project": p, "at": now()})); } }
        "termine" => { let r = key(s(o, "ref"))?; if o["on"] == false { obj(st, "done").shift_remove(&r); } else { obj(st, "done").insert(r, json!(now())); } }
        "lier" => { let (r, id) = (key(s(o, "ref"))?, who("chantier")?); obj(st, "refused").shift_remove(&format!("{r}|{id}")); let raw = s(o, "ref"); let l = obj(st, "links").entry(r).or_insert_with(|| json!({"label": cut(if s(o, "label").is_empty() { raw.split_once(':').map(|x| x.1).unwrap_or(raw) } else { s(o, "label") }, 600)})); obj(l, "to").insert(id, json!({"at": now(), "basis": if s(o, "basis") == "SUGGESTION" { "SUGGESTION_CONFIRMEE" } else { "MANUEL" }, "evidence": cut(s(o, "evidence"), 300)})); }
        "delier" | "refuser" => { let r = key(s(o, "ref"))?; let id = s(o, "chantier").to_string(); if s(o, "op") == "refuser" || id.is_empty() { obj(st, "refused").insert(format!("{r}|{id}"), json!(now())); } if let Some(l) = obj(st, "links").get_mut(&r) { obj(l, "to").shift_remove(&id); } obj(st, "links").retain(|_, l| l["to"].as_object().is_some_and(|t| !t.is_empty())); }
        "retablir" => { let r = key(s(o, "ref"))?; obj(st, "refused").shift_remove(&format!("{r}|{}", s(o, "chantier"))); }
        _ => return fail(422, "ACTION_UNKNOWN"),
    }
    Ok(())
}

// -- lecture : une seule liste d'agents, avec leurs chantiers ------------------------------------------------
pub struct View<'a> { pub state: Value, pub projects: Vec<Value>, pub sessions: &'a [Value], pub terminals: Vec<Value>, pub repos: Arc<Vec<Value>>, pub outside: Vec<Value> }
type Paths = Vec<(String, String, String)>; // chemin, chantier, fondement

impl View<'_> {
    pub fn alias(&self, r: &str) -> Option<&str> { self.state["alias"][r]["name"].as_str() }
    /// Dossiers rattachés : confirmés ici, ou déclarés dans la fiche du registre P1.
    fn paths(&self) -> Paths {
        let mut v = vec![]; for (r, l) in self.state["links"].as_object().into_iter().flatten() { if let Some(p) = r.strip_prefix("path:") { for (c, x) in l["to"].as_object().into_iter().flatten() { v.push((p.to_string(), c.clone(), s(x, "basis").to_string())); } } }
        for p in &self.projects { for d in p["repos"].as_array().into_iter().flatten().map(|r| s(r, "path")).chain(p["folders"].as_array().into_iter().flatten().filter_map(Value::as_str)) { v.push((norm(d), s(p, "id").into(), "REGISTRE_P1".into())); } } v
    }
    pub fn chantier_name(&self, id: &str) -> String { let n = s(&self.state["chantiers"][id], "name"); if !n.is_empty() { return n.into(); } self.projects.iter().find(|p| s(p, "id") == id).map(|p| s(p, "name").to_string()).unwrap_or_else(|| id.into()) }
    fn of(&self, r: &str, cwd: &str, launched: &str, paths: &Paths) -> Vec<Value> {
        let mut out: Vec<Value> = vec![]; let mut put = |id: &str, basis: &str, ev: String| { if !id.is_empty() && self.state["refused"].get(format!("{r}|{id}")).is_none() && !out.iter().any(|x| s(x, "id") == id) && (self.state["chantiers"].get(id).is_some() || self.projects.iter().any(|p| s(p, "id") == id)) { out.push(json!({"id": id, "name": self.chantier_name(id), "basis": basis, "evidence": ev})); } };
        for (c, x) in self.state["links"][r]["to"].as_object().into_iter().flatten() { put(c, s(x, "basis"), s(x, "evidence").into()); }
        put(launched, "LANCE_DANS_LE_CHANTIER", "Lancé depuis ce chantier".into());
        // Le dossier rattaché le plus précis l'emporte ; plusieurs chantiers peuvent partager ce dossier.
        let deep = paths.iter().filter(|p| under(cwd, &p.0)).map(|p| p.0.len()).max().unwrap_or(0); for p in paths.iter().filter(|p| p.0.len() == deep && under(cwd, &p.0)) { put(&p.1, "DOSSIER", format!("Travaille dans {}", p.0)); } out
    }
    pub fn agents(&self) -> Vec<Value> {
        let recent = |v: &Value| now() - v.as_f64().unwrap_or(0.0) < 3.0 * 86400.0; let paths = self.paths(); let (held, mut rest) = self.held(); let mut out: Vec<Value> = vec![]; let mut merged: HashMap<String, usize> = HashMap::new();
        for t in self.terminals.iter().filter(|t| t["hidden"] != true) {
            let (id, kind, native) = (s(t, "id"), s(t, "kind"), s(t, "native_id")); let agent = t["agent"] == true; let alive = t["alive"] == true; let r = if native.is_empty() { format!("terminal:{id}") } else { format!("session:{kind}:{native}") };
            if !alive && !native.is_empty() { continue; } if merged.contains_key(&r) { continue; }
            let act = s(t, "activity"); let (etat, how) = if !alive { match s(t, "state") { "INTERRUPTED" => ("TERMINE", "Terminal interrompu : il ne peut pas être repris, seulement rouvert à neuf"), "FAILED" if recent(&t["ended_at"]) => ("EXAMINER", "Terminal arrêté avec une erreur"), _ => ("TERMINE", "Terminal fermé") } } else if act == "WAITING" || t["waiting"]["kind"] == "PERMISSION" { ("ATTEND", "Demande observée dans le terminal") } else if agent && !["IDLE", "PAUSED", "QUIET", ""].contains(&act) { ("TRAVAILLE", "Activité observée dans le terminal") } else if act == "PAUSED" { ("OUVERT", "Programme suspendu par vous") } else if !agent && act == "WORKING" { ("OUVERT", "Terminal ouvert, sa sortie avance") } else { ("OUVERT", "Terminal ouvert, sans activité observée") };
            let basis = if !alive { "PROCESSUS" } else { match s(t, "basis") { "hook" => "OUTIL", "screen" => "ECRAN", "output" => "SORTIE", _ => "PROCESSUS" } };
            let card = self.sessions.iter().find(|c| s(c, "tool") == kind && s(c, "id") == native && !native.is_empty()); let title = card.map(|c| s(c, "title")).filter(|x| !x.is_empty()).unwrap_or(if s(t, "title") == s(t, "label") { "" } else { s(t, "title") });
            let (name, nk) = if agent { name_of(self.alias(&r), kind, title, s(t, "cwd"), native) } else { (self.alias(&r).unwrap_or(s(t, "title")).to_string(), if self.alias(&r).is_some() { "ALIAS" } else { "NATIF" }) };
            merged.insert(r.clone(), out.len()); out.push(json!({"key": r, "tool": kind, "label": t["label"], "agent": agent, "id": if native.is_empty() { id } else { native }, "terminal": id, "alive": alive, "name": name, "name_kind": nk, "native_title": title, "objective": card.map(|c| c["objective"].clone()).unwrap_or(t["objective"].clone()), "cwd": t["cwd"], "branch": card.map(|c| s(c, "branch")).unwrap_or(""), "model": card.map(|c| s(c, "model")).filter(|m| !m.is_empty()).unwrap_or(s(t, "model")), "started_at": t["created_at"], "updated_at": t["last_output_at"].as_f64().or(t["ended_at"].as_f64()).or(t["created_at"].as_f64()), "etat": etat, "etat_source": how, "etat_base": basis, "failed": !alive && s(t, "state") == "FAILED", "obsidia": [id], "waiting": t["waiting"], "subagents": card.map(|c| c["subagents"].clone()).unwrap_or(json!(0)), "resume": false, "chantiers": self.of(&r, s(t, "cwd"), s(t, "project_id"), &paths), "target": format!("/session/obsidia/{id}")}));
        }
        let launched: HashMap<String, String> = self.terminals.iter().filter(|t| !s(t, "native_id").is_empty() && !s(t, "project_id").is_empty()).map(|t| (format!("session:{}:{}", s(t, "kind"), s(t, "native_id")), s(t, "project_id").to_string())).collect();
        // Terminaux d'Obsidia qui ont déjà tenu une conversation : ils disent de quel espace elle vient.
        let mut tenue: HashMap<String, Vec<&str>> = HashMap::new(); for t in self.terminals.iter().filter(|t| !s(t, "native_id").is_empty()) { tenue.entry(format!("session:{}:{}", s(t, "kind"), s(t, "native_id"))).or_default().push(s(t, "id")); }
        for c in self.sessions.iter().filter(|c| s(c, "parent_id").is_empty()) {
            let (tool, id) = (s(c, "tool"), s(c, "id")); let r = format!("session:{tool}:{id}"); if merged.contains_key(&r) { continue; } let st = s(c, "live_state"); let live = c["live"] == true;
            let (etat, how) = if self.state["done"].get(&r).is_some_and(|d| d.as_f64().unwrap_or(0.0) >= c["updated_at"].as_f64().unwrap_or(0.0) - 1.0) { ("TERMINE", "Déclaré terminé par vous") } else if ["blocked", "waiting", "needs_input"].contains(&st) { if recent(&c["updated_at"]) { ("ATTEND", "État publié par l’outil") } else { ("EXAMINER", "L’outil la dit en attente depuis plus de trois jours") } } else if live && st != "idle" && !st.is_empty() { ("TRAVAILLE", "État publié par l’outil") } else if live { ("OUVERT", "État publié par l’outil") } else if c["live_known"] == true { ("REPRENDRE", "L’outil ne l’annonce plus ouverte") } else if tool == "claude" { ("INCONNU", "Claude Code n’a pas encore rendu la liste de ses conversations") } else if now() - c["updated_at"].as_f64().unwrap_or(0.0) < 120.0 { ("TRAVAILLE", "Son journal a été écrit il y a moins de deux minutes") } else if held.contains_key(&r) { ("OUVERT", "Son programme est ouvert, son journal n’avance pas") } else if self.outside.iter().any(|e| s(e, "tool") == tool && (e["service"] == true || s(e, "cwd").is_empty()) && e["started_at"].as_f64().unwrap_or(0.0) <= c["updated_at"].as_f64().unwrap_or(0.0)) { ("INCONNU", "Un service de cet outil est ouvert et ne dit pas quelles conversations il tient") } else { ("REPRENDRE", "Aucun programme ouvert ne lui correspond") };
            let basis = match how { "Déclaré terminé par vous" => "VOUS", "Son journal a été écrit il y a moins de deux minutes" => "JOURNAL", "Son programme est ouvert, son journal n’avance pas" | "Un service de cet outil est ouvert et ne dit pas quelles conversations il tient" | "Aucun programme ouvert ne lui correspond" => "PROCESSUS", "Claude Code n’a pas encore rendu la liste de ses conversations" => "AUCUNE", _ => "OUTIL" };
            let (name, nk) = name_of(self.alias(&r), tool, s(c, "title"), s(c, "cwd"), id);
            out.push(json!({"key": r, "tool": tool, "label": match tool { "claude" => "Claude Code", "codex" => "Codex", "agy" => "AGY", t => t }, "agent": true, "id": id, "terminal": "", "alive": live, "name": name, "name_kind": nk, "native_title": c["title"], "objective": c["objective"], "cwd": c["cwd"], "branch": c["branch"], "model": c["model"], "started_at": c["started_at"], "updated_at": c["updated_at"], "etat": etat, "etat_source": how, "etat_base": basis, "obsidia": tenue.get(&r).cloned().unwrap_or_default(), "waiting": null, "subagents": c["subagents"], "resume": (["claude", "codex", "agy"].contains(&tool) && Path::new(s(c, "cwd")).is_dir()), "pid": held.get(&r).cloned().unwrap_or(c["pid"].clone()), "live_id": c["live_id"], "live_kind": c["live_kind"], "size": c["size"], "chantiers": self.of(&r, s(c, "cwd"), launched.get(&r).map(String::as_str).unwrap_or(""), &paths), "target": format!("/session/{tool}/{id}")}));
        }
        // Programmes vus par Windows, sans conversation connue : détectés, jamais présentés comme pilotables.
        let pids: HashSet<u64> = self.sessions.iter().filter_map(|c| c["pid"].as_u64()).collect(); rest.retain(|e| !pids.contains(&e["pid"].as_u64().unwrap_or(0)) && e["service"] != true);
        for e in rest { let tool = s(&e, "tool"); let cwd = s(&e, "cwd"); let label = match tool { "claude" => "Claude Code", "codex" => "Codex", "agy" => "AGY", "gemini" => "Gemini CLI", "opencode" => "OpenCode", "hermes" => "Hermes", "qwen" => "Qwen Code", "powershell" => "PowerShell", "pwsh" => "PowerShell 7", "cmd" => "Invite de commandes", "wsl" => "WSL", t => t }; let (name, _) = name_of(None, label, "", cwd, "");
            out.push(json!({"key": format!("programme:{}", e["pid"]), "tool": tool, "label": label, "agent": e["agent"], "id": "", "terminal": "", "alive": true, "name": name, "name_kind": "PROPOSE", "native_title": "", "objective": "", "cwd": cwd, "branch": "", "model": "", "started_at": e["started_at"], "updated_at": e["started_at"], "etat": "INCONNU", "etat_source": "Programme ouvert hors d’Obsidia. Son activité n’est pas publiée", "etat_base": "PROCESSUS", "obsidia": [], "waiting": null, "subagents": 0, "resume": false, "outside": true, "pid": e["pid"], "window": e["window"], "chantiers": self.of("", cwd, "", &paths), "target": ""})); }
        for a in &mut out { self.locate(a); }
        out.sort_by(|a, b| b["updated_at"].as_f64().unwrap_or(0.0).total_cmp(&a["updated_at"].as_f64().unwrap_or(0.0))); out
    }
    /// Rapproche les programmes ouverts des conversations : par l'identifiant nommé au lancement, sinon par le même dossier et une activité depuis l'ouverture.
    fn held(&self) -> (HashMap<String, Value>, Vec<Value>) {
        let (mut on, mut rest) = (HashMap::new(), vec![]); for e in &self.outside { let (tool, id, cwd) = (s(e, "tool"), s(e, "session"), norm(s(e, "cwd"))); let t0 = e["started_at"].as_f64().unwrap_or(0.0) - 60.0;
            let hit = self.sessions.iter().filter(|c| s(c, "tool") == tool && s(c, "parent_id").is_empty()).filter(|c| if id.is_empty() { !cwd.is_empty() && norm(s(c, "cwd")) == cwd && c["updated_at"].as_f64().unwrap_or(0.0) >= t0 } else { s(c, "id") == id }).max_by(|a, b| a["updated_at"].as_f64().unwrap_or(0.0).total_cmp(&b["updated_at"].as_f64().unwrap_or(0.0)));
            match hit { Some(c) => { on.insert(format!("session:{tool}:{}", s(c, "id")), e["pid"].clone()); } None => rest.push(e.clone()) } } (on, rest)
    }
    /// Contexte réel d'une session : dépôt, branche, copie de travail, projet, et ce qu'Obsidia peut vraiment en faire.
    fn locate(&self, a: &mut Value) {
        let cwd = s(a, "cwd").to_string(); let r = self.repos.iter().filter(|r| under(&cwd, s(r, "path"))).max_by_key(|r| s(r, "path").len()); let (remote, now_on) = r.map(|r| (s(r, "remote"), s(r, "branch"))).unwrap_or(("", "")); let b = s(a, "branch").to_string(); let branch = if b.is_empty() || b == "HEAD" { now_on.to_string() } else { b };
        let (mut p, w) = crate::carte::place(&cwd, remote, &branch, &format!("{} {}", s(a, "name"), s(a, "native_title"))); let set = |p: &mut Vec<Value>, id: &str, basis: &str, ev: &str| if let Some(x) = crate::carte::project(id) { p.retain(|y| y["id"] != x["id"]); p.insert(0, json!({"id": x["id"], "name": x["name"], "family": x["family"], "family_name": crate::carte::DATA["families"].as_array().into_iter().flatten().find(|f| f["id"] == x["family"]).map(|f| f["name"].clone()), "basis": basis, "evidence": ev, "sure": true})); };
        for c in a["chantiers"].as_array().into_iter().flatten() { let id = s(&self.state["chantiers"][s(c, "id")], "project"); if !id.is_empty() { set(&mut p, id, "CHANTIER", &format!("Chantier {}", s(c, "name"))); } } let mine = s(&self.state["places"][s(a, "key")], "project"); if !mine.is_empty() { p.retain(|x| x["sure"] == true); set(&mut p, mine, "MANUEL", "Choisi par vous"); }
        let pilot = !s(a, "terminal").is_empty() && a["alive"] == true || a["alive"] == true && a["live_kind"] == "background" && !s(a, "live_id").is_empty(); a["level"] = json!(if pilot { "PILOTABLE" } else if a["outside"] == true && p.is_empty() { "DETECTE" } else { "IDENTIFIE" });
        a["branch"] = json!(branch); a["repo"] = json!(r.map(|r| s(r, "family_name")).unwrap_or("")); a["worktree"] = json!(r.map(|r| s(r, "path")).unwrap_or("")); a["is_worktree"] = json!(r.is_some_and(|r| r["worktree"] == true)); a["machine"] = json!(crate::carte::machine()); a["projects"] = json!(p); a["works"] = json!(w);
    }
    pub fn chantiers(&self, agents: &[Value]) -> Vec<Value> {
        let paths = self.paths(); let mut ids: Vec<String> = self.state["chantiers"].as_object().into_iter().flatten().map(|x| x.0.clone()).collect(); for p in &self.projects { if !ids.iter().any(|i| i == s(p, "id")) { ids.push(s(p, "id").into()); } }
        let mut out: Vec<Value> = ids.iter().filter_map(|id| {
            let c = &self.state["chantiers"][id]; let p = self.projects.iter().find(|p| s(p, "id") == id); if p.is_none() && s(c, "name").is_empty() { return None; } let pick = |k: &str| { let a = s(c, k); if a.is_empty() { p.map(|p| s(p, k)).unwrap_or("") } else { a } };
            let mine: Vec<&Value> = agents.iter().filter(|a| a["chantiers"].as_array().into_iter().flatten().any(|x| s(x, "id") == id)).collect(); let n = |e: &str| mine.iter().filter(|a| s(a, "etat") == e).count();
            let dirs: Vec<Value> = paths.iter().filter(|x| &x.1 == id).map(|x| { let r = self.repos.iter().find(|r| norm(s(r, "path")) == x.0); let label = self.state["links"][format!("path:{}", x.0)]["label"].as_str().map(String::from).or(r.map(|r| s(r, "path").into())).unwrap_or(x.0.clone()); let present = r.is_some() || Path::new(&label).is_dir(); json!({"path": r.map(|r| s(r, "path").to_string()).unwrap_or(label), "basis": x.2, "present": present, "repo": r}) }).collect();
            let docs: Vec<Value> = self.state["links"].as_object().into_iter().flatten().filter(|(r, l)| l["to"].get(id).is_some() && ["mission:", "res:", "doc:"].iter().any(|k| r.starts_with(k))).map(|(r, l)| json!({"ref": r, "label": l["label"], "at": l["to"][id]["at"]})).collect();
            let last = mine.iter().filter_map(|a| a["updated_at"].as_f64()).chain(dirs.iter().filter_map(|d| d["repo"]["last_at"].as_f64())).fold(0.0, f64::max);
            Some(json!({"id": id, "name": pick("name"), "description": pick("description"), "notes": s(c, "notes"), "parent": s(c, "parent"), "project": s(c, "project"), "archived": c["archived"].as_bool().unwrap_or(p.is_some_and(|p| p["archived"] == true)), "next": c.get("next").cloned().unwrap_or(json!([])), "registry": p.is_some(), "dirs": dirs, "linked": docs, "agents": mine.len(), "attend": n("ATTEND"), "travaille": n("TRAVAILLE"), "ouvert": n("OUVERT"), "last_at": if last > 0.0 { json!(last) } else { Value::Null }, "last": mine.first().map(|a| json!({"key": a["key"], "name": a["name"], "label": a["label"], "target": a["target"], "etat": a["etat"], "updated_at": a["updated_at"]}))}))
        }).collect(); out.sort_by(|a, b| b["last_at"].as_f64().unwrap_or(0.0).total_cmp(&a["last_at"].as_f64().unwrap_or(0.0))); out
    }
    /// « À ranger » : chaque proposition dit le fait observé qui la fonde. Rien n'est appliqué sans confirmation.
    pub fn sort_out(&self, agents: &[Value]) -> Value {
        let paths = self.paths(); let refused = |r: &str, c: &str| self.state["refused"].get(format!("{r}|{c}")).is_some(); let held = |p: &str| -> Vec<&str> { paths.iter().filter(|x| under(p, &x.0)).map(|x| x.1.as_str()).collect() };
        let mut fam: BTreeMap<String, Vec<&Value>> = BTreeMap::new(); for r in self.repos.iter().filter(|r| r["deep"] != true) { fam.entry(s(r, "family").into()).or_default().push(r); }
        let free: Vec<&Value> = agents.iter().filter(|a| a["agent"] == true && a["chantiers"].as_array().is_none_or(Vec::is_empty)).collect(); let mut families = vec![];
        for (k, rs) in &fam {
            let owner = rs.iter().flat_map(|r| held(s(r, "path"))).next(); let rows: Vec<Value> = rs.iter().filter(|r| held(s(r, "path")).is_empty() && !refused(&format!("path:{}", norm(s(r, "path"))), "")).map(|r| (*r).clone()).collect(); if rows.is_empty() { continue; }
            let n = free.iter().filter(|a| rows.iter().any(|r| under(s(a, "cwd"), s(r, "path")))).count(); let last = rows.iter().filter_map(|r| r["last_at"].as_f64()).fold(0.0, f64::max);
            families.push(json!({"key": k, "name": rs[0]["family_name"], "remote": rs[0]["remote"], "repos": rows, "agents": n, "last_at": last, "chantier": owner.map(|o| json!({"id": o, "name": self.chantier_name(o)})), "evidence": if s(rs[0], "remote").is_empty() { "Même dépôt local, copies de travail comprises" } else { "Même adresse distante « origin »" }}));
        }
        families.sort_by(|a, b| (b["agents"].as_u64(), b["last_at"].as_f64().map(|x| x as i64)).cmp(&(a["agents"].as_u64(), a["last_at"].as_f64().map(|x| x as i64))));
        let names: Vec<(String, String)> = self.repos.iter().map(|r| (s(r, "name").to_lowercase(), s(r, "family").to_string())).filter(|x| x.0.len() >= 6 && x.0.contains(['-', '_'])).collect();
        let sessions: Vec<Value> = free.iter().filter(|a| !refused(s(a, "key"), "")).map(|a| {
            let r = s(a, "key"); let mut sug: Vec<Value> = vec![]; let text = format!("{} {}", s(a, "native_title"), s(a, "objective")).to_lowercase(); let cwd = s(a, "cwd");
            let mut add = |family: &str, ev: String, strong: bool| { let owner = fam.get(family).into_iter().flatten().flat_map(|r| held(s(r, "path"))).next(); let (kind, id, name) = match owner { Some(o) => ("chantier", o.to_string(), self.chantier_name(o)), None => ("famille", family.to_string(), fam.get(family).map(|r| s(r[0], "family_name").to_string()).unwrap_or_default()) }; if !refused(r, &id) && !sug.iter().any(|x| s(x, "id") == id) && sug.len() < 3 { sug.push(json!({"kind": kind, "id": id, "name": name, "evidence": ev, "strong": strong})); } };
            if let Some(x) = self.repos.iter().filter(|x| under(cwd, s(x, "path"))).max_by_key(|x| s(x, "path").len()) { add(s(x, "family"), format!("Travaille dans le dépôt {}", s(x, "name")), true); }
            for (n, f) in &names { if text.contains(n.as_str()) { add(f, format!("Son texte cite « {n} »"), false); } }
            let mut v = json!({"suggestions": sug}); for k in ["key", "tool", "label", "id", "name", "name_kind", "native_title", "objective", "cwd", "updated_at", "etat", "target"] { v[k] = a[k].clone(); } v }).collect();
        let mut dirs: BTreeMap<String, (String, usize)> = BTreeMap::new(); let h = norm(&home()); for a in &free { let c = s(a, "cwd"); if !c.is_empty() && norm(c) != h && !self.repos.iter().any(|r| under(c, s(r, "path"))) && !refused(&format!("path:{}", norm(c)), "") { let e = dirs.entry(norm(c)).or_insert((c.into(), 0)); e.1 += 1; } }
        json!({"families": families, "sessions": sessions, "folders": dirs.values().map(|d| json!({"path": d.0, "name": base(&d.0), "agents": d.1, "evidence": "Dossier de travail déclaré par ces conversations"})).collect::<Vec<_>>(), "repos": self.repos.len(), "families_total": fam.len()})
    }
}
pub fn history(state: &Value) -> Vec<Value> { state["history"].as_array().into_iter().flatten().map(|h| json!({"id": h["id"], "at": h["at"], "label": h["label"], "count": h["count"]})).collect() }

#[cfg(test)]
mod tests {
    use super::*;
    fn tmp() -> PathBuf { let p = std::env::temp_dir().join(format!("obsidia-org-{}", random_hex(4))); fs::create_dir_all(&p).unwrap(); p }
    fn view<'a>(o: &Org, sessions: &'a [Value], terminals: Vec<Value>, repos: Vec<Value>) -> View<'a> { View { state: o.read(), projects: vec![json!({"id": "PROJ-1", "name": "Du registre", "repos": [], "folders": ["C:\\reg"]})], sessions, terminals, repos: Arc::new(repos), outside: vec![] } }
    #[test]
    fn noms_alias_natif_propose() {
        assert_eq!(name_of(Some("Mon nom"), "claude", "x", "", "i"), ("Mon nom".into(), "ALIAS")); assert_eq!(name_of(None, "claude", "Refonte", "", "i").1, "NATIF");
        assert_eq!(name_of(None, "codex", "Below is a conversation log between", "C:\\a\\labo", "i"), ("Codex dans labo".into(), "PROPOSE")); assert_eq!(name_of(None, "agy", "", "", "i").1, "PROPOSE");
    }
    #[test]
    fn dossiers_voisins_non_confondus() { assert!(under("C:/A/b/c", "c:\\a\\B\\")); assert!(!under("C:\\a\\bc", "C:\\a\\b")); assert!(!under("C:\\a", "")); assert!(key("path:C:\\").is_err()); assert!(key("autre:x").is_err()); }
    #[test]
    fn adresses_sans_identifiant() { assert_eq!(clean_url("https://quelquun:motdepasse@github.com/o/d.git"), "github.com/o/d"); assert_eq!(clean_url("git@github.com:o/d.git"), "github.com/o/d"); assert_eq!(clean_url("https://github.com/o/d"), "github.com/o/d"); }
    #[test]
    fn lot_annulation_et_rattachements() {
        let d = tmp(); let o = Org::new(&d); let known = HashSet::from(["PROJ-1".to_string()]);
        let r = o.apply(&json!({"label": "Ranger", "actions": [{"op": "chantier", "tmp": "a", "name": "Alpha"}, {"op": "chantier", "tmp": "b", "name": "Bêta", "parent": "@a"}, {"op": "lier", "ref": "path:C:\\w\\alpha", "chantier": "@a", "basis": "SUGGESTION"}, {"op": "alias", "ref": "session:claude:abc", "name": "Mon alias"}]}), &known).unwrap(); let (a, b) = (s(&r["made"], "a").to_string(), s(&r["made"], "b").to_string());
        // Un lot refusé ne laisse aucune trace.
        assert!(o.apply(&json!({"actions": [{"op": "alias", "ref": "session:claude:z", "name": "Z"}, {"op": "lier", "ref": "path:C:\\w\\z", "chantier": "CH-absent"}]}), &known).is_err()); assert!(o.read()["alias"].get("session:claude:z").is_none());
        assert_eq!(o.apply(&json!({"actions": [{"op": "chantier", "id": a, "parent": b}]}), &known).unwrap_err().1, "PARENT_CYCLE"); assert_eq!(o.apply(&json!({"actions": [{"op": "supprimer", "id": a}]}), &known).unwrap_err().1, "HAS_SUBPROJECTS"); assert_eq!(o.apply(&json!({"actions": [{"op": "supprimer", "id": "PROJ-1"}]}), &known).unwrap_err().1, "P1_PROJECT_NOT_REMOVABLE_HERE");
        let cards = [json!({"id": "abc", "tool": "claude", "title": "Titre natif", "cwd": "C:\\w\\alpha\\src", "updated_at": 20.0, "live": false, "live_known": true, "parent_id": "", "subagents": 0}), json!({"id": "r1", "tool": "codex", "title": "x", "cwd": "C:\\reg", "updated_at": 10.0, "live": null, "live_known": false, "parent_id": ""}), json!({"id": "sub", "tool": "codex", "title": "enfant", "cwd": "C:\\reg", "updated_at": 9.0, "parent_id": "r1"})];
        let v = view(&o, &cards, vec![], vec![]); let ag = v.agents(); assert_eq!(ag.len(), 2); assert_eq!((s(&ag[0], "name"), s(&ag[0], "native_title"), s(&ag[0], "etat")), ("Mon alias", "Titre natif", "REPRENDRE")); assert_eq!(s(&ag[0]["chantiers"][0], "basis"), "DOSSIER"); assert_eq!(s(&ag[1]["chantiers"][0], "id"), "PROJ-1");
        let ch = v.chantiers(&ag); assert_eq!(ch.len(), 3); assert_eq!(ch.iter().find(|c| s(c, "id") == a).unwrap()["agents"], 1);
        // Refus : le rattachement déduit du dossier disparaît, et l'annulation le rend.
        o.apply(&json!({"label": "Refus", "actions": [{"op": "refuser", "ref": "session:claude:abc", "chantier": a}]}), &known).unwrap(); assert!(view(&o, &cards, vec![], vec![]).agents()[0]["chantiers"].as_array().unwrap().is_empty()); assert_eq!(o.undo("").unwrap()["undone"], "Refus"); assert_eq!(view(&o, &cards, vec![], vec![]).agents()[0]["chantiers"].as_array().unwrap().len(), 1);
        o.undo("").unwrap(); assert!(o.read()["chantiers"].as_object().unwrap().is_empty()); assert!(o.undo("").is_err()); fs::remove_dir_all(d).unwrap();
    }
    #[test]
    fn programme_exterieur_rapproche_ou_seulement_detecte() {
        let d = tmp(); let o = Org::new(&d); let old = now() - 9000.0; let c = [json!({"id": "conv-0001", "tool": "agy", "title": "Longue mission", "cwd": "C:\\w", "updated_at": old, "parent_id": ""}), json!({"id": "conv-0002", "tool": "agy", "title": "Autre", "cwd": "C:\\w", "updated_at": old - 1.0, "parent_id": ""})];
        let e = |pid: u32, tool: &str, cwd: &str, id: &str| json!({"pid": pid, "tool": tool, "agent": true, "started_at": old - 500.0, "cwd": cwd, "session": id, "service": false, "window": "WindowsTerminal.exe"}); let mut v = view(&o, &c, vec![], vec![]); v.outside = vec![e(7, "agy", "C:\\w", "conv-0002"), e(8, "hermes", "C:\\ailleurs", "")];
        let a = v.agents(); assert_eq!(a.len(), 3); let g = |k: &str| a.iter().find(|x| s(x, "key") == k).unwrap(); assert_eq!((s(g("session:agy:conv-0002"), "etat"), g("session:agy:conv-0002")["pid"].as_u64()), ("OUVERT", Some(7))); assert_eq!(s(g("session:agy:conv-0001"), "etat"), "REPRENDRE");
        let h = g("programme:8"); assert_eq!((s(h, "level"), s(h, "etat"), &h["resume"]), ("DETECTE", "INCONNU", &json!(false))); assert!(a.iter().all(|x| s(x, "level") != "PILOTABLE")); fs::remove_dir_all(d).unwrap();
    }
    #[test]
    fn projet_choisi_par_le_fondateur_l_emporte() {
        let d = tmp(); let o = Org::new(&d); let k = HashSet::new(); let c = [json!({"id": "a1", "tool": "agy", "title": "Suite Jarvis", "cwd": "", "updated_at": 3.0, "parent_id": ""})]; let p = |o: &Org| view(o, &c, vec![], vec![]).agents()[0]["projects"].clone(); assert_eq!((s(&p(&o)[0], "id"), &p(&o)[0]["sure"]), ("jarvis", &json!(false)));
        o.apply(&json!({"actions": [{"op": "situer", "ref": "session:agy:a1", "project": "brody"}]}), &k).unwrap(); assert_eq!((p(&o).as_array().unwrap().len(), s(&p(&o)[0], "id"), s(&p(&o)[0], "basis")), (1, "brody", "MANUEL")); assert_eq!(o.apply(&json!({"actions": [{"op": "situer", "ref": "session:agy:a1", "project": "inconnu"}]}), &k).unwrap_err().1, "PROJECT_UNKNOWN");
        assert_eq!(view(&o, &c, vec![], vec![]).agents()[0]["native_title"], "Suite Jarvis"); o.undo("").unwrap(); assert_eq!(s(&p(&o)[0], "id"), "jarvis"); fs::remove_dir_all(d).unwrap();
    }
    #[test]
    fn terminal_et_journal_ne_font_qu_une_ligne() {
        let d = tmp(); let o = Org::new(&d); let c = [json!({"id": "n1", "tool": "claude", "title": "T", "cwd": "C:\\x", "updated_at": 1.0, "live": true, "live_known": true, "live_state": "busy", "parent_id": ""})]; let t = json!({"id": "t1", "kind": "claude", "agent": true, "label": "Claude Code", "title": "Claude Code", "native_id": "n1", "alive": true, "activity": "WAITING", "cwd": "C:\\x", "created_at": 1.0, "waiting": {"kind": "PERMISSION"}});
        let a = view(&o, &c, vec![t.clone()], vec![]).agents(); assert_eq!(a.len(), 1); assert_eq!((s(&a[0], "etat"), s(&a[0], "terminal"), s(&a[0], "name")), ("ATTEND", "t1", "T")); let mut f = t; f["alive"] = json!(false); f["state"] = json!("ENDED"); let a = view(&o, &c, vec![f], vec![]).agents(); assert_eq!((a.len(), s(&a[0], "etat")), (1, "TRAVAILLE")); fs::remove_dir_all(d).unwrap();
    }
    #[test]
    fn suggestions_fondees_et_refusables() {
        let d = tmp(); let o = Org::new(&d); let known = HashSet::new(); let rs = vec![json!({"path": "C:\\w\\mon-depot", "name": "mon-depot", "family": "github.com/o/mon-depot", "family_name": "mon-depot", "remote": "github.com/o/mon-depot", "last_at": 5.0}), json!({"path": "C:\\w\\mon-depot-2", "name": "mon-depot-2", "family": "github.com/o/mon-depot", "family_name": "mon-depot", "remote": "github.com/o/mon-depot", "last_at": 6.0})];
        let c = [json!({"id": "a1", "tool": "codex", "title": "Libre", "cwd": "C:\\w\\mon-depot-2\\src", "updated_at": 3.0, "parent_id": ""}), json!({"id": "a2", "tool": "agy", "title": "Relire mon-depot", "cwd": "", "updated_at": 2.0, "parent_id": ""}), json!({"id": "a3", "tool": "agy", "title": "Rien à voir", "cwd": "C:\\divers", "updated_at": 1.0, "parent_id": ""})];
        let v = view(&o, &c, vec![], rs.clone()); let a = v.agents(); let x = v.sort_out(&a); assert_eq!(x["families"].as_array().unwrap().len(), 1); assert_eq!(x["families"][0]["repos"].as_array().unwrap().len(), 2); assert_eq!(x["families"][0]["agents"], 1); assert_eq!(x["sessions"][0]["suggestions"][0]["strong"], true); assert_eq!(x["sessions"][1]["suggestions"][0]["strong"], false); assert!(x["sessions"][2]["suggestions"].as_array().unwrap().is_empty()); assert_eq!(x["folders"].as_array().unwrap().len(), 1);
        o.apply(&json!({"actions": [{"op": "refuser", "ref": "session:codex:a1", "chantier": "github.com/o/mon-depot"}, {"op": "refuser", "ref": "session:agy:a3", "chantier": ""}]}), &known).unwrap(); let v = view(&o, &c, vec![], rs); let a = v.agents(); let x = v.sort_out(&a); assert_eq!(x["sessions"].as_array().unwrap().len(), 2); assert!(x["sessions"][0]["suggestions"].as_array().unwrap().is_empty()); fs::remove_dir_all(d).unwrap();
    }
    #[test]
    fn depot_lu_sans_git() {
        let d = tmp(); let r = d.join("depot"); fs::create_dir_all(r.join(".git").join("logs")).unwrap(); fs::write(r.join(".git").join("HEAD"), "ref: refs/heads/travail\n").unwrap(); fs::write(r.join(".git").join("config"), "[core]\n\tbare = false\n[remote \"origin\"]\n\turl = https://github.com/o/Depot.git\n").unwrap(); fs::write(r.join(".git").join("logs").join("HEAD"), "0 1 Nom <m@x> 1797000000 +0100\tcommit: essai\n").unwrap();
        let v = repo(&r).unwrap(); assert_eq!((s(&v, "branch"), s(&v, "family"), v["last_at"].as_f64(), s(&v, "last_what")), ("travail", "github.com/o/depot", Some(1797000000.0), "commit: essai")); assert!(repo(&d).is_none()); fs::remove_dir_all(d).unwrap();
    }
    /// Chaque état dit sur quoi il repose, et une conversation garde la trace des terminaux d'Obsidia qui l'ont tenue.
    #[test]
    fn etat_dit_sa_preuve_et_son_origine() {
        let d = tmp(); let o = Org::new(&d); let card = |id: &str, live: bool, st: &str| json!({"tool": "claude", "id": id, "title": id, "cwd": "C:\\x", "parent_id": "", "live": live, "live_known": true, "live_state": st, "updated_at": now() - 9000.0});
        let c = vec![card("aaaa", true, "busy"), card("bbbb", false, "")]; let t = |id: &str, native: &str, agent: bool, alive: bool, act: &str, basis: &str, st: &str| json!({"id": id, "kind": if agent { "claude" } else { "powershell" }, "native_id": native, "agent": agent, "alive": alive, "activity": act, "basis": basis, "state": st, "title": id, "label": "L", "cwd": "C:\\x", "created_at": now(), "ended_at": now()});
        let a = view(&o, &c, vec![t("t1", "bbbb", true, false, "ENDED", "process", "COMPLETED"), t("t2", "", false, true, "WORKING", "output", "RUNNING"), t("t3", "", false, false, "ENDED", "process", "FAILED")], vec![]).agents(); let g = |k: &str| a.iter().find(|x| s(x, "key") == k).unwrap();
        assert_eq!((s(g("session:claude:aaaa"), "etat"), s(g("session:claude:aaaa"), "etat_base")), ("TRAVAILLE", "OUTIL")); assert_eq!((s(g("session:claude:bbbb"), "etat"), &g("session:claude:bbbb")["obsidia"]), ("REPRENDRE", &json!(["t1"])));
        // Un terminal qui affiche du texte reste « ouvert » : une sortie n'est pas un agent au travail.
        assert_eq!((s(g("terminal:t2"), "etat"), s(g("terminal:t2"), "etat_base")), ("OUVERT", "SORTIE")); assert_eq!(g("terminal:t3")["failed"], json!(true)); fs::remove_dir_all(d).unwrap();
    }
}
