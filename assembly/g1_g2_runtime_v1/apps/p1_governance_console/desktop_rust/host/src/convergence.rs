//! Convergence native : ce qui relie réellement les organes, et ce qui le prouve. Lecture seule.
//! Une relation, un raccordement, un essai et un usage sont établis séparément. Aucun n'est déduit d'un autre.
use crate::util::*;
use regex::Regex;
use serde_json::{json, Value};
use std::{collections::{BTreeMap, BTreeSet, HashMap}, fs, path::{Path, PathBuf}, sync::{LazyLock, Mutex}};

pub static DATA: LazyLock<Value> = LazyLock::new(|| serde_json::from_str(include_str!("convergence.json")).expect("convergence.json"));
/// Un module n'appartient qu'à un organe : le premier de la liste ordonnée. `jarvis.memory` est à Jarvis, pas à l'organe Mémoire.
static MODULES: LazyLock<Vec<(&'static str, Regex)>> = LazyLock::new(|| arr(&DATA, "ordre_modules").iter().filter_map(Value::as_str).map(|id| { let o = arr(&DATA, "organes").iter().find(|o| s(o, "id") == id).expect("organe"); (id, Regex::new(&format!("(?i){}", s(o, "modules"))).expect("modules")) }).collect());
fn arr<'a>(v: &'a Value, k: &str) -> &'a [Value] { v[k].as_array().map(Vec::as_slice).unwrap_or(&[]) }
fn home() -> PathBuf { PathBuf::from(std::env::var("USERPROFILE").unwrap_or_default()) }
/// Organe d'une capacité, d'après le préfixe de son identifiant.
fn organe_de(cap: &str) -> &'static str { arr(&DATA, "organes").iter().find(|o| o["prefixes"].as_array().into_iter().flatten().filter_map(Value::as_str).any(|p| cap.starts_with(p))).map(|o| s(o, "id")).unwrap_or("") }
fn autorite(organe: &str) -> &'static str { arr(&DATA, "organes").iter().find(|o| s(o, "id") == organe).map(|o| s(o, "autorite")).unwrap_or("Aucune") }
fn nomme(n: &str) -> Option<&'static str> { let n = n.to_lowercase(); arr(&DATA, "organes").iter().find(|o| { let x = s(o, "nom").to_lowercase(); n == x || n == s(o, "id") || n.starts_with(&format!("{x},")) }).map(|o| s(o, "id")) }

