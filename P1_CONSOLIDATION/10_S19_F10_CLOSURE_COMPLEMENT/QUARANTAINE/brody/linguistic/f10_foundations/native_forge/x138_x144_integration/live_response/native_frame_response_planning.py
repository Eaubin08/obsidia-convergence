
"""Native lexical frame extraction and response planning.

The complete PredicateUnit precedes governable IR.
No inferred facts, no arbitrary recombination of fields.
"""

from pathlib import Path
from importlib import import_module
from copy import deepcopy
from collections.abc import Mapping
from dataclasses import fields, is_dataclass
from enum import Enum

import hashlib
import json
import inspect
import unicodedata

from .native_response_evidence_context import (
    build_native_response_context,
    validate_native_response_context,
)

from .native_semantic_response_planning import (
    build_native_semantic_response_plan,
    prepare_native_realization_inputs,
)


HERE = Path(__file__).resolve().parent

BINDINGS_SHA256 = "39825445318998a23d640c3cc7ded858ccfde15e88ba1412ddb6e3fd6bea0957"

MAX_UNITS = 128
MAX_TEXT = 32768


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
        raise ValueError("FRAME_SERIALIZATION_DEPTH")

    if isinstance(value, Enum):

        return _plain(value.value, depth + 1)

    if value is None or type(value) in {
        str, int, float, bool,
    }:

        return value

    if is_dataclass(value):

        return {

            field.name:

                _plain(
                    getattr(value, field.name),
                    depth + 1,
                )

            for field in fields(value)
        }

    if isinstance(value, Mapping):

        if any(
            not isinstance(key, str)
            for key in value
        ):
            raise TypeError("FRAME_MAPPING_KEY_INVALID")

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
        "NATIVE_FRAME_VALUE_UNSUPPORTED:"
        + type(value).__name__
    )


def load_native_frame_bindings():

    raw = (
        HERE / "NATIVE_FRAME_RESPONSE_BINDINGS.json"
    ).read_bytes()

    if _sha(raw) != BINDINGS_SHA256:

        raise ValueError("FRAME_BINDING_HASH_INVALID")

    return json.loads(raw)


def resolve_native_frame_producer(relative, name):

    binding = load_native_frame_bindings()[
        "native_producers"
    ][relative]

    if name not in binding["definitions"]:

        raise ValueError("UNDECLARED_FRAME_PRODUCER")

    expected = (_root() / relative).resolve()

    if _sha(expected.read_bytes()) != binding["sha256"]:

        raise ValueError(
            "NATIVE_FRAME_SOURCE_CHANGED:" + relative
        )

    module_name = relative.removesuffix(
        ".py"
    ).replace("/", ".")

    module = import_module(module_name)

    if Path(module.__file__).resolve() != expected:

        raise ValueError("NATIVE_FRAME_IMPORT_DIVERGENCE")

    return getattr(module, name)


# ==================================================
# 3. EXTRACT COMPLETE NATIVE PREDICATE UNITS
# ==================================================

