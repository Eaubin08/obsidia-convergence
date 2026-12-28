
"""Source-bound memory continuity for X136/X137.

Historical procedural anchors are not sovereign grants.
Documentary retrieval is not fractal memory.
Session context is not permanent memory admission.
"""

from pathlib import Path
from importlib import import_module
from copy import deepcopy
from dataclasses import asdict, is_dataclass
from enum import Enum
import inspect
import hashlib
import json
import math

from .. import construction


HERE = Path(__file__).resolve().parent

HISTORY = HERE / "historical_sources"

BINDING_HASH = "26d8e5df0d8f0ee1d1e508b97ec9cf76b9ab3afb6a289284a8722d79946d276f"

STATES = {
    "X136": (
        "x136_memory_store.json.original",
        "2808a13c31ca2010486cf5ab439e65ab56fc66235550457e8d61bab89c009932",
    ),

    "X137": (
        "x137_memory_store.json.original",
        "4fd0d2bb3a269760fb84d72ca397e2f13fe387447b2e4e56b921d937f339d686",
    ),
}

ANCHORS = {

    "R25": "R25-PASSIVE-AGENT-PROJECTION-001",

    "R26": "R26-PASSIVE-AGENT-ADAPTATION-001",

    "R28": "R28-PASSIVE-SCOPE-ANNOTATION-001",

    "R29": "R29-DERIVED-SCOPE-FROM-AGENT-001",
}


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _digest(value):
    return construction._digest(value)


def _envelope(operation, payload):

    return construction._envelope(
        operation,
        {
            **payload,

            "decision_authority": "KX108_ONLY",

            "global_certification": "HOLD",

            "execution_authorized": False,

            "memory_write": False,

            "method_promoted": False,

            "verified_fact": False,
        }
    )


def _text(value, limit=65536):

    if (
        not isinstance(value, str)
        or not 1 <= len(value) <= limit
    ):
        raise ValueError("TEXT_FIELD_INVALID")

    return value


def _plain(value):

    if isinstance(value, Enum):
        return _plain(value.value)

    if is_dataclass(value):
        return _plain(asdict(value))

    if isinstance(value, Path):
        return str(value)

    if isinstance(value, dict):

        if any(not isinstance(k, str) for k in value):
            raise TypeError("NON_STRING_KEY")

        return {
            k: _plain(v)
            for k, v in value.items()
        }

    if isinstance(value, (tuple, list)):
        return [_plain(item) for item in value]

    if isinstance(value, float):

        if not math.isfinite(value):
            raise ValueError("NONFINITE_NATIVE_RESULT")

        return value

    if value is None or isinstance(value, (str, int, bool)):
        return value

    raise TypeError(
        "NATIVE_SERIALIZATION_UNSUPPORTED:"
        + type(value).__name__
    )


def _root():

    for parent in HERE.parents:

        if (
            parent
            / "brody/learning/native_grammar_construction.py"
        ).is_file():

            return parent

    raise RuntimeError("CANONICAL_ROOT_UNRESOLVED")


def _resolve(module_name, function_name):

    raw = (
        HERE / "C07_4B_NATIVE_MEMORY_BINDINGS.json"
    ).read_bytes()

    if _sha(raw) != BINDING_HASH:
        raise ValueError("MEMORY_BINDING_HASH_FAILURE")

    registry = json.loads(raw)

    record = registry.get(module_name)

    if record is None:
        raise ValueError("MEMORY_MODULE_NOT_REGISTERED")

    if function_name not in record["definitions"]:
        raise ValueError("MEMORY_FUNCTION_NOT_REGISTERED")

    path = _root() / record["path"]

    if _sha(path.read_bytes()) != record["sha256"]:
        raise RuntimeError("NATIVE_MEMORY_SOURCE_CHANGED")

    module = import_module(module_name)

    if Path(module.__file__).resolve() != path.resolve():
        raise RuntimeError("MEMORY_IMPORT_ORIGIN_DIVERGENCE")

    function = getattr(module, function_name)

    if not inspect.isfunction(function):
        raise TypeError("MEMORY_FUNCTION_REQUIRED")

    if function.__module__ != module.__name__:
        raise RuntimeError("MEMORY_FUNCTION_ORIGIN_DIVERGENCE")

    return function


