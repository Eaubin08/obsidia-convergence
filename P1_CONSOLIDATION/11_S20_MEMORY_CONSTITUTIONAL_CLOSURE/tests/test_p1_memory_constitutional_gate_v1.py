from __future__ import annotations

import importlib.util
from pathlib import Path


HERE = Path(__file__).resolve()
CANDIDATE = HERE.parents[1] / "CANDIDATE" / "p1_memory_constitutional_gate_v1.py"
spec = importlib.util.spec_from_file_location("p1_memory_constitutional_gate_v1", CANDIDATE)
memory_gate = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(memory_gate)


def _record(**overrides):
    value = {
        "schema": "P1_MEMORY_CONTEXT_BINDING_V1",
        "checkpoint_id": "synthetic-checkpoint-01",
        "context_ref": "context:synthetic-session-01",
        "purpose_ref": "purpose:continuity-review",
        "jurisdiction_ref": "jurisdiction:individual-lab",
        "memory_domain": "INDIVIDUAL",
        "identity_data_ref": "identity-ref:synthetic-01",
        "cognitive_data": {"summary_ref": "summary:synthetic-01"},
        "learning_contribution": {"candidate_ref": "learning-candidate:synthetic-01"},
        "provenance": [{"source_ref": "source:synthetic-f10-checkpoint",
                        "sha256": "a" * 64}],
    }
    value.update(overrides)
    return value


def _context(record):
    return {key: record[key] for key in
            ("context_ref", "purpose_ref", "jurisdiction_ref", "memory_domain")}


def test_s20_binding_separates_identity_cognition_learning_and_keeps_provenance():
    result = memory_gate.validate_memory_binding(_record())
    assert result["status"] == "MEMORY_BINDING_CANDIDATE_VALID"
    assert result["identity_data_separate"] is True
    assert result["cognitive_data_separate"] is True
    assert result["learning_contribution_separate"] is True
    assert result["anonymization_verified"] is False
    assert result["provenance"][0]["source_ref"] == "source:synthetic-f10-checkpoint"
    assert result["source_authenticity_verified"] is False


def test_s20_rejects_identity_embedded_in_learning_payload():
    record = _record(learning_contribution={"candidate_ref": "candidate:synthetic",
                                             "legal_name": "Synthetic Person"})
    assert memory_gate.validate_memory_binding(record)["reason"] == \
        "IDENTITY_LEARNING_DATA_NOT_SEPARATED"


def test_s20_context_mismatch_denies_consultation_and_admission_is_always_separate():
    record = _record()
    mismatch = memory_gate.evaluate_memory_operation(
        record=record, operation="CONSULT", requested_context={**_context(record),
            "jurisdiction_ref": "jurisdiction:organization-lab"})
    assert mismatch["reason"] == "MEMORY_CONTEXT_OR_JURISDICTION_MISMATCH"
    admission = memory_gate.evaluate_memory_operation(
        record=record, operation="ADMIT_KNOWLEDGE", requested_context=_context(record))
    assert admission["reason"] == \
        "KNOWLEDGE_ADMISSION_REQUIRES_SEPARATE_HUMAN_GOVERNED_PROCESS"
    assert admission["knowledge_admitted"] is False


def test_s20_retention_does_not_consult_reuse_or_admit():
    record = _record()
    result = memory_gate.evaluate_memory_operation(
        record=record, operation="RETAIN", requested_context=_context(record))
    assert result["status"] == "TECHNICAL_RETENTION_CANDIDATE_ONLY"
    assert result["persistence_performed"] is False
    assert result["consultation_permitted"] is False
    assert result["reuse_permitted"] is False
    assert result["knowledge_admitted"] is False


def test_s20_consultation_rechecks_native_c875_and_never_releases_nonactive_payload():
    record = _record()
    request = {
        "mandate_records": [], "c675_request": None,
        "c675_anchor_verification": None, "g4q_evidence": None,
        "genesis_transition": None, "origin_authority": None,
        "identity": "identity-ref:synthetic-01", "function": "memory_reader",
        "jurisdiction": record["jurisdiction_ref"], "operation": "read_memory",
    }
    result = memory_gate.evaluate_memory_operation(
        record=record, operation="CONSULT", requested_context=_context(record),
        current_rights_request=request)
    assert result["status"] == "HOLD"
    assert result["rights_status"] == "HOLD"
    assert result["payload_released"] is False
    assert result["rights_rechecked_at_restore"] is True
    assert result["provenance_preserved"][0]["sha256"] == "a" * 64


def test_s20_reuse_requires_recognized_policy_and_anonymization_review():
    record = _record()
    result = memory_gate.evaluate_memory_operation(
        record=record, operation="REUSE", requested_context=_context(record),
        policy_review={"status": "LOCAL_CANDIDATE", "anonymization_review": "PASSED"})
    assert result["reason"] == "REUSE_POLICY_OR_ANONYMIZATION_NOT_RECOGNIZED"
    assert result["anonymization_verified"] is False


def test_s20_reciprocal_jurisdiction_pair_uses_native_c875_and_fails_closed():
    endpoint = {
        "mandate_records": [], "c675_request": None,
        "c675_anchor_verification": None, "g4q_evidence": None,
        "genesis_transition": None, "origin_authority": None,
        "identity": "actor:synthetic", "function": "memory_reader",
        "jurisdiction": "jurisdiction:synthetic", "operation": "read_memory",
    }
    result = memory_gate.review_memory_jurisdiction_pair(
        source_rights_request=endpoint, destination_rights_request=endpoint)
    assert result["status"] == "HOLD"
    assert result["data_transferred"] is False
    assert result["permissions_activated"] is False
    assert result["precedence_assigned"] is False
