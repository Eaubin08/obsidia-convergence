"""Product 1 request translation into existing read-only P1 consumers.

Domain contracts are caller-supplied declarations. This module checks their
shape and applies only explicit field bindings; it does not authenticate a
contract, infer domain semantics, grant authority, or execute an operation.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

from obsidia_domain_translator_v0 import canonicalize_product_request
from obsidia_ir_l2_v1 import (
    IRStructureError,
    decode_ir_to_value,
    encode_value_to_ir,
    evaluate_ir_domain_observation_readonly,
)
from scripts.obsidia_constitutional_jurisdiction_v1 import (
    prepare_constitutional_context,
)


_CONTRACT_SCHEMA = "OBSIDIA_UDIP_DOMAIN_CONTRACT_V1"
_ROOT_FIELDS = {"schema", "contract_ref", "version", "domain_id", "operation", "bindings",
                "required_payload_fields", "consistency_groups"}
_TARGET_FIELDS = {"metric", "value", "unit", "evidence_ref"}


def _digest(value: Any) -> str:
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _hold(reason: str, *, canonical: dict[str, Any] | None = None,
          context: dict[str, Any] | None = None,
          structural_ir: dict[str, Any] | None = None) -> dict[str, Any]:
    result = {
        "schema_version": "OBSIDIA_PRODUCT_TRANSLATION_V1",
        "status": "HOLD",
        "reason": reason,
        "decision_authority": "KX108_ONLY",
        "readonly": True,
        "action_ticket_issued": False,
        "execution_authorized": False,
        "target_mutated": False,
        "release_authorized": False,
    }
    if canonical is not None:
        result["canonical_operation"] = canonical
    if context is not None:
        result["organization_context"] = context
    if structural_ir is not None:
        result["structural_ir"] = structural_ir
    return result


def _source_value(source: str, request: dict[str, Any]) -> tuple[bool, Any]:
    if source.startswith("operation_payload."):
        key = source.removeprefix("operation_payload.")
        payload = request.get("operation_payload", {})
        return (True, payload[key]) if key in payload else (False, None)
    if source == "evidence_refs[0]":
        evidence = request.get("evidence_refs", [])
        return (True, evidence[0]) if evidence else (False, None)
    return False, None


def _validate_contract(contract: Any, request: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    if contract is None:
        return None, "DOMAIN_CONTRACT_REQUIRED"
    if type(contract) is not dict or set(contract) != _ROOT_FIELDS:
        return None, "DOMAIN_CONTRACT_FIELDS_INVALID"
    if contract.get("schema") != _CONTRACT_SCHEMA:
        return None, "DOMAIN_CONTRACT_SCHEMA_UNSUPPORTED"
    for field in ("contract_ref", "version", "domain_id", "operation"):
        if type(contract.get(field)) is not str or not contract[field].strip() or len(contract[field]) > 256:
            return None, f"DOMAIN_CONTRACT_{field.upper()}_INVALID"
    if contract["domain_id"] != request["domain"] or contract["operation"] != request["operation"]:
        return None, "DOMAIN_CONTRACT_REQUEST_SCOPE_MISMATCH"
    bindings = contract["bindings"]
    if type(bindings) is not dict or set(bindings) != _TARGET_FIELDS:
        return None, "DOMAIN_CONTRACT_BINDINGS_INVALID"
    for target, source in bindings.items():
        if type(source) is not str or not (
                source.startswith("operation_payload.") and len(source) > len("operation_payload.")
                or source == "evidence_refs[0]"):
            return None, f"DOMAIN_CONTRACT_BINDING_INVALID:{target}"
    required = contract["required_payload_fields"]
    if (type(required) is not list or len(required) > 64
            or any(type(item) is not str or not item or len(item) > 128 for item in required)
            or len(required) != len(set(required))):
        return None, "DOMAIN_CONTRACT_REQUIRED_FIELDS_INVALID"
    groups = contract["consistency_groups"]
    if type(groups) is not list or len(groups) > 32:
        return None, "DOMAIN_CONTRACT_CONSISTENCY_GROUPS_INVALID"
    for group in groups:
        if (type(group) is not list or len(group) < 2 or len(group) > 16
                or any(type(path) is not str or not path.startswith("operation_payload.")
                       or len(path) <= len("operation_payload.") for path in group)):
            return None, "DOMAIN_CONTRACT_CONSISTENCY_GROUP_INVALID"
    return contract, None


def translate_product_request(*, request: Any, domain_contract: Any,
                              organization_context: Any) -> dict[str, Any]:
    """Translate one request through an explicit contract into read-only OS4.

    The contract is validated as a data-only mapping. Organization context is
    passed to the existing native structural context resolver and remains
    unqualified. OS4/Sigma is invoked only after the mapping is complete.
    """
    try:
        structural_ir = encode_value_to_ir(
            request, source_ref="product-request:" + str(request.get("request_id", "unknown"))
            if type(request) is dict else "product-request:invalid",
        )
        if decode_ir_to_value(structural_ir) != request:
            return _hold("IR_STRUCTURAL_ROUNDTRIP_MISMATCH", structural_ir=structural_ir)
    except (IRStructureError, TypeError, ValueError):
        return _hold("IR_STRUCTURAL_ENCODING_FAILED")

    intake = canonicalize_product_request(request)
    if intake.get("status") != "PRODUCT_REQUEST_CANDIDATE":
        return _hold(intake.get("reason", "PRODUCT_REQUEST_INVALID"), structural_ir=structural_ir)

    context = prepare_constitutional_context(
        organization_context, required_scope="PRODUCT_REQUEST_TRANSLATION")
    if context.get("status") == "HOLD":
        return _hold("ORGANIZATION_CONTEXT_HOLD:" + str(context.get("reason", "UNKNOWN")),
                     canonical=intake["canonical_operation"], context=context,
                     structural_ir=structural_ir)
    caller_refs = intake["canonical_operation"]["caller_refs"]
    for request_field, context_field in (("actor_ref", "actor_ref"),
                                         ("jurisdiction_ref", "jurisdiction_ref")):
        declared = request.get(request_field)
        resolved = context.get(context_field)
        if declared is not None and declared != resolved:
            return _hold("ORGANIZATION_CONTEXT_REQUEST_BINDING_MISMATCH:" + request_field,
                         canonical=intake["canonical_operation"], context=context,
                         structural_ir=structural_ir)

    contract, error = _validate_contract(domain_contract, request)
    if error:
        return _hold(error, canonical=intake["canonical_operation"], context=context,
                     structural_ir=structural_ir)

    payload = request.get("operation_payload", {})
    missing = [key for key in contract["required_payload_fields"] if key not in payload]
    if missing:
        return _hold("DOMAIN_OPERATION_FIELDS_MISSING:" + ",".join(sorted(missing)),
                     canonical=intake["canonical_operation"], context=context,
                     structural_ir=structural_ir)
    for group in contract["consistency_groups"]:
        absent_sentinel = object()
        values = [payload.get(path.removeprefix("operation_payload."), absent_sentinel)
                  for path in group]
        if any(value is absent_sentinel for value in values):
            # Missing members are reported as missing contract input, not as a contradiction.
            absent = [path.removeprefix("operation_payload.") for path in group
                      if path.removeprefix("operation_payload.") not in payload]
            return _hold("DOMAIN_CONSISTENCY_FIELDS_MISSING:" + ",".join(absent),
                         canonical=intake["canonical_operation"], context=context,
                         structural_ir=structural_ir)
        if any(value != values[0] for value in values[1:]):
            return _hold("DOMAIN_CONTRACT_CONTRADICTION:" + ",".join(group),
                         canonical=intake["canonical_operation"], context=context,
                         structural_ir=structural_ir)

    bound: dict[str, Any] = {}
    for target, source in contract["bindings"].items():
        present, value = _source_value(source, request)
        if not present:
            return _hold("DOMAIN_OPERATION_BINDING_SOURCE_MISSING:" + source,
                         canonical=intake["canonical_operation"], context=context,
                         structural_ir=structural_ir)
        bound[target] = value
    if (type(bound["metric"]) is not str or not bound["metric"].strip()
            or type(bound["unit"]) is not str or not bound["unit"].strip()
            or type(bound["evidence_ref"]) is not str or not bound["evidence_ref"].strip()
            or isinstance(bound["value"], bool)
            or type(bound["value"]) not in (int, float)):
        return _hold("DOMAIN_OPERATION_BINDING_TYPES_INVALID",
                     canonical=intake["canonical_operation"], context=context,
                     structural_ir=structural_ir)

    observation = {
        "domain": contract["domain_id"],
        "metric": bound["metric"],
        "value": bound["value"],
        "unit": bound["unit"],
        "evidence_ref": bound["evidence_ref"],
    }
    try:
        observation_ir = encode_value_to_ir(
            observation, source_ref="os4-observation:" + str(request["request_id"]),
            media_type="application/vnd.obsidia.ir-l2+json",
        )
        consumer = evaluate_ir_domain_observation_readonly(observation_ir)
    except Exception:
        return _hold("NATIVE_OS4_CONSUMER_FAILED",
                     canonical=intake["canonical_operation"], context=context,
                     structural_ir=structural_ir)
    if (type(consumer) is not dict or consumer.get("kx108_gate") != "HOLD"
            or consumer.get("decision_authority") != "KX108_ONLY"
            or consumer.get("execution_authorized") is not False
            or consumer.get("readonly") is not True
            or consumer.get("input_ir_verified") is not True):
        return _hold("NATIVE_OS4_CONSUMER_BOUNDARY_INVALID",
                     canonical=intake["canonical_operation"], context=context,
                     structural_ir=structural_ir)

    trace = {
        "schema": "OBSIDIA_PRODUCT_TRANSLATION_TRACE_V1",
        "request_sha256": intake["canonical_sha256"],
        "ir_sha256": structural_ir["ir_sha256"],
        "ir_source_spec_sha256": structural_ir["source_spec_sha256"],
        "ir_structural_roundtrip_verified": True,
        "os4_input_ir_sha256": observation_ir["ir_sha256"],
        "os4_input_ir_roundtrip_verified": consumer.get("input_ir_verified") is True,
        "domain_contract_ref": contract["contract_ref"],
        "domain_contract_version": contract["version"],
        "domain_contract_sha256": _digest(contract),
        "domain_contract_authenticity": "UNVERIFIED_CALLER_DECLARATION",
        "source_bindings": {target: {"source": contract["bindings"][target], "value": bound[target]}
                            for target in sorted(bound)},
        "source_units_preserved": True,
        "evidence_refs": [bound["evidence_ref"]],
        "organization_context_status": context["status"],
        "organization_ref": caller_refs.get("organization_ref"),
        "organization_ref_authenticated": False,
        "consumer": "OS4_SIGMA_READONLY_V1",
        "transformation": {
            "form": "T(S0, A, C) -> S1",
            "initial_state_provenance": "CLIENT_DECLARED_UNAUTHENTICATED",
            "initial_state_sha256": _digest(payload),
            "action_declared": request["operation"],
            "context_sha256": _digest({
                "actor_ref": context.get("actor_ref"),
                "jurisdiction_ref": context.get("jurisdiction_ref"),
                "scope": context.get("scope"),
            }),
            "result_state_sha256": _digest(observation),
            "transformation_basis": "EXPLICIT_DATA_BINDINGS_NOT_OBSERVED_EXECUTION",
            "causal_uniqueness": "NOT_ESTABLISHED",
            "inverse_reconstruction": "NOT_ATTEMPTED",
        },
    }
    return {
        "schema_version": "OBSIDIA_PRODUCT_TRANSLATION_V1",
        "status": "PRODUCT_TRANSLATION_CANDIDATE",
        "reason": "TRANSLATED_TO_NATIVE_OS4_READONLY_CONSUMER",
        "canonical_operation": intake["canonical_operation"],
        "canonical_sha256": intake["canonical_sha256"],
        "canonical_observation": observation,
        "structural_ir": structural_ir,
        "os4_input_ir": observation_ir,
        "translation_stages": {
            "A_STRUCTURAL_TRANSLATION": "IR_L2_STRUCTURE_PRESERVED_AND_ROUNDTRIPPED",
            "B_SEMANTIC_QUALIFICATION": "NOT_ESTABLISHED",
            "C_KX108_CANONICALIZATION": "PRODUCT_INTAKE_CANDIDATE_ONLY",
        },
        "translation_trace": trace,
        "organization_context": context,
        "native_consumer_result": consumer,
        "unresolved": [
            "DOMAIN_CONTRACT_AUTHENTICITY_NOT_VERIFIED",
            "DOMAIN_SEMANTICS_NOT_QUALIFIED",
            "ORGANIZATION_IDENTITY_AND_MANDATE_NOT_RESOLVED",
            "EVIDENCE_NOT_VERIFIED",
            "KX108_DECISION_NOT_REQUESTED",
            "EXECUTION_NOT_AUTHORIZED",
        ],
        "decision_authority": "KX108_ONLY",
        "readonly": True,
        "action_ticket_issued": False,
        "execution_authorized": False,
        "target_mutated": False,
        "release_authorized": False,
    }
