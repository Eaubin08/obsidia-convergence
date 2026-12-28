"""brody/math/governance_partition.py — Partition de gouvernance X_B/X_H/X_A.

P_partition(x) = BLOCK si x ∈ X_B, HOLD si x ∈ X_H, ALLOW si x ∈ X_A.

Source: periphery/math_core/governance_partition.py (MATH_MEMORY_INDEX CANONICAL_CANDIDATE)
Gouvernance: non-décisionnel, advisory_only=True, KX108_ONLY.
"""
from __future__ import annotations

from brody.math.lyapunov import LyapunovResult


def partition_to_gate(lyapunov: LyapunovResult) -> str:
    if lyapunov.partition == "X_B":
        return "BLOCK"
    if lyapunov.partition == "X_H":
        return "HOLD"
    if lyapunov.partition == "X_A":
        return "ALLOW"
    return "HOLD"


def is_admissible(lyapunov: LyapunovResult) -> bool:
    return lyapunov.partition == "X_A" and lyapunov.is_stable
