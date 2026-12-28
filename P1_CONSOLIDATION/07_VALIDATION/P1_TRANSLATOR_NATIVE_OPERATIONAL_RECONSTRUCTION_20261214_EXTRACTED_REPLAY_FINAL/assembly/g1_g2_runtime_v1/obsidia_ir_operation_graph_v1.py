"""Reversible structural graph view of verified IR operation traces.

This is an explicitly candidate P1 representation contract because the
historical IR source defines the 12-token alphabet but no complete graph
schema. It reuses the historical tokens and trace profile; it adds no token,
does not infer semantics or causality, and never executes CALL or WRITE.
"""
from __future__ import annotations

import copy
import hashlib
import json
from typing import Any

from obsidia_ir_l2_v1 import IR_SOURCE_SPEC_SHA256, IR_TOKENS
from obsidia_ir_trace_v1 import IRTraceError, verify_trace_ir


SCHEMA = "OBSIDIA_IR_OPERATION_GRAPH_CANDIDATE_V1"
CONTRACT_STATUS = "P1_CANDIDATE_NOT_HISTORICAL_CANON"
_GRAPH_FIELDS = {
    "schema", "contract_status", "representation", "source_ir_sha256",
    "source_spec_sha256", "profile", "source_ref", "capture_window",
    "source", "ir_alphabet", "nodes", "relations", "unknowns",
    "information_loss", "authority", "graph_sha256",
}
_NODE_FIELDS = {
    "sequence", "primitive", "source_ref", "capture", "payload", "phase",
    "epistemic_status",
}


class IROperationGraphError(ValueError):
    pass


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def _expected_relations(nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{
        "from_node": f"event:{left['sequence']}",
        "to_node": f"event:{right['sequence']}",
        "relation": "NEXT_IN_CAPTURE_ORDER_NOT_CAUSALITY",
        "causal": False,
    } for left, right in zip(nodes, nodes[1:])]


def trace_to_operation_graph(trace: Any) -> dict[str, Any]:
    """Project a verified trace into nodes and order relations without loss."""
    try:
        verify_trace_ir(trace)
    except (IRTraceError, TypeError) as exc:
        raise IROperationGraphError(f"IR_TRACE_NOT_VERIFIED:{exc}") from exc
    nodes = copy.deepcopy(trace["events"])
    graph = {
        "schema": SCHEMA,
        "contract_status": CONTRACT_STATUS,
        "representation": "EVENT_OPERATION_GRAPH",
        "source_ir_sha256": trace["ir_sha256"],
        "source_spec_sha256": trace["source_spec_sha256"],
        "profile": trace["profile"],
        "source_ref": trace["source_ref"],
        "capture_window": copy.deepcopy(trace["capture_window"]),
        "source": copy.deepcopy(trace["source"]),
        "ir_alphabet": copy.deepcopy(trace["ir_alphabet"]),
        "nodes": nodes,
        "relations": _expected_relations(nodes),
        "unknowns": copy.deepcopy(trace["unknowns"]),
        "information_loss": copy.deepcopy(trace["information_loss"]),
        "authority": copy.deepcopy(trace["authority"]),
    }
    graph["graph_sha256"] = _digest(graph)
    return graph


def operation_graph_to_trace(graph: Any) -> dict[str, Any]:
    """Reconstruct the original trace envelope and reverify its digest."""
    if type(graph) is not dict or set(graph) != _GRAPH_FIELDS:
        raise IROperationGraphError("IR_OPERATION_GRAPH_FIELDS_INVALID")
    supplied_digest = graph.get("graph_sha256")
    body = {key: value for key, value in graph.items() if key != "graph_sha256"}
    if type(supplied_digest) is not str or _digest(body) != supplied_digest:
        raise IROperationGraphError("IR_OPERATION_GRAPH_DIGEST_MISMATCH")
    nodes = graph.get("nodes")
    if (graph.get("schema") != SCHEMA
            or graph.get("contract_status") != CONTRACT_STATUS
            or graph.get("representation") != "EVENT_OPERATION_GRAPH"
            or graph.get("source_spec_sha256") != IR_SOURCE_SPEC_SHA256
            or graph.get("ir_alphabet") != sorted(IR_TOKENS)
            or type(nodes) is not list or not nodes or len(nodes) > 4096
            or any(type(node) is not dict
                   or (set(node) != _NODE_FIELDS
                       and set(node) != _NODE_FIELDS | {"observed_monotonic_ns"})
                   for node in nodes)):
        raise IROperationGraphError("IR_OPERATION_GRAPH_CONTRACT_INVALID")
    if graph.get("relations") != _expected_relations(nodes):
        raise IROperationGraphError("IR_OPERATION_GRAPH_RELATIONS_INVALID")
    if [node.get("sequence") for node in nodes] != list(range(len(nodes))):
        raise IROperationGraphError("IR_OPERATION_GRAPH_SEQUENCE_INVALID")
    if any(node.get("primitive") not in IR_TOKENS for node in nodes):
        raise IROperationGraphError("IR_OPERATION_GRAPH_PRIMITIVE_INVALID")
    trace = {
        "schema": "OBSIDIA_IR_L2_STRUCTURAL_V1",
        "profile": graph["profile"],
        "source_spec_sha256": graph["source_spec_sha256"],
        "ir_alphabet": copy.deepcopy(graph["ir_alphabet"]),
        "source_ref": graph["source_ref"],
        "capture_window": copy.deepcopy(graph["capture_window"]),
        "source": copy.deepcopy(graph["source"]),
        "events": copy.deepcopy(nodes),
        "unknowns": copy.deepcopy(graph["unknowns"]),
        "information_loss": copy.deepcopy(graph["information_loss"]),
        "authority": copy.deepcopy(graph["authority"]),
        "ir_sha256": graph["source_ir_sha256"],
    }
    try:
        verify_trace_ir(trace)
    except (IRTraceError, TypeError) as exc:
        raise IROperationGraphError(f"IR_OPERATION_GRAPH_TRACE_INVALID:{exc}") from exc
    return trace


def verify_ir_operation_graph(graph: Any) -> dict[str, Any]:
    trace = operation_graph_to_trace(graph)
    return {
        "status": "IR_OPERATION_GRAPH_ROUNDTRIP_VERIFIED",
        "source_ir_sha256": trace["ir_sha256"],
        "node_count": len(trace["events"]),
        "primitives": sorted({event["primitive"] for event in trace["events"]}),
        "relations": len(graph["relations"]),
        "order_is_causality": False,
        "execution_performed": False,
        "authority": "KX108_ONLY",
        "allowed_to_decide": False,
        "execution_authorized": False,
    }


__all__ = ["CONTRACT_STATUS", "IROperationGraphError", "SCHEMA",
           "operation_graph_to_trace", "trace_to_operation_graph",
           "verify_ir_operation_graph"]
