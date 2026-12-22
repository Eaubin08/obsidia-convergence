"""Layer 3: Live read-only probe of all native Obsidia P1 organs (Section 3)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from ..config.console_config import ASSEMBLY_ROOT, REPO_ROOT


_ORGAN_SPECS: list[dict[str, Any]] = [
    {"id": "product_intake", "name": "Product Intake", "rel_path": "obsidia_organization_admin_intake_v1.py", "family": "INTAKE"},
    {"id": "company_model", "name": "Company Model (C1)", "rel_path": "periphery/company_model_v0.py", "family": "MODEL"},
    {"id": "genesis", "name": "Genesis", "rel_path": "scripts/obsidia_founder_genesis_candidate_v1.py", "family": "CONSTITUTION"},
    {"id": "g4p_g4q", "name": "G4P / G4Q", "rel_path": "scripts/obsidia_p1_genesis_g4q_v1.py", "family": "GATES"},
    {"id": "c655_mandates", "name": "C655 — Mandats", "rel_path": "scripts/obsidia_p1_admin_cli_v1.py", "family": "MANDATES"},
    {"id": "c675_merkle", "name": "C675 — Merkle", "rel_path": "proofs/audit_merkle_readonly_4a1.py", "family": "PROOFS"},
    {"id": "c875_jurisdictions", "name": "C875 — Juridictions", "rel_path": "scripts/obsidia_constitutional_jurisdiction_v1.py", "family": "JURISDICTION"},
    {"id": "c132_independent", "name": "C132 — Vérification indépendante", "rel_path": "periphery/ecom_attestation.py", "family": "VERIFICATION"},
    {"id": "sigma", "name": "Sigma (GuardX108)", "rel_path": "sigma/guard.py", "family": "ADVISORY"},
    {"id": "meta", "name": "META / Governance Runtime", "rel_path": "obsidia_governance_runtime_v1.py", "family": "RUNTIME"},
    {"id": "pre_post", "name": "PRE / POST", "rel_path": "scripts/obsidia_kx108_pre_execution_evidence_adapter_v0.py", "family": "CAUSALITY"},
    {"id": "kx108", "name": "KX108 (Autorité Souveraine)", "rel_path": "scripts/obsidia_kx108_decision_store.py", "family": "SOVEREIGN_GATE"},
    {"id": "binder", "name": "Binder (OS Authority Bindings)", "rel_path": "scripts/obsidia_os_authority_bindings_v1.py", "family": "BINDING"},
    {"id": "writer", "name": "Writer (HOLD)", "rel_path": "scripts/obsidia_governed_writer_v1.py", "family": "EXECUTION_HOLD"},
    {"id": "obsidure", "name": "Obsidure", "rel_path": "obsidure_governed_boundary_v1.py", "family": "REPAIR_INTAKE"},
    {"id": "f10", "name": "F10 (Consolidation)", "rel_path": "P1_CONSOLIDATION", "family": "CONSOLIDATION", "from_repo": True},
    {"id": "os_trad", "name": "OS Trad", "rel_path": "obsidia_product_translator_v1.py", "family": "TRANSLATOR"},
    {"id": "ir", "name": "IR (L2 Structural)", "rel_path": "obsidia_ir_l2_v1.py", "family": "TRANSLATOR"},
    {"id": "os_reverse", "name": "OS Reverse", "rel_path": "contracts/REVERSE_OS_INTERLANGUAGE_CANON_V1", "family": "TRANSLATOR"},
    {"id": "registres", "name": "Registres de capacités", "rel_path": "obsidia_os4_registry_binding_v1.py", "family": "REGISTRY"},
    {"id": "audit_replay", "name": "Audit et Replay", "rel_path": "scripts/obsidia_canonical_receipt_replay_v1.py", "family": "AUDIT"},
    {"id": "cli_api", "name": "CLI et API natives", "rel_path": "obsidia_governance_cli_v1.py", "family": "INTERFACE"},
    {"id": "ragnarok", "name": "Ragnarok", "rel_path": "__NOT_CONNECTED_RAGNAROK__", "family": "EXTERNAL"},
]


def probe_native_organs() -> list[dict[str, Any]]:
    """Probe real presence of native organs on disk without executing or mutating them."""
    results: list[dict[str, Any]] = []
    for spec in _ORGAN_SPECS:
        base = REPO_ROOT if spec.get("from_repo") else ASSEMBLY_ROOT
        target: Path = base / spec["rel_path"]
        exists = target.exists()
        if spec["id"] == "ragnarok":
            status = "NOT_CONNECTED"
            mode = "UNAVAILABLE"
        elif spec["id"] == "writer":
            status = "AVAILABLE_HOLD_ONLY" if exists else "UNAVAILABLE"
            mode = "HOLD_NO_MUTATION"
        elif exists:
            status = "AVAILABLE_READONLY"
            mode = "READ_ONLY_CONNECTED"
        else:
            status = "UNAVAILABLE"
            mode = "MISSING"
        results.append({
            "id": spec["id"],
            "name": spec["name"],
            "family": spec["family"],
            "status": status,
            "mode": mode,
            "present": exists,
            "relative_path": spec["rel_path"],
            "provenance_class": "REAL_NATIVE" if exists else "NOT_CONNECTED",
        })
    return results
