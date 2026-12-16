"""Bounded IR expressivity probes; no canonical alphabet or grammar changes."""
from __future__ import annotations

HISTORICAL_ALPHABET = (
    "VALUE", "STATE", "FLOW", "READ", "WRITE", "COND", "LOOP",
    "CALL", "RETURN", "EVENT", "TIME", "ERROR",
)


def primitive_only_projection(record: dict) -> tuple:
    """Intentionally lossy projection used to construct counterexamples."""
    return (record.get("candidate_ir_primitive"),)


def enriched_projection(record: dict) -> tuple:
    """Candidate projection retaining distinctions; not a historical IR contract."""
    return tuple(record.get(key) for key in (
        "candidate_ir_primitive", "native_op", "dtype", "shape", "argument",
        "operand_ids", "relation_kinds", "effect_contract", "provenance",
    ))


def compare_distinctions(left: dict, right: dict) -> dict:
    return {
        "primitive_only_indistinguishable": primitive_only_projection(left) == primitive_only_projection(right),
        "enriched_candidate_indistinguishable": enriched_projection(left) == enriched_projection(right),
        "conclusion": "BOUNDED_RECORD_COMPARISON_ONLY",
    }


__all__ = ["HISTORICAL_ALPHABET", "primitive_only_projection", "enriched_projection", "compare_distinctions"]
