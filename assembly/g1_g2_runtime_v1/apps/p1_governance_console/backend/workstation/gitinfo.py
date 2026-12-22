"""Git en lecture seule. Aucun verrou, aucune récupération distante, aucune écriture."""
from __future__ import annotations

import os
import re
import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from .machine import run

ENV = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0", LC_ALL="C.UTF-8")
SHA = re.compile(r"[0-9a-fA-F]{4,64}\Z")


def git(cwd: str | Path, *args: str, timeout: float = 15) -> str | None:
    # core.fsmonitor et les pilotes de diff d'un dépôt pourraient lancer un programme : ils sont neutralisés.
    code, out, _ = run(["git", "-c", "core.fsmonitor=false", "-c", "core.quotepath=false", *args], timeout, str(cwd), ENV)
    return out if code == 0 else None


def repo_of(path: str | Path) -> Path | None:
    p = Path(path)
    for c in (p, *p.parents):
        if (c / ".git").exists():
            return c
    return None


def common_dir(root: Path) -> str:
    g = root / ".git"
    try:
        if g.is_file():
            target = Path(g.read_text(encoding="utf-8").split(":", 1)[1].strip())
            target = target if target.is_absolute() else (root / target)
            c = target / "commondir"
            return os.path.normcase(str((target / c.read_text(encoding="utf-8").strip()).resolve())) if c.exists() else os.path.normcase(str(target.resolve()))
        return os.path.normcase(str(g.resolve()))
    except (OSError, IndexError):
        return os.path.normcase(str(g))


def clean_url(url: str) -> str:
    return re.sub(r"(\w+://)[^/@]*@", r"\1", url)


def summary(root: Path) -> dict[str, Any]:
    status = git(root, "status", "--porcelain=v2", "--branch", "--untracked-files=normal", timeout=20)
    out: dict[str, Any] = {"path": str(root), "name": root.name, "worktree": (root / ".git").is_file(), "common": common_dir(root), "observable": status is not None, "branch": "", "head": "", "ahead": None, "behind": None, "changes": None}
    if status is None:
        return out
    changes = 0
    for line in status.splitlines():
        if line.startswith("# branch.head "):
            out["branch"] = line[14:]
        elif line.startswith("# branch.oid "):
            out["head"] = line[13:]
        elif line.startswith("# branch.ab "):
            a, b = line[12:].split()
            out["ahead"], out["behind"] = int(a), -int(b)
        elif not line.startswith("#"):
            changes += 1
    out["changes"] = changes
    last = git(root, "log", "-1", "--format=%ct%x1f%s")
    if last and "\x1f" in last:
        t, s = last.strip().split("\x1f", 1)
        out.update(last_commit_at=int(t), last_commit=s)
    return out


_cache: dict[str, Any] = {"at": 0.0, "rows": [], "busy": False}
_lock = threading.Lock()


def discover(extra: list[str], max_age: float = 45) -> dict[str, Any]:
    """Dépôts réellement présents : dossier personnel, Bureau, Documents (deux niveaux) et dossiers des sessions observées."""
    with _lock:
        if time.time() - _cache["at"] < max_age or _cache["busy"]:
            return {"at": _cache["at"], "items": _cache["rows"], "refreshing": _cache["busy"]}
        _cache["busy"] = True

    def refresh() -> None:
        roots: dict[str, Path] = {}
        home = Path.home()
        for base in (home, home / "Desktop", home / "Documents"):
            try:
                kids = [Path(e.path) for e in os.scandir(base) if e.is_dir(follow_symlinks=False) and not e.is_junction() and e.name != "AppData"]
            except OSError:
                continue
            for k in kids:
                if (k / ".git").exists():
                    roots[os.path.normcase(str(k))] = k
        for raw in extra:
            try:
                if raw and Path(raw).is_dir() and (r := repo_of(raw)):
                    roots[os.path.normcase(str(r))] = r
            except OSError:
                continue
        with ThreadPoolExecutor(4) as pool:
            rows = list(pool.map(summary, roots.values()))
        rows.sort(key=lambda r: -(r.get("last_commit_at") or 0))
        with _lock:
            _cache.update(at=time.time(), rows=rows, busy=False)

    if not shutil.which("git"):
        _cache["busy"] = False
        return {"at": time.time(), "items": [], "unavailable": "GIT_NOT_INSTALLED"}
    threading.Thread(target=refresh, daemon=True).start()
    return {"at": _cache["at"], "items": _cache["rows"], "refreshing": True}


def known_root(path: str) -> Path:
    p = Path(path)
    if not p.is_absolute() or not (p / ".git").exists():
        raise ValueError("NOT_A_REPOSITORY")
    return p


def detail(root: Path) -> dict[str, Any]:
    fmt = "%(refname:short)%1f%(objectname:short)%1f%(committerdate:unix)%1f%(upstream:short)%1f%(HEAD)%1f%(contents:subject)"
    branches = []
    for line in (git(root, "for-each-ref", "--sort=-committerdate", "--count=200", f"--format={fmt}", "refs/heads", "refs/remotes") or "").splitlines():
        f = line.split("\x1f")
        if len(f) == 6:
            branches.append({"name": f[0], "sha": f[1], "at": int(f[2] or 0), "upstream": f[3], "current": f[4] == "*", "subject": f[5]})
    worktrees, item = [], {}
    for line in (git(root, "worktree", "list", "--porcelain") or "").splitlines() + [""]:
        if not line and item:
            worktrees.append(item)
            item = {}
        elif line:
            k, _, v = line.partition(" ")
            item["path" if k == "worktree" else k] = v or True
    remotes = {}
    for line in (git(root, "remote", "-v") or "").splitlines():
        parts = line.split()
        if len(parts) >= 2:
            remotes[parts[0]] = clean_url(parts[1])
    changes = []
    for line in (git(root, "status", "--porcelain=v1", "--untracked-files=normal", timeout=20) or "").splitlines()[:500]:
        changes.append({"code": line[:2], "path": line[3:].split(" -> ")[-1].strip('"')})
    return {**summary(root), "branches": branches, "worktrees": worktrees, "remotes": [{"name": k, "url": v} for k, v in remotes.items()], "status": changes, "commits": commits(root)}


def commits(root: Path, ref: str = "HEAD", limit: int = 60) -> list[dict[str, Any]]:
    out = []
    for line in (git(root, "log", f"-{limit}", "--format=%H%x1f%ct%x1f%an%x1f%s", "--end-of-options", ref) or "").splitlines():
        f = line.split("\x1f")
        if len(f) == 4:
            out.append({"sha": f[0], "at": int(f[1]), "author": f[2], "subject": f[3]})
    return out


def diff(root: Path, sha: str = "", path: str = "") -> dict[str, Any]:
    from .agents import redact
    from .files import protected
    if path and protected(Path(path)):
        raise ValueError("PATH_PROTECTED")
    common = ["--no-ext-diff", "--no-textconv", "--stat", "--patch", "--no-color", "-M"]
    if sha:
        if not SHA.match(sha):
            raise ValueError("COMMIT_INVALID")
        args = ["show", "--format=%H%n%an%n%cI%n%B", *common, sha]
    else:
        args = ["diff", *common, "HEAD"]
    out = git(root, *args, *(["--", path] if path else []), timeout=25)
    if out is None:
        return {"observable": False, "text": ""}
    return {"observable": True, "text": redact(out[:600_000]), "truncated": len(out) > 600_000}
