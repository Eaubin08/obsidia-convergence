"""brody/math/multi_agent_consensus.py — Consensus multi-agents.

Priorité de consensus :
  BLOCK si au moins un agent vote BLOCK.
  HOLD si au moins un agent vote HOLD.
  ALLOW sinon.

Source: periphery/math_core/multi_agent_consensus.py (MATH_MEMORY_INDEX CANONICAL_CANDIDATE)
Gouvernance: non-décisionnel, advisory_only=True, KX108_ONLY.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class ConsensusResult:
    consensus: str
    block_voters: list[str]
    hold_voters: list[str]
    allow_voters: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "consensus": self.consensus,
            "block_voters": self.block_voters,
            "hold_voters": self.hold_voters,
            "allow_voters": self.allow_voters,
            "advisory_only": True,
            "decision_authority": "KX108_ONLY",
        }


def multi_agent_consensus(votes: list[dict[str, str]]) -> ConsensusResult:
    block_voters = [v["agent_id"] for v in votes if v.get("vote", "").upper() == "BLOCK"]
    hold_voters = [v["agent_id"] for v in votes if v.get("vote", "").upper() == "HOLD"]
    allow_voters = [v["agent_id"] for v in votes if v.get("vote", "").upper() == "ALLOW"]

    if block_voters:
        consensus = "BLOCK"
    elif hold_voters:
        consensus = "HOLD"
    else:
        consensus = "ALLOW"

    return ConsensusResult(
        consensus=consensus,
        block_voters=block_voters,
        hold_voters=hold_voters,
        allow_voters=allow_voters,
    )
