"""Recherche locale dans les documents d'Obsidia (corpus), sans dépendance ni réseau.

Sert au guide : les extraits retrouvés (avec leur source) sont donnés au modèle local, qui doit les citer.
Exclus par construction : `imports/` (sources du noyau), `node_modules`, `.git`, `dist`, captures, secrets apparents.
"""
from __future__ import annotations

import math
import re
import unicodedata
from pathlib import Path
from typing import Any

CONSOLE_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[5]
EXCLUDED_DIRS = {"imports", "node_modules", ".git", "dist", "__pycache__", "evidence", "screenshots", "candidate"}
MAX_FILE_BYTES = 400_000
CHUNK_CHARS = 900
STOPWORDS = set("""les des une que qui pour par dans sur avec sans est sont pas plus ces cette son ses leur leurs aux the and
est-ce comment quoi quel quelle quels quelles faut fait faire peut peux veux veut cela celui celle elle ils elles nous vous mon ma mes
ton ta tes tout tous toute toutes etre avoir ete ont aussi mais donc car ainsi alors lors puis encore deja""".split())
SECRET_PATTERN = re.compile(r"github_pat_|ghp_[A-Za-z0-9]{20}|BEGIN (RSA |EC )?PRIVATE KEY|sk-[A-Za-z0-9]{20}|AIza[0-9A-Za-z_-]{30}")

# Racines indexées : (dossier, récursif). Surchargeable pour les tests.
ROOTS: list[tuple[Path, bool]] = [
    (REPO_ROOT, False),
    (REPO_ROOT / "P1_CONSOLIDATION", True),
    (REPO_ROOT / "docs", True),
    (CONSOLE_ROOT / "reference", True),
    (CONSOLE_ROOT / "docs", True),
]

# Sources externes (copies locales d'autres dépôts, import GitHub, livre blanc…), déclarées hors du dépôt Git :
#   C:\\Users\\<vous>\\ObsidiaCorpus\\sources.json = [{"label": "universal-world-graph", "path": "C:/…", "code": true}]
EXTERNAL_CONFIG = Path.home() / "ObsidiaCorpus" / "sources.json"
EXTERNAL_DIR = Path.home() / "ObsidiaCorpus"
DOC_EXT = {".md", ".txt", ".rst"}
CODE_EXT = {".py", ".ts", ".tsx", ".js", ".jsx", ".cjs", ".mjs", ".ps1", ".sh", ".html"}
CODE_EXCLUDED_DIRS = {".venv", "venv", "site-packages", "artifacts", "build", "coverage", ".pytest_cache", ".mypy_cache"}
_external: list[dict[str, Any]] = []

_cache: dict[str, Any] = {"fingerprint": None, "chunks": [], "df": {}, "avg": 0.0}


def _tokens(text: str) -> list[str]:
    plain = unicodedata.normalize("NFD", text.lower())
    plain = "".join(c for c in plain if unicodedata.category(c) != "Mn")
    return [t for t in re.findall(r"[a-z0-9_]{3,}", plain) if t not in STOPWORDS]


