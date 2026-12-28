
"""Live session memory projection using existing native organs.

The session ledger is not replaced.
No new permanent memory is admitted.
Evidence references are not treated as authenticated facts.
"""

from pathlib import Path
from copy import deepcopy
from collections import defaultdict, deque
from importlib import import_module

import hashlib
import json


HERE = Path(__file__).resolve().parent

BINDING_HASH = "e71832e53434d0e21eaec985883716521054aa8139dafbc1eb38569b3f6efe31"

MAX_RELATIONS = 4096

MAX_ACTIVE_NODES = 128

MAX_DEPTH = 3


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


def _resolve(module_name, function_name):

    raw = (
        HERE / "LIVE_MEMORY_ORGAN_BINDINGS.json"
    ).read_bytes()

    if hashlib.sha256(raw).hexdigest() != BINDING_HASH:

        raise ValueError("MEMORY_BINDING_HASH_FAILURE")

    record = json.loads(raw)[module_name]

    if function_name not in record["definitions"]:

        raise ValueError("MEMORY_ORGAN_NOT_REGISTERED")

    expected = _root() / record["path"]

    if hashlib.sha256(
        expected.read_bytes()
    ).hexdigest() != record["sha256"]:

        raise RuntimeError("NATIVE_MEMORY_ORGAN_CHANGED")

    module = import_module(module_name)

    if Path(module.__file__).resolve() != expected.resolve():

        raise RuntimeError("MEMORY_IMPORT_ORIGIN_DIVERGENCE")

    function = getattr(module, function_name)

    if not callable(function):

        raise TypeError("MEMORY_ORGAN_NOT_CALLABLE")

    return function


def _hold(reason, **details):

    return {

        "status": "HOLD",

        "reason": reason,

        **details,

        "decision_authority": "KX108_ONLY",

        "execution_authorized": False,

        "memory_write": False,

        "verified_fact": False,
    }


def _proof_refs(ledger, field):

    values = ledger.get(field, [])

    if not isinstance(values, (tuple, list)):

        raise TypeError("SESSION_PROOF_LIST_INVALID:" + field)

    if len(values) > MAX_RELATIONS * 4:

        raise ValueError("SESSION_PROOF_BUDGET_EXCEEDED")

    if any(
        not isinstance(value, str)
        or not value.strip()
        for value in values
    ):

        raise ValueError("SESSION_PROOF_REFERENCE_INVALID")

    return set(values)



def _memory_native_plain(value, depth=0):
    """Preserve native memory objects without inventing fields."""

    from dataclasses import fields, is_dataclass
    from collections.abc import Mapping
    from enum import Enum

    if depth > 32:
        raise ValueError("MEMORY_SERIALIZATION_DEPTH")

    if isinstance(value, Enum):
        return _memory_native_plain(
            value.value,
            depth + 1,
        )

    if value is None or type(value) in {
        str, int, float, bool,
    }:
        return value

    if isinstance(value, Mapping):

        if any(
            not isinstance(key, str)
            for key in value
        ):
            raise TypeError("MEMORY_MAPPING_KEY_INVALID")

        return {
            key: _memory_native_plain(item, depth + 1)
            for key, item in value.items()
        }

    if is_dataclass(value):

        return {
            field.name: _memory_native_plain(
                getattr(value, field.name),
                depth + 1,
            )
            for field in fields(value)
        }

    if isinstance(value, (tuple, list)):

        return [
            _memory_native_plain(item, depth + 1)
            for item in value
        ]

    if isinstance(value, (set, frozenset)):

        if not all(
            isinstance(item, str)
            for item in value
        ):
            raise TypeError("MEMORY_SET_SCHEMA_UNSUPPORTED")

        return sorted(value)

    converter = getattr(value, "to_dict", None)

    if callable(converter):

        converted = converter()

        if converted is value:
            raise ValueError("MEMORY_SERIALIZATION_CYCLE")

        return _memory_native_plain(
            converted,
            depth + 1,
        )

    raise TypeError(
        "MEMORY_NATIVE_VALUE_UNSUPPORTED:"
        + type(value).__name__
    )


