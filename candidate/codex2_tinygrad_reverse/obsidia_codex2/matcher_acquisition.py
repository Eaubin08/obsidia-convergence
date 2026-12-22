"""Bounded active experiments against Tinygrad's authentic PatternMatcher.

This module uses the pinned Tinygrad UPat, PatternMatcher, and graph_rewrite
implementations. It does not patch the installed wheel. Callback instrumentation
wraps callbacks in a temporary PatternMatcher table and compares its graph result
with the uninstrumented native table.
"""
from __future__ import annotations

import inspect
import json
import types
from typing import Any
from .uop_graph import export_uop_graph


_ACTIVE_CALLBACKS: dict[int, tuple[str, Any, bool]] = {}
_ACTIVE_EVENTS: list[dict[str, Any]] | None = None


def _callback_dispatch(ctx=None, _callback_slot: int = -1, **captures):
    callback_id, callback, accepts_ctx = _ACTIVE_CALLBACKS[_callback_slot]
    result = callback(ctx=ctx, **captures) if accepts_ctx else callback(**captures)
    if _ACTIVE_EVENTS is not None:
        capture_graphs = {}
        for name, value in sorted(captures.items()):
            if getattr(value, "op", None) is not None:
                capture_graphs[name] = export_uop_graph(value,
                    source_ref=f"tinygrad-matcher-capture:{callback_id}:{name}",
                    tinygrad_version="0.14.0", include_arguments=True)
        _ACTIVE_EVENTS.append({
            "callback_id": callback_id,
            "callback_slot": _callback_slot,
            "capture_names": sorted(captures),
            "captures": {name: _native_value_summary(value) for name, value in sorted(captures.items())},
            "capture_graphs": capture_graphs,
            "returned_value": _native_value_summary(result),
            "returned_graph": (export_uop_graph(result, source_ref=f"tinygrad-matcher-return:{callback_id}",
                tinygrad_version="0.14.0", include_arguments=True) if getattr(result, "op", None) is not None else None),
            "returned_non_none": result is not None,
        })
    return result


def _native_value_summary(value: Any) -> dict[str, Any]:
    if value is None:
        return {"kind": "none"}
    op = getattr(value, "op", None)
    dtype = getattr(value, "dtype", None)
    if op is not None:
        return {"kind": "UOp", "native_op": getattr(op, "name", str(op)),
                "dtype": str(dtype), "source_count": len(getattr(value, "src", ())) }
    if type(value) in (str, int, float, bool):
        return {"kind": type(value).__name__, "value": value}
    return {"kind": type(value).__name__, "repr": repr(value)[:240]}


def _instrumented_matcher(native_matcher, matcher_name: str):
    from tinygrad.uop.ops import PatternMatcher

    entries = []
    callbacks: dict[int, tuple[str, Any, bool]] = {}
    for index, (pattern, callback) in enumerate(native_matcher.patterns):
        callback_id = f"{matcher_name}:{index}:{callback.__module__}.{callback.__name__}"
        accepts_ctx = "ctx" in inspect.signature(callback).parameters
        callbacks[index] = (callback_id, callback, accepts_ctx)
        wrapper = types.FunctionType(_callback_dispatch.__code__, globals(),
            f"_tinygrad_match_trace_{matcher_name}_{index}", (None, index))
        entries.append((pattern, wrapper))
    _ACTIVE_CALLBACKS.clear()
    _ACTIVE_CALLBACKS.update(callbacks)
    return PatternMatcher(entries, compiled=True), callbacks


def _children_for(pattern, variant: int):
    from tinygrad.uop.ops import UPat

    raw = pattern._in_src
    if raw is None:
        return ()
    if isinstance(raw, UPat):
        count = (0, 1, 2)[variant % 3]
        return tuple(raw for _ in range(count))
    if isinstance(raw, list):
        choices = getattr(pattern, "src", None) or []
        if not choices:
            return tuple(raw)
        return tuple(choices[variant % len(choices)])
    if isinstance(raw, tuple):
        return raw
    raise ValueError("UPAT_SOURCE_SHAPE_UNSUPPORTED:" + type(raw).__name__)


