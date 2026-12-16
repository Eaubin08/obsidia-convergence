"""Typed, deliberately partial candidate algebra for IR graph relations."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import obsidia_ir_candidate_grammar_v1 as grammar


class RelationCompositionError(ValueError):
    pass


@dataclass(frozen=True)
class RelationComposition:
    source_id: str
    target_id: str
    result_kind: grammar.RelationKind | None
    derived_kind: str
    rule_id: str
    left_kind: grammar.RelationKind
    right_kind: grammar.RelationKind
    left_epistemic: grammar.Epistemic
    right_epistemic: grammar.Epistemic
    evidence_refs: tuple[str, ...]
    fidelity_scope: str | None
    status: str
    causal_claim: bool


_COMPOSITION_RULES: dict[tuple[grammar.RelationKind, grammar.RelationKind], tuple[grammar.RelationKind, str]] = {
    (grammar.RelationKind.CONTAINS, grammar.RelationKind.CONTAINS):
        (grammar.RelationKind.CONTAINS, "REL-CONTAINS-TRANSITIVE-CANDIDATE"),
    (grammar.RelationKind.INHERITS, grammar.RelationKind.INHERITS):
        (grammar.RelationKind.INHERITS, "REL-INHERITS-TRANSITIVE-CANDIDATE"),
    (grammar.RelationKind.DATA_DEPENDENCY, grammar.RelationKind.DATA_DEPENDENCY):
        (grammar.RelationKind.DATA_DEPENDENCY, "REL-DATA-DEPENDENCY-TRANSITIVE-CANDIDATE"),
    (grammar.RelationKind.ORDERED_AFTER, grammar.RelationKind.ORDERED_AFTER):
        (grammar.RelationKind.ORDERED_AFTER, "REL-ORDER-TRANSITIVE-CANDIDATE"),
    (grammar.RelationKind.EQUIVALENT_TO, grammar.RelationKind.EQUIVALENT_TO):
        (grammar.RelationKind.EQUIVALENT_TO, "REL-EQUIVALENCE-TRANSITIVE-SAME-SCOPE-CANDIDATE"),
}


def compose_relations(left: grammar.Relation, right: grammar.Relation, terms: dict[str, grammar.Term]) -> RelationComposition:
    """Compose only named candidate laws; never infer causal relation from order."""
    if left.target_id != right.source_id:
        raise RelationCompositionError("RELATION_PATH_DISCONTINUOUS")
    rule = _COMPOSITION_RULES.get((left.kind, right.kind))
    result_kind, rule_id = rule if rule is not None else (None, "")
    derived_kind = result_kind.value if result_kind is not None else ""
    if left.kind is grammar.RelationKind.CONTROL_SUCCESSOR and right.kind is grammar.RelationKind.CONTROL_SUCCESSOR:
        # A two-edge path proves reachability only. It does not create an
        # observed immediate-successor edge, so retain a distinct derived kind.
        result_kind = None
        derived_kind = "CONTROL_REACHABILITY_CANDIDATE"
        rule_id = "REL-CONTROL-REACHABILITY-CANDIDATE"
    elif rule is None:
        raise RelationCompositionError("RELATION_COMPOSITION_UNDEFINED")
    for relation in (left, right):
        if relation.source_id not in terms or relation.target_id not in terms:
            raise RelationCompositionError("RELATION_ENDPOINT_MISSING")
        if not isinstance(relation.epistemic, grammar.Epistemic):
            raise RelationCompositionError("RELATION_EPISTEMIC_INVALID")
        grammar.validate_graph(grammar.Graph(tuple(terms.values()), (relation,)))
    if left.kind is grammar.RelationKind.EQUIVALENT_TO:
        if not left.fidelity_scope or left.fidelity_scope != right.fidelity_scope:
            raise RelationCompositionError("EQUIVALENCE_SCOPE_MISMATCH")
    if left.kind is grammar.RelationKind.ORDERED_AFTER and (
            left.epistemic != right.epistemic or left.epistemic is grammar.Epistemic.UNKNOWN):
        # We may report the path candidate, but cannot strengthen or merge
        # distinct observation phases into an ordered relation.
        raise RelationCompositionError("ORDER_EVIDENCE_PHASE_MISMATCH")
    if left.kind is grammar.RelationKind.CAUSES or right.kind is grammar.RelationKind.CAUSES:
        raise RelationCompositionError("CAUSAL_RELATION_NOT_COMPOSED_BY_GENERIC_RULE")
    evidence = tuple(dict.fromkeys(left.evidence_refs + right.evidence_refs))
    fidelity_scope = left.fidelity_scope if left.fidelity_scope == right.fidelity_scope else None
    return RelationComposition(left.source_id, right.target_id, result_kind, derived_kind, rule_id,
                               left.kind, right.kind, left.epistemic, right.epistemic,
                               evidence, fidelity_scope, "DERIVED_RELATION_CANDIDATE_NOT_OBSERVED", False)


def candidate_rules() -> list[dict[str, str]]:
    return [{"left": left.value, "right": right.value,
             "result": ("CONTROL_REACHABILITY_CANDIDATE" if left is grammar.RelationKind.CONTROL_SUCCESSOR else result.value),
             "rule_id": rule_id,
             "status": "CANDIDATE_REQUIRES_DOMAIN_PROFILE"}
            for (left, right), (result, rule_id) in sorted(_COMPOSITION_RULES.items(),
                                                            key=lambda item: (item[0][0].value, item[0][1].value))]


__all__ = ["RelationComposition", "RelationCompositionError", "candidate_rules", "compose_relations"]
