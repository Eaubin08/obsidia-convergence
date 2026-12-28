
from copy import deepcopy
from collections import Counter
import hashlib

from .. import construction

from . import x62_reference

from .x63_evidence_probes import audit_case

from .x64_remediation import ticket_for

from .x65_cross_compiler import build

from .x65_cross_scorer import (
    expected_facts,
    observed_facts,
    metrics,
)


PROBE_FAMILIES = {
    "pronouns_coreference",
    "grammatical_ambiguity",
    "idioms",
    "discourse_context",
}


def _envelope(operation, payload):

    return construction._envelope(
        operation,
        {
            **payload,
            "global_certification": "HOLD",
            "candidate_selection": None,
            "method_promoted": False,
            "memory_write": False,
            "execution_authorized": False,
        }
    )


def _row(row):

    if not isinstance(row, dict):
        raise TypeError("CASE_ROW_REQUIRED")

    if row.get("language") not in {"fr", "en"}:
        raise ValueError("LANGUAGE_UNSUPPORTED")

    if (
        not isinstance(row.get("text"), str)
        or not 1 <= len(row["text"]) <= 65536
    ):
        raise ValueError("SOURCE_TEXT_INVALID")

    if (
        not isinstance(row.get("id"), str)
        or not row["id"]
    ):
        raise ValueError("CASE_ID_REQUIRED")

    if not isinstance(row.get("family"), str):
        raise ValueError("FAMILY_REQUIRED")

    if type(row.get("series")) is not int:
        raise ValueError("SERIES_REQUIRED")

    return deepcopy(row)


def _span(value, length, empty=False):

    if (
        not isinstance(value, (list, tuple))
        or len(value) != 2
        or any(type(v) is not int for v in value)
    ):
        raise ValueError("INVALID_SPAN")

    start, end = value

    if not 0 <= start <= end <= length:
        raise ValueError("SPAN_OUTSIDE_SOURCE")

    if not empty and start == end:
        raise ValueError("EMPTY_SPAN")

    return start, end


def _geometry(row, geometry):

    if not isinstance(geometry, dict):
        raise TypeError("GEOMETRY_REQUIRED")

    tree = row.get("tree")

    if not isinstance(tree, dict):
        raise TypeError("INDEPENDENT_TREE_REQUIRED")

    if tree.get("type") not in {
        "SUBORD_CHAIN",
        "COORD_CHAIN",
    }:
        raise ValueError("CROSS_TOPOLOGY_UNSUPPORTED")

    children = tree.get("clauses")
    count = tree.get("clause_count")

    if (
        type(count) is not int
        or not 2 <= count <= 32
        or not isinstance(children, list)
        or len(children) != count
    ):
        raise ValueError("CLAUSE_COUNT_INVALID")

    oracle = row.get("oracle")

    if not isinstance(oracle, dict):
        raise TypeError("INDEPENDENT_ORACLE_REQUIRED")

    features = oracle.get("features")

    if (
        not isinstance(features, list)
        or len(features) != count
    ):
        raise ValueError("ORACLE_FEATURE_COUNT_INVALID")

    bounds = geometry.get("clause_content_spans")
    connectors = geometry.get("connector_spans")
    links = geometry.get("links")

    if (
        not isinstance(bounds, list)
        or len(bounds) != count
        or not isinstance(connectors, list)
        or len(connectors) != count
        or not isinstance(links, list)
    ):
        raise ValueError("GEOMETRY_COVERAGE_INVALID")

    text = row["text"]
    previous_end = -1

    for index, (bound, feature) in enumerate(
        zip(bounds, features)
    ):

        start, end = _span(
            bound, len(text)
        )

        if start < previous_end:
            raise ValueError("CLAUSE_OVERLAP")

        previous_end = end

        connector_start, connector_end = _span(
            connectors[index],
            len(text),
            empty=True,
        )

        if connector_end > start:
            raise ValueError("CONNECTOR_SCOPE_INVALID")

        if not isinstance(feature, dict):
            raise TypeError("FEATURE_INVALID")

        for key in ("subject_span", "head_span"):

            a, b = _span(
                feature.get(key),
                len(text),
            )

            if not start <= a < b <= end:
                raise ValueError(
                    "FEATURE_OUTSIDE_CLAUSE:" + key
                )

    for link in links:

        if (
            not isinstance(link, (list, tuple))
            or len(link) != 3
            or link[0] not in {
                "COORDINATION",
                "SUBORDINATION",
            }
            or any(
                type(v) is not int
                or not 0 <= v < count
                for v in link[1:]
            )
            or link[1] == link[2]
        ):
            raise ValueError("CLAUSE_LINK_INVALID")

    if len(links) != count - 1:
        raise ValueError("CLAUSE_LINK_COUNT_INVALID")

    return deepcopy(geometry)


def _ordered_facts(facts):

    # Tuples are retained internally for set comparison.
    # Convert only the final representation to JSON.

    def convert(item):

        if isinstance(item, tuple):
            return [convert(v) for v in item]

        return item

    return [
        convert(item)
        for item in sorted(facts, key=repr)
    ]