def _build_uop(pattern, variant: int, depth: int = 0, bindings: dict[str, Any] | None = None,
               expected_dtype=None, formation_plan_factory=None, planned_formation=None):
    from tinygrad.dtype import dtypes
    from tinygrad.uop.ops import Invalid, Ops, UOp, UPat

    if bindings is None:
        bindings = {}
    if depth > 12:
        raise ValueError("WITNESS_DEPTH_LIMIT")
    # UPat names are captures. Repeated names impose identity of the captured
    # native object; building a fresh child for each occurrence creates a
    # structurally plausible but semantically different witness.
    name = getattr(pattern, "name", None)
    if name and name in bindings:
        bound = bindings[name]
        if ((expected_dtype is not None and bound.dtype != expected_dtype)
                or not pattern.match(bound, {})):
            raise ValueError("BOUND_CAPTURE_DOES_NOT_SATISFY_PATTERN:" + str(name))
        return bound
    if pattern.is_any:
        choices = pattern.src[0] if pattern.src else ()
        if not choices:
            raise ValueError("UPAT_ANY_WITHOUT_ALTERNATIVES")
        last_error = None
        for offset in range(len(choices)):
            prior_bindings = dict(bindings)
            try:
                result = _build_uop(choices[(variant + offset) % len(choices)], variant + offset,
                                    depth + 1, bindings, expected_dtype, formation_plan_factory)
                return result
            except Exception as exc:
                bindings.clear()
                bindings.update(prior_bindings)
                last_error = exc
        raise ValueError("UPAT_ANY_ALTERNATIVES_UNBUILDABLE:" + type(last_error).__name__)

    ops = tuple(pattern.op or ())
    children_patterns = _children_for(pattern, variant)
    formation_plan = (planned_formation if planned_formation is not None else
                      formation_plan_factory(pattern, variant, expected_dtype)
                      if formation_plan_factory is not None else None)
    if formation_plan is not None and formation_plan.get("source_arity") != len(children_patterns):
        raise ValueError("SHARED_FORMATION_ARITY_PLAN_MISMATCH")
    planned_op = None
    planned_dtype = None
    native_bool_result_names = {"CMPEQ", "CMPNE", "CMPLT", "CMPLE", "CMPGT", "CMPGE"}
    def default_result_dtype(operation):
        if operation in {Ops.STACK, Ops.SINK, Ops.END, Ops.SOURCE}: return dtypes.void
        if operation.name in native_bool_result_names or (operation == Ops.CONST and pattern.arg is Invalid):
            return dtypes.bool
        return dtypes.int
    if formation_plan is not None:
        op_domain = ops or ((Ops.CONST,) if pattern.arg is not None else (Ops.BUFFER,))
        planned_op = next((candidate for candidate in op_domain
                           if getattr(candidate, "name", str(candidate)) == formation_plan.get("native_operation")), None)
        if planned_op is None:
            raise ValueError("SHARED_FORMATION_OPERATION_PLAN_MISMATCH")
        if pattern.match_dtype:
            planned_dtype = next((candidate for candidate in pattern.match_dtype
                                  if str(candidate) == formation_plan.get("native_dtype")), None)
            if planned_dtype is None:
                raise ValueError("SHARED_FORMATION_DTYPE_PLAN_MISMATCH")
        elif expected_dtype is not None:
            if str(expected_dtype) != formation_plan.get("native_dtype"):
                raise ValueError("SHARED_FORMATION_EXPECTED_DTYPE_PLAN_MISMATCH")
            planned_dtype = expected_dtype
        else:
            planned_dtype = default_result_dtype(planned_op)
            if str(planned_dtype) != formation_plan.get("native_dtype"):
                raise ValueError("SHARED_FORMATION_DEFAULT_DTYPE_PLAN_MISMATCH")
    homogeneous_ops = {Ops.ADD, Ops.SUB, Ops.MUL, Ops.AND, Ops.OR, Ops.XOR}
    comparison_ops = {getattr(Ops, op) for op in
        ("CMPEQ", "CMPNE", "CMPLT", "CMPLE", "CMPGT", "CMPGE") if hasattr(Ops, op)}
    def child_dtype(index: int, child: Any):
        if Ops.WHERE in ops and index == 0:
            return dtypes.bool
        if formation_plan is not None and planned_op in comparison_ops:
            # Comparison result dtype is Bool; operands share their native
            # value dtype. Do not propagate the result dtype to both inputs.
            child_domain = tuple(child.match_dtype or ())
            return dtypes.int if not child_domain or dtypes.int in child_domain else child_domain[0]
        if formation_plan is not None and planned_op in homogeneous_ops:
            child_domain = tuple(child.match_dtype or ())
            if child_domain and planned_dtype not in child_domain:
                raise ValueError("SHARED_FORMATION_OPERAND_TYPE_RELATION_REFUSED")
            return planned_dtype
        return None
    child_uops = tuple(_build_uop(child, variant + i, depth + 1, bindings,
                                  child_dtype(i, child), formation_plan_factory)
                       for i, child in enumerate(children_patterns))
    if not ops:
        if child_uops:
            raise ValueError("UNCONSTRAINED_OPERATION_WITH_CHILDREN")
        dtype = pattern.match_dtype[0] if pattern.match_dtype else (
            dtypes.bool if pattern.arg is Invalid else dtypes.int)
        if formation_plan is not None and pattern.match_dtype:
            dtype = next((candidate for candidate in pattern.match_dtype
                          if str(candidate) == formation_plan.get("native_dtype")), None)
            if dtype is None:
                raise ValueError("SHARED_FORMATION_DTYPE_PLAN_MISMATCH")
        elif formation_plan is not None and str(dtype) != formation_plan.get("native_dtype"):
            if expected_dtype is not None and str(expected_dtype) == formation_plan.get("native_dtype"):
                dtype = expected_dtype
            elif str(dtypes.void) == formation_plan.get("native_dtype"):
                dtype = dtypes.void
            else:
                raise ValueError("SHARED_FORMATION_DEFAULT_DTYPE_PLAN_MISMATCH")
        if expected_dtype is not None:
            if pattern.match_dtype and expected_dtype not in pattern.match_dtype:
                raise ValueError("EXPECTED_DTYPE_NOT_ADMITTED_BY_PATTERN")
            if formation_plan is not None and str(expected_dtype) != formation_plan.get("native_dtype"):
                raise ValueError("SHARED_FORMATION_EXPECTED_DTYPE_PLAN_MISMATCH")
            dtype = expected_dtype
        if pattern.arg is not None:
            result = UOp(Ops.CONST, dtype=dtype, arg=pattern.arg, src=())
        else:
            result = UOp.variable(pattern.name or f"w{depth}", -8, 8, dtype=dtype)
        if name:
            bindings[name] = result
        _assert_plan_consumed(formation_plan, result, len(children_patterns))
        return result

    op = planned_op if formation_plan is not None else ops[variant % len(ops)]
    dtype = (pattern.match_dtype[variant % len(pattern.match_dtype)]
             if pattern.match_dtype else
             default_result_dtype(op))
    if formation_plan is not None and pattern.match_dtype:
        dtype = next((candidate for candidate in pattern.match_dtype
                      if str(candidate) == formation_plan.get("native_dtype")), None)
        if dtype is None:
            raise ValueError("SHARED_FORMATION_DTYPE_PLAN_MISMATCH")
    elif formation_plan is not None and expected_dtype is not None:
        if str(expected_dtype) != formation_plan.get("native_dtype"):
            raise ValueError("SHARED_FORMATION_EXPECTED_DTYPE_PLAN_MISMATCH")
        dtype = expected_dtype
    elif formation_plan is not None and str(dtype) != formation_plan.get("native_dtype"):
        raise ValueError("SHARED_FORMATION_DEFAULT_DTYPE_PLAN_MISMATCH")
    if expected_dtype is not None:
        if pattern.match_dtype and expected_dtype not in pattern.match_dtype:
            raise ValueError("EXPECTED_DTYPE_NOT_ADMITTED_BY_PATTERN")
        if formation_plan is not None and str(expected_dtype) != formation_plan.get("native_dtype"):
            raise ValueError("SHARED_FORMATION_EXPECTED_DTYPE_PLAN_MISMATCH")
        dtype = expected_dtype
    arg = pattern.arg
    if op in {Ops.CAST, Ops.BITCAST} and arg is None:
        arg = dtype
    if op == Ops.CONST:
        result = UOp.const(0 if arg is None else arg, dtype=dtype)
        if name:
            bindings[name] = result
        _assert_plan_consumed(formation_plan, result, len(children_patterns))
        return result
    if op == Ops.BUFFER and arg is None and not child_uops:
        result = UOp.variable(pattern.name or f"w{depth}", -8, 8, dtype=dtype)
        if name:
            bindings[name] = result
        _assert_plan_consumed(formation_plan, result, len(children_patterns))
        return result
    if op == Ops.INDEX and child_uops:
        # INDEX construction invokes Tinygrad shape semantics. Keep this witness
        # attempt fail-closed unless the native builder accepts the exact inputs.
        result = UOp(op, dtype=dtype, src=child_uops, arg=arg)
    else:
        result = UOp(op, dtype=dtype, src=child_uops, arg=arg)
    if name:
        bindings[name] = result
    _assert_plan_consumed(formation_plan, result, len(children_patterns))
    return result


