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

_cache: dict[str, Any] = {"fingerprint": None, "chunks": [], "df": {}, "avg": 0.0}


def _tokens(text: str) -> list[str]:
    plain = unicodedata.normalize("NFD", text.lower())
    plain = "".join(c for c in plain if unicodedata.category(c) != "Mn")
    return [t for t in re.findall(r"[a-z0-9_]{3,}", plain) if t not in STOPWORDS]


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


def _chunks_of(path: Path) -> list[dict[str, Any]]:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    rel = _relative(path)
    heading = path.stem
    buf: list[str] = []
    out: list[dict[str, Any]] = []

    def flush() -> None:
        body = "\n".join(buf).strip()
        buf.clear()
        while body:
            piece, body = body[:CHUNK_CHARS], body[CHUNK_CHARS:]
            if body:  # coupe sur la fin de phrase ou de ligne la plus proche
                cut = max(piece.rfind("\n"), piece.rfind(". "))
                if cut > CHUNK_CHARS // 2:
                    body, piece = piece[cut + 1:] + body, piece[:cut + 1]
            piece = piece.strip()
            if len(piece) >= 40 and not SECRET_PATTERN.search(piece):
                out.append({"path": rel, "heading": heading, "text": piece})

    for line in text.splitlines():
        if line.startswith("#"):
            flush()
            heading = line.lstrip("#").strip() or heading
        else:
            buf.append(line)
    flush()
    return out


def _build() -> None:
    files = _files()
    fingerprint = _fingerprint(files)
    if fingerprint == _cache["fingerprint"]:
        return
    chunks: list[dict[str, Any]] = []
    for f in files:
        chunks.extend(_chunks_of(f))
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
