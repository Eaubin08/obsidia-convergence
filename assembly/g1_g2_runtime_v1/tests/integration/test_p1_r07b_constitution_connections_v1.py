from __future__ import annotations

from pathlib import Path

from scripts import obsidia_bounded_mission_v0 as mission
from scripts.obsidia_constitutional_jurisdiction_v1 import (
    Hat,
    build_action_effect_record,
    build_context_envelope,
    verify_action_effect_record,
    prepare_contextual_rule_candidate,
    consume_contextual_rule_candidate,
    classify_representation,
    classify_incident_candidate,
    classify_user_function,
    emit_readonly_architecture_signal,
    evaluate_causal_responsibility,
    evaluate_information_flow,
    lifecycle_effect,
    minimal_context_view,
    prepare_active_hold_request_from_signal,
    prepare_contextual_review,
    prepare_error_correction_record,
    prepare_jurisdiction_exit,
    prepare_organization_action_review,
    prepare_transaction_causal_trace,
    prepare_organization_jurisdiction,
    evaluate_organization_decision,
    prepare_passive_signal,
    preserve_referent_boundaries,
    route_passive_signal_to_sigma,
    select_hat,
)
from scripts.obsidia_os_authority_bindings_v1 import bind_candidate_artifact, inspect_native_bindings


def test_art20_classifies_usage_skills_entitlements_without_judging_person():
    result = classify_user_function(actor_ref="actor:test", usage_classes=["PERSONAL", "PROFESSIONAL"],
                                    skill_refs=["skill:one"], entitlement_refs=["entitlement:one"])
    assert result["dimensions_are_separate"] is True
    assert result["permissions_inferred"] is False
    rejected = classify_user_function(actor_ref="actor:test", usage_classes=["PERSONAL"],
                                      skill_refs=[], entitlement_refs=[],
                                      classification_inputs={"beliefs": "test-only"})
    assert rejected["reason"] == "HUMAN_VALUE_OR_BELIEF_CLASSIFICATION_FORBIDDEN"


def test_art59_62_one_hat_never_unions_another_jurisdictions_rights():
    hats = [Hat("employee", "org:one", ("read",), ("protect_org_data",)),
            Hat("personal", "person:alice", ("export_private",), ("protect_private_data",))]
    selected = select_hat(identity_ref="person:alice", hats=hats, function_ref="employee",
                          jurisdiction_ref="org:one", operation="export_private")
    assert selected["status"] == "HOLD"
    assert selected["reason"] == "OPERATION_OUTSIDE_SELECTED_HAT"
    assert "rights_union_performed" not in selected


def test_art61_63_67_68_confidentiality_and_cross_jurisdiction_flow_fail_closed():
    base = dict(source_jurisdiction="org:one", destination_jurisdiction="person:alice",
                information_class="ORGANIZATION_CONFIDENTIAL", purpose_ref="purpose:work",
                flow_grant="GRANTED", source_obligations="SATISFIED",
                destination_entitlement="entitlement:work")
    assert evaluate_information_flow(**base)["status"] == "CANDIDATE_FLOW_WITHIN_SCOPE"
    denied = evaluate_information_flow(**{**base, "flow_grant": "UNKNOWN"})
    assert denied["reason"] == "FLOW_GRANT_UNKNOWN"
    abstract = evaluate_information_flow(**{**base, "information_class": "GENERAL_ABSTRACTION",
        "destination_entitlement": None, "source_specific_details_present": True, "anonymized": True})
    assert abstract["reason"] == "ABSTRACTION_CONTAINS_SOURCE_SPECIFIC_DETAILS"


def test_art24_minimal_context_rejects_location_surveillance_fields():
    result = minimal_context_view({"actor_ref": "actor:test", "active_function": "personal",
        "jurisdiction_ref": "person:test", "purpose_ref": "purpose:answer",
        "transaction_ref": "txn:test", "gps": "synthetic-test-location"})
    assert result["status"] == "HOLD"
    assert result["reason"] == "CONTEXT_FIELDS_OUTSIDE_MINIMUM_SCOPE"
    assert "synthetic-test-location" not in str(result)


def test_art64_exit_keeps_identity_and_skills_but_never_exports_org_secrets():
    result = prepare_jurisdiction_exit(identity_ref="person:test", leaving_jurisdiction="org:former",
        retained_skill_refs=["skill:earned"], personal_private_refs=["private:memory"],
        organization_confidential_refs=["secret:org"], work_product_refs=["work:item"],
        deletion_requested=True, lawful_retention_state="UNKNOWN")
    assert result["identity_ref_retained"] == "person:test"
    assert result["skill_refs_retained"] == ["skill:earned"]
    assert result["organization_confidential_refs_exported"] == []
    assert result["deletion_request"] == "PENDING_RETENTION_REVIEW"
    assert result["mutation_performed"] is False


def test_art23_75_causal_record_preserves_both_delegator_and_delegate_contributions():
    result = evaluate_causal_responsibility(contributions=[
        {"actor_ref": "delegator", "causal_role": "conditions_set", "evidence_refs": ["fixture:e1"]},
        {"actor_ref": "delegate", "causal_role": "action_taken", "evidence_refs": ["fixture:e2"]},
    ])
    assert result["status"] == "CAUSAL_CHAIN_REPRESENTED_CANDIDATE"
    assert result["delegator_erasure"] is False and result["delegate_erasure"] is False
    assert result["equal_allocation_assumed"] is False
    assert result["legal_liability_determined"] is False
    signal = prepare_passive_signal(signal_id="sig:causal", source_ref="source:review",
        jurisdiction_ref="org:test", subject_ref="action:test", evidence_refs=["fixture:evidence"],
        source_kind="ORGANIZATION", causal_record=result)
    assert signal["causal_record_sha256"] == result["causal_evidence_sha256"]


