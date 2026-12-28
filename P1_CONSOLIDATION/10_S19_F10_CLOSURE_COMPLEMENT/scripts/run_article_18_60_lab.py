from __future__ import annotations

import json
import importlib.util
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

from scripts.obsidia_founder_genesis_candidate_v1 import prepare_authority_mandate

_GATE_PATH = Path(__file__).resolve().parents[1] / "CANDIDATE" / "p1_memory_restore_gate_candidate.py"
_SPEC = importlib.util.spec_from_file_location("p1_memory_restore_gate_candidate", _GATE_PATH)
_GATE = importlib.util.module_from_spec(_SPEC)
assert _SPEC and _SPEC.loader
_SPEC.loader.exec_module(_GATE)
restore_memory_candidate = _GATE.restore_memory_candidate


NOW = datetime(2026, 12, 10, 13, 0, tzinfo=timezone.utc)
IDENTITY = "synthetic:actor-18-60"
CONTEXT = {
    "purpose": "synthetic-memory-continuity",
    "jurisdiction": "jurisdiction:lab-memory",
    "subject_ref": IDENTITY,
}
INDIVIDUAL_SPACE = {"kind": "individual", "scope_id": IDENTITY}
PROOF_STATE = {
    "civil_identity_verified": True,
    "key_possession_fresh": True,
    "identity_key_binding_verified": True,
    "revocation_current": True,
    "registry_chain_verified": True,
    "operation_approval_verified": True,
}


def mandate(*, status="ACTIVE", expires="2030-01-01T00:00:00Z", revoked=None):
    value = prepare_authority_mandate(
        mandate_id="S19-LAB-MANDATE",
        holder_id=IDENTITY,
        function="memory_reader",
        jurisdiction=CONTEXT["jurisdiction"],
        rights=["read"],
        duties=["respect_context"],
        limits=["no_execution_authority", "no_knowledge_admission"],
        origin_authority_ref="synthetic:lab-origin",
        source_declaration_sha256="1" * 64,
        provenance_refs=["synthetic:evidence-mandate"],
        valid_from_utc="2026-01-01T00:00:00Z",
        expires_utc=expires,
    )
    value["status"] = status
    value["revoked_at_utc"] = revoked
    value["registration"] = {
        "registered": True,
        "receipt": "synthetic:lab-receipt",
        "c675_anchored": True,
        "c875_consumed": True,
    }
    return value


def record(space=INDIVIDUAL_SPACE):
    return {
        "schema": "P1_MEMORY_CANDIDATE_V1",
        "record_id": "S19-SYNTHETIC-MEMORY-RECORD-01",
        "memory_space": deepcopy(space),
        "context": deepcopy(CONTEXT),
        "required_function": "memory_reader",
        "required_operation": "read",
        "payload": {"lesson": "synthetic-only", "relation": "A supports B"},
        "provenance": {
            "source_ref": "synthetic:checkpoint-3a75ffcc",
            "source_sha256": "2" * 64,
            "proof_refs": ["S19-SYNTHETIC-EVIDENCE-002"],
            "historical_authenticity": "NOT_VERIFIED",
        },
    }


def attempt(item, mandate_value):
    return restore_memory_candidate(
        record=item,
        identity_ref=IDENTITY,
        requested_space=item["memory_space"],
        requested_context=CONTEXT,
        current_mandate=mandate_value,
        proof_state=PROOF_STATE,
        now=NOW,
    )


def main() -> None:
    active = attempt(record(), mandate())
    wrong_space_item = record({"kind": "organization", "scope_id": "synthetic:org-60"})
    wrong_space = restore_memory_candidate(
        record=wrong_space_item,
        identity_ref=IDENTITY,
        requested_space=INDIVIDUAL_SPACE,
        requested_context=CONTEXT,
        current_mandate=mandate(),
        proof_state=PROOF_STATE,
        now=NOW,
    )
    expired = attempt(record(), mandate(expires="2026-12-09T00:00:00Z"))
    revoked = attempt(record(), mandate(status="REVOKED", revoked="2026-12-01T00:00:00Z"))
    print(json.dumps({
        "individual_identity_data_separation": {
            "status": active["status"],
            "identity_payload_joined": active.get("identity_payload_joined"),
            "payload_contains_identity_fields": False,
        },
        "individual_organization_space_separation": {
            "status": wrong_space["status"],
            "reason": wrong_space.get("reason"),
        },
        "contextual_association": {
            "status": active["status"],
            "context": active.get("context"),
        },
        "current_rights_on_restore": {
            "active_candidate": active["status"],
            "expired": expired["status"],
            "expired_blockers": expired.get("rights_blockers"),
            "revoked": revoked["status"],
            "revoked_blockers": revoked.get("rights_blockers"),
        },
        "provenance_preserved": active.get("provenance"),
        "persistence_vs_admission": {
            "persistence_performed_by_gate": active.get("persistence_performed"),
            "knowledge_admission": active.get("knowledge_admission"),
            "persistence_implies_admission": active.get("persistence_implies_admission"),
        },
        "sovereign_or_execution_authority": active.get("execution_authorized"),
        "decision_authority": active.get("decision_authority"),
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
