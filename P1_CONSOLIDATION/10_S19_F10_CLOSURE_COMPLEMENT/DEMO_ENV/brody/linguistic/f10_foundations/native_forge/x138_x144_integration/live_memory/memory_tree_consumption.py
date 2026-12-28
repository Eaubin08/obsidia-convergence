
"""Source-bound memory-influenced cognitive activation.

Reuse native tree and X129 engines.
No automatic promotion of memory evidence.
No replacement of the canonical decision.
"""

from pathlib import Path
from copy import deepcopy
from collections import defaultdict
import hashlib
import inspect
import json
import math
import unicodedata

from .automatic_fractal_activation import (
    resolve_cognitive_function,
)

from ...x126_x130_integration import (
    x129_fractal_tree_runtime as x129,
)

from ..x144_native_producer_runtime import (
    _plain,
)

HERE = Path(__file__).resolve().parent

BINDING_HASH = "a10508a743f137a2260c758771359f5065397b815f535b0b2f2bc5b7382e79d5"

MAX_LINKS = 4096

MAX_BINDINGS = 512

MAX_DEPTH = 3

MAX_ACTIVATION_GAIN = 0.25

STRENGTH = {
    "STRONG": 1.0,
    "MEDIUM": 0.6,
    "WEAK": 0.3,
    "UNCERTAIN": 0.1,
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


def _hold(reason, **details):

    return {

        "status": "HOLD",

        "reason": reason,

        **details,

        "decision_authority": "KX108_ONLY",

        "execution_authorized": False,

        "memory_write": False,

        "method_promotion": False,
    }


def _normalize(value):

    return unicodedata.normalize(
        "NFC",
        value,
    ).casefold().strip()


def _root():

    for parent in HERE.parents:

        if (
            parent
            / "brody/orchestration/session_orchestrator.py"
        ).is_file():

            return parent

    raise RuntimeError("CANONICAL_ROOT_UNRESOLVED")


def verify_native_bindings():

    raw = (
        HERE / "MEMORY_TREE_CONSUMPTION_BINDINGS.json"
    ).read_bytes()

    if hashlib.sha256(raw).hexdigest() != BINDING_HASH:

        raise ValueError("MEMORY_TREE_BINDING_HASH_FAILURE")

    records = json.loads(raw)

    root = _root()

    for name, record in records.items():

        path = root / record["path"]

        if hashlib.sha256(
            path.read_bytes()
        ).hexdigest() != record["sha256"]:

            raise ValueError(
                "NATIVE_COGNITIVE_SOURCE_CHANGED:" + name
            )

    expected = root / records["x129_runtime"]["path"]

    if Path(x129.__file__).resolve() != expected.resolve():

        raise ValueError("X129_IMPORT_ORIGIN_DIVERGENCE")

    return records


# ==================================================
# 4. READ THE EXISTING NATIVE ACTIVATION VECTOR
# ==================================================

def _vector(value):

    # Shazam's canonical producer exposes the native 34-tree activation as
    # an index->value mapping.  Accept that representation in addition to
    # the list form used by older consumers; do not synthesize defaults.
    if isinstance(value, dict):
        if set(value) != set(range(34)):
            return None
        value = [value[index] for index in range(34)]

    if not isinstance(value, (tuple, list)):

        return None

    if len(value) != 34:

        return None

    result = []

    for item in value:

        if type(item) not in (int, float):

            return None

        if not math.isfinite(item):

            return None

        if not 0 <= item <= 1:

            return None

        result.append(float(item))

    return result


def locate_native_tree_vector(cognitive_packet):

    if not isinstance(cognitive_packet, dict):

        return _hold("COGNITIVE_PACKET_UNAVAILABLE")

    candidates = []

    accepted_fields = {

        "activations",

        "tree_activation",

        "tree_activations",

        "activation_vector",

        "tree_activation_vector",

        "vector_34d",

        "values",
    }

    def visit(value, path=(), depth=0):

        if depth > 10:

            return

        if isinstance(value, dict):

            for key, child in value.items():

                if not isinstance(key, str):

                    continue

                child_path = path + (key,)

                scope = ".".join(child_path).casefold()

                tree_context = (
                    "tree" in scope
                    or "shazam" in scope
                )

                if key in accepted_fields and tree_context:

                    vector = _vector(child)

                    if vector is not None:

                        candidates.append({

                            "path": list(child_path),

                            "vector": vector,

                            "sha256": _digest(vector),
                        })

                if isinstance(child, dict):

                    visit(
                        child,
                        child_path,
                        depth + 1,
                    )

    visit(cognitive_packet)

    if not candidates:

        return _hold("NATIVE_34D_VECTOR_NOT_EXPOSED")

    distinct = {

        row["sha256"]

        for row in candidates
    }

    if len(distinct) != 1:

        return _hold(

            "AMBIGUOUS_NATIVE_34D_VECTORS",

            candidate_paths=[
                row["path"] for row in candidates
            ],
        )

    return {

        "status": "NATIVE_34D_VECTOR_AVAILABLE",

        "vector": candidates[0]["vector"],

        "source_paths": [

            row["path"]

            for row in candidates
        ],

        "source_sha256": candidates[0]["sha256"],

        "synthetic_default_vector": False,
    }


# ==================================================
# 5. SOURCE-BOUND TREE ASSOCIATIONS
# ==================================================

def select_attested_tree_bindings(
    active_graph,
    supplied_bindings,
):

    if not isinstance(active_graph, dict):

        return _hold("ACTIVE_FRACTAL_GRAPH_UNAVAILABLE")

    layer = active_graph.get("active_layer")

    if not isinstance(layer, dict):

        return _hold("ACTIVE_FRACTAL_LAYER_UNAVAILABLE")

    nodes = layer.get("nodes", {})

    links = layer.get("links", [])

    if not isinstance(nodes, dict):

        return _hold("ACTIVE_NODE_CONTRACT_INVALID")

    if not isinstance(links, list):

        return _hold("ACTIVE_LINK_CONTRACT_INVALID")

    if len(links) > MAX_LINKS:

        return _hold("ACTIVE_LINK_BUDGET_EXCEEDED")

    if supplied_bindings is None:

        supplied_bindings = []

    if not isinstance(supplied_bindings, list):

        return _hold("TREE_BINDINGS_NOT_LIST")

    if len(supplied_bindings) > MAX_BINDINGS:

        return _hold("TREE_BINDINGS_BUDGET_EXCEEDED")

    references = defaultdict(set)

    for link in links:

        if not isinstance(link, dict):

            continue

        if link.get("governance") != "KX108_ONLY":

            continue

        if link.get("type") in {

            "CONFLICT",

            "HYPOTHETICAL",
        }:

            continue

        evidence = link.get("evidence")

        if not isinstance(evidence, str) or not evidence:

            continue

        for entity in (

            link.get("source"),

            link.get("target"),
        ):

            if isinstance(entity, str):

                references[entity].add(evidence)

    valid = []

    held = []

    seen = set()

    for index, row in enumerate(supplied_bindings):

        if not isinstance(row, dict):

            held.append({
                "index": index,
                "reason": "BINDING_NOT_MAPPING",
            })

            continue

        entity = row.get("entity")

        tree_id = row.get("tree_id")

        evidence = row.get("evidence_ref")

        valid_row = (

            isinstance(entity, str)

            and entity in nodes

            and type(tree_id) is int

            and 1 <= tree_id <= 34

            and isinstance(evidence, str)

            and evidence in references[entity]
        )

        if not valid_row:

            held.append({

                "index": index,

                "reason":
                    "TREE_ASSOCIATION_NOT_SOURCE_BOUND",
            })

            continue

        identity = (
            entity,
            tree_id,
            evidence,
        )

        if identity in seen:

            continue

        seen.add(identity)

        valid.append({

            "entity": entity,

            "tree_id": tree_id,

            "evidence_ref": evidence,

            "source": "EXPLICIT_TREE_ASSOCIATION",

            "proof_authenticity_verified": False,
        })

    return {

        "status": (

            "TREE_BINDINGS_AVAILABLE"

            if valid

            else "NO_ATTESTED_TREE_BINDINGS"
        ),

        "bindings": valid,

        "held_bindings": held,

        "arbitrary_semantic_tree_mapping": False,

        "tree_association_truth_certified": False,
    }


# ==================================================
# 6. BOUNDED MEMORY INFLUENCE
# ==================================================

def compute_memory_tree_gain(
    active_graph,
    bindings,
):

    layer = active_graph["active_layer"]

    nodes = layer["nodes"]

    links = layer["links"]

    edge_strength = defaultdict(float)

    for link in links:

        if link.get("type") in {

            "CONFLICT",

            "HYPOTHETICAL",
        }:

            continue

        if link.get("governance") != "KX108_ONLY":

            continue

        strength = STRENGTH.get(
            link.get("strength")
        )

        if strength is None:

            continue

        for entity in (

            link.get("source"),

            link.get("target"),
        ):

            if isinstance(entity, str):

                identity = (
                    entity,
                    link["evidence"],
                )

                edge_strength[identity] = max(

                    edge_strength[identity],

                    strength,
                )

    gains = [0.0] * 34

    contributions = []

    for binding in bindings:

        entity = binding["entity"]

        tree_id = binding["tree_id"]

        evidence = binding["evidence_ref"]

        depth = nodes.get(entity)

        if type(depth) is not int:

            continue

        if not 0 <= depth <= MAX_DEPTH:

            continue

        strength = edge_strength.get(
            (entity, evidence),
            0.0,
        )

        gain = (

            MAX_ACTIVATION_GAIN

            * strength

            / (1 + depth)
        )

        if gain <= 0:

            continue

        gains[tree_id - 1] = max(

            gains[tree_id - 1],

            gain,
        )

        contributions.append({

            "entity": entity,

            "tree_id": tree_id,

            "depth": depth,

            "evidence_ref": evidence,

            "relation_strength": strength,

            "bounded_gain": gain,
        })

    return gains, contributions


# ==================================================
# 7. INVOKE REAL NATIVE TREE SIGNAL PRODUCER
# ==================================================

def build_native_signal(
    signal_id,
    values,
    theta,
    domain_sigma_envelope=None,
):

    build = resolve_cognitive_function(

        "brody.cognition.trees.tree_signal_packet",

        "build_tree_signal_packet",
    )

    arguments = {

        "signal_id": signal_id,

        "activations": list(values),

        "theta": theta,
    }

    if domain_sigma_envelope is not None:

        arguments["domain_sigma_envelope"] = (
            deepcopy(domain_sigma_envelope)
        )

    inspect.signature(build).bind(**arguments)

    result = _plain(
        build(**arguments)
    )

    if not isinstance(result, dict):

        raise TypeError("TREE_SIGNAL_PACKET_INVALID")

    if result.get("decision_authority") not in {

        None,

        "KX108_ONLY",
    }:

        raise ValueError("TREE_SIGNAL_AUTHORITY_DIVERGENCE")

    for field in (

        "execution_authorized",

        "memory_write",

        "emits_act",

        "allowed_to_act",

        "allowed_to_decide",
    ):

        if result.get(field) is True:

            raise ValueError(
                "TREE_SIGNAL_BOUNDARY_CONFLICT:" + field
            )

    return result


# ==================================================
# 8. COMPARE MEMORY OFF AND MEMORY ON
# ==================================================

def build_memory_influenced_tree_context(
    activation_context,
    cognitive_packet,
    tree_bindings=None,
    theta=0.15,
    domain_sigma_envelope=None,
):

    try:

        verify_native_bindings()

        if not isinstance(activation_context, dict):

            return _hold("FRACTAL_ACTIVATION_UNAVAILABLE")

        if activation_context.get("status") != (

            "ACTIVE_FRACTAL_CONTEXT_AVAILABLE"
        ):

            return _hold("NO_ACTIVE_FRACTAL_CONTEXT")

        if type(theta) not in (int, float):

            return _hold("TREE_THRESHOLD_INVALID")

        if not math.isfinite(theta) or not 0 <= theta <= 1:

            return _hold("TREE_THRESHOLD_INVALID")

        baseline = locate_native_tree_vector(
            cognitive_packet
        )

        if baseline["status"] != (

            "NATIVE_34D_VECTOR_AVAILABLE"
        ):

            return baseline

        active_graph = activation_context[
            "active_graph"
        ]

        associations = select_attested_tree_bindings(

            active_graph,

            tree_bindings,
        )

        if associations["status"] != (

            "TREE_BINDINGS_AVAILABLE"
        ):

            return _hold(

                "NO_SOURCE_BOUND_TREE_ASSOCIATIONS",

                baseline=baseline,

                associations=associations,
            )

        gains, contributions = compute_memory_tree_gain(

            active_graph,

            associations["bindings"],
        )

        original = baseline["vector"]

        enriched = [

            min(1.0, value + gain)

            for value, gain in zip(
                original,
                gains,
            )
        ]

        changed = [

            index + 1

            for index in range(34)

            if enriched[index] != original[index]
        ]

        if not changed:

            return _hold(

                "NO_EFFECTIVE_MEMORY_ACTIVATION_CHANGE",

                baseline=baseline,

                associations=associations,

                contributions=contributions,
            )

        seed = _digest({

            "baseline": original,

            "enriched": enriched,

            "contributions": contributions,
        })[:24]

        off_packet = build_native_signal(

            "F10-T10-4B-OFF-" + seed,

            original,

            theta,

            domain_sigma_envelope,
        )

        on_packet = build_native_signal(

            "F10-T10-4B-ON-" + seed,

            enriched,

            theta,

            domain_sigma_envelope,
        )

        return {

            "schema":
                "F10_MEMORY_INFLUENCED_TREE_CONTEXT_V1",

            "status":
                "MEMORY_INFLUENCED_TREE_SIGNAL_AVAILABLE",

            "dimensions": 34,

            "baseline_vector": original,

            "memory_enriched_vector": enriched,

            "changed_tree_ids": changed,

            "changed_tree_count": len(changed),

            "memory_gains": gains,

            "contributions": contributions,

            "tree_associations": associations,

            "memory_off_signal_packet": off_packet,

            "memory_on_signal_packet": on_packet,

            "baseline_vector_sha256":
                _digest(original),

            "enriched_vector_sha256":
                _digest(enriched),

            "native_tree_signal_producer_invoked": True,

            "native_tree_signal_invocations": 2,

            "native_x129_runtime_bound": True,

            "native_x129_runtime_invoked": False,

            "cognitive_activation_changed": True,

            "native_baseline_preserved": True,

            "canonical_tree_packet_replaced": False,

            "independent_causal_certification": False,

            "memory_influenced_final_answer": False,

            "automatic_knowledge_admission": False,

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
