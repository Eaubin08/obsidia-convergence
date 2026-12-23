"""Readonly runtime resolution: Router -> existing Qwen loop -> B8 -> Brody.

No default evidence/authority/writer is invented. Persistence is available only
through explicitly injected isolated TEST adapters; production remains HOLD.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any
from app.knowledge import b8
from apps.obsidia_api.brody_memzum_activation_adapter import evaluate_memzum_activation
from apps.obsidia_api.brody_obsidia_native_memory import build_native_memory_retrieval_snapshot
from apps.obsidia_api.brody_memory_readonly_packet import build_memory_readonly_packet
from apps.obsidia_api.brody_true_voice_adapter import extract_candidate_claims, synthesize_brody_native_claims
from apps.obsidia_api.brody_neural_generation_adapter import exchange_cognitive_evidence_rounds
from scripts.obsidia_gateway_route_decision_v0 import build_consultation_decision

BOUNDARY = dict(readonly=True,decision_authority="KX108_ONLY",allowed_to_act=False,
    allowed_to_decide=False,memory_write=False,kernel_mutation=False,emits_act=False,emits_verdict=False)

@dataclass(frozen=True)
class DocumentaryEvidence:
    claim: Any
    evidence: Any
    verification: Any
    source_verified: bool

@dataclass(frozen=True)
class DocumentarySearchResult:
    bundles: tuple
    status_codes: tuple


DOCUMENTARY_CHECK_CODES = frozenset(('DOCUMENT_SOURCE_VERIFIED', 'DOCUMENT_SCOPE_MISMATCH', 'DOCUMENT_CONTRACT_INVALID', 'DOCUMENT_ATTESTATION_UNVERIFIED', 'DOCUMENT_SOURCE_VERSION_CHANGED', 'DOCUMENT_TIME_INDETERMINATE', 'DOCUMENT_STALE', 'DOCUMENT_PATH_REFUSED', 'DOCUMENT_ABSENT', 'DOCUMENT_PROVENANCE_INVALID', 'DOCUMENT_ASSERTION_UNVERIFIED', 'DOCUMENT_ASSERTION_CONTRADICTED', 'DOCUMENT_MEMORY_ADMISSION_UNVERIFIED', 'DOCUMENT_CHECK_UNAVAILABLE', 'DOCUMENT_ASSERTION_CORROBORATED'))


@dataclass(frozen=True)
class ResolutionContext:
    scope: str
    claims: tuple
    snapshots: tuple
    receipts: tuple
    def lexical_tokens(self, scope):
        if scope != self.scope: return []
        result=[]
        for claim,snapshot in zip(self.claims,self.snapshots):
            records=[r for r in snapshot.records if r.claim_id==claim.claim_id]
            latest=max(records,key=lambda r:r.record_version) if records else None
            content=claim.content
            if (latest and latest.state is b8.ClaimState.VERIFIED
                and claim.claim_class is b8.ClaimClass.DOCUMENTARY_CLAIM
                and isinstance(content,dict) and content.get("scope")==scope
                and content.get("category")=="LEXICAL_SEMANTIC_BINDING"
                and isinstance(content.get("symbol"),str)):
                result.append(content["symbol"])
        return result

@dataclass
class ResolutionServices:
    # Trusted internal ports, never serialized request parameters.
    evidence_provider: Any = None
    trusted_verifier_methods: frozenset = frozenset()
    authority: Any = None
    test_persistence: Any = None
    test_mode: bool = False
    index_path: Any = None
    point_cloud: dict = field(default_factory=dict)
    semantic_scope: str = ""


def _qualify(bundles, scope, targets, trusted_methods):
    claims=[];snapshots=[];receipts=[]
    for bundle in bundles:
        if not isinstance(bundle,DocumentaryEvidence) or bundle.source_verified is not True:continue
        claim,ev,ver=bundle.claim,bundle.evidence,bundle.verification
        if not (isinstance(claim,b8.KnowledgeClaim) and isinstance(ev,b8.EvidenceRef)
                and isinstance(ver,b8.VerificationRecord)):continue
        content=claim.content
        if not (claim.claim_class is b8.ClaimClass.DOCUMENTARY_CLAIM
            and isinstance(content,dict) and content.get("scope")==scope
            and content.get("symbol") in targets and content.get("category")=="LEXICAL_SEMANTIC_BINDING"
            and isinstance(content.get("statement"),str) and content["statement"].strip()
            and ver.method_ref in trusted_methods and ev.identity in ver.evidence_refs
            and ver.claim_id==claim.claim_id and ev.claim_id==claim.claim_id
            and ver.claim_version==claim.claim_version and ev.claim_version==claim.claim_version):continue
        snap=b8.SlotSnapshot(claim.slot_id,0,(),claims=(claim,))
        local=[]
        for state,artifacts in [(b8.ClaimState.CANDIDATE,()),(b8.ClaimState.SUPPORTED,(ev,)),
                                (b8.ClaimState.VERIFIED,(ver,))]:
            record=max(snap.records,key=lambda r:r.record_version) if snap.records else None
            req=b8.TransitionRequest(claim.claim_id,claim.claim_version,
                record.state if record else None,record.record_version if record else 0,
                claim.slot_id,snap.slot_revision,state,tuple(a.identity for a in artifacts),
                "brody:readonly-resolution","independent documentary semantic binding")
            out=b8.evaluate_transition(snap,req,recorded_at=ver.produced_at,artifacts=artifacts)
            if out.verdict is not b8.TransitionVerdict.APPLIED:break
            snap=out.snapshot;local.append(out.receipt)
        else:
            claims.append(claim);snapshots.append(snap);receipts.extend(local)
    return ResolutionContext(scope,tuple(claims),tuple(snapshots),tuple(receipts))


def _proof_context(services, *, scope,targets,proposal,selected_items,checks=None):
    if services.evidence_provider is None:return None
    try:
        bundles=services.evidence_provider.find(scope=scope,targets=tuple(targets),
            proposal=proposal,selected_items=tuple(selected_items))
        if isinstance(bundles,DocumentarySearchResult):
            if (not isinstance(bundles.status_codes,tuple) or len(bundles.status_codes)>32
                    or any(not isinstance(code,str) or code not in DOCUMENTARY_CHECK_CODES for code in bundles.status_codes)):
                if checks is not None:checks.append("DOCUMENT_STATUS_UNKNOWN")
                return None
            if checks is not None:checks.extend(bundles.status_codes)
            if "DOCUMENT_ASSERTION_CONTRADICTED" in bundles.status_codes:return None
            bundles=bundles.bundles
        context=_qualify(bundles,scope,targets,services.trusted_verifier_methods)
        return context if context.lexical_tokens(scope) else None
    except Exception:
        if checks is not None:checks.append("DOCUMENT_PROVIDER_ERROR")
        return None  # no raw provider errors in runtime result


def _admission(services,context,packet):
    hold=dict(status="MEMORY_WRITE_HOLD",reason="AUTHORITY_OR_HABILITATED_WRITER_UNAVAILABLE",**BOUNDARY)
    if services.authority is None:return hold
    request=dict(scope=context.scope,context=context,memory_candidate=packet["memory_candidate"],
                 validation_decision_packet=packet["validation_decision_packet"])
    try:
        decision=services.authority.prepare(request)
        # Interface ready for an effective Binder; there is deliberately no production writer.
        writer=services.test_persistence
        if not (services.test_mode is True and writer is not None
            and getattr(writer,"test_only",False) is True and isinstance(decision,dict)
            and decision.get("status")=="AUTHORIZED_TEST_ONLY" and decision.get("simulated") is True
            and decision.get("decision_authority")=="KX108_ONLY"
            and services.authority.validate(request,decision) is True):return hold
        stored=writer.store(request,decision)
        if stored is not True:return hold
        return dict(status="TEST_STORAGE_ACCEPTED",simulated=True,**BOUNDARY)
    except Exception:return hold


def run_cognitive_resolution(*,text,scope,pre_snapshot,allow_local_model=False,
                             services=None,precomputed_retrieval=None):
    """Bounded runtime composition. Model text never supplies a trusted context."""
    from apps.obsidia_api.brody_pre_reasoning_adapter import build_brody_pre_reasoning_snapshot
    from apps.obsidia_api.brody_rights_authority_matrix import classify_request_authority
    services=services or ResolutionServices()
    route=build_consultation_decision(text,pre_snapshot)
    original_route=(route.get("consultation") or {}).get("initial_route")
    result=dict(status="CLARIFICATION_HOLD",consultation_decision=route,
        pre_reasoning_snapshot=pre_snapshot,model_calls=0,knowledge_reused=False,documentary_checks=[],
        qwen_call_avoided_with_proof=False,final_answer=None,final_answer_source=None,
        memory_admission=dict(status="MEMORY_WRITE_HOLD",**BOUNDARY),**BOUNDARY)
    decision=route.get("consultation") or {}
    if not isinstance(scope,str) or not scope.strip():
        result["hold_reason"]="EXPLICIT_SEMANTIC_SCOPE_REQUIRED"
        return result
    if route["fail_closed_hold"] or decision.get("gate_verdict")!="ALLOW":return result
    if decision.get("reason") in {"QUALIFIED_DEBT_CONTRACT_INVALID","CONTRADICTION_OR_GOVERNANCE_RISK"}:return result
    targets=list(pre_snapshot["unknown_qualification"]["unresolved_unknowns"])
    semantic_query=" ".join(targets)
    memzum=evaluate_memzum_activation(point_cloud=services.point_cloud)
    if precomputed_retrieval is None:
        retrieval=build_native_memory_retrieval_snapshot(semantic_query,memory_required=memzum["memory_required"],
            index_path=services.index_path)
    else:
        retrieval=precomputed_retrieval
        if (not isinstance(retrieval,dict) or retrieval.get("query")!=semantic_query
            or retrieval.get("memory_required") is not memzum["memory_required"]
            or (not memzum["memory_required"] and retrieval.get("status")!="MEMORY_NOT_REQUIRED")):
            return result
    try:
        from app.integration.cognition_shadow_memory_v0 import _validate_snapshot
        _validate_snapshot(retrieval)
        if retrieval.get("decision_authority") != "KX108_ONLY" or retrieval.get("readonly") is not True:return result
    except (TypeError,ValueError):return result
    result["memory_status"]=retrieval.get("status")
    context=None
    if memzum["memory_required"] and retrieval.get("status")=="MEMORY_USABLE":
        context=_proof_context(services,scope=scope,targets=targets,proposal=None,
            selected_items=retrieval.get("selected_items") or [],checks=result["documentary_checks"])
    if "DOCUMENT_ASSERTION_CONTRADICTED" in result["documentary_checks"]:
        result["hold_reason"]="DOCUMENTARY_CONTRADICTION"
        return result
    def recheck(ctx):
        return build_brody_pre_reasoning_snapshot(user_message=text,language="fr",
            authority_snapshot=classify_request_authority(text,{},{}),
            resolution_context=ctx,resolution_scope=scope)
    if context:
        checked=recheck(context)
        result["pre_reasoning_snapshot"]=checked
        result["knowledge_reused"]=not checked["reasoning_directive"]["resolution_required"]
    if not result["knowledge_reused"]:
        if not (allow_local_model is True and decision.get("eligible") is True):return result
        consulted=exchange_cognitive_evidence_rounds(user_message=text,language="fr",
            brody_full_context={"b6_context_packet":{"unknowns":targets}},
            allow_local_model=True,max_rounds=1)
        result["model_calls"]=consulted.get("provider_calls",0)
        result["consultation_status"]=consulted.get("status")
        if consulted.get("status")!="GENERATION_SUCCESS":return result
        context=_proof_context(services,scope=scope,targets=targets,
            proposal=consulted.get("validated_content"),selected_items=(),checks=result["documentary_checks"])
        if context is None:
            if "DOCUMENT_ASSERTION_CONTRADICTED" in result["documentary_checks"]:result["hold_reason"]="DOCUMENTARY_CONTRADICTION"
            return result
        result["pre_reasoning_snapshot"]=recheck(context)
    checked=result["pre_reasoning_snapshot"]
    # Explicit conceptual/factual debts keep their priority in the existing qualifier.
    if checked["reasoning_directive"]["resolution_required"]:return result
    # Canonical Router observes actual requalified state, not a modified input prompt.
    post_route=build_consultation_decision(text,checked)
    post=post_route.get("consultation") or {}
    result["post_consultation_decision"]=post_route
    if post_route["fail_closed_hold"] or post.get("gate_verdict")!="ALLOW" or post.get("targets"):return result
    statements=" ".join(c.content["statement"] for c in context.claims)
    voice=synthesize_brody_native_claims(extract_candidate_claims(statements,provider="B8_VERIFIED_DOCUMENTARY_CONTEXT"),
        user_message=text,language="fr")
    if voice["has_contradictions"]:return result
    from brody.cognition.pre_response_calibrator import calibrate_pre_response
    response_calibration=calibrate_pre_response(candidate_response=voice["text"],
        reasoning_directive=checked["reasoning_directive"],
        pre_reasoning_calibration=checked["pre_reasoning_calibration"],language="fr")
    result["pre_response_calibration"]=response_calibration
    if response_calibration.get("calibration_required"):return result
    result.update(status="BRODY_CLARIFIED_READONLY",final_answer=voice["text"],
        final_answer_source="BRODY_NATIVE_DOCUMENTARY_SYNTHESIS",established_world_facts=[],
        resolution_refs=[r.receipt_id for r in context.receipts],
        provenance_refs=[ref for c in context.claims for ref in c.source_refs],
        qwen_call_avoided_with_proof=result["knowledge_reused"] and result["model_calls"]==0)
    packet=build_memory_readonly_packet(message=text,response_text=voice["text"],
        v3_dryrun_packet={},session_id=scope)
    # V3 remains pending; B8 VERIFIED is not a write authorization.
    result["memory_candidate_id"]=packet["memory_candidate"]["candidate_id"]
    if not result["knowledge_reused"]:result["memory_admission"]=_admission(services,context,packet)
    return result