/// Modules importés par un fichier Python. Les noms cités dans un texte ou un commentaire ne comptent pas.
fn importes(t: &str) -> BTreeSet<&'static str> {
    static L: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"(?m)^\s*(?:from\s+([\w.]+)\s+import\s+([^\n#]*)|import\s+([^\n#]+))").unwrap());
    let mut r = BTreeSet::new();
    for c in L.captures_iter(t) {
        let m: Vec<String> = match (c.get(1), c.get(3)) { (Some(a), _) => { let a = a.as_str(); c.get(2).map(|x| x.as_str()).unwrap_or("").split(',').map(|x| { let b = x.trim().trim_matches(|c| "()\\ ".contains(c)).split(" as ").next().unwrap_or("").trim(); if b.is_empty() { a.to_string() } else { format!("{a}.{b}") } }).collect() } (_, Some(b)) => b.as_str().split(',').map(|x| x.split(" as ").next().unwrap_or("").trim().to_string()).collect(), _ => vec![] };
        for x in m.iter().filter(|x| !x.rsplit('.').next().unwrap_or("").starts_with("test_")) { if let Some((id, _)) = MODULES.iter().find(|(_, rx)| rx.is_match(x)) { r.insert(*id); } }
    }
    r
}
/// Fichiers d'essai d'une capacité, dans son dossier `tests` et ses sous-dossiers.
fn essais(d: &Path) -> HashMap<String, Vec<PathBuf>> {
    let mut h: HashMap<String, Vec<PathBuf>> = HashMap::new(); let mut file = vec![(d.join("tests"), 0)];
    while let Some((p, n)) = file.pop() { for e in fs::read_dir(p).into_iter().flatten().flatten() { let Ok(t) = e.file_type() else { continue }; if t.is_dir() && n < 4 { file.push((e.path(), n + 1)); } else if t.is_file() { h.entry(e.file_name().to_string_lossy().into_owned()).or_default().push(e.path()); } } } h
}
/// Une composition n'est dite essayée que si un fichier d'essai du relevé importe les deux organes.
/// Un relevé avec échecs ne la déclare jamais réussie : le détail par fichier peut y être incomplet.
fn compositions(base: &Path) -> Vec<Value> {
    let mut out = vec![];
    for e in fs::read_dir(base).into_iter().flatten().flatten() {
        let p = e.path(); let nom = e.file_name().to_string_lossy().into_owned(); let st = read_json(&p.join("STATUS.json")); let Some(l) = st["tests"].as_array() else { continue }; let h = essais(&p);
        let (ok, ko) = (st["passed"].as_u64().unwrap_or(0), st["failed"].as_u64()); let mut par: BTreeMap<Vec<&str>, Vec<String>> = BTreeMap::new();
        for f in l.iter().filter_map(Value::as_str) { let f = f.replace('\\', "/"); let court = f.rsplit('/').next().unwrap_or(&f); for q in h.get(court).into_iter().flatten() { let o = importes(&String::from_utf8_lossy(&fs::read(q).unwrap_or_default())); if o.len() > 1 { par.entry(o.into_iter().collect()).or_default().push(q.to_string_lossy().into_owned()); } } }
        for (o, mut f) in par { f.sort(); f.dedup(); out.push(json!({"organes": o, "capacite": nom.split('_').next(), "dossier": nom, "fichiers": f, "reussis": ok, "echecs": ko, "quand": st["when"], "statut": if ko == Some(0) && ok > 0 { "ESSAYEE" } else { "AVEC_ECHECS" }})); }
    }
    out.sort_by_key(|x| (s(x, "statut") != "ESSAYEE", s(x, "capacite").to_string())); out
}
fn compositions_gardees(base: &Path) -> Vec<Value> {
    static C: LazyLock<Mutex<(f64, Vec<Value>)>> = LazyLock::new(|| Mutex::new((0.0, vec![]))); let mut g = C.get(); if now() - g.0 > 300.0 { *g = (now(), compositions(base)); } g.1.clone()
}
/// La phrase citée est relue dans sa source. Si elle n'y est plus, l'écran le dit.
fn piece(p: &Value, h: &Path) -> Value {
    let f = h.join(s(p, "path")); let mut p = p.clone(); let t = fs::read(&f).ok(); p["etat"] = json!(match &t { None => "ABSENTE", Some(b) if String::from_utf8_lossy(b).contains(s(&p, "citation")) => "CITATION_RETROUVEE", _ => "CITATION_CHANGEE" }); p["path"] = json!(f); p
}
fn etat(oui: Option<bool>, preuve: impl Into<String>) -> Value { json!({"oui": oui, "preuve": preuve.into()}) }

