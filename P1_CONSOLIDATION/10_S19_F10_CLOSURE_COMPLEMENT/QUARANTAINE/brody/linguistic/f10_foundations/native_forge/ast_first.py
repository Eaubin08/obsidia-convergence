
"""Source-bound AST-first construction for F10 X15/X17/X18."""

from copy import deepcopy
import hashlib
import random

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


def describe_ast_first_families():

    from . import x18_forge as engine

    return native._envelope(
        "NATIVE_AST_FIRST_FAMILY_CONTRACTS",
        {
            "families": list(engine.FAMILIES),
            "historical_hold_families": sorted(engine.HOLD),
            "oracle_contracts": deepcopy(engine.ORACLE_AUDIT),
            "family_count": len(engine.FAMILIES),
            "current_mastery_certified": False,
        },
    )


def native_double_span_construction(
    *,
    family,
    index,
):

    from . import x15_forge as engine

    if not isinstance(family, str):
        return _hold("FAMILY_REQUIRED")

    if type(index) is not int or index < 0:
        return _hold("INDEX_INVALID")

    if not (
        family.startswith("EN_")
        or family.startswith("FR_")
    ):
        return _hold("LANGUAGE_FAMILY_INVALID")

    # Accept only family names occurring in the
    # historical English/French construction functions.

    import ast
    import inspect

    language_function = (
        engine.english_case
        if family.startswith("EN_")
        else engine.french_case
    )

    tree = ast.parse(
        inspect.getsource(language_function)
    )

    known = {
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and node.value.startswith(("EN_", "FR_"))
    }

    if family not in known:
        return _hold("HISTORICAL_FAMILY_NOT_EXPLICIT")

    pairs = engine.all_pairs(family)

    if index >= len(pairs):
        return _hold("INDEX_OUT_OF_RANGE")

    result = engine.build_case(
        family,
        pairs[index],
    )

    return native._envelope(
        "NATIVE_X15_DOUBLE_SPAN_CONSTRUCTION",
        {
            "family": family,
            "index": index,
            "case": result,
            "historical_pool_size": len(pairs),
            "oracle_verified_against_parser": False,
        },
    )


def native_ast_first_construction(
    *,
    family,
    language,
    seed,
    version="X18",
    count=1,
):

    from . import x17_forge
    from . import x18_forge

    engines = {
        "X17": x17_forge,
        "X18": x18_forge,
    }

    if version not in engines:
        return _hold("UNKNOWN_AST_FIRST_VERSION")

    engine = engines[version]

    if family not in engine.FAMILIES:
        return _hold("UNKNOWN_AST_FIRST_FAMILY")

    if language not in {"fr", "en"}:
        return _hold("LANGUAGE_INVALID")

    if type(seed) is not int:
        return _hold("SEED_INVALID")

    if type(count) is not int or not 1 <= count <= 32:
        return _hold("COUNT_OUT_OF_RANGE")

    rng = random.Random(seed)

    rows = []
    seen = set()

    for attempt in range(count * 128):

        tree = engine.build_tree(
            family,
            language,
            rng,
        )

        signature = engine.signature(tree)

        if signature in seen:
            continue

        text, oracle = engine.compose(
            tree,
            rng,
        )

        row = {
            "id": f"{version}-NATIVE-{language}-{len(rows)+1:03d}",
            "family": family,
            "language": language,
            "seed": seed,
            "tree": tree,
            "tree_signature_sha256": hashlib.sha256(
                signature.encode("utf-8")
            ).hexdigest(),
            "text": text,
            "oracle": oracle,
            "family_status": (
                "HOLD"
                if family in engine.HOLD
                else "SCORABLE"
            ),
        }

        engine.validate_record(row)

        seen.add(signature)
        rows.append(row)

        if len(rows) == count:
            break

    if len(rows) != count:
        return _hold("NATIVE_AST_POOL_EXHAUSTED")

    return native._envelope(
        "NATIVE_AST_FIRST_CONSTRUCTION",
        {
            "version": version,
            "family": family,
            "cases": rows,
            "historical_family_status": rows[0]["family_status"],
            "current_mastery_certified": False,
            "historical_final_exam_executed": False,
        },
    )


def native_ast_cross_composition(
    *,
    language,
    seed,
    count=1,
    version="X18",
):

    from . import x17_forge
    from . import x18_forge

    engines = {
        "X17": x17_forge,
        "X18": x18_forge,
    }

    if version not in engines:
        return _hold("UNKNOWN_AST_FIRST_VERSION")

    engine = engines[version]

    if language not in {"fr", "en"}:
        return _hold("LANGUAGE_INVALID")

    if type(seed) is not int:
        return _hold("SEED_INVALID")

    if type(count) is not int or not 1 <= count <= 32:
        return _hold("COUNT_OUT_OF_RANGE")

    rng = random.Random(seed)

    rows = []
    seen = set()

    for attempt in range(count * 256):

        tree = engine.build_tree(
            "cross_composition",
            language,
            rng,
        )

        # Exact mechanism-count rule from the
        # historical X17/X18 generate_cross functions.

        features = sum((
            tree["type"] != "SIMPLE",
            tree["aspect"] != "SIMPLE",
            tree["complement"] != "NONE",
            tree["polarity"] == "NEGATIVE",
            tree["voice"] == "PASSIVE",
            tree["question"],
        ))

        if features < 2:
            continue

        signature = engine.signature(tree)

        if signature in seen:
            continue

        text, oracle = engine.compose(
            tree,
            rng,
        )

        row = {
            "id": f"{version}-CROSS-NATIVE-{language}-{len(rows)+1:03d}",
            "family": "cross_composition",
            "language": language,
            "seed": seed,
            "tree": tree,
            "tree_signature_sha256": hashlib.sha256(
                signature.encode("utf-8")
            ).hexdigest(),
            "text": text,
            "oracle": oracle,
            "family_status": "SCORABLE",
            "combined_mechanism_count": features,
        }

        engine.validate_record(row)

        seen.add(signature)
        rows.append(row)

        if len(rows) == count:
            break

    if len(rows) != count:
        return _hold("NATIVE_CROSS_POOL_EXHAUSTED")

    return native._envelope(
        "NATIVE_AST_CROSS_COMPOSITION",
        {
            "version": version,
            "cases": rows,
            "minimum_combined_mechanisms": 2,
            "case_count": len(rows),
            "historical_exam_equivalence": False,
            "current_mastery_certified": False,
            "historical_final_exam_executed": False,
        },
    )
