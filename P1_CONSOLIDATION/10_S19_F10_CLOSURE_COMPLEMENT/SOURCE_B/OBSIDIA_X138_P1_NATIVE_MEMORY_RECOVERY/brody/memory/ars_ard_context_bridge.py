"""P2-P strict context projection for precomputed P2-O temporal/ARS/ARD data."""
from __future__ import annotations


def validate_and_project_ars_ard(snapshot: dict) -> tuple[list[str], list[str]]:
    if (not isinstance(snapshot, dict)
            or snapshot.get("schema_version") != "OBSIDIA_TEMPORAL_ARS_ARD_P2O_V1"
            or snapshot.get("decision_authority") != "KX108_ONLY"
            or snapshot.get("advisory_only") is not True
            or snapshot.get("memory_write") is not False
            or snapshot.get("emits_act") is not False
            or snapshot.get("numeric_scoring") is not False
            or snapshot.get("ars_status") != "CANDIDATE_NOT_ACTIVATED"
            or snapshot.get("ard_status") != "CANDIDATE_NOT_ACTIVATED"):
        raise ValueError("P2P_AUTHORITY_CONTRACT_INVALID")
    temporal = snapshot.get("temporal_edges")
    symbolic = snapshot.get("ars_symbolic_candidates")
    dynamic = snapshot.get("ard_dynamic_path_candidates")
    if (not all(isinstance(v, list) for v in (temporal, symbolic, dynamic))
            or len(temporal) + len(symbolic) > 128):
        raise ValueError("P2P_BOUNDS_INVALID")
    if dynamic != temporal:
        raise ValueError("P2P_ARD_TEMPORAL_INCONSISTENT")
    refs, items = [], []
    for family, edges in (("ARD_TEMPORAL", temporal), ("ARS_SYMBOLIC", symbolic)):
        for edge in edges:
            if not isinstance(edge, dict):
                raise ValueError("P2P_EDGE_INVALID")
            rid = edge.get("relation_id")
            kind = edge.get("kind")
            if (not isinstance(rid, str) or len(rid) != 64
                    or any(c not in "0123456789abcdef" for c in rid)
                    or not isinstance(kind, str) or kind != kind.upper()):
                raise ValueError("P2P_EDGE_REFERENCE_INVALID")
            if family == "ARD_TEMPORAL" and kind != "PRECEDES":
                raise ValueError("P2P_TEMPORAL_KIND_INVALID")
            if family == "ARS_SYMBOLIC" and (
                kind not in {"SYMBOLIZES", "ANALOGOUS_TO", "TRANSLATES_TO"}
                or edge.get("fidelity_status") not in {"UNVERIFIED", "LOSS_RECORDED"}
            ):
                raise ValueError("P2P_SYMBOLIC_FIDELITY_INVALID")
            refs.append("obsidia:" + family.lower() + ":" + rid)
            items.append(f"{family}:{kind}:{rid}")
    if len(set(refs)) != len(refs):
        raise ValueError("P2P_DUPLICATE_EDGES")
    return items, refs
