"""Typed, loss-aware qualification of active Tinygrad rewrite pairs.

This consumes existing expression and law records. It deliberately does not
equate Tinygrad operations with mathematical operators unless a bounded
candidate interpretation is stated in the result.
"""
from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from typing import Any


def _sha(value: Any) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                     allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _walk(node: dict[str, Any]):
    yield node
    if node.get("kind") == "binary":
        yield from _walk(node["left"])
        yield from _walk(node["right"])


def _dtype_family(value: Any) -> str:
    return str(value).rsplit(".", 1)[-1]


def _canonical_poly(poly: dict[tuple[Any, ...], int]) -> dict[tuple[Any, ...], int]:
    """Return the unique sparse-polynomial representation, with zero omitted."""
    return {monomial: coefficient for monomial, coefficient in poly.items() if coefficient != 0}


def _native_domain(source: dict[str, Any], result: dict[str, Any]) -> list[dict[str, Any]]:
    domain = set()
    for node in (*_walk(source), *_walk(result)):
        native_type = node.get("native_type")
        if isinstance(native_type, dict):
            domain.add(json.dumps(native_type, sort_keys=True, separators=(",", ":"), ensure_ascii=False))
    return [json.loads(item) for item in sorted(domain)]


def _typed_pair_key(source: dict[str, Any], result: dict[str, Any]) -> str:
    return _sha({"source": source, "result": result,
                 "native_domain": _native_domain(source, result)})


def _legacy_typed_pair_key(source: dict[str, Any], result: dict[str, Any]) -> str:
    """Read-only bridge for the prior key shape, retained for auditability."""
    dtype_names = sorted({str(item.get("native_type", {}).get("native_dtype"))
                          for item in (*_walk(source), *_walk(result))})
    return _sha({"source": source, "result": result, "native_domain": dtype_names})


def _poly(node: dict[str, Any], variables: dict[str, str]):
    """Small exact Z-polynomial normal form, used only for the declared subset."""
    kind = node.get("kind")
    if kind == "constant" and type(node.get("value")) is int:
        return _canonical_poly({(): node["value"]})
    if kind == "variable" and isinstance(node.get("variable_id"), str):
        variables.setdefault(node["variable_id"], f"v{len(variables)}")
        return {(variables[node["variable_id"]],): 1}
    if kind != "binary":
        raise ValueError("POLYNOMIAL_NODE_UNSUPPORTED")
    left, right = _poly(node["left"], variables), _poly(node["right"], variables)
    op = node.get("native_operation")
    if op == "ADD":
        result = dict(left)
        for monomial, coefficient in right.items():
            result[monomial] = result.get(monomial, 0) + coefficient
        return _canonical_poly(result)
    if op == "MUL":
        result: dict[tuple[str, ...], int] = {}
        for left_monomial, left_coefficient in left.items():
            for right_monomial, right_coefficient in right.items():
                monomial = tuple(sorted(left_monomial + right_monomial))
                result[monomial] = result.get(monomial, 0) + left_coefficient * right_coefficient
        return _canonical_poly(result)
    raise ValueError("POLYNOMIAL_NATIVE_OPERATOR_UNSUPPORTED:" + str(op))


def _type_compatibility(source: dict[str, Any], result: dict[str, Any]) -> dict[str, Any]:
    sroot, rroot = source.get("native_type", {}), result.get("native_type", {})
    all_nodes = list(_walk(source)) + list(_walk(result))
    dtypes = sorted({str(item.get("native_type", {}).get("native_dtype")) for item in all_nodes})
    families = [_dtype_family(value) for value in dtypes]
    bool_seen = any(value in {"bool", "bool8"} for value in families)
    integer_candidate = bool(families) and all(value.startswith(("int", "uint", "weakint")) for value in families)
    same_root = (sroot.get("native_dtype") == rroot.get("native_dtype")
                 and sroot.get("native_width_bits") == rroot.get("native_width_bits")
                 and sroot.get("native_shape") == rroot.get("native_shape"))
    return {"source_root_type": sroot, "result_root_type": rroot,
            "all_native_dtypes": dtypes, "root_type_preserved": same_root,
            "contains_bool": bool_seen, "all_nodes_integer_named_native_types": integer_candidate,
            "mathematical_interpretation": "UNQUALIFIED"}


