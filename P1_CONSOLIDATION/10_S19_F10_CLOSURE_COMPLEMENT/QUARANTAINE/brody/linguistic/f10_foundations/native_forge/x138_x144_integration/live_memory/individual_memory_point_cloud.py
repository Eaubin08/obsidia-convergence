
"""Individual structural memory points.

This feature space is distinct from the historical
global cognitive 21D selector and the 34-tree space.

Missing measurements remain None.
No synthetic geometry or semantic equivalence.
"""

from pathlib import Path
from collections import defaultdict
import hashlib
import json

from .multidimensional_memory import relation_identity
from .automatic_tree_bindings import load_native_tree_registry


HERE = Path(__file__).resolve().parent
SCHEMA_HASH = "802a140c4a25cd857f7b690062bd6937fe70c16eb13d17ee94348a03917c01b7"

MAX_NODES = 128
MAX_LINKS = 4096
MAX_EVENTS = 128


def _digest(value):

    return hashlib.sha256(
        json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()


def _hold(reason, **details):

    return {
        "status": "HOLD",
        "reason": reason,
        **details,
        "decision_authority": "KX108_ONLY",
        "execution_authorized": False,
        "memory_write": False,
        "knowledge_admission": False,
    }


def load_point_schema():

    raw = (
        HERE / "INDIVIDUAL_MEMORY_POINT_SCHEMA.json"
    ).read_bytes()

    if hashlib.sha256(raw).hexdigest() != SCHEMA_HASH:
        raise ValueError("MEMORY_POINT_SCHEMA_HASH_FAILURE")

    return json.loads(raw)


def _tree_vectors(entities, associations):

    vectors = {
        entity: [None] * 34
        for entity in entities
    }

    domains = defaultdict(set)
    references = defaultdict(set)

    if not isinstance(associations, dict):
        return vectors, domains, references

    if associations.get("status") != (
        "TREE_BINDING_CANDIDATES_AVAILABLE"
    ):
        return vectors, domains, references

    registry = {
        row["id"]: row
        for row in load_native_tree_registry()
    }

    rows = associations.get("bindings", [])

    if not isinstance(rows, list) or len(rows) > 512:
        raise ValueError("TREE_ASSOCIATION_BUDGET_INVALID")

    for row in rows:

        if not isinstance(row, dict):
            continue

        entity = row.get("entity")
        tree_id = row.get("tree_id")
        reference = row.get("evidence_ref")

        if not isinstance(entity, str):
            continue

        if entity not in entities:
            continue

        if type(tree_id) is not int:
            continue

        if tree_id not in registry:
            continue

        if reference not in entities[entity]["proofs"]:
            continue

        # A recorded association is not a measured
        # native activation value.

        vectors[entity][tree_id - 1] = 1

        domains[entity].add(
            registry[tree_id]["domain"]
        )

        references[entity].add(reference)

    return vectors, domains, references


# ==================================================
# STRUCTURAL POINT CONSTRUCTION
# ==================================================

def build_individual_memory_point_cloud(
    activation_context,
    swarm_cycle=None,
    persistent_context=None,
    tree_associations=None,
    global_point_cloud=None,
):

    try:

        if not isinstance(activation_context, dict):
            return _hold("FRACTAL_ACTIVATION_REQUIRED")

        if activation_context.get("status") != (
            "ACTIVE_FRACTAL_CONTEXT_AVAILABLE"
        ):
            return _hold("ACTIVE_FRACTAL_CONTEXT_REQUIRED")

        schema = load_point_schema()

        graph = activation_context["active_graph"]
        layer = graph["active_layer"]

        nodes = layer["nodes"]
        links = layer["links"]
        seeds = set(layer["seed_entities"])

        if not isinstance(nodes, dict):
            return _hold("NODE_MAPPING_REQUIRED")

        if len(nodes) > MAX_NODES:
            return _hold("NODE_BUDGET_EXCEEDED")

        if not isinstance(links, list):
            return _hold("RELATION_LIST_REQUIRED")

        if len(links) > MAX_LINKS:
            return _hold("RELATION_BUDGET_EXCEEDED")

        entities = {}

        for entity, depth in nodes.items():

            if not isinstance(entity, str):
                return _hold("NODE_IDENTIFIER_INVALID")

            if type(depth) is not int or depth < 0:
                return _hold("NODE_DEPTH_INVALID")

            entities[entity] = {
                "depth": depth,
                "incoming": set(),
                "outgoing": set(),
                "incident": set(),
                "types": set(),
                "proofs": set(),
                "strong": set(),
                "medium": set(),
                "weak": set(),
                "uncertain": set(),
                "bidirectional": set(),
                "neighbors": set(),
                "ants": set(),
                "bees": set(),
                "observers": set(),
                "historical_explored": set(),
                "historical_foraged": set(),
                "historical_unconfirmed": set(),
            }

        relation_index = {}

        directions_forward = {
            "->", "→", "FORWARD",
        }

        directions_reverse = {
            "<-", "←", "REVERSE",
        }

        directions_both = {
            "<->", "↔", "BIDIRECTIONAL",
        }

        for link in links:

            if link.get("governance") != "KX108_ONLY":
                continue

            if link.get("type") in {
                "CONFLICT", "HYPOTHETICAL",
            }:
                continue

            source = link["source"]
            target = link["target"]

            if source not in entities or target not in entities:
                continue

            direction = link["direction"]

            if direction not in (
                directions_forward
                | directions_reverse
                | directions_both
            ):
                continue

            rid = relation_identity(link)

            relation_index[rid] = link

            for entity, neighbor in (
                (source, target),
                (target, source),
            ):

                row = entities[entity]

                row["incident"].add(rid)
                row["types"].add(link["type"])
                row["proofs"].add(link["evidence"])

                strength = link["strength"].casefold()

                if strength in {
                    "strong", "medium", "weak", "uncertain",
                }:
                    row[strength].add(rid)

                if direction in directions_both:
                    row["bidirectional"].add(rid)

            if direction in directions_forward | directions_both:

                entities[source]["outgoing"].add(rid)
                entities[target]["incoming"].add(rid)
                entities[source]["neighbors"].add(target)

            if direction in directions_reverse | directions_both:

                entities[target]["outgoing"].add(rid)
                entities[source]["incoming"].add(rid)
                entities[target]["neighbors"].add(source)

        # ==============================================
        # CURRENT EXECUTED WORKER OBSERVATIONS
        # ==============================================

        current_measured = (
            isinstance(swarm_cycle, dict)
            and swarm_cycle.get("status") in {
                "LOCAL_SWARM_EXPLORATION_EXECUTED",
                "NO_TRAVERSABLE_RELATION",
            }
        )

        if current_measured:

            events = swarm_cycle.get(
                "observation_events", []
            )

            if not isinstance(events, list):
                return _hold("SWARM_EVENT_LIST_INVALID")

            if len(events) > MAX_EVENTS:
                return _hold("SWARM_EVENT_BUDGET_EXCEEDED")

            roles = {
                "ANT_EXPLORER": "ants",
                "BEE_FORAGER": "bees",
                "BEE_OBSERVER_NOT_CONFIRMED": "observers",
            }

            for event in events:

                if event.get("decision_authority") != (
                    "KX108_ONLY"
                ):
                    continue

                rid = event.get("relation_id")
                actor = event.get("actor_id")
                role = roles.get(event.get("role"))

                if rid not in relation_index or role is None:
                    continue

                if not isinstance(actor, str) or not actor:
                    continue

                link = relation_index[rid]

                if event.get("evidence_ref") != link["evidence"]:
                    continue

                for entity in {
                    link["source"], link["target"],
                }:
                    entities[entity][role].add(actor)

        # ==============================================
        # PERSISTED OBSERVATIONS
        # ==============================================

        historical = {}

        if isinstance(persistent_context, dict):

            historical = persistent_context.get(
                "previous_observations", {}
            )

        historical_measured = (
            isinstance(historical, dict)
            and historical.get("status") in {
                "PERSISTED_STIGMERGIC_CONTEXT_AVAILABLE",
                "NO_MATCHING_PERSISTED_OBSERVATION",
            }
        )

        if historical_measured:

            events = historical.get("observations", [])

            if not isinstance(events, list):
                return _hold("HISTORICAL_EVENT_LIST_INVALID")

            if len(events) > 4096:
                return _hold("HISTORICAL_EVENT_BUDGET_EXCEEDED")

            roles = {
                "ANT_EXPLORER": "historical_explored",
                "BEE_FORAGER": "historical_foraged",
                "BEE_OBSERVER_NOT_CONFIRMED":
                    "historical_unconfirmed",
            }

            for event in events:

                if event.get("decision_authority") != (
                    "KX108_ONLY"
                ):
                    continue

                rid = event.get("relation_id")
                field = roles.get(event.get("role"))

                if rid not in relation_index or field is None:
                    continue

                link = relation_index[rid]

                if event.get("evidence_ref") != link["evidence"]:
                    continue

                for entity in {
                    link["source"], link["target"],
                }:
                    entities[entity][field].add(rid)

        # ==============================================
        # NATIVE TREE ASSOCIATION SPACE
        # ==============================================

        tree_vectors, tree_domains, tree_refs = _tree_vectors(
            entities,
            tree_associations,
        )

        trees_measured = (
            isinstance(tree_associations, dict)
            and tree_associations.get("status") in {
                "TREE_BINDING_CANDIDATES_AVAILABLE",
                "NO_NATIVE_TREE_ASSOCIATION",
            }
        )

        point_cloud = []

        for entity in sorted(entities):

            row = entities[entity]

            unconfirmed = row["observers"] - row["bees"]

            historical_unconfirmed = (
                row["historical_unconfirmed"]
                - row["historical_foraged"]
            )

            vector = [
                row["depth"],
                len(row["incoming"]),
                len(row["outgoing"]),
                len(row["incident"]),
                len(row["types"]),
                len(row["proofs"]),
                len(row["strong"]),
                len(row["medium"]),
                len(row["weak"]),
                len(row["uncertain"]),
                len(row["bidirectional"]),

                len(row["ants"])
                    if current_measured else None,

                len(row["bees"])
                    if current_measured else None,

                len(unconfirmed)
                    if current_measured else None,

                len(row["historical_explored"])
                    if historical_measured else None,

                len(row["historical_foraged"])
                    if historical_measured else None,

                len(historical_unconfirmed)
                    if historical_measured else None,

                sum(
                    value == 1
                    for value in tree_vectors[entity]
                ) if trees_measured else None,

                len(tree_domains[entity])
                    if trees_measured else None,

                int(entity in seeds),
                len(row["neighbors"]),
            ]

            if len(vector) != schema["dimension_count"]:
                return _hold("INDIVIDUAL_DIMENSION_DIVERGENCE")

            if any(
                value is not None
                and (
                    type(value) is not int
                    or value < 0
                )
                for value in vector
            ):
                return _hold("INDIVIDUAL_POINT_VALUE_INVALID")

            point = {
                "entity": entity,
                "vector": vector,

                "measurement_mask": [
                    value is not None
                    for value in vector
                ],

                "relation_ids": sorted(row["incident"]),

                "proof_references": sorted(row["proofs"]),

                "tree_association_vector_34d":
                    tree_vectors[entity],

                "tree_association_domains":
                    sorted(tree_domains[entity]),

                "tree_association_references":
                    sorted(tree_refs[entity]),

                "tree_vector_representation":
                    "ASSOCIATION_MASK_NOT_ACTIVATION",

                "native_individual_activation_vector_34d":
                    None,

                "native_individual_cognitive_vector_21d":
                    None,

                "source_graph_sha256":
                    graph.get("global_map_sha256"),

                "semantic_identity_certified": False,
                "proof_authenticity_verified": False,
            }

            point["point_sha256"] = _digest(point)

            point_cloud.append(point)

        global_context_available = (
            isinstance(global_point_cloud, dict)
            and global_point_cloud.get("status") == (
                "NATIVE_21D_CONTEXT_AVAILABLE"
            )
        )

        return {
            "schema": "F10_INDIVIDUAL_MEMORY_POINT_CLOUD_V1",

            "status": (
                "INDIVIDUAL_MEMORY_POINTS_AVAILABLE"
                if point_cloud
                else "EMPTY_MEMORY_POINT_CLOUD"
            ),

            "dimensions": schema["dimensions"],

            "dimension_count": schema["dimension_count"],

            "points": point_cloud,

            "point_count": len(point_cloud),

            "cloud_sha256": _digest(point_cloud),

            "source_global_map_sha256":
                graph.get("global_map_sha256"),

            "global_native_cognitive_21d":
                global_point_cloud
                if global_context_available
                else None,

            "historical_cognitive_21d_replicated_per_node":
                False,

            "individual_native_cognitive_21d_computed":
                False,

            "tree_association_mask_is_activation":
                False,

            "arbitrary_geometric_coordinates_created":
                False,

            "missing_measurements_filled_with_zero":
                False,

            "historical_observations_as_new_votes":
                False,

            "knowledge_admission": False,

            "decision_authority": "KX108_ONLY",

            "execution_authorized": False,

            "memory_write": False,

            "method_promotion": False,
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# EXACT STRUCTURAL NEIGHBOR COMPARISON
# ==================================================

def compare_memory_points(left, right):

    if not isinstance(left, dict):
        return _hold("LEFT_POINT_REQUIRED")

    if not isinstance(right, dict):
        return _hold("RIGHT_POINT_REQUIRED")

    a = left.get("vector")
    b = right.get("vector")

    if not isinstance(a, list) or not isinstance(b, list):
        return _hold("POINT_VECTOR_REQUIRED")

    if len(a) != 21 or len(b) != 21:
        return _hold("POINT_DIMENSION_DIVERGENCE")

    schema = load_point_schema()

    comparisons = []

    for index, dimension in enumerate(
        schema["dimensions"]
    ):

        x = a[index]
        y = b[index]

        comparable = x is not None and y is not None

        if comparable and (
            type(x) is not int or type(y) is not int
        ):
            return _hold("POINT_MEASUREMENT_INVALID")

        comparisons.append({
            "dimension": dimension["name"],
            "left": x,
            "right": y,
            "comparable": comparable,
            "difference": y - x if comparable else None,
        })

    return {
        "status": "STRUCTURAL_POINT_COMPARISON_AVAILABLE",

        "left_entity": left.get("entity"),
        "right_entity": right.get("entity"),

        "dimensions": comparisons,

        "comparable_dimension_count": sum(
            row["comparable"]
            for row in comparisons
        ),

        "aggregated_distance": None,
        "arbitrary_dimension_weighting": False,
        "semantic_equivalence_inferred": False,
        "decision_authority": "KX108_ONLY",
    }



def validate_memory_point_cloud_continuity(point_cloud):

    if not isinstance(point_cloud, dict):
        return _hold("MEMORY_POINT_CLOUD_REQUIRED")

    if point_cloud.get("status") != (
        "INDIVIDUAL_MEMORY_POINTS_AVAILABLE"
    ):
        return _hold("MEMORY_POINT_CLOUD_UNAVAILABLE")

    if point_cloud.get("decision_authority") != "KX108_ONLY":
        return _hold("MEMORY_POINT_CLOUD_AUTHORITY_INVALID")

    if point_cloud.get("memory_write") is not False:
        return _hold("MEMORY_POINT_CLOUD_WRITE_BOUNDARY")

    if point_cloud.get("execution_authorized") is not False:
        return _hold("MEMORY_POINT_CLOUD_EXECUTION_BOUNDARY")

    points = point_cloud.get("points")

    if not isinstance(points, (dict, list)):
        return _hold("MEMORY_POINT_COLLECTION_INVALID")

    if point_cloud.get("cloud_sha256") != _digest(points):
        return _hold("MEMORY_POINT_CLOUD_HASH_INVALID")

    if point_cloud.get("dimension_count") != 21:
        return _hold("INDIVIDUAL_MEMORY_DIMENSION_DIVERGENCE")

    if point_cloud.get("point_count") != len(points):
        return _hold("MEMORY_POINT_COUNT_DIVERGENCE")

    if point_cloud.get(
        "historical_cognitive_21d_replicated_per_node"
    ) is not False:

        return _hold("GLOBAL_COGNITION_REPLICATED_PER_NODE")

    if point_cloud.get(
        "historical_observations_as_new_votes"
    ) is not False:

        return _hold("HISTORICAL_OBSERVATION_DOUBLE_COUNT")

    return {

        "status":
            "MEMORY_POINT_CLOUD_CONTINUITY_AVAILABLE",

        "cloud_sha256":
            point_cloud["cloud_sha256"],

        "point_count":
            len(points),

        "individual_dimensions":
            21,

        "global_cognitive_dimensions":
            34,

        "source_global_map_sha256":
            point_cloud.get("source_global_map_sha256"),

        "historical_observation_double_count":
            False,

        "individual_points_as_global_vector":
            False,

        "native_individual_cognition_certified":
            False,

        "decision_authority":
            "KX108_ONLY",

        "execution_authorized":
            False,

        "memory_write":
            False,

        "method_promotion":
            False,
    }
