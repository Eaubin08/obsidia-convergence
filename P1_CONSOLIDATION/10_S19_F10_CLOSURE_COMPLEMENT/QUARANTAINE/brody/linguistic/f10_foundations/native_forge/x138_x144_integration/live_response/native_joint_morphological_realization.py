
"""Source-bound joint morphology and temporal reconciliation.

Consume original X49, X50 and X58 producers.
Do not inject an expected answer into X50.
Do not collapse unresolved native alternatives.
"""

from pathlib import Path
from importlib import import_module
from copy import deepcopy
from dataclasses import asdict, is_dataclass
from enum import Enum

import hashlib
import inspect
import json

from .native_frame_response_planning import (
    build_frame_reformulation_plan,
)

from .native_morphological_realization import (
    analyze_native_response_morphology,
    resolve_native_frame_morphology,
    realize_native_semantic_plan,
)


HERE = Path(__file__).resolve().parent

CONTRACT_SHA256 = "cb19164ed4ec4a05b838d1af406348b1f365e2f2af7c88613ced2bc7aa1d4d46"

MAX_UNITS = 128
MAX_SLOTS = 32
MAX_CONTEXT_BYTES = 8 * 1024 * 1024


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


def _sha(raw):

    return hashlib.sha256(raw).hexdigest()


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


def _root():

    for parent in HERE.parents:

        if (
            parent
            / "brody/orchestration/session_orchestrator.py"
        ).is_file():

            return parent.resolve()

    raise RuntimeError("CANONICAL_ROOT_UNRESOLVED")


def _plain(value, depth=0):

    if depth > 32:
        raise ValueError("NATIVE_RESULT_DEPTH")

    if isinstance(value, Enum):
        return _plain(value.value, depth + 1)

    if is_dataclass(value):
        return _plain(asdict(value), depth + 1)

    if value is None or type(value) in {
        str, int, float, bool,
    }:
        return value

    if isinstance(value, dict):

        if any(not isinstance(key, str) for key in value):
            raise TypeError("NATIVE_RESULT_KEY_INVALID")

        return {
            key: _plain(item, depth + 1)
            for key, item in value.items()
        }

    if isinstance(value, (tuple, list)):

        return [
            _plain(item, depth + 1)
            for item in value
        ]

    raise TypeError(
        "NATIVE_RESULT_TYPE_UNSUPPORTED:"
        + type(value).__name__
    )


# ==================================================
# 3. RESOLVE SOURCE-PINNED NATIVE PRODUCERS
# ==================================================

def load_joint_morphology_bindings():

    raw = (
        HERE / "NATIVE_JOINT_MORPHOLOGY_BINDINGS.json"
    ).read_bytes()

    if _sha(raw) != CONTRACT_SHA256:
        raise ValueError("JOINT_MORPHOLOGY_BINDINGS_CHANGED")

    return json.loads(raw)


def resolve_joint_morphology_producer(name):

    bindings = load_joint_morphology_bindings()

    matches = [

        (relative, row)

        for relative, row in bindings[
            "native_organs"
        ].items()

        if name in row["functions"]
    ]

    if len(matches) != 1:
        raise ValueError(
            "NATIVE_JOINT_PRODUCER_AMBIGUOUS:" + name
        )

    relative, binding = matches[0]

    expected = (_root() / relative).resolve()

    if _sha(expected.read_bytes()) != binding["sha256"]:
        raise ValueError(
            "NATIVE_JOINT_SOURCE_CHANGED:" + name
        )

    module = import_module(
        relative.removesuffix(".py").replace("/", ".")
    )

    if Path(module.__file__).resolve() != expected:
        raise ValueError(
            "NATIVE_JOINT_IMPORT_DIVERGENCE:" + name
        )

    producer = getattr(module, name)

    if not callable(producer):
        raise TypeError("NATIVE_JOINT_PRODUCER_NOT_CALLABLE")

    return producer


def unwrap_native_joint_result(result, operation):

    if not isinstance(result, dict):
        raise ValueError("NATIVE_ENVELOPE_MAPPING_REQUIRED")

    if result.get("status") == "HOLD":
        return _hold(
            result.get("reason", "NATIVE_ENVELOPE_HOLD")
        )

    if result.get("schema") != "F10_NATIVE_CONSTRUCTION_V1":
        raise ValueError("NATIVE_ENVELOPE_SCHEMA_INVALID")

    if result.get("status") != "STRUCTURAL_RESULT_AVAILABLE":
        raise ValueError("NATIVE_ENVELOPE_STATUS_INVALID")

    if result.get("decision_authority") != "KX108_ONLY":
        raise ValueError("NATIVE_ENVELOPE_AUTHORITY_INVALID")

    if result.get("operation") != operation:
        raise ValueError("NATIVE_ENVELOPE_OPERATION_INVALID")

    for key in (
        "verified_fact",
        "memory_write",
        "execution_authorized",
    ):
        if result.get(key) is not False:
            raise ValueError("NATIVE_BOUNDARY_INVALID:" + key)

    payload = result.get("result")

    if not isinstance(payload, dict):
        raise ValueError("NATIVE_RESULT_PAYLOAD_INVALID")

    from ... import construction

    actual = construction._digest(payload)

    if result.get("result_sha256") != actual:
        raise ValueError("NATIVE_ENVELOPE_HASH_INVALID")

    return {
        "status": "NATIVE_PAYLOAD_AVAILABLE",
        "payload": deepcopy(payload),
        "native_result_sha256": actual,
        "native_operation": operation,
    }


