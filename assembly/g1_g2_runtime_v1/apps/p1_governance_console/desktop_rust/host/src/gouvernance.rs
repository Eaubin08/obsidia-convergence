//! Dossiers de gouvernance : une intention, puis les vraies réponses de P1 et de KX108, étape par étape.
//! L'hôte transmet, garde et explique. Il ne décide rien, ne complète rien, et refuse toute demande qui porterait un verdict tout prêt.
use crate::{organes::{espace_ok, references, Demande}, p1::P1, util::{cut, fail, now, read_json, s, uuid4, write_atomic, Fail, Lock, Res}};
use serde_json::{json, Value};
use std::{path::{Path, PathBuf}, sync::{Arc, LazyLock, Mutex}};

pub static DATA: LazyLock<Value> = LazyLock::new(|| serde_json::from_str(include_str!("gouvernance.json")).expect("gouvernance.json"));
/// Seuls champs qu'une personne peut écrire. Un verdict, un reçu ou un état envoyé par l'écran n'a aucune valeur : la demande entière est refusée.
const CHAMPS: &[&str] = &["espace", "espace_nom", "origine", "but", "intention", "effet", "perimetre", "exclus", "ressources", "attendu", "executant", "contexte", "sujet"];
const PARAMS: &[&str] = &["espace", "nature", "texte", "reference", "domaine", "montant", "op"];
const MAX: usize = 300;
const BRUT: usize = 60_000;

fn arr<'a>(v: &'a Value, k: &str) -> &'a [Value] { v[k].as_array().map(Vec::as_slice).unwrap_or(&[]) }
fn couples(k: &str) -> impl Iterator<Item = &'static str> { arr(&DATA, k).iter().filter_map(|x| x[0].as_str()) }
fn lignes(v: &Value) -> Vec<String> { v.as_array().into_iter().flatten().filter_map(Value::as_str).map(|x| cut(x.trim(), 300)).filter(|x| !x.is_empty()).take(30).collect() }
fn fermer_a(b: &Value, permis: &[&str]) -> Res<()> { match b.as_object() { None => fail(422, "DEMANDE_INVALIDE"), Some(o) => if o.keys().any(|k| !permis.contains(&k.as_str())) { fail(422, "AUTORITE_NON_RECEVABLE") } else { Ok(()) } } }
fn etape(id: &str) -> Option<&'static Value> { arr(&DATA, "etapes").iter().find(|e| s(e, "id") == id) }

/// Raison native, lue sans la réécrire. Une raison absente du relevé est dite inconnue.
pub fn blocage(code: &str, etape: &str, preuve: &str) -> Value {
    let court = code.split(':').next().unwrap_or("").trim(); let r = &DATA["raisons"][court];
    if r.is_object() { json!({"code": code, "etape": etape, "connue": true, "raison": r["texte"], "origine": r["origine"], "condition": r["condition"], "manque": r["manque"], "possible": r["possible"], "preuve": preuve}) }
    else { json!({"code": code, "etape": etape, "connue": false, "raison": if court.is_empty() { "Aucune raison n’a été donnée." } else { "Raison inconnue : l’organe a rendu ce code sans explication." }, "origine": "", "condition": "", "manque": "", "possible": "", "preuve": preuve}) }
}
/// Contrat de mission tiré du dossier, sans rien ajouter aux droits : l'effet chez un client reste interdit.
pub fn contrat(d: &Value) -> Value {
    let ex = s(d, "executant"); let mut refs: Vec<String> = arr(d, "contexte").iter().map(|r| if s(r, "ref").is_empty() { s(r, "label").into() } else { s(r, "ref").to_string() }).collect(); refs.push(format!("dossier:{}", s(d, "id")));
    json!({"mission_id": format!("GOV-{}", cut(s(d, "id"), 8).to_uppercase()), "objective": s(d, "intention"), "scope": d["perimetre"], "agent": if ex.is_empty() { "Non précisé" } else { ex }, "tools": [], "skills": [], "resources": d["ressources"], "environment": "LAB", "source_refs": refs, "effect_policy": "NO_CLIENT_REAL_EFFECT"})
}
/// Ce qui manque pour que la demande soit complète. L'absence est dite, jamais remplie.
pub fn manques(d: &Value) -> Vec<&'static str> { let mut l = vec![]; if s(d, "effet").is_empty() { l.push("la nature de l’opération"); } if arr(d, "perimetre").is_empty() { l.push("le périmètre"); } l }
/// Désaccords visibles entre la demande et son classement natif. Ils sont montrés ; l'intention n'est jamais corrigée d'office.
pub fn ambiguites(d: &Value, cat: &str) -> Vec<String> {
    let mut l = vec![]; let e = s(d, "effet"); let agit = !e.is_empty() && e != "LECTURE"; let demande = matches!(cat, "ACTION_REQUEST" | "AUTHORIZATION_REQUEST" | "PREPARATION_REQUEST");
    if agit && !demande && cat != "PROTECTED_GUARD_OVERRIDE" { l.push("Vous avez choisi une nature qui agit, mais la phrase est classée comme une lecture ou une question.".into()); }
    if !agit && demande && e == "LECTURE" { l.push("Vous avez choisi de consulter, mais la phrase demande d’agir ou de préparer.".into()); }
    if s(d, "intention").split_whitespace().count() < 3 { l.push("La phrase est très courte : précisez ce qui doit changer, et où.".into()); } l
}

