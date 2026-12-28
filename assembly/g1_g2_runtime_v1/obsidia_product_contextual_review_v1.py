"""BUILD05 contextual review adapter: documentation checks and native refusals only."""
from __future__ import annotations

import copy
from typing import Any

from obsidia_product_mission_delegation_review_v1 import prepare_mission_mandate_candidate
from periphery.company_model_compat_v0 import canonical_hash

STATUSES={"STRUCTURALLY_READY_FOR_REVIEW","MISSING_INFORMATION","UNKNOWN","INCOMPATIBLE","EXTERNAL_PROOF_REQUIRED","NATIVE_REFUSAL","REVIEW_REQUIRED","HOLD"}
_FORBIDDEN={"allow","act","execute","authorized","authorization_granted","permission_granted","authority_granted","sovereign_allow"}


def evaluate_contextual_review(*, request:dict[str,Any], organization_profile:dict[str,Any], assignment_profile:dict[str,Any], mission_profile:dict[str,Any], company_model_snapshot:dict[str,Any], actor_assignment_extension:dict[str,Any])->dict[str,Any]:
    """Prepare a context checklist. This is not a permission or eligibility engine."""
    issues=[]; org=request.get("organization_ref"); snap=request.get("snapshot_reference")
    if org!=organization_profile.get("organization_reference") or snap!=organization_profile.get("company_model_snapshot_reference"):
        issues.append(_issue("INCOMPATIBLE","ORGANIZATION_OR_SNAPSHOT_MISMATCH","Request must bind the exact current organization and C1 snapshot."))
    if organization_profile.get("status") not in {"DIAGNOSTIC_READY","BOUND_DECLARATIVE_PROFILE"}:
        issues.append(_issue("HOLD","ORGANIZATION_PROFILE_NOT_BOUND","BUILD01-03 profiles are not bound and ready for review."))
    actor_ref=request.get("actor_ref"); actor=next((x for x in assignment_profile.get("actors",[]) if x.get("actor_ref")==actor_ref),None) if actor_ref else None
    if actor_ref and actor is None: issues.append(_issue("INCOMPATIBLE","ACTOR_NOT_DECLARED","Actor reference is absent from BUILD02."))
    elif actor is None: issues.append(_issue("MISSING_INFORMATION","REQUESTER_ACTOR_NOT_PROVIDED","A declared requester actor was not supplied."))
    elif actor.get("identity_status") not in {"AUTHENTICATED_NATIVE","VERIFIED_NATIVE"}:
        issues.append(_issue("EXTERNAL_PROOF_REQUIRED","ACTOR_IDENTITY_NOT_AUTHENTICATED","Declared identity status is not native authentication."))
    mission_ref=request.get("mission_ref"); mission=next((x for x in mission_profile.get("missions",[]) if x.get("mission_ref")==mission_ref),None) if mission_ref else None
    if mission_ref and mission is None: issues.append(_issue("INCOMPATIBLE","MISSION_NOT_DECLARED","Mission reference is absent from BUILD04."))
    assignment_ref=request.get("parameters",{}).get("assignment_ref") if isinstance(request.get("parameters"),dict) else None
    assignment=next((x for x in assignment_profile.get("assignments",[]) if x.get("assignment_ref")==assignment_ref),None) if assignment_ref else None
    if assignment_ref and assignment is None: issues.append(_issue("INCOMPATIBLE","ASSIGNMENT_NOT_DECLARED","Assignment reference is absent from BUILD02."))
    if assignment and assignment.get("temporal_status")!="IN_EFFECT_AS_DECLARED": issues.append(_issue("INCOMPATIBLE","ASSIGNMENT_NOT_IN_EFFECT_AS_DECLARED","Assignment is not declared in effect at the explicit reference time."))
    if assignment and actor_ref and assignment.get("actor_ref")!=actor_ref: issues.append(_issue("INCOMPATIBLE","ASSIGNMENT_ACTOR_MISMATCH","Assignment holder differs from the requested actor."))
    function_ref=request.get("function_ref")
    if assignment and function_ref and assignment.get("function_ref")!=function_ref: issues.append(_issue("INCOMPATIBLE","ASSIGNMENT_FUNCTION_MISMATCH","Declared assignment function differs from the requested function."))
    responsibility_ref=request.get("responsibility_ref")
    if assignment and responsibility_ref and responsibility_ref not in assignment.get("responsibility_refs",[]): issues.append(_issue("INCOMPATIBLE","ASSIGNMENT_RESPONSIBILITY_MISMATCH","Requested responsibility is not linked by the declared assignment."))
    requested_scopes=set(request.get("scope_refs",[]))
    if assignment and requested_scopes and not requested_scopes.issubset(set(assignment.get("scope_refs",[]))): issues.append(_issue("INCOMPATIBLE","ASSIGNMENT_SCOPE_MISMATCH","Requested scope is not contained in the declared assignment scope."))
    resource_ref=request.get("resource_ref")
    if resource_ref and not any(x.get("resource_ref")==resource_ref for x in assignment_profile.get("resources",[])):
        issues.append(_issue("UNKNOWN","RESOURCE_NOT_REPRESENTED","Resource is not present in the bound BUILD02 representation."))
    if resource_ref and mission:
        resource_row=next((r for r in mission_profile.get("resource_reports",{}).get(mission_ref,{}).get("resources",[]) if r.get("resource_reference")==resource_ref),None)
        if resource_row is None: issues.append(_issue("INCOMPATIBLE","RESOURCE_NOT_LINKED_TO_MISSION","Resource is not among the mission's declared resources."))
        elif resource_row.get("state")=="UNAVAILABLE_DECLARED": issues.append(_issue("INCOMPATIBLE","RESOURCE_UNAVAILABLE_AS_DECLARED","Mission resource is explicitly observed as unavailable at the reference time."))
        elif resource_row.get("state") in {"UNKNOWN","INSUFFICIENT_INFORMATION"}: issues.append(_issue("UNKNOWN","RESOURCE_AVAILABILITY_UNKNOWN","No applicable availability conclusion is available."))
    evidence=request.get("evidence_refs",[])
    if not evidence: issues.append(_issue("MISSING_INFORMATION","EVIDENCE_REFERENCES_MISSING","No evidence references were supplied; references would still require external verification."))
    if mission and not mission.get("mandate_refs"): issues.append(_issue("REVIEW_REQUIRED","MISSION_HAS_NO_DECLARED_MANDATE_REFERENCE","No mandate reference is declared for this mission."))
    if request.get("mandate_refs"): issues.append(_issue("EXTERNAL_PROOF_REQUIRED","MANDATE_REFERENCES_NOT_RESOLVED","Mandate references are carried through but BUILD05 does not resolve native registry state."))
    if request.get("jurisdiction_ref"): issues.append(_issue("EXTERNAL_PROOF_REQUIRED","JURISDICTION_NOT_RESOLVED","Jurisdiction is not resolved by this product adapter; native C875 review remains separate."))
    if not any(x["status"] in {"INCOMPATIBLE","HOLD"} for x in issues):
        issues.append(_issue("EXTERNAL_PROOF_REQUIRED","NATIVE_CONTEXTUAL_AUTHORITY_NOT_RESOLVED","BUILD05 does not resolve jurisdiction, permission, revocation or sovereign authority."))
    native=None
    params=request.get("parameters",{}) if isinstance(request.get("parameters"),dict) else {}
    if params.get("prepare_native_mandate_candidate") is True:
        if not assignment_ref:
            issues.append(_issue("MISSING_INFORMATION","ASSIGNMENT_REFERENCE_REQUIRED_FOR_NATIVE_PREPARATION","Supply a declared BUILD02 assignment reference."))
        else:
            native_request=params.get("native_mandate_request",{})
            native=prepare_mission_mandate_candidate(company_model_snapshot=company_model_snapshot,actor_assignment_extension=actor_assignment_extension,assignment_ref=assignment_ref,reference_time_utc=request["reference_time_utc"],native_request=native_request)
            nres=native.get("native_result",{}); nreason=nres.get("reason") or nres.get("native_result",{}).get("reason")
            if nreason:
                issues.append(_issue("NATIVE_REFUSAL",str(nreason),"Native BUILD02 mandate preparation refused or held the candidate."))
    priorities={"INCOMPATIBLE":0,"HOLD":1,"NATIVE_REFUSAL":2,"MISSING_INFORMATION":3,"UNKNOWN":4,"EXTERNAL_PROOF_REQUIRED":5,"REVIEW_REQUIRED":6,"STRUCTURALLY_READY_FOR_REVIEW":7}
    issues.sort(key=lambda x:(priorities.get(x["status"],9),x["code"],x["detail"]))
    statuses={x["status"] for x in issues}
    overall="HOLD" if "HOLD" in statuses else "INCOMPATIBLE" if "INCOMPATIBLE" in statuses else "NATIVE_REFUSAL" if "NATIVE_REFUSAL" in statuses else "MISSING_INFORMATION" if "MISSING_INFORMATION" in statuses else "EXTERNAL_PROOF_REQUIRED" if "EXTERNAL_PROOF_REQUIRED" in statuses else "REVIEW_REQUIRED"
    result={"schema":"P1_PRODUCT_CONTEXTUAL_REVIEW_V1","status":overall,"request_reference":request.get("request_id"),"organization_reference":org,"snapshot_reference":snap,"mission_reference":mission_ref,"actor_reference":actor_ref,"assignment_reference":assignment_ref,"conditions":issues,"native_result_preserved":copy.deepcopy(native),"review_packet_prepared":True,"submission_performed":False,"this_layer_grants_authority":False,"this_layer_grants_permission":False,"execution_authorized":False,"registry_mutated":False}
    result["review_hash"]=canonical_hash(result)
    return result


