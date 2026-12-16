"""Layer 3: V11 Product Realignment Adapter (White Paper First, Client & Founder Workspaces).

Grounds the console in canonical P1 product sources:
- P1_CONSOLIDATION/00_DIRECTION/PLAN_DIRECTEUR_P1.md
- P1_CONSOLIDATION/02_ARCHITECTURE/PRODUCT_1_CAPABILITY_MATRIX.md
- Sources referenced by commit/name (explicitly marked if absent locally)

Preserves all invariants: KX108_ONLY, FRONTEND_AUTHORITY=NONE, NO_CLIENT_REAL_EFFECT=TRUE.
"""
from __future__ import annotations

import hashlib
from typing import Any

from ..config.console_config import REPO_ROOT
from .build07_adapter import call_build07_validate_contract, inspect_build07_artifacts
from .build08_adapter import call_build08_analyze_structure, call_build08_to_mission_candidate
from .build09_obsidure_adapter import run_build09_engineering_candidate
from .constitutional_reconciliation_v10 import lookup_applicability_v10

CANONICAL_PRODUCT_SOURCES = (
    {"id": "SRC-PLAN-DIR", "name": "PLAN_DIRECTEUR_P1.md", "rel_path": "P1_CONSOLIDATION/00_DIRECTION/PLAN_DIRECTEUR_P1.md"},
    {"id": "SRC-CAP-MAT", "name": "PRODUCT_1_CAPABILITY_MATRIX.md", "rel_path": "P1_CONSOLIDATION/02_ARCHITECTURE/PRODUCT_1_CAPABILITY_MATRIX.md"},
    {"id": "SRC-CONST-V03", "name": "OBSIDIA_01_Constitution_P1_V0.3.docx", "rel_path": "P1_CONSOLIDATION/03_CONSTITUTION/SOURCES_REFERENCE_V03/OBSIDIA_01_Constitution_P1_V0.3.docx"},
    {"id": "SRC-GOV-DEF", "name": "PRODUCT_1_GOVERNANCE_DEFINITION.md", "rel_path": "PRODUCT_1_GOVERNANCE_DEFINITION.md", "git_ref": "commit 9a303712"},
    {"id": "SRC-COMM-PERIM", "name": "PRODUCT_1_PERIMETRE_FONCTIONNEL_COMMERCIAL_2026-12-09.md", "rel_path": "PRODUCT_1_PERIMETRE_FONCTIONNEL_COMMERCIAL_2026-12-09.md", "git_ref": "commit 8215e4d4"},
    {"id": "SRC-DOC-MAITRE", "name": "OBSIDIA_P1_DOCUMENT_MAITRE_V0.1_CORRIGE.docx", "rel_path": "OBSIDIA_P1_DOCUMENT_MAITRE_V0.1_CORRIGE.docx"},
)

COMMERCIAL_LEVELS: list[dict[str, str]] = [
    {
        "level": "NIVEAU_1",
        "title": "Gouvernance universelle des infrastructures existantes",
        "scope": "Gouverner organisation, collaborateurs, logiciels, agents IA, API, MCP, données et processus sans remplacer les outils du client.",
        "commercial_status": "PRIORITE_PREMIERE_COMMERCIALISATION",
    },
    {
        "level": "NIVEAU_2",
        "title": "Intelligence organisationnelle et optimisation universelle",
        "scope": "Comprendre l'organisation, diagnostiquer coûts/délais/dépendances/risques, proposer des améliorations et mesurer.",
        "commercial_status": "INCLUS_PREMIERE_SORTIE_PROFONDEUR_PROGRESSIVE",
    },
    {
        "level": "NIVEAU_3",
        "title": "Autonomie infrastructurelle progressive",
        "scope": "Préparer construction d'outils, connecteurs, adaptations, réparations et automatisations via Obsidure.",
        "commercial_status": "CAPACITES_BORNEES_AUTONOMIE_TOTALE_NON_ACQUISE",
    },
]

