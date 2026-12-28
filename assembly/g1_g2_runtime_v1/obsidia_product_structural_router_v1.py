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
    parse_json_text_to_value,
    parse_xml_text_to_structure,
    project_ir_to_json_structure,
    project_ir_to_xml_structure,
)
from obsidia_ir_trace_v1 import IRTraceError, verify_trace_ir, _TRACE_PROFILES
from obsidia_kx108_readonly_context_bridge_v1 import (
    KX108ReadonlyBridgeError,
    bind_ir_to_readonly_context_v2,
)
from obsidia_product_translator_v1 import translate_product_request
from obsidia_translation_composition_v1 import (
    TranslationCompositionError, compose_translation, discover_transformation_edges,
    verify_translation_composition,
)


CAPABILITIES = {
    "JSON_VALUE": {"adapter": "IR_L2_VALUE_V1", "read_only": True},
    "COMPANY_MODEL_V0": {"adapter": "COMPANY_MODEL_C1_V0", "read_only": True},
    "JSON_TEXT": {"adapter": "PYTHON_JSON_STANDARD_LIBRARY", "read_only": True},
    "XML_TEXT": {"adapter": "PYTHON_ELEMENTTREE", "read_only": True},
    "PRODUCT_REQUEST": {"adapter": "PRODUCT_INTAKE_V1", "read_only": True},
    "DOMAIN_OBSERVATION": {"adapter": "OS4_SIGMA_READONLY_V1", "read_only": True},
    "VERIFIED_IR_VALUE": {"adapter": "IR_L2_VERIFIER_V1", "read_only": True},
    "VERIFIED_IR_TRACE": {"adapter": "IR_TRACE_VERIFIER_V1", "read_only": True},
    "PYTHON_SOURCE": {"adapter": "COMPOSABLE_INDUSTRIAL_TRANSFORMER_V1", "read_only": True},
    "HTML_TEXT": {"adapter": "COMPOSABLE_INDUSTRIAL_TRANSFORMER_V1", "read_only": True},
    "OPENAPI_DOCUMENT": {"adapter": "COMPOSABLE_INDUSTRIAL_TRANSFORMER_V1", "read_only": True},
    "SQL_SELECT": {"adapter": "COMPOSABLE_INDUSTRIAL_TRANSFORMER_V1", "read_only": True},
    "CSV_BYTES": {"adapter": "PANDAS_TABULAR_FAMILY_V1", "read_only": True},
    "XLSX_BYTES": {"adapter": "PANDAS_OPENPYXL_FAMILY_V1", "read_only": True},
    "DOCX_BYTES": {"adapter": "PYTHON_DOCX_FAMILY_V1", "read_only": True},
    "PDF_BYTES": {"adapter": "PYPDF_TEXT_EXTRACTION_FAMILY_V1", "read_only": True},
    "ARROW_IPC_BYTES": {"adapter": "PYARROW_IPC_FAMILY_V1", "read_only": True},
}