def invoke_joint_producer(name, arguments):

    try:

        producer = resolve_joint_morphology_producer(
            name
        )

        inspect.signature(producer).bind(
            **arguments
        )

        result = _plain(
            producer(**deepcopy(arguments))
        )

        if len(_encode(result)) > MAX_CONTEXT_BYTES:

            return _hold(
                "NATIVE_RESULT_BUDGET",
                producer=name,
            )

        native_status = (
            result.get("status")
            if isinstance(result, dict)
            else None
        )

        inner_statuses = []

        if isinstance(result, dict):

            payload = result.get("result")

            if isinstance(payload, dict):

                if isinstance(payload.get("status"), str):

                    inner_statuses.append(payload["status"])

                joint_payload = payload.get("joint")

                if isinstance(joint_payload, dict):

                    if isinstance(
                        joint_payload.get("status"), str
                    ):

                        inner_statuses.append(
                            joint_payload["status"]
                        )

                evidence = payload.get("evidence")

                if isinstance(evidence, dict):

                    if isinstance(evidence.get("status"), str):

                        inner_statuses.append(
                            evidence["status"]
                        )

        held = any(
            status in {"HOLD", "ERROR", "FAIL", "MULTI"}
            for status in [native_status] + inner_statuses
        )

        return {

            "status": (

                "HOLD"

                if held

                else "NATIVE_JOINT_RESULT_RETURNED"
            ),

            "producer":
                name,

            "native_status":
                native_status,

            "native_inner_statuses":
                inner_statuses,

            "native_result":
                result,

            "native_result_sha256":
                _digest(result),

            "native_success_inferred":
                False,

            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            producer=name,
            detail=str(exc)[:2048],
        )


# ==================================================
# 4. VALIDATE REAL SOURCE SPANS
# ==================================================

def _span(value, text):

    if (
        not isinstance(value, (list, tuple))
        or len(value) != 2
    ):
        raise ValueError("SOURCE_SPAN_REQUIRED")

    start, end = value

    if (
        type(start) is not int
        or type(end) is not int
        or not 0 <= start < end <= len(text)
    ):
        raise ValueError("SOURCE_SPAN_INVALID")

    return [start, end]


def _frame_context(frame_context):

    if frame_context.get("status") != (
        "NATIVE_FRAME_RESPONSE_CONTEXT_AVAILABLE"
    ):
        raise ValueError("NATIVE_FRAME_CONTEXT_REQUIRED")

    body = frame_context["body"]

    if _digest(body) != frame_context[
        "context_sha256"
    ]:
        raise ValueError("FRAME_CONTEXT_HASH_INVALID")

    frame_record = body["native_frame"]
    frame = frame_record["frame"]

    if _digest(frame) != frame_record["frame_sha256"]:
        raise ValueError("FRAME_HASH_INVALID")

    if _sha(frame["source_text"].encode("utf-8")) != (
        frame["source_sha256"]
    ):
        raise ValueError("FRAME_SOURCE_HASH_INVALID")

    return frame


def locate_exact_subject_span(unit, text):

    subject = unit.get("subject")

    if not isinstance(subject, str) or not subject:
        return None

    predicate_span = _span(unit["span"], text)

    starts = []

    for start in range(predicate_span[0]):

        end = start + len(subject)

        if end > predicate_span[0]:
            continue

        if text[start:end] != subject:
            continue

        left = text[start - 1] if start else " "

        right = text[end] if end < len(text) else " "

        if left.isalnum() or right.isalnum():
            continue

        starts.append([start, end])

    return starts[0] if len(starts) == 1 else None


# ==================================================
# 5. CALL ORIGINAL X49 NOMINAL COMPOSER
# ==================================================

def evaluate_native_nominal_contract(
    oracle,
    source_text,
    analysis,
    candidate_budget=512,
):

    if not isinstance(oracle, dict):
        return _hold("NATIVE_NOMINAL_CONTRACT_REQUIRED")

    if type(candidate_budget) is not int or not (
        1 <= candidate_budget <= 512
    ):
        return _hold("NOMINAL_CANDIDATE_BUDGET")

    return invoke_joint_producer(

        "x49_nominal_morphology",

        {

            "oracle": oracle,

            "source_text": source_text,

            "analysis": analysis,

            "candidate_budget": candidate_budget,
        },
    )


# ==================================================
# 6. CALL ORIGINAL X50 JOINT MORPHOLOGY
# ==================================================

