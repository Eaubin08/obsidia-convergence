
from copy import deepcopy
from dataclasses import asdict, is_dataclass
from enum import Enum
from pathlib import Path
import json
import math
import hashlib

from .. import construction

from .historical_passive_scope import (
    passive_scope,
    derived_scope,
)


REGISTRY_HASH = (
    "cf2dda91eb8fbf108a7bd65890955fddef6fd6404bd9b21a110e6b13084e54d4"
)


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


def _digest(value):
    return construction._digest(value)


def _text(value, limit=65536):

    if (
        not isinstance(value, str)
        or not value
        or len(value) > limit
    ):
        raise ValueError("TEXT_FIELD_INVALID")

    return value


def _number(value):

    if (
        type(value) not in {int, float}
        or not math.isfinite(value)
        or abs(value) > 1e15
    ):
        raise ValueError("COORDINATE_INVALID")

    return float(value)


def _ratio(value):

    value = _number(value)

    if not 0 <= value <= 1:
        raise ValueError("QUALITY_INVALID")

    return value


def _plain(value):

    if isinstance(value, Enum):
        return _plain(value.value)

    if is_dataclass(value):
        return _plain(asdict(value))

    if isinstance(value, dict):
        return {
            str(k): _plain(v)
            for k, v in value.items()
        }

    if isinstance(value, (tuple, list)):
        return [_plain(item) for item in value]

    if value is None:
        return None

    if isinstance(value, (str, int, float, bool)):
        return value

    raise TypeError(
        "NATIVE_SERIALIZATION_UNSUPPORTED:"
        + type(value).__name__
    )


# ==================================================
# X120 - PROCEDURAL METHOD REGISTRY
# ==================================================

def x120_procedural_registry(
    method_id=None,
):

    raw = (
        Path(__file__).parent
        / "G18_PROCEDURAL_MEMORY_ADAPTER.jsonl"
    ).read_bytes()

    if hashlib.sha256(raw).hexdigest() != REGISTRY_HASH:
        raise ValueError("REGISTRY_INTEGRITY_FAILURE")

    rows = [
        json.loads(line)
        for line in raw.decode("utf-8-sig").splitlines()
        if line.strip()
    ]

    if method_id is not None:

        _text(method_id, 256)

        rows = [
            row for row in rows
            if row["id"] == method_id
        ]

    return _envelope(
        "X120_PROCEDURAL_REGISTRY",
        {
            "status":
                "METHODS_AVAILABLE"
                if rows else "HOLD",

            "methods": rows,

            "method_count": len(rows),

            "registry_sha256": REGISTRY_HASH,

            "historical_registry_reused": True,

            "current_applicability_verified": False,

            "canonical_router_registration": False,

            "native_memory_written": False,
        }
    )


# ==================================================
# VALIDATE STRUCTURAL GRAPH INPUT
# ==================================================

def _graph(graph):

    if not isinstance(graph, dict):
        raise TypeError("GRAPH_REQUIRED")

    graph = deepcopy(graph)

    groups = graph.get("groups")
    deps = graph.get("dependencies")

    if (
        not isinstance(groups, list)
        or not isinstance(deps, list)
        or len(groups) > 2048
        or len(deps) > 4096
    ):
        raise ValueError("GRAPH_INVENTORY_INVALID")

    ids = set()

    for group in groups:

        if not isinstance(group, dict):
            raise TypeError("GROUP_INVALID")

        identity = _text(
            group.get("id"), 1024
        )

        _text(group.get("kind"), 256)

        if identity in ids:
            raise ValueError("DUPLICATE_GROUP_ID")

        ids.add(identity)

        span = group.get("span")

        if (
            not isinstance(span, (list, tuple))
            or len(span) != 2
            or any(type(v) is not int for v in span)
            or not 0 <= span[0] < span[1]
        ):
            raise ValueError("GROUP_SPAN_INVALID")

    for dep in deps:

        if not isinstance(dep, dict):
            raise TypeError("DEPENDENCY_INVALID")

        _text(dep.get("relation"), 256)

        if dep["relation"] == "AGENT":

            governor = dep.get("governor")

            if governor not in ids:
                raise ValueError("AGENT_GOVERNOR_UNKNOWN")

    return graph


