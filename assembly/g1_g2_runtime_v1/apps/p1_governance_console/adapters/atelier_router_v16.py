"""Atelier : une phrase -> le bon outil (chantiers, gestes de laboratoire, outils d'Obsidia). Aucun geste n'est lancé ici : on reconnaît, on prépare, la personne confirme."""
from __future__ import annotations

import re
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any

STOP = {"pour", "dans", "avec", "les", "des", "une", "sur", "que", "qui", "quoi", "est", "mes", "mon", "ses", "chantier", "chantiers", "faire", "fait", "dois", "doit", "peux", "veux"}


def _plain(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")


def detect_lab(text: str, cap_dirs: list[str]) -> tuple[str, dict[str, str]] | None:
    m = re.search(r"\b(?:rejoue|rejouer|relance|relancer|refais|refaire|lance|lancer|v[ée]rifie|v[ée]rifier)\b[^.\n]*?\btests?\b[^.\n]*?\b(CAP-[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*)", text, re.IGNORECASE)
    if m:
        cap = m.group(1).upper()
        found = next((d for d in cap_dirs if d.upper().startswith(cap + "_")), None)
        return ("retest", {"capability_dir": found}) if found else None
    m = re.search(r"\bimport(?:e|er)\b[^.\n]*?\bd[ée]p[ôo]t\s+(Eaubin08/[A-Za-z0-9._-]+)", text, re.IGNORECASE)
    if m:
        repo = m.group(1)
        return "import_github", {"repo": repo, "label": _label(repo.split("/")[-1])}
    m = re.search(r"\bimport(?:e|er)\b[^.\n]*?([A-Za-z]:[\\/][^\s\"']+)", text, re.IGNORECASE)
    if m:
        path = m.group(1).rstrip(".,;")
        return "import_local", {"path": path, "label": _label(Path(path.replace("\\", "/")).name)}
    return None


def _label(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", _plain(name)).strip("-")[:50] or "import"
    return f"{slug}-{datetime.now().strftime('%Y%m%d')}"


def match_worksite(text: str, items: list[dict[str, Any]]) -> dict[str, Any] | None:
    low = _plain(text)
    for i in items:
        if str(i.get("id", "")).lower() in low:
            return i
    words = {w for w in re.findall(r"[a-z0-9]{4,}", low)} - STOP
    best, score = None, 0
    for i in items:
        tw = {w for w in re.findall(r"[a-z0-9]{4,}", _plain(str(i.get("title", ""))))} - STOP
        s = len(words & tw)
        if s > score:
            best, score = i, s
    return best if score >= 2 else None


def wants_worksites(text: str) -> bool:
    return bool(re.search(r"chantier|\bmissions?\b|o[uù] en (suis|sont|est)|avancement|que (dois|faut|puis)[- ]?(je|il)|prochaine [ée]tape|quoi faire", _plain(text)))