/// Une ligne de matrice par capacité. Les trois populations restent séparées : elles se recouvrent et ne s'additionnent pas.
fn matrice(stack: &Value, reg: &Value, comp: &[Value], h: &Path) -> Vec<Value> {
    let mut l = vec![]; let runtimes: HashMap<&str, &Value> = arr(reg, "services").iter().map(|x| (s(x, "nom"), x)).collect();
    let usages: Vec<(&Value, &Value)> = arr(reg, "organes").iter().flat_map(|o| arr(o, "capacites").iter().map(move |c| (o, c))).collect();
    let composee = |org: &str, cap: &str| { let v: Vec<&Value> = comp.iter().filter(|c| s(c, "capacite") == cap).collect(); if v.is_empty() { return etat(None, if org.is_empty() { "Organe non reconnu" } else { "Aucun fichier d’essai du relevé ne réunit deux organes" }); } let ok = v.iter().any(|c| s(c, "statut") == "ESSAYEE"); etat(Some(ok), format!("{} : {}", if ok { "Essai commun réussi" } else { "Essai commun présent, relevé avec échecs" }, v[0]["organes"].as_array().into_iter().flatten().filter_map(Value::as_str).collect::<Vec<_>>().join(", "))) };
    for c in arr(stack, "capabilities") {
        let id = s(c, "id"); let org = organe_de(id); let la = c["present"] == true; let ad = c["adapter"] == true; let (ok, ko) = (c["passed"].as_u64(), c["failed"].as_u64().unwrap_or(0)); let ici: Vec<&(&Value, &Value)> = usages.iter().filter(|(_, x)| s(x, "canonique") == id).collect(); let relie: Vec<&&(&Value, &Value)> = ici.iter().filter(|(_, x)| x["appel"].is_object()).collect();
        let der = ici.iter().map(|(_, x)| &x["dernier"]).filter(|d| d["statut"] == "REPONSE").max_by(|a, b| a["at"].as_f64().unwrap_or(0.0).total_cmp(&b["at"].as_f64().unwrap_or(0.0)));
        let essai = ok.map(|n| format!("{n} réussis, {ko} échec(s), relevé du {}", cut(s(c, "tested_at"), 10))).unwrap_or_else(|| "Aucun relevé".into());
        l.push(json!({"id": id, "population": "NATIVE", "organe": org, "composant": h.join(s(c, "folder")), "capacite": s(c, "name"), "about": c["about"], "source": h.join(s(c, "folder")), "runtime": "Processus isolé, lancé à la demande", "adaptateur": if ad { "adapter_p1.py" } else { "" }, "test": essai, "preuve": h.join(s(c, "folder")).join("STATUS.json"), "autorite": autorite(org), "limitation": if ko > 0 { format!("{ko} essai(s) en échec au dernier relevé") } else if !ad { "Aucun adaptateur : rien ne l’appelle".into() } else if relie.is_empty() { "Adaptateur présent, sans écran dédié ici".into() } else { String::new() },
            "utilisee_par": ici.iter().map(|(o, x)| json!({"organe": o["id"], "capacite": x["id"], "nom": x["nom"]})).collect::<Vec<_>>(),
            "etats": {"SOURCES": etat(Some(la), if la { "Dossier présent" } else { "Dossier introuvable" }), "INVENTAIRE": etat(Some(true), "Registre des capacités unifiées"), "RUNTIME": etat(None, "Aucun service permanent : un programme court par appel"), "RACCORDEMENT": etat(Some(ad), if ad { "adapter_p1.py présent" } else { "Aucun adaptateur" }), "ESSAIS": etat(ok.map(|n| n > 0 && ko == 0), essai.clone()),
                "UTILISATION": etat(if der.is_some() { Some(true) } else { None }, if der.is_some() { "A répondu ici à une vraie demande" } else { "Aucune réponse relevée dans cette installation" }), "COMPOSITION_TESTEE": composee(org, id), "AUTORISATION": etat(Some(false), "Aucune. Un effet réel passe par KX108")}, "dernier": der}));
    }
    for (o, c) in &usages {
        let e = &c["etats"]; let id = format!("{}.{}", s(o, "id"), s(c, "id")); let uwg = s(o, "id") == "uwg"; let sv = runtimes.get(if uwg { "Universal World Graph" } else { "Service P1" }); let rt = sv.map(|x| s(x, "etat")).unwrap_or("");
        l.push(json!({"id": id, "population": "INTERFACE", "organe": o["id"], "composant": c["canonique"], "capacite": c["nom"], "about": c["description"], "source": h.join(s(c, "source")), "runtime": format!("{} : {}", if uwg { "Universal World Graph" } else { "Service P1" }, match rt { "REPOND" => "répond", "PORT_OUVERT" => "un programme écoute", _ => "arrêté" }), "adaptateur": s(&c["appel"], "route").split('?').next(), "test": e["TESTEE"]["preuve"], "preuve": Value::Null, "autorite": o["autorite"], "limitation": c["limites"], "nature": c["nature"],
            "etats": {"SOURCES": e["EXISTANTE"], "INVENTAIRE": etat(Some(true), "Registre des organes de l’interface"), "RUNTIME": etat(Some(matches!(rt, "REPOND" | "PORT_OUVERT")), "Relevé à l’instant"), "RACCORDEMENT": e["RACCORDEE"], "ESSAIS": e["TESTEE"], "UTILISATION": etat(if c["dernier"]["statut"] == "REPONSE" { Some(true) } else { None }, if c["dernier"].is_null() { "Jamais appelée ici" } else { "D’après le dernier appel réel" }), "COMPOSITION_TESTEE": composee(s(o, "id"), s(c, "canonique")), "AUTORISATION": e["AUTORISEE"]}, "dernier": c["dernier"]}));
    }
    for c in arr(stack, "not_integrated") {
        let id = s(c, "id"); let org = organe_de(id); let statut = match s(c, "status") { "NOT_IMPORTED" => "Non importée", "SOURCES_IMPORTED" => "Sources importées, non raccordées", "X138_SCOPE" => "Appartient au chantier X138, en cours", "TO_DECIDE" => "Décision du Fondateur attendue", x => x };
        l.push(json!({"id": format!("{id} "), "population": "CANDIDATE", "organe": org, "composant": id, "capacite": c["name"], "about": c["action"], "source": c["source"], "runtime": "Aucun", "adaptateur": "", "test": if s(c, "original").is_empty() { "Aucun relevé" } else { s(c, "original") }, "preuve": Value::Null, "autorite": autorite(org), "limitation": statut,
            "etats": {"SOURCES": etat(None, if s(c, "source").is_empty() { "Emplacement non précisé par le registre" } else { s(c, "source") }), "INVENTAIRE": etat(Some(true), "Registre des capacités unifiées, non intégrée"), "RUNTIME": etat(Some(false), "Aucun"), "RACCORDEMENT": etat(Some(false), statut), "ESSAIS": etat(None, if s(c, "original").is_empty() { "Aucun relevé" } else { "Relevé d’origine, non rejoué ici" }), "UTILISATION": etat(None, "Aucun usage possible d’ici"), "COMPOSITION_TESTEE": etat(None, "Aucun essai lu"), "AUTORISATION": etat(Some(false), "Aucune")}}));
    }
    l
}
/// Ajoute ce qui se lit entre les lignes : composition seulement envisageable, candidature et dépendance manquante.
fn completer(l: &mut [Value], rel: &[Value]) {
    for x in l { let org = s(x, "organe").to_string(); let avec: BTreeSet<String> = rel.iter().filter(|r| s(r, "a") != s(r, "b") && !org.is_empty()).filter_map(|r| if s(r, "a") == org { Some(s(r, "vers")) } else if s(r, "b") == org { Some(s(r, "de")) } else { None }).map(str::to_string).collect();
        let e = |x: &Value, k: &str| x["etats"][k]["oui"].as_bool(); let testee = e(x, "COMPOSITION_TESTEE") == Some(true); let cand = s(x, "population") == "CANDIDATE" || e(x, "RACCORDEMENT") == Some(false); let mut manque = vec![]; if e(x, "SOURCES") == Some(false) { manque.push("la source"); } if e(x, "RACCORDEMENT") == Some(false) { manque.push("un adaptateur"); } if s(x, "population") == "INTERFACE" && e(x, "RACCORDEMENT") == Some(true) && e(x, "RUNTIME") == Some(false) { manque.push("son service, arrêté à cet instant"); }
        x["etats"]["COMPOSITION_POSSIBLE"] = if testee { etat(Some(true), "Déjà réunie dans un essai") } else if avec.is_empty() { etat(None, "Aucune relation déclarée pour cet organe") } else { etat(None, format!("Envisageable d’après les relations déclarées de l’organe avec {}. Non démontrée", avec.into_iter().collect::<Vec<_>>().join(", "))) };
        x["etats"]["CANDIDATE"] = etat(Some(cand), if cand { "Repérée sans être appelable" } else { "Appelable" }); x["etats"]["DEPENDANCE_MANQUANTE"] = etat(Some(!manque.is_empty()), if manque.is_empty() { "Aucune relevée".to_string() } else { format!("Il manque {}", manque.join(" et ")) });
    }
}
/// Relations déclarées entre organes, toutes origines confondues, sans doublon exact.
fn relations(reg: &Value) -> Vec<Value> {
    let mut vu = BTreeSet::new(); let mut l = vec![]; let projet = |id: &str| crate::carte::project(id).map(|p| s(p, "name").to_string()).unwrap_or_else(|| id.into());
    for r in arr(reg, "relations") { l.push(json!({"de": r["de"], "verbe": r["verbe"], "vers": r["vers"], "nature": r["nature"], "statut": r["statut"], "preuve": r["note"], "source": r["source"], "ligne": r["ligne"], "origine": "Code relu", "a": nomme(s(r, "de")), "b": nomme(s(r, "vers"))})); }
    for r in arr(&crate::carte::DATA, "relations") { let (a, b) = (s(r, "from"), s(r, "to")); l.push(json!({"de": projet(a), "verbe": r["what"], "vers": projet(b), "statut": r["status"], "preuve": r["evidence"], "source": Value::Null, "origine": r["source"], "a": nomme(a), "b": nomme(b)})); }
    l.retain(|r| vu.insert((s(r, "de").to_lowercase(), s(r, "verbe").to_lowercase(), s(r, "vers").to_lowercase()))); l
}
/// Paires d'organes, avec ce qui est établi pour chacune. Aucune colonne n'en remplit une autre.
fn paires(rel: &[Value], comp: &[Value], pieces: &[Value], echanges: &[Value]) -> Vec<Value> {
    #[derive(Default)] struct P { rel: Vec<Value>, comp: Vec<Value>, pieces: Vec<Value>, usage: Vec<Value> }
    let mut m: BTreeMap<(String, String), P> = BTreeMap::new(); let k = |a: &str, b: &str| if a < b { (a.to_string(), b.to_string()) } else { (b.to_string(), a.to_string()) };
    for r in rel { let (a, b) = (s(r, "a"), s(r, "b")); if !a.is_empty() && !b.is_empty() && a != b { m.entry(k(a, b)).or_default().rel.push(r.clone()); } }
    let mut tous = |v: &Value, f: &dyn Fn(&mut P, Value)| { let o: Vec<&str> = v["organes"].as_array().into_iter().flatten().filter_map(Value::as_str).collect(); for i in 0..o.len() { for j in i + 1..o.len() { f(m.entry(k(o[i], o[j])).or_default(), v.clone()); } } };
    for c in comp { tous(c, &|p, v| p.comp.push(v)); } for c in pieces { tous(c, &|p, v| p.pieces.push(v)); }
    for e in echanges.iter().filter(|e| e["statut"] == "REPONSE") { let b = s(e, "organe"); let de: BTreeSet<&str> = arr(e, "contexte").iter().map(|c| s(c, "organe")).filter(|a| !a.is_empty() && *a != b).collect(); for a in de { m.entry(k(a, b)).or_default().usage.push(json!({"id": e["id"], "de": a, "vers": b, "capacite": e["capacite_nom"], "at": e["depuis"], "espace": e["espace_nom"]})); } }
    m.into_iter().map(|((a, b), p)| json!({"id": format!("{a}+{b}"), "a": a, "b": b, "relations": p.rel, "essayee": p.comp.iter().any(|c| s(c, "statut") == "ESSAYEE"), "compositions": p.comp, "pieces": p.pieces, "usages": p.usage})).collect()
}
pub fn vue(stack: &Value, reg: &Value, echanges: &[Value]) -> Value {
    let h = home(); let comp = compositions_gardees(&h.join("OBSIDIA_UNIFIED").join("capabilities")); let rel = relations(reg); let pieces: Vec<Value> = arr(&DATA, "pieces").iter().map(|p| piece(p, &h)).collect(); let mut mat = matrice(stack, reg, &comp, &h); completer(&mut mat, &rel); let pa = paires(&rel, &comp, &pieces, echanges);
    let refs: Vec<Value> = arr(&DATA, "references").iter().map(|r| { let mut r = r.clone(); let p = h.join(s(&r, "path")); r["present"] = json!(p.exists()); r["path"] = json!(p); r }).collect();
    // Une seule population, les capacités natives : chaque marche est comptée sur les mêmes lignes.
    let n = |f: &dyn Fn(&Value) -> bool| mat.iter().filter(|x| x["population"] == "NATIVE" && f(x)).count(); let oui = |x: &Value, k: &str| x["etats"][k]["oui"] == true;
    json!({"at": now(), "releve": DATA["releve"], "organes": arr(&DATA, "organes").iter().map(|o| json!({"id": o["id"], "nom": o["nom"], "page": o["page"], "autorite": o["autorite"]})).collect::<Vec<_>>(), "paires": pa, "relations": rel, "compositions": comp, "pieces": pieces, "matrice": mat, "references": refs, "services": reg["services"],
        "marches": {"CAPACITE": n(&|x| oui(x, "SOURCES")), "IMPLEMENTATION": n(&|x| oui(x, "RACCORDEMENT")), "PREUVE": n(&|x| oui(x, "ESSAIS")), "USAGE": n(&|x| oui(x, "UTILISATION")), "total": n(&|_| true)}, "autorite": "KX108_ONLY"})
}

