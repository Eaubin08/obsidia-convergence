
"""Native X21 strict evaluation over development constructions."""

from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path
import hashlib

from . import construction as native


def _hold(reason):

    return {
        "schema": "F10_NATIVE_CONSTRUCTION_V1",
        "status": "HOLD",
        "reason": reason,
        "verified_fact": False,
        "memory_write": False,
        "execution_authorized": False,
        "decision_authority": "KX108_ONLY",
    }


def describe_multidimensional_contracts():

    from . import x21_evaluate_v3 as evaluator

    return native._envelope(
        "NATIVE_X21_ORACLE_CONTRACTS",
        {
            "family_contracts": deepcopy(
                evaluator.CONTRACT
            ),
            "required_dimensions": deepcopy(
                evaluator.REQUIRED
            ),
            "historical_hold_families": sorted(
                evaluator.HOLD
            ),
            "cross_dimensions_are_mechanism_bound": True,
            "complete_interaction_certified": False,
            "current_mastery_certified": False,
        },
    )


def evaluate_combinatorial_construction(
    *,
    language,
    seed,
    family=None,
    depth=None,
    series=1,
    count=1,
    version="X29",
):

    from . import combinatorial_construction as forge
    from . import x21_evaluate_v3 as evaluator
    from . import x21_metrics as metrics
    from . import x20_metrics as x20

    if (family is None) == (depth is None):
        return _hold("EXACTLY_ONE_FAMILY_OR_DEPTH_REQUIRED")

    if language not in {"fr", "en"}:
        return _hold("LANGUAGE_INVALID")

    if type(seed) is not int:
        return _hold("SEED_INVALID")

    if type(count) is not int or not 1 <= count <= 100:
        return _hold("COUNT_OUT_OF_RANGE")

    if type(series) is not int or series not in (1, 2, 3):
        return _hold("SERIES_INVALID")

    if version not in {"X21", "X29"}:
        return _hold("VERSION_INVALID")

    if family is not None:

        generated = forge.native_cell_construction(
            family=family,
            language=language,
            seed=seed,
            series=series,
            count=count,
            version=version,
        )

    else:

        generated = forge.native_depth_composition(
            depth=depth,
            language=language,
            seed=seed,
            series=series,
            count=count,
            version=version,
        )

    if generated.get("status") != "STRUCTURAL_RESULT_AVAILABLE":
        return _hold("NATIVE_CONSTRUCTION_UNAVAILABLE")

    if generated.get("decision_authority") != "KX108_ONLY":
        return _hold("AUTHORITY_BOUNDARY_INVALID")

    for key in (
        "verified_fact",
        "memory_write",
        "execution_authorized",
    ):

        if generated.get(key) is not False:
            return _hold("CONSTRUCTION_BOUNDARY_INVALID")

    payload = generated["result"]

    if native._digest(payload) != generated.get("result_sha256"):
        return _hold("CONSTRUCTION_HASH_MISMATCH")

    rows = payload["cases"]

    if not isinstance(rows, list) or len(rows) != count:
        return _hold("CONSTRUCTION_CASE_COUNT_INVALID")

    package = Path(__file__).resolve().parents[2]

    parser_paths = {
        language_code:
            package / parser_name

        for language_code, parser_name in (
            ("fr", "french_grammar.py"),
            ("en", "english_grammar.py"),
        )
    }

    parser_hashes = {
        key: hashlib.sha256(
            path.read_bytes()
        ).hexdigest()
        for key, path in parser_paths.items()
    }

    results = []
    statuses = Counter()

    dimensions = defaultdict(Counter)

    raw_counts = Counter()
    scored_counts = Counter()

    scored_cases = 0

    expected_family = (
        family
        if family is not None
        else f"cross_depth_{depth}"
    )

    for source_row in rows:

        row = deepcopy(source_row)

        if row.get("family") != expected_family:
            return _hold("FAMILY_DIVERGENCE")

        if row.get("language") != language:
            return _hold("LANGUAGE_DIVERGENCE")

        if row.get("series") != series:
            return _hold("SERIES_DIVERGENCE")

        # Execute the complete original X21 V3
        # evaluation of one in-memory record.

        result = evaluator._case(row)

        if not isinstance(result, dict):
            return _hold("NATIVE_EVALUATION_INVALID")

        if result.get("id") != row.get("id"):
            return _hold("CASE_IDENTITY_DIVERGENCE")

        status = result.get("status")

        if status not in {
            "PASS", "PARTIAL", "FAIL", "HOLD",
        }:
            return _hold("NATIVE_STATUS_INVALID")

        relation = result["subject_predicate"]

        for key in ("tp", "fp", "fn"):

            value = relation[key]

            if type(value) is not int or value < 0:
                return _hold("RELATION_COUNT_INVALID")

            raw_counts[key] += value

        statuses[status] += 1

        # Do not silently score unresolved HOLD cases.
        # Keep their original diagnostic counts separately.

        eligible = status != "HOLD"

        if eligible:

            scored_cases += 1

            for key in ("tp", "fp", "fn"):
                scored_counts[key] += relation[key]

        for name, values in result["dimensions"].items():

            evaluated = values["evaluated"]
            correct = values["correct"]

            if (
                type(evaluated) is not int
                or type(correct) is not int
                or not 0 <= correct <= evaluated
            ):
                return _hold("DIMENSION_COUNT_INVALID")

            dimensions[name].update({
                "evaluated": evaluated,
                "correct": correct,
            })

        results.append({
            "source_case_sha256": native._digest(row),
            "native_evaluation": result,
            "included_in_resolved_relation_metrics": eligible,
            "current_mastery_certified": False,
        })

    cell_id = (
        f"{expected_family}|{language}|S{series}"
    )

    cell = {
        "family": expected_family,
        "language": language,
        "series": series,
        "cases": len(rows),
        "relation_cases": scored_cases,
        "relation": {
            key: scored_counts[key]
            for key in ("tp", "fp", "fn")
        },
        "certification": dict(statuses),
    }

    dimension_input = {}

    for name, values in dimensions.items():

        n = values["evaluated"]
        correct = values["correct"]

        dimension_input[name] = {
            "correct": correct,
            "evaluated": n,
            "accuracy": correct / n if n else None,
            "cells": {
                cell_id: {
                    "correct": correct,
                    "evaluated": n,
                },
            },
        }

    # Translate observed X21 case results to the
    # historical X20/X21 aggregation contract.

    metric_input = {
        "split": "runtime_development",
        "dataset_sha256": native._digest(rows),
        "parser_sha256": parser_hashes,
        "cells": {
            cell_id: cell,
        },
        "dimensions": dimension_input,
    }

    aggregated = metrics.evaluate(metric_input)

    for code, path in parser_paths.items():

        if hashlib.sha256(
            path.read_bytes()
        ).hexdigest() != parser_hashes[code]:
            return _hold("PARSER_CHANGED_DURING_EVALUATION")

    return native._envelope(
        "NATIVE_X21_MULTIDIMENSIONAL_EVALUATION",
        {
            "version": version,
            "family": expected_family,
            "language": language,
            "series": series,
            "composition_depth": depth,
            "case_count": len(rows),
            "construction_sha256": generated["result_sha256"],
            "parser_sha256": parser_hashes,
            "native_strict_statuses": dict(statuses),
            "resolved_case_metrics": aggregated,
            "all_case_diagnostic_relation_metrics": x20._prf(
                raw_counts["tp"],
                raw_counts["fp"],
                raw_counts["fn"],
            ),
            "scored_cases": scored_cases,
            "hold_cases": statuses["HOLD"],
            "results": results,
            "development_only": True,
            "historical_exam_equivalence": False,
            "current_mastery_certified": False,
            "complete_interaction_certified": False,
            "method_promotion": False,
        },
    )
