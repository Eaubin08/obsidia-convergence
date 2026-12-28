"""Allowlisted composition of Product 1 structural translators and consumers.

This router selects only local, import-time registered adapters. It prepares
and verifies structure; it does not issue an action ticket or execute a
client operation. Domain semantics are delegated to the existing
Product Translator only when an explicit contract and organization context
are supplied.
"""
from __future__ import annotations

from typing import Any

from obsidia_domain_translator_v0 import canonicalize_product_request
from obsidia_ir_l2_v1 import (
    IRStructureError,
    decode_ir_to_value,
    encode_json_text_to_ir,
    encode_value_to_ir,
    encode_xml_text_to_ir,
    evaluate_ir_domain_observation_readonly,
)
from obsidia_ir_trace_v1 import IRTraceError, verify_trace_ir, _TRACE_PROFILES
from obsidia_kx108_readonly_context_bridge_v1 import (
    KX108ReadonlyBridgeError,
    bind_ir_to_readonly_context_v2,
)
from obsidia_product_translator_v1 import translate_product_request


CAPABILITIES = {
    "JSON_VALUE": {"adapter": "IR_L2_VALUE_V1", "read_only": True},
    "JSON_TEXT": {"adapter": "PYTHON_JSON_STANDARD_LIBRARY", "read_only": True},
    "XML_TEXT": {"adapter": "PYTHON_ELEMENTTREE", "read_only": True},
    "PRODUCT_REQUEST": {"adapter": "PRODUCT_INTAKE_V1", "read_only": True},
    "DOMAIN_OBSERVATION": {"adapter": "OS4_SIGMA_READONLY_V1", "read_only": True},
    "VERIFIED_IR_VALUE": {"adapter": "IR_L2_VERIFIER_V1", "read_only": True},
    "VERIFIED_IR_TRACE": {"adapter": "IR_TRACE_VERIFIER_V1", "read_only": True},
}


def _hold(reason: str, **fields: Any) -> dict[str, Any]:
    return {"status": "HOLD", "reason": reason,
            "decision_authority": "KX108_ONLY", "readonly": True,
            "execution_authorized": False, "action_ticket_issued": False,
            "target_mutated": False, **fields}


