
"""Historical scientific genealogy.

Preserves evidence, negative results, provenance,
algorithm identities and experiment identities.
No dynamic execution from historical records.
"""

from pathlib import Path
import hashlib
import json

EXPECTED_SHA256 = "19a16135a405cc4446f7636cf7ae73978d758595fff99ace921ab8918ef034e8"

DATA = Path(__file__).with_name(
    "scientific_genealogy_v1.json"
)


def load_scientific_genealogy():

    raw = DATA.read_bytes()

    if hashlib.sha256(raw).hexdigest() != EXPECTED_SHA256:
        raise ValueError(
            "SCIENTIFIC_GENEALOGY_INTEGRITY_FAILURE"
        )

    data = json.loads(raw)

    if data["schema"] != "BRODY_SCIENTIFIC_GENEALOGY_V1":
        raise ValueError(
            "SCIENTIFIC_GENEALOGY_SCHEMA_INVALID"
        )

    return data["records"]


def resolve_historical_genealogy(method_id):

    if not isinstance(method_id, str) or not method_id:
        raise ValueError("METHOD_ID_REQUIRED")

    data = load_scientific_genealogy()

    genealogy = data["genealogy"]["rows"]

    certifications = data["certifications"]["rows"]

    matches = [
        row for row in genealogy
        if method_id in (
            row["genealogy_id"],
            row["method_name"],
            row["experience_id"],
        )
    ]

    experience_ids = {
        row["experience_id"]
        for row in matches
    }

    experience_ids.add(method_id)

    evidence = [
        row for row in certifications
        if row.get("method_id") in experience_ids
    ]

    parents = {
        row["parent_algorithm"]
        for row in matches
    }

    algorithms = [
        row for row in data["algorithms"]["rows"]
        if row["algorithm_id"] in parents
    ]

    return {
        "schema": "BRODY_HISTORICAL_METHOD_CONTEXT_V1",
        "method_id": method_id,
        "status": (
            "HISTORICAL_EVIDENCE_AVAILABLE"
            if matches or evidence
            else "NO_EXACT_HISTORICAL_GENEALOGY"
        ),
        "genealogy": matches,
        "parent_algorithms": algorithms,
        "historical_certifications": evidence,
        "source_hashes": {
            key: value["sha256"]
            for key, value in data.items()
        },
        "historical_equivalence_proven": False,
        "current_execution_proven": False,
        "historical_result_is_current_verdict": False,
        "execution_authorized": False,
        "decision_authority": "KX108_ONLY",
        "memory_write": False,
        "canonical_write": False,
        "emits_act": False,
    }


def resolve_algorithm_genealogy(algorithm_id):

    data = load_scientific_genealogy()

    algorithms = [
        row for row in data["algorithms"]["rows"]
        if row["algorithm_id"] == algorithm_id
    ]

    methods = [
        row for row in data["genealogy"]["rows"]
        if row["parent_algorithm"] == algorithm_id
    ]

    return {
        "algorithm_id": algorithm_id,
        "algorithms": algorithms,
        "historical_methods": methods,
        "distinct_experience_ids": sorted({
            row["experience_id"]
            for row in methods
        }),
        "historical_evidence_only": True,
        "execution_authorized": False,
        "decision_authority": "KX108_ONLY",
    }


def resolve_historical_protocol(protocol_id):

    data = load_scientific_genealogy()

    matches = [
        row for row in data["protocols"]["rows"]
        if row["protocol_id"] == protocol_id
    ]

    return {
        "protocol_id": protocol_id,
        "historical_protocols": matches,
        "active_enforcement_proven": False,
        "execution_authorized": False,
        "decision_authority": "KX108_ONLY",
    }
