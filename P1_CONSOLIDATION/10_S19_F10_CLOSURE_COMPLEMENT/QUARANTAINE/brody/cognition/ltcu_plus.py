"""LTCU+ — Long-Term Contextual Update (plus) (V9 canonical formula recovery).

Recovered from: obsidia-brody/periphery/hexaflux/ltcu_plus.py::compute_ltcu_plus
Formula: update_weight = (1.0 - context_drift) * temporal_coherence / max(elapsed_steps, 1)
Phases: DRIFT_HIGH, COHERENT_STABLE, UPDATING, DECAY.
Advisory signal only. Never authorizes actions (KX108_ONLY).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class LTCUPlusSignal:
    signal_id: str
    context_drift: float
    temporal_coherence: float
    update_weight: float
    phase: str
    advisory_only: bool = True
    authorizes: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "signal_id": self.signal_id,
            "context_drift": self.context_drift,
            "temporal_coherence": self.temporal_coherence,
            "update_weight": self.update_weight,
            "phase": self.phase,
            "advisory_only": self.advisory_only,
            "authorizes": self.authorizes,
        }


def compute_ltcu_plus(
    signal_id: str,
    context_drift: float,
    temporal_coherence: float,
    elapsed_steps: int = 1,
) -> LTCUPlusSignal:
    """Canonical historical LTCU+ computation from obsidia-brody/periphery/hexaflux/ltcu_plus.py."""
    update_weight = max(0.0, min(1.0, (1.0 - context_drift) * temporal_coherence / max(elapsed_steps, 1)))

    if context_drift > 0.7:
        phase = "DRIFT_HIGH"
    elif temporal_coherence > 0.8:
        phase = "COHERENT_STABLE"
    elif update_weight > 0.5:
        phase = "UPDATING"
    else:
        phase = "DECAY"

    return LTCUPlusSignal(
        signal_id=signal_id,
        context_drift=round(context_drift, 4),
        temporal_coherence=round(temporal_coherence, 4),
        update_weight=round(update_weight, 4),
        phase=phase,
        advisory_only=True,
        authorizes=False,
    )


def build_ltcu_plus_signal(
    *,
    signal_id: str,
    turn_index: int,
    prior_topic: str = "",
    current_topic: str = "",
    followup_resolved: bool = False,
) -> LTCUPlusSignal:
    """Session-aware wrapper delegating directly to canonical compute_ltcu_plus."""
    if turn_index <= 1:
        drift, coherence, steps = 0.0, 1.0, 1
    elif followup_resolved or (prior_topic and current_topic and prior_topic == current_topic):
        drift, coherence, steps = 0.1, 0.95, 1
    elif prior_topic and current_topic and prior_topic != current_topic:
        drift, coherence, steps = 0.75, 0.55, 1
    else:
        drift, coherence, steps = 0.35, 0.75, 1

    return compute_ltcu_plus(
        signal_id=signal_id,
        context_drift=drift,
        temporal_coherence=coherence,
        elapsed_steps=steps,
    )


__all__ = ["LTCUPlusSignal", "compute_ltcu_plus", "build_ltcu_plus_signal"]