def extract_native_response_frame(
    text,
    language,
    *,
    existing_frame=None,
):

    try:

        if not isinstance(text, str) or not text:

            return _hold("FRAME_TEXT_REQUIRED")

        if len(text) > MAX_TEXT:

            return _hold("FRAME_TEXT_BUDGET")

        if language not in {"fr", "en"}:

            return _hold("FRAME_LANGUAGE_UNSUPPORTED")

        if existing_frame is None:
            if language == "fr":

                parser = resolve_native_frame_producer(

                    "brody/linguistic/french_grammar.py",

                    "parse_utterance",
                )

            elif language == "en":

                parser = resolve_native_frame_producer(

                    "brody/linguistic/english_grammar.py",

                    "parse_english_utterance",
                )

            else:

                return _hold("FRAME_LANGUAGE_UNSUPPORTED")

            arguments = {}

            if "language" in inspect.signature(
                parser
            ).parameters:

                arguments["language"] = language

            frame = parser(text, **arguments)
        else:
            frame = existing_frame

        frame_type = resolve_native_frame_producer(

            "brody/linguistic/primitives.py",

            "UtteranceFrame",
        )

        if not isinstance(frame, frame_type):

            return _hold("NATIVE_FRAME_TYPE_DIVERGENCE")

        if frame.raw != text:

            return _hold("NATIVE_FRAME_SOURCE_DIVERGENCE")

        if len(frame.units) > MAX_UNITS:

            return _hold("NATIVE_FRAME_UNIT_BUDGET")

        closure_producer = resolve_native_frame_producer(

            "brody/linguistic/semantic_closure.py",

            "semantic_closure",
        )

        ir_producer = resolve_native_frame_producer(

            "brody/linguistic/ir_projection.py",

            "governable_summary",
        )

        # All three projections originate from
        # this same native frame.

        closure = _plain(
            closure_producer(frame)
        )

        ir = _plain(
            ir_producer(frame)
        )

        rows = []

        identifiers = set()

        for unit in frame.units:

            row = _plain(unit)

            identifier = row["id"]

            if identifier in identifiers:

                return _hold("DUPLICATE_NATIVE_UNIT_ID")

            identifiers.add(identifier)

            start, end = row["span"]

            if (
                type(start) is not int
                or type(end) is not int
                or not 0 <= start < end <= len(text)
            ):

                return _hold(
                    "NATIVE_PREDICATE_SPAN_INVALID"
                )

            row["raw_predicate_surface"] = (
                text[start:end]
            )

            row["object_head"] = unit.object_head

            row["object_text"] = (

                unit.object.text

                if unit.object is not None

                else None
            )

            rows.append(row)

        body = {

            "schema":
                "F10_NATIVE_RESPONSE_FRAME_V1",

            "source_text":
                text,

            "source_sha256":
                _sha(text.encode("utf-8")),

            "language":
                language,

            "surface_act":
                frame.surface_act,

            "predicate_units":
                rows,

            "relations":
                _plain(frame.relations),

            "coordinations":
                _plain(frame.coordinations),

            "operator_scopes":
                _plain(frame.operator_scopes),

            "participant_configurations":
                _plain(frame.participant_configurations),

            "oblique_arguments":
                _plain(frame.oblique_arguments),

            "manner_modifiers":
                _plain(frame.manner_modifiers),

            "constraints":
                _plain(frame.constraints),

            "unresolved_references":
                _plain(frame.unresolved_references),

            "contradictions":
                _plain(frame.contradictions),

            "evidence_needs":
                _plain(frame.evidence_needs),

            "structural_analysis":
                _plain(frame.structural_analysis),

            "frame_closure":
                frame.closure,

            "frame_closure_blockers":
                list(frame.closure_blockers),

            "native_semantic_closure":
                closure,

            "native_governable_ir":
                ir,

            "shared_native_frame":
                True,

            "native_frame_reparsed":
                existing_frame is None,

            "existing_turn_frame_reused":
                existing_frame is not None,

            "semantic_truth_certified":
                False,

            **_boundary(),
        }

        return {

            "status": (

                "NATIVE_RESPONSE_FRAME_AVAILABLE"

                if rows

                else "HOLD"
            ),

            "frame":
                body,

            "frame_sha256":
                _digest(body),

            "predicate_unit_count":
                len(rows),

            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 4. PROJECT RELATIONS WITHOUT RECOMBINATION
# ==================================================

def _normalized(value):

    return unicodedata.normalize("NFC", value)


def project_native_frame_relations(native_frame):

    try:

        if native_frame.get("status") != (
            "NATIVE_RESPONSE_FRAME_AVAILABLE"
        ):

            return _hold("NATIVE_RESPONSE_FRAME_REQUIRED")

        frame = native_frame["frame"]

        if _digest(frame) != native_frame[
            "frame_sha256"
        ]:

            return _hold("NATIVE_FRAME_HASH_DIVERGENCE")

        text = frame["source_text"]

        language = frame["language"]

        if _sha(text.encode("utf-8")) != (
            frame["source_sha256"]
        ):

            return _hold("FRAME_TEXT_HASH_DIVERGENCE")

        candidates = []
        unresolved = []

        for unit in frame["predicate_units"]:

            reasons = []

            subject = unit.get("subject")

            lemma = unit.get("lemma")

            if not isinstance(subject, str) or not subject:

                reasons.append("SUBJECT_UNRESOLVED")

            if not isinstance(lemma, str) or not lemma:

                reasons.append("LEXICAL_LEMMA_UNRESOLVED")

            objects = unit.get("objects", [])

            if len(objects) > 1:

                reasons.append(
                    "MULTIPLE_ARGUMENTS_REQUIRE_CLAUSE_PLAN"
                )

            obj = ""

            if len(objects) == 1:

                argument = objects[0]

                if argument.get("reference") != "LITERAL":

                    reasons.append(
                        "NON_LITERAL_ARGUMENT_REQUIRES_RESOLUTION"
                    )

                obj = argument.get("text")

                if not isinstance(obj, str) or not obj:

                    reasons.append("OBJECT_SURFACE_UNRESOLVED")

            if unit.get("subject_ref") is not None:

                reasons.append(
                    "RELATIVE_SUBJECT_REQUIRES_CLAUSE_PLAN"
                )

            if unit.get("embedded_under") is not None:

                reasons.append(
                    "EMBEDDED_PREDICATE_REQUIRES_CLAUSE_PLAN"
                )

            if unit.get("modality") is not None:

                reasons.append(
                    "MODALITY_REQUIRES_EXPLICIT_REALIZATION"
                )

            if unit.get("restriction") is not None:

                reasons.append(
                    "RESTRICTION_REQUIRES_EXPLICIT_REALIZATION"
                )

            if unit.get("verb_form") != "FINITE":

                reasons.append(
                    "NONFINITE_OR_DIRECTIVE_PREDICATE"
                )

            polarity = unit.get("polarity")

            if polarity not in {
                "positive", "negative",
            }:

                reasons.append("POLARITY_UNALIGNED")

            if polarity == "negative":

                if unit.get(
                    "negation_confirmed"
                ) is not True:

                    reasons.append(
                        "NEGATION_NOT_FULLY_CONFIRMED"
                    )

            if reasons:

                unresolved.append({

                    "unit_id": unit["id"],

                    "reasons": reasons,

                    "native_unit_preserved":
                        deepcopy(unit),
                })

                continue

            # Do not infer tense, person, number or
            # gender merely from the presence of a lemma.

            candidate = {

                "unit_id":
                    unit["id"],

                "subject":
                    _normalized(subject),

                "verb_lemma":
                    _normalized(lemma),

                "obj":
                    _normalized(obj),

                "native_polarity":
                    polarity,

                "native_tense_aspect":
                    unit["tense_aspect"],

                "native_epistemic":
                    unit["epistemic"],

                "native_pragmatic":
                    unit["pragmatic"],

                "native_role":
                    unit["role"],

                "native_verb_form":
                    unit["verb_form"],

                "source_unit_sha256":
                    _digest(unit),

                "source_unit_id":
                    unit["id"],

                "source_frame_sha256":
                    native_frame["frame_sha256"],

                "relation_source":
                    "SINGLE_NATIVE_PREDICATE_UNIT",

                "cross_unit_recombination":
                    False,

                "agreement_resolution_required":
                    True,

                "semantic_truth_certified":
                    False,
            }

            candidates.append(candidate)

        return {

            "status": (

                "NATIVE_FRAME_RELATIONS_AVAILABLE"

                if candidates

                else "HOLD"
            ),

            "language":
                language,

            "source_sha256":
                frame["source_sha256"],

            "frame_sha256":
                native_frame["frame_sha256"],

            "relation_candidates":
                candidates,

            "unresolved_units":
                unresolved,

            "relation_candidate_count":
                len(candidates),

            "unresolved_unit_count":
                len(unresolved),

            "native_relations":
                deepcopy(frame["relations"]),

            "native_coordinations":
                deepcopy(frame["coordinations"]),

            "native_operator_scopes":
                deepcopy(frame["operator_scopes"]),

            "native_semantic_closure":
                deepcopy(frame["native_semantic_closure"]),

            "fact_admission":
                False,

            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 5. BUILD NATIVE INTENT OBSERVATION
# ==================================================

def project_native_response_intent(native_frame):

    try:

        frame = native_frame["frame"]

        if _digest(frame) != native_frame[
            "frame_sha256"
        ]:

            return _hold("FRAME_HASH_INVALID")

        return {

            "status":
                "NATIVE_INTENT_OBSERVATION_AVAILABLE",

            "surface_act":
                frame["surface_act"],

            "native_predicates": [

                row["predicate"]

                for row in frame["predicate_units"]
            ],

            "native_roles": [

                row["role"]

                for row in frame["predicate_units"]
            ],

            "native_pragmatics": [

                row["pragmatic"]

                for row in frame["predicate_units"]
            ],

            "native_epistemic_modes": [

                row["epistemic"]

                for row in frame["predicate_units"]
            ],

            "response_intent":
                None,

            "automatic_response_intent_certified":
                False,

            "world_action_authorized":
                False,

            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 6. BUILD AUTOMATIC RELATION CONTEXT
# ==================================================

def build_native_frame_response_context(
    text,
    language,
    *,
    existing_frame=None,
):

    frame = extract_native_response_frame(
        text,
        language,
        existing_frame=existing_frame,
    )

    if frame.get("status") != (
        "NATIVE_RESPONSE_FRAME_AVAILABLE"
    ):

        return frame

    relations = project_native_frame_relations(
        frame
    )

    intent = project_native_response_intent(
        frame
    )

    body = {

        "native_frame":
            frame,

        "native_relations":
            relations,

        "native_intent_observation":
            intent,

        "source_sha256":
            frame["frame"]["source_sha256"],

        "language":
            language,
    }

    return {

        "status":
            "NATIVE_FRAME_RESPONSE_CONTEXT_AVAILABLE",

        "body":
            body,

        "context_sha256":
            _digest(body),

        "native_relation_extraction_performed":
            True,

        "automatic_response_intent_certified":
            False,

        "automatic_fact_admission":
            False,

        "native_response_generated":
            False,

        **_boundary(),
    }


# ==================================================
# 7. PLAN SOURCE-BOUND NATIVE REFORMULATION
# ==================================================

def build_frame_reformulation_plan(
    frame_context,
    grammatical_features,
):

    try:

        if frame_context.get("status") != (
            "NATIVE_FRAME_RESPONSE_CONTEXT_AVAILABLE"
        ):

            return _hold("FRAME_RESPONSE_CONTEXT_REQUIRED")

        body = frame_context["body"]

        if _digest(body) != frame_context[
            "context_sha256"
        ]:

            return _hold("FRAME_RESPONSE_CONTEXT_HASH_INVALID")

        frame = body["native_frame"]["frame"]

        projected = body["native_relations"]

        if projected.get("status") != (
            "NATIVE_FRAME_RELATIONS_AVAILABLE"
        ):

            return projected

        # Complex discourse is retained, not flattened
        # into unrelated independent assertions.

        if (
            frame["relations"]
            or frame["coordinations"]
            or frame["operator_scopes"]
            or frame["oblique_arguments"]
            or frame["manner_modifiers"]
            or frame["participant_configurations"]
            or frame["constraints"]
            or frame["contradictions"]
            or frame["unresolved_references"]
        ):

            return _hold(
                "COMPLEX_DISCOURSE_REQUIRES_CLAUSE_PLAN"
            )

        if frame["native_semantic_closure"].get(
            "closed"
        ) is not True:

            return _hold("NATIVE_SEMANTIC_CLOSURE_OPEN")

        if projected["unresolved_units"]:

            return _hold("UNRESOLVED_NATIVE_RELATIONS")

        rows = projected["relation_candidates"]

        if len(rows) != 1:

            return _hold(
                "MULTIPLE_PREDICATES_REQUIRE_CLAUSE_PLAN"
            )

        if not isinstance(grammatical_features, dict):

            return _hold(
                "GRAMMATICAL_FEATURE_MAPPING_REQUIRED"
            )

        expected_ids = {
            row["unit_id"] for row in rows
        }

        if set(grammatical_features) != expected_ids:

            return _hold(
                "GRAMMATICAL_FEATURE_COVERAGE_INVALID"
            )

        # The features remain explicit caller inputs.
        # This stage does not claim morphological inference.

        required_features = {

            "mood",

            "tense",

            "aspect",

            "person",

            "number",

            "gender",

            "is_pronominal",
        }

        evidence_payload = deepcopy(projected)

        context = build_native_response_context(

            frame["source_text"],

            frame["language"],

            semantic_context=evidence_payload,
        )

        if context.get("status") != (
            "NATIVE_RESPONSE_EVIDENCE_CONTEXT_AVAILABLE"
        ):

            return context

        digest = _digest(evidence_payload)

        propositions = []

        for index, row in enumerate(rows):

            features = grammatical_features[
                row["unit_id"]
            ]

            if (
                not isinstance(features, dict)
                or set(features) != required_features
            ):

                return _hold(
                    "GRAMMATICAL_FEATURE_CONTRACT_INVALID"
                )

            relation = {

                "subject":
                    row["subject"],

                "verb_lemma":
                    row["verb_lemma"],

                "obj":
                    row["obj"],

                "polarity": (

                    "affirmative"

                    if row["native_polarity"] == "positive"

                    else "negative"
                ),

                **deepcopy(features),
            }

            references = [

                {

                    "source_result_sha256":
                        digest,

                    "source_path": [

                        "relation_candidates",

                        index,

                        key,
                    ],

                    "relation_field":
                        key,
                }

                for key in (
                    "subject",
                    "verb_lemma",
                    "obj",
                )
            ]

            propositions.append({

                "proposition_id":
                    row["unit_id"],

                "relation":
                    relation,

                "epistemic_mode":
                    "USER_ATTRIBUTED",

                "evidence_refs":
                    references,

                "depends_on":
                    [],

                "response_role":
                    "BODY",
            })

        plan = build_native_semantic_response_plan(

            context,

            "REFORMULATION",

            propositions,
        )

        prepared = prepare_native_realization_inputs(

            context,

            plan,
        )

        return {

            "status": (

                "NATIVE_FRAME_REFORMULATION_PLAN_AVAILABLE"

                if prepared.get("status") == (
                    "NATIVE_REALIZATION_INPUTS_AVAILABLE"
                )

                else "HOLD"
            ),

            "response_context":
                context,

            "semantic_plan":
                plan,

            "realization_inputs":
                prepared,

            "grammatical_feature_origin":
                "EXPLICIT_CALLER_INPUT",

            "grammatical_features_verified":
                False,

            "user_attribution_required":
                True,

            "native_response_generated":
                False,

            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )
