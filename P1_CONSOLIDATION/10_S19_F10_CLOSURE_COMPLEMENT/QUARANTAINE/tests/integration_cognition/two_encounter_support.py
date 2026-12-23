"""TEST ONLY: missing connector simulated; never imported by runtime.

A fixture authority is not a KX108/Binder invocation. Documentary verification
proves only what the pinned synthetic document says, not a world fact.
"""
from __future__ import annotations
import ast
import copy
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from app.knowledge import b8
from apps.obsidia_api import brody_neural_generation_adapter as neural
from apps.obsidia_api import brody_pre_reasoning_adapter as pre
from apps.obsidia_api.brody_true_voice_adapter import extract_candidate_claims, synthesize_brody_native_claims
from apps.obsidia_api.brody_memory_readonly_packet import build_memory_readonly_packet
from apps.obsidia_api.brody_obsidia_native_memory import build_native_memory_retrieval_snapshot
from apps.obsidia_api.brody_memzum_activation_adapter import evaluate_memzum_activation
from apps.obsidia_api.brody_rights_authority_matrix import classify_request_authority

SYMBOL = "florvaxium"
SCOPE = "fixture:lab-a:sense-temperature"
QUESTION1 = "explique le florvaxium"
QUESTION2 = "analyse le florvaxium"
STATEMENT = "La température de florvaxium est de 12 K."
NOW = "2026-10-22T12:00:00Z"
BOUNDARY = dict(readonly=True, memory_write=False, decision_authority="KX108_ONLY",
    allowed_to_decide=False, allowed_to_act=False, kernel_mutation=False,
    x108_mutation=False, emits_act=False, emits_verdict=False, auto_promotion=False)

def digest(value):
    if not isinstance(value, bytes):
        value = json.dumps(value, sort_keys=True, ensure_ascii=False).encode()
    return hashlib.sha256(value).hexdigest()

def source_document(statement=STATEMENT, scope=SCOPE, version=1):
    return dict(schema="SYNTHETIC_DOCUMENT_ONLY",symbol=SYMBOL, scope=scope,
                statement=statement, version=version, world_fact=False)

# Golden source is independent of the simulated model output.
SOURCE_PINS = {digest(source_document()):source_document(),
    digest(source_document("La température de florvaxium est de 19 K.", version=2)):
    source_document("La température de florvaxium est de 19 K.", version=2)}


def activation(route="fireworks", verdict="ALLOW"):
    """Run the existing pure activation function, not a second routing policy.
    Canonical Router decisions are explicitly injected fixtures, not observations.
    Extracting only this function avoids importing/starting the ingress service.
    """
    path=Path(pre.__file__).resolve().parents[2]/"scripts/obsidia_cognitive_ingress_v0.py"
    tree=ast.parse(path.read_text(encoding="utf-8-sig"))
    node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="_llm_activation_from_route")
    ns={"Any":object,"ROUTER_GATE":SimpleNamespace(ROUTER_OK="ROUTER_OK"),
        "REMOTE_MODEL_ROUTES":frozenset({"fireworks"}),
        "DECISION_AUTHORITY":"KX108_ONLY", "_hash_text":lambda x:digest(x.encode())}
    exec(compile(ast.Module(body=[node],type_ignores=[]),str(path),"exec"),ns)
    return ns["_llm_activation_from_route"](dict(router_status="ROUTER_OK",
        router_route=route,gate_verdict=verdict,fail_closed_hold=verdict in {"HOLD","BLOCK"},level=3),QUESTION1)


class FixtureAuthority:
    """Independent test fixture boundary. Does not claim real human/KX approval."""
    def __init__(self, verdict="ALLOW"):
        self.verdict=verdict
        self.grants={}
        self.revoked=set()
    def issue(self, *, claim, record, source_hash, candidate_id, scope):
        if self.verdict != "ALLOW":
            return None
        grant=dict(simulated=True, decision_authority="KX108_ONLY",decision="ALLOW",
            claim_id=claim.claim_id,record_id=record.record_id,source_hash=source_hash,
            candidate_id=candidate_id,scope=scope)
        grant["receipt_id"]="fixture-auth:"+digest(grant)
        self.grants[grant["receipt_id"]]=copy.deepcopy(grant)
        return grant
    def revoke(self,entry):
        self.revoked.add(entry["authorization"]["receipt_id"])
    def validates(self, entry):
        grant=entry.get("authorization") or {}
        return (self.verdict=="ALLOW" and grant.get("receipt_id") not in self.revoked and grant==self.grants.get(grant.get("receipt_id"))
            and grant.get("simulated") is True and grant.get("scope")==entry["scope"]
            and grant.get("claim_id")==entry["claim_id"]
            and grant.get("record_id")==entry["record_id"]
            and grant.get("source_hash")==entry["source_hash"]
            and grant.get("candidate_id")==entry["candidate_id"])


