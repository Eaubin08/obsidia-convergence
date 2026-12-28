"""BUILD04: deterministic, read-only mission and bounded-delegation review.

This additive product view composes Company Model C1 and BUILD01-03.
All mission, task, capability, resource and delegation records are claims.
Nothing here grants authority, schedules/reserves resources, or executes work.
"""
from __future__ import annotations

import copy
import datetime as dt
import json
from typing import Any, Iterable

from obsidia_product_organization_assignments_v1 import (
    build_organization_actor_assignment_profile,
    prepare_assignment_mandate_candidate,
)
from obsidia_product_organization_lifecycle_v1 import (
    build_organization_lifecycle_profile,
)
from periphery.company_model_compat_v0 import canonical_hash
from periphery.company_model_v0 import verify_company_model_snapshot_v0

SCHEMA = "P1_PRODUCT_MISSION_DELEGATION_REVIEW_EXTENSION_V1"
PROFILE_SCHEMA = "P1_PRODUCT_MISSION_DELEGATION_REVIEW_PROFILE_V1"
_REVIEW_STATES = {"DRAFT", "PROPOSED", "DOCUMENTED", "REVIEW_REQUIRED", "WAITING", "REFUSED_DOCUMENTED", "SUSPENSION_PROJECTED", "REALLOCATION_PROJECTED", "CANCELLATION_PROPOSED", "CLOSED_DECLARED", "ARCHIVED_DOCUMENTARY", "UNKNOWN"}
_TOP = {"schema", "organization_id", "company_model_snapshot_hash", "actor_assignment_extension_hash", "organization_lifecycle_extension_hash", "missions", "tasks", "dependencies", "capability_claims", "resource_observations", "delegation_candidates", "separation_policies", "extension_hash"}
_FIELDS = {
 "missions": {"mission_ref", "organization_ref", "objective_ref", "description_ref", "requester_ref", "beneficiary_ref", "unit_ref", "lead_actor_ref", "candidate_actor_refs", "task_refs", "resource_refs", "responsibility_refs", "expected_outcome_refs", "constraint_refs", "priority_ref", "deadline_utc", "required_capability_refs", "requester_role_ref", "preparer_role_ref", "executor_role_ref", "verifier_role_ref", "validator_role_ref", "supervisor_role_ref", "start_condition_refs", "closure_condition_refs", "mandate_refs", "evidence_refs", "provenance_refs", "document_state", "external_organization_refs"},
 "tasks": {"task_ref", "mission_ref", "parent_task_ref", "task_kind", "description_ref", "operation_ref", "actor_refs", "function_refs", "responsibility_refs", "resource_refs", "preconditions", "outcome_refs", "validation_ref", "stop_condition_refs", "external_dependency_refs", "evidence_refs", "provenance_refs"},
 "dependencies": {"dependency_ref", "mission_ref", "from_task_ref", "to_task_ref", "kind", "condition_ref", "contract_ref", "evidence_refs"},
 "capability_claims": {"claim_ref", "actor_ref", "capability_ref", "claim_state", "valid_from_utc", "valid_to_utc", "evidence_refs", "provenance_refs"},
 "resource_observations": {"observation_ref", "resource_ref", "status", "valid_from_utc", "valid_to_utc", "capacity_value", "capacity_unit", "mission_ref", "evidence_refs", "provenance_refs"},
 "delegation_candidates": {"delegation_ref", "organization_ref", "mission_ref", "assignor_ref", "delegatee_ref", "assignment_ref", "function_ref", "scope_refs", "resource_refs", "operation_refs", "limits", "valid_from_utc", "expires_utc", "conditions", "parent_mandate_ref", "subdelegation_requested", "evidence_refs", "provenance_refs", "verification_state"},
 "separation_policies": {"policy_ref", "organization_ref", "mission_ref", "role_a_ref", "role_b_ref", "rule", "evidence_refs", "provenance_refs"},
}
_PRIMARY = {"missions":"mission_ref", "tasks":"task_ref", "dependencies":"dependency_ref", "capability_claims":"claim_ref", "resource_observations":"observation_ref", "delegation_candidates":"delegation_ref", "separation_policies":"policy_ref"}
_GUARANTEES = {"organization_recognized":False, "identity_authenticated":False, "authority_granted":False, "permission_granted":False, "delegation_activated":False, "mandate_activated":False, "execution_authorized":False, "registry_mutated":False}


