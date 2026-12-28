"""brody/memory/fractal.py — Mémoire fractale hiérarchique et validation des liens structurés.

Issu des spécifications historiques d'Obsidia (FRACTAL_INFERENCE.md, Pépite P2) :
  - Règle fondamentale : "Keep a stable global map. Zoom only into the active layer. Never flatten the project."
  - Rejet catégorique de "everything is connected" : chaque lien DOIT obligatoirement comporter 7 attributs.
  - Oubli actif (Pépite P3) : élagage des liens obsolètes ou non confirmés sans preuve.

Gouvernance : non-décisionnel, KX108_ONLY.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Optional, Sequence

ALLOWED_LINK_TYPES = frozenset({
    "DIRECT",
    "INDIRECT",
    "HYPOTHETICAL",
    "CONFLICT",
    "TEMPORAL",
    "HIERARCHICAL",
    "ANALOGICAL",
})

ALLOWED_STRENGTHS = frozenset({"STRONG", "MEDIUM", "WEAK", "UNCERTAIN"})
ALLOWED_DIRECTIONS = frozenset({"->", "<->", "→", "↔"})


@dataclass(frozen=True)
class StructuredFractalLink:
    """Lien relationnel fractal à 7 attributs obligatoires."""

    source: str
    target: str
    link_type: str
    strength: str
    direction: str
    evidence: str
    governance: str = "KX108_ONLY"

    def __post_init__(self) -> None:
        if not self.source.strip():
            raise ValueError("FRACTAL_LINK_MISSING_SOURCE")
        if not self.target.strip():
            raise ValueError("FRACTAL_LINK_MISSING_TARGET")
        if self.link_type not in ALLOWED_LINK_TYPES:
            raise ValueError(f"FRACTAL_LINK_INVALID_TYPE: {self.link_type}")
        if self.strength not in ALLOWED_STRENGTHS:
            raise ValueError(f"FRACTAL_LINK_INVALID_STRENGTH: {self.strength}")
        if self.direction not in ALLOWED_DIRECTIONS:
            raise ValueError(f"FRACTAL_LINK_INVALID_DIRECTION: {self.direction}")
        if not self.evidence.strip() or self.evidence.lower() in ("none", "null", "false", ""):
            raise ValueError("FRACTAL_LINK_REJECTED_NO_EVIDENCE")

    def to_dict(self) -> dict[str, str]:
        return {
            "source": self.source,
            "target": self.target,
            "type": self.link_type,
            "strength": self.strength,
            "direction": self.direction,
            "evidence": self.evidence,
            "governance": self.governance,
        }


def validate_and_filter_fractal_links(
    candidate_links: Sequence[Mapping[str, Any]],
    *,
    require_verified_evidence: bool = True,
) -> tuple[list[StructuredFractalLink], list[dict[str, Any]]]:
    """Valide les liens fractals candidats et applique l'oubli actif (élagage des liens non prouvés).

    Retourne:
      (liens_validés, rejets_oubli_actif)
    """
    valid_links: list[StructuredFractalLink] = []
    pruned_links: list[dict[str, Any]] = []

    for idx, raw in enumerate(candidate_links):
        if not isinstance(raw, Mapping):
            pruned_links.append({"index": idx, "reason": "NOT_A_MAPPING"})
            continue

        source = str(raw.get("source") or "").strip()
        target = str(raw.get("target") or "").strip()
        l_type = str(raw.get("type") or raw.get("link_type") or "").strip().upper()
        strength = str(raw.get("strength") or "").strip().upper()
        direction = str(raw.get("direction") or "->").strip()
        evidence = str(raw.get("evidence") or "").strip()
        gov = str(raw.get("governance") or "KX108_ONLY").strip()

        try:
            link = StructuredFractalLink(
                source=source,
                target=target,
                link_type=l_type,
                strength=strength,
                direction=direction,
                evidence=evidence,
                governance=gov,
            )
            valid_links.append(link)
        except ValueError as err:
            pruned_links.append({
                "index": idx,
                "source": source,
                "target": target,
                "reason": str(err),
            })

    return valid_links, pruned_links
