
from copy import deepcopy
from collections import defaultdict, deque
from dataclasses import asdict, is_dataclass
import ast
import hashlib
import inspect
import json

from .. import construction

from .x129_historical_selector import (
    select_x95_native_experience,
)

from ..x90_x99_learning import (
    x95_experience_schema as schema95,
)

from ..x90_x99_learning.x92_x95_native_runtime import (
    transform,
)

from ..x121_x125_integration.native_bindings import (
    resolve_native_definition,
)


TARGETS = {

    "brody/linguistic/french_grammar.py": "fr",

    "brody/linguistic/english_grammar.py": "en",
}

FRACTAL = "brody.memory.fractal"

CODE_DOMAIN = "DOMAIN_PYTHON_AST_CODE"

SURFACE_DOMAIN = "DOMAIN_LINGUISTIC_SURFACE"


def _digest(value):
    return construction._digest(value)


def _sha(source):
    return hashlib.sha256(
        source.encode("utf-8")
    ).hexdigest()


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
        or not value
        or len(value) > limit
    ):
        raise ValueError("TEXT_FIELD_INVALID")

    return value


def _hash(value):

    if (
        not isinstance(value, str)
        or len(value) != 64
        or any(
            c not in "0123456789abcdef"
            for c in value
        )
    ):
        raise ValueError("SHA256_REQUIRED")

    return value


def _strings(values, limit=256):

    if (
        not isinstance(values, list)
        or len(values) > limit
        or any(
            not isinstance(item, str)
            or not item
            or len(item) > 8192
            for item in values
        )
    ):
        raise ValueError("STRING_INVENTORY_INVALID")

    return deepcopy(values)


def _record(value):

    if isinstance(value, dict):
        return deepcopy(value)

    if is_dataclass(value):
        return asdict(value)

    if hasattr(value, "to_dict"):
        return deepcopy(value.to_dict())

    raise TypeError("EXPERIENCE_RECORD_INVALID")


def _historical_inventory():

    values = schema95.build_full_phase_a_experiences()

    if not isinstance(values, (tuple, list)):
        raise TypeError("HISTORICAL_EXPERIENCE_BASE_INVALID")

    rows = [_record(value) for value in values]

    ids = [
        row["mechanism_id"]
        for row in rows
    ]

    if len(set(ids)) != len(ids):
        raise ValueError("DUPLICATE_METHOD_ID")

    return rows


# ==================================================
# X129 - TYPED METHOD SELECTION
# ==================================================

def _select(
    request,
    source,
):

    if not isinstance(request, dict):
        raise TypeError("TYPED_REQUEST_REQUIRED")

    request = deepcopy(request)

    domain = request.get("domain")

    if domain == SURFACE_DOMAIN:

        return {
            "status": "HOLD",

            "reason":
                "REJECT_SURFACE_CONVERSATIONAL_NOT_CODE",

            "request_domain": domain,

            "selected_method": None,

            "source_transformed": False,

            "historical_selector_invoked": False,
        }

    if domain != CODE_DOMAIN:

        return {
            "status": "HOLD",

            "reason": "REFUSAL_DOMAIN_MISMATCH",

            "selected_method": None,
        }

    if any(
        field in request
        for field in (
            "method_id",
            "mechanism_id",
            "expected_method",
            "oracle_method_id",
        )
    ):
        raise ValueError(
            "FORCED_METHOD_SELECTION_REJECTED"
        )

    if (
        not isinstance(source, str)
        or not 1 <= len(source) <= 500000
    ):
        raise ValueError("TARGET_SOURCE_INVALID")

    ast.parse(source)

    targets = request.get("repo_targets")

    if (
        not isinstance(targets, list)
        or len(targets) != 1
        or not isinstance(targets[0], str)
        or targets[0] not in TARGETS
    ):
        raise ValueError("TYPED_TARGET_REQUIRED")

    target = targets[0]

    language = request.get("language")

    if TARGETS[target] != language:
        raise ValueError("TARGET_LANGUAGE_DIVERGENCE")

    symptoms = _strings(
        request.get("symptom_tokens"),
        limit=128,
    )

    if not symptoms:
        raise ValueError("SYMPTOM_REQUIRED")

    utterance = _text(
        request.get("utterance")
    )

    rows = _historical_inventory()

    compatible = []
    rejected = []

    for row in rows:

        pre = row["preconditions"]

        suffix = pre.get("target_suffix")

        if (
            pre.get("language") != language
            or not isinstance(suffix, str)
            or not suffix
            or not target.endswith(suffix)
        ):

            rejected.append({
                "mechanism_id": row["mechanism_id"],
                "reason": "REFUSAL_DOMAIN_MISMATCH",
            })

            continue

        compatible.append(row)

    native_request = {
        "is_code_problem": True,
        "repo_targets": targets,
        "utterance": utterance,
        "symptom_tokens": symptoms,
    }

    selected, verdict, reason = (
        select_x95_native_experience(
            native_request,
            compatible,
            source,
        )
    )

    if selected is not None:

        if selected not in compatible:
            raise ValueError(
                "SELECTED_METHOD_NOT_IN_NATIVE_INVENTORY"
            )

    return {
        "status": (
            "METHOD_CANDIDATE_SELECTED"
            if selected is not None
            else "HOLD"
        ),

        "historical_selection_verdict": verdict,

        "reason": reason,

        "request_domain": domain,

        "target": target,

        "language": language,

        "source_sha256": _sha(source),

        "selected_method": selected,

        "compatible_method_count": len(compatible),

        "rejected_methods": rejected,

        "historical_selector_invoked": True,

        "historical_inventory_sha256": _digest(rows),

        "method_id_injected": False,

        "external_teacher_called": False,

        "source_transformed": False,

        "selection_correctness_certified": False,

        "new_native_method_discovered": False,
    }


