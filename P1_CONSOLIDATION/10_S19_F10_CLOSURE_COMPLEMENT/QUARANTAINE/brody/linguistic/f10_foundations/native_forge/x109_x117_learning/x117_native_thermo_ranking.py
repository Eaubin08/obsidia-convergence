from __future__ import annotations
from typing import Any, Dict

def score_with_native_thermo(self, mid: str, case: Dict[str, Any], *, _thermo_callback) -> Dict[str, Any]:
    c = self.candidates[mid]
    ctx = self.context_key(case)
    if (mid, ctx) in self.abandoned:
        return {'method_id': mid, 'score': -999.0, 'reason': 'ABANDONED_BY_COUNTEREXAMPLES', 'thermo': None}
    if mid == 'M_QWEN_DONT_TEACHER' and (not self.allow_teacher):
        return {'method_id': mid, 'score': -999.0, 'reason': 'TEACHER_DISABLED_HOLD_REQUIRED', 'thermo': None}
    if not self.use_memory:
        return {'method_id': mid, 'score': 1.0 if mid == 'M_FAST_BASELINE' else 0.0, 'reason': 'NO_MEMORY_BASELINE', 'thermo': None}
    in_succ = ctx in c['success_contexts']
    in_fail = ctx in c['failure_contexts']
    stat = self.ctx_stats.get((mid, ctx))
    if stat:
        ctx_conf = stat['conf']
        cost_ms = stat['avg_cost_ms']
    else:
        ctx_conf = 0.85 if in_succ else 0.1 if in_fail else c['historical_evidence']['pass_rate']
        cost_ms = c['observed_cost_ms']
    cost_penalty = cost_ms / 100.0 if self.use_cost_memory else 0.0
    reg_penalty = c['regression_risk']
    thermo_pkt = None
    thermo_adj = 0.0
    if self.use_thermo or self.placebo_thermo:
        tp = c['thermo_prior']
        truth = 1.0 - tp['truth_score'] if self.placebo_thermo else tp['truth_score']
        mismatch = (0.85 if not self.placebo_thermo else 0.0) if self.placebo_thermo else tp['mismatch_score']
        if self.placebo_thermo:
            truth = 0.92 if mid == 'M_NAIVE_LIT' else 0.25
            mismatch = 0.0 if mid == 'M_NAIVE_LIT' else 0.65
        thermo_pkt = _thermo_callback(session_id=f'SCORE_{mid}_{ctx}', truth_score=truth, mismatch_score=mismatch, sigma_pressure='LOW' if truth >= 0.7 else 'HIGH', memory_hits=tp['memory_hits'], answer_text=f'Candidate {mid} for context {ctx}', has_proof=True)
        # Keep the historical fallback formula, but expose exactly which values
        # are unavailable. A missing cognitive value is not a measured zero.
        import math
        cognitive_raw = thermo_pkt.get('cognitive_value')
        dissipation_raw = thermo_pkt.get('dissipation_score')
        def valid(v):
            return type(v) in (int, float) and math.isfinite(v) and 0 <= v <= 1
        if cognitive_raw is not None and not valid(cognitive_raw):
            raise ValueError('NATIVE_THERMO_COGNITIVE_VALUE_INVALID')
        if dissipation_raw is not None and not valid(dissipation_raw):
            raise ValueError('NATIVE_THERMO_DISSIPATION_INVALID')
        thermo_pkt = dict(thermo_pkt, ranking_input_status=(
            'ALL_PROJECTION_INPUTS_AVAILABLE' if valid(cognitive_raw) and valid(dissipation_raw)
            else 'HISTORICAL_FALLBACK_INPUTS_USED'),
            ranking_cognitive_value_fallback=cognitive_raw is None,
            ranking_dissipation_fallback=dissipation_raw is None or dissipation_raw == 0,
            ranking_physical_measurement=False)
        cog = cognitive_raw or 0.0
        diss = dissipation_raw or 0.5
        thermo_adj = 0.3 * cog - 0.25 * diss
    total_score = round(ctx_conf + thermo_adj - cost_penalty - reg_penalty, 4)
    return {'method_id': mid, 'score': total_score, 'ctx': ctx, 'ctx_conf': round(ctx_conf, 4), 'cost_penalty': round(cost_penalty, 4), 'thermo_adj': round(thermo_adj, 4), 'thermo': thermo_pkt, 'reason': f'ctx={ctx}, conf={ctx_conf:.2f}, thermo_adj={thermo_adj:+.3f}, cost_pen={cost_penalty:.3f}'}