def build_mission_delegation_extension(*, company_model_snapshot: dict[str, Any], actor_assignment_extension: dict[str, Any], organization_lifecycle_extension: dict[str, Any], missions: Iterable[dict[str, Any]]=(), tasks: Iterable[dict[str, Any]]=(), dependencies: Iterable[dict[str, Any]]=(), capability_claims: Iterable[dict[str, Any]]=(), resource_observations: Iterable[dict[str, Any]]=(), delegation_candidates: Iterable[dict[str, Any]]=(), separation_policies: Iterable[dict[str, Any]]=()) -> dict[str, Any]:
    """Normalize an additive declarative extension bound to exact prior snapshots."""
    valid, reason = verify_company_model_snapshot_v0(company_model_snapshot)
    if not valid: raise ValueError(f"C1_SNAPSHOT_INVALID:{reason}")
    body = {"schema":SCHEMA, "organization_id":company_model_snapshot["organization_id"], "company_model_snapshot_hash":company_model_snapshot["snapshot_hash"], "actor_assignment_extension_hash":actor_assignment_extension.get("extension_hash"), "organization_lifecycle_extension_hash":organization_lifecycle_extension.get("extension_hash")}
    for key, rows in (("missions",missions),("tasks",tasks),("dependencies",dependencies),("capability_claims",capability_claims),("resource_observations",resource_observations),("delegation_candidates",delegation_candidates),("separation_policies",separation_policies)):
        normalized=[]
        for row in rows:
            if type(row) is not dict or set(row)-_FIELDS[key]: raise ValueError(f"{key.upper()}_FIELDS_INVALID")
            value=copy.deepcopy(row)
            if not isinstance(value.get(_PRIMARY[key]),str) or not value[_PRIMARY[key]]: raise ValueError(f"{key.upper()}_REFERENCE_REQUIRED")
            normalized.append(value)
        normalized.sort(key=lambda x:(str(x[_PRIMARY[key]]), canonical_hash(x)))
        body[key]=normalized
    _json(body)
    _unique(body)
    return {**body,"extension_hash":canonical_hash(body)}


def build_mission_delegation_review_profile(*, company_model_snapshot: dict[str, Any], actor_assignment_extension: dict[str, Any], organization_lifecycle_extension: dict[str, Any], mission_extension: Any, reference_time_utc: str) -> dict[str, Any]:
    """Compose BUILD01-04 into stable diagnostics at an explicit reference instant."""
    b03=build_organization_lifecycle_profile(company_model_snapshot=company_model_snapshot, actor_assignment_extension=actor_assignment_extension, organization_lifecycle_extension=organization_lifecycle_extension, reference_time_utc=reference_time_utc)
    b02=b03.get("build02_profile") or {}
    errors=_verify(mission_extension)
    bound=(not errors and b03.get("status")=="BOUND_DECLARATIVE_PROFILE" and mission_extension["organization_id"]==b03.get("organization_reference") and mission_extension["company_model_snapshot_hash"]==b03.get("company_model_snapshot_reference") and mission_extension["actor_assignment_extension_hash"]==b02.get("actor_assignment_extension_reference") and mission_extension["organization_lifecycle_extension_hash"]==b03.get("build03_extension_reference"))
    ds=[_diag("ERROR",e,None,e) for e in errors]
    if not bound and not errors: ds.append(_diag("ERROR","MISSION_EXTENSION_REFERENCE_MISMATCH",None,"Mission records must bind the exact C1, BUILD02 and BUILD03 references."))
    if bound: ds.extend(_structure_diagnostics(mission_extension,b02,reference_time_utc))
    missions=copy.deepcopy(mission_extension.get("missions",[])) if bound else []
    tasks=copy.deepcopy(mission_extension.get("tasks",[])) if bound else []
    deps=copy.deepcopy(mission_extension.get("dependencies",[])) if bound else []
    compat={m["mission_ref"]:_actor_compatibility(m,b02,mission_extension,reference_time_utc) for m in missions} if bound else {}
    task_reports={m["mission_ref"]:_task_report(m,tasks,deps) for m in missions} if bound else {}
    resource_reports={m["mission_ref"]:_resource_report(m,b02,mission_extension,reference_time_utc) for m in missions} if bound else {}
    delegation_reports=[_delegation_report(d,mission_extension,missions,b02,b03.get("reference_time_utc")) for d in mission_extension.get("delegation_candidates",[])] if bound else []
    separation=[_separation_report(m,b02,mission_extension) for m in missions] if bound else []
    for report in task_reports.values(): ds.extend(report["diagnostics"])
    for report in resource_reports.values(): ds.extend(report["diagnostics"])
    ds.extend(x for report in compat.values() for x in report["diagnostics"])
    ds.extend(x for report in delegation_reports for x in report["diagnostics"])
    ds.extend(x for report in separation for x in report["diagnostics"])
    ds.sort(key=lambda x:(x["category"],x["code"],x["object_ref"] or "",x["detail"]))
    result={"schema":PROFILE_SCHEMA,"status":"BOUND_DECLARATIVE_REVIEW" if bound else "HOLD_INVALID_OR_UNBOUND","state_kind":"DECLARED_STATE","reference_time_utc":reference_time_utc,"organization_reference":b03.get("organization_reference"),"company_model_snapshot_reference":b03.get("company_model_snapshot_reference"),"build01_profile":copy.deepcopy((b02.get("build01_organization_profile") or {})),"build02_profile":b02,"build03_profile":b03,"mission_extension_reference":mission_extension.get("extension_hash") if bound else None,"missions":missions,"tasks":tasks,"task_reports":task_reports,"actor_compatibility":compat,"resource_reports":resource_reports,"delegation_reviews":delegation_reports,"separation_of_duties":separation,"diagnostics":ds,"missing_information":[d for d in ds if d["category"] in {"UNKNOWN","WARNING","NOT_REPRESENTED","EXTERNAL_PROOF_REQUIRED"}],"contract_limits":["MISSIONS_AND_CAPABILITIES_ARE_ADDITIVE_DECLARATIONS_NOT_C1_FIELDS","COMPATIBILITY_IS_NOT_AUTHORIZATION_OR_AVAILABILITY","RESOURCE_OBSERVATIONS_DO_NOT_RESERVE_RESOURCES","DELEGATION_REQUIRES_AN_EXISTING_EXPLICIT_PARENT_MANDATE","REVIEW_DOSSIER_IS_NOT_PRE_ALLOW_OR_EXECUTION","NO_TRANSLATION_OR_ORCHESTRATION_LAYER_ADDED"],"external_proofs_required":["MISSION_AND_TASK_PROVENANCE_AUTHENTICITY","ACTOR_IDENTITY_AND_CAPABILITY_VERIFICATION","RESOURCE_CONTROL_AND_AVAILABILITY","MANDATE_PARENT_AND_DELEGATION_AUTHORITY","REQUIRED_NATIVE_APPROVALS"],**_GUARANTEES}
    result["profile_hash"]=canonical_hash(result)
    return result