def _load_external() -> list[dict[str, Any]]:
    """Sources externes déclarées. Liste vide si le fichier n'existe pas ou est illisible."""
    import json
    try:
        raw = json.loads(EXTERNAL_CONFIG.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    out = []
    for item in raw if isinstance(raw, list) else []:
        if isinstance(item, dict) and isinstance(item.get("path"), str) and isinstance(item.get("label"), str):
            root = Path(item["path"])
            if root.is_dir():
                out.append({"label": item["label"][:80], "root": root.resolve(), "code": bool(item.get("code"))})
    return out


_ext_cache: dict[str, Any] = {"at": 0.0, "files": []}


def _external_files() -> list[tuple[Path, str]]:
    """(fichier, libellé de source) pour chaque source externe ; le code n'est lu que si la source le demande.
    Les dossiers exclus sont élagués dès le parcours ; la liste est gardée 30 s en mémoire."""
    import os
    import time
    if time.monotonic() - _ext_cache["at"] < 30 and _ext_cache["files"] is not None and _ext_cache.get("sig") == id(_external):
        return _ext_cache["files"]
    found: list[tuple[Path, str]] = []
    for src in _external or _load_external():
        wanted = DOC_EXT | (CODE_EXT if src["code"] else set())
        for folder, dirnames, filenames in os.walk(src["root"]):
            dirnames[:] = [d for d in dirnames if d not in EXCLUDED_DIRS and d not in CODE_EXCLUDED_DIRS and not d.startswith(".")]
            for name in filenames:
                path = Path(folder) / name
                if path.suffix.lower() not in wanted:
                    continue
                try:
                    if path.stat().st_size > MAX_FILE_BYTES:
                        continue
                except OSError:
                    continue
                found.append((path.resolve(), src["label"]))
    _ext_cache.update(at=time.monotonic(), files=found, sig=id(_external))
    return found


def _files() -> list[Path]:
    seen: dict[Path, None] = {}
    for root, recursive in ROOTS:
        if not root.is_dir():
            continue
        for path in (root.rglob("*.md") if recursive else root.glob("*.md")):
            if any(part in EXCLUDED_DIRS for part in path.relative_to(root).parts[:-1]):
                continue
            try:
                if path.stat().st_size <= MAX_FILE_BYTES:
                    seen[path.resolve()] = None
            except OSError:
                continue
    return sorted(seen)


def _fingerprint(files: list[Path]) -> tuple:
    out = []
    for f in files:
        try:
            st = f.stat()
            out.append((str(f), st.st_size, int(st.st_mtime)))
        except OSError:
            continue
    return tuple(out)


def _relative(path: Path) -> str:
    for base in (REPO_ROOT, CONSOLE_ROOT):
        try:
            return path.relative_to(base.resolve()).as_posix()
        except ValueError:
            continue
    return path.name


_DEF = re.compile(r"^(?:async\s+def|def|class)\s+(\w+)|^(?:export\s+)?(?:async\s+)?function\s+(\w+)|^function\s+(\w+)")


def _push(out: list[dict[str, Any]], rel: str, heading: str, body: str) -> None:
    body = body.strip()
    while body:
        piece, body = body[:CHUNK_CHARS], body[CHUNK_CHARS:]
        if body:  # coupe sur la fin de phrase ou de ligne la plus proche
            cut = max(piece.rfind("\n"), piece.rfind(". "))
            if cut > CHUNK_CHARS // 2:
                body, piece = piece[cut + 1:] + body, piece[:cut + 1]
        piece = piece.strip()
        if len(piece) >= 40 and not SECRET_PATTERN.search(piece):
            out.append({"path": rel, "heading": heading, "text": piece})
        body = body.strip()


def _chunks_of(path: Path, rel: str | None = None) -> list[dict[str, Any]]:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    rel = rel or _relative(path)
    out: list[dict[str, Any]] = []
    if path.suffix.lower() in CODE_EXT:
        # code : un passage par fonction ou classe (le nom sert de titre), le reste sous le nom du fichier
        heading, buf = path.name, []
        for line in text.splitlines():
            m = _DEF.match(line)
            if m:
                _push(out, rel, heading, "\n".join(buf))
                heading, buf = f"{path.name} › {next(g for g in m.groups() if g)}", []
            buf.append(line)
        _push(out, rel, heading, "\n".join(buf))
        return out
    heading = path.stem
    buf = []
    for line in text.splitlines():
        if line.startswith("#"):
            _push(out, rel, heading, "\n".join(buf))
            buf = []
            heading = line.lstrip("#").strip() or heading
        else:
            buf.append(line)
    _push(out, rel, heading, "\n".join(buf))
    return out


def _build() -> None:
    files = _files()
    external = _external_files()
    fingerprint = _fingerprint(files + [p for p, _ in external])
    if fingerprint == _cache["fingerprint"]:
        return
    chunks: list[dict[str, Any]] = []
    for f in files:
        chunks.extend(_chunks_of(f))
    roots = {src["label"]: src["root"] for src in (_external or _load_external())}
    for f, label in external:
        chunks.extend(_chunks_of(f, f"{label}/{f.relative_to(roots[label]).as_posix()}"))
    df: dict[str, int] = {}
    for c in chunks:
        # le titre compte double : il décrit le sujet du passage
        terms = _tokens(c["text"]) + _tokens(c["heading"]) * 2 + _tokens(c["path"])
        c["tf"] = {}
        for t in terms:
            c["tf"][t] = c["tf"].get(t, 0) + 1
        c["len"] = len(terms) or 1
        for t in c["tf"]:
            df[t] = df.get(t, 0) + 1
    _cache.update(fingerprint=fingerprint, chunks=chunks, df=df, avg=(sum(c["len"] for c in chunks) / len(chunks)) if chunks else 0.0)


def search(query: str, k: int = 4, max_per_file: int = 2) -> list[dict[str, Any]]:
    """Meilleurs extraits (BM25) pour la question, avec leur source. Liste vide si rien de pertinent."""
    _build()
    chunks, df, n = _cache["chunks"], _cache["df"], len(_cache["chunks"])
    terms = list(dict.fromkeys(_tokens(query)))
    if not terms or n == 0:
        return []
    scored: list[tuple[float, dict[str, Any]]] = []
    for c in chunks:
        score = 0.0
        for t in terms:
            f = c["tf"].get(t, 0)
            if not f:
                continue
            idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
            score += idf * (f * 2.5) / (f + 1.5 * (0.25 + 0.75 * c["len"] / _cache["avg"]))
        if score > 0:
            scored.append((score, c))
    scored.sort(key=lambda x: -x[0])
    results: list[dict[str, Any]] = []
    per_file: dict[str, int] = {}
    for score, c in scored:
        if per_file.get(c["path"], 0) >= max_per_file:
            continue
        per_file[c["path"]] = per_file.get(c["path"], 0) + 1
        results.append({"n": len(results) + 1, "path": c["path"], "heading": c["heading"], "excerpt": c["text"][:700], "score": round(score, 2)})
        if len(results) >= k:
            break
    return results


def corpus_stats() -> dict[str, Any]:
    _build()
    return {"documents": len({c["path"] for c in _cache["chunks"]}), "passages": len(_cache["chunks"])}
