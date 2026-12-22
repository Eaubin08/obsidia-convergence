from __future__ import annotations

from scripts.obsidia_p1_vertical_convergence_v1 import (
    build_transaction_evidence_spine,
    qualify_native_memory_retrieval,
    resolve_c655_candidate_authority,
    resolve_vertical_authority,
)


def test_vertical_authority_composes_context_and_mandate_holds():
    mandate = {
        "schema": "OBSIDIA_INTERNAL_AUTHORITY_MANDATE_CANDIDATE_V1",
        "mandate_id": "m-candidate", "holder": "identity:founder",
        "function": "function:policy", "jurisdiction": "jurisdiction:p1",
        "rights": ["review"], "status": "CANDIDATE", "authorizing": False,
        "registration": {"registered": False, "c675_anchored": False, "c875_consumed": False},
    }
    result = resolve_vertical_authority(
        context_input=None,
        required_scope="POLICY_REVIEW",
        mandate=mandate,
        operation="review",
    )
    assert result["status"] == "HOLD"
    assert "CONSTITUTIONAL_CONTEXT_REQUIRED" in result["blockers"]
    assert "MANDATE_NOT_ACTIVE" in result["blockers"]
    assert result["execution_authorized"] is False


def test_public_scope_remains_untrusted_and_non_authorizing():
    result = resolve_vertical_authority(
        context_input=None,
        required_scope="PUBLIC_ANONYMOUS_UNTRUSTED_INGEST",
        mandate=None,
        operation="observe",
    )
    assert result["status"] == "PUBLIC_UNTRUSTED_INGEST_ONLY"
    assert result["execution_authorized"] is False
    assert result["context"]["native_memory_write"] is False


def test_c655_candidate_read_remains_unanchored_and_non_authorizing(tmp_path, monkeypatch):
    from scripts import obsidia_p1_authority_registry_extension_v1 as registry
    from test_p1_genesis_g4q_convergence_v1 import _create_native_c655_fixture, mandate as genesis_mandate

    db = tmp_path / "existing-c655.sqlite"
    _create_native_c655_fixture(db)
    monkeypatch.setattr(registry, "G4Q_LAB_ROOT", tmp_path)
    registry.stage_candidate_mandate(db, genesis_mandate(), stored_utc="2026-12-03T00:00:00Z")
    result = resolve_c655_candidate_authority(
        db_path=str(db), mandate_id="M-ADMIN-1", context_input=None,
        required_scope="POLICY_REVIEW", operation="review",
    )
    assert result["status"] == "HOLD"
    assert result["c655_read"]["status"] == "CANDIDATE_STORED_UNANCHORED"
    assert result["registry_chain_state"] == {
        "c655_registered": False, "c675_anchored": False,
        "c875_consumed": False, "permission_active": False,
    }
    assert result["execution_authorized"] is False


def test_transaction_spine_preserves_absent_human_and_kernel_events():
    binding = "a" * 64
    result = build_transaction_evidence_spine([
        {"stage": "BRODY_PROPOSAL", "event_id": "b1", "payload": {"proposal": "synthetic"},
         "transaction_id": "tx-synthetic", "binding_sha256": binding},
        {"stage": "OBSIDURE_PROPOSAL", "event_id": "o1", "payload": {"patch": "synthetic"},
         "transaction_id": "tx-synthetic", "binding_sha256": binding},
    ])
    assert result["status"] == "STRUCTURE_VALID_CANDIDATE"
    assert "HUMAN_APPROVAL" in result["missing_stages"]
    assert "KX108_PRE" in result["missing_stages"]
    assert "WRITER_RESULT" in result["missing_stages"]
    assert result["evidence_fabricated"] is False
    assert result["transaction_id"] == "tx-synthetic"


def test_transaction_spine_rejects_duplicate_stage_without_overwriting():
    result = build_transaction_evidence_spine([
        {"stage": "BRODY_PROPOSAL", "event_id": "b1", "payload": {"proposal": 1},
         "transaction_id": "tx-a", "binding_sha256": "a" * 64},
        {"stage": "BRODY_PROPOSAL", "event_id": "b2", "payload": {"proposal": 2},
         "transaction_id": "tx-b", "binding_sha256": "b" * 64},
    ])
    assert result["status"] == "HOLD"
    assert "DUPLICATE_STAGE:BRODY_PROPOSAL" in result["errors"]


def test_native_admin_cli_writes_candidate_spine_without_inventing_stages(tmp_path):
    import json
    from scripts.obsidia_p1_admin_cli_v1 import main as admin_main

    events_path = tmp_path / "events.json"
    output_path = tmp_path / "spine.json"
    events_path.write_text(json.dumps([{
        "stage": "BRODY_PROPOSAL", "event_id": "synthetic-b1",
        "transaction_id": "tx-fixture", "binding_sha256": "c" * 64,
        "payload": {"fixture": True},
    }]), encoding="utf-8")
    assert admin_main(["transaction", "spine", "--events", str(events_path),
                       "--output", str(output_path)]) == 0
    result = json.loads(output_path.read_text(encoding="utf-8"))
    assert result["transaction_id"] == "tx-fixture"
    assert result["events"][0]["state"] == "PRESENT"
    assert result["events"][1]["state"] == "ABSENT"
    assert result["evidence_fabricated"] is False


def test_memory_retrieval_is_validated_and_content_is_not_exposed():
    retrieval = {
        "schema_version": "OBSIDIA_NATIVE_MEMORY_RETRIEVAL_V1",
        "status": "MEMORY_USABLE", "selected_items_count": 1,
        "readonly": True, "memory_authority": False, "memory_write": False,
        "canonical_write": False, "auto_promotion": False, "kernel_mutation": False,
        "x108_mutation": False, "emits_act": False, "emits_verdict": False,
        "allowed_to_decide": False, "allowed_to_act": False,
        "decision_authority": "KX108_ONLY",
        "selected_items": [{"excerpt": "synthetic private text"}],
    }
    result = qualify_native_memory_retrieval(
        retrieval=retrieval,
        source_jurisdiction="jurisdiction:source",
        destination_jurisdiction="jurisdiction:destination",
        purpose_ref="purpose:synthetic-test",
        flow_grant="GRANTED",
        source_obligations="SATISFIED",
        destination_entitlement="entitlement:synthetic",
    )
    assert result["status"] == "CANDIDATE_MEMORY_FLOW"
    assert result["items_exposed"] is False
    assert result["memory_write"] is False
    assert result["hierarchical_fractal_memory_claimed"] is False


def test_memory_boundary_tampering_holds():
    result = qualify_native_memory_retrieval(
        retrieval={"schema_version": "OBSIDIA_NATIVE_MEMORY_RETRIEVAL_V1",
                   "status": "MEMORY_USABLE", "memory_write": True},
        source_jurisdiction="s", destination_jurisdiction="d", purpose_ref="p",
        flow_grant="GRANTED", source_obligations="SATISFIED",
        destination_entitlement="e",
    )
    assert result["status"] == "HOLD"
    assert result["reason"] == "NATIVE_MEMORY_BOUNDARY_INVALID"
