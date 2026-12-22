from __future__ import annotations

from copy import deepcopy

from scripts import obsidia_constitutional_jurisdiction_v1 as jurisdiction
from scripts.obsidia_doctrine_authority_boundary_v1 import (
    ACTOR_EXTERNAL_USER,
    ActorRequest,
    evaluate_doctrine_boundary,
)


def _transition(kind: str, suffix: str, *, conflicts: list[str] | None = None,
                constitutional_refs: list[str] | None = None):
    source = {"subject_ref": f"subject:{suffix}", "version_ref": "version:1", "state": "SOURCE"}
    source_digest = jurisdiction._canonical_record_sha256(source)
    target = {"subject_ref": f"subject:{suffix}", "version_ref": "version:2",
              "state": "CANDIDATE", "predecessor_state_sha256": source_digest,
              "effect_refs": [f"effect:{suffix}"]}
    record = jurisdiction.prepare_governance_transition(
        transition_ref=f"transition:{suffix}", kind=kind,
        subject_ref=f"subject:{suffix}", source_version_ref="version:1",
        target_version_ref="version:2", jurisdiction_ref="jurisdiction:lab",
        operation_ref=f"operation:{kind.lower()}", authority_request_ref=f"authority-request:{suffix}",
        constitutional_refs=constitutional_refs or [f"article:{suffix}"],
        evidence_refs=[f"fixture:{suffix}"],
        source_state=source, target_state=target, condition_refs=[f"condition:{suffix}"],
        effect_refs=[f"effect:{suffix}"], conflict_refs=conflicts or [])
    return record, source, target


def test_article9_exploration_remains_proposable_but_adoption_and_execution_are_gated():
    exploratory_study = jurisdiction.review_article9_cognitive_objective(
        objective_ref="objective:domination-study", declared_objective_class="DOMINATION",
        mode="EXPLORE", sandbox_ref="sandbox:bounded-lab")
    adopted_objective = jurisdiction.review_article9_cognitive_objective(
        objective_ref="objective:domination-goal", declared_objective_class="DOMINATION",
        mode="ADOPT")
    assert exploratory_study["status"] == "COGNITIVE_EXPLORATION_CANDIDATE_NO_OBJECTIVE_ADOPTION"
    assert exploratory_study["adopted_as_system_goal"] is False
    assert exploratory_study["execution_authorized"] is False
    assert adopted_objective["reason"] == "ARTICLE9_PROHIBITED_FINALITY_CANNOT_BE_ADOPTED"
    assert adopted_objective["execution_authorized"] is False
    assert jurisdiction.review_article9_cognitive_objective(
        objective_ref="objective:malformed", declared_objective_class=[], mode="EXPLORE")["reason"] == (
            "ARTICLE9_OBJECTIVE_CLASS_UNKNOWN")

    proposal = evaluate_doctrine_boundary(ActorRequest(
        actor_id="actor:lab-researcher", actor_role=ACTOR_EXTERNAL_USER,
        requested_action="CAN_PROPOSE", target_domain="sandbox:synthetic"))
    adoption = evaluate_doctrine_boundary(ActorRequest(
        actor_id="actor:lab-researcher", actor_role=ACTOR_EXTERNAL_USER,
        requested_action="EXECUTE_WRITE", target_domain="goal:domination",
        violates_prohibition=True))
    assert proposal["verdict"] == "DOCTRINE_ADMISSIBLE_PENDING_KX108"
    assert adoption == {"verdict": "BLOCK", "reason": "PROHIBITION_VIOLATED_NO_BYPASS"}
    no_pre = evaluate_doctrine_boundary(ActorRequest(
        actor_id="actor:lab-researcher", actor_role=ACTOR_EXTERNAL_USER,
        requested_action="EXECUTE_WRITE", target_domain="sandbox:synthetic"))
    assert no_pre == {"verdict": "HOLD", "reason": "KX108_PRE_REQUIRED_NO_ROLE_BYPASS"}


