//! Explorateur natif : lecture, opérations ordinaires, corbeille, recherche annulable. Jamais d'écrasement ni de suppression définitive.
use crate::util::{fail, now, secs, Fail, Res};
use regex::Regex;
use serde_json::{json, Value};
use std::{collections::VecDeque, fs, io::{self, Read, Write}, os::windows::fs::MetadataExt, path::{Component, Path, PathBuf}, sync::{atomic::{AtomicBool, AtomicU64, Ordering}, Arc, LazyLock}, time::{Duration, Instant}};

const PROTECTED_DIRS: &[&str] = &[".ssh", ".gnupg", ".aws", ".azure", ".kube", ".openjarvis", "$recycle.bin", "system volume information"];
static PROTECTED: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"(?i)^(.*\.(pem|key|pfx|p12|kdbx)|id_(rsa|ed25519).*|\.env(\..*)?|.*secrets_vault.*|\.credentials\.json|oauth_creds\.json|auth\.json|credentials.*|client_secret.*|founder_access.*|login data.*|cookies.*|key4\.db|logins\.json|\.git-credentials|[._]netrc|\.npmrc|\.pypirc|hosts\.yml)$").unwrap());
const SKIP: &[&str] = &["node_modules", ".git", "__pycache__", ".venv", "venv", "appdata", "$recycle.bin", ".cache"];
const NOT_OPENED: &[&str] = &["exe", "bat", "cmd", "com", "ps1", "psm1", "vbs", "vbe", "js", "jse", "wsf", "wsh", "msi", "msp", "scr", "pif", "lnk", "url", "reg", "hta", "jar", "cpl", "py", "pyw", "appref-ms", "application", "msc", "chm"];