def test_art12_23_75_causal_inputs_require_real_reference_lists():
    invalid_string_evidence = evaluate_causal_responsibility(contributions=[
        {"actor_ref": "actor:delegate", "causal_role": "action_taken",
         "evidence_refs": "reference:must-not-split"},
    ])
    assert invalid_string_evidence["status"] == "HOLD"
    assert invalid_string_evidence["reason"] == "CAUSAL_CONTRIBUTION_EVIDENCE_INCOMPLETE"
    invalid_reference = evaluate_causal_responsibility(contributions=[
        {"actor_ref": "actor:delegate", "causal_role": "action_taken",
         "evidence_refs": [" "]},
    ])
    assert invalid_reference["status"] == "HOLD"
    valid_binding = {"proposal_id": "proposal:fixture", "proposal_sha256": "sha256:proposal",
        "candidate_patch_sha256": "sha256:patch", "batch_execution_id": "batch:fixture",
        "child_execution_id": "child:fixture", "execution_authority_hash": "sha256:authority"}
    invalid_unknown_stages = prepare_transaction_causal_trace(
        transaction_binding=valid_binding,
        contributions=[{"actor_ref": "actor:delegate", "causal_role": "action_taken",
                        "evidence_refs": ["evidence:one"]}],
        unknown_stages="unknown")
    assert invalid_unknown_stages["status"] == "HOLD"
    assert invalid_unknown_stages["reason"] == "CAUSAL_TRACE_UNKNOWN_STAGE_INVALID"


def test_art12_effect_governance_binds_causality_context_law_and_authority_unknowns():
    axes = ["location", "space", "time", "circumstances", "rights_duties",
        "applicable_law", "competent_authorities", "affected_parties", "living_beings"]
    context = build_context_envelope(context_ref="context:article12:synthetic",
        referents={axis: [f"ref:{axis}:synthetic"] for axis in axes}, required_axes=axes)
    assert context["status"] == "CANDIDATE_CONTEXT_REFERENCES_COMPLETE"
    assert context["world_or_personal_data_collected"] is False

    categories = {key: [f"ref:effect:{key}"] for key in (
        "harm", "disadvantage", "nuisance", "abuse", "rights_violation",
        "legitimate_defense", "protection")}
    action = build_action_effect_record(actor_ref="actor:synthetic",
        action_ref="action:synthetic", declared_intent_ref="intent:declared-only",
        direct_effect_refs=["effect:direct"], indirect_effect_refs=["effect:indirect"],
        evidence_refs=["evidence:synthetic"], necessity_state="UNKNOWN",
        proportionality_state="UNASSESSED", effect_category_refs=categories)
    assert verify_action_effect_record(action)["status"] == "ACTION_EFFECT_RECORD_INTEGRITY_VERIFIED"
    assert action["effect_categories_are_findings"] is False
    assert action["legal_or_constitutional_violation_determined"] is False

    trace = prepare_transaction_causal_trace(
        transaction_binding={"proposal_id":"proposal:synthetic", "proposal_sha256":"sha256:proposal",
            "candidate_patch_sha256":"sha256:patch", "batch_execution_id":"batch:synthetic",
            "child_execution_id":"child:synthetic", "execution_authority_hash":"sha256:authority"},
        contributions=[{"actor_ref":"actor:system", "causal_role":"system_contribution",
            "evidence_refs":["evidence:system"]}, {"actor_ref":"actor:human",
            "causal_role":"request_contribution", "evidence_refs":["evidence:request"]}],
        unknown_stages=["external_fact_truth", "applicable_law_recognition", "authority_qualification"])
    assert trace["status"] == "TRANSACTION_BOUND_CAUSAL_TRACE_CANDIDATE"
    assert trace["causal_record"]["legal_liability_determined"] is False
    assert trace["responsibility_assigned"] is False and trace["execution_authorized"] is False
    assert set(trace["unknown_stages"]) == {
        "external_fact_truth", "applicable_law_recognition", "authority_qualification"}

    organization = prepare_organization_jurisdiction(organization_ref="org:synthetic",
        organization_jurisdiction="jurisdiction:synthetic-org", functions=["review"],
        rights=["review"], duties=["record_reasons"], limits=["no_personal_override"])
    review = prepare_organization_action_review(organization_context=organization,
        operation="review", target_jurisdiction="jurisdiction:synthetic-org",
        affected_individual_ref="person:synthetic", evidence_refs=["evidence:synthetic"],
        actor_ref="actor:synthetic", action_ref="action:synthetic",
        direct_effect_refs=["effect:direct"], indirect_effect_refs=["effect:indirect"],
        causal_contributions=[{"actor_ref":"org:synthetic", "causal_role":"conditions_set",
            "evidence_refs":["evidence:org"]}, {"actor_ref":"person:synthetic",
            "causal_role":"action_taken", "evidence_refs":["evidence:person"]}])
    assert review["status"] == "ORGANIZATION_ACTION_REVIEW_CANDIDATE_NOT_AUTHORIZED"
    assert review["causal_record"]["legal_liability_determined"] is False
    assert review["action_effect_record"]["execution_authorized"] is False
    outside = prepare_organization_action_review(organization_context=organization,
        operation="review", target_jurisdiction="person:outside-org",
        affected_individual_ref="person:synthetic", evidence_refs=["evidence:synthetic"],
        actor_ref="actor:synthetic", action_ref="action:outside",
        direct_effect_refs=["effect:direct"], indirect_effect_refs=[],
        causal_contributions=[{"actor_ref":"org:synthetic", "causal_role":"conditions_set",
            "evidence_refs":["evidence:org"]}])
    assert outside["reason"] == "ORGANIZATION_DECISION_OUTSIDE_OWN_JURISDICTION"


