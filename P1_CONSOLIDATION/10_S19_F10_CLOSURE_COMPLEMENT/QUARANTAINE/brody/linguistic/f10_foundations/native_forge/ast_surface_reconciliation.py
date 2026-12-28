
"""Source-bound AST / surface / oracle reconciliation.

Uses original X39 surface analysis.
Does not certify parser mastery or promote methods.
"""

from copy import deepcopy
from collections import Counter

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


def _span(text, value):

    if not isinstance(value, (tuple, list)):
        raise ValueError("SPAN_REQUIRED")

    if len(value) != 2:
        raise ValueError("SPAN_LENGTH_INVALID")

    a, b = value

    if type(a) is not int or type(b) is not int:
        raise ValueError("SPAN_TYPE_INVALID")

    if not 0 <= a < b <= len(text):
        raise ValueError("SPAN_OUT_OF_RANGE")

    return text[a:b]


def _clause_ast(tree, index, total):

    if total == 1 and "aspect" in tree:
        return tree

    clauses = tree.get("clauses", [])

    if index >= len(clauses):
        return None

    child = clauses[index]

    if isinstance(child, dict) and "aspect" in child:
        return child

    return None


def reconcile_ast_surface_oracle(
    *,
    language,
    seed,
    family=None,
    depth=None,
    count=1,
    series=1,
    version="X39",
):

    from . import combinatorial_construction as forge
    from . import x37_contracts
    from . import x39_copula

    if (family is None) == (depth is None):
        return _hold("EXACTLY_ONE_FAMILY_OR_DEPTH_REQUIRED")

    if language not in {"fr", "en"}:
        return _hold("LANGUAGE_INVALID")

    if type(seed) is not int:
        return _hold("SEED_INVALID")

    if type(count) is not int or not 1 <= count <= 100:
        return _hold("COUNT_OUT_OF_RANGE")

    if version not in {"X21", "X24", "X28", "X29", "X39"}:
        return _hold("VERSION_INVALID")

    if family is not None:

        generated = forge.native_cell_construction(
            family=family,
            language=language,
            seed=seed,
            count=count,
            series=series,
            version=version,
        )

    else:

        generated = forge.native_depth_composition(
            depth=depth,
            language=language,
            seed=seed,
            count=count,
            series=series,
            version=version,
        )

    if generated.get("status") != "STRUCTURAL_RESULT_AVAILABLE":
        return _hold("NATIVE_CONSTRUCTION_UNAVAILABLE")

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
        return _hold("CASE_COUNT_INVALID")

    expected_family = (
        family
        if family is not None
        else f"cross_depth_{depth}"
    )

    results = []
    statuses = Counter()

    for row in rows:

        if row.get("family") != expected_family:
            return _hold("CASE_FAMILY_DIVERGENCE")

        if row.get("language") != language:
            return _hold("CASE_LANGUAGE_DIVERGENCE")

        if row.get("series") != series:
            return _hold("CASE_SERIES_DIVERGENCE")

        text = row["text"]
        tree = row["tree"]
        features = row["oracle"].get("features", [])

        # Existing independent oracle compiler.

        scope, gold, conflicts = (
            x37_contracts.compile_case(deepcopy(row))
        )

        clauses = []

        for i, feature in enumerate(features):

            child = _clause_ast(
                tree,
                i,
                len(features),
            )

            result = {
                "clause_index": i,
                "ast_requested_aspect": (
                    child.get("aspect")
                    if child is not None else None
                ),
                "oracle_aspect": feature.get("aspect"),
                "independently_observed_aspect": None,
                "status": "HOLD",
                "reason": None,
            }

            try:

                result["subject_surface"] = _span(
                    text,
                    feature["subject_span"],
                )

                result["predicate_head_surface"] = _span(
                    text,
                    feature["head_span"],
                )

            except (KeyError, ValueError, TypeError):

                result["reason"] = "SOURCE_ANCHOR_INVALID"

                clauses.append(result)
                statuses[result["reason"]] += 1
                continue

            if child is None:

                result["reason"] = "AST_CLAUSE_MAPPING_UNAVAILABLE"

            elif child.get("complement") != "PREDICATIVE":

                result["reason"] = "OUTSIDE_X39_COPULAR_CONTRACT"

            elif child.get("voice") != "ACTIVE":

                result["reason"] = "OUTSIDE_ACTIVE_COPULAR_CONTRACT"

            elif "finite_auxiliary_span" not in feature:

                result["reason"] = "FINITE_AUXILIARY_ANCHOR_UNAVAILABLE"

            else:

                try:

                    result["finite_surface"] = _span(
                        text,
                        feature["finite_auxiliary_span"],
                    )

                    # Original X39 independent surface analyzer.
                    observed = x39_copula.analyze_surface(
                        text,
                        feature,
                        language,
                    )

                    result[
                        "independently_observed_aspect"
                    ] = observed

                    requested = result["ast_requested_aspect"]
                    oracle = result["oracle_aspect"]

                    if requested is None or oracle is None:

                        result["reason"] = "ASPECT_CONTRACT_INCOMPLETE"

                    elif requested != oracle:

                        result["status"] = "DIVERGENCE"
                        result["reason"] = "AST_ORACLE_DIVERGENCE"

                    elif observed != requested:

                        result["status"] = "DIVERGENCE"
                        result["reason"] = "SURFACE_ASPECT_DIVERGENCE"

                    else:

                        result["status"] = "CONSISTENT"
                        result["reason"] = "AST_SURFACE_ORACLE_AGREE"

                except (KeyError, ValueError, TypeError):

                    result["reason"] = "INDEPENDENT_SURFACE_UNRESOLVED"

            clauses.append(result)
            statuses[result["reason"]] += 1

        results.append({
            "case_id": row["id"],
            "source_case_sha256": native._digest(row),
            "text": text,
            "oracle_scope": scope,
            "local_gold": gold,
            "original_generator_conflicts": conflicts,
            "clauses": clauses,
            "complete_case_certified": False,
        })

    return native._envelope(
        "NATIVE_AST_SURFACE_ORACLE_RECONCILIATION",
        {
            "version": version,
            "language": language,
            "family": expected_family,
            "series": series,
            "composition_depth": depth,
            "construction_sha256": generated["result_sha256"],
            "case_count": len(rows),
            "clause_count": sum(statuses.values()),
            "reconciliation_counts": dict(statuses),
            "results": results,
            "parser_invoked": False,
            "parser_mastery_certified": False,
            "complete_interaction_certified": False,
            "historical_exam_equivalence": False,
            "method_promotion": False,
        },
    )