def _guard(result):

    if not isinstance(result, dict):
        raise TypeError("NATIVE_MEMORY_RESULT_REQUIRED")

    if result.get("decision_authority") != "KX108_ONLY":
        raise ValueError("MEMORY_AUTHORITY_DIVERGENCE")

    for field in (
        "memory_write",
        "canonical_write",
        "graphiti_write",
        "neo4j_write",
        "allowed_to_act",
        "allowed_to_decide",
        "execution_authorized",
        "emits_act",
        "kernel_mutation",
        "x108_mutation",
        "auto_promotion",
    ):

        if result.get(field) is True:
            raise ValueError(
                "MEMORY_BOUNDARY_CONFLICT:" + field
            )

    return result


# ==================================================
# 5. EXACT PERSISTED HISTORICAL MEMORY
# ==================================================

def _historical_state(milestone):

    if milestone not in STATES:
        raise ValueError("HISTORICAL_STATE_UNSUPPORTED")

    filename, expected = STATES[milestone]

    raw = (
        HISTORY / filename
    ).read_bytes()

    if _sha(raw) != expected:
        raise ValueError("PERSISTED_MEMORY_HASH_FAILURE")

    state = json.loads(raw)

    anchors = state.get("procedural_anchors")

    if (
        not isinstance(anchors, list)
        or len(anchors) != 4
        or set(anchors) != set(ANCHORS)
    ):
        raise ValueError("PERSISTED_ANCHOR_DIVERGENCE")

    links = state.get("saved_links")

    if not isinstance(links, list):
        raise TypeError("HISTORICAL_LINK_INVENTORY_INVALID")

    for link in links:

        if not isinstance(link, dict):
            raise TypeError("HISTORICAL_LINK_INVALID")

        if link.get("governance") != "KX108_ONLY":
            raise ValueError("HISTORICAL_LINK_AUTHORITY_INVALID")

        fields = (
            "source",
            "target",
            "type",
            "strength",
            "direction",
            "evidence",
            "governance",
        )

        for field in fields:
            _text(link.get(field), 8192)

    return {

        "milestone": milestone,

        "store_version": state["store_version"],

        "store_sha256": expected,

        "procedural_anchors": anchors,

        "procedural_method_refs": [
            ANCHORS[anchor]
            for anchor in anchors
        ],

        "saved_links": deepcopy(links),

        "historical_store_reloaded": True,

        "historical_reference_integrity_verified": True,

        "relation_authenticity_verified": False,

        "historical_store_is_live_memory": False,

        "new_memory_admitted": False,
    }


def x137_persisted_memory_reload(milestone="X137"):

    state = _historical_state(milestone)

    return _envelope(
        "X137_PERSISTED_MEMORY_RELOAD",
        {
            "status": "HISTORICAL_PERSISTED_STATE_AVAILABLE",

            "memory_state": state,

            "disk_read_executed": True,

            "fresh_process_transfer_verified": False,
        }
    )


# ==================================================
# 6. PERSISTED ANCHORS TO PROCEDURAL DISPATCH
# ==================================================

