"""Layer 3: Codex 3 Interoperability & Native Capability Registry (V4 Section 12).

Read-only inspection of native P1 / Codex 3 modules. Never modifies Codex 3 files
and never simulates an unavailable native integration.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from ..config.console_config import ASSEMBLY_ROOT


_CODEX3_SPECS: list[dict[str, str]] = [
    {
        "id": "CAP-ORG-COMPLETENESS",
        "version": "1.0",
        "owner_module": "obsidia_product_organization_completeness_v1.py",
        "input_contract": "C1_COMPANY_MODEL_SNAPSHOT",
        "output_contract": "COMPLETENESS_PROJECTION_READONLY",
        "authority": "KX108_ONLY",
    },
    {
        "id": "CAP-ORG-ASSIGNMENTS",
        "version": "1.0",
        "owner_module": "obsidia_product_organization_assignments_v1.py",
        "input_contract": "BUILD02_ASSIGNMENT_INPUT",
        "output_contract": "ASSIGNMENT_PROJECTION_READONLY",
        "authority": "KX108_ONLY",
    },
    {
        "id": "CAP-ORG-LIFECYCLE",
        "version": "1.0",
        "owner_module": "obsidia_product_organization_lifecycle_v1.py",
        "input_contract": "BUILD03_LIFECYCLE_INPUT",
        "output_contract": "LIFECYCLE_IMPACT_READONLY",
        "authority": "KX108_ONLY",
    },
    {
        "id": "CAP-MISSION-DELEGATION",
        "version": "1.0",
        "owner_module": "obsidia_product_mission_delegation_review_v1.py",
        "input_contract": "BUILD04_MISSION_DELEGATION",
        "output_contract": "DELEGATION_REVIEW_READONLY",
        "authority": "KX108_ONLY",
    },
    {
        "id": "CAP-ADMIN-JOURNEY",
        "version": "1.0",
        "owner_module": "obsidia_product_admin_journey_v1.py",
        "input_contract": "BUILD05_ADMIN_REQUEST",
        "output_contract": "ADMIN_PROJECTION_READONLY",
        "authority": "KX108_ONLY",
    },
    {
        "id": "CAP-TRANSLATOR-IR-L2",
        "version": "1.0",
        "owner_module": "obsidia_ir_l2_v1.py",
        "input_contract": "JSON_VALUE",
        "output_contract": "OBSIDIA_IR_L2_STRUCTURAL_V1",
        "authority": "KX108_ONLY",
    },
    {
        "id": "CAP-GOVERNANCE-RUNTIME",
        "version": "1.0",
        "owner_module": "obsidia_governance_runtime_v1.py",
        "input_contract": "SIGMA_TOOLING_OR_MERKLE",
        "output_contract": "KX108_READONLY_ENVELOPE",
        "authority": "KX108_ONLY",
    },
    {
        "id": "CAP-RAGNAROK-EXTERNAL",
        "version": "0.0",
        "owner_module": "__NOT_PRESENT_RAGNAROK__",
        "input_contract": "NONE",
        "output_contract": "NONE",
        "authority": "KX108_ONLY",
    },
]


def get_codex3_capability_registry() -> dict[str, Any]:
    entries: list[dict[str, Any]] = []
    available_count = 0
    missing_count = 0
    for spec in _CODEX3_SPECS:
        p: Path = ASSEMBLY_ROOT / spec["owner_module"]
        exists = p.exists() and p.is_file()
        if exists:
            available_count += 1
            sha = hashlib.sha256(p.read_bytes()).hexdigest()
            state = "Capacité native disponible"
            conn_state = "READONLY_CONNECTED"
        else:
            missing_count += 1
            sha = "UNAVAILABLE"
            state = "Fonctionnalité non construite"
            conn_state = "NOT_CONNECTED"
        entries.append({
            "id": spec["id"],
            "version": spec["version"],
            "input_contract": spec["input_contract"],
            "output_contract": spec["output_contract"],
            "owner_module": spec["owner_module"],
            "interface_available": exists,
            "applicable_authority": spec["authority"],
            "connection_state": conn_state,
            "availability_level": state,
            "last_proof": sha,
        })
    return {
        "schema": "OBSIDIA_CODEX3_CONVERGENCE_REGISTRY_V4",
        "codex_files_modified": False,
        "available_count": available_count,
        "missing_count": missing_count,
        "capabilities": entries,
    }


def inspect_build07_convergence(explicit_dir: Path | None = None) -> dict[str, Any]:
    """Check for future Codex 3 BUILD07 deliverables read-only; preserve NATIVE_BUILD07_PENDING if absent."""
    base = explicit_dir or ASSEMBLY_ROOT
    targets = [
        "P1_NATIVE_CAPABILITY_REGISTRY.json",
        "P1_AGY_INTEGRATION_CONTRACT.md",
        "P1_AGY_INTEGRATION_EXAMPLES.json",
    ]
    found: dict[str, Any] = {}
    for name in targets:
        p = base / name
        if p.exists() and p.is_file():
            found[name] = {
                "present": True,
                "path": str(p),
                "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
            }
        else:
            found[name] = {"present": False, "status": "NATIVE_BUILD07_PENDING"}

    all_present = all(v["present"] for v in found.values())
    v4_reg = get_codex3_capability_registry()
    return {
        "schema": "OBSIDIA_CODEX3_BUILD07_CONVERGENCE_V5",
        "build07_status": "BUILD07_READONLY_CONSUMED" if all_present else "NATIVE_BUILD07_PENDING",
        "codex_files_modified": False,
        "build07_artifacts": found,
        "v4_readonly_connected_preserved": v4_reg["available_count"],
        "correspondence_matrix": [
            {
                "ui_feature": "Direction des missions & Contrats",
                "required_native": "BUILD07 Native Mission Governance",
                "found_native": "BUILD07" if all_present else "NATIVE_BUILD07_PENDING",
                "state": "READONLY_CONNECTED" if all_present else "En attente de qualification",
                "blocker": "NONE" if all_present else "Attend livraison Codex 3 P1_PRODUCT_BUILD07",
            },
            {
                "ui_feature": "Garde KX108 & Merkle & IR L2",
                "required_native": "ObsidiaGovernanceRuntime + 4A1 + IR L2",
                "found_native": "ObsidiaGovernanceRuntime",
                "state": "READONLY_CONNECTED",
                "blocker": "RELEASE = HOLD",
            },
        ],
    }
