
"""Source-bound automatic fractal activation.

Exact lexical and structural matching.
No invented semantic equivalence.
No permanent knowledge admission.
"""

from pathlib import Path
from copy import deepcopy
from importlib import import_module

import hashlib
import json
import unicodedata

from .live_session_memory import (
    project_live_session_graph,
)

from ..x144_native_producer_runtime import (
    _plain,
)

HERE = Path(__file__).resolve().parent

BINDING_HASH = "6ecd5fe23bb24637d522060b1f236de8d06493f2721755b58d64dd380d166ba5"

MAX_UNITS = 512

MAX_SEEDS = 32


def _digest(value):

    return hashlib.sha256(

        json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")

    ).hexdigest()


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


def resolve_cognitive_function(module_name, function_name):

    raw = (
        HERE / "AUTOMATIC_COGNITIVE_BINDINGS.json"
    ).read_bytes()

    if hashlib.sha256(raw).hexdigest() != BINDING_HASH:

        raise ValueError("COGNITIVE_BINDING_HASH_FAILURE")

    record = json.loads(raw)[module_name]

    if function_name not in record["functions"]:

        raise ValueError("COGNITIVE_FUNCTION_NOT_REGISTERED")

    path = _root() / record["path"]

    if hashlib.sha256(path.read_bytes()).hexdigest() != (
        record["sha256"]
    ):

        raise ValueError("COGNITIVE_SOURCE_CHANGED")

    module = import_module(module_name)

    if Path(module.__file__).resolve() != path.resolve():

        raise ValueError("COGNITIVE_IMPORT_ORIGIN_DIVERGENCE")

    function = getattr(module, function_name)

    if not callable(function):

        raise TypeError("COGNITIVE_FUNCTION_REQUIRED")

    return function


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
# 3. EXTRACT ATTESTED STRUCTURAL UNITS
# ==================================================

def extract_structural_entities(text, language):

    if (
        not isinstance(text, str)
        or not 1 <= len(text) <= 8192
    ):

        return _hold("STRUCTURAL_TEXT_INVALID")

    if language not in {"fr", "en"}:

        return _hold("STRUCTURAL_LANGUAGE_UNSUPPORTED")

    parse = resolve_cognitive_function(

        "brody.linguistic.french_grammar",

        "parse_utterance",
    )

    frame = parse(
        text,
        language=language,
    )

    payload = _plain(frame)

    if not isinstance(payload, dict):

        return _hold("NATIVE_FRAME_UNAVAILABLE")

    units = []
    seen = set()

    def visit(value, depth=0):

        if depth > 32 or len(units) >= MAX_UNITS:

            return

        if isinstance(value, dict):

            span = value.get("span")

            if (
                isinstance(span, (list, tuple))
                and len(span) == 2
                and all(type(x) is int for x in span)
                and 0 <= span[0] < span[1] <= len(text)
            ):

                start, end = span

                surface = text[start:end]

                declared_surface = value.get("surface")

                if (
                    isinstance(declared_surface, str)
                    and declared_surface != surface
                ):

                    return

                if surface.strip():

                    identity = (
                        start,
                        end,
                        surface,
                    )

                    if identity not in seen:

                        seen.add(identity)

                        units.append({

                            "surface": surface,

                            "normalized_surface":
                                _normalize(surface),

                            "span": [start, end],

                            "source_attested": True,
                        })

            for child in value.values():

                visit(child, depth + 1)

        elif isinstance(value, list):

            for child in value:

                visit(child, depth + 1)

    visit(payload)

    units.sort(
        key=lambda item: (
            item["span"][0],
            item["span"][1],
        )
    )

    return {

        "status": (

            "STRUCTURAL_ENTITIES_AVAILABLE"

            if units

            else "HOLD"
        ),

        "source_sha256":

            hashlib.sha256(
                text.encode("utf-8")
            ).hexdigest(),

        "language": language,

        "units": units,

        "native_parser_invoked": True,

        "source_span_validation": True,

        "unattested_lemma_inference": False,

        "unit_budget_reached":
            len(units) >= MAX_UNITS,

        "decision_authority": "KX108_ONLY",
    }


# ==================================================
# 4. EXACT ENTITY-TO-MEMORY BINDING
# ==================================================

