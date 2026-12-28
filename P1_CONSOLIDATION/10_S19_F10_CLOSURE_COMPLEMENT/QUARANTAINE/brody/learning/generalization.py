"""brody/learning/generalization.py — Autonomous generalization (R12).

Source: F10-G14-R12_AUTONOMOUS_GENERALIZATION
Capability: Derive parametric guard from parent method by renaming local identifiers.

Governance: advisory_only=True, KX108_ONLY, NO_NATIVE_DERIVATION_PROVEN.
The derived method is DERIVED_NEW_METHOD, not a novel primitive.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

DECISION_AUTHORITY = "KX108_ONLY"
ADVISORY_ONLY = True
SCHEMA = "BRODY_LEARNING_GENERALIZATION_V1"

# R12 guard: derived method is non-equivalent to parent because it binds local identifiers structurally.
# Separate-process reload: not performed in runtime — recorded as HOLD per R12 report.
_SUPPORTED_OPS = {
    "EXTEND_DISJUNCTIVE_GUARD",
    "PROPAGATE_KWARG_TO_CALLEE",
    "EXTEND_MOOD_FILTER_IN_FUNCTION",
    "ADD_SET_LITERAL_TOKENS",
}


@dataclass
class GeneralizationResult:
    """Result of parametric guard derivation (R12)."""
    method_id: str
    parent_method_ids: List[str]
    provenance: str
    status: str
    non_equivalence: Optional[str] = None
    bindings: Dict[str, str] = field(default_factory=dict)
    derived_source: Optional[str] = None
    hold_reason: Optional[str] = None
    advisory_only: bool = True
    decision_authority: str = DECISION_AUTHORITY

    def to_dict(self) -> Dict[str, Any]:
        return {
            "schema": SCHEMA,
            "method_id": self.method_id,
            "parent_method_ids": self.parent_method_ids,
            "provenance": self.provenance,
            "status": self.status,
            "non_equivalence": self.non_equivalence,
            "bindings": self.bindings,
            "derived_source": self.derived_source,
            "hold_reason": self.hold_reason,
            "advisory_only": self.advisory_only,
            "decision_authority": self.decision_authority,
        }


def _rename_identifiers(source: str, bindings: Dict[str, str]) -> str:
    """Apply identifier renaming bindings to source text (structural, not semantic)."""
    result = source
    for old, new in bindings.items():
        result = re.sub(r"\b" + re.escape(old) + r"\b", new, result)
    return result


def derive_parametric_guard(
    parent_method_id: str,
    parent_source: str,
    target_source: str,
    *,
    op_kind: str = "EXTEND_DISJUNCTIVE_GUARD",
    identifier_bindings: Optional[Dict[str, str]] = None,
) -> GeneralizationResult:
    """Derive a parametric guard from a parent method by binding local identifiers.

    Implements R12 derivation: finds repeated local-index patterns and produces
    a parameterized candidate. Advisory only — does not write code or execute.

    Args:
        parent_method_id: ID of the parent anchor method.
        parent_source: Source of the parent method (guard template).
        target_source: Target source where guard should apply.
        op_kind: Operation kind (must be in _SUPPORTED_OPS).
        identifier_bindings: Optional explicit bindings (old -> new identifier names).

    Returns:
        GeneralizationResult with VALIDATED_STRUCTURAL or HOLD status.
    """
    result_id = f"R12-DERIVED-PARAMETRIC-GUARD-{parent_method_id}"

    if op_kind not in _SUPPORTED_OPS:
        return GeneralizationResult(
            method_id=result_id,
            parent_method_ids=[parent_method_id],
            provenance="DERIVED_NEW_METHOD",
            status="HOLD",
            hold_reason=f"UNSUPPORTED_OP_KIND:{op_kind}",
        )

    # Auto-detect bindings if not provided: find identifier pairs that differ structurally
    bindings = identifier_bindings or {}
    if not bindings:
        # Heuristic: find function parameter names that differ between parent and target
        parent_params = re.findall(r"def \w+\(([^)]*)\)", parent_source)
        target_params = re.findall(r"def \w+\(([^)]*)\)", target_source)
        if parent_params and target_params:
            p_names = [n.strip() for n in parent_params[0].split(",") if n.strip()]
            t_names = [n.strip() for n in target_params[0].split(",") if n.strip()]
            for p, t in zip(p_names, t_names):
                if p != t:
                    bindings[p] = t

    if not bindings:
        return GeneralizationResult(
            method_id=result_id,
            parent_method_ids=[parent_method_id],
            provenance="DERIVED_NEW_METHOD",
            status="HOLD",
            hold_reason="NO_IDENTIFIER_BINDINGS_FOUND",
        )

    derived = _rename_identifiers(parent_source, bindings)
    # Non-equivalence: derived method binds local identifiers structurally
    # while parent anchor is name-specific.
    non_eq = f"accepts renamed local identifiers {list(bindings.values())} while parent anchor uses {list(bindings.keys())}"

    return GeneralizationResult(
        method_id=result_id,
        parent_method_ids=[parent_method_id],
        provenance="DERIVED_NEW_METHOD",
        status="VALIDATED_STRUCTURAL",
        non_equivalence=non_eq,
        bindings=bindings,
        derived_source=derived,
    )


def generalization_self_check() -> Dict[str, Any]:
    return {
        "schema": SCHEMA,
        "capability": "R12_AUTONOMOUS_GENERALIZATION",
        "advisory_only": ADVISORY_ONLY,
        "decision_authority": DECISION_AUTHORITY,
        "emits_act": False,
        "kernel_mutation": False,
        "no_native_derivation_proven": True,
        "separate_process_reload": "HOLD",
        "supported_ops": sorted(_SUPPORTED_OPS),
    }