#[cfg(test)]
mod tests {
    use super::*;
    fn labo() -> PathBuf { let d = std::env::temp_dir().join(format!("obsidia-conv-{}", random_hex(6))); fs::create_dir_all(&d).unwrap(); d }
    fn cap(b: &Path, nom: &str, ko: u64, test: &str) { let d = b.join(nom).join("tests"); fs::create_dir_all(&d).unwrap(); fs::write(d.join("test_x.py"), test).unwrap(); fs::write(b.join(nom).join("STATUS.json"), json!({"passed": 3, "failed": ko, "tests": ["test_x.py"], "when": "2026-12-22"}).to_string()).unwrap(); }
    #[test]
    fn seuls_les_imports_comptent() {
        let v = |t: &str| importes(t).into_iter().collect::<Vec<_>>();
        assert_eq!(v("from app.sigma.guard import x\nimport app.kx108.core as k\n"), ["kx108", "sigma"]); assert!(v("# sigma et kx108\nnom = 'app.brody.memory'\n").is_empty()); assert_eq!(v("from app import sigma\n"), ["sigma"]); assert!(v("import in_memory_x\nimport json\n").is_empty());
        for (t, o) in [("from jarvis.memory import A\n", "jarvis"), ("from brody_world_physique.jarvis_vision_v0 import (\n", "world-physique"), ("from brody.memory.swarm import (\n", "memoire"), ("from obsidia_domain_translator_v0 import t\n", "p1"), ("from scripts.kernel.kx108_proof_memory_boundary_v1 import (\n", "kx108")] { assert_eq!(v(t), [o], "{t}"); } assert!(v("import test_kx108_gate as A\nimport sigma_registry_descriptor_v1 as d\n").is_empty());
    }
    #[test]
    fn composition_jamais_reussie_avec_des_echecs() {
        let d = labo(); let t = "from app.sigma import a\nfrom app.kx108 import b\n"; cap(&d, "CAP-A_a", 0, t); cap(&d, "CAP-B_b", 2, t); cap(&d, "CAP-C_c", 0, "from app.sigma import a\n"); let c = compositions(&d); assert_eq!(c.len(), 2); assert_eq!((s(&c[0], "capacite"), s(&c[0], "statut")), ("CAP-A", "ESSAYEE")); assert_eq!(s(&c[1], "statut"), "AVEC_ECHECS"); let _ = fs::remove_dir_all(&d);
    }
    #[test]
    fn relation_n_est_ni_essai_ni_usage() {
        let r = [json!({"a": "p1", "b": "kx108", "statut": "CONTRAT"})]; let p = paires(&r, &[], &[], &[]); assert_eq!(p[0]["essayee"], false); assert!(arr(&p[0], "usages").is_empty());
        let e = [json!({"id": "1", "organe": "brody", "statut": "REPONSE", "contexte": [{"label": "x", "organe": "memoire"}]}), json!({"id": "2", "organe": "sigma", "statut": "ERREUR", "contexte": [{"label": "x", "organe": "memoire"}]}), json!({"id": "3", "organe": "brody", "statut": "REPONSE", "contexte": [{"label": "sans organe"}]})];
        let p = paires(&[], &[], &[], &e); assert_eq!(p.len(), 1); assert_eq!(s(&p[0], "id"), "brody+memoire"); assert_eq!(p[0]["essayee"], false);
    }
    #[test]
    fn citation_relue() { let d = labo(); fs::write(d.join("a.md"), "verdict HOLD").unwrap(); let p = |c: &str, f: &str| s(&piece(&json!({"path": f, "citation": c}), &d), "etat").to_string(); assert_eq!(p("HOLD", "a.md"), "CITATION_RETROUVEE"); assert_eq!(p("ACT", "a.md"), "CITATION_CHANGEE"); assert_eq!(p("HOLD", "b.md"), "ABSENTE"); let _ = fs::remove_dir_all(&d); }
    #[test]
    fn donnees_coherentes() { let ids: BTreeSet<&str> = arr(&DATA, "organes").iter().map(|o| s(o, "id")).collect(); for p in arr(&DATA, "pieces") { for o in arr(p, "organes") { assert!(ids.contains(o.as_str().unwrap())); } } assert_eq!(organe_de("CAP-KX108-05"), "kx108"); assert_eq!(nomme("Jarvis, gestes sur le PC"), Some("jarvis")); assert_eq!(nomme("Interface"), None); assert_eq!(autorite("sigma"), "Avis consultatif"); }
    #[test]
    fn autorisation_jamais_accordee() {
        let st = json!({"capabilities": [{"id": "CAP-SIG-01", "name": "x", "folder": "f", "present": true, "adapter": true, "passed": 5, "failed": 0}], "not_integrated": [{"id": "CAP-TLA-01", "name": "y", "status": "NOT_IMPORTED"}]}); let mut m = matrice(&st, &json!({}), &[], Path::new("C:\\x")); completer(&mut m, &[json!({"a": "sigma", "b": "p1", "de": "Sigma", "vers": "P1"})]); assert_eq!(m.len(), 2); assert!(m[0]["etats"]["COMPOSITION_POSSIBLE"]["oui"].is_null()); assert!(s(&m[0]["etats"]["COMPOSITION_POSSIBLE"], "preuve").contains("P1. Non démontrée")); assert_eq!(m[0]["etats"]["DEPENDANCE_MANQUANTE"]["oui"], false); assert_eq!(m[1]["etats"]["CANDIDATE"]["oui"], true); assert_eq!(m[1]["etats"]["DEPENDANCE_MANQUANTE"]["oui"], true);
        for x in &m { assert_eq!(x["etats"]["AUTORISATION"]["oui"], false); assert!(x["etats"]["UTILISATION"]["oui"].is_null()); assert!(x["etats"]["COMPOSITION_TESTEE"]["oui"].is_null()); }
    }
    #[test]
    fn aucune_ecriture() { let t = include_str!("convergence.rs").split("#[cfg(test)]").next().unwrap(); for m in ["write", "remove_", "create_dir", "rename", "Command::new"] { assert!(!t.contains(m), "{m}"); } }
}
