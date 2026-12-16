"""BUILD05 read-only local administrative journey over P1 Product BUILD01-04."""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from typing import Any

from obsidia_product_organization_completeness_v1 import build_organization_completeness_profile
from obsidia_product_organization_assignments_v1 import (
    build_organization_actor_assignment_profile, declared_responsibilities,
    functions_for_actor, list_declared_actors, prepare_assignment_mandate_candidate,
)
from obsidia_product_organization_lifecycle_v1 import (
    actors_in_function, actors_in_unit, build_organization_lifecycle_profile,
    compare_organization_states, organization_structure, project_organization_change,
    responsibilities_for_actor,
)
from obsidia_product_mission_delegation_review_v1 import (
    analyze_mission_change_impact, blocking_tasks, build_governed_review_dossier,
    build_mission_delegation_review_profile, compatible_actors, missions_for_actor,
    missions_for_resource, missions_for_unit,
)
from obsidia_product_contextual_review_v1 import evaluate_contextual_review, explain_native_refusal
from periphery.company_model_compat_v0 import canonical_hash
from periphery.company_model_v0 import verify_company_model_snapshot_v0

DATA_SCHEMA="P1_PRODUCT_ADMIN_DATA_V1"
REQUEST_SCHEMA="P1_PRODUCT_ADMIN_REQUEST_V1"
DATA_FIELDS={"schema","company_model_snapshot","actor_assignment_extension","organization_lifecycle_extension","mission_extension"}
REQUEST_FIELDS={"schema","version","request_id","organization_ref","snapshot_reference","operation","requester_ref","reference_time_utc","actor_ref","unit_ref","mission_ref","resource_ref","function_ref","responsibility_ref","jurisdiction_ref","scope_refs","parameters","evidence_refs","mandate_refs","format"}
FORBIDDEN_FIELDS={"allow","act","execute","authorized","authorization_granted","permission_granted","authority_granted","sovereign_allow","write_registry","activate_mandate"}
OPERATIONS={"overview","completeness","structure","units","actors","actor","roles","assignments","responsibilities","resources","missions","mission","tasks","delegations","dependencies","impacts","project-change","compare","eligibility","review","explain","evidence","replay","export"}
PARAM_FIELDS={"transition_refs","changed_actor_refs","changed_assignment_refs","changed_resource_refs","changed_unit_refs","assignment_ref","prepare_native_mandate_candidate","native_mandate_request","operation","detail"}
REF_RE=re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:/-]{0,200}$")
MAX_INPUT_BYTES=16*1024*1024


class JourneyError(ValueError):
    def __init__(self, code:str, detail:str, exit_code:int=2):
        super().__init__(detail); self.code=code; self.exit_code=exit_code