_WHITE_PAPER_MAPPING_15: list[dict[str, Any]] = [
    {"id": 1, "level": "NIVEAU_1", "commercial_feature": "Product Intake, IR L2 & Adaptateurs structurels", "user_journey": "Décrire un besoin / importer un document", "native_capability": "product-intake + IR L2", "ui_view": "client_home / heritage", "qualification": "LAB_LOCAL_VERIFIED", "blocker": "API client multi-tenant & EAH"},
    {"id": 2, "level": "NIVEAU_1", "commercial_feature": "Traduction d'intentions en contrats canoniques", "user_journey": "Formuler un objectif en langage naturel ou guidé", "native_capability": "BUILD07 validate_mission_contract", "ui_view": "client_operations / missions", "qualification": "NATIVE_CALL_OBSERVED", "blocker": "Authentification identité/juridiction"},
    {"id": 3, "level": "NIVEAU_1", "commercial_feature": "Traducteurs industriels & transformations natives", "user_journey": "Explorer ou convertir un format supporté", "native_capability": "OS Trad / OS Reverse / Pillow / AST", "ui_view": "translator", "qualification": "LOCAL_SUBSET_ONLY", "blocker": "Traducteur universel complet en cours (Codex 1/2)"},
    {"id": 4, "level": "NIVEAU_1", "commercial_feature": "Administration des organisations", "user_journey": "Déclarer mon organisation, services et équipes", "native_capability": "BUILD01-06 Company Model C1", "ui_view": "client_org / constitutional", "qualification": "READONLY_CONNECTED", "blocker": "Écriture souveraine / EAH"},
    {"id": 5, "level": "NIVEAU_1", "commercial_feature": "Utilisateurs, fonctions, responsabilités & mandats", "user_journey": "Déclarer collaborateurs, rôles et restrictions", "native_capability": "C655 / C875 / Casquettes", "ui_view": "client_org / constitutional", "qualification": "CANDIDATE_LAB", "blocker": "Preuves d'identité & C875"},
    {"id": 6, "level": "NIVEAU_1", "commercial_feature": "Délégation de tâches et missions", "user_journey": "Affecter une tâche à un collaborateur ou agent", "native_capability": "BUILD07 + Délégations bornées", "ui_view": "client_operations / missions", "qualification": "CANDIDATE_PREPARATION", "blocker": "Autorité délégante EAH"},
    {"id": 7, "level": "NIVEAU_1", "commercial_feature": "Automatisation gouvernée des processus", "user_journey": "Construire un processus visuel étape par étape", "native_capability": "Workflow validator + PRE/POST", "ui_view": "workflows", "qualification": "WORKFLOW_CANDIDATE_ONLY", "blocker": "Orchestration souveraine KX108/EAH"},
    {"id": 8, "level": "NIVEAU_2", "commercial_feature": "Intelligence organisationnelle & avis Sigma", "user_journey": "Décrire un problème (délais, coûts, blocages)", "native_capability": "BUILD08 analyze_structure + Sigma", "ui_view": "client_intelligence / diagnostics", "qualification": "NATIVE_CALL_OBSERVED", "blocker": "SIGMA_AUTHORITY=CONSULTATIVE_ONLY"},
    {"id": 9, "level": "NIVEAU_3", "commercial_feature": "Autonomie infrastructurelle via Obsidure", "user_journey": "Demander un outil, connecteur ou réparation", "native_capability": "BUILD09 OBSIDURE_NATIVE_EXECUTOR_V1", "ui_view": "client_autonomy / diagnostics", "qualification": "LAB_CANDIDATE_NOT_APPLIED", "blocker": "NOT_GRANTED / NOT_APPLIED"},
    {"id": 10, "level": "NIVEAU_1", "commercial_feature": "Centre de connexion des outils & agents", "user_journey": "Recenser CRM, ERP, API, MCP et agents IA", "native_capability": "Registre exécutants & MCP discovery", "ui_view": "client_connectors / agents", "qualification": "LOCAL_DISCOVERY_ONLY", "blocker": "Connecteurs SaaS externes NOT_CONNECTED"},
    {"id": 11, "level": "NIVEAU_1", "commercial_feature": "Binder & permissions d'exécution KX108", "user_journey": "Consulter ce qui est autorisé ou bloqué", "native_capability": "KX108 / PRE / Binder", "ui_view": "client_home / contracts", "qualification": "NATIVE_REFUSAL_OBSERVED", "blocker": "PRE HOLD + C132 + EAH + Binder"},
    {"id": 12, "level": "NIVEAU_1", "commercial_feature": "Interface Client & API pilotage", "user_journey": "Piloter depuis le navigateur local", "native_capability": "FastAPI P1 Console (127.0.0.1:8410)", "ui_view": "ALL", "qualification": "LOCAL_CONSOLE_VERIFIED", "blocker": "Déploiement multi-client / auth distante"},
    {"id": 13, "level": "NIVEAU_1", "commercial_feature": "Attentes, refus (HOLD) et reprise", "user_journey": "Comprendre un blocage et reprendre au checkpoint", "native_capability": "BUILD07 checkpoint + HOLD", "ui_view": "checkpoints / exceptions", "qualification": "VERIFIED_LOCAL", "blocker": "Reprise sous PRE authentique"},
    {"id": 14, "level": "NIVEAU_1", "commercial_feature": "Restitution des résultats et décisions", "user_journey": "Consulter les preuves sans JSON brut", "native_capability": "Return verifier + Qualification center", "ui_view": "executions / audit", "qualification": "VERIFIED_LOCAL", "blocker": "Politique confidentialité client"},
    {"id": 15, "level": "NIVEAU_1", "commercial_feature": "Audit, Merkle, C675 et Replay", "user_journey": "Vérifier la provenance et l'intégrité", "native_capability": "C675 / Merkle SHA-256 / Ledger", "ui_view": "audit", "qualification": "LOCAL_INTEGRITY_VERIFIED", "blocker": "Témoin externe anti-rollback"},
]