# COG-09B2: actual turn feedback is not historical candidate ranking.
def _feedback_digest(value):
    import hashlib, json
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                    allow_nan=False).encode("utf-8")).hexdigest()


def _feedback_boundary():
    return dict(decision_authority="KX108_ONLY", readonly=True, advisory_only=True,
                memory_write=False, execution_authorized=False, emits_act=False,
                kernel_mutation=False, learning_admission=False,
                independent_truth_verified=False, physical_energy_measured=False,
                individual_energy_attributed=False, ranking_changed=False,
                ledger_binding="PENDING")


def bind_observed_turn_feedback(*, shadow, method_context, session_id, turn_index,
                                query, language, answer_text, closure_sha256):
    """Associate turn-level observed projections with actual execution receipts.

    No cost allocation, pass/fail, trajectory-ID equivalence or new truth score.
    Called after the existing closure and energy probe, not on caller priors.
    """
    import hashlib, math
    out = dict(_feedback_boundary(), status="HOLD", reason="NATIVE_TURN_FEEDBACK_REQUIRED")
    def hold(reason):
        out["reason"] = reason
        return out
    def digest_ok(x):
        return isinstance(x,str) and len(x)==64 and all(c in "0123456789abcdef" for c in x)
    if (not isinstance(shadow,dict) or shadow.get("status") != "PARTIAL_NATIVE_SHADOW_OBSERVATION_AVAILABLE"
            or shadow.get("decision_authority") != "KX108_ONLY"
            or shadow.get("readonly") is not True or shadow.get("memory_write") is not False
            or shadow.get("execution_authorized") is not False or shadow.get("emits_act") is not False):
        return hold("NATIVE_SHADOW_BOUNDARY_INVALID")
    energy = shadow.get("native_energy_feedback")
    if (not isinstance(energy,dict) or energy.get("status") != "PARTIAL_NATIVE_ENERGY_PROJECTION_AVAILABLE"
            or energy.get("decision_authority") != "KX108_ONLY" or energy.get("readonly") is not True
            or energy.get("memory_write") is not False or energy.get("execution_authorized") is not False
            or energy.get("learning_admission") is not False):
        return hold("NATIVE_ENERGY_PROJECTION_REQUIRED")
    if (not isinstance(query,str) or not query or not isinstance(answer_text,str) or not answer_text
            or not isinstance(session_id,str) or not session_id or type(turn_index) is not int or turn_index<1
            or language not in ("fr","en") or not digest_ok(closure_sha256)):
        return hold("TURN_IDENTITY_INVALID")
    surface_hash=hashlib.sha256(answer_text.encode("utf-8")).hexdigest()
    if (shadow.get("surface_sha256") != surface_hash or energy.get("surface_sha256") != surface_hash
            or shadow.get("response_closure_sha256") != closure_sha256
            or energy.get("response_closure_sha256") != closure_sha256):
        return hold("TURN_CLOSURE_DIVERGENCE")
    metrics={k:energy.get(k) for k in ("energy_efficiency_projected","thermo_debt_projected",
                  "dissipation_score","coherence_temperature")}
    if not all(type(v) in (int,float) and math.isfinite(v) for v in metrics.values()):
        return hold("ENERGY_METRICS_INVALID")
    if not all(0<=metrics[k]<=1 for k in ("energy_efficiency_projected","dissipation_score","coherence_temperature")):
        return hold("NORMALIZED_ENERGY_METRICS_INVALID")
    rows=[]
    if (isinstance(method_context,dict) and method_context.get("schema_version")=="BRODY_NATIVE_METHOD_CONTEXT_V1"
            and method_context.get("decision_authority")=="KX108_ONLY"
            and method_context.get("execution_authorized") is False and method_context.get("memory_write") is False):
        for row in (method_context.get("executed_methods") or [])[:32]:
            if (not isinstance(row,dict) or row.get("executed") is not True
                    or row.get("execution_status")!="EXECUTED_ADVISORY" or row.get("selector_metadata_bound") is not True
                    or row.get("decision_authority")!="KX108_ONLY" or not isinstance(row.get("method_id"),str)
                    or not row["method_id"] or not digest_ok(row.get("result_sha256"))):
                continue
            if _feedback_digest(row.get("result")) != row["result_sha256"]:
                continue
            identity={"method_id":row["method_id"],"result_sha256":row["result_sha256"]}
            if identity not in rows:
                rows.append(identity)
    body=dict(session_id=session_id,turn_index=turn_index,language=language,
              query_sha256=hashlib.sha256(query.encode("utf-8")).hexdigest(),
              surface_sha256=surface_hash,response_closure_sha256=closure_sha256,
              energy_metrics=metrics,executed_method_receipts=rows,
              attribution_scope="TURN_LEVEL_COOCCURRENCE_NOT_CAUSAL",
              energy_origin=energy.get("scores_origin"),
              trajectory_identity_binding="NOT_ESTABLISHED")
    out.update(status="OBSERVED_TURN_FEEDBACK_BOUND",reason=None,body=body,
               feedback_sha256=_feedback_digest(body),method_receipt_count=len(rows),
               x117_method_feedback_bound=False, x117_turn_feedback_bound=True)
    return out


