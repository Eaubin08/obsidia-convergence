from __future__ import annotations

import json
from hashlib import sha256

from scripts.obsidia_p1_admin_cli_v1 import main
from scripts.obsidia_constitutional_jurisdiction_v1 import (
    prepare_governance_transition,
    verify_governance_transition_candidate,
)
from scripts.obsidia_doctrine_authority_boundary_v1 import doctrine_candidate_is_admissible
from scripts.obsidia_governed_writer_v1 import _check_doctrine_boundary_if_present


def test_doctrine_hold_never_becomes_a_positive_sigma_input():
    assert doctrine_candidate_is_admissible({
        "verdict": "DOCTRINE_ADMISSIBLE_PENDING_KX108",
        "reason": "BOUNDARY_CHECKS_PASSED",
    }) is True
    assert doctrine_candidate_is_admissible({"verdict": "HOLD", "reason": "PROOF_MISSING"}) is False
    assert doctrine_candidate_is_admissible({"verdict": "BLOCK", "reason": "FORBIDDEN"}) is False
    # Caller supplied fields cannot turn a HOLD into a positive boundary result.
    assert doctrine_candidate_is_admissible({
        "verdict": "HOLD", "reason": "BOUNDARY_CHECKS_PASSED", "authorized": True,
    }) is False


def test_writer_execution_entrypoint_requires_actor_binding_and_ignores_auth_claim():
    assert _check_doctrine_boundary_if_present({"requester_id": "requester:1"}, 100) == (
        "DOCTRINE_ACTOR_ROLE_REQUIRED"
    )
    assert _check_doctrine_boundary_if_present({
        "requester_id": "requester:1", "actor_id": "actor:other", "actor_role": "EXTERNAL_USER",
    }, 100) == "DOCTRINE_ACTOR_REQUESTER_BINDING_REQUIRED"
    # Caller assertion cannot turn a founder's identity into verified evidence.
    founder = {"requester_id": "founder:1", "actor_id": "founder:1", "actor_role": "FOUNDER",
               "independently_authenticated": True}
    assert "FOUNDER" in str(_check_doctrine_boundary_if_present(founder, 100))


def test_governance_transition_is_version_bound_and_never_activated():
    source_state = {"subject_ref": "constitution:obsidia:v03",
                    "version_ref": "version:constitution:current", "state": {"closure": "candidate"}}
    source_sha = sha256(json.dumps(source_state, sort_keys=True, separators=(",", ":"),
                              ensure_ascii=False, allow_nan=False).encode()).hexdigest()
    target_state = {"subject_ref": "constitution:obsidia:v03",
                    "version_ref": "version:closure:candidate",
                    "predecessor_state_sha256": source_sha,
                    "effect_refs": ["effect:closure:candidate"],
                    "state": {"closure": "prepared"}}
    prepared = prepare_governance_transition(
        transition_ref="transition:closure:15",
        kind="CLOSURE_REVIEW",
        subject_ref="constitution:obsidia:v03",
        source_version_ref="version:constitution:current",
        target_version_ref="version:closure:candidate",
        jurisdiction_ref="jurisdiction:constituent",
        operation_ref="operation:closure_review",
        authority_request_ref="request:closure:15",
        constitutional_refs=["article:37"],
        evidence_refs=["evidence:matrix:105", "evidence:validation:89-pass"],
        source_state=source_state, target_state=target_state,
        condition_refs=["condition:closure-criteria"],
        effect_refs=["effect:closure:candidate"],
        effective_after_utc="2026-12-10T12:00:00Z",
    )
    assert prepared["status"] == "PREPARED_PENDING_NATIVE_REVIEW"
    assert prepared["transition_activated"] is False
    assert prepared["historical_state_preserved"] is True
    assert len(prepared["transition_sha256"]) == 64

    review = verify_governance_transition_candidate(transition=prepared,
        source_state=source_state, target_state=target_state)
    assert review["status"] == "HOLD"
    assert review["blockers"] == [
        "NATIVE_C875_AUTHORITY_REVIEW_REQUIRED",
        "APPLICABLE_CONTEXTUAL_POLICY_REVIEW_REQUIRED",
    ]
    assert review["activation_performed"] is False
    assert review["execution_authorized"] is False
    assert review["state_continuity_verified"] is True
    assert review["replayable"] is True
    assert len(review["receipt_sha256"]) == 64
    replay = verify_governance_transition_candidate(transition=prepared,
        source_state=source_state, target_state=target_state)
    assert replay["receipt_sha256"] == review["receipt_sha256"]

    interrupted = verify_governance_transition_candidate(transition=prepared,
        source_state=source_state, target_state={**target_state, "state": {"closure": "changed"}})
    assert "SOURCE_TARGET_STATE_CONTINUITY_NOT_VERIFIED" in interrupted["blockers"]
    assert interrupted["activation_performed"] is False

    changed = {**prepared, "target_version_ref": "version:attacker"}
    assert verify_governance_transition_candidate(transition=changed)["reason"] == (
        "GOVERNANCE_TRANSITION_INTEGRITY_FAILURE"
    )


