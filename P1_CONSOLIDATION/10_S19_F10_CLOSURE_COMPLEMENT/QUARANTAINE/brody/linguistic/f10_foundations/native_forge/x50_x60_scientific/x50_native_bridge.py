
from .. import construction
from .. import x36_cross_scorer

from ..x46_x48_scientific.x48_relation_candidates import (
    predicate_anchor_candidates,
)

from ..x49_morphology.morph_constraint_engine import (
    compose_constraints,
    rules_for,
)

from .x50_convergence import (
    finite_subject_anchor,
    finite_agreement_candidates,
    couple_nominal_subject,
    nominal_context,
    analyze_surface,
)


def _span(value, allow_none=False):

    if value is None and allow_none:
        return None

    if (
        not isinstance(value, (list, tuple))
        or len(value) != 2
        or any(type(v) is not int for v in value)
        or not 0 <= value[0] < value[1] <= 65536
    ):
        raise ValueError("X50_INVALID_SPAN")

    return tuple(value)


def _envelope(operation, payload):

    return construction._envelope(
        operation,
        {
            **payload,
            "selected": None,
            "global_certification": "HOLD",
            "x48_status_modified": False,
            "parser_mutation": False,
        }
    )


def x50_finite_subject_anchor(
    analysis,
    np_span,
    predicate_span,
):

    if not isinstance(analysis, dict):
        raise TypeError("X50_ANALYSIS_REQUIRED")

    anchor, reason = finite_subject_anchor(
        analysis,
        _span(np_span, allow_none=True),
        _span(predicate_span, allow_none=True),
        predicate_anchor_candidates,
        x36_cross_scorer._predicate_head,
    )

    return _envelope(
        "X50_FINITE_SUBJECT_ANCHOR",
        {
            "finite_span":
                list(anchor) if anchor else None,
            "reason": reason,
            "analysis_provenance": "CALLER_SUPPLIED",
        }
    )


def x50_nominal_context(language, slots):

    if language != "fr":
        raise ValueError("X50_CONTEXT_FR_ONLY")

    if (
        not isinstance(slots, dict)
        or not slots.get("noun")
    ):
        raise ValueError("X50_NOMINAL_SLOTS_REQUIRED")

    derived, reason = nominal_context(slots)

    return _envelope(
        "X50_NOMINAL_CONTEXT",
        {
            "contextual_gender_evidence": derived,
            "reason": reason,
            "lexical_gender_mutated": False,
            "lexical_evidence_verified": False,
        }
    )


def x50_joint_morphology(
    language,
    source_text,
    analysis,
    np_span,
    predicate_span,
    nominal_slots,
    expected=None,
):

    if language not in {"fr", "en"}:
        raise ValueError("X50_LANGUAGE_UNSUPPORTED")

    if (
        not isinstance(source_text, str)
        or len(source_text) > 65536
    ):
        raise ValueError("X50_SOURCE_INVALID")

    if not isinstance(analysis, dict):
        raise TypeError("X50_ANALYSIS_REQUIRED")

    if (
        not isinstance(nominal_slots, dict)
        or not nominal_slots.get("noun")
    ):
        raise ValueError("X50_NOMINAL_SLOTS_REQUIRED")

    np = _span(np_span)
    predicate = _span(predicate_span)

    if max(np[1], predicate[1]) > len(source_text):
        raise ValueError("X50_SPAN_OUTSIDE_SOURCE")

    if expected is None:
        expected = {}

    if not isinstance(expected, dict):
        raise TypeError("X50_EXPECTED_INVALID")

    nominal = compose_constraints(
        nominal_slots,
        rules_for(language, nominal_slots),
        expected=expected,
        candidate_budget=512,
    )

    finite, anchor_reason = finite_subject_anchor(
        analysis,
        np,
        predicate,
        predicate_anchor_candidates,
        x36_cross_scorer._predicate_head,
    )

    if finite is None:

        return _envelope(
            "X50_JOINT_MORPHOLOGY",
            {
                "nominal": nominal,
                "joint": {
                    "status": "HOLD",
                    "configurations": [],
                },
                "anchor_reason": anchor_reason,
            }
        )

    if not 0 <= finite[0] < finite[1] <= len(source_text):
        raise ValueError("X50_FINITE_SPAN_OUTSIDE_SOURCE")

    from ..x49_morphology.source_bound_morphology import (
        _lexical_context,
    )

    with _lexical_context() as lexical:

        verbs, verb_evidence = lexical["make_candidates"](
            "verb",
            finite,
            source_text,
            language,
            analysis.get("tokens", []),
        )

    verbs = finite_agreement_candidates(
        language,
        finite,
        source_text[finite[0]:finite[1]],
        verbs,
    )

    subjects = []

    for noun in nominal_slots["noun"]:

        cid = noun["candidate_id"]

        subjects.append({
            **noun,
            "candidate_id": "subject:" + cid,
            "noun_candidate_id": cid,
            "role": "subject",
            "person": noun.get("person") or "3",
        })

    slots = {
        "subject": subjects,
        "verb": verbs,
    }

    subject_expected = {
        "person": "3",
    }

    number = expected.get("noun", {}).get("number")

    if number:
        subject_expected["number"] = number

    subject_result = compose_constraints(
        slots,
        rules_for(language, slots),
        expected={
            "subject": subject_expected
        },
        candidate_budget=512,
    )

    joint = couple_nominal_subject(
        nominal,
        subjects,
        subject_result,
    )

    contextual = []
    contextual_reason = "NOT_APPLICABLE"

    if language == "fr":

        contextual, contextual_reason = nominal_context(
            nominal_slots
        )

    return _envelope(
        "X50_JOINT_MORPHOLOGY",
        {
            "nominal": nominal,
            "finite_span": list(finite),
            "anchor_reason": anchor_reason,
            "finite_surface":
                source_text[finite[0]:finite[1]],
            "verb_candidates": verbs,
            "verb_evidence": verb_evidence,
            "subject_candidates": subjects,
            "subject_verb": subject_result,
            "joint": joint,
            "contextual_gender_evidence": contextual,
            "contextual_gender_reason": contextual_reason,
            "nominal_identity_preserved": True,
            "lexical_gender_mutated": False,
            "nominal_candidate_provenance":
                "CALLER_SUPPLIED",
            "analysis_provenance":
                "CALLER_SUPPLIED",
        }
    )


def x50_copular_surface(text, feature, language):

    if language not in {"fr", "en"}:
        raise ValueError("X50_LANGUAGE_UNSUPPORTED")

    if not isinstance(text, str):
        raise TypeError("X50_TEXT_REQUIRED")

    if not isinstance(feature, dict):
        raise TypeError("X50_FEATURE_REQUIRED")

    for key in ("finite_auxiliary_span", "head_span"):

        sp = _span(feature[key])

        if sp[1] > len(text):
            raise ValueError("X50_SPAN_OUTSIDE_SOURCE")

    aspect = analyze_surface(
        text, feature, language
    )

    return _envelope(
        "X50_COPULAR_SURFACE",
        {
            "observed_aspect": aspect,
            "requested_aspect":
                feature.get("requested_aspect"),
            "source_text": text,
            "feature_provenance": "CALLER_SUPPLIED",
        }
    )