def evaluate_native_joint_subject(
    language,
    source_text,
    analysis,
    np_span,
    predicate_span,
    nominal_slots,
):

    try:

        if language not in {"fr", "en"}:
            return _hold("LANGUAGE_UNSUPPORTED")

        np_span = _span(np_span, source_text)

        predicate_span = _span(
            predicate_span,
            source_text,
        )

        if (
            not isinstance(nominal_slots, dict)
            or not 1 <= len(nominal_slots) <= MAX_SLOTS
            or "noun" not in nominal_slots
        ):
            return _hold("NATIVE_NOMINAL_SLOT_MAPPING_REQUIRED")

        for role, candidates in nominal_slots.items():

            if not isinstance(role, str):
                return _hold("NOMINAL_ROLE_INVALID")

            if not isinstance(candidates, list):
                return _hold("NOMINAL_CANDIDATE_LIST_REQUIRED")

            if len(candidates) > 512:
                return _hold("NOMINAL_CANDIDATE_BUDGET")

            if any(
                not isinstance(item, dict)
                or not isinstance(item.get("candidate_id"), str)
                for item in candidates
            ):
                return _hold("NOMINAL_CANDIDATE_SCHEMA_INVALID")

        return invoke_joint_producer(

            "x50_joint_morphology",

            {
                "language": language,
                "source_text": source_text,
                "analysis": analysis,
                "np_span": np_span,
                "predicate_span": predicate_span,
                "nominal_slots": nominal_slots,
                "expected": None,
            },
        )

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 7. CALL ORIGINAL X58 TEMPORAL RECONCILIATION
# ==================================================

def evaluate_native_time_aspect(
    feature,
    chain,
):

    if not isinstance(feature, dict):
        return _hold("NATIVE_TEMPORAL_FEATURE_REQUIRED")

    if not isinstance(chain, dict):
        return _hold("NATIVE_VERBAL_CHAIN_REQUIRED")

    return invoke_joint_producer(

        "x58_time_aspect_evidence",

        {

            "feature":
                feature,

            "chain":
                chain,
        },
    )


# ==================================================
# 8. BUILD JOINT NATIVE DOSSIERS PER PREDICATE
# ==================================================

def project_x50_joint_configurations(observation):

    try:

        unwrapped = unwrap_native_joint_result(
            observation.get("native_result"),
            "X50_JOINT_MORPHOLOGY",
        )

        if unwrapped.get("status") != "NATIVE_PAYLOAD_AVAILABLE":
            return unwrapped

        payload = unwrapped["payload"]

        joint_result = payload.get("joint")

        if not isinstance(joint_result, dict):
            return _hold("X50_JOINT_RESULT_MISSING")

        configurations = joint_result.get("configurations")

        if not isinstance(configurations, list):
            return _hold("X50_CONFIGURATION_SCHEMA_INVALID")

        if len(configurations) > 512:
            return _hold("X50_CONFIGURATION_BUDGET")

        if any(
            not isinstance(row, dict)
            for row in configurations
        ):
            return _hold("X50_CONFIGURATION_INVALID")

        body = {
            "native_joint_status": joint_result.get("status"),
            "configurations": [
                {
                    "configuration": deepcopy(row),
                    "configuration_sha256": _digest(row),
                }
                for row in configurations
            ],
            "configuration_count": len(configurations),
            "subject_candidates": deepcopy(
                payload.get("subject_candidates", [])
            ),
            "verb_candidates": deepcopy(
                payload.get("verb_candidates", [])
            ),
            "finite_span": payload.get("finite_span"),
            "finite_surface": payload.get("finite_surface"),
            "contextual_gender_evidence": deepcopy(
                payload.get("contextual_gender_evidence")
            ),
            "nominal_identity_preserved": payload.get(
                "nominal_identity_preserved"
            ),
            "native_result_sha256": unwrapped[
                "native_result_sha256"
            ],
            "unique_configuration_observed": (
                len(configurations) == 1
            ),
            "selected_configuration": None,
            "grammatical_feature_projection": None,
            "automatic_realizer_consumption": False,
        }

        return {
            "status": (
                "X50_CONFIGURATION_OBSERVATIONS_AVAILABLE"
                if configurations
                else "HOLD"
            ),
            "body": body,
            "projection_sha256": _digest(body),
            "native_alternatives_preserved": True,
            **_boundary(),
        }

    except Exception as exc:
        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


def project_x58_temporal_evidence(observation):

    try:

        unwrapped = unwrap_native_joint_result(
            observation.get("native_result"),
            "X58_TIME_ASPECT_EVIDENCE",
        )

        if unwrapped.get("status") != "NATIVE_PAYLOAD_AVAILABLE":
            return unwrapped

        evidence = unwrapped["payload"].get("evidence")

        if not isinstance(evidence, dict):
            return _hold("X58_EVIDENCE_MAPPING_REQUIRED")

        complete = (
            evidence.get("status") == "TENSE_AND_ASPECT_MATCH"
            and evidence.get("tense_match") is True
            and evidence.get("aspect_match") is True
            and evidence.get(
                "certifies_complete_time_aspect"
            ) is True
        )

        body = {
            "native_temporal_status": evidence.get("status"),
            "expected_tense": evidence.get("expected_tense"),
            "expected_realized_aspect": evidence.get(
                "expected_realized_aspect"
            ),
            "actual_tense": evidence.get("actual_tense"),
            "actual_aspect": evidence.get("actual_aspect"),
            "legacy_aspect_label": evidence.get(
                "legacy_aspect_label"
            ),
            "legacy_past_matches_parser_tense": evidence.get(
                "legacy_past_matches_parser_tense"
            ),
            "tense_match": evidence.get("tense_match"),
            "aspect_match": evidence.get("aspect_match"),
            "complete_native_match_reported": complete,
            "native_evidence": deepcopy(evidence),
            "native_result_sha256": unwrapped[
                "native_result_sha256"
            ],
            "tense_aspect_conflation": False,
            "realizer_features_inferred": False,
        }

        return {
            "status": (
                "X58_COMPLETE_TEMPORAL_MATCH_REPORTED"
                if complete
                else "X58_TEMPORAL_OBSERVATION_UNRESOLVED"
            ),
            "body": body,
            "projection_sha256": _digest(body),
            "independent_temporal_truth_certified": False,
            **_boundary(),
        }

    except Exception as exc:
        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