def compatible_actors(profile: dict[str,Any], mission_ref: str) -> list[dict[str,Any]]:
    return copy.deepcopy(profile.get("actor_compatibility",{}).get(mission_ref,{}).get("candidates",[]))

def missions_for_actor(profile: dict[str,Any], actor_ref: str) -> list[dict[str,Any]]:
    return [copy.deepcopy(m) for m in profile.get("missions",[]) if actor_ref in (m.get("candidate_actor_refs") or []) or m.get("lead_actor_ref")==actor_ref or any(actor_ref in t.get("actor_refs",[]) for t in profile.get("tasks",[]) if t.get("mission_ref")==m.get("mission_ref"))]

def missions_for_unit(profile: dict[str,Any], unit_ref: str) -> list[dict[str,Any]]:
    return [copy.deepcopy(m) for m in profile.get("missions",[]) if m.get("unit_ref")==unit_ref]

def missions_for_resource(profile: dict[str,Any], resource_ref: str) -> list[dict[str,Any]]:
    return [copy.deepcopy(m) for m in profile.get("missions",[]) if resource_ref in (m.get("resource_refs") or []) or any(resource_ref in t.get("resource_refs",[]) for t in profile.get("tasks",[]) if t.get("mission_ref")==m.get("mission_ref"))]

def blocking_tasks(profile: dict[str,Any], mission_ref: str) -> list[dict[str,Any]]:
    return copy.deepcopy(profile.get("task_reports",{}).get(mission_ref,{}).get("blocking_tasks",[]))

