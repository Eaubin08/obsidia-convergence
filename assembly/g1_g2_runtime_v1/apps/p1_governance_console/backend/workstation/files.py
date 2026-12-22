"""Explorateur du patrimoine de fichiers. Lecture, prévisualisation et ouverture seulement : aucune écriture ni suppression."""
from __future__ import annotations

import fnmatch
import mimetypes
import os
import time
from pathlib import Path
from typing import Any

PROTECTED_DIRS = {".ssh", ".gnupg", ".aws", ".azure", ".kube", ".openjarvis", "$recycle.bin", "system volume information"}
PROTECTED_FILES = ("*.pem", "*.key", "*.pfx", "*.p12", "*.kdbx", "id_rsa*", "id_ed25519*", ".env", ".env.*", "*secrets_vault*", ".credentials.json", "oauth_creds.json", "auth.json", "credentials*",
                   "client_secret*", "founder_access*", "login data*", "cookies*", "key4.db", "logins.json", ".git-credentials", ".netrc", "_netrc", ".npmrc", ".pypirc", "hosts.yml")
SKIP = {"node_modules", ".git", "__pycache__", ".venv", "venv", "appdata", "$recycle.bin", ".cache"}
IMAGES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".ico", ".svg"}
VIDEOS = {".mp4", ".webm", ".mkv", ".mov", ".avi", ".m4v"}
AUDIO = {".mp3", ".wav", ".ogg", ".flac", ".m4a", ".aac", ".opus"}
ARCHIVES = {".zip", ".7z", ".rar", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".bundle", ".iso"}
DOCS = {".pdf", ".docx", ".doc", ".odt", ".xlsx", ".xls", ".ods", ".pptx", ".ppt", ".odp", ".md", ".txt", ".csv", ".rtf"}
RAW_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp", ".bmp": "image/bmp", ".ico": "image/x-icon", ".svg": "image/svg+xml", ".pdf": "application/pdf",
             ".mp4": "video/mp4", ".webm": "video/webm", ".m4v": "video/mp4", ".mov": "video/quicktime", ".mp3": "audio/mpeg", ".wav": "audio/wav", ".ogg": "audio/ogg", ".flac": "audio/flac", ".m4a": "audio/mp4", ".opus": "audio/ogg"}
NOT_OPENED = {".exe", ".bat", ".cmd", ".com", ".ps1", ".psm1", ".vbs", ".vbe", ".js", ".jse", ".wsf", ".wsh", ".msi", ".msp", ".scr", ".pif", ".lnk", ".url", ".reg", ".hta", ".jar", ".cpl", ".py", ".pyw", ".appref-ms", ".application", ".msc", ".chm"}


class FileError(Exception):
    def __init__(self, reason: str, status: int = 422):
        super().__init__(reason)
        self.reason, self.status = reason, status


def kind_of(ext: str) -> str:
    for kind, group in (("image", IMAGES), ("video", VIDEOS), ("audio", AUDIO), ("archive", ARCHIVES), ("document", DOCS)):
        if ext in group:
            return kind
    return "file"


def protected(path: Path) -> bool:
    if any(part.lower() in PROTECTED_DIRS for part in path.parts):
        return True
    name = path.name.lower()
    return any(fnmatch.fnmatch(name, pat) for pat in PROTECTED_FILES) and name != ".env.example"


def resolve(raw: str) -> Path:
    if not raw or "\x00" in raw or raw.startswith(("\\\\?\\", "\\\\.\\", "//?/", "//./")):
        raise FileError("PATH_INVALID")
    p = Path(raw)
    if not p.is_absolute() or ":" in str(p)[2:]:
        raise FileError("PATH_INVALID")
    try:
        r = p.resolve(strict=True)
    except OSError as exc:
        raise FileError("PATH_NOT_FOUND", 404) from exc
    if protected(r) or protected(p):
        raise FileError("PATH_PROTECTED", 403)
    return r


def known_folders() -> list[dict[str, Any]]:
    from win32com.shell import shell, shellcon
    wanted = [("personnel", "Dossier personnel", shellcon.FOLDERID_Profile), ("bureau", "Bureau", shellcon.FOLDERID_Desktop), ("documents", "Documents", shellcon.FOLDERID_Documents), ("telechargements", "Téléchargements", shellcon.FOLDERID_Downloads),
              ("images", "Images", shellcon.FOLDERID_Pictures), ("videos", "Vidéos", shellcon.FOLDERID_Videos), ("musique", "Musique et audio", shellcon.FOLDERID_Music)]
    out = []
    for key, label, fid in wanted:
        try:
            path = shell.SHGetKnownFolderPath(fid, 0, None)
            out.append({"key": key, "label": label, "path": path, "exists": Path(path).is_dir()})
        except Exception:  # noqa: BLE001 - dossier non déclaré par Windows
            out.append({"key": key, "label": label, "path": "", "exists": False})
    return out


