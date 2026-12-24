//! Assistants, modèles et relais : des relevés, jamais des promesses. Rien n'est lancé pour savoir : ni outil, ni modèle, ni compte.
//! Chaque information porte sa source. Une source muette donne « inconnu », pas « absent ».
use crate::{files::{protected, resolve}, logs::redact, sys, term::Manager, util::{cut, fail, now, random_hex, read_json, s, write_atomic, Fail, Res}};
use serde_json::{json, Value};
use std::{collections::HashMap, fs, io::{Read, Seek, SeekFrom, Write}, net::TcpStream, path::{Path, PathBuf}, sync::{Arc, Mutex}, time::Duration};

/// Outil, fournisseur, distant. Une ligne par outil connu ; les autres gardent un fournisseur inconnu.
const FOURNISSEURS: &[(&str, &str, Option<bool>)] = &[("claude", "Anthropic", Some(true)), ("codex", "OpenAI", Some(true)), ("agy", "Google", Some(true)), ("gemini", "Google", Some(true)), ("opencode", "OpenCode", None), ("qwen", "Alibaba", None), ("copilot", "GitHub", Some(true)), ("cursor-agent", "Cursor", Some(true)), ("ollama", "Ollama", Some(false)), ("chatgpt", "OpenAI", Some(true))];
const PAQUETS: &[(&str, &str)] = &[("codex", "@openai/codex"), ("gemini", "@google/gemini-cli"), ("opencode", "opencode-ai"), ("qwen", "@qwen-code/qwen-code"), ("copilot", "@github/copilot")];
fn home() -> PathBuf { PathBuf::from(std::env::var("USERPROFILE").unwrap_or_default()) }

/// Version lue dans les fichiers : paquet npm, sinon ressource de version du programme. Le programme n'est pas lancé.
fn version(id: &str, p: &Path) -> Option<(String, &'static str)> {
    if let Some((_, n)) = PAQUETS.iter().find(|x| x.0 == id) { let v = read_json(&p.parent()?.join("node_modules").join(n).join("package.json")); if !s(&v, "version").is_empty() { return Some((s(&v, "version").into(), "Fiche du paquet npm")); } }
    exe_version(p).map(|v| (v, "Fiche du programme Windows"))
}
fn exe_version(p: &Path) -> Option<String> {
    use windows_sys::Win32::Storage::FileSystem::{GetFileVersionInfoSizeW, GetFileVersionInfoW, VerQueryValueW, VS_FIXEDFILEINFO}; use std::os::windows::ffi::OsStrExt;
    let w: Vec<u16> = p.as_os_str().encode_wide().chain([0]).collect(); let mut z = 0u32; let n = unsafe { GetFileVersionInfoSizeW(w.as_ptr(), &mut z) }; if n == 0 { return None; }
    let mut b = vec![0u64; n as usize / 8 + 1]; if unsafe { GetFileVersionInfoW(w.as_ptr(), 0, n, b.as_mut_ptr().cast()) } == 0 { return None; }
    let (mut q, mut l) = (std::ptr::null_mut(), 0u32); let root = [92u16, 0]; if unsafe { VerQueryValueW(b.as_ptr().cast(), root.as_ptr(), &mut q, &mut l) } == 0 || q.is_null() || (l as usize) < std::mem::size_of::<VS_FIXEDFILEINFO>() { return None; }
    // SAFETY : Windows rend un pointeur vers VS_FIXEDFILEINFO dans le tampon encore vivant, dont la taille vient d'être vérifiée.
    let f = unsafe { std::ptr::read_unaligned(q.cast::<VS_FIXEDFILEINFO>()) }; let v = [f.dwFileVersionMS >> 16, f.dwFileVersionMS & 0xffff, f.dwFileVersionLS >> 16]; (v != [0, 0, 0]).then(|| format!("{}.{}.{}", v[0], v[1], v[2]))
}
/// Application ChatGPT : présence et version du paquet Windows. Ses conversations et son compte ne sont pas lus.
fn chatgpt(procs: &HashMap<u32, sys::Proc>) -> Value {
    let nom = winreg::RegKey::predef(winreg::enums::HKEY_CURRENT_USER).open_subkey("Software\\Classes\\Local Settings\\Software\\Microsoft\\Windows\\CurrentVersion\\AppModel\\Repository\\Packages").ok().and_then(|k| k.enum_keys().flatten().find(|n| n.starts_with("OpenAI.ChatGPT-Desktop_") && !n.contains("_neutral_")));
    let v = nom.as_deref().and_then(|n| n.split('_').nth(1)).unwrap_or(""); json!({"id": "chatgpt", "label": "ChatGPT", "present": nom.is_some(), "version": v, "version_source": if v.is_empty() { "" } else { "Paquet Windows" }, "ouvert": procs.values().any(|p| p.name.eq_ignore_ascii_case("ChatGPT.exe")), "fournisseur": "OpenAI", "distant": true})
}

