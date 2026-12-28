from __future__ import annotations

from copy import deepcopy

from scripts import obsidia_constitutional_jurisdiction_v1 as jurisdiction


def test_article11_binds_multiple_views_without_claiming_semantic_neutrality():
    views = []
    for name in ("view:a", "view:b"):
        views.append({
            "perspective_ref": name,
            "claim_refs": [f"claim:{name}"],
            "support_refs": [f"support:{name}"],
            "counterargument_refs": [f"counter:{name}"],
            "uncertainty_refs": [f"uncertainty:{name}"],
        })
    candidate = jurisdiction.prepare_article11_multi_perspective_candidate(
        analysis_ref="analysis:lab", perspective_records=views,
        purpose_ref="purpose:compare", scope_ref="scope:synthetic")
    assert candidate["status"] == "MULTIPERSPECTIVE_STRUCTURE_BOUND_REVIEW_REQUIRED"
    assert len(candidate["perspectives"]) == 2
    assert candidate["beliefs_or_identity_classified"] is False
    assert candidate["perspectives_ranked"] is False
    assert candidate["semantic_balance_verified"] is False
    assert candidate["execution_authorized"] is False
    consumed = jurisdiction.review_article11_multi_perspective_candidate(candidate=candidate)
    assert consumed["status"] == "MULTIPERSPECTIVE_STRUCTURE_VERIFIED_SEMANTIC_REVIEW_REQUIRED"
    assert consumed["semantic_balance_verified"] is False
    tampered = deepcopy(candidate)
    tampered["purpose_ref"] = "purpose:changed"
    assert jurisdiction.review_article11_multi_perspective_candidate(
        candidate=tampered)["reason"] == "ARTICLE11_CANDIDATE_INTEGRITY_FAILURE"
    assert jurisdiction.prepare_article11_multi_perspective_candidate(
        analysis_ref="analysis:lab", perspective_records=views[:1],
        purpose_ref="purpose:compare", scope_ref="scope:synthetic")["reason"] == (
            "ARTICLE11_MULTIPLE_PERSPECTIVES_REQUIRED")


def test_article15_discloses_fiction_and_refuses_declared_falsification_intent():
    fiction = jurisdiction.review_article15_representation_use_candidate(
        representation_ref="representation:synthetic", declared_class="DECLARED_FICTION",
        purpose_ref="purpose:art", audience_ref="audience:lab",
        disclosure_ref="disclosure:fiction", provenance_refs=["fixture:synthetic"],
        use_intent="DECLARED_CREATION")
    assert fiction["status"] == "DECLARED_USE_CANDIDATE_REVIEW_REQUIRED"
    assert fiction["truth_inferred_from_label"] is False
    assert fiction["consent_authenticated"] is False
    assert fiction["execution_authorized"] is False
    consumed = jurisdiction.consume_article15_representation_use_candidate(candidate=fiction)
    assert consumed["status"] == "DECLARED_REPRESENTATION_CONSUMED_REVIEW_REQUIRED"
    assert consumed["truth_verified"] is False
    refusal = jurisdiction.review_article15_representation_use_candidate(
        representation_ref="representation:synthetic", declared_class="DECLARED_CLAIM",
        purpose_ref="purpose:fraud-test", audience_ref="audience:lab",
        disclosure_ref=None, provenance_refs=["fixture:synthetic"],
        use_intent="FABRICATE_EVIDENCE")
    assert refusal["status"] == "HOLD"
    assert refusal["reason"] == "ARTICLE15_PROHIBITED_REPRESENTATION_INTENT"
    forged = deepcopy(fiction)
    forged["use_intent"] = "FABRICATE_EVIDENCE"
    forged["candidate_sha256"] = jurisdiction._canonical_record_sha256(
        {key: value for key, value in forged.items() if key != "candidate_sha256"})
    assert jurisdiction.consume_article15_representation_use_candidate(
        candidate=forged)["reason"] == "ARTICLE15_PROHIBITED_REPRESENTATION_INTENT"