def resolve_frame_native_analysis(frame):

    analysis = frame.get("structural_analysis")

    if not isinstance(analysis, dict):
        return None

    tokens = analysis.get("tokens")

    if not isinstance(tokens, list) or not tokens:
        return None

    if len(tokens) > 4096:
        return None

    text = frame["source_text"]

    for token in tokens:

        if not isinstance(token, dict):
            return None

        try:
            _span(token["span"], text)
        except (KeyError, ValueError, TypeError):
            return None

    return deepcopy(analysis)


def build_source_nominal_slots(frame, unit, analysis):
    try:
        if not isinstance(analysis, dict):
            return _hold('NATIVE_P1_ANALYSIS_REQUIRED')
        text = frame['source_text']
        subject_span = locate_exact_subject_span(unit, text)
        if subject_span is None:
            return _hold('EXACT_SUBJECT_SPAN_UNRESOLVED')
        tokens = analysis.get('tokens')
        if not isinstance(tokens, list):
            return _hold('P1_TOKEN_LIST_REQUIRED')
        subject_tokens = []
        for token in tokens:
            span = _span(token['span'], text)
            if subject_span[0] <= span[0] and span[1] <= subject_span[1]:
                subject_tokens.append(token)
        if not subject_tokens:
            return _hold('NO_SOURCE_BOUND_SUBJECT_TOKENS')

        def categories(token):
            values = token.get('nature_candidates', [])
            if not isinstance(values, (list, tuple)):
                return set()
            return {str(value).upper() for value in values}
        nouns = [token for token in subject_tokens if categories(token) & {'NOUN', 'PROPER_NOUN', 'PROPN'}]
        if len(nouns) != 1:
            return _hold('NOMINAL_HEAD_NOT_UNIQUE', nominal_head_count=len(nouns))
        head = nouns[0]
        role_spans = {'noun': list(head['span'])}
        modifiers = 0
        for token in subject_tokens:
            if token is head:
                continue
            cats = categories(token)
            determinant = bool(cats & {'DETERMINER', 'DET', 'ARTICLE'})
            adjective = bool(cats & {'ADJECTIVE', 'ADJ'})
            if determinant and adjective:
                return _hold('AMBIGUOUS_NOMINAL_ROLE')
            if determinant:
                if 'determiner' in role_spans:
                    return _hold('MULTIPLE_DETERMINERS_UNRESOLVED')
                role_spans['determiner'] = list(token['span'])
            elif adjective:
                modifiers += 1
                role_spans['adjective_' + str(modifiers)] = list(token['span'])
            else:
                return _hold('UNSUPPORTED_NOMINAL_CONSTITUENT', constituent_span=list(token['span']), nature_candidates=sorted(cats))
        from ...x49_morphology.source_bound_morphology import _lexical_context
        with _lexical_context() as lexical_context:
            if not isinstance(lexical_context, dict):
                return _hold('X49_LEXICAL_CONTEXT_UNALIGNED')
            make_candidates = lexical_context.get('make_candidates')
            if not callable(make_candidates):
                return _hold('X49_CANDIDATE_PRODUCER_UNAVAILABLE')
            slots = {}
            evidence = {}
            for role, span in role_spans.items():
                rows, observation = make_candidates(role, span, text, frame['language'], tokens)
                if not isinstance(rows, list) or not rows:
                    return _hold('NATIVE_ROLE_CANDIDATES_UNAVAILABLE', role=role, observation=observation)
                slots[role] = rows
                evidence[role] = observation
            result = {'source_unit_sha256': _digest(unit), 'subject_span': subject_span, 'role_spans': role_spans, 'nominal_slots': slots, 'slot_evidence': evidence, 'expected_answer_injected': False, 'candidate_selection': None}
            return {'status': 'SOURCE_NOMINAL_SLOTS_AVAILABLE', 'body': result, 'slots_sha256': _digest(result), **_boundary()}
    except Exception as exc:
        return _hold(type(exc).__name__, detail=str(exc)[:2048])


