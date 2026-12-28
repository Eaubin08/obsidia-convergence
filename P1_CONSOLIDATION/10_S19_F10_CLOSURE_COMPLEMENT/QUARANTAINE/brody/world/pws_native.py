"""brody/world/pws_native.py — Perceptual World State natif (pur Python).

Implémentation native du contrat persistent_world_state_p165d4 (brody_world_physique)
sans dépendance externe. Fonctionne comme fallback opérationnel garanti.

Modes PWS : OBSERVED | HOLD_SOURCE | HOLD_QUALITY | HOLD_TIME | HOLD_FRAME | NOT_ADMITTED
Transitions autorisées : toute observation valide -> OBSERVED ; toute erreur -> HOLD_*.

Gouvernance : non-décisionnel, advisory_only=True, KX108_ONLY.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class PWSMode(str, Enum):
    OBSERVED = "OBSERVED"
    HOLD_SOURCE = "HOLD_SOURCE"
    HOLD_QUALITY = "HOLD_QUALITY"
    HOLD_TIME = "HOLD_TIME"
    HOLD_FRAME = "HOLD_FRAME"
    NOT_ADMITTED = "NOT_ADMITTED"


@dataclass
class PWSEntity:
    entity_id: str
    coordinate: float
    quality: float
    source: str
    frame: str
    time_stamp: float
    mode: PWSMode
    contradictions: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "entity_id": self.entity_id,
            "coordinate": self.coordinate,
            "quality": self.quality,
            "source": self.source,
            "frame": self.frame,
            "time_stamp": self.time_stamp,
            "mode": self.mode.value,
            "contradictions": self.contradictions,
            "advisory_only": True,
            "decision_authority": "KX108_ONLY",
        }


@dataclass
class PWSState:
    entities: Dict[str, PWSEntity] = field(default_factory=dict)
    mode: PWSMode = PWSMode.NOT_ADMITTED
    contradictions: List[str] = field(default_factory=list)
    update_count: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "mode": self.mode.value,
            "entities_count": len(self.entities),
            "entities": {k: v.to_dict() for k, v in self.entities.items()},
            "contradictions": self.contradictions,
            "update_count": self.update_count,
            "advisory_only": True,
            "decision_authority": "KX108_ONLY",
        }


def pws_initial(observer_id: str = "world_observer") -> PWSState:
    return PWSState()


# Historical persistent_world_state_p165d4 compatibility surface. These are
# aliases only; the native PWS implementation remains the single engine.
initial = pws_initial


def pws_update(state: PWSState, observation: Dict[str, Any]) -> PWSState:
    """Applique une observation au PWS. Retourne le nouvel état (immuable).

    Rejette les observations invalides avec HOLD_* sans lever d'exception.
    OBSERVED -> KNOWN seulement si qualité >= 0.5 et source, frame, position valides.
    """
    import copy
    new_state = copy.deepcopy(state)
    new_state.update_count += 1

    # Validation des champs obligatoires
    try:
        if not isinstance(observation, dict):
            new_state.mode = PWSMode.HOLD_SOURCE
            new_state.contradictions.append(f"OBSERVATION_NOT_DICT:update_{new_state.update_count}")
            return new_state

        time_val = float(observation.get("time", 0.0))
        source = str(observation.get("source", ""))
        frame = str(observation.get("frame", ""))
        position = float(observation.get("position", 0.0))
        quality = float(observation.get("quality", 0.0))

        if not source:
            new_state.mode = PWSMode.HOLD_SOURCE
            return new_state

        # Only OBSERVED source is admitted — all others (ORACLE, INFERRED, etc.) are HOLD_SOURCE
        if source != "OBSERVED":
            new_state.mode = PWSMode.HOLD_SOURCE
            new_state.contradictions.append(f"HOLD_SOURCE:non_sensor_source:{source}:update_{new_state.update_count}")
            return new_state

        if not (math.isfinite(quality) and 0.0 <= quality <= 1.0):
            new_state.mode = PWSMode.HOLD_QUALITY
            return new_state

        if not (math.isfinite(time_val)):
            new_state.mode = PWSMode.HOLD_TIME
            return new_state

        if not frame:
            new_state.mode = PWSMode.HOLD_FRAME
            return new_state

        if quality < 0.5:
            new_state.mode = PWSMode.HOLD_QUALITY
            return new_state

        entity_id = observation.get("entity_id", f"entity_{new_state.update_count}")
        entity = PWSEntity(
            entity_id=str(entity_id),
            coordinate=position,
            quality=quality,
            source=source,
            frame=frame,
            time_stamp=time_val,
            mode=PWSMode.OBSERVED,
        )
        new_state.entities[entity.entity_id] = entity
        new_state.mode = PWSMode.OBSERVED
        return new_state

    except (TypeError, ValueError) as exc:
        new_state.mode = PWSMode.NOT_ADMITTED
        new_state.contradictions.append(f"VALIDATION_ERROR:{type(exc).__name__}")
        return new_state


@dataclass
class PWSAssessment:
    entity_id: str
    admitted: bool
    mode: PWSMode
    quality: float
    coordinate: float
    reason: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "entity_id": self.entity_id,
            "admitted": self.admitted,
            "mode": self.mode.value,
            "quality": self.quality,
            "coordinate": self.coordinate,
            "reason": self.reason,
            "advisory_only": True,
            "decision_authority": "KX108_ONLY",
        }


def assess_pws_quality(
    state: PWSState,
    entity_id: Optional[str] = None,
) -> PWSAssessment:
    """Évalue l'admissibilité d'une entité PWS dans l'état courant."""
    if entity_id and entity_id in state.entities:
        e = state.entities[entity_id]
        admitted = e.mode == PWSMode.OBSERVED and e.quality >= 0.5
        return PWSAssessment(
            entity_id=entity_id,
            admitted=admitted,
            mode=e.mode,
            quality=e.quality,
            coordinate=e.coordinate,
            reason="PWS_ADMITTED" if admitted else f"PWS_REJECTED_{e.mode.value}",
        )

    # Évaluation globale de l'état
    admitted = state.mode == PWSMode.OBSERVED and len(state.entities) > 0
    return PWSAssessment(
        entity_id=entity_id or "global",
        admitted=admitted,
        mode=state.mode,
        quality=1.0 if admitted else 0.0,
        coordinate=0.0,
        reason="PWS_GLOBAL_OK" if admitted else f"PWS_GLOBAL_{state.mode.value}",
    )


update = pws_update