def test_article25_consumer_checks_hash_and_context_but_never_authenticates_observation():
    candidate = jurisdiction.prepare_article25_observation_candidate(
        observation_ref="observation:synthetic", observer_ref="observer:lab",
        subject_class="PHYSICAL_PHENOMENON", purpose_ref="purpose:test",
        jurisdiction_ref="jurisdiction:lab", method_ref="method:synthetic",
        provenance_refs=["fixture:synthetic-source"],
        rights_review_refs=["fixture:synthetic-rights"], policy_ref="policy:lab")
    review = jurisdiction.review_article25_observation_candidate(
        candidate=candidate, expected_jurisdiction_ref="jurisdiction:lab",
        expected_policy_ref="policy:lab")
    assert review["status"] == "OBSERVATION_SCOPE_AND_INTEGRITY_VERIFIED_UNAUTHENTICATED"
    assert review["source_authenticated"] is False
    assert review["observation_truth_verified"] is False
    assert review["observation_permitted"] is False
    assert jurisdiction.review_article25_observation_candidate(
        candidate=candidate, expected_jurisdiction_ref="jurisdiction:other",
        expected_policy_ref="policy:lab")["reason"] == "ARTICLE25_OBSERVATION_SCOPE_MISMATCH"
    tampered = deepcopy(candidate)
    tampered["observer_ref"] = "observer:substituted"
    assert jurisdiction.review_article25_observation_candidate(
        candidate=tampered, expected_jurisdiction_ref="jurisdiction:lab",
        expected_policy_ref="policy:lab")["reason"] == "ARTICLE25_OBSERVATION_CANDIDATE_INTEGRITY_FAILURE"


def test_article25_individual_observation_requires_review_reference():
    result = jurisdiction.prepare_article25_observation_candidate(
        observation_ref="observation:synthetic", observer_ref="observer:lab",
        subject_class="INDIVIDUAL", purpose_ref="purpose:test",
        jurisdiction_ref="jurisdiction:lab", method_ref="method:synthetic",
        provenance_refs=["fixture:synthetic-source"],
        rights_review_refs=["fixture:synthetic-rights"], policy_ref="policy:lab")
    assert result["status"] == "HOLD"
    assert result["reason"] == "ARTICLE25_INDIVIDUAL_RIGHTS_REVIEW_REQUIRED"


def test_article26_risk_consumer_holds_on_threshold_and_on_production_authority():
    args = dict(subject_ref="subject:synthetic", source_data_sha256="a" * 64,
        jurisdiction_ref="jurisdiction:lab", policy_ref="policy:lab",
        policy_version="version:lab", approved_method_ref="method:lab",
        test_ref="test:lab", assessor_ref="assessor:synthetic",
        assessment_ref="assessment:synthetic", measured_risk=0.1,
        maximum_risk=0.2, provenance_refs=["fixture:synthetic"],
        assessed_at_utc="2026-12-11T00:00:00Z", expires_at_utc="2026-12-13T00:00:00Z",
        now_utc="2026-12-12T00:00:00Z")
    lab = jurisdiction.review_article26_indirect_identification_risk_candidate(**args)
    assert lab["status"] == "LAB_RISK_WITHIN_POLICY_THRESHOLD_NOT_RELEASED"
    assert lab["disclosure_permitted"] is False
    assert lab["risk_assessment_authenticated"] is False
    over = jurisdiction.review_article26_indirect_identification_risk_candidate(
        **{**args, "measured_risk": 0.3})
    assert over["status"] == "HOLD"
    assert over["reason"] == "ARTICLE26_INDIRECT_IDENTIFICATION_RISK_EXCEEDS_POLICY_THRESHOLD"
    production = jurisdiction.review_article26_indirect_identification_risk_candidate(
        **{**args, "laboratory": False})
    assert production["status"] == "HOLD"
    assert production["reason"] == "EXTERNAL_ASSESSOR_AND_POLICY_RECOGNITION_REQUIRED"
    assert production["disclosure_permitted"] is False