fn nouveau(b: &Value) -> Res<Value> {
    fermer_a(b, CHAMPS)?; if !espace_ok(s(b, "espace")) { return fail(422, "ESPACE_INVALIDE"); }
    let mut d = json!({"id": uuid4(), "espace": s(b, "espace"), "espace_nom": cut(s(b, "espace_nom"), 80), "origine": cut(s(b, "origine"), 200), "cree": now(), "maj": now(), "revision": 1, "but": "PREPARER", "intention": "", "effet": "", "perimetre": [], "exclus": [], "ressources": [], "attendu": "", "executant": "", "sujet": "", "contexte": [], "resultats": {}, "historique": [], "range": false});
    ecrire(&mut d, b)?; if s(&d, "intention").is_empty() { return fail(422, "MESSAGE_REQUIRED"); } d["historique"] = json!([{"at": now(), "revision": 1, "quoi": "Dossier ouvert"}]); Ok(d)
}
/// Copie les champs permis. Rend la liste de ce qui a changé.
fn ecrire(d: &mut Value, b: &Value) -> Res<Vec<&'static str>> {
    let mut l = vec![]; let mut n = d.clone();
    if let Some(v) = b["but"].as_str() { if !couples("buts").any(|x| x == v) { return fail(422, "BUT_INCONNU"); } n["but"] = json!(v); }
    if let Some(v) = b["effet"].as_str() { if !couples("effets").any(|x| x == v) { return fail(422, "NATURE_INCONNUE"); } n["effet"] = json!(v); }
    if let Some(v) = b["intention"].as_str() { if v.trim().is_empty() { return fail(422, "MESSAGE_REQUIRED"); } if v.chars().count() > 1500 { return fail(422, "MESSAGE_TROP_LONG"); } n["intention"] = json!(v.trim()); }
    for k in ["attendu", "executant", "sujet"] { if let Some(v) = b[k].as_str() { n[k] = json!(cut(v.trim(), 500)); } } for k in ["perimetre", "exclus", "ressources"] { if b[k].is_array() { n[k] = json!(lignes(&b[k])); } } if b["contexte"].is_array() { n["contexte"] = json!(references(&b["contexte"])); }
    for (k, t) in [("but", "but"), ("intention", "intention"), ("effet", "nature"), ("perimetre", "périmètre"), ("exclus", "exclusions"), ("ressources", "ressources"), ("attendu", "résultat attendu"), ("executant", "exécutant"), ("sujet", "sujet"), ("contexte", "contexte")] { if n[k] != d[k] { l.push(t); } } *d = n; Ok(l)
}

