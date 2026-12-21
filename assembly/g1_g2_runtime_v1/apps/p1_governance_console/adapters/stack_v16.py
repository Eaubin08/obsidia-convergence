"""État RÉEL de toute la pile Obsidia (noyau, preuves, mémoire, IA locale, dépôts, capacités), mesuré à chaque appel. Lecture seule."""
from __future__ import annotations

import csv
import json
import subprocess
from pathlib import Path
from typing import Any

from .convergence_runner_v16 import run_capability, unified_root


def _git(root: Path, *args: str) -> str | None:
    try:
        done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20, shell=False)
        return done.stdout.strip() if done.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def capabilities() -> list[dict[str, Any]]:
    root = unified_root()
    names = {}
    path = root / "registry" / "CAPABILITIES.csv"
    if path.is_file():
        with path.open(encoding="utf-8", newline="") as h:
            for r in csv.DictReader(h):
                names[r["capability_id"]] = (r["capability"], r["unified_status"])
    out = []
    base = root / "capabilities"
    for d in sorted(base.iterdir()) if base.is_dir() else []:
        if not d.is_dir():
            continue
        cap_id = d.name.split("_", 1)[0]
        st = {}
        if (d / "STATUS.json").is_file():
            try:
                st = json.loads((d / "STATUS.json").read_text(encoding="utf-8"))
            except ValueError:
                st = {}
        out.append({"id": cap_id, "dir": d.name, "name": names.get(cap_id, ("", ""))[0] or d.name, "status": names.get(cap_id, ("", ""))[1], "passed": st.get("passed"), "failed": st.get("failed"),
                    "aside": len(st.get("deselected") or []), "when": st.get("when"), "usable_in_p1": (d / "adapter_p1.py").is_file()})
    return out


def components(workspace_state: dict[str, Any] | None, qwen: dict[str, Any], kernel: dict[str, Any]) -> list[dict[str, Any]]:
    root = unified_root()
    comp: list[dict[str, Any]] = []
    verdict = (kernel.get("verdict") or {})
    comp.append({"name": "Noyau KX108", "state": "ok" if kernel.get("connected") else "down",
                 "detail": f"{'joignable' if kernel.get('connected') else 'injoignable'} · décision : {verdict.get('status', '?')} · exécution libérée : {'oui' if verdict.get('execution_authorized') else 'non'}", "real": True})
    proofs = run_capability("CAP-LEAN-01")
    comp.append({"name": "Preuves Lean du noyau", "state": "ok" if proofs and proofs.get("ok") and proofs.get("clean") else "warn" if proofs else "down",
                 "detail": (f"{proofs['modules']} fichiers · {proofs['theorems']} théorèmes · {'aucun trou' if proofs['clean'] else 'trous repérés'} (lecture du texte)" if proofs and proofs.get("ok") else "indisponibles"), "real": True})
    mem = run_capability("CAP-MEM-01", query="KX108", limit=1)
    comp.append({"name": "Mémoire d'Obsidia", "state": "ok" if mem and mem.get("ok") else "down", "detail": "index joignable, recherche opérationnelle" if mem and mem.get("ok") else "index introuvable", "real": True})
    comp.append({"name": "IA locale (Qwen)", "state": "ok" if qwen.get("reachable") else "down", "detail": f"modèle {qwen.get('model')}" if qwen.get("reachable") else str(qwen.get("reason") or "injoignable"), "real": True})
    branch = _git(root, "rev-parse", "--abbrev-ref", "HEAD")
    dirty = _git(root, "status", "--porcelain")
    ahead = _git(root, "rev-list", "--count", "origin/unified..HEAD")
    comp.append({"name": "Dépôt unique (OBSIDIA_UNIFIED)", "state": "ok" if branch and not dirty else "warn" if branch else "down",
                 "detail": (f"branche {branch} · {len([l for l in (dirty or '').splitlines() if l.strip()])} changement(s) non gardé(s) · {ahead or '?'} commit(s) non publié(s)" if branch else "introuvable"), "real": True})
    if workspace_state is not None:
        comp.append({"name": "Espace de travail d'Obsidure", "state": "warn" if workspace_state.get("has_changes") else "ok",
                     "detail": f"{len(workspace_state.get('files', []))} fichier(s) · {len(workspace_state.get('pending', []))} changement(s) non gardé(s)", "real": True})
    return comp
