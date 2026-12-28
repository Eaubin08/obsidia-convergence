from __future__ import annotations

from datetime import datetime, timezone
import hashlib
from pathlib import Path

from scripts.obsidia_sigma_rule_measurements_v1 import (
    build_candidate_rule_measurements,
    scope_fingerprint,
)
from sigma.contracts import RULE_CONTRACT_REGISTRY, DomainAggregate
from sigma.guard import GuardX108


def _measurements(tmp_path):
    producer_source = Path(__file__).resolve()
    provenance = {
        "source": str(producer_source),
        "sha256": hashlib.sha256(producer_source.read_bytes()).hexdigest(),
        "status": "OBSERVED_SOURCE_BYTES",
    }
    scope = ["src/target.py"]
    safe_value = {
        "protected_scope_status": "CLEAN",
        "approved_scope": scope,
        "actual_touched_files": scope,
        "tests_results": "PASS",
        "gates_results": "PASS",
        "contradictions": [],
        "unknowns": [],
        "human_approval_status": "APPROVED",
        "base_sha": "a" * 40,
        "manifest_hash": "b" * 64,
        "worktree_isolated": True,
        "branch_isolated": True,
        "decision_authority": "KX108_ONLY",
        "auto_commit_disabled": True,
        "auto_push_disabled": True,
        "auto_merge_disabled": True,
        "commit_status": "NOT_COMMITTED",
        "push_status": "NOT_PUSHED",
        "merge_status": "NOT_MERGED",
    }
    values = {c.rule_id: safe_value for c in __import__(
        "scripts.obsidia_tooling_build_rule_candidates_v1", fromlist=["TOOLING_BUILD_ATOMIC_RULE_CANDIDATES"]
    ).TOOLING_BUILD_ATOMIC_RULE_CANDIDATES}
    bindings = {
        "proposal_id": "rp-test",
        "batch_execution_id": "batch-test",
        "proposal_hash": "c" * 64,
        "candidate_patch_hash": "d" * 64,
        "scope_hash": scope_fingerprint(scope),
    }
    full_provenance = {
        **provenance,
        "input_evidence_refs": [{"evidence_id": "test-fixture", "source": str(producer_source),
                                 "sha256": provenance["sha256"]}],
        "proposal_binding": {**bindings, "proposed_touched_files": scope},
    }
    provenances = {rule_id: full_provenance for rule_id in values}
    items = build_candidate_rule_measurements(
        observed_value_by_rule=values,
        provenance_by_rule=provenances,
        proposal_id=bindings["proposal_id"],
        batch_execution_id=bindings["batch_execution_id"],
        proposal_hash=bindings["proposal_hash"],
        candidate_patch_hash=bindings["candidate_patch_hash"],
        scope_hash=bindings["scope_hash"],
        measured_at=datetime.now(timezone.utc).isoformat(),
    )
    return items, bindings


def test_guard_candidate_measurement_channel_is_separate_and_fail_closed(tmp_path):
    original_registry_ids = set(RULE_CONTRACT_REGISTRY)
    aggregate = DomainAggregate(domain="tooling_build", agent_votes=[])
    items, bindings = _measurements(tmp_path)
    held = GuardX108.validate_candidate_rule_measurements(items, expected_bindings=bindings)
    assert held["status"] == "HOLD"
    assert all(r.get("reason") == "INDEPENDENT_ATTESTATION_UNAVAILABLE" for r in held["results"])
    assert held["measurement_count"] == held["required_measurement_count"] == 9
    assert held["agent_votes_mutated"] is False
    assert held["kx108_decision_emitted"] is False
    assert aggregate.agent_votes == []
    assert set(RULE_CONTRACT_REGISTRY) == original_registry_ids


def test_guard_candidate_measurements_reject_substitution_stale_and_missing():
    items, bindings = _measurements(Path("."))
    # This injected callback returns only a boolean; it is not an authenticated
    # independence or rollback proof and must remain HOLD, including in tests.
    verifier = lambda _measurement, attestation: attestation == {"test_only": True}
    signed = [item.__class__(**{**item.__dict__, "independent_attestation": {"test_only": True}}).with_integrity()
              for item in items]
    ready = GuardX108.validate_candidate_rule_measurements(
        signed, expected_bindings=bindings, attestation_verifier=verifier,
    )
    assert ready["status"] == "HOLD"
    assert all(row["reason"] == "INDEPENDENT_ATTESTATION_INVALID"
               for row in ready["results"])
    assert ready["sovereign_allow"] is False

    substituted = dict(bindings, proposal_id="different-proposal")
    refused = GuardX108.validate_candidate_rule_measurements(
        signed, expected_bindings=substituted, attestation_verifier=verifier,
    )
    assert refused["status"] == "HOLD"
    assert any("BINDING_MISMATCH" in row.get("reason", "") for row in refused["results"])

    partial = GuardX108.validate_candidate_rule_measurements(
        signed[:-1], expected_bindings=bindings, attestation_verifier=verifier,
    )
    assert partial["status"] == "HOLD"
    assert len(partial["missing_rule_ids"]) == 1

    stale = [item.__class__(**{
        **item.__dict__, "measured_at": "2020-01-01T00:00:00+00:00",
        "independent_attestation": {"test_only": True}, "integrity_sha256": "",
    }).with_integrity() for item in signed]
    stale_result = GuardX108.validate_candidate_rule_measurements(
        stale, expected_bindings=bindings, attestation_verifier=verifier,
    )
    assert stale_result["status"] == "HOLD"
    assert all(r.get("reason") == "MEASUREMENT_STALE_OR_FUTURE" for r in stale_result["results"])

    duplicate_result = GuardX108.validate_candidate_rule_measurements(
        signed + [signed[0]], expected_bindings=bindings, attestation_verifier=verifier,
    )
    assert duplicate_result["status"] == "HOLD"
    assert any(r.get("reason") == "DUPLICATE_RULE_MEASUREMENT" for r in duplicate_result["results"])