def x129_typed_experience_selection(
    request,
    source=None,
):

    return _envelope(
        "X129_TYPED_EXPERIENCE_SELECTION",
        _select(request, source),
    )


# ==================================================
# X129 - SELECTION TO NATIVE CONSTRUCTION
# ==================================================

def x129_typed_method_construction(
    request,
    source=None,
):

    operation = "X129_TYPED_METHOD_CONSTRUCTION"

    selection = _select(
        request,
        source,
    )

    if selection["status"] != (
        "METHOD_CANDIDATE_SELECTED"
    ):

        return _envelope(
            operation,
            {
                "status": "HOLD",

                "selection": selection,

                "candidate_source": None,

                "native_transform_invoked": False,
            }
        )

    experience = schema95.GenericExperience(
        **selection["selected_method"]
    )

    result = transform(
        source,
        selection["target"],
        experience,
    )

    if not isinstance(result, dict):
        raise TypeError("NATIVE_TRANSFORM_RESULT_INVALID")

    candidate = result.get("candidate_source")

    if candidate is not None:

        if not isinstance(candidate, str):
            raise TypeError("CANDIDATE_SOURCE_INVALID")

        if len(candidate) > 1000000:
            raise ValueError("CANDIDATE_SIZE_LIMIT")

        compile(
            candidate,
            "<x129_typed_candidate>",
            "exec",
        )

        if _sha(candidate) != result.get("after_sha256"):
            raise ValueError("CANDIDATE_HASH_DIVERGENCE")

    return _envelope(
        operation,
        {
            "status": (
                "TYPED_CANDIDATE_AVAILABLE"
                if candidate is not None
                else "HOLD"
            ),

            "selection": selection,

            "transformation": result,

            "candidate_source": candidate,

            "native_transform_invoked": True,

            "source_sha256": _sha(source),

            "candidate_sha256": (
                _sha(candidate)
                if candidate is not None
                else None
            ),

            "canonical_source_written": False,

            "candidate_executed": False,

            "independent_red_green_verified": False,

            "obsidure_generic_binding": "PENDING",

            "new_native_method_discovered": False,
        }
    )


# ==================================================
# X129 - FRACTAL EVIDENCE REFERENCES
# ==================================================

def _evidence_inventory(records):

    if (
        not isinstance(records, list)
        or len(records) > 2048
    ):
        raise ValueError("EVIDENCE_INVENTORY_INVALID")

    inventory = {}

    for record in records:

        if not isinstance(record, dict):
            raise TypeError("EVIDENCE_RECORD_INVALID")

        reference = _text(
            record.get("evidence_id"),
            1024,
        )

        if reference in inventory:
            raise ValueError("DUPLICATE_EVIDENCE_ID")

        if "payload" not in record:
            raise ValueError("EVIDENCE_PAYLOAD_REQUIRED")

        expected = _hash(
            record.get("payload_sha256")
        )

        if _digest(record["payload"]) != expected:
            raise ValueError("EVIDENCE_HASH_DIVERGENCE")

        inventory[reference] = deepcopy(record)

    return inventory


# ==================================================
# X129 - ORIGINAL NATIVE FRACTAL FILTER
# ==================================================