_COMPOSED_TARGETS = {
    "PYTHON_SOURCE": "IR_VALUE",
    "HTML_TEXT": "IR_VALUE",
    "OPENAPI_DOCUMENT": "IR_VALUE",
    "SQL_SELECT": "IR_VALUE",
    "CSV_BYTES": "IR_VALUE",
    "XLSX_BYTES": "IR_VALUE",
    "DOCX_BYTES": "IR_VALUE",
    "PDF_BYTES": "IR_VALUE",
    "ARROW_IPC_BYTES": "IR_VALUE",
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
                             native_boundary_checker: Any = None,
                             translation_context: dict[str, Any] | None = None,
                             target_format: str | None = None) -> dict[str, Any]:
    """Select an existing structural adapter and, when applicable, P1 consumer."""
    dynamic_image = type(source_format) is str and source_format.startswith("IMAGE_BYTES:")
    if type(source_format) is not str or (source_format not in CAPABILITIES and not dynamic_image):
        return _hold("TRANSLATION_CAPABILITY_UNAVAILABLE",
                     capability_selection="REFUSED_UNKNOWN_FORMAT")
    if target_format is not None and not dynamic_image:
        return _hold("TARGET_FORMAT_NOT_SUPPORTED_FOR_CAPABILITY")
    if type(source_ref) is not str or not source_ref.strip() or len(source_ref) > 1024:
        return _hold("SOURCE_REFERENCE_INVALID")
    capability = {"name": source_format,
                  **(CAPABILITIES.get(source_format) or
                     {"adapter": "PILLOW_DISCOVERED_IMAGE_FORMAT_FAMILY_V1", "read_only": True}),
                  "selection_basis": "EXACT_ALLOWLIST_MATCH",
                  "runtime_health": "NOT_PROBED",
                  "domain_semantics": "NOT_INFERRED"}
    if dynamic_image:
        if type(target_format) is not str:
            return _hold("DISCOVERED_IMAGE_TARGET_REQUIRED", capability=capability)
        available_targets = {edge["target"] for edge in discover_transformation_edges()
                             if edge["source"] == source_format}
        if target_format not in available_targets:
            return _hold("DISCOVERED_IMAGE_TARGET_UNAVAILABLE",
                         capability=capability, available_target_count=len(available_targets))
    if source_format in _COMPOSED_TARGETS or dynamic_image:
        try:
            if dynamic_image and type(target_format) is not str:
                return _hold("DISCOVERED_IMAGE_TARGET_REQUIRED", capability=capability)
            composed = compose_translation(
                source_format=source_format,
                target_format=(target_format if dynamic_image else _COMPOSED_TARGETS[source_format]),
                source=source, source_ref=source_ref, context=translation_context)
            composition_check = verify_translation_composition(composed)
        except (TranslationCompositionError, TypeError, ValueError) as exc:
            return _hold("INDUSTRIAL_TRANSLATION_REFUSED:" + str(exc),
                         capability=capability)
        return {
            "status": "STRUCTURAL_TRANSLATION_CANDIDATE",
            "reason": ("INDUSTRIAL_IMAGE_FORMAT_CONVERSION" if dynamic_image else
                       "INDUSTRIAL_TRANSFORMATIONS_COMPOSED_TO_HISTORICAL_IR"),
            "capability": capability,
            "industrial_translation": composed,
            "composition_envelope_verification": composition_check,
            "structural_ir": composed["result"] if not dynamic_image else None,
            "structural_ir_verified": not dynamic_image,
            "transformed_representation": composed["result"] if dynamic_image else None,
            "target_format": target_format if dynamic_image else "IR_VALUE",
            "source_provenance": "LOCAL_ADAPTER_AND_EDGE_RECORDS",
            "source_authenticity": "NOT_AUTHENTICATED",
            "semantic_qualification": "NOT_PERFORMED",
            "decision_authority": "KX108_ONLY",
            "readonly": True,
            "execution_authorized": False,
            "action_ticket_issued": False,
            "target_mutated": False,
        }
    try:
        expected_roundtrip = source
        lexical_losses: list[str] = []
        source_text_exact: bool | None = None
        structural_equal = True
        if source_format == "JSON_VALUE":
            ir = encode_value_to_ir(source, source_ref=source_ref)
        elif source_format == "JSON_TEXT":
            ir = encode_json_text_to_ir(source, source_ref=source_ref)
            expected_roundtrip = parse_json_text_to_value(source)
        elif source_format == "XML_TEXT":
            ir = encode_xml_text_to_ir(source, source_ref=source_ref)
            expected_roundtrip = parse_xml_text_to_structure(source)
        elif source_format in {"PRODUCT_REQUEST", "DOMAIN_OBSERVATION"}:
            ir = encode_value_to_ir(source, source_ref=source_ref)
        elif source_format == "COMPANY_MODEL_V0":
            from periphery.company_model_v0 import verify_company_model_snapshot_v0
            valid, reason = verify_company_model_snapshot_v0(source)
            if not valid:
                raise IRStructureError("COMPANY_MODEL_REJECTED:" + str(reason))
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
    if source_format in {"JSON_TEXT", "XML_TEXT"}:
        structural_equal = roundtrip == expected_roundtrip
        projection = (project_ir_to_json_structure(ir) if source_format == "JSON_TEXT"
                      else project_ir_to_xml_structure(ir))
        source_text_exact = source == projection["target_text"]
        lexical_losses = list(projection["information_loss"])
        if source_format == "JSON_TEXT" and not source_text_exact:
            lexical_losses.append("JSON_WHITESPACE_KEY_ORDER_OR_ESCAPE_FORM_NOT_PRESERVED")
        lexical_losses = sorted(set(lexical_losses))
    else:
        structural_equal = roundtrip == expected_roundtrip
    if not structural_equal:
        return _hold("STRUCTURAL_ROUNDTRIP_MISMATCH", capability=capability,
                     structural_ir=ir)

    base = {
        "capability": capability,
        "structural_ir": ir,
        "structural_ir_verified": True,
        "roundtrip": {
            "structural_equal": structural_equal,
            "source_text_exact": source_text_exact,
            "lexical_losses": lexical_losses,
        },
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
    if source_format == "VERIFIED_IR_TRACE":
        try:
            from obsidia_ir_operation_graph_v1 import (
                trace_to_operation_graph, verify_ir_operation_graph,
            )
            operation_graph = trace_to_operation_graph(ir)
            graph_check = verify_ir_operation_graph(operation_graph)
        except (ValueError, TypeError) as exc:
            return _hold("IR_OPERATION_GRAPH_PROJECTION_REFUSED:" + str(exc),
                         **base)
        base["operation_graph_projection"] = operation_graph
        base["operation_graph_verification"] = graph_check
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