def x137_persisted_procedural_dispatch(
    text,
    graph,
    passive_evidence,
    milestone="X137",
    memory_enabled=True,
):

    operation = "X137_PERSISTED_PROCEDURAL_DISPATCH"

    _text(text)

    if type(memory_enabled) is not bool:
        raise TypeError("MEMORY_FLAG_INVALID")

    if not isinstance(graph, dict):
        raise TypeError("STRUCTURAL_GRAPH_REQUIRED")

    graph = deepcopy(graph)

    before = _digest(graph)

    if not memory_enabled:

        return _envelope(
            operation,
            {
                "status": "MEMORY_OFF_BASELINE",

                "graph_after": graph,

                "graph_before_sha256": before,

                "graph_after_sha256": before,

                "historical_memory_reloaded": False,

                "procedural_chain_invoked": False,

                "added_dependencies": [],

                "memory_ablation_enabled": True,

                "baseline_is_full_normal_turn": False,
            }
        )

    state = _historical_state(milestone)

    # Anchors allow consultation of the chain.
    # They do not prove applicability or validity.

    if set(state["procedural_anchors"]) != set(ANCHORS):

        return _envelope(
            operation,
            {
                "status": "HOLD",
                "reason": "PROCEDURAL_MEMORY_INCOMPLETE",
            }
        )

    from ..x118_x120_integration.x120_procedural_session_runtime import (
        x120_r25_r29_procedural_chain,
    )

    result = x120_r25_r29_procedural_chain(
        text=text,
        graph=deepcopy(graph),
        passive_evidence=deepcopy(passive_evidence),
    )

    if not isinstance(result, dict):
        raise TypeError("PROCEDURAL_RESULT_REQUIRED")

    _guard(result)

    payload = result.get("result")

    if not isinstance(payload, dict):
        payload = {}

    candidate = payload.get("graph_after")

    if candidate is None:

        return _envelope(
            operation,
            {
                "status": "HOLD",

                "reason": "PROCEDURAL_CANDIDATE_UNAVAILABLE",

                "memory_state": state,

                "native_chain_result": result,

                "procedural_chain_invoked": True,

                "graph_after": graph,

                "historical_memory_reloaded": True,
            }
        )

    original_dependencies = graph["dependencies"]

    candidate_dependencies = candidate["dependencies"]

    if candidate["groups"] != graph["groups"]:
        raise ValueError("PROCEDURAL_GROUP_MUTATION")

    if (
        candidate_dependencies[:len(original_dependencies)]
        != original_dependencies
    ):
        raise ValueError("ORIGINAL_DEPENDENCIES_MUTATED")

    added = candidate_dependencies[
        len(original_dependencies):
    ]

    relations = [
        item.get("relation")
        for item in added
    ]

    if relations != ["AGENT", "PASSIVE_SCOPE"]:

        return _envelope(
            operation,
            {
                "status": "HOLD",

                "reason": "PROCEDURAL_RELATION_DIVERGENCE",

                "native_chain_result": result,

                "candidate_graph": candidate,

                "graph_after": graph,
            }
        )

    return _envelope(
        operation,
        {
            "status": "PERSISTED_METHOD_CANDIDATE_AVAILABLE",

            "memory_state": state,

            "native_chain_result": result,

            "graph_before_sha256": before,

            "graph_after_sha256": _digest(candidate),

            "graph_after": candidate,

            "added_dependencies": added,

            "produced_relations": relations,

            "historical_memory_reloaded": True,

            "procedural_chain_invoked": True,

            "memory_anchors_consumed": True,

            "external_teacher_called": False,

            "independent_causal_certification": False,

            "passive_evidence_origin": "CALLER_SUPPLIED",

            "canonical_graph_mutated": False,

            "normal_turn_dispatch_connected": False,
        }
    )


# ==================================================
# 7. NATIVE PROJECT AND SESSION MEMORY
# ==================================================

def _call(module_name, function_name, **arguments):

    try:

        fn = _resolve(
            module_name,
            function_name,
        )

        inspect.signature(fn).bind(**arguments)

        result = _plain(
            fn(**arguments)
        )

        _guard(result)

        return {

            "status": "NATIVE_CALL_RETURNED",

            "module": module_name,

            "function": function_name,

            "result": result,

            "result_sha256": _digest(result),
        }

    except Exception as exc:

        return {

            "status": "HOLD",

            "module": module_name,

            "function": function_name,

            "reason": type(exc).__name__,

            "detail": str(exc)[:2048],
        }