def load_json_object(path:str|Path)->dict[str,Any]:
    file=Path(path)
    if not file.is_file(): raise JourneyError("INPUT_FILE_NOT_FOUND","The requested input file does not exist.")
    if file.stat().st_size>MAX_INPUT_BYTES: raise JourneyError("INPUT_TOO_LARGE","Input exceeds the 16 MiB product limit.")
    try: value=json.loads(file.read_text(encoding="utf-8-sig"),parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
    except (UnicodeError,json.JSONDecodeError,ValueError) as exc: raise JourneyError("INPUT_JSON_INVALID",f"Input is not valid strict JSON ({type(exc).__name__}).") from exc
    if type(value) is not dict: raise JourneyError("INPUT_OBJECT_REQUIRED","Input JSON root must be an object.")
    return value


def validate_data(data:Any)->dict[str,Any]:
    if type(data) is not dict or set(data)!=DATA_FIELDS: raise JourneyError("DATA_CONTRACT_INVALID","Data envelope must contain exactly the versioned BUILD01-04 source fields.")
    if data.get("schema")!=DATA_SCHEMA: raise JourneyError("DATA_SCHEMA_UNKNOWN","Unsupported product data schema.")
    valid,reason=verify_company_model_snapshot_v0(data.get("company_model_snapshot"))
    if not valid: raise JourneyError("C1_SNAPSHOT_INVALID",str(reason))
    for key in ("actor_assignment_extension","organization_lifecycle_extension","mission_extension"):
        if type(data.get(key)) is not dict: raise JourneyError("DATA_EXTENSION_INVALID",f"{key} must be a JSON object.")
    return data


def normalize_request(raw:Any,data:dict[str,Any], *, operation_override:str|None=None, actor:str|None=None, unit:str|None=None, mission:str|None=None, resource:str|None=None, at:str|None=None, output_format:str|None=None)->dict[str,Any]:
    if raw is None: raw={}
    if type(raw) is not dict: raise JourneyError("REQUEST_OBJECT_REQUIRED","Administrative request must be a JSON object.")
    if set(raw)&FORBIDDEN_FIELDS: raise JourneyError("AUTHORITY_INJECTION_REFUSED","Request contains authority-bearing fields.")
    if raw.get("schema",REQUEST_SCHEMA)!=REQUEST_SCHEMA: raise JourneyError("REQUEST_SCHEMA_UNKNOWN","Unsupported administrative request schema.")
    if raw.get("version","1.0")!="1.0": raise JourneyError("REQUEST_VERSION_UNKNOWN","Unsupported administrative request version.")
    extra=set(raw)-REQUEST_FIELDS
    if extra: raise JourneyError("REQUEST_FIELDS_UNKNOWN","Unsupported request fields: "+", ".join(sorted(extra)))
    c1=data["company_model_snapshot"]; params=copy.deepcopy(raw.get("parameters",{}))
    if type(params) is not dict or set(params)-PARAM_FIELDS: raise JourneyError("REQUEST_PARAMETERS_INVALID","Request parameters are malformed or unsupported.")
    op=operation_override or raw.get("operation")
    if op not in OPERATIONS: raise JourneyError("OPERATION_UNSUPPORTED",f"Unsupported operation: {op!r}.")
    org=raw.get("organization_ref",c1["organization_id"])
    snap=raw.get("snapshot_reference",c1["snapshot_hash"])
    if org!=c1["organization_id"] or snap!=c1["snapshot_hash"]: raise JourneyError("ORGANIZATION_OR_SNAPSHOT_MISMATCH","Request must use the exact organization and C1 snapshot in the input.",3)
    ref_time=at or raw.get("reference_time_utc")
    if not isinstance(ref_time,str) or _parse_time(ref_time) is None: raise JourneyError("REFERENCE_TIME_REQUIRED","Supply a timezone-aware ISO-8601 --at value.")
    if operation_override is None and raw.get("operation")!=op: raise JourneyError("OPERATION_UNSUPPORTED","Request operation is not supported.")
    for key,value in (("actor_ref",actor or raw.get("actor_ref")),("unit_ref",unit or raw.get("unit_ref")),("mission_ref",mission or raw.get("mission_ref")),("resource_ref",resource or raw.get("resource_ref"))):
        if value is not None and (not isinstance(value,str) or not REF_RE.fullmatch(value)): raise JourneyError("REFERENCE_INVALID",f"{key} must be a bounded reference string.")
    for key in ("function_ref","responsibility_ref","jurisdiction_ref"):
        value=raw.get(key)
        if value is not None and (not isinstance(value,str) or not REF_RE.fullmatch(value)): raise JourneyError("REFERENCE_INVALID",f"{key} must be a bounded reference string.")
    for key in ("evidence_refs","mandate_refs"):
        vals=raw.get(key,[])
        if type(vals) is not list or any(not isinstance(x,str) or not REF_RE.fullmatch(x) for x in vals): raise JourneyError("REFERENCE_LIST_INVALID",f"{key} must be a list of reference strings.")
    scopes=raw.get("scope_refs",[])
    if type(scopes) is not list or any(not isinstance(x,str) or not REF_RE.fullmatch(x) for x in scopes): raise JourneyError("REFERENCE_LIST_INVALID","scope_refs must be a list of reference strings.")
    request={"schema":REQUEST_SCHEMA,"version":"1.0","request_id":raw.get("request_id"),"organization_ref":org,"snapshot_reference":snap,"operation":op,"requester_ref":raw.get("requester_ref"),"reference_time_utc":_normalize_time(ref_time),"actor_ref":actor or raw.get("actor_ref"),"unit_ref":unit or raw.get("unit_ref"),"mission_ref":mission or raw.get("mission_ref"),"resource_ref":resource or raw.get("resource_ref"),"function_ref":raw.get("function_ref"),"responsibility_ref":raw.get("responsibility_ref"),"jurisdiction_ref":raw.get("jurisdiction_ref"),"scope_refs":sorted(set(scopes)),"parameters":params,"evidence_refs":sorted(set(raw.get("evidence_refs",[]))),"mandate_refs":sorted(set(raw.get("mandate_refs",[]))),"format":output_format or raw.get("format","json")}
    if request["format"] not in {"json","text","markdown"}: raise JourneyError("FORMAT_UNSUPPORTED","Supported formats are json, text and markdown.")
    if request["requester_ref"] is not None and (not isinstance(request["requester_ref"],str) or not REF_RE.fullmatch(request["requester_ref"])): raise JourneyError("REQUESTER_REFERENCE_INVALID","requester_ref must be a reference string.")
    if not request["request_id"]: request["request_id"]="request:"+canonical_hash({k:v for k,v in request.items() if k!="request_id"})[:24]
    elif not isinstance(request["request_id"],str) or not REF_RE.fullmatch(request["request_id"]): raise JourneyError("REQUEST_ID_INVALID","request_id must be a bounded reference string.")
    return request


def build_profiles(data:dict[str,Any],reference_time_utc:str)->dict[str,Any]:
    data=validate_data(data); c1=data["company_model_snapshot"]; b2ext=data["actor_assignment_extension"]; b3ext=data["organization_lifecycle_extension"]; b4ext=data["mission_extension"]
    c1p=build_organization_completeness_profile(c1)
    b2=build_organization_actor_assignment_profile(company_model_snapshot=c1,actor_assignment_extension=b2ext,reference_time_utc=reference_time_utc)
    b3=build_organization_lifecycle_profile(company_model_snapshot=c1,actor_assignment_extension=b2ext,organization_lifecycle_extension=b3ext,reference_time_utc=reference_time_utc)
    b4=build_mission_delegation_review_profile(company_model_snapshot=c1,actor_assignment_extension=b2ext,organization_lifecycle_extension=b3ext,mission_extension=b4ext,reference_time_utc=reference_time_utc)
    return {"c1":c1p,"build01":c1p,"build02":b2,"build03":b3,"build04":b4}


def run_journey(data:dict[str,Any], request:dict[str,Any])->dict[str,Any]:
    data=validate_data(data); request=normalize_request(request,data)
    profiles=build_profiles(data,request["reference_time_utc"]); op=request["operation"]; b1=profiles["build01"]; b2=profiles["build02"]; b3=profiles["build03"]; b4=profiles["build04"]
    if b4.get("organization_reference")!=request["organization_ref"]: raise JourneyError("PROFILE_ORGANIZATION_MISMATCH","BUILD04 does not bind this organization.",3)
    actor=request.get("actor_ref"); unit=request.get("unit_ref"); mission=request.get("mission_ref"); resource=request.get("resource_ref"); params=request["parameters"]
    if op=="overview": value=_overview(profiles)
    elif op=="completeness": value=b1
    elif op=="structure": value=organization_structure(b3)
    elif op=="units": value=[x for x in b3.get("structure",{}).get("units",[]) if unit is None or x.get("unit_ref")==unit]
    elif op=="actors":
        rows=list_declared_actors(b2,organization_ref=request["organization_ref"])
        if unit is not None:
            refs={a.get("actor_ref") for a in b2.get("assignments",[]) if a.get("unit_ref")==unit}
            rows=[x for x in rows if x.get("actor_ref") in refs]
        value=rows
    elif op=="actor": value=_one([x for x in b2.get("actors",[]) if x.get("actor_ref")==actor],"ACTOR_NOT_FOUND",actor)
    elif op=="roles": value=b2.get("functions",[])
    elif op=="assignments": value=[x for x in b2.get("assignments",[]) if (actor is None or x.get("actor_ref")==actor) and (unit is None or x.get("unit_ref")==unit)]
    elif op=="responsibilities": value=declared_responsibilities(b2,actor_ref=actor)
    elif op=="resources": value=[x for x in b2.get("resources",[]) if resource is None or x.get("resource_ref")==resource]
    elif op=="missions": value=[x for x in b4.get("missions",[]) if (mission is None or x.get("mission_ref")==mission) and (unit is None or x.get("unit_ref")==unit) and (actor is None or any(m.get("mission_ref")==x.get("mission_ref") for m in missions_for_actor(b4,actor))) and (resource is None or any(m.get("mission_ref")==x.get("mission_ref") for m in missions_for_resource(b4,resource)))]
    elif op=="mission": value=_one([x for x in b4.get("missions",[]) if x.get("mission_ref")==mission],"MISSION_NOT_FOUND",mission)
    elif op=="tasks": value=[x for x in b4.get("tasks",[]) if mission is None or x.get("mission_ref")==mission]
    elif op=="delegations": value=[x for x in b4.get("delegation_reviews",[]) if mission is None or x.get("mission_reference")==mission]
    elif op=="dependencies": value=[x for x in b4.get("mission_extension_reference") and data["mission_extension"].get("dependencies",[]) or [] if mission is None or x.get("mission_ref")==mission]
    elif op=="impacts": value=_impacts(data,profiles,request)
    elif op=="project-change":
        refs=params.get("transition_refs")
        if not isinstance(refs,list) or not refs: raise JourneyError("TRANSITION_REFERENCES_REQUIRED","project-change requires parameters.transition_refs.")
        value=project_organization_change(company_model_snapshot=data["company_model_snapshot"],actor_assignment_extension=data["actor_assignment_extension"],organization_lifecycle_extension=data["organization_lifecycle_extension"],reference_time_utc=request["reference_time_utc"],transition_refs=refs)
    elif op=="compare": value=_compare(data,profiles,request)
    elif op=="eligibility":
        value=_context_review(request,data,b3,b2,b4)
    elif op=="review":
        if not mission: raise JourneyError("MISSION_REFERENCE_REQUIRED","review requires --mission.")
        dossier=build_governed_review_dossier(b4,mission)
        eligibility=_context_review(request,data,b3,b2,b4)
        value={"schema":"P1_ADMIN_GOVERNED_REVIEW_PACKET_V1","request":request,"organization_overview":_overview(profiles),"mission_dossier":dossier,"contextual_review":eligibility,"native_refusals":_native_refusal_explanations(eligibility),"references":{"c1":data["company_model_snapshot"]["snapshot_hash"],"build02":data["actor_assignment_extension"]["extension_hash"],"build03":data["organization_lifecycle_extension"]["extension_hash"],"build04":data["mission_extension"]["extension_hash"]},"provenance_refs":sorted(set(request.get("evidence_refs",[])+dossier.get("proofs_available",[]))),"limits":["DECLARATIONS_ARE_NOT_AUTHENTICATED","REVIEW_PACKET_IS_NOT_AUTHORIZATION","NO_REGISTRY_WRITE_OR_EXECUTION"],"authority_granted":False,"permission_granted":False,"execution_authorized":False,"registry_mutated":False}
        value["packet_hash"]=canonical_hash(value)
    elif op=="explain":
        eligibility=_context_review(request,data,b3,b2,b4)
        value=_native_refusal_explanations(eligibility)
        if not value: value={"schema":"P1_EXPLANATION_V1","status":eligibility["status"],"conditions":eligibility["conditions"],"native_result_replaced":False}
    elif op=="evidence": value=_evidence_view(request,profiles,data)
    elif op=="replay":
        target=params.get("operation")
        if target not in OPERATIONS-{"replay","export"}: raise JourneyError("REPLAY_OPERATION_INVALID","replay requires parameters.operation naming a supported read-only operation.")
        replay_request={**request,"operation":target,"parameters":{k:v for k,v in params.items() if k!="operation"}}
        first=run_journey(data,replay_request); second=run_journey(data,replay_request); first_hash=canonical_hash(first); second_hash=canonical_hash(second)
        value={"schema":"P1_ADMIN_DOCUMENTARY_REPLAY_V1","operation":target,"first_result_hash":first_hash,"second_result_hash":second_hash,"deterministic":first_hash==second_hash,"result":first,"input_mutation":"NONE","external_authenticity":"NOT_ESTABLISHED"}
    elif op=="export":
        if not mission: raise JourneyError("MISSION_REFERENCE_REQUIRED","export requires --mission.")
        review_request={**request,"operation":"review"}
        review_first=run_journey(data,review_request); review_second=run_journey(data,review_request)
        replay={"first_hash":canonical_hash(review_first),"second_hash":canonical_hash(review_second),"deterministic":canonical_hash(review_first)==canonical_hash(review_second),"external_authenticity":"NOT_ESTABLISHED"}
        report=_markdown_review(review_first["result"])+"\n## Rejeu documentaire\n\n- Déterminisme local : `"+str(replay["deterministic"]).lower()+"`\n- Empreinte du dossier : `"+replay["first_hash"]+"`\n- Authenticité externe : `NOT_ESTABLISHED`\n"
        value={"schema":"P1_ADMIN_EXPORT_V1","format":"markdown","report":report,"documentary_replay":replay,"export_requested":True,"output_path_not_recorded":True}
    else: raise JourneyError("OPERATION_UNSUPPORTED",f"Unsupported operation: {op}.")
    result={"schema":"P1_PRODUCT_ADMIN_RESULT_V1","request":request,"operation_status":"READ_ONLY_RESULT","result":value,"source_profile_statuses":{"build01":b1.get("c1_verification",{}).get("status"),"build02":b2.get("status"),"build03":b3.get("status"),"build04":b4.get("status")},"references":{"organization":request["organization_ref"],"snapshot":request["snapshot_reference"],"profile_hashes":{k:v.get("profile_hash") for k,v in profiles.items()}},"organization_recognized":False,"identity_authenticated":False,"authority_granted":False,"permission_granted":False,"delegation_activated":False,"mandate_activated":False,"execution_authorized":False,"registry_mutated":False}
    result["result_hash"]=canonical_hash(result)
    return result


def render_result(result:dict[str,Any],format:str)->str:
    if format=="json": return json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+"\n"
    if format=="markdown": return _markdown_result(result)
    lines=[f"P1 administration — {result['request']['operation']}",f"Statut: {result['operation_status']}",f"Organisation: {result['request']['organization_ref']}",f"Demande: {result['request']['request_id']}","Résultat:"]
    payload=result.get("result")
    if isinstance(payload,dict):
        for k,v in payload.items():
            if k in {"result","profile","build01","build02","build03","build04"}: continue
            lines.append(f"  {k}: {v if isinstance(v,(str,int,float,bool)) or v is None else json.dumps(v,ensure_ascii=False,sort_keys=True)}")
    else: lines.append(json.dumps(payload,ensure_ascii=False,sort_keys=True))
    lines.extend(["Autorité accordée: false","Permission accordée: false","Exécution autorisée: false"])
    return "\n".join(lines)+"\n"


def write_export_new(path:str|Path,content:str)->Path:
    target=Path(path)
    if target.exists(): raise JourneyError("EXPORT_TARGET_EXISTS","Export refuses to overwrite an existing file.",3)
    target.parent.mkdir(parents=True,exist_ok=True)
    try:
        with target.open("x",encoding="utf-8",newline="\n") as stream: stream.write(content)
    except FileExistsError as exc: raise JourneyError("EXPORT_TARGET_EXISTS","Export refuses to overwrite an existing file.",3) from exc
    return target


def _overview(p):
    b1,b2,b3,b4=p["build01"],p["build02"],p["build03"],p["build04"]
    return {"schema":"P1_CONSOLIDATED_ORGANIZATION_VIEW_V1","organization_reference":b1.get("organization_reference"),"organization_identity_state":"DECLARED_NOT_RECOGNIZED","c1_snapshot_reference":b1.get("snapshot_reference"),"profiles":{"build01":b1.get("profile_hash"),"build02":b2.get("profile_hash"),"build03":b3.get("profile_hash"),"build04":b4.get("profile_hash")},"profile_states":{"build01":b1.get("c1_verification",{}).get("status"),"build02":b2.get("status"),"build03":b3.get("status"),"build04":b4.get("status")},"counts":{"units":len(b3.get("structure",{}).get("units",[])),"actors":len(b2.get("actors",[])),"assignments":len(b2.get("assignments",[])),"functions":len(b2.get("functions",[])),"responsibilities":len(b2.get("responsibilities",[])),"resources":len(b2.get("resources",[])),"missions":len(b4.get("missions",[])),"tasks":len(b4.get("tasks",[])),"delegations":len(b4.get("delegation_reviews",[]))},"diagnostics":{"build01":_diagnostic_counts(b1.get("diagnostics",[])),"build02":b2.get("diagnostic_counts",{}),"build03":len(b3.get("diagnostics",[])),"build04":len(b4.get("diagnostics",[]))},"state_kind":"DECLARED_STATE","external_proof_categories":sorted(set(b1.get("external_proofs_required",[])+b2.get("external_proofs_required",[])+b4.get("external_proofs_required",[]))),"authority_granted":False,"permission_granted":False,"execution_authorized":False}

def _context_review(request,data,b3,b2,b4):
    return evaluate_contextual_review(request=request,organization_profile=b3,assignment_profile=b2,mission_profile=b4,company_model_snapshot=data["company_model_snapshot"],actor_assignment_extension=data["actor_assignment_extension"])

def _diagnostic_counts(rows):
    counts={}
    for row in rows:
        category=row.get("category","UNKNOWN") if isinstance(row,dict) else "UNKNOWN"
        counts[category]=counts.get(category,0)+1
    return counts


def _impacts(data,p,request):
    params=request["parameters"]
    b03=project_organization_change(company_model_snapshot=data["company_model_snapshot"],actor_assignment_extension=data["actor_assignment_extension"],organization_lifecycle_extension=data["organization_lifecycle_extension"],reference_time_utc=request["reference_time_utc"],transition_refs=params.get("transition_refs",[])) if params.get("transition_refs") else None
    b04=analyze_mission_change_impact(p["build04"],changed_actor_refs=params.get("changed_actor_refs",[]),changed_assignment_refs=params.get("changed_assignment_refs",[]),changed_resource_refs=params.get("changed_resource_refs",[]),changed_unit_refs=params.get("changed_unit_refs",[]))
    return {"schema":"P1_COMBINED_IMPACT_VIEW_V1","build03_projection":b03,"build04_mission_impacts":b04,"state_kind":"PROJECTED_STATE","automatic_reassignment":False,"automatic_revocation":False}


def _compare(data,p,request):
    params=request["parameters"]; projection=project_organization_change(company_model_snapshot=data["company_model_snapshot"],actor_assignment_extension=data["actor_assignment_extension"],organization_lifecycle_extension=data["organization_lifecycle_extension"],reference_time_utc=request["reference_time_utc"],transition_refs=params.get("transition_refs",[])) if params.get("transition_refs") else None
    if projection:
        before={"assignments":p["build02"].get("assignments",[]),"units":p["build02"].get("units",[])}; after={"assignments":projection.get("assignments",[]),"units":projection.get("units",[])}
        delta=compare_organization_states(before,after)
    else: delta={"status":"NO_PROJECTION_SUPPLIED","changes":[],"projection_authorized":False}
    return {"schema":"P1_ADMIN_BEFORE_AFTER_V1","projection":projection,"comparison":delta,"mission_comparison":"MISSION_DECLARATIONS_RETAINED; compare mission profiles separately","authorization_inferred":False}


def _native_refusal_explanations(eligibility):
    native=eligibility.get("native_result_preserved")
    if not native:return []
    n=native.get("native_result",{}) if isinstance(native,dict) else {}
    reason=(n.get("reason") if isinstance(n,dict) else None) or native.get("reason")
    if not reason and isinstance(n,dict) and n.get("status") not in {"CANDIDATE_PREPARED",None}: reason=n.get("status")
    if not reason:return []
    return [explain_native_refusal(native,reference=eligibility.get("assignment_reference"))]


def _evidence_view(request,p,data):
    refs=set(request.get("evidence_refs",[])+request.get("mandate_refs",[]))
    for profile in (p["build02"],p["build04"]):
        for d in profile.get("diagnostics",[]):
            if d.get("object_ref"): refs.add(d["object_ref"])
    return {"schema":"P1_EVIDENCE_REFERENCE_VIEW_V1","references":sorted(refs),"source_hashes":{"c1":data["company_model_snapshot"].get("snapshot_hash"),"build02":data["actor_assignment_extension"].get("extension_hash"),"build03":data["organization_lifecycle_extension"].get("extension_hash"),"build04":data["mission_extension"].get("extension_hash")},"evidence_authenticity":"NOT_ESTABLISHED","absolute_paths_exposed":False}


def _one(rows,code,ref):
    if not ref: raise JourneyError("REFERENCE_REQUIRED",f"A reference is required for this command.")
    if not rows: raise JourneyError(code,f"No record exists for {ref}.",3)
    if len(rows)>1: raise JourneyError("REFERENCE_AMBIGUOUS",f"More than one record matches {ref}.",3)
    return rows[0]


def _parse_time(s):
    import datetime as dt
    if not isinstance(s,str): return None
    try:
        d=dt.datetime.fromisoformat(s.replace("Z","+00:00")); return d.astimezone(dt.timezone.utc) if d.tzinfo and d.utcoffset() is not None else None
    except (ValueError,OverflowError): return None

def _normalize_time(s): return _parse_time(s).isoformat().replace("+00:00","Z")

def _markdown_review(value):
    lines=["# Dossier de revue administrative P1","",f"- Demande : `{value['request']['request_id']}`",f"- Organisation déclarée : `{value['request']['organization_ref']}`",f"- Mission : `{value['request'].get('mission_ref')}`","- État : préparation de revue documentaire","- Autorité accordée : `false`","- Permission accordée : `false`","- Exécution autorisée : `false`","","## Conditions contextuelles",""]
    for c in value["contextual_review"].get("conditions",[]): lines.append(f"- **{c['status']} — {c['code']}** : {c['detail']}")
    lines += ["","## Limites","","Ce dossier reprend des déclarations et des diagnostics locaux. Il ne prouve ni identité authentifiée, ni mandat, ni autorisation, ni exécution."]
    return "\n".join(lines)+"\n"

def _markdown_result(result):
    if result["request"]["operation"]=="export" and isinstance(result.get("result"),dict): return result["result"].get("report","")
    lines=["# Restitution administrative P1","",f"- Commande : `{result['request']['operation']}`",f"- Organisation : `{result['request']['organization_ref']}`",f"- Demande : `{result['request']['request_id']}`",f"- Résultat SHA-256 local : `{result['result_hash']}`","","```json",json.dumps(result.get("result"),ensure_ascii=False,sort_keys=True,indent=2),"```","","Autorité accordée : **false**. Permission accordée : **false**. Exécution autorisée : **false**."]
    return "\n".join(lines)+"\n"
