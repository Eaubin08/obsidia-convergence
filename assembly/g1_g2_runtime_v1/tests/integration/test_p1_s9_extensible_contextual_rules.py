from __future__ import annotations

from copy import deepcopy

from scripts.obsidia_constitutional_jurisdiction_v1 import (
    consume_contextual_rule_candidate,
    prepare_contextual_rule_candidate,
    prepare_contextual_rule_lifecycle_event,
)


def _rule():
    return {
        "rule_id": "lab:contextual:review-new-risk",
        "version": "1.0.0",
        "constitutional_refs": ["article:55-bis", "article:57"],
        "jurisdiction_ref": "jurisdiction:synthetic-lab",
        "applicable_scope": "scope:synthetic-review",
        "preconditions": [
            {"field": "risk", "op": "EQ", "value": "elevated"},
            {"field": "actor", "op": "PRESENT"},
        ],
        "rights": ["right:contest"],
        "duties": ["duty:review-before-effect"],
        "limits": ["limit:no-execution", "limit:no-authority"],
        "origin_authority_ref": "authority:pending-recognition",
        "effect": "REQUIRE_REVIEW",
    }


def _context():
    return {"jurisdiction_ref": "jurisdiction:synthetic-lab",
            "scope_ref": "scope:synthetic-review", "risk": "elevated", "actor": "synthetic:test"}


def test_new_contextual_rule_is_declared_and_consumed_without_core_change():
    from sigma.contracts import AgentVote, DomainAggregate, RULE_CONTRACT_REGISTRY
    from sigma.guard import GuardX108

    registry_before = dict(RULE_CONTRACT_REGISTRY)
    candidate = prepare_contextual_rule_candidate(_rule())
    consumed = consume_contextual_rule_candidate(rule=_rule(), context=_context(), mode="laboratory")
    production = consume_contextual_rule_candidate(rule=_rule(), context=_context())

    assert candidate["status"] == "CANDIDATE_UNQUALIFIED"
    assert len(candidate["contract_sha256"]) == 64
    assert consumed["status"] == "LAB_MATCH_NON_SOVEREIGN"
    assert consumed["evaluation"] == "MATCHED"
    assert consumed["execution_authorized"] is False
    assert consumed["side_effect_performed"] is False
    assert len(consumed["evaluation_trace"]["context_sha256"]) == 64
    assert production["status"] == "HOLD"
    assert production["reason"] == "CONTEXT_RULE_ORIGIN_AUTHORITY_NOT_RECOGNIZED"
    vote = AgentVote(agent_id="synthetic-rule-voter", domain="tooling_build",
                     proposed_verdict="AUTHORIZE", confidence=1.0,
                     rule_id=candidate["rule_id"], rule_version=candidate["version"],
                     measure_valid=True, measure_provenance="synthetic-lab",
                     measure_age_s=0.0, observed_value=0.0)
    native_decision = GuardX108().decide(DomainAggregate(
        domain="tooling_build", agent_votes=[vote], market_verdict="AUTHORIZE", confidence=1.0))
    assert getattr(native_decision.x108_gate, "value", native_decision.x108_gate) == "HOLD"
    assert str(native_decision.reason_code).startswith("INVALID_OR_STALE_MEASURE_UNKNOWN_RULE_")
    assert RULE_CONTRACT_REGISTRY == registry_before

    tampered_artifact = dict(candidate)
    tampered_artifact["applicable_scope"] = "scope:changed"
    tampered = consume_contextual_rule_candidate(
        rule=tampered_artifact, context=_context(), mode="laboratory")
    assert tampered["reason"] == "CONTEXT_RULE_CANDIDATE_ARTIFACT_INTEGRITY_FAILURE"


def test_contextual_rule_rejects_invariants_and_executable_predicates():
    contradictory = deepcopy(_rule())
    contradictory["rights"] = ["OVERRIDE_KX108"]
    assert prepare_contextual_rule_candidate(contradictory)["reason"] == "CONTEXT_RULE_CONTRADICTS_NON_DELEGABLE_BOUNDARY"

    active = deepcopy(_rule())
    active["effect"] = "AUTHORIZE"
    assert prepare_contextual_rule_candidate(active)["reason"] == "CONTEXT_RULE_CONTRADICTS_NON_DELEGABLE_BOUNDARY"

    executable = deepcopy(_rule())
    executable["preconditions"] = [{"field": "risk", "op": "PYTHON", "value": "__import__('os')"}]
    assert prepare_contextual_rule_candidate(executable)["reason"] == "CONTEXT_RULE_PREDICATE_INVALID"