/// Lecture locale d'Ollama, à son adresse par défaut. Aucun modèle n'est chargé, le service n'est jamais démarré.
fn ollama(path: &str, port: u16) -> Option<Value> {
    let mut t = TcpStream::connect_timeout(&([127, 0, 0, 1], port).into(), Duration::from_millis(400)).ok()?; t.set_read_timeout(Some(Duration::from_secs(4))).ok()?;
    t.write_all(format!("GET {path} HTTP/1.0\r\nHost: 127.0.0.1\r\n\r\n").as_bytes()).ok()?; let mut b = String::new(); t.take(4 << 20).read_to_string(&mut b).ok()?; let (h, b) = b.split_once("\r\n\r\n")?; h.split(' ').nth(1).filter(|c| *c == "200")?; serde_json::from_str(b).ok()
}
fn sur_disque(racine: &Path) -> Vec<Value> {
    let base = racine.join("manifests").join("registry.ollama.ai"); let ls = |p: &Path| fs::read_dir(p).into_iter().flatten().flatten().map(|e| e.path()).collect::<Vec<_>>(); let n = |p: &Path| p.file_name().map(|x| x.to_string_lossy().into_owned()).unwrap_or_default(); let mut v = vec![];
    for esp in ls(&base) { for m in ls(&esp) { for tag in ls(&m) { let j = read_json(&tag); let taille: u64 = j["layers"].as_array().into_iter().flatten().filter_map(|l| l["size"].as_u64()).sum(); let e = n(&esp); v.push(json!({"nom": format!("{}{}:{}", if e == "library" { String::new() } else { format!("{e}/") }, n(&m), n(&tag)), "taille": taille, "source": "DISQUE"})); } } } v
}
fn locaux(port: u16, racine: &Path) -> Value {
    let v = ollama("/api/version", port); let tags = v.as_ref().and_then(|_| ollama("/api/tags", port)); let ps = v.as_ref().and_then(|_| ollama("/api/ps", port));
    let l: Vec<Value> = match &tags { Some(t) => t["models"].as_array().into_iter().flatten().map(|m| json!({"nom": m["name"], "taille": m["size"], "famille": m["details"]["family"], "parametres": m["details"]["parameter_size"], "quantification": m["details"]["quantization_level"], "source": "SERVICE"})).collect(), None => sur_disque(racine) };
    json!({"service": v.is_some(), "version": v.map(|v| v["version"].clone()), "modeles": l, "charges": ps.map(|p| p["models"].as_array().into_iter().flatten().map(|m| json!({"nom": m["name"], "memoire": m["size"], "memoire_gpu": m["size_vram"], "fin": m["expires_at"]})).collect::<Vec<_>>()), "at": now()})
}

/// Dernière limite inscrite par Codex dans son propre journal, avec l'heure de la ligne. Rien n'est demandé au fournisseur.
fn quota_codex(cartes: &[Value]) -> Value {
    let mut l: Vec<&Value> = cartes.iter().filter(|c| s(c, "tool") == "codex" && !s(c, "path").is_empty()).collect(); l.sort_by(|a, b| b["updated_at"].as_f64().unwrap_or(0.0).total_cmp(&a["updated_at"].as_f64().unwrap_or(0.0)));
    for c in l.iter().take(6) { if let Some((at, r)) = fin_de_journal(Path::new(s(c, "path"))) {
        let f: Vec<Value> = ["primary", "secondary"].iter().filter_map(|k| { let w = &r[*k]; let u = w["used_percent"].as_f64()?; let m = w["window_minutes"].as_u64(); let reset = w["resets_at"].as_f64().or_else(|| w["resets_in_seconds"].as_f64().zip(at).map(|(a, b)| a + b)); Some(json!({"nom": match m { Some(300) => "Période de 5 heures".into(), Some(10080) => "Semaine".into(), Some(m) => format!("Période de {} h", m / 60), None => "Période".to_string() }, "utilise": u, "limite": 100, "unite": "%", "reset": reset})) }).collect();
        if !f.is_empty() { return json!({"outil": "codex", "nature": "FOURNISSEUR", "at": at, "source": "Limite rendue par OpenAI, inscrite dans le journal local de Codex", "fenetres": f}); }
    } }
    json!({"outil": "codex", "nature": "INDISPONIBLE", "source": "Aucune limite dans les derniers journaux de Codex", "fenetres": []})
}
fn fin_de_journal(p: &Path) -> Option<(Option<f64>, Value)> {
    let mut f = fs::File::open(p).ok()?; let n = f.metadata().ok()?.len(); f.seek(SeekFrom::Start(n.saturating_sub(1 << 20))).ok()?; let mut b = vec![]; f.take(1 << 20).read_to_end(&mut b).ok()?;
    b.split(|c| *c == b'\n').rev().filter(|l| l.windows(13).any(|w| w == b"\"rate_limits\"")).find_map(|l| { let v: Value = serde_json::from_slice(l).ok()?; let r = v["payload"]["rate_limits"].clone(); r.is_object().then(|| (crate::logs::ts(v.get("timestamp")), r)) })
}

