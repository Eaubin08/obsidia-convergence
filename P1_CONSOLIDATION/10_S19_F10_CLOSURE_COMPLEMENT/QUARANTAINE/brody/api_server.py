"""brody/api_server.py — API HTTP FastAPI officielle du runtime convergé Brody (port 8000).

Expose le parcours conversationnel unifié Brody sur HTTP local (127.0.0.1:8000) :
  - GET  /health
  - GET  /api/capabilities
  - POST /api/brody/chat
  - GET  /api/brody/session/{session_id}

Gouvernance :
  - decision_authority = KX108_ONLY
  - Qwen désactivé par défaut (allow_qwen_fallback=False)
  - Aucune écriture automatique en mémoire canonique
"""
from __future__ import annotations

from typing import Any, Optional
import hmac
import os

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

from brody.cognition.ltcu_plus import build_ltcu_plus_signal
from brody.cognition.trees.tree_registry import get_all_trees
from brody.composition.true_voice_epistemic import build_brody_full_context
from brody.memory import get_native_memory_index_path
from brody.monde.world_bridge import MondeWorldBridge
from brody.reasoning.sigma_service_bridge import (
    SIGMA_DOMAIN_CATALOG,
    discover_sigma_capabilities,
)
from brody.orchestration import (
    DECISION_AUTHORITY,
    BrodyConversationalPipeline,
    BrodyDialogueSession,
    GovernedQwenFallback,
)
from brody.runtime_cli import probe_voice_readiness

app = FastAPI(
    title="Obsidia Brody Convergence API",
    version="1.0.0",
    description="API conversationnelle native Brody sous gouvernance KX108_ONLY.",
)

_SESSIONS: dict[str, BrodyDialogueSession] = {}
_PIPELINE_NATIVE = BrodyConversationalPipeline(qwen_fallback=GovernedQwenFallback(enabled=False))
_PIPELINE_QWEN = BrodyConversationalPipeline(qwen_fallback=GovernedQwenFallback(enabled=True))


class ChatRequest(BaseModel):
    message: str
    session_id: str = 'default'
    language: str = 'fr'
    allow_qwen_fallback: bool = False
    allow_provider: Optional[bool] = None
    editorial_version: str = 'V2'
    native_response_request: dict | None = None


class NativeSessionReloadRequest(BaseModel):
    record_id: str
    explicit_local_reload: bool = False
    authorization: str = ''


@app.get("/health")
@app.get("/api/status")
def health() -> dict[str, Any]:
    mem_path = get_native_memory_index_path()
    return {
        "status": "ok",
        "service": "obsidia-brody-convergence",
        "decision_authority": DECISION_AUTHORITY,
        "qwen_default_enabled": False,
        "native_memory_ready": bool(mem_path and mem_path.exists()),
    }


@app.get("/api/capabilities")
def capabilities() -> dict[str, Any]:
    monde = MondeWorldBridge()
    voice = probe_voice_readiness()
    trees = get_all_trees()
    discovery = monde.discover_capabilities()
    return {
        "decision_authority": DECISION_AUTHORITY,
        "monde_node_available": monde.node_available,
        "monde_repo_exists": monde.monde_path.exists(),
        "monde_capability_registry": discovery,
        "sigma_service_bridge": discover_sigma_capabilities(),
        "trees_count": len(trees),
        "voice_ready": voice.voice_ready,
        "voice_missing": list(voice.missing_dependencies),
        "qwen_endpoint": _PIPELINE_QWEN.qwen_fallback.endpoint,
    }


