"""brody/memory/swarm.py — Pont de contexte d'essaim et mémoire stigmergique.

Issu de l'architecture historique Obsidia P2-S (obsidia-x108-proofs, commit 3e5f3dd) :
  - Algorithme canonique : DISTINCT_ACTOR_COUNTS_NO_AVERAGING
  - Métriques d'acteurs distincts : fourmis exploratrices (ant_distinct_explorers) et abeilles butineuses (bee_distinct_foragers)
  - Interdiction formelle des moyennes probabilistes floues

Gouvernance : non-décisionnel, advisory_only=True, memory_write=False, KX108_ONLY.
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence

SCHEMA_GRAPH_VERSION = "OBSIDIA_SWARM_GRAPH_P2R_V1"
SCHEMA_MEMORY_VERSION = "OBSIDIA_SWARM_MEMORY_P2Q_V1"
SWARM_GRAPH_SCHEMA = SCHEMA_GRAPH_VERSION
SWARM_MEMORY_SCHEMA = SCHEMA_MEMORY_VERSION


def validate_and_project_swarm(snapshot: Mapping[str, Any]) -> tuple[list[str], list[str]]:
    """Valide et projette les observations d'essaim avec comptage strict d'acteurs distincts.

    Retourne:
      (items_projetés, refs_provenance)

    Lève ValueError si le contrat de sécurité ou de provenance est enfreint.
    """
    if not isinstance(snapshot, Mapping):
        raise TypeError("SWARM_SNAPSHOT_MAPPING_REQUIRED")

    if (
        snapshot.get("schema_version") != SCHEMA_GRAPH_VERSION
        or snapshot.get("decision_authority") != "KX108_ONLY"
        or snapshot.get("advisory_only") is not True
        or snapshot.get("memory_write") is not False
        or snapshot.get("emits_act") is not False
        or snapshot.get("consensus_claimed") is not False
        or snapshot.get("learning_claimed") is not False
        or snapshot.get("swarm_status") != "OBSERVED_NOT_PROMOTED"
    ):
        raise ValueError("P2S_AUTHORITY_CONTRACT_INVALID")

    swarm = snapshot.get("swarm_signal_snapshot")
    if (
        not isinstance(swarm, Mapping)
        or swarm.get("schema_version") != SCHEMA_MEMORY_VERSION
        or swarm.get("decision_authority") != "KX108_ONLY"
        or swarm.get("advisory_only") is not True
        or swarm.get("consensus_claimed") is not False
        or swarm.get("learning_claimed") is not False
        or swarm.get("memory_write") is not False
        or swarm.get("emits_act") is not False
        or swarm.get("algorithm") != "DISTINCT_ACTOR_COUNTS_NO_AVERAGING"
    ):
        raise ValueError("P2S_SWARM_CONTRACT_INVALID")

    candidates = swarm.get("candidates")
    count = snapshot.get("authorized_relation_count")
    evidence_events = swarm.get("evidence_events")

    if (
        not isinstance(candidates, Sequence)
        or len(candidates) > 128
        or type(count) is not int
        or count < 0
        or type(evidence_events) is not int
        or not 0 <= evidence_events <= 128
        or len(candidates) > count
    ):
        raise ValueError("P2S_BOUNDS_INVALID")

    items: list[str] = []
    refs: list[str] = []
    total_counts = 0

    for candidate in candidates:
        if not isinstance(candidate, Mapping):
            raise ValueError("P2S_CANDIDATE_INVALID")
        rid = str(candidate.get("relation_id") or "")
        if (
            len(rid) != 64
            or any(x not in "0123456789abcdef" for x in rid)
            or candidate.get("candidate_status") != "OBSERVED_NOT_PROMOTED"
        ):
            raise ValueError("P2S_CANDIDATE_REFERENCE_INVALID")

        counts = [
            candidate.get(key)
            for key in (
                "ant_distinct_explorers",
                "bee_distinct_foragers",
                "bee_distinct_observers_not_confirmed",
            )
        ]
        if any(type(x) is not int or x < 0 or x > 128 for x in counts):
            raise ValueError("P2S_COUNT_INVALID")
        if sum(counts) == 0:
            raise ValueError("P2S_EMPTY_CANDIDATE_INVALID")

        total_counts += sum(counts)
        refs.append("obsidia:swarm_observation:" + rid)
        items.append("SWARM_LOCAL_OBSERVATION:" + rid + ":" + ":".join(map(str, counts)))

    if (
        len(set(refs)) != len(refs)
        or total_counts > evidence_events
        or snapshot.get("source_refs") != [
            "obsidia:native_graph:" + c["relation_id"] for c in candidates
        ]
    ):
        raise ValueError("P2S_PROVENANCE_CONTRACT_INVALID")

    return items, refs


def build_candidate_swarm_snapshot(
    candidates: Sequence[Mapping[str, Any]],
    *,
    evidence_events: int = 10,
) -> dict[str, Any]:
    """Construit un snapshot d'essaim P2-R / P2-Q conforme pour projection."""
    cand_list = list(candidates)
    return {
        "schema_version": SCHEMA_GRAPH_VERSION,
        "decision_authority": "KX108_ONLY",
        "advisory_only": True,
        "memory_write": False,
        "emits_act": False,
        "consensus_claimed": False,
        "learning_claimed": False,
        "swarm_status": "OBSERVED_NOT_PROMOTED",
        "authorized_relation_count": len(cand_list),
        "source_refs": ["obsidia:native_graph:" + c["relation_id"] for c in cand_list],
        "swarm_signal_snapshot": {
            "schema_version": SCHEMA_MEMORY_VERSION,
            "decision_authority": "KX108_ONLY",
            "advisory_only": True,
            "consensus_claimed": False,
            "learning_claimed": False,
            "memory_write": False,
            "emits_act": False,
            "algorithm": "DISTINCT_ACTOR_COUNTS_NO_AVERAGING",
            "evidence_events": evidence_events,
            "candidates": cand_list,
        },
    }