def analyze_mission_change_impact(profile: dict[str,Any], *, changed_actor_refs: Iterable[str]=(), changed_assignment_refs: Iterable[str]=(), changed_resource_refs: Iterable[str]=(), changed_unit_refs: Iterable[str]=()) -> dict[str,Any]:
    """Find mission/task links to an explicit proposed change; never execute or revoke."""
    actors=set(changed_actor_refs); assignments=set(changed_assignment_refs); resources=set(changed_resource_refs); units=set(changed_unit_refs)
    impacts=[]
    for mission in profile.get("missions",[]):
        mr=mission.get("mission_ref"); direct=[]
        if mission.get("unit_ref") in units: direct.append({"reference":mission.get("unit_ref"),"relation":"MISSION_UNIT"})
        for ref in sorted(actors & (set(mission.get("candidate_actor_refs",[])) | {mission.get("lead_actor_ref")})):
            direct.append({"reference":ref,"relation":"MISSION_ACTOR_CANDIDATE"})
        for ref in sorted(resources & set(mission.get("resource_refs",[]))): direct.append({"reference":ref,"relation":"MISSION_RESOURCE"})
        tasks=[]
        for task in profile.get("tasks",[]):
            if task.get("mission_ref")!=mr: continue
            hit=[]
            hit += [{"reference":x,"relation":"TASK_ACTOR"} for x in sorted(actors & set(task.get("actor_refs",[])))]
            hit += [{"reference":x,"relation":"TASK_RESOURCE"} for x in sorted(resources & set(task.get("resource_refs",[])))]
            if hit: tasks.append({"task_reference":task.get("task_ref"),"via":hit})
        if direct or tasks:
            impacts.append({"mission_reference":mr,"impact":"DIRECT","justification_path":[{"from":"PROPOSED_CHANGE","to":mr,"via":direct+tasks}],"affected_tasks":tasks,"requires_review":True})
    status="ANALYZED" if profile.get("status")=="BOUND_DECLARATIVE_REVIEW" else "UNKNOWN"
    return {"schema":"P1_MISSION_CHANGE_IMPACT_V1","status":status,"impact_kind":"PROJECTED_STATE","direct_impacts":impacts,"indirect_impacts":[],"potential_impacts":[{"impact":"POTENTIAL","reason":"BUILD03 organization transitions and mission references require a joined projection for indirect paths.","state":"NOT_COMPUTED"}] if impacts else [],"unknowns":["Assignment references are not exposed as direct mission fields; changes must currently be mapped through actor/resource/unit links."] if assignments else [],"automatic_reassignment":False,"automatic_revocation":False,"execution_performed":False,"authority_granted":False,"permission_granted":False,"impact_hash":canonical_hash({"status":status,"impacts":impacts,"assignments":sorted(assignments)})}

def compare_mission_review_dossiers(before: dict[str,Any], after: dict[str,Any]) -> dict[str,Any]:
    """Compare two documentary review views by mission reference."""
    left={m["mission_ref"]:m for m in before.get("missions",[])}; right={m["mission_ref"]:m for m in after.get("missions",[])}
    added=sorted(set(right)-set(left)); removed=sorted(set(left)-set(right)); modified=sorted(ref for ref in set(left)&set(right) if canonical_hash(left[ref])!=canonical_hash(right[ref]))
    return {"schema":"P1_MISSION_REVIEW_COMPARISON_V1","before_state":"DECLARED_STATE","after_state":"DECLARED_STATE","added_missions":added,"removed_missions":removed,"modified_missions":modified,"unchanged_missions":sorted(ref for ref in set(left)&set(right) if ref not in modified),"authorization_inferred":False,"comparison_hash":canonical_hash({"added":added,"removed":removed,"modified":modified})}

def build_governed_review_dossier(profile: dict[str,Any], mission_ref: str) -> dict[str,Any]:
    mission=next((m for m in profile.get("missions",[]) if m.get("mission_ref")==mission_ref),None)
    if mission is None: return {"schema":"P1_GOVERNED_REVIEW_DOSSIER_V1","status":"HOLD_MISSION_UNKNOWN","mission_reference":mission_ref,**_GUARANTEES,"dossier_hash":canonical_hash({"mission_reference":mission_ref,"status":"HOLD_MISSION_UNKNOWN"})}
    body={"schema":"P1_GOVERNED_REVIEW_DOSSIER_V1","status":"REVIEW_PREPARATION_ONLY","state_kind":"DECLARED_STATE","mission":copy.deepcopy(mission),"tasks":[copy.deepcopy(t) for t in profile.get("tasks",[]) if t.get("mission_ref")==mission_ref],"task_analysis":copy.deepcopy(profile.get("task_reports",{}).get(mission_ref)),"actor_candidates":compatible_actors(profile,mission_ref),"resource_analysis":copy.deepcopy(profile.get("resource_reports",{}).get(mission_ref)),"delegations":[copy.deepcopy(d) for d in profile.get("delegation_reviews",[]) if d.get("mission_reference")==mission_ref],"separation_of_duties":copy.deepcopy(next((s for s in profile.get("separation_of_duties",[]) if s.get("mission_reference")==mission_ref),None)),"diagnostics":[copy.deepcopy(d) for d in profile.get("diagnostics",[]) if d.get("object_ref")==mission_ref or d.get("mission_ref")==mission_ref],"proofs_available":sorted(set(mission.get("evidence_refs",[]))),"proofs_missing":["INDEPENDENT_PROVENANCE_AUTHENTICATION","NATIVE_REVIEW_EVIDENCE_AS_REQUIRED"],"native_binding":{"BUILD02_prepare_assignment_mandate_candidate":"CALLER_MUST_SUPPLY_EXPLICIT_EXISTING_PARENT_MANDATE","PRE":"NOT_CALLED","BINDER":"NOT_CALLED","SIGMA":"CONSULTATIVE_ONLY","C655_C675_C875":"NOT_MUTATED"},"references":{"c1":profile.get("company_model_snapshot_reference"),"build03":profile.get("build03_profile",{}).get("build03_extension_reference"),"mission_extension":profile.get("mission_extension_reference")},**_GUARANTEES}
    body["dossier_hash"]=canonical_hash(body)
    return body


