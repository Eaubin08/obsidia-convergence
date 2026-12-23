"""P2-K advisory activation proposal from authorized P2-G graph evidence.

No numeric 21D reweighting, automatic retrieval or implicit decision is allowed.
The downstream orchestrator must explicitly choose whether to use this hint.
"""
from __future__ import annotations

from collections import Counter
from typing import Any


RELATIONAL_MEMORY_KINDS = frozenset({
    "TRANSLATES_TO", "SYMBOLIZES", "ANALOGOUS_TO", "EQUIVALENT_TO",
    "PRECEDES", "RELATED_TO", "REPORTS_ABOUT",
})


def propose_relational_memory_activation(
    graph_snapshot: dict[str, Any], *, requested_domain: str | None = None
) -> dict[str, Any]:
    if not isinstance(graph_snapshot, dict):
        raise ValueError("P2K_GRAPH_SNAPSHOT_REQUIRED")
    if (graph_snapshot.get("schema_version") != "OBSIDIA_NATIVE_GRAPH_CONTEXT_P2G_V1"
            or graph_snapshot.get("decision_authority") != "KX108_ONLY"
            or graph_snapshot.get("advisory_only") is not True
            or graph_snapshot.get("memory_write") is not False
            or graph_snapshot.get("graph_write") is not False
            or graph_snapshot.get("emits_act") is not False):
        raise ValueError("P2K_GRAPH_AUTHORITY_CONTRACT_INVALID")
    records = graph_snapshot.get("relation_evidence")
    if (not isinstance(records, list) or len(records) > 128
            or graph_snapshot.get("relation_count") != len(records)):
        raise ValueError("P2K_GRAPH_RELATION_BOUND_INVALID")
    if requested_domain is not None and (
        not isinstance(requested_domain, str) or not requested_domain.strip()
    ):
        raise ValueError("P2K_DOMAIN_INVALID")
    selected: list[dict] = []
    for rec in records:
        if not isinstance(rec, dict):
            raise ValueError("P2K_RELATION_INVALID")
        if (rec.get("decision_authority") != "KX108_ONLY"
                or rec.get("advisory_only") is not True
                or rec.get("fidelity_status") not in {None, "UNVERIFIED", "LOSS_RECORDED"}):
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
    counts = dict(sorted(Counter(rec["relation_type"] for rec in selected).items()))
    return {
        "schema_version": "OBSIDIA_RELATIONAL_MEMORY_ACTIVATION_P2K_V1",
        "activation_status": (
            "PROPOSE_MEMORY_RELATIONAL_LAYER" if selected else "NO_RELATIONAL_ACTIVATION"
        ),
        "memory_packet_required_hint": bool(selected),
        "suggested_layers": ["memory_selector_layer"] if selected else [],
        "evidence_relation_ids": [r["relation_id"] for r in selected],
        "relation_type_counts": counts,
        "requested_domain": requested_domain,
        "numeric_21d_reweighting": False,
        "automatic_memory_retrieval": False,
        "translation_certified": False,
        "memory_write": False,
        "emits_act": False,
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
    }
