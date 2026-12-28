
from .. import construction

from .morph_constraint_engine import (
    norm_feature,
    rules_for,
    compose_constraints,
)


def _validate_slots(language, slots):

    if language not in {"fr", "en"}:
        raise ValueError("X49_LANGUAGE_UNSUPPORTED")

    if not isinstance(slots, dict):
        raise TypeError("X49_SLOTS_REQUIRED")

    if not 1 <= len(slots) <= 64:
        raise ValueError("X49_SLOT_COUNT_INVALID")

    for role, candidates in slots.items():

        if not isinstance(role, str):
            raise TypeError("X49_ROLE_INVALID")

        if role not in {
            "noun", "determiner", "subject", "verb"
        } and not role.startswith("adjective"):
            raise ValueError("X49_ROLE_UNSUPPORTED")

        if not isinstance(candidates, list):
            raise TypeError("X49_CANDIDATES_REQUIRED")

        if len(candidates) > 256:
            raise ValueError("X49_SLOT_CANDIDATE_LIMIT")

        seen = set()

        for candidate in candidates:

            if not isinstance(candidate, dict):
                raise TypeError("X49_CANDIDATE_INVALID")

            cid = candidate.get("candidate_id")

            if not isinstance(cid, str) or not cid:
                raise ValueError("X49_CANDIDATE_ID_REQUIRED")

            if cid in seen:
                raise ValueError("X49_DUPLICATE_CANDIDATE_ID")

            seen.add(cid)

    return slots


def _validate_expected(expected, slots):

    if expected is None:
        return {}

    if not isinstance(expected, dict):
        raise TypeError("X49_EXPECTED_INVALID")

    for role, features in expected.items():

        if role not in slots:
            raise ValueError("X49_EXPECTED_ROLE_UNRESOLVED")

        if not isinstance(features, dict):
            raise TypeError("X49_EXPECTED_FEATURES_INVALID")

        if set(features) - {"number", "gender", "person"}:
            raise ValueError("X49_EXPECTED_FEATURE_UNKNOWN")

    return expected


def x49_morphological_rules(language, slots):

    slots = _validate_slots(language, slots)

    return construction._envelope(
        "X49_MORPHOLOGICAL_RULES",
        {
            "language": language,
            "rules": rules_for(language, slots),
            "candidate_selection": None,
            "global_certification": "HOLD",
        },
    )


def x49_compose_constraints(
    language,
    slots,
    expected=None,
    candidate_budget=4096,
):

    slots = _validate_slots(language, slots)
    expected = _validate_expected(expected, slots)

    if (
        type(candidate_budget) is not int
        or not 1 <= candidate_budget <= 4096
    ):
        raise ValueError("X49_CANDIDATE_BUDGET_INVALID")

    rules = rules_for(language, slots)

    result = compose_constraints(
        slots,
        rules,
        expected=expected,
        candidate_budget=candidate_budget,
    )

    if result.get("selected") is not None:
        raise ValueError("X49_SELECTION_BOUNDARY_VIOLATION")

    return construction._envelope(
        "X49_COMPOSE_CONSTRAINTS",
        {
            "language": language,
            "morphological_result": result,
            "rules": rules,
            "expected": expected,
            "candidate_source": "CALLER_SUPPLIED",
            "expected_source": "CALLER_SUPPLIED",
            "lexical_evidence_verified": False,
            "selected_analysis": None,
            "x48_status_modified": False,
            "x48_promotion": False,
            "global_certification": "HOLD",
        },
    )
