"""brody/graph/relational.py — Activation relationnelle native P2-K (advisory, KX108_ONLY).

Source historique : obsidia-x108-native-memory-x12-isolated-20261119/
  apps/obsidia_api/obsidia_relational_activation_p2k.py
  (répatrié dans OBSIDIA_SOURCES_NATIVES_SUITE10.zip)

Construit et interroge un snapshot de graphe relationnel natif conforme au contrat P2-G.
"""
from __future__ import annotations

from collections import Counter
from typing import Any, Sequence

SCHEMA_P2G = "OBSIDIA_NATIVE_GRAPH_CONTEXT_P2G_V1"

RELATIONAL_MEMORY_KINDS = frozenset({
    "TRANSLATES_TO", "SYMBOLIZES", "ANALOGOUS_TO", "EQUIVALENT_TO",
    "PRECEDES", "RELATED_TO", "REPORTS_ABOUT",
})

FIDELITY_ALLOWED = frozenset({"UNVERIFIED", "LOSS_RECORDED"})


def build_p2g_snapshot(
    relations: Sequence[dict[str, Any]],
) -> dict[str, Any]:
    """Construit un snapshot P2-G conforme au contrat d'autorité.

    Chaque relation doit avoir :
      - relation_id (str, 64 hex chars = SHA256)
      - relation_type (in RELATIONAL_MEMORY_KINDS)
      - decision_authority = 'KX108_ONLY'
      - advisory_only = True
      - fidelity_status (optional, in FIDELITY_ALLOWED or None)
    """
    return {
        "schema_version": SCHEMA_P2G,
        "decision_authority": "KX108_ONLY",
        "advisory_only": True,
        "memory_write": False,
        "graph_write": False,
        "emits_act": False,
        "relation_count": len(list(relations)),
        "relation_evidence": list(relations),
    }


def propose_relational_activation(
    graph_snapshot: dict[str, Any],
    *,
    requested_domain: str | None = None,
) -> dict[str, Any]:
    """Propose des activations mémoire relationnelles depuis le graphe P2-G.

    Advisory uniquement. Ne décide pas. KX108_ONLY.
    """
    if not isinstance(graph_snapshot, dict):
        raise ValueError("P2K_GRAPH_SNAPSHOT_REQUIRED")
    if (
        graph_snapshot.get("schema_version") != SCHEMA_P2G
        or graph_snapshot.get("decision_authority") != "KX108_ONLY"
        or graph_snapshot.get("advisory_only") is not True
        or graph_snapshot.get("memory_write") is not False
        or graph_snapshot.get("graph_write") is not False
        or graph_snapshot.get("emits_act") is not False
    ):
        raise ValueError("P2K_GRAPH_AUTHORITY_CONTRACT_INVALID")

    records = graph_snapshot.get("relation_evidence")
    if (
        not isinstance(records, list)
        or len(records) > 128
        or graph_snapshot.get("relation_count") != len(records)
    ):
        raise ValueError("P2K_GRAPH_RELATION_BOUND_INVALID")

    if requested_domain is not None and (
        not isinstance(requested_domain, str) or not requested_domain.strip()
    ):
        raise ValueError("P2K_DOMAIN_INVALID")

    selected: list[dict[str, Any]] = []
    for rec in records:
        if not isinstance(rec, dict):
            raise ValueError("P2K_RELATION_INVALID")
        if (
            rec.get("decision_authority") != "KX108_ONLY"
            or rec.get("advisory_only") is not True
            or rec.get("fidelity_status") not in (None, "UNVERIFIED", "LOSS_RECORDED")
        ):
            raise ValueError("P2K_RELATION_PROMOTION_DENIED")
        kind = rec.get("relation_type")
        if kind not in RELATIONAL_MEMORY_KINDS:
            continue
        if requested_domain is not None and rec.get("semantic_domain") != requested_domain:
            continue
        rid = rec.get("relation_id")
        if not isinstance(rid, str) or len(rid) != 64:
            raise ValueError("P2K_RELATION_ID_INVALID")
        selected.append(rec)

    counts = Counter(rec.get("relation_type") for rec in selected)

    return {
        "schema": "P2K_ADVISORY_ACTIVATION_V1",
        "advisory": True,
        "decision_authority": "KX108_ONLY",
        "selected_relations": selected,
        "selected_count": len(selected),
        "kind_distribution": dict(counts),
        "requested_domain": requested_domain,
    }
