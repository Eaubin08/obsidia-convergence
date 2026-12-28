
from copy import deepcopy
from collections import defaultdict
import math
import json

from .. import construction

from .x129_typed_fractal_runtime import (
    x129_fractal_context_projection,
)

from ..x121_x125_integration.native_bindings import (
    resolve_native_definition,
)


TREE_PACKAGE = "brody.cognition.trees."

STRENGTH_WEIGHTS = {
    "STRONG": 1.0,
    "MEDIUM": 0.6,
    "WEAK": 0.3,
    "UNCERTAIN": 0.1,
}


def _digest(value):
    return construction._digest(value)


def _envelope(operation, payload):

    return construction._envelope(
        operation,
        {
            **payload,

            "decision_authority": "KX108_ONLY",

            "global_certification": "HOLD",

            "verified_fact": False,

            "execution_authorized": False,

            "memory_write": False,

            "method_promoted": False,
        }
    )


def _result(envelope):

    if not isinstance(envelope, dict):
        raise TypeError("NATIVE_ENVELOPE_INVALID")

    if envelope.get("status") == "HOLD":
        return {
            "status": "HOLD",
            "reason": envelope.get("reason"),
        }

    if (
        envelope.get("decision_authority") != "KX108_ONLY"
        or envelope.get("execution_authorized") is not False
        or envelope.get("memory_write") is not False
        or envelope.get("verified_fact") is not False
    ):
        raise ValueError("NATIVE_BOUNDARY_INVALID")

    result = envelope.get("result")

    if not isinstance(result, dict):
        raise TypeError("NATIVE_RESULT_INVALID")

    return deepcopy(result)


def _ratio(value):

    if (
        type(value) not in {int, float}
        or not math.isfinite(value)
        or not 0 <= value <= 1
    ):
        raise ValueError("ACTIVATION_RATIO_INVALID")

    return float(value)


def _text(value, limit=65536):

    if (
        not isinstance(value, str)
        or not value
        or len(value) > limit
    ):
        raise ValueError("TEXT_FIELD_INVALID")

    return value


def _mapping(value):

    if not isinstance(value, dict):
        raise TypeError("MAPPING_REQUIRED")

    raw = json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")

    if len(raw) > 1024 * 1024:
        raise ValueError("MAPPING_SIZE_LIMIT")

    return deepcopy(value)


def _resolve(module, name):

    return resolve_native_definition(
        TREE_PACKAGE + module,
        name,
    )


# ==================================================
# 2. CANONICAL TREE IDENTITIES
# ==================================================

def _trees():

    get_all = _resolve(
        "tree_registry",
        "get_all_trees",
    )

    trees = {
        tree.id: tree.to_dict()
        for tree in get_all()
    }

    if set(trees) != set(range(1, 35)):
        raise ValueError("CANONICAL_34_TREE_DIVERGENCE")

    return trees


# ==================================================
# 3. RELATIONAL MEMORY TO ACTIVATION
# ==================================================