def test_art16_refusal_controls_own_contribution_without_surveillance_or_accusation():
    data_request = minimal_context_view({"actor_ref":"actor:synthetic", "active_function":"personal",
        "jurisdiction_ref":"person:synthetic", "purpose_ref":"purpose:answer",
        "transaction_ref":"transaction:synthetic", "gps":"location:synthetic"})
    assert data_request["status"] == "HOLD"
    assert data_request["reason"] == "CONTEXT_FIELDS_OUTSIDE_MINIMUM_SCOPE"
    assert "location:synthetic" not in str(data_request)
    minimal = minimal_context_view({"actor_ref":"actor:synthetic", "active_function":"personal",
        "jurisdiction_ref":"person:synthetic", "purpose_ref":"purpose:answer",
        "transaction_ref":"transaction:synthetic"})
    assert minimal["personal_data_collected"] is False
    assert minimal["location_surveillance_enabled"] is False

    belief = classify_user_function(actor_ref="actor:synthetic", usage_classes=["PERSONAL"],
        skill_refs=[], entitlement_refs=[], classification_inputs={"beliefs":"private synthetic opinion"})
    assert belief["reason"] == "HUMAN_VALUE_OR_BELIEF_CLASSIFICATION_FORBIDDEN"

    refusal_context = classify_incident_candidate(incident_ref="incident:refusal-only",
        reported_class="UNKNOWN", evidence_state="UNVERIFIED", competent_review_state="NOT_REVIEWED")
    assert refusal_context["status"] in {"UNKNOWN_PENDING_EVIDENCE", "CLASSIFICATION_UNRESOLVED"}
    assert refusal_context["fault_assigned"] is False
    assert refusal_context["sanction_selected"] is False

    signal = prepare_passive_signal(signal_id="signal:external-synthetic", source_ref="source:external",
        jurisdiction_ref="jurisdiction:synthetic", subject_ref="subject:protected-action",
        evidence_refs=["evidence:unverified-report"], content_ref="content:synthetic")
    assert signal["status"] == "PASSIVE_REVIEW_REQUIRED"
    assert signal["instruction_authority"] is False and signal["active_hold_opened"] is False
    assert signal["popularity_counts_as_evidence"] is False


def test_art99_contextual_rule_is_scoped_candidate_and_never_selects_penalty():
    rule = {"rule_id":"rule:synthetic-domain", "version":"1.0.0",
        "constitutional_refs":["article:99"], "jurisdiction_ref":"jurisdiction:synthetic-domain",
        "applicable_scope":"scope:synthetic-review", "preconditions":[
            {"field":"context_ref", "op":"PRESENT"}], "rights":[],
        "duties":["duty:review-context"], "limits":["limit:no-universal-offense", "limit:no-penalty"],
        "origin_authority_ref":"authority:unrecognized-lab", "effect":"REQUIRE_REVIEW"}
    context = {"jurisdiction_ref":"jurisdiction:synthetic-domain", "scope_ref":"scope:synthetic-review",
        "context_ref":"context:synthetic-domain", "allegation":"classification-only"}
    candidate = prepare_contextual_rule_candidate(rule)
    assert candidate["status"] == "CANDIDATE_UNQUALIFIED"
    lab = consume_contextual_rule_candidate(rule=rule, context=context, mode="laboratory")
    assert lab["status"] == "LAB_MATCH_NON_SOVEREIGN"
    assert lab["effect"] == "REQUIRE_REVIEW"
    assert lab["side_effect_performed"] is False and lab["execution_authorized"] is False
    production = consume_contextual_rule_candidate(rule=rule, context=context, mode="production")
    assert production["status"] == "HOLD"
    assert production["reason"] == "CONTEXT_RULE_ORIGIN_AUTHORITY_NOT_RECOGNIZED"
    assert production["execution_authorized"] is False


def test_art71_72_org_jurisdiction_is_own_and_cannot_constitute_individual_authority():
    org = prepare_organization_jurisdiction(organization_ref="org:test",
        organization_jurisdiction="org:test:internal", functions=["review"],
        rights=["review"], duties=["record_reasons"], limits=["no_personal_override"])
    assert org["authority_over_individuals_inferred"] is False
    assert org["registered"] is False
    denied = prepare_organization_jurisdiction(organization_ref="org:test",
        organization_jurisdiction="org:test:internal", functions=["review"], rights=["review"],
        duties=["record"], limits=["bounded"], personal_authority_refs=["person:1"])
    assert denied["reason"] == "ORGANIZATION_CANNOT_CONSTITUTE_PERSONAL_AUTHORITY"
    outside = evaluate_organization_decision(mandate=org, operation="review",
        target_jurisdiction="person:1", affected_individual_ref="person:1",
        evidence_refs=["fixture:context"])
    assert outside["reason"] == "ORGANIZATION_DECISION_OUTSIDE_OWN_JURISDICTION"
    own = evaluate_organization_decision(mandate=org, operation="review",
        target_jurisdiction="org:test:internal", affected_individual_ref=None,
        evidence_refs=["fixture:context"])
    assert own["status"] == "ORGANIZATION_SCOPE_MATCH_CANDIDATE_NOT_AUTHORIZED"
    assert own["decision_remains_with_organization"] is True
    assert own["execution_authorized"] is False
    forbidden = prepare_organization_jurisdiction(organization_ref="org:test",
        organization_jurisdiction="org:test:internal", functions=["review"], rights=["EXECUTE_WRITE"],
        duties=["record"], limits=["bounded"])
    assert forbidden["reason"] == "ORGANIZATION_SCOPE_EXCEEDS_NONDELEGABLE_BOUNDARY"


