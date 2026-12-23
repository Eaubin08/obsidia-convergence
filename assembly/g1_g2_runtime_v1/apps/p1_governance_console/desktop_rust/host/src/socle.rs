//! Passerelle vers le socle natif P1. Elle vérifie le commit, transmet la commande choisie par le Fondateur et rend la réponse telle quelle.
//! Elle ne décide rien, ne réécrit aucune règle métier et n'ouvre jamais la clé K1.
use crate::{files, sys, util::{fail, now, random_hex, read_json, run, s, Fail, Lock, Res, NO_WINDOW}};
use serde_json::{json, Map, Value};
use std::{collections::HashMap, fs, io::{Read, Write}, os::windows::process::CommandExt, path::{Component, Path, PathBuf}, process::{Command, Stdio}, sync::{atomic::{AtomicBool, AtomicU32, Ordering::Relaxed}, Arc, Mutex}, time::Duration};

/// Commit de la transmission du 24/12. Un autre commit se choisit dans `obsidia.json` (clé `socle_commit`), jamais tout seul.
pub const COMMIT: &str = "1347b0deee05f1915ba4a222d8e7be146dbcd5fb";
const RUNTIME: &str = "assembly/g1_g2_runtime_v1";
const REFS: &str = "assembly/g1_g2_runtime_v1/apps/p1_governance_console/reference";
const DIR: &str = "P1_CONSOLIDATION/00_DIRECTION";
/// Documents du socle que l'interface peut lire. Liste fermée.
const DOCS: &[(&str, &str, &str)] = &[("reference", DIR, "P1_FUNCTION_REFERENCE_V1.json"), ("dossier", DIR, "P1_INTERFACE_CONNECTION_DOSSIER_V1.json"), ("parcours", REFS, "P1_FEATURE_JOURNEYS.json"), ("reste", REFS, "P1_REMAINING_WORK_V1.json")];

const KEEP: usize = 4 << 20;
const HEAVY_FREE: u64 = 6 << 30;
/// Options qui nomment un fichier écrit par la commande : toujours dans le laboratoire.
const OUT: &[&str] = &["--sortie", "--output", "--output-dir", "--db", "--registry-db", "--replay-db", "--journal", "--ecrire", "--conserver-rapports", "--signer-public-key-output"];
/// Options qui nomment un fichier lu. Un nom court est cherché dans le laboratoire.
const IN: &[&str] = &["--fichier", "--entree", "--input", "--request", "--besoin", "--mandat", "--etat", "--temoin", "--temoin-courant", "--organisation", "--source-fichier", "--source-actuelle", "--tests", "--execution-dir", "--stores-dir", "fichier", "modele", "mesure", "candidats"];

pub struct Run { pub id: String, zone: String, cmd: String, argv: Vec<String>, at: f64, end: Mutex<f64>, code: Mutex<Option<i32>>, pid: AtomicU32, stopped: AtomicBool, out: Mutex<Vec<u8>>, cut: AtomicBool, heavy: bool }
impl Run { fn view(&self, text: bool) -> Value { let code = *self.code.get(); let mut v = json!({"id": self.id, "zone": self.zone, "commande": self.cmd, "argv": self.argv, "at": self.at, "fin": if code.is_some() { Some(*self.end.get()) } else { None }, "code": code, "arretee": self.stopped.load(Relaxed), "tronquee": self.cut.load(Relaxed)}); if text { v["texte"] = json!(String::from_utf8_lossy(&self.out.get())); } v } }
pub struct Socle { pub root: Option<PathBuf>, python: PathBuf, commit: String, pub lab: PathBuf, calls: PathBuf, runs: Mutex<Vec<Arc<Run>>>, refs: Mutex<HashMap<String, Arc<Value>>> }