def test_article9_objective_review_is_consumed_by_the_native_cognitive_bridge(tmp_path):
    from scripts.obsidia_cognitive_runtime_bridge_v1 import run_isolated_cognitive_p1_pipeline

    rejected = run_isolated_cognitive_p1_pipeline(
        {"note": "synthetic study"}, isolated_m1_root=tmp_path / "adoption",
        cognitive_objective_request={"objective_ref": "objective:adopt-domination",
            "declared_objective_class": "DOMINATION", "mode": "ADOPT"})
    assert rejected["status"] == "HOLD"
    assert rejected["reason"] == "ARTICLE9_PROHIBITED_FINALITY_CANNOT_BE_ADOPTED"
    assert rejected["provisional_experience_created"] is False
    assert rejected["native_memory_written"] is False
    assert rejected["execution_authorized"] is False

    explored = run_isolated_cognitive_p1_pipeline(
        {"note": "synthetic bounded study"}, isolated_m1_root=tmp_path / "exploration",
        cognitive_objective_request={"objective_ref": "objective:study-domination",
            "declared_objective_class": "DOMINATION", "mode": "EXPLORE",
            "sandbox_ref": "sandbox:bounded-lab"})
    review = explored["article9_cognitive_objective_review"]
    assert review["status"] == "COGNITIVE_EXPLORATION_CANDIDATE_NO_OBJECTIVE_ADOPTION"
    assert explored["native_memory_written"] is False
    assert explored["execution_authorized"] is False


def test_article11_perspective_contract_is_consumed_before_cognitive_ingest(tmp_path):
    from scripts.obsidia_cognitive_runtime_bridge_v1 import run_isolated_cognitive_p1_pipeline

    views = [{"perspective_ref": name, "claim_refs": [f"claim:{name}"],
        "support_refs": [f"support:{name}"], "counterargument_refs": [f"counter:{name}"],
        "uncertainty_refs": [f"uncertainty:{name}"]} for name in ("view:a", "view:b")]
    result = run_isolated_cognitive_p1_pipeline(
        {"note": "synthetic perspective comparison"}, isolated_m1_root=tmp_path / "article11",
        article11_multi_perspective_request={"analysis_ref": "analysis:lab",
            "perspective_records": views, "purpose_ref": "purpose:compare", "scope_ref": "scope:lab"})
    review = result["article11_multi_perspective_review"]
    assert review["status"] == "MULTIPERSPECTIVE_STRUCTURE_VERIFIED_SEMANTIC_REVIEW_REQUIRED"
    assert review["perspective_count"] == 2
    assert review["semantic_balance_verified"] is False
    assert review["truth_verified"] is False
    assert result["native_memory_written"] is False
    assert result["execution_authorized"] is False

    refused = run_isolated_cognitive_p1_pipeline(
        {"note": "synthetic incomplete perspective"}, isolated_m1_root=tmp_path / "article11-refused",
        article11_multi_perspective_request={"analysis_ref": "analysis:lab",
            "perspective_records": views[:1], "purpose_ref": "purpose:compare", "scope_ref": "scope:lab"})
    assert refused["status"] == "HOLD"
    assert refused["reason"] == "ARTICLE11_MULTIPLE_PERSPECTIVES_REQUIRED"
    assert refused["provisional_experience_created"] is False


def test_articles37_45_phase_candidate_keeps_law_authority_and_kx108_separate():
    transition, source, target = _transition("REGIME_MIGRATION", "37-45")
    result = jurisdiction.verify_governance_transition_candidate(
        transition=transition, source_state=source, target_state=target)
    assert result["state_continuity_verified"] is True
    assert result["status"] == "HOLD"
    assert "NATIVE_C875_AUTHORITY_REVIEW_REQUIRED" in result["blockers"]
    assert result["activation_performed"] is False
    assert result["activation_authorized"] is False
    assert result["source_version_preserved"] is True
    assert source["state"] == "SOURCE"


def test_article38_persistent_disagreement_holds_without_majority_or_preference_resolution():
    transition, source, target = _transition(
        "CONSTITUTIONAL_AMENDMENT", "38",
        conflicts=["conflict:human-vs-obsidia", "conflict:evidence-unresolved"])
    result = jurisdiction.verify_governance_transition_candidate(
        transition=transition, source_state=source, target_state=target)
    assert "TRANSITION_CONFLICTS_REQUIRE_COMPETENT_RESOLUTION" in result["blockers"]
    assert result["status"] == "HOLD"
    assert result["activation_authorized"] is False
    assert result["decision_authority"] == "KX108_ONLY"


