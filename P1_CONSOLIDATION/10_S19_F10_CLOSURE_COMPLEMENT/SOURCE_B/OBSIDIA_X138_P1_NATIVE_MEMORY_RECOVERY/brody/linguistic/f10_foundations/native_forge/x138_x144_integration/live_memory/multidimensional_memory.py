
"""Source-bound multidimensional memory composition.

Native cognitive vector and stigmergic observations.
No invented observations.
No probabilistic averaging.
No automatic knowledge admission.
"""

from pathlib import Path
from copy import deepcopy
from collections import defaultdict
from importlib import import_module

import hashlib
import json
import math


HERE = Path(__file__).resolve().parent

BINDING_HASH = "9d1d243a2b0a3746ff7a3f88a9086dbea4869a088fc97c028f2e54dedfeb1941"

MAX_EVENTS = 128

MAX_RELATIONS = 4096

AXES = {

    1: "domain",
    2: "authority",
    3: "reversibility",
    4: "invariant_pressure",
    5: "missing_data",
    6: "proof",
    7: "temporality",
    8: "source_reliability",
    9: "resources",
    10: "trajectory",
    11: "behavior",
    12: "projection",
    13: "memory",
    14: "symbolic",
    15: "fractal",
    16: "os_reverse",
    17: "bio_coherence",
    18: "energy_cost",
    19: "path_coherence",
    20: "weak_signal_tracking",
    21: "terrain_adaptation",
}


def _digest(value):

    return hashlib.sha256(

        json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")

    ).hexdigest()


def _root():

    for parent in HERE.parents:

        if (
            parent
            / "brody/orchestration/session_orchestrator.py"
        ).is_file():

            return parent

    raise RuntimeError("CANONICAL_ROOT_UNRESOLVED")


def _module(name):

    raw = (
        HERE / "MULTIDIMENSIONAL_ORGAN_BINDINGS.json"
    ).read_bytes()

    if hashlib.sha256(raw).hexdigest() != BINDING_HASH:
        raise ValueError("ORGAN_BINDING_INTEGRITY_FAILURE")

    record = json.loads(raw)[name]

    path = _root() / record["path"]

    if hashlib.sha256(path.read_bytes()).hexdigest() != (
        record["sha256"]
    ):

        raise ValueError("NATIVE_ORGAN_CHANGED:" + name)

    module = import_module(record["module"])

    if Path(module.__file__).resolve() != path.resolve():

        raise ValueError("NATIVE_ORGAN_ORIGIN_DIVERGENCE")

    return module


def _hold(reason, **details):

    return {
        "status": "HOLD",
        "reason": reason,
        **details,
        "decision_authority": "KX108_ONLY",
        "execution_authorized": False,
        "memory_write": False,
    }


# ==================================================
# 4. NATIVE POINT CLOUD CONSUMPTION
# ==================================================

def project_native_point_cloud(cognitive_packet):

    if not isinstance(cognitive_packet, dict):

        return _hold("COGNITIVE_PACKET_UNAVAILABLE")

    point = cognitive_packet.get("point_cloud_21d")

    if not isinstance(point, dict):

        return _hold("NATIVE_21D_PACKET_UNAVAILABLE")

    if point.get("dimensions") != 21:

        return _hold("NATIVE_21D_DIMENSION_DIVERGENCE")

    if point.get("decision_authority") != "KX108_ONLY":

        return _hold("POINT_CLOUD_AUTHORITY_INVALID")

    if point.get("advisory_only") is not True:

        return _hold("POINT_CLOUD_ADVISORY_BOUNDARY_INVALID")

    if point.get("emits_act") is not False:

        return _hold("POINT_CLOUD_ACT_BOUNDARY_INVALID")

    vector = point.get("vector_21d")

    if not isinstance(vector, dict):

        return _hold("NATIVE_VECTOR_UNAVAILABLE")

    normalized = {}

    for key, value in vector.items():

        if type(key) not in (int, str):

            return _hold("NATIVE_AXIS_IDENTIFIER_INVALID")

        try:

            axis = int(key)

        except (ValueError, TypeError):

            return _hold("NATIVE_AXIS_IDENTIFIER_INVALID")

        if axis not in AXES or axis in normalized:

            return _hold("NATIVE_AXIS_DIVERGENCE")

        if type(value) not in (int, float):

            return _hold("NATIVE_AXIS_VALUE_INVALID")

        if not math.isfinite(value):

            return _hold("NONFINITE_NATIVE_AXIS")

        normalized[axis] = value

    if set(normalized) != set(AXES):

        return _hold("NATIVE_21D_AXIS_SET_INCOMPLETE")

    active_layers = point.get("active_layers")

    forbidden_layers = point.get("forbidden_layers")

    if not isinstance(active_layers, list):

        return _hold("ACTIVE_LAYER_CONTRACT_INVALID")

    if not isinstance(forbidden_layers, list):

        return _hold("FORBIDDEN_LAYER_CONTRACT_INVALID")

    if any(

        not isinstance(value, str)

        for value in active_layers + forbidden_layers
    ):

        return _hold("NATIVE_LAYER_IDENTIFIER_INVALID")

    if set(active_layers) & set(forbidden_layers):

        return _hold("CONFLICTING_NATIVE_LAYERS")

    budget = point.get("budget_estimate")

    if type(budget) is not int or not 0 <= budget <= 8192:

        return _hold("NATIVE_BUDGET_OUTSIDE_CONTRACT")

    axes = [

        {

            "axis": axis,

            "name": AXES[axis],

            "value": normalized[axis],

            "unit": (
                "bytes"
                if axis == 18
                else "native_axis_value"
            ),
        }

        for axis in sorted(AXES)
    ]

    return {

        "status": "NATIVE_21D_CONTEXT_AVAILABLE",

        "axes": axes,

        "dimensions": 21,

        "active_layers": deepcopy(active_layers),

        "forbidden_layers": deepcopy(forbidden_layers),

        "budget_estimate": budget,

        "dominant_axes": deepcopy(
            point.get("dominant_axes", [])
        ),

        "risk_flags": deepcopy(
            point.get("risk_flags", [])
        ),

        "memory_packet_required":
            point.get("memory_packet_required"),

        "selector_version":
            point.get("selector_version"),

        "source_sha256": _digest({

            "axes": axes,

            "active_layers": active_layers,

            "forbidden_layers": forbidden_layers,

            "budget_estimate": budget,
        }),

        "existing_native_vector_consumed": True,

        "selector_recomputed": False,

        "arbitrary_geometric_coordinates_created": False,

        "cross_axis_averaging_performed": False,

        "decision_authority": "KX108_ONLY",

        "execution_authorized": False,

        "memory_write": False,
    }


