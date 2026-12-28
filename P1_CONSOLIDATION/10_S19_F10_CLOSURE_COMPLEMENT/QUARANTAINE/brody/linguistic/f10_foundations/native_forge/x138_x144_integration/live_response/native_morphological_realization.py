
"""Source-bound native morphology and linguistic realization.

Lexical readings remain alternatives until convergence.
The original native X60 realizer performs sentence construction.

No external language model.
No admission of user statements as verified facts.
"""

from pathlib import Path
from importlib import import_module
from copy import deepcopy
from itertools import product

import hashlib
import inspect
import json
import unicodedata

from .native_frame_response_planning import (
    build_frame_reformulation_plan,
)

from .native_semantic_response_planning import (
    prepare_native_realization_inputs,
)


HERE = Path(__file__).resolve().parent

CONTRACT_SHA256 = "a8116c8a4c438989053c94659847a879083ed8e521f6bc8fc2cb7a2110477569"

MAX_READINGS = 512
MAX_UNITS = 128
MAX_REALIZATIONS = 32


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


def _norm(value):

    if not isinstance(value, str):
        return ""

    return unicodedata.normalize(
        "NFC",
        value,
    ).casefold().strip()


def _root():

    for parent in HERE.parents:

        if (
            parent
            / "brody/orchestration/session_orchestrator.py"
        ).is_file():

            return parent.resolve()

    raise RuntimeError("CANONICAL_ROOT_UNRESOLVED")


def load_realization_bindings():

    raw = (
        HERE
        / "NATIVE_MORPHOLOGICAL_REALIZATION_BINDINGS.json"
    ).read_bytes()

    if _sha(raw) != CONTRACT_SHA256:
        raise ValueError("REALIZATION_BINDING_HASH_INVALID")

    return json.loads(raw)


def resolve_realization_producer(filename, name):

    bindings = load_realization_bindings()

    matches = [

        (relative, row)

        for relative, row in bindings[
            "native_organs"
        ].items()

        if Path(relative).name == filename

        and name in row["functions"]
    ]

    if len(matches) != 1:
        raise ValueError("NATIVE_PRODUCER_BINDING_AMBIGUOUS")

    relative, binding = matches[0]

    expected = (_root() / relative).resolve()

    if _sha(expected.read_bytes()) != binding["sha256"]:
        raise ValueError("NATIVE_PRODUCER_SOURCE_CHANGED")

    module = import_module(
        relative.removesuffix(".py").replace("/", ".")
    )

    if Path(module.__file__).resolve() != expected:
        raise ValueError("NATIVE_PRODUCER_IMPORT_DIVERGENCE")

    function = getattr(module, name)

    if not callable(function):
        raise TypeError("NATIVE_PRODUCER_NOT_CALLABLE")

    return function


# ==================================================
# 4. READ THE PINNED NATIVE LEXICAL CORPUS
# ==================================================


_CORPUS_DIGEST_CACHE = {}


def _corpus_file_identity(path):

    state = path.stat()

    return (

        str(path.resolve()),

        state.st_size,

        state.st_mtime_ns,

        state.st_ctime_ns,

        state.st_ino,
    )


def _cached_corpus_digest(path):

    identity = _corpus_file_identity(path)

    previous = _CORPUS_DIGEST_CACHE.get(identity)

    if previous is not None:
        return previous

    digest = hashlib.sha256()

    with path.open("rb") as handle:

        while chunk := handle.read(1024 * 1024):

            digest.update(chunk)

    if _corpus_file_identity(path) != identity:

        raise RuntimeError(
            "LEXICAL_CORPUS_CHANGED_DURING_HASH"
        )

    # Bounded process-local cache.
    # No persistent data and no corpus mutation.

    _CORPUS_DIGEST_CACHE.clear()

    result = digest.hexdigest()

    _CORPUS_DIGEST_CACHE[identity] = result

    return result


