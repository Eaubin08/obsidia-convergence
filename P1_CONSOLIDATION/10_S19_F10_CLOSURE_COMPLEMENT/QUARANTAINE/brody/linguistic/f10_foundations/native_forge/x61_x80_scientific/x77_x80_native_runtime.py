
from copy import deepcopy
from collections import Counter

import random
import re

from .. import construction

from .x78_first_divergence import classify

from .x80_correction_forge import (
    gen_grammar_correction_x80,
)

from .x73_x76_native_runtime import _corpus


def _envelope(operation, payload):

    return construction._envelope(
        operation,
        {
            **payload,
            "global_certification": "HOLD",
            "method_promoted": False,
            "memory_write": False,
            "execution_authorized": False,
        }
    )


def _canonical(value):

    import json

    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    )


def _collection_delta(before, after):

    old = Counter(
        _canonical(item)
        for item in before
    )

    new = Counter(
        _canonical(item)
        for item in after
    )

    import json

    return {
        "before_count": sum(old.values()),
        "after_count": sum(new.values()),

        "preserved": [
            {
                "item": json.loads(key),
                "multiplicity": count,
            }
            for key, count in sorted(
                (old & new).items()
            )
        ],

        "removed": [
            {
                "item": json.loads(key),
                "multiplicity": count,
            }
            for key, count in sorted(
                (old - new).items()
            )
        ],

        "added": [
            {
                "item": json.loads(key),
                "multiplicity": count,
            }
            for key, count in sorted(
                (new - old).items()
            )
        ],
    }


def x77_structural_transition(
    before,
    after,
):

    if not all(
        isinstance(value, dict)
        for value in (before, after)
    ):

        raise TypeError(
            "STRUCTURAL_OBSERVATIONS_REQUIRED"
        )

    source = before.get("text")

    if (
        not isinstance(source, str)
        or not 1 <= len(source) <= 65536
        or source != after.get("text")
        or before.get("language") not in {"fr", "en"}
        or before.get("language") != after.get("language")
    ):

        raise ValueError(
            "OBSERVATION_SOURCE_DIVERGENCE"
        )

    fields = (
        "tokens",
        "groups",
        "dependencies",
        "agreements",
        "alternatives",
        "antecedent_candidates",
        "coordination_groupings",
    )

    deltas = {}

    for field in fields:

        if field not in before or field not in after:

            deltas[field] = {
                "status": "HOLD",
                "reason": "COLLECTION_NOT_OBSERVED",
            }

            continue

        old = before[field]
        new = after[field]

        if not all(
            isinstance(items, list)
            and len(items) <= 16384
            for items in (old, new)
        ):

            raise ValueError(
                "COLLECTION_INVALID:" + field
            )

        deltas[field] = _collection_delta(
            old, new
        )

    first = next(
        (
            field for field in fields
            if deltas[field].get("added")
            or deltas[field].get("removed")
        ),
        None,
    )

    return _envelope(
        "X77_STRUCTURAL_TRANSITION",
        {
            "before_sha256":
                construction._digest(before),

            "after_sha256":
                construction._digest(after),

            "deltas": deltas,

            "first_collection_difference": first,

            "comparison_kind":
                "EXACT_RECORD_MULTISET",

            "causal_origin_verified": False,

            "semantic_equivalence_verified": False,

            "regression_certified": False,
        }
    )


def x78_first_divergence(
    before,
    after,
):

    if not all(
        isinstance(value, dict)
        for value in (before, after)
    ):

        raise TypeError(
            "PAIRED_OBSERVATIONS_REQUIRED"
        )

    for field in (
        "id", "text", "language",
        "family", "contract",
    ):

        if (
            field not in before
            or field not in after
            or before[field] != after[field]
        ):

            raise ValueError(
                "PAIR_IDENTITY_DIVERGENCE:" + field
            )

    if not isinstance(
        before["contract"], dict
    ):

        raise TypeError(
            "INDEPENDENT_CONTRACT_REQUIRED"
        )

    a = deepcopy(before)
    b = deepcopy(after)

    digest_a = construction._digest(a)
    digest_b = construction._digest(b)

    try:

        layer, reason = classify(a, b)

    except (
        KeyError,
        TypeError,
        ValueError,
    ) as exc:

        return _envelope(
            "X78_FIRST_DIVERGENCE",
            {
                "status": "HOLD",
                "reason":
                    "HISTORICAL_OBSERVATION_SHAPE_INCOMPLETE",

                "error_type": type(exc).__name__,

                "detail": str(exc),
            }
        )

    if (
        construction._digest(a) != digest_a
        or construction._digest(b) != digest_b
    ):

        raise ValueError(
            "PAIRED_OBSERVATIONS_MUTATED"
        )

    return _envelope(
        "X78_FIRST_DIVERGENCE",
        {
            "status": "DIAGNOSTIC_AVAILABLE",
            "case_id": before["id"],
            "layer": layer,
            "reason": reason,
            "before_sha256": digest_a,
            "after_sha256": digest_b,
            "historical_classifier": True,
            "causal_mechanism_verified": False,
            "repair_executed": False,
        }
    )


