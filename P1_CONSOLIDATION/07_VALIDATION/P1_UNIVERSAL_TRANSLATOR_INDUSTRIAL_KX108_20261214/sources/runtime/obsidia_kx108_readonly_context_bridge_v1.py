"""Consultative P1-to-ContextPacketV2 bridge for the native readonly boundary.

This carries verified structure inside an existing readonly context contract.
It does not translate IR tokens into Kernel Language atoms and does not call
the X108 ingress, an admission pipeline, a runtime, or an action contract.
"""
from __future__ import annotations

import json
from typing import Any, Callable

from obsidia_ir_l2_v1 import IRStructureError, decode_ir_to_value
from obsidia_ir_trace_v1 import IRTraceError, verify_trace_ir, _TRACE_PROFILES


MAX_CONTEXT_ITEM_BYTES = 32_000
_KX108_ONLY = {
    "readonly": True,
    "context_signal_only": True,
    "decision_authority": "KX108_ONLY",
    "allowed_to_decide": False,
    "allowed_to_act": False,
    "kernel_mutation": False,
    "memory_write": False,
}


class KX108ReadonlyBridgeError(ValueError):
    pass


def _verified_projection(ir: Any) -> tuple[str, str, dict[str, Any]]:
    if type(ir) is not dict:
        raise KX108ReadonlyBridgeError("IR_ENVELOPE_INVALID")
    digest = ir.get("ir_sha256")
    if type(digest) is not str:
        raise KX108ReadonlyBridgeError("IR_DIGEST_MISSING")
    try:
        if ir.get("profile") in _TRACE_PROFILES:
            verification = verify_trace_ir(ir)
            projection = {
                "representation": "VERIFIED_EVENT_TRACE_STRUCTURE",
                "profile": ir["profile"],
                "events": ir["events"],
                "unknowns": ir["unknowns"],
                "information_loss": ir["information_loss"],
                "structural_validation": verification["structural_validation"],
                "provenance_qualification": verification["provenance_qualification"],
                "authenticity": verification["authenticity"],
            }
            source_ref = ir["source_ref"]
        else:
            decoded = decode_ir_to_value(ir)
            projection = {
                "representation": "VERIFIED_IR_L2_TYPED_STRUCTURE",
                "alphabet": ir["ir_alphabet"],
                "root_value": decoded,
                "nodes": ir["nodes"],
                "unknowns": ir["unknowns"],
                "information_loss": ir["information_loss"],
                "provenance_claim": ir["source"]["provenance"],
                "authenticity": "NOT_AUTHENTICATED",
            }
            source_ref = ir["source"]["source_ref"]
    except (IRStructureError, IRTraceError, KeyError, TypeError) as exc:
        raise KX108ReadonlyBridgeError(f"IR_VERIFICATION_FAILED:{exc}") from exc
    body = json.dumps({"ir_sha256": digest, "source_ref": source_ref,
                       "projection": projection}, ensure_ascii=False,
                      sort_keys=True, separators=(",", ":"))
    if len(body.encode("utf-8")) > MAX_CONTEXT_ITEM_BYTES:
        raise KX108ReadonlyBridgeError("CONTEXT_ITEM_SIZE_LIMIT")
    return digest, source_ref, {"serialized_context_item": body,
                                "projection": projection}


def bind_ir_to_readonly_context_v2(
    ir: Any, *, packet_builder: Callable[..., Any],
    native_boundary_checker: Callable[[dict[str, Any]], Any],
    query: str = "Review verified structural IR as readonly context only.",
) -> dict[str, Any]:
    """Use injected authentic ContextPacketV2 producer and readonly checker.

    Injecting the producer and consumer keeps this P1 module independent of an
    uninstalled historical worktree. The returned status describes only the
    fields covered by the native Python boundary checker.
    """
    if not callable(packet_builder) or not callable(native_boundary_checker):
        raise KX108ReadonlyBridgeError("NATIVE_PRODUCER_AND_CHECKER_REQUIRED")
    if type(query) is not str or not query.strip() or len(query) > 1024:
        raise KX108ReadonlyBridgeError("CONTEXT_QUERY_INVALID")
    digest, source_ref, prepared = _verified_projection(ir)
    packet = packet_builder(
        query=query,
        language="und",
        context_items=[prepared["serialized_context_item"]],
        source_refs=[source_ref, f"p1-ir-sha256:{digest}"],
        packet_id=f"p1-ir-{digest[:24]}",
        memory_status="CANDIDATE_ONLY",
        unknowns=["KERNEL_LANGUAGE_ATOM_MAPPING_NOT_ESTABLISHED",
                  "SOURCE_AUTHENTICITY_NOT_ESTABLISHED",
                  "ACTION_CONTRACT_NOT_ESTABLISHED"],
    )
    if not callable(getattr(packet, "to_dict", None)):
        raise KX108ReadonlyBridgeError("CONTEXT_PACKET_V2_SERIALIZER_REQUIRED")
    packet_dict = packet.to_dict()
    if type(packet_dict) is not dict:
        raise KX108ReadonlyBridgeError("CONTEXT_PACKET_V2_SERIALIZER_INVALID")
    violations = [key for key, expected in _KX108_ONLY.items()
                  if packet_dict.get(key) != expected]
    if violations:
        raise KX108ReadonlyBridgeError("CONTEXT_PACKET_BOUNDARY_FIELDS_INVALID:" +
                                       ",".join(violations))
    native_result = native_boundary_checker(packet_dict)
    native_passed = (getattr(native_result, "passed", None) is True
                     or (type(native_result) is dict
                         and native_result.get("passed") is True))
    if not native_passed:
        return {
            "status": "HOLD",
            "ir_sha256": digest,
            "packet_id": packet_dict.get("packet_id"),
            "native_boundary_result": (native_result.to_dict()
                if callable(getattr(native_result, "to_dict", None))
                else native_result),
            "execution_authorized": False,
            "decision_authority": "KX108_ONLY",
        }
    return {
        "status": "READONLY_CONTEXT_BOUNDARY_CHECK_PASS",
        "ir_sha256": digest,
        "source_ref": source_ref,
        "context_packet_v2": packet_dict,
        "native_boundary_result": (native_result.to_dict()
            if callable(getattr(native_result, "to_dict", None)) else native_result),
        "conformance": {
            "ir_structure_verified": True,
            "context_packet_readonly_fields": "PASS",
            "native_python_readonly_boundary": "PASS",
            "lean_model_compilation": "SEPARATE_EVIDENCE_ONLY",
            "full_readonlyboundary_binding": "NOT_PROVEN",
            "kernel_language_atom_mapping": "NOT_ESTABLISHED",
            "runtime_conformance": "NOT_ESTABLISHED",
        },
        "kernel_language_binding": "NOT_ESTABLISHED",
        "runtime_invoked": False,
        "execution_authorized": False,
        "decision_authority": "KX108_ONLY",
    }


__all__ = ["KX108ReadonlyBridgeError", "bind_ir_to_readonly_context_v2"]
