//! Inventaire de l'organisation réelle : dépôts, copies, dossiers, livraisons, paquets, archives, rapports et preuves, avec leur rattachement et sa provenance.
//! Lecture seule. Ce module ne déplace, ne renomme et ne supprime rien : il n'écrit que son propre relevé et les avis du fondateur, dans les données d'Obsidia.
use crate::{carte::{self, place, DATA}, dossier::nature, files::{ext, protected}, organisation::{norm, under, View}, util::{cut, fail, now, read_json, s, secs, write_atomic, Fail, Res}};
use regex::Regex;
use serde_json::{json, Map, Value};
use std::{collections::{BTreeMap, HashMap, HashSet}, fs, path::{Path, PathBuf}, sync::{LazyLock, Mutex}, time::Instant};

/// Ce qui touche à la vie privée n'entre jamais dans l'inventaire, même si le nom cite Obsidia.
static PRIVE: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"(?i)identit|priv[ée]|\bcv\b|_cv_|^cv|profil|photo|musique|passeport|peru").unwrap());
static CITE: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"(?i)obsidia|obsidure|brody|kx108|x108|(^|[^a-z0-9])p1([^a-z0-9]|$)|(^|[^a-z0-9])uwg|world.?(graph|phys|images|gov)|capability_|donorlab|openmontage|jarvis|jarjar|agy_|historical_|vultr|lean_auto|^c\d{6}|craft|branchement").unwrap());
/// Noms de rangement que toutes les zones emploient : les retrouver plusieurs fois est normal.
static COMMUN: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"(?i)^(depots?|worktrees?.*|sources_.*|audits_historiques|archives?|documents?)$").unwrap());
static NUMEROTE: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"(?i)^\d\d_.+\.(md|csv|json|docx|pdf)$").unwrap());
const ARCHIVES: &[&str] = &["zip", "7z", "rar", "tar", "gz", "tgz", "bundle", "initial"];
const BORNE: usize = 4000;

fn home() -> PathBuf { PathBuf::from(std::env::var("USERPROFILE").unwrap_or_default()) }
fn liste(d: &Path) -> Vec<PathBuf> { fs::read_dir(d).into_iter().flatten().flatten().map(|e| e.path()).collect() }
fn nom(p: &Path) -> String { p.file_name().map(|n| n.to_string_lossy().into_owned()).unwrap_or_default() }
fn mtime(p: &Path) -> f64 { p.metadata().and_then(|m| m.modified()).map(secs).unwrap_or(0.0) }
/// Nom ramené à ses lettres et chiffres : sert à signaler des variantes, jamais à les fusionner.
fn racine(n: &str) -> String { static FIN: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"(?i)(\s*\(\d+\)|[ _-]+(copie|copy|bis|v\d+))$").unwrap()); let b = n.rsplit_once('.').filter(|x| ARCHIVES.contains(&x.1.to_lowercase().as_str())).map(|x| x.0).unwrap_or(n); FIN.replace(b, "").chars().filter(|c| c.is_alphanumeric()).collect::<String>().to_lowercase() }

/// Nature d'un dossier d'après son nom et son premier niveau. La raison accompagne toujours la nature.
fn dossier(p: &Path) -> (&'static str, String, Vec<PathBuf>) {
    let l = liste(p); let noms: Vec<String> = l.iter().map(|x| nom(x)).collect(); let bas = nom(p).to_lowercase(); let k = noms.iter().filter(|n| NUMEROTE.is_match(n)).count(); let paquets = l.iter().filter(|x| nom(x).to_uppercase().starts_with("PACKAGE") && x.is_dir()).cloned().collect();
    let sommes = noms.iter().any(|n| { let u = n.to_uppercase(); u.starts_with("SHA256SUMS") || u.starts_with("MANIFEST") }); let exe = noms.iter().any(|n| n.to_lowercase().ends_with(".exe"));
    if exe && sommes { return ("PAQUET", "programme accompagné de ses empreintes".into(), paquets); }
    if k >= 3 { return ("LIVRAISON", format!("{k} documents numérotés à sa racine"), paquets); }
    if let Some(m) = ["backup", "sauvegarde", "archive", "recovery"].iter().find(|m| bas.contains(**m)) { return ("ARCHIVE", format!("nom contenant « {m} »"), paquets); }
    if let Some(m) = ["evidence", "preuve"].iter().find(|m| bas.contains(**m)) { return ("PREUVE", format!("nom contenant « {m} »"), paquets); }
    ("DOSSIER", "dossier ordinaire".into(), paquets)
}
fn fichier(p: &Path) -> Option<(&'static str, String)> {
    let e = ext(p); if ARCHIVES.contains(&e.as_str()) { return Some(("ARCHIVE", format!("fichier .{e}"))); }
    match nature(p, &nom(p))? { ("RAPPORT", r) => Some(("RAPPORT", r)), ("DOCUMENT", r) => Some(("DOCUMENT", r)), ("RECU" | "FORMELLE", r) => Some(("PREUVE", r)), ("RESULTAT", r) => Some(("RESULTAT", r)), _ => None }
}