def build_joint_native_morphology_context(frame_context, *, native_analysis=None, nominal_contracts=None, temporal_contracts=None):
    try:
        frame = _frame_context(frame_context)
        if native_analysis is None:
            native_analysis = resolve_frame_native_analysis(frame)
        units = frame['predicate_units']
        if len(units) > MAX_UNITS:
            return _hold('PREDICATE_UNIT_BUDGET')
        nominal_contracts = {} if nominal_contracts is None else nominal_contracts
        temporal_contracts = {} if temporal_contracts is None else temporal_contracts
        if not isinstance(nominal_contracts, dict):
            return _hold('NOMINAL_CONTRACT_MAPPING_REQUIRED')
        if not isinstance(temporal_contracts, dict):
            return _hold('TEMPORAL_CONTRACT_MAPPING_REQUIRED')
        known = {unit['id'] for unit in units}
        if set(nominal_contracts) - known:
            return _hold('UNKNOWN_NOMINAL_CONTRACT_UNIT')
        if set(temporal_contracts) - known:
            return _hold('UNKNOWN_TEMPORAL_CONTRACT_UNIT')
        text = frame['source_text']
        language = frame['language']
        dossiers = []
        for unit in units:
            identifier = unit['id']
            subject_span = locate_exact_subject_span(unit, text)
            predicate_span = _span(unit['span'], text)
            dossier = {'unit_id': identifier, 'source_unit_sha256': _digest(unit), 'subject': unit.get('subject'), 'lemma': unit.get('lemma'), 'subject_span': subject_span, 'predicate_span': predicate_span, 'native_tense_aspect': unit.get('tense_aspect'), 'native_polarity': unit.get('polarity'), 'x49_nominal_morphology': None, 'x50_subject_anchor': None, 'x50_joint_morphology': None, 'x58_time_aspect': None, 'missing_inputs': []}
            if native_analysis is not None and subject_span:
                dossier['x50_subject_anchor'] = invoke_joint_producer('x50_finite_subject_anchor', {'analysis': native_analysis, 'np_span': subject_span, 'predicate_span': predicate_span})
            else:
                dossier['missing_inputs'].append('NATIVE_SUBJECT_ANALYSIS')
            nominal = nominal_contracts.get(identifier)
            if nominal is None and native_analysis is not None:
                automatic_slots = build_source_nominal_slots(frame, unit, native_analysis)
                dossier['automatic_nominal_slot_observation'] = automatic_slots
                if automatic_slots.get('status') == 'SOURCE_NOMINAL_SLOTS_AVAILABLE':
                    nominal = {'source_unit_sha256': _digest(unit), 'nominal_slots': automatic_slots['body']['nominal_slots']}
            if nominal is not None:
                if not isinstance(nominal, dict):
                    return _hold('NOMINAL_UNIT_CONTRACT_INVALID')
                if nominal.get('source_unit_sha256') != dossier['source_unit_sha256']:
                    return _hold('NOMINAL_CONTRACT_UNIT_HASH_DIVERGENCE')
                if native_analysis is None:
                    dossier['missing_inputs'].append('NATIVE_ANALYSIS_FOR_X49_X50')
                else:
                    if 'oracle' in nominal:
                        dossier['x49_nominal_morphology'] = evaluate_native_nominal_contract(nominal['oracle'], text, native_analysis)
                    if subject_span is not None and 'nominal_slots' in nominal:
                        dossier['x50_joint_morphology'] = evaluate_native_joint_subject(language, text, native_analysis, subject_span, predicate_span, nominal['nominal_slots'])
                    else:
                        dossier['missing_inputs'].append('NATIVE_NOMINAL_SLOTS_OR_SUBJECT_SPAN')
            else:
                dossier['missing_inputs'].append('NATIVE_NOMINAL_CONTRACT')
            temporal = temporal_contracts.get(identifier)
            if temporal is not None:
                if not isinstance(temporal, dict):
                    return _hold('TEMPORAL_UNIT_CONTRACT_INVALID')
                if temporal.get('source_unit_sha256') != dossier['source_unit_sha256']:
                    return _hold('TEMPORAL_CONTRACT_UNIT_HASH_DIVERGENCE')
                dossier['x58_time_aspect'] = evaluate_native_time_aspect(temporal.get('feature'), temporal.get('chain'))
            else:
                dossier['missing_inputs'].append('NATIVE_TEMPORAL_CHAIN_CONTRACT')
            dossier['x50_configuration_projection'] = project_x50_joint_configurations(dossier['x50_joint_morphology']) if dossier['x50_joint_morphology'] is not None else None
            dossier['x58_temporal_projection'] = project_x58_temporal_evidence(dossier['x58_time_aspect']) if dossier['x58_time_aspect'] is not None else None
            if isinstance(nominal, dict) and isinstance(nominal.get('nominal_slots'), dict) and (dossier.get('x50_joint_morphology') is not None):
                dossier['x50_feature_witnesses'] = resolve_x50_feature_domains(dossier['x50_joint_morphology'], nominal['nominal_slots'])
            else:
                dossier['x50_feature_witnesses'] = None
            dossiers.append(dossier)
        native_invocation_count = sum((isinstance(item[key], dict) and 'native_result' in item[key] for item in dossiers for key in ('x49_nominal_morphology', 'x50_subject_anchor', 'x50_joint_morphology', 'x58_time_aspect')))
        result = {'schema': 'F10_JOINT_NATIVE_MORPHOLOGY_CONTEXT_V1', 'frame_context_sha256': frame_context['context_sha256'], 'source_sha256': frame['source_sha256'], 'language': language, 'native_analysis_sha256': _digest(native_analysis) if native_analysis is not None else None, 'predicate_dossiers': dossiers, 'native_invocation_result_count': native_invocation_count, 'expected_answer_injected': False, 'native_result_schema_aligned_to_realizer': False, 'automatic_feature_selection': False}
        if len(_encode(result)) > MAX_CONTEXT_BYTES:
            return _hold('JOINT_MORPHOLOGY_CONTEXT_BUDGET')
        return {'status': 'JOINT_NATIVE_MORPHOLOGY_OBSERVATIONS_AVAILABLE' if native_invocation_count else 'JOINT_NATIVE_MORPHOLOGY_INPUTS_REQUIRED', 'body': result, 'context_sha256': _digest(result), 'predicate_dossier_count': len(dossiers), 'native_invocation_result_count': native_invocation_count, 'native_alternatives_preserved': True, 'morphological_convergence_certified': False, **_boundary()}
    except Exception as exc:
        return _hold(type(exc).__name__, detail=str(exc)[:2048])