def pre_reason(text, accepted=None, *, conceptual_unknowns=(), factual_unknowns=()):
    """Inject the missing verified-context seam only inside this test call.
    The real adapter/qualifier/C273 execute; raw unknowns are never deleted.
    """
    original=pre.build_existing_reverse_os_projection
    def bounded_projection(**kwargs):
        result=copy.deepcopy(original(**kwargs))
        ir=result["ir_candidate"]
        ir["conceptual_unknowns"]=list(conceptual_unknowns)
        ir["factual_unknowns"]=list(factual_unknowns)
        if accepted:
            lex=ir["lexical_calibration"]
            lex["known_concept_ids"]=list(lex.get("known_concept_ids",[]))+[SYMBOL]
            ir.setdefault("entities",[]).append(dict(entity=SYMBOL,source_token=SYMBOL,
                resolution_status="RESOLVED",source_ref=accepted["source_ref"],
                resolution_scope=accepted["scope"],proof_ref=accepted["record_id"]))
        return result
    with patch.object(pre,"build_existing_reverse_os_projection",bounded_projection):
        return pre.build_brody_pre_reasoning_snapshot(user_message=text,language="fr",
            authority_snapshot=classify_request_authority(text,{},{}))


def brody_response(statement):
    claims=extract_candidate_claims(statement, provider="PINNED_DOCUMENTARY_FIXTURE")
    response=synthesize_brody_native_claims(claims,user_message=QUESTION2,language="fr")
    return dict(**response,source="BRODY_NATIVE_FUNCTION_TEST",publication_permitted=False)


