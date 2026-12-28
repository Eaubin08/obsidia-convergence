from __future__ import annotations

import importlib.util
from pathlib import Path
from scripts.obsidia_kx108_pre_execution_evidence_adapter_v0 import (
    _sigma_measurement_binding,
    _verify_sigma_measurement_pre_context,
)
from scripts.obsidia_kx108_decision_store import (
    _PRE_BINDING_CONTEXT_FIELDS,
    run_and_persist_kx108_pre_execution_decision,
)


def test_sigma_measurement_digest_is_bound_to_exact_transaction_and_payload():
    expected = {
        "proposal_id": "proposal-candidate",
        "batch_execution_id": "batch-candidate",
        "proposal_hash": "a" * 64,
        "candidate_patch_hash": "b" * 64,
        "scope_hash": "c" * 64,
    }
    measurement = {
        **expected,
        "rule_id": "CAND_TB_SCOPE_INTEGRITY_V1",
        "rule_version": "1.0.0",
        "observed_value": {"scope": "UNKNOWN"},
        "integrity_sha256": "d" * 64,
        "independent_attestation": None,
    }
    digest, error, details = _sigma_measurement_binding([measurement], expected)
    assert error is None
    assert len(digest) == 64
    assert details["measurement_count"] == 1

    changed = {**measurement, "observed_value": {"scope": "DIFFERENT"}}
    changed_digest, changed_error, _ = _sigma_measurement_binding([changed], expected)
    assert changed_error is None
    assert changed_digest != digest

    mismatch = dict(expected, batch_execution_id="other-batch")
    rejected, error, _ = _sigma_measurement_binding([measurement], mismatch)
    assert rejected is None
    assert error == "SIGMA_MEASUREMENT_TRANSACTION_BINDING_MISMATCH"


def test_c132_measurement_challenge_must_match_current_pre_eah_and_context():
    from scripts.obsidia_sigma_rule_measurements_v1 import _sha256, scope_fingerprint

    scope = ["src/target.py"]
    challenge = {
        "schema": "P1_SIGMA_C132_MEASUREMENT_CHALLENGE_V1",
        "batch_execution_id": "batch-current",
        "scope_hash": scope_fingerprint(scope),
        "execution_authority_hash": "a" * 64,
        "pre_context_id": "pre-current",
        "pre_context_record_hash": "b" * 64,
    }
    challenge["challenge_sha256"] = _sha256(challenge)
    measurement = {
        "batch_execution_id": "batch-current",
        "scope_hash": scope_fingerprint(scope),
        "independent_attestation": {"challenge": challenge},
    }
    common = {
        "batch_execution_id": "batch-current",
        "execution_authority_hash": "a" * 64,
        "pre_context_id": "pre-current",
        "pre_context_record_hash": "b" * 64,
        "approved_scope": scope,
    }
    assert _verify_sigma_measurement_pre_context([measurement], **common) is None

    stale = dict(measurement)
    stale_challenge = {**challenge, "execution_authority_hash": "c" * 64}
    stale_challenge["challenge_sha256"] = _sha256(
        {k: v for k, v in stale_challenge.items() if k != "challenge_sha256"})
    stale["independent_attestation"] = {"challenge": stale_challenge}
    assert _verify_sigma_measurement_pre_context([stale], **common) == (
        "SIGMA_C132_CHALLENGE_PRE_CONTEXT_BINDING_MISMATCH")

    wrong_pre = dict(measurement)
    wrong_challenge = {**challenge, "pre_context_record_hash": "d" * 64}
    wrong_challenge["challenge_sha256"] = _sha256(
        {k: v for k, v in wrong_challenge.items() if k != "challenge_sha256"})
    wrong_pre["independent_attestation"] = {"challenge": wrong_challenge}
    assert _verify_sigma_measurement_pre_context([wrong_pre], **common) == (
        "SIGMA_C132_CHALLENGE_PRE_CONTEXT_BINDING_MISMATCH")

    wrong_scope = dict(measurement, scope_hash="e" * 64)
    assert _verify_sigma_measurement_pre_context([wrong_scope], **common) == (
        "SIGMA_MEASUREMENT_CURRENT_PRE_BINDING_MISMATCH")


