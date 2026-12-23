"""Historical scientific cross relation access.

Preserves declared endpoints and relation labels.
Does not establish physical truth or semantic equivalence.
"""

from pathlib import Path
import json

INDEX = Path(__file__).with_name(
    "scientific_cross_index.json"
)


def load_cross_index():

    data = json.loads(
        INDEX.read_text(encoding="utf-8")
    )

    if data.get("schema") != "OBSIDIA_SCIENTIFIC_CROSS_INDEX_V1":
        raise ValueError("CROSS_INDEX_SCHEMA_INVALID")

    return data


def query_cross_relations(
    endpoint,
    *,
    relation=None,
    limit=50,
):

    if not isinstance(endpoint, str) or not endpoint:
        raise ValueError("ENDPOINT_REQUIRED")

    if type(limit) is not int or not 1 <= limit <= 500:
        raise ValueError("INVALID_RESULT_LIMIT")

    data = load_cross_index()

    ids = set(
        data["adjacency"].get(endpoint, [])
    )

    matches = [
        item for item in data["relations"]
        if item["relation_id"] in ids
        and (
            relation is None
            or item["relation"] == relation
        )
    ]

    return {
        "endpoint": endpoint,
        "relations": matches[:limit],
        "total_matches": len(matches),
        "status": (
            "HISTORICAL_CANDIDATES_AVAILABLE"
            if matches
            else "HOLD_NO_DECLARED_RELATION"
        ),
        "semantic_equivalence_proven": False,
        "runtime_verified": False,
        "advisory_only": True,
        "memory_write": False,
        "emits_act": False,
        "decision_authority": "KX108_ONLY",
    }


def cross_relation_summary():

    data = load_cross_index()

    return {
        "registries": data["source_registry_count"],
        "source_records": data["source_record_count"],
        "relations": len(data["relations"]),
        "endpoints": len(data["adjacency"]),
        "unresolved": len(data["unresolved"]),
        "runtime_execution_proven": False,
        "decision_authority": "KX108_ONLY",
    }


def query_scientific_family(
    family,
    *,
    language=None,
    series=None,
    limit=100,
):
    """Retrieve actual historical family records.

    Historical coverage and metrics are not live execution results.
    """

    if not isinstance(family, str) or not family:
        raise ValueError("FAMILY_REQUIRED")

    if type(limit) is not int or not 1 <= limit <= 500:
        raise ValueError("INVALID_RESULT_LIMIT")

    data = load_cross_index()

    refs = data["scientific_family_index"].get(
        family, []
    )

    records = []

    for ref in refs:

        if language is not None and ref["language"] != language:
            continue

        if series is not None and ref["series"] != series:
            continue

        receipt = data["native_schema_index"][
            ref["schema"]
        ][ref["index"]]

        records.append({
            "schema": ref["schema"],
            **receipt,
        })

    return {
        "family": family,
        "records": records[:limit],
        "total_matches": len(records),
        "status": (
            "HISTORICAL_FAMILY_EVIDENCE_AVAILABLE"
            if records
            else "HOLD_FAMILY_NOT_FOUND"
        ),
        "live_metrics": False,
        "runtime_verified": False,
        "advisory_only": True,
        "memory_write": False,
        "execution_authorized": False,
        "decision_authority": "KX108_ONLY",
    }


def query_runtime_connections(
    *,
    producer=None,
    consumer=None,
    phase=None,
    relation=None,
    composer=None,
    evaluator=None,
):
    """Expose the historical runtime connection matrix."""

    data = load_cross_index()

    filters = {
        "producer": producer,
        "consumer": consumer,
        "phase": phase,
        "relation": relation,
        "composer": composer,
        "evaluator": evaluator,
    }

    matches = [
        item
        for item in data["runtime_connection_matrix"]
        if all(
            item.get(key) == value
            for key, value in filters.items()
            if value is not None
        )
    ]

    return {
        "connections": matches,
        "count": len(matches),
        "runtime_verified": False,
        "execution_authorized": False,
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
    }


def query_dependency_signatures(
    *,
    language=None,
    signature=None,
    limit=100,
):
    """Expose native dependency signatures without
    inventing graph nodes or edges.
    """

    if type(limit) is not int or not 1 <= limit <= 500:
        raise ValueError("INVALID_RESULT_LIMIT")

    data = load_cross_index()

    records = [
        receipt
        for receipt in data["native_schema_index"][
            "DEPENDENCY_GRAPH_SIGNATURES"
        ]
        if (
            language is None
            or receipt["record"]["language"] == language
        )
        and (
            signature is None
            or receipt["record"]["dependency_graph_signature"]
                == signature
        )
    ]

    return {
        "records": records[:limit],
        "total_matches": len(records),
        "topology_reconstructed": False,
        "historical_only": True,
        "decision_authority": "KX108_ONLY",
    }


def get_ast_topology_history():

    data = load_cross_index()

    return {
        "records": data["native_schema_index"][
            "AST_TOPOLOGY_HISTORY"
        ],
        "historical_only": True,
        "decision_authority": "KX108_ONLY",
    }


def native_scientific_schema_summary():

    data = load_cross_index()

    return {
        "schema_counts": data["native_schema_counts"],
        "families": sorted(
            data["scientific_family_index"]
        ),
        "runtime_connection_declarations": len(
            data["runtime_connection_matrix"]
        ),
        "unclassified_records": len(
            data["unclassified_records"]
        ),
        "runtime_verified": False,
        "decision_authority": "KX108_ONLY",
    }
