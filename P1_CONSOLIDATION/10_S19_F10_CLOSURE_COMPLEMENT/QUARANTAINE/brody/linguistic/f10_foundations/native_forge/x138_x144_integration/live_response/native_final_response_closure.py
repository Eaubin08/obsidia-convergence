
"""Trace actual native and peripheral response production.

The existing cognitive finalizer retains responsibility
for cognitive closure.

This module binds its input and final returned surface
to the native turn observations.

No new authority and no automatic knowledge admission.
"""

from copy import deepcopy
import hashlib
import json


MAX_TRACE_BYTES = 2 * 1024 * 1024

RESPONSE_ORGANS = ('f10_memory_continuity', 'f10_memory_native_cognitive_join', 'f10_native_response_context', 'f10_native_frame_response', 'f10_native_realization_candidate', 'f10_joint_native_morphology', 'f10_complex_clause_context', 'f10_native_response_selection', 'f10_x144_semantic_context', 'f10_normal_turn_learning', 'f10_normal_turn_repair', 'f10_memory_observation_inventory', 'f10_memory_cognitive_effect', 'f10_live_memory_continuity_evidence', 'f10_extended_native_realization', 'f10_native_semantic_request', 'f10_effective_native_response', 'f10_native_answer_consumption', 'f10_rehydrated_cognitive_context', 'f10_active_native_restoration', 'f10_restored_memory_join_receipt', 'f10_historical_working_state', 'f10_restored_dialogue_history', 'f10_intersession_procedural_context', 'f10_last_procedural_consumption', 'f10_procedural_feedback_continuity')


def _encode(value):

    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")


def _digest(value):

    return hashlib.sha256(
        _encode(value)
    ).hexdigest()


def _text_hash(value):

    if not isinstance(value, str):
        return None

    return hashlib.sha256(
        value.encode("utf-8")
    ).hexdigest()


def _boundary():

    return {
        "decision_authority": "KX108_ONLY",
        "execution_authorized": False,
        "verified_fact": False,
        "memory_write": False,
        "method_promotion": False,
    }


def _hold(reason, **details):

    return {
        "status": "HOLD",
        "reason": reason,
        **details,
        **_boundary(),
    }


# ==================================================
# 3. OBSERVE NATIVE PRECEDENCE BEFORE QWEN
# ==================================================

def observe_native_precedence(
    engine_results,
    *,
    fallback_site,
):

    if not isinstance(engine_results, dict):

        return _hold("TURN_ENGINE_RESULTS_REQUIRED")

    selection = engine_results.get(
        "f10_native_response_selection"
    )

    result = {

        "fallback_site":
            fallback_site,

        "native_selection_available":
            False,

        "native_sufficient":
            False,

        "selected_native_text_sha256":
            None,

        "selection_sha256":
            None,

        "native_selection_integrity_valid":
            False,

        "native_answer_emitted":
            False,

        "native_answer_replaced_qwen":
            False,

        "historical_fallback_conditions_preserved":
            True,

        "peripheral_authority_granted":
            False,
    }

    if isinstance(selection, dict):

        body = selection.get("body")

        if isinstance(body, dict):

            expected = selection.get(
                "selection_sha256"
            )

            try:

                valid = _digest(body) == expected

            except (TypeError, ValueError):

                valid = False

            result[
                "native_selection_integrity_valid"
            ] = valid

            if valid:

                result[
                    "native_selection_available"
                ] = True

                result[
                    "selection_sha256"
                ] = expected

                result[
                    "native_sufficient"
                ] = body.get(
                    "native_sufficient"
                ) is True

                result[
                    "selected_native_text_sha256"
                ] = _text_hash(
                    body.get("selected_native_text")
                )

                result["unresolved_reasons"] = deepcopy(
                    body.get("unresolved_reasons", [])
                )

    return {

        "status":
            "NATIVE_PRECEDENCE_OBSERVED",

        "body":
            result,

        "observation_sha256":
            _digest(result),

        **_boundary(),
    }


# ==================================================
# 4. RECORD ACTUAL PERIPHERAL CONSULTATION
# ==================================================