def x79_correction_admissibility(
    text,
    language,
    contract,
):

    if (
        not isinstance(text, str)
        or not 1 <= len(text) <= 65536
        or language not in {"fr", "en"}
        or not isinstance(contract, dict)
    ):

        raise ValueError(
            "CORRECTION_CONTRACT_INVALID"
        )

    original = deepcopy(contract)

    digest = construction._digest(original)

    payload = {
        "text": text,
        "language": language,
        "contract": original,
        "contract_sha256": digest,
        "producer_executed": False,
        "independent_of_producer": True,
        "full_contract_certification": "HOLD",
    }

    # Historical X79 qualification:
    # neutral "the" + dual-number noun.

    if (
        language != "en"
        or contract.get("subtype")
            != "SUBJECT_AUXILIARY_ERROR"
        or (
            contract.get("expected_fragment"),
            contract.get("expected_replacement"),
        ) not in {
            ("is", "are"),
            ("was", "were"),
        }
    ):

        return _envelope(
            "X79_CORRECTION_ADMISSIBILITY",
            {
                **payload,
                "status": "HOLD",
                "reason":
                    "OUTSIDE_HISTORICAL_QUALIFICATION_SCOPE",
            }
        )

    parts = re.fullmatch(
        r"the ([a-z]+(?: [a-z]+)*) (is|was) [a-z]+[.?!]",
        text.casefold(),
    )

    if (
        parts is None
        or parts[2] != contract["expected_fragment"]
    ):

        return _envelope(
            "X79_CORRECTION_ADMISSIBILITY",
            {
                **payload,
                "status": "HOLD",
                "reason":
                    "HISTORICAL_WRITTEN_PATTERN_NOT_MATCHED",
            }
        )

    head = parts[1].split()[-1]

    connection = _corpus()

    try:

        rows = connection.execute(
            """
            SELECT DISTINCT
                surface_form,
                lemma,
                pos,
                number,
                source_id
            FROM inflections
            WHERE lang=?
              AND surface_form=?
              AND lower(pos)=?
            """,
            ("en", head, "noun"),
        ).fetchall()

    finally:

        connection.close()

    lexical_evidence = [
        {
            "surface_form": row[0],
            "lemma": row[1],
            "pos": row[2],
            "number": row[3],
            "source_id": row[4],
        }
        for row in rows
    ]

    numbers = {
        row["number"]
        for row in lexical_evidence
        if row["number"]
    }

    ambiguous = {"sg", "pl"} <= numbers

    if ambiguous:

        reason = (
            "INTENDED_NOUN_NUMBER_NOT_DISAMBIGUATED_BY_WRITTEN_CONTEXT"
        )

    elif not rows:

        reason = "NOMINAL_ATTESTATION_MISSING"

    else:

        reason = (
            "DUAL_NUMBER_OBJECTION_NOT_OBSERVED"
        )

    return _envelope(
        "X79_CORRECTION_ADMISSIBILITY",
        {
            **payload,
            "status": "HOLD",
            "reason": reason,
            "nominal_head": head,
            "lexical_evidence": lexical_evidence,
            "observed_numbers": sorted(numbers),
            "dual_number_ambiguity": ambiguous,
            "correction_contract_rejected_as_underspecified":
                ambiguous,
            "number_selected": None,
            "correction_authorized": False,
        }
    )


def x80_fresh_correction_contracts(
    seed,
    series=1,
    language="en",
    excluded_texts=None,
    limit=100,
):

    if language != "en":

        raise ValueError(
            "X80_FR_GENERATOR_NOT_RECONNECTED"
        )

    if (
        type(seed) is not int
        or not 0 <= seed <= 2**64 - 1
        or type(series) is not int
        or series not in {1, 2, 3}
        or type(limit) is not int
        or not 1 <= limit <= 100
    ):

        raise ValueError(
            "GENERATION_PARAMETERS_INVALID"
        )

    if excluded_texts is None:
        excluded_texts = []

    if (
        not isinstance(excluded_texts, list)
        or len(excluded_texts) > 2048
        or any(
            not isinstance(text, str)
            or len(text) > 4096
            for text in excluded_texts
        )
    ):

        raise ValueError(
            "EXCLUSION_INVENTORY_INVALID"
        )

    excluded = {
        text.casefold()
        for text in excluded_texts
    }

    seen = set(excluded)

    # Bound historical random retry loops.
    # This retains the original generation body,
    # but limits its access to random draws.

    class BoundedRandom(random.Random):

        def __init__(self, value):
            super().__init__(value)
            self.draws = 0

        def choice(self, values):

            self.draws += 1

            if self.draws > 20000:

                raise RuntimeError(
                    "GENERATOR_DRAW_BUDGET_EXCEEDED"
                )

            return super().choice(values)

    rng = BoundedRandom(seed)

    try:

        rows = gen_grammar_correction_x80(
            language,
            series,
            rng,
            seen,
        )

    except RuntimeError as exc:

        if str(exc) != (
            "GENERATOR_DRAW_BUDGET_EXCEEDED"
        ):
            raise

        return _envelope(
            "X80_FRESH_CORRECTION_CONTRACTS",
            {
                "status": "HOLD",
                "reason": str(exc),
                "producer_executed": False,
                "historical_campaign_executed": False,
            }
        )

    surfaces = [
        row["text"].casefold()
        for row in rows
    ]

    if (
        len(surfaces) != len(set(surfaces))
        or set(surfaces) & excluded
    ):

        raise ValueError(
            "GENERATED_CONTRACT_COLLISION"
        )

    rows = rows[:limit]

    return _envelope(
        "X80_FRESH_CORRECTION_CONTRACTS",
        {
            "status": "REFERENCE_AVAILABLE",
            "language": language,
            "series": series,
            "seed": seed,
            "contracts": rows,
            "contract_count": len(rows),
            "contracts_sha256":
                construction._digest(rows),

            "historical_generator_body": True,

            "declared_exclusions_respected": True,

            "globally_unseen_verified": False,

            "independent_of_producer": True,

            "producer_executed": False,

            "historical_campaign_executed": False,
        }
    )
