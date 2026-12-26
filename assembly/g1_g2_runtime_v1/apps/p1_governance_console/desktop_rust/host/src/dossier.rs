//! Ce qu'un dossier de travail contient d'utile : son dépôt, ses documents, ses essais, ses preuves consignées. Lecture seule, bornée, sans aucun jugement sur le contenu.
use crate::{files::{ext, protected, repo_of, resolve, show}, organisation::{dedans, norm, repo}, util::{s, secs, Res}};
use serde_json::{json, Value};
use std::{collections::VecDeque, fs, path::Path, time::{Duration, Instant}};

pub const PASSE: &[&str] = &["node_modules", ".git", "__pycache__", ".venv", "venv", "appdata", "$recycle.bin", ".cache", "target", "dist", "build", "site-packages", ".pytest_cache", ".lake"];
/// Dossier → dépôt qui le contient réellement. Un dépôt voisin ou contenu n'est jamais choisi : il est seulement listé.
pub fn depot(raw: &str) -> Res<Value> {
    let p = resolve(raw)?; let p = if p.is_dir() { p } else { p.parent().map(Path::to_path_buf).unwrap_or(p) }; let ici = show(&p); let d = repo_of(&p).and_then(|r| repo(&r));
    // Lu sur place, deux niveaux au plus, et seulement s’il n’y a pas de dépôt : attendre le relevé général bloquerait l’ouverture.
    let vus = if d.is_none() { dedans(&p) } else { vec![] }; let dedans: Vec<Value> = vus.iter().filter(|r| norm(s(r, "path")) != norm(&ici)).take(60).map(|r| json!({"path": r["path"], "name": r["name"], "branch": r["branch"], "last_at": r["last_at"], "worktree": r["worktree"]})).collect();
    let court = d.as_ref().map(|r| json!({"path": r["path"], "name": r["name"], "branch": r["branch"], "head": r["head"], "worktree": r["worktree"], "family_name": r["family_name"], "last_at": r["last_at"]}));
    Ok(json!({"dossier": ici, "depot": court, "parent": d.as_ref().is_some_and(|r| norm(s(r, "path")) != norm(&ici)), "contenus": dedans}))
}

