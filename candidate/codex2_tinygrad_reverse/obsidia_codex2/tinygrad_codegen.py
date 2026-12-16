"""Bounded Tinygrad native lowering and text rendering, without compilation.

The caller supplies a Tinygrad SINK and a native renderer. This module runs
Tinygrad's rewrite/lowering and linearizer APIs, then calls only Renderer.render.
It never calls a compiler, device runtime, realization, or generated program.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

from obsidia_codex2.uop_graph import export_uop_graph


class TinygradCodegenError(ValueError):
    pass


def _json_sha(value: Any) -> str:
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False,
                     separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _stable_graph_stage(root: Any, *, include_arguments: bool = False,
                        source_ref: str = "tinygrad:unspecified") -> dict[str, Any]:
    """Export full native graph detail and separately scoped fingerprints.

    The operation graph serializer owns dtype/argument/tag/metadata encoding,
    including redaction. Its graph digest distinguishes different redacted
    literals through their digest while withholding the literal itself.
    """
    try:
        graph = export_uop_graph(
            root, source_ref=source_ref, tinygrad_version="0.14.0",
            include_arguments=include_arguments,
        )
    except Exception as exc:
        raise TinygradCodegenError(f"TINYGRAD_GRAPH_EXPORT_FAILED:{type(exc).__name__}") from exc

    nodes = graph["nodes"]
    relations = graph["relations"]
    abstract_nodes = [{
        "node_id": node["node_id"],
        "native_op": node["native_op"],
        "dtype_descriptor": node["dtype_descriptor"],
        "shape": node["shape"],
        "source_count": node["source_count"],
    } for node in nodes]
    abstract_structure_sha = _json_sha({"nodes": abstract_nodes, "relations": relations})
    operational_sha = _json_sha({
        "tinygrad_version": graph["tinygrad_version"],
        "native_ops_catalogue": graph["native_ops_catalogue"],
        "nodes": nodes,
        "relations": relations,
        "graph_cyclic": graph["graph_cyclic"],
    })
    complete = graph["structural_reverse_available"] and include_arguments
    native_representation_sha = (_json_sha({
        "tinygrad_version": graph["tinygrad_version"],
        "source_object_kind": graph["source_object_kind"],
        "nodes": nodes,
        "relations": relations,
        "graph_cyclic": graph["graph_cyclic"],
    }) if complete else None)
    provenance_sha = _json_sha({
        "source_ref": source_ref,
        "tinygrad_version": graph["tinygrad_version"],
        "operational_graph_sha256": operational_sha,
    })
    return {
        "node_count": len(nodes),
        "relation_count": len(relations),
        "operation_counts": {name: sum(n["native_op"] == name for n in nodes)
                             for name in sorted({n["native_op"] for n in nodes})},
        "abstract_structure_sha256": abstract_structure_sha,
        "operational_graph_sha256": operational_sha,
        "native_representation_sha256": native_representation_sha,
        "native_representation_identity": "COMPLETE" if complete else "INCOMPLETE_OR_REDACTED",
        "provenance_sha256": provenance_sha,
        "source_ref": source_ref,
        "argument_policy": "INCLUDE_PORTABLE_ARGUMENTS" if include_arguments else "HASH_REDACT_ARGUMENTS",
        "structural_reverse_available": graph["structural_reverse_available"],
        "graph_sha256": graph["graph_sha256"],
        "graph_cyclic": graph["graph_cyclic"],
        "nodes": nodes,
        "relations": relations,
        "unknown_operations": graph["unknowns"],
        "information_loss": graph["information_loss"],
    }


def _native_identity_correspondence(before_root: Any, after_root: Any,
                                    before: dict[str, Any], after: dict[str, Any],
                                    before_label: str, after_label: str) -> list[dict[str, str]]:
    """Link only UOps that are the same native Python object across stages."""
    def object_nodes(root: Any, exported: dict[str, Any]) -> dict[int, str]:
        ordered: list[Any] = []
        seen: set[int] = set()

        def walk(node: Any) -> None:
            marker = id(node)
            if marker in seen:
                return
            seen.add(marker)
            for child in getattr(node, "src", ()):
                walk(child)
            ordered.append(node)

        walk(root)
        if len(ordered) != len(exported["nodes"]):
            raise TinygradCodegenError("STAGE_NODE_IDENTITY_INDEX_MISMATCH")
        return {id(node): exported["nodes"][index]["node_id"]
                for index, node in enumerate(ordered)}

    left = object_nodes(before_root, before)
    right = object_nodes(after_root, after)
    return [{"from_stage": before_label, "from_node": left[marker],
             "to_stage": after_label, "to_node": right[marker],
             "relation": "NATIVE_OBJECT_IDENTITY_PRESERVED", "evidence": "same_object_identity"}
            for marker in sorted(left.keys() & right.keys())]



def _trace_node_index(root: Any, exported: dict[str, Any]) -> dict[int, str]:
    ordered: list[Any] = []
    seen: set[int] = set()
    def walk(node: Any) -> None:
        marker = id(node)
        if marker in seen: return
        seen.add(marker)
        for child in getattr(node, "src", ()): walk(child)
        ordered.append(node)
    walk(root)
    if len(ordered) != len(exported["nodes"]):
        raise TinygradCodegenError("REWRITE_TRACE_NODE_INDEX_MISMATCH")
    return {int(node.trace_num): exported["nodes"][i]["node_id"] for i, node in enumerate(ordered)}


def trace_tinygrad_pattern_rewrite(root: Any, matcher: Any, *, name: str,
                                   source_ref: str = "tinygrad:controlled-rewrite") -> dict[str, Any]:
    """Record native PatternMatcher firings on a controlled graph, without execution.

    This uses Tinygrad 0.14.0's TrackedPatternMatcher and TRACK_MATCH_STATS trace
    records. It exports before/after graphs and links only native trace IDs that
    Tinygrad itself reports for each matched rewrite.
    """
    from tinygrad.helpers import Context
    from tinygrad.uop.ops import (PatternMatcher, TrackedPatternMatcher, graph_rewrite,
                                  tracked_ctxs, tracked_keys, uop_fields)
    if getattr(getattr(root, "op", None), "name", None) not in {
            "SINK", "ADD", "SUB", "MUL", "CONST", "CAST", "WHERE", "NEG"}:
        raise TinygradCodegenError("CONTROLLED_REWRITE_ROOT_REQUIRED")
    if not isinstance(matcher, PatternMatcher):
        raise TinygradCodegenError("NATIVE_PATTERN_MATCHER_REQUIRED")
    traced_matcher = matcher if isinstance(matcher, TrackedPatternMatcher) else TrackedPatternMatcher(matcher.patterns)
    before = _stable_graph_stage(root, include_arguments=True, source_ref=f"{source_ref}:before")
    before_index = _trace_node_index(root, before)
    ctx_start, key_start = len(tracked_ctxs), len(tracked_keys)
    rewritten = root
    try:
        with Context(TRACK_MATCH_STATS=2):
            rewritten = graph_rewrite(root, traced_matcher, name=name)
        after = _stable_graph_stage(rewritten, include_arguments=True, source_ref=f"{source_ref}:after")
        after_index = _trace_node_index(rewritten, after)
        trace_groups = list(tracked_ctxs[ctx_start:])
        firings = []
        for group in trace_groups:
            for rewrite in group:
                for before_trace, after_trace, location, elapsed in rewrite.matches:
                    before_node = before_index.get(before_trace)
                    after_node = after_index.get(after_trace)
                    before_operation = before["nodes"][int(before_node.split(":")[1])]["native_op"] if before_node else None
                    after_operation = after["nodes"][int(after_node.split(":")[1])]["native_op"] if after_node else None
                    firings.append({
                        "rewrite_name": rewrite.name,
                        "rule_location": {"file": str(location[0]).replace("\\", "/").split("/")[-1], "line": int(location[1])},
                        "before_trace_id": int(before_trace), "before_node_id": before_node,
                        "before_native_op": before_operation,
                        "after_trace_id": int(after_trace), "after_node_id": after_node,
                        "after_native_op": after_operation,
                        "native_reported_firing": True,
                    })
        return {
            "schema": "OBSIDIA_TINYGRAD_NATIVE_REWRITE_TRACE_V1",
            "status": "NATIVE_PATTERN_MATCH_TRACE_RECORDED" if firings else "NO_RULES_FIRED",
            "tinygrad_version": "0.14.0", "rewrite_name": name,
            "input_graph": before, "output_graph": after,
            "firings": firings,
            "trace_source": "TrackedPatternMatcher + TRACK_MATCH_STATS=2",
            "argument_policy": "PORTABLE_ARGUMENTS_INCLUDED_IN_CONTROLLED_FIXTURE",
            "program_executed": False, "tensor_realized": False,
            "execution_authorized": False, "allowed_to_act": False,
            "decision_authority": "KX108_ONLY",
            "limitations": ["Trace applies to the supplied controlled matcher and graph only.",
                "A trace firing proves the native matcher reported a replacement, not behavioral equivalence.",
                "The rule location is provenance for this process and is not an authenticated source identity."],
        }
    except Exception as exc:
        if isinstance(exc, TinygradCodegenError): raise
        raise TinygradCodegenError(f"TINYGRAD_REWRITE_TRACE_FAILED:{type(exc).__name__}") from exc
    finally:
        del tracked_ctxs[ctx_start:]
        del tracked_keys[key_start:]
        # Tinygrad stores a process-global trace-field table. Drop only IDs
        # created for this controlled source/output graph after records are copied.
        for node in (*getattr(root, "toposort", lambda: [])(), *getattr(rewritten, "toposort", lambda: [])()):
            uop_fields.pop(int(getattr(node, "trace_num", -1)), None)

def render_tinygrad_sink(sink: Any, renderer: Any, *, include_arguments: bool = False,
                         source_ref: str = "tinygrad:unspecified") -> dict[str, Any]:
    """Lower a native SINK and render source using Tinygrad's supplied renderer."""
    from tinygrad.codegen import full_rewrite_to_sink
    from tinygrad.codegen.late.linearizer import linearize
    from tinygrad.uop.ops import Ops

    if getattr(getattr(sink, "op", None), "name", None) != "SINK":
        raise TinygradCodegenError("TINYGRAD_SINK_REQUIRED")
    if not callable(getattr(renderer, "render", None)):
        raise TinygradCodegenError("NATIVE_RENDERER_REQUIRED")

    before = _stable_graph_stage(sink, include_arguments=include_arguments,
                                 source_ref=f"{source_ref}:scheduled_sink")
    try:
        lowered = full_rewrite_to_sink(sink, renderer)
        lowered_stage = _stable_graph_stage(lowered, include_arguments=include_arguments,
                                            source_ref=f"{source_ref}:lowered_sink")
        linear_uops = linearize(lowered)
        rendered = renderer.render(linear_uops)
    except Exception as exc:
        raise TinygradCodegenError(f"TINYGRAD_NATIVE_RENDER_FAILED:{type(exc).__name__}") from exc
    if type(rendered) is not str or not rendered:
        raise TinygradCodegenError("TINYGRAD_RENDER_OUTPUT_INVALID")

    source_sha = hashlib.sha256(rendered.encode("utf-8")).hexdigest()
    from tinygrad.uop.ops import UOp
    linear_sink = UOp.sink(*linear_uops)
    linear_stage = _stable_graph_stage(linear_sink, include_arguments=include_arguments,
                                       source_ref=f"{source_ref}:linearized_uops")
    correspondences = (
        _native_identity_correspondence(sink, lowered, before, lowered_stage,
                                        "scheduled_sink", "lowered_sink")
        + _native_identity_correspondence(lowered, linear_sink, lowered_stage, linear_stage,
                                          "lowered_sink", "linearized_uops")
    )
    return {
        "schema": "OBSIDIA_TINYGRAD_NATIVE_RENDER_CANDIDATE_V1",
        "status": "RENDERED_SOURCE_CANDIDATE",
        "tinygrad_version": "0.14.0",
        "renderer": type(renderer).__name__,
        "target": str(getattr(renderer, "target", "")),
        "input_sink": before,
        "lowered_sink": lowered_stage,
        "linearized_graph": linear_stage,
        "native_stage_correspondences": correspondences,
        "rewrite_trace": {
            "status": "NOT_EXPOSED_BY_RETURN_VALUE_API",
            "observed_stage_snapshots": ["scheduled_sink", "lowered_sink", "linearized_uops"],
            "rule_firing_log": None,
            "native_controlled_matcher_trace_available": True,
            "trace_api": "trace_tinygrad_pattern_rewrite",
            "note": "The full rewrite path return does not expose per-rule provenance. For a supplied controlled PatternMatcher, TrackedPatternMatcher records actual rule firings separately.",
        },
        "linear_uop_count": len(linear_uops),
        "linear_op_counts": {name: sum(getattr(u.op, "name", "") == name for u in linear_uops)
                              for name in sorted({getattr(u.op, "name", "") for u in linear_uops})},
        "source": rendered,
        "source_sha256": source_sha,
        "lowering_performed": True,
        "renderer_invoked": True,
        "compiler_invoked": False,
        "device_selected": False,
        "tensor_realized": False,
        "program_executed": False,
        "decision_authority": "KX108_ONLY",
        "allowed_to_decide": False,
        "allowed_to_act": False,
        "execution_authorized": False,
        "information_loss": [
            "Renderer source is a target-specific code candidate, not an executed program.",
            "The input Tensor/UOp provenance is caller-declared and unauthenticated.",
            "No compiler, backend runtime, or device validation is included in this result.",
            "Only unchanged native UOp object identities are linked across graph stages; rewritten nodes without identity links remain unmapped.",
            "The rendered text is hashed but not parsed back into a native UOp graph.",
        ],
    }


__all__ = ["TinygradCodegenError", "render_tinygrad_sink", "trace_tinygrad_pattern_rewrite"]
