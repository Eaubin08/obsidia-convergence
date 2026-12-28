"""OS4 V0 — Conservative domain observation canonicalization.

Preserves declared observations. Does not establish semantic truth,
rule authority, evidence authenticity, or execution permission.
"""

from __future__ import annotations

import math
import hashlib
import json
from typing import Any


def _hold(reason: str) -> dict[str, Any]:
    return {
        "status": "HOLD",
        "reason": reason,
        "translation_status": "REFUSED",
        "kernel_ready": False,
        "decision_authority": "KX108_ONLY",
        "execution_authorized": False,
        "readonly": True,
    }


def translate_domain_observation(
    observation: dict[str, Any],
) -> dict[str, Any]:
    if not isinstance(observation, dict):
        return _hold("OBSERVATION_INVALID")

    required = {
        "domain",
        "metric",
        "value",
        "unit",
        "evidence_ref",
    }

    if not required.issubset(observation):
        return _hold("OBSERVATION_FIELDS_MISSING")

    if set(observation) != required:
        return _hold("OBSERVATION_FIELDS_UNRECOGNIZED")

    for field in ("domain", "metric", "unit", "evidence_ref"):
        value = observation[field]
        if not isinstance(value, str) or not value.strip():
            return _hold(f"INVALID_{field.upper()}")

    value = observation["value"]

    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
    ):
        return _hold("INVALID_MEASUREMENT")

    canonical = {
        "domain": observation["domain"],
        "metric": observation["metric"],
        "observed_value": value,
        "unit": observation["unit"],
        "evidence_refs": [observation["evidence_ref"]],
        "unknowns": ["DOMAIN_RULE_NOT_VERIFIED"],
        "contradictions": [],
        "rule_id": None,
        "measure_valid": None,
    }

    return {
        "status": "CANDIDATE_ONLY",
        "reason": "OBSERVATION_CANONICALIZED_UNVERIFIED",
        "translation_status": "STRUCTURAL_ONLY",
        "canonical_observation": canonical,
        "kernel_ready": False,
        "decision_authority": "KX108_ONLY",
        "execution_authorized": False,
        "readonly": True,
    }


_PRODUCT_REQUEST_SCHEMA = "OBSIDIA_PRODUCT_REQUEST_V1"
_PRODUCT_REQUIRED = frozenset({"schema", "request_id", "domain", "intent", "operation"})
_PRODUCT_OPTIONAL = frozenset({
    "actor_ref", "organization_ref", "operation_payload", "evidence_refs",
    "purpose", "jurisdiction_ref", "classification", "mandate_ref",
    "connector_ref", "capability_ref", "task_ref", "workflow_ref",
})
_RESERVED_CONTEXT_NAMES = frozenset({
    "authority", "authorization", "authorisation", "decision_authority",
    "permission", "permissions", "allow",
    "approved", "approval", "mandate", "qualification", "identity_verified",
    "execution_authorized", "kx108_verdict", "ticket_id",
})


def _bounded_json_value(value: Any, *, depth: int = 0) -> bool:
    """Accept only bounded JSON data; caller payload is preserved as opaque input."""
    if depth > 12:
        return False
    if value is None or type(value) in (str, bool, int):
        return not (type(value) is str and len(value) > 8192)
    if type(value) is float:
        return math.isfinite(value)
    if type(value) is list:
        return len(value) <= 256 and all(_bounded_json_value(x, depth=depth + 1) for x in value)
    if type(value) is dict:
        return (len(value) <= 256
                and all(type(k) is str and len(k) <= 128
                        and _bounded_json_value(v, depth=depth + 1)
                        for k, v in value.items()))
    return False


def _contains_reserved_authority_field(value: Any) -> bool:
    if type(value) is dict:
        return any(
            str(key).lower() in _RESERVED_CONTEXT_NAMES
            or _contains_reserved_authority_field(child)
            for key, child in value.items()
        )
    if type(value) is list:
        return any(_contains_reserved_authority_field(child) for child in value)
    return False


