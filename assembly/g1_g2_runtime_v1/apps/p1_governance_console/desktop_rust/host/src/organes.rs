//! Organes natifs : registre, états mesurés, appels et échanges. Aucune logique d'organe ici : l'hôte choisit une adresse dans une table fermée,
//! transmet, puis rapporte la réponse telle quelle. Une panne reste une panne : aucun résultat n'est fabriqué. KX108 décide seul.
use crate::{util::{cut, fail, now, read_json, s, uuid4, write_atomic, Fail, Lock, Res}};
use serde_json::{json, Map, Value};
use std::{net::{SocketAddr, TcpStream}, path::{Path, PathBuf}, sync::{LazyLock, Mutex}, time::Duration};

pub static DATA: LazyLock<Value> = LazyLock::new(|| serde_json::from_str(include_str!("organes.json")).expect("organes.json"));
/// Échanges gardés par espace et par organe : de quoi retrouver une réponse arrivée après un changement d'espace. Ce n'est pas une mémoire native.
const GARDES: usize = 25;
const MAX_REPONSE: usize = 120_000;
const MAX_MESSAGE: usize = 2000;
/// Raisons qui disent une panne ou une absence, et non un refus motivé de l'organe.
const PANNES: &[&str] = &["RUNTIME_ABSENT", "ORGANE_SANS_REPONSE", "DELAI_DEPASSE", "UWG_UNREACHABLE"];