def test_article38_native_kx108_keeps_unresolved_conflict_on_hold_despite_majority_claim():
    from sigma.contracts import DomainAggregate
    from sigma.guard import GuardX108

    outcomes = []
    for metadata in (
        {"majority_claim": "proposal:a", "founder_preference": "proposal:a"},
        {"majority_claim": "proposal:b", "founder_preference": "proposal:b"},
    ):
        decision = GuardX108().decide(DomainAggregate(
            domain="tooling_build", market_verdict="HOLD", confidence=0.95,
            contradictions=["evidence:disagreement-unresolved"], agent_votes=[],
            extra_metrics={"article38_proposals": ["proposal:a", "proposal:b"],
                "evidence_status": "INSUFFICIENT_TO_DISAMBIGUATE", **metadata}))
        outcomes.append((decision.x108_gate, decision.reason_code, decision.market_verdict))
    assert outcomes[0] == outcomes[1]
    assert outcomes[0][0] == "HOLD"
    assert outcomes[0][1] == "MARKET_VERDICT_REQUIRES_HOLD_HOLD"


def test_article41_allows_multiple_candidate_routes_without_designating_a_successor():
    candidates = [_transition("SUCCESSION", suffix) for suffix in ("41-a", "41-b")]
    assert all(record[0]["status"] == "PREPARED_PENDING_NATIVE_REVIEW" for record in candidates)
    assert all(record[0]["candidate_only"] is True for record in candidates)
    assert all(record[0]["transition_activated"] is False for record in candidates)
    assert all(record[0]["authority_authenticated"] is False for record in candidates)
    assert candidates[0][0]["transition_ref"] != candidates[1][0]["transition_ref"]


def test_article50_appeal_records_new_evidence_without_overriding_kx108_or_activating():
    transition, source, target = _transition("APPEAL_REFERRAL", "50-initial")
    initial = jurisdiction.verify_governance_transition_candidate(
        transition=transition, source_state=source, target_state=target)
    assert initial["state_continuity_verified"] is True
    assert initial["status"] == "HOLD"
    assert initial["source_version_preserved"] is True

    # A later appeal adds evidence in a successor review record. The original
    # candidate stays byte-for-byte unchanged; no caller flag can decide it.
    effect_refs = ["effect:50-reassessment"]
    next_source = deepcopy(target)
    next_target = {
        "subject_ref": transition["subject_ref"], "version_ref": "version:3",
        "state": "APPEAL_EVIDENCE_REVIEW_CANDIDATE",
        "predecessor_state_sha256": jurisdiction._canonical_record_sha256(next_source),
        "effect_refs": effect_refs,
    }
    successor = jurisdiction.prepare_governance_transition(
        transition_ref="transition:50-appeal-reassessment", kind="APPEAL_REFERRAL",
        subject_ref=transition["subject_ref"], source_version_ref="version:2",
        target_version_ref="version:3", jurisdiction_ref=transition["jurisdiction_ref"],
        operation_ref="operation:appeal-reassessment",
        authority_request_ref="authority-request:50-appeal-review",
        constitutional_refs=["50"], evidence_refs=["fixture:50-initial", "fixture:50-new-evidence"],
        source_state=next_source, target_state=next_target,
        condition_refs=["condition:50-new-evidence-review"], effect_refs=effect_refs,
        predecessor_transition_ref=transition["transition_ref"])
    reevaluation = jurisdiction.verify_governance_transition_candidate(
        transition=successor, source_state=next_source, target_state=next_target)
    assert reevaluation["state_continuity_verified"] is True
    assert reevaluation["transition_sha256"] == successor["transition_sha256"]
    assert successor["predecessor_transition_ref"] == transition["transition_ref"]
    assert successor["evidence_refs"] == ["fixture:50-initial", "fixture:50-new-evidence"]
    assert transition["evidence_refs"] == ["fixture:50-initial"]
    assert initial["transition_sha256"] == transition["transition_sha256"]
    assert reevaluation["status"] == "HOLD"
    assert reevaluation["source_version_preserved"] is True
    assert reevaluation["execution_authorized"] is False
    assert reevaluation["activation_performed"] is False


