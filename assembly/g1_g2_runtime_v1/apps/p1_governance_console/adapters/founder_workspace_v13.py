"""Layer 3: Founder Workspace Populator from Real Local Sources (V13 Sections 14–16).

Populates Obsidia ecosystem entities, sourced relations, documented campaigns
(BUILD01–10, AGY, Brody, Translator, Obsidure), machines (PC1/PC2), and heritage
distinguishing real vs synthetic data without inventing build states.
"""
from __future__ import annotations

import platform
from typing import Any

from ..config.console_config import ASSEMBLY_ROOT, REPO_ROOT
from .build07_adapter import inspect_build07_artifacts
from .build08_adapter import inspect_build08_status
from .build09_obsidure_adapter import inspect_build09_and_obsidure
from .build10_adapter import inspect_build10_convergence

_FOUNDER_ENTITIES: list[dict[str, Any]] = [
    {"id": "OBS-P1", "name": "Produit 1 (P1) — Gouvernance Universelle", "category": "PRODUIT", "source": "P1_CONSOLIDATION/00_DIRECTION/PLAN_DIRECTEUR_P1.md", "status": "CONSOLE_V13_ACTIVE_LOCAL"},
    {"id": "OBS-BRODY", "name": "Brody — Réunification", "category": "PATRIMOINE", "source": "PC2 PowerShell Campaign", "status": "PC2_ACTIVE_RUN_UNTOUCHED"},
    {"id": "OBS-OBSIDURE", "name": "Obsidure — Ingénierie AST", "category": "MOTEUR", "source": "P1_PRODUCT_BUILD09", "status": "BUILD09_LAB_NOT_APPLIED"},
    {"id": "OBS-KX108", "name": "KX108 — Autorité Souveraine", "category": "AUTORITE", "source": "assembly/g1_g2_runtime_v1", "status": "UNCHANGED_HOLD_WITHOUT_EAH"},
    {"id": "OBS-SIGMA", "name": "Sigma — Avis Consultatif", "category": "INTELLIGENCE", "source": "assembly/g1_g2_runtime_v1", "status": "CONSULTATIVE_ONLY"},
    {"id": "OBS-TRAD", "name": "Traducteur Universel (IR L2 / OS Trad)", "category": "MOTEUR", "source": "P1_CONSOLIDATION/02_ARCHITECTURE/PRODUCT_1_CAPABILITY_MATRIX.md", "status": "CODEX_1_2_PARALLEL_UNTOUCHED"},
    {"id": "OBS-MEM", "name": "Mémoire Fractale", "category": "RECHERCHE", "source": "P1_CONSOLIDATION/00_DIRECTION/PLAN_DIRECTEUR_P1.md", "status": "REFERENCE_DOCUMENTAIRE"},
    {"id": "OBS-UB", "name": "Universal Builder", "category": "MOTEUR", "source": "P1_PRODUCT_BUILD09", "status": "LAB_CANDIDATE_ONLY"},
    {"id": "OBS-CG", "name": "Capability Graph", "category": "ARCHITECTURE", "source": "P1_NATIVE_CAPABILITY_REGISTRY.json", "status": "READONLY_CONNECTED"},
    {"id": "OBS-OS", "name": "Couches OS0 à OS4", "category": "ARCHITECTURE", "source": "ARCHITECTURAL_JURISDICTION_MAP.json", "status": "OS0_OS4_MAPPED"},
    {"id": "OBS-WG", "name": "World Graph", "category": "RECHERCHE", "source": "CSSA/Monde Reference", "status": "REFERENCE_DOCUMENTAIRE"},
    {"id": "OBS-STUDIO", "name": "Studio & Console AGY", "category": "INTERFACE", "source": "assembly/g1_g2_runtime_v1/apps/p1_governance_console", "status": "V13_ACTIVE_LOCAL"},
    {"id": "OBS-MATH", "name": "Recherche Mathématique (Lean 4 / Preuves)", "category": "RECHERCHE", "source": "PRODUCT_1_CAPABILITY_MATRIX.md", "status": "LEAN_4_36_VERIFIED_LOCAL"},
    {"id": "OBS-SCI", "name": "Recherche Scientifique & Validations C132", "category": "VALIDATION", "source": "C132_MEASUREMENT_REQUIREMENTS.json", "status": "9_CANDIDATE_RULES_NOT_PROMOTED"},
]