fn arr<'a>(v: &'a Value, k: &str) -> &'a [Value] { v[k].as_array().map(Vec::as_slice).unwrap_or(&[]) }
pub fn organe(id: &str) -> Option<&'static Value> { arr(&DATA, "organes").iter().find(|o| s(o, "id") == id) }
fn capacite(o: &'static Value, id: &str) -> Option<&'static Value> { arr(o, "capacites").iter().find(|c| s(c, "id") == id) }
fn enc(t: &str) -> String { t.bytes().map(|b| if b.is_ascii_alphanumeric() || b"-_.~".contains(&b) { (b as char).to_string() } else { format!("%{b:02X}") }).collect() }
pub fn espace_ok(e: &str) -> bool { e == "general" || (4..=16).contains(&e.len()) && e.bytes().all(|b| b.is_ascii_lowercase() || b.is_ascii_digit()) }
fn home() -> PathBuf { PathBuf::from(std::env::var("USERPROFILE").unwrap_or_default()) }
/// Dossier de la capacité dans OBSIDIA_UNIFIED, quand la source en fait partie.
fn cap_dir(src: &str) -> Option<PathBuf> { let mut p = src.split('\\'); (p.next()? == "OBSIDIA_UNIFIED" && p.next()? == "capabilities").then(|| p.next().map(|c| home().join("OBSIDIA_UNIFIED").join("capabilities").join(c)))? }

/// Demande prête à partir : adresse fermée, corps limité aux champs prévus, conversation toujours tirée de l'espace demandeur.
#[derive(Debug, PartialEq)]
pub struct Demande { pub methode: String, pub route: String, pub corps: Option<Value>, pub delai: u64 }
pub fn preparer(org: &str, cap: &str, espace: &str, entree: &Value, contexte: &[Value]) -> Res<Demande> {
    let c = organe(org).and_then(|o| capacite(o, cap)).ok_or(Fail(404, "CAPACITE_INCONNUE".into()))?; let a = &c["appel"];
    if !a.is_object() { return fail(409, "CAPACITE_NON_RACCORDEE"); } if !espace_ok(espace) { return fail(422, "ESPACE_INVALIDE"); }
    let mut corps = Map::new(); for k in arr(a, "champs").iter().filter_map(Value::as_str) { if let Some(v) = entree.get(k) { corps.insert(k.into(), v.clone()); } }
    if corps.contains_key("message") || arr(a, "champs").iter().any(|k| k == "message") {
        let m = s(entree, "message").trim(); if m.is_empty() { return fail(422, "MESSAGE_REQUIRED"); }
        let t = if contexte.is_empty() { m.to_string() } else { format!("{m}\n\nContexte choisi :\n{}", contexte.iter().map(|x| format!("- {}{}", s(x, "label"), if s(x, "ref").is_empty() { String::new() } else { format!(" : {}", s(x, "ref")) })).collect::<Vec<_>>().join("\n")) };
        // Le service couperait en silence au-delà : on refuse plutôt que de transmettre une question tronquée.
        if t.chars().count() > MAX_MESSAGE { return fail(422, "MESSAGE_TROP_LONG"); } corps.insert("message".into(), json!(t));
    }
    if s(a, "route").starts_with("/api/v16/atelier/say") { corps.insert("scope".into(), json!(if espace == "general" { org.to_string() } else { format!("{org}-{espace}") })); }
    let route = match s(a, "route").strip_prefix("uwg:") { None => s(a, "route").to_string(), Some(r) => { let q = s(entree, "q").trim(); if q.is_empty() { return fail(422, "MESSAGE_REQUIRED"); } format!("/api/ws/uwg/get?path={}", enc(&r.replace("{q}", &enc(&cut(q, 200))))) } };
    Ok(Demande { methode: s(a, "methode").into(), route, corps: (s(a, "methode") == "POST").then(|| Value::Object(corps)), delai: a["delai"].as_u64().unwrap_or(60) })
}
/// Lecture d'une réponse : REPONSE, REFUS motivé par l'organe, ou ERREUR de communication. Puis qui a répondu.
pub fn lire(r: Result<Value, (u16, String)>) -> (&'static str, String, Value, &'static str) {
    match r {
        Err((c, m)) if (400..500).contains(&c) => ("REFUS", m, Value::Null, ""), Err((_, m)) => ("ERREUR", m, Value::Null, ""),
        Ok(v) => {
            let x = if v["reply"].is_object() { &v["reply"] } else { &v }; let raison = s(x, "reason").to_string();
            if v["reachable"] == false { return ("ERREUR", "UWG_UNREACHABLE".into(), Value::Null, ""); } if v["available"] == false { return ("ERREUR", "ORGANE_SANS_REPONSE".into(), Value::Null, ""); }
            let ext = if s(x, "fallback").is_empty() { "NATIF" } else { "EXTERNE" };
            if x["ok"] == false { let st = if PANNES.contains(&raison.as_str()) { "ERREUR" } else { "REFUS" }; let m = if raison.is_empty() { cut(s(x, "text"), 400) } else { raison }; return (st, m, if st == "ERREUR" { Value::Null } else { v }, ext); }
            ("REPONSE", String::new(), v, ext)
        }
    }
}

pub struct Organes { file: PathBuf, m: Mutex<Value> }
impl Organes {
    pub fn new(data: &Path) -> Self {
        let file = data.join("organes_echanges.json"); let mut v = read_json(&file); if !v["echanges"].is_array() { v = json!({"echanges": [], "derniers": {}}); }
        for e in v["echanges"].as_array_mut().into_iter().flatten() { if e["statut"] == "EN_COURS" { e["statut"] = json!("INTERROMPU"); e["raison"] = json!("Obsidia a été fermée avant la réponse."); } }
        Self { file, m: Mutex::new(v) }
    }
    fn garder(&self, v: &Value) { let _ = write_atomic(&self.file, &serde_json::to_vec(v).unwrap_or_default()); }
    pub fn journal(&self, espace: &str, org: &str) -> Value { let g = self.m.get(); json!({"items": arr(&g, "echanges").iter().rev().filter(|e| s(e, "espace") == espace && (org.is_empty() || s(e, "organe") == org)).cloned().collect::<Vec<_>>()}) }
    pub fn echanges(&self) -> Vec<Value> { arr(&self.m.get(), "echanges").to_vec() }
    pub fn effacer(&self, espace: &str, id: &str) -> Value { let mut g = self.m.get(); if let Some(l) = g["echanges"].as_array_mut() { l.retain(|e| s(e, "espace") != espace || (!id.is_empty() && s(e, "id") != id) || e["statut"] == "EN_COURS"); } self.garder(&g); json!({"ok": true}) }
    /// L'échange est inscrit avant l'appel, avec son espace d'origine et ce qui est transmis.
    pub fn ouvrir(&self, org: &str, cap: &str, b: &Value, contexte: &[Value]) -> Value {
        let o = organe(org).unwrap(); let c = capacite(o, cap).unwrap();
        let e = json!({"id": uuid4(), "organe": org, "organe_nom": o["nom"], "capacite": cap, "capacite_nom": c["nom"], "espace": s(b, "espace"), "espace_nom": cut(s(b, "espace_nom"), 80), "origine": cut(s(b, "origine"), 200), "nature": c["nature"], "entree": resume(&b["entree"]), "contexte": contexte, "source": c["source"], "version": version(s(c, "source")), "limites": c["limites"], "autorite": o["autorite"], "statut": "EN_COURS", "depuis": now()});
        let mut g = self.m.get(); let l = g["echanges"].as_array_mut().unwrap(); l.push(e.clone());
        let k = (s(&e, "espace").to_string(), org.to_string()); let n = l.iter().filter(|x| s(x, "espace") == k.0 && s(x, "organe") == k.1).count();
        for _ in GARDES..n { if let Some(i) = l.iter().position(|x| s(x, "espace") == k.0 && s(x, "organe") == k.1 && x["statut"] != "EN_COURS") { l.remove(i); } } self.garder(&g); e
    }
    pub fn fermer(&self, id: &str, r: Result<Value, (u16, String)>) -> Value {
        let (st, raison, v, moteur) = lire(r); let brut = v.to_string(); let mut g = self.m.get(); let t = now();
        let Some(e) = g["echanges"].as_array_mut().into_iter().flatten().find(|e| s(e, "id") == id) else { return Value::Null };
        e["statut"] = json!(st); e["raison"] = json!(raison); e["moteur"] = json!(moteur); e["fini"] = json!(t); e["ms"] = json!(((t - e["depuis"].as_f64().unwrap_or(t)) * 1000.0).round());
        let entier = v.clone(); if brut.len() > MAX_REPONSE { e["resultat"] = Value::Null; e["tronque"] = json!({"octets": brut.len(), "debut": cut(&brut, 4000)}); } else { e["resultat"] = v; }
        let mut rendu = e.clone(); if brut.len() > MAX_REPONSE { rendu["resultat"] = entier; }
        let clef = format!("{}.{}", s(e, "organe"), s(e, "capacite")); let d = json!({"statut": st, "at": t, "ms": e["ms"], "raison": e["raison"], "moteur": moteur}); g["derniers"][clef] = d; self.garder(&g); rendu
    }
    /// Registre avec ses cinq états. Chacun est établi à part, avec ce qui le prouve ; `null` veut dire « non établi ».
    pub fn registre(&self, p1: &Value, p1_port: u16, socle: &Value) -> Value {
        let marche = p1["state"] == "RUNNING"; let g = self.m.get().clone(); let h = home();
        let organes: Vec<Value> = arr(&DATA, "organes").iter().map(|o| { let mut o = o.clone(); let id = s(&o, "id").to_string();
            for c in o["capacites"].as_array_mut().into_iter().flatten() {
                let src = s(c, "source").to_string(); let la = h.join(&src).exists(); let d = cap_dir(&src); let st = d.as_ref().map(|d| read_json(&d.join("STATUS.json"))).unwrap_or(Value::Null); let relie = c["appel"].is_object(); let der = g["derniers"][format!("{id}.{}", s(c, "id"))].clone();
                let cid = d.as_ref().and_then(|d| d.file_name().map(|n| n.to_string_lossy().split('_').next().unwrap_or("").to_string()));
                let passes = st["passed"].as_u64(); let rates = st["failed"].as_u64().unwrap_or(0);
                c["canonique"] = json!(cid.clone().unwrap_or_else(|| format!("{id}.{}", s(c, "id")))); c["version"] = version(&src); c["dernier"] = der.clone();
                c["etats"] = json!({
                    "EXISTANTE": {"oui": la, "preuve": if la { format!("Source présente : {src}") } else { format!("Source introuvable : {src}") }},
                    "TESTEE": {"oui": passes.map(|n| n > 0 && rates == 0), "preuve": match passes { Some(n) => format!("{n} réussis, {rates} échec(s), relevé du {}", cut(s(&st, "when"), 10)), None => "Aucun relevé d’essais lu à côté de cette source".into() }},
                    "RACCORDEE": {"oui": relie, "preuve": if relie { format!("Adaptateur : {} {}", s(&c["appel"], "methode"), s(&c["appel"], "route").split('?').next().unwrap_or("")) } else { "Aucun adaptateur appelable".into() }},
                    "DISPONIBLE": {"oui": if !relie { json!(false) } else if der.is_null() { Value::Null } else { json!(der["statut"] != "ERREUR") }, "preuve": if !relie { "Sans adaptateur, rien à appeler".into() } else if der.is_null() { if marche { "Service P1 démarré, capacité pas encore appelée".to_string() } else { "Le service P1 démarre à la première demande".to_string() } } else { "D’après le dernier appel réel".into() }, "at": der["at"]},
                    "AUTORISEE": {"oui": if s(c, "nature") == "LECTURE" && relie { Value::Null } else { json!(false) }, "preuve": c["autorisation"]}});
            } let docs: Vec<Value> = arr(&o, "docs").iter().filter_map(Value::as_str).map(|p| json!({"path": h.join(p), "present": h.join(p).exists()})).collect(); o["docs"] = json!(docs); for x in o["structures"].as_array_mut().into_iter().flatten() { let p = h.join(x[4].as_str().unwrap_or("")); x[4] = json!(p); if let Some(l) = x.as_array_mut() { l.push(json!(p.exists())); } } o }).collect();
        let ici = std::env::var("COMPUTERNAME").unwrap_or_else(|_| "cet ordinateur".into()); let sv = |nom: &str, machine: &str, runtime: &str, adresse: String, etat: &str, version: Value, note: &str| json!({"nom": nom, "machine": machine, "runtime": runtime, "adresse": adresse, "etat": etat, "version": version, "note": note, "vu_a": now()});
        let [p8766, p8765, oll] = repondent([8766, 8765, 11434]); let uwg = if p8766 { Some(8766u16) } else { p8765.then_some(8765) }; let unif = h.join("OBSIDIA_UNIFIED").join("capabilities").is_dir();
        let services = vec![
            sv("Hôte Obsidia", &ici, "Rust", "cette fenêtre".into(), "REPOND", json!(env!("OBSIDIA_COMMIT")), "Transporte et affiche. Aucune autorité."),
            sv("Service P1", &ici, "Python", if marche { format!("127.0.0.1:{p1_port}") } else { String::new() }, if marche { "REPOND" } else { "ARRETE" }, Value::Null, "Démarre à la première demande."),
            sv("Socle P1 de référence", &ici, "Fichiers", s(socle, "root").into(), if socle["ok"] == true { "SOURCE_LUE" } else { "INACCESSIBLE" }, socle["commit"].clone(), "Lu sans être modifié."),
            sv("OBSIDIA_UNIFIED", &ici, "Processus isolés", h.join("OBSIDIA_UNIFIED").to_string_lossy().into(), if unif { "SOURCE_LUE" } else { "INACCESSIBLE" }, Value::Null, "Aucun service : un programme court par appel."),
            sv("Universal World Graph", &ici, "Python", uwg.map(|p| format!("127.0.0.1:{p}")).unwrap_or_default(), if uwg.is_some() { "PORT_OUVERT" } else { "ARRETE" }, Value::Null, "Son contrat est contrôlé à la première recherche. Obsidia ne le démarre pas."),
            sv("Ollama, modèles locaux", &ici, "Ollama", "127.0.0.1:11434".into(), if oll { "PORT_OUVERT" } else { "ARRETE" }, Value::Null, "Sert au secours de Brody. Obsidia ne le démarre pas."),
            sv("World Physique", &ici, "Sans service", h.join("Desktop").join("brody-world-physique-obsidien-").to_string_lossy().into(), if h.join("Desktop").join("brody-world-physique-obsidien-").is_dir() { "SOURCE_SANS_RUNTIME" } else { "INACCESSIBLE" }, Value::Null, "Ses campagnes tournent dans son propre chantier.")];
        json!({"releve": DATA["releve"], "at": now(), "organes": organes, "relations": arr(&DATA, "relations").iter().map(|r| { let mut r = r.clone(); if !s(&r, "source").is_empty() { let p = h.join(s(&r, "source")); r["present"] = json!(p.exists()); r["source"] = json!(p); } r }).collect::<Vec<_>>(), "dossiers": DATA["dossiers"], "services": services, "autorite": "KX108_ONLY"})
    }
}
/// Un port ouvert dit qu'un programme écoute, sans dire lequel.
/// Ensemble : un port fermé coûte un quart de seconde, trois à la suite se voyaient à l'ouverture d'un organe.
fn repondent<const N: usize>(ports: [u16; N]) -> [bool; N] { std::thread::scope(|s| ports.map(|p| s.spawn(move || repond(p))).map(|t| t.join().unwrap_or(false))) }
fn repond(port: u16) -> bool { TcpStream::connect_timeout(&SocketAddr::from(([127, 0, 0, 1], port)), Duration::from_millis(250)).is_ok() }
/// Version lue sur place : date du relevé d'essais de la capacité, ou de la source elle-même.
fn version(src: &str) -> Value { let p = cap_dir(src); if let Some(d) = &p { let v = read_json(&d.join("STATUS.json")); if let Some(w) = v["when"].as_str() { return json!(format!("relevé du {}", cut(w, 10))); } } if src.starts_with("obsidia-p1-socle-1347b0d") { return json!("socle 1347b0d"); } Value::Null }
/// Ce qui est gardé d'une demande : le texte court, jamais un contenu volumineux.
fn resume(v: &Value) -> Value { match v { Value::Object(m) => Value::Object(m.iter().map(|(k, x)| (k.clone(), match x { Value::String(t) => json!(cut(t, 2000)), _ if x.to_string().len() > 4000 => json!("(donnée volumineuse, non gardée)"), _ => x.clone() })).collect()), _ => Value::Null } }
/// Références jointes, choisies par la personne : douze au plus, libellé et adresse seulement.
pub fn references(v: &Value) -> Vec<Value> { v.as_array().into_iter().flatten().take(12).filter(|x| !s(x, "label").is_empty()).map(|x| { let mut r = json!({"label": cut(s(x, "label"), 160), "ref": cut(s(x, "ref"), 300)}); if organe(s(x, "organe")).is_some() { r["organe"] = x["organe"].clone(); } r }).collect() }

#[cfg(test)]
mod tests {
    use super::*;
    fn labo() -> PathBuf { let d = std::env::temp_dir().join(format!("obsidia_organes_{}", uuid4())); std::fs::create_dir_all(&d).unwrap(); d }
    #[test]
    fn registre_ferme_et_coherent() {
        let mut vus = std::collections::HashSet::new();
        for o in arr(&DATA, "organes") { for c in arr(o, "capacites") {
            assert!(vus.insert(format!("{}.{}", s(o, "id"), s(c, "id")))); assert!(!s(c, "source").is_empty() && !s(c, "autorisation").is_empty());
            if c["appel"].is_object() { assert_ne!(s(c, "nature"), "EFFET", "{}", s(c, "id")); assert_ne!(s(c, "nature"), "DECISION"); let r = s(&c["appel"], "route"); assert!(["/api/v16/organes/", "/api/v16/convergence/", "/api/v16/atelier/say", "/api/v16/sigma/tooling-advisory", "/api/translator/ir-inspect", "/api/ws/uwg/status", "uwg:/v1/explore/"].iter().any(|p| r.starts_with(p)), "{r}"); }
        } } assert!(organe("kx108").unwrap()["capacites"][0]["appel"].is_null());
    }
    #[test]
    fn conversation_toujours_tiree_de_l_espace() {
        let e = json!({"message": "Bonjour", "scope": "brody-autre1", "environment": "CLIENT"}); let d = |o, x| preparer(o, if o == "brody" { "dialogue" } else { "preparation" }, x, &e, &[]).unwrap().corps.unwrap();
        assert_eq!(d("brody", "abcd1234")["scope"], "brody-abcd1234"); assert_eq!(d("obsidure", "wxyz5678")["scope"], "obsidure-wxyz5678"); assert_eq!(d("obsidure", "general")["scope"], "obsidure"); assert!(d("brody", "general").get("environment").is_none());
        for x in ["", "../a", "ABCD", "a"] { assert_eq!(preparer("brody", "dialogue", x, &e, &[]).unwrap_err().1, "ESPACE_INVALIDE"); }
    }
    #[test]
    fn contexte_visible_et_jamais_tronque() {
        let r = references(&json!([{"label": "Fiche KX108", "ref": "docs/kx.md", "secret": "x"}, {"ref": "sans nom"}])); assert_eq!(r.len(), 1); assert!(r[0].get("secret").is_none());
        let d = preparer("brody", "dialogue", "general", &json!({"message": "Et ?"}), &r).unwrap(); assert_eq!(d.corps.unwrap()["message"], "Et ?\n\nContexte choisi :\n- Fiche KX108 : docs/kx.md");
        assert_eq!(preparer("brody", "dialogue", "general", &json!({"message": "a".repeat(2001)}), &[]).unwrap_err().1, "MESSAGE_TROP_LONG"); assert_eq!(preparer("brody", "dialogue", "general", &json!({"message": " "}), &[]).unwrap_err().1, "MESSAGE_REQUIRED");
    }
    #[test]
    fn capacites_a_effet_non_appelables() { for (o, c) in [("obsidure", "application"), ("jarvis", "gestes"), ("memoire", "ecriture"), ("kx108", "decision"), ("sigma", "surveillance")] { assert_eq!(preparer(o, c, "general", &json!({"message": "x"}), &[]).unwrap_err().1, "CAPACITE_NON_RACCORDEE"); } assert_eq!(preparer("brody", "autre", "general", &json!({}), &[]).unwrap_err().0, 404); }
    #[test]
    fn recherche_du_graphe_echappee() { let d = preparer("uwg", "recherche", "general", &json!({"q": "é&limit=9#/../admin"}), &[]).unwrap(); assert_eq!(d.route, "/api/ws/uwg/get?path=%2Fv1%2Fexplore%2Fgraph%3Fq%3D%25C3%25A9%2526limit%253D9%2523%252F..%252Fadmin%26limit%3D40"); assert!(d.corps.is_none()); }
    #[test]
    fn reponses_lues_sans_embellir() {
        assert_eq!(lire(Err((504, "DELAI_DEPASSE".into()))).0, "ERREUR"); assert_eq!(lire(Err((422, "X".into()))).0, "REFUS"); assert_eq!(lire(Ok(json!({"ok": false, "reason": "RUNTIME_ABSENT"}))).0, "ERREUR"); assert_eq!(lire(Ok(json!({"ok": false, "reason": "JSON_INVALID"}))).0, "REFUS"); assert_eq!(lire(Ok(json!({"reachable": false}))).0, "ERREUR"); assert_eq!(lire(Ok(json!({"available": false, "results": []}))).0, "ERREUR");
        let q = lire(Ok(json!({"reply": {"ok": true, "text": "…", "fallback": "qwen"}}))); assert_eq!((q.0, q.3), ("REPONSE", "EXTERNE")); assert_eq!(lire(Ok(json!({"reply": {"ok": true, "text": "…"}}))).3, "NATIF"); assert!(lire(Ok(json!({"ok": false, "reason": "DELAI_DEPASSE", "result": 1}))).2.is_null());
    }
    #[test]
    fn echanges_rattaches_bornes_et_interrompus() {
        let d = labo(); let o = Organes::new(&d); let b = |e: &str| json!({"espace": e, "espace_nom": "E", "entree": {"message": "q"}}); let a = o.ouvrir("brody", "intention", &b("aaaa1"), &[]); o.ouvrir("brody", "intention", &b("bbbb2"), &[]);
        let r = o.fermer(s(&a, "id"), Ok(json!({"ok": true, "x": 1}))); assert_eq!(r["statut"], "REPONSE"); assert_eq!(arr(&o.journal("aaaa1", "brody"), "items").len(), 1); assert_eq!(arr(&o.journal("bbbb2", ""), "items")[0]["statut"], "EN_COURS"); assert!(arr(&o.journal("cccc3", ""), "items").is_empty());
        for _ in 0..30 { let e = o.ouvrir("memoire", "etat", &b("aaaa1"), &[]); o.fermer(s(&e, "id"), Ok(json!({"n": "x".repeat(MAX_REPONSE)}))); } let l = o.journal("aaaa1", "memoire"); assert_eq!(arr(&l, "items").len(), GARDES); assert!(l["items"][0]["resultat"].is_null() && l["items"][0]["tronque"]["octets"].as_u64().unwrap() > 0);
        let n = Organes::new(&d); assert_eq!(arr(&n.journal("bbbb2", ""), "items")[0]["statut"], "INTERROMPU"); n.effacer("aaaa1", ""); assert!(arr(&n.journal("aaaa1", ""), "items").is_empty()); assert_eq!(arr(&n.journal("bbbb2", ""), "items").len(), 1); std::fs::remove_dir_all(d).unwrap();
    }
    #[test]
    fn etats_non_interchangeables() {
        let d = labo(); let o = Organes::new(&d); let r = o.registre(&json!({"state": "STOPPED"}), 0, &json!({"ok": false})); let c = |i: &str, k: &str| arr(&r, "organes").iter().find(|x| s(x, "id") == i).unwrap()["capacites"].as_array().unwrap().iter().find(|x| s(x, "id") == k).unwrap()["etats"].clone();
        let m = c("memoire", "recherche"); assert_eq!(m["RACCORDEE"]["oui"], true); assert!(m["DISPONIBLE"]["oui"].is_null()); assert_eq!(c("obsidure", "application")["AUTORISEE"]["oui"], false); assert_eq!(c("obsidure", "application")["RACCORDEE"]["oui"], false); assert!(arr(&r, "organes").iter().flat_map(|o| arr(o, "capacites")).all(|c| c["etats"]["AUTORISEE"]["oui"] != true)); assert_eq!(arr(&r, "services")[1]["etat"], "ARRETE"); std::fs::remove_dir_all(d).unwrap();
    }
}