def project_live_session_graph(active_session, active_entities=None, max_depth=3, node_budget=128):
    if type(max_depth) is not int or not 0 <= max_depth <= MAX_DEPTH:
        return _hold('FRACTAL_DEPTH_INVALID')
    if type(node_budget) is not int or not 1 <= node_budget <= MAX_ACTIVE_NODES:
        return _hold('FRACTAL_NODE_BUDGET_INVALID')
    ledger = getattr(active_session, 'cognitive_ledger', None)
    if not isinstance(ledger, dict):
        return _hold('LIVE_SESSION_LEDGER_UNAVAILABLE')
    snapshot = deepcopy(ledger)
    before = _digest(snapshot)
    candidates = snapshot.get('active_relations', [])
    if not isinstance(candidates, list):
        return _hold('SESSION_RELATIONS_INVALID')
    if len(candidates) > MAX_RELATIONS:
        return _hold('SESSION_RELATION_BUDGET_EXCEEDED')
    active_proofs = _proof_refs(snapshot, 'active_proofs')
    rejected_proofs = _proof_refs(snapshot, 'rejected_proofs')
    eligible = []
    rejected = []
    for index, relation in enumerate(candidates):
        if not isinstance(relation, dict):
            rejected.append({'index': index, 'reason': 'RELATION_NOT_MAPPING'})
            continue
        evidence = relation.get('evidence')
        required = {'source', 'target', 'type', 'strength', 'direction', 'evidence', 'governance'}
        if not required <= set(relation):
            rejected.append({'index': index, 'reason': 'MISSING_RELATION_ATTRIBUTES'})
            continue
        if any((not isinstance(relation[key], str) or not relation[key].strip() for key in required)):
            rejected.append({'index': index, 'reason': 'INVALID_RELATION_ATTRIBUTES'})
            continue
        if relation['governance'] != 'KX108_ONLY':
            rejected.append({'index': index, 'reason': 'RELATION_AUTHORITY_DIVERGENCE'})
            continue
        if evidence in rejected_proofs:
            rejected.append({'index': index, 'reason': 'REJECTED_PROOF_REFERENCE'})
            continue
        if evidence not in active_proofs:
            rejected.append({'index': index, 'reason': 'PROOF_REFERENCE_NOT_ACTIVE'})
            continue
        eligible.append(relation)
    validate = _resolve('brody.memory.fractal', 'validate_and_filter_fractal_links')
    valid, pruned = validate(eligible, require_verified_evidence=True)
    global_links = []
    seen = set()
    for link in valid:
        # StructuredFractalLink is a dataclass whose native contract exposes
        # ``type`` through to_dict().  Serializing dataclass fields first
        # leaks the implementation field ``link_type`` and makes the
        # downstream graph consumer reject an otherwise valid relation.
        converter = getattr(link, "to_dict", None)
        row = _memory_native_plain(
            converter() if callable(converter) else link
        )
        digest = _digest(row)
        if digest in seen:
            continue
        seen.add(digest)
        global_links.append(row)
    nodes = set()
    adjacency = defaultdict(list)
    for index, link in enumerate(global_links):
        source = link['source']
        target = link['target']
        nodes.update((source, target))
        if link['type'] in {'CONFLICT', 'HYPOTHETICAL'}:
            continue
        adjacency[source].append((target, index))
        if link['direction'] in {'<->', '↔'}:
            adjacency[target].append((source, index))
    if active_entities is None:
        active_entities = []
    if not isinstance(active_entities, (tuple, list)):
        return _hold('ACTIVE_ENTITY_LIST_REQUIRED')
    if any((not isinstance(entity, str) for entity in active_entities)):
        return _hold('ACTIVE_ENTITY_INVALID')
    seeds = sorted(set(active_entities) & nodes)
    if len(seeds) > node_budget:
        return _hold('ACTIVE_SEED_BUDGET_EXCEEDED')
    distances = {entity: 0 for entity in seeds}
    pending = deque(seeds)
    active_edges = set()
    truncated = False
    while pending:
        current = pending.popleft()
        depth = distances[current]
        if depth >= max_depth:
            continue
        for target, edge_index in adjacency[current]:
            if target not in distances:
                if len(distances) >= node_budget:
                    truncated = True
                    continue
                distances[target] = depth + 1
                pending.append(target)
            active_edges.add(edge_index)
    active_links = [global_links[index] for index in sorted(active_edges)]
    after = _digest(getattr(active_session, 'cognitive_ledger'))
    if before != after:
        return _hold('SESSION_LEDGER_CHANGED_DURING_PROJECTION')
    return {'schema': 'F10_LIVE_SESSION_FRACTAL_V1', 'status': 'LIVE_SESSION_GRAPH_AVAILABLE' if global_links else 'EMPTY_SESSION_GRAPH', 'global_links': global_links, 'global_nodes': sorted(nodes), 'global_map_sha256': _digest(global_links), 'active_layer': {'seed_entities': seeds, 'nodes': distances, 'links': active_links, 'depth_limit': max_depth, 'node_budget': node_budget, 'truncated': truncated}, 'rejected_references': rejected, 'native_structural_pruning': pruned, 'active_proof_reference_count': len(active_proofs), 'rejected_proof_reference_count': len(rejected_proofs), 'session_ledger_sha256': before, 'session_ledger_mutated': False, 'historical_snapshot_substituted': False, 'documentary_index_substituted': False, 'global_map_preserved': True, 'active_layer_projection_performed': bool(seeds), 'proof_reference_membership_checked': True, 'proof_authenticity_verified': False, 'automatic_semantic_seed_selection': False, 'persistent_global_store_connected': False, 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'memory_write': False, 'verified_fact': False}