def record_qwen_invocation(
    engine_results,
    *,
    fallback_site,
    phase,
    result=None,
    error_type=None,
):

    if not isinstance(engine_results, dict):
        return _hold("TURN_ENGINE_RESULTS_REQUIRED")

    if phase not in {
        "CALL_STARTED",
        "CALL_RETURNED",
        "CALL_FAILED",
    }:
        return _hold("QWEN_OBSERVATION_PHASE_INVALID")

    events = engine_results.setdefault(
        "f10_qwen_execution_observations",
        [],
    )

    if not isinstance(events, list):
        return _hold("QWEN_EVENT_REGISTRY_INVALID")

    if len(events) >= 32:
        return _hold("QWEN_EVENT_BUDGET")

    event = {

        "fallback_site":
            fallback_site,

        "phase":
            phase,

        "precedence":
            observe_native_precedence(
                engine_results,
                fallback_site=fallback_site,
            ),

        "consultative_answer_sha256":
            _text_hash(
                result.get("consultative_answer")
                if isinstance(result, dict)
                else None
            ),

        "native_result_status":
            result.get("status")
            if isinstance(result, dict)
            and isinstance(result.get("status"), str)
            else None,

        "error_type":
            error_type,

        "consultation_output_is_verified_fact":
            False,

        **_boundary(),
    }

    event["event_sha256"] = _digest(event)

    events.append(event)

    return event


def invoke_observed_qwen_consultation(
    consult,
    engine_results,
    fallback_site,
    *args,
    **kwargs,
):

    # Observe the real call, without replacing the
    # historical Qwen authorization conditions.

    try:

        record_qwen_invocation(
            engine_results,
            fallback_site=fallback_site,
            phase="CALL_STARTED",
        )

    except Exception:

        # Trace failure must not change existing routing.

        pass

    try:

        result = consult(*args, **kwargs)

    except Exception as exc:

        try:

            record_qwen_invocation(
                engine_results,
                fallback_site=fallback_site,
                phase="CALL_FAILED",
                error_type=type(exc).__name__,
            )

        except Exception:

            pass

        raise

    try:

        record_qwen_invocation(
            engine_results,
            fallback_site=fallback_site,
            phase="CALL_RETURNED",
            result=result,
        )

    except Exception:

        pass

    return result


# ==================================================
# 5. PRESERVE ACTUAL NATIVE PRODUCER RESULTS
# ==================================================

def build_native_turn_evidence_inventory(
    engine_results,
):

    if not isinstance(engine_results, dict):
        raise TypeError("TURN_ENGINE_RESULTS_REQUIRED")

    inventory = []

    for name in RESPONSE_ORGANS:

        result = engine_results.get(name)

        if not isinstance(result, dict):

            inventory.append({

                "organ":
                    name,

                "availability":
                    "ABSENT_OR_UNALIGNED",

                "result_sha256":
                    None,
            })

            continue

        try:

            encoded = _encode(result)

        except (TypeError, ValueError):

            inventory.append({

                "organ":
                    name,

                "availability":
                    "NONCANONICAL_SERIALIZATION",

                "result_sha256":
                    None,
            })

            continue

        inventory.append({

            "organ":
                name,

            "availability":
                "RESULT_RETURNED",

            "native_status":
                result.get("status"),

            "native_reason":
                result.get("reason"),

            "result_sha256":
                hashlib.sha256(encoded).hexdigest(),

            "result_bytes":
                len(encoded),

            "result_is_truth_proof":
                False,
        })

    return inventory


# ==================================================
# 6. BIND INPUT OF ORIGINAL COGNITIVE FINALIZER
# ==================================================

