
from collections import Counter
import hashlib
import json

from .. import construction
from .. import x36_cross_scorer

from ..x45r_independence import (
    x45r_independent_construct,
)

from .scientific_bridge import (
    _compile_oracles,
    _validate_row,
    _jsonable,
)

from .compile_x47_oracles import build_compiler

from .evaluate_x47_v2 import (
    build_evaluator as build_x47,
)

from .evaluate_x48 import (
    build_evaluator as build_x48,
)


def _digest(value):
    return hashlib.sha256(
        json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()


def _generated_rows(result):
    required = {
        "id", "family", "language",
        "series", "text", "tree", "oracle",
    }

    rows = []

    def visit(value):
        if isinstance(value, dict):
            if required <= set(value):
                rows.append(value)
                return

            for child in value.values():
                visit(child)

        elif isinstance(value, list):
            for child in value:
                visit(child)

    if not isinstance(result, dict):
        raise TypeError("X45R_RESULT_REQUIRED")

    if result.get("status") != "STRUCTURAL_RESULT_AVAILABLE":
        raise ValueError("X45R_CONSTRUCTION_UNAVAILABLE")

    payload = result.get("result")

    if construction._digest(payload) != result.get(
        "result_sha256"
    ):
        raise ValueError("X45R_RESULT_HASH_MISMATCH")

    visit(payload)

    if not rows:
        raise ValueError("X45R_AST_ROWS_UNAVAILABLE")

    seen = {}

    for row in rows:
        identity = row["id"]
        digest = _digest(row)

        if identity in seen:
            if seen[identity][0] != digest:
                raise ValueError("X45R_CASE_DIVERGENCE")
        else:
            seen[identity] = (digest, row)

    return [record[1] for record in seen.values()]


def _scope_status(values):
    if not values:
        return "NOT_APPLICABLE"

    statuses = [v.get("status") for v in values]

    if any(s not in {
        "PASS", "PARTIAL", "FAIL",
        "HOLD", "NOT_APPLICABLE",
    } for s in statuses):
        return "HOLD"

    if "HOLD" in statuses:
        return "HOLD"

    applicable = [
        s for s in statuses
        if s != "NOT_APPLICABLE"
    ]

    if not applicable:
        return "NOT_APPLICABLE"

    if all(s == "PASS" for s in applicable):
        return "PASS"

    if all(s == "FAIL" for s in applicable):
        return "FAIL"

    return "PARTIAL"


def _evaluate_version(evaluator, oracles, frame, text, version):

    nominal = []

    for oracle in oracles["nominal"]:

        if version == "X48":
            result = evaluator["eval_np"](
                oracle, frame, text
            )
        else:
            result = evaluator["eval_np"](
                oracle, frame
            )

        nominal.append(result)

    arguments = (
        evaluator["eval_args"](
            oracles["arguments"], frame
        )
        if oracles["arguments"]
        else {"status": "NOT_APPLICABLE"}
    )

    nominal_status = _scope_status(nominal)

    local_status = _scope_status([
        {"status": nominal_status},
        arguments,
    ])

    return {
        "nominal": nominal,
        "arguments": arguments,
        "nominal_status": nominal_status,
        "argument_status": arguments["status"],
        "bounded_scope_status": local_status,
        "global_certification": "HOLD",
    }


def x45r_x48_automatic_evaluation(
    language,
    seed,
    family,
    depth,
    count,
    series,
    max_attempts,
    *,
    _morphology_context=None,
    _morphology_budget=512,
):
    if type(count) is not int or not 1 <= count <= 256:
        raise ValueError("X48_BATCH_LIMIT")

    # The independent generator runs first.

    generated = x45r_independent_construct(
        language=language,
        seed=seed,
        family=family,
        depth=depth,
        count=count,
        series=series,
        max_attempts=max_attempts,
    )

    rows = _generated_rows(generated)

    if len(rows) > count:
        raise ValueError("X45R_GENERATED_COUNT_EXCEEDED")

    # Compile every oracle before parser execution.

    prepared = []

    for row in rows:

        _validate_row(row)

        oracles = _compile_oracles(row)

        prepared.append({
            "row": row,
            "row_sha256": _digest(row),
            "oracles": oracles,
            "oracle_sha256": _digest(oracles),
        })

    # Existing parser used by the historical X48 campaign.

    from brody.linguistic.french_grammar import (
        parse_utterance,
    )

    evaluator47 = build_x47(x36_cross_scorer)
    evaluator48 = build_x48(x36_cross_scorer)

    results = []
    statuses47 = Counter()
    statuses48 = Counter()
    transitions = Counter()

    # X49_SHARED_ANALYSIS_EXTENSION
    morphology_states = Counter()
    morphology_dossiers = 0

    if _morphology_context is not None:

        from ..x49_morphology.source_bound_morphology import (
            compose_nominal_dossier,
        )

    for item in prepared:

        row = item["row"]
        oracles = item["oracles"]

        frame = parse_utterance(
            row["text"],
            language=row["language"],
        )

        analysis = frame.structural_analysis

        if not isinstance(analysis, dict):
            raise TypeError("PARSER_ANALYSIS_INVALID")

        if _digest(row) != item["row_sha256"]:
            raise ValueError("SOURCE_ROW_MUTATED")

        if _digest(oracles) != item["oracle_sha256"]:
            raise ValueError("INDEPENDENT_ORACLE_MUTATED")

        evidence47 = _evaluate_version(
            evaluator47,
            oracles,
            frame,
            row["text"],
            "X47_V2",
        )

        evidence48 = _evaluate_version(
            evaluator48,
            oracles,
            frame,
            row["text"],
            "X48",
        )

        morphology = []

        if _morphology_context is not None:

            for oracle in oracles["nominal"]:

                dossier = compose_nominal_dossier(
                    oracle,
                    row["text"],
                    analysis,
                    _morphology_context,
                    _morphology_budget,
                )

                morphology.append(dossier)

                morphology_dossiers += 1

                nominal = dossier.get(
                    "nominal_composition", {}
                )

                state = nominal.get(
                    "status",
                    nominal.get(
                        "state", "UNRESOLVED"
                    ),
                )

                morphology_states[str(state)] += 1

        # Do not promote or rewrite X48 from X49.

        old = evidence47["bounded_scope_status"]
        new = evidence48["bounded_scope_status"]

        statuses47[old] += 1
        statuses48[new] += 1
        transitions[old + "->" + new] += 1

        results.append({
            "case_id": row["id"],
            "family": row["family"],
            "language": row["language"],
            "source_text": row["text"],
            "source_row_sha256": item["row_sha256"],
            "oracle_sha256": item["oracle_sha256"],
            "oracle_compiled_before_parser": True,
            "oracle": oracles,
            "X47_V2": evidence47,
            "X48": evidence48,
            "global_certification": "HOLD",
            "method_promoted": False,
        })

        if _morphology_context is not None:

            results[-1]["X49"] = {
                "dossiers": morphology,
                "analysis_reused": True,
                "oracle_reused": True,
                "selected": None,
                "x48_status_modified": False,
                "global_certification": "HOLD",
            }

        if _digest(row) != item["row_sha256"]:
            raise ValueError("SOURCE_ROW_MUTATED")

        if _digest(oracles) != item["oracle_sha256"]:
            raise ValueError("INDEPENDENT_ORACLE_MUTATED")

    payload = {
        "schema": "X45R_X48_AUTOMATIC_CHAIN_V1",
        "generator_result_sha256":
            generated["result_sha256"],
        "generated_cases": len(rows),
        "requested_cases": count,
        "evaluated_cases": len(results),
        "X47_V2_counts": dict(statuses47),
        "X48_counts": dict(statuses48),
        "differential_transitions": dict(transitions),
        "results": results,
        "independent_oracle_before_parser": True,
        "full_interaction_status": "HOLD",
        "global_certification": "HOLD",
        "parser_mutation": False,
        "method_promoted": False,
    }

    operation = "X45R_X48_AUTOMATIC_EVALUATION"

    if _morphology_context is not None:

        operation = "X45R_X49_AUTOMATIC_EVALUATION"

        payload.update({
            "schema": "X45R_X49_AUTOMATIC_CHAIN_V1",
            "X49_morphological_dossiers":
                morphology_dossiers,
            "X49_morphological_states":
                dict(morphology_states),
            "X49_candidate_budget":
                _morphology_budget,
            "X49_candidate_selection": None,
            "X49_analysis_reused": True,
            "X49_oracle_reused": True,
            "X48_status_modified_by_X49": False,
            "X48_promotion_by_X49": False,
        })

    return construction._envelope(
        operation,
        _jsonable(payload),
    )
