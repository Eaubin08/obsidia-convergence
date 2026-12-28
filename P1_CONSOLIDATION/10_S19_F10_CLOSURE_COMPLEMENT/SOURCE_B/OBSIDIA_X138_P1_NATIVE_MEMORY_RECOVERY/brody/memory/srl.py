"""brody/memory/srl.py — Session Registry Layer (SRL) et taxonomie de session.

Issu de la canonisation P66 (obsidia-x108-proofs, branche p66-srl-readonly-memory-layer) :
  - Taxonomie à 6 zones : ACTIVE, SEMI_ACTIVE, COLD, GHOST, REFLEX_ALERT, BOUNDARY_ALERT
  - Évite la pollution de la mémoire de travail par les sessions fantômes ou inactives
  - Maintient la frontière stricte sans écriture Graphiti/Neo4j

Gouvernance : non-décisionnel, dry_run_only=True, memory_write=False, KX108_ONLY.
"""
from __future__ import annotations

from typing import Any, Mapping

DRY_RUN_ONLY: bool = True

# Taxonomie SRL V0 canonique
SRL_ZONES: dict[str, str] = {
    "ACTIVE": "Session en cours — interaction opérateur active.",
    "SEMI_ACTIVE": "Session récente — activité partielle, candidat reload.",
    "COLD": "Session ancienne — archive, reload possible sur demande.",
    "GHOST": "Session inactive / rejetée — ne pas charger par défaut.",
    "REFLEX_ALERT": "Session déclenchant une alerte reflex non-décisionnelle.",
    "BOUNDARY_ALERT": "Session déclenchant une alerte boundary non-décisionnelle.",
}

# Mapping de compatibilité depuis les anciennes taxonomies
ZONE_MAPPING: dict[str, str] = {
    "CRISTAL": "ACTIVE",
    "TRANSITION": "SEMI_ACTIVE",
    "NEANT": "GHOST",
    "NEANT_REJECTED": "GHOST",
    "REFLEX": "REFLEX_ALERT",
    "MANDATORY_HOLD": "BOUNDARY_ALERT",
    "MANDATORY_HOLD_IMMEDIATE_BLOCK": "BOUNDARY_ALERT",
    "BOUNDARY_ALERT_NON_DECISIONAL": "BOUNDARY_ALERT",
}

CANDIDATE_ZONES: frozenset[str] = frozenset({"ACTIVE"})
NON_CANDIDATE_ZONES: frozenset[str] = frozenset({"SEMI_ACTIVE", "COLD", "GHOST", "REFLEX_ALERT", "BOUNDARY_ALERT"})
ALERT_ZONES: frozenset[str] = frozenset({"REFLEX_ALERT", "BOUNDARY_ALERT"})

# Frontière SRL inviolable
SRL_BOUNDARY: dict[str, Any] = {
    "readonly": True,
    "dry_run_only": True,
    "emits_act": False,
    "emits_verdict": False,
    "emits_allow_hold_block": False,
    "emits_boundary_alert": True,
    "emits_reflex_alert": True,
    "memory_write": False,
    "memory_decision": False,
    "allowed_to_decide": False,
    "graphiti_write": False,
    "graphiti_index_write": False,
    "neo4j_write": False,
    "kernel_mutation": False,
    "x108_merge": False,
    "x108_mutation": False,
    "x108_runtime_binding": False,
    "decision_authority": "KX108_ONLY",
    "srl_role": "SESSION_REGISTRY_LAYER_READONLY",
    "produces": ["fiches", "index", "traces", "context_reload_packs"],
}

FORBIDDEN_SRL_FLAGS: frozenset[str] = frozenset({
    "emits_allow_hold_block",
    "emits_verdict",
    "memory_write",
    "graphiti_write",
    "graphiti_index_write",
    "neo4j_write",
    "kernel_mutation",
    "x108_merge",
    "emits_act",
    "memory_intake",
})


def canonical_zone(raw_zone: str) -> str:
    """Résout la zone taxonomique canonique SRL."""
    norm = str(raw_zone or "").strip().upper()
    if norm in SRL_ZONES:
        return norm
    return ZONE_MAPPING.get(norm, "GHOST")


def is_active_session_candidate(zone: str) -> bool:
    """Détermine si la zone qualifie une session active à charger."""
    return canonical_zone(zone) in CANDIDATE_ZONES


def is_alert_zone(zone: str) -> bool:
    """Détermine si la zone signale une alerte frontière ou réflexe."""
    return canonical_zone(zone) in ALERT_ZONES


def validate_srl_boundary(boundary: Mapping[str, Any]) -> dict[str, Any]:
    """Valide qu'un dictionnaire de configuration respecte les bornes SRL en lecture seule."""
    violations: list[str] = []
    for flag in FORBIDDEN_SRL_FLAGS:
        if boundary.get(flag) is True:
            violations.append(f"{flag}=True_FORBIDDEN_IN_SRL_READONLY")
    if boundary.get("decision_authority") not in (None, "", "KX108_ONLY"):
        violations.append("decision_authority_override_FORBIDDEN")
    if violations:
        return {"ok": False, "violations": sorted(violations)}
    return {"ok": True, "violations": []}
