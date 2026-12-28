"""Finite executable comparison probes for historical, grammar and extended-token models."""
from __future__ import annotations

from typing import Any

import obsidia_ir_candidate_grammar_v1 as grammar
import obsidia_ir_l2_v1 as historical


def run_model_comparison() -> dict[str, Any]:
    # Same logical JSON data, separate external identities. Historical L2 can
    # serialize each payload and source reference, but has no entity relation
    # production in its three-node data-only projector.
    a1 = historical.encode_value_to_ir({"name": "same"}, source_ref="object:one")
    a2 = historical.encode_value_to_ir({"name": "same"}, source_ref="object:two")
    historical_value_equal = (a1["source"]["source_value_sha256"] == a2["source"]["source_value_sha256"])

    # Candidate B holds scoped identity independently from equal properties.
    entity1 = grammar.Term(grammar.Identity("lab", "object-1"), "STATE", grammar.TermSort.ENTITY,
                           grammar.Epistemic.DECLARED_NOT_EXECUTED, "fixture:model-compare")
    entity2 = grammar.Term(grammar.Identity("lab", "object-2"), "STATE", grammar.TermSort.ENTITY,
                           grammar.Epistemic.DECLARED_NOT_EXECUTED, "fixture:model-compare")
    prop1 = grammar.Term(grammar.Identity("lab/object-1", "name"), "VALUE", grammar.TermSort.VALUE,
                         grammar.Epistemic.DECLARED_NOT_EXECUTED, "fixture:model-compare",
                         grammar.TypeExpr(grammar.TypeKind.SCALAR, "string"),
                         attributes=(grammar.Attribute("literal", grammar.Atom("STRING", "same")),))
    prop2 = grammar.Term(grammar.Identity("lab/object-2", "name"), "VALUE", grammar.TermSort.VALUE,
                         grammar.Epistemic.DECLARED_NOT_EXECUTED, "fixture:model-compare",
                         grammar.TypeExpr(grammar.TypeKind.SCALAR, "string"),
                         attributes=(grammar.Attribute("literal", grammar.Atom("STRING", "same")),))
    graph_b = grammar.Graph((entity1, entity2, prop1, prop2), (
        grammar.Relation(entity1.identity.qualified_id, prop1.identity.qualified_id,
                         grammar.RelationKind.CONTAINS, grammar.Epistemic.DECLARED_NOT_EXECUTED),
        grammar.Relation(entity2.identity.qualified_id, prop2.identity.qualified_id,
                         grammar.RelationKind.CONTAINS, grammar.Epistemic.DECLARED_NOT_EXECUTED),
    ))
    grammar.validate_graph(graph_b)
    distinct_entity_identity = entity1.identity.qualified_id != entity2.identity.qualified_id

    # B distinguishes operation descriptors by typed operator even though both
    # still use the same historical VALUE token.
    integer = grammar.TypeExpr(grammar.TypeKind.SCALAR, "integer")
    left = grammar.Term(grammar.Identity("arith", "x"), "VALUE", grammar.TermSort.VALUE,
                        grammar.Epistemic.DECLARED_NOT_EXECUTED, "fixture:model-compare", integer)
    right = grammar.Term(grammar.Identity("arith", "y"), "VALUE", grammar.TermSort.VALUE,
                         grammar.Epistemic.DECLARED_NOT_EXECUTED, "fixture:model-compare", integer)
    operations = []
    for name in ("ADD", "SUB"):
        operation = grammar.Term(grammar.Identity("arith", name), "VALUE", grammar.TermSort.OPERATION,
                                 grammar.Epistemic.DECLARED_NOT_EXECUTED, "fixture:model-compare",
                                 operator=grammar.Operator(grammar.OperatorKind.ARITHMETIC_BINARY, name, (
                                     grammar.Argument(0, left.identity.qualified_id, grammar.ArgumentMode.IN),
                                     grammar.Argument(1, right.identity.qualified_id, grammar.ArgumentMode.IN)),
                                     result_type=integer))
        grammar.validate_graph(grammar.Graph((left, right, operation)))
        operations.append(grammar.graph_to_data(grammar.Graph((left, right, operation))))
    add_sub_distinct = operations[0] != operations[1]

    return {
        "schema": "P1_IR_MODEL_A_B_C_COMPARISON_EXECUTABLE_PROBES_V1",
        "same_probe_set": ["equal payload distinct identities", "ADD versus SUB", "typed value distinctions",
                           "declared versus observed", "order versus causality", "structural tree reconstruction"],
        "model_A_historical": {
            "executed": True, "probe": "equal JSON payload with two source references",
            "same_value_digest": historical_value_equal,
            "distinct_identity_expressible_as_native_entity_relation": False,
            "limitation": "data-only L2 JSON structure; source reference differences do not encode a demonstrated external object identity"},
        "model_B_12_tokens_plus_candidate_grammar": {
            "executed": True, "same_historical_token_count": len(grammar.HISTORICAL_TOKENS),
            "distinct_scoped_entities_validated": distinct_entity_identity,
            "add_sub_distinct_after_projection": add_sub_distinct,
            "probe_result": "tested candidate grammar profiles; not universal sufficiency"},
        "model_C_extended_alphabet_candidate": {
            "executed": False, "candidate_tokens": ["ENTITY", "TYPE", "RELATION", "OPERATION", "TRANSFORM"],
            "reason": "no complete formation/validation semantics implemented; cannot fairly claim execution or superiority",
            "status": "NOT_IMPLEMENTED_NOT_SCORED"},
        "fair_comparison_limit": "A and B support only probes covered by their actual APIs; C is explicitly unimplemented. Same conceptual cases are catalogued, but absent model semantics are not scored as failures.",
        "canonical_alphabet_changed": False,
    }


__all__ = ["run_model_comparison"]
