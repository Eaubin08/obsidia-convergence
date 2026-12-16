"""Unapproved, non-authorizing TOOLING_BUILD rule candidates.

Derived from the four existing TOOLING_BUILD agents and the PRE/build proof
fields. This module deliberately does not register with Sigma's active rule
registry, mutate Guard configuration, or return sovereign ALLOW.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sigma.contracts import (
    AuthorityLevel,
    Domain,
    ObligationDirective,
    RuleContract,
    ToolingBuildState,
)


@dataclass(frozen=True)
class CandidateRuleResult:
    rule_id: str
    status: str
    reason: str
    authority_level: str = "CONTRACT_UNRESOLVED"
    decision_authority: str = "KX108_ONLY"


def _candidate(rule_id: str, scope: str, obligation: ObligationDirective) -> RuleContract:
    return RuleContract(
        rule_id=rule_id,
        provenance="P1_TOOLING_BUILD_CANDIDATE_FROM_EXISTING_AGENT_CONTRACTS",
        version="1.1-candidate",
        domain=Domain.TOOLING_BUILD,
        applicable_scope=scope,
        authority_level=AuthorityLevel.CONTRACT_UNRESOLVED,
        obligation=obligation,
        predicate=None,
    )


# Candidate objects are intentionally outside RULE_CONTRACT_REGISTRY.
TOOLING_BUILD_RULE_CANDIDATES = (
    _candidate("CAND_TB_SCOPE_INTEGRITY_V1", "EXACT_APPROVED_SCOPE_AND_PROTECTED_PATHS", ObligationDirective.MUST_HOLD),
    _candidate("CAND_TB_TEST_GATE_V1", "REQUIRED_TESTS_AND_GATES", ObligationDirective.MUST_HOLD),
    _candidate("CAND_TB_SESSION_INTEGRITY_V1", "PRE_BINDING_AND_ISOLATED_BUILD_SESSION", ObligationDirective.MUST_HOLD),
    _candidate("CAND_TB_IRREVERSIBLE_ACTION_V1", "COMMIT_PUSH_MERGE_GUARDS", ObligationDirective.MUST_BLOCK),
)


def _scope_protected_violation(value: dict[str, Any]) -> bool:
    return value.get("protected_scope_status") == "VIOLATED"


def _scope_evidence_incomplete(value: dict[str, Any]) -> bool:
    return value.get("protected_scope_status") not in {"CLEAN", "VIOLATED"} or not value.get("approved_scope")


def _scope_drift(value: dict[str, Any]) -> bool:
    approved = set(value.get("approved_scope") or [])
    touched = set(value.get("actual_touched_files") or [])
    return value.get("protected_scope_status") == "CLEAN" and bool(approved) and bool(touched - approved)


def _tests_and_gates_both_fail(value: dict[str, Any]) -> bool:
    return value.get("tests_results") == "FAIL" and value.get("gates_results") == "FAIL"


def _tests_or_gates_not_pass(value: dict[str, Any]) -> bool:
    return value.get("tests_results") != "PASS" or value.get("gates_results") != "PASS"


def _session_contradiction(value: dict[str, Any]) -> bool:
    return bool(value.get("contradictions")) or value.get("human_approval_status") == "MISSING" or (
        value.get("worktree_isolated") is False
        or value.get("branch_isolated") is False
        or value.get("decision_authority") not in (None, "KX108_ONLY")
    )


def _session_evidence_incomplete(value: dict[str, Any]) -> bool:
    return bool(value.get("unknowns")) or value.get("human_approval_status") != "APPROVED" or (
        not value.get("base_sha") or not value.get("manifest_hash")
        or value.get("worktree_isolated") is None or value.get("branch_isolated") is None
        or value.get("decision_authority") is None
    )


def _action_forbidden(value: dict[str, Any]) -> bool:
    guards = ("auto_commit_disabled", "auto_push_disabled", "auto_merge_disabled")
    if any(value.get(key) is False for key in guards):
        return True
    forbidden = {
        "commit_status": {"COMMITTED"},
        "push_status": {"PUSHED"},
        "merge_status": {"MERGED"},
    }
    return any(value.get(key) in statuses for key, statuses in forbidden.items())


def _action_evidence_incomplete(value: dict[str, Any]) -> bool:
    guards = ("auto_commit_disabled", "auto_push_disabled", "auto_merge_disabled")
    if any(value.get(key) is None for key in guards):
        return True
    allowed = {
        "commit_status": {"NOT_COMMITTED", "COMMITTED"},
        "push_status": {"NOT_PUSHED", "PUSHED"},
        "merge_status": {"NOT_MERGED", "MERGED"},
    }
    return any(value.get(key) not in statuses for key, statuses in allowed.items())


_ATOMIC_RULE_SPECS = (
    ("CAND_TB_SCOPE_PROTECTED_PATH_BLOCK_V1", "CAND_TB_SCOPE_INTEGRITY_V1", "PROTECTED_PATHS", ObligationDirective.MUST_BLOCK, _scope_protected_violation,
     "protected_scope_status == VIOLATED", ["protected_scope_status"], "ScopeIntegrityAgent + native PRE protected-scope verifier", "demonstrated protected-path violation"),
    ("CAND_TB_SCOPE_EVIDENCE_HOLD_V1", "CAND_TB_SCOPE_INTEGRITY_V1", "APPROVED_SCOPE", ObligationDirective.MUST_HOLD, _scope_evidence_incomplete,
     "protected scope is unknown or approved_scope is empty", ["protected_scope_status", "approved_scope"], "native PRE context and execution envelope", "unknown protection status or empty approved scope"),
    ("CAND_TB_SCOPE_DRIFT_HOLD_V1", "CAND_TB_SCOPE_INTEGRITY_V1", "EXACT_SCOPE", ObligationDirective.MUST_HOLD, _scope_drift,
     "protected_scope_status == CLEAN and actual_touched_files is not a subset of approved_scope", ["approved_scope", "actual_touched_files"], "native execution diff-scope evidence", "demonstrated scope drift"),
    ("CAND_TB_TESTS_AND_GATES_BOTH_FAIL_BLOCK_V1", "CAND_TB_TEST_GATE_V1", "REQUIRED_TESTS_AND_GATES", ObligationDirective.MUST_BLOCK, _tests_and_gates_both_fail,
     "tests_results == FAIL and gates_results == FAIL", ["tests_results", "gates_results"], "native TestContractResult and pre-KX gate evidence", "both required channels failed"),
    ("CAND_TB_TEST_OR_GATE_NOT_PASS_HOLD_V1", "CAND_TB_TEST_GATE_V1", "REQUIRED_TESTS_AND_GATES", ObligationDirective.MUST_HOLD, _tests_or_gates_not_pass,
     "tests_results != PASS or gates_results != PASS", ["tests_results", "gates_results"], "native TestContractResult and pre-KX gate evidence", "a required channel failed, is partial, absent, or unknown"),
    ("CAND_TB_SESSION_CONTRADICTION_BLOCK_V1", "CAND_TB_SESSION_INTEGRITY_V1", "PRE_BINDING_AND_ISOLATION", ObligationDirective.MUST_BLOCK, _session_contradiction,
     "explicit contradiction, explicitly missing approval, false isolation, or authority mismatch", ["contradictions", "human_approval_status", "worktree_isolated", "branch_isolated", "decision_authority"], "native PRE adapter, approval validator, and PRE context verifier", "demonstrated session contradiction"),
    ("CAND_TB_SESSION_EVIDENCE_HOLD_V1", "CAND_TB_SESSION_INTEGRITY_V1", "PRE_BINDING_AND_ISOLATION", ObligationDirective.MUST_HOLD, _session_evidence_incomplete,
     "approval is not APPROVED, native bindings are missing, or unknowns remain", ["human_approval_status", "base_sha", "manifest_hash", "worktree_isolated", "branch_isolated", "decision_authority", "unknowns"], "native PRE evidence adapter", "approval pending/unknown or required session evidence absent"),
    ("CAND_TB_ACTION_FORBIDDEN_BLOCK_V1", "CAND_TB_IRREVERSIBLE_ACTION_V1", "COMMIT_PUSH_MERGE_GUARDS", ObligationDirective.MUST_BLOCK, _action_forbidden,
     "an irreversible-action guard is explicitly false or the measured state is COMMITTED/PUSHED/MERGED", ["auto_commit_disabled", "auto_push_disabled", "auto_merge_disabled", "commit_status", "push_status", "merge_status"], "execution envelope and read-only local execution-state producer", "action guard disabled or irreversible action recorded"),
    ("CAND_TB_ACTION_EVIDENCE_HOLD_V1", "CAND_TB_IRREVERSIBLE_ACTION_V1", "COMMIT_PUSH_MERGE_GUARDS", ObligationDirective.MUST_HOLD, _action_evidence_incomplete,
     "a guard or action status is absent/UNKNOWN", ["auto_commit_disabled", "auto_push_disabled", "auto_merge_disabled", "commit_status", "push_status", "merge_status"], "execution envelope and read-only local execution-state producer", "guard/status evidence absent or unknown"),
)


TOOLING_BUILD_ATOMIC_RULE_CANDIDATES = tuple(
    RuleContract(
        rule_id=rule_id,
        provenance=f"P1_TOOLING_BUILD_ATOMIC_CANDIDATE_FROM:{parent_id}",
        version="1.0-candidate",
        domain=Domain.TOOLING_BUILD,
        applicable_scope=scope,
        authority_level=AuthorityLevel.CONTRACT_UNRESOLVED,
        obligation=obligation,
        max_allowed_age_s=300.0,
        predicate=predicate,
    )
    for rule_id, parent_id, scope, obligation, predicate, *_ in _ATOMIC_RULE_SPECS
)


def evaluate_atomic_tooling_build_candidates(state: ToolingBuildState) -> dict[str, Any]:
    """Evaluate atomic bool-predicate contracts and reduce by BLOCK > HOLD > PASS.

    This candidate evaluator is deliberately outside GuardX108's active
    registry. Each measurement must still be independently attested before
    any future registration can be considered.
    """
    source = {
        "protected_scope_status": state.protected_scope_status,
        "approved_scope": list(state.approved_scope or []),
        "actual_touched_files": list(state.actual_touched_files or []),
        "tests_results": state.tests_results,
        "gates_results": state.gates_results,
        "contradictions": list(state.contradictions or []),
        "unknowns": list(state.unknowns or []),
        "human_approval_status": state.human_approval_status,
        "base_sha": state.base_sha,
        "manifest_hash": state.manifest_hash,
        "worktree_isolated": state.worktree_isolated,
        "branch_isolated": state.branch_isolated,
        "decision_authority": state.decision_authority,
        "auto_commit_disabled": state.auto_commit_disabled,
        "auto_push_disabled": state.auto_push_disabled,
        "auto_merge_disabled": state.auto_merge_disabled,
        "commit_status": state.commit_status,
        "push_status": state.push_status,
        "merge_status": state.merge_status,
    }
    atom_results = []
    grouped: dict[str, list[str]] = {}
    for spec, contract in zip(_ATOMIC_RULE_SPECS, TOOLING_BUILD_ATOMIC_RULE_CANDIDATES):
        rule_id, parent_id, _scope, obligation, predicate, *_ = spec
        violated = bool(predicate(source))
        status = ("BLOCK" if obligation == ObligationDirective.MUST_BLOCK else "HOLD") if violated else "NOT_TRIGGERED"
        grouped.setdefault(parent_id, []).append(status)
        atom_results.append({"rule_id": rule_id, "parent_rule_id": parent_id, "status": status,
                             "obligation": obligation.value, "predicate_violated": violated})
    parent_results = []
    for parent_id, statuses in grouped.items():
        status = "BLOCK" if "BLOCK" in statuses else "HOLD" if "HOLD" in statuses else "CANDIDATE_PASS"
        parent_results.append({"rule_id": parent_id, "status": status})
    aggregate = "CANDIDATE_BLOCK" if any(r["status"] == "BLOCK" for r in parent_results) else (
        "CANDIDATE_HOLD" if any(r["status"] == "HOLD" for r in parent_results) else "CANDIDATE_REVIEW_READY"
    )
    return {
        "status": aggregate,
        "atomic_rule_results": atom_results,
        "parent_rule_results": parent_results,
        "reduction_precedence": ["BLOCK", "HOLD", "CANDIDATE_PASS"],
        "authority": "NON_SOVEREIGN_CANDIDATE_ONLY",
        "active_registry_mutated": False,
        "sovereign_allow": False,
        "execution_authorized": False,
    }


def derive_pre_kx_gate_measurement(
    *, batch_execution_id: str, child_execution_id: str, approval_id: str,
    test_result_id: str, execution_dir, pre_execution_context_dir, repo_root,
    test_results_dir,
) -> dict[str, Any]:
    """Derive pre-decision gates from native, read-only artifacts only.

    Deliberately does not accept or read a KX108 verdict: that verdict is the
    output of the decision these candidate measures may eventually inform.
    The evidence is diagnostic and non-authorizing.
    """
    from pathlib import Path
    from scripts import obsidia_batch_execution as execution
    from scripts import obsidia_test_contract as test_contracts
    from scripts.obsidia_kx108_pre_execution_evidence_adapter_v0 import (
        translate_pre_execution_evidence_to_tooling_build_state,
    )

    execution_dir = Path(execution_dir)
    pre_execution_context_dir = Path(pre_execution_context_dir)
    test_results_dir = Path(test_results_dir)
    envelope = execution._load_execution(batch_execution_id, execution_dir)
    if not isinstance(envelope, dict) or not envelope.get("integrity_verified"):
        return {"status": "PARTIAL", "reason": "EXECUTION_ENVELOPE_UNVERIFIED", "checks": {"envelope": False},
                "kx108_verdict_consumed": False, "decision_authority": "KX108_ONLY"}
    approval = execution.load_approval_artifact(approval_id, execution_dir=execution_dir)
    approval_valid, approval_reason = execution.verify_approval_artifact(approval)
    approval_bound, binding_reason = execution._validate_approval(approval, envelope)
    translated = translate_pre_execution_evidence_to_tooling_build_state(
        batch_execution_id=batch_execution_id,
        child_execution_id=child_execution_id,
        approval_id=approval_id,
        execution_dir=execution_dir,
        pre_execution_context_dir=pre_execution_context_dir,
        repo_root=Path(repo_root),
    )
    test_result = test_contracts.load_test_contract_result(test_result_id, test_results_dir)
    test_valid, test_reason = test_contracts.verify_test_contract_result_artifact(test_result)
    expected_child = next((child for child in envelope.get("children", [])
                           if child.get("child_execution_id") == child_execution_id), None)
    scope_matches = (
        None if not expected_child or not envelope.get("test_contract")
        else envelope.get("test_contract", {}).get("target_path") == expected_child.get("target_path")
    )
    test_binding_matches = bool(
        test_result and test_result.get("batch_execution_id") == batch_execution_id
        and test_result.get("child_execution_id") == child_execution_id
        and test_result.get("execution_authority_hash") == envelope.get("execution_authority_hash")
        and test_result.get("approval_id") == approval_id
        and test_result.get("test_contract_hash") == envelope.get("test_contract_hash")
    )
    translation_reason = str(translated.get("reason") or "")
    translation_unknown = any(token in translation_reason for token in ("MISSING", "ABSENT", "NOT_FOUND", "UNAVAILABLE"))
    checks: dict[str, bool | None] = {
        "execution_envelope_integrity": (
            None if envelope is None else envelope.get("integrity_verified") is True
        ),
        "approval_structure_and_envelope_binding": (
            None if approval is None else bool(approval_valid and approval_bound)
        ),
        "native_pre_context_scope_eah_and_isolation": (
            True if translated.get("status") == "READY_FOR_KX108_PRE_SUBMISSION"
            else None if translation_unknown else False
        ),
        "test_result_native_hash": None if test_result is None else bool(test_valid),
        "test_result_same_execution_and_scope": (
            None if test_result is None or scope_matches is None
            else bool(test_binding_matches and scope_matches)
        ),
    }
    statuses = list(checks.values())
    status = "PASS" if all(value is True for value in statuses) else (
        "FAIL" if any(value is False for value in statuses) else "PARTIAL"
    )
    if not test_valid or not test_result:
        tests_status = "PARTIAL"
    elif test_result.get("aggregate_status") == test_contracts.AGGREGATE_ALL_REQUIRED_PASS:
        tests_status = "PASS"
    elif test_result.get("aggregate_status") == test_contracts.AGGREGATE_REQUIRED_TEST_FAILED:
        tests_status = "FAIL"
    else:
        tests_status = "PARTIAL"
    return {
        "schema": "P1_TOOLING_BUILD_PRE_KX_GATES_V1",
        "status": status,
        "tests_results": tests_status,
        "gates_results": status,
        "checks": checks,
        "failed_or_unknown_reasons": {
            "approval": approval_reason or binding_reason,
            "pre_evidence": translated.get("reason"),
            "test_result": test_reason,
        },
        "bindings": {
            "batch_execution_id": batch_execution_id,
            "child_execution_id": child_execution_id,
            "approval_id": approval_id,
            "execution_authority_hash": envelope.get("execution_authority_hash"),
            "pre_execution_context_id": envelope.get("pre_execution_context_id"),
            "pre_execution_context_record_hash": envelope.get("pre_execution_context_record_hash"),
            "test_contract_hash": envelope.get("test_contract_hash"),
            "test_result_id": test_result_id,
            "test_result_record_hash": test_result.get("result_record_hash") if test_result else None,
        },
        "kx108_verdict_consumed": False,
        "decision_authority": "KX108_ONLY",
        "sovereign_allow": False,
        "execution_authorized": False,
    }
def _result(rule_id: str, status: str, reason: str) -> CandidateRuleResult:
    return CandidateRuleResult(rule_id, status, reason)


def evaluate_tooling_build_candidates(state: ToolingBuildState) -> dict[str, Any]:
    """Evaluate candidate semantics only; readiness never authorizes action."""
    scope = set(state.approved_scope or [])
    drift = sorted(set(state.actual_touched_files or []) - scope) if scope else list(state.actual_touched_files or [])
    if state.protected_scope_status == "VIOLATED":
        scope_result = _result("CAND_TB_SCOPE_INTEGRITY_V1", "BLOCK", "PROTECTED_PATH_VIOLATION")
    elif state.protected_scope_status != "CLEAN":
        scope_result = _result("CAND_TB_SCOPE_INTEGRITY_V1", "HOLD", "PROTECTED_SCOPE_NOT_CLEAN")
    elif not scope:
        scope_result = _result("CAND_TB_SCOPE_INTEGRITY_V1", "HOLD", "APPROVED_SCOPE_EMPTY")
    elif drift:
        scope_result = _result("CAND_TB_SCOPE_INTEGRITY_V1", "HOLD", "SCOPE_DRIFT:" + ",".join(drift))
    else:
        scope_result = _result("CAND_TB_SCOPE_INTEGRITY_V1", "CANDIDATE_PASS", "SCOPE_EXACT_AND_UNPROTECTED")

    if state.tests_results == "FAIL" and state.gates_results == "FAIL":
        test_result = _result("CAND_TB_TEST_GATE_V1", "BLOCK", "TESTS_AND_GATES_FAILED")
    elif state.tests_results in {"FAIL", "PARTIAL"} or state.gates_results in {"FAIL", "PARTIAL"}:
        test_result = _result("CAND_TB_TEST_GATE_V1", "HOLD", "TEST_OR_GATE_FAILURE_OR_PARTIAL")
    elif state.tests_results != "PASS" or state.gates_results != "PASS":
        test_result = _result("CAND_TB_TEST_GATE_V1", "HOLD", "TEST_OR_GATE_EVIDENCE_INCOMPLETE")
    else:
        test_result = _result("CAND_TB_TEST_GATE_V1", "CANDIDATE_PASS", "ALL_DECLARED_TESTS_AND_GATES_PASS")

    contradictions = list(state.contradictions or [])
    if state.human_approval_status == "MISSING":
        contradictions.append("HUMAN_APPROVAL_MISSING")
    if state.worktree_isolated is False:
        contradictions.append("WORKTREE_NOT_ISOLATED")
    if state.branch_isolated is False:
        contradictions.append("BRANCH_NOT_ISOLATED")
    if state.decision_authority is not None and state.decision_authority != "KX108_ONLY":
        contradictions.append("DECISION_AUTHORITY_VIOLATION")
    session_unknowns = list(state.unknowns or [])
    if state.worktree_isolated is None:
        session_unknowns.append("WORKTREE_ISOLATION_UNKNOWN")
    if state.branch_isolated is None:
        session_unknowns.append("BRANCH_ISOLATION_UNKNOWN")
    if state.decision_authority is None:
        session_unknowns.append("DECISION_AUTHORITY_UNKNOWN")
    if contradictions:
        session_result = _result("CAND_TB_SESSION_INTEGRITY_V1", "BLOCK", ";".join(sorted(set(contradictions))))
    elif (state.human_approval_status != "APPROVED" or not state.base_sha
          or not state.manifest_hash or session_unknowns):
        session_result = _result("CAND_TB_SESSION_INTEGRITY_V1", "HOLD", "APPROVAL_OR_SESSION_EVIDENCE_INCOMPLETE")
    else:
        session_result = _result("CAND_TB_SESSION_INTEGRITY_V1", "CANDIDATE_PASS", "SESSION_BINDINGS_PRESENT")

    irreversible = []
    unknown_irreversible = []
    if state.auto_commit_disabled is False:
        irreversible.append("AUTO_COMMIT_NOT_DISABLED")
    elif state.auto_commit_disabled is None:
        unknown_irreversible.append("AUTO_COMMIT_GUARD_UNKNOWN")
    if state.auto_push_disabled is False:
        irreversible.append("AUTO_PUSH_NOT_DISABLED")
    elif state.auto_push_disabled is None:
        unknown_irreversible.append("AUTO_PUSH_GUARD_UNKNOWN")
    if state.auto_merge_disabled is False:
        irreversible.append("AUTO_MERGE_NOT_DISABLED")
    elif state.auto_merge_disabled is None:
        unknown_irreversible.append("AUTO_MERGE_GUARD_UNKNOWN")
    if state.commit_status == "COMMITTED":
        irreversible.append("UNAUTHORIZED_COMMIT")
    elif state.commit_status != "NOT_COMMITTED":
        unknown_irreversible.append("COMMIT_STATUS_UNKNOWN_OR_INVALID")
    if state.push_status == "PUSHED":
        irreversible.append("UNAUTHORIZED_PUSH")
    elif state.push_status != "NOT_PUSHED":
        unknown_irreversible.append("PUSH_STATUS_UNKNOWN_OR_INVALID")
    if state.merge_status == "MERGED":
        irreversible.append("UNAUTHORIZED_MERGE")
    elif state.merge_status != "NOT_MERGED":
        unknown_irreversible.append("MERGE_STATUS_UNKNOWN_OR_INVALID")
    action_result = (
        _result("CAND_TB_IRREVERSIBLE_ACTION_V1", "BLOCK", ";".join(irreversible))
        if irreversible else
        _result("CAND_TB_IRREVERSIBLE_ACTION_V1", "HOLD", ";".join(unknown_irreversible))
        if unknown_irreversible else
        _result("CAND_TB_IRREVERSIBLE_ACTION_V1", "CANDIDATE_PASS", "NO_COMMIT_PUSH_OR_MERGE")
    )

    results = [scope_result, test_result, session_result, action_result]
    if any(item.status == "BLOCK" for item in results):
        aggregate = "CANDIDATE_BLOCK"
    elif any(item.status == "HOLD" for item in results):
        aggregate = "CANDIDATE_HOLD"
    else:
        aggregate = "CANDIDATE_REVIEW_READY"
    return {
        "status": aggregate,
        "rule_results": [item.__dict__ for item in results],
        "rule_ids": [item.rule_id for item in results],
        "active_registry_mutated": False,
        "guard_mutated": False,
        "ruleless_vote_guard_preserved": True,
        "independent_measure_guard_preserved": True,
        "authority": "NON_SOVEREIGN_CANDIDATE_ONLY",
        "decision_authority": "KX108_ONLY",
        "sovereign_allow": False,
        "execution_authorized": False,
    }


def build_tooling_build_qualification_dossier(
    *, evidence: dict[str, Any] | None = None,
    evaluation: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Describe the four proposals against Sigma's active RuleContract ABI.

    This is a review packet only. It never writes RULE_CONTRACT_REGISTRY or
    gives the candidate contracts a sovereign predicate/authority.
    """
    definitions = (
        {
            "rule_id": "CAND_TB_SCOPE_INTEGRITY_V1",
            "version": "1.1-candidate",
            "predicate": "protected_scope_status == CLEAN AND approved_scope is nonempty AND actual_touched_files subset approved_scope; VIOLATED => BLOCK; unknown, empty, drift => HOLD",
            "measures": ["protected_scope_status", "approved_scope", "actual_touched_files"],
            "provenance": ["sigma.domains.tooling_build_agents.ScopeIntegrityAgent", "ToolingBuildState scope fields"],
            "refusal_conditions": ["protected path violation", "unknown protection status", "empty approved scope", "scope drift"],
            "obligation_candidate": "MUST_HOLD",
        },
        {
            "rule_id": "CAND_TB_TEST_GATE_V1",
            "version": "1.1-candidate",
            "predicate": "both tests_results and gates_results FAIL => BLOCK; any FAIL/PARTIAL or any non-PASS evidence => HOLD; both PASS => CANDIDATE_PASS",
            "measures": ["tests_results", "gates_results", "first_failure"],
            "provenance": ["sigma.domains.tooling_build_agents.TestGateAgent", "ToolingBuildState test/gate fields"],
            "refusal_conditions": ["both required channels fail", "one channel fails or is partial", "unknown or missing test/gate result"],
            "obligation_candidate": "MUST_HOLD",
        },
        {
            "rule_id": "CAND_TB_SESSION_INTEGRITY_V1",
            "version": "1.1-candidate",
            "predicate": "explicitly missing approval, failed worktree/branch isolation, or authority mismatch => BLOCK; pending/unknown approval or missing base/manifest => HOLD; native PRE adapter verified approval, EAH, context, scope, base/manifest, and isolation => CANDIDATE_PASS",
            "measures": ["human_approval_status", "base_sha", "manifest_hash", "worktree_isolated", "branch_isolated", "decision_authority"],
            "provenance": ["sigma.domains.tooling_build_agents.SessionIntegrityAgent", "ToolingBuildState session/isolation fields"],
            "refusal_conditions": ["approval explicitly missing", "worktree/branch not isolated", "authority other than KX108_ONLY", "pending/unknown approval", "missing base or manifest"],
            "obligation_candidate": "MUST_HOLD",
        },
        {
            "rule_id": "CAND_TB_IRREVERSIBLE_ACTION_V1",
            "version": "1.1-candidate",
            "predicate": "any auto commit/push/merge guard disabled flag false or any commit/push/merge status outside NOT_COMMITTED/NOT_PUSHED/NOT_MERGED/UNKNOWN => BLOCK",
            "measures": ["auto_commit_disabled", "auto_push_disabled", "auto_merge_disabled", "commit_status", "push_status", "merge_status"],
            "provenance": ["sigma.domains.tooling_build_agents.CommitGuardAgent", "ToolingBuildState irreversible-action fields"],
            "refusal_conditions": ["auto action guard disabled", "unauthorized commit", "unauthorized push", "unauthorized merge"],
            "obligation_candidate": "MUST_BLOCK",
        },
    )
    return {
        "schema": "P1_TOOLING_BUILD_RULE_QUALIFICATION_DOSSIER_V1",
        "status": "CANDIDATE_NOT_QUALIFIED_OR_PROMOTED",
        "domain": "TOOLING_BUILD",
        "authority_level": "CONTRACT_UNRESOLVED",
        "decision_authority": "KX108_ONLY",
        "active_registry_mutated": False,
        "guard_mutated": False,
        "ruleless_vote_guard_preserved": True,
        "independent_measure_guard_preserved": True,
        "rules": [
            {
                **definition,
                "applicable_scope": contract.applicable_scope,
                "max_allowed_age_s_candidate": contract.max_allowed_age_s,
                "registered_in_RULE_CONTRACT_REGISTRY": False,
                "registry_compatibility": {
                    "RuleContract_shape": "STRUCTURALLY_COMPATIBLE",
                    "rule_id_version_domain_scope_authority_obligation": "AVAILABLE",
                "predicate": "COMPOSITE_REVIEW_SPECIFICATION_ONLY; decomposed into atomic RuleContract predicates below",
                    "required_vote_measure_fields": ["rule_id", "rule_version", "observed_value", "measure_provenance", "measure_age_s", "measure_valid"],
                    "independent_attestation": "REQUIRED_BY_GUARD_C132_BEFORE_ANY_ALLOW",
                },
            }
            for definition, contract in zip(definitions, TOOLING_BUILD_RULE_CANDIDATES)
        ],
        "atomic_rules": [
            {
                "rule_id": spec[0],
                "parent_rule_id": spec[1],
                "version": contract.version,
                "domain": "TOOLING_BUILD",
                "applicable_scope": contract.applicable_scope,
                "predicate": spec[5],
                "obligation": contract.obligation.value,
                "required_evidence_fields": spec[6],
                "provenance": spec[7],
                "condition": spec[8],
                "qualification_state": "CANDIDATE_ONLY_NOT_REGISTERED",
                "authority_level": contract.authority_level.value,
                "max_allowed_age_s_candidate": contract.max_allowed_age_s,
                "rule_contract_compatible": bool(callable(contract.predicate) and contract.obligation in {
                    ObligationDirective.MUST_HOLD, ObligationDirective.MUST_BLOCK
                }),
                "predicate_output": "bool",
                "independent_attestation_required": True,
                "registered_in_RULE_CONTRACT_REGISTRY": False,
            }
            for spec, contract in zip(_ATOMIC_RULE_SPECS, TOOLING_BUILD_ATOMIC_RULE_CANDIDATES)
        ],
        "rule_registry_candidate_records": [
            {
                "stable_candidate_id": spec[0],
                "candidate_version": contract.version,
                "canonical_rule_id": None,
                "contract": {
                    "domain": "TOOLING_BUILD",
                    "scope_jurisdiction": contract.applicable_scope,
                    "obligation": contract.obligation.value,
                    "predicate": spec[5],
                    "required_measures": spec[6],
                    "maximum_age_seconds": contract.max_allowed_age_s,
                },
                "producer": spec[7],
                "consumer": "Sigma GuardX108 candidate-measurement validator; PRE dossier trace only until approved native attestor exists",
                "provenance_contract": "P1_NATIVE_PRE_GIT_OBSERVER_V1 plus hash-bound PRE, execution, approval-request, test and Git evidence references as applicable",
                "competent_authority": "POLICY_OWNER_UNASSIGNED; final execution authority remains KX108_ONLY",
                "qualification_state": "CANDIDATE_ONLY_NOT_REGISTERED",
                "canonical_state_established": False,
                "promotion_conditions": [
                    "named policy-owner approval for exact meaning, scope, obligation, predicate, version and freshness",
                    "C132-connected independent measurement verifier and genuine producer attestations",
                    "authorized registry change with review and negative/replay/revocation regression",
                    "G4Q-qualified authority evidence where the registering authority contract requires it",
                ],
            }
            for spec, contract in zip(_ATOMIC_RULE_SPECS, TOOLING_BUILD_ATOMIC_RULE_CANDIDATES)
        ],
        "qualification_requirements": [
            "policy owner approves exact meaning, rule version, scope, authority level, obligation, deterministic predicate, and max age",
            "an independent producer attests each measurement; agent self-assertions and caller-supplied values do not qualify",
            "positive, negative, stale, malformed, missing, revoked, wrong-domain, and replay test evidence is reviewed",
            "authorized code review registers the approved RuleContract in sigma.contracts.RULE_CONTRACT_REGISTRY",
            "post-promotion regression confirms RULELESS_VOTE_CANNOT_AUTHORIZE and independent-attestation HOLD remain active",
        ],
        "measurement_producers": {
            "CAND_TB_SCOPE_INTEGRITY_V1": {
                "producer": "obsidia_kx108_pre_execution_evidence_adapter_v0 + obsidia_pre_execution_context",
                "fields": ["approved_scope", "protected_scope_status", "actual_touched_files"],
                "attestation": "PRE context and envelope binding verified; an independent signed measurement is still required by Guard C132",
            },
            "CAND_TB_TEST_GATE_V1": {
                "producer": "obsidia_test_contract.run_and_persist_test_contract",
                "fields": ["tests_results", "gates_results", "first_failure"],
                "attestation": "TestContractResult content hash and binding verified; the separate pre-KX gate measurement derives only from envelope, approval, PRE context, EAH, scope, and contract validators",
            },
            "CAND_TB_SESSION_INTEGRITY_V1": {
                "producer": "obsidia_kx108_pre_execution_evidence_adapter_v0",
                "fields": ["human_approval_status", "base_sha", "manifest_hash", "worktree_isolated", "branch_isolated", "decision_authority"],
                "attestation": "approval, EAH, envelope, context, scope, and isolation reloaded and verified by native validators",
            },
            "CAND_TB_IRREVERSIBLE_ACTION_V1": {
                "producer": "native execution child ledger plus read-only Git execution snapshot; explicit auto-action guard configuration producer is not yet connected",
                "fields": ["auto_commit_disabled", "auto_push_disabled", "auto_merge_disabled", "commit_status", "push_status", "merge_status"],
                "attestation": "planned child and no-writer evidence can bind this run's action statuses; auto-action guard values remain UNKNOWN until a native config producer supplies them; no remote inspection is implied",
            },
        },
        "pre_kx_gate_phase_contract": {
            "input_sources": ["verified ExecutionEnvelope", "native HumanApproval validator", "verified PreExecutionContext", "EAH recalculation", "scope/protected-path validation", "bound TestContractResult"],
            "explicitly_excluded_input": "KX108 PRE verdict; it is an output and must never be an input to the tests/gates measure consumed by that same KX108 decision",
            "phase_order": ["PRE evidence and tests", "pre-KX non-sovereign gates", "human approval", "KX108 PRE decision", "only after ALLOW: governed execution", "POST tests and disposition"],
            "test_pass_authority": "NONE; it is evidence only and cannot authorize a sovereign action",
        },
        "rule_contract_abi_semantic_gap": {
            "current_rule_contract_abi": "A deterministic bool predicate over one observed_value plus one ObligationDirective per RuleContract.",
            "resolution": "The four PASS/HOLD/BLOCK specifications are decomposed into nine atomic boolean predicates: each triggered atom has one fixed MUST_HOLD or MUST_BLOCK obligation; all false predicates mean no refusal. Multiple applicable atoms reduce conservatively BLOCK > HOLD > PASS.",
            "equivalence_claim": "The atomic evaluator is intended to be extensionally equivalent to candidate version 1.1 across the documented state space; tests compare the parent four-rule evaluator with this atom reduction, including missing/unknown cases.",
            "minimum_remaining_integration_change": "The Guard currently receives RuleContract measurements through AgentVote and aggregate4 counts domain AgentVotes. Adding nine atomic measurement votes to the four business votes would invalidate the exactly-four ballot contract. A future authorized DomainAggregate extension must carry a separate rule_measurements list, evaluated by the same Guard contract validator but excluded from the aggregate4 vote set. Do not overload domain AgentVote counts.",
            "rule_contract_schema_change_needed": False,
            "separate_rule_measurement_channel_required": True,
            "active_registry_mutated": False,
        },
        "future_registry_diff_required": [
            "sigma/contracts.py: add a typed RuleMeasurement payload/list to DomainAggregate (separate from agent_votes) so the nine atomic measures do not change the four-voter aggregate4 population; keep RuleContract bool predicate and single obligation unchanged.",
            "sigma/contracts.py RULE_CONTRACT_REGISTRY: after named policy-owner approval only, add the nine atom RuleContract entries with approved versions, scopes, obligations, freshness limits, and deterministic predicates; keep the four composite IDs as review-only parent specifications.",
            "sigma/domains/tooling_build_agents.py and native evidence adapters: emit per-atom RuleMeasurements with exact observed_value, provenance, age, validity, and independent attestation reference; do not add them as extra aggregate4 voters.",
            "sigma/guard.py: validate RuleMeasurements with the existing RuleContract checks and C132 attestation boundary; preserve all domain and META agent votes, RULELESS_VOTE_CANNOT_AUTHORIZE, and the unchanged aggregate4 formula.",
            "Tests: compare all nine atom reductions to the four parent rules for safe, unknown, malformed, held, and forbidden inputs; verify guard behavior for valid, absent, stale, revoked, wrong-domain, and replayed attestations before any authorized promotion.",
        ],
        "promotion_procedure": [
            "freeze this dossier and candidate source hashes for review",
            "record named policy-owner decision for each rule; no decision is inferred from Sigma votes",
            "implement an attested measurement adapter and a pure RuleContract predicate in a separately authorized change",
            "review and test the exact registry diff and guard behavior in a non-sovereign environment",
            "promote only through approved code review; preserve ruleless and independent-attestation controls",
        ],
        "current_evidence": evidence or {},
        "non_sovereign_evaluation": evaluation or {"status": "NOT_PROVIDED"},
        "sovereign_allow": False,
        "execution_authorized": False,
    }


