"""Layer 3: Candidate Workflow Graph Validator (V5 Section 6).

Checks missing references, invalid dependencies, and unauthorized cycles.
Distinguishes candidate graph from real execution; never acts as KX108.
"""
from __future__ import annotations

from typing import Any


def validate_candidate_workflow_graph(workflow: dict[str, Any]) -> dict[str, Any]:
    nodes = workflow.get("planned_nodes", [])
    edges = workflow.get("planned_edges", [])
    node_ids = {n.get("id") for n in nodes if isinstance(n, dict) and n.get("id")}

    errors: list[dict[str, str]] = []
    adj: dict[str, list[str]] = {nid: [] for nid in node_ids}

    if not nodes:
        errors.append({"code": "EMPTY_WORKFLOW", "detail": "Le workflow candidat ne contient aucun nœud."})

    for edge in edges:
        src = edge.get("from")
        dst = edge.get("to")
        if src not in node_ids or dst not in node_ids:
            errors.append({
                "code": "MISSING_REFERENCE",
                "detail": f"Connexion invalide ({src} -> {dst}) : nœud manquant.",
            })
        elif src == dst:
            errors.append({
                "code": "SELF_CYCLE_FORBIDDEN",
                "detail": f"Cycle sur le même nœud : {src}",
            })
        else:
            adj[src].append(dst)

    # Cycle detection via DFS
    state: dict[str, int] = {}  # 0=unvisited, 1=visiting, 2=done

    def _has_cycle(u: str) -> bool:
        state[u] = 1
        for v in adj.get(u, []):
            if state.get(v) == 1:
                return True
            if state.get(v, 0) == 0 and _has_cycle(v):
                return True
        state[u] = 2
        return False

    for nid in node_ids:
        if state.get(nid, 0) == 0 and _has_cycle(nid):
            errors.append({"code": "UNAUTHORIZED_CYCLE", "detail": f"Cycle détecté impliquant le nœud {nid}."})
            break

    return {
        "schema": "OBSIDIA_WORKFLOW_GRAPH_VALIDATION_V5",
        "valid": len(errors) == 0,
        "candidate_only": True,
        "decision_authority": "KX108_ONLY",
        "node_count": len(nodes),
        "edge_count": len(edges),
        "errors": errors,
    }