def _compile(row, geometry):

    row = _row(row)
    geometry = _geometry(row, geometry)

    original_row_sha = construction._digest(row)
    geometry_sha = construction._digest(geometry)

    reference = build(
        row,
        geometry,
        x62_reference,
    )

    if construction._digest(row) != original_row_sha:
        raise ValueError("REFERENCE_INPUT_MUTATED")

    if construction._digest(geometry) != geometry_sha:
        raise ValueError("REFERENCE_GEOMETRY_MUTATED")

    return reference


def x63_native_evidence_probe(row):

    row = _row(row)

    if row["family"] not in PROBE_FAMILIES:
        raise ValueError("X63_PROBE_FAMILY_UNSUPPORTED")

    reference = audit_case(row)

    return _envelope(
        "X63_NATIVE_EVIDENCE_PROBE",
        {
            "probe": reference,
            "status": "HOLD",
            "full_family_status": "HOLD",
            "evidence_is_not_certification": True,
            "referent_selected": None,
            "idiomatic_sense_selected": None,
            "prior_turn_context_fabricated": False,
        }
    )


def x64_remediation_ticket(row, probe=None):

    if not isinstance(row, dict):
        raise TypeError("RESIDUAL_ROW_REQUIRED")

    if not isinstance(row.get("id"), str):
        raise ValueError("CASE_ID_REQUIRED")

    if not isinstance(row.get("family"), str):
        raise ValueError("FAMILY_REQUIRED")

    if probe is not None:

        if not isinstance(probe, dict):
            raise TypeError("PROBE_INVALID")

        if probe.get("id") != row["id"]:
            raise ValueError("PROBE_CASE_DIVERGENCE")

        if probe.get("family") != row["family"]:
            raise ValueError("PROBE_FAMILY_DIVERGENCE")

    ticket = ticket_for(
        deepcopy(row),
        deepcopy(probe),
    )

    return _envelope(
        "X64_REMEDIATION_TICKET",
        {
            "ticket": ticket,
            "ticket_sha256":
                construction._digest(ticket),
            "status": "HOLD",
            "repair_executed": False,
            "regression_executed": False,
            "source_mutation": False,
        }
    )


def x65_crossed_oracle_compile(
    row,
    geometry,
):

    reference = _compile(
        row,
        geometry,
    )

    blockers = reference["blockers"]

    facts = (
        expected_facts(reference)
        if not blockers
        else set()
    )

    return _envelope(
        "X65_CROSSED_ORACLE_COMPILE",
        {
            "status": (
                "HOLD"
                if blockers
                else "REFERENCE_AVAILABLE"
            ),
            "reference": reference,
            "reference_sha256":
                construction._digest(reference),
            "expected_facts":
                _ordered_facts(facts),
            "expected_fact_count": len(facts),
            "blockers": blockers,
            "independent_of_parser": True,
            "geometry_provenance": "CALLER_SUPPLIED",
            "complete_oracle_certified": False,
        }
    )


def x65_crossed_fact_evaluate(
    row,
    geometry,
):

    reference = _compile(
        row,
        geometry,
    )

    digest = construction._digest(
        reference
    )

    if reference["blockers"]:

        return _envelope(
            "X65_CROSSED_FACT_EVALUATE",
            {
                "status": "HOLD",
                "reference": reference,
                "reference_sha256": digest,
                "blockers": reference["blockers"],
                "producer_executed": False,
                "first_divergence": "SOURCE_OR_ORACLE",
            }
        )

    # Freeze all expected facts before observing P1.

    expected = expected_facts(
        reference
    )

    if not expected:

        return _envelope(
            "X65_CROSSED_FACT_EVALUATE",
            {
                "status": "HOLD",
                "reason": "EMPTY_INDEPENDENT_FACT_SET",
                "producer_executed": False,
            }
        )

    from brody.linguistic.french_grammar import (
        parse_utterance,
    )

    frame = parse_utterance(
        reference["text"],
        language=reference["language"],
    )

    analysis = frame.structural_analysis

    if not isinstance(analysis, dict):
        raise TypeError("NATIVE_P1_REQUIRED")

    actual = observed_facts(
        reference,
        analysis,
    )

    matched = expected & actual
    missing = expected - actual
    unexpected = actual - expected

    tp = len(matched)
    fp = len(unexpected)
    fn = len(missing)

    status = (
        "PASS" if fp == fn == 0
        else "PARTIAL" if tp
        else "FAIL"
    )

    divergence = Counter(
        fact[0]
        for fact in expected ^ actual
    )

    if construction._digest(reference) != digest:

        raise ValueError(
            "INDEPENDENT_REFERENCE_MUTATED"
        )

    return _envelope(
        "X65_CROSSED_FACT_EVALUATE",
        {
            "status": status,
            "reference": reference,
            "reference_sha256": digest,
            "expected_fact_count": len(expected),
            "observed_fact_count": len(actual),
            "matched_facts":
                _ordered_facts(matched),
            "missing_facts":
                _ordered_facts(missing),
            "unexpected_facts":
                _ordered_facts(unexpected),
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "metrics": metrics(tp, fp, fn),
            "divergence_by_relation": dict(
                sorted(divergence.items())
            ),
            "first_divergence": (
                "P1_OR_PROJECTION"
                if divergence else None
            ),
            "oracle_before_producer": True,
            "producer_executed": True,
            "full_family_certification": "HOLD",
        }
    )