def prepare_mission_mandate_candidate(*, company_model_snapshot:dict[str,Any], actor_assignment_extension:dict[str,Any], assignment_ref:str, reference_time_utc:str, native_request:Any)->dict[str,Any]:
    """Delegate to BUILD02's native refusal/candidate wrapper; never invent parent data."""
    result=prepare_assignment_mandate_candidate(company_model_snapshot=company_model_snapshot,actor_assignment_extension=actor_assignment_extension,assignment_ref=assignment_ref,reference_time_utc=reference_time_utc,request=native_request)
    return {"schema":"P1_BUILD04_NATIVE_MANDATE_BINDING_V1","native_result":result,"candidate_only":bool(result.get("candidate_only")),"authority_granted":False,"permission_granted":False,"mandate_activated":False,"execution_authorized":False,"registry_mutated":False}


def _actor_compatibility(m,b02,ext,at):
    actors={a.get("actor_ref"):a for a in b02.get("actors",[])}; assigns={a.get("actor_ref"):a for a in b02.get("assignments",[]) if a.get("temporal_status")=="IN_EFFECT_AS_DECLARED"}; claims={}
    for c in ext.get("capability_claims",[]): claims.setdefault(c.get("actor_ref"),set()).add(c.get("capability_ref"))
    required=set(m.get("required_capability_refs",[])); candidates=[]; diagnostics=[]
    refs=set(m.get("candidate_actor_refs",[]))
    refs.update(tref for t in ext.get("tasks",[]) if t.get("mission_ref")==m["mission_ref"] for tref in t.get("actor_refs",[]))
    for ref in sorted(refs):
        actor=actors.get(ref); assn=assigns.get(ref); reasons=[]
        if actor is None: state="INCOMPATIBLE"; reasons.append("ACTOR_NOT_DECLARED")
        elif assn is None: state="INCOMPATIBLE"; reasons.append("NO_ACTIVE_AS_DECLARED_ASSIGNMENT")
        elif actor.get("actor_kind")=="UNKNOWN": state="INSUFFICIENT_INFORMATION"; reasons.append("ACTOR_KIND_UNKNOWN")
        else:
            assigned_org={a.get("organization_ref") for a in b02.get("assignments",[]) if a.get("actor_ref")==ref}
            if m.get("organization_ref") not in assigned_org: state="INCOMPATIBLE"; reasons.append("ORGANIZATION_ASSIGNMENT_MISMATCH")
            else:
                unit=m.get("unit_ref")
                if unit and assn.get("unit_ref")!=unit: state="INSUFFICIENT_INFORMATION"; reasons.append("UNIT_ASSIGNMENT_NOT_MATCHED")
                elif required and not required.issubset(claims.get(ref,set())): state="INSUFFICIENT_INFORMATION"; reasons.append("EXPLICIT_CAPABILITY_CLAIM_MISSING")
                else: state="COMPATIBLE_DECLARED"; reasons.append("DECLARED_ASSIGNMENT_MATCHES_SCOPE")
        candidates.append({"actor_reference":ref,"state":state,"reasons":reasons,"capabilities_declared":sorted(claims.get(ref,set()))})
    if not refs: diagnostics.append(_diag("UNKNOWN","NO_ACTOR_CANDIDATES_DECLARED",m["mission_ref"],"No candidate is inferred from silence."))
    if any(c["state"]=="COMPATIBLE_DECLARED" for c in candidates): diagnostics.append(_diag("EXTERNAL_PROOF_REQUIRED","CANDIDATE_COMPATIBILITY_NOT_AUTHORIZATION",m["mission_ref"],"Identity, capacity and authority require separate review."))
    return {"mission_reference":m["mission_ref"],"candidates":candidates,"diagnostics":diagnostics}


