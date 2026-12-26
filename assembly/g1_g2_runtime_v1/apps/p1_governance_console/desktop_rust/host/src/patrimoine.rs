//! Patrimoine : retrouver les documents là où ils sont. Rien n'est copié, déplacé ni ouvert pour être classé.
//! Le classement vient du nom et de l'emplacement. Un document présent n'est jamais dit validé.
use crate::{dossier::PASSE, files::protected, util::*};
use regex::Regex;
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{collections::{BTreeMap, HashMap}, fs, io::Read, path::{Path, PathBuf}, sync::{Arc, LazyLock, Mutex}};

pub static DATA: LazyLock<Value> = LazyLock::new(|| serde_json::from_str(include_str!("patrimoine.json")).expect("patrimoine.json"));
/// Papiers civils. Les travaux sur l'identité d'Oxygen ne sont pas concernés.
static CIVIL: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"(?i)identit[ée][ _-]+civile|passeport|(^|[^a-z])cv([^a-z]|$)|priv[ée](e|es|s)?([^a-z]|$)").unwrap());
const ARCHIVES: &[&str] = &["zip", "7z", "rar", "tar", "gz", "tgz", "bundle"];
const PAR_ZONE: usize = 5000; const FRAIS: f64 = 900.0; const PAGE: usize = 100;
fn arr<'a>(v: &'a Value, k: &str) -> &'a [Value] { v[k].as_array().map(Vec::as_slice).unwrap_or(&[]) }
fn home() -> PathBuf { PathBuf::from(std::env::var("USERPROFILE").unwrap_or_default()) }
fn nom(p: &Path) -> String { p.file_name().map(|n| n.to_string_lossy().into_owned()).unwrap_or_default() }

