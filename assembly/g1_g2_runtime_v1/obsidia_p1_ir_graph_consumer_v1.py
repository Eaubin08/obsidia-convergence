"""Consommateur OS3 du graphe d'opérations P1, récupéré À L'IDENTIQUE de Codex 1 (P1-METADATA-02).

Source : os_trad_ir_reverse.py, blob Git 11ec1124c57f32df6982228b721b8c0792ad2163 (référence locale refs/conservation/metadata-01/codex1).
Le segment entre les deux marqueurs est l'original, non modifié. Il était lié à une route de l'interface (zone Brody/OS3, non touchée ici) ;
isolé, il devient un SECOND contrôle indépendant de ce que produit obsidia_ir_operation_graph_v1 : il recalcule les deux empreintes
et refuse tout graphe altéré. Il n'exécute rien, n'authentifie aucune provenance et n'infère aucune causalité.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

SEGMENT_SHA256 = "742a93ab288c0ae8a9726b81c572f2a5452855175ae6bcadd0faa04e238e70e5"
# --- DEBUT SEGMENT RECUPERE ---
_P1_IR_ALPHABET = [
    "CALL", "COND", "ERROR", "EVENT", "FLOW", "LOOP",
    "READ", "RETURN", "STATE", "TIME", "VALUE", "WRITE",
]
_P1_IR_SOURCE_SPEC_SHA256 = "5df672eeb8c354747dcece451c118e9654622a334d7cf9487929df24d657bded"
_P1_OPERATION_GRAPH_SCHEMA = "OBSIDIA_IR_OPERATION_GRAPH_CANDIDATE_V1"
_P1_GRAPH_FIELDS = {
    "schema", "contract_status", "representation", "source_ir_sha256",
    "source_spec_sha256", "profile", "source_ref", "capture_window",
    "source", "ir_alphabet", "nodes", "relations", "unknowns",
    "information_loss", "authority", "graph_sha256",
}
_P1_TRACE_PROFILES = {
    "LOCAL_PYTHON_TRANSITION_TRACE_V1", "HTTPX_OPENAPI_LOCAL_CAPTURE_V1",
    "BROWSER_DOM_EVENT_CAPTURE_V1",
}


def _canonical_json_bytes(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def _consume_p1_ir_operation_graph(ir_candidate: dict[str, Any]) -> dict[str, Any]:
    """Validate and consume the P1 graph envelope without executing operations.

    The producer checks graph shape and both graph/trace digests. It does not
    reauthenticate capture provenance, infer semantics, or assert causation.
    """
    graph = ir_candidate.get("structural_projection")
    linked_ir_digest = ir_candidate.get("verified_ir_sha256")
    if graph is None:
        return {"status": "NOT_PROVIDED", "structural_projection_consumed": False}
    def refused(code: str) -> dict[str, Any]:
        return {"status": "REFUSED_INVALID_IR_GRAPH", "reason": code,
                "structural_projection_consumed": False}
    if (type(graph) is not dict or set(graph) != _P1_GRAPH_FIELDS
            or graph.get("schema") != _P1_OPERATION_GRAPH_SCHEMA):
        return refused("IR_GRAPH_SCHEMA_INVALID")
    if (type(graph.get("source_ir_sha256")) is not str
            or len(graph.get("source_ir_sha256", "")) != 64
            or linked_ir_digest != graph.get("source_ir_sha256")
            or type(graph.get("graph_sha256")) is not str
            or len(graph.get("graph_sha256", "")) != 64):
        return refused("IR_GRAPH_DIGEST_LINK_INVALID")
    body = {key: value for key, value in graph.items() if key != "graph_sha256"}
    try:
        actual_graph_digest = hashlib.sha256(_canonical_json_bytes(body)).hexdigest()
    except (TypeError, ValueError):
        return refused("IR_GRAPH_NOT_CANONICAL_JSON")
    if actual_graph_digest != graph.get("graph_sha256"):
        return refused("IR_GRAPH_DIGEST_MISMATCH")
    if (graph.get("contract_status") != "P1_CANDIDATE_NOT_HISTORICAL_CANON"
            or graph.get("representation") != "EVENT_OPERATION_GRAPH"
            or graph.get("source_spec_sha256") != _P1_IR_SOURCE_SPEC_SHA256
            or graph.get("ir_alphabet") != _P1_IR_ALPHABET
            or graph.get("profile") not in _P1_TRACE_PROFILES
            or type(graph.get("source_ref")) is not str
            or not graph.get("source_ref")
            or graph.get("source") != {"raw_source_bytes_observed": False,
                "provenance": "CAPTURE_PROVENANCE_IS_A_CLAIM",
                "authenticity": "NOT_AUTHENTICATED"}
            or type(graph.get("unknowns")) is not list
            or any(type(value) is not str for value in graph.get("unknowns", []))
            or type(graph.get("information_loss")) is not list
            or any(type(value) is not str for value in graph.get("information_loss", []))):
        return refused("IR_GRAPH_CONTRACT_MISMATCH")
    window = graph.get("capture_window")
    if (window is not None and (type(window) is not dict
            or set(window) != {"started_ns", "ended_ns"}
            or type(window.get("started_ns")) is not int
            or type(window.get("ended_ns")) is not int
            or window["ended_ns"] < window["started_ns"])):
        return refused("IR_GRAPH_CAPTURE_WINDOW_INVALID")
    nodes = graph.get("nodes")
    relations = graph.get("relations")
    if type(nodes) is not list or not nodes or len(nodes) > 4096:
        return refused("IR_GRAPH_NODE_BOUNDS_INVALID")
    required_node_fields = {"sequence", "primitive", "source_ref", "capture",
                            "payload", "phase", "epistemic_status"}
    optional_node_fields = required_node_fields | {"observed_monotonic_ns"}
    for sequence, node in enumerate(nodes):
        if (type(node) is not dict
                or set(node) not in (required_node_fields, optional_node_fields)
                or node.get("sequence") != sequence
                or node.get("primitive") not in _P1_IR_ALPHABET
                or type(node.get("source_ref")) is not str
                or type(node.get("capture")) is not str
                or type(node.get("epistemic_status")) is not str
                or node.get("phase") not in {"BEFORE_CAPTURE", "DURING_EXECUTION",
                                              "AFTER_CAPTURE", "PHASE_UNKNOWN"}):
            return refused("IR_GRAPH_NODE_INVALID")
    expected_relations = [{
        "from_node": f"event:{left['sequence']}",
        "to_node": f"event:{right['sequence']}",
        "relation": "NEXT_IN_CAPTURE_ORDER_NOT_CAUSALITY",
        "causal": False,
    } for left, right in zip(nodes, nodes[1:])]
    if relations != expected_relations:
        return refused("IR_GRAPH_RELATIONS_INVALID")
    authority = graph.get("authority")
    if authority != {"decision_authority": "KX108_ONLY", "allowed_to_decide": False,
            "allowed_to_act": False, "execution_authorized": False, "readonly": True}:
        return refused("IR_GRAPH_AUTHORITY_BOUNDARY_INVALID")
    trace = {
        "schema": "OBSIDIA_IR_L2_STRUCTURAL_V1",
        "profile": graph.get("profile"),
        "source_spec_sha256": graph.get("source_spec_sha256"),
        "ir_alphabet": graph.get("ir_alphabet"),
        "source_ref": graph.get("source_ref"),
        "capture_window": graph.get("capture_window"),
        "source": graph.get("source"),
        "events": nodes,
        "unknowns": graph.get("unknowns"),
        "information_loss": graph.get("information_loss"),
        "authority": authority,
    }
    try:
        actual_ir_digest = hashlib.sha256(_canonical_json_bytes(trace)).hexdigest()
    except (TypeError, ValueError):
        return refused("IR_GRAPH_SOURCE_TRACE_INVALID")
    if actual_ir_digest != graph.get("source_ir_sha256"):
        return refused("IR_GRAPH_SOURCE_TRACE_DIGEST_MISMATCH")
    return {
        "status": "CONSUMED_READONLY_STRUCTURAL_GRAPH",
        "structural_projection_consumed": True,
        "consumed_ir_sha256": actual_ir_digest,
        "consumed_graph_sha256": actual_graph_digest,
        "node_count": len(nodes),
        "primitive_tokens": sorted({node["primitive"] for node in nodes}),
        "capture_order_is_causality": False,
        "provenance_reauthenticated": False,
        "execution_performed": False,
        "decision_authority": "KX108_ONLY",
        "execution_authorized": False,
    }
# --- FIN SEGMENT RECUPERE ---

consume_p1_ir_operation_graph = _consume_p1_ir_operation_graph
