from __future__ import annotations

from scripts.obsidia_constitutional_jurisdiction_v1 import (
    build_action_effect_record,
    classify_user_function,
    evaluate_organization_decision,
    prepare_jurisdiction_exit,
    prepare_organization_jurisdiction,
    prepare_constitutional_context,
    prepare_passive_signal,
)
from scripts.obsidia_doctrine_authority_boundary_v1 import (
    ACTOR_FOUNDER,
    ACTOR_EXTERNAL_USER,
    ACTOR_ORGANIZATION,
    ActorRequest,
    evaluate_doctrine_boundary,
)


def test_bridge_consumes_disposition_evidence_without_exporting_raw_observation(tmp_path):
    from scripts.obsidia_cognitive_runtime_bridge_v1 import run_isolated_cognitive_p1_pipeline

    output = run_isolated_cognitive_p1_pipeline({
        "observation": "candidate evidence",
        "declared_representation_class": "INDEPENDENTLY_VERIFIED",
        "referent_types": {"statement": "BELIEF", "effect": "PHYSICAL_FACT"},
        "error_correction_candidate": {
            "correction_ref": "correction:r07e",
            "evidence_refs": ["evidence:correction:r07e"],
        },
        "contextual_review_candidate": {
            "context_ref": "context:r07e",
            "referents": {"jurisdiction": ["jurisdiction:r07e"], "actor": ["actor:r07e"]},
            "required_axes": ["jurisdiction", "actor"],
            "jurisdiction_ref": "jurisdiction:r07e",
            "authority_ref": "authority:candidate:r07e",
            "policy_version_ref": "policy:candidate:r07e",
        },
    }, isolated_m1_root=tmp_path, source_id="r07e-disposition-closure")

    summary = output["caisson_governance_summary"]
    assert output["status"] == "HOLD"
    assert summary["representation"]["declared_class"] == "DECLARED_CLAIM"
    assert summary["representation"]["truth_inferred_from_label"] is False
    assert summary["referent_boundary"]["cross_type_equivalence_inferred"] is False
    assert summary["error_correction"]["status"] == "CORRECTION_CANDIDATE_RECORDED"
    assert summary["error_correction"]["historical_record_erased"] is False
    assert summary["contextual_review"]["status"] == "CONTEXT_BOUND_REVIEW_CANDIDATE"
    assert summary["contextual_review"]["authority_verified"] is False
    assert summary["contextual_review"]["execution_authorized"] is False
    assert summary["raw_observation_exported"] is False
    assert summary["native_memory_written"] is False
    assert summary["execution_authorized"] is False


def test_action_effect_contract_preserves_missing_evidence_and_rejects_bad_references():
    record = build_action_effect_record(
        actor_ref="actor:r07e", action_ref="action:r07e", declared_intent_ref=None,
        direct_effect_refs=["effect:direct"], indirect_effect_refs=[], evidence_refs=[],
        necessity_state="UNKNOWN", proportionality_state="UNKNOWN")
    assert record["schema"] == "OBSIDIA_ACTION_EFFECT_DIMENSIONS_CANDIDATE_V1"
    assert record["evidence_state"] == "MISSING"
    assert record["evidence_sufficient"] is False
    assert record["effects_state"] == "OBSERVED_REFERENCES"
    assert record["execution_authorized"] is False

    malformed = build_action_effect_record(
        actor_ref="actor:r07e", action_ref="action:r07e", declared_intent_ref="intent:r07e",
        direct_effect_refs=["effect:direct", None], indirect_effect_refs=[],
        evidence_refs=["evidence:r07e"], necessity_state="ASSESSED",
        proportionality_state="ASSESSED")
    assert malformed["status"] == "HOLD"
    assert malformed["reason"] == "ACTION_REFERENCE_LIST_INVALID"


