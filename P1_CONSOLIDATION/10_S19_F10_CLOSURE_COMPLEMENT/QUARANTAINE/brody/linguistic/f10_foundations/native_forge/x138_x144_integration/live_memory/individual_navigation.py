"""COG-08B: bounded advisory navigation in the native memory feature space.
No global cognitive vector replicated per entity, no invented missing coordinates.
The ordering policy is new; the measurements/comparator are existing native ones.
"""
from .individual_memory_point_cloud import (
    build_individual_memory_point_cloud, compare_memory_points,
    validate_memory_point_cloud_continuity, load_point_schema, _digest,
)
from .automatic_tree_bindings import produce_native_tree_bindings

MAX_ORDER = 128


def prepare_navigation(activation_context, prepared, history, existing_bindings=None):
    try:
        associations = produce_native_tree_bindings(
            activation_context=activation_context,
            existing_bindings=existing_bindings,
        )
        cloud = build_individual_memory_point_cloud(
            activation_context=activation_context,
            persistent_context={"previous_observations": history},
            tree_associations=associations,
        )
        continuity = validate_memory_point_cloud_continuity(cloud)
        if continuity.get("status") != "MEMORY_POINT_CLOUD_CONTINUITY_AVAILABLE":
            raise ValueError(continuity.get("reason", "CLOUD_INVALID"))
        graph_hash = prepared["global_map_sha256"]
        if not graph_hash or cloud.get("source_global_map_sha256") != graph_hash:
            raise ValueError("GRAPH_IDENTITY_DIVERGENCE")
        if cloud.get("dimensions") != load_point_schema()["dimensions"]:
            raise ValueError("SCHEMA_DIVERGENCE")
        points = {}
        for row in cloud["points"]:
            entity = row["entity"]
            if entity in points or row["point_sha256"] != _digest({
                k:v for k,v in row.items() if k != "point_sha256"
            }):
                raise ValueError("POINT_IDENTITY_DIVERGENCE")
            points[entity] = row
        if set(points) != set(prepared["nodes"]):
            raise ValueError("POINT_NODE_SET_DIVERGENCE")
        return {
            "status": "PRE_EXPLORATION_GEOMETRY_AVAILABLE",
            "cloud": cloud, "points": points,
            "scope_sha256": prepared["exploration_scope_sha256"],
            "tree_association_status": associations.get("status"),
            "tree_association_reason": associations.get("reason"),
            "x129_individual_activation": "HOLD_EVIDENCE_PAYLOAD_CONTRACT_NOT_BOUND",
            "decision_authority": "KX108_ONLY", "memory_write": False,
        }
    except (ValueError, TypeError, KeyError, AttributeError, ImportError, OSError) as exc:
        return {"status": "HOLD", "reason": str(exc)[:256],
                "decision_authority": "KX108_ONLY", "memory_write": False}


def edge_measure(navigation, source, target):
    if not isinstance(navigation, dict) or navigation.get("status") != "PRE_EXPLORATION_GEOMETRY_AVAILABLE":
        return None
    a, b = navigation["points"].get(source), navigation["points"].get(target)
    if a is None or b is None:
        return None
    cmp = compare_memory_points(a, b)
    if cmp.get("status") != "STRUCTURAL_POINT_COMPARISON_AVAILABLE":
        return None
    rows = cmp["dimensions"]
    axes = tuple(i for i, row in enumerate(rows) if row["comparable"])
    if not axes:
        return None
    differences = tuple(abs(rows[i]["difference"]) for i in axes)
    # Only positively attested tree associations are used. None is not zero.
    left = {i+1 for i, v in enumerate(a["tree_association_vector_34d"]) if v == 1}
    right = {i+1 for i, v in enumerate(b["tree_association_vector_34d"]) if v == 1}
    shared = tuple(sorted(left & right)) if left and right else None
    return {"axes": axes, "absolute_differences": differences,
            "shared_attested_tree_ids": shared,
            "source_point_sha256": a["point_sha256"],
            "target_point_sha256": b["point_sha256"]}


def _signature(measure):
    if measure is None:
        return None
    return (measure["axes"], measure["shared_attested_tree_ids"] is not None)


def _dominates(a, b, mode):
    # No scalar distance, implicit normalization or arbitrary dimension weights.
    # EXPLOIT prefers smaller differences; EXPLORE prefers larger differences.
    av = a["absolute_differences"]
    bv = b["absolute_differences"]
    if a["shared_attested_tree_ids"] is not None:
        # Shared positive associations are an additional (non-activation) criterion.
        av += (-len(a["shared_attested_tree_ids"]),)
        bv += (-len(b["shared_attested_tree_ids"]),)
    if mode == "EXPLORE":
        return all(x >= y for x,y in zip(av,bv)) and any(x > y for x,y in zip(av,bv))
    return all(x <= y for x,y in zip(av,bv)) and any(x < y for x,y in zip(av,bv))


def order_candidates(items, measures, categories, mode):
    """Stable Pareto ordering inside contiguous equal-terrain/equal-mask groups.
    Unmeasured, incompatible or over-budget groups retain their native order.
    The comparison is advisory, never an admissibility or evidence decision.
    """
    if mode not in {"EXPLORE", "EXPLOIT"}:
        raise ValueError("NAVIGATION_MODE_INVALID")
    if len(items) != len(measures) or len(items) != len(categories):
        raise ValueError("NAVIGATION_INPUT_LENGTH_INVALID")
    if len(items) > MAX_ORDER:
        return list(items)
    result = []
    i = 0
    while i < len(items):
        signature = _signature(measures[i])
        j = i + 1
        while j < len(items) and categories[j] == categories[i] and _signature(measures[j]) == signature:
            j += 1
        remaining = list(range(i,j))
        if signature is None:
            result.extend(items[k] for k in remaining)
        else:
            # Stable topological ordering of strict Pareto domination.
            outgoing = {k: [] for k in remaining}
            incoming = {k: 0 for k in remaining}
            for k in remaining:
                for l in remaining:
                    if k != l and _dominates(measures[k], measures[l], mode):
                        outgoing[k].append(l)
                        incoming[l] += 1
            while remaining:
                k = next(k for k in remaining if incoming[k] == 0)
                remaining.remove(k)
                result.append(items[k])
                for l in outgoing[k]:
                    incoming[l] -= 1
        i = j
    return result