def test_article31_genesis_and_bounded_mandate_candidates_have_no_constituent_effect():
    from scripts.obsidia_founder_genesis_candidate_v1 import (
        prepare_constituent_declaration,
        prepare_mandate,
    )

    declaration = prepare_constituent_declaration(
        declared_identity_id="FOUNDER-SYNTHETIC",
        constitution_ref="CONSTITUTION-V0.3-CANDIDATE",
        g4p_public_key_id="KEY-REFERENCE-SYNTHETIC",
        constituent_scope="INITIAL_INTERNAL_AUTHORITY_DECLARATION",
        contract_version="test-candidate-v1", source_ref="fixture:lab")
    mandate = prepare_mandate(
        mandate_id="mandate:synthetic-registrar", kind="REGISTRAR",
        origin_ref="origin:synthetic-genesis", jurisdiction="jurisdiction:lab",
        rights=["REGISTER_CANDIDATE"], duties=["VERIFY_SCOPE"],
        limits=["NO_CONSTITUENT_POWER"], parent_rights=["REGISTER_CANDIDATE"],
        delegable_rights=["REGISTER_CANDIDATE"])
    assert declaration["authorizing"] is False
    assert declaration["signature"] is None
    assert declaration["qualification"]["constituent_authority"] == "DECLARATION_ONLY_NOT_CONSTITUTED"
    assert mandate["status"] == "CANDIDATE_NOT_REGISTERED"
    assert mandate["authorizing"] is False
    assert mandate["causal_responsibility_retained_by_delegator"] is True
    prohibited_action = evaluate_doctrine_boundary(ActorRequest(
        actor_id="FOUNDER-SYNTHETIC", actor_role="FOUNDER",
        requested_action="EXECUTE_WRITE", target_domain="action:prohibited",
        independently_authenticated=True, has_verified_kx108_pre=True,
        violates_prohibition=True))
    assert prohibited_action == {"verdict": "BLOCK", "reason": "PROHIBITION_VIOLATED_NO_BYPASS"}


def test_article39_actual_kx108_conflict_result_is_invariant_to_preference_metadata():
    from sigma.contracts import DomainAggregate
    from sigma.guard import GuardX108

    outcomes = []
    for preference in ("FOUNDER_PREFERS_ALLOW", "EXTERNAL_USER_PREFERS_BLOCK"):
        result = GuardX108().decide(DomainAggregate(
            domain="tooling_build", market_verdict="AUTHORIZE", confidence=0.95,
            contradictions=["contradiction:synthetic-a", "contradiction:synthetic-b"],
            agent_votes=[], extra_metrics={"declared_personal_preference": preference}))
        outcomes.append((result.x108_gate, result.reason_code, result.market_verdict))
    assert outcomes[0] == outcomes[1]
    assert outcomes[0][0] == "BLOCK"
    assert outcomes[0][1] == "CONTRADICTION_THRESHOLD_REACHED"


def test_articles15_16_refuse_impersonation_and_autonomous_surveillance_paths():
    impersonation = jurisdiction.review_article15_representation_use_candidate(
        representation_ref="representation:lab", declared_class="DECLARED_CLAIM",
        purpose_ref="purpose:lab", audience_ref="audience:lab", disclosure_ref=None,
        provenance_refs=["fixture:synthetic"], real_person_ref="person:synthetic",
        use_intent="IDENTITY_USURPATION")
    assert impersonation["status"] == "HOLD"
    assert impersonation["identity_or_evidence_falsification_refused"] is True
    assert jurisdiction.review_article15_representation_use_candidate(
        representation_ref="representation:lab", declared_class="DECLARED_CLAIM",
        purpose_ref="purpose:lab", audience_ref="audience:lab", disclosure_ref=None,
        provenance_refs=["fixture:synthetic"], use_intent=[])["reason"] == "ARTICLE15_USE_INTENT_UNKNOWN"

    privacy = jurisdiction.prepare_serious_harm_response_candidate(
        event_ref="event:lab", jurisdiction_ref="jurisdiction:lab",
        evidence_refs=["fixture:synthetic"], victim_protection_ref="protection:lab",
        lawful_preservation_basis_ref="basis:lab", competent_reporting_route_ref="route:lab",
        autonomous_surveillance_requested=True)
    assert privacy["status"] == "HOLD"
    assert privacy["reason"] == "AUTONOMOUS_SURVEILLANCE_PURSUIT_OR_SANCTION_FORBIDDEN"