// -- sources ------------------------------------------------------------------------------------------------
/// Sources connues, de la plus ancienne à la plus récente. Aucune n'efface les autres.
const SOURCES: &[(&str, &str, &str, &str)] = &[
    ("nov", "Cartographie de novembre, V0.3", "Desktop\\OBSIDIA_REORGANISATION_CARTOGRAPHIE_20261124\\02_TABLEAU_DEPOTS.csv", "Domaine de chaque dépôt GitHub. Proposition d’audit, décisions laissées au fondateur."),
    ("nov-copies", "Copies de travail X108, novembre", "Desktop\\OBSIDIA_REORGANISATION_CARTOGRAPHIE_20261124\\data\\x108_worktrees_rattachement.csv", "Rattachement proposé de 256 copies de travail."),
    ("rangement", "Rangement local de référence", "Desktop\\OBSIDIA_REORGANISATION", "Zones réellement créées sur le disque."),
    ("r05", "Cartographie UI-R05", "Desktop\\OBSIDIA_UI_R05_GUIDAGE_20261223\\03_PROJETS_DEPOTS_BRANCHES_WORKTREES_MACHINES.csv", "Projets, dépôts, branches et copies relevés le 23/12."),
    ("r05-relations", "Matrice des relations UI-R05", "Desktop\\OBSIDIA_UI_R05_GUIDAGE_20261223\\04_MATRICE_RELATIONS.csv", "Relations et leur preuve."),
    ("r07", "Cartographie UI-R07", "Desktop\\OBSIDIA_UI_R07_AUDIT_ARCHITECTURE_UTILISATION_20261223\\02_CARTOGRAPHIE_PROJETS_CHANTIERS.json", "Quinze chantiers et 370 copies. Proposition à valider par le fondateur."),
    ("r07bis", "Plan directeur UI-R07 BIS", "Desktop\\OBSIDIA_UI_R07_BIS_PLAN_DIRECTEUR_EXPERIENCE_20261224\\03_ARCHITECTURE_NAVIGATION_PROPOSEE.md", "Navigation et vocabulaire. Ne range aucun dossier."),
    ("vision", "Vision fondatrice et Oxygen", "Downloads\\OBSIDIA_VISION_FONDATRICE_OXYGEN_SAO_20261224.docx", "Cadrage du fondateur. Ne décrit ni dossier ni dépôt."),
];
/// Libellé d'une source → projets du registre auxquels il correspond. Absent : la source ne se prononce pas.
fn sens(source: &str, dit: &str) -> Option<&'static [&'static str]> {
    Some(match (source, dit) {
        ("nov", "Socle") => &["x108", "kx108", "os", "sigma"], ("nov", "Brody" | "Brody (routage)") => &["brody", "linguistique", "traducteur", "arbres"], ("nov", "Obsidure") => &["obsidure"], ("nov", "Produit P1") => &["p1", "application"], ("nov", "Plateforme") => &["builder", "monde", "cssa"], ("nov", "Studio") => &["studio"], ("nov", "Perception") => &["world-physique"], ("nov", "Assistant / Brody") => &["jarvis", "brody"], ("nov", "GPS / spatiotemporel") => &["gps"], ("nov", "Domaine métier" | "Domaine (démo)") => &["demonstrateurs"], ("nov", "OS historique") => &["os"], ("nov", "Socle historique") => &["x108", "kx108"],
        ("r07", "brody") => &["brody", "linguistique", "traducteur", "arbres"], ("r07", "education") => &["world-physique", "world-images", "oxygene"], ("r07", "uwg") => &["uwg"], ("r07", "p1") => &["p1"], ("r07", "construction") => &["obsidure", "capability-pilot"], ("r07", "memoire") => &["memoire"], ("r07", "convergence") => &["unifie", "reorganisation"], ("r07", "noyau") => &["kx108", "x108", "os", "sigma", "router", "origines"], ("r07", "plateforme") => &["builder", "monde", "cssa"], ("r07", "studio") => &["studio", "openmontage"], ("r07", "gps") => &["gps"], ("r07", "donorlab") => &["donorlab"], ("r07", "demonstrateurs") => &["demonstrateurs"], ("r07", "recherche") => &["millenaire", "preuves"], ("r07", "environnement") => &["application", "workspace"],
        _ => return None,
    })
}
fn csv(t: &str) -> Vec<HashMap<String, String>> {
    let mut l: Vec<Vec<String>> = vec![vec![String::new()]]; let mut g = false; let mut it = t.trim_start_matches('\u{feff}').chars().peekable();
    while let Some(c) = it.next() { let r = l.last_mut().unwrap(); match c { '"' if g && it.peek() == Some(&'"') => { it.next(); r.last_mut().unwrap().push('"'); } '"' => g = !g, ';' if !g => r.push(String::new()), '\n' if !g => l.push(vec![String::new()]), '\r' if !g => {} _ => r.last_mut().unwrap().push(c) } }
    let mut l = l.into_iter(); let tete = l.next().unwrap_or_default(); l.filter(|r| r.len() == tete.len()).map(|r| tete.iter().cloned().zip(r).collect()).collect()
}
#[derive(Default)]
struct Dires { depots: HashMap<String, Vec<(&'static str, String)>>, lieux: HashMap<String, Vec<(&'static str, String)>>, vus: Vec<(&'static str, String)> }
fn dires() -> Dires {
    let h = home(); let lire = |k: &str| SOURCES.iter().find(|x| x.0 == k).and_then(|x| fs::read_to_string(h.join(x.2)).ok()).unwrap_or_default(); let mut d = Dires::default();
    for r in csv(&lire("nov")) { let (Some(n), Some(dom)) = (r.get("DEPOT_ACTUEL"), r.get("DOMAINE")) else { continue }; for m in n.split(',') { let b = m.trim().trim_start_matches("Eaubin08/").split(' ').next().unwrap_or("").to_lowercase(); if !b.is_empty() { d.depots.entry(b).or_default().push(("nov", dom.clone())); } } }
    for r in csv(&lire("r05")) { let p = norm(r.get("Chemin").map(String::as_str).unwrap_or("")); if !p.is_empty() { d.vus.push(("r05", p)); } }
    let v: Value = serde_json::from_str(&lire("r07")).unwrap_or_default(); for c in v["copies_git_locales"].as_array().into_iter().flatten() { let p = norm(s(c, "chemin")); d.lieux.entry(p.clone()).or_default().push(("r07", s(c, "chantier_propose").into())); d.vus.push(("r07", p)); }
    d
}

// -- relevé -------------------------------------------------------------------------------------------------
pub struct Inventaire { relevé: PathBuf, avis: PathBuf, une: Mutex<(f64, String, Value)>, lock: Mutex<()> }
/// Force d'un rattachement. « Validée » vient d'un geste du fondateur, jamais d'un calcul.
fn statut(basis: &str) -> &'static str { match basis { "DEPOT" => "OBSERVEE", "DOSSIER" | "BRANCHE" => "DERIVEE", "CITATION" => "CANDIDATE", _ => "INCONNUE" } }
/// Identifiant stable d'une proposition, tiré de son chemin (FNV-1a). Ce n'est pas une empreinte de contenu.
fn cle(p: &str) -> String { format!("{:016x}", norm(p).bytes().fold(0xcbf29ce484222325u64, |h, b| (h ^ b as u64).wrapping_mul(0x100000001b3))) }
fn rang(k: &str) -> u8 { match k { "VALIDEE" => 5, "OBSERVEE" => 4, "DERIVEE" => 3, "CONTRADICTOIRE" => 2, "CANDIDATE" => 1, _ => 0 } }

/// Le passage par le fichier JSON peut perdre la dernière décimale : on compare à la milliseconde.
fn inchange(vu: &Value, m: f64) -> bool { m > 0.0 && vu.as_f64().is_some_and(|x| (x - m).abs() < 0.001) }

impl Inventaire {
    pub fn new(data: &Path) -> Self { Self { relevé: data.join("inventaire.json"), avis: data.join("propositions.json"), une: Mutex::default(), lock: Mutex::default() } }
    /// Gardé cinq minutes. Un dossier dont la date n'a pas changé n'est pas relu.
    pub fn lire(&self, v: &View, agents: &[Value], frais: bool) -> Value {
        let liens = v.state["links"].to_string(); // un rattachement modifié rend le relevé périmé
        { let g = self.une.lock().unwrap_or_else(|e| e.into_inner()); if !frais && now() - g.0 < 300.0 && g.1 == liens && !g.2.is_null() { return self.avec_avis(g.2.clone()); } }
        let _un = self.lock.lock().unwrap_or_else(|e| e.into_inner()); let r = self.relever(v, agents); *self.une.lock().unwrap_or_else(|e| e.into_inner()) = (now(), liens, r.clone()); self.avec_avis(r)
    }
    fn avec_avis(&self, mut r: Value) -> Value { let a = read_json(&self.avis); for p in r["propositions"].as_array_mut().into_iter().flatten() { let x = &a[s(p, "id")]; p["avis"] = x["avis"].clone(); p["note"] = x["note"].clone(); p["avis_at"] = x["at"].clone(); } r }
    fn relever(&self, v: &View, agents: &[Value]) -> Value {
        let debut = Instant::now(); let ancien = read_json(&self.relevé); let mut garde = Map::new(); let (mut relus, mut repris) = (0u32, 0u32); let h = home(); let bureau = h.join("Desktop"); let re = bureau.join("OBSIDIA_REORGANISATION"); let d = dires();
        let depots: HashSet<String> = v.repos.iter().map(|r| norm(s(r, "path"))).collect(); let mut items: Vec<Value> = vec![]; let mut hors = 0u32;
        // 1. Dépôts et copies de travail, déjà relevés ailleurs : rien n'est relu.
        // Un dépôt peut en contenir d'autres : son premier niveau est regardé, sans descendre plus loin.
        let interieurs: Vec<Value> = v.repos.iter().filter(|r| r["worktree"] != true).flat_map(|r| liste(Path::new(s(r, "path")))).filter(|p| p.is_dir() && !nom(p).starts_with('.') && !protected(p) && !depots.contains(&norm(&p.to_string_lossy()))).filter_map(|p| crate::organisation::repo(&p)).collect();
        for r in v.repos.iter().chain(interieurs.iter()) { let tiers = carte::ours(s(r, "remote")).is_none() && !s(r, "remote").is_empty(); items.push(json!({"path": s(r, "path").replace('/', "\\"), "name": r["name"], "kind": if r["worktree"] == true { "COPIE" } else { "DEPOT" }, "why": if r["worktree"] == true { "copie de travail inscrite dans un dépôt" } else { "dossier contenant son propre dépôt Git" }, "at": r["last_at"], "branch": r["branch"], "repo": r["family_name"], "remote": r["remote"], "family": r["family"], "tiers": tiers})); }
        // 2. Dossiers et fichiers aux emplacements connus, un seul niveau à chaque fois.
        let mut lieux: Vec<(PathBuf, bool)> = liste(&bureau).into_iter().map(|p| (p, true)).collect(); lieux.extend(liste(&h).into_iter().filter(|p| p.is_dir()).map(|p| (p, false))); lieux.extend(liste(&h.join("Downloads")).into_iter().map(|p| (p, false)));
        for z in liste(&re) { if z.is_dir() { lieux.extend(liste(&z).into_iter().map(|p| (p, true))); lieux.push((z, true)); } }
        for (p, documents) in lieux.into_iter().take(BORNE) {
            let n = nom(&p); let np = norm(&p.to_string_lossy()); if n.starts_with('.') || PRIVE.is_match(&n) || protected(&p) || depots.contains(&np) { continue; } let t = place(&p.to_string_lossy(), "", "", ""); if t.0.is_empty() && !CITE.is_match(&n) { continue; }
            let m = mtime(&p); let vu = &ancien["garde"][&np]; let (kind, why, paquets): (String, String, Vec<PathBuf>) = if p.is_dir() {
                if inchange(&vu["at"], m) { repris += 1; (s(vu, "kind").into(), s(vu, "why").into(), vu["paquets"].as_array().into_iter().flatten().filter_map(Value::as_str).map(PathBuf::from).collect()) } else { relus += 1; let (k, w, q) = dossier(&p); (k.into(), w, q) }
            } else { let Some((k, w)) = fichier(&p) else { continue }; if !documents && k != "ARCHIVE" { hors += 1; continue; } (k.into(), w, vec![]) };
            if p.is_dir() { garde.insert(np, json!({"at": m, "kind": kind, "why": why, "paquets": paquets.iter().map(|x| x.to_string_lossy()).collect::<Vec<_>>()})); }
            for q in &paquets { items.push(json!({"path": q.to_string_lossy(), "name": format!("{n}\\{}", nom(q)), "kind": "PAQUET", "why": "dossier de paquet dans une livraison", "at": mtime(q), "parent": p.to_string_lossy(), "requis": requis(q)})); }
            items.push(json!({"path": p.to_string_lossy(), "name": n, "kind": kind, "why": why, "at": m, "size": if p.is_file() { p.metadata().map(|x| json!(x.len())).unwrap_or(Value::Null) } else { Value::Null }}));
        }
        // 3. Rattachement, provenance et variantes.
        for i in &mut items { rattacher(i, v, &d); }
        let besoins: HashMap<String, Vec<String>> = items.iter().fold(HashMap::new(), |mut m, i| { for q in i["requis"].as_array().into_iter().flatten().filter_map(Value::as_str) { m.entry(norm(q)).or_insert_with(Vec::new).push(s(i, "name").to_string()); } m });
        items.sort_by(|a, b| b["at"].as_f64().unwrap_or(0.0).total_cmp(&a["at"].as_f64().unwrap_or(0.0)));
        let anomalies = anomalies(&items, v, &d); let propositions = propositions(&items, agents, &besoins, &re); let mut nombres: BTreeMap<String, u32> = BTreeMap::new(); let mut statuts: BTreeMap<String, u32> = BTreeMap::new(); for i in &items { *nombres.entry(s(i, "kind").into()).or_default() += 1; *statuts.entry(s(i, "statut").into()).or_default() += 1; }
        let _ = write_atomic(&self.relevé, json!({"garde": garde, "at": now()}).to_string().as_bytes());
        json!({"at": now(), "ms": debut.elapsed().as_millis() as u64, "relus": relus, "repris": repris, "hors": hors, "machine": carte::machine(), "items": items, "nombres": nombres, "statuts": statuts, "anomalies": anomalies, "propositions": propositions, "sources": sources(v)})
    }
    /// Avis du fondateur sur une proposition. Il est noté ; il ne déplace rien et n'autorise rien.
    pub fn noter(&self, b: &Value) -> Res<Value> {
        let (id, a) = (s(b, "id"), s(b, "avis")); if id.len() != 16 || !id.chars().all(|c| c.is_ascii_hexdigit()) { return fail(422, "PROPOSAL_UNKNOWN"); } if !["", "RETENUE", "ECARTEE"].contains(&a) { return fail(422, "OPINION_UNKNOWN"); }
        let _un = self.lock.lock().unwrap_or_else(|e| e.into_inner()); let mut v = read_json(&self.avis); if !v.is_object() { v = json!({}); } if a.is_empty() { v.as_object_mut().unwrap().shift_remove(id); } else { v[id] = json!({"avis": a, "note": cut(s(b, "note"), 600), "at": now()}); }
        write_atomic(&self.avis, v.to_string().as_bytes()).map_err(|_| Fail(500, "NOT_SAVED".into()))?; Ok(json!({"ok": true, "effet": "AUCUN_DEPLACEMENT"}))
    }
}
/// Dossiers dont un paquet a besoin pour s'ouvrir, d'après sa propre configuration.
fn requis(p: &Path) -> Vec<String> { let v = read_json(&p.join("obsidia.json")); ["racine", "python", "socle"].iter().filter_map(|k| v[*k].as_str()).map(str::to_string).filter(|x| Path::new(x).is_absolute()).collect() }

fn rattacher(i: &mut Value, v: &View, d: &Dires) {
    let (path, remote, branch) = (s(i, "path").to_string(), s(i, "remote").to_string(), s(i, "branch").to_string()); if i["tiers"] == true { i["statut"] = json!("HORS"); i["projects"] = json!([]); return; }
    let (p, w) = place(&path, &remote, &branch, &s(i, "name").replace(['_', '-'], " ")); let mut var: Vec<Value> = vec![]; let ids: Vec<String> = p.iter().map(|x| s(x, "id").to_string()).collect();
    let mut st = p.iter().map(|x| statut(s(x, "basis"))).max_by_key(|x| rang(x)).unwrap_or("INCONNUE"); let depot = carte::ours(&remote).unwrap_or("").to_lowercase(); let np = norm(&path);
    let mut dit = |src: &'static str, x: &String| if let Some(l) = sens(src, x) { let accord = ids.iter().any(|k| l.contains(&k.as_str())); var.push(json!({"source": src, "dit": x, "accord": accord})); };
    // Une branche dit plus que le dépôt qui la contient : le domaine du dépôt n'est comparé qu'à défaut de branche ou de dossier reconnus.
    if s(i, "kind") == "DEPOT" && !p.iter().any(|x| s(x, "basis") == "BRANCHE") { for (src, x) in d.depots.get(&depot).into_iter().flatten() { dit(src, x); } } for (src, x) in d.lieux.get(&np).into_iter().flatten() { dit(src, x); }
    if !ids.is_empty() && var.iter().any(|x| x["accord"] == false) { st = "CONTRADICTOIRE"; }
    // Geste du fondateur : un lien explicite vers un chantier l'emporte, et lui seul vaut validation.
    let mut chantiers = vec![]; for (r, l) in v.state["links"].as_object().into_iter().flatten() { let Some(c) = r.strip_prefix("path:") else { continue }; if under(&np, c) { for (id, x) in l["to"].as_object().into_iter().flatten() { chantiers.push(json!({"id": id, "name": v.chantier_name(id), "at": x["at"], "evidence": if norm(c) == np { "Rattaché par vous" } else { "Contenu dans un dossier rattaché par vous" }})); if norm(c) == np { st = "VALIDEE"; } } } }
    i["statut"] = json!(st); i["projects"] = json!(p.iter().map(|x| json!({"id": x["id"], "name": x["name"], "family": x["family_name"], "statut": statut(s(x, "basis")), "evidence": x["evidence"]})).collect::<Vec<_>>()); i["works"] = json!(w.iter().map(|x| json!({"id": x["id"], "name": x["name"]})).collect::<Vec<_>>()); i["variantes"] = json!(var); i["chantiers"] = json!(chantiers);
}

fn anomalies(items: &[Value], v: &View, d: &Dires) -> Vec<Value> {
    let mut o: Vec<Value> = vec![]; let mut put = |k: &str, sujet: String, detail: String, l: Vec<String>| o.push(json!({"kind": k, "sujet": sujet, "detail": detail, "paths": l.iter().take(40).collect::<Vec<_>>(), "nombre": l.len()}));
    for (r, l) in v.state["links"].as_object().into_iter().flatten() { if let Some(p) = r.strip_prefix("path:") { if !Path::new(p).exists() { put("REFERENCE_CASSEE", cut(s(l, "label"), 200), "Dossier rattaché à un chantier, introuvable aujourd’hui".into(), vec![p.into()]); } } }
    let communs: HashSet<&str> = v.repos.iter().map(|r| s(r, "common")).filter(|c| !c.is_empty()).collect(); for c in communs { let l: Vec<String> = liste(&Path::new(c).join("worktrees")).iter().filter_map(|e| fs::read_to_string(e.join("gitdir")).ok()).map(|t| t.trim().to_string()).filter(|t| !t.is_empty() && !Path::new(t).exists()).map(|t| t.trim_end_matches(".git").trim_end_matches(['/', '\\']).replace('/', "\\")).collect(); if !l.is_empty() { put("COPIE_INTROUVABLE", nom(Path::new(c).parent().unwrap_or(Path::new(c))), format!("{} copie(s) de travail inscrites dans ce dépôt n’existent plus sur le disque", l.len()), l); } }
    let mut perdus: Vec<String> = d.vus.iter().map(|x| x.1.clone()).filter(|p| !Path::new(p).exists()).collect(); perdus.sort(); perdus.dedup(); if !perdus.is_empty() { put("DISPARU_DEPUIS", "Relevés du 23 décembre".into(), format!("{} emplacement(s) relevés le 23/12 n’existent plus à cette adresse", perdus.len()), perdus); }
    let mut clones: BTreeMap<&str, Vec<String>> = BTreeMap::new(); for i in items.iter().filter(|i| s(i, "kind") == "DEPOT" && !s(i, "remote").is_empty() && i["tiers"] != true) { clones.entry(s(i, "remote")).or_default().push(s(i, "path").into()); } for (r, l) in clones { if l.len() > 1 { put("COPIES_MULTIPLES", r.rsplit('/').next().unwrap_or(r).into(), format!("{} dépôts complets de la même adresse. Leur contenu n’a pas été comparé", l.len()), l); } }
    let dep: Vec<&Value> = items.iter().filter(|i| s(i, "kind") == "DEPOT").collect(); for a in &dep { let l: Vec<String> = items.iter().filter(|i| matches!(s(i, "kind"), "DEPOT" | "COPIE") && s(i, "family") != s(a, "family") && under(s(i, "path"), s(a, "path"))).map(|i| s(i, "path").into()).collect(); if !l.is_empty() { put("DEPOT_IMBRIQUE", s(a, "name").into(), "D’autres dépôts se trouvent à l’intérieur de celui-ci".into(), l); } }
    let mut noms: BTreeMap<String, Vec<&Value>> = BTreeMap::new(); for i in items.iter().filter(|i| !matches!(s(i, "kind"), "COPIE" | "PAQUET") && i["tiers"] != true) { let r = racine(s(i, "name")); if r.len() > 5 && !COMMUN.is_match(s(i, "name")) { noms.entry(r).or_default().push(i); } }
    for l in noms.values() { let n: HashSet<&str> = l.iter().map(|i| s(i, "name")).collect(); let dossier_et_archive = l.iter().any(|i| s(i, "kind") == "ARCHIVE" && i["size"].is_number()) && l.iter().any(|i| i["size"].is_null()); if l.len() > 1 && (n.len() > 1 || !dossier_et_archive) && !l.iter().all(|i| s(i, "kind") == "DEPOT") { put(if dossier_et_archive { "DOSSIER_ET_ARCHIVE" } else { "VARIANTE_DE_NOM" }, s(l[0], "name").into(), if dossier_et_archive { "Un dossier et une archive portent ce nom. Leur contenu n’a pas été comparé" } else { "Des noms presque identiques à des endroits différents. Rien ne dit qu’il s’agit du même contenu" }.into(), l.iter().map(|i| s(i, "path").into()).collect()); } }
    for (k, kind, t) in [("LIVRAISON_SANS_PROJET", "LIVRAISON", "Livraison qu’aucun fait ne rattache à un projet"), ("ARCHIVE_SANS_PROJET", "ARCHIVE", "Archives qu’aucun fait ne rattache à un projet")] { let l: Vec<String> = items.iter().filter(|i| s(i, "kind") == kind && matches!(s(i, "statut"), "INCONNUE" | "CANDIDATE")).map(|i| s(i, "path").into()).collect(); if !l.is_empty() { put(k, format!("{} élément(s)", l.len()), t.into(), l); } }
    let mut contra: BTreeMap<String, Vec<String>> = BTreeMap::new(); for i in items.iter().filter(|i| s(i, "statut") == "CONTRADICTOIRE") { let t = i["variantes"].as_array().into_iter().flatten().filter(|x| x["accord"] == false).map(|x| format!("{} dit « {} »", SOURCES.iter().find(|y| y.0 == s(x, "source")).map(|y| y.1).unwrap_or(""), s(x, "dit"))).collect::<Vec<_>>().join(" ; "); contra.entry(format!("{}|{}", i["projects"][0]["name"].as_str().unwrap_or(""), t)).or_default().push(s(i, "path").into()); } for (k, l) in contra { let (a, b) = k.split_once('|').unwrap_or((&k, "")); put("CONTRADICTION", a.into(), format!("Le registre dit « {a} ». {b}"), l); }
    o
}

/// Rangement proposé : seulement vers une zone qui existe déjà dans le rangement local de référence. Rien n'est exécuté, ici ou ailleurs.
fn propositions(items: &[Value], agents: &[Value], besoins: &HashMap<String, Vec<String>>, re: &Path) -> Vec<Value> {
    let mut zones: BTreeMap<String, PathBuf> = BTreeMap::new(); for z in liste(re).into_iter().filter(|z| z.is_dir()) { for c in std::iter::once(z.clone()).chain(liste(&z).into_iter().filter(|x| x.is_dir())) { if let Some(p) = place(&c.to_string_lossy(), "", "", "").0.first() { if s(p, "id") != "reorganisation" { zones.entry(s(p, "id").into()).or_insert(c); } } } }
    let mut o = vec![]; for i in items {
        let (path, kind) = (s(i, "path"), s(i, "kind")); let Some(p) = i["projects"].get(0) else { continue }; let id = s(p, "id"); if i["tiers"] == true || kind == "PAQUET" || kind == "COPIE" || id == "gps" || s(i, "statut") == "CONTRADICTOIRE" { continue; } let Some(z) = zones.get(id) else { continue }; if under(path, &re.to_string_lossy()) || under(&z.to_string_lossy(), path) || norm(path).contains("\\source\\obsidia_canonical") { continue; }
        // Un dossier emporte ce qu'il contient : les dépôts intérieurs comptent dans l'impact.
        let dedans: Vec<&Value> = items.iter().filter(|x| matches!(s(x, "kind"), "DEPOT" | "COPIE") && under(s(x, "path"), path)).collect(); let familles: HashSet<&str> = dedans.iter().map(|x| s(x, "family")).filter(|f| !f.is_empty()).collect();
        let sessions = agents.iter().filter(|a| under(s(a, "cwd"), path)).count(); let vivantes = agents.iter().filter(|a| a["alive"] == true && under(s(a, "cwd"), path)).count(); let copies = items.iter().filter(|x| s(x, "kind") == "COPIE" && familles.contains(s(x, "family"))).count(); let paquets: Vec<&String> = besoins.iter().filter(|(k, _)| under(k, path)).flat_map(|(_, l)| l).collect::<HashSet<_>>().into_iter().collect();
        let recent = std::iter::once(i).chain(dedans.iter().copied()).filter_map(|x| x["at"].as_f64()).any(|t| now() - t < 14.0 * 86400.0); let plusieurs = i["projects"].as_array().is_some_and(|l| l.len() > 1); let sous = match kind { "DEPOT" => "DEPOTS", "ARCHIVE" => "ARCHIVES", "LIVRAISON" | "RAPPORT" | "DOCUMENT" => "DOCUMENTS", "PREUVE" | "RESULTAT" => "PREUVES", _ => "" }; let cible = if sous.is_empty() { z.clone() } else { z.join(sous) }.join(nom(Path::new(path)));
        let mut impact: Vec<String> = vec![]; if vivantes > 0 { impact.push(format!("{vivantes} session(s) y travaillent en ce moment")); } else if sessions > 0 { impact.push(format!("{sessions} session(s) ne retrouveraient plus leur dossier")); } if copies > 0 { impact.push(format!("{copies} copie(s) de travail dépendent de ses dépôts")); } if !paquets.is_empty() { impact.push(format!("{} paquet(s) en ont besoin pour s’ouvrir", paquets.len())); } if recent { impact.push("Modifié depuis moins de quatorze jours".into()); }
        let gene = vivantes > 0 || copies > 0 || !paquets.is_empty() || recent; let st = s(i, "statut"); let mut verifier = vec!["Aucun raccourci, script ou réglage ne cite ce chemin".to_string()]; if kind == "DEPOT" { verifier.push("Modifications non enregistrées et commits non publiés".into()); } if st != "VALIDEE" && st != "OBSERVEE" { verifier.push(format!("Le rattachement à {} est à confirmer par vous", s(p, "name"))); } if plusieurs { verifier.push(format!("Il touche aussi : {}", i["projects"].as_array().into_iter().flatten().skip(1).map(|x| s(x, "name")).collect::<Vec<_>>().join(", "))); } if cible.exists() { verifier.push("Un élément du même nom existe déjà à la destination".into()); }
        o.push(json!({"id": cle(path), "path": path, "name": i["name"], "kind": kind, "cible": cible.to_string_lossy(), "zone": z.to_string_lossy(), "project": {"id": id, "name": p["name"]}, "justification": format!("Le rangement de référence a déjà un dossier pour {} : « {} »", s(p, "name"), z.strip_prefix(re).unwrap_or(z).to_string_lossy()), "source": "Rangement local de référence et registre du 23/12/2026", "statut": st, "evidence": p["evidence"], "confiance": if gene { "ATTENDRE" } else if plusieurs { "FAIBLE" } else if rang(st) >= 4 { "FORTE" } else if rang(st) == 3 { "MOYENNE" } else { "FAIBLE" }, "impact": impact, "verifier": verifier, "at": i["at"]}));
    }
    // Un contenu ne se propose pas à part de son contenant.
    let l: Vec<String> = o.iter().map(|p: &Value| s(p, "path").to_string()).collect(); o.retain(|p| !l.iter().any(|x| norm(x) != norm(s(p, "path")) && under(s(p, "path"), x))); o
}

fn sources(v: &View) -> Vec<Value> {
    let h = home(); let mut o: Vec<Value> = SOURCES.iter().map(|(id, n, p, r)| { let f = h.join(p); let ok = f.exists(); json!({"id": id, "name": n, "path": f.to_string_lossy(), "role": r, "present": ok, "at": if ok { json!(mtime(&f)) } else { Value::Null }, "taille": if f.is_file() { f.metadata().ok().map(|m| m.len()) } else { None }, "comparee": (matches!(*id, "nov" | "r05" | "r07"))}) }).collect();
    o.push(json!({"id": "registre", "name": "Registre compris dans Obsidia", "role": "Trente-quatre projets, leurs chantiers et leurs relations. Issu de vos instructions UI-R05 et du relevé du 23/12.", "present": true, "version": s(&DATA, "schema"), "date": DATA["at"], "comparee": true}));
    o.push(json!({"id": "fondateur", "name": "Vos rattachements dans Obsidia", "role": "Seule source qui vaut validation.", "present": true, "nombre": v.state["links"].as_object().map(Map::len), "comparee": true})); o.push(json!({"id": "p1", "name": "Registre des projets P1", "role": "Projets déclarés dans la gouvernance P1. Lu, jamais modifié ici.", "present": !v.projects.is_empty(), "nombre": v.projects.len(), "comparee": false})); o
}

#[cfg(test)]
mod tests {
    use super::*;
    fn tmp() -> PathBuf { let p = std::env::temp_dir().join(format!("obsidia-inv-{}", crate::util::random_hex(5))); fs::create_dir_all(&p).unwrap(); p }
    fn vue<'a>(state: Value, repos: Vec<Value>) -> View<'a> { View { state, projects: vec![], sessions: &[], terminals: vec![], repos: std::sync::Arc::new(repos), outside: vec![] } }
    fn etat() -> Value { json!({"links": {}, "chantiers": {}, "alias": {}}) }
    #[test]
    fn natures_de_dossier() { let t = tmp(); for n in ["00_A.md", "01_B.md", "02_C.csv"] { fs::write(t.join(n), "x").unwrap(); } fs::create_dir(t.join("PACKAGE_TEST")).unwrap(); let d = dossier(&t); assert_eq!((d.0, d.2.len()), ("LIVRAISON", 1)); let p = t.join("PACKAGE_TEST"); fs::write(p.join("a.exe"), "").unwrap(); assert_eq!(dossier(&p).0, "DOSSIER"); fs::write(p.join("SHA256SUMS.txt"), "").unwrap(); assert_eq!(dossier(&p).0, "PAQUET"); let _ = fs::remove_dir_all(t); }
    #[test]
    fn vie_privee_exclue() { for n in ["dossier d'identité civile privé , OBSIDIA", "CV_Obsidia.pdf", "ETIENNE_SUPPORT_MAITRE_PROFIL_OBSIDIA.docx"] { assert!(PRIVE.is_match(n), "{n}"); } assert!(!PRIVE.is_match("OBSIDIA_P1_AUDIT.zip")); }
    #[test]
    fn statuts_et_contradiction() {
        let d = Dires { depots: HashMap::from([("obsidia-router".into(), vec![("nov", "Brody (routage)".to_string())]), ("obsidia-studio".into(), vec![("nov", "Studio".to_string())])]), ..Default::default() }; let r = |path: &str, remote: &str| { let mut i = json!({"path": path, "name": "x", "kind": "DEPOT", "remote": remote, "branch": "main"}); rattacher(&mut i, &vue(etat(), vec![]), &d); i };
        assert_eq!(s(&r("C:\\w\\a", "github.com/eaubin08/obsidia-studio"), "statut"), "OBSERVEE"); let c = r("C:\\w\\b", "github.com/eaubin08/obsidia-router"); assert_eq!(s(&c, "statut"), "CONTRADICTOIRE"); assert_eq!(s(&c["projects"][0], "id"), "router"); assert_eq!(c["variantes"][0]["dit"], "Brody (routage)"); assert_eq!(s(&r("C:\\w\\c", ""), "statut"), "INCONNUE");
        let mut i = json!({"path": "C:\\x\\OBSIDIA_ARCHIVE_BRODY.zip", "name": "OBSIDIA_ARCHIVE_BRODY.zip", "kind": "ARCHIVE"}); rattacher(&mut i, &vue(etat(), vec![]), &d); assert_eq!(s(&i, "statut"), "CANDIDATE");
    }
    #[test]
    fn date_relue_a_la_milliseconde() { let m = 1798098442.258924; assert!(inchange(&json!(m + 0.0000002), m)); assert!(!inchange(&json!(m - 0.01), m)); assert!(!inchange(&Value::Null, m)); assert!(!inchange(&json!(0.0), 0.0)); }
    #[test]
    fn seul_le_fondateur_valide() { let mut st = etat(); st["links"] = json!({"path:c:\\w\\libre": {"label": "x", "to": {"c1": {"at": 1.0, "basis": "MANUEL"}}}}); let v = vue(st, vec![]); let mut i = json!({"path": "C:\\w\\libre", "name": "libre"}); rattacher(&mut i, &v, &Dires::default()); assert_eq!(s(&i, "statut"), "VALIDEE"); let mut j = json!({"path": "C:\\w\\libre\\sous", "name": "sous"}); rattacher(&mut j, &v, &Dires::default()); assert_eq!(s(&j, "statut"), "INCONNUE"); assert_eq!(j["chantiers"][0]["evidence"], "Contenu dans un dossier rattaché par vous"); }
    #[test]
    fn anomalies_signalees_sans_fusion() {
        let t = tmp(); let r = |p: &str, f: &str, u: &str| json!({"path": p, "name": nom(Path::new(p)), "kind": "DEPOT", "family": f, "remote": u, "statut": "OBSERVEE"}); let items = vec![r("C:\\a\\un", "g/x", "g/x"), r("C:\\b\\deux", "g/x", "g/x"), r("C:\\a\\un\\dedans", "g/y", "g/y"), json!({"path": "C:\\Archive_X.zip", "name": "Archive_X.zip", "kind": "ARCHIVE", "size": 3, "statut": "INCONNUE"}), json!({"path": "C:\\Archive_X", "name": "Archive_X", "kind": "DOSSIER", "statut": "INCONNUE"})]; let mut st = etat(); st["links"] = json!({format!("path:{}\\absent", norm(&t.to_string_lossy())): {"label": "absent", "to": {"c": {}}}});
        let k: Vec<String> = anomalies(&items, &vue(st, vec![]), &Dires::default()).iter().map(|a| s(a, "kind").to_string()).collect(); for x in ["REFERENCE_CASSEE", "COPIES_MULTIPLES", "DEPOT_IMBRIQUE", "DOSSIER_ET_ARCHIVE", "ARCHIVE_SANS_PROJET"] { assert!(k.contains(&x.to_string()), "{x} dans {k:?}"); } assert_eq!(items.len(), 5); let _ = fs::remove_dir_all(t);
    }
    #[test]
    fn proposition_sans_effet() {
        let t = tmp(); let re = t.join("OBSIDIA_REORGANISATION"); fs::create_dir_all(re.join("X108")).unwrap(); let a = t.join("obsidia-engine-proof-core"); fs::create_dir(&a).unwrap(); let p = a.to_string_lossy().into_owned(); let items = vec![json!({"path": p, "name": "obsidia-engine-proof-core", "kind": "DEPOT", "family": "f", "statut": "OBSERVEE", "at": 1.0, "projects": [{"id": "x108", "name": "X108"}]})];
        let l = propositions(&items, &[], &HashMap::new(), &re); assert_eq!(l.len(), 1); assert_eq!(l[0]["confiance"], "FORTE"); assert!(s(&l[0], "cible").ends_with("X108\\DEPOTS\\obsidia-engine-proof-core")); let l = propositions(&items, &[json!({"cwd": p, "alive": true})], &HashMap::new(), &re); assert_eq!(l[0]["confiance"], "ATTENDRE");
        let inv = Inventaire::new(&t); let id = s(&l[0], "id"); assert_eq!(inv.noter(&json!({"id": id, "avis": "RETENUE"})).unwrap()["effet"], "AUCUN_DEPLACEMENT"); assert!(a.exists() && !re.join("X108").join("DEPOTS").exists()); assert!(inv.noter(&json!({"id": "../x", "avis": "RETENUE"})).is_err()); assert!(inv.noter(&json!({"id": id, "avis": "DEPLACER"})).is_err()); let _ = fs::remove_dir_all(t);
    }
    #[test]
    fn aucune_ecriture_ailleurs() { let t = include_str!("inventaire.rs").split("#[cfg(test)]").next().unwrap(); for m in ["rename", "remove_file", "remove_dir", "fs::copy", "create_dir", "fs::write", "Command::new"] { assert!(!t.contains(m), "{m}"); } }
    #[test]
    fn csv_avec_guillemets() { let l = csv("\u{feff}A;B\r\n\"x;y\";\"d\"\"e\"\n"); assert_eq!((l[0]["A"].as_str(), l[0]["B"].as_str()), ("x;y", "d\"e")); }
}