def _activation(
    candidate_links,
    evidence_records,
    active_entity,
    tree_bindings,
    base_activations=None,
    max_depth=3,
    node_budget=128,
    memory_gain=0.25,
):

    trees = _trees()

    memory_gain = _ratio(memory_gain)

    projection = _result(
        x129_fractal_context_projection(
            candidate_links=candidate_links,
            evidence_records=evidence_records,
            active_entity=active_entity,
            max_depth=max_depth,
            node_budget=node_budget,
        )
    )

    if projection.get("status") != (
        "FRACTAL_CONTEXT_AVAILABLE"
    ):

        return {
            "status": "HOLD",
            "reason": "FRACTAL_CONTEXT_UNAVAILABLE",
            "projection": projection,
        }

    if base_activations is None:
        base_activations = [0.0] * 34

    if (
        not isinstance(base_activations, list)
        or len(base_activations) != 34
    ):
        raise ValueError("BASE_ACTIVATION_DIMENSION_INVALID")

    baseline = [
        _ratio(value)
        for value in base_activations
    ]

    if (
        not isinstance(tree_bindings, list)
        or len(tree_bindings) > 2048
    ):
        raise ValueError("TREE_BINDING_INVENTORY_INVALID")

    depths = {
        row["entity"]: row["depth"]
        for row in projection["nodes"]
    }

    links = projection["links"]

    bindings_by_entity = defaultdict(list)

    seen = set()

    for binding in tree_bindings:

        if not isinstance(binding, dict):
            raise TypeError("TREE_BINDING_REQUIRED")

        entity = _text(
            binding.get("entity"), 1024
        )

        tree_id = binding.get("tree_id")

        if type(tree_id) is not int or tree_id not in trees:
            raise ValueError("TREE_ID_INVALID")

        evidence_ref = _text(
            binding.get("evidence_ref"), 1024
        )

        identity = (
            entity,
            tree_id,
            evidence_ref,
        )

        if identity in seen:
            raise ValueError("DUPLICATE_TREE_BINDING")

        seen.add(identity)

        # A binding must refer to an actual relation
        # retained in the active fractal projection.

        matching = [
            row for row in links
            if row["evidence"] == evidence_ref
            and entity in {
                row["source"],
                row["target"],
            }
        ]

        if not matching or entity not in depths:
            continue

        bindings_by_entity[entity].append({
            "tree_id": tree_id,
            "evidence_ref": evidence_ref,
            "matching_links": matching,
        })

    additions = [0.0] * 34

    traces = []

    contradictory = []

    for entity, records in bindings_by_entity.items():

        depth = depths[entity]

        for record in records:

            tree_id = record["tree_id"]

            dimension = tree_id - 1

            for link in record["matching_links"]:

                if link["type"] == "CONFLICT":

                    contradictory.append({
                        "tree_id": tree_id,
                        "entity": entity,
                        "link": link,
                    })

                    # Conflict is preserved as conflict,
                    # not counted as positive support.

                    continue

                strength = STRENGTH_WEIGHTS[
                    link["strength"]
                ]

                contribution = (
                    memory_gain
                    * strength
                    / (1 + depth)
                )

                # Max aggregation avoids artificially
                # inflating activation by duplication.

                additions[dimension] = max(
                    additions[dimension],
                    contribution,
                )

                traces.append({
                    "tree_id": tree_id,

                    "activation_dimension": dimension,

                    "entity": entity,

                    "depth": depth,

                    "evidence_ref":
                        record["evidence_ref"],

                    "relation_type": link["type"],

                    "relation_strength":
                        link["strength"],

                    "activation_contribution":
                        contribution,

                    "truth_verified": False,
                })

    if not traces and not contradictory:

        return {
            "status": "HOLD",

            "reason":
                "NO_SOURCE_BOUND_TREE_BINDINGS",

            "projection": projection,

            "base_activations": baseline,

            "automatic_semantic_mapping_invented": False,
        }

    activations = [

        min(1.0, base + extra)

        for base, extra in zip(
            baseline,
            additions,
        )
    ]

    vector_id = (
        "F10-X129-"
        + _digest({
            "projection": projection["projection_sha256"],
            "bindings": tree_bindings,
            "activations": activations,
        })[:24]
    )

    build = _resolve(
        "tree_activation_vector",
        "build_activation_vector",
    )

    vector = build(
        vector_id,
        activations,
    )

    result = vector.to_dict()

    if (
        result.get("context_signal_only") is not True
        or result.get("can_decide") is not False
        or result.get("can_emit_act") is not False
        or len(result["activations"]) != 34
    ):
        raise ValueError("TREE_VECTOR_BOUNDARY_INVALID")

    return {

        "status": "FRACTAL_ACTIVATION_AVAILABLE",

        "projection": projection,

        "vector": result,

        "base_activations": baseline,

        "memory_contributions": additions,

        "activation_trace": traces,

        "contradictory_bindings": contradictory,

        "memory_changed_activation": (
            activations != baseline
        ),

        "canonical_vector_invoked": True,

        "tree_id_dimension_conversion": "ID_MINUS_ONE",

        "tree_mapping_origin": "EXPLICIT_CALLER_BINDINGS",

        "automatic_semantic_mapping_invented": False,

        "activation_formula_origin": "NEW_BOUNDED_ADAPTATION",

        "activation_is_truth": False,

        "live_memory_retrieved": False,

        "global_fractal_map_mutated": False,
    }


def x129_fractal_tree_activation(
    candidate_links,
    evidence_records,
    active_entity,
    tree_bindings,
    base_activations=None,
    max_depth=3,
    node_budget=128,
    memory_gain=0.25,
):

    result = _activation(
        candidate_links,
        evidence_records,
        active_entity,
        tree_bindings,
        base_activations,
        max_depth,
        node_budget,
        memory_gain,
    )

    return _envelope(
        "X129_FRACTAL_TREE_ACTIVATION",
        result,
    )


# ==================================================
# 4. SHAZAM AND COGNITIVE TREE SIGNAL
# ==================================================