def translate_product_input(*, source_format: str, source: Any,
                             source_ref: str,
                             domain_contract: Any = None,
                             organization_context: Any = None,
                             packet_builder: Any = None,
                             native_boundary_checker: Any = None) -> dict[str, Any]:
    """Select an existing structural adapter and, when applicable, P1 consumer."""
    if type(source_format) is not str or source_format not in CAPABILITIES:
        return _hold("TRANSLATION_CAPABILITY_UNAVAILABLE",
                     capability_selection="REFUSED_UNKNOWN_FORMAT")
    if type(source_ref) is not str or not source_ref.strip() or len(source_ref) > 1024:
        return _hold("SOURCE_REFERENCE_INVALID")
    capability = {"name": source_format, **CAPABILITIES[source_format],
                  "selection_basis": "EXACT_ALLOWLIST_MATCH",
                  "runtime_health": "NOT_PROBED",
                  "domain_semantics": "NOT_INFERRED"}
    try:
        expected_roundtrip = source
        if source_format == "JSON_VALUE":
            ir = encode_value_to_ir(source, source_ref=source_ref)
        elif source_format == "JSON_TEXT":
            ir = encode_json_text_to_ir(source, source_ref=source_ref)
        elif source_format == "XML_TEXT":
            ir = encode_xml_text_to_ir(source, source_ref=source_ref)
        elif source_format in {"PRODUCT_REQUEST", "DOMAIN_OBSERVATION"}:
            ir = encode_value_to_ir(source, source_ref=source_ref)
        elif source_format == "VERIFIED_IR_VALUE":
            expected_roundtrip = decode_ir_to_value(source)
            ir = source
        elif source_format == "VERIFIED_IR_TRACE":
            if type(source) is not dict or source.get("profile") not in _TRACE_PROFILES:
                raise IRTraceError("IR_TRACE_PROFILE_UNSUPPORTED")
            verify_trace_ir(source)
            ir = source
        else:  # unreachable with the explicit capability map
            return _hold("TRANSLATION_CAPABILITY_UNAVAILABLE")
        roundtrip = (source if source_format == "VERIFIED_IR_TRACE"
                     else decode_ir_to_value(ir))
    except (IRStructureError, TypeError, ValueError) as exc:
        return _hold("STRUCTURAL_ADAPTER_REFUSED:" + str(exc),
                     capability=capability)
    if roundtrip != expected_roundtrip:
        return _hold("STRUCTURAL_ROUNDTRIP_MISMATCH", capability=capability,
                     structural_ir=ir)

    base = {
        "capability": capability,
        "structural_ir": ir,
        "structural_ir_verified": True,
        "source_provenance": (ir.get("source", {}).get("provenance")
                              if source_format != "VERIFIED_IR_TRACE" else
                              "TRACE_PROVENANCE_QUALIFIED_PER_PROFILE"),
        "source_authenticity": "NOT_AUTHENTICATED",
        "semantic_qualification": "NOT_PERFORMED",
        "decision_authority": "KX108_ONLY",
        "readonly": True,
        "execution_authorized": False,
        "action_ticket_issued": False,
        "target_mutated": False,
    }
    if source_format in {"VERIFIED_IR_VALUE", "VERIFIED_IR_TRACE"}:
        if packet_builder is None or native_boundary_checker is None:
            return {
                "status": "STRUCTURAL_TRANSLATION_CANDIDATE",
                "reason": "VERIFIED_STRUCTURE_READY_FOR_READONLY_CONTEXT_CONSUMER",
                "consumer_handoff": "NOT_PERFORMED_NATIVE_BINDING_REQUIRED",
                **base,
            }
        try:
            consumed = bind_ir_to_readonly_context_v2(
                ir, packet_builder=packet_builder,
                native_boundary_checker=native_boundary_checker)
        except KX108ReadonlyBridgeError as exc:
            return _hold("READONLY_CONTEXT_CONSUMER_REFUSED:" + str(exc),
                         **base, consumer_handoff="REFUSED")
        return {
            **base,
            "status": consumed["status"],
            "reason": "STRUCTURE_SENT_TO_READONLY_CONTEXT_SUBSET_CHECK",
            "consumer_handoff": "KX108_NATIVE_READONLY_SUBSET_CHECK",
            "native_consumer_identity": "INJECTED_NOT_AUTHENTICATED_BY_ROUTER",
            "native_consumer_result": consumed,
            "runtime_conformance": "NOT_ESTABLISHED",
            "execution_authorized": False,
        }

    if source_format == "PRODUCT_REQUEST":
        intake = canonicalize_product_request(source)
        if intake.get("status") != "PRODUCT_REQUEST_CANDIDATE":
            return _hold("PRODUCT_INTAKE_REFUSED:" + str(intake.get("reason")),
                         **base, product_intake=intake)
        base["product_intake"] = intake
        if domain_contract is None or organization_context is None:
            return {
                "status": "STRUCTURAL_TRANSLATION_CANDIDATE",
                "reason": "DOMAIN_CONTRACT_OR_CONTEXT_REQUIRED_FOR_OS4_HANDOFF",
                "consumer_handoff": "NOT_PERFORMED_DEPENDENCIES_MISSING",
                "unresolved": ["DOMAIN_CONTRACT_REQUIRED",
                               "ORGANIZATION_CONTEXT_REQUIRED",
                               "MANDATE_AND_EVIDENCE_NOT_QUALIFIED"],
                **base,
            }
        translated = translate_product_request(
            request=source, domain_contract=domain_contract,
            organization_context=organization_context)
        return {
            **base,
            "status": translated["status"],
            "reason": translated["reason"],
            "consumer_handoff": ("OS4_SIGMA_READONLY_V1"
                                 if translated.get("native_consumer_result") else
                                 "HOLD_BEFORE_CONSUMER"),
            "product_translation": translated,
            "execution_authorized": False,
            "action_ticket_issued": False,
            "target_mutated": False,
        }
    if source_format == "DOMAIN_OBSERVATION":
        consumed = evaluate_ir_domain_observation_readonly(ir)
        return {
            **base,
            "status": "CANDIDATE_ONLY" if consumed.get("input_ir_verified") is True
                      else "HOLD",
            "consumer_handoff": "OS4_SIGMA_READONLY_V1",
            "native_consumer_result": consumed,
            "execution_authorized": False,
        }
    return {
        "status": "STRUCTURAL_TRANSLATION_CANDIDATE",
        "reason": "STRUCTURE_VERIFIED_NO_SEMANTIC_CONSUMER_SELECTED",
        "consumer_handoff": "NOT_APPLICABLE",
        **base,
    }


__all__ = ["CAPABILITIES", "translate_product_input"]
