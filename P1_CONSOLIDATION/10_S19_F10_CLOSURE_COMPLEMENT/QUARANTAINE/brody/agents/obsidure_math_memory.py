"""brody/agents/obsidure_math_memory.py — Fournisseur mémoire mathématique Obsidure.

Provider en lecture seule — charge MATH_MEMORY_INDEX.json et répond aux requêtes
d'Obsidure sur les pépites, métriques et dépendances mathématiques.

Source: periphery/agents/obsidure_math_memory_provider.py
Gouvernance: READONLY=True, non-décisionnel, advisory_only=True, KX108_ONLY.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

DECISION_AUTHORITY = "KX108_ONLY"
READONLY = True
EMITS_ACT = False
KERNEL_MUTATION = False
MEMORY_WRITE = False

MISSING_CONTEXT = "MISSING_CONTEXT"

_INDEX_PATH = (
    Path(__file__).resolve().parents[2]
    / "periphery"
    / "obsidure_math_memory_readonly"
    / "MATH_MEMORY_INDEX.json"
)


class ObsidureMathMemoryProvider:
    """Provider en lecture seule de la mémoire mathématique d'Obsidure."""

    def __init__(self, index_path: Optional[Path] = None) -> None:
        self._data: dict[str, Any] = {}
        self._items: dict[str, dict[str, Any]] = {}
        path = index_path or _INDEX_PATH
        if path.exists():
            self._data = json.loads(path.read_text(encoding="utf-8"))
            for item in self._data.get("items", []):
                self._items[item["id"]] = item

    def get_pepite(self, pepite_id: str) -> dict[str, Any] | str:
        """Retourne l'item ou MISSING_CONTEXT si absent ou non documenté."""
        item = self._items.get(pepite_id)
        if item is None:
            return MISSING_CONTEXT
        if item.get("status") == MISSING_CONTEXT:
            return MISSING_CONTEXT
        return item

    def get_metric(self, metric_name: str) -> dict[str, Any] | str:
        """Cherche une métrique par nom. Retourne le premier item correspondant."""
        for item in self._items.values():
            if metric_name in item.get("related_metrics", []):
                return item
        return MISSING_CONTEXT

    def get_missing_dependencies(self, pepite_id: str) -> list[str] | str:
        item = self._items.get(pepite_id)
        if item is None:
            return MISSING_CONTEXT
        return item.get("missing_dependencies", [])

    def can_use_for_proof(self, pepite_id: str) -> bool:
        item = self._items.get(pepite_id)
        if item is None:
            return False
        return bool(item.get("can_be_used_for_proof", False))

    def get_status(self, pepite_id: str) -> str:
        item = self._items.get(pepite_id)
        if item is None:
            return MISSING_CONTEXT
        return item.get("status", MISSING_CONTEXT)

    def list_ids(self) -> list[str]:
        return list(self._items.keys())

    def list_canonical_candidates(self) -> list[str]:
        return [iid for iid, item in self._items.items() if item.get("status") == "CANONICAL_CANDIDATE"]

    def explain_boundary(self) -> dict[str, Any]:
        return {
            "readonly": READONLY,
            "decision_authority": DECISION_AUTHORITY,
            "emits_act": EMITS_ACT,
            "kernel_mutation": KERNEL_MUTATION,
            "memory_write": MEMORY_WRITE,
            "advisory_only": True,
            "total_items": len(self._items),
        }

    @property
    def kernel_mutation(self) -> bool:
        return False

    @property
    def emits_act(self) -> bool:
        return False

    @property
    def memory_write(self) -> bool:
        return False


_provider: Optional[ObsidureMathMemoryProvider] = None


def get_math_memory_provider() -> ObsidureMathMemoryProvider:
    global _provider
    if _provider is None:
        _provider = ObsidureMathMemoryProvider()
    return _provider