def _task_report(m,tasks,deps):
    rows=[t for t in tasks if t.get("mission_ref")==m["mission_ref"]]; ids={t.get("task_ref") for t in rows}; ds=[d for d in deps if d.get("mission_ref")==m["mission_ref"]]; diagnostics=[]
    for t in rows:
        for ref in t.get("resource_refs",[]):
            if ref not in m.get("resource_refs",[]): diagnostics.append(_diag("WARNING","TASK_RESOURCE_NOT_DECLARED_BY_MISSION",t.get("task_ref"),ref))
    for d in ds:
        if d.get("from_task_ref") not in ids or d.get("to_task_ref") not in ids:
            diagnostics.append(_diag("ERROR","TASK_DEPENDENCY_REFERENCE_INVALID",d.get("dependency_ref"),"Dependency endpoint is not a task in this mission."))
    edges=[(d.get("from_task_ref"),d.get("to_task_ref")) for d in ds if d.get("kind")=="SEQUENTIAL" and d.get("from_task_ref") in ids and d.get("to_task_ref") in ids]
    cycles=_cycles(ids,edges)
    for ref in cycles: diagnostics.append(_diag("ERROR","SEQUENTIAL_TASK_CYCLE",ref,"Sequential dependency cycle prevents a documentary order."))
    order=[] if cycles or any(x["category"]=="ERROR" for x in diagnostics) else _toposort(ids,edges)
    blockers=[t["task_ref"] for t in rows if not t.get("outcome_refs") or t.get("preconditions") and any(p.get("status") not in {"SATISFIED_DECLARED","VERIFIED_NATIVE"} for p in t["preconditions"] if isinstance(p,dict))]
    for ref in blockers: diagnostics.append(_diag("UNKNOWN","TASK_OUTCOME_OR_PRECONDITION_INCOMPLETE",ref,"Missing expected outcome or precondition is not established."))
    return {"mission_reference":m["mission_ref"],"task_count":len(rows),"documentary_order":order,"blocking_tasks":[{"task_reference":x,"status":"UNKNOWN"} for x in sorted(blockers)],"cycles":cycles,"diagnostics":diagnostics,"execution_performed":False}


def _resource_report(m,b02,ext,at):
    known={r.get("resource_ref") for r in b02.get("resources",[])}; observations=ext.get("resource_observations",[]); diagnostics=[]; rows=[]
    for ref in sorted(set(m.get("resource_refs",[]))):
        resource=next((r for r in b02.get("resources",[]) if r.get("resource_ref")==ref),None); obs=[o for o in observations if o.get("resource_ref")==ref and (o.get("mission_ref") in (None,m["mission_ref"]))]
        for item in obs:
            start=_parse_time(item.get("valid_from_utc")) if item.get("valid_from_utc") else None; end=_parse_time(item.get("valid_to_utc")) if item.get("valid_to_utc") else None
            if item.get("valid_from_utc") and start is None or item.get("valid_to_utc") and end is None or start and end and end<=start:
                diagnostics.append(_diag("ERROR","RESOURCE_OBSERVATION_INTERVAL_INVALID",item.get("observation_ref"),"Times require timezone-aware ISO-8601 and end is exclusive."))
        if ref not in known: state="UNKNOWN"; diagnostics.append(_diag("UNKNOWN","RESOURCE_NOT_IN_BUILD02",ref,"Resource reference is not represented in BUILD02."))
        elif not obs: state="INSUFFICIENT_INFORMATION"; diagnostics.append(_diag("UNKNOWN","RESOURCE_AVAILABILITY_UNOBSERVED",ref,"No explicit availability observation."))
        else:
            obs=sorted(obs,key=lambda x:(x.get("valid_from_utc") or "",x["observation_ref"]))
            active=[o for o in obs if _interval_contains(o.get("valid_from_utc"),o.get("valid_to_utc"),at)]
            state=active[-1].get("status") if active else "UNKNOWN"
            if len(active)>1: state="CONFLICT_DETECTED"; diagnostics.append(_diag("ERROR","RESOURCE_OBSERVATION_OVERLAP",ref,"Multiple active observations apply."))
            if state not in {"AVAILABLE_DECLARED","UNAVAILABLE_DECLARED","SHARED_DECLARED","UNKNOWN"}: state="UNKNOWN"
            if state in {"UNKNOWN","UNAVAILABLE_DECLARED"}: diagnostics.append(_diag("UNKNOWN" if state=="UNKNOWN" else "WARNING","RESOURCE_NOT_AVAILABLE_AS_DECLARED",ref,state))
        rows.append({"resource_reference":ref,"state":state,"resource_declared":resource is not None,"reservation_created":False})
    return {"mission_reference":m["mission_ref"],"resources":rows,"diagnostics":diagnostics}