def capture_pre_closure_response(
    turn,
    engine_results,
):

    text = getattr(turn, "answer_text", None)

    inventory = build_native_turn_evidence_inventory(
        engine_results
    )

    receipt = getattr(turn, "receipt", None)

    result = {

        "schema":
            "F10_PRE_CLOSURE_RESPONSE_OBSERVATION_V1",

        "source_query_sha256":
            _text_hash(
                getattr(turn, "query", None)
            ),

        "candidate_response_sha256":
            _text_hash(text),

        "candidate_response_length":
            len(text) if isinstance(text, str) else None,

        "turn_status":
            getattr(turn, "status", None),

        "route_receipt_id":
            getattr(receipt, "receipt_id", None),

        "native_correctness_reported_by_turn":
            getattr(turn, "is_native_correct", None),

        "qwen_recourse_reported_by_turn":
            getattr(turn, "is_qwen_recourse", None),

        "native_evidence_inventory":
            inventory,

        "native_module_count":
            len(
                getattr(turn, "native_modules_invoked", [])
                or []
            ),

        "candidate_response_replaced":
            False,

        "semantic_truth_certified":
            False,

        **_boundary(),
    }

    return {

        "status":
            "PRE_CLOSURE_RESPONSE_OBSERVED",

        "body":
            result,

        "observation_sha256":
            _digest(result),

        **_boundary(),
    }


# ==================================================
# 7. FINAL COGNITIVE RESPONSE EVIDENCE
# ==================================================

def build_final_response_closure(turn, engine_results, pre_closure, real_join):
    try:
        if pre_closure.get('status') != 'PRE_CLOSURE_RESPONSE_OBSERVED':
            return _hold('PRE_CLOSURE_OBSERVATION_MISSING')
        before = pre_closure['body']
        if _digest(before) != pre_closure['observation_sha256']:
            return _hold('PRE_CLOSURE_HASH_DIVERGENCE')
        if not isinstance(real_join, dict):
            return _hold('ORIGINAL_COGNITIVE_JOIN_REQUIRED')
        text = getattr(turn, 'answer_text', None)
        final_hash = _text_hash(text)
        if final_hash is None:
            return _hold('FINAL_RESPONSE_SURFACE_REQUIRED')
        events = engine_results.get('f10_qwen_execution_observations', [])
        if not isinstance(events, list):
            return _hold('QWEN_EVENT_REGISTRY_INVALID')
        verified_events = []
        for event in events:
            row = deepcopy(event)
            expected = row.pop('event_sha256', None)
            if _digest(row) != expected:
                return _hold('QWEN_EVENT_HASH_DIVERGENCE')
            verified_events.append(event)
        started = [event for event in verified_events if event['phase'] == 'CALL_STARTED']
        returned = [event for event in verified_events if event['phase'] == 'CALL_RETURNED']
        failed = [event for event in verified_events if event['phase'] == 'CALL_FAILED']
        reported_qwen = getattr(turn, 'is_qwen_recourse', None)
        receipt = getattr(turn, 'receipt', None)
        receipt_qwen = getattr(receipt, 'qwen_fallback_used', None)
        origin_consistent = reported_qwen is bool(returned) and (receipt_qwen is None or receipt_qwen is reported_qwen)
        if reported_qwen is True and returned:
            origin = 'PERIPHERAL_RECOURSE_REPORTED'
        elif started:
            origin = 'PERIPHERAL_INVOCATION_OBSERVED'
        elif reported_qwen is False:
            origin = 'NO_PERIPHERAL_RECOURSE_REPORTED'
        else:
            origin = 'RESPONSE_ORIGIN_UNRESOLVED'
        selection = engine_results.get('f10_native_response_selection')
        selection_body = selection.get('body', {}) if isinstance(selection, dict) else {}
        selected_text = selection_body.get('selected_native_text')
        selected_hash = _text_hash(selected_text)
        selected_matches_input = selected_hash is not None and selected_hash == before['candidate_response_sha256']
        closure = {'schema': 'F10_FINAL_NATIVE_RESPONSE_CLOSURE_V1', 'pre_closure_observation_sha256': pre_closure['observation_sha256'], 'cognitive_join_sha256': _digest(real_join), 'cognitive_join_input_sha256': before['candidate_response_sha256'], 'final_answer_sha256': final_hash, 'final_answer_length': len(text), 'final_surface_changed_after_cognitive_join': before['candidate_response_sha256'] != final_hash, 'final_turn_status': getattr(turn, 'status', None), 'response_origin': origin, 'response_origin_signals_consistent': origin_consistent, 'qwen_invocation_count': len(started), 'qwen_return_count': len(returned), 'qwen_failure_count': len(failed), 'qwen_recourse_reported_by_turn': reported_qwen, 'qwen_recourse_reported_by_receipt': receipt_qwen, 'qwen_events': verified_events, 'native_selection_available': isinstance(selection, dict), 'native_selection_sufficient_reported': selection_body.get('native_sufficient') is True, 'selected_native_text_sha256': selected_hash, 'selected_native_text_matches_closure_input': selected_matches_input, 'native_evidence_inventory': build_native_turn_evidence_inventory(engine_results), 'native_final_sense_halo': deepcopy(real_join.get('final_sense_halo')), 'native_action_meaning_validator': deepcopy(real_join.get('action_meaning_validator')), 'final_surface_recalibrated_after_changes': False, 'native_response_semantic_correctness_certified': False, 'knowledge_admission': False, 'native_autonomy_certified': False, **_boundary(), 'native_surface_consumption_observation': deepcopy(engine_results.get('f10_native_answer_consumption')), 'selected_native_surface_matches_final_answer': selected_hash is not None and selected_hash == final_hash, 'selected_native_surface_survived_closure': selected_matches_input and selected_hash == final_hash, 'native_surface_consumption_reported': isinstance(engine_results.get('f10_native_answer_consumption'), dict) and engine_results['f10_native_answer_consumption'].get('native_surface_consumed') is True, 'native_answer_semantic_equivalence_certified': False}
        encoded = _encode(closure)
        if len(encoded) > MAX_TRACE_BYTES:
            return _hold('FINAL_RESPONSE_TRACE_BUDGET')
        return {'status': 'FINAL_NATIVE_RESPONSE_CLOSURE_RECORDED', 'body': closure, 'closure_sha256': hashlib.sha256(encoded).hexdigest(), 'original_cognitive_join_preserved': True, 'response_trace_available': True, 'response_replaced': False, **_boundary()}
    except Exception as exc:
        return _hold(type(exc).__name__, detail=str(exc)[:2048])