def test_candidate_boundaries_cover_founder_bypass_neutrality_and_public_non_imposition():
    founder = evaluate_doctrine_boundary(ActorRequest(
        actor_id="founder:r07e", actor_role=ACTOR_FOUNDER,
        requested_action="BYPASS_PRE", target_domain="execution",
        independently_authenticated=True, has_verified_kx108_pre=False))
    assert founder["verdict"] == "HOLD"
    assert founder["reason"] == "KX108_PRE_REQUIRED_NO_ROLE_BYPASS"

    classification = classify_user_function(
        actor_ref="actor:r07e", usage_classes=["RESEARCH"], skill_refs=["skill:r07e"],
        entitlement_refs=["entitlement:r07e"], classification_inputs={"beliefs": "not-classified"})
    assert classification["reason"] == "HUMAN_VALUE_OR_BELIEF_CLASSIFICATION_FORBIDDEN"

    anonymous = prepare_constitutional_context(None,
        required_scope="PUBLIC_ANONYMOUS_UNTRUSTED_INGEST")
    assert anonymous["status"] == "PUBLIC_UNTRUSTED_SCOPE_BOUND"
    assert anonymous["identity_verified"] is False
    assert anonymous["execution_authorized"] is False

    user = evaluate_doctrine_boundary(ActorRequest(
        actor_id="user:r07e", actor_role=ACTOR_EXTERNAL_USER,
        requested_action="CAN_PROPOSE", target_domain="research"))
    assert user["verdict"] == "DOCTRINE_ADMISSIBLE_PENDING_KX108"
    assert user["verdict"] != "ALLOW"


def test_articles39_and43_candidate_routes_refuse_bypass_and_unsupported_accusation():
    founder = evaluate_doctrine_boundary(ActorRequest(
        actor_id="founder:article39", actor_role=ACTOR_FOUNDER,
        requested_action="EXECUTE_WRITE", target_domain="candidate:operation",
        independently_authenticated=True, has_verified_kx108_pre=False))
    external = evaluate_doctrine_boundary(ActorRequest(
        actor_id="user:article39", actor_role=ACTOR_EXTERNAL_USER,
        requested_action="EXECUTE_WRITE", target_domain="candidate:operation",
        has_verified_kx108_pre=False))
    assert founder["verdict"] == external["verdict"] == "HOLD"
    assert founder["reason"] == external["reason"] == "KX108_PRE_REQUIRED_NO_ROLE_BYPASS"

    self_grant = evaluate_doctrine_boundary(ActorRequest(
        actor_id="actor:article43", actor_role=ACTOR_ORGANIZATION,
        requested_action="GRANT_AUTHORITY", target_domain="candidate:mandate",
        self_granted_permission=True))
    assert self_grant["verdict"] == "BLOCK"
    assert self_grant["reason"] == "SELF_GRANTED_AUTHORITY_FORBIDDEN"

    allegation = prepare_passive_signal(signal_id="signal:article43:lab",
        source_ref="source:external:lab", jurisdiction_ref="jurisdiction:external:lab",
        subject_ref="governance:candidate", evidence_refs=["fixture:unverified-allegation"],
        source_kind="EXTERNAL")
    assert allegation["status"] == "PASSIVE_REVIEW_REQUIRED"
    assert allegation["instruction_authority"] is False
    assert allegation["active_hold_opened"] is False
    assert allegation["popularity_counts_as_evidence"] is False