CLIENT_CONNECTOR_FAMILIES: list[dict[str, Any]] = [
    {"family": "CRM", "examples": ["Salesforce", "HubSpot"], "status": "NOT_CONNECTED_DOCUMENTARY_EXAMPLE", "auth_required": "OAuth2 / API Key (non configuré)"},
    {"family": "ERP", "examples": ["Odoo"], "status": "NOT_CONNECTED_DOCUMENTARY_EXAMPLE", "auth_required": "Token ERP (non configuré)"},
    {"family": "Comptabilité", "examples": ["Pennylane", "Sage"], "status": "NOT_CONNECTED_DOCUMENTARY_EXAMPLE", "auth_required": "Token comptable (non configuré)"},
    {"family": "Facturation", "examples": ["Stripe Billing", "Factur-X"], "status": "NOT_CONNECTED_DOCUMENTARY_EXAMPLE", "auth_required": "Clé API (non configurée)"},
    {"family": "E-commerce", "examples": ["Shopify", "WooCommerce"], "status": "NOT_CONNECTED_DOCUMENTARY_EXAMPLE", "auth_required": "Store Token (non configuré)"},
    {"family": "Marketing", "examples": ["Brevo", "Mailchimp"], "status": "NOT_CONNECTED_DOCUMENTARY_EXAMPLE", "auth_required": "API Key (non configurée)"},
    {"family": "Ressources humaines", "examples": ["Lucca", "PayFit"], "status": "NOT_CONNECTED_DOCUMENTARY_EXAMPLE", "auth_required": "Token RH (non configuré)"},
    {"family": "Gestion de projets", "examples": ["Notion", "Jira"], "status": "NOT_CONNECTED_DOCUMENTARY_EXAMPLE", "auth_required": "Workspace Token (non configuré)"},
    {"family": "Messagerie", "examples": ["Slack", "Teams", "SMTP"], "status": "NOT_CONNECTED_DOCUMENTARY_EXAMPLE", "auth_required": "Webhook / OAuth (non configuré)"},
    {"family": "Documents", "examples": ["DOCX", "PDF", "Markdown"], "status": "LOCAL_READONLY_AVAILABLE", "auth_required": "Périmètre local autorisé"},
    {"family": "Bases de données", "examples": ["SQLite"], "status": "LOCAL_READONLY_AVAILABLE", "auth_required": "Registre local borné"},
    {"family": "Automatisations", "examples": ["n8n", "Make"], "status": "NOT_CONNECTED_DOCUMENTARY_EXAMPLE", "auth_required": "Webhook signé (non configuré)"},
    {"family": "Agents IA", "examples": ["AGY", "Codex", "Claude", "Hermes", "Ollama", "Qwen"], "status": "DOCUMENTARY_OR_LOCAL_DETECTED", "auth_required": "Passerelle documentaire / API locale"},
    {"family": "API", "examples": ["OpenAPI / REST"], "status": "LOCAL_INSPECT_AVAILABLE", "auth_required": "Contrat OpenAPI"},
    {"family": "MCP", "examples": ["Serveurs MCP locaux"], "status": "NOT_CONNECTED", "auth_required": "Schéma MCP approuvé"},
    {"family": "Outils de développement", "examples": ["GitHub", "Python", "PowerShell"], "status": "LOCAL_READONLY_AVAILABLE", "auth_required": "Exécution bornée KX108"},
    {"family": "Logiciels spécialisés", "examples": ["Logiciels métier client"], "status": "NOT_CONNECTED_DOCUMENTARY_EXAMPLE", "auth_required": "Adaptateur candidat"},
    {"family": "Infrastructures physiques & industrielles", "examples": ["Automates / Capteurs"], "status": "NOT_QUALIFIED", "auth_required": "Qualification matérielle & C132"},
]