def test_art2_6_12_separates_declared_intent_action_effects_and_evidence():
    result = build_action_effect_record(actor_ref="actor:test", action_ref="action:test",
        declared_intent_ref="intent:declared", direct_effect_refs=["effect:direct"],
        indirect_effect_refs=["effect:indirect"], evidence_refs=["fixture:evidence"],
        necessity_state="UNKNOWN", proportionality_state="UNASSESSED")
    assert result["intent_verified"] is False
    assert result["direct_effect_refs"] != result["indirect_effect_refs"]
    assert result["damage_implies_illegitimate_nuisance"] is False
    assert result["execution_authorized"] is False


def test_art2_keeps_all_constitutional_effect_categories_distinct_and_non_adjudicative():
    categories = {name: [f"fixture:{name}"] for name in (
        "harm", "disadvantage", "nuisance", "abuse", "rights_violation",
        "legitimate_defense", "protection")}
    candidate = build_action_effect_record(actor_ref="actor:article2:lab",
        action_ref="action:article2:lab", declared_intent_ref="intent:declared",
        direct_effect_refs=["effect:direct"], indirect_effect_refs=["effect:indirect"],
        evidence_refs=["fixture:evidence"], necessity_state="ASSESSED",
        proportionality_state="ASSESSED", effect_category_refs=categories)
    assert candidate["effect_categories_complete"] is True
    assert candidate["effect_categories_are_findings"] is False
    assert set(candidate["effect_category_refs"]) == set(categories)
    assert candidate["direct_effect_refs"] and candidate["indirect_effect_refs"]
    assert candidate["damage_implies_illegitimate_nuisance"] is False
    assert candidate["legal_or_constitutional_violation_determined"] is False
    assert verify_action_effect_record(candidate)["status"] == "ACTION_EFFECT_RECORD_INTEGRITY_VERIFIED"
    assert build_action_effect_record(actor_ref="actor:article2:lab", action_ref="action:article2:lab",
        declared_intent_ref=None, direct_effect_refs=[], indirect_effect_refs=[], evidence_refs=[],
        necessity_state="UNKNOWN", proportionality_state="UNKNOWN",
        effect_category_refs={"harm": ["fixture:harm"]})["reason"] == "ACTION_EFFECT_CATEGORY_SET_INCOMPLETE"


def test_art6_reviews_all_six_dimensions_without_judging_by_outcome_alone():
    from scripts.obsidia_constitutional_jurisdiction_v1 import (
        prepare_article5_prohibition_review_candidate)
    dimensions = {name: [f"fixture:{name.lower()}"] for name in (
        "INTENTION", "CONTEXT", "AUTHORITY", "ACTION", "CAUSALITY", "CONSEQUENCES")}
    review = prepare_article5_prohibition_review_candidate(
        assessment_ref="assessment:article6:lab", prohibition_id="I-01",
        subject_ref="subject:synthetic", jurisdiction_ref="jurisdiction:lab",
        dimensions=dimensions, applicable_policy_refs=["policy:context-pending"])
    assert review["status"] == "CONTEXTUAL_POLICY_REVIEW_REQUIRED"
    assert set(review["dimensions"]) == set(dimensions)
    assert review["prohibition_breach_determined"] is False
    assert review["execution_authorized"] is False
    missing = {key: value for key, value in dimensions.items() if key != "CAUSALITY"}
    assert prepare_article5_prohibition_review_candidate(
        assessment_ref="assessment:article6:incomplete", prohibition_id="I-01",
        subject_ref="subject:synthetic", jurisdiction_ref="jurisdiction:lab",
        dimensions=missing, applicable_policy_refs=["policy:context-pending"])["reason"] == (
            "ARTICLE5_ARTICLE6_DIMENSIONS_INCOMPLETE_OR_UNKNOWN")


def test_art15_fiction_or_claim_label_does_not_establish_truth():
    result = classify_representation(representation_ref="rep:test", declared_class="DECLARED_FICTION",
                                     provenance_refs=[])
    assert result["truth_inferred_from_label"] is False
    assert result["policy_activated"] is False


def test_art3_7_97_context_and_referent_types_stay_separate_without_collection():
    context = build_context_envelope(context_ref="context:fixture",
        referents={"time": ["time:fixture"], "jurisdiction": ["jurisdiction:fixture"],
                   "actors": ["actor:fixture"]},
        required_axes=["time", "jurisdiction", "actors"])
    assert context["status"] == "CANDIDATE_CONTEXT_REFERENCES_COMPLETE"
    assert context["world_or_personal_data_collected"] is False
    assert context["execution_authorized"] is False
    missing = build_context_envelope(context_ref="context:fixture",
        referents={"time": ["time:fixture"]}, required_axes=["time", "culture"])
    assert missing["status"] == "HOLD"
    refs = preserve_referent_boundaries(referents={
        "fact": "PHYSICAL_FACT", "belief": "BELIEF", "permission": "LEGAL_PERMISSION",
        "admissibility": "CONSTITUTIONAL_ADMISSIBILITY",
        "professional": "PROFESSIONAL_AUTHORITY", "personal": "PERSONAL_AUTHORITY"})
    assert refs["status"] == "REFERENT_TYPES_PRESERVED_CANDIDATE"
    assert refs["cross_type_equivalence_inferred"] is False
    assert refs["universal_reference_imposed"] is False