@app.post("/api/brody/chat")
@app.post('/api/brody/chat')
@app.post('/api/brody/chat')
@app.post('/api/brody/chat')
def brody_chat(req: ChatRequest) -> dict[str, Any]:
    if not req.message or not req.message.strip():
        raise HTTPException(status_code=400, detail='message must not be empty')
    session = _SESSIONS.get(req.session_id)
    if session is None:
        session = BrodyDialogueSession(session_id=req.session_id)
        _SESSIONS[req.session_id] = session
    use_qwen = bool(req.allow_qwen_fallback) if req.allow_provider is None else bool(req.allow_qwen_fallback) and bool(req.allow_provider)
    pipeline = _PIPELINE_QWEN if use_qwen else _PIPELINE_NATIVE
    turn = pipeline.process_turn(req.message, session=session, language=req.language, allow_qwen_fallback=use_qwen, editorial_version=req.editorial_version, native_response_request=req.native_response_request)
    payload = turn.structured_payload or {}
    real_join = payload.get('real_cognitive_join') or {}
    c277 = real_join.get('final_sense_halo') or payload.get('final_sense_halo') or {}
    c278 = real_join.get('action_meaning_validator') or payload.get('action_meaning_validator') or {}
    mem_summary = payload.get('memory_snapshot_summary') or {}
    followup_res = payload.get('followup_resolution') or {}
    native_mem_active = bool(get_native_memory_index_path() and get_native_memory_index_path().exists())
    mem_invoked = 'brody.memory.native_reader' in (turn.native_modules_invoked or []) or bool(mem_summary)
    if not native_mem_active:
        mem_source_mode = 'UNAVAILABLE'
    elif mem_invoked:
        mem_source_mode = 'OBSIDIA_NATIVE_MEMORY'
    else:
        mem_source_mode = 'MEMORY_NOT_REQUIRED'
    memory_response_chain_snapshot = {'source_mode': mem_source_mode, 'memory_required': bool(mem_summary.get('memory_required', mem_invoked)), 'selected_items_count': int(mem_summary.get('selected_items_count', 1 if payload.get('memory_item') else 0)), 'status': turn.status}
    reverse_proj = payload.get('reverse_os_projection') or {}
    c277_res = c277.get('calibration_result') or {}
    true_voice_snapshot = {'voice_source': 'BRODY_CONVERGENCE_NATIVE', 'epistemic_qualification_active': 'brody.composition.true_voice_epistemic' in (turn.native_modules_invoked or []), 'c277_status': c277.get('status', 'NOT_RUN'), 'c277_uncertainty_present': bool(c277_res.get('uncertainty_present', False)), 'c277_risk_flags': list(c277_res.get('risk_flags') or []), 'c278_status': c278.get('status', 'NOT_RUN'), 'reverse_os_text_projection': reverse_proj.get('text_projection'), 'reverse_os_voice_projection_stub': reverse_proj.get('voice_projection_stub'), 'reverse_os_ui_projection': reverse_proj.get('ui_projection'), 'reverse_os_non_decision': bool(reverse_proj.get('non_decision', True))}
    authority_snapshot = {'decision_authority': DECISION_AUTHORITY, 'readonly': True, 'memory_write': False, 'emits_act': False, 'emits_verdict': False, 'request_type': 'PURE_RESPONSE', 'response_mode': 'FULL_ANSWER'}
    brody_full_context = build_brody_full_context(req.message, language=req.language, session_id=session.session_id, turn_index=turn.turn_index, prior_turns_count=max(0, len(session.turns) - 1), followup_resolved=bool(followup_res.get('is_followup') or payload.get('multiturn_followup_resolved')), followup_requested=bool(followup_res.get('is_followup')), prior_topic=str(followup_res.get('prior_topic') or ''), native_memory_active=native_mem_active, selected_items_count=memory_response_chain_snapshot['selected_items_count'], memory_response_chain_snapshot=memory_response_chain_snapshot, authority_snapshot=authority_snapshot, final_sense_halo=c277, action_meaning_validator=c278)
    return {'source': 'BRODY_CONVERGENCE_API', 'voice_runtime': 'BRODY_CONVERGENCE_NATIVE', 'session_id': session.session_id, 'turn_index': turn.turn_index, 'query': turn.query, 'status': turn.status, 'answer_text': turn.answer_text, 'response': turn.answer_text, 'final_answer': turn.answer_text, 'decision_authority': DECISION_AUTHORITY, 'readonly': True, 'advisory_only': True, 'memory_write': False, 'emits_act': False, 'emits_verdict': False, 'kernel_mutation': False, 'x108_mutation': False, 'real_action': False, 'allowed_to_act': False, 'allowed_to_decide': False, 'native_memory_active': native_mem_active, 'memory_response_chain_snapshot': memory_response_chain_snapshot, 'true_voice_snapshot': true_voice_snapshot, 'authority_snapshot': authority_snapshot, 'brody_full_context': brody_full_context, 'route_decision': {'route_class': turn.route_decision.route_class, 'canonical_topic': turn.route_decision.canonical_topic, 'intent_type': turn.route_decision.intent_type, 'target_layer': turn.route_decision.target_layer, 'gate_verdict': turn.route_decision.gate_verdict, 'solver_hit': turn.route_decision.solver_hit}, 'candidate_engines': turn.candidate_engines, 'admitted_engines': turn.admitted_engines, 'executed_engines': turn.executed_engines, 'native_modules_invoked': list(turn.native_modules_invoked), 'structured_signals': {'os_trad_ir': payload.get('os_trad_ir'), 'reverse_os_projection': payload.get('reverse_os_projection'), 'sigma_readonly_signal': payload.get('sigma_readonly_signal'), 'monde_capabilities': payload.get('monde_capabilities'), 'monde_engine_selection': payload.get('monde_engine_selection'), 'cognitive_signals': {'dominant_trees': (payload.get('cognitive_packet') or {}).get('dominant_trees', []), 'weak_signals': (payload.get('cognitive_packet') or {}).get('weak_signals', []), 'balance_state': (payload.get('cognitive_packet') or {}).get('balance_state'), 'shazam_signature': (payload.get('cognitive_packet') or {}).get('shazam_signature'), 'point_cloud_21d': (payload.get('cognitive_packet') or {}).get('point_cloud_21d')}, 'repair_route_status': payload.get('repair_route_status'), 'repair_request': payload.get('repair_request'), 'ltcu_plus_signal': build_ltcu_plus_signal(signal_id=f'ltcu_{session.session_id}_t{turn.turn_index}', turn_index=turn.turn_index, prior_topic=str(followup_res.get('prior_topic') or ''), current_topic=str(turn.route_decision.canonical_topic or ''), followup_resolved=bool(followup_res.get('is_followup') or payload.get('multiturn_followup_resolved'))).to_dict(), 'sigma_service_bridge': discover_sigma_capabilities() if any((k in req.message.lower() for k in ('sigma', 'banque', 'bank', 'trading', 'ecommerce', 'e-commerce', 'gps', 'aviation'))) else {'bridge_version': 'F65_V6_DISCOVERY', 'domain_count': len(SIGMA_DOMAIN_CATALOG), 'canonical_domains': [d['domain'] for d in SIGMA_DOMAIN_CATALOG], 'capability_state': 'AVAILABLE_NOT_CONNECTED', 'decision_authority': DECISION_AUTHORITY}, 'real_cognitive_join': {'version': real_join.get('version'), 'status': real_join.get('status'), 'lexical_status': (real_join.get('lexical_calibration') or {}).get('status'), 'known_concept_ids': (real_join.get('lexical_calibration') or {}).get('known_concept_ids', []), 'pre_reasoning_readiness': (real_join.get('pre_reasoning_calibration') or {}).get('reasoning_readiness'), 'pre_response_readiness': (real_join.get('pre_response_calibration') or {}).get('response_readiness'), 'pre_action_readiness': (real_join.get('pre_action_calibration') or {}).get('action_candidate_readiness'), 'c277_final_sense_halo_status': c277.get('status'), 'c277_node_signal': c277.get('node_signal'), 'c278_action_meaning_status': c278.get('status'), 'c278_node_signal': c278.get('node_signal')}}, 'qwen_fallback_used': turn.is_qwen_recourse, 'execution_time_ms': turn.receipt.execution_time_ms if turn.receipt else None, 'receipt_id': turn.receipt.receipt_id if turn.receipt else None, 'f10_native_response_selection': payload.get('f10_native_response_selection'), 'f10_effective_native_response': payload.get('f10_effective_native_response'), 'f10_native_answer_consumption': payload.get('f10_native_answer_consumption'), 'f10_final_response_closure': payload.get('f10_final_response_closure')}