def project_live_ars_ard(snapshot):
    if snapshot is None:
        return _hold('ARS_ARD_SNAPSHOT_UNAVAILABLE')
    if not isinstance(snapshot, dict):
        return _hold('ARS_ARD_SNAPSHOT_NOT_MAPPING')
    try:
        validate = _resolve('brody.memory.ars_ard', 'validate_and_project_ars_ard')
        original = deepcopy(snapshot)
        digest = _digest(original)
        items, refs = validate(original)
        if digest != _digest(original):
            return _hold('ARS_ARD_SNAPSHOT_MUTATED')
        return {'status': 'ARS_ARD_PROJECTION_AVAILABLE', 'items': list(items), 'provenance_refs': list(refs), 'source_sha256': digest, 'native_projector_invoked': True, 'symbolic_candidates_activated': False, 'dynamic_paths_activated': False, 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'memory_write': False, 'verified_fact': False, 'projection_item_count': len(items), 'provenance_reference_count': len(refs), 'projection_reference_alignment': len(items) == len(refs), 'advisory_only': True, 'numeric_scoring': False, 'ars_ard_projection_consumed': True, 'ars_ard_cognitive_activation_certified': False}
    except Exception as exc:
        return _hold(type(exc).__name__, detail=str(exc)[:1024])


def build_live_memory_context(
    active_session,
    ars_ard_snapshot=None,
    active_entities=None,
):

    try:

        graph = project_live_session_graph(

            active_session,

            active_entities=active_entities,
        )

    except Exception as exc:

        graph = _hold(

            type(exc).__name__,

            detail=str(exc)[:1024],
        )

    ars_ard = project_live_ars_ard(
        ars_ard_snapshot
    )

    return {

        "schema": "F10_LIVE_MEMORY_CONTEXT_V1",

        "status": (

            "LIVE_MEMORY_CONTEXT_PROJECTED"

            if graph["status"]
            == "LIVE_SESSION_GRAPH_AVAILABLE"

            else "LIVE_MEMORY_CONTEXT_PARTIAL"
        ),

        "session_fractal_graph": graph,

        "ars_ard": ars_ard,

        "session_id": getattr(
            active_session,
            "session_id",
            None,
        ),

        "new_relation_admitted": False,

        "persistent_global_store_connected": False,

        "decision_authority": "KX108_ONLY",

        "execution_authorized": False,

        "memory_write": False,

        "verified_fact": False,
    }




_f10_original_live_session_graph = project_live_session_graph