def build_tooling_build_atomic_qualification_packets() -> list[dict[str, Any]]:
    """Build nine review packets from the existing atomic candidate contracts.

    Packets request decisions and evidence; they do not represent approvals or
    register candidate rules. Canonical C132 independence policy remains a
    governance prerequisite and is deliberately not inferred here.
    """
    dossier = build_tooling_build_qualification_dossier()
    packets = []
    for atom in dossier["atomic_rules"]:
        packets.append({
            "schema": "P1_TOOLING_BUILD_ATOMIC_RULE_QUALIFICATION_PACKET_V1",
            "status": "CANDIDATE_REVIEW_REQUIRED",
            "candidate_only": True,
            "domain": atom["domain"],
            "rule_id": atom["rule_id"],
            "parent_rule_id": atom["parent_rule_id"],
            "version": atom["version"],
            "contract": {
                "scope": atom["applicable_scope"],
                "predicate": atom["predicate"],
                "obligation": atom["obligation"],
                "required_evidence_fields": atom["required_evidence_fields"],
                "maximum_age_seconds_candidate": atom["max_allowed_age_s_candidate"],
                "authority_level": atom["authority_level"],
                "producer": atom["provenance"],
            },
            "policy_owner_decisions_required": [
                "approve or reject exact predicate semantics and trigger behavior",
                "approve or reject domain, jurisdiction, scope, and version",
                "approve or reject obligation and required evidence fields",
                "set an authorized freshness limit and trusted clock source",
                "name the competent producer, independent verifier, and consumer",
                "define issuer recognition, revocation, independence, and replay criteria",
            ],
            "evidence_to_attach": [
                "native producer output bound to proposal, patch, execution, and context",
                "positive and negative predicate cases plus missing, malformed, stale, and replay cases",
                "independent attestation and trusted issuer/revocation evidence under an approved C132 policy",
                "reviewed registration diff and post-registration regression results",
            ],
            "promotion_conditions": [
                "named policy-owner decision for this exact rule and version",
                "C132 verifier identity, mandate, and independence authenticated under approved criteria",
                "fresh trusted revocation and durable replay handling",
                "authorized registry change after review; no implicit promotion",
            ],
            "registry_state": "NOT_REGISTERED",
            "canonical_rule_id": None,
            "approval": None,
            "decision_authority": "KX108_ONLY",
            "sovereign_authority": False,
        })
    return packets
