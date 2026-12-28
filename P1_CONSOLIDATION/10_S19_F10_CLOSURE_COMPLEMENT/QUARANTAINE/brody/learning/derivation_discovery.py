"""brody/learning/derivation_discovery.py — Autonomous derivation discovery (R13).

Source: F10-G14-R13_AUTONOMOUS_DERIVATION_DISCOVERY
Capability: Find structurally repeated local-index relations and produce parameterized candidates.

Governance: advisory_only=True, KX108_ONLY.
Principal gap: NO_NATIVE_DERIVATION_PROVEN — discovery search authored in R13 isolated context.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

DECISION_AUTHORITY = "KX108_ONLY"
ADVISORY_ONLY = True
SCHEMA = "BRODY_LEARNING_DERIVATION_V1"

_SUPPORTED_OPS = {
    "EXTEND_DISJUNCTIVE_GUARD",
    "PROPAGATE_KWARG_TO_CALLEE",
    "EXTEND_MOOD_FILTER_IN_FUNCTION",
    "ADD_SET_LITERAL_TOKENS",
}

# Pattern: tokens[index] in ... or items[position] in ...
_INDEXED_PATTERN = re.compile(
    r"\b(?P<value>[A-Za-z_]\w*)\[(?P<index>[A-Za-z_]\w*)\]\s+in\s+\w+"
)


@dataclass
class DerivationCandidate:
    """A single derivation candidate found during discovery."""
    kind: str
    op_kind: str
    bindings: Dict[str, str]
    anchor_match: Optional[str] = None
    status: str = "ADMISSIBLE"
    provenance: str = "STRUCTURAL_DISCOVERY"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "kind": self.kind,
            "op_kind": self.op_kind,
            "bindings": self.bindings,
            "anchor_match": self.anchor_match,
            "status": self.status,
            "provenance": self.provenance,
        }


@dataclass
class DerivationDiscoveryResult:
    """Result of a full derivation discovery run (R13)."""
    request_id: str
    parent_method_id: str
    candidates: List[DerivationCandidate] = field(default_factory=list)
    chosen: Optional[DerivationCandidate] = None
    status: str = "HOLD"
    hold_reason: Optional[str] = None
    no_native_derivation_proven: bool = True
    advisory_only: bool = True
    decision_authority: str = DECISION_AUTHORITY

    def to_dict(self) -> Dict[str, Any]:
        return {
            "schema": SCHEMA,
            "request_id": self.request_id,
            "parent_method_id": self.parent_method_id,
            "candidates": [c.to_dict() for c in self.candidates],
            "chosen": self.chosen.to_dict() if self.chosen else None,
            "status": self.status,
            "hold_reason": self.hold_reason,
            "no_native_derivation_proven": self.no_native_derivation_proven,
            "advisory_only": self.advisory_only,
            "decision_authority": self.decision_authority,
        }


def _extract_structural_bindings(parent_source: str, target_source: str) -> List[Dict[str, str]]:
    """Find structurally repeated local-index patterns that differ between parent and target."""
    parent_matches = {m.group("value"): m.group("index") for m in _INDEXED_PATTERN.finditer(parent_source)}
    target_matches = {m.group("value"): m.group("index") for m in _INDEXED_PATTERN.finditer(target_source)}
    bindings = []
    for p_val, p_idx in parent_matches.items():
        for t_val, t_idx in target_matches.items():
            if (p_val != t_val or p_idx != t_idx):
                bindings.append({"value_from": p_val, "value_to": t_val, "index_from": p_idx, "index_to": t_idx})
    return bindings


def discover_derivations(
    request_id: str,
    parent_method_id: str,
    parent_source: str,
    target_source: str,
    *,
    op_kind: str = "EXTEND_DISJUNCTIVE_GUARD",
    bounds: int = 8,
) -> DerivationDiscoveryResult:
    """Discover structural derivations from parent to target source.

    Implements R13: finds structurally repeated local-index relations and produces
    parameterized candidates. No solution is supplied — the discovery is structural.

    Args:
        request_id: Unique request identifier.
        parent_method_id: ID of the parent anchor method.
        parent_source: Parent method source.
        target_source: Target source where derivation should apply.
        op_kind: Operation kind.
        bounds: Maximum candidates to generate.

    Returns:
        DerivationDiscoveryResult with STRUCTURAL_PASS or HOLD status.
    """
    result = DerivationDiscoveryResult(
        request_id=request_id,
        parent_method_id=parent_method_id,
    )

    if op_kind not in _SUPPORTED_OPS:
        result.hold_reason = f"UNSUPPORTED_OP_KIND:{op_kind}"
        return result

    bindings_list = _extract_structural_bindings(parent_source, target_source)
    if not bindings_list:
        result.hold_reason = "NO_STRUCTURAL_BINDINGS_FOUND"
        return result

    # Generate candidates from each binding set (bounded)
    for b in bindings_list[:bounds]:
        # Find anchor in target using the target identifiers
        pattern = re.compile(
            r"\b" + re.escape(b["value_to"]) + r"\[" + re.escape(b["index_to"]) + r"\]\s+in\s+\w+"
        )
        matches = list(pattern.finditer(target_source))
        if matches:
            anchor = matches[0].group(0)
            candidate = DerivationCandidate(
                kind="PARAMETERIZED_PARENT",
                op_kind=op_kind,
                bindings={"value": b["value_to"], "index": b["index_to"]},
                anchor_match=anchor,
                status="ADMISSIBLE",
            )
            result.candidates.append(candidate)

    if not result.candidates:
        result.hold_reason = "NO_ADMISSIBLE_CANDIDATES"
        return result

    result.chosen = result.candidates[0]
    result.status = "STRUCTURAL_PASS"
    return result


def discovery_self_check() -> Dict[str, Any]:
    return {
        "schema": SCHEMA,
        "capability": "R13_AUTONOMOUS_DERIVATION_DISCOVERY",
        "advisory_only": ADVISORY_ONLY,
        "decision_authority": DECISION_AUTHORITY,
        "emits_act": False,
        "kernel_mutation": False,
        "no_native_derivation_proven": True,
        "principal_gap": "NO_NATIVE_DERIVATION_PROVEN",
        "supported_ops": sorted(_SUPPORTED_OPS),
    }
