"""« Mes chantiers » : relie les missions du Fondateur aux capacités du dépôt de réunification (LECTURE SEULE).

Le rattachement est AUTOMATIQUE, d'après le début du titre de la mission (BRODY, OBSIDURE, SOCLE…) et les domaines du registre :
c'est une aide à lire, pas une vérité. Rien n'est écrit ici, rien n'est exécuté, rien n'est décidé.
"""
from __future__ import annotations

import csv
import re
import unicodedata
from pathlib import Path
from typing import Any

from .convergence_runner_v16 import unified_root

ACTIVE = ("DOING", "REVIEW", "TODO")
STATUS_LABEL = {"DOING": "En cours", "REVIEW": "À contrôler", "TODO": "À faire", "DONE": "Terminé"}
DONE_STATUSES = {"FUNCTIONAL_FOR_P1", "MERGED_IN_LAB"}
# début du titre -> morceaux de domaine du registre
TAGS = {"brody world": ["brody world", "perception"], "brody": ["brody"], "obsidure": ["obsidure"], "plateforme": ["plateforme"], "socle": ["socle"],
        "gps": ["gps"], "education": ["ducation"], "studio": ["studio"], "laboratoire": ["laboratoire"], "catalogue": ["catalogue", "contrats"],
        "perception": ["perception"], "jarvis": ["jarvis", "agents"]}


def _plain(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", str(text).lower()) if unicodedata.category(c) != "Mn")


def registry_rows() -> list[dict[str, str]]:
    path = unified_root() / "registry" / "CAPABILITIES.csv"
    if not path.is_file():
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        return [{"id": r["capability_id"], "name": r["capability"], "domain": r["domain"], "status": r["unified_status"], "source_ref": r.get("source_ref", ""), "target_path": r.get("target_path", "")} for r in csv.DictReader(handle)]


def match_capabilities(title: str, rows: list[dict[str, str]]) -> list[dict[str, str]]:
    head = _plain(re.split(r"\s+[·\-–—:]\s+", title, maxsplit=1)[0]).strip()
    parts = TAGS.get(head)
    if parts:
        found = [r for r in rows if any(p in _plain(r["domain"]) or (head == "jarvis" and "jarvis" in _plain(r["name"])) for p in parts)]
        if found:
            rest = _plain(re.split(r"\s+[·\-–—:]\s+", title, maxsplit=1)[-1]) if re.search(r"\s[·\-–—:]\s", title) else ""
            stop = {"brody", "contexte", "decider", "trancher", "propriete"} - {"contexte"}
            words = {w[:6] for w in re.findall(r"[a-z0-9]{5,}", rest)} - stop
            narrowed = [r for r in found if words & {w[:6] for w in re.findall(r"[a-z0-9]{5,}", _plain(r["name"] + " " + r["id"]))}]
            return narrowed or found
    words = {w for w in re.findall(r"[a-z0-9]{5,}", _plain(title))} - {"brody", "decider", "trancher", "propriete"}
    return [r for r in rows if len(words & set(re.findall(r"[a-z0-9]{5,}", _plain(r["name"])))) >= 1][:12]


def board(missions: list[dict[str, Any]], rows: list[dict[str, str]] | None = None) -> dict[str, Any]:
    rows = registry_rows() if rows is None else rows
    items = []
    for m in missions:
        if m.get("status") not in ACTIVE:
            continue
        caps = match_capabilities(str(m.get("title") or ""), rows)
        done = sum(1 for c in caps if c["status"] in DONE_STATUSES)
        sources = sum(1 for c in caps if c["status"] == "SOURCES_IMPORTED")
        items.append({"id": m.get("id"), "title": m.get("title"), "status": m.get("status"), "status_label": STATUS_LABEL.get(str(m.get("status")), str(m.get("status"))),
                      "owner": m.get("owner") or "", "details": m.get("details") or "",
                      "capabilities": [{"id": c["id"], "name": c["name"], "status": c["status"], "source_ref": c.get("source_ref", ""), "target_path": c.get("target_path", "")} for c in caps],
                      "progress": {"total": len(caps), "reprises": done, "sources": sources, "restantes": len(caps) - done - sources}})
    items.sort(key=lambda i: ACTIVE.index(i["status"]))
    counts = {s: sum(1 for i in items if i["status"] == s) for s in ACTIVE}
    return {"counts": counts, "items": items, "matching": "AUTOMATIQUE d'après le début du titre et les domaines du registre : à vérifier.",
            "read_only": True, "authority": "NONE"}


def summary_text(data: dict[str, Any]) -> tuple[str, list[str]]:
    c = data["counts"]
    text = f"Vous avez {sum(c.values())} chantiers actifs : {c['DOING']} en cours, {c['REVIEW']} à contrôler, {c['TODO']} à faire."
    lines = [f"{i['status_label']} · {i['title']}" + (f" — {i['progress']['reprises']}/{i['progress']['total']} capacités reprises" if i["progress"]["total"] else "") for i in data["items"][:12]]
    return text, lines
