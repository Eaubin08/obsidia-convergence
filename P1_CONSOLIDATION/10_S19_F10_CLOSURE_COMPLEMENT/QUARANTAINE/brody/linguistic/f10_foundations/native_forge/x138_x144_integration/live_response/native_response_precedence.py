
"""Native response qualification and precedence.

A realized sentence is not automatically an answer.
Preserve provenance, epistemic status and unresolved
intent before considering a peripheral consultation.
"""

from pathlib import Path
from copy import deepcopy

import hashlib
import json

from .native_response_evidence_context import (
    validate_native_response_context,
)

from .native_semantic_response_planning import (
    prepare_native_realization_inputs,
)

from .native_morphological_realization import (
    realize_native_semantic_plan,
)

from .native_complex_clause_realization import (
    realize_native_clause_response_plan,
)


HERE = Path(__file__).resolve().parent

POLICY_SHA256 = "ba819910184be85fe640cd7a9d3929a0316b9f7e0308e33a787b27c0eab47412"

MAX_RESPONSE_TEXT = 32768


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


def load_response_precedence_policy():

    raw = (
        HERE / "NATIVE_RESPONSE_PRECEDENCE_POLICY.json"
    ).read_bytes()

    if hashlib.sha256(raw).hexdigest() != POLICY_SHA256:
        raise ValueError("RESPONSE_PRECEDENCE_POLICY_CHANGED")

    return json.loads(raw)


# ==================================================
# 4. EPISTEMIC SURFACE QUALIFICATION
# ==================================================

