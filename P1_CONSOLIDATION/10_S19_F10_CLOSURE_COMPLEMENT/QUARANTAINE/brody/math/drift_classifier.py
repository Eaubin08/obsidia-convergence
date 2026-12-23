"""brody/math/drift_classifier.py — Classifieur de dérive δ(s,s').

Source historique : periphery/math_core/drift_classifier.py
  MATH_MEMORY_INDEX[Classifieur_Derive] — CANONICAL_CANDIDATE

δ(s,s') = || J(s') - J(s) ||_Ω
Seuils : δ₁=0.15 (ALERT), δ₂=0.40 (BLOCK), δ₃=0.70 (CRISIS)

D1 : STABLE ⟺ δ < δ₁
D2 : BLOCK | CRISIS ⇒ décision interdite
D3 : CRISIS ⟺ δ ≥ δ₃
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Sequence


DELTA_1 = 0.15
DELTA_2 = 0.40
DELTA_3 = 0.70


class DriftClass(str, Enum):
    STABLE = "STABLE"
    ALERT  = "ALERT"
    BLOCK  = "BLOCK"
    CRISIS = "CRISIS"


def classify_drift(delta: float) -> DriftClass:
    if delta >= DELTA_3:
        return DriftClass.CRISIS
    if delta >= DELTA_2:
        return DriftClass.BLOCK
    if delta >= DELTA_1:
        return DriftClass.ALERT
    return DriftClass.STABLE


def decision_allowed(drift: DriftClass) -> bool:
    """D2 : BLOCK | CRISIS ⇒ False."""
    return drift not in (DriftClass.BLOCK, DriftClass.CRISIS)


def omega_distance(omega_a: Sequence[float], omega_b: Sequence[float]) -> float:
    """δ(s,s') = ||J(s') - J(s)||_Ω — norme L2 dans Ω."""
    if len(omega_a) != len(omega_b):
        raise ValueError("Les vecteurs Ω doivent avoir la même dimension.")
    return float(sum((b - a) ** 2 for a, b in zip(omega_a, omega_b)) ** 0.5)


@dataclass
class DriftReport:
    delta: float
    drift_class: DriftClass
    decision_allowed: bool

    @classmethod
    def compute(cls, omega_prev: Sequence[float], omega_curr: Sequence[float]) -> "DriftReport":
        delta = omega_distance(omega_prev, omega_curr)
        dc = classify_drift(delta)
        return cls(delta=delta, drift_class=dc, decision_allowed=decision_allowed(dc))

    def to_dict(self) -> dict[str, Any]:
        return {
            "delta": round(self.delta, 4),
            "drift_class": self.drift_class.value,
            "decision_allowed": self.decision_allowed,
            "thresholds": {"delta_1": DELTA_1, "delta_2": DELTA_2, "delta_3": DELTA_3},
            "advisory_only": True,
            "decision_authority": "KX108_ONLY",
        }