def test_observed_false_action_state_is_not_treated_as_disabled_protection():
    items, bindings = _measurements(Path("."))
    action_item = next(x for x in items if x.rule_id == "CAND_TB_ACTION_EVIDENCE_HOLD_V1")
    assert action_item.observed_value["auto_commit_disabled"] is True
    # Real collectors intentionally use None when no native configuration
    # producer exists; a no-action observation is not the guard value.
    from dataclasses import replace
    unknown_value = dict(action_item.observed_value)
    unknown_value["auto_commit_disabled"] = None
    unknown_item = replace(action_item, observed_value=unknown_value, integrity_sha256="").with_integrity()
    verdict = GuardX108.validate_candidate_rule_measurements(
        [unknown_item], expected_bindings=bindings,
    )
    assert verdict["status"] == "HOLD"
    assert verdict["results"][0]["reason"] == "INDEPENDENT_ATTESTATION_UNAVAILABLE"


def test_native_tooling_pipeline_carries_measurements_outside_four_vote_ballot():
    from sigma.contracts import ToolingBuildState
    from sigma.protocols import run_tooling_build_pipeline

    items, bindings = _measurements(Path("."))
    state = ToolingBuildState(
        approved_scope=["src/target.py"], protected_scope_status="CLEAN",
        tests_results="PASS", gates_results="PASS", human_approval_status="APPROVED",
        base_sha="a" * 40, manifest_hash="b" * 64, diff_hash="c" * 64,
        worktree_isolated=True, branch_isolated=True, obsidure_status="CLEAN",
        decision_authority="KX108_ONLY", commit_status="NOT_COMMITTED",
        push_status="NOT_PUSHED", merge_status="NOT_MERGED",
    )
    decision = run_tooling_build_pipeline(
        state, rule_measurements=items, expected_measurement_bindings=bindings,
    )
    raw = decision.raw_engine
    channel = raw["rule_measurement_channel"]
    assert raw["vote_count"] == 14
    assert raw["consensus"]["voters_expected"] == raw["consensus"]["voters_observed"] == 4
    assert len(raw["non_proof_participant_details"]) == 10
    assert channel["measurement_count"] == 9
    assert channel["separate_from_agent_votes"] is True
    assert channel["changes_aggregate4_denominator"] is False
    assert channel["status"] == "HOLD"
    assert all(row["reason"] == "INDEPENDENT_ATTESTATION_UNAVAILABLE"
               for row in channel["validation"]["results"])
    assert decision.reason_code == "RULELESS_VOTE_CANNOT_AUTHORIZE"
    assert getattr(decision, "ticket_required", False) is False


def test_c132_challenge_is_context_bound_and_unsigned_bundle_fails_closed(tmp_path):
    import json
    from scripts.obsidia_sigma_rule_measurements_v1 import (
        prepare_c132_measurement_challenge, verify_c132_measurement_attestation,
    )

    measurements, _bindings = _measurements(tmp_path)
    measurement = measurements[0]
    challenge = prepare_c132_measurement_challenge(
        measurement, execution_authority_hash="e" * 64,
        pre_context_id="ctx-candidate", pre_context_record_hash="f" * 64,
    )
    assert challenge["status"] == "UNSIGNED_AWAITING_INDEPENDENT_C132_ATTESTATION"
    assert challenge["attestation_created"] is False
    assert challenge["identity_created"] is False
    assert challenge["registry_mutated"] is False
    assert challenge["measurement_sha256"]
    assert challenge["pre_context_record_hash"] == "f" * 64

    result = verify_c132_measurement_attestation(
        measurement, challenge=challenge, bundle={},
    )
    assert result["verified"] is False
    assert result["independent_attestation"] is False
    assert result["reason"] == "C132_SIGNATURE_OR_BINDING_INVALID"