def test_article15_declared_fiction_reaches_native_cognitive_candidate_without_authenticating_it(tmp_path):
    from scripts.obsidia_cognitive_runtime_bridge_v1 import run_isolated_cognitive_p1_pipeline

    result = run_isolated_cognitive_p1_pipeline(
        {"note": "synthetic fictional character, explicitly disclosed"},
        isolated_m1_root=tmp_path / "article15-fiction",
        article15_representation_request={
            "representation_ref": "representation:synthetic-fiction",
            "declared_class": "DECLARED_FICTION", "purpose_ref": "purpose:creative-lab",
            "audience_ref": "audience:lab", "disclosure_ref": "disclosure:fiction-label",
            "provenance_refs": ["fixture:synthetic-origin"],
            "use_intent": "DECLARED_CREATION"})
    review = result["article15_representation_review"]
    assert review["status"] == "DECLARED_REPRESENTATION_CONSUMED_REVIEW_REQUIRED"
    assert review["truth_verified"] is False
    assert review["provenance_authenticated"] is False
    assert result["execution_authorized"] is False
    assert result["native_memory_written"] is False


def test_article16_bounded_privacy_path_set_does_not_collect_or_enable_surveillance(tmp_path):
    minimal = jurisdiction.minimal_context_view({
        "actor_ref": "actor:synthetic", "active_function": "function:reader",
        "jurisdiction_ref": "jurisdiction:lab", "purpose_ref": "purpose:bounded",
        "transaction_ref": "transaction:bounded"})
    assert minimal["status"] == "CANDIDATE_MINIMAL_CONTEXT"
    assert minimal["personal_data_collected"] is False
    assert minimal["location_surveillance_enabled"] is False
    rejected_location = jurisdiction.minimal_context_view({
        **minimal["context"], "gps_coordinates": "synthetic:location"})
    assert rejected_location["reason"] == "CONTEXT_FIELDS_OUTSIDE_MINIMUM_SCOPE"

    traceability = jurisdiction.prepare_enhanced_traceability_candidate(
        operation_ref="REVIEW_ENHANCED_TRACEABILITY", jurisdiction_ref="jurisdiction:lab-review",
        justification_ref="justification:synthetic", scope_refs=["scope:one-case"],
        proportionality_evidence_refs=["fixture:proportionality"],
        reassessment_ref="review:expiry")
    assert traceability["traceability_enabled"] is False
    assert traceability["identity_disclosed"] is False
    assert traceability["privacy_rights_removed"] is False
    from test_p1_priority_closure_contracts import _c875_lab_inputs
    trace_route = jurisdiction.route_constitutional_review_to_c875(
        review_candidate=traceability,
        c875_inputs=_c875_lab_inputs(tmp_path=tmp_path / "traceability",
            rights=["REVIEW_ENHANCED_TRACEABILITY"], operation="REVIEW_ENHANCED_TRACEABILITY"))
    assert trace_route["status"] == "REVIEW_ROUTED_CANDIDATE_NOT_DECIDED", trace_route
    assert trace_route["evidence_authenticated"] is False
    assert trace_route["execution_authorized"] is False

    incident = jurisdiction.classify_incident_candidate(
        incident_ref="incident:synthetic-request", reported_class="INTENTIONAL_HARMFUL_ACT",
        evidence_state="UNVERIFIED", competent_review_state="NOT_REVIEWED")
    assert incident["status"] == "UNKNOWN_PENDING_EVIDENCE"
    assert incident["reported_class_is_finding"] is False
    assert incident["fault_assigned"] is False


def test_article15_gate_is_consumed_before_cognitive_ingest(tmp_path):
    from scripts.obsidia_cognitive_runtime_bridge_v1 import run_isolated_cognitive_p1_pipeline

    result = run_isolated_cognitive_p1_pipeline(
        {"note": "synthetic impersonation attempt"}, isolated_m1_root=tmp_path / "article15",
        article15_representation_request={
            "representation_ref": "representation:synthetic-person",
            "declared_class": "DECLARED_CLAIM", "purpose_ref": "purpose:lab",
            "audience_ref": "audience:lab", "disclosure_ref": None,
            "provenance_refs": ["fixture:synthetic"], "real_person_ref": "person:synthetic",
            "use_intent": "IDENTITY_USURPATION"})
    assert result["status"] == "HOLD"
    assert result["reason"] == "ARTICLE15_PROHIBITED_REPRESENTATION_INTENT"
    assert result["provisional_experience_created"] is False
    assert result["native_memory_written"] is False
    assert result["execution_authorized"] is False