/// Nature d'un fichier d'après son nom, son type et son dossier. La raison est rendue avec elle : c'est un classement, pas une vérification.
pub fn nature(p: &Path, rel: &str) -> Option<(&'static str, String)> {
    let nom = p.file_name()?.to_string_lossy().to_lowercase(); let e = ext(p); let e = e.as_str(); let rel = rel.replace('/', "\\").to_lowercase(); let mots: Vec<&str> = nom.split(|c: char| !c.is_alphanumeric()).filter(|m| !m.is_empty()).collect();
    let a = |l: &[&'static str]| l.iter().find(|m| mots.iter().any(|x| x == *m || x.strip_suffix('s') == Some(m))).copied(); let texte = matches!(e, "md" | "pdf" | "docx" | "odt" | "rst" | "html"); let donnee = matches!(e, "json" | "jsonl" | "txt" | "log" | "csv" | "xml" | "trx" | "sha256" | "tsv");
    if matches!(e, "lean" | "tla" | "thy" | "agda") { return Some(("FORMELLE", format!("source formelle .{e}"))); }
    let code = matches!(e, "py" | "ts" | "tsx" | "js" | "mjs" | "cjs" | "rs" | "ps1" | "sh"); if code { return (nom.starts_with("test_") || nom.contains("_test.") || nom.contains(".test.") || nom.contains(".spec.")).then(|| ("ESSAI", "nom d’un fichier de test".into())); }
    if donnee {
        if let Some(m) = a(&["preuve", "proof", "evidence", "receipt", "recu", "attestation", "sha256sum", "sha256", "manifest", "certificat", "certificate"]) { return Some(("RECU", format!("nom avec « {m} »"))); }
        if let Some(m) = a(&["resultat", "result", "test", "pytest", "junit", "coverage", "campagne", "benchmark", "regression"]) { return Some(("RESULTAT", format!("nom avec « {m} »"))); }
        if let Some(d) = rel.split('\\').rev().skip(1).find(|d| ["resultats", "results", "test_results", "test-results", "preuves", "proofs", "evidence", "receipts"].contains(d)) { return Some((if d.contains("result") { "RESULTAT" } else { "RECU" }, format!("dossier « {d} »"))); } return None;
    }
    if !texte { return None; }
    if let Some(m) = a(&["rapport", "report", "synthese", "audit", "bilan", "cloture", "closure", "verification", "qualification", "handoff", "handover", "resultat", "result", "test", "regression", "performance", "releve", "inventaire"]) { return Some(("RAPPORT", format!("document dont le nom contient « {m} »"))); }
    (e != "html").then(|| ("DOCUMENT", format!("document .{e}")))
}
/// Range à part ce que son emplacement dit ancien. Le contenu n'est pas lu.
fn ancien(rel: &str) -> bool { rel.to_lowercase().split(['\\', '/']).rev().skip(1).any(|d| ["archive", "archives", "historique", "history", "old", "legacy", "backup", "backups", "ancien", "anciens"].contains(&d) || d.starts_with("archive_")) }

/// Parcours en largeur, borné en profondeur, en nombre et en temps. Un dépôt imbriqué n'est pas mélangé au dépôt affiché.
pub fn ressources(raw: &str) -> Res<Value> {
    const PROFONDEUR: usize = 6; const VUS: u64 = 60_000; const PAR_NATURE: usize = 250; let base = resolve(raw)?; let mien = repo_of(&base); let fin = Instant::now() + Duration::from_millis(1800); let mut file = VecDeque::from([(base.clone(), 0usize)]); let (mut vus, mut complet, mut autres) = (0u64, true, 0usize); let mut l: Vec<(f64, Value)> = vec![];
    while let Some((d, n)) = file.pop_front() {
        if vus > VUS || Instant::now() > fin { complet = false; break; }
        for e in fs::read_dir(&d).into_iter().flatten().flatten() {
            vus += 1; let Ok(t) = e.file_type() else { continue }; let p = e.path(); let nom = e.file_name().to_string_lossy().to_lowercase();
            if t.is_dir() { if t.is_symlink() || PASSE.contains(&nom.as_str()) || protected(&p) { continue; } if mien.is_some() && p.join(".git").exists() { autres += 1; continue; } if n + 1 > PROFONDEUR { complet = false; continue; } file.push_back((p, n + 1)); continue; }
            if protected(&p) { continue; } let rel = p.strip_prefix(&base).unwrap_or(&p).to_string_lossy().into_owned(); let Some((k, pourquoi)) = nature(&p, &rel) else { continue }; let Ok(m) = e.metadata() else { continue }; let at = m.modified().map(secs).unwrap_or(0.0);
            l.push((at, json!({"path": show(&p), "name": e.file_name().to_string_lossy(), "rel": rel, "nature": k, "raison": pourquoi, "ancien": ancien(&rel), "size": m.len(), "modified_at": at, "ext": format!(".{}", ext(&p))})));
        }
    }
    l.sort_by(|a, b| b.0.total_cmp(&a.0)); let mut n = serde_json::Map::new(); let mut out = vec![]; for (_, v) in l { let k = s(&v, "nature").to_string(); let c = n.get(&k).and_then(Value::as_u64).unwrap_or(0); n.insert(k, json!(c + 1)); if (c as usize) < PAR_NATURE { out.push(v); } }
    Ok(json!({"dossier": show(&base), "items": out, "nombres": n, "complet": complet, "vus": vus, "depots_a_part": autres, "sens": "Classement d’après le nom, le type et l’emplacement. Il ne dit rien de l’exactitude du contenu."}))
}

#[cfg(test)]
mod tests {
    use super::*;
    fn n(p: &str) -> &'static str { nature(Path::new(p), p).map(|x| x.0).unwrap_or("") }
    #[test]
    fn natures_distinctes() {
        assert_eq!(n("README.md"), "DOCUMENT"); assert_eq!(n("RAPPORT_X138.md"), "RAPPORT"); assert_eq!(n("07_TESTS_ET_REGRESSIONS.md"), "RAPPORT"); assert_eq!(n("test_noyau.py"), "ESSAI"); assert_eq!(n("test_results.json"), "RESULTAT"); assert_eq!(n("SHA256SUMS.txt"), "RECU"); assert_eq!(n("X108.lean"), "FORMELLE");
        assert_eq!(n("preuves\\a.json"), "RECU"); assert_eq!(n("package.json"), ""); assert_eq!(n("latest.txt"), ""); assert_eq!(n("contest.json"), ""); assert_eq!(n("main.rs"), ""); assert!(ancien("archives\\a.md")); assert!(!ancien("docs\\archives.md"));
    }
    #[test]
    fn depot_jamais_devine() {
        let d = std::env::temp_dir().join(format!("obsidia-dossier-{}", crate::util::random_hex(6))); let (a, b) = (d.join("sans"), d.join("avec")); fs::create_dir_all(&a).unwrap(); fs::create_dir_all(b.join(".git").join("logs")).unwrap(); fs::create_dir_all(b.join("sous")).unwrap(); fs::write(b.join(".git").join("HEAD"), "ref: refs/heads/travail\n").unwrap(); fs::write(b.join("RAPPORT.md"), "x").unwrap(); fs::write(b.join(".env"), "x").unwrap();
        let v = depot(&a.to_string_lossy()).unwrap(); assert!(v["depot"].is_null()); assert_eq!(v["contenus"].as_array().unwrap().len(), 0);
        let v = depot(&d.to_string_lossy()).unwrap(); assert!(v["depot"].is_null()); assert_eq!(v["contenus"].as_array().unwrap().len(), 1);
        let v = depot(&b.join("sous").to_string_lossy()).unwrap(); assert_eq!(v["depot"]["branch"], "travail"); assert_eq!(v["parent"], true);
        let r = ressources(&b.to_string_lossy()).unwrap(); assert_eq!(r["items"].as_array().unwrap().len(), 1); assert_eq!(r["complet"], true); assert!(depot("..\\x").is_err()); let _ = fs::remove_dir_all(&d);
    }
}