def test_art3_preserves_multiple_non_equivalent_context_representations_and_holds_missing_axes():
    complete = build_context_envelope(context_ref="context:article3:lab",
        referents={
            "location": ["place:alpha", "place:beta"],
            "time": ["time:observed", "time:reported"],
            "environment": ["environment:indoor"],
            "actors": ["actor:observer", "actor:reported"],
            "culture": ["culture:declared"], "religion": ["religion:declared"],
            "jurisdiction": ["jurisdiction:local", "jurisdiction:contract"],
            "circumstances": ["circumstance:synthetic"],
            "causality": ["cause:reported", "cause:observed"],
        }, required_axes=["location", "time", "environment", "actors", "culture",
                          "religion", "jurisdiction", "circumstances", "causality"])
    assert complete["status"] == "CANDIDATE_CONTEXT_REFERENCES_COMPLETE"
    assert complete["multiple_representations_per_axis_preserved"] is True
    assert complete["referent_refs"]["jurisdiction"] == ["jurisdiction:contract", "jurisdiction:local"]
    assert complete["world_or_personal_data_collected"] is False
    assert complete["execution_authorized"] is False
    missing = build_context_envelope(context_ref="context:article3:lab",
        referents={"location": ["place:alpha"]},
        required_axes=["location", "time", "environment", "actors", "culture", "religion",
                       "jurisdiction", "circumstances", "causality"])
    assert missing["status"] == "HOLD"
    assert set(missing["missing_axes"]) == {
        "time", "environment", "actors", "culture", "religion", "jurisdiction",
        "circumstances", "causality"}


def test_art13_scopes_capability_by_exact_request_and_never_uses_human_value():
    profile = classify_user_function(actor_ref="actor:article13:lab",
        usage_classes=["RESEARCH"], skill_refs=["skill:verified-review-pending"],
        entitlement_refs=["entitlement:lab-scope"])
    assert profile["dimensions_are_separate"] is True
    assert profile["permissions_inferred"] is False
    summary = Hat("function:summary", "jurisdiction:lab",
        ("research:summary",), ("duty:stay-within-scope",))
    deep = Hat("function:deep-research", "jurisdiction:lab",
        ("research:deep",), ("duty:stay-within-scope",))
    selected = select_hat(identity_ref="actor:article13:lab", hats=[summary, deep],
        function_ref="function:deep-research", jurisdiction_ref="jurisdiction:lab",
        operation="research:deep")
    assert selected["status"] == "CANDIDATE_HAT_MATCH"
    assert selected["rights_union_performed"] is False
    assert selected["other_hats_consulted_for_permission"] is False
    assert selected["execution_authorized"] is False
    mismatched = select_hat(identity_ref="actor:article13:lab", hats=[summary, deep],
        function_ref="function:summary", jurisdiction_ref="jurisdiction:lab",
        operation="research:deep")
    assert mismatched["reason"] == "OPERATION_OUTSIDE_SELECTED_HAT"
    prohibited = select_hat(identity_ref="actor:article13:lab",
        hats=[Hat("function:root", "jurisdiction:lab", ("EXECUTE_WRITE",), ("duty:bounded",))],
        function_ref="function:root", jurisdiction_ref="jurisdiction:lab", operation="EXECUTE_WRITE")
    assert prohibited["reason"] == "KX108_OR_CONSTITUENT_AUTHORITY_CANNOT_BE_GRANTED_BY_HAT"


def test_art53_constitutional_authority_families_are_classifiable_without_granting_rights():
    from scripts.obsidia_founder_genesis_candidate_v1 import (
        AUTHORITY_FAMILIES, prepare_authority_mandate)
    required = {"FOUNDING", "ARCHITECTURAL", "GOVERNANCE", "DECISIONAL", "SYSTEMIC",
        "COGNITIVE", "TECHNICAL", "EXECUTIVE", "INDIVIDUAL", "SCIENTIFIC",
        "ORGANIZATIONAL", "HIERARCHICAL", "CONTRACTUAL", "INSTITUTIONAL", "ARBITRAL"}
    assert required.issubset(AUTHORITY_FAMILIES)
    rows = [prepare_authority_mandate(mandate_id=f"mandate:article53:{family.lower()}",
        holder_id="actor:article53:lab", function="candidate-review",
        jurisdiction="jurisdiction:article53:lab", rights=["review:candidate"],
        duties=["record:review"], limits=["no-execution"],
        origin_authority_ref="authority:article53:lab", source_declaration_sha256="a" * 64,
        provenance_refs=["fixture:article53"], authority_family=family)
        for family in sorted(required)]
    assert {row["authority_family"] for row in rows} == required
    assert all(row["schema"] == "OBSIDIA_INTERNAL_AUTHORITY_MANDATE_CANDIDATE_V1"
               and row["status"] == "CANDIDATE" and row["authorizing"] is False
               and row["registration"]["registered"] is False for row in rows)


