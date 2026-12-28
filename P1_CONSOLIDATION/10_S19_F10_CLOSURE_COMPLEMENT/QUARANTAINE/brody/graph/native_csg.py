"""brody/graph/native_csg.py — Contextual Scene Graph P165-C (natif, sans dépendance externe).

Source historique : obsidia-brody/_local_audits/F10_G14_R2_20261126_01/
  contextual_scene_graph_p165c.py (répatrié dans OBSIDIA_SOURCES_NATIVES_SUITE10.zip)

Topologie spatiale consultative.
Aucune décision autonome. KX108_ONLY.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Sequence

SCENE_RELATIONS = frozenset({
    "IN_FRONT_OF", "BEHIND", "OCCLUDES", "OVERLAPS", "UNKNOWN",
})

_INVERSE_SPATIAL = {
    "IN_FRONT_OF": "BEHIND",
    "BEHIND": "IN_FRONT_OF",
    "OCCLUDES": "BEHIND",
}


@dataclass(frozen=True)
class CsgNode:
    name: str
    observations: tuple[str, ...] = ()
    frame: str = "scene"
    time_id: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.name,
            "observations": list(self.observations),
            "frame": self.frame,
            "time_id": self.time_id,
        }


@dataclass(frozen=True)
class CsgEdge:
    node_a: str
    node_b: str
    relation: str
    source: str = "NATIVE_CSG"
    evidence: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.relation not in SCENE_RELATIONS:
            raise ValueError(f"CSG_RELATION_INVALID: {self.relation!r}")

    def to_dict(self) -> dict[str, Any]:
        return {
            "a": self.node_a,
            "b": self.node_b,
            "relation": self.relation,
            "source": self.source,
            "evidence": list(self.evidence),
        }


@dataclass
class CsgAssessment:
    status: str  # SCENE_CANDIDATE | MULTI | HOLD
    relations: list[tuple[tuple[str, str], str]]
    contradictions: list[dict[str, Any]]
    metric_depth_proven: bool = False
    decision_authority: str = "KX108_ONLY"
    advisory_only: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "relations": [(list(pair), rel) for pair, rel in self.relations],
            "contradictions": self.contradictions,
            "metric_depth_proven": self.metric_depth_proven,
            "decision_authority": self.decision_authority,
            "advisory_only": self.advisory_only,
        }


def build_scene_node(
    name: str,
    observations: Sequence[str] = (),
    frame: str = "scene",
    time_id: int = 0,
) -> CsgNode:
    return CsgNode(name=name, observations=tuple(observations), frame=frame, time_id=time_id)


def build_scene_edge(
    node_a: str,
    node_b: str,
    relation: str,
    source: str = "NATIVE_CSG",
    evidence: Sequence[str] = (),
) -> CsgEdge:
    return CsgEdge(
        node_a=node_a,
        node_b=node_b,
        relation=relation,
        source=source,
        evidence=tuple(evidence),
    )


def assess_scene(
    nodes: Sequence[CsgNode],
    edges: Sequence[CsgEdge],
) -> CsgAssessment:
    """Évalue la cohérence topologique d'une scène.

    Retourne SCENE_CANDIDATE si cohérent, MULTI si contradiction, HOLD si graphe invalide.
    """
    ids = {n.name for n in nodes}
    if len(ids) != len(list(nodes)):
        return CsgAssessment(
            status="HOLD",
            relations=[],
            contradictions=[{"reason": "DUPLICATE_NODE"}],
        )

    dangling = [e for e in edges if e.node_a not in ids or e.node_b not in ids]
    if dangling:
        return CsgAssessment(
            status="HOLD",
            relations=[],
            contradictions=[{"reason": "DANGLING_EDGE", "edges": [(e.node_a, e.node_b) for e in dangling]}],
        )

    contradictions: list[dict[str, Any]] = []
    known: dict[tuple[str, str], str] = {}

    for e in edges:
        if e.relation == "UNKNOWN":
            continue
        pair = (e.node_a, e.node_b)
        prior = known.get(pair)
        if prior and prior != e.relation:
            contradictions.append({"pair": list(pair), "values": [prior, e.relation]})
        known[pair] = e.relation

        inv = _INVERSE_SPATIAL.get(e.relation)
        if inv is not None:
            other = known.get((e.node_b, e.node_a))
            if other and other != inv:
                contradictions.append({"pair": list(pair), "reverse": other, "relation": e.relation})

    return CsgAssessment(
        status="MULTI" if contradictions else ("SCENE_CANDIDATE" if known else "HOLD"),
        relations=[(pair, rel) for pair, rel in known.items()],
        contradictions=contradictions,
    )
