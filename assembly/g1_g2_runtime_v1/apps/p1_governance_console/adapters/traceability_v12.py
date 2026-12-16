"""Layer 3: V12 Internal Traceability Matrix & 4-Way Strategy Comparison (Sections 4 & 6).

Internal design traceability matrix is kept out of the ordinary user navigation.
Strategy comparison compares Reuse / Integrate / Adapt / Build using BUILD08/BUILD09
without fabricating ROI numbers or granting execution authority.
"""
from __future__ import annotations

from typing import Any

from .product_realignment_v11 import get_white_paper_mapping

V12_TRACEABILITY_MATRIX: list[dict[str, Any]] = [
    {
        "ref": "WP-P44-49",
        "finality": "Exploiter les infrastructures existantes sans imposer leur remplacement",
        "usage": "Recenser et gouverner CRM/ERP/API/agents existants + comparer réutiliser/intégrer/adapter/construire",
        "user_journey": "Mes Ressources & Outils -> Optimiser & Construire",
        "ui_components": ["ConnectorAssistant", "StrategyComparator"],
        "native_capabilities": ["BUILD08 analyze_structure", "BUILD09 Obsidure lab", "18-family connector catalog"],
        "dependencies": ["Connecteurs SaaS externes", "EAH"],
        "limits": "Aucune connexion SaaS externe ouverte",
        "missing": "Connecteurs OAuth2 clients qualifiés",
    },
    {
        "ref": "WP-P50-55",
        "finality": "Adaptation aux contextes métiers sans interface réservée aux développeurs",
        "usage": "Prise en main guidée, vocabulaire métier, détails techniques en tiroir contextuel",
        "user_journey": "Accueil & Prise en main -> Mon Organisation",
        "ui_components": ["GuidedOnboarding", "InteractiveOrgChart", "ContextualGovernanceDrawer"],
        "native_capabilities": ["BUILD01-06 Company Model", "product-intake"],
        "dependencies": ["C655/C875"],
        "limits": "Brouillon local non souverain",
        "missing": "Authentification multi-tenant",
    },
    {
        "ref": "WP-P58",
        "finality": "Préserver complémentarité et réversibilité",
        "usage": "Checkpoints, conservation des sources, patchs candidats non appliqués",
        "user_journey": "Mes Opérations & Processus -> Détails de gouvernance",
        "ui_components": ["ProcessCanvas", "CheckpointResumeBar", "PatchDiffSummary"],
        "native_capabilities": ["BUILD07 checkpoint", "BUILD09 CandidatePatchSpec"],
        "dependencies": ["PRE authentique"],
        "limits": "NOT_APPLIED / NOT_GRANTED",
        "missing": "Témoin anti-rollback externe",
    },
    {
        "ref": "WP-P65-66",
        "finality": "Préserver maîtrise humaine, responsabilités, compréhension des décisions et réexamen",
        "usage": "Afficher Proposé / Autorisé / Réellement réalisé + motif humain de HOLD",
        "user_journey": "Gouvernance opération -> Décisions & Preuves",
        "ui_components": ["ThreeStateVerdictCard", "HoldReasonExplainer", "ProofDrawer"],
        "native_capabilities": ["KX108_ONLY", "ReturnVerifier", "Merkle SHA-256"],
        "dependencies": ["EAH", "C132", "Binder"],
        "limits": "HOLD actif sur actions client réelles",
        "missing": "Signature humaine EAH & mesures C132",
    },
    {
        "ref": "WP-P75-77",
        "finality": "Couvrir fonctions universelles et dimensions d'optimisation sans multiplier les menus",
        "usage": "5 espaces orientés objets par environnement au lieu de 18+ menus techniques",
        "user_journey": "Navigation courte 5 entrées (Client / Fondateur)",
        "ui_components": ["ShortSidebarNav", "EnvironmentSwitcher"],
        "native_capabilities": ["Socle commun V1-V11"],
        "dependencies": ["BUILD10 (pending)"],
        "limits": "BUILD10 absent localement",
        "missing": "Livraison BUILD10",
    },
]


def get_v12_traceability_matrix() -> dict[str, Any]:
    wp = get_white_paper_mapping()
    return {
        "schema": "OBSIDIA_P1_V12_TRACEABILITY_MATRIX",
        "internal_design_artifact": True,
        "white_paper_features_count": wp["features_count"],
        "rows": V12_TRACEABILITY_MATRIX,
    }


def compare_four_strategies(need_description: str) -> dict[str, Any]:
    """Compare Reuse / Integrate / Adapt / Build options without fabricating numeric ROI."""
    desc = (need_description or "").strip() or "Synchroniser commandes et facturation"
    return {
        "ok": True,
        "need": desc,
        "gains_fabricated": False,
        "options": [
            {
                "strategy": "REUTILISER",
                "label": "Réutiliser l'existant",
                "summary": "Conserver vos outils actuels et ajouter uniquement la gouvernance P1 (Niveau 1).",
                "reversible": True,
                "native_support": "BUILD07 (contrat) + BUILD01-06 (organisation)",
                "authorization": "HOLD_EAH_REQUIRED_FOR_EXECUTION",
            },
            {
                "strategy": "INTEGRER",
                "label": "Intégrer via connecteur",
                "summary": "Relier deux logiciels existants par contrat d'interface sans remplacer l'existant.",
                "reversible": True,
                "native_support": "Centre de connexion (18 familles)",
                "authorization": "NOT_CONNECTED_EXTERNAL_SAAS",
            },
            {
                "strategy": "ADAPTER",
                "label": "Adapter un comportement",
                "summary": "Préparer une adaptation ciblée via Obsidure en laboratoire (Niveau 3).",
                "reversible": True,
                "native_support": "BUILD09 ADAPTATION (CandidatePatchSpec)",
                "authorization": "NOT_GRANTED / NOT_APPLIED",
            },
            {
                "strategy": "CONSTRUIRE",
                "label": "Construire un nouvel outil",
                "summary": "Générer un outil candidat en mémoire lorsque l'existant ne couvre pas le besoin.",
                "reversible": True,
                "native_support": "BUILD09 CONSTRUCTION (Obsidure AST)",
                "authorization": "NOT_GRANTED / NOT_APPLIED",
            },
        ],
    }