def _context(
    candidate_links,
    evidence_records,
    active_entity,
    tree_bindings,
    base_activations=None,
    max_depth=3,
    node_budget=128,
    memory_gain=0.25,
    theta=0.15,
):

    theta = _ratio(theta)

    if theta == 0:
        raise ValueError("POSITIVE_ACTIVATION_THRESHOLD_REQUIRED")

    activation = _activation(
        candidate_links,
        evidence_records,
        active_entity,
        tree_bindings,
        base_activations,
        max_depth,
        node_budget,
        memory_gain,
    )

    if activation["status"] != (
        "FRACTAL_ACTIVATION_AVAILABLE"
    ):
        return activation

    trees = _trees()

    vector = activation["vector"]

    build = _resolve(
        "tree_signal_packet",
        "build_tree_signal_packet",
    )

    baseline = build(
        vector["vector_id"] + "-BASELINE",
        activation["base_activations"],
        theta=theta,
    ).to_dict()

    enriched = build(
        vector["vector_id"],
        vector["activations"],
        theta=theta,
    ).to_dict()

    for packet in (baseline, enriched):

        if (
            packet["decision_authority"] != "KX108_ONLY"
            or packet["readonly"] is not True
            or packet["memory_write"] is not False
            or packet["can_decide"] is not False
            or packet["can_emit_act"] is not False
        ):
            raise ValueError("TREE_SIGNAL_BOUNDARY_INVALID")

    def canonical_ids(packet):

        dimensions = packet["dominant_ids"]

        if any(
            type(dim) is not int
            or not 0 <= dim < 34
            for dim in dimensions
        ):
            raise ValueError("TREE_DIMENSION_INVALID")

        return [
            dim + 1
            for dim in dimensions
        ]

    base_ids = canonical_ids(baseline)
    active_ids = canonical_ids(enriched)

    domains = sorted({
        trees[tree_id]["domain"]
        for tree_id in active_ids
    })

    domain_inventory = defaultdict(list)

    for tree_id in active_ids:

        domain_inventory[
            trees[tree_id]["domain"]
        ].append(tree_id)

    # Preserve the historical mapper output.
    # Do not silently reinterpret its zero scores.

    historical_relevance = {
        "memory_relevance":
            enriched["memory_relevance"],

        "world_relevance":
            enriched["world_relevance"],
    }

    return {

        "status": "FRACTAL_COGNITIVE_CONTEXT_AVAILABLE",

        "activation": activation,

        "baseline_tree_signal": baseline,

        "enriched_tree_signal": enriched,

        "baseline_tree_ids": base_ids,

        "active_tree_ids": active_ids,

        "newly_dominant_tree_ids":
            sorted(set(active_ids) - set(base_ids)),

        "canonical_active_domains": domains,

        "canonical_domain_inventory":
            dict(domain_inventory),

        "memory_changed_dominance":
            active_ids != base_ids,

        "memory_changed_patterns": (
            baseline["patterns_detected"]
            != enriched["patterns_detected"]
        ),

        "historical_mapper_relevance":
            historical_relevance,

        "historical_domain_taxonomy_mismatch":
            True,

        "historical_relevance_certified":
            False,

        "native_shazam_invoked": True,

        "native_dominant_tree_engine_invoked": True,

        "native_memory_world_mapper_invoked": True,

        "native_tree_signal_packet_invoked": True,

        "contradictions_preserved":
            activation["contradictory_bindings"],

        "actual_semantic_gain_verified": False,

        "native_memory_written": False,
    }


def x129_fractal_cognitive_context(
    candidate_links,
    evidence_records,
    active_entity,
    tree_bindings,
    base_activations=None,
    max_depth=3,
    node_budget=128,
    memory_gain=0.25,
    theta=0.15,
):

    return _envelope(
        "X129_FRACTAL_COGNITIVE_CONTEXT",
        _context(
            candidate_links,
            evidence_records,
            active_entity,
            tree_bindings,
            base_activations,
            max_depth,
            node_budget,
            memory_gain,
            theta,
        ),
    )


# ==================================================
# 5. CONSUME MEMORY IN CANONICAL PRE-TURN JOIN
# ==================================================

