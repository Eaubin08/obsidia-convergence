//! Arrêt d'une instance : on ne ferme que celle que l'on peut identifier. Au moindre doute, refus.
//! Cause : le 24/12/2026, un arrêt de laboratoire lancé sans variables a visé le port par défaut, celui de l'application installée.
use crate::{sys, util::{read_json, s}};
use serde_json::{json, Value};
use std::path::Path;

/// Ce que la personne ou le script désigne. Rien n'est complété par défaut.
pub struct Cible<'a> { pub port: Option<u16>, pub data: Option<&'a Path>, pub identite: &'a str, pub exe: &'a Path }
/// Ce que Windows et l'instance disent d'elle.
#[derive(Clone)]
pub struct Constat { pub pid: u32, pub exe: String, pub dossier: String, pub sante: Value }

/// Chemin comparable : sans préfixe long, sans barre finale, sans casse.
pub fn norme(p: &str) -> String { p.trim_start_matches(r"\\?\").replace('/', "\\").trim_end_matches('\\').to_lowercase() }
fn parent(p: &str) -> String { norme(p).rsplit_once('\\').map(|x| x.0.to_string()).unwrap_or_default() }

/// Fiche écrite par l'instance à son démarrage, et comparée ensuite.
pub fn fiche(port: u16, identite: &str, instance: &str, data: &Path) -> Value {
    json!({"pid": std::process::id(), "port": port, "identite": identite, "instance": instance, "exe": std::env::current_exe().ok(), "dossier": std::env::current_dir().ok(), "donnees": data, "started_at": crate::util::now(), "version": env!("CARGO_PKG_VERSION")})
}
/// Désignation complète, ou refus. Aucune adresse par défaut.
pub fn designee(c: &Cible) -> Result<u16, String> {
    let p = c.port.ok_or("PORT_NON_PRECISE : aucun port n’est donné. Aucune adresse par défaut n’est utilisée.")?;
    if c.data.is_none() { return Err("DONNEES_NON_PRECISEES : le dossier de données n’est pas donné.".into()); } if c.identite.is_empty() { return Err("IDENTITE_NON_PRECISEE : l’identité de l’instance n’est pas donnée.".into()); } Ok(p)
}
/// Toutes les preuves doivent désigner la même instance. Rend la demande que l'instance vérifiera à son tour.
pub fn verifier(c: &Cible, f: &Value, k: &Constat) -> Result<Value, String> {
    let port = designee(c)?; let non = |code: &str, a: &str, b: &str| Err(format!("{code} : attendu {a}, trouvé {b}."));
    if k.sante["app"] != "obsidia-host" { return Err("INSTANCE_ETRANGERE : ce programme n’est pas un hôte Obsidia.".into()); }
    if s(&k.sante, "instance").is_empty() { return Err(format!("INSTANCE_NON_IDENTIFIEE : l’hôte {} ne donne pas son identité. Utilisez son propre lanceur.", s(&k.sante, "release"))); }
    if !f.is_object() { return Err("FICHE_ABSENTE : rien ne prouve que ce dossier de données est celui de l’instance.".into()); }
    if f["port"] != port { return non("PORT_DIFFERENT", &port.to_string(), &f["port"].to_string()); }
    if f["pid"] != k.pid || k.sante["pid"] != k.pid { return non("PID_DIFFERENT", &f["pid"].to_string(), &k.pid.to_string()); }
    if norme(s(f, "exe")) != norme(&k.exe) { return non("EXECUTABLE_DIFFERENT", s(f, "exe"), &k.exe); }
    if parent(&k.exe) != parent(&c.exe.to_string_lossy()) { return non("LANCEUR_ETRANGER", &c.exe.to_string_lossy(), &k.exe); }
    if k.dossier.is_empty() || norme(s(f, "dossier")) != norme(&k.dossier) { return non("DOSSIER_DIFFERENT", s(f, "dossier"), if k.dossier.is_empty() { "illisible" } else { &k.dossier }); }
    if norme(s(f, "donnees")) != norme(&c.data.map(|d| d.to_string_lossy().into_owned()).unwrap_or_default()) { return non("DONNEES_DIFFERENTES", &c.data.map(|d| d.display().to_string()).unwrap_or_default(), s(f, "donnees")); }
    if s(f, "identite") != c.identite || s(&k.sante, "identite") != c.identite { return non("IDENTITE_DIFFERENTE", c.identite, s(&k.sante, "identite")); }
    if s(f, "instance") != s(&k.sante, "instance") { return non("INSTANCE_DIFFERENTE", s(f, "instance"), s(&k.sante, "instance")); }
    Ok(json!({"pid": k.pid, "port": port, "identite": c.identite, "instance": s(f, "instance"), "exe": k.exe, "dossier": k.dossier}))
}
/// Contrôle fait par l'instance avant de s'arrêter. Une demande sans preuve est refusée, même avec la bonne clé.
pub fn accepter(moi: &Value, d: &Value) -> Result<(), &'static str> {
    if !d.is_object() { return Err("IDENTITE_REQUISE"); }
    if ["pid", "port", "identite", "instance"].iter().any(|k| d[*k].is_null() || d[*k] != moi[*k]) || ["exe", "dossier"].iter().any(|k| s(d, k).is_empty() || norme(s(d, k)) != norme(s(moi, k))) { return Err("INSTANCE_DIFFERENTE"); } Ok(())
}
pub fn constat(port: u16, sante: Value) -> Option<Constat> { let pid = sys::ecoute(port)?; Some(Constat { pid, exe: sys::image(pid).unwrap_or_default(), dossier: sys::place_of(pid).map(|x| x.0).unwrap_or_default(), sante }) }
pub fn lire_fiche(data: &Path) -> Value { read_json(&data.join("host.json")) }

#[cfg(test)]
mod tests {
    use super::*;
    const EXE: &str = r"C:\labo\a\obsidia-host.exe";
    fn bon() -> (Value, Constat) { (json!({"pid": 10, "port": 8601, "identite": "LABO_A", "instance": "i1", "exe": EXE, "dossier": r"C:\labo\a", "donnees": r"C:\labo\a\donnees"}), Constat { pid: 10, exe: r"c:\LABO\a\obsidia-host.exe".into(), dossier: r"C:\labo\a\".into(), sante: json!({"app": "obsidia-host", "pid": 10, "identite": "LABO_A", "instance": "i1"}) }) }
    fn cible<'a>(port: Option<u16>, id: &'a str, data: Option<&'a str>, exe: &'a str) -> Cible<'a> { Cible { port, data: data.map(Path::new), identite: id, exe: Path::new(exe) } }
    const D: Option<&str> = Some(r"C:\labo\a\donnees");
    fn code(c: Cible, f: &Value, k: &Constat) -> String { verifier(&c, f, k).unwrap_err().split(' ').next().unwrap().to_string() }
    #[test]
    fn bonne_instance_acceptee() { let (f, k) = bon(); let d = verifier(&cible(Some(8601), "LABO_A", D, EXE), &f, &k).unwrap(); assert!(accepter(&f, &d).is_ok()); }
    #[test]
    fn cible_incomplete_refusee() { let (f, k) = bon(); assert_eq!(code(cible(None, "LABO_A", D, EXE), &f, &k), "PORT_NON_PRECISE"); assert_eq!(code(cible(Some(8601), "", D, EXE), &f, &k), "IDENTITE_NON_PRECISEE"); assert_eq!(code(cible(Some(8601), "LABO_A", None, EXE), &f, &k), "DONNEES_NON_PRECISEES"); }
    #[test]
    fn chaque_preuve_compte() {
        let c = || cible(Some(8601), "LABO_A", D, EXE); let avec = |k: &str, v: Value| { let (mut f, _) = bon(); f[k] = v; f }; let k = bon().1;
        for (cle, v, r) in [("port", json!(8602), "PORT_DIFFERENT"), ("pid", json!(11), "PID_DIFFERENT"), ("exe", json!(r"C:\autre\obsidia-host.exe"), "EXECUTABLE_DIFFERENT"), ("dossier", json!(r"C:\ailleurs"), "DOSSIER_DIFFERENT"), ("donnees", json!(r"C:\labo\b\donnees"), "DONNEES_DIFFERENTES"), ("identite", json!("LABO_B"), "IDENTITE_DIFFERENTE"), ("instance", json!("i2"), "INSTANCE_DIFFERENTE")] { assert_eq!(code(c(), &avec(cle, v), &k), r); }
        assert_eq!(code(c(), &Value::Null, &k), "FICHE_ABSENTE"); assert_eq!(code(cible(Some(8601), "LABO_A", D, r"C:\labo\b\obsidia-host.exe"), &bon().0, &k), "LANCEUR_ETRANGER");
        let mut x = k.clone(); x.dossier = String::new(); assert_eq!(code(c(), &bon().0, &x), "DOSSIER_DIFFERENT");
    }
    #[test]
    fn hote_ancien_ou_etranger_refuse() { let (f, mut k) = bon(); k.sante = json!({"app": "obsidia-host", "release": "UI-R06", "pid": 10}); assert_eq!(code(cible(Some(8601), "LABO_A", D, EXE), &f, &k), "INSTANCE_NON_IDENTIFIEE"); k.sante = json!({"app": "autre"}); assert_eq!(code(cible(Some(8601), "LABO_A", D, EXE), &f, &k), "INSTANCE_ETRANGERE"); }
    #[test]
    fn l_instance_refuse_aussi() { let (f, _) = bon(); assert_eq!(accepter(&f, &Value::Null), Err("IDENTITE_REQUISE")); let mut d = f.clone(); d["instance"] = json!("i9"); assert_eq!(accepter(&f, &d), Err("INSTANCE_DIFFERENTE")); assert_eq!(accepter(&f, &json!({"pid": 10})), Err("INSTANCE_DIFFERENTE")); }
}