def qualify_native_surface(
    text,
    epistemic_mode,
    language,
):

    try:

        if not isinstance(text, str) or not text.strip():
            return _hold("NATIVE_SURFACE_REQUIRED")

        if len(text) > MAX_RESPONSE_TEXT:
            return _hold("NATIVE_SURFACE_BUDGET")

        if language not in {"fr", "en"}:
            return _hold("QUALIFICATION_LANGUAGE_UNSUPPORTED")

        if any(ord(char) < 32 for char in text):
            return _hold("NATIVE_SURFACE_CONTROL_CHARACTER")

        labels = {

            "fr": {

                "USER_ATTRIBUTED":
                    "Reformulation de votre propos",

                "STRUCTURAL_OBSERVATION":
                    "Observation structurelle non certifiee",

                "HYPOTHETICAL":
                    "Hypothese",

                "EXPLICITLY_UNVERIFIED":
                    "Proposition non verifiee",
            },

            "en": {

                "USER_ATTRIBUTED":
                    "Reformulation of your statement",

                "STRUCTURAL_OBSERVATION":
                    "Uncertified structural observation",

                "HYPOTHETICAL":
                    "Hypothesis",

                "EXPLICITLY_UNVERIFIED":
                    "Unverified proposition",
            },
        }

        label = labels[language].get(epistemic_mode)

        if label is None:
            return _hold("EPISTEMIC_MODE_NOT_REALIZABLE")

        # Keep the original native linguistic production.
        # Attribution is an explicit boundary marker,
        # not a new linguistic generation engine.

        qualified = label + " : " + text.strip()

        return {

            "status":
                "EPISTEMICALLY_QUALIFIED_SURFACE_AVAILABLE",

            "native_surface":
                text,

            "native_surface_sha256":
                hashlib.sha256(
                    text.encode("utf-8")
                ).hexdigest(),

            "qualification":
                label,

            "qualification_mode":
                epistemic_mode,

            "qualified_text":
                qualified,

            "qualification_origin":
                "EXPLICIT_EPISTEMIC_BOUNDARY",

            "native_surface_modified":
                False,

            "semantic_truth_certified":
                False,

            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 5. CONSUME SOURCE-BOUND NATIVE REALIZATION
# ==================================================

def qualify_native_semantic_plan(
    response_context,
    semantic_plan,
    *,
    existing_realization=None,
):

    try:

        prepared = prepare_native_realization_inputs(
            response_context,
            semantic_plan,
        )

        if prepared.get("status") != (
            "NATIVE_REALIZATION_INPUTS_AVAILABLE"
        ):
            return prepared

        realization = (
            existing_realization
            if existing_realization is not None
            else realize_native_semantic_plan(
                response_context,
                semantic_plan,
            )
        )

        if not isinstance(realization, dict):
            return _hold('REALIZATION_MAPPING_REQUIRED')

        if realization.get("status") != (
            "NATIVE_RELATION_REALIZATIONS_AVAILABLE"
        ):
            return realization

        body = realization["body"]

        if _digest(body) != realization[
            "realization_sha256"
        ]:
            return _hold("NATIVE_REALIZATION_HASH_INVALID")

        if body["semantic_plan_sha256"] != (
            semantic_plan["plan_sha256"]
        ):
            return _hold("REALIZATION_PLAN_DIVERGENCE")

        if body["response_context_sha256"] != (
            response_context["context_sha256"]
        ):
            return _hold("REALIZATION_CONTEXT_DIVERGENCE")

        language = semantic_plan["plan"]["language"]

        expected = prepared["body"]["realization_inputs"]

        realized = body["realizations"]

        if len(expected) != len(realized):
            return _hold("PROPOSITION_COVERAGE_DIVERGENCE")

        qualified = []

        for source, output in zip(expected, realized):

            if source["proposition_id"] != output[
                "proposition_id"
            ]:
                return _hold("PROPOSITION_ORDER_DIVERGENCE")

            if source["epistemic_mode"] != output[
                "epistemic_mode"
            ]:
                return _hold("PROPOSITION_EPISTEMIC_DIVERGENCE")

            native_output = output.get("native_realization")

            if not isinstance(native_output, dict):
                return _hold("NATIVE_REALIZATION_PAYLOAD_MISSING")

            if _digest(native_output) != output.get(
                "native_realization_sha256"
            ):
                return _hold("NATIVE_REALIZATION_PAYLOAD_HASH_INVALID")

            if native_output.get("text") != output.get(
                "realized_text"
            ):
                return _hold("NATIVE_REALIZED_SURFACE_DIVERGENCE")

            if native_output.get(
                "has_linguistic_limitations"
            ) is not False:
                return _hold("NATIVE_REALIZATION_LIMITATION")

            item = qualify_native_surface(
                output["realized_text"],
                source["epistemic_mode"],
                language,
            )

            if item.get("status") != (
                "EPISTEMICALLY_QUALIFIED_SURFACE_AVAILABLE"
            ):
                return item

            qualified.append({
                "proposition_id": source["proposition_id"],
                "qualified_surface": item,
                "evidence_refs": source["evidence_refs"],
            })

        text = "\n".join(
            row["qualified_surface"]["qualified_text"]
            for row in qualified
        )

        if len(text) > MAX_RESPONSE_TEXT:
            return _hold("QUALIFIED_RESPONSE_BUDGET")

        result = {

            "response_context_sha256":
                response_context["context_sha256"],

            "semantic_plan_sha256":
                semantic_plan["plan_sha256"],

            "native_realization_sha256":
                realization["realization_sha256"],

            "intent":
                semantic_plan["plan"]["intent"],

            "intent_origin":
                semantic_plan["plan"]["intent_origin"],

            "language":
                language,

            "qualified_propositions":
                qualified,

            "text":
                text,

            "all_propositions_qualified":
                True,

            "native_realization_performed":
                True,

            "factual_sufficiency_proven":
                False,

            "answer_relevance_proven":
                False,
        }

        return {

            "status":
                "QUALIFIED_NATIVE_RESPONSE_CANDIDATE_AVAILABLE",

            "body":
                result,

            "candidate_sha256":
                _digest(result),

            "final_answer_available":
                False,

            "external_model_called":
                False,

            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 6. QUALIFY COMPLEX CLAUSE REALIZATION
# ==================================================

def qualify_native_complex_plan(
    response_context,
    semantic_plan,
    clause_plan,
):

    try:

        realized = realize_native_clause_response_plan(
            response_context,
            semantic_plan,
            clause_plan,
        )

        if realized.get("status") != (
            "NATIVE_COMPLEX_RESPONSE_CANDIDATE_AVAILABLE"
        ):
            return realized

        modes = {
            row["epistemic_mode"]
            for row in realized["relation_bindings"]
        }

        # Do not place one epistemic label over
        # several propositions with different statuses.

        if len(modes) != 1:
            return _hold(
                "MIXED_EPISTEMIC_SCOPE_REQUIRES_COMPOSITION"
            )

        mode = next(iter(modes))

        native = realized["native_realization"]

        body = native["body"]

        if _digest(body) != native["realization_sha256"]:
            return _hold("COMPLEX_REALIZATION_HASH_INVALID")

        qualified = qualify_native_surface(
            body["realized_text"],
            mode,
            body["language"],
        )

        if qualified.get("status") != (
            "EPISTEMICALLY_QUALIFIED_SURFACE_AVAILABLE"
        ):
            return qualified

        result = {

            "response_context_sha256":
                response_context["context_sha256"],

            "semantic_plan_sha256":
                semantic_plan["plan_sha256"],

            "clause_plan_sha256":
                clause_plan["plan_sha256"],

            "native_realization_sha256":
                native["realization_sha256"],

            "intent":
                semantic_plan["plan"]["intent"],

            "intent_origin":
                semantic_plan["plan"]["intent_origin"],

            "language":
                body["language"],

            "qualified_surface":
                qualified,

            "text":
                qualified["qualified_text"],

            "all_propositions_qualified":
                True,

            "native_realization_performed":
                True,

            "connective_entailment_proven":
                False,

            "answer_relevance_proven":
                False,

            "factual_sufficiency_proven":
                False,
        }

        return {

            "status":
                "QUALIFIED_NATIVE_RESPONSE_CANDIDATE_AVAILABLE",

            "body":
                result,

            "candidate_sha256":
                _digest(result),

            "final_answer_available":
                False,

            "external_model_called":
                False,

            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 7. REUSE ACTUAL SIMPLE NORMAL TURN CANDIDATE
# ==================================================

def qualify_normal_turn_realization(candidate):

    try:

        if not isinstance(candidate, dict):
            return _hold("NORMAL_TURN_CANDIDATE_REQUIRED")

        if candidate.get("status") != (
            "NATIVE_SIMPLE_REALIZATION_CANDIDATE_AVAILABLE"
        ):
            return _hold(
                "NORMAL_TURN_NATIVE_REALIZATION_UNAVAILABLE",
                native_status=candidate.get("status"),
            )

        morphology = candidate["morphological_plan"]

        reformulation = morphology["reformulation_plan"]

        context = reformulation["response_context"]
        plan = reformulation["semantic_plan"]

        return qualify_native_semantic_plan(
            context,
            plan,
            existing_realization=candidate['native_realization'],
        )

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 8. SELECT ONLY EXPLICITLY SUFFICIENT NATIVE ANSWERS
# ==================================================

def select_native_response(
    qualified_candidate,
    *,
    response_context,
    requested_intent=None,
    peripheral_consultation_enabled=False,
):

    try:

        load_response_precedence_policy()

        if type(peripheral_consultation_enabled) is not bool:
            return _hold("PERIPHERAL_POLICY_INVALID")

        context_check = validate_native_response_context(
            response_context
        )

        if context_check.get("status") != (
            "NATIVE_RESPONSE_CONTEXT_INTEGRITY_AVAILABLE"
        ):
            return context_check

        available = (

            isinstance(qualified_candidate, dict)

            and qualified_candidate.get("status") == (
                "QUALIFIED_NATIVE_RESPONSE_CANDIDATE_AVAILABLE"
            )
        )

        candidate_ref = None
        reasons = []
        selected = None

        if available:

            body = qualified_candidate["body"]

            candidate_ref = qualified_candidate[
                "candidate_sha256"
            ]

            if _digest(body) != candidate_ref:
                return _hold("QUALIFIED_CANDIDATE_HASH_INVALID")

            if body.get("response_context_sha256") != (
                response_context["context_sha256"]
            ):
                return _hold("CANDIDATE_RESPONSE_CONTEXT_MISMATCH")

            if body.get("all_propositions_qualified") is not True:
                reasons.append("EPISTEMIC_QUALIFICATION_INCOMPLETE")

            if body.get("native_realization_performed") is not True:
                reasons.append("NATIVE_REALIZATION_NOT_ESTABLISHED")

            if requested_intent is None:
                reasons.append("USER_RESPONSE_INTENT_UNRESOLVED")

            elif requested_intent != body.get("intent"):
                reasons.append("RESPONSE_INTENT_MISMATCH")

            # The only currently supported direct response
            # route is an explicitly requested reformulation.
            # Factual answers need an independent sufficiency
            # and entailment producer.

            if requested_intent != "REFORMULATION":
                reasons.append("NATIVE_ANSWER_SUFFICIENCY_UNPROVEN")

            if not reasons:

                text = body.get("text")

                if not isinstance(text, str) or not text.strip():
                    return _hold("SELECTED_NATIVE_TEXT_EMPTY")

                selected = text

        else:

            reasons.append("QUALIFIED_NATIVE_CANDIDATE_UNAVAILABLE")

        if selected is not None:

            mode = "NATIVE_SUFFICIENT"

        elif available:

            mode = "NATIVE_CANDIDATE_ONLY"

        else:

            mode = "NATIVE_UNRESOLVED"

        peripheral_eligible = (

            selected is None

            and peripheral_consultation_enabled
        )

        result = {

            "selection_mode":
                mode,

            "candidate_sha256":
                candidate_ref,

            "response_context_sha256":
                response_context["context_sha256"],

            "requested_intent":
                requested_intent,

            "selected_native_text":
                selected,

            "unresolved_reasons":
                reasons,

            "native_sufficient":
                selected is not None,

            "peripheral_consultation_eligible":
                peripheral_eligible,

            "peripheral_consultation_authorized":
                False,

            "qwen_called":
                False,

            "factual_sufficiency_proven":
                False,

            "automatic_answer_replacement":
                False,
        }

        return {

            "status":
                "NATIVE_RESPONSE_SELECTION_AVAILABLE",

            "body":
                result,

            "selection_sha256":
                _digest(result),

            "final_answer_available":
                selected is not None,

            "external_model_called":
                False,

            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 9. NORMAL TURN RESPONSE PRECEDENCE OBSERVATION
# ==================================================

def build_normal_turn_response_selection(response_context, realization_candidate, *, complex_context=None, peripheral_consultation_enabled=False, typed_intent=None, joint_context=None, complex_contract=None, semantic_candidate=None):
    try:
        if type(peripheral_consultation_enabled) is not bool:
            return _hold('PERIPHERAL_POLICY_INVALID')
        context_check = validate_native_response_context(response_context)
        if context_check.get('status') != 'NATIVE_RESPONSE_CONTEXT_INTEGRITY_AVAILABLE':
            return context_check
        intent = resolve_native_response_intent(typed_intent, response_context)
        prepared = []
        reasons = []
        simple = prepare_existing_realizer_candidate(realization_candidate, route='X60_SIMPLE')
        prepared.append(simple)
        joint_candidate = None
        if isinstance(joint_context, dict):
            if joint_context.get('status') == 'EXTENDED_NATIVE_REALIZATION_CONTEXT_AVAILABLE':
                extended_body = joint_context['body']
                if _digest(extended_body) != joint_context['context_sha256']:
                    return _hold('EXTENDED_REALIZATION_HASH_INVALID')
                joint_candidate = extended_body.get('joint_native_realization_candidate')
        if joint_candidate is not None:
            prepared.append(prepare_existing_realizer_candidate(joint_candidate, route='X49_X50_X58_X60'))
        if complex_contract is not None:
            prepared.append(prepare_existing_complex_candidate(complex_contract))
        elif isinstance(complex_context, dict):
            if complex_context.get('status') == 'COMPLEX_NATIVE_FRAME_CONTEXT_AVAILABLE':
                reasons.append('TYPED_COMPLEX_CLAUSE_PLAN_REQUIRED')
        if semantic_candidate is not None:
            if not isinstance(semantic_candidate, dict):
                return _hold('SEMANTIC_CANDIDATE_MAPPING_REQUIRED')
            if semantic_candidate.get('status') == 'QUALIFIED_NATIVE_RESPONSE_CANDIDATE_AVAILABLE':
                prepared.append({'status': 'EXISTING_REALIZER_CANDIDATE_PREPARED', 'route': 'NATIVE_SEMANTIC_PROPOSITIONS', 'local_context': response_context, 'qualified_candidate': semantic_candidate, **_boundary()})
            else:
                reasons.append('NATIVE_SEMANTIC_CANDIDATE_UNAVAILABLE')
        selections = []
        if intent.get('status') == 'EXPLICIT_RESPONSE_INTENT_BOUND':
            for candidate in prepared:
                if candidate.get('status') != 'EXISTING_REALIZER_CANDIDATE_PREPARED':
                    continue
                selected = select_prepared_realizer_candidate(response_context, candidate, intent, peripheral_consultation_enabled=peripheral_consultation_enabled)
                selections.append(selected)
        else:
            reasons.append('EXPLICIT_RESPONSE_INTENT_UNAVAILABLE')
        sufficient = []
        for selection in selections:
            if selection.get('status') != 'BOUND_REALIZER_SELECTION_AVAILABLE':
                continue
            selection_body = selection['body']
            if _digest(selection_body) != selection['selection_sha256']:
                return _hold('BOUND_REALIZER_SELECTION_HASH_INVALID')
            if selection_body.get('native_sufficient') is True:
                sufficient.append(selection_body)
        surfaces = {}
        for item in sufficient:
            surface = item['selected_native_text']
            surfaces.setdefault(surface, []).append(item['route'])
        native_text = None
        selected_routes = []
        if len(surfaces) == 1:
            native_text = next(iter(surfaces))
            selected_routes = surfaces[native_text]
        elif len(surfaces) > 1:
            reasons.append('NATIVE_REALIZER_SURFACE_DIVERGENCE')
        else:
            reasons.append('NATIVE_ANSWER_SUFFICIENCY_NOT_ESTABLISHED')
        native_sufficient = native_text is not None
        primary_qualified = simple.get('qualified_candidate', simple)
        result = {'response_context_sha256': response_context['context_sha256'], 'response_context_validation': context_check, 'intent_binding': intent, 'qualified_native_candidate': primary_qualified, 'prepared_realizer_candidates': prepared, 'realizer_selections': selections, 'sufficient_realizer_count': len(sufficient), 'distinct_sufficient_surface_count': len(surfaces), 'selected_realizer_routes': selected_routes, 'native_sufficient': native_sufficient, 'selected_native_text': native_text, 'unresolved_reasons': reasons, 'arbitrary_first_candidate_selection': False, 'peripheral_consultation_eligible': not native_sufficient and peripheral_consultation_enabled, 'peripheral_consultation_authorized': False, 'qwen_called': False, 'existing_answer_preserved': True}
        return {'status': 'NORMAL_TURN_RESPONSE_PRECEDENCE_OBSERVED', 'body': result, 'selection_sha256': _digest(result), 'final_answer_available': native_sufficient, 'explicit_intent_selector_invoked': bool(selections), 'final_answer_replacement_performed': False, 'native_selection_route_available': True, 'qwen_policy_modified': False, **_boundary()}
    except Exception as exc:
        return _hold(type(exc).__name__, detail=str(exc)[:2048])



def resolve_native_response_intent(
    typed_intent,
    response_context,
):
    """Preserve an explicit intent without inferring one."""

    import hashlib
    import json

    supported = {
        "REFORMULATION",
        "EXPLANATION",
        "DESCRIPTION",
        "COMPARISON",
        "CLARIFICATION",
        "FACTUAL_ANSWER",
    }

    boundary = {
        "decision_authority": "KX108_ONLY",
        "execution_authorized": False,
        "verified_fact": False,
        "memory_write": False,
        "method_promotion": False,
    }

    def hold(reason):

        return {
            "status": "HOLD",
            "reason": reason,
            **boundary,
        }

    if typed_intent is None:
        return hold("EXPLICIT_TYPED_INTENT_UNAVAILABLE")

    if not isinstance(typed_intent, dict):
        return hold("TYPED_INTENT_MAPPING_REQUIRED")

    if typed_intent.get("origin") != "EXPLICIT_TYPED_REQUEST":
        return hold("INTENT_ORIGIN_NOT_EXPLICIT")

    intent = typed_intent.get("intent")

    if intent not in supported:
        return hold("UNSUPPORTED_TYPED_RESPONSE_INTENT")

    from .native_response_evidence_context import (
        validate_native_response_context,
    )

    validation = validate_native_response_context(
        response_context
    )

    if validation.get("status") != (
        "NATIVE_RESPONSE_CONTEXT_INTEGRITY_AVAILABLE"
    ):
        return hold("RESPONSE_CONTEXT_INTEGRITY_UNRESOLVED")

    if typed_intent.get("response_context_sha256") != (
        response_context.get("context_sha256")
    ):
        return hold("INTENT_CONTEXT_HASH_DIVERGENCE")

    body = response_context.get("context")

    if not isinstance(body, dict):
        return hold("RESPONSE_CONTEXT_BODY_REQUIRED")

    if typed_intent.get("user_text_sha256") != (
        body.get("user_text_sha256")
    ):
        return hold("INTENT_SOURCE_TEXT_HASH_DIVERGENCE")

    if typed_intent.get("language") != body.get("language"):
        return hold("INTENT_LANGUAGE_DIVERGENCE")

    raw = json.dumps(
        typed_intent,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")

    return {

        "status":
            "EXPLICIT_RESPONSE_INTENT_BOUND",

        "intent":
            intent,

        "intent_sha256":
            hashlib.sha256(raw).hexdigest(),

        "response_context_sha256":
            response_context["context_sha256"],

        "user_text_sha256":
            body["user_text_sha256"],

        "language":
            body["language"],

        "intent_inferred_from_grammar":
            False,

        "answer_relevance_certified":
            False,

        **boundary,
    }


def consume_native_response_candidate(
    response_context,
    qualified_candidate,
    *,
    typed_intent=None,
    peripheral_consultation_enabled=False,
):
    """Invoke the original native response selector."""

    from copy import deepcopy

    boundary = {
        "decision_authority": "KX108_ONLY",
        "execution_authorized": False,
        "memory_write": False,
        "method_promotion": False,
    }

    if type(peripheral_consultation_enabled) is not bool:

        return {
            "status": "HOLD",
            "reason": "PERIPHERAL_FLAG_INVALID",
            **boundary,
        }

    intent = resolve_native_response_intent(
        typed_intent,
        response_context,
    )

    if intent.get("status") != (
        "EXPLICIT_RESPONSE_INTENT_BOUND"
    ):

        return {
            "status": "HOLD",
            "reason": "RESPONSE_INTENT_UNRESOLVED",
            "intent_binding": intent,
            "native_candidate_retained":
                qualified_candidate,
            "native_selector_invoked": False,
            "native_final_answer_available": False,
            "peripheral_consultation_authorized": False,
            **boundary,
        }

    if not isinstance(qualified_candidate, dict):

        return {
            "status": "HOLD",
            "reason": "QUALIFIED_NATIVE_CANDIDATE_REQUIRED",
            **boundary,
        }

    # The existing selector remains responsible for
    # context binding, qualification and sufficiency.

    selected = select_native_response(

        deepcopy(qualified_candidate),

        response_context=deepcopy(response_context),

        requested_intent=intent["intent"],

        peripheral_consultation_enabled=(
            peripheral_consultation_enabled
        ),
    )

    if not isinstance(selected, dict):

        return {
            "status": "HOLD",
            "reason": "NATIVE_SELECTION_SCHEMA_INVALID",
            **boundary,
        }

    return {

        "status":
            "NATIVE_RESPONSE_SELECTION_OBSERVED",

        "intent_binding":
            intent,

        "native_selection":
            selected,

        "native_selection_status":
            selected.get("status"),

        "native_selector_invoked":
            True,

        "native_selection_preserved":
            True,

        "native_candidate_available":
            True,

        "selection_equals_final_answer":
            False,

        "native_final_answer_available":
            False,

        "qwen_called":
            False,

        "peripheral_policy_changed":
            False,

        **boundary,
    }



def validate_realizer_context_binding(
    global_context,
    local_context,
):

    try:

        global_check = validate_native_response_context(
            global_context
        )

        local_check = validate_native_response_context(
            local_context
        )

        required = (
            "NATIVE_RESPONSE_CONTEXT_INTEGRITY_AVAILABLE"
        )

        if global_check.get("status") != required:
            return _hold("GLOBAL_RESPONSE_CONTEXT_INVALID")

        if local_check.get("status") != required:
            return _hold("LOCAL_RESPONSE_CONTEXT_INVALID")

        global_body = global_context["context"]
        local_body = local_context["context"]

        same_source = (

            global_body["user_text_sha256"]

            == local_body["user_text_sha256"]
        )

        same_language = (

            global_body["language"]

            == local_body["language"]
        )

        body = {

            "global_context_sha256":
                global_context["context_sha256"],

            "local_context_sha256":
                local_context["context_sha256"],

            "source_text_matches":
                same_source,

            "language_matches":
                same_language,

            "local_context_preserved":
                True,

            "global_context_preserved":
                True,

            "context_hash_rewritten":
                False,

            "global_evidence_equivalence_certified":
                False,
        }

        return {

            "status": (

                "REALIZER_CONTEXT_BINDING_AVAILABLE"

                if same_source and same_language

                else "HOLD"
            ),

            "body":
                body,

            "binding_sha256":
                _digest(body),

            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 2. CONSUME EXISTING SIMPLE AND JOINT REALIZATIONS
# ==================================================

def prepare_existing_realizer_candidate(
    realization_candidate,
    *,
    route,
):

    try:

        if not isinstance(realization_candidate, dict):

            return _hold(
                "REALIZER_CANDIDATE_REQUIRED"
            )

        if route == "X60_SIMPLE":

            if realization_candidate.get("status") != (
                "NATIVE_SIMPLE_REALIZATION_CANDIDATE_AVAILABLE"
            ):

                return _hold(
                    "SIMPLE_REALIZATION_UNAVAILABLE"
                )

            reformulation = realization_candidate[
                "morphological_plan"
            ]["reformulation_plan"]

            realization = realization_candidate[
                "native_realization"
            ]

        elif route == "X49_X50_X58_X60":

            if realization_candidate.get("status") != (
                "JOINT_NATIVE_REALIZATION_CANDIDATE_AVAILABLE"
            ):

                return _hold(
                    "JOINT_REALIZATION_UNAVAILABLE"
                )

            joint_body = realization_candidate["body"]

            if _digest(joint_body) != (
                realization_candidate["candidate_sha256"]
            ):

                return _hold(
                    "JOINT_REALIZATION_HASH_INVALID"
                )

            if joint_body.get(
                "native_joint_features_consumed"
            ) is not True:

                return _hold(
                    "JOINT_FEATURES_NOT_CONSUMED"
                )

            reformulation = joint_body[
                "reformulation_plan"
            ]

            realization = joint_body[
                "native_realization"
            ]

        else:

            return _hold(
                "UNKNOWN_REALIZER_ROUTE"
            )

        if reformulation.get("status") != (
            "NATIVE_FRAME_REFORMULATION_PLAN_AVAILABLE"
        ):

            return _hold(
                "REFORMULATION_PLAN_UNAVAILABLE"
            )

        local_context = reformulation["response_context"]

        semantic_plan = reformulation["semantic_plan"]

        qualified = qualify_native_semantic_plan(

            local_context,

            semantic_plan,

            existing_realization=realization,
        )

        return {

            "status": (

                "EXISTING_REALIZER_CANDIDATE_PREPARED"

                if qualified.get("status") == (
                    "QUALIFIED_NATIVE_RESPONSE_CANDIDATE_AVAILABLE"
                )

                else "HOLD"
            ),

            "route":
                route,

            "local_context":
                local_context,

            "semantic_plan":
                semantic_plan,

            "qualified_candidate":
                qualified,

            "existing_realization_consumed":
                True,

            "realization_reexecuted":
                False,

            "independent_answer_relevance_certified":
                False,

            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 3. CONSUME EXISTING COMPLEX X72 PLAN
# ==================================================

def prepare_existing_complex_candidate(
    complex_contract,
):

    try:

        if not isinstance(complex_contract, dict):

            return _hold(
                "TYPED_COMPLEX_RESPONSE_PLAN_REQUIRED"
            )

        required = {

            "response_context",

            "semantic_plan",

            "clause_plan",
        }

        if not required <= set(complex_contract):

            return _hold(
                "COMPLEX_RESPONSE_CONTRACT_INCOMPLETE"
            )

        local_context = complex_contract[
            "response_context"
        ]

        semantic_plan = complex_contract[
            "semantic_plan"
        ]

        clause_plan = complex_contract[
            "clause_plan"
        ]

        qualified = qualify_native_complex_plan(

            local_context,

            semantic_plan,

            clause_plan,
        )

        return {

            "status": (

                "EXISTING_REALIZER_CANDIDATE_PREPARED"

                if qualified.get("status") == (
                    "QUALIFIED_NATIVE_RESPONSE_CANDIDATE_AVAILABLE"
                )

                else "HOLD"
            ),

            "route":
                "X72_COMPLEX",

            "local_context":
                local_context,

            "semantic_plan":
                semantic_plan,

            "clause_plan":
                clause_plan,

            "qualified_candidate":
                qualified,

            "automatic_clause_plan_invented":
                False,

            "independent_connective_entailment_certified":
                False,

            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 4. UNIFY ORIGINAL SELECTOR CONSUMPTION
# ==================================================

def select_prepared_realizer_candidate(
    global_context,
    prepared,
    intent_binding,
    *,
    peripheral_consultation_enabled=False,
):

    try:

        if prepared.get("status") != (
            "EXISTING_REALIZER_CANDIDATE_PREPARED"
        ):

            return _hold(
                "PREPARED_REALIZER_UNAVAILABLE"
            )

        if intent_binding.get("status") != (
            "EXPLICIT_RESPONSE_INTENT_BOUND"
        ):

            return _hold(
                "EXPLICIT_RESPONSE_INTENT_REQUIRED"
            )

        if intent_binding.get("response_context_sha256") != (
            global_context["context_sha256"]
        ):

            return _hold(
                "GLOBAL_INTENT_BINDING_INVALID"
            )

        local_context = prepared["local_context"]

        binding = validate_realizer_context_binding(

            global_context,

            local_context,
        )

        if binding.get("status") != (
            "REALIZER_CONTEXT_BINDING_AVAILABLE"
        ):

            return binding

        qualified = prepared["qualified_candidate"]

        selected = select_native_response(

            qualified,

            response_context=local_context,

            requested_intent=intent_binding["intent"],

            peripheral_consultation_enabled=(
                peripheral_consultation_enabled
            ),
        )

        if selected.get("status") != (
            "NATIVE_RESPONSE_SELECTION_AVAILABLE"
        ):

            return selected

        body = selected["body"]

        if _digest(body) != selected["selection_sha256"]:

            return _hold(
                "ORIGINAL_SELECTION_HASH_INVALID"
            )

        if body.get("response_context_sha256") != (
            local_context["context_sha256"]
        ):

            return _hold(
                "ORIGINAL_SELECTION_CONTEXT_DIVERGENCE"
            )

        if body.get("candidate_sha256") != (
            qualified["candidate_sha256"]
        ):

            return _hold(
                "ORIGINAL_SELECTION_CANDIDATE_DIVERGENCE"
            )

        if body.get("requested_intent") != (
            intent_binding["intent"]
        ):

            return _hold(
                "ORIGINAL_SELECTION_INTENT_DIVERGENCE"
            )

        available = (

            body.get("native_sufficient") is True

            and selected.get("final_answer_available") is True

            and isinstance(
                body.get("selected_native_text"), str
            )

            and bool(
                body["selected_native_text"].strip()
            )
        )

        result = {

            "route":
                prepared["route"],

            "context_binding":
                binding,

            "intent_binding":
                intent_binding,

            "original_selection":
                selected,

            "original_qualified_candidate":
                qualified,

            "native_sufficient":
                available,

            "selected_native_text":

                body["selected_native_text"]

                if available else None,

            "unresolved_reasons":
                body.get("unresolved_reasons", []),

            "global_context_sha256":
                global_context["context_sha256"],

            "local_context_sha256":
                local_context["context_sha256"],

            "answer_replaced":
                False,
        }

        return {

            "status":
                "BOUND_REALIZER_SELECTION_AVAILABLE",

            "body":
                result,

            "selection_sha256":
                _digest(result),

            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )



def prepare_typed_semantic_response(
    response_context,
    response_request,
):

    from copy import deepcopy

    from .native_semantic_response_planning import (

        construct_source_bound_response_propositions,

        build_native_semantic_response_plan,
    )

    from .native_complex_clause_realization import (

        build_native_clause_response_plan,
    )

    try:

        if not isinstance(response_request, dict):

            return _hold(
                "TYPED_RESPONSE_REQUEST_REQUIRED"
            )

        allowed = {

            "intent",

            "source_query_sha256",

            "target_text_sha256",

            "language",

            "relation_contracts",

            "composition",
        }

        if set(response_request) - allowed:

            return _hold(
                "TYPED_RESPONSE_REQUEST_FIELDS_UNKNOWN"
            )

        validation = validate_native_response_context(
            response_context
        )

        if validation.get("status") != (
            "NATIVE_RESPONSE_CONTEXT_INTEGRITY_AVAILABLE"
        ):
            return validation

        context_body = response_context["context"]

        if response_request.get(
            "target_text_sha256"
        ) != context_body["user_text_sha256"]:

            return _hold(
                "TYPED_RESPONSE_TARGET_DIVERGENCE"
            )

        if response_request.get("language") != (
            context_body["language"]
        ):

            return _hold(
                "TYPED_RESPONSE_LANGUAGE_DIVERGENCE"
            )

        typed_intent = {

            "origin":
                "EXPLICIT_TYPED_REQUEST",

            "intent":
                response_request.get("intent"),

            "response_context_sha256":
                response_context["context_sha256"],

            "user_text_sha256":
                context_body["user_text_sha256"],

            "language":
                context_body["language"],
        }

        intent = resolve_native_response_intent(

            typed_intent,

            response_context,
        )

        if intent.get("status") != (
            "EXPLICIT_RESPONSE_INTENT_BOUND"
        ):
            return intent

        relations = response_request.get(
            "relation_contracts"
        )

        composition = response_request.get(
            "composition"
        )

        result = {

            "typed_intent":
                typed_intent,

            "intent_binding":
                intent,

            "semantic_plan":
                None,

            "complex_contract":
                None,

            "semantic_proposition_projection":
                None,

            "qualified_semantic_candidate":
                None,

            "native_context_consumed":
                True,

            "automatic_intent_inferred":
                False,

            "automatic_factual_sufficiency_certified":
                False,
        }

        if relations is not None:

            projected = construct_source_bound_response_propositions(

                response_context,

                relations,
            )

            result[
                "semantic_proposition_projection"
            ] = projected

            if projected.get("status") != (
                "SOURCE_BOUND_RESPONSE_PROPOSITIONS_AVAILABLE"
            ):

                return _hold(

                    "SEMANTIC_SOURCE_PROJECTION_UNRESOLVED",

                    projection=projected,

                    intent_binding=intent,
                )

            plan = build_native_semantic_response_plan(

                response_context,

                intent["intent"],

                projected["body"]["propositions"],
            )

            result["semantic_plan"] = plan

            if plan.get("status") != (
                "NATIVE_SEMANTIC_RESPONSE_PLAN_AVAILABLE"
            ):

                return _hold(

                    "SEMANTIC_RESPONSE_PLAN_HELD",

                    semantic_plan=plan,

                    intent_binding=intent,
                )

            if composition is not None:

                clause_plan = build_native_clause_response_plan(

                    response_context,

                    plan,

                    composition,
                )

                if clause_plan.get("status") != (
                    "NATIVE_CLAUSE_RESPONSE_PLAN_AVAILABLE"
                ):

                    return _hold(

                        "COMPLEX_RESPONSE_PLAN_UNRESOLVED",

                        clause_plan=clause_plan,
                    )

                result["complex_contract"] = {

                    "response_context":
                        response_context,

                    "semantic_plan":
                        plan,

                    "clause_plan":
                        clause_plan,
                }

            else:

                result[
                    "qualified_semantic_candidate"
                ] = qualify_native_semantic_plan(

                    response_context,

                    plan,
                )

        elif composition is not None:

            return _hold(
                "COMPOSITION_WITHOUT_SEMANTIC_PROPOSITIONS"
            )

        return {

            "status":
                "TYPED_NATIVE_SEMANTIC_RESPONSE_PREPARED",

            "body":
                result,

            "semantic_response_sha256":
                _digest(result),

            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


def prepare_turn_semantic_response_request(
    raw_query,
    linguistic_target,
    language,
    response_context,
    response_request=None,
):

    import hashlib

    from copy import deepcopy

    try:

        if not isinstance(raw_query, str):

            return _hold(
                "RAW_QUERY_REQUIRED"
            )

        if not isinstance(linguistic_target, str):

            return _hold(
                "LINGUISTIC_TARGET_REQUIRED"
            )

        query_sha = hashlib.sha256(
            raw_query.encode("utf-8")
        ).hexdigest()

        target_sha = hashlib.sha256(
            linguistic_target.encode("utf-8")
        ).hexdigest()

        request = response_request

        origin = "EXPLICIT_TYPED_REQUEST"

        if request is None:

            # Narrow explicit natural-language request.
            # This is not a general intent classifier.

            prefixes = {

                "fr": (
                    "reformule : ",
                    "reformule cette phrase : ",
                    "reformule ce texte : ",
                ),

                "en": (
                    "rephrase: ",
                    "rephrase this sentence: ",
                    "rephrase this text: ",
                ),
            }

            matches = []

            for prefix in prefixes.get(language, ()):

                if raw_query[:len(prefix)].casefold() != (
                    prefix.casefold()
                ):
                    continue

                target = raw_query[len(prefix):].strip()

                if target != linguistic_target.strip():
                    continue

                if not target:
                    continue

                matches.append(prefix)

            if len(matches) != 1:

                return _hold(
                    "AUTOMATIC_RESPONSE_INTENT_UNRESOLVED"
                )

            request = {

                "intent":
                    "REFORMULATION",

                "source_query_sha256":
                    query_sha,

                "target_text_sha256":
                    target_sha,

                "language":
                    language,
            }

            origin = "EXPLICIT_SURFACE_DIRECTIVE"

        if not isinstance(request, dict):

            return _hold(
                "TYPED_RESPONSE_REQUEST_MAPPING_REQUIRED"
            )

        if request.get(
            "source_query_sha256"
        ) != query_sha:

            return _hold(
                "REQUEST_QUERY_BINDING_INVALID"
            )

        if request.get(
            "target_text_sha256"
        ) != target_sha:

            return _hold(
                "REQUEST_LINGUISTIC_TARGET_BINDING_INVALID"
            )

        if request.get("language") != language:

            return _hold(
                "REQUEST_LANGUAGE_BINDING_INVALID"
            )

        prepared = prepare_typed_semantic_response(

            response_context,

            deepcopy(request),
        )

        return {

            "status":

                "TURN_NATIVE_SEMANTIC_REQUEST_AVAILABLE"

                if prepared.get("status") == (
                    "TYPED_NATIVE_SEMANTIC_RESPONSE_PREPARED"
                )

                else "HOLD",

            "prepared_response":
                prepared,

            "request_origin":
                origin,

            "source_query_sha256":
                query_sha,

            "target_text_sha256":
                target_sha,

            "general_intent_inference_certified":
                False,

            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )



def resolve_effective_native_response(
    selection,
    semantic_request,
    response_context,
    *,
    raw_query,
    language,
):

    import hashlib

    try:

        if not isinstance(selection, dict):
            return _hold("NATIVE_SELECTION_REQUIRED")

        if selection.get("status") != (
            "NORMAL_TURN_RESPONSE_PRECEDENCE_OBSERVED"
        ):
            return _hold("NORMAL_TURN_SELECTION_UNAVAILABLE")

        if selection.get("decision_authority") != "KX108_ONLY":
            return _hold("NATIVE_SELECTION_AUTHORITY_INVALID")

        for key in (
            "execution_authorized",
            "memory_write",
            "method_promotion",
        ):

            if selection.get(key) is not False:
                return _hold(
                    "NATIVE_SELECTION_BOUNDARY_INVALID",
                    field=key,
                )

        body = selection.get("body")

        if not isinstance(body, dict):
            return _hold("NATIVE_SELECTION_BODY_REQUIRED")

        if _digest(body) != selection.get("selection_sha256"):
            return _hold("NATIVE_SELECTION_HASH_INVALID")

        if body.get("native_sufficient") is not True:
            return _hold("NATIVE_RESPONSE_INSUFFICIENT")

        if selection.get("final_answer_available") is not True:
            return _hold("NATIVE_FINAL_SURFACE_UNAVAILABLE")

        if body.get("distinct_sufficient_surface_count") != 1:
            return _hold("NATIVE_SURFACE_CONVERGENCE_REQUIRED")

        if body.get("arbitrary_first_candidate_selection") is not False:
            return _hold("NATIVE_SELECTION_AMBIGUITY")

        text = body.get("selected_native_text")

        if (
            not isinstance(text, str)
            or not text.strip()
            or len(text) > MAX_RESPONSE_TEXT
        ):
            return _hold("NATIVE_RESPONSE_SURFACE_INVALID")

        checked = validate_native_response_context(
            response_context
        )

        if checked.get("status") != (
            "NATIVE_RESPONSE_CONTEXT_INTEGRITY_AVAILABLE"
        ):
            return checked

        if body.get("response_context_sha256") != (
            response_context["context_sha256"]
        ):
            return _hold("NATIVE_SELECTION_CONTEXT_DIVERGENCE")

        if not isinstance(semantic_request, dict):
            return _hold("SEMANTIC_REQUEST_REQUIRED")

        if semantic_request.get("status") != (
            "TURN_NATIVE_SEMANTIC_REQUEST_AVAILABLE"
        ):
            return _hold("SEMANTIC_REQUEST_UNAVAILABLE")

        query_sha = hashlib.sha256(
            raw_query.encode("utf-8")
        ).hexdigest()

        if semantic_request.get("source_query_sha256") != query_sha:
            return _hold("NATIVE_RESPONSE_QUERY_DIVERGENCE")

        prepared = semantic_request["prepared_response"]

        if prepared.get("status") != (
            "TYPED_NATIVE_SEMANTIC_RESPONSE_PREPARED"
        ):
            return _hold("SEMANTIC_PREPARATION_UNAVAILABLE")

        prepared_body = prepared["body"]

        if _digest(prepared_body) != prepared.get(
            "semantic_response_sha256"
        ):
            return _hold("SEMANTIC_PREPARATION_HASH_INVALID")

        intent = resolve_native_response_intent(
            prepared_body["typed_intent"],
            response_context,
        )

        if intent.get("status") != (
            "EXPLICIT_RESPONSE_INTENT_BOUND"
        ):
            return intent

        if intent != body.get("intent_binding"):
            return _hold("NATIVE_SELECTION_INTENT_DIVERGENCE")

        if intent.get("language") != language:
            return _hold("NATIVE_RESPONSE_LANGUAGE_DIVERGENCE")

        # The existing selector establishes sufficiency
        # only for explicitly requested reformulation.
        # Do not silently extend this to factual questions.

        if intent.get("intent") != "REFORMULATION":
            return _hold("FACTUAL_SUFFICIENCY_NOT_ESTABLISHED")

        routes = body.get("selected_realizer_routes")

        if not isinstance(routes, list) or not routes:
            return _hold("SELECTED_REALIZER_ROUTE_REQUIRED")

        allowed_routes = {
            "X60_SIMPLE",
            "X49_X50_X58_X60",
        }

        # Typed arbitrary semantic propositions and
        # complex clauses remain candidates until their
        # semantic equivalence is independently closed.

        if any(route not in allowed_routes for route in routes):
            return _hold("SEMANTIC_EQUIVALENCE_NOT_ESTABLISHED")

        selections = body.get("realizer_selections")

        if not isinstance(selections, list):
            return _hold("REALIZER_SELECTION_LIST_REQUIRED")

        matching_routes = set()

        for item in selections:

            if not isinstance(item, dict):
                continue

            if item.get("status") != (
                "BOUND_REALIZER_SELECTION_AVAILABLE"
            ):
                continue

            selected = item["body"]

            if _digest(selected) != item.get("selection_sha256"):
                return _hold("BOUND_SELECTION_HASH_INVALID")

            if selected.get("native_sufficient") is not True:
                continue

            if selected.get("selected_native_text") != text:
                return _hold("NATIVE_SELECTED_SURFACE_DIVERGENCE")

            if selected.get("global_context_sha256") != (
                response_context["context_sha256"]
            ):
                return _hold("BOUND_SELECTION_CONTEXT_DIVERGENCE")

            original = selected["original_selection"]

            if original.get("status") != (
                "NATIVE_RESPONSE_SELECTION_AVAILABLE"
            ):
                return _hold("ORIGINAL_SELECTION_UNAVAILABLE")

            original_body = original["body"]

            if _digest(original_body) != original.get(
                "selection_sha256"
            ):
                return _hold("ORIGINAL_SELECTION_HASH_INVALID")

            if original_body.get("selection_mode") != (
                "NATIVE_SUFFICIENT"
            ):
                return _hold("ORIGINAL_NATIVE_SUFFICIENCY_REQUIRED")

            if original_body.get("selected_native_text") != text:
                return _hold("ORIGINAL_SELECTED_TEXT_DIVERGENCE")

            qualified = selected["original_qualified_candidate"]

            qualified_body = qualified["body"]

            if _digest(qualified_body) != qualified.get(
                "candidate_sha256"
            ):
                return _hold("QUALIFIED_CANDIDATE_HASH_INVALID")

            if qualified["candidate_sha256"] != (
                original_body.get("candidate_sha256")
            ):
                return _hold("QUALIFIED_CANDIDATE_BINDING_INVALID")

            if qualified_body.get("text") != text:
                return _hold("QUALIFIED_SURFACE_DIVERGENCE")

            if qualified_body.get(
                "all_propositions_qualified"
            ) is not True:
                return _hold("NATIVE_PROPOSITION_QUALIFICATION_REQUIRED")

            if qualified_body.get(
                "native_realization_performed"
            ) is not True:
                return _hold("NATIVE_REALIZATION_REQUIRED")

            matching_routes.add(selected["route"])

        if matching_routes != set(routes):
            return _hold("SELECTED_REALIZER_COVERAGE_DIVERGENCE")

        result = {

            "selected_native_text":
                text,

            "selected_native_text_sha256":
                hashlib.sha256(
                    text.encode("utf-8")
                ).hexdigest(),

            "source_query_sha256":
                query_sha,

            "response_context_sha256":
                response_context["context_sha256"],

            "selection_sha256":
                selection["selection_sha256"],

            "selected_realizer_routes":
                routes,

            "intent":
                "REFORMULATION",

            "native_surface_integrity_valid":
                True,

            "native_answer_sufficiency_reported":
                True,

            "independent_semantic_equivalence_certified":
                False,

            "factual_truth_certified":
                False,

            "world_action_authorized":
                False,

            "qwen_required_for_this_selection":
                False,
        }

        return {

            "status":
                "EFFECTIVE_NATIVE_RESPONSE_AVAILABLE",

            "body":
                result,

            "effective_response_sha256":
                _digest(result),

            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )
