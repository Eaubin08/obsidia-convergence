"""Raccordements d'organes natifs ajoutés au BUILD 06 : traduction et restauration du socle, routage JarJar, état mémoire, contrat d'Obsidure.

LECTURE SEULE. Chaque appel a lieu dans un processus isolé (`python -I`, dossier personnel vide). Rien n'est réécrit ici : les fonctions
appelées sont celles du socle P1 ou des capacités reprises. Un échec porte sa raison ; aucun résultat n'est fabriqué. KX108 décide seul.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from typing import Any

from ..config.console_config import ASSEMBLY_ROOT
from .convergence_runner_v16 import _capability_dir, _empty_home, run_capability

MODULE = "obsidia_translation_composition_v1"
MAX_SOURCE = 60_000
TIMEOUT_SECONDS = 180
# Formats saisissables en texte. Les formats binaires du catalogue (docx, pdf, xlsx, arrow) ne sont pas ouverts ici.
TEXT_SOURCES = ("JSON_TEXT", "PYTHON_SOURCE", "HTML_TEXT", "SQL_SELECT", "CSV_BYTES")
_CODE = r'''
import sys, json
sys.path.insert(0, sys.argv[1])
import obsidia_translation_composition_v1 as t
a = json.loads(sys.stdin.read())
E = list(t.EDGES)  # chemins déclarés par le socle ; aucune sonde d'outil externe
def court(e): return {"source": e["source"], "target": e["target"], "engine": e["engine"], "loss": list(e["loss"]), "inverse": e["inverse"]}
def compose():
    s = a["source"].encode("utf-8") if a["source_format"].endswith("_BYTES") else a["source"]
    r = t.compose_translation(source_format=a["source_format"], target_format=a["target_format"], source=s, source_ref=a["source_ref"], context={"source_ref": a["source_ref"]}, edges=E)
    return s, r, t.verify_translation_composition(r)
try:
    if a["fn"] == "catalogue":
        o = {"ok": True, "edges": [court(e) for e in E], "contract_status": getattr(t, "CONTRACT_STATUS", "UNKNOWN")}
    else:
        s, r, v = compose()
        o = {"ok": True, "status": r["status"], "contract_status": r["contract_status"], "source_format": r["source_format"], "target_format": r["target_format"],
             "result": r["result"], "result_sha256": r["result_sha256"], "source_sha256": r["source_sha256"], "composition_sha256": r["composition_sha256"],
             "path": [{"source": p["source_format"], "target": p["target_format"], "engine": p["engine"]} for p in r["path"]],
             "information_loss": r["information_loss"], "unknowns": r["unknowns"], "verification": v,
             "inverses": [e["inverse"] for p in r["path"] for e in E if e["source"] == p["source_format"] and e["target"] == p["target_format"]]}
        if a["fn"] == "restaurer":
            b = t.build_reconstruction_bundle(r, s, source_retention_authorized=True)
            x = t.restore_preserved_source(b, r["result"])
            rendu = x.get("source_payload", x.get("source")) if isinstance(x, dict) else x
            if isinstance(rendu, bytes): rendu = rendu.decode("utf-8")
            o["restoration"] = {"reconstruction_class": b["reconstruction_class"], "intrinsic_inverse_claimed": b["intrinsic_inverse_claimed"], "integrity": b["integrity"], "restored_equals_source": rendu == a["source"], "status": x.get("status") if isinstance(x, dict) else None}
except t.TranslationCompositionError as e:
    o = {"ok": False, "reason": str(e)[:300], "refused_by": "SOCLE_P1"}
except Exception as e:
    o = {"ok": False, "reason": type(e).__name__ + ": " + str(e)[:240], "refused_by": "MOTEUR"}
print(json.dumps(o, ensure_ascii=False, default=lambda v: v.decode("utf-8", "replace") if isinstance(v, bytes) else str(v)))
'''
_BASE = {"read_only": True, "authority": "NONE", "kernel_authority": "KX108_ONLY", "execution_authorized": False}


def _socle(**args: Any) -> dict[str, Any]:
    if not (ASSEMBLY_ROOT / f"{MODULE}.py").is_file():
        return {**_BASE, "ok": False, "reason": "RUNTIME_ABSENT"}
    try:
        done = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", "-c", _CODE, str(ASSEMBLY_ROOT)], input=json.dumps(args, ensure_ascii=False), capture_output=True, text=True,
                              encoding="utf-8", timeout=TIMEOUT_SECONDS, cwd=str(_empty_home()), env={"SYSTEMROOT": os.environ.get("SYSTEMROOT", ""), "USERPROFILE": str(_empty_home()), "HOME": str(_empty_home())})
        return {**_BASE, **json.loads(done.stdout)}
    except subprocess.TimeoutExpired:
        return {**_BASE, "ok": False, "reason": "DELAI_DEPASSE"}
    except (ValueError, TypeError, OSError):
        return {**_BASE, "ok": False, "reason": "ORGANE_SANS_REPONSE"}


def catalogue() -> dict[str, Any]:
    r = _socle(fn="catalogue")
    return {**r, "text_sources": list(TEXT_SOURCES)}


def traduire(source_format: str, target_format: str, source: str, source_ref: str, restaurer: bool = False) -> dict[str, Any]:
    if source_format not in TEXT_SOURCES:
        return {**_BASE, "ok": False, "reason": "FORMAT_NON_SAISISSABLE"}
    if not source.strip() or len(source.encode("utf-8")) > MAX_SOURCE:
        return {**_BASE, "ok": False, "reason": "SOURCE_VIDE_OU_TROP_LONGUE"}
    return _socle(fn="restaurer" if restaurer else "composer", source_format=source_format, target_format=str(target_format)[:60], source=source, source_ref=(source_ref or "saisie")[:200])


def capacite(cap: str, **args: Any) -> dict[str, Any]:
    """Appel d'une capacité de la liste blanche. Distingue l'absence de sources et l'absence de réponse."""
    if _capability_dir(cap.split(":")[0]) is None:
        return {**_BASE, "ok": False, "reason": "RUNTIME_ABSENT"}
    r = run_capability(cap, **args)
    return {**_BASE, "ok": False, "reason": "ORGANE_SANS_REPONSE"} if r is None else r
