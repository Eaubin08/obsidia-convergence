from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from obsidia_product_mission_delegation_review_v1 import (
    blocking_tasks, build_governed_review_dossier, build_mission_delegation_extension,
    build_mission_delegation_review_profile, analyze_mission_change_impact,
    compare_mission_review_dossiers, compatible_actors, missions_for_actor,
    missions_for_resource, missions_for_unit, prepare_mission_mandate_candidate,
)
from obsidia_product_organization_assignments_v1 import build_organization_actor_assignment_extension
from obsidia_product_organization_lifecycle_v1 import build_organization_lifecycle_extension
from periphery.company_model_v0 import company_model_snapshot_v0, company_node_v0, company_relation_v0

NOW="2026-12-15T10:00:00Z"

def fixture(*, with_candidate=True, extra_missions=(), extra_tasks=(), deps=(), capabilities=(), observations=None, delegations=(), policies=()):
    org="org:synthetic"
    nodes=[company_node_v0(organization_id=org,record_id=org,kind="ORGANIZATION",claim_state="DECLARED",valid_at=NOW,provenance_refs=["fixture:org"]),company_node_v0(organization_id=org,record_id="role:review",kind="TEAM_ROLE",claim_state="DECLARED",valid_at=NOW,provenance_refs=["fixture:role"]),company_node_v0(organization_id=org,record_id="tool:desk",kind="TOOL_INSTANCE",claim_state="DECLARED",valid_at=NOW,provenance_refs=["fixture:tool"])]
    links=[company_relation_v0(organization_id=org,relation_id="edge:role",from_record_id=org,to_record_id="role:review",relation_kind="HAS_ROLE",claim_state="DECLARED",valid_at=NOW,provenance_refs=["fixture:role"]),company_relation_v0(organization_id=org,relation_id="edge:tool",from_record_id=org,to_record_id="tool:desk",relation_kind="USES_TOOL",claim_state="DECLARED",valid_at=NOW,provenance_refs=["fixture:tool"])]
    c1=company_model_snapshot_v0(org,nodes,links)
    actors=[{"actor_ref":"actor:ada","actor_kind":"NATURAL_PERSON","identity_ref":"identity:ada","identity_status":"DECLARED","organization_relationships":["EMPLOYMENT"],"claim_state":"DECLARED","provenance_refs":["fixture:actor"],"evidence_refs":["evidence:actor"]}]
    assignments=[{"assignment_ref":"assignment:ada","organization_ref":org,"actor_ref":"actor:ada","function_ref":"function:review","role_record_id":"role:review","unit_ref":"unit:admin","responsibility_refs":["responsibility:review"],"resource_refs":["tool:desk"],"organization_relationship_kind":"EMPLOYMENT","scope_refs":["scope:org"],"declaration_sha256":"a"*64,"claim_state":"DECLARED","lifecycle_state":"DECLARED_ACTIVE","valid_from_utc":"2026-01-01T00:00:00Z","expires_utc":"2027-01-01T00:00:00Z","validity_kind":"FIXED_TERM","temporal_basis_refs":["time:synthetic"],"provenance_refs":["fixture:assignment"],"evidence_refs":["evidence:assignment"]}]
    b2=build_organization_actor_assignment_extension(company_model_snapshot=c1,actors=actors,units=[{"unit_ref":"unit:admin","unit_kind":"SERVICE","owner_organization_ref":org}],responsibilities=[{"responsibility_ref":"responsibility:review","responsibility_kind":"VALIDATION"}],resources=[{"resource_ref":"tool:desk","resource_kind":"TOOL","owner_organization_ref":org}],assignments=assignments)
    b3=build_organization_lifecycle_extension(company_model_snapshot=c1,actor_assignment_extension=b2)
    missions=[{"mission_ref":"mission:review","organization_ref":org,"objective_ref":"objective:review","requester_ref":"actor:ada","unit_ref":"unit:admin","candidate_actor_refs":["actor:ada"] if with_candidate else [],"task_refs":["task:check"],"resource_refs":["tool:desk"],"responsibility_refs":["responsibility:review"],"expected_outcome_refs":["outcome:reviewed"],"required_capability_refs":["capability:review"],"document_state":"PROPOSED","evidence_refs":["evidence:mission"],"provenance_refs":["fixture:mission"]}]+list(extra_missions)
    tasks=[{"task_ref":"task:check","mission_ref":"mission:review","task_kind":"REVIEW","actor_refs":["actor:ada"] if with_candidate else [],"resource_refs":["tool:desk"],"preconditions":[{"status":"SATISFIED_DECLARED"}],"outcome_refs":["outcome:checked"]}]+list(extra_tasks)
    ext=build_mission_delegation_extension(company_model_snapshot=c1,actor_assignment_extension=b2,organization_lifecycle_extension=b3,missions=missions,tasks=tasks,dependencies=deps,capability_claims=capabilities,resource_observations=observations or [],delegation_candidates=delegations,separation_policies=policies)
    return c1,b2,b3,ext

