"""brody/monde — Module d'intégration du Modèle du Monde d'Obsidia.

Fournit le pont de relations formelles, la consultation du graphe ontologique
et la sélection dynamique des capacités depuis Monde-Obsidia.
"""
from __future__ import annotations

from brody.monde.world_bridge import (
    MondeWorldBridge,
    WorldEntityIdentity,
    WorldEntityRelation,
    WorldObjectNode,
)

__all__ = [
    "MondeWorldBridge",
    "WorldEntityIdentity",
    "WorldEntityRelation",
    "WorldObjectNode",
]