def _passive_candidate(
    graph,
    language,
    mechanism,
):

    if language != "fr":
        raise ValueError(
            "HISTORICAL_FR_GRAPH_DOMAIN_REQUIRED"
        )

    graph = _graph(graph)

    before_hash = _digest(graph)

    agents = [
        dep
        for dep in graph["dependencies"]
        if dep.get("relation") == "AGENT"
    ]

    if len(agents) != 1:

        return {
            "status": "HOLD",
            "reason": "AGENT_NOT_UNIQUE",
            "graph_before": graph,
            "graph_after": None,
        }

    agent = agents[0]

    governor = agent["governor"]

    target = next(
        (
            group
            for group in graph["groups"]
            if group["id"] == governor
            and group["kind"] == "VP"
        ),
        None,
    )

    if target is None:

        return {
            "status": "HOLD",
            "reason": "AGENT_GOVERNOR_NOT_VP",
            "graph_before": graph,
            "graph_after": None,
        }

    if mechanism == "R28":

        output, trace = passive_scope(graph)

    elif mechanism == "R29":

        output, trace = derived_scope(graph)

    else:

        raise ValueError("MECHANISM_UNSUPPORTED")

    if _digest(graph) != before_hash:
        raise ValueError("INPUT_GRAPH_MUTATED")

    applied = trace.get("applied") is True

    if applied:

        if output["groups"] != graph["groups"]:
            raise ValueError("GROUP_INVENTORY_MUTATED")

        if (
            output["dependencies"][:-1]
            != graph["dependencies"]
        ):
            raise ValueError(
                "EXISTING_DEPENDENCIES_MUTATED"
            )

        added = output["dependencies"][-1]

        if (
            added.get("relation") != "PASSIVE_SCOPE"
            or added.get("dependent") != governor
            or added.get("governor") != governor
        ):
            raise ValueError(
                "PASSIVE_SCOPE_TARGET_DIVERGENCE"
            )

        restored = deepcopy(output)
        restored["dependencies"].pop()

        if restored != graph:
            raise ValueError(
                "UNRELATED_GRAPH_MUTATION"
            )

    elif output != graph:

        raise ValueError(
            "UNDECLARED_GRAPH_MUTATION"
        )

    return {
        "status": (
            "STRUCTURAL_CANDIDATE_AVAILABLE"
            if applied
            else "HOLD"
        ),

        "mechanism": mechanism,

        "graph_before_sha256": before_hash,

        "graph_after_sha256": _digest(output),

        "graph_after": output,

        "historical_transform_trace": trace,

        "historical_body_invoked": True,

        "input_graph_origin":
            "CALLER_SUPPLIED",

        "agent_independently_verified": False,

        "historical_provenance": (
            "CODEX_ASSISTED"
            if mechanism == "R28"
            else "DERIVED_FROM_HISTORICAL_AGENT"
        ),

        "new_native_method_discovered": False,

        "canonical_graph_mutated": False,

        "complete_grammar_verified": False,

        "effective_gate": "HOLD",
    }


# ==================================================
# R28 - PASSIVE SCOPE COMPOSITION
# ==================================================

def x120_passive_scope_composition(
    graph,
    language="fr",
):

    return _envelope(
        "X120_PASSIVE_SCOPE_COMPOSITION",
        _passive_candidate(
            graph,
            language,
            "R28",
        )
    )


# ==================================================
# R29 - PASSIVE SCOPE DERIVATION
# ==================================================

def x120_passive_scope_derivation(
    graph,
    language="fr",
):

    return _envelope(
        "X120_PASSIVE_SCOPE_DERIVATION",
        _passive_candidate(
            graph,
            language,
            "R29",
        )
    )


# ==================================================
# X120 - MULTIMODAL WORKING STATE
# ==================================================

def x120_multimodal_working_state(
    query,
    telemetry=None,
    spatial_edges=None,
    memory_items=None,
    session_history=None,
):

    operation = "X120_MULTIMODAL_WORKING_STATE"

    _text(query)

    if telemetry is not None:

        if not isinstance(telemetry, dict):
            raise TypeError("TELEMETRY_REQUIRED")

        telemetry = deepcopy(telemetry)

        telemetry["coordinate"] = _number(
            telemetry.get("coordinate")
        )

        telemetry["quality"] = _ratio(
            telemetry.get("quality")
        )

        _text(
            telemetry.get("sensor_id"),
            256,
        )

        if telemetry.get("source") not in {
            "OBSERVED", "CORRUPTED"
        }:
            raise ValueError(
                "TELEMETRY_SOURCE_UNSUPPORTED"
            )

        # A corrupted source cannot become KNOWN
        # through a high declared quality.

        if (
            telemetry["source"] == "CORRUPTED"
            and telemetry["quality"] >= 0.5
        ):
            return _envelope(
                operation,
                {
                    "status": "HOLD",
                    "reason":
                        "CONTRADICTORY_TELEMETRY_QUALITY",
                    "native_fusion_invoked": False,
                }
            )

    if spatial_edges is None:
        spatial_edges = []

    if (
        not isinstance(spatial_edges, list)
        or len(spatial_edges) > 256
    ):
        raise ValueError("SPATIAL_EDGE_INVENTORY_INVALID")

    edges = []

    for edge in spatial_edges:

        if (
            not isinstance(edge, (tuple, list))
            or len(edge) != 3
        ):
            raise ValueError("SPATIAL_EDGE_INVALID")

        for item in edge:
            _text(item, 1024)

        edges.append(tuple(edge))

    if memory_items is None:
        memory_items = {}

    if (
        not isinstance(memory_items, dict)
        or len(memory_items) > 256
    ):
        raise ValueError("MEMORY_INVENTORY_INVALID")

    if session_history is None:
        session_history = []

    if (
        not isinstance(session_history, list)
        or len(session_history) > 256
        or any(
            not isinstance(row, dict)
            for row in session_history
        )
    ):
        raise ValueError("SESSION_HISTORY_INVALID")

    try:

        from ..x131_x137_integration.current_ucr_runtime_bindings import (
            multimodal_adapter,
        )
        fusion = multimodal_adapter()

    except (ImportError, OSError, RuntimeError, ValueError, TypeError) as exc:

        return _envelope(
            operation,
            {
                "status": "HOLD",
                "reason":
                    "CANONICAL_FUSION_DEPENDENCY_UNAVAILABLE",
                "detail": str(exc)[:2048],
                "fallback_engine_used": False,
            }
        )

    registry, trace = (
        fusion.assemble_multimodal_working_state(
            query,

            telemetry=telemetry,

            spatial_edges=edges,

            memory_items=deepcopy(memory_items),

            session_history=deepcopy(session_history),
        )
    )

    entries = [
        _plain(entry)
        for entry in registry.list_entries()
    ]

    return _envelope(
        operation,
        {
            "status": "WORKING_STATE_AVAILABLE",

            "entries": entries,

            "trace": _plain(trace),

            "entry_count": len(entries),

            "registry_sha256": _digest(entries),

            "historical_assembly_body_invoked": False,
            "canonical_x138_fusion_invoked": True,

            "native_working_state_registry_invoked": True,

            "native_pws_invoked":
                fusion.get_native_pws_state().update_count > 0,

            "native_scene_graph_invoked":
                bool(edges),

            "observation_origin":
                "CALLER_SUPPLIED",

            "historical_known_status_is_verified_fact":
                False,

            "independent_sensor_authenticity_verified":
                False,

            "live_pws_session_persisted": False,

            "live_memory_store_written": False,

            "historical_relative_metric_used": False,

            "effective_gate": "HOLD",
        }
    )