def explain_native_refusal(native_result:Any, *, reference: str|None=None)->dict[str,Any]:
    """Keep the native payload intact and add a separate explanatory envelope."""
    payload=copy.deepcopy(native_result)
    reason=None
    if isinstance(payload,dict):
        reason=payload.get("reason")
        if not reason and isinstance(payload.get("native_result"),dict): reason=payload["native_result"].get("reason")
    table={"EXPLICIT_PARENT_MANDATE_REQUIRED":{"condition":"A caller-supplied, existing parent mandate object is required by the native candidate contract.","expected":"Provide a real native parent mandate reference and proof through the competent governed process.","blocked":["candidate mandate preparation","delegation scope review","registration or activation"],"scope":"This is a candidate-preparation precondition, not an authority finding."}}
    explanation=table.get(reason,{"condition":"The native result contains a refusal or hold requiring its own contract-specific review.","expected":"Retain the native result and satisfy only documented native preconditions.","blocked":["dependent candidate preparation"],"scope":"BUILD05 does not override native results."})
    return {"schema":"P1_NATIVE_REFUSAL_EXPLANATION_V1","native_code":reason,"native_result":payload,"origin":"BUILD02 prepare_assignment_mandate_candidate -> native prepare_company_role_mandate_candidate","reference":reference,**explanation,"bypass_offered":False,"native_result_replaced":False}


def _issue(status,code,detail): return {"status":status,"code":code,"detail":detail}
