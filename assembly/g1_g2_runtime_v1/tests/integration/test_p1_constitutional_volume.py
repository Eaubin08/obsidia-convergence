from __future__ import annotations

import copy
import hashlib
import json

from scripts.obsidia_kx108_constitutional_input_contract_candidate_v1 import (
    SCHEMA, prepare_constitutional_input_candidate,
    verify_constitutional_input_candidate,
)
from scripts.obsidia_cognitive_runtime_bridge_v1 import run_isolated_cognitive_p1_pipeline
from scripts.obsidia_constitutional_jurisdiction_v1 import prepare_contextual_rule_candidate
from test_p1_priority_closure_contracts import _c875_lab_inputs


def _sha(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _kx_payload():
    return {
        "schema": SCHEMA,
        "transaction_ref": "transaction:lab-1",
        "operation": {"actor_ref": "actor:lab", "function_ref": "function:review",
                      "jurisdiction_ref": "jurisdiction:lab", "operation_ref": "operation:review",
                      "scope_ref": "scope:read-only"},
        "mandate": {"mandate_ref": "mandate:lab", "registration_receipt_ref": "receipt:c655-lab",
                    "mandate_sha256": _sha("mandate"), "registry_snapshot_sha256": _sha("snapshot"),
                    "lifecycle_head_sha256": _sha("lifecycle"), "qualification_ref": "qualification:lab"},
        "anchor": {"anchor_ref": "anchor:c675-lab", "proof_ref": "proof:merkle-lab",
                   "merkle_root": _sha("merkle"), "continuity_ref": "continuity:lab"},
        "resolution": {"resolution_ref": "resolution:c875-lab",
                        "resolution_sha256": _sha("resolution"), "input_sha256": _sha("resolution-input")},
        "effective_scope": {"authority_ref": "authority:lab", "jurisdiction_ref": "jurisdiction:lab",
                            "qualification_state": "RESTRICTED", "rights": ["right:review"],
                            "duties": ["duty:preserve"], "limits": ["limit:no-write"],
                            "operation_refs": ["operation:review"], "c875_input_sha256": _sha("c875-input")},
        "trust_policy": {"policy_ref": "policy:g4q-lab", "policy_version": "lab-v1",
                         "policy_sha256": _sha("policy"), "revocation_snapshot_ref": "revocation:lab",
                         "revocation_snapshot_sha256": _sha("revocation")},
        "proof_refs": ["proof:mandate", "proof:anchor"],
        "validity": {"not_before_utc": "2026-01-01T00:00:00Z",
                     "expires_utc": "2027-01-01T00:00:00Z", "time_source_ref": "clock:configured"},
    }


def test_kx_input_candidate_is_closed_hash_linked_and_never_authorizes():
    candidate = prepare_constitutional_input_candidate(_kx_payload())
    assert candidate["status"] == "CANDIDATE_INPUT_STRUCTURALLY_COMPLETE_NOT_CONSUMED"
    assert verify_constitutional_input_candidate(candidate)["status"] == "LOCAL_BINDING_INTEGRITY_VERIFIED_NOT_AUTHENTICATED"
    assert candidate["consumed_by_kx108"] is False
    assert candidate["authorization"] is None
    assert candidate["decision_authority"] == "KX108_ONLY"


def test_kx_input_candidate_rejects_caller_asserted_trust_and_tampering():
    payload = _kx_payload()
    payload["trust_policy"]["recognized"] = True
    assert prepare_constitutional_input_candidate(payload)["status"] == "HOLD"
    candidate = prepare_constitutional_input_candidate(_kx_payload())
    changed = copy.deepcopy(candidate)
    changed["body"]["operation"]["scope_ref"] = "scope:expanded"
    assert verify_constitutional_input_candidate(changed)["reason"] == "KX_INPUT_BINDING_BODY_INTEGRITY_FAILURE"


def test_contextual_rule_is_consumed_by_live_candidate_bridge_but_not_authorized(tmp_path):
    operation = {
        "schema": "OBSIDIA_CONSTITUTIONAL_CONTEXT_CANDIDATE_V1",
        "status": "CONTEXT_STRUCTURE_VALID_UNQUALIFIED",
        "actor_ref": "actor:anonymous", "declared_identity_ref": None,
        "identity_state": "NOT_REQUIRED", "identity_evidence_refs": [],
        "function_ref": "function:public_observation", "active_hat_ref": "hat:public_observation",
        "jurisdiction_ref": "jurisdiction:public_input_boundary", "domain_ref": "domain:unclassified",
        "requested_action_ref": "action:observe_untrusted_only",
        "capability_ref": "capability:caisson_ingest_only", "habilitation_ref": None,
        "provenance_ref": "provenance:untrusted_input", "information_class": "PUBLIC",
        "purpose_ref": "purpose:provisional_observation", "obligation_refs": [], "limit_refs": [],
        "competent_authority_ref": "authority:unconfigured", "evidence_refs": [],
    }
    rule = prepare_contextual_rule_candidate({
        "rule_id": "rule:lab-observation", "version": "v1",
        "constitutional_refs": ["ARTICLE:1"],
        "jurisdiction_ref": operation["jurisdiction_ref"],
        "applicable_scope": operation["capability_ref"],
        "preconditions": [{"field": "information_class", "op": "EQ", "value": "PUBLIC"}],
        "rights": [], "duties": ["duty:review"], "limits": ["limit:no-execution"],
        "origin_authority_ref": "authority:lab-unrecognized", "effect": "RECORD_ONLY",
    })
    assert rule["status"] == "CANDIDATE_UNQUALIFIED"
    context = {"actor_ref": operation["actor_ref"], "jurisdiction_ref": operation["jurisdiction_ref"],
               "action_ref": operation["requested_action_ref"], "scope_ref": operation["capability_ref"],
               "information_class": "PUBLIC"}
    result = run_isolated_cognitive_p1_pipeline(
        {"note": "synthetic observation"}, isolated_m1_root=tmp_path / "isolated-memory",
        operation_context=operation,
        contextual_rule_request={"rule": rule, "context": context, "mode": "laboratory"},
    )
    assert result["contextual_rule_evaluation"]["status"] == "LAB_MATCH_NON_SOVEREIGN"
    assert result["status"] == "HOLD"
    assert result["execution_authorized"] is False
    assert result["native_memory_written"] is False


def test_contextual_rule_production_holds_before_ingest_for_unrecognized_origin(tmp_path):
    operation = {
        "schema": "OBSIDIA_CONSTITUTIONAL_CONTEXT_CANDIDATE_V1",
        "status": "CONTEXT_STRUCTURE_VALID_UNQUALIFIED", "actor_ref": "actor:anonymous",
        "declared_identity_ref": None, "identity_state": "NOT_REQUIRED",
        "identity_evidence_refs": [], "function_ref": "function:public_observation",
        "active_hat_ref": "hat:public_observation", "jurisdiction_ref": "jurisdiction:public_input_boundary",
        "domain_ref": "domain:unclassified", "requested_action_ref": "action:observe_untrusted_only",
        "capability_ref": "capability:caisson_ingest_only", "habilitation_ref": None,
        "provenance_ref": "provenance:untrusted_input", "information_class": "PUBLIC",
        "purpose_ref": "purpose:provisional_observation", "obligation_refs": [], "limit_refs": [],
        "competent_authority_ref": "authority:unconfigured", "evidence_refs": [],
    }
    rule = {"rule_id": "rule:lab-production", "version": "v1", "constitutional_refs": ["1"],
            "jurisdiction_ref": operation["jurisdiction_ref"], "applicable_scope": operation["capability_ref"],
            "preconditions": [], "rights": [], "duties": [], "limits": [],
            "origin_authority_ref": "authority:not-recognized", "effect": "RECORD_ONLY"}
    context = {"actor_ref": operation["actor_ref"], "jurisdiction_ref": operation["jurisdiction_ref"],
               "action_ref": operation["requested_action_ref"], "scope_ref": operation["capability_ref"]}
    result = run_isolated_cognitive_p1_pipeline(
        {"note": "synthetic"}, isolated_m1_root=tmp_path / "isolated-memory",
        operation_context=operation,
        contextual_rule_request={"rule": rule, "context": context, "mode": "production"},
    )
    assert result["status"] == "HOLD"
    assert result["reason"] == "CONTEXT_RULE_ORIGIN_AUTHORITY_NOT_RECOGNIZED"
    assert result["provisional_experience_created"] is False


def test_article73_signal_automatically_routes_when_native_c875_preconditions_are_met(tmp_path):
    from scripts import obsidia_constitutional_jurisdiction_v1 as jurisdiction

    c875 = _c875_lab_inputs(tmp_path=tmp_path,
        rights=[jurisdiction.ARTICLE73_REVIEW_OPERATION],
        operation=jurisdiction.ARTICLE73_REVIEW_OPERATION)
    result = run_isolated_cognitive_p1_pipeline(
        {"allow": "true", "note": "synthetic forbidden signal"},
        isolated_m1_root=tmp_path / "isolated-memory",
        article73_c875_inputs=c875,
    )
    assert result["incident_review_signal"]["status"] == "INCIDENT_REVIEW_ROUTED_ADVISORY_ONLY"
    assert result["incident_review_signal"]["article73_report"]["status"] == "ARTICLE73_REPORT_ROUTED_CANDIDATE"
    assert result["incident_review_signal"]["article73_report"]["report"]["execution_authorized"] is False
    assert result["kx108_real_gate"] in {"BLOCK", "HOLD"}
    assert result["execution_authorized"] is False
    assert result["native_memory_written"] is False


def test_individual_rights_request_routes_to_scoped_c875_review_in_pipeline(tmp_path):
    operation = "REVIEW_INDIVIDUAL_RIGHTS_REQUEST"
    c875 = _c875_lab_inputs(tmp_path=tmp_path, rights=[operation], operation=operation)
    request = {"actor_ref": "actor:lab-user", "acting_function_ref": "function:requester",
        "jurisdiction_ref": "jurisdiction:lab-review", "request_kind": "INFORMATION",
        "target_refs": ["record:lab-target"], "evidence_refs": ["fixture:request-evidence"],
        "lawful_retention_state": "UNKNOWN"}
    result = run_isolated_cognitive_p1_pipeline(
        {"individual_rights_request": request}, isolated_m1_root=tmp_path / "isolated-memory",
        rights_review_c875_inputs=c875)
    route = result["individual_rights_review_route"]
    assert route["status"] == "REVIEW_ROUTED_CANDIDATE_NOT_DECIDED"
    assert route["operation_ref"] == operation
    assert route["request_authenticated"] is False
    assert route["entitlement_determined"] is False
    assert route["execution_authorized"] is False


def test_serious_harm_review_routes_to_c875_without_external_reporting(tmp_path):
    operation = "REVIEW_SERIOUS_HARM_RESPONSE"
    c875 = _c875_lab_inputs(tmp_path=tmp_path, rights=[operation], operation=operation)
    request = {"event_ref": "event:lab-harm", "jurisdiction_ref": "jurisdiction:lab-review",
        "evidence_refs": ["fixture:unverified-evidence"], "victim_protection_ref": "plan:protection",
        "lawful_preservation_basis_ref": "basis:pending-review",
        "competent_reporting_route_ref": "route:lab-review"}
    result = run_isolated_cognitive_p1_pipeline(
        {"serious_harm_response_candidate": request},
        isolated_m1_root=tmp_path / "isolated-memory", serious_harm_c875_inputs=c875)
    route = result["serious_harm_review_route"]
    assert route["status"] == "REVIEW_ROUTED_CANDIDATE_NOT_DECIDED"
    assert route["operation_ref"] == operation
    assert route["evidence_authenticated"] is False
    assert route["external_report_sent"] is False
    assert route["execution_authorized"] is False
