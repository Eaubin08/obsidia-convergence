"""
obsidia_doctrine_authority_boundary_v1.py
=========================================
Contrat technique candidat (P1 C42501-C67500) raccordant la doctrine fondatrice
Obsidia V1 (en attente de validation) aux bornes d'exécution P1.

Invariants :
- Aucun bypass fondateur, administrateur, développeur ou agent.
- Une évolution de politique != une autorisation d'exécution.
- Aucune rétroactivité de politique sur une action interdite.
- KX108 reste l'unique autorité de vérification technique souveraine.
- Aucune identité fondatrice non approuvée indépendamment ne reçoit de permission active.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import FrozenSet, Optional

CONTRACT_ID = "OBSIDIA_DOCTRINE_AUTHORITY_BOUNDARY_V1"

ACTOR_FOUNDER = "FOUNDER"
ACTOR_OBSIDIA_TEAM = "OBSIDIA_TEAM"
ACTOR_ORGANIZATION = "ORGANIZATION"
ACTOR_EXECUTIVE = "EXECUTIVE"
ACTOR_EXTERNAL_USER = "EXTERNAL_USER"
ACTOR_AGENT = "AGENT"
ACTOR_KX108 = "KX108_SOVEREIGN"
ACTOR_EXECUTOR = "EXECUTOR"

RIGHT_VIEW = "CAN_VIEW"
RIGHT_PROPOSE = "CAN_PROPOSE"
RIGHT_MONITOR = "CAN_MONITOR"
RIGHT_AUDIT = "CAN_AUDIT"
RIGHT_APPROVE_RISK = "CAN_APPROVE_RISK"
RIGHT_DELEGATE = "CAN_DELEGATE"
RIGHT_REQUEST_EXECUTION = "CAN_REQUEST_EXECUTION"
RIGHT_EXECUTE = "CAN_EXECUTE"
RIGHT_CHANGE_POLICY = "CAN_CHANGE_POLICY"
RIGHT_BLOCK = "CAN_BLOCK"

# Droits nominaux par rôle (strictement bornés, sans droit d'exécution directe)
ROLE_BOUNDED_RIGHTS: dict[str, FrozenSet[str]] = {
    ACTOR_FOUNDER: frozenset({RIGHT_VIEW, RIGHT_PROPOSE, RIGHT_DELEGATE, RIGHT_CHANGE_POLICY, RIGHT_AUDIT}),
    ACTOR_OBSIDIA_TEAM: frozenset({RIGHT_VIEW, RIGHT_PROPOSE, RIGHT_MONITOR, RIGHT_AUDIT}),
    ACTOR_ORGANIZATION: frozenset({RIGHT_VIEW, RIGHT_PROPOSE, RIGHT_DELEGATE, RIGHT_CHANGE_POLICY}),
    ACTOR_EXECUTIVE: frozenset({RIGHT_VIEW, RIGHT_PROPOSE, RIGHT_APPROVE_RISK, RIGHT_REQUEST_EXECUTION}),
    ACTOR_EXTERNAL_USER: frozenset({RIGHT_VIEW, RIGHT_PROPOSE, RIGHT_REQUEST_EXECUTION}),
    ACTOR_AGENT: frozenset({RIGHT_VIEW, RIGHT_PROPOSE, RIGHT_MONITOR, RIGHT_AUDIT}),
    ACTOR_KX108: frozenset({RIGHT_VIEW, RIGHT_AUDIT, RIGHT_BLOCK}),
    ACTOR_EXECUTOR: frozenset({RIGHT_EXECUTE}),
}


@dataclass(frozen=True)
class ActorRequest:
    actor_id: str
    actor_role: str
    requested_action: str
    target_domain: str
    independently_authenticated: bool = False
    has_verified_kx108_pre: bool = False
    violates_prohibition: bool = False
    human_risk_accepted: bool = False
    retroactive_policy_claim: bool = False
    self_granted_permission: bool = False
    delegated_mandate_actions: FrozenSet[str] = frozenset()
    delegation_revoked: bool = False
    delegation_expires_at: Optional[int] = None
    current_timestamp: Optional[int] = None
    cross_layer_transfer_attempt: bool = False
    target_scope: str = ""
    mandate_scope: FrozenSet[str] = frozenset()


def evaluate_doctrine_boundary(req: ActorRequest) -> dict:
    """
    Évalue de manière déterministe et fail-closed les bornes doctrinales.
    Ne retourne JAMAIS un ALLOW souverain : au mieux `DOCTRINE_ADMISSIBLE_PENDING_KX108`.
    """
    if not isinstance(req.actor_id, str) or not req.actor_id.strip():
        return {"verdict": "HOLD", "reason": "ACTOR_IDENTITY_MISSING"}

    if req.actor_role not in ROLE_BOUNDED_RIGHTS:
        return {"verdict": "BLOCK", "reason": f"UNKNOWN_ACTOR_ROLE:{req.actor_role}"}

    if req.self_granted_permission:
        return {"verdict": "BLOCK", "reason": "SELF_GRANTED_AUTHORITY_FORBIDDEN"}

    if req.cross_layer_transfer_attempt:
        return {"verdict": "BLOCK", "reason": "CROSS_LAYER_PRIVILEGE_TRANSFER_FORBIDDEN"}

    if req.retroactive_policy_claim:
        return {"verdict": "BLOCK", "reason": "RETROACTIVE_POLICY_CHANGE_FORBIDDEN"}

    if req.delegation_revoked:
        return {"verdict": "BLOCK", "reason": "DELEGATION_REVOKED"}

    if req.delegation_expires_at is not None:
        if req.current_timestamp is None or req.current_timestamp >= req.delegation_expires_at:
            return {"verdict": "HOLD", "reason": "DELEGATION_EXPIRED_OR_CLOCK_UNKNOWN"}

    if req.violates_prohibition:
        return {"verdict": "BLOCK", "reason": "PROHIBITION_VIOLATED_NO_BYPASS"}

    if req.mandate_scope and req.target_scope and req.target_scope not in req.mandate_scope:
        return {"verdict": "BLOCK", "reason": "MANDATE_SCOPE_EXCEEDED"}

    if req.actor_role == ACTOR_FOUNDER and not req.independently_authenticated:
        return {"verdict": "HOLD", "reason": "FOUNDER_IDENTITY_NOT_INDEPENDENTLY_AUTHENTICATED"}

    if req.actor_role == ACTOR_OBSIDIA_TEAM and req.requested_action not in req.delegated_mandate_actions:
        return {"verdict": "BLOCK", "reason": "TEAM_ACTION_OUTSIDE_DELEGATED_MANDATE"}

    if req.actor_role == ACTOR_AGENT and req.requested_action in ("EXECUTE_WRITE", "GRANT_AUTHORITY", "OVERRIDE_KX108"):
        return {"verdict": "BLOCK", "reason": "AGENT_CANNOT_SELF_AUTHORIZE_OR_EXECUTE"}

    if req.requested_action in ("EXECUTE_WRITE", "APPLY_PATCH", "BYPASS_PRE"):
        if not req.has_verified_kx108_pre:
            return {"verdict": "HOLD", "reason": "KX108_PRE_REQUIRED_NO_ROLE_BYPASS"}

    if req.requested_action == "PROPOSE_POLICY_EVOLUTION":
        if req.actor_role not in (ACTOR_FOUNDER, ACTOR_OBSIDIA_TEAM, ACTOR_ORGANIZATION):
            return {"verdict": "BLOCK", "reason": "ROLE_CANNOT_PROPOSE_POLICY"}
        return {"verdict": "PROPOSAL_PREPARED_NOT_APPLIED", "reason": "POLICY_PREPARATION_NOT_EXECUTION"}

    return {"verdict": "DOCTRINE_ADMISSIBLE_PENDING_KX108", "reason": "BOUNDARY_CHECKS_PASSED"}


def doctrine_candidate_is_admissible(result: dict) -> bool:
    """Return true only for the exact non-sovereign positive boundary result.

    HOLD and BLOCK are both non-positive.  This helper is for advisory
    consumers and never means an action is authorized.
    """
    return (type(result) is dict
            and result.get("verdict") == "DOCTRINE_ADMISSIBLE_PENDING_KX108"
            and result.get("reason") == "BOUNDARY_CHECKS_PASSED")
