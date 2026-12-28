
from pathlib import Path
from copy import deepcopy
from functools import lru_cache

import hashlib
import sqlite3
import json

from .. import construction

from .x62_reference import (
    clause_bounds,
    role_reference,
    generation_reference,
)

from .x62_projection import projected

from .x62_lexical_reference import (
    written_words,
    english_reference,
    canonical,
)


CORPUS_SHA256 = (
    "a9583d24334169b518521394efb72f1524267b5b4a79c17fb27ce67cd38e04dd"
)

FORM_COLUMNS = (
    "surface_form",
    "lemma",
    "lang",
    "pos",
    "mood",
    "tense",
    "person",
    "number",
    "gender",
    "morpho_tag",
    "source_id",
)


def _envelope(operation, payload):

    return construction._envelope(
        operation,
        {
            **payload,
            "global_certification": "HOLD",
            "method_promoted": False,
            "candidate_selection": None,
            "memory_write": False,
            "execution_authorized": False,
        }
    )


def _language(language):

    if language not in {"fr", "en"}:
        raise ValueError("LANGUAGE_UNSUPPORTED")


def _text(text):

    if (
        not isinstance(text, str)
        or not 1 <= len(text) <= 65536
    ):
        raise ValueError("SOURCE_TEXT_INVALID")


def _tree(text, tree):

    _text(text)

    if not isinstance(tree, dict):
        raise TypeError("TREE_REQUIRED")

    _language(tree.get("lang"))

    if tree.get("type") not in {
        "SIMPLE",
        "COORD",
        "SUBORD",
    }:
        raise ValueError("TREE_SHAPE_UNSUPPORTED")

    clauses = tree.get("clauses")

    expected = (
        1 if tree["type"] == "SIMPLE"
        else 2
    )

    if (
        not isinstance(clauses, list)
        or len(clauses) != expected
    ):
        raise ValueError("CLAUSE_COUNT_INVALID")

    if tree["type"] != "SIMPLE":

        if tree.get("connector") not in {
            "AND", "BUT", "WHEN"
        }:
            raise ValueError("CONNECTOR_UNSUPPORTED")

    bounds = clause_bounds(text, tree)

    if len(bounds) != expected:
        raise ValueError("CLAUSE_BOUND_COUNT_INVALID")

    previous_end = -1

    for start, end in bounds:

        if not 0 <= start < end <= len(text):
            raise ValueError("CLAUSE_BOUND_INVALID")

        if start < previous_end:
            raise ValueError("CLAUSE_BOUND_OVERLAP")

        previous_end = end

    return bounds


def _features(text, tree, features):

    bounds = _tree(text, tree)

    if (
        not isinstance(features, list)
        or len(features) != len(bounds)
    ):
        raise ValueError("FEATURE_COUNT_INVALID")

    for feature, bound in zip(
        features,
        bounds,
    ):

        if not isinstance(feature, dict):
            raise TypeError("FEATURE_INVALID")

        for key in ("subject_span", "head_span"):

            span = feature.get(key)

            if (
                not isinstance(span, (list, tuple))
                or len(span) != 2
                or any(type(v) is not int for v in span)
                or not bound[0] <= span[0] < span[1] <= bound[1]
            ):

                raise ValueError(
                    "FEATURE_SPAN_INVALID:" + key
                )

        a, b = feature["subject_span"]

        if (
            text[a:b].casefold()
            != feature["subject_text"].casefold()
        ):

            raise ValueError(
                "SUBJECT_SOURCE_DIVERGENCE"
            )

    return bounds


def _parse(text, language):

    from brody.linguistic.french_grammar import (
        parse_utterance,
    )

    frame = parse_utterance(
        text,
        language=language,
    )

    analysis = frame.structural_analysis

    if not isinstance(analysis, dict):

        raise TypeError(
            "STRUCTURAL_ANALYSIS_INVALID"
        )

    return analysis


def x62_independent_clause_bounds(
    text,
    tree,
):

    bounds = _tree(text, tree)

    return _envelope(
        "X62_INDEPENDENT_CLAUSE_BOUNDS",
        {
            "source_text": text,
            "bounds": [
                list(span) for span in bounds
            ],
            "clauses": [
                text[start:end]
                for start, end in bounds
            ],
            "independent_of_parser": True,
            "tree_provenance": "CALLER_SUPPLIED",
        }
    )


