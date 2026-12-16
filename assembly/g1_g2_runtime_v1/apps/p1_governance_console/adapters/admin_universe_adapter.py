"""Layer 3: Read-Only Administrative Universe Adapter (BUILD01-BUILD06, V7 Section 3).

Probes real BUILD01-06 modules in assembly/g1_g2_runtime_v1/ and exposes linked
navigation: Organisation -> Acteurs -> Responsabilités -> Autorisations -> Preuves.
Never creates a competing administrative database; unauthorized writes stay HOLD.
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path
from typing import Any

from ..config.console_config import ASSEMBLY_ROOT
from .constitutional_adapter import get_constitutional_snapshot


_BUILD01_06_MODULES = [
    {"build": "BUILD01", "name": "Organisation & Complétude (C1)", "module": "obsidia_product_organization_completeness_v1.py"},
    {"build": "BUILD02", "name": "Acteurs, Affectations & Responsabilités", "module": "obsidia_product_organization_assignments_v1.py"},
    {"build": "BUILD03", "name": "Cycle de vie & Impacts structurels", "module": "obsidia_product_organization_lifecycle_v1.py"},
    {"build": "BUILD04", "name": "Missions, Délégations & Revue gouvernée", "module": "obsidia_product_mission_delegation_review_v1.py"},
    {"build": "BUILD05", "name": "Parcours Administratif & Rejeu", "module": "obsidia_product_admin_journey_v1.py"},
    {"build": "BUILD06", "name": "Qualification Mandats C655 & S22", "module": "scripts/obsidia_p1_authority_registry_extension_v1.py"},
]


def _ensure_path() -> None:
    s = str(ASSEMBLY_ROOT)
    if s not in sys.path:
        sys.path.insert(0, s)


def get_admin_universe_overview() -> dict[str, Any]:
    _ensure_path()
    const = get_constitutional_snapshot()
    modules_status: list[dict[str, Any]] = []
    for spec in _BUILD01_06_MODULES:
        p: Path = ASSEMBLY_ROOT / spec["module"]
        exists = p.exists() and p.is_file()
        modules_status.append({
            "build": spec["build"],
            "name": spec["name"],
            "module": spec["module"],
            "available": exists,
            "connection_state": "READONLY_CONNECTED" if exists else "NOT_CONNECTED",
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest() if exists else "UNAVAILABLE",
        })

    # Linked navigation graph (read-only projection from native constitutional & company model constants)
    linked_entities = {
        "organisations": [
            {
                "id": "ORG-OBSIDIA-P1",
                "name": "OBSIDIA P1 (Structure C1)",
                "jurisdiction": const.get("jurisdiction", {}).get("constitution_ref", "OBSIDIA-CONSTITUTION-V0.3-CANDIDATE"),
                "actor_ids": ["ACT-FOUNDER", "ACT-OPERATOR-P1", "ACT-KX108-GATE"],
            }
        ],
        "acteurs": [
            {"id": "ACT-FOUNDER", "name": "Fondateur / Constituant", "hat": "HAT-IND-FOUNDER", "responsibility_ids": ["RESP-CONSTITUTIONAL-REVIEW"]},
            {"id": "ACT-OPERATOR-P1", "name": "Opérateur Console P1", "hat": "HAT-IND-OPERATOR", "responsibility_ids": ["RESP-PILOTAGE-READONLY"]},
            {"id": "ACT-KX108-GATE", "name": "Garde Souveraine KX108", "hat": "HAT-ORG-KX108", "responsibility_ids": ["RESP-SOVEREIGN-GATE"]},
        ],
        "responsabilites": [
            {"id": "RESP-CONSTITUTIONAL-REVIEW", "label": "Revue constitutionnelle & arbitrages", "authorization_ids": ["AUTH-CONSTITUTIONAL-REVIEW"]},
            {"id": "RESP-PILOTAGE-READONLY", "label": "Préparation documentaire & observation", "authorization_ids": ["AUTH-READONLY-CONSOLE"]},
            {"id": "RESP-SOVEREIGN-GATE", "label": "Décision souveraine KX108_ONLY", "authorization_ids": ["AUTH-KX108-ONLY"]},
        ],
        "autorisations": [
            {"id": "AUTH-CONSTITUTIONAL-REVIEW", "scope": "READ_AND_ARBITRATE", "restrictions": "EAH_EXACT_REQUIRED", "proof_refs": ["scripts/obsidia_constitutional_jurisdiction_v1.py"]},
            {"id": "AUTH-READONLY-CONSOLE", "scope": "INSPECT_PREPARE_EXPORT", "restrictions": "NO_CLIENT_REAL_EFFECT", "proof_refs": ["obsidia_product_governed_execution_v1.py"]},
            {"id": "AUTH-KX108-ONLY", "scope": "ALLOW_HOLD_BLOCK", "restrictions": "NATIVE_DRIVER_ONLY", "proof_refs": ["scripts/obsidia_kx108_decision_store.py"]},
        ],
    }

    return {
        "schema": "OBSIDIA_ADMIN_UNIVERSE_V7",
        "decision_authority": "KX108_ONLY",
        "competing_db_created": False,
        "unauthorized_writes_state": "HOLD",
        "build01_06_modules": modules_status,
        "constitutional": const,
        "linked_entities": linked_entities,
    }
