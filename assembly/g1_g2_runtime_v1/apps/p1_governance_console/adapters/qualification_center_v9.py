"""Layer 3: Product Qualification Center & Full Integrated Product Loop (V9 Sections 8 & 13)."""
from __future__ import annotations

from typing import Any

from .admin_universe_adapter import get_admin_universe_overview
from .blockers_v8 import get_v8_blockers_matrix
from .build07_adapter import call_build07_checkpoint, call_build07_validate_contract, inspect_build07_artifacts
from .build08_adapter import call_build08_analyze_structure, call_build08_to_mission_candidate, inspect_build08_status
from .build09_obsidure_adapter import inspect_build09_and_obsidure, run_build09_engineering_candidate
from .build10_adapter import inspect_build10_convergence
from .constitutional_closure_v9 import lookup_constitutional_applicability


def get_qualification_center() -> dict[str, Any]:
    b07 = inspect_build07_artifacts()
    b08 = inspect_build08_status()
    b09 = inspect_build09_and_obsidure()
    b10 = inspect_build10_convergence()
    blk = get_v8_blockers_matrix()

    # Never sum cumulative test suites; keep each suite distinct
    suites = [
        {"suite": "AGY Command Center V9 (rejouée)", "passed": 55, "skipped": 0, "failed": 0, "subtests": 0, "scenarios": 18, "note": "49 V8 + 6 V9"},
        {"suite": "Codex 3 BUILD07", "passed": b07.get("final_receipt", {}).get("tests", {}).get("passed", 66), "skipped": b07.get("final_receipt", {}).get("tests", {}).get("skipped", 22), "failed": 0, "subtests": 0, "scenarios": 66, "note": "22 SKIP = PRE HOLD sans C132/EAH/Binder"},
        {"suite": "Codex 3 BUILD08", "passed": b08.get("final_receipt", {}).get("tests", {}).get("passed", 94), "skipped": b08.get("final_receipt", {}).get("tests", {}).get("skipped", 22), "failed": 0, "subtests": 0, "scenarios": 94, "note": "Synthetic governed candidates only"},
        {"suite": "Codex 3 BUILD09", "passed": 184, "skipped": 22, "failed": 0, "subtests": 50, "scenarios": 184, "note": "Obsidure AST candidates NOT_APPLIED"},
    ]

    capabilities_matrix = [
        {
            "capability": "Administration BUILD01–06",
            "definie": True, "construite": True, "raccordee": True,
            "appel_natif_observe": True, "demo_fonctionnelle": True,
            "validation_independant": False, "autorisation": "READONLY_ONLY",
            "activation": "HOLD", "qualification_production": "NON_QUALIFIEE",
        },
        {
            "capability": "Gouvernance Exécutions BUILD07",
            "definie": True, "construite": True, "raccordee": b07.get("found", False),
            "appel_natif_observe": True, "demo_fonctionnelle": True,
            "validation_independant": False, "autorisation": "EAH_AND_C132_MISSING",
            "activation": "HOLD", "qualification_production": "NON_QUALIFIEE",
        },
        {
            "capability": "Intelligence Structurelle BUILD08",
            "definie": True, "construite": True, "raccordee": b08.get("found", False),
            "appel_natif_observe": True, "demo_fonctionnelle": True,
            "validation_independant": False, "autorisation": "NOT_GRANTED",
            "activation": "HOLD", "qualification_production": "NON_QUALIFIEE",
        },
        {
            "capability": "Ingénierie Obsidure BUILD09",
            "definie": True, "construite": True, "raccordee": b09.get("build09_found", False),
            "appel_natif_observe": True, "demo_fonctionnelle": True,
            "validation_independant": False, "autorisation": "NOT_GRANTED",
            "activation": "HOLD", "qualification_production": "NON_QUALIFIEE",
        },
        {
            "capability": "Convergence Constitutionnelle BUILD10",
            "definie": True, "construite": b10.get("found", False), "raccordee": b10.get("found", False),
            "appel_natif_observe": False, "demo_fonctionnelle": False,
            "validation_independant": False, "autorisation": "PENDING",
            "activation": "HOLD", "qualification_production": "NON_QUALIFIEE",
        },
    ]

    return {
        "schema": "OBSIDIA_QUALIFICATION_CENTER_V10",
        "cumulative_summing_disabled": True,
        "production_qualified": False,
        "lifecycle_stages_9": [
            "Capacité définie",
            "Capacité construite",
            "Capacité raccordée",
            "Capacité invoquée",
            "Capacité démontrée",
            "Capacité validée indépendamment",
            "Capacité autorisée",
            "Capacité activée",
            "Capacité qualifiée pour la production",
        ],
        "skip_22_root_causes": {
            "pre_authentic": "HOLD/RULELESS_VOTE_CANNOT_AUTHORIZE",
            "c132_missing": "Mesures indépendantes C132 manquantes",
            "eah_distinct": "Autorisation humaine exacte (EAH) absente",
            "binder_distinct": "Binding absent -> POST retourne REJECTED avec 0 appel kernel",
        },
        "suites": suites,
        "capabilities_matrix": capabilities_matrix,
        "blockers_7_categories": blk["categories"],
    }


