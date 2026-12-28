"""brody/math/ist.py — IST : Intention-State Transformer.

Source historique : periphery/math_core/ist.py
  MATH_MEMORY_INDEX[IST_Detecteur_Intention] — CANONICAL_CANDIDATE

IST(x) = softmax(W·encode(x) + b)
Familles : QUERY / MODIFY / PROBE / CONTROL / REPORT / UNKNOWN

IST-P1 : confidence ∈ [0, 1]
IST-P2 : jamais vide
IST-P3 : MODIFY nécessite DecisionTicket valide en aval
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List


class IntentFamily(str, Enum):
    QUERY   = "QUERY"
    MODIFY  = "MODIFY"
    PROBE   = "PROBE"
    CONTROL = "CONTROL"
    REPORT  = "REPORT"
    UNKNOWN = "UNKNOWN"


_INTENT_KEYWORDS: Dict[IntentFamily, List[str]] = {
    IntentFamily.QUERY:   ["que", "quel", "quell", "comment", "pourquoi", "what", "how", "why", "?"],
    IntentFamily.MODIFY:  ["modifi", "change", "patche", "édite", "update", "create", "add", "supprimer", "ajoute"],
    IntentFamily.PROBE:   ["vérifie", "check", "audit", "inspect", "diagnos", "scan", "analyse"],
    IntentFamily.CONTROL: ["bloque", "autorise", "valide", "refuse", "block", "allow", "déni"],
    IntentFamily.REPORT:  ["rapport", "résumé", "bilan", "synthèse", "report", "summary", "liste"],
}


def _score(text: str, keywords: List[str]) -> float:
    t = text.lower()
    hits = sum(1 for kw in keywords if kw in t)
    return hits / max(1, len(keywords))


def _softmax(scores: Dict[IntentFamily, float]) -> Dict[IntentFamily, float]:
    vals = list(scores.values())
    exps = [math.exp(v) for v in vals]
    total = sum(exps)
    keys = list(scores.keys())
    return {k: exps[i] / total for i, k in enumerate(keys)}


@dataclass
class IntentionToken:
    """I_t — token d'intention. IST-P1 : confidence ∈ [0, 1]. IST-P2 : jamais vide."""
    family: IntentFamily
    confidence: float
    raw_scores: Dict[str, float]

    def requires_ticket(self) -> bool:
        """IST-P3 : MODIFY nécessite DecisionTicket valide."""
        return self.family == IntentFamily.MODIFY

    def to_dict(self) -> Dict[str, Any]:
        return {
            "family": self.family.value,
            "confidence": self.confidence,
            "requires_ticket": self.requires_ticket(),
            "raw_scores": self.raw_scores,
            "advisory_only": True,
            "decision_authority": "KX108_ONLY",
        }


def classify_intent(text: str) -> IntentionToken:
    """IST(x) = softmax(W·encode(x) + b) — approx. règle-based.
    IST-P1: confidence ∈ [0,1]. IST-P2: jamais vide.
    """
    raw: Dict[IntentFamily, float] = {
        family: _score(text, keywords)
        for family, keywords in _INTENT_KEYWORDS.items()
    }
    raw[IntentFamily.UNKNOWN] = 0.01
    probs = _softmax(raw)
    best = max(probs, key=lambda k: probs[k])
    return IntentionToken(
        family=best,
        confidence=round(probs[best], 4),
        raw_scores={k.value: round(v, 4) for k, v in probs.items()},
    )
