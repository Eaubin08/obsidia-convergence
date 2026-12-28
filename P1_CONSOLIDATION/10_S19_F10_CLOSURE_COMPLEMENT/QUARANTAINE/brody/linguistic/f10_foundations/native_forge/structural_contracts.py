
"""Source-bound X37 oracle compilation and X39 realization."""

from copy import deepcopy
from random import Random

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


def compile_structural_contracts(
    *,
    family,
    language,
    seed,
    count=1,
    series=1,
    version="X29",
):

    from . import combinatorial_construction as forge
    from . import x37_contracts as x37

    generated = forge.native_cell_construction(
        family=family,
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

    contracts = []

    for row in payload["cases"]:

        # Original X37 independent oracle compiler.
        scope, gold, conflicts = x37.compile_case(
            deepcopy(row)
        )

        contracts.append({
            "case": row,
            "source_case_sha256": native._digest(row),
            "contract_scope": scope,
            "gold": gold,
            "generator_conflicts": conflicts,
            "oracle_available": scope != "HOLD",
            "source_consistency": not bool(conflicts),
            "current_mastery_certified": False,
        })

    return native._envelope(
        "NATIVE_X37_STRUCTURAL_CONTRACTS",
        {
            "version": version,
            "family": family,
            "construction_sha256": generated["result_sha256"],
            "contracts": contracts,
            "absent_contracts": deepcopy(x37.ABSENT),
            "incomplete_contracts": deepcopy(x37.INCOMPLETE),
            "parser_used_to_create_oracle": False,
            "current_mastery_certified": False,
        },
    )


def native_copular_realization(
    *,
    language,
    seed,
    aspect="SIMPLE",
    number="sg",
    negative=False,
    question=False,
):

    from . import generate_x39_suite as x39
    from . import x39_copula as copula

    if language not in {"fr", "en"}:
        return _hold("LANGUAGE_INVALID")

    if aspect not in {
        "SIMPLE", "PAST", "PERFECT", "PROGRESSIVE",
    }:
        return _hold("ASPECT_INVALID")

    if number not in {"sg", "pl"}:
        return _hold("NUMBER_INVALID")

    if type(seed) is not int:
        return _hold("SEED_INVALID")

    if type(negative) is not bool or type(question) is not bool:
        return _hold("POLARITY_OR_QUESTION_INVALID")

    rng = Random(seed)

    tree = x39.forge.build_tree(
        "subject_predicate",
        language,
        rng,
    )

    tree["type"] = "SIMPLE"
    tree["clauses"] = tree["clauses"][:1]

    tree["aspect"] = aspect
    tree["voice"] = "ACTIVE"
    tree["complement"] = "PREDICATIVE"
    tree["polarity"] = (
        "NEGATIVE" if negative else "POSITIVE"
    )
    tree["question"] = question
    tree["predicate_form"] = "ADJECTIVE"

    clause = tree["clauses"][0]
    clause["subject"]["number"] = number

    for key in (
        "aspect", "voice", "complement",
        "polarity", "question",
    ):
        clause["predicate"][key] = tree[key]

    # Execute the original X39 copular mechanism.
    text, feature = copula.copular_clause(
        tree,
        clause,
        rng,
        x39._base_realize_clause,
    )

    realized = copula.analyze_surface(
        text,
        feature,
        language,
    )

    if realized != aspect:
        return _hold("REQUESTED_ASPECT_NOT_REALIZED")

    for key in (
        "subject_span",
        "head_span",
        "finite_auxiliary_span",
    ):
        a, b = feature[key]

        if not 0 <= a < b <= len(text):
            return _hold("SOURCE_SPAN_INVALID")

    x39.integrity(text)

    return native._envelope(
        "NATIVE_X39_COPULAR_REALIZATION",
        {
            "tree": tree,
            "text": text,
            "features": feature,
            "requested_aspect": aspect,
            "realized_aspect": realized,
            "surface_aspect_match": True,
            "parser_mastery_certified": False,
            "historical_exam_equivalence": False,
        },
    )
