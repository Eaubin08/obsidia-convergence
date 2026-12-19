#!/usr/bin/env python3
"""Garde-fou Claude Code (hook PreToolUse) pour le projet Obsidia. NON ACTIVÉ par défaut.

Lit sur stdin le JSON de l'appel d'outil. Bloque (code de sortie 2 + message sur stderr) :
  - git push, fusion vers main/master, gh pr merge ;
  - changement de visibilité ou suppression d'un dépôt (gh repo edit --visibility / delete) ;
  - suppression des sauvegardes (ObsidiaP1Backups) ;
  - écriture ou affichage d'un secret apparent (jeton GitHub, clé privée, clé API) dans une commande ou un fichier.
Sinon : code 0, aucun effet. Bibliothèque standard uniquement, aucun accès réseau, ne modifie rien.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

SECRET = re.compile(r"github_pat_[A-Za-z0-9_]{20,}|ghp_[A-Za-z0-9]{20,}|BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY|sk-[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{30,}")
PREFIX = r"^(?:\w+=\S+\s+)*"
RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(PREFIX + r"git\s+(?:-C\s+\S+\s+)?push\b"), "git push est interdit sans accord explicite (rien ne doit être publié)."),
    (re.compile(PREFIX + r"git\s+(?:-C\s+\S+\s+)?merge\b.*\b(?:main|master)\b"), "Aucune fusion vers main/master sans accord explicite."),
    (re.compile(PREFIX + r"gh\s+pr\s+merge\b"), "Aucune fusion de pull request sans accord explicite."),
    (re.compile(PREFIX + r"gh\s+repo\s+(?:edit\b.*--visibility|delete)\b"), "Changer la visibilité ou supprimer un dépôt : seulement par la personne."),
    (re.compile(PREFIX + r"(?:rm|del|Remove-Item)\b.*ObsidiaP1Backups", re.I), "Les sauvegardes ObsidiaP1Backups ne se suppriment pas."),
]


ALLOW_NAME = ".obsidia_allow_push"
MAX_ALLOW_SECONDS = 3600
# Toute commande ou écriture qui nomme le fichier d'autorisation ou son outil est refusée : seul l'utilisateur,
# en tapant lui-même la commande (préfixe « ! »), peut accorder ou retirer l'autorisation.
SELF_GRANT = re.compile(r"obsidia_allow_push|autoriser_push|OBSIDIA_ALLOW_FILE", re.I)


def _allow_file() -> Path:
    return Path(os.environ.get("OBSIDIA_ALLOW_FILE") or (Path.home() / ALLOW_NAME))


def push_authorized(now: float | None = None) -> bool:
    """Vrai si l'utilisateur a accordé une autorisation encore valable (fichier daté, durée plafonnée à une heure)."""
    try:
        until = float(_allow_file().read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return False
    now = time.time() if now is None else now
    return now < until <= now + MAX_ALLOW_SECONDS


def _liftable(reason: str) -> bool:
    return "sauvegardes" not in reason.lower()   # la suppression des sauvegardes n'est jamais levée


def _segments(command: str) -> list[str]:
    return [s.strip() for s in re.split(r"&&|\|\||;|\||\n", command) if s.strip()]


def check(payload: dict[str, Any]) -> str | None:
    """Rend la raison du blocage, ou None si l'appel est autorisé."""
    tool = str(payload.get("tool_name") or "")
    data = payload.get("tool_input") if isinstance(payload.get("tool_input"), dict) else {}
    if tool in {"Bash", "PowerShell"}:
        command = str(data.get("command") or "")
        if SELF_GRANT.search(command):
            return "L'autorisation de push ne peut être accordée que par l'utilisateur lui-même (commande tapée avec « ! »)."
        if SECRET.search(command):
            return "La commande contient un secret apparent : ne jamais l'écrire dans une commande."
        for segment in _segments(command):
            for pattern, reason in RULES:
                if pattern.search(segment):
                    if _liftable(reason) and push_authorized():
                        continue
                    return reason
    elif tool in {"Write", "Edit", "MultiEdit", "NotebookEdit"}:
        texts = [str(data.get(k) or "") for k in ("content", "new_string", "new_source", "file_path", "path")]
        texts += [str(e.get("new_string") or "") for e in (data.get("edits") or []) if isinstance(e, dict)]
        if any(SELF_GRANT.search(t) for t in texts):
            return "Ce fichier ou ce contenu concerne l'autorisation de push, réservée à l'utilisateur."
        if any(SECRET.search(t) for t in texts):
            return "Le contenu à écrire contient un secret apparent : utilisez des valeurs synthétiques."
    return None


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except (ValueError, OSError):
        return 0  # entrée illisible : ne bloque pas (le garde-fou ne doit jamais casser l'outil)
    reason = check(payload) if isinstance(payload, dict) else None
    if reason:
        sys.stderr.write(f"Bloqué par le garde-fou Obsidia : {reason}\n")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