@app.get("/api/brody/session/{session_id}")
def get_session(session_id: str) -> dict[str, Any]:
    session = _SESSIONS.get(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="session not found")
    snap = session.get_snapshot()
    return {
        "session_id": snap.session_id,
        "total_turns": snap.total_turns,
        "native_correct_count": snap.native_correct_count,
        "qwen_recourse_count": snap.qwen_recourse_count,
        "justified_refusal_count": snap.justified_refusal_count,
        "cognitive_ledger": session.cognitive_ledger,
        "turns": [
            {
                "turn_index": t.turn_index,
                "query": t.query,
                "status": t.status,
                "executed_engines": t.executed_engines,
                "qwen_used": t.is_qwen_recourse,
            }
            for t in session.turns
        ],
    }


@app.post("/api/brody/session/{session_id}/reload")
def reload_session(session_id: str, req: NativeSessionReloadRequest, x_obsidia_reload_token: Optional[str] = Header(default=None)) -> dict[str, Any]:
    """Rehydrate historical native state only after an explicit HTTP opt-in.

    The route is session-bound and delegates to the existing guarded runtime
    method. It never restores sovereign proofs, admits knowledge, promotes a
    method, or writes canonical memory.
    """
    configured_token = os.environ.get('OBSIDIA_NATIVE_RELOAD_TOKEN', '')
    if not configured_token:
        raise HTTPException(status_code=503, detail='SERVER_RELOAD_AUTHORITY_NOT_CONFIGURED')
    if req.explicit_local_reload is not True or req.authorization != 'EXPLICIT_LOCAL_RELOAD' or not hmac.compare_digest(x_obsidia_reload_token or '', configured_token):
        raise HTTPException(status_code=403, detail='EXPLICIT_LOCAL_RELOAD_AUTHORIZATION_REQUIRED')
    session = _SESSIONS.get(session_id)
    if session is None:
        session = BrodyDialogueSession(session_id=session_id)
        _SESSIONS[session_id] = session
    result = session.reload_f10_native_state(req.record_id, explicit_local_reload=True)
    return {
        'source': 'BRODY_CONVERGENCE_API',
        'session_id': session_id,
        'status': result.get('status'),
        'record_id': result.get('record_id'),
        'checkpoint_id': result.get('checkpoint_id'),
        'cognitive_consumption_status': (result.get('cognitive_consumption') or {}).get('status'),
        'active_native_restoration_status': (result.get('active_native_restoration') or {}).get('status'),
        'historical_b6_restoration_status': (result.get('historical_b6_restoration') or {}).get('status'),
        'historical_only': True,
        'knowledge_admission': False,
        'active_proofs_restored': False,
        'memory_write': False,
        'method_promotion': False,
        'execution_authorized': False,
        'decision_authority': DECISION_AUTHORITY,
    }