# ==================================================
# X120 - STRICT RELATIVE METRIC
# ==================================================

def x120_bound_relative_metric(
    observations,
    entity_a,
    entity_b,
    expected_frame,
    expected_unit,
    maximum_time_delta=0.0,
    minimum_quality=0.5,
):

    operation = "X120_BOUND_RELATIVE_METRIC"

    for value in (
        entity_a,
        entity_b,
        expected_frame,
        expected_unit,
    ):
        _text(value, 1024)

    if entity_a == entity_b:
        raise ValueError("ENTITIES_NOT_DISTINCT")

    max_delta = _number(maximum_time_delta)

    if max_delta < 0:
        raise ValueError("TIME_DELTA_INVALID")

    minimum_quality = _ratio(minimum_quality)

    if (
        not isinstance(observations, list)
        or not 1 <= len(observations) <= 256
    ):
        raise ValueError("OBSERVATION_INVENTORY_INVALID")

    observations = deepcopy(observations)

    matches = {
        entity_a: [],
        entity_b: [],
    }

    for row in observations:

        if not isinstance(row, dict):
            raise TypeError("OBSERVATION_INVALID")

        entity = _text(row.get("entity"), 1024)

        if entity not in matches:
            continue

        _text(row.get("source_ref"), 2048)

        if (
            row.get("status") != "OBSERVED"
            or row.get("frame") != expected_frame
            or row.get("unit") != expected_unit
        ):
            continue

        if _ratio(row.get("quality")) < minimum_quality:
            continue

        row["coordinate"] = _number(
            row.get("coordinate")
        )

        row["time"] = _number(
            row.get("time")
        )

        matches[entity].append(row)

    if any(
        len(rows) != 1
        for rows in matches.values()
    ):
        return _envelope(
            operation,
            {
                "status": "HOLD",

                "reason":
                    "MISSING_OR_AMBIGUOUS_COORDINATE",

                "match_counts": {
                    entity: len(rows)
                    for entity, rows in matches.items()
                },

                "distance": None,

                "default_coordinate_used": False,
            }
        )

    a = matches[entity_a][0]
    b = matches[entity_b][0]

    delta_t = abs(
        a["time"] - b["time"]
    )

    if delta_t > max_delta:

        return _envelope(
            operation,
            {
                "status": "HOLD",

                "reason":
                    "TEMPORAL_REFERENCE_DIVERGENCE",

                "time_delta": delta_t,

                "distance": None,
            }
        )

    distance = abs(
        b["coordinate"]
        - a["coordinate"]
    )

    return _envelope(
        operation,
        {
            "status": "RELATIVE_METRIC_AVAILABLE",

            "entity_a": entity_a,
            "entity_b": entity_b,

            "distance": distance,

            "unit": expected_unit,
            "frame": expected_frame,

            "dimension": 1,

            "time_delta": delta_t,

            "observations": [a, b],

            "observations_sha256":
                _digest([a, b]),

            "entity_identity_bound": True,

            "same_declared_reference_frame": True,

            "default_coordinate_used": False,

            "uncertain_observation_used": False,

            "historical_metric_replaced_by_strict_adaptation":
                True,

            "coordinate_authenticity_verified": False,

            "physical_world_fact_verified": False,

            "effective_gate": "HOLD",
        }
    )