def _delegation_report(d,ext,missions,b02,at):
    m=next((x for x in missions if x.get("mission_ref")==d.get("mission_ref")),None); diagnostics=[]
    start=_parse_time(d.get("valid_from_utc")); end=_parse_time(d.get("expires_utc")); ref=_parse_time(at)
    temporal="UNKNOWN"
    if d.get("valid_from_utc") is not None and start is None or d.get("expires_utc") is not None and end is None:
        diagnostics.append(_diag("ERROR","DELEGATION_TIME_INVALID",d.get("delegation_ref"),"Delegation times require timezone-aware ISO-8601."))
    elif start and end and end<=start:
        temporal="INCOMPATIBLE"; diagnostics.append(_diag("ERROR","DELEGATION_INTERVAL_INVALID",d.get("delegation_ref"),"End is exclusive and must be later than start."))
    elif ref and start and ref<start: temporal="FUTURE_DECLARED"
    elif ref and end and ref>=end: temporal="EXPIRED_DECLARED"
    elif ref and start: temporal="IN_EFFECT_AS_DECLARED"
    if m is None: status="INCOMPATIBLE"; diagnostics.append(_diag("ERROR","DELEGATION_MISSION_UNKNOWN",d.get("delegation_ref"),"Mission reference is not present."))
    elif d.get("organization_ref")!=m.get("organization_ref"): status="INCOMPATIBLE"; diagnostics.append(_diag("ERROR","DELEGATION_ORGANIZATION_MISMATCH",d.get("delegation_ref"),"Delegation organization differs from its mission."))
    elif not d.get("parent_mandate_ref"): status="EXTERNAL_REVIEW_REQUIRED"; diagnostics.append(_diag("EXTERNAL_PROOF_REQUIRED","EXPLICIT_PARENT_MANDATE_REQUIRED",d.get("delegation_ref"),"No parent mandate is fabricated or inferred."))
    else: status="EXTERNAL_REVIEW_REQUIRED"; diagnostics.append(_diag("EXTERNAL_PROOF_REQUIRED","PARENT_MANDATE_NOT_RESOLVED_BY_BUILD04",d.get("delegation_ref"),"A reference alone proves no rights, scope or subdelegation authority."))
    if d.get("subdelegation_requested") is True: diagnostics.append(_diag("EXTERNAL_PROOF_REQUIRED","SUBDELEGATION_NOT_ESTABLISHED",d.get("delegation_ref"),"Explicit native parent authorization and depth rules are required."))
    return {"delegation_reference":d.get("delegation_ref"),"mission_reference":d.get("mission_ref"),"state":status,"temporal_status":temporal,"parent_mandate_reference":d.get("parent_mandate_ref"),"subdelegation_activated":False,"candidate_only":True,"diagnostics":diagnostics}


def _separation_report(m,b02,ext):
    policies=[p for p in ext.get("separation_policies",[]) if p.get("mission_ref") in (None,m["mission_ref"]) and p.get("organization_ref")==m.get("organization_ref")]; diagnostics=[]; results=[]
    if not policies: diagnostics.append(_diag("UNKNOWN","SEPARATION_POLICY_NOT_REPRESENTED",m["mission_ref"],"No applicable explicit separation policy was supplied."))
    for p in policies:
        role_fields={"REQUESTER":"requester_role_ref","PREPARER":"preparer_role_ref","EXECUTOR":"executor_role_ref","VERIFIER":"verifier_role_ref","VALIDATOR":"validator_role_ref","SUPERVISOR":"supervisor_role_ref"}; left=m.get(role_fields.get(p.get("role_a_ref"),p.get("role_a_ref"))); right=m.get(role_fields.get(p.get("role_b_ref"),p.get("role_b_ref"))); rule=p.get("rule")
        if rule=="MUST_DIFFER" and left is not None and left==right: state="CONFLICT_DETECTED"; diagnostics.append(_diag("ERROR","SEPARATION_OF_DUTIES_CONFLICT",m["mission_ref"],p["policy_ref"]))
        elif left is None or right is None: state="UNKNOWN"; diagnostics.append(_diag("UNKNOWN","SEPARATION_ROLE_UNASSIGNED",m["mission_ref"],p["policy_ref"]))
        else: state="SATISFIED_AS_DECLARED"
        results.append({"policy_reference":p["policy_ref"],"rule":rule,"state":state})
    return {"mission_reference":m["mission_ref"],"policies":results,"diagnostics":diagnostics}