# ==================================================
# 5. SOURCE-BOUND STIGMERGIC OBSERVATIONS
# ==================================================

def relation_identity(link):

    fields = (
        "source",
        "target",
        "type",
        "strength",
        "direction",
        "evidence",
        "governance",
    )

    if not isinstance(link, dict):

        raise TypeError("FRACTAL_RELATION_MAPPING_REQUIRED")

    if any(

        not isinstance(link.get(field), str)

        or not link[field].strip()

        for field in fields
    ):

        raise ValueError("FRACTAL_RELATION_FIELD_INVALID")

    return _digest({
        field: link[field]
        for field in fields
    })


def project_stigmergic_observations(
    live_graph,
    observations=None,
):

    if not isinstance(live_graph, dict):

        return _hold("LIVE_GRAPH_UNAVAILABLE")

    if live_graph.get("status") not in {

        "LIVE_SESSION_GRAPH_AVAILABLE",

        "EMPTY_SESSION_GRAPH",
    }:

        return _hold("LIVE_GRAPH_NOT_PROJECTED")

    links = live_graph.get("global_links", [])

    if not isinstance(links, list):

        return _hold("GLOBAL_LINKS_INVALID")

    if len(links) > MAX_RELATIONS:

        return _hold("GLOBAL_LINK_BUDGET_EXCEEDED")

    known = {

        relation_identity(link): link

        for link in links

        if link.get("governance") == "KX108_ONLY"
    }

    if observations is None:

        observations = []

    if not isinstance(observations, list):

        return _hold("SWARM_EVENTS_NOT_A_LIST")

    if len(observations) > MAX_EVENTS:

        return _hold("SWARM_EVENT_BUDGET_EXCEEDED")

    groups = defaultdict(
        lambda: {

            "ANT_EXPLORER": set(),

            "BEE_FORAGER": set(),

            "BEE_OBSERVER_NOT_CONFIRMED": set(),
        }
    )

    accepted = []

    rejected = []

    seen = set()

    for index, event in enumerate(observations):

        if not isinstance(event, dict):

            rejected.append({
                "index": index,
                "reason": "EVENT_NOT_MAPPING",
            })

            continue

        rid = event.get("relation_id")

        actor = event.get("actor_id")

        role = event.get("role")

        evidence = event.get("evidence_ref")

        event_id = event.get("event_id")

        valid = (

            isinstance(rid, str)

            and rid in known

            and isinstance(actor, str)

            and 1 <= len(actor) <= 256

            and isinstance(event_id, str)

            and 1 <= len(event_id) <= 256

            and isinstance(role, str)

            and role in {

                "ANT_EXPLORER",

                "BEE_FORAGER",

                "BEE_OBSERVER_NOT_CONFIRMED",
            }

            and evidence == known[rid]["evidence"]

            and event.get("decision_authority")
                == "KX108_ONLY"
        )

        if not valid:

            rejected.append({

                "index": index,

                "reason":
                    "EVENT_RELATION_OR_PROVENANCE_INVALID",
            })

            continue

        identity = (
            rid,
            actor,
            role,
            event_id,
        )

        if identity in seen:
            continue

        seen.add(identity)

        groups[rid][role].add(actor)

        accepted.append({

            "relation_id": rid,

            "actor_id": actor,

            "role": role,

            "event_id": event_id,

            "evidence_ref": evidence,
        })

    if not accepted:

        return {

            "status": "NO_ADMISSIBLE_SWARM_OBSERVATION",

            "accepted_events": [],

            "rejected_events": rejected,

            "candidates": [],

            "distinct_actor_counts_computed": False,

            "native_swarm_projector_invoked": False,

            "synthetic_actor_count_created": False,

            "decision_authority": "KX108_ONLY",

            "execution_authorized": False,

            "memory_write": False,
        }

    candidates = []

    for rid in sorted(groups):

        actors = groups[rid]

        # A confirmed forager is not simultaneously
        # counted as an unconfirmed observer.

        foragers = actors["BEE_FORAGER"]

        observers = (

            actors["BEE_OBSERVER_NOT_CONFIRMED"]

            - foragers
        )

        candidates.append({

            "relation_id": rid,

            "candidate_status":
                "OBSERVED_NOT_PROMOTED",

            "ant_distinct_explorers":
                len(actors["ANT_EXPLORER"]),

            "bee_distinct_foragers":
                len(foragers),

            "bee_distinct_observers_not_confirmed":
                len(observers),
        })

    native = _module("swarm")

    snapshot = native.build_candidate_swarm_snapshot(

        candidates,

        evidence_events=len(accepted),
    )

    items, refs = native.validate_and_project_swarm(
        snapshot
    )

    return {

        "status": "NATIVE_SWARM_OBSERVATIONS_PROJECTED",

        "algorithm":
            "DISTINCT_ACTOR_COUNTS_NO_AVERAGING",

        "accepted_events": accepted,

        "rejected_events": rejected,

        "candidates": candidates,

        "native_snapshot": snapshot,

        "native_projection_items": list(items),

        "native_provenance_refs": list(refs),

        "distinct_actor_counts_computed": True,

        "native_swarm_projector_invoked": True,

        "event_origin": "CALLER_SUPPLIED_OBSERVATIONS",

        "actor_identity_authenticity_verified": False,

        "relation_identity_scheme":
            "F10_CANONICAL_LINK_SHA256",

        "canonical_native_graph_identity_verified": False,

        "consensus_claimed": False,

        "learning_claimed": False,

        "synthetic_actor_count_created": False,

        "probabilistic_averaging_performed": False,

        "decision_authority": "KX108_ONLY",

        "execution_authorized": False,

        "memory_write": False,
    }