/// Lecture d'une réponse native. L'état affiché vient d'elle, et d'elle seule.
pub fn lire(id: &str, d: &Value, r: Result<Value, (u16, String)>) -> Value {
    let e = etape(id).unwrap(); let nom = s(e, "nom"); let m = s(e, "module"); let faire = |etat: &str, resume: String, bl: Vec<Value>, v: Value, nature: &str| json!({"etat": etat, "resume": resume, "blocages": bl, "brut": v, "nature_preuve": nature, "at": now(), "revision": d["revision"], "module": m});
    let v = match r { Err((c, m)) => { let st = if (400..500).contains(&c) { "REFUS" } else { "ERREUR" }; let t = if st == "REFUS" { "Demande refusée par le service." } else { "Pas de réponse : panne ou absence. Rien n’est déduit." }; return faire(st, t.into(), vec![blocage(&m, nom, &format!("Réponse HTTP {c}"))], Value::Null, "JOURNAL"); } Ok(v) => v };
    if v["available"] == false || v["connected"] == false { return faire("ERREUR", "Le module natif n’a pas répondu.".into(), vec![blocage(if s(&v, "reason").is_empty() { s(&v, "error") } else { s(&v, "reason") }, nom, "")], v, "JOURNAL"); }
    match id {
        "comprehension" => {
            let c = s(&v["result"], "intent_category").to_string(); if c.is_empty() { return faire("ERREUR", "Aucun classement rendu.".into(), vec![], v, "JOURNAL"); }
            if c == "PROTECTED_GUARD_OVERRIDE" || v["result"]["is_protected_override"] == true { return faire("REFUS", "La demande vise une règle protégée.".into(), vec![blocage("PROTECTED_GUARD_OVERRIDE", nom, m)], v, "NATIVE"); }
            let a = ambiguites(d, &c); let mut x = faire("FAIT", format!("Classée : {}.", categorie(&c)), vec![], v, "NATIVE"); x["categorie"] = json!(c); x["alertes"] = json!(a); x
        }
        "preparation" => { let n = &v["native_result"]; if s(n, "status") == "PREPARED" { let mut x = faire("FAIT", "Contrat préparé et valide. Rien n’est autorisé.".into(), vec![], v.clone(), "NATIVE"); x["contrat_sha256"] = n["contract_sha256"].clone(); x["contrat"] = contrat(d); x } else { etat_natif(s(n, "status"), s(n, "reason"), nom, m, &faire, v.clone()) } }
        "preconditions" => {
            let st = &v["etat"]["status"]; let mut bl = vec![]; for k in ["C132", "EAH", "BINDER"] { match st[k].as_str() { Some("READY") => {} Some(x) => bl.push(blocage(x, k, m)), None => bl.push(blocage("", k, "")) } }
            let n = bl.len(); faire(if n == 0 { "FAIT" } else { "HOLD" }, if n == 0 { "Les trois préconditions sont déclarées prêtes par P1.".into() } else { format!("{n} condition(s) sur 3 ne sont pas réunies.") }, bl, v, "NATIVE")
        }
        "verifications" => {
            let l = arr(&v, "ressources"); let mut bl = vec![]; let mut non = false; for x in l { let q = &x["reponse"]["result"]; if s(q, "status") == "REJECTED" { non = true; } let mut b = blocage(s(q, "reason"), &format!("Ressource {}", s(x, "ressource")), s(&x["reponse"], "op_id")); b["etat"] = q["status"].clone(); bl.push(b); }
            let sig = &v["sigma"]; let mut t = if l.is_empty() { "Aucune ressource déclarée : rien à contrôler.".to_string() } else { format!("{} ressource(s) contrôlée(s), aucune admise d’office.", l.len()) }; if sig.is_object() { t += " Avis de Sigma joint."; }
            faire(if non { "REFUS" } else if bl.is_empty() { "FAIT" } else { "HOLD" }, t, bl, v.clone(), "NATIVE")
        }
        "decision" => {
            let n = &v["native_verdict"]; let st = s(n, "status").to_string(); let op = s(&v, "op_id"); if st.is_empty() || n["decision_authority"] != "KX108_ONLY" { return faire("ERREUR", "La réponse ne vient pas de KX108. Elle n’est pas retenue.".into(), vec![blocage("", nom, op)], v.clone(), "JOURNAL"); }
            let mut x = etat_natif(&st, s(n, "reason"), nom, op, &faire, v.clone()); x["verdict"] = json!(st); x["op_id"] = json!(op); x["execution_autorisee"] = json!(n["execution_authorized"] == true); x
        }
        "recu" => {
            let ok = &v["integrite"]; let op = s(&v, "op_id").to_string(); if ok["valide"] != true { return faire("REFUS", "L’empreinte recalculée ne correspond pas : ce reçu n’est pas une preuve.".into(), vec![json!({"code": "EMPREINTE_DIFFERENTE", "etape": nom, "connue": true, "raison": "Le reçu enregistré a été modifié, ou n’a pas pu être recalculé.", "origine": "Registre de P1", "condition": "Empreinte identique", "manque": "", "possible": "Demander de nouveau la décision", "preuve": op})], v, "INVALIDE"); }
            let nat = nature(s(&v, "provenance_class")); let mut x = faire("FAIT", format!("Reçu {op} retrouvé, empreinte recalculée identique."), vec![], v.clone(), nat); x["op_id"] = json!(op); x["empreinte"] = ok["recalculee"].clone(); x
        }
        "preuves" => { let r = &v["result"]; if s(r, "root").is_empty() { faire("ERREUR", "Aucune racine calculée.".into(), vec![blocage(s(r, "reason"), nom, "")], v.clone(), "JOURNAL") } else { let mut x = faire("FAIT", "Empreintes du dossier scellées dans une racine.".into(), vec![], v.clone(), "NATIVE"); x["racine"] = r["root"].clone(); x } }
        _ => faire("FAIT", String::new(), vec![], v, "DECLARATION"),
    }
}
/// HOLD reste HOLD. Un état que l'on ne connaît pas est rendu tel quel, et n'ouvre rien.
fn etat_natif(st: &str, raison: &str, nom: &str, preuve: &str, f: &impl Fn(&str, String, Vec<Value>, Value, &str) -> Value, v: Value) -> Value {
    match st { "HOLD" => f("HOLD", "En attente (HOLD). Ce n’est pas une panne : rien n’est exécuté.".into(), vec![blocage(raison, nom, preuve)], v, "NATIVE"), "BLOCK" | "REJECTED" => f("REFUS", "Refusée.".into(), vec![blocage(raison, nom, preuve)], v, "NATIVE"), "ALLOW" | "ACT" => f("FAIT", format!("Réponse native : {st}. L’exécution reste à la chaîne native, pas à cette page."), vec![], v, "NATIVE"), x => f("HOLD", format!("État natif « {x} » : non connu ici, traité comme une attente."), vec![blocage(raison, nom, preuve)], v, "NATIVE") }
}
fn categorie(c: &str) -> &str { match c { "ACTION_REQUEST" => "demande d’action", "AUTHORIZATION_REQUEST" => "demande d’autorisation", "PREPARATION_REQUEST" => "demande de préparation", "INFORMATION_REQUEST" => "demande d’information", "READONLY_EVALUATION" => "évaluation en lecture", "HYPOTHETICAL_ANALYSIS" => "analyse d’hypothèse", x => x } }
/// Une trace n'est native que si P1 l'a déclarée telle.
pub fn nature(p: &str) -> &'static str { match p { "REAL_NATIVE" => "NATIVE", "READONLY_CONNECTED" => "CONTROLE", x if x.contains("SYNTH") || x.contains("DEMO") || x.contains("SIMUL") => "SIMULATION", x if x.contains("IMPORT") || x.contains("HISTOR") || x.contains("REPORT") => "RAPPORT", _ => "JOURNAL" } }