def profile(**kwargs):
    c1,b2,b3,e=fixture(**kwargs)
    return build_mission_delegation_review_profile(company_model_snapshot=c1,actor_assignment_extension=b2,organization_lifecycle_extension=b3,mission_extension=e,reference_time_utc=NOW)

def test_composes_build01_to_build04_and_keeps_guarantees_false():
    p=profile(); assert p["status"]=="BOUND_DECLARATIVE_REVIEW"; assert p["build01_profile"]["c1_verification"]["status"]=="STRUCTURALLY_VALID_UNAUTHENTICATED_CLAIMS"; assert all(v is False for k,v in p.items() if k in {"organization_recognized","identity_authenticated","authority_granted","permission_granted","delegation_activated","mandate_activated","execution_authorized","registry_mutated"})

def test_capability_claim_allows_declared_structural_compatibility_only():
    p=profile(capabilities=[{"claim_ref":"claim:ada","actor_ref":"actor:ada","capability_ref":"capability:review","claim_state":"DECLARED","evidence_refs":["evidence:cap"]}]); assert compatible_actors(p,"mission:review")[0]["state"]=="COMPATIBLE_DECLARED"; assert p["authority_granted"] is False

def test_missing_capability_is_insufficient_information():
    assert compatible_actors(profile(),"mission:review")[0]["state"]=="INSUFFICIENT_INFORMATION"

def test_no_candidates_does_not_infer_availability():
    p=profile(with_candidate=False); assert compatible_actors(p,"mission:review")==[]; assert any(d["code"]=="NO_ACTOR_CANDIDATES_DECLARED" for d in p["diagnostics"])

def test_unknown_actor_candidate_is_retained_as_incompatible():
    c1,b2,b3,e=fixture(); e2=copy.deepcopy(e); e2["missions"][0]["candidate_actor_refs"].append("actor:missing"); from periphery.company_model_compat_v0 import canonical_hash; e2["extension_hash"]=canonical_hash({k:v for k,v in e2.items() if k!="extension_hash"}); p=build_mission_delegation_review_profile(company_model_snapshot=c1,actor_assignment_extension=b2,organization_lifecycle_extension=b3,mission_extension=e2,reference_time_utc=NOW); assert {x["state"] for x in compatible_actors(p,"mission:review")}=={"INSUFFICIENT_INFORMATION","INCOMPATIBLE"}

def test_sequential_tasks_have_documentary_dependency_order():
    p=profile(extra_tasks=[{"task_ref":"task:publish","mission_ref":"mission:review","task_kind":"PUBLISH","outcome_refs":["outcome:published"]}],deps=[{"dependency_ref":"dep:one","mission_ref":"mission:review","from_task_ref":"task:publish","to_task_ref":"task:check","kind":"SEQUENTIAL"}]); assert p["task_reports"]["mission:review"]["documentary_order"]==["task:check","task:publish"]

def test_parallel_dependencies_do_not_create_sequential_order_claim():
    p=profile(extra_tasks=[{"task_ref":"task:publish","mission_ref":"mission:review","outcome_refs":["outcome:x"]}],deps=[{"dependency_ref":"dep:p","mission_ref":"mission:review","from_task_ref":"task:publish","to_task_ref":"task:check","kind":"PARALLEL"}]); assert p["task_reports"]["mission:review"]["documentary_order"]==["task:check","task:publish"]

