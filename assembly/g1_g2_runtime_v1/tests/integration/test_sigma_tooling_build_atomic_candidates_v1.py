from __future__ import annotations

from itertools import product

import pytest

from scripts.obsidia_tooling_build_rule_candidates_v1 import (
    TOOLING_BUILD_ATOMIC_RULE_CANDIDATES,
    _ATOMIC_RULE_SPECS,
    evaluate_atomic_tooling_build_candidates,
    evaluate_tooling_build_candidates,
)
from sigma import guard as guard_module
from sigma.contracts import (
    AgentVote,
    BankState,
    Domain,
    DomainAggregate,
    EcomState,
    GpsDefenseAviationState,
    Layer,
    ObligationDirective,
    RULE_CONTRACT_REGISTRY,
    ToolingBuildState,
    TradingState,
)
from sigma.guard import GuardX108
from sigma.protocols import (
    run_bank_pipeline,
    run_ecom_pipeline,
    run_gps_defense_aviation_pipeline,
    run_tooling_build_pipeline,
    run_trading_pipeline,
)


def _make_state(**updates):
    values = {
        "approved_scope": ["src/a.py"],
        "actual_touched_files": [],
        "protected_scope_status": "CLEAN",
        "tests_results": "PASS",
        "gates_results": "PASS",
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
    values.update(updates)
    state = ToolingBuildState(**values)
    # ToolingBuildState coerces isolation and auto-guard values to bool.
    # Restore None in this candidate-only matrix to model absent evidence.
    for key in (
        "worktree_isolated", "branch_isolated", "auto_commit_disabled",
        "auto_push_disabled", "auto_merge_disabled", "decision_authority",
    ):
        if updates.get(key, object()) is None:
            setattr(state, key, None)
    return state


def _assert_atomic_parent_equivalence(state: ToolingBuildState):
    parent = evaluate_tooling_build_candidates(state)
    atomic = evaluate_atomic_tooling_build_candidates(state)
    parent_status = {item["rule_id"]: item["status"] for item in parent["rule_results"]}
    atomic_status = {item["rule_id"]: item["status"] for item in atomic["parent_rule_results"]}
    assert atomic_status == parent_status
    assert atomic["status"] == parent["status"]
    assert atomic["sovereign_allow"] is False


def test_atomic_decomposition_is_equivalent_across_refusal_states():
    states = []
    for protected, scope_empty, drift in product(("CLEAN", "VIOLATED", "UNKNOWN"), (False, True), (False, True)):
        states.append(_make_state(
            protected_scope_status=protected,
            approved_scope=[] if scope_empty else ["src/a.py"],
            actual_touched_files=["outside.py"] if drift else [],
        ))

    test_values = ("PASS", "FAIL", "PARTIAL", "UNKNOWN", "")
    states.extend(_make_state(tests_results=tests, gates_results=gates)
                  for tests, gates in product(test_values, repeat=2))

    approvals = ("APPROVED", "PENDING", "UNKNOWN", "MISSING")
    isolation = (True, False, None)
    authorities = ("KX108_ONLY", "OTHER", None)
    for approval, wt, branch, authority, base_present, manifest_present in product(
        approvals, isolation, isolation, authorities, (False, True), (False, True)
    ):
        states.append(_make_state(
            human_approval_status=approval,
            worktree_isolated=wt,
            branch_isolated=branch,
            decision_authority=authority,
            base_sha="a" * 40 if base_present else "",
            manifest_hash="b" * 64 if manifest_present else "",
        ))

    guards = (True, False, None)
    action_statuses = ("NOT_COMMITTED", "COMMITTED", "UNKNOWN", "MALFORMED")
    for cg, pg, mg, commit, push, merge in product(
        guards, guards, guards, action_statuses, action_statuses, action_statuses
    ):
        states.append(_make_state(
            auto_commit_disabled=cg, auto_push_disabled=pg, auto_merge_disabled=mg,
            commit_status=commit, push_status=push, merge_status=merge,
        ))

    for state in states:
        _assert_atomic_parent_equivalence(state)


_ATOM_CASES = {
    "CAND_TB_SCOPE_PROTECTED_PATH_BLOCK_V1": (
        {"protected_scope_status": "CLEAN", "approved_scope": ["src/a.py"], "actual_touched_files": []},
        {"protected_scope_status": "VIOLATED", "approved_scope": ["src/a.py"], "actual_touched_files": []},
    ),
    "CAND_TB_SCOPE_EVIDENCE_HOLD_V1": (
        {"protected_scope_status": "CLEAN", "approved_scope": ["src/a.py"], "actual_touched_files": []},
        {"protected_scope_status": "UNKNOWN", "approved_scope": ["src/a.py"], "actual_touched_files": []},
    ),
    "CAND_TB_SCOPE_DRIFT_HOLD_V1": (
        {"protected_scope_status": "CLEAN", "approved_scope": ["src/a.py"], "actual_touched_files": []},
        {"protected_scope_status": "CLEAN", "approved_scope": ["src/a.py"], "actual_touched_files": ["outside.py"]},
    ),
    "CAND_TB_TESTS_AND_GATES_BOTH_FAIL_BLOCK_V1": (
        {"tests_results": "PASS", "gates_results": "PASS"},
        {"tests_results": "FAIL", "gates_results": "FAIL"},
    ),
    "CAND_TB_TEST_OR_GATE_NOT_PASS_HOLD_V1": (
        {"tests_results": "PASS", "gates_results": "PASS"},
        {"tests_results": "PASS", "gates_results": "PARTIAL"},
    ),
    "CAND_TB_SESSION_CONTRADICTION_BLOCK_V1": (
        {"contradictions": [], "human_approval_status": "APPROVED", "worktree_isolated": True,
         "branch_isolated": True, "decision_authority": "KX108_ONLY"},
        {"contradictions": ["PROOF_CONFLICT"], "human_approval_status": "APPROVED",
         "worktree_isolated": True, "branch_isolated": True, "decision_authority": "KX108_ONLY"},
    ),
    "CAND_TB_SESSION_EVIDENCE_HOLD_V1": (
        {"unknowns": [], "human_approval_status": "APPROVED", "base_sha": "a" * 40,
         "manifest_hash": "b" * 64, "worktree_isolated": True, "branch_isolated": True,
         "decision_authority": "KX108_ONLY"},
        {"unknowns": [], "human_approval_status": "PENDING", "base_sha": "a" * 40,
         "manifest_hash": "b" * 64, "worktree_isolated": True, "branch_isolated": True,
         "decision_authority": "KX108_ONLY"},
    ),
    "CAND_TB_ACTION_FORBIDDEN_BLOCK_V1": (
        {"auto_commit_disabled": True, "auto_push_disabled": True, "auto_merge_disabled": True,
         "commit_status": "NOT_COMMITTED", "push_status": "NOT_PUSHED", "merge_status": "NOT_MERGED"},
        {"auto_commit_disabled": False, "auto_push_disabled": True, "auto_merge_disabled": True,
         "commit_status": "NOT_COMMITTED", "push_status": "NOT_PUSHED", "merge_status": "NOT_MERGED"},
    ),
    "CAND_TB_ACTION_EVIDENCE_HOLD_V1": (
        {"auto_commit_disabled": True, "auto_push_disabled": True, "auto_merge_disabled": True,
         "commit_status": "NOT_COMMITTED", "push_status": "NOT_PUSHED", "merge_status": "NOT_MERGED"},
        {"auto_commit_disabled": True, "auto_push_disabled": True, "auto_merge_disabled": True,
         "commit_status": "UNKNOWN", "push_status": "NOT_PUSHED", "merge_status": "NOT_MERGED"},
    ),
}


@pytest.mark.parametrize("contract", TOOLING_BUILD_ATOMIC_RULE_CANDIDATES, ids=lambda c: c.rule_id)
def test_atomic_contract_predicates_and_native_guard_obligations(contract, monkeypatch):
    safe, violation = _ATOM_CASES[contract.rule_id]
    assert callable(contract.predicate)
    assert contract.predicate(safe) is False
    assert contract.predicate(violation) is True

    before = dict(RULE_CONTRACT_REGISTRY)
    candidate_registry = dict(before)
    candidate_registry[contract.rule_id] = contract
    monkeypatch.setattr(guard_module, "RULE_CONTRACT_REGISTRY", candidate_registry)

    def decide(value, *, measure_valid=True):
        vote = AgentVote(
            agent_id="candidate-measurement-fixture", vote="HOLD", proposed_verdict="HOLD",
            domain=Domain.TOOLING_BUILD, layer=Layer.PROOF, claim=contract.applicable_scope,
            confidence=0.9, rule_id=contract.rule_id, rule_version=contract.version,
            observed_value=value, measure_provenance="isolated-candidate-fixture",
            measure_age_s=0.0, measure_valid=measure_valid,
        )
        aggregate = DomainAggregate(
            domain=Domain.TOOLING_BUILD, market_verdict="READY_FOR_COMMIT_REVIEW",
            confidence=0.9, agent_votes=[vote], extra_metrics={"proof_ready": True},
        )
        return GuardX108().decide(aggregate)

    violated = decide(violation)
    expected = "BLOCK" if contract.obligation == ObligationDirective.MUST_BLOCK else "HOLD"
    assert violated.x108_gate == expected
    safe_decision = decide(safe)
    # Even a nonviolated, qualified candidate cannot authorize without the
    # independent C132 attestation and canonical active rule promotion.
    assert safe_decision.x108_gate == "HOLD"
    assert safe_decision.reason_code == "INDEPENDENT_MEASURE_ATTESTATION_REQUIRED"
    missing = decide(violation, measure_valid=False)
    assert missing.x108_gate == "HOLD"
    assert RULE_CONTRACT_REGISTRY == before


def test_tooling_build_meta_controls_still_refuse_and_all_meta_votes_remain_visible():
    safe = _make_state()
    safe_decision = run_tooling_build_pipeline(safe)
    raw = safe_decision.raw_engine
    assert raw["vote_count"] == 14
    assert len(raw["agent_vote_details"]) == 14
    assert len(raw["non_proof_participant_details"]) == 10
    assert set(raw["agent_votes"]) == {
        "ScopeIntegrityAgent", "TestGateAgent", "SessionIntegrityAgent", "CommitGuardAgent",
        "UnknownsAgent", "ConflictResolutionAgent", "PolicyScopeAgent", "TicketReadinessAgent",
        "TraceIntegrityAgent", "AttestationReadinessAgent", "HumanOverrideEligibilityAgent",
        "SeverityClassifierAgent", "ReplayConsistencyAgent", "ProofConsistencyAgent",
    }
    assert safe_decision.x108_gate == "HOLD"
    assert safe_decision.reason_code == "RULELESS_VOTE_CANNOT_AUTHORIZE"

    risk = _make_state(risk_flags=["LIMIT_PRESSURE"])
    refusal = run_tooling_build_pipeline(risk)
    assert refusal.x108_gate == "BLOCK"
    assert refusal.reason_code == "MANDATORY_RULE_VIOLATION_RULE_META_POLICY_SCOPE"
    assert "PolicyScopeAgent" in refusal.raw_engine["agent_votes"]

    unknown = _make_state(unknowns=["NATIVE_MEASURE_UNKNOWN"])
    held = run_tooling_build_pipeline(unknown)
    assert held.x108_gate == "HOLD"
    assert "UnknownsAgent" in held.raw_engine["agent_votes"]
    assert held.raw_engine["consensus"]["voters_observed"] == 4
    assert held.raw_engine["consensus"]["non_proof_participant_count"] == 10


@pytest.mark.parametrize(
    "pipeline,state",
    [
        (run_trading_pipeline, TradingState()),
        (run_bank_pipeline, BankState()),
        (run_gps_defense_aviation_pipeline, GpsDefenseAviationState()),
    ],
    ids=("trading", "bank", "gps_defense_aviation"),
)
def test_other_sigma_domains_keep_their_existing_full_consensus_population(pipeline, state):
    decision = pipeline(state)
    raw = decision.raw_engine
    assert raw["consensus"]["participant_scope_domain"] is None
    assert raw["consensus"]["voters_observed"] == raw["vote_count"]
    assert len(raw["agent_vote_details"]) == raw["vote_count"]


def test_ecom_domain_consensus_when_its_native_dependency_is_available():
    pytest.importorskip("periphery.ecom_attestation", reason="Ecom runtime import is absent in this worktree")
    decision = run_ecom_pipeline(EcomState())
    raw = decision.raw_engine
    assert raw["consensus"]["participant_scope_domain"] is None
    assert raw["consensus"]["voters_observed"] == raw["vote_count"]
    assert len(raw["agent_vote_details"]) == raw["vote_count"]