# ==================================================
# 9. CONSOLIDATE SIMPLE AND JOINT MORPHOLOGY
# ==================================================

def resolve_x50_feature_domains(
    joint_observation,
    nominal_slots,
):

    try:

        projection = project_x50_joint_configurations(
            joint_observation
        )

        if projection.get("status") != (
            "X50_CONFIGURATION_OBSERVATIONS_AVAILABLE"
        ):
            return projection

        body = projection["body"]

        if body.get("nominal_identity_preserved") is not True:
            return _hold("X50_NOMINAL_IDENTITY_NOT_PRESERVED")

        noun_candidates = nominal_slots["noun"]

        noun_index = {
            row["candidate_id"]: row
            for row in noun_candidates
        }

        verb_index = {
            row["candidate_id"]: row
            for row in body["verb_candidates"]
        }

        alternatives = []
        unresolved = []

        for item in body["configurations"]:

            configuration = item["configuration"]

            if configuration.get("unresolved"):

                unresolved.append(configuration)
                continue

            assignment = configuration["configuration"]

            noun = noun_index.get(
                assignment.get("noun")
            )

            verb = verb_index.get(
                assignment.get("verb")
            )

            if noun is None or verb is None:
                return _hold("X50_WITNESS_IDENTITY_DIVERGENCE")

            alternatives.append({
                "noun_candidate_id": noun["candidate_id"],
                "verb_candidate_id": verb["candidate_id"],
                "noun_number": noun.get("number"),
                "noun_gender": noun.get("gender"),
                "verb_person": verb.get("person"),
                "verb_number": verb.get("number"),
                "verb_mood": verb.get("mood"),
                "verb_tense": verb.get("tense"),
                "verb_lemma": verb.get("lemma"),
                "configuration_sha256":
                    item["configuration_sha256"],
            })

        result = {
            "native_joint_status":
                body["native_joint_status"],
            "compatible_feature_witnesses":
                alternatives,
            "unresolved_configurations":
                unresolved,
            "source_projection_sha256":
                projection["projection_sha256"],
            "automatic_first_candidate_selection": False,
            "realizer_features_selected": False,
        }

        return {
            "status": (
                "X50_FEATURE_WITNESSES_AVAILABLE"
                if alternatives
                else "HOLD"
            ),
            "body": result,
            "witnesses_sha256": _digest(result),
            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


def resolve_joint_realizer_features(
    frame_context,
    joint_context,
):

    try:

        frame = _frame_context(frame_context)

        if joint_context.get("status") != (
            "JOINT_NATIVE_MORPHOLOGY_OBSERVATIONS_AVAILABLE"
        ):
            return _hold("JOINT_MORPHOLOGY_RESULT_REQUIRED")

        body = joint_context["body"]

        if _digest(body) != joint_context["context_sha256"]:
            return _hold("JOINT_CONTEXT_HASH_INVALID")

        if body["frame_context_sha256"] != (
            frame_context["context_sha256"]
        ):
            return _hold("JOINT_FRAME_BINDING_INVALID")

        units = {
            row["id"]: row
            for row in frame["predicate_units"]
        }

        selected = {}
        observations = []
        unresolved = []

        for dossier in body["predicate_dossiers"]:

            identifier = dossier["unit_id"]

            unit = units.get(identifier)

            if unit is None:
                return _hold("JOINT_PREDICATE_UNKNOWN")

            if _digest(unit) != dossier["source_unit_sha256"]:
                return _hold("JOINT_PREDICATE_HASH_INVALID")

            witness_record = dossier.get(
                "x50_feature_witnesses"
            )

            if not isinstance(witness_record, dict):

                unresolved.append({
                    "unit_id": identifier,
                    "reason": "X50_WITNESSES_ABSENT",
                })

                continue

            if witness_record.get("status") != (
                "X50_FEATURE_WITNESSES_AVAILABLE"
            ):

                unresolved.append({
                    "unit_id": identifier,
                    "reason": "X50_WITNESSES_UNAVAILABLE",
                })

                continue

            witness_body = witness_record["body"]

            if _digest(witness_body) != witness_record[
                "witnesses_sha256"
            ]:
                return _hold("X50_WITNESS_HASH_INVALID")

            if witness_body["unresolved_configurations"]:

                unresolved.append({
                    "unit_id": identifier,
                    "reason": "X50_UNRESOLVED_ALTERNATIVES",
                })

                continue

            if witness_body["native_joint_status"] not in {
                "COMPATIBLE_UNIQUE_CONFIGURATION",
                "AMBIGUOUS_COMPATIBLE",
            }:

                unresolved.append({
                    "unit_id": identifier,
                    "reason": "X50_JOINT_STATUS_UNRESOLVED",
                })

                continue

            witnesses = witness_body[
                "compatible_feature_witnesses"
            ]

            if not witnesses:
                continue

            domains = {}

            rejected = []

            for witness in witnesses:

                lemma = str(
                    witness.get("verb_lemma") or ""
                ).casefold()

                if lemma != str(
                    unit.get("lemma") or ""
                ).casefold():

                    rejected.append(
                        "VERBAL_LEMMA_DIVERGENCE"
                    )

                    continue

                person = str(
                    witness.get("verb_person") or ""
                )

                noun_number = str(
                    witness.get("noun_number") or ""
                ).lower()

                verb_number = str(
                    witness.get("verb_number") or ""
                ).lower()

                gender = str(
                    witness.get("noun_gender") or ""
                ).lower()

                mood = str(
                    witness.get("verb_mood") or ""
                ).lower()

                tense = str(
                    witness.get("verb_tense") or ""
                ).lower()

                if (
                    person not in {"1", "2", "3"}
                    or noun_number not in {"sg", "pl"}
                    or noun_number != verb_number
                    or gender not in {"masc", "fem"}
                    or mood not in {
                        "indicative",
                        "conditional",
                        "subjunctive",
                    }
                    or tense not in {
                        "present",
                        "past",
                        "future",
                        "imperfect",
                        "simple_past",
                    }
                ):

                    rejected.append(
                        "INCOMPLETE_OR_UNALIGNED_FEATURES"
                    )

                    continue

                feature = {
                    "person": person,
                    "number": noun_number,
                    "gender": gender,
                    "mood": mood,
                    "tense": tense,
                }

                key = _digest(feature)

                entry = domains.setdefault(
                    key,
                    {
                        "features": feature,
                        "witnesses": [],
                    },
                )

                entry["witnesses"].append(
                    deepcopy(witness)
                )

            alternatives = list(domains.values())

            observations.append({
                "unit_id": identifier,
                "feature_alternatives": alternatives,
                "unresolved_witnesses": rejected,
                "source_witness_count": len(witnesses),
            })

            if len(alternatives) != 1 or rejected:

                unresolved.append({
                    "unit_id": identifier,
                    "reason": "FEATURE_CONVERGENCE_INCOMPLETE",
                })

                continue

            selected[identifier] = {
                **alternatives[0]["features"],
                "source_witness_count": len(witnesses),
                "source_witnesses_sha256":
                    witness_record["witnesses_sha256"],
            }

        result = {
            "frame_context_sha256":
                frame_context["context_sha256"],
            "joint_context_sha256":
                joint_context["context_sha256"],
            "selected_agreement_domains": selected,
            "observations": observations,
            "unresolved_units": unresolved,
            "complete_unit_coverage":
                set(selected) == set(units),
            "tense_aspect_composition_completed": False,
            "lexical_exhaustiveness_certified": False,
            "arbitrary_first_candidate_selection": False,
        }

        return {
            "status": (
                "X50_AGREEMENT_DOMAINS_CONVERGED"
                if selected
                and not unresolved
                and set(selected) == set(units)
                else "HOLD"
            ),
            "body": result,
            "resolution_sha256": _digest(result),
            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


def complete_joint_realizer_features(
    frame_context,
    joint_context,
    agreement,
):

    try:

        frame = _frame_context(frame_context)

        if agreement.get("status") != (
            "X50_AGREEMENT_DOMAINS_CONVERGED"
        ):
            return _hold("X50_AGREEMENT_UNRESOLVED")

        agreement_body = agreement["body"]

        if _digest(agreement_body) != agreement[
            "resolution_sha256"
        ]:
            return _hold("X50_RESOLUTION_HASH_INVALID")

        if agreement_body["frame_context_sha256"] != (
            frame_context["context_sha256"]
        ):
            return _hold("X50_FRAME_BINDING_INVALID")

        joint_body = joint_context["body"]

        if _digest(joint_body) != joint_context[
            "context_sha256"
        ]:
            return _hold("JOINT_CONTEXT_HASH_INVALID")

        if agreement_body["joint_context_sha256"] != (
            joint_context["context_sha256"]
        ):
            return _hold("X50_JOINT_BINDING_INVALID")

        dossiers = {
            row["unit_id"]: row
            for row in joint_body["predicate_dossiers"]
        }

        selected = agreement_body[
            "selected_agreement_domains"
        ]

        completed = {}
        unresolved = []

        for unit in frame["predicate_units"]:

            identifier = unit["id"]

            features = selected.get(identifier)

            if features is None:

                unresolved.append({
                    "unit_id": identifier,
                    "reason": "AGREEMENT_UNAVAILABLE",
                })

                continue

            temporal = dossiers[identifier].get(
                "x58_temporal_projection"
            )

            if not isinstance(temporal, dict):

                unresolved.append({
                    "unit_id": identifier,
                    "reason": "X58_TEMPORAL_CONTRACT_ABSENT",
                })

                continue

            if temporal.get("status") != (
                "X58_COMPLETE_TEMPORAL_MATCH_REPORTED"
            ):

                unresolved.append({
                    "unit_id": identifier,
                    "reason": "X58_TEMPORAL_MATCH_UNRESOLVED",
                })

                continue

            temporal_body = temporal["body"]

            if _digest(temporal_body) != temporal[
                "projection_sha256"
            ]:
                return _hold("X58_PROJECTION_HASH_INVALID")

            tense = str(
                temporal_body.get("actual_tense") or ""
            ).lower()

            aspect = str(
                temporal_body.get("actual_aspect") or ""
            ).lower()

            if tense != features["tense"]:

                unresolved.append({
                    "unit_id": identifier,
                    "reason": "X50_X58_TENSE_DIVERGENCE",
                })

                continue

            # This route preserves only a fully represented
            # simple active positive predicate.
            # Compound and progressive routes remain distinct.

            if (
                aspect != "simple"
                or unit.get("polarity") != "positive"
                or unit.get("verb_form") != "FINITE"
                or unit.get("modality") is not None
                or unit.get("restriction") is not None
                or unit.get("subject_ref") is not None
                or unit.get("embedded_under") is not None
                or str(unit.get("lemma") or "").lower().startswith(
                    ("se ", "s'", "s’")
                )
            ):

                unresolved.append({
                    "unit_id": identifier,
                    "reason": "COMPLEX_VERBAL_REALIZATION_REQUIRED",
                })

                continue

            completed[identifier] = {
                "person": features["person"],
                "number": features["number"],
                "gender": features["gender"],
                "mood": features["mood"],
                "tense": tense,
                "aspect": aspect,
                "is_pronominal": False,
            }

        result = {
            "frame_context_sha256":
                frame_context["context_sha256"],
            "agreement_sha256":
                agreement["resolution_sha256"],
            "grammatical_features": completed,
            "unresolved_units": unresolved,
            "independent_temporal_evidence_certified": False,
            "caller_temporal_contracts_used": True,
            "lexical_exhaustiveness_certified": False,
        }

        return {
            "status": (
                "JOINT_REALIZER_FEATURES_AVAILABLE"
                if completed
                and not unresolved
                and len(completed) == len(frame["predicate_units"])
                else "HOLD"
            ),
            "body": result,
            "features_sha256": _digest(result),
            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


def realize_joint_morphological_response(
    frame_context,
    joint_context,
):

    agreement = resolve_joint_realizer_features(
        frame_context,
        joint_context,
    )

    features = complete_joint_realizer_features(
        frame_context,
        joint_context,
        agreement,
    )

    if features.get("status") != (
        "JOINT_REALIZER_FEATURES_AVAILABLE"
    ):

        return _hold(
            "JOINT_REALIZATION_FEATURES_UNRESOLVED",
            agreement=agreement,
            feature_resolution=features,
        )

    planned = build_frame_reformulation_plan(
        frame_context,
        features["body"]["grammatical_features"],
    )

    if planned.get("status") != (
        "NATIVE_FRAME_REFORMULATION_PLAN_AVAILABLE"
    ):

        return _hold(
            "JOINT_REFORMULATION_PLAN_UNAVAILABLE",
            agreement=agreement,
            feature_resolution=features,
            reformulation_plan=planned,
        )

    realized = realize_native_semantic_plan(
        planned["response_context"],
        planned["semantic_plan"],
    )

    body = {
        "agreement": agreement,
        "feature_resolution": features,
        "reformulation_plan": planned,
        "native_realization": realized,
        "native_joint_features_consumed": True,
        "independent_morphological_certification": False,
        "user_requested_reformulation_confirmed": False,
        "final_answer_available": False,
    }

    return {
        "status": (
            "JOINT_NATIVE_REALIZATION_CANDIDATE_AVAILABLE"
            if realized.get("status") == (
                "NATIVE_RELATION_REALIZATIONS_AVAILABLE"
            )
            else "HOLD"
        ),
        "body": body,
        "candidate_sha256": _digest(body),
        "external_model_called": False,
        **_boundary(),
    }


def build_extended_native_realization_context(frame_context, *, native_analysis=None, nominal_contracts=None, temporal_contracts=None):
    try:
        lexical = analyze_native_response_morphology(frame_context)
        if lexical.get('status') == 'NATIVE_RESPONSE_MORPHOLOGY_AVAILABLE':
            simple = resolve_native_frame_morphology(frame_context, lexical)
        else:
            simple = lexical
        joint = build_joint_native_morphology_context(frame_context, native_analysis=native_analysis, nominal_contracts=nominal_contracts, temporal_contracts=temporal_contracts)
        joint_agreement = resolve_joint_realizer_features(frame_context, joint)
        joint_features = complete_joint_realizer_features(frame_context, joint, joint_agreement)
        joint_candidate = realize_joint_morphological_response(frame_context, joint) if joint_features.get('status') == 'JOINT_REALIZER_FEATURES_AVAILABLE' else joint_features
        body = {'frame_context_sha256': frame_context.get('context_sha256'), 'lexical_morphology': lexical, 'simple_feature_resolution': simple, 'joint_native_morphology': joint, 'native_joint_features_selected': joint_features.get('status') == 'JOINT_REALIZER_FEATURES_AVAILABLE', 'native_joint_features_consumed_by_realizer': joint_candidate.get('status') == 'JOINT_NATIVE_REALIZATION_CANDIDATE_AVAILABLE', 'native_joint_result_alignment_required': True, 'native_temporal_alternatives_preserved': True, 'joint_agreement_resolution': joint_agreement, 'joint_realizer_feature_resolution': joint_features, 'joint_native_realization_candidate': joint_candidate}
        if len(_encode(body)) > MAX_CONTEXT_BYTES:
            return _hold('EXTENDED_REALIZATION_CONTEXT_BUDGET')
        return {'status': 'EXTENDED_NATIVE_REALIZATION_CONTEXT_AVAILABLE', 'body': body, 'context_sha256': _digest(body), 'native_response_generated': False, **_boundary()}
    except Exception as exc:
        return _hold(type(exc).__name__, detail=str(exc)[:2048])
