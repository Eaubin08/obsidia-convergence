"""Layer 3: Constitutional Reconciliation & Cross-Universe Applicability V10 (Sections 4 & 5).

Reconciles V9 constitutional corpus observations against BUILD10 native registries
when available, without merging distinct items or fabricating missing native proofs.
Distinguishes A..H qualification levels across 15 product entity types.
"""
from __future__ import annotations

import json
from typing import Any

from .build10_adapter import BUILD10_DIR, inspect_build10_convergence
from .constitutional_closure_v9 import get_constitutional_corpus_closure

QUALIFICATION_LEVELS_A_TO_H: list[dict[str, str]] = [
    {"code": "A", "label": "Relation documentaire", "sovereign": "FALSE"},
    {"code": "B", "label": "Rattachement contractuel", "sovereign": "FALSE"},
    {"code": "C", "label": "Contrôle natif identifié", "sovereign": "FALSE"},
    {"code": "D", "label": "Contrôle natif invoqué", "sovereign": "FALSE"},
    {"code": "E", "label": "Refus natif observé", "sovereign": "NATIVE_OBSERVED"},
    {"code": "F", "label": "Démonstration fonctionnelle", "sovereign": "LAB_ONLY"},
    {"code": "G", "label": "Qualification indépendante", "sovereign": "C132_REQUIRED"},
    {"code": "H", "label": "Autorisation réelle", "sovereign": "KX108_EAH_REQUIRED"},
]

_ENTITY_APPLICABILITY_V10: dict[str, dict[str, Any]] = {
    "ORGANIZATION": {
        "articles": ["ART-29", "ART-31", "ART-32", "ART-56"],
        "laws": ["LAW-SEPARATION-POUVOIRS"],
        "rules": ["RULE-ORG-NON-OVERRIDE"],
        "invariants": ["FRONTEND_AUTHORITY=NONE"],
        "max_level_observed": "A",
        "note": "Une organisation ne peut neutraliser les invariants P1.",
    },
    "ACTOR": {
        "articles": ["ART-31", "ART-32", "ART-56", "ART-77"],
        "laws": ["LAW-SEPARATION-POUVOIRS"],
        "rules": ["RULE-KX108"],
        "invariants": ["KX108_ONLY=TRUE"],
        "max_level_observed": "B",
        "note": "Casquettes individuelles/organisationnelles et mandats bornés.",
    },
    "RESPONSIBILITY": {
        "articles": ["ART-31", "ART-56"],
        "laws": ["LAW-SEPARATION-POUVOIRS"],
        "rules": ["RULE-ORG-NON-OVERRIDE"],
        "invariants": ["KX108_ONLY=TRUE"],
        "max_level_observed": "A",
        "note": "Responsabilité rattachée à un mandat vérifiable.",
    },
    "MANDATE": {
        "articles": ["ART-31", "ART-32", "ART-77"],
        "laws": ["LAW-SEPARATION-POUVOIRS"],
        "rules": ["RULE-KX108"],
        "invariants": ["KX108_ONLY=TRUE"],
        "max_level_observed": "C",
        "note": "Mandat natif C655 vérifié en lecture.",
    },
    "DELEGATION": {
        "articles": ["ART-32", "ART-77"],
        "laws": ["LAW-SEPARATION-POUVOIRS"],
        "rules": ["RULE-KX108"],
        "invariants": ["KX108_ONLY=TRUE"],
        "max_level_observed": "A",
        "note": "Toute délégation reste bornée et révocable.",
    },
    "MISSION": {
        "articles": ["ART-6", "ART-7", "ART-29", "ART-84"],
        "laws": ["LAW-NON-BYPASS"],
        "rules": ["RULE-KX108", "RULE-SIGMA"],
        "invariants": ["KX108_ONLY=TRUE", "CONSTITUTION_MUTATION=FALSE"],
        "max_level_observed": "D",
        "note": "Contrat versionné BUILD07 non modifiable unilatéralement.",
    },
    "TASK": {
        "articles": ["ART-6", "ART-29"],
        "laws": ["LAW-NON-BYPASS"],
        "rules": ["RULE-KX108"],
        "invariants": ["FRONTEND_AUTHORITY=NONE"],
        "max_level_observed": "D",
        "note": "Tâche liée au contrat de mission et aux dépendances.",
    },
    "OPERATION": {
        "articles": ["ART-2", "ART-6", "ART-91", "ART-99"],
        "laws": ["LAW-NON-BYPASS"],
        "rules": ["RULE-KX108"],
        "invariants": ["KX108_ONLY=TRUE", "NO_CLIENT_REAL_EFFECT=TRUE"],
        "max_level_observed": "E",
        "note": "Admissibilité exclusive KX108_ONLY; refus natif observé sans EAH/C132.",
    },
    "TOOL": {
        "articles": ["ART-6", "ART-91"],
        "laws": ["LAW-NON-BYPASS"],
        "rules": ["RULE-KX108"],
        "invariants": ["NO_CLIENT_REAL_EFFECT=TRUE"],
        "max_level_observed": "C",
        "note": "Outil recensé sans auto-exécution non autorisée.",
    },
    "AGENT": {
        "articles": ["ART-29", "ART-31", "ART-56"],
        "laws": ["LAW-SEPARATION-POUVOIRS"],
        "rules": ["RULE-KX108"],
        "invariants": ["FRONTEND_AUTHORITY=NONE"],
        "max_level_observed": "B",
        "note": "Exécutant non souverain; continuité inter-agents sans altérer le contrat.",
    },
    "RESOURCE": {
        "articles": ["ART-6", "ART-29"],
        "laws": ["LAW-NON-BYPASS"],
        "rules": ["RULE-KX108"],
        "invariants": ["NO_CLIENT_REAL_EFFECT=TRUE"],
        "max_level_observed": "C",
        "note": "Ressource locale/distante distinguant présence, connexion et autorisation.",
    },
    "OPTIMIZATION": {
        "articles": ["ART-4", "ART-7", "ART-10"],
        "laws": ["LAW-CONSERVATION"],
        "rules": ["RULE-SIGMA"],
        "invariants": ["SIGMA_AUTHORITY=CONSULTATIVE_ONLY"],
        "max_level_observed": "D",
        "note": "Analyse consultative BUILD08 sans autorisation automatique.",
    },
    "ENGINEERING_CONTRACT": {
        "articles": ["ART-2", "ART-6", "ART-91"],
        "laws": ["LAW-NON-BYPASS", "LAW-CONSERVATION"],
        "rules": ["RULE-KX108"],
        "invariants": ["OBSIDURE_SOVEREIGNTY=NONE"],
        "max_level_observed": "F",
        "note": "BUILD09 en laboratoire: patch NOT_APPLIED, autorisation NOT_GRANTED.",
    },
    "CANDIDATE_PATCH": {
        "articles": ["ART-2", "ART-6", "ART-91"],
        "laws": ["LAW-CONSERVATION", "LAW-NON-BYPASS"],
        "rules": ["RULE-KX108"],
        "invariants": ["NO_CLIENT_REAL_EFFECT=TRUE"],
        "max_level_observed": "F",
        "note": "Contrôle CandidatePatchSpec sans écriture sur sources réelles.",
    },
    "PROOF": {
        "articles": ["ART-6", "ART-35", "ART-91"],
        "laws": ["LAW-TRACABILITE"],
        "rules": ["RULE-KX108"],
        "invariants": ["KX108_ONLY=TRUE"],
        "max_level_observed": "E",
        "note": "Preuve tracée vers mission/opération sans auto-certification.",
    },
}