def test_sequential_cycle_is_reported_and_order_withheld():
    p=profile(extra_tasks=[{"task_ref":"task:two","mission_ref":"mission:review","outcome_refs":["outcome:two"]}],deps=[{"dependency_ref":"dep:a","mission_ref":"mission:review","from_task_ref":"task:check","to_task_ref":"task:two","kind":"SEQUENTIAL"},{"dependency_ref":"dep:b","mission_ref":"mission:review","from_task_ref":"task:two","to_task_ref":"task:check","kind":"SEQUENTIAL"}]); assert p["task_reports"]["mission:review"]["cycles"]==["task:check","task:two"]; assert p["task_reports"]["mission:review"]["documentary_order"]==[]

def test_orphan_dependency_is_error():
    p=profile(deps=[{"dependency_ref":"dep:x","mission_ref":"mission:review","from_task_ref":"task:ghost","to_task_ref":"task:check","kind":"SEQUENTIAL"}]); assert any(d["code"]=="TASK_DEPENDENCY_REFERENCE_INVALID" for d in p["diagnostics"])

def test_task_without_outcome_is_blocking_unknown():
    c1,b2,b3,e=fixture(); e["tasks"][0].pop("outcome_refs"); from periphery.company_model_compat_v0 import canonical_hash; e["extension_hash"]=canonical_hash({k:v for k,v in e.items() if k!="extension_hash"}); p=build_mission_delegation_review_profile(company_model_snapshot=c1,actor_assignment_extension=b2,organization_lifecycle_extension=b3,mission_extension=e,reference_time_utc=NOW); assert blocking_tasks(p,"mission:review")[0]["status"]=="UNKNOWN"

def test_resource_without_observation_is_unknown():
    p=profile(); assert p["resource_reports"]["mission:review"]["resources"][0]["state"]=="INSUFFICIENT_INFORMATION"

def test_resource_unavailable_observation_warns_without_reserving():
    p=profile(observations=[{"observation_ref":"obs:desk","resource_ref":"tool:desk","status":"UNAVAILABLE_DECLARED","valid_from_utc":"2026-01-01T00:00:00Z","valid_to_utc":"2027-01-01T00:00:00Z"}]); row=p["resource_reports"]["mission:review"]["resources"][0]; assert row["state"]=="UNAVAILABLE_DECLARED" and row["reservation_created"] is False

def test_resource_interval_uses_inclusive_start_exclusive_end():
    p=profile(observations=[{"observation_ref":"obs:desk","resource_ref":"tool:desk","status":"AVAILABLE_DECLARED","valid_from_utc":NOW,"valid_to_utc":"2026-12-16T00:00:00Z"}]); assert p["resource_reports"]["mission:review"]["resources"][0]["state"]=="AVAILABLE_DECLARED"

def test_duplicate_mission_reference_rejected():
    c1,b2,b3,e=fixture()
    e["missions"].append(copy.deepcopy(e["missions"][0]))
    from periphery.company_model_compat_v0 import canonical_hash
    e["extension_hash"]=canonical_hash({k:v for k,v in e.items() if k!="extension_hash"})
    p=build_mission_delegation_review_profile(company_model_snapshot=c1,actor_assignment_extension=b2,organization_lifecycle_extension=b3,mission_extension=e,reference_time_utc=NOW)
    assert p["status"]=="HOLD_INVALID_OR_UNBOUND"
    assert p["diagnostics"][0]["code"]=="MISSIONS_DUPLICATE_REFERENCE"

def test_changed_extension_content_without_hash_is_invalid():
    c1,b2,b3,e=fixture(); e["missions"][0]["objective_ref"]="objective:tampered"; p=build_mission_delegation_review_profile(company_model_snapshot=c1,actor_assignment_extension=b2,organization_lifecycle_extension=b3,mission_extension=e,reference_time_utc=NOW); assert p["status"]=="HOLD_INVALID_OR_UNBOUND"

def test_cross_organization_mission_is_error():
    c1,b2,b3,e=fixture(); e["missions"][0]["organization_ref"]="org:other"; from periphery.company_model_compat_v0 import canonical_hash; e["extension_hash"]=canonical_hash({k:v for k,v in e.items() if k!="extension_hash"}); p=build_mission_delegation_review_profile(company_model_snapshot=c1,actor_assignment_extension=b2,organization_lifecycle_extension=b3,mission_extension=e,reference_time_utc=NOW); assert any(d["code"]=="MISSION_ORGANIZATION_MISMATCH" for d in p["diagnostics"])