FOUNDER_ECOSYSTEM_SEED: list[dict[str, Any]] = [
    {"id": "ECO-P1", "name": "P1 — Moteur de gouvernance universelle", "category": "PRODUIT", "status": "CONSOLE_V11_ACTIVE_LOCAL", "authority": "KX108_ONLY"},
    {"id": "ECO-P2", "name": "P2 et produits déclarés", "category": "PRODUIT", "status": "DOCUMENTARY_REFERENCE_ONLY", "authority": "HOLD"},
    {"id": "ECO-BRODY", "name": "Brody — Réunification", "category": "PATRIMOINE", "status": "PC2_ACTIVE_RUN_UNTOUCHED", "authority": "BRODY_SOVEREIGNTY=NONE"},
    {"id": "ECO-OBSIDURE", "name": "Obsidure — Ingénierie AST", "category": "MOTEUR", "status": "BUILD09_LAB_NOT_APPLIED", "authority": "OBSIDURE_SOVEREIGNTY=NONE"},
    {"id": "ECO-KX108", "name": "KX108 — Autorité souveraine", "category": "AUTORITE", "status": "UNCHANGED_HOLD_WITHOUT_EAH", "authority": "KX108_ONLY"},
    {"id": "ECO-SIGMA", "name": "Sigma — Avis consultatif", "category": "INTELLIGENCE", "status": "CONSULTATIVE_ONLY", "authority": "SIGMA_AUTHORITY=CONSULTATIVE_ONLY"},
    {"id": "ECO-MEM", "name": "Mémoire fractale", "category": "RECHERCHE", "status": "REFERENCE_DOCUMENTAIRE", "authority": "HOLD"},
    {"id": "ECO-OS", "name": "Couches OS0 à OS4", "category": "ARCHITECTURE", "status": "OS0_OS4_MAPPED", "authority": "READONLY"},
    {"id": "ECO-TRAD", "name": "Traducteur universel (Codex 1/2)", "category": "MOTEUR", "status": "PARALLEL_CAMPAIGNS_UNTOUCHED", "authority": "HOLD"},
    {"id": "ECO-WG", "name": "World Graph", "category": "RECHERCHE", "status": "REFERENCE_DOCUMENTAIRE", "authority": "HOLD"},
]


