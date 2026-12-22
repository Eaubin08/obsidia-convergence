"""BUILD10 read-only constitutional evidence linkage.

This module joins explicitly supplied disposition and product evidence records.
It does not interpret constitutional meaning, decide applicability, grant
authority, or invoke execution rails. Missing links remain unknown.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

SCHEMA = "P1_CONSTITUTIONAL_EVIDENCE_LINKAGE_V1"
ALLOWED_STATUSES = {
    "DOCUMENTED_ONLY", "CONTRACT_DEFINED", "IMPLEMENTED_NOT_CONNECTED",
    "CONNECTED_NOT_DEMONSTRATED", "FUNCTIONALLY_DEMONSTRATED",
    "FORMALLY_PROVEN", "EXTERNAL_DEPENDENCY", "CONSTITUENT_DECISION_REQUIRED",
}


def canonical_sha256(value: Any) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def validate_evidence_index(entries: Any) -> dict[str, Any]:
    """Check shape, identity and provenance only; never validates legal status."""
    if not isinstance(entries, list):
        return {"valid": False, "reason": "ENTRIES_NOT_LIST", "authority": "NONE"}
    seen: set[str] = set()
    errors: list[dict[str, str]] = []
    for index, row in enumerate(entries):
        if not isinstance(row, dict):
            errors.append({"index": str(index), "reason": "ENTRY_NOT_OBJECT"})
            continue
        entry_id = row.get("canonical_id")
        if not isinstance(entry_id, str) or not entry_id:
            errors.append({"index": str(index), "reason": "CANONICAL_ID_MISSING"})
        elif entry_id in seen:
            errors.append({"index": str(index), "reason": "CANONICAL_ID_DUPLICATED"})
        else:
            seen.add(entry_id)
        status = row.get("status")
        if status is not None and status not in ALLOWED_STATUSES:
            errors.append({"index": str(index), "reason": "UNKNOWN_STATUS_LABEL"})
        if not isinstance(row.get("source_refs"), list) or not row.get("source_refs"):
            errors.append({"index": str(index), "reason": "SOURCE_REFERENCE_MISSING"})
    return {"valid": not errors, "count": len(entries), "unique_ids": len(seen),
            "errors": errors, "authority": "NONE", "constitutional_meaning_evaluated": False}


def link_operation(*, operation: dict[str, Any], dispositions: list[dict[str, Any]],
                   product_capabilities: list[dict[str, Any]]) -> dict[str, Any]:
    """Return only explicitly declared links for downstream human/native review."""
    if not isinstance(operation, dict) or not isinstance(operation.get("operation_id"), str):
        return {"schema": SCHEMA, "status": "REJECTED", "reason": "OPERATION_ID_REQUIRED",
                "constitutional_applicability": "NOT_EVALUATED", "authorizing": False}
    requested = operation.get("declared_constitutional_refs", [])
    if not isinstance(requested, list) or any(not isinstance(x, str) for x in requested):
        return {"schema": SCHEMA, "status": "REJECTED", "reason": "REFERENCE_LIST_INVALID",
                "constitutional_applicability": "NOT_EVALUATED", "authorizing": False}
    by_id = {row.get("canonical_id"): row for row in dispositions if isinstance(row, dict)}
    caps = [row for row in product_capabilities if isinstance(row, dict)]
    links = []
    for ref in requested:
        entry = by_id.get(ref)
        links.append({"canonical_id": ref,
                      "disposition_record": entry,
                      "capability_records": [c for c in caps if ref in c.get("declared_constitutional_refs", [])],
                      "linkage_status": "EXPLICIT_REFERENCE_FOUND" if entry else "REFERENCE_UNRESOLVED"})
    payload = {"schema": SCHEMA, "operation_id": operation["operation_id"],
               "links": links, "status": "CANDIDATE_LINKAGE_ONLY",
               "constitutional_applicability": "NOT_EVALUATED",
               "authority": "KX108_ONLY", "authorizing": False,
               "execution_requested": False, "no_client_real_effect": True}
    payload["linkage_sha256"] = canonical_sha256(payload)
    return payload