# ==================================================
# 8. CONNECT REAL TURN PAYLOAD AND RECEIPT
# ==================================================

def attach_final_native_response_closure(
    turn,
    engine_results,
    pre_closure,
    real_join,
):

    closure = build_final_response_closure(
        turn,
        engine_results,
        pre_closure,
        real_join,
    )

    if not isinstance(
        getattr(turn, "structured_payload", None),
        dict,
    ):

        turn.structured_payload = {}

    payload = turn.structured_payload

    # Preserve F10 provenance even for legacy branches
    # returning a separate structured payload.

    for name in RESPONSE_ORGANS:

        if name in engine_results:

            payload.setdefault(
                name,
                engine_results[name],
            )

    payload["f10_pre_closure_response"] = pre_closure

    payload["f10_final_response_closure"] = closure

    engine_results[
        "f10_final_response_closure"
    ] = closure

    receipt = getattr(turn, "receipt", None)

    receipt_results = getattr(
        receipt,
        "engine_results",
        None,
    )

    if isinstance(receipt_results, dict):

        receipt_results[
            "f10_final_response_closure"
        ] = closure

    return closure


# ==================================================
# 9. VALIDATE REPLAYABLE RESPONSE TRACE
# ==================================================

def validate_final_response_closure(closure):

    try:

        if closure.get("status") != (
            "FINAL_NATIVE_RESPONSE_CLOSURE_RECORDED"
        ):
            return _hold("FINAL_CLOSURE_REQUIRED")

        body = closure["body"]

        if _digest(body) != closure["closure_sha256"]:
            return _hold("FINAL_CLOSURE_HASH_DIVERGENCE")

        if body.get("decision_authority") != "KX108_ONLY":
            return _hold("FINAL_CLOSURE_AUTHORITY_INVALID")

        for key in (

            "verified_fact",

            "knowledge_admission",

            "method_promotion",

            "memory_write",

            "execution_authorized",
        ):

            if body.get(key) is not False:

                return _hold(
                    "FINAL_CLOSURE_BOUNDARY_INVALID",
                    field=key,
                )

        return {

            "status":
                "FINAL_RESPONSE_TRACE_INTEGRITY_AVAILABLE",

            "closure_sha256":
                closure["closure_sha256"],

            "response_trace_integrity_checked":
                True,

            "producer_execution_authenticated":
                False,

            "semantic_correctness_certified":
                False,

            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )
