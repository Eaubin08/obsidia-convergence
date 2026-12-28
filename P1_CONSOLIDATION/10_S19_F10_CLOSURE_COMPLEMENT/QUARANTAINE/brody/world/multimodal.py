"""brody/world/multimodal.py — Fusion multimodale native (sans dépendance externe).

Remplace MultimodalContextFusion de x120_multimodal_context.py quand
brody_world_physique n'est pas disponible.

Modalités supportées :
  LINGUISTIC — utterance SENS
  MEMORY     — items documentaires natifs
  SESSION    — historique de session
  PHYSICAL   — état perceptif PWS natif
  SPATIAL    — relations de scène CSG natif

Gouvernance : non-décisionnel, advisory_only=True, KX108_ONLY.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

from brody.world.pws_native import (
    PWSMode,
    PWSState,
    PWSEntity,
    pws_initial,
    pws_update,
    assess_pws_quality,
)


class ModalityType(str, Enum):
    LINGUISTIC = "LINGUISTIC_SENS"
    MEMORY = "DOCUMENTARY_MEMORY"
    SESSION = "SESSION_CONTEXT"
    PHYSICAL = "PHYSICAL_WORLD_PWS"
    SPATIAL = "IMAGE_SPATIAL_TOPOLOGY"


@dataclass
class ModalityEntry:
    modality: ModalityType
    entry_id: str
    payload: Dict[str, Any]
    status: str = "KNOWN"
    source_ref: str = ""
    rejection_reason: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "modality": self.modality.value,
            "entry_id": self.entry_id,
            "status": self.status,
            "source_ref": self.source_ref,
            "rejection_reason": self.rejection_reason,
            "payload_keys": list(self.payload.keys()),
        }


class NativeMultimodalFusion:
    """Fusion multimodale native (pur Python, sans brody_world_physique)."""

    def __init__(self) -> None:
        self._pws_state: PWSState = pws_initial("world_observer_native")
        self._entries: List[ModalityEntry] = []
        self._rejections: List[Dict[str, Any]] = []

    def assemble(
        self,
        query: str,
        *,
        telemetry: Optional[Dict[str, Any]] = None,
        spatial_edges: Optional[List[Tuple[str, str, str]]] = None,
        memory_items: Optional[Dict[str, Any]] = None,
        session_history: Optional[List[Dict[str, Any]]] = None,
    ) -> Tuple[List[ModalityEntry], Dict[str, Any]]:
        """Fusionne toutes les modalités disponibles en une liste d'entrées typées."""
        self._entries = []
        self._rejections = []
        modalities_ingested: List[str] = []

        # 1. Modalité Linguistique (SENS)
        self._entries.append(ModalityEntry(
            modality=ModalityType.LINGUISTIC,
            entry_id="ling://sens/query_utterance",
            payload={"query": query, "language": "fr"},
            status="KNOWN",
            source_ref="sens://raw_input",
        ))
        modalities_ingested.append(ModalityType.LINGUISTIC.value)

        # 2. Modalité Mémoire Documentaire
        if memory_items:
            for k, v in memory_items.items():
                self._entries.append(ModalityEntry(
                    modality=ModalityType.MEMORY,
                    entry_id=f"mem://native/{k}",
                    payload={k: v},
                    status="KNOWN",
                    source_ref=f"native_reader://{k}",
                ))
            modalities_ingested.append(ModalityType.MEMORY.value)

        # 3. Modalité Session
        if session_history:
            self._entries.append(ModalityEntry(
                modality=ModalityType.SESSION,
                entry_id="session://active_turns",
                payload={"turns_count": len(session_history), "recent": session_history[-1]},
                status="KNOWN",
                source_ref="brody://session_orchestrator",
            ))
            modalities_ingested.append(ModalityType.SESSION.value)

        # 4. Modalité Physique / PWS natif
        if telemetry:
            telemetry_ok = True
            pws_mode_str = "NOT_ADMITTED"
            q = 0.0
            coord = 0.0

            try:
                if not isinstance(telemetry, dict):
                    raise TypeError("TELEMETRY_NOT_DICT")
                q = float(telemetry["quality"])
                coord = float(telemetry["coordinate"])
                if not (math.isfinite(q) and math.isfinite(coord) and 0.0 <= q <= 1.0):
                    raise ValueError("OUT_OF_RANGE")
                source = str(telemetry.get("source", "OBSERVED"))
                sensor_id = str(telemetry.get("sensor_id", "generic"))

                self._pws_state = pws_update(self._pws_state, {
                    "time": 1.0,
                    "source": "CORRUPTED" if q < 0.5 else source,
                    "frame": "world_1d",
                    "position": coord,
                    "quality": q,
                    "entity_id": sensor_id,
                })
                pws_mode_str = self._pws_state.mode.value

            except (KeyError, TypeError, ValueError) as exc:
                telemetry_ok = False
                pws_mode_str = "NOT_ADMITTED"
                self._rejections.append({
                    "telemetry": telemetry,
                    "reason": f"TELEMETRY_NOT_ADMITTED:{type(exc).__name__}:{exc}",
                })

            # OBSERVED -> KNOWN seulement si PWS a admis et qualité >= 0.5
            status = "KNOWN" if telemetry_ok and pws_mode_str == "OBSERVED" and q >= 0.5 else "UNKNOWN"
            if telemetry_ok and status == "UNKNOWN":
                self._rejections.append({
                    "telemetry": telemetry,
                    "reason": pws_mode_str,
                })

            sensor_id = telemetry.get("sensor_id", "generic") if isinstance(telemetry, dict) else "generic"
            self._entries.append(ModalityEntry(
                modality=ModalityType.PHYSICAL,
                entry_id="world://pws/sensor_entity",
                payload={"coordinate": coord, "mode": pws_mode_str, "quality": q},
                status=status,
                source_ref=f"pws_native://sensor/{sensor_id}",
                rejection_reason=None if status == "KNOWN" else pws_mode_str,
            ))
            modalities_ingested.append(ModalityType.PHYSICAL.value)

        # 5. Modalité Spatiale (CSG natif)
        if spatial_edges:
            _SPATIAL_RELS = {"IN_FRONT_OF", "BEHIND", "OCCLUDES", "LEFT_OF", "RIGHT_OF", "ABOVE", "BELOW", "NEAR"}
            _GRAMM_RELS = {"SUBJECT", "OBJECT", "VERB", "NP", "PP", "VP", "ADJP"}
            for s, t, rel in spatial_edges:
                rel_up = rel.upper()
                if rel_up in _GRAMM_RELS:
                    self._rejections.append({
                        "edge": (s, t, rel),
                        "reason": f"GRAMMATICAL_RELATION_REJECTED_FROM_SPATIAL_GRAPH:{rel}",
                    })
                    continue
                self._entries.append(ModalityEntry(
                    modality=ModalityType.SPATIAL,
                    entry_id=f"image://scene_graph/{s}_{rel_up}_{t}",
                    payload={"source": s, "target": t, "relation": rel_up},
                    status="KNOWN",
                    source_ref="native_csg_p165c",
                ))
            if any(e.modality == ModalityType.SPATIAL for e in self._entries):
                modalities_ingested.append(ModalityType.SPATIAL.value)

        trace = {
            "query": query,
            "modalities_ingested": modalities_ingested,
            "entries_count": len(self._entries),
            "rejections": self._rejections,
            "pws_mode": self._pws_state.mode.value,
            "advisory_only": True,
            "decision_authority": "KX108_ONLY",
        }
        return self._entries, trace

    def compute_relative_metric(
        self,
        entries: List[ModalityEntry],
        entity_a: str,
        entity_b: str,
    ) -> Optional[float]:
        """Calcule la distance entre deux entités dans les modalités fusionnées."""
        coord_a: Optional[float] = None
        coord_b: Optional[float] = None
        for entry in entries:
            p = entry.payload
            if isinstance(p, dict):
                if entity_a in p and "coordinate" in p.get(entity_a, {}):
                    coord_a = float(p[entity_a]["coordinate"])
                elif p.get("entity") == entity_a or entry.entry_id.endswith(entity_a):
                    coord_a = float(p.get("coordinate", 0.0))
                if entity_b in p and "coordinate" in p.get(entity_b, {}):
                    coord_b = float(p[entity_b]["coordinate"])
                elif p.get("entity") == entity_b or entry.entry_id.endswith(entity_b):
                    coord_b = float(p.get("coordinate", 0.0))
        if coord_a is not None and coord_b is not None:
            return round(abs(coord_b - coord_a), 4)
        return None


def build_native_fusion() -> NativeMultimodalFusion:
    return NativeMultimodalFusion()
