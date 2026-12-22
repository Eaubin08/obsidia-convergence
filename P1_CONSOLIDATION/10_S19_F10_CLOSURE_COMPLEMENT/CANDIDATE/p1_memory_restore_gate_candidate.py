"""P1 S19 laboratory connector for scoped, current-rights memory restore.

Candidate only: no persistence, registration, publication, admission, or ACT.
It reuses the existing P1 mandate resolver at every restore attempt.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from scripts.obsidia_founder_genesis_candidate_v1 import resolve_authority_mandate


_IDENTITY_KEYS = frozenset({
    "identity", "identity_ref", "holder", "legal_name", "credential",
    "identity_key", "certificate", "authentication_secret",
})


def _contains_identity_field(value: Any) -> bool:
    if isinstance(value, dict):
        return any(
            str(key).casefold() in _IDENTITY_KEYS
            or _contains_identity_field(item)
            for key, item in value.items()
        )
    if isinstance(value, (list, tuple)):
        return any(_contains_identity_field(item) for item in value)
    return False


def restore_memory_candidate(
    *,
    record: dict[str, Any],
    identity_ref: str,
    requested_space: dict[str, str],
    requested_context: dict[str, str],
    current_mandate: dict[str, Any] | None,
    proof_state: dict[str, bool] | None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Return a non-authorizing restore candidate after fresh scope checks."""
    boundary = {
        "decision_authority": "KX108_ONLY",
        "execution_authorized": False,
        "memory_write": False,
        "knowledge_admission": False,
        "automatic_admission": False,
        "persistence_performed": False,
    }
    if not isinstance(record, dict) or record.get("schema") != "P1_MEMORY_CANDIDATE_V1":
        return {"status": "HOLD", "reason": "MEMORY_CANDIDATE_SCHEMA_INVALID", **boundary}
    payload = record.get("payload")
    if not isinstance(payload, dict) or _contains_identity_field(payload):
        return {"status": "HOLD", "reason": "IDENTITY_LEARNING_DATA_SEPARATION_FAILED", **boundary}
    if record.get("memory_space") != requested_space:
        return {"status": "HOLD", "reason": "MEMORY_SPACE_SCOPE_MISMATCH", **boundary}
    if record.get("context") != requested_context:
        return {"status": "HOLD", "reason": "MEMORY_CONTEXT_ASSOCIATION_MISMATCH", **boundary}
    if not isinstance(identity_ref, str) or not identity_ref.strip():
        return {"status": "HOLD", "reason": "CURRENT_IDENTITY_REFERENCE_REQUIRED", **boundary}
    provenance = record.get("provenance")
    if not isinstance(provenance, dict) or not provenance.get("source_ref") or not provenance.get("source_sha256"):
        return {"status": "HOLD", "reason": "MEMORY_PROVENANCE_INCOMPLETE", **boundary}
    resolution = resolve_authority_mandate(
        current_mandate,
        identity=identity_ref,
        function=str(record.get("required_function") or "memory_reader"),
        jurisdiction=str(requested_context.get("jurisdiction") or ""),
        operation=str(record.get("required_operation") or "read"),
        proof_state=proof_state,
        now=now,
    )
    if resolution.get("status") != "MANDATE_SCOPE_MATCH_NON_EXECUTING":
        return {
            "status": "MEMORY_RESTORE_REFUSED_CURRENT_RIGHTS",
            "rights_status": resolution.get("status"),
            "rights_blockers": resolution.get("blockers", [resolution.get("reason")]),
            "record_id": record.get("record_id"),
            "provenance": provenance,
            **boundary,
        }
    return {
        "status": "MEMORY_RESTORE_CANDIDATE_AVAILABLE",
        "record_id": record.get("record_id"),
        "payload": payload,
        "memory_space": requested_space,
        "context": requested_context,
        "provenance": provenance,
        "rights_status": resolution.get("status"),
        "rights_rechecked_at_restore": True,
        "identity_payload_joined": False,
        "persistence_implies_admission": False,
        **boundary,
    }
