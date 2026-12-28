"""brody/math/causal_chain.py — Chaîne causale complète A1/A2/A3.

Source historique : periphery/math_core/causal_chain.py
  MATH_MEMORY_INDEX[Chaine_Causale_Complete] — CANONICAL_CANDIDATE

Ordre canonique : contexte → perception → invariant_check → ticket → decision → action → bilan
A1 : toute décision tracée a un ticket.
A2 : tout ticket pointe vers un état contexte non nul.
A3 : aucune décision ne court-circuite la vérification invariant.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List


@dataclass
class CausalStep:
    name: str
    data: Dict[str, Any]
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())


@dataclass
class CausalChain:
    """Chaîne causale complète d'Obsidia."""
    steps: List[CausalStep] = field(default_factory=list)

    _EXPECTED_ORDER = (
        "contexte",
        "perception",
        "invariant_check",
        "ticket",
        "decision",
        "action",
        "bilan",
    )

    def append(self, name: str, data: Dict[str, Any]) -> None:
        self.steps.append(CausalStep(name=name, data=data))

    def validate_order(self) -> List[str]:
        present = [s.name for s in self.steps]
        errors: List[str] = []
        prev_idx = -1
        for step_name in present:
            if step_name in self._EXPECTED_ORDER:
                idx = self._EXPECTED_ORDER.index(step_name)
                if idx <= prev_idx:
                    errors.append(f"Ordre invalide : {step_name} après index {prev_idx}")
                prev_idx = idx
        return errors

    def check_a1(self) -> bool:
        """A1 : toute décision tracée a un ticket."""
        names = [s.name for s in self.steps]
        if "decision" not in names:
            return True
        return "ticket" in names

    def check_a2(self) -> bool:
        """A2 : tout ticket pointe vers un état contexte non nul."""
        ticket_step = next((s for s in self.steps if s.name == "ticket"), None)
        if ticket_step is None:
            return True
        contexte_step = next((s for s in self.steps if s.name == "contexte"), None)
        if contexte_step is None:
            return False
        return bool(contexte_step.data)

    def check_a3(self) -> bool:
        """A3 : aucune décision ne court-circuite la vérification invariant."""
        names = [s.name for s in self.steps]
        if "decision" not in names:
            return True
        return "invariant_check" in names

    def audit(self) -> Dict[str, Any]:
        return {
            "steps": [s.name for s in self.steps],
            "order_errors": self.validate_order(),
            "A1_ok": self.check_a1(),
            "A2_ok": self.check_a2(),
            "A3_ok": self.check_a3(),
            "advisory_only": True,
            "decision_authority": "KX108_ONLY",
        }

    def to_dict(self) -> Dict[str, Any]:
        return {
            "steps": [{"name": s.name, "data_keys": list(s.data.keys()), "ts": s.timestamp} for s in self.steps],
            "audit": self.audit(),
        }
