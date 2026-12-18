"""Projections BUILD02/03 en lecture seule sur l'instantané Company Model C1 de l'organisation active."""
from __future__ import annotations

import sys
from typing import Any

from ..config.console_config import ASSEMBLY_ROOT


def _ensure_path() -> None:
    root = str(ASSEMBLY_ROOT)
    if root not in sys.path:
        sys.path.insert(0, root)


def organization_completeness(company_model_snapshot: dict[str, Any]) -> dict[str, Any]:
    """Diagnostic natif de complétude : ce que C1 représente et ce qu'il ne peut pas établir. N'accorde aucune autorité."""
    _ensure_path()
    try:
        from obsidia_product_organization_completeness_v1 import build_organization_completeness_profile
        profile = build_organization_completeness_profile(company_model_snapshot)
        return {"connected": True, "provenance_class": "REAL_NATIVE", "profile": profile}
    except Exception as exc:  # noqa: BLE001 - la raison est renvoyée telle quelle, sans interprétation
        return {"connected": False, "provenance_class": "NOT_CONNECTED", "error": str(exc)[:300], "profile": None}