def test_contextual_rule_scope_preconditions_and_lifecycle_fail_closed():
    mismatch = consume_contextual_rule_candidate(
        rule=_rule(), context={**_context(), "jurisdiction_ref": "jurisdiction:other"}, mode="laboratory")
    assert mismatch["reason"] == "CONTEXT_RULE_JURISDICTION_MISMATCH"

    unmet = consume_contextual_rule_candidate(
        rule=_rule(), context={**_context(), "risk": "low"}, mode="laboratory")
    assert unmet["reason"] == "CONTEXT_RULE_PRECONDITION_FAILED"

    event = prepare_contextual_rule_lifecycle_event(
        rule=_rule(), action="SUSPEND", event_ref="event:suspend-1",
        authority_ref="authority:pending", evidence_refs=["evidence:synthetic"])
    assert event["state_mutated"] is False
    suspended = consume_contextual_rule_candidate(
        rule=_rule(), context=_context(), mode="laboratory", lifecycle_events=[event])
    assert suspended["status"] == "HOLD"
    assert suspended["reason"] == "CONTEXT_RULE_LIFECYCLE_REQUIRES_RECOGNIZED_AUTHORITY"

    tampered = {**event, "action": "REVOKE"}
    result = consume_contextual_rule_candidate(
        rule=_rule(), context=_context(), mode="laboratory", lifecycle_events=[tampered])
    assert result["reason"] == "CONTEXT_RULE_LIFECYCLE_INTEGRITY_FAILURE"


def test_contextual_rule_traverses_native_vertical_authority_and_kx108_as_hold():
    from sigma.contracts import AgentVote, DomainAggregate
    from scripts.obsidia_p1_vertical_convergence_v1 import evaluate_contextual_rule_vertical_chain

    rule = _rule()
    vote = AgentVote(agent_id="synthetic-rule-voter", domain="tooling_build",
                     proposed_verdict="AUTHORIZE", confidence=1.0,
                     rule_id=rule["rule_id"], rule_version=rule["version"],
                     measure_valid=True, measure_provenance="synthetic-lab",
                     measure_age_s=0.0, observed_value=0.0)
    aggregate = DomainAggregate(domain="tooling_build", agent_votes=[vote],
                                market_verdict="AUTHORIZE", confidence=1.0)
    result = evaluate_contextual_rule_vertical_chain(
        rule=rule, rule_context={**_context(), "actor_ref": "synthetic:actor", "action_ref": "observe"},
        context_input=None, required_scope="PUBLIC_ANONYMOUS_UNTRUSTED_INGEST",
        mandate=None, operation="observe", sigma_aggregate=aggregate, mode="laboratory",
        c875_inputs={"mandate_records": [], "c675_request": None,
                     "c675_anchor_verification": None, "g4q_evidence": None,
                     "genesis_transition": None, "origin_authority": None,
                     "identity": "synthetic:identity", "function": "synthetic:review",
                     "jurisdiction": "jurisdiction:synthetic-lab", "operation": "observe"})
    assert result["rule_evaluation"]["status"] == "LAB_MATCH_NON_SOVEREIGN"
    assert result["constitutional_authority_resolution"]["execution_authorized"] is False
    assert result["sigma_kx108_gate"]["gate"] == "HOLD"
    assert result["c875_mandate_resolution"]["blockers"] == ["C655_MANDATE_RECORDS_MISSING"]
    assert result["effect_record"]["effects_state"] == "UNKNOWN"
    assert result["transaction_evidence_spine"]["evidence_fabricated"] is False
    assert result["status"] == "HOLD"
    assert result["writer_invoked"] is False


def test_admin_cli_exposes_candidate_only_contextual_rule_commands(tmp_path):
    from scripts.obsidia_p1_admin_cli_v1 import main
    import json

    rule_path = tmp_path / "rule.json"
    out_path = tmp_path / "candidate.json"
    rule_path.write_text(json.dumps(_rule()), encoding="utf-8")
    assert main(["contextual-rule", "declare", "--rule", str(rule_path), "--output", str(out_path)]) == 0
    saved = json.loads(out_path.read_text(encoding="utf-8"))
    assert saved["schema"] == "OBSIDIA_CONTEXTUAL_RULE_CONTRACT_CANDIDATE_V1"
    assert saved["sigma_registry_mutated"] is False

    context_path = tmp_path / "context.json"
    result_path = tmp_path / "evaluation.json"
    context_path.write_text(json.dumps(_context()), encoding="utf-8")
    assert main(["contextual-rule", "consume", "--rule", str(out_path),
                 "--context", str(context_path), "--mode", "laboratory",
                 "--output", str(result_path)]) == 0
    result = json.loads(result_path.read_text(encoding="utf-8"))
    assert result["status"] == "LAB_MATCH_NON_SOVEREIGN"

