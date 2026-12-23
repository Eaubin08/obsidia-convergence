"""brody/math/trust_path.py — Chaîne de confiance de l'entrée à la décision.

Vérifie que chaque étape du chemin de gouvernance est traçable.

Source: periphery/math_core/trust_path.py (MATH_MEMORY_INDEX CANONICAL_CANDIDATE)
Gouvernance: non-décisionnel, advisory_only=True, KX108_ONLY.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class TrustPathNode:
    step: str
    agent_id: str
    hash_ref: str
    trusted: bool


@dataclass
class TrustPath:
    action_id: str
    nodes: list[TrustPathNode]
    is_complete: bool
    broken_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "action_id": self.action_id,
            "is_complete": self.is_complete,
            "broken_at": self.broken_at,
            "node_count": len(self.nodes),
            "nodes": [
                {"step": n.step, "agent_id": n.agent_id, "trusted": n.trusted}
                for n in self.nodes
            ],
            "advisory_only": True,
            "decision_authority": "KX108_ONLY",
        }


def build_trust_path(action_id: str, ticket: Any, pog: Any) -> TrustPath:
    nodes = [
        TrustPathNode(
            step="OS3_INPUT",
            agent_id="os3_ticket",
            hash_ref=getattr(ticket, "input_hash", ""),
            trusted=bool(getattr(ticket, "input_hash", "")),
        ),
        TrustPathNode(
            step="OS3_TRACE",
            agent_id="os3_ticket",
            hash_ref=getattr(ticket, "trace_hash", ""),
            trusted=bool(getattr(ticket, "trace_hash", "")),
        ),
        TrustPathNode(
            step="LYAPUNOV",
            agent_id="math_core",
            hash_ref="",
            trusted=getattr(pog, "lyapunov_stable", False),
        ),
        TrustPathNode(
            step="POG",
            agent_id="proof_of_governance",
            hash_ref="",
            trusted=getattr(pog, "pog_valid", False),
        ),
    ]

    broken_at = ""
    for n in nodes:
        if not n.trusted:
            broken_at = n.step
            break

    return TrustPath(
        action_id=action_id,
        nodes=nodes,
        is_complete=(broken_at == ""),
        broken_at=broken_at,
    )
