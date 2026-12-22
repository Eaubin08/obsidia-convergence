"""BUILD06 (démonstration de laboratoire), BUILD09 (contrat d'ingénierie) et BUILD10 (liaison constitutionnelle).

Tout est en lecture seule : aucune autorité, aucun effet, aucune écriture de dépôt.
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
from pathlib import Path
from typing import Any

from ..config.console_config import ASSEMBLY_ROOT

BUILD10_DIR = Path(ASSEMBLY_ROOT).resolve().parents[1] / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_PRODUCT_BUILD10"


def _ensure_path() -> None:
    root = str(ASSEMBLY_ROOT)
    if root not in sys.path:
        sys.path.insert(0, root)


# ------------------------------------------------------------------ BUILD06
def lab_demonstration(bundle: dict[str, Any], reference_time_utc: str) -> dict[str, Any]:
    """Démonstration native avec identités synthétiques éphémères sur le dossier d'organisation. Aucune clé conservée."""
    _ensure_path()
    try:
        from obsidia_product_authenticated_admin_v1 import run_synthetic_demo
        with contextlib.redirect_stdout(io.StringIO()):
            report = run_synthetic_demo(bundle, reference_time_utc=reference_time_utc)
        return {"connected": True, "provenance_class": "REAL_NATIVE", "report": report}
    except Exception as exc:  # noqa: BLE001
        return {"connected": False, "provenance_class": "NOT_CONNECTED", "error": str(exc)[:300], "report": None}


# ------------------------------------------------------------------ BUILD09
OPERATION_LABELS = {"CONSTRUCT": "Construire", "REPAIR": "Réparer", "ADAPT": "Adapter", "EXTEND": "Étendre", "INTEGRATE": "Intégrer",
                    "MIGRATE": "Migrer", "OPTIMIZE": "Optimiser", "REUNIFY": "Réunifier", "TRANSFORM": "Transformer"}


def engineering_contract(fields: dict[str, Any]) -> dict[str, Any]:
    _ensure_path()
    try:
        import obsidia_product_engineering_governance_v1 as eng
        base: dict[str, Any] = {
            "engineering_id": "", "mission_id": "", "task_id": "T1", "source_contract": "", "objective": "", "operation_type": "CONSTRUCT",
            "reference_heritage": [], "authorized_sources": [], "protected_sources": [], "expected_features": [], "preserve_features": [], "constraints": [], "dependencies": [],
            "target_language": "", "target_environment": "", "validation_criteria": [], "conservation_criteria": [], "proposed_allowed_effects": [],
            "forbidden_effects": sorted(eng.FORBIDDEN_EFFECTS), "resume_conditions": [], "rollback_conditions": [], "expected_evidence": [], "build08_provenance": [], "build07_restrictions": [],
        }
        base.update(fields)
        contract = eng.make_engineering_contract(**base)
        return {"connected": True, "provenance_class": "REAL_NATIVE", "contract": contract, "validation": eng.validate_engineering_contract(contract)}
    except Exception as exc:  # noqa: BLE001
        return {"connected": False, "provenance_class": "NOT_CONNECTED", "error": str(exc)[:300], "contract": None, "validation": None}


def engineering_revision(contract: dict[str, Any], changes: dict[str, Any]) -> dict[str, Any]:
    _ensure_path()
    try:
        import obsidia_product_engineering_governance_v1 as eng
        res = eng.revise_engineering_contract(contract, changes)
        return {"connected": True, "provenance_class": "REAL_NATIVE", "status": res.get("status"), "reason": res.get("reason"), "contract": res.get("contract"), "validation": res.get("validation")}
    except Exception as exc:  # noqa: BLE001
        return {"connected": False, "provenance_class": "NOT_CONNECTED", "error": str(exc)[:300], "contract": None, "validation": None}


def engineering_preconditions() -> dict[str, Any]:
    _ensure_path()
    try:
        import obsidia_product_engineering_governance_v1 as eng
        return {"connected": True, "provenance_class": "REAL_NATIVE", "status": eng.precondition_status(), "operation_types": sorted(eng.OPERATION_TYPES)}
    except Exception as exc:  # noqa: BLE001
        return {"connected": False, "provenance_class": "NOT_CONNECTED", "error": str(exc)[:300], "status": None, "operation_types": []}


# ------------------------------------------------------------------ BUILD10
def constitution_entries() -> list[dict[str, Any]]:
    path = BUILD10_DIR / "CONSTITUTION_COVERAGE_MATRIX.json"
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    return [e for e in data.get("entries", []) if isinstance(e, dict) and e.get("canonical_id")]


def link_to_constitution(op_id: str, refs: list[str]) -> dict[str, Any]:
    """Relie une trace aux seuls articles déclarés par l'utilisateur. N'évalue ni le sens ni l'applicabilité."""
    _ensure_path()
    try:
        from obsidia_product_constitutional_convergence_v1 import link_operation, validate_evidence_index
        entries = constitution_entries()
        if not entries:
            return {"connected": False, "provenance_class": "NOT_CONNECTED", "error": "Reçu BUILD10 introuvable.", "linkage": None}
        linkage = link_operation(operation={"operation_id": op_id, "declared_constitutional_refs": refs}, dispositions=entries, product_capabilities=[])
        for link in linkage.get("links", []):
            record = link.get("disposition_record") or {}
            link["disposition_record"] = {k: record.get(k) for k in ("canonical_id", "article_number", "title", "status", "source_text_sha256", "source_text_hash_verified")} if record else None
        return {"connected": True, "provenance_class": "REAL_NATIVE", "linkage": linkage, "index": validate_evidence_index([{**e, "source_refs": e.get("source_refs") or []} for e in entries])}
    except Exception as exc:  # noqa: BLE001
        return {"connected": False, "provenance_class": "NOT_CONNECTED", "error": str(exc)[:300], "linkage": None}
