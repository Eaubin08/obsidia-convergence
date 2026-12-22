"""Layer 3: Read-only Adapter for Real Brody Receipts & Inventories (V4 Section 10).

If real receipt files are absent, explicitly reports SOURCE_ABSENTE and never
fabricates counters. Rejects invalid receipts cleanly.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from ..config.console_config import is_path_allowed, load_config


def inspect_brody_real_receipts(explicit_path: str | None = None) -> dict[str, Any]:
    cfg = load_config()
    manifests_dir = Path(cfg["paths"]["manifests_dir"])

    target: Path | None = None
    if explicit_path:
        p = Path(explicit_path).expanduser().resolve()
        if not is_path_allowed(p, cfg):
            return {"ok": False, "status": "HOLD_PATH_NOT_ALLOWED", "source_state": "HOLD"}
        if not p.exists() or not p.is_file():
            return {"ok": False, "status": "SOURCE_ABSENTE", "source_state": "SOURCE_ABSENTE", "path": str(p)}
        target = p
    else:
        if manifests_dir.exists():
            candidates = sorted(manifests_dir.glob("brody_receipt*.json"))
            if candidates:
                target = candidates[0]

    if target is None:
        return {
            "ok": True,
            "status": "SOURCE_ABSENTE",
            "source_state": "SOURCE_ABSENTE",
            "notice": "Aucun reçu réel Brody détecté sur PC1. Aucun compteur fabriqué. Campagne PC2 intacte.",
            "historical_reference_notice": "Les 117 304 occurrences historiques et 25 578 couples chemin/empreinte ne représentent pas le reliquat actuel ni les 150 000 entrées synthétiques V5.",
            "pc2_active_run_interrupted": False,
            "views": {
                "historique": "SOURCE_ABSENTE",
                "occurrence": "SOURCE_ABSENTE",
                "fonction": "SOURCE_ABSENTE",
                "variante": "SOURCE_ABSENTE",
                "element_installe": "SOURCE_ABSENTE",
                "element_implemente": "SOURCE_ABSENTE",
                "element_repare": "SOURCE_ABSENTE",
                "element_valide_fonctionnellement": "SOURCE_ABSENTE",
                "element_non_rapproche": "SOURCE_ABSENTE",
            },
        }

    try:
        raw_bytes = target.read_bytes()
        data = json.loads(raw_bytes.decode("utf-8-sig"))
    except Exception as exc:
        return {
            "ok": False,
            "status": "INVALID_RECEIPT_REJECTED",
            "source_state": "INVALID_RECEIPT",
            "error": f"JSON invalide : {exc}",
        }

    if not isinstance(data, dict) or "schema" not in data or "items" not in data or not isinstance(data["items"], list):
        return {
            "ok": False,
            "status": "INVALID_RECEIPT_REJECTED",
            "source_state": "INVALID_RECEIPT",
            "error": "Schéma de reçu invalide : 'schema' et 'items' (liste) requis.",
        }

    sha = hashlib.sha256(raw_bytes).hexdigest()
    items = data["items"]
    counts = {
        "historique": len(items),
        "occurrence": sum(1 for i in items if i.get("kind") == "OCCURRENCE" or i.get("processed")),
        "fonction": sum(1 for i in items if i.get("kind") == "FUNCTION"),
        "variante": sum(1 for i in items if i.get("kind") == "VARIANT"),
        "element_installe": sum(1 for i in items if i.get("installed")),
        "element_implemente": sum(1 for i in items if i.get("implemented")),
        "element_repare": sum(1 for i in items if i.get("in_repair")),
        "element_valide_fonctionnellement": sum(1 for i in items if i.get("functionally_validated")),
        "element_non_rapproche": sum(1 for i in items if i.get("unreconciled")),
        "inventaire_historique": len(items),
    }
    return {
        "ok": True,
        "status": "IMPORT_VERIFIED",
        "source_state": "REAL_RECEIPT_READONLY",
        "path": str(target),
        "receipt_schema": data.get("schema"),
        "receipt_version": data.get("version", "UNKNOWN"),
        "sha256": sha,
        "pc2_active_run_interrupted": False,
        "views": counts,
    }