def x62_independent_role_reference(
    text,
    tree,
    features,
):

    tree = deepcopy(tree)
    features = deepcopy(features)

    bounds = _features(
        text, tree, features
    )

    references = role_reference(
        text,
        tree,
        features,
        bounds,
    )

    return _envelope(
        "X62_INDEPENDENT_ROLE_REFERENCE",
        {
            "source_text": text,
            "language": tree["lang"],
            "references": references,
            "reference_count": len(references),
            "reference_sha256":
                construction._digest(references),
            "oracle_before_parser": True,
            "tree_provenance":
                "CALLER_SUPPLIED",
            "historical_contract_scope":
                "BOUNDED_ACTIVE_WRITTEN_CLAUSES",
        }
    )


def x62_relational_projection_evaluate(
    text,
    tree,
    features,
    family,
):

    if family not in {
        "noun_groups",
        "objects_recipients",
    }:

        raise ValueError(
            "RELATIONAL_FAMILY_UNSUPPORTED"
        )

    bounds = _features(
        text, tree, features
    )

    all_references = role_reference(
        text,
        deepcopy(tree),
        deepcopy(features),
        bounds,
    )

    if family == "noun_groups":

        reference = {
            "nominals": all_references
        }

    else:

        reference = {
            "roles": [
                item
                for item in all_references
                if item["role"] == "DIRECT_OBJECT"
            ]
        }

    digest = construction._digest(
        reference
    )

    # Do not score structures outside the
    # historical independent oracle's scope.

    expected_count = len(
        next(iter(reference.values()))
    )

    if expected_count == 0:

        return _envelope(
            "X62_RELATIONAL_PROJECTION_EVALUATE",
            {
                "family": family,
                "reference": reference,
                "reference_sha256": digest,
                "status": "HOLD",
                "reason":
                    "NO_INDEPENDENT_RELATIONAL_REFERENCE",
            }
        )

    analysis = _parse(
        text,
        tree["lang"],
    )

    errors, witnessed = projected(
        analysis,
        text,
        reference,
    )

    if construction._digest(reference) != digest:

        raise ValueError(
            "INDEPENDENT_REFERENCE_MUTATED"
        )

    status = (
        "PASS" if not errors
        else "PARTIAL" if witnessed
        else "FAIL"
    )

    return _envelope(
        "X62_RELATIONAL_PROJECTION_EVALUATE",
        {
            "family": family,
            "reference": reference,
            "reference_sha256": digest,
            "errors": errors,
            "witnessed": witnessed,
            "expected_count": expected_count,
            "status": status,
            "oracle_before_parser": True,
            "complete_family_certification": "HOLD",
        }
    )


def x62_independent_generation_reference(
    text,
    tree,
    features,
):

    _features(
        text, tree, features
    )

    reference = generation_reference(
        text,
        deepcopy(tree),
        deepcopy(features),
    )

    return _envelope(
        "X62_INDEPENDENT_GENERATION_REFERENCE",
        {
            "language": tree["lang"],
            "reference": reference,
            "reference_sha256":
                construction._digest(reference),
            "independent_of_native_realizer": True,
            "generation_execution": False,
            "reference_scope":
                "HISTORICAL_BOUNDED_PARADIGMS",
        }
    )


def _corpus_path():

    root = Path(__file__).resolve()

    for parent in root.parents:

        path = (
            parent
            / "data/linguistic_corpus/lexicon.db"
        )

        if path.is_file():
            return path.resolve()

    raise FileNotFoundError(
        "NATIVE_LEXICAL_CORPUS_MISSING"
    )


def _file_sha(path):

    h = hashlib.sha256()

    with path.open("rb") as stream:

        while True:

            block = stream.read(1024 * 1024)

            if not block:
                break

            h.update(block)

    return h.hexdigest()