/// Type et statut d'un fichier, avec la raison. `None` : pas un document du patrimoine (code, configuration).
pub fn classer(rel: &str) -> Option<(&'static str, &'static str, String)> {
    let rel = rel.replace('/', "\\"); let n = rel.rsplit('\\').next()?.to_lowercase(); let ext = n.rsplit_once('.').map(|x| x.1).unwrap_or(""); let sans = n.strip_suffix(&format!(".{ext}")).unwrap_or(&n);
    let mots: Vec<&str> = sans.split(|c: char| !c.is_alphanumeric()).filter(|m| !m.is_empty()).collect(); let a = |l: &[&'static str]| l.iter().find(|m| mots.iter().any(|x| x == *m || x.strip_suffix('s') == Some(m))).copied();
    let texte = matches!(ext, "md" | "pdf" | "docx" | "odt" | "html" | "pptx"); let donnee = matches!(ext, "json" | "jsonl" | "csv" | "txt" | "log" | "tsv" | "sha256" | "xml" | "xlsx");
    let (t, mut pourquoi): (&'static str, String) = if matches!(ext, "lean" | "tla" | "thy" | "agda") { return Some(("PREUVE", "FORMELLE", format!("source formelle .{ext}, non recompilée ici"))); }
        else if ARCHIVES.contains(&ext) { ("ARCHIVE", format!("fichier .{ext}")) }
        else if n.starts_with("test_") && ext == "py" || n.contains(".test.") || n.contains(".spec.") { ("TEST", "nom d’un fichier de test".into()) }
        else if !texte && !donnee { return None; }
        else if let Some(m) = a(&["vision", "doctrine", "fondateur", "fondatrice", "founder", "manifeste"]) { ("FONDATEUR", format!("nom avec « {m} »")) }
        else if let Some(m) = a(&["contrat", "contract"]) { ("CONTRAT", format!("nom avec « {m} »")) }
        else if let Some(m) = a(&["decision", "adr", "arbitrage"]) { ("DECISION", format!("nom avec « {m} »")) }
        else if let Some(m) = a(&["cartographie", "carte", "matrice", "matrix", "inventaire", "inventory", "registre", "registry", "catalogue", "catalog"]) { ("CARTOGRAPHIE", format!("nom avec « {m} »")) }
        else if let Some(m) = a(&["demonstration", "demo", "demonstrateur"]) { ("DEMONSTRATION", format!("nom avec « {m} »")) }
        else if let Some(m) = a(&["preuve", "proof", "evidence", "receipt", "recu", "attestation", "sha256sum", "sha256", "manifest", "certificate"]) { ("PREUVE", format!("nom avec « {m} »")) }
        else if let Some(m) = a(&["campagne", "campaign", "experience", "experiment", "benchmark", "resultat", "result", "run"]) { ("CAMPAGNE", format!("nom avec « {m} »")) }
        else if let Some(m) = a(&["test", "regression", "pytest", "junit"]) { ("TEST", format!("nom avec « {m} »")) }
        else if let Some(m) = a(&["rapport", "report", "synthese", "audit", "bilan", "cloture", "closure", "verdict", "qualification", "handoff", "forensic", "summary", "verification"]) { ("RAPPORT", format!("nom avec « {m} »")) }
        else if texte { ("DOCUMENT", format!("document .{ext}")) } else { return None; };
    let vieux = rel.to_lowercase().split('\\').rev().skip(1).any(|d| ["archive", "archives", "historique", "history", "old", "legacy", "backup", "ancien", "anciens"].contains(&d));
    let st = if let Some(m) = a(&["hypothese", "hypothesis", "conjecture", "preregistration", "preenregistrement"]) { pourquoi += &format!(", « {m} »"); "HYPOTHESE" } else if let Some(m) = a(&["candidat", "candidate", "proposition", "proposal", "draft", "brouillon"]) { pourquoi += &format!(", « {m} »"); "CANDIDAT" } else if let Some(m) = a(&["partiel", "partielle", "partial", "hold", "blocked", "incomplet", "incomplete"]) { pourquoi += &format!(", « {m} »"); "PARTIEL" }
        else if vieux { pourquoi += ", dossier ancien"; "HISTORIQUE" } else { match t { "CAMPAGNE" | "TEST" => "EXPERIMENTAL", "RAPPORT" | "ARCHIVE" => "HISTORIQUE", _ => "TRAVAIL" } };
    Some((t, st, pourquoi))
}
/// Une zone peut finir par `*` : chaque dossier du même début est alors une livraison.
fn racines(h: &Path, c: &str) -> Vec<PathBuf> { let p = h.join(c); let Some(d) = c.rsplit('\\').next().and_then(|x| x.strip_suffix('*')) else { return if p.is_dir() { vec![p] } else { vec![] } }; let mut l: Vec<PathBuf> = p.parent().and_then(|x| fs::read_dir(x).ok()).into_iter().flatten().flatten().filter(|e| e.file_type().is_ok_and(|t| t.is_dir()) && e.file_name().to_string_lossy().starts_with(d)).map(|e| e.path()).collect(); l.sort(); l }

pub struct Index { at: f64, items: Vec<Value>, zones: Vec<Value> }
fn indexer(h: &Path, zones: &[Value]) -> Index {
    let (mut items, mut out) = (vec![], vec![]);
    for z in zones {
        let max = z["profondeur"].as_u64().unwrap_or(1) as usize; let r = racines(h, s(z, "chemin")); let (mut n, mut tus, mut complet) = (0usize, 0usize, true);
        let mut ajoute = |p: &Path, rel: &str, t: &str, st: &str, w: String, m: &fs::Metadata| items.push(json!({"path": p, "name": nom(p), "rel": rel, "zone": z["id"], "zone_nom": z["nom"], "projet": z["projet"], "type": t, "statut": st, "raison": w, "size": if m.is_dir() { Value::Null } else { json!(m.len()) }, "at": m.modified().map(secs).unwrap_or(0.0)}));
        for base in &r {
            if z["livraison"] == true { if let Ok(m) = base.metadata() { n += 1; ajoute(base, &nom(base), "LIVRAISON", "HISTORIQUE", "dossier de livraison".into(), &m); } }
            let mut file = vec![(base.clone(), 0usize)];
            while let Some((d, k)) = file.pop() { for e in fs::read_dir(&d).into_iter().flatten().flatten() {
                let Ok(t) = e.file_type() else { continue }; let p = e.path(); let c = nom(&p);
                if t.is_symlink() { continue; } if protected(&p) || CIVIL.is_match(&c) { tus += 1; continue; }
                if t.is_dir() { if k < max && !PASSE.contains(&c.to_lowercase().as_str()) && !p.join(".git").exists() { file.push((p, k + 1)); } continue; }
                let rel = p.strip_prefix(base).unwrap_or(&p).to_string_lossy().into_owned(); let Some((t, st, w)) = classer(&rel) else { continue }; if n >= PAR_ZONE { complet = false; continue; } let Ok(m) = e.metadata() else { continue }; n += 1; ajoute(&p, &rel, t, st, w, &m);
            } }
        }
        out.push(json!({"id": z["id"], "nom": z["nom"], "projet": z["projet"], "path": h.join(s(z, "chemin").trim_end_matches('*')).to_string_lossy().trim_end_matches("OBSIDIA_UI_R"), "present": !r.is_empty(), "nombre": n, "non_listes": tus, "complet": complet, "profondeur": max}));
    }
    items.sort_by(|a, b| b["at"].as_f64().unwrap_or(0.0).total_cmp(&a["at"].as_f64().unwrap_or(0.0))); Index { at: now(), items, zones: out }
}
fn simple(t: &str) -> String { t.to_lowercase().chars().map(|c| match c { 'à' | 'â' | 'ä' => 'a', 'é' | 'è' | 'ê' | 'ë' => 'e', 'î' | 'ï' => 'i', 'ô' | 'ö' => 'o', 'ù' | 'û' | 'ü' => 'u', 'ç' => 'c', '_' | '-' => ' ', c => c }).collect() }

pub struct Patrimoine { index: Mutex<Option<Arc<Index>>>, sommes: Mutex<HashMap<String, (u64, f64, String)>> }
impl Default for Patrimoine { fn default() -> Self { Self::new() } }
impl Patrimoine {
    pub fn new() -> Self { Self { index: Mutex::new(None), sommes: Mutex::default() } }
    /// Un seul relevé à la fois. Le précédent sert tant qu'il a moins de quinze minutes.
    fn index(&self, frais: bool) -> Arc<Index> { let mut g = self.index.get(); if let Some(i) = g.as_ref() { let age = now() - i.at; if age < 5.0 || !frais && age < FRAIS { return i.clone(); } } let i = Arc::new(indexer(&home(), arr(&DATA, "zones"))); *g = Some(i.clone()); i }
    pub fn chercher(&self, q: &str, t: &str, st: &str, zone: &str, projet: &str, depuis: usize, frais: bool) -> Value { trouver(&self.index(frais), q, t, st, zone, projet, depuis) }
    fn somme(&self, p: &Path) -> Option<String> {
        let m = p.metadata().ok()?; let k = p.to_string_lossy().into_owned(); let at = m.modified().map(secs).unwrap_or(0.0); if let Some(x) = self.sommes.get().get(&k) { if x.0 == m.len() && x.1 == at { return Some(x.2.clone()); } }
        let mut f = fs::File::open(p).ok()?; let mut h = Sha256::new(); let mut b = vec![0u8; 1 << 20]; loop { let n = f.read(&mut b).ok()?; if n == 0 { break; } h.update(&b[..n]); } let r: String = h.finalize().iter().map(|x| format!("{x:02x}")).collect(); self.sommes.get().insert(k, (m.len(), at, r.clone())); Some(r)
    }
    /// Compare un fichier du patrimoine à l'empreinte qu'une liste voisine en donne.
    pub fn controler(&self, chemin: &str) -> Res<Value> {
        let i = self.index(false); let Some(x) = i.items.iter().find(|x| s(x, "path").eq_ignore_ascii_case(chemin)) else { return fail(404, "HORS_DU_PATRIMOINE") }; let p = PathBuf::from(s(x, "path")); if p.is_dir() { return fail(422, "DOSSIER_SANS_EMPREINTE"); }
        let att = attendue(&p); let r = self.somme(&p).ok_or(Fail(404, "FILE_NOT_FOUND".into()))?; Ok(json!({"path": p, "sha256": r, "at": now(), "etat": match &att { None => "SANS_EMPREINTE", Some((a, _)) if *a == r => "INTEGRE", _ => "DIFFERENT" }, "attendue": att.as_ref().map(|a| &a.0), "liste": att.as_ref().map(|a| &a.1), "sens": "Une empreinte conforme dit que le fichier n’a pas changé depuis la liste. Elle ne dit rien de l’exactitude de son contenu."}))
    }
    /// Documents fondateurs. Les citations ne valent que pour le document qui a été lu : son empreinte est recontrôlée.
    pub fn vision(&self) -> Value { let h = home(); let mut v = DATA["vision"].clone(); for d in v["documents"].as_array_mut().into_iter().flatten() { let p = h.join(s(d, "path")); let e = match self.somme(&p) { None => "ABSENT", Some(x) if x == s(d, "sha256") => "CONFORME", _ => "MODIFIE" }; d["etat"] = json!(e); d["path"] = json!(p); } v["at"] = json!(now()); v }
}
fn trouver(i: &Index, q: &str, t: &str, st: &str, zone: &str, projet: &str, depuis: usize) -> Value {
    let mots: Vec<String> = simple(q).split_whitespace().map(str::to_string).collect(); let ok = |v: &str, x: &Value, k: &str| v.is_empty() || s(x, k) == v;
    let base: Vec<&Value> = i.items.iter().filter(|x| ok(projet, x, "projet") && (mots.is_empty() || { let h = simple(&format!("{} {} {}", s(x, "zone_nom"), s(x, "rel"), s(x, "projet"))); mots.iter().all(|m| h.contains(m.as_str())) })).collect();
    let compte = |k: &str, f: &dyn Fn(&Value) -> bool| { let mut m: BTreeMap<String, usize> = BTreeMap::new(); for x in base.iter().filter(|x| f(x)) { *m.entry(s(x, k).to_string()).or_default() += 1; } m };
    let l: Vec<&&Value> = base.iter().filter(|x| ok(t, x, "type") && ok(st, x, "statut") && ok(zone, x, "zone")).collect();
    json!({"at": i.at, "total": i.items.len(), "trouves": l.len(), "depuis": depuis, "items": l.iter().skip(depuis).take(PAGE).collect::<Vec<_>>(), "types": compte("type", &|x| ok(st, x, "statut") && ok(zone, x, "zone")), "statuts": compte("statut", &|x| ok(t, x, "type") && ok(zone, x, "zone")), "par_zone": compte("zone", &|x| ok(t, x, "type") && ok(st, x, "statut")), "zones": i.zones, "sens": "Classement d’après le nom et l’emplacement. Le contenu n’est pas lu, et aucun document n’est dit validé."})
}
/// Empreinte annoncée pour ce fichier par une liste placée dans son dossier ou au-dessus.
fn attendue(p: &Path) -> Option<(String, PathBuf)> {
    static LISTE: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"(?i)(sha256|manifest|empreinte|checksum).*\.(txt|sha256|json|csv|md)$|^sha256sums?$").unwrap()); static HEX: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"(?i)\b[0-9a-f]{64}\b").unwrap());
    for d in p.ancestors().skip(1).take(4) {
        let rel = p.strip_prefix(d).ok()?.to_string_lossy().replace('\\', "/").to_lowercase(); let mut l: Vec<PathBuf> = fs::read_dir(d).into_iter().flatten().flatten().map(|e| e.path()).filter(|x| x != p && LISTE.is_match(&nom(x)) && x.metadata().is_ok_and(|m| m.is_file() && m.len() < 20_000_000)).collect(); l.sort();
        for f in l {
            let t = String::from_utf8_lossy(&fs::read(&f).unwrap_or_default()).into_owned(); let meme = |x: &str| { let x = x.replace("\\\\", "/").replace('\\', "/").to_lowercase(); let x = x.trim_start_matches("./").trim_start_matches('*'); x == rel || x.ends_with(&format!("/{rel}")) };
            if let Ok(v) = serde_json::from_str::<Value>(&t) { if let Some(h) = dans(&v, &meme, &HEX) { return Some((h, f)); } continue; }
            for li in t.lines() { if let Some(h) = HEX.find(li) { let reste = li.replace(h.as_str(), " "); if reste.split(['|', ',', ';', '\t', '`', '"']).any(|x| meme(x.trim())) || meme(reste.trim()) { return Some((h.as_str().to_lowercase(), f)); } } }
        }
    }
    None
}
fn dans(v: &Value, meme: &dyn Fn(&str) -> bool, hex: &Regex) -> Option<String> {
    match v {
        Value::Object(m) => { if m.values().filter_map(Value::as_str).any(meme) { if let Some(h) = m.iter().filter(|(k, _)| k.to_lowercase().contains("sha256") || k.as_str() == "hash").filter_map(|x| x.1.as_str()).find(|x| hex.is_match(x)) { return Some(h.to_lowercase()); } } for (k, x) in m { if meme(k) { if let Some(h) = x.as_str().or_else(|| x["sha256"].as_str()).filter(|h| hex.is_match(h)) { return Some(h.to_lowercase()); } } if let Some(h) = dans(x, meme, hex) { return Some(h); } } None }
        Value::Array(l) => l.iter().find_map(|x| dans(x, meme, hex)), _ => None,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn labo() -> PathBuf { let d = std::env::temp_dir().join(format!("obsidia-pat-{}", random_hex(6))); fs::create_dir_all(&d).unwrap(); d }
    fn c(r: &str) -> (&'static str, &'static str) { classer(r).map(|x| (x.0, x.1)).unwrap_or(("", "")) }
    #[test]
    fn classement_sans_validation() {
        assert_eq!(c("a\\X108.lean"), ("PREUVE", "FORMELLE")); assert_eq!(c("RAPPORT_FINAL.md"), ("RAPPORT", "HISTORIQUE")); assert_eq!(c("campaign_results.json"), ("CAMPAGNE", "EXPERIMENTAL")); assert_eq!(c("HYPOTHESIS_R4.md"), ("DOCUMENT", "HYPOTHESE")); assert_eq!(c("contract_candidate.md"), ("CONTRAT", "CANDIDAT")); assert_eq!(c("P1_VERDICT_PARTIAL.md"), ("RAPPORT", "PARTIEL")); assert_eq!(c("00_VISION_DOCTRINE.md"), ("FONDATEUR", "TRAVAIL")); assert_eq!(c("package.json"), ("", "")); assert_eq!(c("main.py"), ("", "")); assert_eq!(c("x.zip"), ("ARCHIVE", "HISTORIQUE")); assert_eq!(c("archive\\NOTE.md"), ("DOCUMENT", "HISTORIQUE"));
        for n in ["VALIDATED_PROOF.json", "VALIDATION_OK.md", "CERTIFICATE.json"] { assert!(!c(n).1.contains("VALID"), "{n}"); }
    }
    #[test]
    fn index_borne_sans_secret_ni_papier_civil() {
        let d = labo(); let z = d.join("zone"); fs::create_dir_all(z.join("sous").join("trop")).unwrap(); fs::create_dir_all(z.join("depot").join(".git")).unwrap(); for f in ["RAPPORT.md", "client_secret_x.json", "identité civile.pdf", "IDENTITY_CONTINUITY.md", "sous\\PREUVE.json", "sous\\trop\\LOIN.md", "depot\\AILLEURS.md"] { fs::write(z.join(f), "x").unwrap(); }
        let i = indexer(&d, &[json!({"id": "z", "nom": "Zone d’essai", "chemin": "zone", "profondeur": 1, "projet": "p1"}), json!({"id": "a", "nom": "Absente", "chemin": "rien", "profondeur": 1})]); let mut n: Vec<&str> = i.items.iter().map(|x| s(x, "name")).collect(); n.sort(); assert_eq!(n, ["IDENTITY_CONTINUITY.md", "PREUVE.json", "RAPPORT.md"]); assert_eq!(i.zones[0]["non_listes"], 2); assert_eq!(i.zones[1]["present"], false);
        let r = trouver(&i, "rapport essai", "", "", "", "", 0); assert_eq!(r["trouves"], 1); assert_eq!(trouver(&i, "", "PREUVE", "", "", "", 0)["trouves"], 1); assert_eq!(trouver(&i, "", "", "", "", "", 2)["items"].as_array().unwrap().len(), 1); let _ = fs::remove_dir_all(&d);
    }
    #[test]
    fn empreinte_comparee_a_la_liste() {
        let d = labo(); fs::create_dir_all(d.join("s")).unwrap(); fs::write(d.join("s").join("a.md"), "abc").unwrap(); let h = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"; let p = Patrimoine::new(); assert_eq!(p.somme(&d.join("s").join("a.md")).unwrap(), h); assert!(attendue(&d.join("s").join("a.md")).is_none());
        fs::write(d.join("SHA256SUMS.txt"), format!("{}  autre/a.md\n{h}  s/a.md\n", "0".repeat(64))).unwrap(); assert_eq!(attendue(&d.join("s").join("a.md")).unwrap().0, h); fs::remove_file(d.join("SHA256SUMS.txt")).unwrap();
        fs::write(d.join("MANIFEST.json"), json!({"files": [{"path": "s\\a.md", "sha256": "1".repeat(64)}]}).to_string()).unwrap(); assert_eq!(attendue(&d.join("s").join("a.md")).unwrap().0, "1".repeat(64)); assert!(p.controler("C:\\Windows\\win.ini").is_err()); let _ = fs::remove_dir_all(&d);
    }
    #[test]
    fn vision_jamais_operationnelle() { let v = &DATA["vision"]; assert!(arr(v, "sujets").iter().all(|x| ["VISION", "ARCHITECTURE"].contains(&s(x, "niveau")))); let ids: Vec<&str> = arr(v, "documents").iter().map(|d| s(d, "id")).collect(); assert!(arr(v, "sujets").iter().all(|x| ids.contains(&s(x, "source")))); assert!(arr(&DATA, "zones").iter().all(|z| crate::carte::project(s(z, "projet")).is_some())); }
    #[test]
    fn aucune_ecriture() { let t = include_str!("patrimoine.rs").split("#[cfg(test)]").next().unwrap(); for m in ["fs::write", "remove_", "create_dir", "rename", "fs::copy", "Command::new"] { assert!(!t.contains(m), "{m}"); } }
}
