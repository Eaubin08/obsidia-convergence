
from copy import deepcopy
from collections import Counter

from .. import construction

from .x63_x65_native_bridge import (
    _compile,
    _ordered_facts,
)

from .x66_scope_contract import written_scope

from .x65_cross_scorer import (
    expected_facts,
    observed_facts,
    metrics,
)

from .x67_passive_compiler import (
    extend,
    VOICE_BLOCKS,
    SCOPE_BLOCKS,
)

from .x67_extended_scorer import (
    scope_expected,
    scope_actual,
    passive_expected,
    passive_actual,
)


def _envelope(operation, payload):

    return construction._envelope(
        operation,
        {
            **payload,
            "global_certification": "HOLD",
            "method_promoted": False,
            "candidate_selection": None,
            "execution_authorized": False,
            "memory_write": False,
        }
    )


def compile_extended_reference(row, geometry):

    original = deepcopy(row)

    row_sha = construction._digest(
        original
    )

    reference = _compile(
        deepcopy(row),
        deepcopy(geometry),
    )

    blockers = set(reference["blockers"])

    reference["scope_extension"] = {}
    reference["x67_extension"] = ""

    if (
        "REFERENT_OR_ADMISSIBLE_ANTECEDENTS_MISSING"
        in blockers
    ):

        first_missing = "antecedents"

    elif (
        "PASSIVE_EVENT_RESULT_AND_AGENT_ALTERNATIVES_NOT_ADJUDICATED"
        in blockers
    ):

        first_missing = "passive"

    elif (
        "ADVERSATIVE_GROUPING_NOT_ADJUDICATED"
        in blockers
    ):

        first_missing = "adversative"

    elif (
        "TEMPORAL_HOST_ALTERNATIVES_NOT_ADJUDICATED"
        in blockers
    ):

        first_missing = "temporal"

    else:

        first_missing = "other" if blockers else ""

    reference["first_missing_x65"] = first_missing

    previous = deepcopy(reference)

    try:

        if (
            blockers
            and blockers <= SCOPE_BLOCKS
            and all(
                clause["realized_request"]
                for clause in reference["clauses"]
            )
        ):

            extension = written_scope(
                reference["text"],
                reference["geometry"],
                reference["connectors"],
                reference["topology"],
            )

            if extension:

                reference["scope_extension"] = extension
                reference["blockers"] = []

        elif first_missing == "passive":

            # The original historical function contains
            # explicit assertions over the source spans,
            # auxiliary, participle, agent and patient.

            if not __debug__:

                raise ValueError(
                    "HISTORICAL_ASSERTIONS_DISABLED"
                )

            extend(
                reference,
                deepcopy(original),
            )

    except (
        AssertionError,
        KeyError,
        ValueError,
    ) as exc:

        reference = previous

        reference["extension_hold"] = {
            "error_type": type(exc).__name__,
            "reason": str(exc),
        }

    if construction._digest(original) != row_sha:

        raise ValueError(
            "ORIGINAL_ORACLE_MUTATED"
        )

    return reference


def _expected(reference):

    expected = (
        expected_facts(reference)
        | scope_expected(reference)
        | passive_expected(reference)
    )

    if reference["scope_extension"].get("temporal"):

        expected.discard(
            (
                "clause_link",
                "SUBORDINATION",
                1,
                0,
            )
        )

    return expected


def x67_extended_crossed_oracle(
    row,
    geometry,
):

    reference = compile_extended_reference(
        row, geometry
    )

    blockers = reference["blockers"]

    expected = (
        set()
        if blockers
        else _expected(reference)
    )

    return _envelope(
        "X67_EXTENDED_CROSSED_ORACLE",
        {
            "status": (
                "REFERENCE_AVAILABLE"
                if expected and not blockers
                else "HOLD"
            ),
            "reference": reference,
            "reference_sha256":
                construction._digest(reference),
            "expected_facts":
                _ordered_facts(expected),
            "expected_fact_count": len(expected),
            "blockers": blockers,
            "scope_extension_available":
                bool(reference["scope_extension"]),
            "passive_extension":
                reference["x67_extension"],
            "producer_executed": False,
            "oracle_provenance":
                "INDEPENDENT_AST_AND_HISTORICAL_CONTRACT",
        }
    )


def x67_extended_crossed_evaluate(
    row,
    geometry,
):

    reference = compile_extended_reference(
        row,
        geometry,
    )

    digest = construction._digest(
        reference
    )

    if reference["blockers"]:

        return _envelope(
            "X67_EXTENDED_CROSSED_EVALUATE",
            {
                "status": "HOLD",
                "reference": reference,
                "reference_sha256": digest,
                "blockers": reference["blockers"],
                "producer_executed": False,
            }
        )

    expected = _expected(reference)

    if not expected:

        return _envelope(
            "X67_EXTENDED_CROSSED_EVALUATE",
            {
                "status": "HOLD",
                "reason": "EMPTY_INDEPENDENT_FACT_SET",
                "producer_executed": False,
            }
        )

    # Only now invoke the native producer.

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

    actual = (
        observed_facts(reference, analysis)
        | scope_actual(reference, analysis)
    )

    passive_actual(
        reference,
        analysis,
        actual,
    )

    if construction._digest(reference) != digest:
        raise ValueError("INDEPENDENT_REFERENCE_MUTATED")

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
        item[0]
        for item in expected ^ actual
    )

    return _envelope(
        "X67_EXTENDED_CROSSED_EVALUATE",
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
            "divergence_by_relation":
                dict(sorted(divergence.items())),
            "passive_extension":
                reference["x67_extension"],
            "scope_extension":
                reference["scope_extension"],
            "oracle_before_producer": True,
            "producer_executed": True,
            "full_family_certification": "HOLD",
        }
    )