def select_memory_seeds(structural, graph):

    if not isinstance(structural, dict):

        return _hold("STRUCTURAL_ENTITIES_UNAVAILABLE")

    if structural.get("status") != (
        "STRUCTURAL_ENTITIES_AVAILABLE"
    ):

        return _hold("NO_ATTESTED_STRUCTURAL_ENTITIES")

    if not isinstance(graph, dict):

        return _hold("FRACTAL_GRAPH_UNAVAILABLE")

    if graph.get("status") not in {

        "LIVE_SESSION_GRAPH_AVAILABLE",

        "EMPTY_SESSION_GRAPH",
    }:

        return _hold("FRACTAL_GRAPH_NOT_AVAILABLE")

    node_index = {}

    for node in graph.get("global_nodes", []):

        if not isinstance(node, str):

            continue

        key = _normalize(node)

        node_index.setdefault(
            key,
            set(),
        ).add(node)

    seeds = set()

    bindings = []

    ambiguous = []

    for unit in structural["units"]:

        key = unit["normalized_surface"]

        matches = node_index.get(
            key,
            set(),
        )

        if len(matches) > 1:

            ambiguous.append({

                "unit": unit,

                "candidate_nodes": sorted(matches),
            })

            continue

        if len(matches) != 1:

            continue

        node = next(iter(matches))

        if (
            node not in seeds
            and len(seeds) >= MAX_SEEDS
        ):

            continue

        seeds.add(node)

        bindings.append({

            "entity": node,

            "surface": unit["surface"],

            "span": unit["span"],

            "basis": "EXACT_NORMALIZED_SURFACE",

            "source_attested": True,

            "semantic_identity_certified": False,
        })

    return {

        "status": (

            "MEMORY_SEEDS_AVAILABLE"

            if seeds

            else "NO_EXACT_MEMORY_SEED"
        ),

        "seeds": sorted(seeds),

        "bindings": bindings,

        "ambiguous_bindings": ambiguous,

        "arbitrary_semantic_mapping": False,

        "automatic_disambiguation": False,

        "decision_authority": "KX108_ONLY",
    }


# ==================================================
# 5. ACTIVE FRACTAL PROJECTION
# ==================================================

def activate_fractal_memory(
    text,
    language,
    active_session,
    existing_graph=None,
    max_depth=3,
    node_budget=128,
):

    try:

        if existing_graph is None:

            global_graph = project_live_session_graph(
                active_session
            )

        else:

            global_graph = deepcopy(existing_graph)

        if not isinstance(global_graph, dict) or global_graph.get("status") not in {
            "LIVE_SESSION_GRAPH_AVAILABLE", "EMPTY_SESSION_GRAPH",
        }:
            return _hold("LIVE_FRACTAL_GRAPH_UNAVAILABLE", global_graph=global_graph)

        structural = extract_structural_entities(
            text,
            language,
        )

        if structural.get("status") != "STRUCTURAL_ENTITIES_AVAILABLE":
            return _hold("STRUCTURAL_ENTITY_EXTRACTION_UNAVAILABLE", structural_entities=structural,
                         global_graph=global_graph)

        seeds = select_memory_seeds(
            structural,
            global_graph,
        )

        if seeds.get("status") not in {"MEMORY_SEEDS_AVAILABLE", "NO_EXACT_MEMORY_SEED"}:
            return _hold("MEMORY_SEED_SELECTION_UNAVAILABLE", seed_selection=seeds,
                         structural_entities=structural, global_graph=global_graph)

        if seeds.get("status") == "NO_EXACT_MEMORY_SEED":

            return {

                "status": "NO_ACTIVE_MEMORY_PATH",

                "structural_entities": structural,

                "seed_selection": seeds,

                "global_graph": global_graph,

                "active_projection_performed": False,

                "memory_write": False,

                "execution_authorized": False,

                "decision_authority": "KX108_ONLY",
            }

        active_graph = project_live_session_graph(

            active_session,

            active_entities=seeds["seeds"],

            max_depth=max_depth,

            node_budget=node_budget,
        )

        if active_graph.get("status") != (
            "LIVE_SESSION_GRAPH_AVAILABLE"
        ):

            return _hold(

                "ACTIVE_FRACTAL_PROJECTION_UNAVAILABLE",

                active_graph=active_graph,
            )

        if active_graph.get(
            "global_map_sha256"
        ) != global_graph.get(
            "global_map_sha256"
        ):

            return _hold("GLOBAL_MAP_CHANGED_DURING_ACTIVATION")

        layer = active_graph["active_layer"]

        return {

            "schema": "F10_AUTOMATIC_FRACTAL_ACTIVATION_V1",

            "status": "ACTIVE_FRACTAL_CONTEXT_AVAILABLE",

            "structural_entities": structural,

            "seed_selection": seeds,

            "active_graph": active_graph,

            "active_node_count":
                len(layer["nodes"]),

            "active_link_count":
                len(layer["links"]),

            "global_map_preserved": True,

            "automatic_entity_seeding": True,

            "active_projection_performed": True,

            "native_tree_mapper_bound": True,

            "native_tree_mapper_invoked": False,

            "automatic_tree_mapping": False,

            "knowledge_admission": False,

            "memory_write": False,

            "execution_authorized": False,

            "decision_authority": "KX108_ONLY",
        }

    except Exception as exc:

        return _hold(

            type(exc).__name__,

            detail=str(exc)[:1024],
        )
