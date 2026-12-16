"""Bounded Tinygrad -> historical IR -> readonly context composition.

This path serializes a verified operation graph into an IR L2 value tree and
then delegates packet construction and boundary checks to the injected P1
Codex 1 producer/checker. It does not produce a KernelLanguageSignal or call
KX108 runtime/admission.
"""
from __future__ import annotations

from typing import Any, Callable

from obsidia_codex2.uop_graph import verify_uop_graph


class KernelCompositionError(ValueError):
    pass


def tinygrad_graph_to_readonly_context(
    graph: Any, *, encode_value_to_ir: Callable[..., Any],
    bind_ir_to_readonly_context_v2: Callable[..., Any],
    packet_builder: Callable[..., Any], native_boundary_checker: Callable[..., Any],
    ops_catalogue: Any = None,
) -> dict[str, Any]:
    """Compose candidate UOp structure through P1 IR into a readonly packet.

    This is a declared structural projection. Its producer provenance remains
    client-declared and unauthenticated, while the P1 packet producer and
    boundary checker are supplied from their pinned historical distribution.
    """
    if not callable(encode_value_to_ir) or not callable(bind_ir_to_readonly_context_v2):
        raise KernelCompositionError("HISTORICAL_IR_AND_CONTEXT_BINDING_REQUIRED")
    if not callable(packet_builder) or not callable(native_boundary_checker):
        raise KernelCompositionError("HISTORICAL_CONTEXT_PRODUCER_AND_CHECKER_REQUIRED")
    try:
        verification = verify_uop_graph(graph, ops_catalogue=ops_catalogue)
    except Exception as exc:
        raise KernelCompositionError(f"TINYGRAD_GRAPH_NOT_VERIFIED:{exc}") from exc

    graph_digest = graph["graph_sha256"]
    native_op_counts: dict[str, int] = {}
    ir_primitive_counts: dict[str, int] = {}
    dtype_descriptors = {}
    for node in graph["nodes"]:
        native_op_counts[node["native_op"]] = native_op_counts.get(node["native_op"], 0) + 1
        primitive = node["candidate_ir_primitive"]
        if primitive is not None:
            ir_primitive_counts[primitive] = ir_primitive_counts.get(primitive, 0) + 1
        descriptor = node["dtype_descriptor"]
        if descriptor is not None:
            dtype_descriptors[repr(sorted(descriptor.items()))] = descriptor
    ir_payload = {
        "representation": "VERIFIED_TINYGRAD_UOP_GRAPH_SUMMARY",
        "source_ref": graph["source_ref"],
        "tinygrad_version": graph["tinygrad_version"],
        "graph_sha256": graph_digest,
        "graph_content_transport": "HASH_REFERENCE_ONLY_FULL_DAG_NOT_EMBEDDED",
        "node_count": len(graph["nodes"]),
        "relation_count": len(graph["relations"]),
        "native_op_counts": native_op_counts,
        "candidate_ir_primitive_counts": ir_primitive_counts,
        "dtype_descriptors": list(dtype_descriptors.values()),
        "ir_alphabet": graph["ir_alphabet"],
        "unknowns": graph["unknowns"],
        "information_loss": graph["information_loss"],
        "graph_cyclic": graph["graph_cyclic"],
        "structural_reverse_available": graph["structural_reverse_available"],
        "provenance": "TINYGRAD_OBJECT_PROVENANCE_NOT_AUTHENTICATED",
    }
    information_loss = [
        "This IR L2 envelope carries the verified UOp candidate graph as structured data; it is not an IR semantic lowering.",
        "Tinygrad source authenticity and any device execution provenance are not established.",
        "Kernel Language atom mapping, native action contract, and KX108 runtime conformance are not established.",
    ]
    try:
        ir = encode_value_to_ir(
            ir_payload,
            source_ref=f"candidate:tinygrad-uop:{graph_digest}",
            media_type="application/vnd.obsidia.tinygrad-uop-graph+json",
            information_loss=information_loss,
            source_provenance="CLIENT_DECLARED_AFTER_INPUT_PARSER",
        )
        context = bind_ir_to_readonly_context_v2(
            ir, packet_builder=packet_builder,
            native_boundary_checker=native_boundary_checker,
            query="Review verified Tinygrad operation graph as readonly structural context.",
        )
    except Exception as exc:
        raise KernelCompositionError(f"IR_TO_CONTEXT_COMPOSITION_FAILED:{exc}") from exc
    return {
        "schema": "OBSIDIA_TINYGRAD_IR_CONTEXT_COMPOSITION_CANDIDATE_V1",
        "status": "READONLY_CONTEXT_BOUNDARY_CHECK_PASS" if context.get("status") == "READONLY_CONTEXT_BOUNDARY_CHECK_PASS" else "HOLD",
        "uop_graph_sha256": graph_digest,
        "ir_sha256": ir["ir_sha256"],
        "ir_verification": verification["status"],
        "context_packet_v2": context.get("context_packet_v2"),
        "native_boundary_result": context.get("native_boundary_result"),
        "source_family_claim": "NONE",
        "kernel_language_atom_mapping": "NOT_ESTABLISHED",
        "native_action_contract": "NOT_ESTABLISHED",
        "runtime_conformance": "NOT_ESTABLISHED",
        "runtime_invoked": False,
        "execution_authorized": False,
        "decision_authority": "KX108_ONLY",
        "allowed_to_decide": False,
        "allowed_to_act": False,
        "authority_boundary": "CONSULTATIVE_CONTEXT_ONLY",
    }