def test_cross_organization_request_is_external_review():
    p=profile(extra_missions=[{"mission_ref":"mission:cross","organization_ref":"org:synthetic","external_organization_refs":["org:other"],"document_state":"PROPOSED"}]); assert any(d["code"]=="CROSS_ORGANIZATION_MISSION_REQUIRES_REVIEW" for d in p["diagnostics"])

def test_delegation_without_parent_is_blocked_and_never_activated():
    p=profile(delegations=[{"delegation_ref":"delegation:one","organization_ref":"org:synthetic","mission_ref":"mission:review","assignor_ref":"actor:ada","delegatee_ref":"actor:ada","assignment_ref":"assignment:ada","function_ref":"function:review","scope_refs":["scope:org"],"resource_refs":["tool:desk"],"operation_refs":["operation:review"],"limits":["limit:read-only"],"valid_from_utc":NOW,"expires_utc":"2026-12-16T00:00:00Z","conditions":[],"parent_mandate_ref":None,"subdelegation_requested":False}]); d=p["delegation_reviews"][0]; assert d["state"]=="EXTERNAL_REVIEW_REQUIRED" and d["subdelegation_activated"] is False

def test_subdelegation_requires_separate_parent_proof():
    p=profile(delegations=[{"delegation_ref":"delegation:sub","organization_ref":"org:synthetic","mission_ref":"mission:review","parent_mandate_ref":"mandate:declared","subdelegation_requested":True}]); assert any(d["code"]=="SUBDELEGATION_NOT_ESTABLISHED" for d in p["delegation_reviews"][0]["diagnostics"])

def test_expired_delegation_is_temporally_diagnostic_not_revoked():
    p=profile(delegations=[{"delegation_ref":"delegation:expired","organization_ref":"org:synthetic","mission_ref":"mission:review","parent_mandate_ref":"mandate:declared","valid_from_utc":"2026-01-01T00:00:00Z","expires_utc":"2026-06-01T00:00:00Z","subdelegation_requested":False}])
    row=p["delegation_reviews"][0]
    assert row["temporal_status"]=="EXPIRED_DECLARED" and row["state"]=="EXTERNAL_REVIEW_REQUIRED"

def test_naive_delegation_time_is_reported_as_invalid():
    p=profile(delegations=[{"delegation_ref":"delegation:naive","organization_ref":"org:synthetic","mission_ref":"mission:review","parent_mandate_ref":"mandate:declared","valid_from_utc":"2026-01-01T00:00:00","subdelegation_requested":False}])
    assert any(d["code"]=="DELEGATION_TIME_INVALID" for d in p["diagnostics"])

def test_separation_policy_conflict_is_explicit_policy_only():
    c1,b2,b3,e=fixture(policies=[{"policy_ref":"policy:sep","organization_ref":"org:synthetic","mission_ref":"mission:review","role_a_ref":"REQUESTER","role_b_ref":"REQUESTER","rule":"MUST_DIFFER","evidence_refs":["policy:source"]}])
    e["missions"][0]["requester_role_ref"]="actor:ada"
    from periphery.company_model_compat_v0 import canonical_hash
    e["extension_hash"]=canonical_hash({k:v for k,v in e.items() if k!="extension_hash"})
    p=build_mission_delegation_review_profile(company_model_snapshot=c1,actor_assignment_extension=b2,organization_lifecycle_extension=b3,mission_extension=e,reference_time_utc=NOW)
    assert any(d["code"]=="SEPARATION_OF_DUTIES_CONFLICT" for d in p["diagnostics"])

def test_no_separation_policy_is_unknown_not_universal_error():
    p=profile(); assert any(d["code"]=="SEPARATION_POLICY_NOT_REPRESENTED" for d in p["diagnostics"])

def test_read_only_queries_return_synthetic_declarations():
    p=profile(); assert len(missions_for_actor(p,"actor:ada"))==1; assert len(missions_for_unit(p,"unit:admin"))==1; assert len(missions_for_resource(p,"tool:desk"))==1

def test_review_dossier_is_stable_and_non_authorizing():
    p=profile(); d=build_governed_review_dossier(p,"mission:review"); assert d["status"]=="REVIEW_PREPARATION_ONLY" and d["execution_authorized"] is False; assert d["dossier_hash"]==build_governed_review_dossier(p,"mission:review")["dossier_hash"]