def analyze_native_response_morphology(
    frame_context,
):

    try:

        if frame_context.get("status") != (
            "NATIVE_FRAME_RESPONSE_CONTEXT_AVAILABLE"
        ):
            return _hold("FRAME_CONTEXT_REQUIRED")

        body = frame_context["body"]

        if _digest(body) != frame_context[
            "context_sha256"
        ]:
            return _hold("FRAME_CONTEXT_HASH_INVALID")

        frame_record = body["native_frame"]

        frame = frame_record["frame"]

        if _digest(frame) != frame_record["frame_sha256"]:
            return _hold("NATIVE_FRAME_HASH_INVALID")

        text = frame["source_text"]

        language = frame["language"]

        if _sha(text.encode("utf-8")) != (
            frame["source_sha256"]
        ):
            return _hold("FRAME_SOURCE_HASH_INVALID")

        analyzer = resolve_realization_producer(
            "native_lexical_text.py",
            "analyze_lexical_text",
        )

        bindings = load_realization_bindings()

        lexical_binding = bindings["lexical_corpus"]

        lexical_module = import_module(
            "brody.linguistic.lexical_corpus"
        )

        expected_path = (
            _root() / lexical_binding["path"]
        ).resolve()

        if Path(
            lexical_module.__file__
        ).resolve() != expected_path:

            return _hold("LEXICAL_CORPUS_IMPORT_DIVERGENCE")

        if _sha(expected_path.read_bytes()) != (
            lexical_binding["sha256"]
        ):

            return _hold("LEXICAL_CORPUS_SOURCE_CHANGED")

        db_path = Path(
            lexical_module.DB_PATH
        ).resolve()

        if not db_path.is_file():
            return _hold("NATIVE_LEXICON_UNAVAILABLE")

        def file_digest(path):

            digest = hashlib.sha256()

            with path.open("rb") as handle:

                while chunk := handle.read(1024 * 1024):

                    digest.update(chunk)

            return digest.hexdigest()

        corpus_identity = _corpus_file_identity(db_path)
        corpus_sha256 = _cached_corpus_digest(db_path)

        units = analyzer(

            text,

            language=language,

            include_senses=False,
        )

        if not isinstance(units, list):
            return _hold("NATIVE_LEXICAL_UNIT_SCHEMA_INVALID")

        if len(units) > 1024:
            return _hold("LEXICAL_UNIT_BUDGET_EXCEEDED")

        reading_count = 0

        for unit in units:

            if not isinstance(unit, dict):
                return _hold("LEXICAL_UNIT_MAPPING_REQUIRED")

            start, end = unit["span"]

            if not 0 <= start < end <= len(text):
                return _hold("LEXICAL_UNIT_SPAN_INVALID")

            if text[start:end] != unit["surface"]:
                return _hold("LEXICAL_SOURCE_SURFACE_DIVERGENCE")

            if not isinstance(unit["analyses"], list):
                return _hold("LEXICAL_ANALYSIS_LIST_REQUIRED")

            reading_count += len(unit["analyses"])

        if reading_count > 32768:
            return _hold("LEXICAL_READING_BUDGET_EXCEEDED")

        if _corpus_file_identity(db_path) != corpus_identity:
            return _hold("LEXICAL_CORPUS_CHANGED_DURING_ANALYSIS")

        result = {

            "source_text":
                text,

            "source_sha256":
                frame["source_sha256"],

            "language":
                language,

            "frame_sha256":
                frame_record["frame_sha256"],

            "frame_context_sha256":
                frame_context["context_sha256"],

            "lexical_corpus_sha256":
                corpus_sha256,

            "lexical_units":
                units,

            "lexical_reading_count":
                reading_count,
        }

        return {

            "status":
                "NATIVE_RESPONSE_MORPHOLOGY_AVAILABLE",

            "body":
                result,

            "morphology_sha256":
                _digest(result),

            "native_lexical_analyzer_invoked":
                True,

            "corpus_content_hash_observed":
                True,

            "historical_corpus_identity_certified":
                False,

            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 5. SOURCE-BOUND SUBJECT READINGS
# ==================================================

def resolve_subject_readings(
    subject,
    predicate_span,
    lexical_units,
    source_text,
):

    if not isinstance(subject, str) or not subject:
        return []

    normalized = _norm(subject)

    # Locate an exact subject occurrence.
    # Do not derive agreement from a guessed referent.

    occurrences = []

    for start in range(len(source_text)):

        end = start + len(subject)

        if _norm(source_text[start:end]) == normalized:

            before = (
                source_text[start - 1]
                if start > 0
                else " "
            )

            after = (
                source_text[end]
                if end < len(source_text)
                else " "
            )

            if before.isalnum() or after.isalnum():
                continue

            if end <= predicate_span[0]:

                occurrences.append((start, end))

    if len(occurrences) != 1:
        return []

    start, end = occurrences[0]

    contained = [

        unit

        for unit in lexical_units

        if start <= unit["span"][0]

        and unit["span"][1] <= end
    ]

    # First bounded construction:
    # pronouns and single lexical heads.
    #
    # Multihead noun phrase resolution remains a
    # separate native X49/X50 composition concern.

    if len(contained) != 1:
        return []

    results = []

    for reading in contained[0]["analyses"]:

        pos = _norm(reading.get("pos"))

        if pos not in {
            "noun",
            "proper_noun",
            "propernoun",
            "pronoun",
        }:
            continue

        person = str(
            reading.get("person", "")
        )

        number = _norm(
            reading.get("number")
        )

        gender = _norm(
            reading.get("gender")
        )

        if pos in {
            "noun",
            "proper_noun",
            "propernoun",
        }:

            if person not in {"", "3"}:
                continue

            person = "3"

        if person not in {"1", "2", "3"}:
            continue

        if number not in {"sg", "pl"}:
            continue

        results.append({

            "person":
                person,

            "number":
                number,

            "gender":
                gender or None,

            "subject_span":
                [start, end],

            "source_reading":
                deepcopy(reading),

            "source_reading_sha256":
                _digest(reading),
        })

    return results


# ==================================================
# 6. SOURCE-BOUND PREDICATE READINGS
# ==================================================

def resolve_predicate_readings(predicate_unit, lexical_units):
    span = predicate_unit['span']
    lemma = _norm(predicate_unit['lemma'])
    if not lemma:
        return []
    results = []
    for unit in lexical_units:
        if tuple(unit['span']) != tuple(span):
            continue
        for reading in unit['analyses']:
            if _norm(reading.get('pos')) != 'verb':
                continue
            if _norm(reading.get('lemma')) != lemma:
                continue
            mood = _norm(reading.get('mood'))
            tense = _norm(reading.get('tense'))
            person = str(reading.get('person', ''))
            number = _norm(reading.get('number'))
            if mood not in {'indicative', 'conditional', 'subjunctive'}:
                continue
            if tense not in {'present', 'past', 'simple_past', 'future', 'imperfect'}:
                continue
            if person not in {'', '1', '2', '3'}:
                continue
            if number not in {'', 'sg', 'pl'}:
                continue
            results.append({'lemma': lemma, 'mood': mood, 'tense': tense, 'person': person or None, 'number': number or None, 'source_reading': deepcopy(reading), 'source_reading_sha256': _digest(reading)})
    return results


# ==================================================
# 7. AGREEMENT INTERSECTION
# ==================================================

def intersect_morphological_readings(
    subject_readings,
    predicate_readings,
):

    if (
        len(subject_readings)
        * len(predicate_readings)
        > MAX_READINGS
    ):
        return _hold("MORPHOLOGICAL_PRODUCT_BUDGET")

    combinations = {}

    for subject, predicate in product(

        subject_readings,

        predicate_readings,
    ):

        if predicate["person"] not in {
            None,
            subject["person"],
        }:
            continue

        if predicate["number"] not in {
            None,
            subject["number"],
        }:
            continue

        # No default masculine agreement is promoted
        # to a source-derived grammatical feature.

        gender = subject["gender"]

        if gender not in {"masc", "fem"}:
            continue

        feature = {

            "mood":
                predicate["mood"],

            "tense":
                predicate["tense"],

            "aspect":
                "simple",

            "person":
                subject["person"],

            "number":
                subject["number"],

            "gender":
                gender,

            "is_pronominal":
                False,
        }

        key = _digest(feature)

        entry = combinations.setdefault(

            key,

            {

                "features":
                    feature,

                "evidence_pairs":
                    [],
            },
        )

        entry["evidence_pairs"].append({

            "subject_reading_sha256":
                subject["source_reading_sha256"],

            "predicate_reading_sha256":
                predicate["source_reading_sha256"],
        })

    alternatives = list(
        combinations.values()
    )

    return {

        "status": (

            "UNIQUE_MORPHOLOGICAL_FEATURE_CONVERGENCE"

            if len(alternatives) == 1

            else "MULTI"

            if alternatives

            else "HOLD"
        ),

        "alternatives":
            alternatives,

        "alternative_count":
            len(alternatives),

        "subject_reading_count":
            len(subject_readings),

        "predicate_reading_count":
            len(predicate_readings),

        "arbitrary_first_reading_selection":
            False,

        **_boundary(),
    }


# ==================================================
# 8. RESOLVE FRAME MORPHOLOGICAL FEATURES
# ==================================================

def resolve_native_frame_morphology(
    frame_context,
    morphology,
):

    try:

        if morphology.get("status") != (
            "NATIVE_RESPONSE_MORPHOLOGY_AVAILABLE"
        ):
            return _hold("NATIVE_MORPHOLOGY_REQUIRED")

        body = morphology["body"]

        if _digest(body) != morphology["morphology_sha256"]:
            return _hold("MORPHOLOGY_HASH_INVALID")

        if frame_context.get("status") != (
            "NATIVE_FRAME_RESPONSE_CONTEXT_AVAILABLE"
        ):
            return _hold("FRAME_CONTEXT_REQUIRED")

        frame_body = frame_context["body"]

        if _digest(frame_body) != frame_context[
            "context_sha256"
        ]:
            return _hold("FRAME_CONTEXT_HASH_INVALID")

        if body["frame_context_sha256"] != (
            frame_context["context_sha256"]
        ):
            return _hold("MORPHOLOGY_FRAME_BINDING_DIVERGENCE")

        frame = frame_body["native_frame"]["frame"]

        projected = frame_body["native_relations"]

        if projected.get("status") != (
            "NATIVE_FRAME_RELATIONS_AVAILABLE"
        ):
            return _hold("NATIVE_RELATIONS_UNAVAILABLE")

        units = {
            row["id"]: row
            for row in frame["predicate_units"]
        }

        candidates = projected["relation_candidates"]

        if len(candidates) > MAX_UNITS:
            return _hold("NATIVE_UNIT_BUDGET")

        features = {}
        observations = []
        unresolved = []

        for relation in candidates:

            identifier = relation["unit_id"]

            unit = units[identifier]

            if _digest(unit) != relation["source_unit_sha256"]:
                return _hold("PREDICATE_UNIT_HASH_INVALID")

            if unit.get("verb_form") != "FINITE":

                unresolved.append({

                    "unit_id": identifier,

                    "reason": "NONFINITE_PREDICATE",
                })

                continue

            lemma = _norm(
                unit.get("lemma")
            )

            if (
                lemma.startswith("se ")

                or lemma.startswith("s'")

                or lemma.startswith("s’")
            ):

                unresolved.append({

                    "unit_id": identifier,

                    "reason":
                        "PRONOMINAL_COMPOSITION_REQUIRED",
                })

                continue

            # This bounded route is for simple
            # positive predicates with no extra operators.

            if unit.get("polarity") != "positive":

                unresolved.append({

                    "unit_id": identifier,

                    "reason":
                        "NEGATION_SCOPE_REALIZATION_REQUIRED",
                })

                continue

            if any(

                unit.get(key) is not None

                for key in (

                    "modality",

                    "restriction",

                    "subject_ref",

                    "embedded_under",
                )
            ):

                unresolved.append({

                    "unit_id": identifier,

                    "reason":
                        "COMPLEX_PREDICATE_REALIZATION_REQUIRED",
                })

                continue

            subject = resolve_subject_readings(

                unit.get("subject"),

                unit["span"],

                body["lexical_units"],

                body["source_text"],
            )

            predicate = resolve_predicate_readings(

                unit,

                body["lexical_units"],
            )

            convergence = intersect_morphological_readings(

                subject,

                predicate,
            )

            observations.append({

                "unit_id":
                    identifier,

                "subject_readings":
                    subject,

                "predicate_readings":
                    predicate,

                "convergence":
                    convergence,
            })

            if convergence.get("status") != (
                "UNIQUE_MORPHOLOGICAL_FEATURE_CONVERGENCE"
            ):

                unresolved.append({

                    "unit_id":
                        identifier,

                    "reason":
                        convergence.get("status"),
                })

                continue

            features[identifier] = (

                convergence["alternatives"][0]["features"]
            )

        result = {

            "frame_context_sha256":
                frame_context["context_sha256"],

            "morphology_sha256":
                morphology["morphology_sha256"],

            "grammatical_features":
                features,

            "morphological_observations":
                observations,

            "unresolved_units":
                unresolved,

            "grammatical_feature_origin":
                "NATIVE_LEXICAL_READING_INTERSECTION",

            "compound_tense_resolution":
                "NOT_IN_THIS_ROUTE",

            "simple_aspect_assumption":
                True,

            "semantic_truth_certified":
                False,
        }

        return {

            "status": (

                "NATIVE_FRAME_MORPHOLOGY_RESOLVED"

                if features and not unresolved

                else "HOLD"
            ),

            "body":
                result,

            "resolution_sha256":
                _digest(result),

            "resolved_unit_count":
                len(features),

            "unresolved_unit_count":
                len(unresolved),

            "arbitrary_reading_selection":
                False,

            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 9. BUILD AUTOMATIC SIMPLE RELATION PLAN
# ==================================================

def build_morphologically_resolved_plan(
    frame_context,
):

    morphology = analyze_native_response_morphology(
        frame_context
    )

    if morphology.get("status") != (
        "NATIVE_RESPONSE_MORPHOLOGY_AVAILABLE"
    ):
        return morphology

    resolution = resolve_native_frame_morphology(

        frame_context,

        morphology,
    )

    if resolution.get("status") != (
        "NATIVE_FRAME_MORPHOLOGY_RESOLVED"
    ):

        return _hold(

            "NATIVE_MORPHOLOGICAL_CONVERGENCE_UNAVAILABLE",

            morphology=morphology,

            resolution=resolution,
        )

    plan = build_frame_reformulation_plan(

        frame_context,

        resolution["body"]["grammatical_features"],
    )

    return {

        "status": (

            "MORPHOLOGICALLY_RESOLVED_PLAN_AVAILABLE"

            if plan.get("status") == (
                "NATIVE_FRAME_REFORMULATION_PLAN_AVAILABLE"
            )

            else "HOLD"
        ),

        "frame_context_sha256":
            frame_context["context_sha256"],

        "morphology":
            morphology,

        "resolution":
            resolution,

        "reformulation_plan":
            plan,

        "native_morphology_invoked":
            True,

        "native_realizer_invoked":
            False,

        **_boundary(),
    }


# ==================================================
# 10. INVOKE ORIGINAL NATIVE REALIZER
# ==================================================

def realize_native_semantic_plan(
    response_context,
    semantic_plan,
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

        body = prepared["body"]

        if _digest(body) != prepared["inputs_sha256"]:
            return _hold("REALIZATION_INPUT_HASH_INVALID")

        inputs = body["realization_inputs"]

        if not 1 <= len(inputs) <= MAX_REALIZATIONS:
            return _hold("REALIZATION_COUNT_BUDGET")

        realizer = resolve_realization_producer(

            "native_realization.py",

            "realize_semantic_relation",
        )

        results = []

        for item in inputs:

            arguments = deepcopy(
                item["arguments"]
            )

            inspect.signature(realizer).bind(
                **arguments
            )

            output = realizer(**arguments)

            if not isinstance(output, dict):
                return _hold("NATIVE_REALIZER_SCHEMA_INVALID")

            text = output.get("text")

            limitations = output.get(
                "has_linguistic_limitations"
            )

            if not isinstance(text, str) or not text.strip():

                return _hold(

                    "NATIVE_REALIZER_EMPTY_OUTPUT",

                    native_output=output,
                )

            if limitations is not False:

                return _hold(

                    "NATIVE_REALIZER_LIMITATION",

                    proposition_id=item["proposition_id"],

                    native_output=output,
                )

            results.append({

                "proposition_id":
                    item["proposition_id"],

                "native_realization":
                    output,

                "native_realization_sha256":
                    _digest(output),

                "realized_text":
                    text,

                "epistemic_mode":
                    item["epistemic_mode"],

                "epistemic_qualification_required":
                    True,

                "unqualified_assertion_allowed":
                    False,

                "evidence_refs":
                    item["evidence_refs"],
            })

        result = {

            "semantic_plan_sha256":
                semantic_plan["plan_sha256"],

            "response_context_sha256":
                response_context["context_sha256"],

            "realizations":
                results,
        }

        return {

            "status":
                "NATIVE_RELATION_REALIZATIONS_AVAILABLE",

            "body":
                result,

            "realization_sha256":
                _digest(result),

            "native_realizer_invoked":
                True,

            "native_sentence_count":
                len(results),

            "epistemic_surface_qualification_complete":
                False,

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
# 11. AUTOMATIC NATIVE SIMPLE REALIZATION
# ==================================================

def realize_native_frame_response(
    frame_context,
):

    try:

        planned = build_morphologically_resolved_plan(
            frame_context
        )

        if planned.get("status") != (
            "MORPHOLOGICALLY_RESOLVED_PLAN_AVAILABLE"
        ):
            return planned

        reformulation = planned["reformulation_plan"]

        realized = realize_native_semantic_plan(

            reformulation["response_context"],

            reformulation["semantic_plan"],
        )

        return {

            "status": (

                "NATIVE_SIMPLE_REALIZATION_CANDIDATE_AVAILABLE"

                if realized.get("status") == (
                    "NATIVE_RELATION_REALIZATIONS_AVAILABLE"
                )

                else "HOLD"
            ),

            "morphological_plan":
                planned,

            "native_realization":
                realized,

            "automatic_morphological_resolution":
                True,

            "native_realizer_invoked":
                realized.get(
                    "native_realizer_invoked",
                    False,
                ),

            "response_is_user_attributed_reformulation":
                True,

            "user_requested_reformulation_confirmed":
                False,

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