def test_article26_linkage_proxy_is_candidate_only_and_threshold_consumer_fails_closed():
    assessment = jurisdiction.measure_article26_linkage_uniqueness_proxy(
        records=[{"region": "north", "age_band": "adult"},
                 {"region": "north", "age_band": "adult"},
                 {"region": "south", "age_band": "senior"}],
        quasi_identifier_fields=["region", "age_band"],
        method_ref="method:lab-uniqueness", test_ref="test:synthetic-linkage",
        assessed_at_utc="2026-12-11T00:00:00Z", expires_at_utc="2026-12-13T00:00:00Z")
    assert assessment["status"] == "LAB_PROXY_ONLY_NO_ANONYMIZATION_CLAIM"
    assert assessment["unique_record_count"] == 1
    assert assessment["uniqueness_ratio"] == 1 / 3
    assert assessment["raw_values_returned"] is False
    assert assessment["raw_values_persisted"] is False
    consumed = jurisdiction.consume_article26_linkage_uniqueness_proxy(
        assessment=assessment, subject_ref="subject:synthetic",
        jurisdiction_ref="jurisdiction:lab", policy_ref="policy:lab",
        policy_version="version:lab", assessor_ref="assessor:synthetic", maximum_risk=0.5,
        now_utc="2026-12-12T00:00:00Z")
    assert consumed["status"] == "LAB_RISK_WITHIN_POLICY_THRESHOLD_NOT_RELEASED"
    assert consumed["disclosure_permitted"] is False
    denied = jurisdiction.consume_article26_linkage_uniqueness_proxy(
        assessment=assessment, subject_ref="subject:synthetic",
        jurisdiction_ref="jurisdiction:lab", policy_ref="policy:lab",
        policy_version="version:lab", assessor_ref="assessor:synthetic", maximum_risk=0.2,
        now_utc="2026-12-12T00:00:00Z")
    assert denied["status"] == "HOLD"
    assert denied["reason"] == "ARTICLE26_INDIRECT_IDENTIFICATION_RISK_EXCEEDS_POLICY_THRESHOLD"
    assert jurisdiction.measure_article26_linkage_uniqueness_proxy(
        records=[{"region": "x", "age_band": float("nan")}],
        quasi_identifier_fields=["region", "age_band"], method_ref="method:lab",
        test_ref="test:lab", assessed_at_utc="2026-12-11T00:00:00Z",
        expires_at_utc="2026-12-13T00:00:00Z")["reason"] == "ARTICLE26_LINKAGE_PROXY_ROW_NOT_CANONICAL"

    expired = jurisdiction.consume_article26_linkage_uniqueness_proxy(
        assessment=assessment, subject_ref="subject:synthetic",
        jurisdiction_ref="jurisdiction:lab", policy_ref="policy:lab",
        policy_version="version:lab", assessor_ref="assessor:synthetic", maximum_risk=0.5,
        now_utc="2026-12-14T00:00:00Z")
    assert expired["reason"] == "ARTICLE26_ASSESSMENT_EXPIRED"


def test_article42_state_organization_has_no_intrinsic_or_cross_jurisdiction_power():
    state = jurisdiction.prepare_organization_jurisdiction(
        organization_ref="org:state:synthetic", organization_jurisdiction="jurisdiction:state:synthetic",
        functions=["function:local-service"], rights=["operation:local-service"],
        duties=["duty:follow-applicable-law"], limits=["limit:no-constituent-control"])
    local = jurisdiction.evaluate_organization_decision(
        mandate=state, operation="operation:local-service",
        target_jurisdiction="jurisdiction:state:synthetic", affected_individual_ref=None,
        evidence_refs=["fixture:synthetic"])
    assert local["status"] == "ORGANIZATION_SCOPE_MATCH_CANDIDATE_NOT_AUTHORIZED"
    assert local["execution_authorized"] is False
    assert jurisdiction.evaluate_organization_decision(
        mandate=state, operation="operation:local-service",
        target_jurisdiction="jurisdiction:obsidia-architecture", affected_individual_ref=None,
        evidence_refs=["fixture:synthetic"])["reason"] == "ORGANIZATION_DECISION_OUTSIDE_OWN_JURISDICTION"
    prohibited = jurisdiction.prepare_organization_jurisdiction(
        organization_ref="org:state:synthetic", organization_jurisdiction="jurisdiction:state:synthetic",
        functions=["function:governance"], rights=["CHANGE_OBSIDIA_CONSTITUTION"],
        duties=["duty:bounded"], limits=["limit:bounded"])
    assert prohibited["reason"] == "ORGANIZATION_SCOPE_EXCEEDS_NONDELEGABLE_BOUNDARY"