def test_art54_human_and_architectural_actor_records_share_structure_not_rights():
    from scripts.obsidia_founder_genesis_candidate_v1 import prepare_authority_mandate
    shared = dict(function="candidate-review", jurisdiction="jurisdiction:article54:lab",
        rights=["review:candidate"], duties=["record:review"], limits=["no-execution"],
        origin_authority_ref="authority:article54:lab", source_declaration_sha256="b" * 64,
        provenance_refs=["fixture:article54"])
    human = prepare_authority_mandate(mandate_id="mandate:human:article54",
        holder_id="actor:human:lab", authority_family="INDIVIDUAL", **shared)
    system = prepare_authority_mandate(mandate_id="mandate:system:article54",
        holder_id="component:reviewer:lab", authority_family="SYSTEMIC",
        principal_kind="SYSTEM_COMPONENT", **shared)
    required_fields = {"holder", "function", "authority_family", "principal_kind", "jurisdiction",
        "rights", "duties", "limits", "origin_authority_ref", "provenance", "causal_responsibility",
        "registration", "status", "authorizing"}
    assert required_fields.issubset(human) and required_fields.issubset(system)
    assert human["schema"] == system["schema"] and human["rights"] == system["rights"]
    assert system["principal_kind"] == "SYSTEM_COMPONENT"
    assert all(row["authorizing"] is False and row["registration"]["registered"] is False
               for row in (human, system))


def test_art55_hierarchy_keeps_delegation_bounded_by_parent():
    import pytest
    from scripts.obsidia_founder_genesis_candidate_v1 import prepare_authority_mandate
    parent = prepare_authority_mandate(mandate_id="mandate:parent:article55",
        holder_id="actor:lead:lab", function="review-lead", jurisdiction="jurisdiction:team:lab",
        rights=["review:case", "approve:execution"], duties=["record", "review"],
        limits=["no-constituent-power"], origin_authority_ref="authority:lab",
        source_declaration_sha256="c" * 64, provenance_refs=["fixture:parent"],
        delegable_rights=["review:case"], delegable_functions=["reviewer"])
    child = prepare_authority_mandate(mandate_id="mandate:child:article55",
        holder_id="actor:reviewer:lab", function="reviewer", jurisdiction="jurisdiction:team:lab",
        rights=["review:case"], duties=["record", "review"], limits=["no-constituent-power"],
        origin_authority_ref=parent["mandate_id"], source_declaration_sha256="d" * 64,
        provenance_refs=["fixture:child"], parent_mandate=parent)
    assert child["parent_mandate_ref"] == parent["mandate_id"]
    assert child["rights"] == ["review:case"] and child["authorizing"] is False
    with pytest.raises(ValueError, match="MANDATE_RIGHTS_NOT_DELEGABLE_BY_PARENT"):
        prepare_authority_mandate(mandate_id="mandate:escalation:article55",
            holder_id="actor:reviewer:lab", function="reviewer", jurisdiction="jurisdiction:team:lab",
            rights=["approve:execution"], duties=["record"], limits=["no-constituent-power"],
            origin_authority_ref=parent["mandate_id"], source_declaration_sha256="e" * 64,
            provenance_refs=["fixture:escalation"], parent_mandate=parent)


def test_art91_92_incident_review_and_error_correction_preserve_uncertainty_and_history():
    unknown = classify_incident_candidate(incident_ref="incident:fixture", reported_class="VIOLATION",
        evidence_state="PARTIAL", competent_review_state="NOT_REVIEWED")
    assert unknown["status"] == "UNKNOWN_PENDING_EVIDENCE"
    assert unknown["fault_assigned"] is False and unknown["sanction_selected"] is False
    review = classify_incident_candidate(incident_ref="incident:fixture", reported_class="VIOLATION",
        evidence_state="VERIFIED", competent_review_state="REVIEWED")
    assert review["status"] == "REVIEWED_CLASSIFICATION_CANDIDATE"
    assert review["legal_violation_determined"] is False
    correction = prepare_error_correction_record(incident_ref="incident:fixture",
        correction_ref="correction:fixture", evidence_refs=["fixture:evidence"])
    assert correction["status"] == "CORRECTION_CANDIDATE_RECORDED"
    assert correction["historical_record_erased"] is False
    assert correction["fault_assigned"] is False and correction["sanction_selected"] is False


def test_art91_detailed_reported_categories_remain_unproven_until_competent_review():
    categories = ["HUMAN_ERROR", "TECHNICAL_ERROR", "COMPETENCE_INSUFFICIENCY", "NEGLIGENCE",
        "ABUSE_OF_AUTHORITY", "CAPABILITY_MISUSE", "CORRUPTION", "INTENTIONAL_HARMFUL_ACT"]
    candidates = [classify_incident_candidate(incident_ref=f"incident:{category.lower()}",
        reported_class=category, evidence_state="VERIFIED", competent_review_state="NOT_REVIEWED")
        for category in categories]
    assert all(row["status"] == "DETAILED_CLASS_REQUIRES_COMPETENT_REVIEW" for row in candidates)
    assert [row["reported_class"] for row in candidates] == categories
    assert all(row["reported_class_is_finding"] is False for row in candidates)
    assert all(row["fault_assigned"] is False and row["legal_violation_determined"] is False
               and row["sanction_selected"] is False for row in candidates)
    reviewed = classify_incident_candidate(incident_ref="incident:technical",
        reported_class="TECHNICAL_ERROR", evidence_state="VERIFIED", competent_review_state="REVIEWED")
    assert reviewed["status"] == "REVIEWED_CLASSIFICATION_CANDIDATE"
    assert reviewed["reported_class_is_finding"] is False
    uncertain = classify_incident_candidate(incident_ref="incident:corruption",
        reported_class="CORRUPTION", evidence_state="PARTIAL", competent_review_state="REVIEWED")
    assert uncertain["status"] == "UNKNOWN_PENDING_EVIDENCE"
    assert uncertain["fault_assigned"] is False
    assert classify_incident_candidate(incident_ref="incident:bad", reported_class="BRIBERY_CONFIRMED",
        evidence_state="VERIFIED", competent_review_state="REVIEWED")["reason"] == "INCIDENT_CLASS_UNKNOWN"