def test_missing_approval_is_refused_before_kernel_and_creates_no_decision(tmp_path):
    binding = {field: "bound-candidate-value" for field in _PRE_BINDING_CONTEXT_FIELDS}
    binding["approval_id"] = None
    result = run_and_persist_kx108_pre_execution_decision(
        {}, binding, store_dir=tmp_path,
    )
    assert result["status"] == "REJECTED"
    assert result["classification"] == "REFUSED_BEFORE_KERNEL"
    assert result["reason"] == "PRE_BINDING_CONTEXT_FIELD_MISSING:approval_id"
    assert result["kx108_kernel_call_count"] == 0
    assert result["native_authenticated_verdict"] is False
    assert result["decision_record_persisted"] is False
    assert list(tmp_path.iterdir()) == []


def test_missing_authority_cannot_mutate_isolated_writer_fixture_or_reach_post(tmp_path):
    fixture_path = Path(__file__).resolve().parents[1] / "cli" / "test_governed_content_apply_c2_v0.py"
    spec = importlib.util.spec_from_file_location("r06_apply_fixture", fixture_path)
    fixture = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fixture)

    world = fixture._make_repo(tmp_path)
    bridge = fixture.BRIDGE.build_child_execution_from_obsidure_proposal(
        proposal_id=world["proposal_id"], session_id="sess-c2",
        base_sha="a" * 40, worktree=str(world["repo"]),
        approved_scope=[fixture._TARGET_REL], proposals_dir=world["proposals_dir"],
        repo_root=world["repo"],
    )
    assert bridge.get("status") == fixture.BRIDGE.STATUS_READY, bridge
    child = bridge["child"]
    stores = {name: tmp_path / name for name in
              ("execution", "context", "decision", "post", "tests", "sealed", "rollback")}
    contract = fixture._contract(child)
    context = fixture._pre_ctx(child, world["repo"])
    envelope = fixture._envelope(child, context, contract)
    fixture._store_ctx(context, stores["context"])
    fixture._store_env(envelope, stores["execution"])
    target = world["repo"] / fixture._TARGET_REL
    before = target.read_bytes()

    result = fixture.GA.run_governed_content_apply(
        envelope["batch_execution_id"], child["child_execution_id"], "approval-not-present",
        "pre-record-not-present", execution_dir=stores["execution"],
        pre_execution_context_dir=stores["context"], kx108_decision_dir=stores["decision"],
        post_decision_store_dir=stores["post"], test_contract_results_dir=stores["tests"],
        sealed_receipt_dir=stores["sealed"], sealed_rollback_evidence_dir=stores["sealed"],
        rollback_result_dir=stores["rollback"], repo_root=world["repo"],
    )
    assert result["status"] == "GOVERNED_REMEDIATION_APPLY_REJECTED_NO_MUTATION"
    assert result["reason"].startswith("PREFLIGHT_HOLD:HUMAN_APPROVAL_NOT_FOUND")
    assert target.read_bytes() == before
    assert result.get("target_mutated") is not True

    post = fixture.DS.run_and_persist_kx108_post_execution_decision(
        {}, {
            "batch_execution_id": envelope["batch_execution_id"],
            "child_execution_id": child["child_execution_id"],
            "execution_authority_hash": envelope["execution_authority_hash"],
            "approval_id": "approval-not-present",
            "test_contract_hash": envelope["test_contract_hash"],
            "test_result_id": "NOT_REACHED_FIXTURE_ONLY",
            "test_result_record_hash": "d" * 64,
            "kx108_input_translation_hash": "e" * 64,
        }, "pre-record-not-present", execution_dir=stores["execution"],
        pre_decision_store_dir=stores["decision"], post_decision_store_dir=stores["post"],
    )
    assert post["status"] == "REJECTED"
    assert post["reason"] == "KX108_PRE_DECISION_NOT_FOUND"
    assert post["kx108_kernel_call_count"] == 0
    assert target.read_bytes() == before