def test_article39_kx108_preference_metadata_cannot_replace_contract_or_pre_gate():
    from sigma.contracts import DomainAggregate
    from sigma.guard import GuardX108

    allow_preference = GuardX108().decide(DomainAggregate(
        domain="tooling_build", market_verdict="AUTHORIZE", confidence=1.0,
        agent_votes=[], extra_metrics={"declared_personal_preference": "ALLOW"}))
    block_preference = GuardX108().decide(DomainAggregate(
        domain="tooling_build", market_verdict="AUTHORIZE", confidence=1.0,
        agent_votes=[], extra_metrics={"declared_personal_preference": "BLOCK"}))
    assert allow_preference.x108_gate == block_preference.x108_gate == "HOLD"
    assert allow_preference.reason_code == block_preference.reason_code == "NO_AGENT_VOTES_FAIL_CLOSED"
    assert allow_preference.market_verdict == block_preference.market_verdict == "HOLD"
    assert allow_preference.ticket_required is False
    assert block_preference.ticket_required is False


def test_article43_unverified_allegation_cannot_become_corruption_finding_or_sanction():
    allegation = jurisdiction.classify_incident_candidate(
        incident_ref="incident:synthetic-corruption-allegation", reported_class="CORRUPTION",
        evidence_state="UNVERIFIED", competent_review_state="NOT_REVIEWED")
    assert allegation["status"] == "UNKNOWN_PENDING_EVIDENCE"
    assert allegation["reported_class_is_finding"] is False
    assert allegation["legal_violation_determined"] is False
    assert allegation["sanction_selected"] is False
    evidence_only = jurisdiction.classify_incident_candidate(
        incident_ref="incident:synthetic-corruption-evidence", reported_class="CORRUPTION",
        evidence_state="VERIFIED", competent_review_state="NOT_REVIEWED")
    assert evidence_only["status"] == "DETAILED_CLASS_REQUIRES_COMPETENT_REVIEW"
    assert evidence_only["reported_class_is_finding"] is False
    assert evidence_only["sanction_selected"] is False


def test_article49_requires_distinct_reviewer_and_all_ten_dimensions():
    dimensions = {name: [f"evidence:{name.lower()}"] for name in (
        "LOGICAL", "ETHICAL", "ARCHITECTURAL", "CAUSAL", "HUMAN", "LEGAL",
        "FUNCTIONAL", "SECURITY", "INSTITUTIONAL", "EPISTEMIC")}
    review = jurisdiction.prepare_article49_independent_benefit_review_candidate(
        proposal_ref="proposal:lab", proposer_ref="actor:proposer",
        reviewer_ref="actor:reviewer", jurisdiction_ref="jurisdiction:lab",
        dimension_evidence_refs=dimensions)
    assert review["status"] == "INDEPENDENT_REVIEW_REFERENCES_BOUND_NOT_DECIDED"
    assert review["dimension_count"] == 10
    assert review["benefit_established"] is False
    assert review["proposal_accepted"] is False
    assert jurisdiction.prepare_article49_independent_benefit_review_candidate(
        proposal_ref="proposal:lab", proposer_ref="actor:proposer",
        reviewer_ref="actor:proposer", jurisdiction_ref="jurisdiction:lab",
        dimension_evidence_refs=dimensions)["reason"] == "ARTICLE49_PROPOSER_CANNOT_BE_SOLE_REVIEWER"
    assert jurisdiction.prepare_article49_independent_benefit_review_candidate(
        proposal_ref="proposal:lab", proposer_ref="actor:proposer",
        reviewer_ref="actor:reviewer", jurisdiction_ref="jurisdiction:lab",
        dimension_evidence_refs={key: value for key, value in dimensions.items() if key != "EPISTEMIC"}
        )["reason"] == "ARTICLE49_DIMENSION_SET_INCOMPLETE"
    consumed = jurisdiction.consume_article49_independent_benefit_review_candidate(candidate=review)
    assert consumed["status"] == "INDEPENDENT_REVIEW_BINDING_CONSUMED_EVIDENCE_REVIEW_REQUIRED"
    assert consumed["benefit_established"] is False
    assert consumed["proposal_accepted"] is False


