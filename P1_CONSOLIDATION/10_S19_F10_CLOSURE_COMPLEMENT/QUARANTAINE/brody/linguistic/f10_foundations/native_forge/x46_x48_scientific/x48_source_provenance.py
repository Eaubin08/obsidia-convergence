from __future__ import annotations

from typing import Any


def validate_source_bound_clause(
    clause: dict[str, Any] | None,
    groups: dict[str, dict[str, Any]],
    source_text: str,
    nominal_span: tuple[int, int],
    predicate_span: tuple[int, int],
) -> tuple[str, tuple[str, ...]]:
    """Validate existing source grounding without synthesizing rule provenance."""
    if not clause or clause.get("kind") != "CLAUSE":
        return "INVALID", ("CLAUSE_REFERENCE_MISSING",)
    span = clause.get("span")
    if not isinstance(span, list) or len(span) != 2:
        return "INVALID", ("CLAUSE_SPAN_MISSING",)
    start, end = span
    if not isinstance(start, int) or not isinstance(end, int) or not (0 <= start < end <= len(source_text)):
        return "INVALID", ("CLAUSE_SPAN_OUT_OF_SOURCE",)
    if source_text[start:end] != clause.get("raw"):
        return "INVALID", ("CLAUSE_RAW_SPAN_MISMATCH",)
    if not (start <= nominal_span[0] < nominal_span[1] <= end):
        return "INVALID", ("NOMINAL_OUTSIDE_CLAUSE",)
    if not (start <= predicate_span[0] < predicate_span[1] <= end):
        return "INVALID", ("PREDICATE_OUTSIDE_CLAUSE",)
    parent = groups.get(clause.get("parent"))
    if not parent or parent.get("id") == clause.get("id"):
        return "INVALID", ("CLAUSE_PARENT_MISSING",)
    parent_span = parent.get("span")
    if not isinstance(parent_span, list) or len(parent_span) != 2:
        return "INVALID", ("PARENT_SPAN_MISSING",)
    if not (parent_span[0] <= start and end <= parent_span[1]):
        return "INVALID", ("PARENT_DOES_NOT_CONTAIN_CLAUSE",)
    # The source span/raw/parent are evidence. A construction-rule ID is reported separately
    # and is deliberately not synthesized when the producer did not emit one.
    return "SOURCE_BOUND", ()


def construction_rule_state(clause: dict[str, Any] | None) -> str:
    if not clause:
        return "UNAVAILABLE"
    rule = clause.get("source_rule")
    return "ATTESTED_RULE_ID" if isinstance(rule, str) and rule else "RULE_ID_NOT_EMITTED"


def classify_adjective_evidence(language: str, expected_number: str, expected_gender: str, noun_gender_unique: bool, analyses: list[dict[str, Any]]) -> str:
    """Conservative morphology disposition; never promotes missing traits."""
    adjectives = [a for a in analyses if str(a.get("pos", "")).casefold() in ("adj", "adjective")]
    if not adjectives:
        return "HOLD_NO_ADJECTIVE_ANALYSIS"
    if language == "fr":
        if not noun_gender_unique or not expected_gender:
            return "HOLD_HEAD_GENDER_AMBIGUOUS"
        if any(a.get("number") == expected_number and a.get("gender") in (expected_gender, {"masc": "masculine", "fem": "feminine"}.get(expected_gender)) for a in adjectives):
            return "ATTESTED_COMPATIBLE"
        if any(a.get("gender") in (expected_gender, {"masc": "masculine", "fem": "feminine"}.get(expected_gender)) and a.get("number") in ("inv", "", None) for a in adjectives):
            return "HOLD_NUMBER_FEATURE_UNDERSPECIFIED"
        if all(a.get("number") and a.get("number") not in (expected_number, "inv") for a in adjectives):
            return "INCOMPATIBLE_MORPHOLOGY"
        return "HOLD_MORPHOLOGY_UNRESOLVED"
    if language == "en":
        # English attributive adjective agreement does not inherit French gender/number rules.
        return "ATTESTED_ADJECTIVE_NO_FR_AGREEMENT_RULE"
    return "HOLD_UNSUPPORTED_LANGUAGE"