# ==================================================
# 6. MULTIDIMENSIONAL MEMORY COMPOSITION
# ==================================================

def build_multidimensional_memory_context(
    live_memory,
    cognitive_packet,
    observations=None,
):

    if not isinstance(live_memory, dict):

        return _hold("LIVE_MEMORY_CONTEXT_UNAVAILABLE")

    graph = live_memory.get("session_fractal_graph")

    ars_ard = live_memory.get("ars_ard")

    try:

        point = project_native_point_cloud(
            cognitive_packet
        )

    except Exception as exc:

        point = _hold(type(exc).__name__)

    try:

        swarm = project_stigmergic_observations(

            graph,

            observations=observations,
        )

    except Exception as exc:

        swarm = _hold(

            type(exc).__name__,

            detail=str(exc)[:1024],
        )

    available = []

    if isinstance(graph, dict) and graph.get("status") == (
        "LIVE_SESSION_GRAPH_AVAILABLE"
    ):

        available.append("FRACTAL")

    if isinstance(ars_ard, dict) and ars_ard.get("status") == (
        "ARS_ARD_PROJECTION_AVAILABLE"
    ):

        available.append("ARS_ARD")

    if point.get("status") == (
        "NATIVE_21D_CONTEXT_AVAILABLE"
    ):

        available.append("POINT_CLOUD_21D")

    if swarm.get("status") == (
        "NATIVE_SWARM_OBSERVATIONS_PROJECTED"
    ):

        available.append("SWARM")

    return {

        "schema":
            "F10_MULTIDIMENSIONAL_MEMORY_CONTEXT_V1",

        "status": (

            "MULTIDIMENSIONAL_COMPONENTS_AVAILABLE"

            if available

            else "HOLD"
        ),

        "available_components": available,

        "fractal_graph": deepcopy(graph),

        "ars_ard": deepcopy(ars_ard),

        "point_cloud_21d": point,

        "swarm": swarm,

        "memory_planes_preserved_separately": True,

        "all_components_functional":
            len(available) == 4,

        "graph_node_vectors_constructed": False,

        "autonomous_ant_exploration_executed": False,

        "autonomous_bee_foraging_executed": False,

        "automatic_tree_mapping": False,

        "memory_modified": False,

        "method_promotion": False,

        "decision_authority": "KX108_ONLY",

        "execution_authorized": False,

        "memory_write": False,
    }
