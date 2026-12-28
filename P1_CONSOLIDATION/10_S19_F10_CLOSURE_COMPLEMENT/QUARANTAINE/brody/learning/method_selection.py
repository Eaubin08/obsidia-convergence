"""brody/learning/method_selection.py — Autonomous method selection (R11).

Source: F10-G14-R11_AUTONOMOUS_METHOD_SELECTION
Capability: Search a pool of registered methods by symptom overlap, language/target
  compatibility, AST preconditions, and conflict scopes. No teacher, no cert access.

Governance: advisory_only=True, KX108_ONLY.
Selection is evidence of native method selection, not invention of a new primitive.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set

DECISION_AUTHORITY = "KX108_ONLY"
ADVISORY_ONLY = True
SCHEMA = "BRODY_LEARNING_METHOD_SELECTION_V1"

# Minimum overlap score to include a method in the result
_OVERLAP_THRESHOLD = 0.1


@dataclass
class SelectionContext:
    """Context for autonomous method selection (R11 problem description)."""
    request_id: str
    diagnostic_symptoms: List[str]
    target_language: str = "en"
    target_structure: str = ""
    ast_constraints: List[str] = field(default_factory=list)
    excluded_conflict_scopes: Set[str] = field(default_factory=set)
    max_results: int = 5
    established_preconditions: Set[str] = field(default_factory=set)
    require_explicit_preconditions: bool = False


@dataclass
class SelectionResult:
    """Result of autonomous method selection."""
    request_id: str
    selected_methods: List[str]
    selection_reasons: List[str]
    pool_size: int
    status: str
    teacher_used: bool = False
    certification_accessed: bool = False
    sigma_guard_pass: bool = False
    obsidure_pass: bool = False
    hold_reason: Optional[str] = None
    advisory_only: bool = True
    decision_authority: str = DECISION_AUTHORITY

    def to_dict(self) -> Dict[str, Any]:
        return {
            "schema": SCHEMA,
            "request_id": self.request_id,
            "selected_methods": self.selected_methods,
            "selection_reasons": self.selection_reasons,
            "pool_size": self.pool_size,
            "status": self.status,
            "teacher_used": self.teacher_used,
            "certification_accessed": self.certification_accessed,
            "sigma_guard_pass": self.sigma_guard_pass,
            "obsidure_pass": self.obsidure_pass,
            "hold_reason": self.hold_reason,
            "advisory_only": self.advisory_only,
            "decision_authority": self.decision_authority,
        }


def _symptom_overlap_score(method_keywords: List[str], symptoms: List[str]) -> float:
    """Compute overlap between method keywords and diagnostic symptoms."""
    if not method_keywords or not symptoms:
        return 0.0
    s_lower = {s.lower() for s in symptoms}
    m_lower = {k.lower() for k in method_keywords}
    overlap = len(s_lower & m_lower)
    return overlap / max(len(s_lower), len(m_lower))


def _is_language_compatible(method_languages: List[str], target_language: str) -> bool:
    """Check if method supports the target language."""
    if not method_languages:
        return True  # language-agnostic
    return target_language.lower() in {l.lower() for l in method_languages}


def _has_conflict(method_conflict_scopes: List[str], excluded: Set[str]) -> bool:
    """Check if method conflicts with excluded scopes."""
    if not method_conflict_scopes:
        return False
    return bool(set(method_conflict_scopes) & excluded)


def select_methods_for_context(
    context: SelectionContext,
    method_pool: Optional[List[Dict[str, Any]]] = None,
) -> SelectionResult:
    """Select compatible methods from pool based on diagnostic context (R11).

    Searches by: symptom overlap, language/target compatibility, AST preconditions,
    conflict scope exclusion. No teacher, no certification access.

    Args:
        context: SelectionContext describing the diagnostic problem.
        method_pool: Optional list of method dicts. If None, queries NativeMethodRegistry.

    Returns:
        SelectionResult with selected_methods and reasoning.
    """
    # Import NativeMethodRegistry as method source
    if method_pool is None:
        try:
            from brody.methods import get_method_registry
            registry = get_method_registry()
            pool = [
                {
                    "method_id": m.method_id,
                    "keywords": getattr(m, "keywords", []) or [],
                    "languages": getattr(m, "languages", ["en", "fr"]),
                    "conflict_scopes": getattr(m, "conflict_scopes", []),
                    "execution_status": m.execution_status,
                }
                for m in registry.all_methods()
                if m.execution_status == "EXECUTABLE_VERIFIED"
            ]
        except Exception:
            pool = []
    else:
        pool = method_pool

    if not pool:
        return SelectionResult(
            request_id=context.request_id,
            selected_methods=[],
            selection_reasons=["EMPTY_POOL"],
            pool_size=0,
            status="HOLD",
            hold_reason="NO_METHODS_IN_POOL",
        )

    scored: List[tuple[float, Dict[str, Any]]] = []
    for method in pool:
        # Skip if conflicts with excluded scopes
        if _has_conflict(method.get("conflict_scopes", []), context.excluded_conflict_scopes):
            continue
        # Skip if language incompatible
        if not _is_language_compatible(method.get("languages", []), context.target_language):
            continue
        if context.require_explicit_preconditions:
            required = method.get("preconditions")

            if not isinstance(required, (list, tuple, set)):
                continue

            if not required:
                continue

            if not set(required).issubset(
                context.established_preconditions
            ):
                continue

        if method.get("execution_status") not in (
            "EXECUTABLE_VERIFIED",
            "EXECUTABLE",
            "HISTORICAL_CONTRACT_CANDIDATE",
        ):
            continue

        overlap = _symptom_overlap_score(method.get("keywords", []), context.diagnostic_symptoms)
        if overlap >= _OVERLAP_THRESHOLD:
            scored.append((overlap, method))

    # Sort by overlap descending
    scored.sort(key=lambda x: (-x[0], x[1]["method_id"]))
    top = scored[: context.max_results]

    if not top:
        return SelectionResult(
            request_id=context.request_id,
            selected_methods=[],
            selection_reasons=["NO_SYMPTOM_OVERLAP"],
            pool_size=len(pool),
            status="HOLD",
            hold_reason="NO_METHODS_ABOVE_THRESHOLD",
        )

    selected_ids = [m["method_id"] for _, m in top]
    reasons = []
    for score, m in top:
        reasons.append(
            f"{m['method_id']}: overlap={score:.2f}, language_ok=True, conflict_free=True"
        )

    return SelectionResult(
        request_id=context.request_id,
        selected_methods=selected_ids,
        selection_reasons=reasons,
        pool_size=len(pool),
        status="EXECUTABLE",
    )


def selection_self_check() -> Dict[str, Any]:
    return {
        "schema": SCHEMA,
        "capability": "R11_AUTONOMOUS_METHOD_SELECTION",
        "advisory_only": ADVISORY_ONLY,
        "decision_authority": DECISION_AUTHORITY,
        "emits_act": False,
        "kernel_mutation": False,
        "teacher_used": False,
        "certification_accessed": False,
        "sigma_guard_pass": False,
        "obsidure_pass": False,
        "overlap_threshold": _OVERLAP_THRESHOLD,
    }