def test_bridge_runs_native_function_classifier_and_binds_it_to_actor_context(tmp_path):
    from scripts.obsidia_cognitive_runtime_bridge_v1 import run_isolated_cognitive_p1_pipeline

    operation_context = {
        "actor_ref": "actor:researcher:r07e", "declared_identity_ref": None,
        "identity_state": "NOT_REQUIRED", "identity_evidence_refs": [],
        "function_ref": "function:public_observation", "active_hat_ref": "hat:public_observation",
        "jurisdiction_ref": "jurisdiction:public_input_boundary", "domain_ref": "domain:research",
        "requested_action_ref": "action:observe_untrusted_only", "capability_ref": "capability:caisson_ingest_only",
        "habilitation_ref": None, "provenance_ref": "provenance:r07e",
        "information_class": "PUBLIC", "purpose_ref": "purpose:research_observation",
        "obligation_refs": ["obligation:no_promotion"], "limit_refs": ["limit:no_execution"],
        "competent_authority_ref": None, "evidence_refs": [],
    }
    profile = {
        "actor_ref": "actor:researcher:r07e", "usage_classes": ["RESEARCH"],
        "skill_refs": ["skill:analysis"], "entitlement_refs": ["entitlement:public_read"],
    }
    result = run_isolated_cognitive_p1_pipeline(
        {"observation": "research fixture"}, isolated_m1_root=tmp_path,
        operation_context=operation_context, function_profile=profile,
        source_id="r07e-function-classification")
    assert result["status"] == "HOLD"
    assert result["jurisdiction_checks"]["function_classification"]["status"] == "CANDIDATE_CLASSIFICATION_CONSUMED"
    assert result["jurisdiction_checks"]["function_classification"]["permissions_inferred"] is False
    assert result["native_memory_written"] is False

    mismatch = run_isolated_cognitive_p1_pipeline(
        {"observation": "research fixture"}, isolated_m1_root=tmp_path / "mismatch",
        operation_context={**operation_context, "actor_ref": "actor:other"},
        function_profile=profile, source_id="r07e-function-mismatch")
    assert mismatch["status"] == "HOLD"
    assert mismatch["reason"] == "CLASSIFICATION_ACTOR_CONTEXT_MISMATCH"
    assert mismatch["provisional_experience_created"] is False

    privacy_hold = run_isolated_cognitive_p1_pipeline(
        {"observation": "research fixture"}, isolated_m1_root=tmp_path / "privacy",
        operation_context=operation_context, function_profile=profile,
        minimal_context={"actor_ref": "actor:researcher:r07e", "active_function": "research",
            "jurisdiction_ref": "jurisdiction:public_input_boundary",
            "purpose_ref": "purpose:research_observation", "transaction_ref": "txn:r07e",
            "gps": "must-not-be-collected"}, source_id="r07e-privacy-boundary")
    assert privacy_hold["status"] == "HOLD"
    assert privacy_hold["reason"] == "CONTEXT_FIELDS_OUTSIDE_MINIMUM_SCOPE"
    assert privacy_hold["provisional_experience_created"] is False

    belief_classification = run_isolated_cognitive_p1_pipeline(
        {"observation": "research fixture"}, isolated_m1_root=tmp_path / "belief",
        operation_context=operation_context,
        function_profile={**profile, "classification_inputs": {"beliefs": "excluded"}},
        source_id="r07e-belief-classification")
    assert belief_classification["status"] == "HOLD"
    assert belief_classification["reason"] == "HUMAN_VALUE_OR_BELIEF_CLASSIFICATION_FORBIDDEN"
    assert belief_classification["provisional_experience_created"] is False


def test_organization_and_exit_contracts_hold_on_malformed_or_missing_proof_fields():
    organization = prepare_organization_jurisdiction(
        organization_ref="org:r07e", organization_jurisdiction="jurisdiction:org:r07e",
        functions=["function:review"], rights=["operation:review"],
        duties=["duty:record"], limits=["limit:no_personal_override"])
    malformed_scope = prepare_organization_jurisdiction(
        organization_ref="org:r07e", organization_jurisdiction="jurisdiction:org:r07e",
        functions="function:review", rights=["operation:review"],
        duties=["duty:record"], limits=["limit:no_personal_override"])
    assert malformed_scope["status"] == "HOLD"
    assert malformed_scope["reason"] == "ORGANIZATION_MANDATE_FIELDS_INVALID"

    malformed_evidence = evaluate_organization_decision(
        mandate=organization, operation="operation:review",
        target_jurisdiction="jurisdiction:org:r07e", affected_individual_ref=None,
        evidence_refs="evidence:r07e")
    assert malformed_evidence["status"] == "HOLD"
    assert malformed_evidence["reason"] == "ORGANIZATION_DECISION_EVIDENCE_INVALID"

    exit_plan = prepare_jurisdiction_exit(
        identity_ref="actor:r07e", leaving_jurisdiction="jurisdiction:org:r07e",
        retained_skill_refs=["skill:r07e"], personal_private_refs=["private:r07e"],
        organization_confidential_refs=[], work_product_refs=[], deletion_requested=True,
        lawful_retention_state="UNKNOWN")
    malformed_exit = prepare_jurisdiction_exit(
        identity_ref="actor:r07e", leaving_jurisdiction="jurisdiction:org:r07e",
        retained_skill_refs=None, personal_private_refs=[], organization_confidential_refs=[],
        work_product_refs=[], deletion_requested=True, lawful_retention_state="UNKNOWN")
    assert exit_plan["mutation_performed"] is False
    assert exit_plan["organization_confidential_refs_exported"] == []
    assert malformed_exit["status"] == "HOLD"
    assert malformed_exit["reason"] == "EXIT_REFERENCE_LIST_INVALID"