def previous_observed_turn_feedback(*, turns, session_id, turn_index, query, language):
    """Bounded session-only retrieval; never a durable learning admission."""
    import hashlib
    out=dict(_feedback_boundary(),status="HOLD",reason="NO_EXACT_PRIOR_TURN_FEEDBACK")
    query_hash=hashlib.sha256(query.encode("utf-8")).hexdigest()
    for turn in reversed(turns[-8:]):
        payload=getattr(turn,"structured_payload",None)
        if not isinstance(payload,dict):
            continue
        feedback=payload.get("x117_postclosure_feedback")
        if not isinstance(feedback,dict) or feedback.get("status")!="OBSERVED_TURN_FEEDBACK_BOUND":
            continue
        if any(feedback.get(k)!=v for k,v in _feedback_boundary().items()):
            continue
        body=feedback.get("body")
        if (not isinstance(body,dict) or _feedback_digest(body)!=feedback.get("feedback_sha256")
                or body.get("session_id")!=session_id or body.get("query_sha256")!=query_hash
                or body.get("language")!=language or type(body.get("turn_index")) is not int
                or body["turn_index"]!=getattr(turn,"turn_index",None) or not 1<=body["turn_index"]<turn_index):
            continue
        closure=payload.get("f10_final_response_closure") or {}
        text=getattr(turn,"answer_text",None)
        if (not isinstance(text,str) or body.get("surface_sha256")!=hashlib.sha256(text.encode("utf-8")).hexdigest()
                or body.get("response_closure_sha256")!=closure.get("closure_sha256")):
            continue
        from copy import deepcopy
        out.update(status="EXACT_PRIOR_TURN_FEEDBACK_AVAILABLE",reason=None,
                   body=deepcopy(body),feedback_sha256=feedback["feedback_sha256"],
                   retrieval_scope="SAME_SESSION_SAME_QUERY_SAME_LANGUAGE_LAST_8")
        break
    return out
