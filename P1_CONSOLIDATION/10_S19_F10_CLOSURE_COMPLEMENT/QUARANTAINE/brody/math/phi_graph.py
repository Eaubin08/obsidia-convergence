"""brody/math/phi_graph.py — Graphe de sens Φ(t) = (V, E, τ, w).

Source historique : periphery/math_core/phi_graph.py
  MATH_MEMORY_INDEX[Phi_t_Structure_Formelle] — CANONICAL_CANDIDATE
  HUMAN_APPROVED_WRITE 2026-06-25

Lemmes :
  Φ1 : T_Φ = Σ max(0, -w(e)) ≥ 0
  Φ2 : Σ = 1/(1+T_Φ) ∈ (0, 1]
  Φ3 : ajout d'arête négative ⇒ T_Φ↑ ⇒ Σ↓
  Φ4 : suppression de contradiction ⇒ T_Φ↓ ⇒ Σ↑

NOTE : P107 (L(Φ(s))≤L(s)) est A_PROUVER — ne pas présenter comme prouvé.
RÈGLE : non-décisionnel, advisory_only=True, kernel_mutation=False.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, List, Optional


@dataclass
class PhiEdge:
    source: str
    target: str
    rel_type: str
    weight: float


@dataclass
class PhiGraph:
    """Φ(t) = (V, E, τ, w) — graphe de sens d'Obsidia."""
    nodes: List[str] = field(default_factory=list)
    edges: List[PhiEdge] = field(default_factory=list)

    def tension(self) -> float:
        """T_Φ = Σ max(0, -w(e)) — Lemme Φ1 : T_Φ ≥ 0."""
        return sum(max(0.0, -e.weight) for e in self.edges)

    def sigma(self) -> float:
        """Σ = 1/(1+T_Φ) — Lemme Φ2 : Σ ∈ (0, 1]."""
        return 1.0 / (1.0 + self.tension())

    def add_edge(self, src: str, tgt: str, rel_type: str, weight: float) -> None:
        for n in (src, tgt):
            if n not in self.nodes:
                self.nodes.append(n)
        self.edges.append(PhiEdge(src, tgt, rel_type, weight))

    def add_contradiction(self, src: str, tgt: str, weight: float) -> None:
        """Lemme Φ3 : ajout arête négative ⇒ T_Φ↑ ⇒ Σ↓."""
        if weight >= 0:
            raise ValueError("Une contradiction doit avoir un poids négatif.")
        self.add_edge(src, tgt, "contradiction", weight)

    def remove_contradiction(self, src: str, tgt: str) -> None:
        """Lemme Φ4 : suppression contradiction ⇒ T_Φ↓ ⇒ Σ↑."""
        self.edges = [
            e for e in self.edges
            if not (e.source == src and e.target == tgt and e.weight < 0)
        ]

    def to_dict(self) -> dict[str, Any]:
        return {
            "nodes": self.nodes,
            "edges": [{"src": e.source, "tgt": e.target, "rel": e.rel_type, "w": e.weight} for e in self.edges],
            "tension": round(self.tension(), 4),
            "sigma": round(self.sigma(), 4),
            "advisory_only": True,
            "decision_authority": "KX108_ONLY",
        }

    def summary(self) -> dict[str, Any]:
        return {
            "nodes": len(self.nodes),
            "edges": len(self.edges),
            "tension": self.tension(),
            "sigma": self.sigma(),
        }


def build_phi_graph(
    concepts: List[str],
    support_pairs: Optional[List[tuple[str, str, float]]] = None,
    contradiction_pairs: Optional[List[tuple[str, str, float]]] = None,
) -> PhiGraph:
    """Construit un Φ-graphe à partir de concepts et de paires de relations."""
    g = PhiGraph(nodes=list(concepts))
    for src, tgt, w in (support_pairs or []):
        g.add_edge(src, tgt, "support", w)
    for src, tgt, w in (contradiction_pairs or []):
        g.add_contradiction(src, tgt, -abs(w))
    return g