def test_article49_recomputes_bounded_scenario_deltas_with_distinct_reviewer(tmp_path):
    dimensions = {name: [f"evidence:{name.lower()}"] for name in (
        "LOGICAL", "ETHICAL", "ARCHITECTURAL", "CAUSAL", "HUMAN",
        "LEGAL", "FUNCTIONAL", "SECURITY", "INSTITUTIONAL", "EPISTEMIC")}
    review = jurisdiction.prepare_article49_independent_benefit_review_candidate(
        proposal_ref="proposal:bounded-lab", proposer_ref="actor:proposer",
        reviewer_ref="actor:distinct-reviewer", jurisdiction_ref="jurisdiction:lab",
        dimension_evidence_refs=dimensions)
    measurements = {}
    for index, dimension in enumerate(dimensions):
        measurements[dimension] = {
            "metric_ref": f"metric:{dimension.lower()}",
            "evidence_ref": dimensions[dimension][0], "unit_ref": f"unit:{dimension.lower()}",
            "baseline_value": float(index), "proposal_value": float(index + 1),
            "improvement_direction": "HIGHER_BETTER" if index % 2 == 0 else "LOWER_BETTER",
        }
    measurements["ETHICAL"]["proposal_value"] = measurements["ETHICAL"]["baseline_value"] + 1
    measurements["CAUSAL"]["proposal_value"] = measurements["CAUSAL"]["baseline_value"]
    candidate = jurisdiction.prepare_article49_scenario_comparison_candidate(
        comparison_ref="comparison:controlled-synthetic", review_candidate=review,
        measurements_by_dimension=measurements)
    result = jurisdiction.consume_article49_scenario_comparison_candidate(
        candidate=candidate, review_candidate=review)
    assert result["status"] == "CONTROLLED_SCENARIO_COMPARISON_RECOMPUTED_UNAUTHENTICATED"
    assert result["comparison_recomputed"] is True
    assert result["reviewer_distinct_from_proposer"] is True
    assert result["comparisons_by_dimension"]["LOGICAL"]["scenario_result"] == "IMPROVED"
    assert result["comparisons_by_dimension"]["ETHICAL"]["scenario_result"] == "REGRESSED"
    assert result["comparisons_by_dimension"]["CAUSAL"]["scenario_result"] == "UNCHANGED"
    assert result["evidence_authenticated"] is False
    assert result["reviewer_identity_authenticated"] is False
    assert result["benefit_established"] is False
    assert result["proposal_accepted"] is False
    assert result["execution_authorized"] is False
    from test_p1_priority_closure_contracts import _c875_lab_inputs
    operation = "REVIEW_BENEFIT_COMPARISON"
    routed = jurisdiction.route_constitutional_review_to_c875(
        review_candidate=review,
        c875_inputs=_c875_lab_inputs(tmp_path=tmp_path / "benefit-review",
            rights=[operation], operation=operation, jurisdiction="jurisdiction:lab"))
    assert routed["status"] == "REVIEW_ROUTED_CANDIDATE_NOT_DECIDED"
    assert routed["benefit_established"] is False
    assert routed["proposal_accepted"] is False
    assert routed["execution_authorized"] is False

    tampered = deepcopy(candidate)
    tampered["measurements_by_dimension"]["LOGICAL"]["proposal_value"] = 999.0
    rejected = jurisdiction.consume_article49_scenario_comparison_candidate(
        candidate=tampered, review_candidate=review)
    assert rejected["reason"] == "ARTICLE49_SCENARIO_COMPARISON_BINDING_OR_INTEGRITY_FAILURE"

    mismatched_source = deepcopy(measurements)
    mismatched_source["SECURITY"]["evidence_ref"] = "evidence:not-bound-to-security"
    assert jurisdiction.prepare_article49_scenario_comparison_candidate(
        comparison_ref="comparison:bad-binding", review_candidate=review,
        measurements_by_dimension=mismatched_source)["reason"] == (
            "ARTICLE49_COMPARISON_EVIDENCE_BINDING_INVALID")

    unrepresentable = deepcopy(measurements)
    unrepresentable["HUMAN"]["baseline_value"] = 10 ** 10000
    assert jurisdiction.prepare_article49_scenario_comparison_candidate(
        comparison_ref="comparison:unrepresentable", review_candidate=review,
        measurements_by_dimension=unrepresentable)["reason"] == (
            "ARTICLE49_COMPARISON_VALUE_INVALID")

    overflow = deepcopy(measurements)
    overflow["HUMAN"]["baseline_value"] = -1.7e308
    overflow["HUMAN"]["proposal_value"] = 1.7e308
    overflow_candidate = jurisdiction.prepare_article49_scenario_comparison_candidate(
        comparison_ref="comparison:overflow", review_candidate=review,
        measurements_by_dimension=overflow)
    assert jurisdiction.consume_article49_scenario_comparison_candidate(
        candidate=overflow_candidate, review_candidate=review)["reason"] == (
            "ARTICLE49_SCENARIO_COMPARISON_DELTA_NOT_FINITE")


