
from dataclasses import asdict

from .. import construction

from .x58_contract_adapters import (
    lemma_evidence,
    time_aspect_evidence,
    token_analyses_at_span,
)


def _validate_span(span):

    if (
        not isinstance(span, (list, tuple))
        or len(span) != 2
        or any(type(v) is not int for v in span)
        or not 0 <= span[0] < span[1] <= 65536
    ):
        raise ValueError("X58_INVALID_SOURCE_SPAN")

    return span


def x58_lemma_evidence(
    language,
    expected,
    candidates,
    analysis,
    head_span,
):

    if language not in {"fr", "en"}:
        raise ValueError("X58_LANGUAGE_UNSUPPORTED")

    if not isinstance(expected, str):
        raise TypeError("X58_EXPECTED_LEMMA_REQUIRED")

    if (
        not isinstance(candidates, list)
        or len(candidates) > 256
        or any(not isinstance(v, str) for v in candidates)
    ):
        raise ValueError("X58_CANDIDATES_INVALID")

    if not isinstance(analysis, dict):
        raise TypeError("X58_ANALYSIS_REQUIRED")

    _validate_span(head_span)

    result = lemma_evidence(
        language=language,
        expected=expected,
        candidates=candidates,
        analysis=analysis,
        head_span=head_span,
    )

    evidence = asdict(result)
    evidence["source_ids"] = list(evidence["source_ids"])

    return construction._envelope(
        "X58_LEMMA_EVIDENCE",
        {
            "evidence": evidence,
            "head_span": list(head_span),
            "analysis_provenance": "CALLER_SUPPLIED",
            "lexical_sources_independently_verified": False,
            "global_certification": "HOLD",
            "parser_mutation": False,
        },
    )


def x58_time_aspect_evidence(feature, chain):

    if not isinstance(feature, dict):
        raise TypeError("X58_FEATURE_REQUIRED")

    if not isinstance(chain, dict):
        raise TypeError("X58_VERBAL_CHAIN_REQUIRED")

    result = time_aspect_evidence(feature, chain)

    return construction._envelope(
        "X58_TIME_ASPECT_EVIDENCE",
        {
            "evidence": result,
            "oracle_provenance": "CALLER_SUPPLIED",
            "analysis_provenance": "CALLER_SUPPLIED",
            "global_certification": "HOLD",
            "parser_mutation": False,
        },
    )
