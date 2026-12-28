
from ... import construction

from .native_realization import (
    realize_semantic_relation,
)

from .native_clause_realization import (
    realize_clause_tree,
)

from .native_lexical_text import (
    analyze_lexical_text,
)


def _language(language):

    if language not in {"fr", "en"}:
        raise ValueError("X60_LANGUAGE_UNSUPPORTED")

    return language


def _text(value, label, maximum=65536):

    if not isinstance(value, str):
        raise TypeError(label + "_TEXT_REQUIRED")

    if len(value) > maximum:
        raise ValueError(label + "_TEXT_LIMIT")

    return value


def _envelope(operation, payload):

    return construction._envelope(
        operation,
        {
            **payload,
            "global_certification": "HOLD",
            "world_fact_established": False,
            "method_promoted": False,
            "parser_mutation": False,
        }
    )


def x60_realize_relation(
    subject,
    verb_lemma,
    obj="",
    mood="indicative",
    tense="present",
    aspect="simple",
    is_pronominal=False,
    polarity="affirmative",
    person="3",
    number="sg",
    gender="masc",
    language="fr",
):

    _language(language)

    _text(subject, "SUBJECT", 8192)
    _text(verb_lemma, "VERB_LEMMA", 256)
    _text(obj, "OBJECT", 8192)

    if not verb_lemma.strip():
        raise ValueError("X60_VERB_LEMMA_EMPTY")

    if type(is_pronominal) is not bool:
        raise TypeError("X60_PRONOMINAL_FLAG_INVALID")

    if person not in {"1", "2", "3"}:
        raise ValueError("X60_PERSON_UNSUPPORTED")

    if number not in {"sg", "pl"}:
        raise ValueError("X60_NUMBER_UNSUPPORTED")

    for label, value in {
        "MOOD": mood,
        "TENSE": tense,
        "ASPECT": aspect,
        "POLARITY": polarity,
        "GENDER": gender,
    }.items():

        _text(value, label, 64)

    result = realize_semantic_relation(
        subject=subject,
        verb_lemma=verb_lemma,
        obj=obj,
        mood=mood,
        tense=tense,
        aspect=aspect,
        is_pronominal=is_pronominal,
        polarity=polarity,
        person=person,
        number=number,
        gender=gender,
        lang=language,
    )

    return _envelope(
        "X60_REALIZE_RELATION",
        {
            "realization": result,
            "input_provenance": "CALLER_SUPPLIED",
            "linguistic_limitations": result.get(
                "has_linguistic_limitations", True
            ),
            "limitation_reason": result.get(
                "limitation_reason"
            ),
        }
    )


def _validate_tree(tree):

    stack = [(tree, 0)]
    count = 0

    while stack:

        node, depth = stack.pop()

        count += 1

        if count > 4096 or depth > 32:
            raise ValueError("X60_TREE_LIMIT")

        if isinstance(node, dict):

            for child in node.values():

                if isinstance(child, (dict, list)):
                    stack.append((child, depth + 1))

        elif isinstance(node, list):

            for child in node:
                stack.append((child, depth + 1))

    if not isinstance(tree, dict):
        raise TypeError("X60_CLAUSE_TREE_REQUIRED")


def x60_realize_clause_tree(tree, language):

    _language(language)
    _validate_tree(tree)

    result = realize_clause_tree(
        tree,
        language=language,
    )

    return _envelope(
        "X60_REALIZE_CLAUSE_TREE",
        {
            "realization": result,
            "tree_provenance": "CALLER_SUPPLIED",
            "full_semantic_equivalence_verified": False,
        }
    )


def x60_analyze_lexical_text(
    text,
    language,
    include_senses=True,
):

    _language(language)
    _text(text, "SOURCE")

    if type(include_senses) is not bool:
        raise TypeError("X60_SENSE_FLAG_INVALID")

    units = analyze_lexical_text(
        text,
        language=language,
        include_senses=include_senses,
    )

    unknown = []

    for unit in units:

        start, end = unit["span"]

        if not 0 <= start < end <= len(text):
            raise ValueError("X60_SOURCE_SPAN_INVALID")

        if text[start:end] != unit["surface"]:
            raise ValueError("X60_SOURCE_SPAN_DIVERGENCE")

        if not unit["analyses"]:

            unknown.append({
                "surface": unit["surface"],
                "span": unit["span"],
                "reason": "CORPUS_FORM_UNATTESTED",
            })

    return _envelope(
        "X60_ANALYZE_LEXICAL_TEXT",
        {
            "language": language,
            "text": text,
            "units": units,
            "unit_count": len(units),
            "unattested_units": unknown,
            "lexical_coverage_complete": not unknown,
            "include_senses": include_senses,
            "sense_selected": None,
            "source_spans_preserved": True,
            "lexical_entry_is_world_fact": False,
        }
    )