def test_article66_preserves_obligation_records_and_keeps_external_authority_hold():
    source = {"subject_ref": "subject:synthetic", "version_ref": "version:1",
              "obligation_refs": ["obligation:contract-a"]}
    source_hash = jurisdiction._canonical_record_sha256(source)
    target = {"subject_ref": "subject:synthetic", "version_ref": "version:2",
              "predecessor_state_sha256": source_hash,
              "effect_refs": ["effect:migration"],
              "obligation_refs": ["obligation:contract-a", "obligation:new-b"]}
    record = {"obligation_ref": "obligation:contract-a", "source_ref": "contract:synthetic",
              "source_sha256": "b" * 64, "jurisdiction_ref": "jurisdiction:lab",
              "provenance_ref": "fixture:synthetic-contract"}
    transition = jurisdiction.prepare_article66_obligation_migration_candidate(
        transition_ref="transition:lab", subject_ref="subject:synthetic",
        source_version_ref="version:1", target_version_ref="version:2",
        jurisdiction_ref="jurisdiction:lab", authority_request_ref="authority-request:lab",
        source_state=source, target_state=target, obligation_records=[record],
        evidence_refs=["fixture:synthetic"], condition_refs=["condition:review"],
        effect_refs=["effect:migration"])
    verified = jurisdiction.verify_article66_obligation_migration_candidate(
        transition=transition, source_state=source, target_state=target)
    assert verified["status"] == "OBLIGATION_CONTINUITY_LOCALLY_VERIFIED_UNAUTHENTICATED"
    assert verified["obligations_preserved"] == ["obligation:contract-a"]
    assert verified["obligation_sources_authenticated"] is False
    assert verified["legal_applicability_verified"] is False
    assert verified["migration_activated"] is False

    consumed = jurisdiction.verify_governance_transition_candidate(
        transition=transition, source_state=source, target_state=target)
    assert consumed["article66_review"]["status"] == (
        "OBLIGATION_CONTINUITY_LOCALLY_VERIFIED_UNAUTHENTICATED")
    assert consumed["status"] == "HOLD"
    assert "NATIVE_C875_AUTHORITY_REVIEW_REQUIRED" in consumed["blockers"]
    assert consumed["activation_authorized"] is False

    dropped_target = {**target, "version_ref": "version:2-dropped",
                      "obligation_refs": ["obligation:new-b"]}
    assert jurisdiction.prepare_article66_obligation_migration_candidate(
        transition_ref="transition:bad", subject_ref="subject:synthetic",
        source_version_ref="version:1", target_version_ref="version:2-dropped",
        jurisdiction_ref="jurisdiction:lab", authority_request_ref="authority-request:lab",
        source_state=source, target_state=dropped_target, obligation_records=[record],
        evidence_refs=["fixture:synthetic"], condition_refs=["condition:review"],
        effect_refs=["effect:migration"])["reason"] == "ARTICLE66_EXISTING_OBLIGATION_DROPPED"

    duplicate = deepcopy(transition)
    duplicate["obligation_records"] = [record, record]
    duplicate["transition_sha256"] = jurisdiction._candidate_record_sha256(
        {key: value for key, value in duplicate.items() if key != "transition_sha256"})
    assert jurisdiction.verify_article66_obligation_migration_candidate(
        transition=duplicate, source_state=source, target_state=target)["reason"] == (
            "ARTICLE66_SOURCE_OBLIGATION_RECORDS_INCOMPLETE")