def test_governance_transition_rejects_ambiguous_time_and_unknown_kind():
    base = dict(
        transition_ref="transition:member:1", subject_ref="subject:org:1",
        source_version_ref="version:membership:0", target_version_ref="version:membership:1",
        jurisdiction_ref="jurisdiction:org:1", operation_ref="operation:membership_admission",
        authority_request_ref="request:member:1", constitutional_refs=["article:76"],
        evidence_refs=["evidence:charter:1"],
        source_state={"subject_ref": "subject:org:1", "version_ref": "version:membership:0", "state": {}},
        target_state={"subject_ref": "subject:org:1", "version_ref": "version:membership:1",
                      "predecessor_state_sha256": "0" * 64, "effect_refs": ["effect:member:1"], "state": {}},
        condition_refs=["condition:membership:assent"], effect_refs=["effect:member:1"],
    )
    assert prepare_governance_transition(kind="UNLISTED_RULE", **base)["reason"] == (
        "GOVERNANCE_TRANSITION_KIND_NOT_IN_CONSTITUTIONAL_SCOPE"
    )
    assert prepare_governance_transition(kind="MEMBERSHIP_ADMISSION", **base,
        effective_after_utc="2026-12-10T12:00:00")["reason"] == (
            "GOVERNANCE_TRANSITION_TIME_MUST_BE_AWARE_UTC"
        )


def test_native_cli_prepares_transition_using_existing_constitution_entrypoint(tmp_path):
    source_state = {"subject_ref": "case:appeal:1", "version_ref": "version:decision:1", "state": {}}
    source_sha = sha256(json.dumps(source_state, sort_keys=True, separators=(",", ":"),
                              ensure_ascii=False, allow_nan=False).encode()).hexdigest()
    request = {
        "transition_ref": "transition:appeal:1", "kind": "APPEAL_REFERRAL",
        "subject_ref": "case:appeal:1", "source_version_ref": "version:decision:1",
        "target_version_ref": "version:review:1", "jurisdiction_ref": "jurisdiction:review",
        "operation_ref": "operation:appeal_referral", "authority_request_ref": "request:appeal:1",
        "constitutional_refs": ["article:50"], "evidence_refs": ["evidence:appeal:1"],
        "source_state": source_state,
        "target_state": {"subject_ref": "case:appeal:1", "version_ref": "version:review:1",
                         "predecessor_state_sha256": source_sha, "effect_refs": ["effect:review:1"], "state": {}},
        "condition_refs": ["condition:appeal-competence"], "effect_refs": ["effect:review:1"],
    }
    source, output = tmp_path / "request.json", tmp_path / "transition.json"
    source.write_text(json.dumps(request), encoding="utf-8")
    assert main(["constitution", "evaluate", "--operation", "governance-transition-prepare",
                 "--request", str(source), "--output", str(output)]) == 0
    prepared = json.loads(output.read_text(encoding="utf-8"))
    assert prepared["status"] == "PREPARED_PENDING_NATIVE_REVIEW"
    assert prepared["candidate_only"] is True
    assert prepared["transition_activated"] is False