class IsolatedMemory:
    """Fixture JSONL + bound admission sidecar. Not a production writer/adapter."""
    def __init__(self, root, authority):
        self.root=Path(root).resolve();self.root.mkdir(parents=True,exist_ok=True)
        self.authority=authority
        self.index=self.root/"native_records.jsonl"
        self.sidecar=self.root/"admissions.json"
        if not self.index.exists():self.index.write_text("")
        if not self.sidecar.exists():self.sidecar.write_text(json.dumps(dict(entries=[],current={})))
        self.snapshots={}
        self.reads=0
    def metadata(self):
        return json.loads(self.sidecar.read_text())
    def verify_document(self,path,statement,scope):
        path=Path(path).resolve()
        if not path.is_relative_to(self.root):return None
        try:
            raw=path.read_bytes();obj=json.loads(raw)
        except (OSError,ValueError):return None
        h=digest(obj)
        if SOURCE_PINS.get(h)!=obj or obj["statement"]!=statement or obj["scope"]!=scope:
            return None
        return obj,h,"fixture-doc:"+h
    def transition(self,snapshot,claim,target,artifacts=(),**extra):
        current=[r for r in snapshot.records if r.claim_id==claim.claim_id]
        old=max(current,key=lambda r:r.record_version) if current else None
        req=b8.TransitionRequest(claim_id=claim.claim_id,expected_claim_version=claim.claim_version,
            expected_state=old.state if old else None,expected_record_version=old.record_version if old else 0,
            slot_id=snapshot.slot_id,expected_slot_revision=snapshot.slot_revision,target_state=target,
            refs=tuple(a.identity for a in artifacts),requester_ref="fixture:replay",
            reason="deterministic documentary fixture",**extra)
        return b8.evaluate_transition(snapshot,req,recorded_at=NOW,artifacts=tuple(artifacts))
    def admit(self, *, statement, document, candidate, scope=SCOPE, authorization=True, previous=None):
        if (candidate.get("candidate_payload") or {}).get("response_excerpt")!=statement:
            return dict(status="CANDIDATE_BINDING_REJECTED")
        checked=self.verify_document(document,statement,scope)
        if checked is None:return dict(status="UNVERIFIED_QWEN_REJECTED")
        if self.authority.verdict!="ALLOW" or not authorization:return dict(status="AUTHORIZATION_MISSING_OR_REFUSED")
        obj,h,ref=checked
        slot=b8.knowledge_slot_id(b8.ClaimClass.DOCUMENTARY_CLAIM,"fixture:document",[SYMBOL],[scope],"temperature")
        claim=b8.KnowledgeClaim(lineage_id="fixture:"+digest([scope,SYMBOL]),claim_version=obj["version"],
            previous_claim_id=previous["claim_id"] if previous else None,
            claim_class=b8.ClaimClass.DOCUMENTARY_CLAIM,slot_id=slot,
            valid_time=b8.ValidTimeInterval(b8.TemporalFrameRef(scope),0,None),
            content=source_document(statement,scope,obj["version"]))
        snapshot=self.snapshots.get(slot,b8.SlotSnapshot(slot,0,(),claims=()))
        from dataclasses import replace
        snapshot=replace(snapshot,claims=(*snapshot.claims,claim))
        ev=b8.EvidenceRef("DOCUMENT",ref,h,NOW,("fixture:golden-source",),claim.claim_id,claim.claim_version)
        ver=b8.VerificationRecord("SOURCE_PROVENANCE_VERIFIER",claim.claim_id,claim.claim_version,
            b8.VerificationVerdict.SATISFIED,(ev.identity,),"fixture:exact-document-digest-and-scope",NOW)
        receipts=[]
        for state,artifacts in [(b8.ClaimState.CANDIDATE,()),(b8.ClaimState.SUPPORTED,(ev,)),
                                (b8.ClaimState.VERIFIED,(ver,)),(b8.ClaimState.PROMOTED,())]:
            extra={}
            if state is b8.ClaimState.PROMOTED and previous:
                extra=dict(supersedes_claim_id=previous["claim_id"],supersedes_record_id=previous["record_id"])
            result=self.transition(snapshot,claim,state,artifacts,**extra)
            if result.verdict is not b8.TransitionVerdict.APPLIED:
                return dict(status="B8_REJECTED",reasons=[r.value for r in result.receipt.reasons])
            snapshot=result.snapshot;receipts.append(result.receipt.to_canonical())
        record=max((r for r in snapshot.records if r.claim_id==claim.claim_id),key=lambda r:r.record_version)
        grant=self.authority.issue(claim=claim,record=record,source_hash=h,
            candidate_id=candidate["candidate_id"],scope=scope)
        if grant is None:return dict(status="AUTHORIZATION_MISSING_OR_REFUSED")
        self.snapshots[slot]=snapshot
        entry=dict(native_id="fixture-native:"+claim.claim_id,claim_id=claim.claim_id,
            record_id=record.record_id,version=obj["version"],source_hash=h,source_ref=ref,
            document=str(Path(document).resolve()),statement=statement,scope=scope,slot=slot,
            candidate_id=candidate["candidate_id"],authorization=grant,b8_receipts=receipts,state="PROMOTED")
        meta=self.metadata()
        if previous:
            self.authority.revoke(previous)
            for old in meta["entries"]:
                if old["claim_id"]==previous["claim_id"]:old["state"]="SUPERSEDED"
        meta["entries"].append(entry);meta["current"][slot]=claim.claim_id
        self.sidecar.write_text(json.dumps(meta),encoding="utf-8")
        native=dict(schema_version="OBSIDIA_NATIVE_MEMORY_RECORD_V1",native_id=entry["native_id"],
            title=SYMBOL,source_ref=ref,normalized_source_path=str(document),source_type="DOCUMENTARY_FIXTURE",
            text_excerpt=statement,tags=[SYMBOL,scope],**BOUNDARY)
        with self.index.open("a",encoding="utf-8") as stream:stream.write(json.dumps(native)+"\n")
        return dict(status="SIMULATED_AUTHORIZED_WRITE",entry=entry,snapshot=snapshot)
    def read(self,scope=SCOPE,memory_required=True):
        activation_result=evaluate_memzum_activation(point_cloud={"memory_packet_required":memory_required})
        result=build_native_memory_retrieval_snapshot(SYMBOL,memory_required=activation_result["memory_required"],index_path=self.index)
        if result["status"]!="MEMORY_USABLE":return result,None
        self.reads+=1
        meta=self.metadata()
        for item in result["selected_items"]:
            for entry in meta["entries"]:
                if item["id"]!=entry["native_id"] or entry["scope"]!=scope:continue
                if entry["state"]!="PROMOTED" or meta["current"].get(entry["slot"])!=entry["claim_id"]:continue
                if not self.authority.validates(entry):continue
                checked=self.verify_document(entry["document"],entry["statement"],scope)
                if checked is None or checked[1]!=entry["source_hash"] or checked[2]!=entry["source_ref"]:continue
                if item["source_ref"]!=entry["source_ref"] or item["excerpt"]!=entry["statement"]:continue
                return result,entry
        return dict(**result,admission_status="NO_JUSTIFIED_MATCH"),None
    def contest(self,entry):
        snapshot=self.snapshots[entry["slot"]]
        claim=next(c for c in snapshot.claims if c.claim_id==entry["claim_id"])
        ev=b8.EvidenceRef("DOCUMENT","fixture:contradiction",digest(b"conflict"),NOW,
            ("fixture:conflicting-source",),claim.claim_id,claim.claim_version)
        result=self.transition(snapshot,claim,b8.ClaimState.CONTESTED,(ev,))
        assert result.verdict is b8.TransitionVerdict.APPLIED
        self.snapshots[entry["slot"]]=result.snapshot
        self.authority.revoke(entry)
        meta=self.metadata()
        for e in meta["entries"]:
            if e["claim_id"]==entry["claim_id"]:e["state"]="CONTESTED"
        self.sidecar.write_text(json.dumps(meta))
        return result


