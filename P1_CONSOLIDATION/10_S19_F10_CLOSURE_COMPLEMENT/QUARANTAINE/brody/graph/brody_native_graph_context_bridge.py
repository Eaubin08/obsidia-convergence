"""Read-only, bounded P2-H bridge into Brody ContextPacketV2.

No graph retrieval, memory write, ACT or authority transfer happens here.
"""
from __future__ import annotations


def validate_precomputed_native_graph_context(snapshot: dict) -> tuple[list[str], list[str]]:
    if not isinstance(snapshot, dict):
        raise ValueError("P2H_GRAPH_SNAPSHOT_REQUIRED")
    if (snapshot.get("schema_version") != "OBSIDIA_NATIVE_GRAPH_CONTEXT_P2G_V1"
            or snapshot.get("decision_authority") != "KX108_ONLY"
            or snapshot.get("advisory_only") is not True
            or snapshot.get("memory_write") is not False
            or snapshot.get("graph_write") is not False
            or snapshot.get("emits_act") is not False):
        raise ValueError("P2H_GRAPH_AUTHORITY_CONTRACT_INVALID")
    entries = snapshot.get("relation_evidence")
    refs = snapshot.get("source_refs")
    items = snapshot.get("context_items")
    if (not isinstance(entries, list) or len(entries) > 128
            or not isinstance(refs, list) or not isinstance(items, list)
            or len(entries) != len(refs) or len(entries) != len(items)
            or snapshot.get("relation_count") != len(entries)):
        raise ValueError("P2H_GRAPH_BOUNDS_INVALID")
    expected_refs = []
    expected_items = []
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("P2H_GRAPH_ENTRY_INVALID")
        rid = entry.get("relation_id")
        kind = entry.get("relation_type")
        if (not isinstance(rid, str) or len(rid) != 64
                or any(c not in "0123456789abcdef" for c in rid)
                or not isinstance(kind, str) or not kind.replace("_", "").isalnum()
                or kind != kind.upper()
                or entry.get("decision_authority") != "KX108_ONLY"
                or entry.get("advisory_only") is not True
                or entry.get("fidelity_status") not in {None, "UNVERIFIED", "LOSS_RECORDED"}):
            raise ValueError("P2H_GRAPH_ENTRY_CONTRACT_INVALID")
        expected_refs.append("obsidia:native_graph:" + rid)
        expected_items.append("NATIVE_GRAPH_RELATION:" + kind + ":" + rid)
    if refs != expected_refs or items != expected_items or len(set(refs)) != len(refs):
        raise ValueError("P2H_GRAPH_REFERENCE_MISMATCH")
    return items, refs