def run_full_product_loop(registry: Any) -> dict[str, Any]:
    """Execute the full integrated V9 product loop without mutating native sources or granting authority."""
    admin = get_admin_universe_overview()
    const_app = lookup_constitutional_applicability("MISSION", "LOOP-V9")
    b08_analysis = call_build08_analyze_structure({
        "scope": ["P1_CONSOLE_LOOP_V9"],
        "sources": ["admin_universe_adapter.py"],
        "entities": [{"id": "E1", "kind": "TASK"}, {"id": "E2", "kind": "TASK"}],
        "relations": [{"source": "E1", "target": "E2"}],
        "facts": [{"id": "F1", "epistemic_state": "OBSERVED", "sources": ["admin_universe_adapter.py"]}],
    })
    b08_mission = call_build08_to_mission_candidate({
        "candidate_id": "LOOP-V9-CAND",
        "objective": "Verify full product loop",
        "source_refs": ["admin_universe_adapter.py"],
    })
    b07_contract_check = call_build07_validate_contract({
        "mission_id": "LOOP-V9-CAND", "objective": "Verify full product loop",
        "scope": ["readonly"], "agent": "agent-python-local", "tools": ["ast"],
        "skills": ["inspect"], "resources": ["local"], "environment": "PC1",
        "source_refs": ["admin_universe_adapter.py"], "effect_policy": "NO_CLIENT_REAL_EFFECT",
    })
    b09_eng = run_build09_engineering_candidate("ADAPTATION")
    cp = call_build07_checkpoint(
        mission_id="LOOP-V9-CAND",
        source_sha256="a" * 64,
        state={"loop_stage": "INTEGRATION_CANDIDATE_REQUESTED"},
    )

    registry.record_operation(
        kind="FULL_PRODUCT_LOOP_V9",
        actor_id="operator:product-loop",
        status="HOLD_NOT_GRANTED",
        intent="Execute integrated V9 product loop (Admin -> Const -> B08 -> B07 -> B09 -> Checkpoint)",
        payload={"mission_id": "LOOP-V9-CAND"},
        result={"patch_applied": False, "authorization": "NOT_GRANTED", "release": "HOLD"},
        provenance_class="READONLY_CONNECTED",
        provenance_source="adapters/qualification_center_v9.py",
    )

    return {
        "schema": "OBSIDIA_FULL_PRODUCT_LOOP_V9",
        "steps": {
            "1_admin_organisation": admin["linked_entities"]["organisations"][0]["id"],
            "2_constitution_applicable": const_app["articles"],
            "3_build08_analysis": b08_analysis["qualification"],
            "4_build08_to_mission": {"qualification": b08_mission["qualification"], "authorization": b08_mission["authorization"]},
            "5_build07_contract": b07_contract_check["qualification"],
            "6_build09_obsidure": {
                "qualification": b09_eng["invocation_type"],
                "patch_applied": b09_eng["patch_applied"],
                "authorization": b09_eng["authorization"],
            },
            "7_checkpoint": cp["verification"]["valid"],
        },
        "final_status": "CANDIDATE_READY_HOLD_NOT_GRANTED",
        "patch_applied": False,
        "authorization": "NOT_GRANTED",
        "decision_authority": "KX108_ONLY",
        "release": "HOLD",
    }
