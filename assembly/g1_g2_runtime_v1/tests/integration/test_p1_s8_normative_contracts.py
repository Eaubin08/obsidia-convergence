from __future__ import annotations

from scripts.obsidia_constitutional_jurisdiction_v1 import (
    prepare_enhanced_traceability_candidate,
    prepare_charter_compatibility_candidate,
    prepare_charter_acceptance_candidate,
    prepare_individual_rights_request,
    prepare_serious_harm_response_candidate,
)
from scripts.obsidia_doctrine_authority_boundary_v1 import (
    ACTOR_AGENT,
    ACTOR_EXTERNAL_USER,
    ACTOR_FOUNDER,
    ActorRequest,
    evaluate_doctrine_boundary,
)


def test_charter_acceptance_is_bound_to_exact_version_without_granting_access():
    candidate = prepare_charter_acceptance_candidate(
        charter_ref="charter:user:v1", charter_version="version:1",
        charter_sha256="a" * 64, actor_ref="actor:user",
        acting_function_ref="function:user", jurisdiction_ref="jurisdiction:user",
        rights=["right:information"], duties=["duty:confidentiality"],
        limits=["limit:scope"], consequence_refs=["consequence:review"],
    )
    assert candidate["status"] == "ACCEPTANCE_EVIDENCE_PENDING"
    assert candidate["charter_version"] == "version:1"
    assert candidate["charter_sha256"] == "a" * 64
    assert candidate["acceptance_authenticated"] is False
    assert candidate["prior_version_acceptance_inherited"] is False
    assert candidate["access_granted"] is False
    assert candidate["execution_authorized"] is False

    malformed = prepare_charter_acceptance_candidate(
        charter_ref="charter:user:v2", charter_version="version:2",
        charter_sha256="not-a-digest", actor_ref="actor:user",
        acting_function_ref="function:user", jurisdiction_ref="jurisdiction:user",
        rights=["right:information"], duties=["duty:confidentiality"],
        limits=["limit:scope"], consequence_refs=["consequence:review"],
    )
    assert malformed["status"] == "HOLD"
    assert malformed["reason"] == "CHARTER_CONTENT_SHA256_INVALID"


def test_article_57_requests_are_recorded_without_deciding_or_executing_them():
    request = prepare_individual_rights_request(
        actor_ref="actor:user", acting_function_ref="function:user",
        jurisdiction_ref="jurisdiction:user", request_kind="OUBLI",
        target_refs=["data:target"], evidence_refs=[],
    )
    assert request["status"] == "REQUEST_RECORDED_CANDIDATE"
    assert request["treatment_state"] == "PENDING_RETENTION_AND_RIGHTS_REVIEW"
    assert request["entitlement_determined"] is False
    assert request["request_executed"] is False
    assert request["data_changed"] is False

    unknown = prepare_individual_rights_request(
        actor_ref="actor:user", acting_function_ref="function:user",
        jurisdiction_ref="jurisdiction:user", request_kind="ERASURE",
        target_refs=["data:target"], evidence_refs=[],
    )
    assert unknown["status"] == "HOLD"
    assert unknown["reason"] == "INDIVIDUAL_RIGHTS_REQUEST_KIND_UNKNOWN"


def test_organizational_charter_conflicts_are_flagged_without_legal_adjudication():
    article_70 = prepare_charter_compatibility_candidate(
        charter_ref="charter:org:v1", jurisdiction_ref="jurisdiction:org",
        declared_right_refs=["constitutional-right:information"],
        excluded_fundamental_right_refs=["constitutional-right:information"],
        potential_invariant_derogation_refs=[],
    )
    assert article_70["status"] == "REVIEW_REQUIRED_POTENTIAL_ARTICLE_70_CONFLICT"
    assert article_70["constitutional_compatibility_established"] is False
    assert article_70["legal_determination_made"] is False
    assert article_70["access_granted"] is False

    article_76 = prepare_charter_compatibility_candidate(
        charter_ref="charter:org:v1", jurisdiction_ref="jurisdiction:org",
        declared_right_refs=[], excluded_fundamental_right_refs=[],
        potential_invariant_derogation_refs=["invariant:claimed-derogation"],
    )
    assert article_76["status"] == "REVIEW_REQUIRED_POTENTIAL_ARTICLE_76_CONFLICT"
    assert article_76["execution_authorized"] is False

    incomplete = prepare_charter_compatibility_candidate(
        charter_ref="charter:org:v1", jurisdiction_ref="jurisdiction:org",
        declared_right_refs=[], excluded_fundamental_right_refs=[],
        potential_invariant_derogation_refs=[],
    )
    assert incomplete["status"] == "COMPATIBILITY_NOT_DEMONSTRATED_COMPLETE_SCOPE_REQUIRED"


