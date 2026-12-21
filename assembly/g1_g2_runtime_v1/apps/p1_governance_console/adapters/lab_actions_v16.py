"""Gestes RÉELS de laboratoire, dans OBSIDIA_UNIFIED seulement : rejouer les tests d'une capacité, importer une source en lecture seule.

Deux temps obligatoires : `plan` (rien n'est fait, on montre ce qui va se passer) puis `run` avec le jeton de confirmation reçu.
Liste blanche fermée, pas de shell, jamais de commit ni de push, aucun envoi ailleurs que dans le dépôt local de laboratoire.
Ce n'est PAS une exécution gouvernée par KX108 : c'est du travail de laboratoire confirmé par la personne, tracé avec une preuve.
"""
from __future__ import annotations

import hashlib
import json
import re
import secrets
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from .convergence_runner_v16 import run_capability, unified_root

CAP_DIR = re.compile(r"^CAP-[A-Z0-9]+(-[A-Z0-9]+)*_[a-z0-9][a-z0-9-]*$")
LABEL = re.compile(r"^[a-z0-9][a-z0-9-]{2,70}$")
REPO = re.compile(r"^Eaubin08/[A-Za-z0-9._-]{1,100}$")
TIMEOUT = {"retest": 900, "import_local": 900, "import_github": 900, "verify_sources": 900}
TTL = 600
MAX_WALK = 60000


def _walk_size(root: Path) -> tuple[int, int]:
    files = size = 0
    for p in root.rglob("*"):
        if ".git" in p.parts:
            continue
        if p.is_file():
            files += 1
            try:
                size += p.stat().st_size
            except OSError:
                pass
            if files >= MAX_WALK:
                break
    return files, size


def _command(kind: str, params: dict[str, Any]) -> tuple[list[str], list[str]]:
    """(commande, lignes d'explication) — lève ValueError si la demande sort de la liste blanche."""
    root = unified_root()
    tools = root / "tools"
    base = [sys.executable, "-I", "-X", "utf8"]
    if kind == "retest":
        name = str(params.get("capability_dir") or "")
        if not CAP_DIR.match(name) or not (root / "capabilities" / name).is_dir():
            raise ValueError("Capacité inconnue (dossier introuvable dans capabilities/).")
        return base + [str(tools / "run_capability_tests.py"), name], [f"Rejouer les tests d'origine de {name} dans un laboratoire isolé.", "Écrit seulement capabilities/<capacité>/STATUS.json (résultat daté)."]
    if kind == "verify_sources":
        return base + [str(tools / "verify_sources.py")], ["Recalculer les empreintes de toutes les sources figées et signaler toute dérive.", "Lecture seule : ne modifie rien (peut durer plusieurs minutes)."]
    label = str(params.get("label") or "")
    if not LABEL.match(label) or (root / "sources" / label).exists():
        raise ValueError("Nom d'instantané invalide ou déjà pris (lettres minuscules, chiffres, tirets ; 3 à 71 caractères).")
    if kind == "import_local":
        path = Path(str(params.get("path") or "")).expanduser()
        home = Path.home().resolve()
        if not path.is_dir():
            raise ValueError("Dossier introuvable.")
        resolved = path.resolve()
        if home not in resolved.parents and resolved != home:
            raise ValueError("Le dossier doit être dans votre dossier utilisateur.")
        if root.resolve() in resolved.parents or resolved == root.resolve():
            raise ValueError("Pas d'import depuis le dépôt de laboratoire lui-même.")
        files, size = _walk_size(resolved)
        return (base + [str(tools / "import_source.py"), "--local", str(resolved), "--readonly", "--label", label],
                [f"Importer le dossier {resolved} comme instantané « {label} » (lecture seule).", f"Environ {files} fichier(s), {size // (1024 * 1024)} Mo avant tri : seuls le code et la documentation (≤ 300 Ko) sont gardés, les fichiers « secret » sont écartés.",
                 "Copie locale uniquement : rien n'est envoyé ailleurs."])
    if kind == "import_github":
        repo, ref = str(params.get("repo") or ""), str(params.get("ref") or "")
        if not REPO.match(repo) or (ref and not re.fullmatch(r"[A-Za-z0-9._/-]{1,100}", ref)):
            raise ValueError("Dépôt GitHub invalide : seuls les dépôts Eaubin08/… sont permis.")
        cmd = base + [str(tools / "import_source.py"), "--github", repo, "--readonly", "--label", label] + (["--ref", ref] if ref else [])
        return cmd, [f"Télécharger {repo}{' (' + ref + ')' if ref else ''} par le produit P1 (jeton dans son coffre) comme instantané « {label} » (lecture seule).",
                     "Taille non connue d'avance : elle sera affichée après. Seuls le code et la documentation sont gardés."]
    raise ValueError("Geste inconnu.")


def _token(kind: str, params: dict[str, Any], nonce: str) -> str:
    return hashlib.sha256(json.dumps([kind, params, nonce], sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:24]


def plan(kind: str, params: dict[str, Any], pending: dict[str, Any]) -> dict[str, Any]:
    try:
        _cmd, lines = _command(kind, params)
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    nonce = secrets.token_hex(8)
    token = _token(kind, params, nonce)
    now = time.time()
    for k in [k for k, v in pending.items() if v.get("expires", 0) < now]:
        pending.pop(k)
    pending[token] = {"kind": kind, "params": params, "nonce": nonce, "expires": now + TTL}
    return {"ok": True, "kind": kind, "lines": lines, "confirm_token": token, "expires_in_seconds": TTL, "executed": False, "real_effect_outside_lab": False}


def run(token: str, pending: dict[str, Any]) -> dict[str, Any]:
    entry = pending.pop(token, None)
    if not entry or entry["expires"] < time.time() or _token(entry["kind"], entry["params"], entry["nonce"]) != token:
        return {"ok": False, "reason": "Confirmation absente, expirée ou déjà utilisée : refaites « Préparer »."}
    kind, params = entry["kind"], entry["params"]
    try:
        cmd, lines = _command(kind, params)
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    try:
        done = subprocess.run(cmd, cwd=str(unified_root()), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=TIMEOUT[kind], shell=False)
    except subprocess.TimeoutExpired:
        return {"ok": False, "reason": "Délai dépassé : le geste a été interrompu."}
    tail = [l for l in (done.stdout + done.stderr).strip().splitlines() if l.strip()][-12:]
    proof = run_capability("CAP-PROV-01", items=[kind, json.dumps(params, sort_keys=True, ensure_ascii=False), str(done.returncode), *tail])
    return {"ok": done.returncode == 0, "kind": kind, "lines": lines, "exit_code": done.returncode, "output_tail": tail, "seal": (proof or {}).get("merkle_root"),
            "executed": True, "committed": False, "pushed": False, "authority": "NONE", "real_effect_outside_lab": False}