def x129_memory_influenced_pre_turn(
    user_message,
    language,
    os_trad_ir,
    cognitive_packet,
    candidate_links,
    evidence_records,
    active_entity,
    tree_bindings,
    base_activations,
    max_depth=3,
    node_budget=128,
    memory_gain=0.25,
    theta=0.15,
):

    operation = "X129_MEMORY_INFLUENCED_PRE_TURN"

    _text(user_message)

    if language not in {"fr", "en"}:
        raise ValueError("LANGUAGE_UNSUPPORTED")

    ir = _mapping(os_trad_ir)

    packet = _mapping(cognitive_packet)

    context = _context(
        candidate_links,
        evidence_records,
        active_entity,
        tree_bindings,
        base_activations,
        max_depth,
        node_budget,
        memory_gain,
        theta,
    )

    if context["status"] != (
        "FRACTAL_COGNITIVE_CONTEXT_AVAILABLE"
    ):

        return _envelope(
            operation,
            {
                "status": "HOLD",
                "context": context,
                "pre_turn_join_invoked": False,
            }
        )

    trees = _trees()

    values = context["activation"]["vector"][
        "activations"
    ]

    active = [

        {
            "tree_id": tree_id,

            "name": trees[tree_id]["name"],

            "domain": trees[tree_id]["domain"],

            "score": values[tree_id - 1],

            "origin":
                "FRACTAL_CONTEXT_ACTIVATION",

            "context_signal_only": True,

            "can_decide": False,
        }

        for tree_id in context["active_tree_ids"]
    ]

    original_packet_hash = _digest(packet)

    enriched = deepcopy(packet)

    # Preserve original cognition alongside
    # the explicit experimental projection.

    enriched["f10_original_dominant_trees"] = (
        deepcopy(packet.get("dominant_trees", []))
    )

    enriched["dominant_trees"] = active

    enriched["f10_fractal_tree_context"] = {
        "active_tree_ids":
            context["active_tree_ids"],

        "newly_dominant_tree_ids":
            context["newly_dominant_tree_ids"],

        "contradictions":
            context["contradictions_preserved"],

        "source_projection_sha256":
            context["activation"]["projection"][
                "projection_sha256"
            ],

        "evidence_authenticity_verified": False,
    }

    join = resolve_native_definition(
        "brody.cognition.real_cognitive_join",
        "build_pre_turn_cognitive_join",
    )

    baseline_join = join(
        user_message=user_message,
        language=language,
        os_trad_ir=deepcopy(ir),
        cognitive_packet=deepcopy(packet),
    )

    enriched_join = join(
        user_message=user_message,
        language=language,
        os_trad_ir=deepcopy(ir),
        cognitive_packet=deepcopy(enriched),
    )

    for result in (
        baseline_join,
        enriched_join,
    ):

        if (
            result.get("decision_authority") != "KX108_ONLY"
            or result.get("readonly") is not True
            or result.get("allowed_to_act") is not False
            or result.get("allowed_to_decide") is not False
            or result.get("memory_write") is not False
        ):
            raise ValueError("COGNITIVE_JOIN_BOUNDARY_INVALID")

    if _digest(packet) != original_packet_hash:
        raise ValueError("ORIGINAL_COGNITIVE_PACKET_MUTATED")

    if enriched_join.get("dominant_trees") != active:
        raise ValueError("FRACTAL_TREE_SIGNAL_NOT_CONSUMED")

    baseline_calibration = baseline_join.get(
        "pre_reasoning_calibration"
    )

    enriched_calibration = enriched_join.get(
        "pre_reasoning_calibration"
    )

    return _envelope(
        operation,
        {
            "status": "MEMORY_CONTEXT_JOIN_AVAILABLE",

            "fractal_context": context,

            "baseline_join": baseline_join,

            "enriched_join": enriched_join,

            "enriched_cognitive_packet": enriched,

            "original_packet_sha256":
                original_packet_hash,

            "enriched_packet_sha256":
                _digest(enriched),

            "baseline_join_sha256":
                _digest(baseline_join),

            "enriched_join_sha256":
                _digest(enriched_join),

            "native_pre_turn_join_invoked": True,

            "fractal_tree_signal_consumed": True,

            "memory_changed_tree_signal": (
                context["memory_changed_activation"]
            ),

            "memory_changed_pre_reasoning_calibration": (
                baseline_calibration
                != enriched_calibration
            ),

            "memory_changed_join_output": (
                baseline_join != enriched_join
            ),

            "contradictions_preserved_in_context": True,

            "contradictions_consumed_by_calibrator":
                False,

            "independent_semantic_improvement_verified":
                False,

            "original_cognitive_packet_preserved":
                True,

            "normal_turn_dispatch_connected":
                False,

            "final_answer_modified": False,

            "live_fractal_memory_connected": False,

            "effective_gate": "HOLD",
        }
    )