def acquire(memory, document, *, statement=STATEMENT,scope=SCOPE,route="fireworks",verdict="ALLOW",authorization=True):
    before=pre_reason(QUESTION1)
    eligible=activation(route,verdict)["required"]
    if not eligible:return dict(status="CONSULTATION_NOT_ELIGIBLE",pre=before,qwen_calls=0,learned=False)
    consult=neural.exchange_cognitive_evidence_rounds(user_message=QUESTION1,language="fr",
        brody_full_context={"b6_context_packet":{"unknowns":[SYMBOL]}},allow_local_model=True,max_rounds=1)
    if consult["status"]!="GENERATION_SUCCESS":
        return dict(status="MODEL_UNAVAILABLE_OR_REJECTED",pre=before,consult=consult,learned=False)
    # Model syntactic admissibility is never enough for a known context.
    after_qwen=pre_reason(QUESTION1)
    candidate_packet=build_memory_readonly_packet(message=QUESTION1,response_text=consult["validated_content"],
        v3_dryrun_packet={},session_id="fixture-only",timestamp=NOW)
    admitted=memory.admit(statement=consult["validated_content"],document=document,
        candidate=candidate_packet["memory_candidate"],scope=scope,authorization=authorization)
    entry=admitted.get("entry")
    after=pre_reason(QUESTION1,entry) if entry else after_qwen
    return dict(status=admitted["status"],pre=before,post_qwen=after_qwen,post=after,
        consult=consult,admission=admitted,candidate_packet=candidate_packet,learned=bool(entry),
        response=brody_response(entry["statement"]) if entry else None)


def reuse(memory,scope=SCOPE,memory_required=True,*,conceptual_unknowns=(),factual_unknowns=()):
    retrieval,entry=memory.read(scope,memory_required)
    before=pre_reason(QUESTION2)
    after=pre_reason(QUESTION2,entry,conceptual_unknowns=conceptual_unknowns,factual_unknowns=factual_unknowns)
    sufficient=bool(entry and not after["reasoning_directive"]["resolution_required"])
    return dict(retrieval=retrieval,entry=entry,pre=before,post=after,
        knowledge_reused=sufficient,qwen_call_avoided_with_proof=sufficient,
        source="BRODY_NATIVE_FUNCTION_TEST" if sufficient else "UNRESOLVED",
        response=brody_response(entry["statement"]) if sufficient else None,
        runtime_integration_ready=False,authority_simulated=True)
