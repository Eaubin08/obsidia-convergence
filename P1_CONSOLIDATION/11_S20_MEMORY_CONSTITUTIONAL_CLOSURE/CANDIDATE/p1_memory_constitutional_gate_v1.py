"""P1 S20 memory governance candidate.

This connector composes native C875 mandate resolvers with the demonstrated
F10 checkpoint boundary. It never writes, admits knowledge, or authorizes an
operation. Candidate C875 resolution is deliberately insufficient to expose a
memory payload because the native resolver itself returns non-active status.
"""
from __future__ import annotations

from typing import Any

from scripts.obsidia_p1_vertical_convergence_v1 import (
    resolve_c875_mandate_chain,
    resolve_c875_reciprocal_jurisdictions,
)


MEMORY_DOMAINS = frozenset({
    "INDIVIDUAL", "PROFESSIONAL", "ORGANIZATIONAL", "COLLECTIVE",
})
OPERATIONS = frozenset({"RETAIN", "CONSULT", "REUSE", "ADMIT_KNOWLEDGE"})
IDENTITY_KEYS = frozenset({
    "identity", "identity_ref", "holder", "legal_name", "credential",
    "identity_key", "certificate", "authentication_secret", "civil_identity",
})


def _contains_identity(value: Any) -> bool:
    if isinstance(value, dict):
        return any(str(key).casefold() in IDENTITY_KEYS or _contains_identity(item)
                   for key, item in value.items())
    if isinstance(value, (list, tuple)):
        return any(_contains_identity(item) for item in value)
    return False


def _hold(reason: str, *, provenance: Any = None, **extra: Any) -> dict[str, Any]:
    return {
        "status": "HOLD", "reason": reason,
        "provenance_preserved": provenance,
        "payload_released": False, "data_transferred": False,
        "persistence_performed": False, "knowledge_admitted": False,
        "execution_authorized": False, "authorizing": False,
        "decision_authority": "KX108_ONLY", **extra,
    }


def validate_memory_binding(record: dict[str, Any]) -> dict[str, Any]:
    """Validate separation and references without asserting truth/authenticity."""
    if type(record) is not dict or record.get("schema") != "P1_MEMORY_CONTEXT_BINDING_V1":
        return _hold("MEMORY_BINDING_SCHEMA_INVALID")
    if not all(isinstance(record.get(k), str) and record[k].strip()
               for k in ("checkpoint_id", "context_ref", "purpose_ref", "jurisdiction_ref")):
        return _hold("MEMORY_CONTEXT_BINDING_INCOMPLETE")
    if record.get("memory_domain") not in MEMORY_DOMAINS:
        return _hold("MEMORY_DOMAIN_UNRECOGNIZED")
    if not isinstance(record.get("identity_data_ref"), str) or not record["identity_data_ref"].strip():
        return _hold("IDENTITY_REFERENCE_REQUIRED")
    cognitive = record.get("cognitive_data")
    learning = record.get("learning_contribution")
    if type(cognitive) is not dict or _contains_identity(cognitive):
        return _hold("IDENTITY_COGNITIVE_DATA_NOT_SEPARATED")
    if type(learning) is not dict or _contains_identity(learning):
        return _hold("IDENTITY_LEARNING_DATA_NOT_SEPARATED")
    provenance = record.get("provenance")
    if (type(provenance) is not list or not provenance
            or any(type(item) is not dict
                   or not isinstance(item.get("source_ref"), str)
                   or not item["source_ref"].strip()
                   or not isinstance(item.get("sha256"), str)
                   or len(item["sha256"]) != 64
                   or any(ch not in "0123456789abcdef" for ch in item["sha256"].lower())
                   for item in provenance)):
        return _hold("MEMORY_PROVENANCE_REFERENCES_INCOMPLETE")
    return {
        "status": "MEMORY_BINDING_CANDIDATE_VALID",
        "checkpoint_id": record["checkpoint_id"],
        "memory_domain": record["memory_domain"],
        "jurisdiction_ref": record["jurisdiction_ref"],
        "context_ref": record["context_ref"], "purpose_ref": record["purpose_ref"],
        "identity_data_separate": True, "cognitive_data_separate": True,
        "learning_contribution_separate": True,
        "anonymization_verified": False,
        "provenance": provenance,
        "source_authenticity_verified": False,
        "knowledge_admitted": False, "execution_authorized": False,
        "authorizing": False,
    }