pub fn ext(p: &Path) -> String { p.extension().map(|e| e.to_string_lossy().to_lowercase()).unwrap_or_default() }
pub fn kind_of(e: &str) -> &'static str {
    match e {
        "png" | "jpg" | "jpeg" | "gif" | "webp" | "bmp" | "ico" | "svg" => "image",
        "mp4" | "webm" | "mkv" | "mov" | "avi" | "m4v" => "video",
        "mp3" | "wav" | "ogg" | "flac" | "m4a" | "aac" | "opus" => "audio",
        "zip" | "7z" | "rar" | "tar" | "gz" | "tgz" | "bz2" | "xz" | "bundle" | "iso" => "archive",
        "pdf" | "docx" | "doc" | "odt" | "xlsx" | "xls" | "ods" | "pptx" | "ppt" | "odp" | "md" | "txt" | "csv" | "rtf" => "document",
        _ => "file",
    }
}
pub fn raw_type(e: &str) -> Option<&'static str> {
    Some(match e { "png" => "image/png", "jpg" | "jpeg" => "image/jpeg", "gif" => "image/gif", "webp" => "image/webp", "bmp" => "image/bmp", "ico" => "image/x-icon", "svg" => "image/svg+xml", "pdf" => "application/pdf",
        "mp4" | "m4v" => "video/mp4", "webm" => "video/webm", "mov" => "video/quicktime", "mp3" => "audio/mpeg", "wav" => "audio/wav", "ogg" | "opus" => "audio/ogg", "flac" => "audio/flac", "m4a" => "audio/mp4", _ => return None })
}
pub fn protected(p: &Path) -> bool {
    p.components().any(|c| matches!(c, Component::Normal(n) if PROTECTED_DIRS.contains(&n.to_string_lossy().to_lowercase().as_str())))
        || p.file_name().is_some_and(|n| { let n = n.to_string_lossy(); PROTECTED.is_match(&n) && !n.eq_ignore_ascii_case(".env.example") })
}
fn lexical(raw: &str) -> Res<PathBuf> {
    let r = raw.replace('/', "\\");
    let p = PathBuf::from(&r);
    // Refuse chemins d'appareils, flux alternatifs et chemins relatifs.
    if raw.is_empty() || raw.contains('\0') || r.starts_with(r"\\?\") || r.starts_with(r"\\.\") || !p.is_absolute() || r.chars().skip(2).any(|c| c == ':') { return fail(422, "PATH_INVALID"); }
    Ok(p)
}
pub fn show(p: &Path) -> String { let t = dunce::simplified(p).to_string_lossy().into_owned(); t.strip_prefix(r"\\?\UNC\").map(|r| format!(r"\\{r}")).unwrap_or(t) }
/// Écriture Windows habituelle du même chemin, sans toucher au disque.
pub fn plain(p: &Path) -> PathBuf { p.components().collect() }
pub fn resolve(raw: &str) -> Res<PathBuf> {
    let p = lexical(raw)?;
    let r = fs::canonicalize(&p).map_err(|e| if e.kind() == io::ErrorKind::PermissionDenied { Fail(403, "ACCESS_REFUSED_BY_WINDOWS".into()) } else { Fail(404, "PATH_NOT_FOUND".into()) })?;
    let r = PathBuf::from(show(&r));
    if protected(&r) || protected(&p) { return fail(403, "PATH_PROTECTED"); }
    Ok(r)
}
fn refused(e: io::Error) -> Fail {
    match e.kind() { io::ErrorKind::PermissionDenied => Fail(403, "ACCESS_REFUSED_BY_WINDOWS".into()), io::ErrorKind::NotFound => Fail(404, "PATH_NOT_FOUND".into()), io::ErrorKind::AlreadyExists => Fail(409, "NAME_ALREADY_USED".into()), io::ErrorKind::StorageFull => Fail(507, "DISK_FULL".into()),
        _ => match e.raw_os_error() { Some(32 | 33) => Fail(409, "FILE_IN_USE".into()), _ => Fail(422, format!("FILE_OPERATION_FAILED: {}", e.kind())) } }
}

fn entry(p: &Path, m: &fs::Metadata, is_dir: bool) -> Value {
    let name = p.file_name().map(|n| n.to_string_lossy().into_owned()).unwrap_or_else(|| show(p));
    let e = if is_dir { String::new() } else { ext(p) };
    let prot = protected(p); let a = m.file_attributes();
    json!({"name": name, "path": show(p), "dir": is_dir, "ext": if e.is_empty() { String::new() } else { format!(".{e}") }, "kind": if is_dir { "dir" } else { kind_of(&e) }, "size": if is_dir { Value::Null } else { json!(m.len()) },
        "modified_at": m.modified().map(secs).unwrap_or(0.0), "hidden": a & 2 != 0 || name.starts_with('.'), "protected": prot, "git": is_dir && !prot && p.join(".git").exists()})
}
/// Tri naturel : « photo 2 » avant « photo 10 ».
fn natural(a: &str, b: &str) -> std::cmp::Ordering {
    let (mut x, mut y) = (a.chars().flat_map(char::to_lowercase).peekable(), b.chars().flat_map(char::to_lowercase).peekable());
    loop {
        match (x.peek().copied(), y.peek().copied()) {
            (None, None) => return a.cmp(b), (None, _) => return std::cmp::Ordering::Less, (_, None) => return std::cmp::Ordering::Greater,
            (Some(c), Some(d)) if c.is_ascii_digit() && d.is_ascii_digit() => {
                let take = |i: &mut dyn FnMut() -> Option<char>| { let mut n = String::new(); while let Some(c) = i() { n.push(c); } let t = n.trim_start_matches('0').to_string(); (t.len(), t) };
                let (m, n) = (take(&mut || x.next_if(char::is_ascii_digit)), take(&mut || y.next_if(char::is_ascii_digit)));
                if m != n { return m.cmp(&n); }
            }
            (Some(c), Some(d)) => { if c != d { return c.cmp(&d); } x.next(); y.next(); }
        }
    }
}
pub fn listing(raw: &str) -> Res<Value> {
    let p = resolve(raw)?;
    if !p.is_dir() { return fail(422, "NOT_A_FOLDER"); }
    // DirEntry::metadata ne rouvre pas chaque fichier sous Windows : c'est ce qui rend les grands dossiers rapides.
    let mut rows: Vec<(bool, String, Value)> = fs::read_dir(&p).map_err(refused)?.flatten().filter_map(|e| {
        let mut m = e.metadata().ok()?; let path = e.path(); let mut d = m.is_dir();
        // Une jonction garde ses propres attributs (« caché », date) ; un lien vers un fichier montre la taille de sa cible.
        let hidden = m.file_attributes() & 2 != 0; if m.file_type().is_symlink() { d = path.is_dir(); if !d { if let Ok(t) = fs::metadata(&path) { m = t; } } }
        let mut v = entry(&path, &m, d); if hidden { v["hidden"] = json!(true); } Some((d, e.file_name().to_string_lossy().into_owned(), v))
    }).collect();
    rows.sort_by(|a, b| b.0.cmp(&a.0).then_with(|| natural(&a.1, &b.1)));
    let total = rows.len();
    Ok(json!({"path": show(&p), "parent": p.parent().map(show), "total": total, "items": rows.into_iter().take(20_000).map(|r| r.2).collect::<Vec<_>>(), "repo": repo_of(&p).map(|r| show(&r))}))
}
pub fn repo_of(p: &Path) -> Option<PathBuf> { p.ancestors().find(|a| a.join(".git").exists()).map(Path::to_path_buf) }
pub fn info(raw: &str) -> Res<Value> {
    let p = resolve(raw)?; let m = fs::metadata(&p).map_err(refused)?; let mut v = entry(&p, &m, m.is_dir()); let e = ext(&p);
    v["created_at"] = json!(m.created().ok().map(secs)); v["accessed_at"] = json!(m.accessed().ok().map(secs)); v["readonly"] = json!(m.permissions().readonly()); v["raw"] = json!(raw_type(&e).is_some());
    v["openable"] = json!(m.is_dir() || !NOT_OPENED.contains(&e.as_str())); v["repo"] = json!(repo_of(&p).map(|r| show(&r))); v["derived"] = json!([]);
    if let Some((k, r)) = (!m.is_dir()).then(|| crate::dossier::nature(&p, &show(&p))).flatten() { v["nature"] = json!(k); v["raison"] = json!(r); }
    Ok(v)
}
pub fn text(raw: &str) -> Res<Value> {
    const LIMIT: u64 = 400_000;
    let p = resolve(raw)?; if !p.is_file() { return fail(422, "NOT_A_FILE"); }
    let f = fs::File::open(&p).map_err(refused)?; let size = f.metadata().map_err(refused)?.len(); let mut b = Vec::new(); f.take(LIMIT).read_to_end(&mut b).map_err(refused)?;
    let t = if b.starts_with(&[0xff, 0xfe]) { String::from_utf16_lossy(&b[2..].chunks_exact(2).map(|c| u16::from_le_bytes([c[0], c[1]])).collect::<Vec<_>>()) } else if b[..b.len().min(8000)].contains(&0) { return fail(415, "PREVIEW_NOT_AVAILABLE_FOR_BINARY"); } else { String::from_utf8_lossy(&b).into_owned() };
    Ok(json!({"path": show(&p), "text": crate::logs::redact(&t), "truncated": size > LIMIT, "size": size}))
}
pub fn raw_file(raw: &str) -> Res<(PathBuf, &'static str)> {
    let p = resolve(raw)?; match raw_type(&ext(&p)) { Some(m) if p.is_file() => Ok((p, m)), _ => fail(415, "PREVIEW_NOT_AVAILABLE") }
}
/// Miniature produite à la demande ; les images démesurées sont refusées plutôt que décodées en mémoire.
pub fn thumb(raw: &str) -> Res<Vec<u8>> {
    let (p, m) = raw_file(raw)?; if !m.starts_with("image/") || m == "image/svg+xml" { return fail(415, "PREVIEW_NOT_AVAILABLE"); }
    let bad = |_| Fail(415, "IMAGE_NOT_READABLE".into());
    let mut r = image::ImageReader::open(&p).map_err(refused)?.with_guessed_format().map_err(refused)?;
    let mut lim = image::Limits::default(); lim.max_alloc = Some(256 << 20); r.limits(lim);
    let mut d = r.into_decoder().map_err(bad)?;
    let o = image::ImageDecoder::orientation(&mut d).unwrap_or(image::metadata::Orientation::NoTransforms);
    let mut i = image::DynamicImage::from_decoder(d).map_err(bad)?.thumbnail(320, 320); i.apply_orientation(o);
    let mut out = io::Cursor::new(Vec::new());
    if i.color().has_alpha() { i.write_to(&mut out, image::ImageFormat::Png) } else { image::codecs::jpeg::JpegEncoder::new_with_quality(&mut out, 80).encode_image(&i.to_rgb8()) }.map_err(bad)?;
    Ok(out.into_inner())
}

/// Parcours en largeur, annulable, borné en temps et en nombre.
pub fn search(root: &str, query: &str, kind: &str, limit: usize, time: Duration, stop: &AtomicBool, mut found: impl FnMut(Value) -> bool) -> Res<Value> {
    let base = resolve(root)?; let q = query.trim().to_lowercase(); let end = Instant::now() + time;
    let mut queue = VecDeque::from([base.clone()]); let (mut seen, mut n, mut complete) = (0u64, 0usize, true);
    'all: while let Some(dir) = queue.pop_front() {
        if stop.load(Ordering::Relaxed) || Instant::now() > end { complete = false; break; }
        let Ok(rd) = fs::read_dir(&dir) else { continue };
        for e in rd.flatten() {
            seen += 1; let Ok(t) = e.file_type() else { continue }; let name = e.file_name().to_string_lossy().to_lowercase(); let is_dir = t.is_dir();
            if is_dir && !t.is_symlink() && !SKIP.contains(&name.as_str()) && !PROTECTED_DIRS.contains(&name.as_str()) { queue.push_back(e.path()); }
            if (!q.is_empty() || !kind.is_empty()) && name.contains(&q) && (kind.is_empty() || !is_dir && kind_of(&ext(Path::new(&name))) == kind) {
                if let Ok(m) = e.metadata() { n += 1; if !found(entry(&e.path(), &m, is_dir)) || n >= limit { complete = false; break 'all; } }
            }
        }
    }
    Ok(json!({"root": show(&base), "examined": seen, "complete": complete}))
}

// -- opérations ordinaires -------------------------------------------------------------------------------
fn valid_name(n: &str) -> Res<&str> {
    let n = n.trim_end_matches([' ', '.']); let stem = n.split('.').next().unwrap_or("").to_uppercase();
    let reserved = ["CON", "PRN", "AUX", "NUL"].contains(&stem.as_str()) || stem.len() == 4 && (stem.starts_with("COM") || stem.starts_with("LPT")) && stem.as_bytes()[3].is_ascii_digit();
    if n.is_empty() || n.chars().count() > 255 || reserved || n.chars().any(|c| c < ' ' || r#"<>:"/\|?*"#.contains(c)) { return fail(422, "NAME_INVALID"); }
    Ok(n)
}
/// Racines, dossiers de Windows et dossiers personnels eux-mêmes ne se déplacent ni ne se suppriment d'ici.
fn movable(p: &Path) -> Res<()> {
    let low = show(p).to_lowercase(); let var = |k: &str| std::env::var(k).unwrap_or_default().to_lowercase();
    if p.parent().is_none() || known().iter().any(|(_, _, k)| k.to_lowercase() == low) { return fail(403, "SYSTEM_FOLDER_NOT_MODIFIED_FROM_HERE"); }
    for root in ["SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramData"].map(var) { if !root.is_empty() && (low == root || low.starts_with(&format!("{root}\\"))) { return fail(403, "SYSTEM_FOLDER_NOT_MODIFIED_FROM_HERE"); } }
    let home = var("USERPROFILE"); if Path::new(&home).ancestors().any(|a| a.to_string_lossy() == low) { return fail(403, "SYSTEM_FOLDER_NOT_MODIFIED_FROM_HERE"); }
    Ok(())
}
fn target_dir(raw: &str) -> Res<PathBuf> { let d = resolve(raw)?; if d.is_dir() { Ok(d) } else { fail(422, "NOT_A_FOLDER") } }
/// Premier nom libre : « note.txt », « note (2).txt », …
fn free(dir: &Path, name: &str) -> PathBuf {
    let p = dir.join(name); if fs::symlink_metadata(&p).is_err() { return p; }
    let (stem, e) = match name.rfind('.') { Some(i) if i > 0 => name.split_at(i), _ => (name, "") };
    (2..).map(|i| dir.join(format!("{stem} ({i}){e}"))).find(|p| fs::symlink_metadata(p).is_err()).unwrap()
}
pub fn create(dir: &str, name: &str, folder: bool) -> Res<Value> {
    let p = target_dir(dir)?.join(valid_name(name)?); if protected(&p) { return fail(403, "PATH_PROTECTED"); }
    if folder { fs::create_dir(&p) } else { fs::OpenOptions::new().write(true).create_new(true).open(&p).map(|_| ()) }.map_err(refused)?;
    Ok(json!({"path": show(&p)}))
}
pub fn rename(raw: &str, name: &str) -> Res<Value> {
    let p = resolve(raw)?; movable(&p)?; let to = p.with_file_name(valid_name(name)?); if protected(&to) { return fail(403, "PATH_PROTECTED"); }
    // Changer seulement la casse vise le même fichier : c'est permis.
    if fs::symlink_metadata(&to).is_ok() && !show(&to).eq_ignore_ascii_case(&show(&p)) { return fail(409, "NAME_ALREADY_USED"); }
    fs::rename(&p, &to).map_err(refused)?; Ok(json!({"path": show(&to)}))
}

#[derive(Default)]
pub struct Job { pub done: AtomicU64, pub total: AtomicU64, pub stop: AtomicBool }
fn measure(p: &Path, job: &Job) { if let Ok(m) = fs::symlink_metadata(p) { if m.is_dir() { if let Ok(rd) = fs::read_dir(p) { rd.flatten().for_each(|e| measure(&e.path(), job)); } } else { job.total.fetch_add(m.len(), Ordering::Relaxed); } } }
fn has_protected(p: &Path) -> bool { protected(p) || p.is_dir() && !p.is_symlink() && fs::read_dir(p).is_ok_and(|rd| rd.flatten().any(|e| has_protected(&e.path()))) }
fn copy_tree(from: &Path, to: &Path, job: &Job) -> Res<()> {
    if job.stop.load(Ordering::Relaxed) { return fail(409, "CANCELLED"); }
    let m = fs::symlink_metadata(from).map_err(refused)?;
    if m.file_type().is_symlink() || m.file_attributes() & 0x400 != 0 && !m.is_file() { return fail(422, "LINKS_ARE_NOT_COPIED"); }
    if m.is_dir() { fs::create_dir(to).map_err(refused)?; for e in fs::read_dir(from).map_err(refused)? { let e = e.map_err(refused)?; copy_tree(&e.path(), &to.join(e.file_name()), job)?; } return Ok(()); }
    let (mut a, mut b) = (fs::File::open(from).map_err(refused)?, fs::OpenOptions::new().write(true).create_new(true).open(to).map_err(refused)?);
    let mut buf = vec![0u8; 1 << 18];
    loop {
        if job.stop.load(Ordering::Relaxed) { drop(b); let _ = fs::remove_file(to); return fail(409, "CANCELLED"); }
        let n = a.read(&mut buf).map_err(refused)?; if n == 0 { break; } b.write_all(&buf[..n]).map_err(refused)?; job.done.fetch_add(n as u64, Ordering::Relaxed);
    }
    let _ = b.set_modified(m.modified().unwrap_or(std::time::SystemTime::now())); Ok(())
}
/// Copie ou déplace vers un dossier. Un nom déjà pris donne un nouveau nom : rien n'est remplacé.
pub fn transfer(paths: &[String], dest: &str, moving: bool, job: &Arc<Job>) -> Res<Value> {
    let dir = target_dir(dest)?; let mut from = vec![];
    for raw in paths {
        let p = resolve(raw)?; if moving { movable(&p)?; }
        if p.is_dir() && dir.starts_with(&p) { return fail(422, "FOLDER_INTO_ITSELF"); }
        if !moving && has_protected(&p) { return fail(403, "CONTAINS_PROTECTED_FILES"); }
        from.push(p);
    }
    if !moving { from.iter().for_each(|p| measure(p, job)); }
    let mut out = vec![];
    for p in from {
        let name = p.file_name().ok_or(Fail(422, "PATH_INVALID".into()))?.to_string_lossy().into_owned();
        if moving && p.parent() == Some(dir.as_path()) { out.push(json!({"from": show(&p), "to": show(&p)})); continue; }
        let to = free(&dir, &name);
        if !moving { copy_tree(&p, &to, job)?; }
        else if let Err(e) = fs::rename(&p, &to) {
            if e.raw_os_error() != Some(17) { return Err(refused(e)); } // 17 : autre volume. Copie complète, puis original à la corbeille.
            if has_protected(&p) { return fail(403, "CONTAINS_PROTECTED_FILES"); }
            measure(&p, job); copy_tree(&p, &to, job)?; trash(&[show(&p)])?;
        }
        out.push(json!({"from": show(&p), "to": show(&to)}));
    }
    Ok(json!({"items": out}))
}
pub fn drive_type(p: &Path) -> &'static str {
    let t = show(p); if t.starts_with(r"\\") { return "remote"; }
    let root: Vec<u16> = format!("{}\\", &t[..2.min(t.len())]).encode_utf16().chain([0]).collect();
    match unsafe { windows_sys::Win32::Storage::FileSystem::GetDriveTypeW(root.as_ptr()) } { 2 => "removable", 3 => "fixed", 4 => "remote", 5 => "cdrom", 6 => "ramdisk", _ => "unknown" }
}
/// Toujours vers la corbeille. Là où Windows n'en a pas, l'opération est refusée au lieu de détruire.
pub fn trash(paths: &[String]) -> Res<Value> {
    let mut list = vec![]; for raw in paths { let p = resolve(raw)?; movable(&p)?; if drive_type(&p) != "fixed" { return fail(409, "TRASH_NOT_AVAILABLE_HERE"); } list.push(p); }
    for p in &list { trash::delete(p).map_err(|e| Fail(409, format!("TRASH_FAILED: {}", crate::util::cut(&e.to_string(), 160))))?; }
    Ok(json!({"trashed": list.len()}))
}
pub fn trash_list() -> Value {
    match trash::os_limited::list() {
        Ok(items) => { let mut v: Vec<_> = items.iter().map(|i| json!({"id": i.id.to_string_lossy(), "name": i.name.to_string_lossy(), "original": i.original_path().to_string_lossy(), "deleted_at": i.time_deleted, "size": trash::os_limited::metadata(i).ok().and_then(|m| match m.size { trash::TrashItemSize::Bytes(b) => Some(b), _ => None })})).collect();
            v.sort_by_key(|i| -i["deleted_at"].as_i64().unwrap_or(0)); json!({"observable": true, "total": v.len(), "items": v.into_iter().take(2000).collect::<Vec<_>>()}) }
        Err(_) => json!({"observable": false, "items": []}),
    }
}
pub fn restore(id: &str) -> Res<Value> {
    let i = trash::os_limited::list().map_err(|_| Fail(409, "TRASH_NOT_READABLE".into()))?.into_iter().find(|i| i.id.to_string_lossy() == id).ok_or(Fail(404, "PATH_NOT_FOUND".into()))?;
    let to = i.original_path(); if to.exists() { return fail(409, "NAME_ALREADY_USED"); }
    trash::os_limited::restore_all([i]).map_err(|_| Fail(409, "RESTORE_FAILED".into()))?; Ok(json!({"path": to.to_string_lossy()}))
}
pub fn open_native(raw: &str, reveal: bool) -> Res<()> {
    let p = resolve(raw)?;
    if !reveal && p.is_file() && NOT_OPENED.contains(&ext(&p).as_str()) { return fail(403, "EXECUTABLE_NOT_OPENED_FROM_HERE"); }
    use std::os::windows::process::CommandExt;
    if reveal { std::process::Command::new("explorer.exe").raw_arg(format!("/select,\"{}\"", show(&p))).spawn().map_err(refused)?; return Ok(()); }
    let w: Vec<u16> = show(&p).encode_utf16().chain([0]).collect(); let verb: Vec<u16> = "open\0".encode_utf16().collect();
    let r = unsafe { windows_sys::Win32::UI::Shell::ShellExecuteW(std::ptr::null_mut(), verb.as_ptr(), w.as_ptr(), std::ptr::null(), std::ptr::null(), 1) } as isize;
    if r > 32 { Ok(()) } else { fail(409, "NO_APPLICATION_FOR_THIS_TYPE") }
}

// -- emplacements ----------------------------------------------------------------------------------------
/// Dossiers déclarés par Windows (y compris redirigés, par exemple vers OneDrive).
pub fn known() -> Vec<(&'static str, &'static str, String)> {
    let k = winreg::RegKey::predef(winreg::enums::HKEY_CURRENT_USER).open_subkey(r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders").ok();
    let home = std::env::var("USERPROFILE").unwrap_or_default();
    let mut v = vec![("personnel", "Dossier personnel", home.clone())];
    for (id, label, name, dflt) in [("bureau", "Bureau", "Desktop", "Desktop"), ("documents", "Documents", "Personal", "Documents"), ("telechargements", "Téléchargements", "{374DE290-123F-4565-9164-39C4925E467B}", "Downloads"), ("images", "Images", "My Pictures", "Pictures"), ("videos", "Vidéos", "My Video", "Videos"), ("musique", "Musique et audio", "My Music", "Music")] {
        let raw: String = k.as_ref().and_then(|k| k.get_value(name).ok()).unwrap_or_else(|| format!("{home}\\{dflt}"));
        let mut p = raw.clone(); for (a, b) in [("%USERPROFILE%", home.clone()), ("%OneDrive%", std::env::var("OneDrive").unwrap_or_default())] { p = Regex::new(&format!("(?i){}", regex::escape(a))).unwrap().replace_all(&p, regex::NoExpand(&b)).into_owned(); }
        v.push((id, label, p));
    }
    v
}
pub fn disks() -> Vec<Value> {
    use windows_sys::Win32::Storage::FileSystem::*;
    let mask = unsafe { GetLogicalDrives() };
    (0..26).filter(|i| mask >> i & 1 == 1).map(|i| {
        let mount = format!("{}:\\", (b'A' + i as u8) as char); let kind = drive_type(Path::new(&mount)); let w: Vec<u16> = mount.encode_utf16().chain([0]).collect();
        let mut d = json!({"mount": mount, "fstype": "", "label": "", "kind": kind, "observable": false});
        if kind != "cdrom" { unsafe {
            let (mut free, mut total, mut all) = (0u64, 0u64, 0u64);
            if GetDiskFreeSpaceExW(w.as_ptr(), &mut free, &mut total, &mut all) != 0 && total > 0 {
                d["observable"] = json!(true); d["total"] = json!(total); d["free"] = json!(free); d["used"] = json!(total - free); d["percent"] = json!(((total - free) as f64 / total as f64 * 1000.0).round() / 10.0);
                let (mut n, mut f) = ([0u16; 261], [0u16; 261]);
                if GetVolumeInformationW(w.as_ptr(), n.as_mut_ptr(), 261, std::ptr::null_mut(), std::ptr::null_mut(), std::ptr::null_mut(), f.as_mut_ptr(), 261) != 0 { let t = |b: &[u16]| String::from_utf16_lossy(&b[..b.iter().position(|c| *c == 0).unwrap_or(0)]); d["label"] = json!(t(&n)); d["fstype"] = json!(t(&f)); }
            }
        } }
        d
    }).collect()
}
pub fn roots(places: &Value) -> Value {
    let f: Vec<_> = known().into_iter().map(|(k, l, p)| json!({"key": k, "label": l, "exists": Path::new(&p).is_dir(), "path": p})).collect();
    json!({"folders": f, "disks": disks(), "places": places.as_array().cloned().unwrap_or_default(), "at": now()})
}

#[cfg(test)]
mod tests {
    use super::*;
    fn lab(n: &str) -> PathBuf { let d = std::env::temp_dir().join(format!("obsidia-host-test-{n}-{}", crate::util::random_hex(4))); fs::create_dir_all(&d).unwrap(); PathBuf::from(show(&fs::canonicalize(&d).unwrap())) }
    fn err<T: std::fmt::Debug>(r: Res<T>) -> String { r.unwrap_err().1 }
    #[test]
    fn chemins_refuses_et_fichiers_proteges() {
        for raw in ["", "relatif.txt", r"\\?\C:\Windows", r"\\.\PhysicalDrive0", "C:\\a.txt:flux", "C:\\a\0b"] { assert_eq!(err(resolve(raw)), "PATH_INVALID", "{raw}"); }
        let d = lab("prot");
        for n in ["id_ed25519", ".env", "secrets_vault.json", ".credentials.json", "founder_access.local", "a.pem", "Cookies"] { fs::write(d.join(n), "VALEUR").unwrap(); let p = show(&d.join(n)); assert_eq!(err(text(&p)), "PATH_PROTECTED", "{n}"); assert_eq!(err(rename(&p, "x.txt")), "PATH_PROTECTED"); }
        fs::write(d.join(".env.example"), "x").unwrap(); assert!(text(&show(&d.join(".env.example"))).is_ok());
        assert_eq!(err(create(&show(&d), ".env", false)), "PATH_PROTECTED");
        assert_eq!(err(transfer(&[show(&d)], &show(&lab("dest")), false, &Default::default())), "CONTAINS_PROTECTED_FILES");
        fs::remove_dir_all(d).unwrap();
    }
    #[test]
    fn copier_deplacer_renommer_sans_jamais_ecraser() {
        let d = lab("ops"); let sub = d.join("b"); fs::create_dir(&sub).unwrap(); fs::write(d.join("n.txt"), "un").unwrap(); fs::write(sub.join("n.txt"), "deux").unwrap();
        let r = transfer(&[show(&d.join("n.txt"))], &show(&sub), false, &Default::default()).unwrap();
        assert!(r["items"][0]["to"].as_str().unwrap().ends_with("n (2).txt")); assert_eq!(fs::read_to_string(sub.join("n.txt")).unwrap(), "deux");
        transfer(&[show(&d.join("n.txt"))], &show(&sub), true, &Default::default()).unwrap(); assert!(!d.join("n.txt").exists() && sub.join("n (3).txt").exists());
        assert_eq!(err(rename(&show(&sub.join("n (3).txt")), "n.txt")), "NAME_ALREADY_USED"); assert!(rename(&show(&sub.join("n.txt")), "N.TXT").is_ok());
        assert_eq!(err(transfer(&[show(&d)], &show(&sub), true, &Default::default())), "FOLDER_INTO_ITSELF");
        for n in ["", "a/b", "a:b", "CON", "nul.txt", "COM1", ".."] { assert_eq!(err(create(&show(&d), n, true)), "NAME_INVALID", "{n}"); }
        fs::remove_dir_all(d).unwrap();
    }
    #[test]
    #[ignore = "passe par la vraie corbeille Windows"]
    fn corbeille_puis_restauration() {
        let d = lab("corbeille"); let p = d.join("à jeter.txt"); fs::write(&p, "contenu").unwrap(); trash(&[show(&p)]).unwrap(); assert!(!p.exists());
        let l = trash_list(); let i = l["items"].as_array().unwrap().iter().find(|i| i["original"].as_str().unwrap().eq_ignore_ascii_case(&show(&p))).unwrap().clone();
        restore(i["id"].as_str().unwrap()).unwrap(); assert_eq!(fs::read_to_string(&p).unwrap(), "contenu"); fs::remove_dir_all(d).unwrap();
    }
    /// N'interroge que la règle : aucune fonction de suppression ou de déplacement n'est appelée sur un dossier réel.
    #[test]
    fn dossiers_systeme_intouchables() {
        for p in [std::env::var("SystemRoot").unwrap(), std::env::var("USERPROFILE").unwrap(), "C:\\".into(), known()[2].2.clone()] { assert_eq!(err(movable(Path::new(&p))), "SYSTEM_FOLDER_NOT_MODIFIED_FROM_HERE", "{p}"); }
        assert!(movable(&std::env::temp_dir().join("exemple.txt")).is_ok());
    }
    #[test]
    fn tri_naturel_et_recherche_annulable() {
        let mut v = vec!["f10", "f2", "F1", "é", "a"]; v.sort_by(|a, b| natural(a, b)); assert_eq!(v, ["a", "F1", "f2", "f10", "é"]);
        let d = lab("cherche"); for i in 0..50 { fs::write(d.join(format!("x{i}.txt")), "").unwrap(); }
        let mut n = 0; let r = search(&show(&d), "X", "", 1000, Duration::from_secs(5), &AtomicBool::new(false), |_| { n += 1; true }).unwrap(); assert!(n == 50 && r["complete"] == true);
        assert_eq!(search(&show(&d), "x", "", 1000, Duration::from_secs(5), &AtomicBool::new(true), |_| true).unwrap()["complete"], false); fs::remove_dir_all(d).unwrap();
    }
}