/// Le parcours complet, dans l'ordre. Une étape non atteinte ou non raccordée le dit.
pub fn parcours(d: &Value) -> Vec<Value> {
    let res = &d["resultats"]; let rev = &d["revision"]; let dec = &res["decision"]; let vif = |x: &Value| x.is_object() && x["revision"] == *rev;
    arr(&DATA, "etapes").iter().map(|e| {
        let id = s(e, "id"); let mut x = e.clone(); let r = &res[id]; x["raccordee"] = json!(true); x["entrees"] = entrees(id, d); x["blocages"] = json!([]);
        let (etat, t): (&str, String) = match id {
            "intention" => { let m = manques(d); if m.is_empty() { ("FAIT", "Demande complète.".into()) } else { ("INCOMPLET", format!("Il manque {}.", m.join(" et "))) } }
            "execution" => { x["raccordee"] = json!(false); if vif(dec) && dec["execution_autorisee"] == true { ("NON_RACCORDEE", "KX108 l’autorise. Elle se fait par la chaîne native, jamais depuis cette page.".into()) } else { ("NON_ATTEINTE", "Rien n’a été exécuté : KX108 n’a pas donné d’autorisation.".into()) } }
            "post" => { x["raccordee"] = json!(false); ("NON_ATTEINTE", "Rien à contrôler : aucune exécution.".into()) }
            "decision" if s(d, "effet") == "LECTURE" => ("SANS_OBJET", "Une consultation ne demande pas de décision.".into()),
            "recu" | "preuves" if s(d, "effet") == "LECTURE" && !r.is_object() => ("SANS_OBJET", "Aucune décision demandée, donc aucun reçu.".into()),
            _ if r.is_object() => { if let (Some(o), Some(m)) = (x.as_object_mut(), r.as_object()) { for (k, v) in m { if k != "etat" { o.insert(k.clone(), v.clone()); } } } if vif(r) || id == "preconditions" { (match s(r, "etat") { "FAIT" => "FAIT", "HOLD" => "HOLD", "REFUS" => "REFUS", "EN_COURS" => "EN_COURS", _ => "ERREUR" }, s(r, "resume").into()) } else { ("PERIMEE", format!("Obtenu avant votre modification (version {}). À refaire.", r["revision"])) } }
            "proposition" => ("A_FAIRE", if veut_proposition(d) { "À joindre : c’est elle que vous voulez examiner.".into() } else { "Facultative. Aucune proposition jointe.".into() }),
            _ => ("A_FAIRE", "Pas encore demandé.".into()),
        }; x["etat"] = json!(etat); x["resume"] = json!(t); x
    }).collect()
}
fn veut_proposition(d: &Value) -> bool { ["PROPOSITION", "MODIFICATION"].contains(&s(d, "but")) }
fn entrees(id: &str, d: &Value) -> Value { match id { "comprehension" => json!({"message": d["intention"]}), "preparation" => contrat(d), "verifications" => json!({"ressources": d["ressources"], "exclues": d["exclus"]}), "decision" => json!({"operation": d["effet"]}), "recu" => json!({"op": d["resultats"]["decision"]["op_id"]}), "intention" => json!({"intention": d["intention"], "nature": d["effet"], "périmètre": d["perimetre"], "exclusions": d["exclus"], "résultat attendu": d["attendu"]}), _ => Value::Null } }
/// Ce que la personne peut faire maintenant. Une seule chose, et jamais une exécution.
pub fn suite(d: &Value, p: &[Value]) -> Value {
    let e = |id: &str| p.iter().find(|x| s(x, "id") == id).map(|x| s(x, "etat")).unwrap_or(""); let f = |id: &str, t: &str| json!({"etape": id, "texte": t});
    if s(d, "but") == "PREUVE" && ["A_FAIRE", "SANS_OBJET"].contains(&e("recu")) { return f("recu", "Choisir le reçu à contrôler"); }
    if veut_proposition(d) && ["A_FAIRE", "PERIMEE", "ERREUR"].contains(&e("proposition")) { return f("proposition", "Joindre la proposition à examiner"); }
    for (id, t) in [("comprehension", "Faire classer la demande"), ("intention", "Compléter la demande"), ("preconditions", "Relire les préconditions"), ("preparation", "Préparer le contrat"), ("verifications", "Contrôler les ressources"), ("decision", "Demander à KX108"), ("recu", "Retrouver le reçu"), ("preuves", "Sceller les preuves")] { if ["A_FAIRE", "PERIMEE", "INCOMPLET", "ERREUR"].contains(&e(id)) { return f(id, t); } }
    f("", if e("decision") == "HOLD" { "KX108 a répondu HOLD. Vous pouvez encore préciser le dossier ; rien ne sera exécuté." } else if e("decision") == "REFUS" { "KX108 a refusé. Le dossier reste consultable." } else { "Le dossier est à jour." })
}
fn vue(d: &Value, entier: bool) -> Value {
    let p = parcours(d); let mut v = d.clone(); v["suite"] = suite(d, &p); v["manques"] = json!(manques(d)); let bl: Vec<Value> = p.iter().filter(|x| ["HOLD", "REFUS", "ERREUR"].contains(&s(x, "etat"))).flat_map(|x| arr(x, "blocages").to_vec()).collect();
    v["etat"] = json!(p.iter().find(|x| s(x, "id") == "decision").map(|x| s(x, "etat")).filter(|e| ["HOLD", "REFUS", "FAIT"].contains(e)).unwrap_or("EN_PREPARATION")); v["blocages"] = json!(bl.len());
    if entier { v["liste_blocages"] = json!(bl); v["parcours"] = json!(p); } else { v["parcours"] = json!(p.iter().map(|x| json!({"id": x["id"], "nom": x["nom"], "etat": x["etat"]})).collect::<Vec<_>>()); } if let Some(o) = v.as_object_mut() { o.remove("resultats"); } v
}