def get_constitutional_reconciliation() -> dict[str, Any]:
    """Reconcile V9 corpus counters against BUILD10 when available."""
    closure = get_constitutional_corpus_closure()
    b10 = inspect_build10_convergence()
    v9_counts = closure["category_counters"]

    build10_counts: dict[str, Any] = {}
    reconciliation_rows: list[dict[str, Any]] = []

    if b10["found"]:
        reg_path = BUILD10_DIR / "LAWS_RULES_INVARIANTS_REGISTRY.json"
        if reg_path.exists():
            try:
                data = json.loads(reg_path.read_text(encoding="utf-8-sig"))
                build10_counts = data.get("counts", {})
            except Exception:
                build10_counts = {"error": "JSON_READ_ERROR"}

    categories = [
        ("articles_1_to_99", "Articles 1 à 99"),
        ("articles_bis_to_septies", "Dispositions bis à septies"),
        ("dispositions_section", "Section Dispositions"),
        ("constituent_decisions_d1_d12", "Décisions constituantes D1–D12"),
        ("structural_laws", "Lois structurelles"),
        ("native_rules", "Règles natives"),
        ("invariants", "Invariants"),
        ("layers_os0_os4", "Couches OS0–OS4"),
        ("organs", "Organes constitutionnels"),
    ]
    for key, label in categories:
        v9_val = v9_counts.get(key, 0)
        b10_val = build10_counts.get(key) if b10["found"] else None
        if not b10["found"]:
            status = "INACCESSIBLE_SOURCE_BUILD10"
        elif b10_val == v9_val:
            status = "IDENTICAL"
        elif b10_val is None:
            status = "MISSING_IN_BUILD10"
        else:
            status = "COUNT_DELTA_REVIEW_REQUIRED"
        reconciliation_rows.append({
            "category_key": key,
            "label": label,
            "v9_observed": v9_val,
            "build10_native": b10_val,
            "reconciliation_status": status,
        })

    return {
        "schema": "OBSIDIA_CONSTITUTIONAL_RECONCILIATION_V10",
        "build10_status": b10["status"],
        "reconciliation_mode": "BUILD10_CONVERGED" if b10["found"] else "BUILD10_UNAVAILABLE_V9_BASELINE_ONLY",
        "v9_counters_are_observations_not_ceiling": True,
        "constitution_mutation_allowed": False,
        "rows": reconciliation_rows,
        "absent_v03_sources": closure["absent_sources"],
        "v03_sources_verified": len([s for s in closure["v03_sources"] if s.get("present")]),
    }


def lookup_applicability_v10(kind: str, ref: str = "") -> dict[str, Any]:
    """Return sourced applicability for 15 product entity types with A..H level."""
    k = kind.upper().strip()
    matched = _ENTITY_APPLICABILITY_V10.get(k)
    if not matched:
        return {
            "ok": False,
            "status": "INDETERMINATE",
            "kind": k,
            "ref": ref,
            "supported_kinds": list(_ENTITY_APPLICABILITY_V10.keys()),
            "is_native_control_invocation": False,
        }
    level_code = matched["max_level_observed"]
    level_info = next((x for x in QUALIFICATION_LEVELS_A_TO_H if x["code"] == level_code), QUALIFICATION_LEVELS_A_TO_H[0])
    return {
        "ok": True,
        "kind": k,
        "ref": ref,
        "qualification_level": level_info,
        "levels_taxonomy": QUALIFICATION_LEVELS_A_TO_H,
        "is_native_control_invocation": level_code in {"D", "E"},
        **matched,
    }
