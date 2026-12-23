"""brody/reasoning/kernel_router.py — Kernel Router natif (OS0-OS4 interface layer).

Routes incoming decision requests to the appropriate Obsidia OS layer:
  OS0 — AST/structural operations (pure structural edits, no semantic)
  OS1 — Lexical / symbol resolution
  OS2 — Semantic inference layer
  OS3 — Proof / governance / OS3Ticket layer
  OS4 — Transduction (universal output realization)

This router is READ-ONLY advisory — it classifies and routes, never executes.
Governance: KX108_ONLY, advisory_only=True, FREEZE=HOLD for OS3+ routing.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional

ROUTER_ID = "BRODY_KERNEL_ROUTER_V1"
DECISION_AUTHORITY = "KX108_ONLY"


class OSLayer(str, Enum):
    OS0 = "OS0"   # AST/structural
    OS1 = "OS1"   # Lexical/symbol
    OS2 = "OS2"   # Semantic inference
    OS3 = "OS3"   # Proof/governance
    OS4 = "OS4"   # Transduction/output
    UNKNOWN = "UNKNOWN"
    HOLD = "HOLD"


class RouterVerdict(str, Enum):
    ALLOW = "ALLOW"
    HOLD = "HOLD"
    BLOCK = "BLOCK"
    CLARIFY = "CLARIFY"


@dataclass
class RouterRequest:
    """Input to the kernel router."""
    action_id: str
    domain: str
    intent_family: str
    has_ast_target: bool = False
    has_symbol_resolution: bool = False
    has_semantic_query: bool = False
    has_proof_requirement: bool = False
    has_output_realization: bool = False
    governance_flags: List[str] = field(default_factory=list)


@dataclass
class RouterDecision:
    """Advisory routing decision."""
    action_id: str
    primary_layer: OSLayer
    secondary_layers: List[OSLayer]
    verdict: RouterVerdict
    rationale: str
    hold_reason: Optional[str] = None
    sigma_consultable: bool = False
    advisory_only: bool = True
    decision_authority: str = DECISION_AUTHORITY

    def to_dict(self) -> Dict[str, Any]:
        return {
            "router_id": ROUTER_ID,
            "action_id": self.action_id,
            "primary_layer": self.primary_layer.value,
            "secondary_layers": [l.value for l in self.secondary_layers],
            "verdict": self.verdict.value,
            "rationale": self.rationale,
            "hold_reason": self.hold_reason,
            "sigma_consultable": self.sigma_consultable,
            "advisory_only": self.advisory_only,
            "decision_authority": self.decision_authority,
        }


# Governance flags that force HOLD
_HOLD_FLAGS = {
    "FREEZE=HOLD",
    "KX108_HOLD",
    "MISSING_PROOF",
    "UNKNOWN_DOMAIN",
    "CLARIFY_REQUIRED",
}

# Governance flags that force BLOCK
_BLOCK_FLAGS = {
    "BLOCK_CANDIDATE",
    "FORBIDDEN_OPERATION",
    "KERNEL_MUTATION_REJECTED",
}


def route_to_os_layer(request: RouterRequest) -> RouterDecision:
    """Classify a request to its primary OS layer and emit an advisory verdict.

    Rules (priority order):
    1. Governance BLOCK flags → BLOCK
    2. Governance HOLD flags → HOLD
    3. Proof requirement → OS3 (HOLD under governance)
    4. Semantic query → OS2 (ALLOW if no HOLD flag)
    5. Symbol resolution → OS1
    6. AST target → OS0
    7. Output realization → OS4
    8. Unknown → CLARIFY

    Args:
        request: RouterRequest describing the action to route.

    Returns:
        RouterDecision with advisory verdict. Never executes, never mutates.
    """
    # Check BLOCK flags first
    block_hit = set(request.governance_flags) & _BLOCK_FLAGS
    if block_hit:
        return RouterDecision(
            action_id=request.action_id,
            primary_layer=OSLayer.HOLD,
            secondary_layers=[],
            verdict=RouterVerdict.BLOCK,
            rationale=f"Governance flag(s) BLOCK: {sorted(block_hit)}",
        )

    # Check HOLD flags
    hold_hit = set(request.governance_flags) & _HOLD_FLAGS
    if hold_hit:
        return RouterDecision(
            action_id=request.action_id,
            primary_layer=OSLayer.HOLD,
            secondary_layers=[],
            verdict=RouterVerdict.HOLD,
            rationale="Governance HOLD flag(s) active",
            hold_reason=f"FLAGS:{sorted(hold_hit)}",
        )

    # Determine primary layer
    secondary: List[OSLayer] = []

    if request.has_proof_requirement:
        # OS3 proof layer is always HOLD under FREEZE=HOLD governance
        return RouterDecision(
            action_id=request.action_id,
            primary_layer=OSLayer.OS3,
            secondary_layers=[OSLayer.OS2] if request.has_semantic_query else [],
            verdict=RouterVerdict.HOLD,
            rationale="OS3 proof layer requires KX108 sovereign invocation",
            hold_reason="OS3_REQUIRES_KX108_SOVEREIGN",
            sigma_consultable=True,
        )

    if request.has_output_realization:
        secondary = []
        if request.has_semantic_query:
            secondary.append(OSLayer.OS2)
        if request.has_symbol_resolution:
            secondary.append(OSLayer.OS1)
        return RouterDecision(
            action_id=request.action_id,
            primary_layer=OSLayer.OS4,
            secondary_layers=secondary,
            verdict=RouterVerdict.ALLOW,
            rationale="Output realization layer — transduction advisory",
        )

    if request.has_semantic_query:
        if request.has_symbol_resolution:
            secondary.append(OSLayer.OS1)
        if request.has_ast_target:
            secondary.append(OSLayer.OS0)
        return RouterDecision(
            action_id=request.action_id,
            primary_layer=OSLayer.OS2,
            secondary_layers=secondary,
            verdict=RouterVerdict.ALLOW,
            rationale="Semantic inference layer — OS2 primary",
            sigma_consultable=True,
        )

    if request.has_symbol_resolution:
        if request.has_ast_target:
            secondary.append(OSLayer.OS0)
        return RouterDecision(
            action_id=request.action_id,
            primary_layer=OSLayer.OS1,
            secondary_layers=secondary,
            verdict=RouterVerdict.ALLOW,
            rationale="Lexical/symbol resolution layer — OS1 primary",
        )

    if request.has_ast_target:
        return RouterDecision(
            action_id=request.action_id,
            primary_layer=OSLayer.OS0,
            secondary_layers=[],
            verdict=RouterVerdict.ALLOW,
            rationale="AST/structural layer — OS0 primary",
        )

    return RouterDecision(
        action_id=request.action_id,
        primary_layer=OSLayer.UNKNOWN,
        secondary_layers=[],
        verdict=RouterVerdict.CLARIFY,
        rationale="No OS layer determinable from request",
        hold_reason="INSUFFICIENT_SIGNALS",
    )


def kernel_router_self_check() -> Dict[str, Any]:
    return {
        "router_id": ROUTER_ID,
        "advisory_only": True,
        "decision_authority": DECISION_AUTHORITY,
        "emits_act": False,
        "kernel_mutation": False,
        "layers": [l.value for l in OSLayer],
        "verdicts": [v.value for v in RouterVerdict],
        "hold_flags": sorted(_HOLD_FLAGS),
        "block_flags": sorted(_BLOCK_FLAGS),
    }