pub struct Assistants { saisies: PathBuf, relais: PathBuf, une: Mutex<()> }
impl Assistants {
    pub fn new(data: &Path) -> Self { Self { saisies: data.join("quotas_saisis.json"), relais: data.join("relais.json"), une: Mutex::new(()) } }
    fn liste(p: &Path) -> Vec<Value> { read_json(p).as_array().cloned().unwrap_or_default() }
    fn ecrire(p: &Path, v: &[Value]) -> Res<()> { write_atomic(p, &serde_json::to_vec(v).unwrap_or_default()).map_err(|_| Fail(500, "NOT_SAVED".into())) }

    pub fn inventaire(&self, terms: &Manager, cartes: &[Value]) -> Value {
        let procs = sys::snapshot(); let f = |id: &str| FOURNISSEURS.iter().find(|x| x.0 == id);
        let outils: Vec<Value> = terms.kinds().iter().map(|k| { let v = k.path.as_deref().filter(|_| k.agent && k.id != "ollama").and_then(|p| version(&k.id, p)); json!({"id": k.id, "label": k.label, "agent": k.agent, "present": k.path.is_some(), "path": k.path, "origine": k.origin, "reprise": k.can_resume(), "fournisseur": f(&k.id).map(|x| x.1), "distant": f(&k.id).and_then(|x| x.2), "version": v.as_ref().map(|x| &x.0), "version_source": v.as_ref().map(|x| x.1)}) }).collect();
        let mut vus: HashMap<(String, String), f64> = HashMap::new(); for c in cartes { let m = s(c, "model"); if m.is_empty() || m.starts_with('<') { continue; } let e = vus.entry((s(c, "tool").into(), m.into())).or_insert(0.0); *e = e.max(c["updated_at"].as_f64().unwrap_or(0.0)); }
        let mut vus: Vec<Value> = vus.into_iter().map(|((o, m), at)| json!({"nom": m, "outil": o, "fournisseur": f(&o).map(|x| x.1), "vu_le": at})).collect(); vus.sort_by(|a, b| b["vu_le"].as_f64().unwrap_or(0.0).total_cmp(&a["vu_le"].as_f64().unwrap_or(0.0)));
        let racine = std::env::var("OLLAMA_MODELS").map(PathBuf::from).unwrap_or_else(|_| home().join(".ollama").join("models"));
        json!({"at": now(), "outils": outils, "applications": [chatgpt(&procs)], "locaux": locaux(11434, &racine), "modeles_vus": vus})
    }
    /// Quotas lisibles sans rien demander à un fournisseur. Ce qui n'est pas publié est dit indisponible.
    pub fn quotas(&self, cartes: &[Value]) -> Value {
        let mut l = vec![quota_codex(cartes), json!({"outil": "claude", "nature": "INDISPONIBLE", "source": "Claude Code ne publie pas son quota hors de sa session. La commande /usage le montre dans son terminal", "fenetres": []}), json!({"outil": "agy", "nature": "A_LA_DEMANDE", "source": "AGY répond à « agy usage ». Rien n’est lancé sans votre geste", "fenetres": []}), json!({"outil": "gemini", "nature": "INDISPONIBLE", "source": "Gemini CLI n’a pas de lecture de quota raccordée", "fenetres": []}), json!({"outil": "opencode", "nature": "INDISPONIBLE", "source": "OpenCode n’a pas de lecture de quota raccordée", "fenetres": []}), json!({"outil": "ollama", "nature": "SANS_OBJET", "source": "Modèles locaux : pas de quota de fournisseur", "fenetres": []})]; l.extend(Self::liste(&self.saisies));
        json!({"at": now(), "items": l})
    }
    pub fn saisir(&self, b: &Value) -> Res<Value> {
        let _g = self.une.lock(); let mut l = Self::liste(&self.saisies); let id = s(b, "retirer"); if !id.is_empty() { l.retain(|x| s(x, "id") != id); Self::ecrire(&self.saisies, &l)?; return Ok(json!({"ok": true})); }
        let nb = |k: &str| b[k].as_f64().filter(|x| x.is_finite() && *x >= 0.0); let (outil, nom) = (cut(s(b, "outil").trim(), 60), cut(s(b, "nom").trim(), 80)); let Some(u) = nb("utilise") else { return fail(422, "QUOTA_VALUE_REQUIRED") }; if outil.is_empty() || nom.is_empty() { return fail(422, "QUOTA_NAME_REQUIRED"); }
        let v = json!({"id": random_hex(6), "outil": outil, "nature": if b["estimation"] == true { "ESTIMATION" } else { "SAISIE" }, "at": now(), "source": "Noté par vous dans Obsidia", "fenetres": [{"nom": nom, "utilise": u, "limite": nb("limite"), "unite": cut(s(b, "unite").trim(), 20), "reset": nb("reset")}]}); l.push(v.clone()); Self::ecrire(&self.saisies, &l)?; Ok(v)
    }

