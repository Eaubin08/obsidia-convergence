"""brody/math/obsidia_system.py — O = (S, Φ, I, τ, L) quintuplet formel.

Source historique : periphery/math_core/obsidia_system.py
  MATH_MEMORY_INDEX[Quintuplet_Formel_O] — CANONICAL_CANDIDATE

O = (S, Φ, I, τ, L)
  S  = espace des états
  Φ  = opérateur de transition (graphe de sens)
  I  = ensemble des invariants permanents
  τ  = horloge logique
  L  = fonction de Lyapunov candidate (5 termes)

P107 : L(Φ(s)) ≤ L(s) — À_PROUVER. Ne pas présenter comme prouvé.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class ObsidiaState:
    """s ∈ S — état du système Obsidia."""
    coherence: float = 1.0
    invariants: Dict[str, bool] = field(default_factory=dict)
    tau: int = 0
    E_in: float = 0.0
    E_out: float = 0.0
    control_flag: str = "OK"
    history: List[str] = field(default_factory=list)

    def all_invariants_ok(self) -> bool:
        return all(self.invariants.values()) if self.invariants else True

    def lyapunov(
        self,
        w_coh: float = 0.25,
        w_inv: float = 0.30,
        w_energy: float = 0.20,
        w_ctrl: float = 0.15,
        w_tau: float = 0.10,
        tau_ref: int = 100,
    ) -> float:
        """L(s) = w_coh·(1-σ) + w_inv·V_inv + w_energy·|ΔE| + w_ctrl·F + w_tau·τ_norm.
        P107 : L(Φ(s)) ≤ L(s) — À_PROUVER.
        """
        sigma = self.coherence
        V_inv = 0.0 if self.all_invariants_ok() else 1.0
        delta_E = abs(self.E_out - self.E_in)
        F = 0.0 if self.control_flag == "OK" else 1.0
        tau_norm = min(self.tau / max(1, tau_ref), 1.0)
        return (
            w_coh * (1.0 - sigma)
            + w_inv * V_inv
            + w_energy * delta_E
            + w_ctrl * F
            + w_tau * tau_norm
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "coherence": self.coherence,
            "invariants": self.invariants,
            "tau": self.tau,
            "E_in": self.E_in,
            "E_out": self.E_out,
            "control_flag": self.control_flag,
            "all_invariants_ok": self.all_invariants_ok(),
            "lyapunov_L": round(self.lyapunov(), 4),
        }


@dataclass
class ObsidiaQuintuplet:
    """O = (S, Φ, I, τ, L) — représentation formelle du système."""
    state: ObsidiaState
    phi_tension: float
    phi_sigma: float
    invariant_names: List[str]
    tau: int
    lyapunov_L: float
    governance_note: str = "P107_A_PROUVER"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "state": self.state.to_dict(),
            "phi_tension": round(self.phi_tension, 4),
            "phi_sigma": round(self.phi_sigma, 4),
            "invariant_names": self.invariant_names,
            "tau": self.tau,
            "lyapunov_L": round(self.lyapunov_L, 4),
            "governance_note": self.governance_note,
            "advisory_only": True,
            "decision_authority": "KX108_ONLY",
        }


def build_quintuplet(
    state: ObsidiaState,
    phi_tension: float = 0.0,
    phi_sigma: float = 1.0,
) -> ObsidiaQuintuplet:
    return ObsidiaQuintuplet(
        state=state,
        phi_tension=phi_tension,
        phi_sigma=phi_sigma,
        invariant_names=list(state.invariants.keys()),
        tau=state.tau,
        lyapunov_L=state.lyapunov(),
    )
