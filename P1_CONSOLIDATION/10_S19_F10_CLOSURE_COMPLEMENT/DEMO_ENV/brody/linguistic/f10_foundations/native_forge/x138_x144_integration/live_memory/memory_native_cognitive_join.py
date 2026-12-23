
"""Memory-influenced native cognitive join.

The original cognitive packet is preserved.
The original native join remains available.
Memory signals remain advisory.
No decision or execution authority is transferred.
"""

from pathlib import Path
from copy import deepcopy
from importlib import import_module

import hashlib
import inspect
import json
import math

from .automatic_tree_bindings import (
    load_native_tree_registry,
)


HERE = Path(__file__).resolve().parent

BINDING_HASH = "595720d6749fad91f03f7421a232acf030e86236edd2d622b9636fa0f2fe738f"



def _memory_join_observation(memory_context):
    """Distinguish returned observations from actual activation."""

    import hashlib
    import json

    if not isinstance(memory_context, dict):

        return {
            "status": "HOLD",
            "reason": "MEMORY_CONTEXT_MAPPING_REQUIRED",
            "memory_effect_certified": False,
        }

    observations = []
    unresolved = []
    stack = [("memory", memory_context)]
    visited = 0

    while stack:

        path, value = stack.pop()

        visited += 1

        if visited > 8192:

            return {
                "status": "HOLD",
                "reason": "MEMORY_OBSERVATION_BUDGET",
                "memory_effect_certified": False,
            }

        if isinstance(value, dict):

            status = value.get("status")

            if isinstance(status, str):

                if status in {
                    "HOLD",
                    "FAIL",
                    "ERROR",
                    "MULTI",
                } or status.startswith("HOLD_"):

                    unresolved.append({
                        "path": path,
                        "status": status,
                        "reason": value.get("reason"),
                    })

                elif status.endswith(
                    ("_AVAILABLE", "_RESOLVED")
                ):

                    observations.append({
                        "path": path,
                        "status": status,
                    })

            for key, item in value.items():

                if isinstance(item, (dict, list, tuple)):

                    stack.append((
                        path + "." + str(key),
                        item,
                    ))

        elif isinstance(value, (list, tuple)):

            for index, item in enumerate(value):

                if isinstance(item, (dict, list, tuple)):

                    stack.append((
                        path + "." + str(index),
                        item,
                    ))

    body = {
        "available_observations": observations,
        "unresolved_observations": unresolved,
        "available_observation_count": len(observations),
        "unresolved_observation_count": len(unresolved),
        "availability_equals_activation": False,
        "memory_effect_certified": False,
    }

    raw = json.dumps(
        body,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")

    return {
        "status": "MEMORY_OBSERVATION_INVENTORY_AVAILABLE",
        "body": body,
        "observation_sha256":
            hashlib.sha256(raw).hexdigest(),
        "decision_authority": "KX108_ONLY",
        "execution_authorized": False,
        "verified_fact": False,
        "memory_write": False,
        "method_promotion": False,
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


def _resolve_pre_join():

    raw = (

        HERE / "NATIVE_MEMORY_JOIN_BINDING.json"

    ).read_bytes()

    if hashlib.sha256(raw).hexdigest() != BINDING_HASH:

        raise ValueError("JOIN_BINDING_HASH_FAILURE")

    binding = json.loads(raw)

    path = _root() / binding["path"]

    if hashlib.sha256(path.read_bytes()).hexdigest() != (

        binding["sha256"]

    ):

        raise ValueError("NATIVE_JOIN_SOURCE_CHANGED")

    module = import_module(binding["module"])

    if Path(module.__file__).resolve() != path.resolve():

        raise ValueError("NATIVE_JOIN_ORIGIN_DIVERGENCE")

    return module.build_pre_turn_cognitive_join


# ==================================================
# 4. VALIDATE REAL ADVISORY BOUNDARIES
# ==================================================

def _guard_native(packet):

    if not isinstance(packet, dict):

        raise TypeError("NATIVE_PACKET_MAPPING_REQUIRED")

    if packet.get("decision_authority") != "KX108_ONLY":

        raise ValueError("NATIVE_AUTHORITY_DIVERGENCE")

    if packet.get("readonly") is not True:

        raise ValueError("NATIVE_READONLY_REQUIRED")

    if packet.get("advisory_only") is not True:

        raise ValueError("NATIVE_ADVISORY_REQUIRED")

    for field in (

        "allowed_to_act",

        "allowed_to_decide",

        "can_decide",

        "can_emit_act",

        "emits_act",

        "emits_verdict",

        "execution_authorized",

        "kernel_mutation",

        "x108_mutation",

        "memory_write",

        "graphiti_write",

        "neo4j_write",

        "real_execution",
    ):

        if field in packet and packet[field] is not False:

            raise ValueError(
                "NATIVE_BOUNDARY_CONFLICT:" + field
            )

    return packet


def _vector(values):

    if not isinstance(values, list):

        raise TypeError("NATIVE_VECTOR_REQUIRED")

    if len(values) != 34:

        raise ValueError("NATIVE_VECTOR_DIMENSION_DIVERGENCE")

    for value in values:

        if type(value) not in (int, float):

            raise TypeError("NATIVE_AXIS_INVALID")

        if not math.isfinite(value):

            raise ValueError("NATIVE_AXIS_NONFINITE")

        if not 0 <= value <= 1:

            raise ValueError("NATIVE_AXIS_OUTSIDE_BOUNDARY")

    return list(values)


# ==================================================
# 5. CONVERT NATIVE SIGNAL TO CANONICAL TREE ROWS
# ==================================================

def project_dominant_tree_rows(signal, values):

    signal = _guard_native(signal)

    vector = _vector(values)

    ids = signal.get("dominant_ids")

    # The historical Shazam contract keeps dominant_ids as zero-based
    # activation dimensions.  The native tree registry uses canonical
    # TREE_IDs (1..34), while the optional field dominant_tree_ids is not
    # present in every older signal envelope.  Resolve the canonical IDs
    # from the attested names and require the historical +1 alignment.
    raw_ids = ids
    canonical_ids = signal.get("dominant_tree_ids")

    names = signal.get("dominant_trees")

    if not isinstance(ids, list):

        raise TypeError("DOMINANT_IDS_REQUIRED")

    if not isinstance(names, list):

        raise TypeError("DOMINANT_NAMES_REQUIRED")

    if not isinstance(raw_ids, list):

        raise TypeError("DOMINANT_IDS_REQUIRED")

    if len(raw_ids) != len(names):

        raise ValueError("DOMINANT_SIGNAL_LENGTH_DIVERGENCE")

    if signal.get("dominant_count") != len(raw_ids):

        raise ValueError("DOMINANT_SIGNAL_COUNT_DIVERGENCE")

    registry = {

        row["id"]: row

        for row in load_native_tree_registry()
    }

    rows = []

    seen = set()

    name_to_id = {
        row["name"]: row["id"]
        for row in registry.values()
    }

    if canonical_ids is not None:
        if not isinstance(canonical_ids, list) or len(canonical_ids) != len(names):
            raise ValueError("DOMINANT_CANONICAL_ID_LENGTH_DIVERGENCE")
        resolved_ids = canonical_ids
    else:
        resolved_ids = []
        for raw_id, name in zip(raw_ids, names):
            if type(raw_id) is not int:
                raise TypeError("DOMINANT_TREE_ID_INVALID")
            tree_id = name_to_id.get(name)
            if tree_id is None or tree_id != raw_id + 1:
                raise ValueError("NATIVE_TREE_SIGNAL_MAPPING_DIVERGENCE")
            resolved_ids.append(tree_id)

    for tree_id, name in zip(resolved_ids, names):

        if type(tree_id) is not int:

            raise TypeError("DOMINANT_TREE_ID_INVALID")

        if tree_id not in registry:

            raise ValueError("DOMINANT_TREE_NOT_CANONICAL")

        if tree_id in seen:

            raise ValueError("DUPLICATE_DOMINANT_TREE")

        seen.add(tree_id)

        native = registry[tree_id]

        if name != native["name"]:

            raise ValueError("NATIVE_TREE_NAME_DIVERGENCE")

        rows.append({

            "id": tree_id,

            "name": name,

            "domain": native["domain"],

            "score": vector[tree_id - 1],
        })

    return rows


# ==================================================
# 6. BUILD ADVISORY COGNITIVE PACKET
# ==================================================

def build_memory_join_packet(cognitive_packet, tree_context):
    if not isinstance(cognitive_packet, dict):
        return _hold('CANONICAL_COGNITIVE_PACKET_REQUIRED')
    if not isinstance(tree_context, dict):
        return _hold('MEMORY_TREE_CONTEXT_REQUIRED')
    if tree_context.get('status') != 'MEMORY_INFLUENCED_TREE_SIGNAL_AVAILABLE':
        return _hold('MEMORY_TREE_SIGNAL_UNAVAILABLE')
    if tree_context.get('decision_authority') != 'KX108_ONLY':
        return _hold('MEMORY_TREE_AUTHORITY_INVALID')
    if tree_context.get('memory_write') is not False:
        return _hold('MEMORY_WRITE_BOUNDARY_INVALID')
    if tree_context.get('execution_authorized') is not False:
        return _hold('MEMORY_EXECUTION_BOUNDARY_INVALID')
    original = _vector(tree_context['baseline_vector'])
    enriched = _vector(tree_context['memory_enriched_vector'])
    if _digest(original) != tree_context['baseline_vector_sha256']:
        return _hold('BASELINE_VECTOR_HASH_DIVERGENCE')
    if _digest(enriched) != tree_context['enriched_vector_sha256']:
        return _hold('ENRICHED_VECTOR_HASH_DIVERGENCE')
    off = project_dominant_tree_rows(tree_context['memory_off_signal_packet'], original)
    on = project_dominant_tree_rows(tree_context['memory_on_signal_packet'], enriched)
    if not on:
        return _hold('MEMORY_ENRICHED_DOMINANT_TREES_EMPTY')
    if off == on:
        return _hold('NO_EFFECTIVE_DOMINANT_TREE_CHANGE')
    canonical = cognitive_packet.get('dominant_trees')
    if not isinstance(canonical, list):
        return _hold('CANONICAL_DOMINANT_TREES_UNAVAILABLE')
    if all(isinstance(row, str) for row in canonical):
        # Current native cognitive pipeline exposes attested tree names as
        # strings; older adapters expose rows with a ``name`` field.
        canonical_names = set(canonical)
    elif all(isinstance(row, dict) and isinstance(row.get('name'), str) for row in canonical):
        canonical_names = {row['name'] for row in canonical}
    else:
        return _hold('CANONICAL_DOMINANT_TREE_SCHEMA_UNSUPPORTED')
    off_names = {row['name'] for row in off}
    if canonical_names != off_names:
        return _hold('BASELINE_DOMINANT_TREE_DIVERGENCE', canonical_names=sorted(canonical_names), reconstructed_off_names=sorted(off_names))
    packet = deepcopy(cognitive_packet)
    packet['dominant_trees'] = on
    return {'status': 'MEMORY_JOIN_PACKET_AVAILABLE', 'packet': packet, 'memory_off_trees': off, 'memory_on_trees': on, 'canonical_packet_preserved': True, 'balance_state_modified': False, 'point_cloud_21d_modified': False, 'os_trad_ir_modified': False, 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'memory_write': False, 'memory_cognitive_delta': measure_bound_tree_context_effect(tree_context)}


# ==================================================
# 7. INVOKE EXISTING NATIVE PRE-TURN JOIN
# ==================================================

def build_memory_influenced_native_join(user_message, language, os_trad_ir, cognitive_packet, canonical_pre_join, memory_context):
    try:
        _guard_native(canonical_pre_join)
        if not isinstance(memory_context, dict):
            return _hold('MEMORY_CONTEXT_UNAVAILABLE')
        activation = memory_context.get('memzum_activation')
        if not isinstance(activation, dict):
            return _hold('MEMZUM_ACTIVATION_UNAVAILABLE')
        if activation.get('memory_required') is not True:
            return _hold('MEMZUM_MEMORY_NOT_REQUIRED')
        tree_context = memory_context.get('memory_influenced_tree_context')
        projection = build_memory_join_packet(cognitive_packet, tree_context)
        if projection['status'] != 'MEMORY_JOIN_PACKET_AVAILABLE':
            return projection
        original_join_hash = _digest(canonical_pre_join)
        original_dominant_hash = _digest(cognitive_packet.get('dominant_trees'))
        native = _resolve_pre_join()
        arguments = {'user_message': user_message, 'language': language, 'os_trad_ir': deepcopy(os_trad_ir), 'cognitive_packet': projection['packet']}
        inspect.signature(native).bind(**arguments)
        enriched_join = _guard_native(native(**arguments))
        if enriched_join.get('dominant_trees') != projection['memory_on_trees']:
            return _hold('NATIVE_JOIN_DID_NOT_CONSUME_MEMORY_TREES')
        if _digest(canonical_pre_join) != original_join_hash:
            return _hold('CANONICAL_PRE_JOIN_MUTATED')
        if _digest(cognitive_packet.get('dominant_trees')) != original_dominant_hash:
            return _hold('CANONICAL_COGNITIVE_PACKET_MUTATED')
        preserved_fields = ('language', 'balance_tensions', 'balance_hold_required', 'active_layers', 'forbidden_layers', 'layer_budget')
        for field in preserved_fields:
            if enriched_join.get(field) != canonical_pre_join.get(field):
                return _hold('NON_MEMORY_JOIN_FIELD_DIVERGENCE', field=field)
        changed = sorted({key for key in set(canonical_pre_join) | set(enriched_join) if canonical_pre_join.get(key) != enriched_join.get(key)})
        if 'dominant_trees' not in changed:
            return _hold('NATIVE_JOIN_MEMORY_EFFECT_ABSENT')
        return {'schema': 'F10_MEMORY_NATIVE_JOIN_CONTEXT_V1', 'status': 'MEMORY_INFLUENCED_NATIVE_JOIN_AVAILABLE', 'canonical_pre_join': deepcopy(canonical_pre_join), 'memory_enriched_pre_join': enriched_join, 'canonical_pre_join_sha256': original_join_hash, 'enriched_pre_join_sha256': _digest(enriched_join), 'changed_join_fields': changed, 'memory_off_trees': projection['memory_off_trees'], 'memory_on_trees': projection['memory_on_trees'], 'native_pre_turn_join_invoked': True, 'native_dominant_trees_consumed': True, 'canonical_cognitive_packet_preserved': True, 'canonical_pre_join_preserved': True, 'safety_relevant_fields_preserved': True, 'memory_influenced_final_answer_certified': False, 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'memory_write': False, 'method_promotion': False, 'memory_cognitive_delta': deepcopy(projection.get('memory_cognitive_delta')), 'changed_join_field_count': len(changed), 'native_join_numeric_effect_available': isinstance(projection.get('memory_cognitive_delta'), dict) and projection['memory_cognitive_delta'].get('status') == 'MEMORY_COGNITIVE_DELTA_AVAILABLE', 'native_join_quality_improvement_certified': False, 'native_join_causal_effect_certified': False}
    except Exception as exc:
        return _hold(type(exc).__name__, detail=str(exc)[:2048])



def measure_native_memory_cognitive_effect(
    baseline_vector,
    influenced_vector,
    *,
    memory_projection_sha256=None,
):
    """Measure observed numeric changes, not presumed cognition."""

    import hashlib
    import json
    import math

    boundary = {
        "decision_authority": "KX108_ONLY",
        "execution_authorized": False,
        "verified_fact": False,
        "memory_write": False,
        "method_promotion": False,
    }

    def hold(reason):

        return {
            "status": "HOLD",
            "reason": reason,
            "memory_effect_certified": False,
            **boundary,
        }

    if not isinstance(baseline_vector, dict):
        return hold("BASELINE_NAMED_VECTOR_REQUIRED")

    if not isinstance(influenced_vector, dict):
        return hold("INFLUENCED_NAMED_VECTOR_REQUIRED")

    if len(baseline_vector) != 34:
        return hold("BASELINE_34D_VECTOR_REQUIRED")

    if set(baseline_vector) != set(influenced_vector):
        return hold("COGNITIVE_DIMENSION_IDENTITY_DIVERGENCE")

    rows = []

    for dimension in sorted(baseline_vector):

        if not isinstance(dimension, str):
            return hold("COGNITIVE_DIMENSION_NAME_INVALID")

        before = baseline_vector[dimension]
        after = influenced_vector[dimension]

        if type(before) not in {int, float}:
            return hold("BASELINE_DIMENSION_NOT_NUMERIC")

        if type(after) not in {int, float}:
            return hold("INFLUENCED_DIMENSION_NOT_NUMERIC")

        if not (
            math.isfinite(before)
            and math.isfinite(after)
        ):
            return hold("NONFINITE_COGNITIVE_DIMENSION")

        delta = after - before

        rows.append({
            "dimension": dimension,
            "baseline": before,
            "influenced": after,
            "delta": delta,
            "changed": delta != 0,
        })

    changed = [
        row for row in rows
        if row["changed"]
    ]

    body = {
        "dimension_count": 34,
        "changed_dimension_count": len(changed),
        "unchanged_dimension_count": 34 - len(changed),
        "dimension_deltas": rows,
        "l1_delta": sum(
            abs(row["delta"]) for row in rows
        ),
        "linf_delta": max(
            abs(row["delta"]) for row in rows
        ),
        "memory_projection_sha256":
            memory_projection_sha256,
        "numeric_difference_observed": bool(changed),
        "cognitive_quality_improvement_certified": False,
        "causal_memory_effect_certified": False,
    }

    raw = json.dumps(
        body,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")

    return {
        "status": "MEMORY_COGNITIVE_DELTA_AVAILABLE",
        "body": body,
        "effect_sha256":
            hashlib.sha256(raw).hexdigest(),
        "memory_effect_certified": False,
        **boundary,
    }



def measure_bound_tree_context_effect(tree_context):

    if not isinstance(tree_context, dict):

        return _hold(
            "MEMORY_TREE_CONTEXT_REQUIRED"
        )

    if tree_context.get("status") != (
        "MEMORY_INFLUENCED_TREE_SIGNAL_AVAILABLE"
    ):

        return _hold(
            "MEMORY_TREE_SIGNAL_UNAVAILABLE"
        )

    if tree_context.get("decision_authority") != "KX108_ONLY":
        return _hold("MEMORY_TREE_AUTHORITY_INVALID")

    if tree_context.get("execution_authorized") is not False:
        return _hold("MEMORY_TREE_EXECUTION_BOUNDARY")

    if tree_context.get("memory_write") is not False:
        return _hold("MEMORY_TREE_WRITE_BOUNDARY")

    baseline = tree_context.get("baseline_vector")

    enriched = tree_context.get("memory_enriched_vector")

    if _digest(baseline) != tree_context.get(
        "baseline_vector_sha256"
    ):
        return _hold("MEMORY_BASELINE_VECTOR_HASH_INVALID")

    if _digest(enriched) != tree_context.get(
        "enriched_vector_sha256"
    ):
        return _hold("MEMORY_ENRICHED_VECTOR_HASH_INVALID")

    result = measure_native_memory_cognitive_effect(

        baseline,

        enriched,

        memory_projection_sha256=_digest(tree_context),
    )

    if result.get("status") != (
        "MEMORY_COGNITIVE_DELTA_AVAILABLE"
    ):
        return result

    reported = tree_context.get("changed_tree_ids")

    if not isinstance(reported, (list, tuple)):
        return _hold("MEMORY_CHANGED_TREE_IDS_REQUIRED")

    actual = {
        row["dimension"]
        for row in result["body"]["dimension_deltas"]
        if row["changed"]
    }

    if set(reported) != actual:

        return _hold(

            "MEMORY_CHANGED_DIMENSION_DIVERGENCE",

            reported=list(reported),

            measured=sorted(actual),
        )

    return result



def build_live_memory_continuity_evidence(memory_context):

    from .individual_memory_point_cloud import (
        validate_memory_point_cloud_continuity,
    )

    from .stigmergic_terrain import (
        reconcile_stigmergic_observation_identity,
    )

    if not isinstance(memory_context, dict):
        return _hold("MEMORY_CONTEXT_MAPPING_REQUIRED")

    clouds = []
    worker_events = []
    historical_events = []

    stack = [("memory", memory_context)]
    visited = 0

    while stack:

        path, value = stack.pop()

        visited += 1

        if visited > 8192:

            return _hold(
                "MEMORY_CONTINUITY_BUDGET"
            )

        if isinstance(value, dict):

            if value.get("schema") == (
                "F10_INDIVIDUAL_MEMORY_POINT_CLOUD_V1"
            ):

                clouds.append({
                    "path": path,
                    "validation":
                        validate_memory_point_cloud_continuity(
                            value
                        ),
                })

                continue

            for key, item in value.items():

                child_path = path + "." + str(key)

                if key == "observation_events":

                    if isinstance(item, list):

                        worker_events.extend(
                            row for row in item
                            if isinstance(row, dict)
                        )

                    continue

                if key == "previous_observations":

                    if isinstance(item, dict):

                        if item.get("status") == (
                            "PERSISTED_STIGMERGIC_CONTEXT_AVAILABLE"
                        ):

                            item = item.get("observations")

                        else:

                            item = []

                    if isinstance(item, list):

                        historical_events.extend(
                            row for row in item
                            if isinstance(row, dict)
                        )

                    continue

                if isinstance(item, (dict, list, tuple)):

                    stack.append((
                        child_path,
                        item,
                    ))

        elif isinstance(value, (list, tuple)):

            for index, item in enumerate(value):

                if isinstance(item, (dict, list, tuple)):

                    stack.append((
                        path + "." + str(index),
                        item,
                    ))

    if (
        len(worker_events)
        + len(historical_events)
        > 16384
    ):
        return _hold("MEMORY_WORKER_EVENT_BUDGET")

    def unique(rows):

        result = {}

        for row in rows:

            result.setdefault(
                _digest(row),
                row,
            )

        return list(result.values())

    worker_events = unique(worker_events)

    historical_events = unique(historical_events)

    identity = (

        reconcile_stigmergic_observation_identity(
            historical_events,
            worker_events,
        )

        if worker_events or historical_events

        else _hold(
            "NO_STIGMERGIC_OBSERVATION_EXPOSED"
        )
    )

    body = {

        "source_memory_context_sha256":
            _digest(memory_context),

        "individual_point_clouds":
            clouds,

        "stigmergic_identity_continuity":
            identity,

        "current_worker_observation_count":
            len(worker_events),

        "historical_observation_count":
            len(historical_events),

        "individual_21d_as_global_34d":
            False,

        "historical_observations_as_new_votes":
            False,

        "new_global_memory_created":
            False,

        "persistent_memory_rewritten":
            False,

        "fresh_process_rehydration_verified":
            False,

        "continuity_certified":
            False,
    }

    return {

        "status":
            "LIVE_MEMORY_CONTINUITY_EVIDENCE_AVAILABLE",

        "body":
            body,

        "continuity_sha256":
            _digest(body),

        "decision_authority":
            "KX108_ONLY",

        "execution_authorized":
            False,

        "memory_write":
            False,

        "method_promotion":
            False,
    }