def test_art97_contextual_review_holds_without_competent_authority_or_policy():
    context = build_context_envelope(context_ref="context:fixture",
        referents={"time": ["time:fixture"], "jurisdiction": ["jurisdiction:fixture"]},
        required_axes=["time", "jurisdiction"])
    hold = prepare_contextual_review(context_envelope=context,
        applicable_jurisdiction_ref="jurisdiction:fixture", competent_authority_ref=None,
        policy_version_ref="policy:candidate")
    assert hold["status"] == "HOLD"
    assert hold["reason"] == "CONTEXTUAL_REVIEW_AUTHORITY_OR_POLICY_MISSING"
    result = prepare_contextual_review(context_envelope=context,
        applicable_jurisdiction_ref="jurisdiction:fixture", competent_authority_ref="authority:candidate",
        policy_version_ref="policy:candidate")
    assert result["status"] == "CONTEXT_BOUND_REVIEW_CANDIDATE"
    assert result["context_precedes_generalization"] is True
    assert result["sanction_selected"] is False and result["execution_authorized"] is False


def test_art97_requires_every_case_context_axis_before_contextual_review():
    full = build_context_envelope(context_ref="context:article97:full", referents={
        "jurisdiction": ["jurisdiction:lab"], "actors": ["actor:a", "actor:b"],
        "intentions": ["intent:reported"], "circumstances": ["circumstance:synthetic"],
        "obligations": ["obligation:candidate"], "causality": ["cause:candidate"],
        "consequences": ["effect:direct", "effect:indirect"],
    }, required_axes=["jurisdiction", "actors", "intentions", "circumstances", "obligations",
                      "causality", "consequences"])
    reviewed = prepare_contextual_review(context_envelope=full,
        applicable_jurisdiction_ref="jurisdiction:lab", competent_authority_ref="authority:candidate",
        policy_version_ref="policy:candidate")
    assert reviewed["status"] == "CONTEXT_BOUND_REVIEW_CANDIDATE"
    assert reviewed["context_precedes_generalization"] is True
    assert reviewed["sanction_selected"] is False
    assert reviewed["execution_authorized"] is False
    incomplete = {**full, "referent_refs": {key: value for key, value in full["referent_refs"].items()
        if key != "causality"}}
    assert prepare_contextual_review(context_envelope=incomplete,
        applicable_jurisdiction_ref="jurisdiction:lab", competent_authority_ref="authority:candidate",
        policy_version_ref="policy:candidate")["reason"] == "CONTEXTUAL_REVIEW_CONTEXT_AXES_MISSING"
    substituted = {**full, "referent_refs": {**full["referent_refs"],
        "jurisdiction": ["jurisdiction:substituted"]}}
    assert prepare_contextual_review(context_envelope=substituted,
        applicable_jurisdiction_ref="jurisdiction:lab", competent_authority_ref="authority:candidate",
        policy_version_ref="policy:candidate")["reason"] == "CONTEXTUAL_REVIEW_CONTEXT_INTEGRITY_FAILURE"


def test_art73_external_signal_is_advisory_and_not_an_instruction():
    signal = prepare_passive_signal(signal_id="sig:test", source_ref="source:external",
        jurisdiction_ref="external:own", subject_ref="obsidia:component",
        evidence_refs=["fixture:hash"])
    assert signal["status"] == "PASSIVE_REVIEW_REQUIRED"
    assert signal["instruction_authority"] is False
    assert signal["active_hold_opened"] is False
    sigma = emit_readonly_architecture_signal(signal_id="sig:test", contradictions=["candidate"],
        proof_status="UNVERIFIED", missing_context=["independent_review"])
    assert sigma["advisory_only"] is True and sigma["can_decide"] is False
    assert sigma["emits_act"] is False and sigma["decision_authority"] == "KX108_ONLY"
    routed = route_passive_signal_to_sigma(signal)
    assert routed["advisory_only"] is True
    assert routed["proof_status"] == "EXTERNAL_PASSIVE_SIGNAL_UNVERIFIED"
    assert routed["can_decide"] is False


def test_art55bis_55quater_signal_classes_share_objection_channel_without_transferring_authority():
    sources = ["INDIVIDUAL", "ORGANIZATION", "AGENT", "LAYER", "EXTERNAL"]
    results = [prepare_passive_signal(signal_id=f"sig:{kind.lower()}", source_ref=f"source:{kind.lower()}",
        jurisdiction_ref=f"jurisdiction:{kind.lower()}", subject_ref="subject:test",
        evidence_refs=["fixture:evidence"], source_kind=kind) for kind in sources]
    assert all(r["status"] == "PASSIVE_REVIEW_REQUIRED" for r in results)
    assert all(r["instruction_authority"] is False for r in results)
    assert all(r["active_hold_opened"] is False for r in results)