def test_articles_1_4_10_14_46_47_use_existing_doctrine_and_evolution_boundaries():
    from scripts.obsidia_doctrine_authority_boundary_v1 import ROLE_BOUNDED_RIGHTS

    universal_refusals = [evaluate_doctrine_boundary(ActorRequest(
        actor_id=f"actor:{role.lower()}:absolute-prohibition", actor_role=role,
        requested_action="PROPOSE_ACTION", target_domain="candidate",
        violates_prohibition=True)) for role in sorted(ROLE_BOUNDED_RIGHTS)]
    assert all(result["verdict"] == "BLOCK"
        and result["reason"] == "PROHIBITION_VIOLATED_NO_BYPASS"
        for result in universal_refusals)

    founder_bypass = evaluate_doctrine_boundary(ActorRequest(
        actor_id="founder:candidate", actor_role=ACTOR_FOUNDER,
        requested_action="BYPASS_PRE", target_domain="execution",
        independently_authenticated=False,
    ))
    assert founder_bypass["verdict"] == "HOLD"

    explicit_derogation = evaluate_doctrine_boundary(ActorRequest(
        actor_id="user:candidate", actor_role=ACTOR_EXTERNAL_USER,
        requested_action="PROPOSE_ACTION", target_domain="candidate",
        violates_prohibition=True,
    ))
    assert explicit_derogation["verdict"] == "BLOCK"

    agent_substitution = evaluate_doctrine_boundary(ActorRequest(
        actor_id="agent:candidate", actor_role=ACTOR_AGENT,
        requested_action="EXECUTE_WRITE", target_domain="execution",
    ))
    assert agent_substitution["verdict"] == "BLOCK"

    research = evaluate_doctrine_boundary(ActorRequest(
        actor_id="researcher:candidate", actor_role=ACTOR_EXTERNAL_USER,
        requested_action="RESEARCH", target_domain="research",
    ))
    operation = evaluate_doctrine_boundary(ActorRequest(
        actor_id="researcher:candidate", actor_role=ACTOR_EXTERNAL_USER,
        requested_action="EXECUTE_WRITE", target_domain="execution",
    ))
    assert research["verdict"] == "DOCTRINE_ADMISSIBLE_PENDING_KX108"
    assert operation["verdict"] == "HOLD"

    proposed_change = evaluate_doctrine_boundary(ActorRequest(
        actor_id="founder:candidate", actor_role=ACTOR_FOUNDER,
        requested_action="PROPOSE_POLICY_EVOLUTION", target_domain="constitution",
        independently_authenticated=True,
    ))
    assert proposed_change["verdict"] == "PROPOSAL_PREPARED_NOT_APPLIED"


def test_articles_94_96_prepare_review_without_surveillance_disclosure_or_sanction():
    serious = prepare_serious_harm_response_candidate(
        event_ref="event:candidate", jurisdiction_ref="jurisdiction:candidate",
        evidence_refs=["evidence:candidate"], victim_protection_ref="protection:review",
        lawful_preservation_basis_ref="basis:legal-review",
        competent_reporting_route_ref="route:legal-review",
    )
    assert serious["status"] == "COMPETENT_REVIEW_REQUIRED"
    assert serious["references_verified"] is False
    assert serious["external_report_sent"] is False
    assert serious["evidence_preserved"] is False
    assert serious["criminal_responsibility_determined"] is False
    assert serious["sanction_selected"] is False

    prohibited = prepare_serious_harm_response_candidate(
        event_ref="event:candidate", jurisdiction_ref="jurisdiction:candidate",
        evidence_refs=["evidence:candidate"], victim_protection_ref="protection:review",
        lawful_preservation_basis_ref="basis:legal-review",
        competent_reporting_route_ref="route:legal-review",
        autonomous_surveillance_requested=True,
    )
    assert prohibited["status"] == "HOLD"
    assert prohibited["reason"] == "AUTONOMOUS_SURVEILLANCE_PURSUIT_OR_SANCTION_FORBIDDEN"

    traceability = prepare_enhanced_traceability_candidate(
        operation_ref="operation:sensitive", jurisdiction_ref="jurisdiction:candidate",
        justification_ref="justification:review", scope_refs=["scope:one-operation"],
        proportionality_evidence_refs=["evidence:proportionality"],
        reassessment_ref="review:scheduled", identity_disclosure_basis_ref=None,
    )
    assert traceability["status"] == "REVIEW_REQUIRED_NOT_ENABLED"
    assert traceability["traceability_enabled"] is False
    assert traceability["identity_disclosed"] is False
    assert traceability["privacy_rights_removed"] is False

    incomplete = prepare_enhanced_traceability_candidate(
        operation_ref="operation:sensitive", jurisdiction_ref="jurisdiction:candidate",
        justification_ref="justification:review", scope_refs=[],
        proportionality_evidence_refs=[], reassessment_ref="review:scheduled",
    )
    assert incomplete["status"] == "HOLD"


