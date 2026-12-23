
"""Persistent observations influence traversal order.

No probability of truth is inferred.
No relation becomes admissible through popularity.
Historical observations are categorical terrain signals.
"""

from collections import defaultdict


MAX_RELATIONS = 4096


def build_stigmergic_terrain(
    historical_context,
    known_relation_ids,
):

    known = set(known_relation_ids)

    if len(known) > MAX_RELATIONS:

        raise ValueError("TERRAIN_RELATION_BUDGET_EXCEEDED")

    if not isinstance(historical_context, dict):

        return {}

    if historical_context.get("status") != (
        "PERSISTED_STIGMERGIC_CONTEXT_AVAILABLE"
    ):

        return {}

    observations = historical_context.get(
        "observations",
        [],
    )

    if not isinstance(observations, list):

        raise TypeError("HISTORICAL_OBSERVATIONS_INVALID")

    if len(observations) > 4096:

        raise ValueError("HISTORICAL_OBSERVATION_BUDGET")

    terrain = defaultdict(
        lambda: {

            "explored": False,

            "foraged": False,

            "observed_unconfirmed": False,
        }
    )

    for event in observations:

        if not isinstance(event, dict):

            continue

        rid = event.get("relation_id")

        if rid not in known:

            continue

        if event.get("decision_authority") != (
            "KX108_ONLY"
        ):

            continue

        role = event.get("role")

        if role == "ANT_EXPLORER":

            terrain[rid]["explored"] = True

        elif role == "BEE_FORAGER":

            terrain[rid]["foraged"] = True

        elif role == "BEE_OBSERVER_NOT_CONFIRMED":

            terrain[rid][
                "observed_unconfirmed"
            ] = True

    return dict(terrain)


def classify_relation(relation_id, terrain):

    signal = terrain.get(relation_id)

    if not signal:

        return "UNOBSERVED_IN_LOADED_TERRAIN"

    if signal.get("foraged") is True:

        return "PREVIOUSLY_FORAGED"

    if (

        signal.get("explored") is True

        or signal.get("observed_unconfirmed") is True
    ):

        return "PREVIOUSLY_EXPLORED"

    return "UNOBSERVED_IN_LOADED_TERRAIN"


def exploration_mode(worker_index, depth):

    if (worker_index + depth) % 2 == 0:

        return "EXPLORE"

    return "EXPLOIT"


def order_admissible_edges(
    edges,
    terrain,
    mode,
):

    if mode not in {
        "EXPLORE",
        "EXPLOIT",
    }:

        raise ValueError("STIGMERGIC_MODE_INVALID")

    # Preserve the original ordering in the absence
    # of historical observations.

    baseline = sorted(edges)

    if not terrain:

        return baseline

    ranks = {

        "EXPLORE": {

            "UNOBSERVED_IN_LOADED_TERRAIN": 0,

            "PREVIOUSLY_EXPLORED": 1,

            "PREVIOUSLY_FORAGED": 2,
        },

        "EXPLOIT": {

            "PREVIOUSLY_FORAGED": 0,

            "PREVIOUSLY_EXPLORED": 1,

            "UNOBSERVED_IN_LOADED_TERRAIN": 2,
        },
    }

    def priority(edge):

        target, relation_id = edge

        category = classify_relation(
            relation_id,
            terrain,
        )

        return (

            ranks[mode][category],

            target,

            relation_id,
        )

    return sorted(
        baseline,
        key=priority,
    )



def reconcile_stigmergic_observation_identity(
    historical_observations,
    current_observations,
):

    import hashlib
    import json

    def digest(value):

        return hashlib.sha256(
            json.dumps(
                value,
                sort_keys=True,
                ensure_ascii=False,
                allow_nan=False,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()

    def hold(reason):

        return {
            "status": "HOLD",
            "reason": reason,
            "decision_authority": "KX108_ONLY",
            "memory_write": False,
            "execution_authorized": False,
        }

    if not isinstance(historical_observations, list):
        return hold("HISTORICAL_OBSERVATION_LIST_REQUIRED")

    if not isinstance(current_observations, list):
        return hold("CURRENT_OBSERVATION_LIST_REQUIRED")

    if (
        len(historical_observations)
        + len(current_observations)
        > 16384
    ):
        return hold("STIGMERGIC_OBSERVATION_BUDGET")

    historical = {}
    current = {}

    for rows, target in (
        (historical_observations, historical),
        (current_observations, current),
    ):

        for row in rows:

            if not isinstance(row, dict):
                return hold("STIGMERGIC_OBSERVATION_INVALID")

            actor = row.get("actor_id")
            relation = row.get("relation_id")
            role = row.get("role")

            if not all(
                isinstance(value, str) and value
                for value in (actor, relation, role)
            ):
                return hold("STIGMERGIC_IDENTITY_INCOMPLETE")

            identifier = digest({
                "actor_id": actor,
                "relation_id": relation,
                "role": role,
            })

            target.setdefault(
                identifier,
                [],
            ).append(digest(row))

    previous = set(historical)
    observed = set(current)

    repeated = sorted(previous & observed)
    novel = sorted(observed - previous)

    body = {

        "historical_identity_count":
            len(previous),

        "current_identity_count":
            len(observed),

        "repeated_observation_identities":
            repeated,

        "previously_unseen_observation_identities":
            novel,

        "historical_observation_hashes":
            historical,

        "current_observation_hashes":
            current,

        "repeated_observations_as_new_proofs":
            False,

        "new_observation_as_verified_fact":
            False,

        "actor_identity_preserved":
            True,

        "role_identity_preserved":
            True,

        "relation_identity_preserved":
            True,
    }

    return {

        "status":
            "STIGMERGIC_IDENTITY_CONTINUITY_AVAILABLE",

        "body":
            body,

        "continuity_sha256":
            digest(body),

        "decision_authority":
            "KX108_ONLY",

        "memory_write":
            False,

        "execution_authorized":
            False,

        "method_promotion":
            False,
    }
