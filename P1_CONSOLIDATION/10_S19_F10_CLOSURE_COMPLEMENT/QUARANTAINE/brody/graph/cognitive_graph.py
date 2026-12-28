"""brody/graph/cognitive_graph.py — Graphe cognitif natif (34 arbres + liens fractals).

Construit un graphe orienté de liens cognitifs à partir de :
  - L'activation des 34 arbres (TreeActivationVector)
  - Les liens fractals validés (StructuredFractalLink)
  - Les candidats ARS (symboliques)

Lecture seule. Non-décisionnel. KX108_ONLY.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Sequence

SCHEMA = "BRODY_COGNITIVE_GRAPH_V1"


@dataclass(frozen=True)
class CognitiveGraphLink:
    source_id: str
    target_id: str
    link_type: str
    strength: float          # 0.0–1.0
    evidence: str
    domain: str = "COGNITIVE"
    governance: str = "KX108_ONLY"

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_id": self.source_id,
            "target_id": self.target_id,
            "link_type": self.link_type,
            "strength": self.strength,
            "evidence": self.evidence,
            "domain": self.domain,
            "governance": self.governance,
        }


@dataclass
class CognitiveGraphSnapshot:
    schema: str = SCHEMA
    links: list[CognitiveGraphLink] = field(default_factory=list)
    dominant_tree_ids: list[int] = field(default_factory=list)
    advisory_only: bool = True
    decision_authority: str = "KX108_ONLY"
    memory_write: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": self.schema,
            "links": [lk.to_dict() for lk in self.links],
            "dominant_tree_ids": self.dominant_tree_ids,
            "advisory_only": self.advisory_only,
            "decision_authority": self.decision_authority,
            "memory_write": self.memory_write,
            "link_count": len(self.links),
        }


def build_cognitive_graph(
    tree_activation: dict[int, float],
    *,
    theta: float = 0.15,
    fractal_links: Sequence[Any] | None = None,
) -> CognitiveGraphSnapshot:
    """Construit le graphe cognitif à partir des activations d'arbres et des liens fractals.

    Args:
        tree_activation: dict mapping tree_id (0-33) → activation score
        theta: seuil d'activation dominant
        fractal_links: liste de StructuredFractalLink validés (optional)
    """
    dominant_ids = [tid for tid, score in tree_activation.items() if score >= theta]
    links: list[CognitiveGraphLink] = []

    # Liens entre arbres co-activés (force proportionnelle au produit des activations)
    dominant_sorted = sorted(dominant_ids, key=lambda tid: tree_activation[tid], reverse=True)
    for i, tid_a in enumerate(dominant_sorted[:8]):  # max 8×7/2 = 28 pairs
        for tid_b in dominant_sorted[i + 1:8]:
            strength = round(tree_activation[tid_a] * tree_activation[tid_b], 4)
            links.append(CognitiveGraphLink(
                source_id=f"ARBRE_{tid_a:02d}",
                target_id=f"ARBRE_{tid_b:02d}",
                link_type="CO_ACTIVATION",
                strength=strength,
                evidence=f"activation_product_theta_{theta}",
                domain="TREE_34D",
            ))

    # Liens fractals
    if fractal_links:
        for fl in fractal_links:
            if hasattr(fl, "source") and hasattr(fl, "strength"):
                strength_map = {"STRONG": 0.9, "MEDIUM": 0.6, "WEAK": 0.3, "UNCERTAIN": 0.1}
                str_val = strength_map.get(str(fl.strength).upper(), 0.1) if isinstance(fl.strength, str) else float(fl.strength)
                links.append(CognitiveGraphLink(
                    source_id=str(fl.source),
                    target_id=str(fl.target),
                    link_type=getattr(fl, "link_type", "DIRECT"),
                    strength=str_val,
                    evidence=getattr(fl, "evidence", "fractal_memory"),
                    domain="FRACTAL_MEMORY",
                ))

    return CognitiveGraphSnapshot(
        links=links,
        dominant_tree_ids=dominant_ids,
    )


def query_cognitive_graph(
    snapshot: CognitiveGraphSnapshot,
    *,
    source_id: str | None = None,
    min_strength: float = 0.0,
    link_type: str | None = None,
) -> list[CognitiveGraphLink]:
    """Interroge le graphe cognitif avec filtres optionnels."""
    result = snapshot.links
    if source_id is not None:
        result = [lk for lk in result if lk.source_id == source_id or lk.target_id == source_id]
    if min_strength > 0.0:
        result = [lk for lk in result if lk.strength >= min_strength]
    if link_type is not None:
        result = [lk for lk in result if lk.link_type == link_type]
    return result