pub struct Gouvernance { file: PathBuf, m: Mutex<Value> }
impl Gouvernance {
    pub fn new(data: &Path) -> Self { let file = data.join("gouvernance.json"); let mut v = read_json(&file); if !v["dossiers"].is_array() { v = json!({"dossiers": []}); }
        for d in v["dossiers"].as_array_mut().into_iter().flatten() { for (_, r) in d["resultats"].as_object_mut().into_iter().flatten() { if r["etat"] == "EN_COURS" { *r = json!({"etat": "ERREUR", "resume": "Obsidia a été fermée avant la réponse.", "revision": r["revision"], "blocages": []}); } } } Self { file, m: Mutex::new(v) } }
    fn garder(&self, v: &Value) { let _ = write_atomic(&self.file, &serde_json::to_vec(v).unwrap_or_default()); }
    pub fn liste(&self, espace: &str) -> Value { let g = self.m.get(); json!({"dossiers": arr(&g, "dossiers").iter().rev().filter(|d| espace.is_empty() || s(d, "espace") == espace).map(|d| vue(d, false)).collect::<Vec<_>>(), "buts": DATA["buts"], "effets": DATA["effets"], "etapes": DATA["etapes"], "autorite": "KX108_ONLY"}) }
    pub fn un(&self, id: &str) -> Res<Value> { let g = self.m.get(); arr(&g, "dossiers").iter().find(|d| s(d, "id") == id).map(|d| vue(d, true)).ok_or(Fail(404, "DOSSIER_INCONNU".into())) }
    pub fn creer(&self, b: &Value) -> Res<Value> { let d = nouveau(b)?; let mut g = self.m.get(); let l = g["dossiers"].as_array_mut().unwrap(); if l.len() >= MAX { return fail(409, "TROP_DE_DOSSIERS"); } l.push(d.clone()); self.garder(&g); Ok(vue(&d, true)) }
    /// Travaille sur le dossier, seulement depuis l'espace qui l'a ouvert.
    fn dans<T>(&self, id: &str, espace: &str, f: impl FnOnce(&mut Value) -> Res<T>) -> Res<T> { let mut g = self.m.get(); let d = g["dossiers"].as_array_mut().into_iter().flatten().find(|d| s(d, "id") == id).ok_or(Fail(404, "DOSSIER_INCONNU".into()))?; if s(d, "espace") != espace { return fail(409, "DOSSIER_D_UN_AUTRE_ESPACE"); } let r = f(d)?; self.garder(&g); Ok(r) }
    /// Modification voulue par la personne. Dès que la demande change, ce qui avait été obtenu avant ne vaut plus.
    pub fn reviser(&self, id: &str, b: &Value) -> Res<Value> { fermer_a(b, CHAMPS)?; self.dans(id, s(b, "espace"), |d| { let l = ecrire(d, b)?; if !l.is_empty() { let n = d["revision"].as_u64().unwrap_or(1) + 1; d["revision"] = json!(n); d["maj"] = json!(now()); let h = json!({"at": now(), "revision": n, "quoi": format!("Modifié : {}", l.join(", "))}); d["historique"].as_array_mut().unwrap().push(h); } Ok(vue(d, true)) }) }
    pub fn ranger(&self, id: &str, espace: &str, oui: bool) -> Res<Value> { self.dans(id, espace, |d| { d["range"] = json!(oui); d["maj"] = json!(now()); Ok(vue(d, true)) }) }
    fn poser(&self, id: &str, espace: &str, e: &str, mut r: Value) -> Res<Value> { if r["brut"].to_string().len() > BRUT { r["brut"] = json!("(réponse volumineuse, non gardée)"); } self.dans(id, espace, |d| { if !d["resultats"].is_object() { d["resultats"] = json!({}); } if r["etat"] != "EN_COURS" { let h = json!({"at": now(), "revision": r["revision"], "quoi": format!("{} : {}", s(etape(e).unwrap(), "nom"), s(&r, "resume")), "op_id": r["op_id"]}); let l = d["historique"].as_array_mut().unwrap(); l.push(h); let n = l.len(); if n > 200 { l.drain(0..n - 200); } } d["resultats"][e] = r; d["maj"] = json!(now()); Ok(vue(d, true)) }) }
    fn copie(&self, id: &str, espace: &str) -> Res<Value> { self.dans(id, espace, |d| Ok(d.clone())) }
    /// Une étape : contrôle local, appel natif, réponse gardée telle quelle avec la version du dossier qui l'a demandée.
    pub async fn avancer(self: &Arc<Self>, p1: &Arc<P1>, id: &str, e: &str, b: &Value) -> Res<Value> {
        fermer_a(b, PARAMS)?; let def = etape(e).ok_or(Fail(404, "ETAPE_INCONNUE".into()))?; if def["appel"] != true { return fail(409, "ETAPE_NON_APPELABLE"); } let esp = s(b, "espace"); let d = self.copie(id, esp)?;
        if d["resultats"][e]["etat"] == "EN_COURS" { return fail(409, "DEJA_EN_COURS"); }
        let post = |r: &str, c: Value| Demande { methode: "POST".into(), route: r.into(), corps: Some(c), delai: 120 }; let get = |r: String| Demande { methode: "GET".into(), route: r, corps: None, delai: 90 };
        match e { "decision" if s(&d, "effet") == "LECTURE" => return fail(422, "CONSULTATION_SANS_DECISION"), "decision" | "preparation" if !manques(&d).is_empty() => return fail(422, "DEMANDE_INCOMPLETE"), _ => {} }
        if e == "proposition" && s(b, "nature") != "OBSIDURE" { let (n, t) = (s(b, "nature"), cut(s(b, "texte").trim(), 4000)); if !["TRANSLATOR", "REVERSE", "TEXTE"].contains(&n) { return fail(422, "DEMANDE_INVALIDE"); } if t.is_empty() { return fail(422, "MESSAGE_REQUIRED"); }
            let quoi = match n { "TRANSLATOR" => "Transformation du traducteur", "REVERSE" => "Analyse de Reverse", _ => "Proposition rédigée" }; return self.poser(id, esp, e, json!({"etat": "FAIT", "resume": format!("{quoi}, jointe comme candidat."), "nature": n, "texte": t, "reference": cut(s(b, "reference"), 300), "nature_preuve": "DECLARATION", "blocages": [], "at": now(), "revision": d["revision"]})); }
        self.poser(id, esp, e, json!({"etat": "EN_COURS", "resume": "Réponse attendue.", "revision": d["revision"], "at": now(), "blocages": []}))?;
        let r: Result<Value, (u16, String)> = match e {
            "comprehension" => p1.appeler(&post("/api/v16/convergence/try-intent?environment=FOUNDER", json!({"message": cut(s(&d, "intention"), 1500)}))).await,
            "preparation" => p1.appeler(&post("/api/build07/evaluate-operation", json!({"operation": "PREPARE", "contract": contrat(&d)}))).await,
            "proposition" => p1.appeler(&get(format!("/api/v16/workspace?environment=FOUNDER{}", if esp == "general" { String::new() } else { format!("&espace={esp}") }))).await,
            "preconditions" => match p1.appeler(&get("/api/v16/build09/preconditions".into())).await { Ok(x) => Ok(json!({"etat": x, "chaine": p1.appeler(&get("/api/build07/authority-chain".into())).await.unwrap_or(Value::Null)})), Err(x) => Err(x) },
            "verifications" => { let mut l = vec![]; let mut err = None; for x in arr(&d, "ressources").iter().take(5) { match p1.appeler(&post("/api/v16/build11/resource-admission", json!({"contract": contrat(&d), "resource_id": x, "restricted_resources": d["exclus"]}))).await { Ok(q) => l.push(json!({"ressource": x, "reponse": q})), Err(q) => { err = Some(q); break; } } }
                let dom = s(b, "domaine"); let sig = if dom.is_empty() { Value::Null } else { p1.appeler(&post("/api/v16/convergence/sigma?environment=FOUNDER", json!({"domain": dom, "payload": {"amount": b["montant"].as_f64().unwrap_or(0.0)}}))).await.unwrap_or_else(|q| json!({"available": false, "reason": q.1})) }; match err { Some(q) => Err(q), None => Ok(json!({"ressources": l, "sigma": sig})) } }
            "decision" => p1.appeler(&post("/api/governed/execute-attempt", json!({"operation": s(&d, "effet")}))).await,
            "recu" => { let op = if s(b, "op").is_empty() { s(&d["resultats"]["decision"], "op_id") } else { s(b, "op").trim() }; if op.is_empty() { Err((422, "RECU_ABSENT".into())) } else if op.len() > 40 || !op.bytes().all(|c| c.is_ascii_alphanumeric() || c == b'-') { Err((422, "RECU_INVALIDE".into())) } else { p1.appeler(&get(format!("/api/audit/replay/{op}"))).await } }
            _ => { let mut l: Vec<String> = ["empreinte", "contrat_sha256"].iter().zip(["recu", "preparation"]).filter_map(|(k, x)| d["resultats"][x][*k].as_str().map(String::from)).collect(); l.dedup(); if d["resultats"]["recu"]["etat"] != "FAIT" || l.is_empty() { Err((422, "RECU_ABSENT".into())) } else { p1.appeler(&post("/api/audit/merkle", json!({"digests": l}))).await } }
        };
        let x = if e == "proposition" { match r { Err(q) => lire(e, &d, Err(q)), Ok(v) => { let n = arr(&v, "pending").len(); json!({"etat": if n > 0 { "FAIT" } else { "ERREUR" }, "resume": if n > 0 { format!("{n} changement(s) candidat(s) d’Obsidure dans cet espace. Non appliqués ailleurs.") } else { "Obsidure n’a aucun candidat dans cet espace.".into() }, "nature": "OBSIDURE", "texte": cut(s(&v, "diff"), 20000), "reference": v["root"], "nature_preuve": "CONTROLE", "blocages": [], "at": now(), "revision": d["revision"]}) } } } else { lire(e, &d, r) };
        self.poser(id, esp, e, x)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn d() -> Value { nouveau(&json!({"espace": "abcd1234", "intention": "Modifier la page des tarifs du site", "effet": "UPDATE_TARGET_FROM_SOURCE", "perimetre": ["site/tarifs"]})).unwrap() }
    fn labo() -> Arc<Gouvernance> { let p = std::env::temp_dir().join(format!("obsidia_gouv_{}", uuid4())); std::fs::create_dir_all(&p).unwrap(); Arc::new(Gouvernance::new(&p)) }
    fn etat(d: &Value, id: &str) -> String { parcours(d).iter().find(|x| s(x, "id") == id).map(|x| s(x, "etat").to_string()).unwrap() }
    #[test]
    fn aucun_verdict_ne_vient_de_l_ecran() { for k in ["verdict", "etat", "decision", "resultats", "execution_authorized", "op_id", "recu"] { let mut b = json!({"espace": "general", "intention": "Modifier un fichier"}); b[k] = json!("ALLOW"); assert_eq!(nouveau(&b).unwrap_err().1, "AUTORITE_NON_RECEVABLE", "{k}"); } }
    #[test]
    fn hold_reste_hold() {
        let x = lire("decision", &d(), Ok(json!({"native_verdict": {"status": "HOLD", "reason": "G1_G2_EXECUTION_NOT_RELEASED:WORLD_ACTION", "decision_authority": "KX108_ONLY", "execution_authorized": false}, "op_id": "OP-1"})));
        assert_eq!(x["etat"], "HOLD"); assert_eq!(x["blocages"][0]["connue"], true); assert_eq!(x["execution_autorisee"], false);
        let y = lire("decision", &d(), Ok(json!({"native_verdict": {"status": "NOUVEAU", "reason": "X", "decision_authority": "KX108_ONLY"}, "op_id": "OP-1"}))); assert_eq!(y["etat"], "HOLD");
        let z = lire("decision", &d(), Ok(json!({"native_verdict": {"status": "ALLOW", "decision_authority": "FRONTEND", "execution_authorized": true}}))); assert_eq!(z["etat"], "ERREUR"); assert!(z["execution_autorisee"].is_null());
    }
    #[test]
    fn raison_inconnue_dite_inconnue() { let b = blocage("CODE_JAMAIS_VU", "x", ""); assert_eq!(b["connue"], false); assert_eq!(b["manque"], ""); assert_eq!(blocage("", "x", "")["connue"], false); }
    #[test]
    fn une_panne_ne_donne_aucun_resultat() { let x = lire("decision", &d(), Err((502, "P1_SERVICE_NOT_REACHABLE".into()))); assert_eq!(x["etat"], "ERREUR"); assert!(x["verdict"].is_null() && x["op_id"].is_null()); }
    #[test]
    fn un_recu_modifie_n_est_pas_une_preuve() { let x = lire("recu", &d(), Ok(json!({"op_id": "OP-1", "provenance_class": "REAL_NATIVE", "integrite": {"valide": false}}))); assert_eq!(x["etat"], "REFUS"); assert_eq!(x["nature_preuve"], "INVALIDE"); let y = lire("recu", &d(), Ok(json!({"op_id": "OP-1", "provenance_class": "REAL_NATIVE"}))); assert_eq!(y["etat"], "REFUS"); }
    #[test]
    fn modifier_perime_ce_qui_precede() {
        let g = labo(); let v = g.creer(&json!({"espace": "abcd1234", "intention": "Modifier la page des tarifs", "effet": "UPDATE_TARGET_FROM_SOURCE", "perimetre": ["a"]})).unwrap(); let id = s(&v, "id").to_string(); let c = g.copie(&id, "abcd1234").unwrap();
        g.poser(&id, "abcd1234", "decision", lire("decision", &c, Ok(json!({"native_verdict": {"status": "HOLD", "reason": "G1_G2_EXECUTION_NOT_RELEASED", "decision_authority": "KX108_ONLY"}, "op_id": "OP-1"})))).unwrap(); assert_eq!(etat(&g.copie(&id, "abcd1234").unwrap(), "decision"), "HOLD");
        let w = g.reviser(&id, &json!({"espace": "abcd1234", "perimetre": ["a", "b"]})).unwrap(); assert_eq!(w["revision"], 2); assert_eq!(etat(&g.copie(&id, "abcd1234").unwrap(), "decision"), "PERIMEE");
        // Réponse tardive d'une version précédente : gardée, mais périmée.
        g.poser(&id, "abcd1234", "comprehension", lire("comprehension", &c, Ok(json!({"available": true, "result": {"intent_category": "ACTION_REQUEST"}})))).unwrap(); assert_eq!(etat(&g.copie(&id, "abcd1234").unwrap(), "comprehension"), "PERIMEE");
        assert_eq!(g.reviser(&id, &json!({"espace": "autre123", "intention": "Autre chose ici"})).unwrap_err().1, "DOSSIER_D_UN_AUTRE_ESPACE"); assert_eq!(g.reviser(&id, &json!({"espace": "abcd1234", "etat": "FAIT"})).unwrap_err().1, "AUTORITE_NON_RECEVABLE");
    }
    #[test]
    fn incomplet_et_ambigu_sont_dits() { let i = nouveau(&json!({"espace": "general", "intention": "Changer"})).unwrap(); assert_eq!(manques(&i).len(), 2); assert_eq!(etat(&i, "intention"), "INCOMPLET"); assert!(!ambiguites(&d(), "READONLY_EVALUATION").is_empty()); assert!(ambiguites(&d(), "ACTION_REQUEST").is_empty()); }
    #[test]
    fn parcours_ordonne_et_execution_jamais_atteinte() { let p = parcours(&d()); assert_eq!(p.len(), 11); let mut m = d(); m["but"] = json!("PROPOSITION"); assert_eq!(suite(&m, &parcours(&m))["etape"], "proposition"); assert_eq!(suite(&d(), &p)["etape"], "comprehension"); assert_eq!(etat(&d(), "execution"), "NON_ATTEINTE"); assert_eq!(etat(&d(), "post"), "NON_ATTEINTE"); assert_eq!(contrat(&d())["effect_policy"], "NO_CLIENT_REAL_EFFECT"); for r in DATA["raisons"].as_object().unwrap().values() { assert!(!s(r, "texte").is_empty() && !s(r, "origine").is_empty()); } }
}