def evaluate_memory_operation(
    *, record: dict[str, Any], operation: str, requested_context: dict[str, str],
    current_rights_request: dict[str, Any] | None = None,
    reciprocal_rights_request: dict[str, Any] | None = None,
    policy_review: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Fail-closed candidate decision at consult/reuse/learning boundaries."""
    checked = validate_memory_binding(record)
    provenance = record.get("provenance") if isinstance(record, dict) else None
    if checked.get("status") != "MEMORY_BINDING_CANDIDATE_VALID":
        return _hold(checked.get("reason", "MEMORY_BINDING_INVALID"), provenance=provenance)
    if operation not in OPERATIONS:
        return _hold("MEMORY_OPERATION_UNKNOWN", provenance=provenance)
    if type(requested_context) is not dict or any(
        requested_context.get(key) != record.get(key)
        for key in ("context_ref", "purpose_ref", "jurisdiction_ref", "memory_domain")
    ):
        return _hold("MEMORY_CONTEXT_OR_JURISDICTION_MISMATCH", provenance=provenance)

    if operation == "RETAIN":
        return {
            "status": "TECHNICAL_RETENTION_CANDIDATE_ONLY",
            "checkpoint_id": record["checkpoint_id"],
            "provenance_preserved": provenance,
            "persistence_performed": False,
            "consultation_permitted": False, "reuse_permitted": False,
            "knowledge_admitted": False, "execution_authorized": False,
            "authorizing": False,
        }
    if operation == "ADMIT_KNOWLEDGE":
        return _hold("KNOWLEDGE_ADMISSION_REQUIRES_SEPARATE_HUMAN_GOVERNED_PROCESS",
                     provenance=provenance)
    if operation == "REUSE":
        if not (isinstance(policy_review, dict)
                and policy_review.get("status") == "VERIFIED_RECOGNIZED_NON_AUTHORIZING"
                and policy_review.get("policy_ref")
                and policy_review.get("anonymization_review") == "PASSED_BY_RECOGNIZED_POLICY"):
            return _hold("REUSE_POLICY_OR_ANONYMIZATION_NOT_RECOGNIZED",
                         provenance=provenance, anonymization_verified=False)
    if not isinstance(current_rights_request, dict):
        return _hold("CURRENT_C875_RIGHTS_REQUEST_REQUIRED", provenance=provenance)

    source_jurisdiction = record["jurisdiction_ref"]
    requested_jurisdiction = requested_context["jurisdiction_ref"]
    rights = resolve_c875_mandate_chain(**current_rights_request)
    if rights.get("resolved_jurisdiction") != requested_jurisdiction:
        return _hold("CURRENT_C875_JURISDICTION_BINDING_MISMATCH", provenance=provenance,
                     rights_status=rights.get("status"), rights_blockers=rights.get("blockers", []),
                     rights_rechecked_at_restore=True)
    if source_jurisdiction != requested_jurisdiction:
        if not isinstance(reciprocal_rights_request, dict):
            return _hold("RECIPROCAL_JURISDICTION_RIGHTS_REQUIRED", provenance=provenance,
                         rights_status=rights.get("status"), rights_rechecked_at_restore=True)
        reciprocal = resolve_c875_reciprocal_jurisdictions(**reciprocal_rights_request)
        if reciprocal.get("status") != "CANDIDATE_JURISDICTIONS_RESOLVED_SEPARATELY_NOT_ACTIVE":
            return _hold("RECIPROCAL_JURISDICTIONS_UNRESOLVED", provenance=provenance,
                         reciprocal_status=reciprocal.get("status"),
                         reciprocal_blockers=reciprocal.get("blockers", []),
                         rights_rechecked_at_restore=True)
        # A pair projection is not a transfer rule. Require a case-specific
        # recognized policy; the native pair resolver does not invent priority.
        return _hold("CROSS_JURISDICTION_TRANSFER_POLICY_NOT_ESTABLISHED",
                     provenance=provenance, reciprocal_status=reciprocal.get("status"),
                     data_transferred=False, rights_rechecked_at_restore=True)
    if rights.get("status") != "CANDIDATE_CHAIN_RESOLVED_NOT_ACTIVE":
        return _hold("CURRENT_C875_RIGHTS_NOT_RESOLVED", provenance=provenance,
                     rights_status=rights.get("status"), rights_blockers=rights.get("blockers", []),
                     rights_rechecked_at_restore=True)
    # Native C875 candidate results do not activate permissions. Do not release
    # the payload on their strength, even when the candidate chain is complete.
    return _hold("CURRENT_RIGHTS_CHAIN_REMAINS_NON_ACTIVE_CANDIDATE",
                 provenance=provenance, rights_status=rights.get("status"),
                 rights_blockers=rights.get("blockers", []),
                 rights_rechecked_at_restore=True)


def review_memory_jurisdiction_pair(*, source_rights_request: dict[str, Any],
                                    destination_rights_request: dict[str, Any]) -> dict[str, Any]:
    """Compose native endpoint checks without transferring data or rights."""
    review = resolve_c875_reciprocal_jurisdictions(
        source_request=source_rights_request,
        destination_request=destination_rights_request,
    )
    return {
        "status": review.get("status"),
        "blockers": review.get("blockers", []),
        "endpoints": review.get("endpoints"),
        "scope_projection_sha256": review.get("scope_projection_sha256"),
        "data_transferred": False,
        "permissions_activated": False,
        "precedence_assigned": False,
        "authorizing": False,
    }
