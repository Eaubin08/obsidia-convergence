"""brody/world — Module WORLD/IMAGE natif d'Obsidia.

Capacités natives :
  pws_native      : Perceptual World State natif (pur Python, sans dépendance externe)
  multimodal      : Fusion multimodale native (SENS + mémoire + scène + PWS)

Gouvernance : non-décisionnel, KX108_ONLY.
Ne pas relancer Graphiti. Ne pas dépendre de brody_world_physique comme condition d'exécution.
"""
from __future__ import annotations

from brody.world.pws_native import (
    PWSMode,
    PWSEntity,
    PWSState,
    pws_initial,
    pws_update,
    PWSAssessment,
    assess_pws_quality,
)
from brody.world.multimodal import (
    ModalityType,
    ModalityEntry,
    NativeMultimodalFusion,
    build_native_fusion,
)

__all__ = [
    # PWS natif
    "PWSMode", "PWSEntity", "PWSState",
    "pws_initial", "pws_update",
    "PWSAssessment", "assess_pws_quality",
    # Fusion multimodale native
    "ModalityType", "ModalityEntry",
    "NativeMultimodalFusion", "build_native_fusion",
]