def test_unknown_mission_dossier_is_held():
    assert build_governed_review_dossier(profile(),"mission:missing")["status"]=="HOLD_MISSION_UNKNOWN"

def test_actor_departure_impact_is_direct_and_justified_by_reference_path():
    impact=analyze_mission_change_impact(profile(),changed_actor_refs=["actor:ada"])
    assert impact["direct_impacts"][0]["mission_reference"]=="mission:review"
    assert impact["direct_impacts"][0]["justification_path"][0]["via"][0]["relation"]=="MISSION_ACTOR_CANDIDATE"
    assert impact["automatic_reassignment"] is False

def test_unrelated_resource_change_does_not_create_mission_impact():
    assert analyze_mission_change_impact(profile(),changed_resource_refs=["tool:elsewhere"])["direct_impacts"]==[]

def test_mission_dossier_comparison_is_deterministic_and_non_authorizing():
    p=profile(); changed=copy.deepcopy(p); changed["missions"][0]["deadline_utc"]="2026-12-20T00:00:00Z"
    delta=compare_mission_review_dossiers(p,changed)
    assert delta["modified_missions"]==["mission:review"] and delta["authorization_inferred"] is False

def test_native_mandate_binding_preserves_parent_missing_refusal():
    c1,b2,_,_=fixture(); result=prepare_mission_mandate_candidate(company_model_snapshot=c1,actor_assignment_extension=b2,assignment_ref="assignment:ada",reference_time_utc=NOW,native_request={}); assert result["native_result"]["reason"]=="EXPLICIT_PARENT_MANDATE_REQUIRED"; assert result["mandate_activated"] is False

def test_expired_assignment_not_treated_as_compatible():
    c1,b2,b3,e=fixture()
    b2=copy.deepcopy(b2)
    b2["assignments"][0]["expires_utc"]="2026-01-01T00:00:00Z"
    from periphery.company_model_compat_v0 import canonical_hash
    b2["extension_hash"]=canonical_hash({k:v for k,v in b2.items() if k!="extension_hash"})
    b3=build_organization_lifecycle_extension(company_model_snapshot=c1,actor_assignment_extension=b2)
    e=build_mission_delegation_extension(company_model_snapshot=c1,actor_assignment_extension=b2,organization_lifecycle_extension=b3,missions=e["missions"],tasks=e["tasks"])
    p=build_mission_delegation_review_profile(company_model_snapshot=c1,actor_assignment_extension=b2,organization_lifecycle_extension=b3,mission_extension=e,reference_time_utc=NOW)
    assert compatible_actors(p,"mission:review")[0]["state"]!="COMPATIBLE_DECLARED"

def test_explicit_precondition_unknown_blocks_task_projection():
    p=profile(extra_tasks=[{"task_ref":"task:unknown","mission_ref":"mission:review","preconditions":[{"status":"UNKNOWN"}],"outcome_refs":["outcome:x"]}]); assert "task:unknown" in [x["task_reference"] for x in blocking_tasks(p,"mission:review")]

def test_determinism_input_immutability_and_json_serialization():
    c1,b2,b3,e=fixture(); before=copy.deepcopy((c1,b2,b3,e)); a=build_mission_delegation_review_profile(company_model_snapshot=c1,actor_assignment_extension=b2,organization_lifecycle_extension=b3,mission_extension=e,reference_time_utc=NOW); z=build_mission_delegation_review_profile(company_model_snapshot=c1,actor_assignment_extension=b2,organization_lifecycle_extension=b3,mission_extension=e,reference_time_utc=NOW); assert a["profile_hash"]==z["profile_hash"]; assert (c1,b2,b3,e)==before; json.dumps(a,sort_keys=True)

@pytest.mark.parametrize("bad",[None,[],"mission",{"schema":"bad"}])
def test_malformed_extension_holds(bad):
    c1,b2,b3,_=fixture(); p=build_mission_delegation_review_profile(company_model_snapshot=c1,actor_assignment_extension=b2,organization_lifecycle_extension=b3,mission_extension=bad,reference_time_utc=NOW); assert p["status"]=="HOLD_INVALID_OR_UNBOUND"; assert p["authority_granted"] is False



