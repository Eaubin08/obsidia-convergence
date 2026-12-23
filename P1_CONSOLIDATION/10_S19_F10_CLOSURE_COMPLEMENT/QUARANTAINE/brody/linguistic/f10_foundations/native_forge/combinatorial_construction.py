
"""Native combinatorial constructions from X21/X29.

Historical development structure, not frozen exam replay.
"""

from copy import deepcopy
from itertools import product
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


def _engine(version):

    if version == "X21":

        from . import x21_forge_final_v3

        return x21_forge_final_v3

    if version == "X29":

        from . import generate_x29_suite

        return generate_x29_suite


    if version == "X24":

        from . import generate_x24_suite

        return generate_x24_suite

    if version == "X28":

        from . import generate_x28_suite

        return generate_x28_suite


    if version == "X39":

        from . import generate_x39_suite

        return generate_x39_suite

    raise ValueError("UNKNOWN_NATIVE_VERSION")


def describe_native_cell_contracts(
    *,
    version="X29",
):

    engine = _engine(version)

    from .x21_hold_contracts_v1 import (
        contract_oracle_inventory,
    )

    # Reconstruct the original cell identities,
    # independently of historical examination seeds.

    individual = [
        {
            "cell_id": f"{family}|{lang}|S{series}",
            "family": family,
            "language": lang,
            "series": series,
            "historical_family_status": (
                "HOLD"
                if family in engine.HOLD
                else "SCORABLE"
            ),
        }
        for family, lang, series in product(
            engine.FAMILIES,
            ("fr", "en"),
            (1, 2, 3),
        )
    ]

    crossed = [
        {
            "cell_id": f"depth{depth}|{lang}|S{series}",
            "composition_depth": depth,
            "language": lang,
            "series": series,
            "complete_interaction_oracle": "HOLD",
        }
        for depth, lang, series in product(
            (2, 3, 4),
            ("fr", "en"),
            (1, 2, 3),
        )
    ]

    return native._envelope(
        "NATIVE_COMBINATORIAL_CELL_CONTRACTS",
        {
            "version": version,
            "families": list(engine.FAMILIES),
            "composable_families": list(
                engine.COMPOSABLE
            ),
            "historical_hold_families": sorted(
                engine.HOLD
            ),
            "individual_cells": individual,
            "crossed_cells": crossed,
            "individual_cell_count": len(individual),
            "crossed_cell_count": len(crossed),
            "total_cell_count": (
                len(individual) + len(crossed)
            ),
            "hold_producer_contracts":
                contract_oracle_inventory(),
            "current_mastery_certified": False,
        },
    )


def native_cell_construction(
    *,
    family,
    language,
    seed,
    series=1,
    count=1,
    version="X29",
):

    engine = _engine(version)

    if family not in engine.FAMILIES:
        return _hold("UNKNOWN_FAMILY")

    return _construct(
        engine=engine,
        version=version,
        family=family,
        language=language,
        series=series,
        seed=seed,
        count=count,
        depth=None,
    )


def native_depth_composition(
    *,
    depth,
    language,
    seed,
    series=1,
    count=1,
    version="X29",
):

    engine = _engine(version)

    if type(depth) is not int or depth not in (2, 3, 4):
        return _hold("NATIVE_DEPTH_INVALID")

    return _construct(
        engine=engine,
        version=version,
        family=f"cross_depth_{depth}",
        language=language,
        series=series,
        seed=seed,
        count=count,
        depth=depth,
    )


def _construct(
    *,
    engine,
    version,
    family,
    language,
    series,
    seed,
    count,
    depth,
):

    if language not in {"fr", "en"}:
        return _hold("LANGUAGE_INVALID")

    if type(series) is not int or series not in (1, 2, 3):
        return _hold("SERIES_INVALID")

    if type(seed) is not int:
        return _hold("SEED_INVALID")

    if type(count) is not int or not 1 <= count <= 100:
        return _hold("COUNT_OUT_OF_RANGE")

    rng = random.Random(seed)

    rows = []
    seen_structures = set()
    seen_texts = set()

    for attempt in range(count * 256):

        if depth is None:

            tree, text, oracle = engine.make_single(
                family,
                language,
                rng,
            )

        else:

            tree, text, oracle = engine.make_cross(
                depth,
                language,
                rng,
            )

        signature = engine.signature(tree)

        if (
            signature in seen_structures
            or text in seen_texts
        ):
            continue

        status = (
            "HOLD"
            if family in engine.HOLD
            else "SCORABLE"
        )

        row = {
            "id": (
                f"{version}-DEV-{series}-{language}-"
                f"{family}-{len(rows)+1:03d}"
            ),
            "family": family,
            "language": language,
            "series": series,
            "seed": seed,
            "tree": tree,
            "tree_signature_sha256": hashlib.sha256(
                signature.encode("utf-8")
            ).hexdigest(),
            "text": text,
            "oracle": oracle,
            "family_status": status,
        }

        if depth is not None:

            row["composition_depth"] = depth

            row["mechanisms"] = list(
                tree["active_mechanisms"]
            )

        # Original historical structural validator.
        engine.forge.validate_record(row)

        seen_structures.add(signature)
        seen_texts.add(text)

        rows.append(row)

        if len(rows) == count:
            break

    if len(rows) != count:
        return _hold("NATIVE_CONSTRUCTION_POOL_EXHAUSTED")

    return native._envelope(
        "NATIVE_COMBINATORIAL_CONSTRUCTION",
        {
            "version": version,
            "family": family,
            "language": language,
            "series": series,
            "composition_depth": depth,
            "cases": rows,
            "case_count": len(rows),
            "unique_structures": len(seen_structures),
            "unique_texts": len(seen_texts),
            "development_only": True,
            "historical_exam_equivalence": False,
            "current_mastery_certified": False,
            "cross_split_disjointness_verified": False,
            "complete_interaction_certified": False,
        },
    )