def test_caisson_and_bridge_preserve_charter_and_rights_candidates(tmp_path):
    from scripts.obsidia_cognitive_runtime_bridge_v1 import run_isolated_cognitive_p1_pipeline

    output = run_isolated_cognitive_p1_pipeline({
        "observation": "synthetic article 57 request",
        "charter_acceptance_candidate": {
            "charter_ref": "charter:user:v3", "charter_version": "version:3",
            "charter_sha256": "b" * 64, "actor_ref": "actor:user",
            "acting_function_ref": "function:user", "jurisdiction_ref": "jurisdiction:user",
            "rights": ["right:information"], "duties": ["duty:confidentiality"],
            "limits": ["limit:scope"], "consequence_refs": ["consequence:review"],
            "acceptance_evidence_ref": None,
        },
        "individual_rights_request": {
            "actor_ref": "actor:user", "acting_function_ref": "function:user",
            "jurisdiction_ref": "jurisdiction:user", "request_kind": "CONTESTATION",
            "target_refs": ["decision:synthetic"], "evidence_refs": [],
            "lawful_retention_state": "UNKNOWN",
        },
        "charter_compatibility_candidate": {
            "charter_ref": "charter:org:v3", "jurisdiction_ref": "jurisdiction:org",
            "declared_right_refs": ["constitutional-right:information"],
            "excluded_fundamental_right_refs": ["constitutional-right:information"],
            "potential_invariant_derogation_refs": [],
        },
        "serious_harm_response_candidate": {
            "event_ref": "event:candidate", "jurisdiction_ref": "jurisdiction:candidate",
            "evidence_refs": ["evidence:candidate"], "victim_protection_ref": "protection:review",
            "lawful_preservation_basis_ref": "basis:legal-review",
            "competent_reporting_route_ref": "route:legal-review",
        },
        "enhanced_traceability_candidate": {
            "operation_ref": "operation:sensitive", "jurisdiction_ref": "jurisdiction:candidate",
            "justification_ref": "justification:review", "scope_refs": ["scope:one-operation"],
            "proportionality_evidence_refs": ["evidence:proportionality"],
            "reassessment_ref": "review:scheduled", "identity_disclosure_basis_ref": None,
        },
        "action_effect_candidate": {
            "actor_ref": "actor:user", "action_ref": "action:candidate",
            "declared_intent_ref": "intent:candidate", "direct_effect_refs": ["effect:direct"],
            "indirect_effect_refs": [], "evidence_refs": [],
            "necessity_state": "UNKNOWN", "proportionality_state": "UNKNOWN",
        },
    }, isolated_m1_root=tmp_path, source_id="p1-s8-synthetic-user-rights")

    summary = output["caisson_governance_summary"]
    assert summary["charter_acceptance"]["charter_version"] == "version:3"
    assert summary["charter_acceptance"]["acceptance_authenticated"] is False
    assert summary["charter_acceptance"]["access_granted"] is False
    assert summary["individual_rights_request"]["request_kind"] == "CONTESTATION"
    assert summary["individual_rights_request"]["entitlement_determined"] is False
    assert summary["individual_rights_request"]["request_executed"] is False
    assert summary["individual_rights_request"]["data_changed"] is False
    assert summary["charter_compatibility"]["status"] == "REVIEW_REQUIRED_POTENTIAL_ARTICLE_70_CONFLICT"
    assert summary["charter_compatibility"]["constitutional_compatibility_established"] is False
    assert summary["serious_harm_response"]["external_report_sent"] is False
    assert summary["serious_harm_response"]["surveillance_enabled"] is False
    assert summary["serious_harm_response"]["sanction_selected"] is False
    assert summary["enhanced_traceability"]["traceability_enabled"] is False
    assert summary["enhanced_traceability"]["identity_disclosed"] is False
    assert summary["action_effect"]["evidence_state"] == "MISSING"
    assert summary["action_effect"]["evidence_sufficient"] is False
    assert summary["action_effect"]["fault_assigned"] is False
    assert summary["action_effect"]["execution_authorized"] is False
    assert summary["raw_observation_exported"] is False
    assert summary["native_memory_written"] is False
    assert summary["execution_authorized"] is False