def _native_context(
    query,
    session_id,
    memory_required=True,
    limit=8,
):

    _text(query, 8192)

    _text(session_id, 256)

    if type(memory_required) is not bool:
        raise TypeError("MEMORY_REQUIRED_FLAG_INVALID")

    if type(limit) is not int or not 1 <= limit <= 32:
        raise ValueError("MEMORY_RETRIEVAL_LIMIT_INVALID")

    project = _call(

        "apps.obsidia_api.brody_project_memory_runtime",

        "build_project_memory_snapshot",
    )

    session = _call(

        "apps.obsidia_api.brody_session_memory_runtime",

        "build_session_memory_snapshot",

        session_id=session_id,

        current_user_message=query,
    )

    followup = _call(

        "apps.obsidia_api.brody_session_memory_runtime",

        "resolve_session_followup",

        session_id=session_id,

        current_message=query,
    )

    if memory_required:

        try:
            from ..x138_x144_integration.portable_native_data import native_memory_index
            _verified_index_path = native_memory_index()
            retrieval = _call(
                "brody.memory.native_reader",
                "build_native_memory_retrieval_snapshot",
                query=query,
                memory_required=True,
                limit=limit,
                index_path=_verified_index_path,
            )
        except Exception as exc:
            retrieval = {
                "status": "HOLD",
                "reason": type(exc).__name__,
                "detail": str(exc)[:1024],
            }

    else:

        retrieval = {

            "status": "NOT_REQUESTED",

            "reason": "MEMORY_ACTIVATION_DISABLED",
        }

    components = {

        "project_memory": project,

        "session_memory": session,

        "session_followup": followup,

        "documentary_retrieval": retrieval,
    }

    returned = [

        name

        for name, component in components.items()

        if component["status"] == "NATIVE_CALL_RETURNED"
    ]

    holds = [

        name

        for name, component in components.items()

        if component["status"] == "HOLD"
    ]

    return {

        "status": (
            "NATIVE_MEMORY_CONTEXT_RETURNED"
            if returned
            else "HOLD"
        ),

        "session_id": session_id,

        "query_sha256": _sha(query.encode("utf-8")),

        "components": components,

        "returned_components": returned,

        "held_components": holds,

        "component_return_means_memory_ready": False,

        "memory_retrieval_requested": memory_required,

        "memzum_activation_computed_here": False,

        "documentary_memory_is_fractal_memory": False,

        "session_memory_is_procedural_memory": False,

        "live_fractal_graph_connected": False,

        "memory_admission_requested": False,
    }


def x137_native_memory_context(
    query,
    session_id="local",
    memory_required=True,
    limit=8,
):

    return _envelope(
        "X137_NATIVE_MEMORY_CONTEXT",
        _native_context(
            query,
            session_id,
            memory_required,
            limit,
        )
    )


# ==================================================
# 8. MULTI-PLANE MEMORY CONTINUITY
# ==================================================

def x137_memory_continuity_context(
    query,
    session_id="local",
    milestone="X137",
    memory_required=True,
    include_teacher=True,
    limit=8,
):

    operation = "X137_MEMORY_CONTINUITY_CONTEXT"

    if type(include_teacher) is not bool:
        raise TypeError("TEACHER_FLAG_INVALID")

    native = _native_context(
        query,
        session_id,
        memory_required,
        limit,
    )

    historical = _historical_state(
        milestone
    )

    procedural = None
    procedural_error = None

    try:

        from ..x126_x130_integration.x130_experience_memory_runtime import (
            x106_historical_experience_reload,
        )

        procedural = x106_historical_experience_reload(
            include_teacher=include_teacher
        )

        _guard(procedural)

    except Exception as exc:

        procedural_error = {

            "reason": type(exc).__name__,

            "detail": str(exc)[:2048],
        }

    planes = {

        "native_project_session_documentary":
            native,

        "historical_fractal_snapshot":
            historical["saved_links"],

        "historical_procedural_anchors":
            historical["procedural_anchors"],

        "historical_x106_experiences":
            procedural,

        "live_fractal_graph":
            None,
    }

    return _envelope(
        operation,
        {
            "status": "MULTIPLANE_MEMORY_CONTEXT_AVAILABLE",

            "session_id": session_id,

            "planes": planes,

            "planes_sha256": _digest(planes),

            "historical_store_sha256":
                historical["store_sha256"],

            "procedural_reload_error":
                procedural_error,

            "memory_planes_preserved_separately": True,

            "historical_memory_substituted_for_live_memory": False,

            "procedural_provenance_preserved": True,

            "live_fractal_memory_binding": "PENDING",

            "automatic_session_rehydration": "PENDING",

            "normal_turn_memory_consumption": "PENDING",

            "cross_plane_semantic_relations_invented": False,

            "current_memory_functionality_certified": False,
        }
    )