def get_white_paper_mapping() -> dict[str, Any]:
    sources_checked: list[dict[str, Any]] = []
    for s in CANONICAL_PRODUCT_SOURCES:
        p = REPO_ROOT / s["rel_path"]
        exists = p.exists() and p.is_file()
        sources_checked.append({
            "id": s["id"],
            "name": s["name"],
            "rel_path": s["rel_path"],
            "present_locally": exists,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest() if exists else None,
            "status": "VERIFIED_LOCAL_SOURCE" if exists else "REFERENCED_IN_CANONICAL_DOCS_ABSENT_LOCALLY",
            "git_ref": s.get("git_ref", ""),
        })
    return {
        "schema": "OBSIDIA_P1_WHITE_PAPER_MAPPING_V11",
        "sources": sources_checked,
        "commercial_levels": COMMERCIAL_LEVELS,
        "features_count": len(_WHITE_PAPER_MAPPING_15),
        "features": _WHITE_PAPER_MAPPING_15,
    }


def process_client_goal_intake(goal_text: str, project_id: str = "PROJ-P1-GOV") -> dict[str, Any]:
    """Convert a client's natural-language goal into a canonical candidate operation + BUILD07 check."""
    text = (goal_text or "").strip()
    if not text:
        return {"ok": False, "reason": "GOAL_TEXT_REQUIRED"}
    goal_sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
    contract = {
        "mission_id": f"CLI-OP-{goal_sha[:8].upper()}",
        "objective": text,
        "scope": [project_id, "client_candidate_scope"],
        "agent": "agent-python-local",
        "tools": ["product-intake"],
        "skills": ["governance"],
        "resources": ["local"],
        "environment": "CLIENT_CANDIDATE",
        "source_refs": ["PLAN_DIRECTEUR_P1.md"],
        "effect_policy": "NO_CLIENT_REAL_EFFECT",
    }
    b07 = call_build07_validate_contract(contract)
    const = lookup_applicability_v10("MISSION", contract["mission_id"])
    return {
        "ok": True,
        "goal_text": text,
        "goal_sha256": goal_sha,
        "natural_language_understanding": "STRUCTURED_CANDIDATE_INTAKE_NOT_LINGUISTIC_AI",
        "contract_candidate": contract,
        "build07_validation": b07,
        "constitutional_context": const,
        "ux_4_questions": {
            "what_can_i_do": "Préparer, structurer et contrôler cette demande avant toute exécution.",
            "how": "Contrat canonique BUILD07 vérifié localement sans effet client réel.",
            "what_system_did": f"Canonicalisation déterministe ({contract['mission_id']}) + validation BUILD07.",
            "next_action": "Décomposer en étapes dans Mes opérations ou analyser via Intelligence (BUILD08).",
        },
        "authorization": "NOT_GRANTED",
        "release": "HOLD",
    }


def run_client_intelligence_diagnostic(problem_text: str, scope_items: list[str] | None = None) -> dict[str, Any]:
    """Run BUILD08 organizational intelligence on a client problem without inventing gains."""
    text = (problem_text or "").strip() or "Mes commandes prennent trop de temps."
    scopes = scope_items or ["Commandes", "Stocks", "Support"]
    entities = [{"id": f"ENT-{i+1}", "kind": "PROCESS_STEP", "label": s} for i, s in enumerate(scopes)]
    relations = [{"source": f"ENT-{i+1}", "target": f"ENT-{i+2}"} for i in range(max(0, len(entities) - 1))]
    analysis = call_build08_analyze_structure({
        "scope": scopes,
        "sources": ["client_declaration"],
        "entities": entities,
        "relations": relations,
        "facts": [{"id": "F-CLIENT-1", "epistemic_state": "OBSERVED", "sources": ["client_declaration"]}],
    })
    mission_cand = call_build08_to_mission_candidate({
        "candidate_id": f"OPT-{hashlib.sha256(text.encode()).hexdigest()[:6].upper()}",
        "objective": f"Optimiser : {text}",
        "scope": scopes,
    })
    return {
        "ok": True,
        "problem_text": text,
        "gains_fabricated": False,
        "sigma_authority": "CONSULTATIVE_ONLY",
        "build08_analysis": analysis,
        "mission_candidate": mission_cand,
        "ux_4_questions": {
            "what_can_i_do": "Diagnostiquer les dépendances et transformer une possibilité en mission candidate.",
            "how": "Analyse structurelle BUILD08 sur périmètre déclaré.",
            "what_system_did": "Constats structurels générés sans inventer de gains chiffrés.",
            "next_action": "Transformer la possibilité retenue en mission candidate.",
        },
    }