def order_ant_edges(edges, navigation, current, terrain, mode, classify_relation):
    if len(edges) > MAX_ORDER:
        return list(edges)
    measures = [edge_measure(navigation, current, target) for target, rid in edges]
    categories = [classify_relation(rid, terrain) for target, rid in edges]
    return order_candidates(edges, measures, categories, mode)


def order_bee_relations(relations, ant_result, navigation):
    first = {}
    for trace in ant_result.get("traces", []):
        first.setdefault(trace["relation_id"], (trace["source"], trace["target"]))
    measures = [edge_measure(navigation, *first[rid]) if rid in first else None for rid in relations]
    return order_candidates(relations, measures, ["ANT_OBSERVED"] * len(relations), "EXPLOIT")


def rebind_pre_exploration_navigation(record, original, alternative):
    """Reuse measured pre-exploration features on the same graph with a new seed.

    The cloud stays anchored to the ORIGINAL measurement reference. The scope
    changes only for the worker. This is not a change of physical reference
    frame, recomputed depths, or an activation vector. No event becomes a vote.
    """
    from copy import deepcopy
    boundary = {"decision_authority": "KX108_ONLY", "memory_write": False}
    if record is None or (isinstance(record, dict) and record.get("status") == "HOLD"):
        return {**boundary, "status": "GEOMETRY_UNAVAILABLE", "reason": "ORIGINAL_PRE_EXPLORATION_GEOMETRY_UNAVAILABLE"}
    try:
        if (not isinstance(record, dict)
                or record.get("status") != "PRE_EXPLORATION_GEOMETRY_AVAILABLE"
                or record.get("decision_authority") != "KX108_ONLY"
                or record.get("memory_write") is not False):
            raise ValueError("REORIENTATION_GEOMETRY_BOUNDARY_INVALID")
        def scope(g):
            return _digest({"nodes": g["nodes"], "links": g["links"], "seeds": g["seeds"]})
        if (original.get("status") != "EXPLORATION_GRAPH_AVAILABLE"
                or alternative.get("status") != "EXPLORATION_GRAPH_AVAILABLE"
                or not original.get("global_map_sha256")
                or alternative.get("global_map_sha256") != original["global_map_sha256"]
                or original["nodes"] != alternative["nodes"] or original["links"] != alternative["links"]
                or scope(original) != original["exploration_scope_sha256"]
                or scope(alternative) != alternative["exploration_scope_sha256"]
                or record.get("scope_sha256") != original["exploration_scope_sha256"]
                or len(alternative["seeds"]) != 1 or alternative["seeds"][0] not in original["nodes"]
                or alternative["seeds"][0] in original["seeds"]):
            raise ValueError("REORIENTATION_GEOMETRY_SCOPE_DIVERGENCE")
        cloud = record["cloud"]
        continuity = validate_memory_point_cloud_continuity(cloud)
        if (continuity.get("status") != "MEMORY_POINT_CLOUD_CONTINUITY_AVAILABLE"
                or cloud.get("source_global_map_sha256") != original["global_map_sha256"]
                or cloud.get("dimensions") != load_point_schema()["dimensions"]
                or not isinstance(cloud.get("points"), list) or not 1 <= len(cloud["points"]) <= MAX_ORDER):
            raise ValueError("REORIENTATION_GEOMETRY_CLOUD_DIVERGENCE")
        points = {}
        for row in cloud["points"]:
            entity, vector, mask, trees = (row[k] for k in ("entity", "vector", "measurement_mask", "tree_association_vector_34d"))
            if (entity in points or entity not in original["nodes"]
                    or row["point_sha256"] != _digest({k:v for k,v in row.items() if k != "point_sha256"})
                    or row.get("source_graph_sha256") != original["global_map_sha256"]
                    or not isinstance(vector, list) or len(vector) != 21
                    or any(v is not None and (type(v) is not int or v < 0) for v in vector)
                    or mask != [v is not None for v in vector] or any(type(v) is not bool for v in mask)
                    or not isinstance(trees, list) or len(trees) != 34
                    or any(v is not None and (type(v) is not int or v != 1) for v in trees)
                    or row.get("tree_vector_representation") != "ASSOCIATION_MASK_NOT_ACTIVATION"
                    or row.get("native_individual_activation_vector_34d") is not None
                    or row.get("native_individual_cognitive_vector_21d") is not None):
                raise ValueError("REORIENTATION_GEOMETRY_POINT_DIVERGENCE")
            points[entity] = row
        if set(points) != set(original["nodes"]):
            raise ValueError("REORIENTATION_GEOMETRY_NODE_SET_DIVERGENCE")
        return {**deepcopy(record), "points": deepcopy(points),
                "scope_sha256": alternative["exploration_scope_sha256"],
                "measurement_scope_sha256": original["exploration_scope_sha256"],
                "measurement_reference_changed": False,
                "new_measurements_created": False}
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
        return {**boundary, "status": "HOLD", "reason": str(exc)[:256]}
