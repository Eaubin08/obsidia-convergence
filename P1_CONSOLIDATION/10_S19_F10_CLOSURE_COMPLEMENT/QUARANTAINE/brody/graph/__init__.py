"""brody/graph — Graphes natifs Obsidia (sans Graphiti / Neo4j).

Modules:
  - native_csg   : Contextual Scene Graph P165-C (topologie spatiale, sans capteur réel)
  - cognitive_graph : Graphe cognitif natif (34 arbres + liens fractals)
  - relational   : Activation relationnelle P2-K (advisory, KX108_ONLY)

Frontière stricte : non-décisionnel, advisory_only, sans ACT, KX108_ONLY.
Aucune dépendance Graphiti, Neo4j, ou service externe.
"""
from __future__ import annotations

from brody.graph.native_csg import (
    CsgNode,
    CsgEdge,
    CsgAssessment,
    assess_scene,
    build_scene_node,
    build_scene_edge,
    SCENE_RELATIONS,
)
from brody.graph.cognitive_graph import (
    CognitiveGraphLink,
    CognitiveGraphSnapshot,
    build_cognitive_graph,
    query_cognitive_graph,
)
from brody.graph.relational import (
    propose_relational_activation,
    build_p2g_snapshot,
    RELATIONAL_MEMORY_KINDS,
)

__all__ = [
    # CSG
    "CsgNode", "CsgEdge", "CsgAssessment",
    "assess_scene", "build_scene_node", "build_scene_edge", "SCENE_RELATIONS",
    # Cognitive graph
    "CognitiveGraphLink", "CognitiveGraphSnapshot",
    "build_cognitive_graph", "query_cognitive_graph",
    # Relational activation
    "propose_relational_activation", "build_p2g_snapshot", "RELATIONAL_MEMORY_KINDS",
]