def run_client_autonomy_request(need_type: str, description: str) -> dict[str, Any]:
    """Non-developer client request routed to BUILD09 Obsidure lab candidate (NOT_APPLIED, NOT_GRANTED)."""
    mapping = {"OUTIL_MANQUANT": "CONSTRUCTION", "PANNE_A_REPARER": "REPAIR", "LOGICIEL_A_ADAPTER": "ADAPTATION"}
    mode = mapping.get(need_type.upper().strip(), "ADAPTATION")
    b09 = run_build09_engineering_candidate(mode)
    return {
        "ok": True,
        "need_type": need_type,
        "client_description": description,
        "plain_summary": (
            f"Proposition technique préparée en laboratoire ({mode}). "
            "Aucune modification n'a été appliquée à vos logiciels réels (NOT_APPLIED, NOT_GRANTED)."
        ),
        "technical_detail": b09,
        "patch_applied": False,
        "authorization": "NOT_GRANTED",
    }


def run_v11_demonstrator(demo_id: str) -> dict[str, Any]:
    """Execute one of the 6 White Paper demonstrators (A..F) with explicit SYNTHETIC tag."""
    d = demo_id.upper().strip()
    common_meta = {
        "demonstrator_id": d,
        "is_synthetic_demonstrator": True,
        "real_client_exploitation": False,
        "authorization": "NOT_GRANTED",
        "release": "HOLD",
    }
    if d == "A":
        res = process_client_goal_intake("Synchroniser mes commandes Shopify avec mon stock et mon support client")
        return {**common_meta, "title": "A — Indépendant & E-commerce", "level": "NIVEAU_1", "result": res}
    if d == "B":
        b07 = inspect_build07_artifacts()
        return {**common_meta, "title": "B — PME (Services, CRM, ERP & Responsabilités)", "level": "NIVEAU_1", "result": {"services": ["Ventes", "Facturation", "Support"], "tools": ["HubSpot (NOT_CONNECTED)", "Odoo (NOT_CONNECTED)"], "build07_found": b07.get("found", False)}}
    if d == "C":
        res = process_client_goal_intake("Répartir une mission entre agent Python local et validation humaine")
        return {**common_meta, "title": "C — Organisation Multiagents", "level": "NIVEAU_1", "result": res}
    if d == "D":
        res = run_client_intelligence_diagnostic("Mes commandes prennent trop de temps", ["Prise de commande", "Vérification stock", "Facturation"])
        return {**common_meta, "title": "D — Optimisation Organisationnelle", "level": "NIVEAU_2", "result": res}
    if d == "E":
        res = run_client_autonomy_request("OUTIL_MANQUANT", "Créer un connecteur de rapprochement factures")
        return {**common_meta, "title": "E — Ingénierie Infrastructurelle (Obsidure)", "level": "NIVEAU_3", "result": res}
    if d == "F":
        return {**common_meta, "title": "F — Obsidia Fondateur (Direction multi-chantiers)", "level": "FONDATEUR", "result": {"ecosystem_items": len(FOUNDER_ECOSYSTEM_SEED), "brody_interrupted": False, "codex_interrupted": False}}
    return {"ok": False, "reason": "UNKNOWN_DEMONSTRATOR_ID"}
