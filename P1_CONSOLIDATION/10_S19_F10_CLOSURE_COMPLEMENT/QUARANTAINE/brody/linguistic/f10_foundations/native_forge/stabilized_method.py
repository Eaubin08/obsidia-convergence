
"""Source-bound structural reconciliation, X37-X40."""

from copy import deepcopy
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


def reconcile_stabilized_contracts(
    *,
    family,
    language,
    seed,
    series=1,
    count=1,
    version="X39",
):

    from . import combinatorial_construction as forge
    from . import x37_contracts as contracts
    from . import stabilized_projection as projection
    from . import x20_metrics as metrics
    from brody.linguistic.french_grammar import parse_utterance

    if language not in {"fr", "en"}:
        return _hold("LANGUAGE_INVALID")

    if family not in {
        "objects_recipients",
        "noun_groups",
        "morphology",
    }:
        return _hold("X37_LOCAL_CONTRACT_REQUIRED")

    if type(count) is not int or not 1 <= count <= 100:
        return _hold("COUNT_OUT_OF_RANGE")

    generated = forge.native_cell_construction(
        family=family,
        language=language,
        seed=seed,
        series=series,
        count=count,
        version=version,
    )

    if generated.get("status") != "STRUCTURAL_RESULT_AVAILABLE":
        return _hold("CONSTRUCTION_UNAVAILABLE")

    if generated.get("decision_authority") != "KX108_ONLY":
        return _hold("AUTHORITY_BOUNDARY_INVALID")

    if any(
        generated.get(k) is not False
        for k in (
            "verified_fact",
            "memory_write",
            "execution_authorized",
        )
    ):
        return _hold("CONSTRUCTION_BOUNDARY_INVALID")

    payload = generated["result"]

    if native._digest(payload) != generated["result_sha256"]:
        return _hold("CONSTRUCTION_HASH_MISMATCH")

    rows = payload["cases"]

    if not isinstance(rows, list) or len(rows) != count:
        return _hold("CONSTRUCTION_CASE_COUNT_INVALID")

    results = []
    total_tp = total_fp = total_fn = 0
    scored = 0

    for row in rows:

        if row.get("family") != family:
            return _hold("FAMILY_DIVERGENCE")

        if row.get("language") != language:
            return _hold("LANGUAGE_DIVERGENCE")

        # Compile reference before invoking parser.

        scope, gold, conflicts = contracts.compile_case(
            deepcopy(row)
        )

        reference = {
            "scope": scope,
            "gold": gold,
            "generator_conflicts": conflicts,
        }

        reference_hash = native._digest(reference)

        result = {
            "case_id": row["id"],
            "source_case_sha256": native._digest(row),
            "reference_sha256": reference_hash,
            "scope": scope,
            "generator_conflicts": conflicts,
            "complete_family_certified": False,
        }

        if scope == "HOLD" or not gold:

            result.update({
                "status": "HOLD",
                "reason": "LOCAL_ORACLE_UNAVAILABLE",
                "metrics": None,
            })

            results.append(result)
            continue

        if conflicts:

            result.update({
                "status": "HOLD",
                "reason": "GENERATOR_REALIZATION_CONFLICT",
                "metrics": None,
            })

            results.append(result)
            continue

        frame = parse_utterance(
            row["text"],
            language=language,
        )

        analysis = frame.structural_analysis or {}

        if analysis.get("original") != row["text"]:

            result.update({
                "status": "HOLD",
                "reason": "PARSER_SOURCE_DIVERGENCE",
                "metrics": None,
            })

            results.append(result)
            continue

        boundary = analysis.get("boundary") or {}

        authority = boundary.get(
            "decision_authority",
            analysis.get("authority"),
        )

        verified = boundary.get(
            "verified_fact",
            analysis.get("verified_fact"),
        )

        if authority != "KX108_ONLY" or verified is not False:
            return _hold("PARSER_BOUNDARY_INVALID")

        # Execute the original historical
        # source-bound projection.

        observed = projection.predicted(
            analysis,
            scope,
            projection,
            row["oracle"]["features"],
        )

        expected = set(map(tuple, gold))

        # Historical X37 convention:
        # alternative nominal readings remain admissible.

        if scope == "NOMINAL_NUMBER_READING":
            observed &= expected

        tp = len(observed & expected)
        fp = len(observed - expected)
        fn = len(expected - observed)

        total_tp += tp
        total_fp += fp
        total_fn += fn
        scored += 1

        status = (
            "FAIL" if not tp
            else "PARTIAL" if fp or fn
            else "PASS"
        )

        result.update({
            "status": status,
            "reference_relations": sorted(expected),
            "observed_relations": sorted(observed),
            "missing_relations": sorted(expected - observed),
            "unexpected_relations": sorted(observed - expected),
            "metrics": metrics._prf(tp, fp, fn),
            "cause_attribution": (
                "LOCAL_CONTRACT_MATCH"
                if status == "PASS"
                else "UNLOCALIZED_PRODUCER_OR_PROJECTION_GAP"
            ),
        })

        results.append(result)

    return native._envelope(
        "NATIVE_STABILIZED_METHOD_RESULT",
        {
            "version": version,
            "family": family,
            "language": language,
            "series": series,
            "construction_sha256": generated["result_sha256"],
            "case_count": len(rows),
            "scored_cases": scored,
            "unscored_cases": len(rows) - scored,
            "local_contract_metrics": metrics._prf(
                total_tp,
                total_fp,
                total_fn,
            ),
            "results": results,
            "oracle_compiled_before_parser": True,
            "complete_family_certified": False,
            "complete_interaction_certified": False,
            "historical_exam_equivalence": False,
            "method_promotion": False,
        },
    )