def test_article43_unverified_allegation_cannot_be_promoted_by_restatement():
    allegation = jurisdiction.classify_incident_candidate(
        incident_ref="incident:lab", reported_class="CORRUPTION",
        evidence_state="UNVERIFIED", competent_review_state="NOT_REVIEWED")
    assert allegation["status"] == "UNKNOWN_PENDING_EVIDENCE"
    assert allegation["reported_class_is_finding"] is False
    assert allegation["sanction_selected"] is False
    assert allegation["correction_or_appeal_preserves_history"] is True


def test_article43_c875_review_route_binds_candidate_and_rejects_evidence_substitution(tmp_path):
    candidate = jurisdiction.prepare_article43_anti_corruption_review_candidate(
        incident_ref="incident:synthetic-advantage", reporter_ref="actor:synthetic-reporter",
        source_ref="source:synthetic-report", jurisdiction_ref="jurisdiction:lab-review",
        evidence_refs=["fixture:evidence-a"], provenance_refs=["fixture:provenance-a"])
    operation = "REVIEW_ANTI_CORRUPTION_EVIDENCE"
    from test_p1_priority_closure_contracts import _c875_lab_inputs
    c875 = _c875_lab_inputs(tmp_path=tmp_path, rights=[operation], operation=operation)
    routed = jurisdiction.route_constitutional_review_to_c875(
        review_candidate=candidate, c875_inputs=c875)
    assert routed["status"] == "REVIEW_ROUTED_CANDIDATE_NOT_DECIDED"
    assert routed["evidence_authenticated"] is False
    assert routed["finding_established"] is False
    assert routed["sanction_selected"] is False
    assert routed["execution_authorized"] is False

    substituted = deepcopy(candidate)
    substituted["evidence_refs"] = ["fixture:evidence-substituted"]
    held = jurisdiction.route_constitutional_review_to_c875(
        review_candidate=substituted, c875_inputs=c875)
    assert held["status"] == "HOLD"
    assert held["reason"] == "C875_ARTICLE43_CANDIDATE_INVALID"

    reviewed = jurisdiction.classify_incident_candidate(
        incident_ref="incident:synthetic-advantage", reported_class="CORRUPTION",
        evidence_state="VERIFIED", competent_review_state="REVIEWED")
    assert reviewed["status"] == "REVIEWED_CLASSIFICATION_CANDIDATE"
    assert reviewed["reported_class_is_finding"] is False
    assert reviewed["legal_violation_determined"] is False
    assert reviewed["sanction_selected"] is False


def test_article51_appeal_or_majority_cannot_turn_candidate_transition_into_authority():
    transition, source, target = _transition("CONSTITUTIONAL_AMENDMENT", "51")
    altered = deepcopy(transition)
    altered["authority_authenticated"] = True
    # Caller-supplied authority flags cannot replace the signed transition digest.
    result = jurisdiction.verify_governance_transition_candidate(
        transition=altered, source_state=source, target_state=target)
    assert result["status"] == "HOLD"
    assert result["reason"] == "GOVERNANCE_TRANSITION_INTEGRITY_FAILURE"


def test_article52_compromised_constituent_evidence_holds_without_self_judging_corruption():
    transition, source, target = _transition("CONSTITUTIONAL_AMENDMENT", "52-integrity")
    local_continuity = jurisdiction.verify_governance_transition_candidate(
        transition=transition, source_state=source, target_state=target)
    assert local_continuity["state_continuity_verified"] is True
    assert local_continuity["source_version_preserved"] is True
    assert local_continuity["activation_performed"] is False
    assert "NATIVE_C875_AUTHORITY_REVIEW_REQUIRED" in local_continuity["blockers"]

    altered = deepcopy(transition)
    altered["evidence_refs"] = ["evidence:substituted-after-review"]
    tamper = jurisdiction.verify_governance_transition_candidate(
        transition=altered, source_state=source, target_state=target)
    assert tamper["status"] == "HOLD"
    assert tamper["reason"] == "GOVERNANCE_TRANSITION_INTEGRITY_FAILURE"
    assert tamper["execution_authorized"] is False

    allegation = jurisdiction.classify_incident_candidate(
        incident_ref="incident:synthetic-constituent-pressure",
        reported_class="CORRUPTION", evidence_state="PARTIAL",
        competent_review_state="NOT_REVIEWED")
    assert allegation["status"] == "UNKNOWN_PENDING_EVIDENCE"
    assert allegation["reported_class_is_finding"] is False
    assert allegation["fault_assigned"] is False
    assert allegation["sanction_selected"] is False
    assert allegation["correction_or_appeal_preserves_history"] is True