def independent_lexical_units(
    text,
    language,
    include_senses,
):

    path = _corpus_path()

    if _file_sha(path) != CORPUS_SHA256:

        raise ValueError(
            "HISTORICAL_CORPUS_HASH_DIVERGENCE"
        )

    connection = sqlite3.connect(
        path.as_uri() + "?mode=ro&immutable=1",
        uri=True,
    )

    try:

        connection.row_factory = sqlite3.Row

        @lru_cache(maxsize=4096)
        def forms(surface, lang):

            exact = list(
                connection.execute(
                    "SELECT * FROM inflections "
                    "WHERE lang=? AND surface_form=?",
                    (lang, surface),
                )
            )

            if (
                not exact
                and surface != surface.lower()
            ):

                return forms(
                    surface.lower(),
                    lang,
                )

            return [
                dict(zip(FORM_COLUMNS, values))
                for values in sorted({
                    tuple(row[k] or "" for k in FORM_COLUMNS)
                    for row in exact
                })
            ]

        @lru_cache(maxsize=4096)
        def senses(lemma, lang):

            result = []

            for row in connection.execute(
                "SELECT * FROM senses "
                "WHERE lemma=? AND lang=?",
                (lemma, lang),
            ):

                item = {
                    key: row[key] or ""
                    for key in (
                        "lemma",
                        "lang",
                        "pos",
                        "sense_id",
                        "definition",
                        "source_id",
                    )
                }

                item.update({
                    key: json.loads(
                        row[key] or "[]"
                    )
                    for key in (
                        "synonyms", "antonyms"
                    )
                })

                result.append(item)

            return result

        units = []

        for surface, span in written_words(
            text,
            language,
        ):

            analyses = forms(
                surface.replace("?", "'")
                if language == "fr"
                else surface,
                language,
            )

            if not analyses and language == "en":

                analyses = english_reference(
                    surface.lower()
                )

            unit = {
                "surface": surface,
                "span": span,
                "analyses": deepcopy(analyses),
            }

            if include_senses:

                unit["senses"] = [
                    deepcopy(sense)
                    for lemma in sorted({
                        a["lemma"]
                        for a in analyses
                    })
                    for sense in senses(
                        lemma, language
                    )
                ]

            units.append(unit)

        return units

    finally:

        connection.close()


def x62_lexical_reference_evaluate(
    text,
    language,
    include_senses=True,
):

    _text(text)
    _language(language)

    if type(include_senses) is not bool:

        raise TypeError(
            "INCLUDE_SENSES_INVALID"
        )

    expected_units = independent_lexical_units(
        text,
        language,
        include_senses,
    )

    if not expected_units:

        return _envelope(
            "X62_LEXICAL_REFERENCE_EVALUATE",
            {
                "status": "HOLD",
                "reason": "NO_WRITTEN_LEXICAL_UNITS",
            }
        )

    digest = construction._digest(
        expected_units
    )

    from ..x50_x60_scientific.x60_native.native_lexical_text import (
        analyze_lexical_text,
    )

    observed_units = analyze_lexical_text(
        text,
        language=language,
        include_senses=include_senses,
    )

    expected = list(map(
        canonical, expected_units
    ))

    observed = list(map(
        canonical, observed_units
    ))

    missing = sorted({
        item["surface"]
        for item in expected_units
        if not item["analyses"]
    })

    matches = sum(
        a == b
        for a, b in zip(expected, observed)
    )

    status = (
        ("HOLD" if missing else "PASS")
        if expected == observed
        else "PARTIAL" if matches
        else "FAIL"
    )

    if construction._digest(
        expected_units
    ) != digest:

        raise ValueError(
            "LEXICAL_REFERENCE_MUTATED"
        )

    return _envelope(
        "X62_LEXICAL_REFERENCE_EVALUATE",
        {
            "status": status,
            "language": language,
            "expected_units": expected_units,
            "observed_units": observed_units,
            "expected_count": len(expected),
            "observed_count": len(observed),
            "matching_units": matches,
            "unattested_forms": missing,
            "independent_reference_sha256": digest,
            "corpus_sha256": CORPUS_SHA256,
            "oracle_before_producer": True,
            "corpus_mutation": False,
            "sense_selection": None,
        }
    )