/// Ce que l'interface peut faire d'une commande, avec la raison en clair quand elle ne la lance pas.
pub fn permission(zone: &str, cmd: &str) -> Result<&'static str, &'static str> {
    const SIGN: &str = "Signature, ratification ou admission : ce geste vous appartient, avec votre propre clé.";
    const STATE: &str = "Inscrit, suspend ou révoque une confiance ou une règle : ce geste demande une décision hors de l’interface.";
    match zone {
        "fonctions" if cmd == "fondateur k1-rejouer" => Err("Cette commande ouvre votre clé K1. L’interface ne la lance jamais."),
        "fonctions" if cmd == "parcours" => Ok("LABORATOIRE"),
        "fonctions" | "organisation" | "gouvernance" | "zones" | "commandes" => Ok("DIRECTE"), "demo" => Ok("LONGUE"),
        "approbation-pre" => Err("L’accord PRE se donne dans un vrai terminal, après lecture du changement exact."),
        "produit" => Err("Ces lectures passent par le service P1 : elles sont déjà dans les pages P1 et Connexions."),
        "qualification" if cmd == "verifier" => Ok("LONGUE"),
        "qualification" => Ok("DIRECTE"), "rejeu-consolide" | "rejeu-s34" => Ok("LONGUE"),
        "admin" => { let (a, b) = cmd.split_once(' ').unwrap_or((cmd, "")); match a {
            "founder" if b.starts_with("signature-") || b.starts_with("g4p-") || b == "genesis" || b.starts_with("g4q-") && !["g4q-verify", "g4q-policy-verify-candidate"].contains(&b) => Err(SIGN),
            "founder" if ["mandate-registration-receipt-lab-emit", "mandate-consume", "mandate-stage"].contains(&b) => Err("Émet un reçu ou consomme un mandat : l’interface ne fabrique pas d’attestation."),
            "trust" if ["lab-init", "lab-prepare", "register", "suspend", "revoke"].contains(&b) => Err(STATE),
            "verifier" | "sigma" if ["register", "suspend", "revoke"].contains(&b) => Err(STATE),
            "create" if b == "prepare" => Err("Prépare une écriture gouvernée réelle : à lancer par vous, après décision."),
            _ => Ok("DIRECTE") } }
        _ => Err("Zone inconnue de l’interface."),
    }
}
fn text(v: &Value) -> Vec<String> { match v { Value::Array(l) => l.iter().flat_map(text).collect(), Value::String(t) if !t.is_empty() => vec![t.clone()], Value::Number(n) => vec![n.to_string()], _ => vec![] } }
/// `--sources` nomme des dossiers réels pour le rejeu S34, mais des chemins autorisés du dépôt pour un projet Obsidure.
fn read_from(zone: &str, n: &str) -> bool { IN.contains(&n) || zone == "rejeu-s34" && n == "--sources" }
fn up(t: &str) -> bool { t.split(['/', '\\']).any(|x| x == "..") }

