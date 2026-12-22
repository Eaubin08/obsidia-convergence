"""Loss-aware analysis of active Tinygrad matcher observations.

This module consumes records from the existing matcher experiment and reuses
the existing UOp constructor, expression projection, predicate/reporting and
law registry. It does not add a matcher, expression alphabet, or composer.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from typing import Any


def _digest(value: Any) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                     allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _root_native_op(graph: dict[str, Any] | None) -> str | None:
    if not graph or not graph.get("nodes"):
        return None
    return graph["nodes"][-1].get("native_op")


def _native_type_record(node: Any) -> dict[str, Any]:
    """Keep the native type contract at every expression node.

    Tinygrad DType names are not silently interpreted as mathematical Int or
    BitVec. The exact native descriptor is primary; familiar fields are only
    recorded when the installed object exposes them.
    """
    dtype = getattr(node, "dtype", None)
    name = str(dtype) if dtype is not None else None
    itemsize = getattr(dtype, "itemsize", None)
    count = getattr(dtype, "count", None)
    shape = getattr(node, "shape", None)
    width = itemsize * 8 if type(itemsize) is int and itemsize > 0 else None
    dtype_family = name.rsplit(".", 1)[-1] if name else ""
    if dtype_family in {"bool", "bool8"}:
        candidate_domain = "BOOL_CANDIDATE_NATIVE_SEMANTICS_UNQUALIFIED"
    elif dtype_family.startswith("uint"):
        candidate_domain = "UNSIGNED_BITVECTOR_CANDIDATE_NATIVE_SEMANTICS_UNQUALIFIED"
    elif dtype_family.startswith("int"):
        candidate_domain = "SIGNED_INTEGER_OR_BITVECTOR_AMBIGUOUS"
    elif dtype_family.startswith("weak"):
        candidate_domain = "WEAK_INTEGER_NATIVE_DOMAIN_UNQUALIFIED"
    else:
        candidate_domain = "NATIVE_TYPE_ONLY"
    return {"native_dtype": name, "native_dtype_repr": repr(dtype),
            "native_width_bits": width, "native_count": count,
            "native_shape": list(shape) if isinstance(shape, tuple) else shape,
            "mathematical_domain_candidate": candidate_domain,
            "domain_interpretation_qualified": False}


def _native_arg_record(node: Any) -> Any:
    """Serialize stable argument descriptors without using repr as identity."""
    arg = getattr(node, "arg", None)
    if arg is None or type(arg) in (str, int, float, bool):
        return arg
    values = {}
    for key in ("name", "slot", "dtype", "addrspace", "vmin", "vmax", "vmin_vmax",
                "multiple_of", "offset", "size", "device", "shape"):
        if hasattr(arg, key):
            value = getattr(arg, key)
            if value is None or type(value) in (str, int, float, bool):
                values[key] = value
            elif isinstance(value, (tuple, list)) and all(x is None or type(x) in (str, int, float, bool) for x in value):
                values[key] = list(value)
            else:
                values[key] = str(value)
    return {"native_type": type(arg).__name__, "fields": values,
            "unserialized_fields_possible": True}


def _typed_uop_expression(node: Any, *, identity_by_descriptor: dict[str, str] | None = None) -> dict[str, Any]:
    """Project a supported UOp recursively while retaining node-local facts."""
    from .industrial_law_reuse import _uop_expr
    op = getattr(getattr(node, "op", None), "name", str(getattr(node, "op", None)))
    type_record = _native_type_record(node)
    base = {"native_operation": op, "native_type": type_record,
            "native_argument": _native_arg_record(node),
            "native_source_count": len(getattr(node, "src", ())),
            "native_semantics_status": "EXPRESSION_SHAPE_ONLY_NATIVE_SEMANTICS_UNQUALIFIED"}
    if op in {"BUFFER", "DEFINE_VAR"}:
        descriptor = {"arg": base["native_argument"], "dtype": type_record,
                     "op": op}
        variable_id = _digest(descriptor)
        if identity_by_descriptor is not None:
            # Identical native descriptors denote a candidate identity only;
            # the report retains the descriptor so callers can inspect aliases.
            identity_by_descriptor.setdefault(variable_id, variable_id)
        return {**base, "kind": "variable", "name": getattr(node.arg, "name", None) or "x",
                "variable_id": variable_id,
                "identity_basis": "native argument descriptor + dtype + op",
                "identity_scope": "stable descriptor identity; not a physical memory identity"}
    if op == "CONST":
        raw = _uop_expr(node)  # preserves the pre-existing closed-fragment refusal
        return {**base, **raw}
    if op in {"ADD", "MUL", "AND", "OR", "XOR"} and len(node.src) == 2:
        operator = {"ADD": "add", "MUL": "mul", "AND": "bit_and",
                    "OR": "bit_or", "XOR": "bit_xor"}[op]
        return {**base, "kind": "binary", "operator": operator,
                "left": _typed_uop_expression(node.src[0], identity_by_descriptor=identity_by_descriptor),
                "right": _typed_uop_expression(node.src[1], identity_by_descriptor=identity_by_descriptor),
                "relations": [{"kind": "UOP_SOURCE_DEPENDENCY", "operand_index": 0},
                              {"kind": "UOP_SOURCE_DEPENDENCY", "operand_index": 1}],
                "constraints": [], "effects": "NOT_QUALIFIED_FROM_EXPRESSION_PROJECTION"}
    # Keep unsupported operations as explicit refusals instead of allowing an
    # opaque native name to masquerade as an interpreted mathematical node.
    raise ValueError("UOP_EXPRESSION_OUTSIDE_TRANSFER_GRAMMAR:" + op)


def extract_active_rewrite_pairs(profiles: list[dict[str, Any]]) -> dict[str, Any]:
    """Rebuild each changed UOp graph from exported records, then project only
    the existing closed integer expression fragment. Refusals are retained.
    """
    from tinygrad.dtype import dtypes
    from tinygrad.uop.ops import AddrSpace, Ops, ParamArg, UOp
    from .industrial_law_reuse import _uop_expr
    from .uop_graph import construct_tinygrad_uops

    rows: list[dict[str, Any]] = []
    failure_counts: Counter[str] = Counter()
    for profile in profiles:
        if not profile.get("native_graph_changed"):
            continue
        row: dict[str, Any] = {
            "identity": profile["identity"],
            "callback_id": profile["callback_id"],
            "callback_selected_by_complete_matcher": profile.get("callback_selected_by_complete_matcher", False),
            "target_callback_returned_non_none": profile.get("callback_returned_non_none", False),
            "callback_events": profile.get("callback_events", []),
            "input_graph_sha256": (profile.get("input_graph") or {}).get("graph_sha256"),
            "result_graph_sha256": (profile.get("result_graph") or {}).get("graph_sha256"),
            "source_graph_record": profile.get("input_graph"),
            "result_graph_record": profile.get("result_graph"),
            "source_root_op": _root_native_op(profile.get("input_graph")),
            "result_root_op": _root_native_op(profile.get("result_graph")),
            "qualification": "STRUCTURAL_REWRITE_OBSERVED",
            "semantic_equivalence": "NOT_ESTABLISHED",
        }
        try:
            source_nodes = construct_tinygrad_uops(
                profile["input_graph"], ops=Ops, uop_type=UOp, dtype_catalogue=dtypes,
                enum_types={"AddrSpace": AddrSpace}, native_types={"ParamArg": ParamArg})
            result_nodes = construct_tinygrad_uops(
                profile["result_graph"], ops=Ops, uop_type=UOp, dtype_catalogue=dtypes,
                enum_types={"AddrSpace": AddrSpace}, native_types={"ParamArg": ParamArg})
            source_expr = _uop_expr(source_nodes[-1])
            result_expr = _uop_expr(result_nodes[-1])
            source_typed = _typed_uop_expression(source_nodes[-1])
            result_typed = _typed_uop_expression(result_nodes[-1])
            source_graph = profile.get("input_graph") or {}
            result_graph = profile.get("result_graph") or {}
            source_node_types = [row.get("dtype_descriptor") for row in source_graph.get("nodes", [])]
            result_node_types = [row.get("dtype_descriptor") for row in result_graph.get("nodes", [])]
            row.update({"source_expression": source_expr, "result_expression": result_expr,
                "typed_source_expression": source_typed, "typed_result_expression": result_typed,
                "source_graph_record": source_graph, "result_graph_record": result_graph,
                "source_node_type_descriptors": source_node_types,
                "result_node_type_descriptors": result_node_types,
                "source_expression_sha256": _digest(source_expr),
                "result_expression_sha256": _digest(result_expr),
                "typed_source_expression_sha256": _digest(source_typed),
                "typed_result_expression_sha256": _digest(result_typed),
                "native_variable_ids": sorted({item["variable_id"] for item in _walk_typed(source_typed)
                    if item.get("kind") == "variable"}),
                "result_native_variable_ids": sorted({item["variable_id"] for item in _walk_typed(result_typed)
                    if item.get("kind") == "variable"}),
                "expression_relation": ("SAME_CLOSED_EXPRESSION_SHAPE" if source_expr == result_expr
                    else "CLOSED_EXPRESSION_PAIR_EXTRACTED"),
                "expression_fragment": "existing _uop_expr grammar: variables, integer constants, ADD/MUL/AND/OR/XOR",
                "type_contract": {
                    "source_root_dtype": (profile.get("input_graph", {}).get("nodes", [])[-1].get("dtype")
                        if profile.get("input_graph", {}).get("nodes") else None),
                    "result_root_dtype": (profile.get("result_graph", {}).get("nodes", [])[-1].get("dtype")
                        if profile.get("result_graph", {}).get("nodes") else None),
                },
                "qualification": "NATIVE_GRAPH_ROUNDTRIP_AND_CLOSED_EXPRESSION_EXTRACTION"})
        except Exception as exc:
            reason = f"{type(exc).__name__}:{str(exc)[:240]}"
            failure_counts[reason.split(":", 1)[0] + ":" + str(exc).split(":", 1)[0]] += 1
            row.update({"expression_relation": "NOT_EXTRACTED_OUTSIDE_CLOSED_FRAGMENT_OR_RECORD_CONTRACT",
                        "expression_extraction_failure": reason})
        rows.append(row)
    qualified_rows = [row for row in rows if "typed_source_expression" in row]
    groups: dict[str, list[dict[str, Any]]] = {}
    for row in qualified_rows:
        key = _digest({"source": row["typed_source_expression"],
                       "result": row["typed_result_expression"],
                       "root_type_contract": row.get("type_contract")})
        groups.setdefault(key, []).append(row)
    distinct_pairs = [{"pair_identity": key,
        "source_typed_expression": values[0]["typed_source_expression"],
        "result_typed_expression": values[0]["typed_result_expression"],
        "provenance": [{"profile_identity": item["identity"], "callback_id": item.get("callback_id"),
            "input_graph_sha256": item.get("input_graph_sha256"), "result_graph_sha256": item.get("result_graph_sha256"),
            "callback_events": item.get("callback_events", [])} for item in values],
        "provenance_count": len(values),
        "semantic_qualification": "OBSERVATION_ONLY_TYPED_DOMAIN_NOT_YET_PROVED"}
        for key, values in sorted(groups.items())]
    return {
        "schema": "OBSIDIA_IR_ACTIVE_REWRITE_MATHEMATICAL_EXTRACTION_V1",
        "source_of_truth": "IR_NATIVE_MATCHER_ACTIVE_QUALIFICATION.json",
        "changed_graph_count": len(rows),
        "closed_expression_pair_count": sum("source_expression" in row for row in rows),
        "expression_extraction_refusals": dict(sorted(failure_counts.items())),
        "pairs": rows,
        "typed_distinct_pair_count": len(distinct_pairs),
        "typed_distinct_pairs": distinct_pairs,
        "claim_boundary": "graph differences are native observations; projected expressions are limited to the existing closed fragment and are not, by themselves, proofs of semantic equivalence",
    }


def _walk_typed(expr: dict[str, Any]):
    yield expr
    if expr.get("kind") == "binary":
        yield from _walk_typed(expr["left"])
        yield from _walk_typed(expr["right"])


def analyze_matcher_constraints(active: dict[str, Any], catalogue: dict[str, Any]) -> dict[str, Any]:
    """Classify observed failures conservatively and attach native UPat and
    callback provenance. A diagnostic is evidence about that witness only.
    """
    pattern_by_id = {f"{row['matcher']}:{row['pattern_index']}": row
                     for row in catalogue.get("patterns", [])}
    failures: list[dict[str, Any]] = []
    refinements: list[dict[str, Any]] = []
    for profile in active.get("profiles", []):
        failure = profile.get("failure")
        if failure:
            prefix, _, detail = str(failure).partition(":")
            if prefix == "RuntimeError" and "where cond must be bool" in detail:
                cause = "NATIVE_BOOL_CONDITION_TYPE_CONSTRAINT_OBSERVED"
                evidence = "Tinygrad UOp constructor rejected this witness because its WHERE condition had integer dtype."
                status = "WITNESS_SPECIFIC_NATIVE_CONSTRAINT"
            elif prefix == "AssertionError" and "CAST/BITCAST arg must be DType" in detail:
                cause = "CAST_ARGUMENT_MUST_BE_NATIVE_DTYPE"
                evidence = "Tinygrad constructor assertion names the missing native DType argument."
                status = "NATIVE_CONSTRUCTOR_CONTRACT_OBSERVED"
            elif prefix == "IndexError" and "tuple index out of range" in detail:
                cause = "CALLBACK_INDEXED_STRUCTURE_OR_CARDINALITY_UNRESOLVED"
                evidence = "Callback raised during complete matcher application; source/callback and UPat contract are attached, but this message alone does not identify which index contract failed."
                status = "UNRESOLVED_REQUIRES_PROFILE_REFINEMENT"
            elif prefix == "OverflowError":
                cause = "CALLBACK_NUMERIC_DOMAIN_OR_FINITE_VALUE_RESTRICTION"
                evidence = "The callback could not convert the generated numeric result to an integer; no wider domain is inferred."
                status = "WITNESS_SPECIFIC_NUMERIC_REFUSAL"
            elif prefix == "ValueError" and "eval failed to be a single number" in detail:
                cause = "SYMBOLIC_WITNESS_NOT_DETERMINATE_FOR_CALLBACK"
                evidence = "Tinygrad symbolic evaluation found a non-singleton range for the generated variable condition."
                status = "WITNESS_SPECIFIC_DOMAIN_REFUSAL"
            elif prefix == "TypeError" and "NoneType" in detail:
                cause = "NATIVE_ARGUMENT_OR_SHAPE_MISSING"
                evidence = "Callback attempted to iterate an absent native field on this generated witness."
                status = "UNRESOLVED_NATIVE_ARGUMENT_CONTRACT"
            elif prefix == "TypeError":
                cause = "CALLBACK_INVOCATION_OR_RECEIVER_CONTRACT_MISMATCH"
                evidence = "The native callback raised a receiver/argument TypeError; this is not generalized as a Tinygrad operation constraint."
                status = "UNRESOLVED_CALLBACK_CONTRACT"
            else:
                cause = "OTHER_NATIVE_MATCHER_OR_CALLBACK_FAILURE"
                evidence = "Exception was retained verbatim; no generalized constraint is inferred."
                status = "UNRESOLVED"
            pattern = pattern_by_id.get(profile["identity"], {})
            failures.append({"identity": profile["identity"], "exception_type": prefix,
                "exception_message": detail, "cause_class": cause, "diagnostic_evidence": evidence,
                "qualification_status": status, "native_pattern": pattern.get("recursive_pattern"),
                "native_callback_source_sha256": pattern.get("callback_source_sha256"),
                "callback_id": profile.get("callback_id"),
                "input_graph_sha256": (profile.get("input_graph") or {}).get("graph_sha256"),
                "witness_generation_status": profile.get("witness_generation_status")})
        if profile.get("direct_pattern_match") and profile.get("native_graph_changed"):
            refinements.append({"identity": profile["identity"],
                "status": "WITNESS_REFINED_AND_NATIVE_REWRITE_OBSERVED",
                "callback_selected": profile.get("callback_selected_by_complete_matcher"),
                "target_callback_returned_non_none": profile.get("callback_returned_non_none"),
                "native_graph_changed": True,
                "callback_events": profile.get("callback_events", []),
                "input_graph_sha256": (profile.get("input_graph") or {}).get("graph_sha256"),
                "result_graph_sha256": (profile.get("result_graph") or {}).get("graph_sha256")})
    categories = Counter(row["cause_class"] for row in failures)
    return {
        "schema": "OBSIDIA_IR_MATCHER_FAILURE_CONSTRAINT_ANALYSIS_V1",
        "tinygrad_version": active.get("tinygrad_version"),
        "counts": {"observed_failures": len(failures), "refined_witness_rewrites": len(refinements),
                   "failure_classes": dict(sorted(categories.items()))},
        "failures": failures,
        "refinements": refinements,
        "constraint_boundary": "UPat constraints are native structural constraints. Callback diagnostics are witness-specific evidence unless a constructor/source contract establishes a broader rule.",
    }