def _filter(candidate_links, evidence_records):

    if (
        not isinstance(candidate_links, list)
        or len(candidate_links) > 2048
    ):
        raise ValueError("FRACTAL_INVENTORY_INVALID")

    inventory = _evidence_inventory(
        evidence_records
    )

    native_filter = resolve_native_definition(
        FRACTAL,
        "validate_and_filter_fractal_links",
    )

    eligible = []
    indices = []
    rejected = []

    fields = {
        "source",
        "target",
        "type",
        "strength",
        "direction",
        "evidence",
        "governance",
    }

    for index, row in enumerate(candidate_links):

        if not isinstance(row, dict):

            rejected.append({
                "index": index,
                "reason": "FRACTAL_MAPPING_REQUIRED",
            })

            continue

        if not fields <= row.keys():

            rejected.append({
                "index": index,
                "reason": "SEVEN_ATTRIBUTES_REQUIRED",
            })

            continue

        if any(
            not isinstance(row[field], str)
            or not row[field].strip()
            for field in fields
        ):

            rejected.append({
                "index": index,
                "reason": "FRACTAL_ATTRIBUTE_INVALID",
            })

            continue

        if row["governance"] != "KX108_ONLY":

            rejected.append({
                "index": index,
                "reason": "AUTHORITY_DIVERGENCE",
            })

            continue

        reference = row["evidence"]

        if reference not in inventory:

            rejected.append({
                "index": index,
                "reason": "EVIDENCE_REFERENCE_UNRESOLVED",
            })

            continue

        eligible.append(deepcopy(row))
        indices.append(index)

    native_input_hash = _digest(eligible)

    links, native_rejections = native_filter(
        eligible,
        require_verified_evidence=True,
    )

    if _digest(eligible) != native_input_hash:
        raise ValueError("NATIVE_FRACTAL_INPUT_MUTATED")

    accepted = []

    for link in links:

        row = link.to_dict()

        if row["governance"] != "KX108_ONLY":
            raise ValueError("FRACTAL_AUTHORITY_DIVERGENCE")

        reference = row["evidence"]

        if reference not in inventory:
            raise ValueError("FRACTAL_EVIDENCE_REFERENCE_LOST")

        accepted.append({
            **row,

            "evidence_payload_sha256":
                inventory[reference]["payload_sha256"],

            "evidence_integrity_verified": True,

            "evidence_authenticity_verified": False,

            "relation_truth_verified": False,

            "native_memory_admitted": False,
        })

    for rejection in native_rejections:

        local_index = rejection["index"]

        rejected.append({
            **rejection,
            "index": indices[local_index],
        })

    return {
        "accepted_links": accepted,

        "rejected_links": rejected,

        "accepted_count": len(accepted),

        "rejected_count": len(rejected),

        "native_fractal_engine_invoked": True,

        "native_forgetting_filter_invoked": True,

        "historical_evidence_flag_sufficient": False,

        "evidence_reference_integrity_checked": True,

        "evidence_truth_certified": False,

        "rejected_links_preserved_in_result": True,

        "live_memory_store_modified": False,
    }


def x129_fractal_link_filter(
    candidate_links,
    evidence_records,
):

    return _envelope(
        "X129_FRACTAL_LINK_FILTER",
        _filter(
            candidate_links,
            evidence_records,
        )
    )


# ==================================================
# X129 - BOUNDED FRACTAL CONTEXT PROJECTION
# ==================================================

def x129_fractal_context_projection(
    candidate_links,
    evidence_records,
    active_entity,
    max_depth=3,
    node_budget=128,
):

    operation = "X129_FRACTAL_CONTEXT_PROJECTION"

    _text(active_entity, 1024)

    if (
        type(max_depth) is not int
        or not 0 <= max_depth <= 8
    ):
        raise ValueError("FRACTAL_DEPTH_INVALID")

    if (
        type(node_budget) is not int
        or not 1 <= node_budget <= 512
    ):
        raise ValueError("FRACTAL_NODE_BUDGET_INVALID")

    filtered = _filter(
        candidate_links,
        evidence_records,
    )

    links = filtered["accepted_links"]

    adjacency = defaultdict(list)

    for index, link in enumerate(links):

        source = link["source"]
        target = link["target"]

        adjacency[source].append(
            (index, target)
        )

        if link["direction"] in {
            "<->", "↔"
        }:

            adjacency[target].append(
                (index, source)
            )

    visited = {
        active_entity: 0,
    }

    queue = deque([
        (active_entity, 0)
    ])

    selected = set()
    frontier = set()

    while queue:

        entity, depth = queue.popleft()

        if depth >= max_depth:

            if adjacency.get(entity):
                frontier.add(entity)

            continue

        for index, neighbor in adjacency.get(
            entity, []
        ):

            if neighbor not in visited:

                if len(visited) >= node_budget:

                    frontier.add(neighbor)
                    continue

                visited[neighbor] = depth + 1

                queue.append(
                    (neighbor, depth + 1)
                )

            selected.add(index)

    projected = [
        links[index]
        for index in sorted(selected)
    ]

    conflicts = [
        row
        for row in projected
        if row["type"] == "CONFLICT"
    ]

    return _envelope(
        operation,
        {
            "status": (
                "FRACTAL_CONTEXT_AVAILABLE"
                if projected
                else "HOLD"
            ),

            "active_entity": active_entity,

            "nodes": [
                {
                    "entity": entity,
                    "depth": depth,
                }
                for entity, depth in visited.items()
            ],

            "links": projected,

            "contradictory_links": conflicts,

            "frontier": sorted(frontier),

            "projection_sha256":
                _digest(projected),

            "global_map_sha256":
                _digest(candidate_links),

            "global_map_preserved": True,

            "active_layer_only_projected": True,

            "original_directions_preserved": True,

            "contradictions_erased": False,

            "native_filter_invoked": True,

            "rejected_links":
                filtered["rejected_links"],

            "projection_origin":
                "NEW_BOUNDED_FRACTAL_TRAVERSAL",

            "memory_tree_activation_binding":
                "PENDING",

            "live_fractal_store_connected": False,

            "causal_inference_certified": False,

            "native_memory_written": False,
        }
    )
