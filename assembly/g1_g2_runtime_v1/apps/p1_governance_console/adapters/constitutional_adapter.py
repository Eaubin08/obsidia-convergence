"""Layer 3: Read-only adapter to Constitutional & Organizational native mechanisms."""
from __future__ import annotations

import sys
from typing import Any

from ..config.console_config import ASSEMBLY_ROOT


def _ensure_path() -> None:
    s = str(ASSEMBLY_ROOT)
    if s not in sys.path:
        sys.path.insert(0, s)


def get_constitutional_snapshot() -> dict[str, Any]:
    """Read native constitutional jurisdiction & company model constants without simulating new authorities."""
    _ensure_path()
    jurisdiction_data: dict[str, Any] = {"connected": False}
    try:
        from scripts import obsidia_constitutional_jurisdiction_v1 as cj
        jurisdiction_data = {
            "connected": True,
            "contract_id": getattr(cj, "CONTRACT_ID", "UNKNOWN"),
            "constitution_ref": getattr(cj, "CONSTITUTION_REF", "UNKNOWN"),
            "decision_authority": getattr(cj, "DECISION_AUTHORITY", "KX108_ONLY"),
            "usage_classes": sorted(getattr(cj, "_USAGE_CLASSES", [])),
            "info_classes": sorted(getattr(cj, "_INFO_CLASSES", [])),
            "never_granted_rights": sorted(getattr(cj, "_NEVER_GRANTED_RIGHTS", [])),
            "article9_prohibited_finalities": sorted(getattr(cj, "_ARTICLE9_PROHIBITED_FINALITIES", [])),
            "user_rights": sorted(getattr(cj, "_USER_RIGHT_REQUESTS", [])),
            "context_rule_effects": sorted(getattr(cj, "_CONTEXT_RULE_EFFECTS", [])),
            "context_rule_lifecycle": sorted(getattr(cj, "_CONTEXT_RULE_LIFECYCLE", [])),
            "transition_kinds": sorted(getattr(cj, "_GOVERNANCE_TRANSITION_KINDS", [])),
        }
    except Exception as exc:
        jurisdiction_data = {"connected": False, "error": str(exc)}

    company_data: dict[str, Any] = {"connected": False}
    try:
        from periphery import company_model_v0 as cm
        company_data = {
            "connected": True,
            "schema": getattr(cm, "SCHEMA", "UNKNOWN"),
            "authority": getattr(cm, "AUTHORITY", "KX108_ONLY"),
            "kinds": sorted(getattr(cm, "KINDS", [])),
            "relations": sorted(getattr(cm, "RELATIONS", [])),
            "claim_states": sorted(getattr(cm, "STATES", [])),
        }
    except Exception as exc:
        company_data = {"connected": False, "error": str(exc)}

    return {
        "provenance_class": "REAL_NATIVE" if jurisdiction_data.get("connected") else "NOT_CONNECTED",
        "authority": "KX108_ONLY",
        "simulation_enabled": False,
        "jurisdiction": jurisdiction_data,
        "company_model": company_data,
        "hats_model": {
            "individual_hats": [
                {"hat_id": "HAT-IND-FOUNDER", "label": "Fondateur / Constituant", "scope": "Constitutional & Sovereign Review", "delegable": False},
                {"hat_id": "HAT-IND-OPERATOR", "label": "Opérateur Console P1", "scope": "Read-only Piloting & Import", "delegable": True},
            ],
            "organizational_hats": [
                {"hat_id": "HAT-ORG-KX108", "label": "Garde Souveraine KX108", "scope": "Decision Authority (KX108_ONLY)", "delegable": False},
                {"hat_id": "HAT-ORG-SIGMA", "label": "Conseil Sigma GuardX108", "scope": "Advisory Only (No Ticket)", "delegable": False},
            ],
        },
        "hold_states": {
            "hold_actif": {"active": True, "scope": "All write/mutation/release rails (CREATE, UPDATE, APPLY, WORLD_ACTION)"},
            "hold_passif": {"active": True, "scope": "Unratified constitutional transitions & unconsolidated Brody figures"},
        },
    }