def _entry(e: os.DirEntry | Path) -> dict[str, Any] | None:
    try:
        st = e.stat(follow_symlinks=False) if isinstance(e, os.DirEntry) else e.stat()
        is_dir = e.is_dir()
    except OSError:
        return None
    p = Path(e.path) if isinstance(e, os.DirEntry) else e
    ext = "" if is_dir else p.suffix.lower()
    attrs = getattr(st, "st_file_attributes", 0)
    return {"name": p.name or str(p), "path": str(p), "dir": is_dir, "ext": ext, "kind": "dir" if is_dir else kind_of(ext), "size": None if is_dir else st.st_size, "modified_at": st.st_mtime, "hidden": bool(attrs & 2) or p.name.startswith("."), "protected": protected(p),
            "git": is_dir and (p / ".git").exists() if not protected(p) else False}


def listing(raw: str) -> dict[str, Any]:
    p = resolve(raw)
    if not p.is_dir():
        raise FileError("NOT_A_FOLDER")
    try:
        with os.scandir(p) as it:
            rows = [x for e in it if (x := _entry(e))]
    except PermissionError as exc:
        raise FileError("ACCESS_REFUSED_BY_WINDOWS", 403) from exc
    rows.sort(key=lambda r: (not r["dir"], r["name"].lower()))
    return {"path": str(p), "parent": str(p.parent) if p.parent != p else None, "total": len(rows), "items": rows[:5000]}


def info(raw: str) -> dict[str, Any]:
    p = resolve(raw)
    e = _entry(p)
    if not e:
        raise FileError("PATH_NOT_FOUND", 404)
    e.update(created_at=p.stat().st_birthtime if hasattr(p.stat(), "st_birthtime") else None, mime=mimetypes.guess_type(p.name)[0] or "", raw=p.suffix.lower() in RAW_TYPES, openable=p.is_dir() or p.suffix.lower() not in NOT_OPENED)
    return e


def text(raw: str, limit: int = 400_000) -> dict[str, Any]:
    p = resolve(raw)
    if not p.is_file():
        raise FileError("NOT_A_FILE")
    with p.open("rb") as fh:
        data = fh.read(limit)
    if b"\x00" in data[:8000]:
        raise FileError("PREVIEW_NOT_AVAILABLE_FOR_BINARY", 415)
    from .agents import redact
    return {"path": str(p), "text": redact(data.decode("utf-8", "replace")), "truncated": p.stat().st_size > limit, "size": p.stat().st_size}


def raw_file(raw: str) -> tuple[Path, str]:
    p = resolve(raw)
    mime = RAW_TYPES.get(p.suffix.lower())
    if not p.is_file() or not mime:
        raise FileError("PREVIEW_NOT_AVAILABLE", 415)
    return p, mime


def search(root: str, query: str, kind: str = "", seconds: float = 5, limit: int = 300) -> dict[str, Any]:
    base = resolve(root)
    q = query.strip().lower()
    end, out, seen, complete = time.time() + seconds, [], 0, True
    stack = [base]
    while stack:
        if time.time() > end or len(out) >= limit:
            complete = False
            break
        folder = stack.pop(0)
        try:
            with os.scandir(folder) as it:
                for e in it:
                    seen += 1
                    try:
                        is_dir = e.is_dir(follow_symlinks=False)
                        if is_dir and e.name.lower() not in SKIP and not e.is_junction() and not protected(Path(e.path)):
                            stack.append(Path(e.path))
                    except OSError:
                        continue
                    ext = os.path.splitext(e.name)[1].lower()
                    if (not q or q in e.name.lower()) and (not kind or (not is_dir and kind_of(ext) == kind)) and (q or kind):
                        if (row := _entry(e)):
                            out.append(row)
        except OSError:
            continue
    return {"root": str(base), "items": out[:limit], "examined": seen, "complete": complete}


def open_with_system(raw: str, reveal: bool = False) -> None:
    p = resolve(raw)
    if reveal:
        import subprocess
        subprocess.Popen(["explorer", "/select,", str(p)])
        return
    if p.is_file() and p.suffix.lower() in NOT_OPENED:
        raise FileError("EXECUTABLE_NOT_OPENED_FROM_HERE", 403)
    os.startfile(str(p))  # noqa: S606 - ouverture demandée par la personne, dans l'application associée