impl Socle {
    pub fn new(root: Option<PathBuf>, commit: Option<String>, python: PathBuf, data: &Path) -> Self { let d = files::plain(&data.join("socle")); Self { root: root.map(|r| files::plain(&r)),  python, commit: commit.unwrap_or_else(|| COMMIT.into()), lab: d.join("laboratoire"), calls: d.join("appels"), runs: Default::default(), refs: Default::default() } }
    fn git(&self, root: &Path, args: &[&str]) -> Option<String> { let g = which::which("git").ok()?; let r = root.to_string_lossy().into_owned(); let mut a = vec!["--no-optional-locks", "-C", &r]; a.extend(args); let (c, o, _) = run(&g, &a, None, Duration::from_secs(120), &[])?; (c == 0).then(|| String::from_utf8_lossy(&o).trim_end().to_string()) }
    /// Le socle n'est utilisé que si son dossier porte exactement le commit attendu, sans fichier suivi modifié.
    pub fn check(&self) -> Value {
        let no = |r: &str, x: Value| { let mut v = json!({"ok": false, "raison": r, "chemin": self.root, "attendu": self.commit}); if let (Some(a), Some(b)) = (v.as_object_mut(), x.as_object()) { a.extend(b.clone()); } v };
        let Some(root) = &self.root else { return no("NON_CONFIGURE", json!({})) }; if !root.join(RUNTIME).join("obsidia_p1_cli_v1.py").is_file() { return no("ABSENT", json!({})); }
        let Some(head) = self.git(root, &["rev-parse", "HEAD"]) else { return no("GIT_ILLISIBLE", json!({})) }; if head != self.commit { return no("AUTRE_COMMIT", json!({"trouve": head})); }
        match self.git(root, &["status", "--porcelain", "--untracked-files=no"]) { None => no("GIT_ILLISIBLE", json!({"trouve": head})), Some(t) if !t.is_empty() => no("MODIFIE", json!({"trouve": head, "modifies": t.lines().take(20).collect::<Vec<_>>()})), _ => json!({"ok": true, "chemin": root, "attendu": self.commit, "trouve": head, "laboratoire": self.lab}) }
    }
    fn ready(&self) -> Res<&PathBuf> { let c = self.check(); if c["ok"] == true { Ok(self.root.as_ref().unwrap()) } else { fail(409, &format!("SOCLE_{}", s(&c, "raison"))) } }
    /// Dossier des modules natifs pour le service P1, seulement si le socle est conforme.
    pub fn assembly(&self) -> Option<PathBuf> { (self.check()["ok"] == true).then(|| files::plain(&self.root.as_ref().unwrap().join(RUNTIME))) }
    pub fn doc(&self, name: &str) -> Res<Arc<Value>> {
        let Some((_, d, f)) = DOCS.iter().find(|x| x.0 == name) else { return fail(404, "DOCUMENT_UNKNOWN") }; let root = self.ready()?;
        if let Some(v) = self.refs.get().get(name) { return Ok(v.clone()); } let v = read_json(&root.join(d).join(f)); if v.is_null() { return fail(502, "DOCUMENT_UNREADABLE"); } let v = Arc::new(v); self.refs.get().insert(name.into(), v.clone()); Ok(v)
    }
    /// Commandes telles que le socle les décrit ; l'interface n'ajoute que sa propre permission de lancer.
    pub fn commands(&self) -> Res<Value> {
        let r = self.doc("reference")?; let mut l = vec![]; let mut add = |z: &str, name: &str, c: &Value, effet: &Value| { let p = permission(z, name); let mut v = c.clone(); let ps: Vec<Value> = c["parametres"].as_array().cloned().unwrap_or_default().into_iter().map(|mut x| { let n = s(&x, "nom").to_string(); x["fichier"] = json!(if OUT.contains(&n.as_str()) { "ECRIT" } else if read_from(z, &n) { "LU" } else { "" }); x }).filter(|x| s(x, "nom") != "--sans-confinement").collect(); v["parametres"] = json!(ps); v["zone"] = json!(z); v["nom"] = json!(name); v["id"] = json!(format!("{z}/{name}")); v["effet"] = effet.clone(); v["lancer"] = json!(p.ok()); v["refus"] = json!(p.err()); l.push(v); };
        if let Some(m) = r["zone_fonctions"].as_object() { for (k, c) in m { add("fonctions", k, c, &c["effet"]); } }
        if let Some(z) = r["zones_natives"].as_object() { for (k, x) in z { for c in x["commandes"].as_array().into_iter().flatten() { let n = s(c, "commande"); add(k, if n.starts_with('(') { "" } else { n }, c, &c["effet_d_apres_les_parametres"]); } } }
        for (z, t) in [("zones", "Lister les zones de la porte unique."), ("commandes", "Lister toutes les commandes."), ("demo", "Dérouler la démonstration officielle dans une copie jetable.")] { add(z, "", &json!({"resume": t, "parametres": []}), &json!("LECTURE")); }
        let zones: Map<String, Value> = r["zones_natives"].as_object().into_iter().flatten().map(|(k, x)| { let mut x = x.clone(); if let Some(o) = x.as_object_mut() { o.remove("commandes"); } (k.clone(), x) }).collect();
        Ok(json!({"commandes": l, "zones": zones, "conventions": r["conventions"], "laboratoire": self.lab}))
    }
    /// Un chemin écrit reste dans le laboratoire ; un nom court y est rangé.
    fn inside(&self, raw: &str) -> Res<PathBuf> { if up(raw) || raw.contains('\0') { return fail(422, "PATH_INVALID"); } let p = PathBuf::from(raw.replace('/', "\\")); let p = if p.is_absolute() { p } else if p.components().all(|c| matches!(c, Component::Normal(_))) { self.lab.join(p) } else { return fail(422, "PATH_INVALID") }; let low = |x: &Path| x.to_string_lossy().to_lowercase();
        if !Path::new(&low(&p)).starts_with(low(&self.lab)) || p.to_string_lossy().chars().skip(2).any(|c| c == ':') { return fail(422, "OUTPUT_MUST_STAY_IN_LAB"); }
        // Un lien posé dans le laboratoire ne doit pas mener ailleurs.
        let mut a = p.clone(); while !a.exists() { if !a.pop() { return fail(422, "PATH_INVALID"); } } let real = dunce::canonicalize(&a).map_err(|_| Fail(422, "PATH_INVALID".into()))?; let lab = dunce::canonicalize(&self.lab).map_err(|_| Fail(422, "PATH_INVALID".into()))?; if real.starts_with(&lab) { Ok(p) } else { fail(422, "OUTPUT_MUST_STAY_IN_LAB") } }
    fn readable(&self, raw: &str) -> Res<String> { let p = PathBuf::from(raw); let p = if p.is_absolute() { p } else { self.inside(raw)? }; files::resolve(&p.to_string_lossy()).map(|p| files::show(&p)).map_err(|e| if e.1 == "PATH_NOT_FOUND" { Fail(404, format!("INPUT_NOT_FOUND: {raw}")) } else { e }) }
    /// Construit la ligne exacte. Aucun interpréteur de commandes : chaque valeur est un argument séparé, attaché à son option.
    pub fn argv(&self, zone: &str, cmd: &str, values: &Value) -> Res<Vec<String>> {
        permission(zone, cmd).or_else(|_| fail(403, "COMMAND_NOT_LAUNCHED_FROM_INTERFACE"))?; let all = self.commands()?; let id = format!("{zone}/{cmd}"); let Some(c) = all["commandes"].as_array().unwrap().iter().find(|c| s(c, "id") == id) else { return fail(404, "COMMAND_UNKNOWN") }; self.line(zone, cmd, &c["parametres"], s(c, "effet"), values)
    }
    fn line(&self, zone: &str, cmd: &str, params: &Value, effet: &str, values: &Value) -> Res<Vec<String>> {
        let mut a: Vec<String> = vec![zone.into()]; if zone == "fonctions" { a.extend(["--base".into(), files::show(&self.lab)]); } a.extend(cmd.split_whitespace().map(String::from)); let (mut pos, mut opt) = (vec![], vec![]); let none = Map::new(); let vals = values.as_object().unwrap_or(&none); let ps: Vec<&Value> = params.as_array().into_iter().flatten().collect();
        if let Some(k) = vals.keys().find(|k| !ps.iter().any(|p| s(p, "nom") == k.as_str())) { return fail(422, &format!("OPTION_UNKNOWN: {k}")); }
        // Les commandes qui versionnent une organisation réécrivent leur fichier d'entrée : il doit donc être dans le laboratoire.
        let rewrites = zone == "fonctions" && effet.contains("CRIT") && vals.get("--sortie").is_none_or(|v| text(v).is_empty()) && cmd != "diagnostic";
        for p in ps { let n = s(p, "nom"); let Some(v) = vals.get(n) else { continue }; if p["drapeau"] == true { if v == &json!(true) { opt.push(n.to_string()); } continue; }
            for t in text(v) { if t.contains('\0') { return fail(422, "VALUE_INVALID"); }
                if (zone == "admin") && (cmd == "pre" || cmd == "post") && n == "action" && t != "status" { return fail(403, "COMMAND_NOT_LAUNCHED_FROM_INTERFACE"); }
                let t = if OUT.contains(&n) || n == "--entree" && rewrites { let p = self.inside(&t)?; if let Some(d) = p.parent() { fs::create_dir_all(d).map_err(|_| Fail(500, "LAB_NOT_WRITABLE".into()))?; } files::show(&p) } else if read_from(zone, n) { self.readable(&t)? } else if Path::new(&t).is_absolute() { self.readable(&t)? }
                    else if zone == "admin" && !up(&t) && t.contains('.') && self.inside(&t).is_ok_and(|p| p.exists()) { self.readable(&t)? } else if up(&t) && !t.contains(char::is_whitespace) { return fail(422, "PATH_INVALID") } else { t };
                if p["positionnel"] == true { if t.starts_with('-') { return fail(422, "VALUE_INVALID"); } pos.push(t); } else { opt.push(format!("{n}={t}")); } } }
        a.extend(pos); a.extend(opt); Ok(a)
    }
    /// Lance la commande et rend tout de suite son numéro ; la page suit la sortie. Aucune limite de temps : une commande longue s'arrête à la demande.
    pub fn launch(self: &Arc<Self>, b: &Value) -> Res<Value> {
        let (zone, cmd) = (s(b, "zone").to_string(), s(b, "commande").to_string()); let heavy = permission(&zone, &cmd) == Ok("LONGUE"); let root = self.ready()?.clone(); fs::create_dir_all(&self.lab).and_then(|_| fs::create_dir_all(&self.calls)).map_err(|_| Fail(500, "LAB_NOT_WRITABLE".into()))?; let argv = self.argv(&zone, &cmd, &b["valeurs"])?;
        let input = s(b, "stdin").to_string(); let wants = argv.iter().any(|x| x == "--stdin"); if wants { if input.len() > 65536 { return fail(422, "STDIN_TOO_LARGE"); } if serde_json::from_str::<Value>(&input).is_err() { return fail(422, "STDIN_NOT_JSON"); } }
        if !self.python.is_file() { return fail(503, "P1_SERVICE_PYTHON_NOT_FOUND"); }
        let mut runs = self.runs.get(); let live: Vec<_> = runs.iter().filter(|r| r.code.get().is_none()).cloned().collect(); if live.len() >= 4 { return fail(429, "TOO_MANY_RUNNING"); }
        if heavy { if live.iter().any(|r| r.heavy) { return fail(429, "LONG_COMMAND_ALREADY_RUNNING"); } let tmp = std::env::temp_dir(); if free(&tmp).is_some_and(|f| f < HEAVY_FREE) { return fail(507, "DISK_SPACE_LOW"); } }
        let rt = root.join(RUNTIME); let shut = self.lab.with_file_name("isole"); fs::create_dir_all(&shut).map_err(|_| Fail(500, "LAB_NOT_WRITABLE".into()))?;
        let mut c = Command::new(&self.python); c.args(["-X", "utf8", "-B"]).arg(rt.join("obsidia_p1_cli_v1.py")).args(&argv).current_dir(&rt).creation_flags(NO_WINDOW).stdin(if wants { Stdio::piped() } else { Stdio::null() }).stdout(Stdio::piped()).stderr(Stdio::piped());
        for (k, _) in std::env::vars_os() { if k.to_string_lossy().to_uppercase().starts_with("OBSIDIA_") { c.env_remove(k); } } c.env("PYTHONUTF8", "1").env("PYTHONDONTWRITEBYTECODE", "1").env("OBSIDIA_P1_LAB", &self.lab);
        // La clé K1 et les jetons vivent sous ces dossiers : les commandes reçoivent un dossier vide. Seul l'état K1 garde le vrai, car il teste la présence des fichiers sans les ouvrir.
        if !(zone == "fonctions" && cmd == "fondateur k1-etat") { c.env("LOCALAPPDATA", &shut).env("APPDATA", &shut); }
        let mut child = c.spawn().map_err(|e| Fail(503, format!("COMMAND_NOT_STARTED: {}", e.kind())))?; let (o, e) = (child.stdout.take(), child.stderr.take()); if let Some(mut i) = child.stdin.take() { std::thread::spawn(move || { let _ = i.write_all(input.as_bytes()); }); }
        let r = Arc::new(Run { id: random_hex(8), zone, cmd, argv, at: now(), end: Mutex::new(0.0), code: Mutex::new(None), pid: AtomicU32::new(child.id()), stopped: AtomicBool::new(false), out: Default::default(), cut: AtomicBool::new(false), heavy }); runs.push(r.clone()); drop(runs);
        let pump = |x: Option<Box<dyn Read + Send>>| { let r = r.clone(); std::thread::spawn(move || { let Some(mut x) = x else { return }; let mut b = [0u8; 16384]; while let Ok(n) = x.read(&mut b) { if n == 0 { break; } let mut t = r.out.get(); let room = KEEP.saturating_sub(t.len()).min(n); t.extend_from_slice(&b[..room]); if room < n { r.cut.store(true, Relaxed); } } }) };
        let (h1, h2) = (pump(o.map(|x| Box::new(x) as _)), pump(e.map(|x| Box::new(x) as _))); let me = self.clone(); let k = r.clone();
        std::thread::spawn(move || { let code = child.wait().ok().and_then(|s| s.code()).unwrap_or(-1); let _ = (h1.join(), h2.join()); *k.end.get() = now(); *k.code.get() = Some(code); let mut v = k.view(true); v["commit"] = json!(me.commit); let _ = crate::util::write_atomic(&me.calls.join(format!("{:.0}-{}.json", k.at * 1000.0, k.id)), v.to_string().as_bytes()); let mut l = me.runs.get(); let done: Vec<String> = l.iter().filter(|r| r.code.get().is_some()).map(|r| r.id.clone()).collect(); if done.len() > 20 { let old = &done[..done.len() - 20]; l.retain(|r| !old.contains(&r.id)); } });
        Ok(r.view(false))
    }
    fn file(&self, id: &str) -> Option<PathBuf> { if id.len() != 16 || !id.bytes().all(|b| b.is_ascii_hexdigit()) { return None; } fs::read_dir(&self.calls).ok()?.flatten().map(|e| e.path()).find(|p| p.to_string_lossy().ends_with(&format!("-{id}.json"))) }
    pub fn one(&self, id: &str) -> Res<Value> { if let Some(r) = self.runs.get().iter().find(|r| r.id == id) { return Ok(r.view(true)); } self.file(id).map(|p| read_json(&p)).filter(|v| v.is_object()).ok_or(Fail(404, "RUN_UNKNOWN".into())) }
    pub fn list(&self) -> Value {
        let live: Vec<Value> = self.runs.get().iter().filter(|r| r.code.get().is_none()).map(|r| r.view(false)).collect(); let mut f: Vec<PathBuf> = fs::read_dir(&self.calls).into_iter().flatten().flatten().map(|e| e.path()).filter(|p| p.extension().is_some_and(|x| x == "json")).collect(); f.sort(); f.reverse(); let total = f.len();
        json!({"en_cours": live, "total": total, "terminees": f.iter().take(100).map(|p| { let mut v = read_json(p); if let Some(o) = v.as_object_mut() { let l = o.remove("texte"); o.insert("premiere_ligne".into(), json!(l.as_ref().and_then(Value::as_str).unwrap_or("").lines().find(|l| !l.trim().is_empty()).unwrap_or("").chars().take(160).collect::<String>())); } v }).filter(Value::is_object).collect::<Vec<_>>()})
    }
    pub fn stop(&self, id: &str) -> Res<Value> { let r = self.runs.get().iter().find(|r| r.id == id).cloned().ok_or(Fail(404, "RUN_UNKNOWN".into()))?; if r.code.get().is_none() { r.stopped.store(true, Relaxed); kill(r.pid.load(Relaxed)); } Ok(r.view(false)) }
    pub fn close(&self) { for r in self.runs.get().iter() { if r.code.get().is_none() { r.stopped.store(true, Relaxed); kill(r.pid.load(Relaxed)); } } }
    pub fn files(&self) -> Value { let mut l = vec![]; walk(&self.lab, &self.lab, &mut l, 0); l.sort_by(|a, b| b["at"].as_f64().partial_cmp(&a["at"].as_f64()).unwrap_or(std::cmp::Ordering::Equal)); let n = l.len(); l.truncate(400); json!({"dossier": self.lab, "total": n, "fichiers": l}) }
    /// Dépose un fichier texte neuf dans le laboratoire. Rien n'est jamais remplacé.
    pub fn deposit(&self, b: &Value) -> Res<Value> { fs::create_dir_all(&self.lab).map_err(|_| Fail(500, "LAB_NOT_WRITABLE".into()))?; let (n, t) = (s(b, "nom").trim(), s(b, "texte")); if n.is_empty() || n.contains(['/', '\\', ':', '*', '?', '"', '<', '>', '|']) || n.starts_with('.') || t.len() > 1 << 20 { return fail(422, "NAME_INVALID"); } let p = self.inside(&format!("entrees/{n}"))?; if files::protected(&p) { return fail(403, "PATH_PROTECTED"); } let _ = fs::create_dir_all(p.parent().unwrap());
        fs::OpenOptions::new().write(true).create_new(true).open(&p).and_then(|mut f| f.write_all(t.as_bytes())).map_err(|e| if e.kind() == std::io::ErrorKind::AlreadyExists { Fail(409, "NAME_ALREADY_USED".into()) } else { Fail(500, "LAB_NOT_WRITABLE".into()) })?; Ok(json!({"nom": format!("entrees/{n}"), "chemin": p})) }
    /// Vue Client : quinze fonctionnalités, sans chemin, commande ni détail interne.
    pub fn public(&self) -> Res<Value> { let d = self.doc("dossier")?; Ok(json!({"fonctionnalites": d["A_fonctionnalites_commerciales"]["elements"].as_array().into_iter().flatten().map(|f| { let c = &f["categories_finales"]; json!({"n": f["n"], "qualifiee": c["qualifiee_en_laboratoire"], "utilisable": c["directement_utilisable"], "autorisation": c["necessite_autorisation"], "externe": c["necessite_infrastructure_externe"]}) }).collect::<Vec<_>>()})) }
}
fn kill(pid: u32) { for p in sys::tree(pid, &sys::snapshot()).into_iter().rev() { sys::terminate(p); } }
fn walk(base: &Path, d: &Path, l: &mut Vec<Value>, depth: u8) { if depth > 6 || l.len() > 5000 { return; } for e in fs::read_dir(d).into_iter().flatten().flatten() { let Ok(m) = e.metadata() else { continue }; let p = e.path(); if m.is_dir() && !m.is_symlink() { walk(base, &p, l, depth + 1); } else if m.is_file() { l.push(json!({"nom": p.strip_prefix(base).map(|x| x.to_string_lossy().replace('\\', "/")).unwrap_or_default(), "chemin": p, "taille": m.len(), "at": m.modified().map(crate::util::secs).unwrap_or(0.0)})); } } }
fn free(p: &Path) -> Option<u64> { let w: Vec<u16> = p.to_string_lossy().encode_utf16().chain([0]).collect(); let (mut f, mut t, mut a) = (0u64, 0u64, 0u64); (unsafe { windows_sys::Win32::Storage::FileSystem::GetDiskFreeSpaceExW(w.as_ptr(), &mut f, &mut t, &mut a) } != 0).then_some(f) }