def qualify_active_pairs(extraction: dict[str, Any]) -> dict[str, Any]:
    rows = []
    syntax_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    typed_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for pair in extraction.get("pairs", []):
        if "typed_source_expression" not in pair:
            rows.append({"profile_identity": pair.get("identity"),
                         "status": "NOT_QUALIFIABLE_EXPRESSION_EXTRACTION_REFUSED",
                         "refusal": pair.get("expression_extraction_failure")})
            continue
        source, result = pair["typed_source_expression"], pair["typed_result_expression"]
        syntax_key = _sha({"source": pair["source_expression"], "result": pair["result_expression"]})
        type_info = _type_compatibility(source, result)
        typed_key = _typed_pair_key(source, result)
        legacy_typed_key = _legacy_typed_pair_key(source, result)
        syntax_groups[syntax_key].append(pair)
        typed_groups[typed_key].append(pair)
        variables: dict[str, str] = {}
        relation = "UNKNOWN"
        normal_form = None
        if (type_info["all_nodes_integer_named_native_types"] and type_info["root_type_preserved"]
                and not type_info["contains_bool"]):
            try:
                source_nf = _poly(source, variables)
                result_nf = _poly(result, variables)
                normal_form = {"source": [[list(k), v] for k, v in sorted(source_nf.items())],
                               "result": [[list(k), v] for k, v in sorted(result_nf.items())]}
                relation = "SAME_POLYNOMIAL_NORMAL_FORM_IN_CANDIDATE_Z_MODEL" if source_nf == result_nf else "DIFFERENT_POLYNOMIAL_NORMAL_FORMS_IN_CANDIDATE_Z_MODEL"
            except ValueError as exc:
                relation = "POLYNOMIAL_FRAGMENT_REFUSED:" + str(exc)
        elif type_info["contains_bool"]:
            relation = "BOOL_OR_BITWISE_DOMAIN_REQUIRES_NATIVE_OPERATION_CONTRACT"
        elif not type_info["root_type_preserved"]:
            relation = "ROOT_TYPE_OR_SHAPE_MISMATCH_REQUIRES_CONVERSION_CONTRACT"
        row = {"profile_identity": pair.get("identity"),
            "callback_id": pair.get("callback_id"), "syntax_pair_key": syntax_key,
            "typed_pair_key": typed_key, "legacy_typed_pair_key": legacy_typed_key,
            "type_contract": type_info,
            "candidate_relation": relation, "candidate_polynomial_normal_form": normal_form,
            "source": source, "result": result,
            "native_observation": "Tinygrad graph before/after pair was observed; operation invocation attribution retained separately",
            "promotion_status": "OBSERVATION_OR_CANDIDATE_ONLY",
            "general_law_promoted": False,
            "industrial_semantic_equivalence": "NOT_ESTABLISHED",
            "provenance": {"input_graph_sha256": pair.get("input_graph_sha256"),
                "result_graph_sha256": pair.get("result_graph_sha256"),
                "callback_events": pair.get("callback_events", [])}}
        rows.append(row)
    all_typed_pair_keys = {_typed_pair_key(p["typed_source_expression"], p["typed_result_expression"])
                           for p in extraction.get("pairs", []) if "typed_source_expression" in p}
    return {"schema": "IR_TYPED_ACTIVE_LAW_QUALIFICATION_V1",
        "observed_expression_pairs": len([x for x in extraction.get("pairs", []) if "typed_source_expression" in x]),
        "syntax_distinct_pairs": len(syntax_groups), "typed_distinct_pairs": len(typed_groups),
        "syntax_groups": [{"identity": key, "profile_ids": [p.get("identity") for p in group],
            "provenance_count": len(group),
            "typed_pair_keys": sorted({_typed_pair_key(p["typed_source_expression"], p["typed_result_expression"]) for p in group}),
            "legacy_typed_pair_keys": sorted({_legacy_typed_pair_key(p["typed_source_expression"], p["typed_result_expression"]) for p in group})}
            for key, group in sorted(syntax_groups.items())],
        "typed_groups": [{"identity": key, "profile_ids": [p.get("identity") for p in group],
            "provenance_count": len(group), "native_dtypes": sorted({str(n.get("native_type", {}).get("native_dtype"))
                for p in group for root in (p["typed_source_expression"], p["typed_result_expression"]) for n in _walk(root)})}
            for key, group in sorted(typed_groups.items())],
        "profiles": rows,
        "counts": {"candidate_integer_polynomial_equalities": sum(x.get("candidate_relation") == "SAME_POLYNOMIAL_NORMAL_FORM_IN_CANDIDATE_Z_MODEL" for x in rows),
            "bool_domain_unresolved": sum(x.get("candidate_relation") == "BOOL_OR_BITWISE_DOMAIN_REQUIRES_NATIVE_OPERATION_CONTRACT" for x in rows),
            "type_mismatch_or_conversion_needed": sum(x.get("candidate_relation") == "ROOT_TYPE_OR_SHAPE_MISMATCH_REQUIRES_CONVERSION_CONTRACT" for x in rows),
            "general_laws_promoted": 0},
        "typed_reference_integrity": {
            "syntax_group_keys_resolve": all(key in all_typed_pair_keys
                for group in syntax_groups.values() for key in
                {_typed_pair_key(p["typed_source_expression"], p["typed_result_expression"]) for p in group}),
            "distinct_typed_pair_key_count": len(all_typed_pair_keys),
            "legacy_key_mapping": [{"profile_identity": row.get("profile_identity"),
                "legacy_typed_pair_key": row.get("legacy_typed_pair_key"),
                "typed_pair_key": row.get("typed_pair_key")} for row in rows if row.get("typed_pair_key")],
        },
        "claim_boundary": "Polynomial normalization establishes equality only in the candidate Z expression model. It does not prove Tinygrad operation semantics, overflow behavior, or a native rewrite contract; Bool/bitwise pairs remain separate and unqualified."}