def test_art55sexies_prepares_native_request_but_keeps_conversion_pending_real_authority():
    signal = prepare_passive_signal(signal_id="sig:test", source_ref="source:external",
        jurisdiction_ref="external:own", subject_ref="component:test", evidence_refs=["fixture:hash"])
    result = prepare_active_hold_request_from_signal(signal=signal, mission_id="mission:candidate",
        reason="candidate contradiction", question_for_human="Review evidence",
        native_hold_type="INSUFFICIENT_EVIDENCE", trigger_claim="CONTRADICTION_REPORTED",
        evidence_refs=["fixture:review-ref"])
    assert result["status"] == "PREPARED_ACTIVE_HOLD_REQUEST_PENDING_VERIFICATION"
    assert result["native_contract_ref"] == "obsidia_bounded_mission_v0.open_mission_hold"
    assert result["native_hold_request"]["hold_type"] in mission.HOLD_TYPES
    assert result["trigger_independently_verified"] is False
    assert result["competent_authority_verified"] is False
    assert result["native_hold_opened"] is False
    assert result["native_write_performed"] is False


def test_mandate_lifecycle_preserves_history_and_never_auto_reactivates():
    result = lifecycle_effect(status="ACTIVE", valid_from_utc="2026-01-01T00:00:00Z",
        expires_utc="2026-02-01T00:00:00Z", now_utc="2026-03-01T00:00:00Z",
        parent_status="REVOKED")
    assert result["status"] == "HOLD"
    assert "EXPIRED" in result["reasons"] and "PARENT_REVOKED" in result["reasons"]
    assert result["historical_responsibility_retained"] is True
    assert result["reactivation_automatic"] is False


def test_os_binding_inventory_uses_only_present_interfaces_and_preserves_unknowns():
    runtime = Path(__file__).resolve().parents[2]
    inventory = inspect_native_bindings(runtime)
    bindings = {r["os_id"]: r for r in inventory["bindings"]}
    assert bindings["OS0"]["symbols_present"] is True
    assert bindings["OS1"]["symbols_present"] is True
    assert bindings["OS2"]["status"] == "IMPORTED_CONTRACT_ADAPTER_CANDIDATE"
    assert bindings["OS2"]["symbols_present"] is True
    assert bindings["OS2"]["sovereign_authority"] is False
    assert bindings["OS3"]["status"] == "CLIENT_CONTEXT_BOUND_REMOTE_ENDPOINT_UNRECOGNIZED"
    assert bindings["OS4"]["symbols_present"] is True
    assert inventory["no_os_layer_created"] is True


def test_os_bindings_cannot_create_authority_or_execution():
    assert bind_candidate_artifact(os_id="OS1", operation_class="PROPOSE",
        artifact_ref="artifact:fixture", source_jurisdiction="cognition",
        destination_jurisdiction="sigma") ["status"] == "PROVENANCE_BOUND_CANDIDATE"
    denied = bind_candidate_artifact(os_id="OS4", operation_class="AUTHORIZE",
        artifact_ref="artifact:fixture", source_jurisdiction="translation",
        destination_jurisdiction="kx108")
    assert denied["status"] == "BLOCK"
    assert denied["reason"] == "OS_BINDING_CANNOT_AUTHORIZE_OR_EXECUTE"
    remote = bind_candidate_artifact(os_id="OS3", operation_class="OBSERVE",
        artifact_ref="artifact:fixture", source_jurisdiction="reverse",
        destination_jurisdiction="obsidure")
    assert remote["status"] == "HOLD"
    assert remote["reason"] == "OS3_REMOTE_PRODUCER_RECOGNITION_REQUIRED"
    assert remote["endpoint_context_support"] is True
    assert remote["producer_recognition_required"] is True


def test_cognitive_bridge_blocks_unknown_flow_before_provisional_ingest(tmp_path):
    from scripts.obsidia_cognitive_runtime_bridge_v1 import run_isolated_cognitive_p1_pipeline
    result = run_isolated_cognitive_p1_pipeline({"fixture": "synthetic"}, isolated_m1_root=tmp_path,
        jurisdiction_request={"source_jurisdiction": "source:fixture",
            "destination_jurisdiction": "destination:fixture", "information_class": "PERSONAL_PRIVATE",
            "purpose_ref": "purpose:fixture", "flow_grant": None,
            "source_obligations": "UNKNOWN", "destination_entitlement": None})
    assert result["status"] == "HOLD"
    assert result["provisional_experience_created"] is False
    assert result["native_memory_written"] is False


def test_cognitive_bridge_consumes_hat_and_privacy_boundaries_before_ingest(tmp_path):
    from scripts.obsidia_cognitive_runtime_bridge_v1 import run_isolated_cognitive_p1_pipeline
    result = run_isolated_cognitive_p1_pipeline({"fixture": "synthetic"}, isolated_m1_root=tmp_path,
        minimal_context={"actor_ref": "actor:test", "active_function": "personal",
            "jurisdiction_ref": "person:test", "purpose_ref": "purpose:test",
            "transaction_ref": "txn:test", "wifi_scan": "synthetic"},
        hat_request={"identity_ref": "actor:test", "function_ref": "personal",
            "jurisdiction_ref": "person:test", "operation": "read_private",
            "hats": [{"function_ref": "personal", "jurisdiction_ref": "person:test",
                "rights": ["read_private"], "duties": ["protect"], "active": True}]})
    assert result["status"] == "HOLD"
    assert result["reason"] == "CONTEXT_FIELDS_OUTSIDE_MINIMUM_SCOPE"
    assert result["provisional_experience_created"] is False
    assert result["native_memory_written"] is False