#[cfg(test)]
mod tests {
    use super::*;
    fn lab(n: &str) -> Socle { let d = std::env::temp_dir().join(format!("obsidia_socle_{n}_{}", random_hex(4))); let x = Socle::new(None, None, PathBuf::from("python"), &d); fs::create_dir_all(&x.lab).unwrap(); x }
    fn done(x: Socle) { let _ = fs::remove_dir_all(x.lab.parent().unwrap().parent().unwrap()); }
    fn p(n: &str, pos: bool, flag: bool) -> Value { json!({"nom": n, "positionnel": pos, "drapeau": flag}) }
    #[test] fn founder_gestures_are_never_launched() {
        for (z, c) in [("fonctions", "fondateur k1-rejouer"), ("approbation-pre", ""), ("produit", "gmail"), ("admin", "founder signature-prepare"), ("admin", "founder signature-consume-g4q"), ("admin", "founder g4q-admit"), ("admin", "founder g4q-challenge-prepare"), ("admin", "founder g4p-verify"), ("admin", "founder genesis"), ("admin", "founder mandate-consume"), ("admin", "trust register"), ("admin", "sigma revoke"), ("admin", "verifier register"), ("admin", "create prepare"), ("autre", "x")] { assert!(permission(z, c).is_err(), "{z} {c}"); }
        for (z, c) in [("fonctions", "capacites liste"), ("gouvernance", "status"), ("organisation", ""), ("admin", "founder review"), ("admin", "founder g4q-verify"), ("qualification", "liste")] { assert!(permission(z, c).is_ok(), "{z} {c}"); }
    }
    #[test] fn outputs_stay_in_the_lab() {
        let x = lab("out"); assert_eq!(x.inside("f1/a.json").unwrap(), x.lab.join("f1").join("a.json")); let far = x.lab.with_file_name("laboratoire2").join("a.json"); for bad in ["../a.json", "C:\\Windows\\a.json", "a/../../b", "a.json:flux", "\\\\?\\C:\\a", far.to_str().unwrap()] { assert!(x.inside(bad).is_err(), "{bad}"); }
        let ps = json!([p("--sortie", false, false), p("nom", true, false), p("--forcer", false, true), p("--entree", false, false)]);
        let a = x.line("fonctions", "projet creer", &ps, "LECTURE", &json!({"nom": "p1", "--sortie": "r.json", "--forcer": true})).unwrap(); assert_eq!(a[..2], ["fonctions", "--base"]); assert_eq!(&a[3..6], ["projet", "creer", "p1"]); assert_eq!(a[6], format!("--sortie={}", x.lab.join("r.json").display())); assert_eq!(a[7], "--forcer");
        assert_eq!(x.line("fonctions", "projet creer", &json!([p("--sources", false, false)]), "LECTURE", &json!({"--sources": "periphery/agents/a.py"})).unwrap()[5], "--sources=periphery/agents/a.py"); assert!(x.line("fonctions", "projet creer", &ps, "LECTURE", &json!({"nom": "--base"})).is_err()); assert!(x.line("fonctions", "projet creer", &ps, "LECTURE", &json!({"nom": "../x"})).is_err()); assert!(x.line("fonctions", "projet creer", &ps, "LECTURE", &json!({"--sans-confinement": true})).is_err());
        // Un fichier que la commande réécrit doit être dans le laboratoire, même s'il existe ailleurs.
        assert_eq!(x.line("fonctions", "organisation ajouter", &ps, "ÉCRIT dans --base (laboratoire)", &json!({"--entree": "C:\\Windows\\win.ini"})).unwrap_err().1, "OUTPUT_MUST_STAY_IN_LAB"); done(x);
    }
    #[test] fn inputs_exist_and_secrets_are_refused() {
        let x = lab("in"); let ps = json!([p("--fichier", false, false), p("--texte", false, false), p("action", true, false)]); fs::write(x.lab.join("a.json"), "{}").unwrap(); fs::write(x.lab.join("id_rsa"), "x").unwrap();
        assert_eq!(x.line("fonctions", "intake", &ps, "LECTURE", &json!({"--fichier": "a.json"})).unwrap()[4], format!("--fichier={}", dunce::canonicalize(x.lab.join("a.json")).unwrap().display())); assert!(x.line("fonctions", "intake", &ps, "LECTURE", &json!({"--fichier": "absent.json"})).unwrap_err().1.starts_with("INPUT_NOT_FOUND")); assert_eq!(x.line("fonctions", "intake", &ps, "LECTURE", &json!({"--fichier": "id_rsa"})).unwrap_err().1, "PATH_PROTECTED");
        assert!(x.line("zones", "", &json!([]), "LECTURE", &json!({})).unwrap() == ["zones"]); assert_eq!(x.line("fonctions", "t", &ps, "LECTURE", &json!({"--texte": "-x & del\n\"y\""})).unwrap()[4], "--texte=-x & del\n\"y\""); assert!(x.line("admin", "pre", &ps, "LECTURE", &json!({"action": "submit"})).is_err()); assert!(x.line("admin", "pre", &ps, "LECTURE", &json!({"action": "status"})).is_ok()); done(x);
    }
    #[test] fn nothing_runs_without_a_verified_socle() { let x = Arc::new(lab("no")); assert_eq!(x.check()["raison"], "NON_CONFIGURE"); assert_eq!(x.launch(&json!({"zone": "gouvernance", "commande": "status"})).unwrap_err().1, "SOCLE_NON_CONFIGURE"); assert!(x.assembly().is_none()); let _ = fs::remove_dir_all(x.lab.parent().unwrap().parent().unwrap()); }
    #[test] fn deposited_files_are_never_replaced() { let x = lab("dep"); let b = json!({"nom": "besoin.json", "texte": "{}"}); assert!(x.deposit(&b).is_ok()); assert_eq!(x.deposit(&b).unwrap_err().1, "NAME_ALREADY_USED"); for n in ["", "../a", "a/b", ".x", "c:d"] { assert!(x.deposit(&json!({"nom": n, "texte": ""})).is_err()); } done(x); }
}