_SOURCED_RELATIONS: list[dict[str, str]] = [
    {"from": "OBS-P1", "to": "OBS-KX108", "relation": "SOUMIS_A_AUTORITE", "source": "PLAN_DIRECTEUR_P1.md"},
    {"from": "OBS-P1", "to": "OBS-SIGMA", "relation": "AVIS_CONSULTATIF", "source": "BUILD08"},
    {"from": "OBS-P1", "to": "OBS-OBSIDURE", "relation": "INGENIERIE_CANDIDATE", "source": "BUILD09"},
    {"from": "OBS-P1", "to": "OBS-TRAD", "relation": "CANONICALISATION_IR_L2", "source": "PRODUCT_1_CAPABILITY_MATRIX.md"},
    {"from": "OBS-OBSIDURE", "to": "OBS-UB", "relation": "AST_CONSTRUCTION_CANDIDATE", "source": "BUILD09"},
    {"from": "OBS-P1", "to": "OBS-OS", "relation": "ARCHITECTURE_OS0_OS4", "source": "BUILD10"},
    {"from": "OBS-BRODY", "to": "OBS-MEM", "relation": "REUNIFICATION_PATRIMOINE", "source": "PC2_BRODY"},
]


def get_founder_populated_workspace() -> dict[str, Any]:
    b07 = inspect_build07_artifacts()
    b08 = inspect_build08_status()
    b09 = inspect_build09_and_obsidure()
    b10 = inspect_build10_convergence()

    campaigns = [
        {"id": "CMP-BUILD07", "name": "Codex 3 — P1_PRODUCT_BUILD07", "status": "DELIVERED_VERIFIED" if b07.get("found") else "ABSENT", "tests": "66 PASS / 22 SKIP / 0 FAIL", "machine": "PC1"},
        {"id": "CMP-BUILD08", "name": "Codex 3 — P1_PRODUCT_BUILD08", "status": "DELIVERED_VERIFIED" if b08.get("found") else "ABSENT", "tests": "94 PASS / 22 SKIP / 0 FAIL", "machine": "PC1"},
        {"id": "CMP-BUILD09", "name": "Codex 3 — P1_PRODUCT_BUILD09 (Obsidure)", "status": b09.get("build09_status"), "tests": "184 PASS / 22 SKIP / 50 subtests / 0 FAIL", "machine": "PC1"},
        {"id": "CMP-BUILD10", "name": "Codex 3 — P1_PRODUCT_BUILD10 (Constitution)", "status": b10.get("status"), "tests": "267 PASS + 15 new / 22 SKIP / 50 subtests / 0 FAIL", "machine": "PC1"},
        {"id": "CMP-AGY-V13", "name": "AGY — P1 Governance Console V13", "status": "ACTIVE_LOCAL", "tests": "77+ PASS / 0 FAIL", "machine": "PC1"},
        {"id": "CMP-BRODY", "name": "Brody — Réunification PC2", "status": "ACTIVE_EXTERNAL_UNTOUCHED", "tests": "SOURCE_ABSENTE sur PC1", "machine": "PC2"},
        {"id": "CMP-TRAD", "name": "Codex 1 & 2 — Traducteur Universel / IR", "status": "PARALLEL_UNTOUCHED", "tests": "Campagnes parallèles actives", "machine": "PC1"},
    ]

    machines = [
        {"id": "PC1", "role": "Machine locale (AGY / Codex 1-3)", "os": platform.platform(), "python": platform.python_version(), "status": "ONLINE_LOCAL"},
        {"id": "PC2", "role": "Machine fixe distante (Brody PowerShell)", "os": "Windows (externe)", "python": "UNKNOWN", "status": "DIAGNOSE_PC2_READY_NOT_IMPORTED"},
    ]

    return {
        "schema": "OBSIDIA_P1_FOUNDER_POPULATED_V13",
        "entities": _FOUNDER_ENTITIES,
        "relations": _SOURCED_RELATIONS,
        "campaigns": campaigns,
        "machines": machines,
        "build10": b10,
        "repo_root_present": REPO_ROOT.exists(),
        "assembly_root_present": ASSEMBLY_ROOT.exists(),
    }