def canonicalize_product_request(request: Any) -> dict[str, Any]:
    """Create a deterministic, non-authorizing client request contract.

    This is the structural intake step of Product 1. It does not interpret
    domain semantics, authenticate caller references/evidence, resolve a
    mandate, evaluate Sigma, or request a KX108 decision.
    """
    if type(request) is not dict:
        return _hold("PRODUCT_REQUEST_NOT_OBJECT")
    if (not _PRODUCT_REQUIRED <= set(request)
            or not set(request) <= _PRODUCT_REQUIRED | _PRODUCT_OPTIONAL):
        return _hold("PRODUCT_REQUEST_FIELDS_INVALID")
    if request.get("schema") != _PRODUCT_REQUEST_SCHEMA:
        return _hold("PRODUCT_REQUEST_SCHEMA_UNSUPPORTED")
    for field in ("request_id", "domain", "intent", "operation"):
        value = request.get(field)
        if type(value) is not str or not value.strip() or len(value) > 256:
            return _hold(f"PRODUCT_REQUEST_{field.upper()}_INVALID")
    for field in (
        "actor_ref", "organization_ref", "purpose", "jurisdiction_ref",
        "classification", "mandate_ref", "connector_ref", "capability_ref",
        "task_ref", "workflow_ref",
    ):
        if field in request and (type(request[field]) is not str
                                 or not request[field].strip() or len(request[field]) > 512):
            return _hold(f"PRODUCT_REQUEST_{field.upper()}_INVALID")
    evidence_refs = request.get("evidence_refs", [])
    if (type(evidence_refs) is not list or len(evidence_refs) > 64
            or any(type(x) is not str or not x.strip() or len(x) > 1024
                   for x in evidence_refs)):
        return _hold("PRODUCT_REQUEST_EVIDENCE_REFS_INVALID")
    operation_payload = request.get("operation_payload", {})
    if type(operation_payload) is not dict or not _bounded_json_value(operation_payload):
        return _hold("PRODUCT_REQUEST_OPERATION_PAYLOAD_INVALID")
    if _contains_reserved_authority_field(operation_payload):
        return _hold("PRODUCT_REQUEST_AUTHORITY_FIELD_FORBIDDEN")

    canonical = {
        "schema": "OBSIDIA_CANONICAL_PRODUCT_OPERATION_V1",
        "request_id": request["request_id"],
        "domain_ref": request["domain"],
        "declared_intent": request["intent"],
        "declared_operation": request["operation"],
        "caller_refs": {
            "actor_ref": request.get("actor_ref"),
            "organization_ref": request.get("organization_ref"),
            "mandate_ref": request.get("mandate_ref"),
            "connector_ref": request.get("connector_ref"),
            "capability_ref": request.get("capability_ref"),
            "task_ref": request.get("task_ref"),
            "workflow_ref": request.get("workflow_ref"),
        },
        "operation_payload": operation_payload,
        "evidence_refs": evidence_refs,
        "purpose": request.get("purpose"),
        "jurisdiction_ref": request.get("jurisdiction_ref"),
        "classification": request.get("classification"),
        "input_provenance": "CLIENT_DECLARED_UNAUTHENTICATED",
    }
    encoded = json.dumps(canonical, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":"), allow_nan=False).encode("utf-8")
    return {
        "schema_version": "OBSIDIA_GOVERNANCE_CLI_V1",
        "status": "PRODUCT_REQUEST_CANDIDATE",
        "reason": "CANONICALIZED_FOR_GOVERNED_REVIEW",
        "canonical_operation": canonical,
        "canonical_sha256": hashlib.sha256(encoded).hexdigest(),
        "unresolved": [
            "DOMAIN_PACK_AND_RULES_NOT_AUTHENTICATED",
            "CALLER_IDENTITY_NOT_AUTHENTICATED",
            "AUTHORITY_AND_MANDATE_NOT_RESOLVED",
            "EVIDENCE_NOT_VERIFIED",
            "SIGMA_EVALUATION_NOT_PERFORMED",
            "KX108_DECISION_NOT_REQUESTED",
        ],
        "client_access": "LOCAL_CLI",
        "decision_authority": "KX108_ONLY",
        "readonly": True,
        "action_ticket_issued": False,
        "execution_authorized": False,
        "target_mutated": False,
        "release_authorized": False,
    }
