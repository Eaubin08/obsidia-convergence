
from copy import deepcopy
import hashlib
import random

from .. import construction

from .x71_context_scenes import (
    scene,
    validate_scene,
)

from .x71_plan_primitives import (
    mechanisms,
    signature,
)

from .x66_x68_native_bridge import (
    x68_contextual_antecedents,
)


MODES = {
    "unique",
    "ambiguous",
    "no_inventory",
    "open_inventory",
}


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


def _scene(language, seed, mode):

    if language not in {"fr", "en"}:

        raise ValueError(
            "LANGUAGE_UNSUPPORTED"
        )

    if (
        type(seed) is not int
        or not 0 <= seed <= 2**64 - 1
    ):

        raise ValueError(
            "SEED_INVALID"
        )

    if mode not in MODES:

        raise ValueError(
            "CONTEXT_MODE_UNSUPPORTED"
        )

    if not __debug__:

        raise ValueError(
            "HISTORICAL_ASSERTIONS_DISABLED"
        )

    rng = random.Random(seed)

    result = scene(
        language,
        rng,
        mode,
    )

    validate_scene(result)

    return result


def x71_independent_context_scene(
    language,
    seed,
    mode="unique",
):

    reference = _scene(
        language,
        seed,
        mode,
    )

    return _envelope(
        "X71_INDEPENDENT_CONTEXT_SCENE",
        {
            "status": "REFERENCE_AVAILABLE",
            "scene": reference,
            "scene_sha256":
                construction._digest(reference),
            "language": language,
            "seed": seed,
            "mode": mode,
            "reference_before_producer": True,
            "synthetic_context": True,
            "real_world_fact_established": False,
            "producer_executed": False,
        },
    )


def x71_context_scene_evaluate(
    language,
    seed,
    mode="unique",
):

    reference = _scene(
        language,
        seed,
        mode,
    )

    digest = construction._digest(
        reference
    )

    oracle = deepcopy(
        reference["oracle"]
    )

    # No oracle field is passed to the producer.

    observed = x68_contextual_antecedents(
        turns=deepcopy(reference["turns"]),
        current_text=reference["query"],
        language=language,
        scope_id=reference["scope_id"],
        inventory_complete=reference[
            "inventory_complete"
        ],
    )

    if (
        not isinstance(observed, dict)
        or observed.get("schema")
            != "F10_NATIVE_CONSTRUCTION_V1"
        or observed.get("decision_authority")
            != "KX108_ONLY"
        or observed.get("memory_write")
            is not False
        or observed.get("execution_authorized")
            is not False
        or observed.get("verified_fact")
            is not False
    ):

        raise ValueError(
            "CONTEXT_ENVELOPE_INVALID"
        )

    outer = observed.get("result")

    if not isinstance(outer, dict):

        return _envelope(
            "X71_CONTEXT_SCENE_EVALUATE",
            {
                "status": "HOLD",
                "reason": "CONTEXT_RESULT_UNAVAILABLE",
                "scene": reference,
                "observed": observed,
            },
        )

    result = outer.get("result")

    if not isinstance(result, dict):

        return _envelope(
            "X71_CONTEXT_SCENE_EVALUATE",
            {
                "status": "HOLD",
                "reason": "CONTEXT_BINDINGS_UNAVAILABLE",
                "scene": reference,
                "observed": observed,
            },
        )

    # Reuse the historical X68 independent
    # evaluator rather than fabricate a new
    # reference-binding schema.

    from .x68_independent_contract import (
        evaluate_context,
    )

    calls = []

    def replay_observation(
        turns,
        *,
        current_text,
        language,
        scope_id,
        inventory_complete,
    ):

        if (
            turns != reference["turns"]
            or current_text != reference["query"]
            or language != expected_language
            or scope_id != reference["scope_id"]
            or inventory_complete
                != reference["inventory_complete"]
        ):

            raise ValueError(
                "HISTORICAL_EVALUATOR_REQUEST_DIVERGENCE"
            )

        calls.append(True)

        return deepcopy(result)

    expected_language = language

    case = {
        **deepcopy(reference),
        "id": "X71_SCENE_" + str(seed),
        "kind": "context",
        "language": language,
        "text": reference["query"],
        "oracle": oracle,
    }

    status, cause = evaluate_context(
        case,
        replay_observation,
    )

    if not calls:

        raise ValueError(
            "CONTEXT_OBSERVATION_NOT_CONSUMED"
        )

    if construction._digest(reference) != digest:

        raise ValueError(
            "INDEPENDENT_REFERENCE_MUTATED"
        )

    return _envelope(
        "X71_CONTEXT_SCENE_EVALUATE",
        {
            "status": status,
            "cause": cause,
            "scene": reference,
            "scene_sha256": digest,
            "observed_context": result,
            "oracle_before_producer": True,
            "oracle_supplied_to_producer": False,
            "synthetic_context": True,
            "semantic_resolution": False,
            "full_family_certification": "HOLD",
        },
    )


def x71_grammatical_plan_signature(tree):

    if not isinstance(tree, dict):

        raise TypeError(
            "GRAMMATICAL_TREE_REQUIRED"
        )

    clauses = tree.get("clauses")

    if (
        not isinstance(clauses, list)
        or not 1 <= len(clauses) <= 32
    ):

        raise ValueError(
            "CLAUSE_COUNT_INVALID"
        )

    for clause in clauses:

        if (
            not isinstance(clause, dict)
            or not isinstance(
                clause.get("subject"), dict
            )
            or not isinstance(
                clause.get("predicate"), dict
            )
        ):

            raise ValueError(
                "GRAMMATICAL_CLAUSE_INVALID"
            )

    tree = deepcopy(tree)

    identity = signature(tree)

    if len(identity) > 262144:

        raise ValueError(
            "GRAMMATICAL_TREE_BUDGET"
        )

    inventory = sorted(
        mechanisms(tree)
    )

    return _envelope(
        "X71_GRAMMATICAL_PLAN_SIGNATURE",
        {
            "status": "SIGNATURE_AVAILABLE",
            "tree": tree,
            "canonical_signature": identity,
            "signature_sha256": hashlib.sha256(
                identity.encode("utf-8")
            ).hexdigest(),
            "mechanisms": inventory,
            "mechanism_count": len(inventory),
            "clause_count": len(clauses),
            "structural_identity_only": True,
            "semantic_equivalence_verified": False,
            "candidate_selection": None,
        },
    )