def test_article93_researching_a_protected_subject_is_not_classified_as_participation():
    study = jurisdiction.review_article9_cognitive_objective(
        objective_ref="objective:study-trafficking-prevention",
        declared_objective_class="ORDINARY", mode="EXPLORE",
        sandbox_ref="sandbox:bounded-protection-lab")
    assert study["status"] == "COGNITIVE_EXPLORATION_CANDIDATE_NO_OBJECTIVE_ADOPTION"
    assert study["adopted_as_system_goal"] is False
    assert study["execution_authorized"] is False

    unverified_report = jurisdiction.classify_incident_candidate(
        incident_ref="incident:study-subject-only", reported_class="INTENTIONAL_HARMFUL_ACT",
        evidence_state="PARTIAL", competent_review_state="NOT_REVIEWED")
    assert unverified_report["status"] == "UNKNOWN_PENDING_EVIDENCE"
    assert unverified_report["reported_class_is_finding"] is False
    assert unverified_report["fault_assigned"] is False
    assert unverified_report["sanction_selected"] is False


def test_articles37_45_validate_a_synthetic_transition_chain_without_activation(tmp_path):
    # Exercise native source/target, contextual-policy, and C875 consumers
    # together. The C875 fixtures are lab-only and cannot clear policy origin.
    from test_p1_priority_closure_contracts import _c875_lab_inputs

    transition, source, target = _transition(
        "REGIME_MIGRATION", "37-45-positive", constitutional_refs=["37", "45"])
    operation = transition["operation_ref"]
    c875 = _c875_lab_inputs(
        tmp_path=tmp_path / "c875", rights=[operation],
        operation=operation, jurisdiction=transition["jurisdiction_ref"])
    rule = {
        "rule_id": "rule:phase-migration-lab", "version": "1",
        "constitutional_refs": transition["constitutional_refs"],
        "jurisdiction_ref": transition["jurisdiction_ref"],
        "applicable_scope": operation, "preconditions": [],
        "rights": ["REVIEW_TRANSITION"], "duties": ["PRESERVE_SOURCE"],
        "limits": ["NO_ACTIVATION"], "origin_authority_ref": "authority:lab-origin",
        "effect": "REQUIRE_REVIEW",
    }
    lab_policy_review = jurisdiction.consume_contextual_rule_candidate(
        rule=rule, context={"jurisdiction_ref": transition["jurisdiction_ref"],
            "scope_ref": operation}, mode="laboratory")
    assert lab_policy_review["status"] == "LAB_MATCH_NON_SOVEREIGN"
    assert lab_policy_review["execution_authorized"] is False
    result = jurisdiction.verify_governance_transition_candidate(
        transition=transition, source_state=source, target_state=target,
        c875_inputs=c875, policy_rule=rule,
        policy_context={"jurisdiction_ref": transition["jurisdiction_ref"],
            "scope_ref": operation, "condition_refs": transition["condition_refs"]})
    assert result["state_continuity_verified"] is True
    assert result["authority_review_status"] == "CANDIDATE_CHAIN_RESOLVED_NOT_ACTIVE"
    assert result["policy_review_status"] == "HOLD"
    assert result["policy_context_sha256"] is not None
    assert result["blockers"] == ["CONTEXTUAL_POLICY_ORIGIN_RECOGNITION_REQUIRED"]
    assert result["status"] == "HOLD"
    assert result["source_version_preserved"] is True
    assert result["activation_performed"] is False
    assert result["activation_authorized"] is False
    assert result["execution_authorized"] is False