@app.get("/api/interfaces/status")
def interfaces_status() -> dict[str, Any]:
    from brody.composition.e11_consumer import SCHEMA as E11_SCHEMA
    from brody.composition.studio_contract import build_readonly_draft

    return {
        "decision_authority": DECISION_AUTHORITY,
        "studio": {
            "role": "EDITORIAL_COMPOSITION_CLIENT",
            "e11_contract_schema": E11_SCHEMA,
            "deterministic_draft_available": callable(build_readonly_draft),
            "publication_permitted": False,
        },
        "jarjar": {
            "role": "CLIENT_DEVICE_HUD_VOICE",
            "backend_target": "obsidia-brody-convergence",
            "local_device_authority": "DEVICE_ONLY_READONLY_TO_KX108",
        },
    }


class StudioComposeRequest(BaseModel):
    idea: str
    source_text: str = ''
    network: str = 'LinkedIn'
    session_id: str = 'studio_e11'
    allow_qwen_fallback: bool = False
    native_response_request: dict | None = None


@app.post("/api/studio/e11/compose")
@app.post('/api/studio/e11/compose')
def studio_e11_compose(req: StudioComposeRequest) -> dict[str, Any]:
    """Parcours Studio E11 : demande -> Brody composition -> préparation éditoriale -> approbation humaine requise."""
    from brody.composition.e11_consumer import SCHEMA as E11_SCHEMA
    from brody.composition.editorial_cleanup import clean_editorial_draft
    from brody.composition.studio_contract import build_readonly_draft
    if not req.idea.strip() and (not req.source_text.strip()):
        raise HTTPException(status_code=400, detail='idea or source_text required')
    session = _SESSIONS.get(req.session_id)
    if session is None:
        session = BrodyDialogueSession(session_id=req.session_id)
        _SESSIONS[req.session_id] = session
    pipeline = _PIPELINE_QWEN if req.allow_qwen_fallback else _PIPELINE_NATIVE
    prompt = f'Rédige un brouillon éditorial {req.network} sur : {req.idea}'.strip()
    turn = pipeline.process_turn(prompt, session=session, language='fr', allow_qwen_fallback=req.allow_qwen_fallback, editorial_version='V2', native_response_request=req.native_response_request)
    deterministic_draft = build_readonly_draft(req.idea, req.source_text, network=req.network)
    cleaned_text = clean_editorial_draft(turn.answer_text or deterministic_draft['text'])
    return {'schema': E11_SCHEMA, 'session_id': session.session_id, 'network': req.network, 'brody_status': turn.status, 'composed_text': cleaned_text, 'deterministic_fallback': deterministic_draft['text'], 'human_approval_required': True, 'publication_permitted': False, 'decision_authority': DECISION_AUTHORITY, 'executed_engines': turn.executed_engines, 'qwen_fallback_used': turn.is_qwen_recourse}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
