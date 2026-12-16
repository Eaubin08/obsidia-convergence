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
            "pc2_active_run_interrupted": False,
            "views": {
                "inventaire_historique": "SOURCE_ABSENTE",
                "elements_traites": "SOURCE_ABSENTE",
                "elements_installes": "SOURCE_ABSENTE",
                "elements_valides_fonctionnellement": "SOURCE_ABSENTE",
                "elements_en_reparation": "SOURCE_ABSENTE",
                "elements_en_attente": "SOURCE_ABSENTE",
                "elements_non_rapproches": "SOURCE_ABSENTE",
                "elements_indetermines": "SOURCE_ABSENTE",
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
        "inventaire_historique": len(items),
        "elements_traites": sum(1 for i in items if i.get("processed")),
        "elements_installes": sum(1 for i in items if i.get("installed")),
        "elements_valides_fonctionnellement": sum(1 for i in items if i.get("functionally_validated")),
        "elements_en_reparation": sum(1 for i in items if i.get("in_repair")),
        "elements_en_attente": sum(1 for i in items if i.get("pending")),
        "elements_non_rapproches": sum(1 for i in items if i.get("unreconciled")),
        "elements_indetermines": sum(1 for i in items if i.get("indeterminate")),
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