def _structure_diagnostics(ext,b02,at):
    ds=[]; missions={m["mission_ref"] for m in ext["missions"]}; tasks={t["task_ref"] for t in ext["tasks"]}; actors={a.get("actor_ref") for a in b02.get("actors",[])}; units={u.get("unit_ref") for u in b02.get("units",[])}; resources={r.get("resource_ref") for r in b02.get("resources",[])}
    for m in ext["missions"]:
        if m.get("organization_ref")!=ext["organization_id"]: ds.append(_diag("ERROR","MISSION_ORGANIZATION_MISMATCH",m["mission_ref"],"Mission belongs to another organization."))
        if m.get("document_state","UNKNOWN") not in _REVIEW_STATES: ds.append(_diag("ERROR","MISSION_STATE_INVALID",m["mission_ref"],"State is outside the documentary lifecycle."))
        if m.get("unit_ref") and m["unit_ref"] not in units: ds.append(_diag("UNKNOWN","MISSION_UNIT_NOT_REPRESENTED",m["mission_ref"],m["unit_ref"]))
        if set(m.get("external_organization_refs",[])): ds.append(_diag("EXTERNAL_PROOF_REQUIRED","CROSS_ORGANIZATION_MISSION_REQUIRES_REVIEW",m["mission_ref"],"Interorganization authority and purpose are not established."))
    for t in ext["tasks"]:
        if t.get("mission_ref") not in missions: ds.append(_diag("ERROR","TASK_MISSION_REFERENCE_INVALID",t["task_ref"],"Task mission is missing."))
        for ref in t.get("actor_refs",[]):
            if ref not in actors: ds.append(_diag("UNKNOWN","TASK_ACTOR_NOT_DECLARED",t["task_ref"],ref))
        for ref in t.get("resource_refs",[]):
            if ref not in resources: ds.append(_diag("UNKNOWN","TASK_RESOURCE_NOT_REPRESENTED",t["task_ref"],ref))
    for m in ext["missions"]:
        for ref in m.get("candidate_actor_refs",[]):
            if ref not in actors: ds.append(_diag("UNKNOWN","MISSION_CANDIDATE_NOT_DECLARED",m["mission_ref"],ref))
        for ref in m.get("resource_refs",[]):
            if ref not in resources: ds.append(_diag("UNKNOWN","MISSION_RESOURCE_NOT_REPRESENTED",m["mission_ref"],ref))
    for d in ext["dependencies"]:
        if d.get("mission_ref") not in missions: ds.append(_diag("ERROR","DEPENDENCY_MISSION_REFERENCE_INVALID",d["dependency_ref"],"Dependency mission is missing."))
    for r in ext["resource_observations"]:
        if r.get("resource_ref") not in resources: ds.append(_diag("UNKNOWN","OBSERVATION_RESOURCE_NOT_REPRESENTED",r["observation_ref"],r["resource_ref"]))
    return ds


def _verify(ext):
    if type(ext) is not dict or set(ext)-_TOP or not _TOP.issubset(ext): return ["MISSION_EXTENSION_FIELDS_INVALID"]
    if ext.get("schema")!=SCHEMA: return ["MISSION_EXTENSION_SCHEMA_INVALID"]
    body={k:v for k,v in ext.items() if k!="extension_hash"}
    if canonical_hash(body)!=ext.get("extension_hash"): return ["MISSION_EXTENSION_HASH_INVALID"]
    try: _json(body); _unique(ext)
    except (TypeError,ValueError) as e: return [str(e) or "MISSION_EXTENSION_INVALID"]
    for key in _FIELDS:
        for row in ext.get(key,[]):
            if type(row) is not dict or set(row)-_FIELDS[key]: return [f"{key.upper()}_FIELDS_INVALID"]
    return []


def _unique(ext):
    for k,field in _PRIMARY.items():
        refs=[r[field] for r in ext[k]]
        if len(set(refs))!=len(refs): raise ValueError(f"{k.upper()}_DUPLICATE_REFERENCE")

def _json(v): json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)
def _diag(cat,code,ref,detail): return {"category":cat,"code":code,"object_ref":ref,"detail":str(detail)}
def _interval_contains(start,end,at):
    at_value=_parse_time(at); start_value=_parse_time(start) if start else None; end_value=_parse_time(end) if end else None
    if at_value is None or start and start_value is None or end and end_value is None: return False
    if start_value and end_value and end_value<=start_value: return False
    return (start_value is None or start_value<=at_value) and (end_value is None or at_value<end_value)

def _parse_time(value):
    if not isinstance(value,str): return None
    try:
        parsed=dt.datetime.fromisoformat(value.replace("Z","+00:00"))
        if parsed.tzinfo is None or parsed.utcoffset() is None: return None
        return parsed.astimezone(dt.timezone.utc)
    except (ValueError,OverflowError):
        return None

def _cycles(ids,edges):
    graph={x:[] for x in ids}
    for a,b in edges: graph[a].append(b)
    visiting=set(); done=set(); cyclic=set()
    def visit(x,path):
        if x in visiting: cyclic.update(path[path.index(x):]); return
        if x in done:return
        visiting.add(x); path.append(x)
        for y in graph[x]: visit(y,path)
        path.pop(); visiting.remove(x); done.add(x)
    for x in sorted(ids): visit(x,[])
    return sorted(cyclic)

def _toposort(ids,edges):
    prereq={x:set() for x in ids}
    for a,b in edges: prereq[a].add(b)
    out=[]; remaining=set(ids)
    while remaining:
        ready=sorted(x for x in remaining if prereq[x].isdisjoint(remaining))
        if not ready:return []
        out.extend(ready); remaining.difference_update(ready)
    return out