def project_live_session_graph(
    active_session,
    active_entities=None,
    max_depth=3,
    node_budget=128,
):

    from copy import deepcopy

    from .persistent_fractal_memory import (
        project_restored_fractal_graph_input,
        _session_checkpoint_digest,
    )

    arguments = {
        "active_entities": active_entities,
        "max_depth": max_depth,
        "node_budget": node_budget,
    }

    baseline = _f10_original_live_session_graph(
        active_session,
        **arguments,
    )

    historical = getattr(
        active_session,
        "f10_historical_native_state",
        None,
    )

    if not isinstance(historical, dict):
        return baseline

    if not isinstance(baseline, dict):
        return baseline

    if baseline.get("status") not in {

        "LIVE_SESSION_GRAPH_AVAILABLE",

        "EMPTY_SESSION_GRAPH",
    }:
        return baseline

    def preserved(reason, **details):

        result = deepcopy(baseline)

        result["restored_memory_consumption"] = {

            "status": "HOLD",

            "reason": reason,

            **details,

            "canonical_graph_preserved": True,

            "native_graph_enrichment_applied": False,

            "knowledge_admission": False,

            "memory_write": False,

            "execution_authorized": False,

            "decision_authority": "KX108_ONLY",
        }

        return result

    try:

        original_ledger_hash = _session_checkpoint_digest(
            active_session.cognitive_ledger
        )

        projection, candidate_session = (
            project_restored_fractal_graph_input(
                active_session
            )
        )

        if candidate_session is None:

            return preserved(
                projection.get(
                    "reason",
                    "RESTORED_RELATION_PROJECTION_HELD",
                )
            )

        if projection.get("status") != (
            "RESTORED_FRACTAL_GRAPH_INPUT_AVAILABLE"
        ):

            return preserved(
                "RESTORED_RELATION_PROJECTION_UNAVAILABLE"
            )

        body = projection["body"]

        if _session_checkpoint_digest(body) != (
            projection["projection_sha256"]
        ):

            return preserved(
                "RESTORED_RELATION_PROJECTION_HASH_INVALID"
            )

        # Actual native graph producer and validator
        # are reused on the temporary enriched session.

        enriched = _f10_original_live_session_graph(

            candidate_session,

            **arguments,
        )

        if enriched.get("status") != (
            "LIVE_SESSION_GRAPH_AVAILABLE"
        ):

            return preserved(
                "NATIVE_ENRICHED_GRAPH_UNAVAILABLE"
            )

        original_links = baseline.get("global_links", [])

        enriched_links = enriched.get("global_links", [])

        eligible_links = body.get(
            "eligible_historical_links",
            [],
        )

        if not all(
            isinstance(rows, list)
            for rows in (
                original_links,
                enriched_links,
                eligible_links,
            )
        ):

            return preserved(
                "NATIVE_GRAPH_LINK_SCHEMA_INVALID"
            )

        original_ids = {
            _session_checkpoint_digest(row)
            for row in original_links
        }

        enriched_ids = {
            _session_checkpoint_digest(row)
            for row in enriched_links
        }

        eligible_ids = {
            _session_checkpoint_digest(row)
            for row in eligible_links
        }

        if not original_ids <= enriched_ids:

            return preserved(
                "CANONICAL_GRAPH_RELATION_LOST"
            )

        added = enriched_ids - original_ids

        if not added:

            return preserved(
                "NATIVE_GRAPH_RESTORED_EFFECT_ABSENT"
            )

        if not added <= eligible_ids:

            return preserved(
                "UNAPPROVED_RESTORED_GRAPH_RELATION"
            )

        if original_ledger_hash != (
            _session_checkpoint_digest(
                active_session.cognitive_ledger
            )
        ):

            return preserved(
                "CANONICAL_LEDGER_CHANGED"
            )

        result = deepcopy(enriched)

        result["restored_memory_consumption"] = {

            "status":
                "RESTORED_NATIVE_GRAPH_RELATIONS_CONSUMED",

            "record_id":
                body["record_id"],

            "checkpoint_id":
                body["checkpoint_id"],

            "projection_sha256":
                projection["projection_sha256"],

            "canonical_ledger_sha256":
                original_ledger_hash,

            "baseline_graph_sha256":
                _session_checkpoint_digest(baseline),

            "enriched_graph_sha256":
                _session_checkpoint_digest(enriched),

            "restored_relation_count":
                len(added),

            "restored_relation_hashes":
                sorted(added),

            "canonical_relations_preserved": True,

            "canonical_ledger_preserved": True,

            "native_graph_validator_reused": True,

            "native_graph_enrichment_applied": True,

            "historical_proof_authority_restored": False,

            "native_join_effect_verified": False,

            "knowledge_admission": False,

            "memory_write": False,

            "execution_authorized": False,

            "method_promotion": False,

            "decision_authority": "KX108_ONLY",
        }

        return result

    except Exception as exc:

        return preserved(
            type(exc).__name__,
            detail=str(exc)[:1024],
        )