def _assert_plan_consumed(plan: dict[str, Any] | None, result: Any, pattern_source_arity: int) -> None:
    if plan is None:
        return
    # source_arity is the number of UPat child slots consumed by the builder.
    # Native leaves such as BUFFER may carry mandatory metadata src nodes;
    # keep their actual graph arity separate from the plan field.
    observed = {"native_operation": result.op.name,
                "native_dtype": str(result.dtype),
                "source_arity": pattern_source_arity}
    for field in ("native_operation", "native_dtype", "source_arity"):
        if observed[field] != plan.get(field):
            raise ValueError("SHARED_FORMATION_PLAN_FIELD_NOT_CONSUMED:" + field + ":planned=" +
                             str(plan.get(field)) + ":observed=" + str(observed[field]) +
                             ":plan_op=" + str(plan.get("native_operation")) + ":result_op=" + result.op.name)


def _brief_captures(captures: dict[str, Any]) -> dict[str, Any]:
    return {name: _native_value_summary(value) for name, value in sorted(captures.items())}


def _same_native_graph(left: Any, right: Any) -> bool:
    return (left.op, left.dtype, left.arg, left.tag, left.src) == (right.op, right.dtype, right.arg, right.tag, right.src)


def acquire_active_pattern_profiles(max_variants_per_pattern: int = 16,
                                    formation_plan_factory=None) -> dict[str, Any]:
    """Generate bounded witnesses and exercise the pinned native matcher tables."""
    global _ACTIVE_EVENTS
    from tinygrad.uop.ops import graph_rewrite
    from tinygrad.uop.symbolic import symbolic, symbolic_simple
    from .uop_graph import export_uop_graph

    if type(max_variants_per_pattern) is not int or not 1 <= max_variants_per_pattern <= 32:
        raise ValueError("PATTERN_WITNESS_BUDGET_OUT_OF_RANGE")
    matcher_by_name = {"symbolic_simple": symbolic_simple, "symbolic": symbolic}
    profile_rows: list[dict[str, Any]] = []
    for matcher_name, native_matcher in matcher_by_name.items():
        instrumented, callback_table = _instrumented_matcher(native_matcher, matcher_name)
        for pattern_index, (pattern, callback) in enumerate(native_matcher.patterns):
            row: dict[str, Any] = {
                "identity": f"{matcher_name}:{pattern_index}",
                "callback_id": f"{matcher_name}:{pattern_index}:{callback.__module__}.{callback.__name__}",
                "callback_module": callback.__module__, "callback_name": callback.__name__,
                "root_operations": [op.name for op in (pattern.op or ())],
                "callback_source_sha256": None,
                "direct_pattern_match": False,
                "callback_selected_by_complete_matcher": False,
                "callback_returned_non_none": False,
                "graph_rewrite_applied": False,
                "instrumented_graph_agrees_with_native": None,
                "witness_generation_status": "NOT_ATTEMPTED",
                "matcher_status": "NOT_ATTEMPTED",
                "captures": {}, "callback_events": [],
                "input_graph": None, "result_graph": None,
                "failure": None,
            }
            if formation_plan_factory is not None:
                set_context = getattr(formation_plan_factory, "set_pattern_context", None)
                if callable(set_context):
                    set_context(pattern, row["callback_id"], matcher_name)
            try:
                callback_source = inspect.getsource(callback)
                import hashlib
                row["callback_source_sha256"] = hashlib.sha256(callback_source.encode("utf-8")).hexdigest()
            except (OSError, TypeError):
                pass

            attempts: list[dict[str, Any]] = []
            last_build_error = None
            accepted = False
            for variant in range(max_variants_per_pattern):
                attempt: dict[str, Any] = {"variant": variant, "upat_status": "NOT_CHECKED",
                                           "complete_matcher_status": "NOT_RUN"}
                formation_plan = None
                try:
                    formation_plan = (formation_plan_factory(pattern, variant, None)
                                      if formation_plan_factory is not None else None)
                    candidate = _build_uop(pattern, variant,
                        formation_plan_factory=formation_plan_factory,
                        planned_formation=formation_plan)
                    if formation_plan is not None:
                        attempt["shared_formation_plan"] = formation_plan
                        observed_plan_fields = {"native_operation": candidate.op.name,
                            "native_dtype": str(candidate.dtype),
                            "source_arity": len(_children_for(pattern, variant))}
                        attempt["formation_plan_consumption"] = {
                            "planned": {key: formation_plan.get(key) for key in observed_plan_fields},
                            "observed_root_uop": observed_plan_fields,
                            "actual_native_root_src_arity": len(candidate.src),
                            "native_imposed_src_arity_difference": len(candidate.src) != observed_plan_fields["source_arity"],
                            "consumed_fields": [key for key, value in observed_plan_fields.items()
                                                if value == formation_plan.get(key)],
                            "all_fields_consumed": all(value == formation_plan.get(key)
                                                       for key, value in observed_plan_fields.items()),
                            "enum_domain_indices": formation_plan.get("enum_domain_indices"),
                            "raw_product_cardinality": formation_plan.get("generation_domain_cardinality")}
                    matches = pattern.match(candidate, {})
                    attempt["upat_status"] = "MATCHED" if matches else "NO_MATCH"
                    if not matches:
                        if formation_plan is not None and formation_plan_factory is not None:
                            recorder = getattr(formation_plan_factory, "record_native_refusal", None)
                            if callable(recorder):
                                recorder(pattern, formation_plan, "TINYGRAD_UPAT_MATCH_RETURNED_NO_MATCH")
                                attempt["formation_constraint_learning"] = "RECORDED_FOR_NEXT_GENERATION"
                        attempts.append(attempt)
                        continue
                    # Preserve the historical meaning of direct_pattern_match:
                    # the native UPat accepted this candidate. Complete
                    # PatternMatcher validity is tracked separately below.
                    row["direct_pattern_match"] = True
                    row["witness_generation_status"] = "NATIVE_UPAT_MATCH_WITNESS_BUILT"
                    if row["input_graph"] is None:
                        row["witness_variant"] = variant
                        row["captures"] = _brief_captures(matches[0])
                        row["input_graph"] = export_uop_graph(candidate,
                            source_ref=f"tinygrad-pattern-witness:{matcher_name}:{pattern_index}:input",
                            tinygrad_version="0.14.0", include_arguments=True)
                    attempt["input_graph_sha256"] = export_uop_graph(candidate,
                        source_ref=f"tinygrad-pattern-witness:{matcher_name}:{pattern_index}:attempt:{variant}",
                        tinygrad_version="0.14.0", include_arguments=True).get("graph_sha256")
                    try:
                        native_result = graph_rewrite(candidate, native_matcher)
                        native_graph_changed = not _same_native_graph(candidate, native_result)
                        _ACTIVE_EVENTS = []
                        traced_result = graph_rewrite(candidate, instrumented)
                        events = list(_ACTIVE_EVENTS)
                        _ACTIVE_EVENTS = None
                    except Exception as exc:
                        _ACTIVE_EVENTS = None
                        attempt["complete_matcher_status"] = "REFUSED_RETRYING_VARIANT"
                        attempt["failure"] = f"{type(exc).__name__}:{str(exc)[:400]}"
                        attempts.append(attempt)
                        last_build_error = attempt["failure"]
                        continue

                    # A completed matcher result, including a no-rewrite result,
                    # is a valid observation and ends witness refinement.
                    row["witness_variant"] = variant
                    row["witness_generation_status"] = "NATIVE_UPAT_MATCH_WITNESS_BUILT"
                    row["direct_pattern_match"] = True
                    row["shared_formation_plan"] = formation_plan
                    row["captures"] = _brief_captures(matches[0])
                    row["input_graph"] = export_uop_graph(candidate,
                        source_ref=f"tinygrad-pattern-witness:{matcher_name}:{pattern_index}:input",
                        tinygrad_version="0.14.0", include_arguments=True)
                    row["callback_events"] = [{**event,
                        "is_target_pattern_callback": event["callback_id"] == row["callback_id"]}
                        for event in events]
                    row["callback_selected_by_complete_matcher"] = any(
                        event["callback_id"] == row["callback_id"] for event in events)
                    row["callback_returned_non_none"] = any(
                        event["callback_id"] == row["callback_id"] and event["returned_non_none"]
                        for event in events)
                    row["graph_rewrite_applied"] = not _same_native_graph(candidate, traced_result)
                    row["instrumented_graph_agrees_with_native"] = _same_native_graph(native_result, traced_result)
                    row["native_graph_changed"] = native_graph_changed
                    row["result_graph"] = export_uop_graph(traced_result,
                        source_ref=f"tinygrad-pattern-witness:{matcher_name}:{pattern_index}:result",
                        tinygrad_version="0.14.0", include_arguments=True)
                    row["matcher_status"] = ("NATIVE_MATCHER_CALLBACK_ATTRIBUTED_AND_GRAPH_REWRITE_REPLAYED"
                        if row["callback_selected_by_complete_matcher"] and row["instrumented_graph_agrees_with_native"]
                        else "NATIVE_MATCHER_RAN_NO_TARGET_CALLBACK_SELECTED")
                    attempt["complete_matcher_status"] = "COMPLETED"
                    attempt["native_graph_changed"] = native_graph_changed
                    attempt["instrumentation_agrees_with_native"] = row["instrumented_graph_agrees_with_native"]
                    attempts.append(attempt)
                    accepted = True
                    break
                except Exception as exc:
                    _ACTIVE_EVENTS = None
                    last_build_error = f"{type(exc).__name__}:{str(exc)[:240]}"
                    attempt["complete_matcher_status"] = "WITNESS_CONSTRUCTION_REFUSED"
                    attempt["failure"] = last_build_error
                    if formation_plan is not None and formation_plan_factory is not None:
                        observer = getattr(formation_plan_factory, "record_non_native_refusal", None)
                        if callable(observer):
                            observer(pattern, formation_plan, last_build_error)
                            attempt["refusal_classification"] = "CONSTRUCTOR_OR_PLAN_REFUSAL_NOT_LEARNED_AS_NATIVE_NEGATIVE"
                    attempts.append(attempt)
            row["witness_attempts"] = attempts
            row["witness_retry_count"] = max(0, len(attempts) - 1)
            if not accepted:
                if not row["direct_pattern_match"]:
                    row["witness_generation_status"] = "NO_MATCHING_WITNESS_WITHIN_BUDGET"
                    row["matcher_status"] = "WITNESS_NOT_BUILT_OR_PATTERN_NOT_SATISFIED"
                else:
                    row["matcher_status"] = "NATIVE_MATCHER_REFUSED_OR_CALLBACK_FAILED"
                row["failure"] = last_build_error or "ALL_GENERATED_CANDIDATES_FAILED_NATIVE_UPAT_OR_COMPLETE_MATCHER"
            profile_rows.append(row)

    counts = {
        "catalogued_patterns": len(profile_rows),
        "witnesses_generated_and_directly_matched": sum(row["direct_pattern_match"] for row in profile_rows),
        "complete_matcher_valid_witnesses": sum(row.get("matcher_status") in {
            "NATIVE_MATCHER_CALLBACK_ATTRIBUTED_AND_GRAPH_REWRITE_REPLAYED",
            "NATIVE_MATCHER_RAN_NO_TARGET_CALLBACK_SELECTED"} for row in profile_rows),
        "complete_matcher_refused_after_upat_match": sum(
            row.get("matcher_status") == "NATIVE_MATCHER_REFUSED_OR_CALLBACK_FAILED"
            for row in profile_rows),
        "complete_matcher_callbacks_attributed": sum(row["callback_selected_by_complete_matcher"] for row in profile_rows),
        "target_callbacks_returned_non_none": sum(row["callback_returned_non_none"] for row in profile_rows),
        "graph_rewrites_applied": sum(row["graph_rewrite_applied"] for row in profile_rows),
        "instrumentation_agrees_with_native_count": sum(row["instrumented_graph_agrees_with_native"] is True for row in profile_rows),
        "matcher_refusals_or_callback_failures": sum(row["matcher_status"] == "NATIVE_MATCHER_REFUSED_OR_CALLBACK_FAILED" for row in profile_rows),
        "witness_failures_within_budget": sum(row["witness_generation_status"] != "NATIVE_UPAT_MATCH_WITNESS_BUILT" for row in profile_rows),
        "native_graph_changed_without_target_callback": sum(
            row.get("native_graph_changed") is True and not row["callback_selected_by_complete_matcher"]
            for row in profile_rows),
        "target_callback_selected_without_native_graph_change": sum(
            row["callback_selected_by_complete_matcher"] and row.get("native_graph_changed") is False
            for row in profile_rows),
        "native_graph_changed_with_target_callback_selected": sum(
            row.get("native_graph_changed") is True and row["callback_selected_by_complete_matcher"]
            for row in profile_rows),
        "instrumentation_disagreements": sum(row["instrumented_graph_agrees_with_native"] is False
            for row in profile_rows),
        "matcher_refusal_retries": sum(row.get("witness_retry_count", 0) for row in profile_rows),
    }
    _ACTIVE_CALLBACKS.clear()
    return {
        "schema": "OBSIDIA_IR_NATIVE_MATCHER_ACTIVE_QUALIFICATION_V1",
        "tinygrad_version": "0.14.0", "budget": {"max_variants_per_pattern": max_variants_per_pattern,
            "maximum_pattern_depth": 12, "matcher": "native Tinygrad PatternMatcher compiled path",
            "graph_rewriter": "native Tinygrad graph_rewrite"},
        "counts": counts, "profiles": profile_rows,
        "instrumentation": {"wheel_modified": False, "callbacks_wrapped_in_memory": True,
            "native_callback_bodies_reused": True, "pattern_order_preserved": True,
            "compiled_matcher_used": True, "unwrapped_native_result_compared": True,
            "gpu_execution": False, "tensor_realization": False},
        "status": "BOUNDED_ACTIVE_NATIVE_MATCHER_EXPERIMENTS",
        "qualification_boundary": "A generated UPat witness and attributed callback establish that this fixture matched and rewrote under Tinygrad 0.14.0. They do not prove the callback's general semantic law or universal pattern coverage.",
    }