    /// Dernier contrôle avant tout envoi. Un fichier protégé refuse le relais ; un secret reconnu dans le texte est masqué et compté.
    pub fn controler(b: &Value) -> Res<Value> {
        let t = s(b, "texte"); if t.trim().is_empty() { return fail(422, "RELAY_TEXT_REQUIRED"); } if t.chars().count() > 24_000 { return fail(413, "RELAY_TEXT_TOO_LONG"); }
        for p in b["fichiers"].as_array().into_iter().flatten().chain(b["resultats"].as_array().into_iter().flatten()).filter_map(Value::as_str) { if protected(Path::new(p)) { return fail(403, "PATH_PROTECTED"); } let r = resolve(p)?; if !r.is_file() { return fail(422, "RELAY_FILES_ONLY"); } }
        let net = redact(t); let n = |x: &str| x.matches("[secret masqué]").count() + x.matches("[masqué]").count(); Ok(json!({"texte": net, "masques": n(&net)}))
    }
    /// Un relais part d'un geste, va vers une seule destination et laisse une trace. Il n'en déclenche jamais un autre.
    pub fn relayer(&self, terms: &Arc<Manager>, b: &Value) -> Res<Value> {
        let c = Self::controler(b)?; let vers = s(&b["vers"], "outil"); let texte = s(&c, "texte"); let _g = self.une.lock();
        let session = match vers { "copie" => Value::Null, "" => return fail(422, "RELAY_TARGET_REQUIRED"), o => { if b["accord"] != true { return fail(409, "RELAY_NOT_CONFIRMED"); } if !terms.kinds().iter().any(|k| k.id == o && k.agent && k.id != "ollama") { return fail(422, "RELAY_TARGET_UNKNOWN"); } terms.create(&json!({"kind": o, "cwd": b["dossier"], "title": cut(&format!("Relais · {}", s(&b["de"], "nom")), 80), "prompt": texte, "project_id": b["projet"]}))? } };
        let l = |k: &str| b[k].as_array().into_iter().flatten().filter_map(Value::as_str).take(60).map(|x| cut(x, 600)).collect::<Vec<_>>();
        let r = json!({"id": random_hex(6), "at": now(), "de": {"cle": cut(s(&b["de"], "cle"), 200), "nom": cut(s(&b["de"], "nom"), 160), "outil": cut(s(&b["de"], "outil"), 40), "id": cut(s(&b["de"], "id"), 90)}, "vers": {"outil": vers, "session": session["id"]}, "espace": cut(s(b, "espace"), 160), "dossier": cut(s(b, "dossier"), 600), "consigne": cut(&redact(s(b, "consigne")), 1000), "fichiers": l("fichiers"), "resultats": l("resultats"), "commits": l("commits"), "reponse_jointe": b["reponse_jointe"] == true, "longueur": texte.chars().count(), "masques": c["masques"]});
        let mut v = Self::liste(&self.relais); v.insert(0, r.clone()); v.truncate(500); Self::ecrire(&self.relais, &v)?; Ok(json!({"relais": r, "texte": texte, "session": session}))
    }
    pub fn relais(&self) -> Value { json!({"items": Self::liste(&self.relais)}) }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn lieu() -> PathBuf { let d = std::env::temp_dir().join(format!("obsidia-assist-{}", random_hex(6))); fs::create_dir_all(&d).unwrap(); d }
    #[test]
    fn limite_codex_datee_et_absence_dite() {
        let d = lieu(); let p = d.join("a.jsonl"); fs::write(&p, "{\"timestamp\":\"2026-12-23T01:25:07.000Z\",\"type\":\"event_msg\",\"payload\":{\"type\":\"token_count\",\"rate_limits\":{\"primary\":{\"used_percent\":37.0,\"window_minutes\":300,\"resets_at\":1797994238}}}}\n{\"timestamp\":\"2026-12-23T01:26:07.000Z\",\"payload\":{\"rate_limits\":null}}\n").unwrap();
        let q = quota_codex(&[json!({"tool": "codex", "path": p, "updated_at": 5.0})]); assert_eq!(q["nature"], "FOURNISSEUR"); assert_eq!(q["fenetres"][0]["utilise"], 37.0); assert!(q["at"].as_f64().unwrap() > 1.7e9);
        assert_eq!(quota_codex(&[])["nature"], "INDISPONIBLE"); let _ = fs::remove_dir_all(d);
    }
    #[test]
    fn service_local_absent_ou_present() {
        let d = lieu(); let m = d.join("manifests").join("registry.ollama.ai").join("library").join("petit"); fs::create_dir_all(&m).unwrap(); fs::write(m.join("1b"), "{\"layers\":[{\"size\":10},{\"size\":5}]}").unwrap();
        let v = locaux(1, &d); assert_eq!(v["service"], false); assert!(v["charges"].is_null()); assert_eq!(v["modeles"][0]["nom"], "petit:1b"); assert_eq!(v["modeles"][0]["taille"], 15); assert_eq!(v["modeles"][0]["source"], "DISQUE");
        let l = std::net::TcpListener::bind("127.0.0.1:0").unwrap(); let port = l.local_addr().unwrap().port(); std::thread::spawn(move || for c in l.incoming().take(3).flatten() { let mut c = c; let mut b = [0u8; 300]; let n = c.read(&mut b).unwrap_or(0); let q = String::from_utf8_lossy(&b[..n]).into_owned(); let r = if q.contains("version") { "{\"version\":\"9\"}" } else if q.contains("tags") { "{\"models\":[{\"name\":\"a:1\",\"size\":3,\"details\":{\"family\":\"f\"}}]}" } else { "{\"models\":[]}" }; let _ = c.write_all(format!("HTTP/1.0 200 OK\r\n\r\n{r}").as_bytes()); });
        let v = locaux(port, &d); assert_eq!(v["service"], true); assert_eq!(v["modeles"][0]["source"], "SERVICE"); assert_eq!(v["charges"], json!([])); let _ = fs::remove_dir_all(d);
    }
    #[test]
    fn relais_masque_refuse_et_garde_la_trace() {
        let d = lieu(); let a = Assistants::new(&d); fs::write(d.join("note.md"), "x").unwrap(); fs::write(d.join(".env"), "x").unwrap(); let faux = format!("ghp_{}", "a1B2".repeat(9));
        let c = Assistants::controler(&json!({"texte": format!("jeton {faux}"), "fichiers": [d.join("note.md")]})).unwrap(); assert!(!s(&c, "texte").contains(&faux)); assert!(c["masques"].as_u64().unwrap() >= 1);
        assert_eq!(Assistants::controler(&json!({"texte": "x", "fichiers": [d.join(".env")]})).unwrap_err().1, "PATH_PROTECTED"); assert_eq!(Assistants::controler(&json!({"texte": "x", "fichiers": [d]})).unwrap_err().1, "RELAY_FILES_ONLY");
        let q = a.saisir(&json!({"outil": "claude", "nom": "Semaine", "utilise": 40, "limite": 100, "unite": "%"})).unwrap(); assert_eq!(q["nature"], "SAISIE"); assert_eq!(a.quotas(&[])["items"].as_array().unwrap().len(), 7); a.saisir(&json!({"retirer": q["id"]})).unwrap(); assert_eq!(a.quotas(&[])["items"].as_array().unwrap().len(), 6); assert!(a.saisir(&json!({"outil": "claude", "nom": "x"})).is_err()); let _ = fs::remove_dir_all(d);
    }
}
