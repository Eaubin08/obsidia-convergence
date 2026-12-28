"""Conservative, source-bound adapters for the sealed X55 oracle schema.

This module does not alter X55 data or parser output.  It recognizes only the
explicit French generator symbol ``etre`` as the lexical lemma ``être`` when
the exact predicate span has a verb analysis from the pinned lexical sources.
No general accent folding is performed.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable


@dataclass(frozen=True)
class LemmaEvidence:
    matched: bool
    basis: str
    source_ids: tuple[str, ...] = ()


_FRENCH_GENERATOR_LEMMA_SYMBOLS = {"etre": "être"}
_LEXICAL_SOURCES = {"morphalou_3_1", "unimorph_fra"}


def token_analyses_at_span(analysis: dict[str, Any], span: Iterable[int]) -> list[dict[str, Any]]:
    target = tuple(span)
    return [
        item
        for token in analysis.get("tokens", ())
        if tuple(token.get("span", ())) == target
        for item in token.get("nature_analyses", ())
    ]


def lemma_evidence(
    *, language: str, expected: str, candidates: Iterable[str],
    analysis: dict[str, Any], head_span: Iterable[int],
) -> LemmaEvidence:
    """Compare a generated lemma symbol with candidates, requiring evidence.

    Exact spelling always wins. The one legacy symbolic alias is accepted only
    for French ``etre`` -> ``être`` and only when the exact head token has a
    verb analysis from a declared lexical source.
    """
    values = {str(value).casefold() for value in candidates if value}
    target = str(expected).casefold()
    if target in values:
        return LemmaEvidence(True, "EXACT_LEMMA", ())

    canonical = _FRENCH_GENERATOR_LEMMA_SYMBOLS.get(target) if language == "fr" else None
    if canonical is None or canonical not in values:
        return LemmaEvidence(False, "NO_LEMMA_MATCH", ())

    matching = [
        item for item in token_analyses_at_span(analysis, head_span)
        if str(item.get("lemma", "")).casefold() == canonical
        and str(item.get("pos", "")).casefold() == "verb"
        and item.get("lang") == "fr"
        and item.get("source_id") in _LEXICAL_SOURCES
    ]
    sources = tuple(sorted({str(item["source_id"]) for item in matching}))
    if sources:
        return LemmaEvidence(True, "FRENCH_GENERATOR_SYMBOL_WITH_SPAN_LEXICAL_PROOF", sources)
    return LemmaEvidence(False, "ALIAS_WITHOUT_EXACT_SPAN_LEXICAL_PROOF", ())


def time_aspect_evidence(feature: dict[str, Any], chain: dict[str, Any]) -> dict[str, Any]:
    """Keep tense and aspect distinct; never coerce legacy PAST into aspect.

    X55 supplies explicit realized/requested aspect on some rows, but uses the
    legacy value PAST on others. That value is retained as a legacy label and
    reported as a schema gap unless an independent tense field is supplied.
    """
    expected_tense = str(feature.get("tense") or "").upper()
    expected_aspect = str(feature.get("realized_aspect") or "").upper()
    actual_tense = str(chain.get("tense") or chain.get("tense_aspect") or "").upper()
    actual_aspect = str(chain.get("aspect") or "").upper()
    legacy = str(feature.get("aspect") or "").upper()
    tense_ok = bool(expected_tense) and expected_tense == actual_tense
    aspect_ok = bool(expected_aspect) and expected_aspect == actual_aspect
    legacy_past = legacy == "PAST" or expected_aspect == "PAST"
    if not expected_tense and legacy_past and actual_tense == "PAST":
        status = "TENSE_MATCH_LEGACY_ORACLE_CONFLATES_TENSE_WITH_ASPECT"
    elif tense_ok and aspect_ok:
        status = "TENSE_AND_ASPECT_MATCH"
    elif tense_ok or aspect_ok:
        status = "PARTIAL_EXPLICIT_DIMENSION_MATCH"
    else:
        status = "INSUFFICIENT_OR_MISMATCHED_TIME_ASPECT_EVIDENCE"
    return {
        "status": status,
        "expected_tense": expected_tense or None,
        "expected_realized_aspect": expected_aspect or None,
        "legacy_aspect_label": legacy or None,
        "actual_tense": actual_tense or None,
        "actual_aspect": actual_aspect or None,
        "tense_match": tense_ok,
        "aspect_match": aspect_ok,
        "legacy_past_matches_parser_tense": legacy_past and actual_tense == "PAST",
        "certifies_complete_time_aspect": status == "TENSE_AND_ASPECT_MATCH",
    }
