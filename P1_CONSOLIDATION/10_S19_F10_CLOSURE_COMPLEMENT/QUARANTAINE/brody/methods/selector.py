"""brody/methods/selector.py — Sélecteur et exécuteur de méthodes natives.

Prend un contexte (texte + intent + familles demandées) et retourne :
  - Les méthodes pertinentes avec leurs scores
  - Les résultats d'exécution des méthodes EXECUTABLE_VERIFIED

RULE : non-décisionnel, advisory_only=True, KX108_ONLY.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict, is_dataclass
from typing import Any, Dict, List, Optional, Sequence

from brody.methods.registry import (
    MethodFamily,
    NativeMethod,
    NativeMethodRegistry,
    get_method_registry,
    select_methods_for_context,
)


@dataclass
class MethodSelectionContext:
    query: str
    intent: str = "QUERY"
    requested_families: List[str] = field(default_factory=list)
    dominant_tree_ids: List[int] = field(default_factory=list)
    keywords: List[str] = field(default_factory=list)
    max_methods: int = 6
    method_inputs: Dict[str, Any] = field(default_factory=dict)

    def effective_keywords(self) -> List[str]:
        """Extrait les mots-clés du contexte pour la sélection."""
        q_words = [w.lower() for w in self.query.split() if len(w) > 3]
        return sorted(set(q_words + self.keywords))


def _serialize_native_result(value: Any) -> Any:
    """Preserve native structured results for downstream consumers."""

    from enum import Enum
    from collections.abc import Mapping
    import math

    if isinstance(value, Enum):
        return _serialize_native_result(value.value)

    if value is None or isinstance(value, (str, bool, int)):
        return value

    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("NON_FINITE_NATIVE_RESULT")
        return value

    if hasattr(value, "to_dict"):
        return _serialize_native_result(value.to_dict())

    if is_dataclass(value) and not isinstance(value, type):
        return _serialize_native_result(asdict(value))

    if isinstance(value, Mapping):
        if not all(isinstance(k, (str, int)) for k in value):
            raise TypeError("UNSUPPORTED_NATIVE_MAPPING_KEY")

        return {
            k: _serialize_native_result(v)
            for k, v in value.items()
        }

    if isinstance(value, (tuple, list)):
        return [
            _serialize_native_result(v)
            for v in value
        ]

    raise TypeError(
        "UNSUPPORTED_NATIVE_RESULT_TYPE:"
        + type(value).__name__
    )


@dataclass
class MethodExecutionResult:
    method_id: str
    family: str
    execution_status: str
    executed: bool
    result: Any
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        result_repr = None
        serialization_error = None

        if self.result is not None:
            try:
                result_repr = _serialize_native_result(self.result)
            except Exception as exc:
                serialization_error = (
                    f"{type(exc).__name__}:{exc}"
                )

        return {
            "method_id": self.method_id,
            "family": self.family,
            "execution_status": self.execution_status,
            "executed": self.executed,
            "result": result_repr,
            "error": self.error,
            "serialization_error": serialization_error,
        }


def select_and_execute(
    context: MethodSelectionContext,
    *,
    registry: Optional[NativeMethodRegistry] = None,
    execute_verified: bool = True,
    eligible_method_ids: Optional[set[str]] = None,
) -> Dict[str, Any]:
    """Sélectionne et éventuellement exécute les méthodes natives pour un contexte.

    Returns dict with:
      - selected_methods: list of method metadata
      - execution_results: list of MethodExecutionResult
      - advisory_only: True
      - decision_authority: KX108_ONLY
    """
    reg = registry or get_method_registry()
    kws = context.effective_keywords()

    # Family filter
    requested = set(context.requested_families) if context.requested_families else None

    # Default path unchanged. Reorientation filters before truncation, so an
    # already attempted method cannot hide a valid untried typed candidate.
    if eligible_method_ids is not None and (not isinstance(eligible_method_ids, set)
            or not all(isinstance(mid, str) for mid in eligible_method_ids)):
        raise ValueError("ELIGIBLE_METHOD_IDS_INVALID")
    all_selected = select_methods_for_context(kws, registry=reg,
        max_results=context.max_methods * 2 if eligible_method_ids is None else len(reg.all_methods()))
    if eligible_method_ids is not None:
        all_selected = [m for m in all_selected if m.method_id in eligible_method_ids]
    if requested:
        family_filtered = [m for m in all_selected if m.family.value in requested]
        if family_filtered:
            all_selected = family_filtered
        else:
            # Keyword match found nothing in the requested families — fall back to by_family
            family_fallback: List[NativeMethod] = []
            for fam_name in sorted(requested):
                try:
                    family_fallback.extend(reg.by_family(MethodFamily(fam_name)))
                except (ValueError, KeyError):
                    pass
            all_selected = family_fallback if eligible_method_ids is None else [
                m for m in family_fallback if m.method_id in eligible_method_ids]
            # else: keep whatever keyword-match produced (may be empty)

    if eligible_method_ids is not None and requested:
        all_selected = [m for m in all_selected if m.family.value in requested]
    selected = all_selected[:context.max_methods]

    # Native methods receive real typed inputs from their producers.
    execution_results: List[MethodExecutionResult] = []

    for method in selected:
        mid = method.method_id
        family = method.family.value

        if not execute_verified:
            continue

        if (
            method.execution_status != "EXECUTABLE_VERIFIED"
            or method.callable_fn is None
        ):
            execution_results.append(MethodExecutionResult(
                method_id=mid,
                family=family,
                execution_status="HOLD_METHOD_NOT_EXECUTABLE",
                executed=False,
                result=None,
                error="METHOD_NOT_VERIFIED",
            ))
            continue

        if (
            method.advisory_only is not True
            or method.decision_authority != "KX108_ONLY"
        ):
            execution_results.append(MethodExecutionResult(
                method_id=mid,
                family=family,
                execution_status="HOLD_AUTHORITY_BOUNDARY",
                executed=False,
                result=None,
                error="METHOD_AUTHORITY_INVALID",
            ))
            continue

        packet = context.method_inputs.get(mid)

        if packet is None:
            execution_results.append(MethodExecutionResult(
                method_id=mid,
                family=family,
                execution_status="HOLD_INPUT_REQUIRED",
                executed=False,
                result=None,
                error="NATIVE_TYPED_INPUT_NOT_AVAILABLE",
            ))
            continue

        if not isinstance(packet, dict):
            execution_results.append(MethodExecutionResult(
                method_id=mid,
                family=family,
                execution_status="HOLD_INVALID_INPUT",
                executed=False,
                result=None,
                error="METHOD_INPUT_PACKET_INVALID",
            ))
            continue

        if packet.get("preconditions_satisfied") is not True:
            execution_results.append(MethodExecutionResult(
                method_id=mid,
                family=family,
                execution_status="HOLD_PRECONDITIONS",
                executed=False,
                result=None,
                error="NATIVE_PRECONDITIONS_NOT_ESTABLISHED",
            ))
            continue

        if not packet.get("provenance"):
            execution_results.append(MethodExecutionResult(
                method_id=mid,
                family=family,
                execution_status="HOLD_PROVENANCE",
                executed=False,
                result=None,
                error="INPUT_PROVENANCE_REQUIRED",
            ))
            continue

        try:
            import inspect

            args = packet.get("args", ())
            kwargs = packet.get("kwargs", {})

            if not isinstance(args, (tuple, list)):
                raise TypeError("ARGS_MUST_BE_SEQUENCE")

            if not isinstance(kwargs, dict):
                raise TypeError("KWARGS_MUST_BE_MAPPING")

            inspect.signature(method.callable_fn).bind(
                *args, **kwargs
            )

            result = method.callable_fn(*args, **kwargs)

            execution_results.append(MethodExecutionResult(
                method_id=mid,
                family=family,
                execution_status="EXECUTED_ADVISORY",
                executed=True,
                result=result,
            ))

        except Exception as exc:
            execution_results.append(MethodExecutionResult(
                method_id=mid,
                family=family,
                execution_status="EXECUTION_ERROR",
                executed=False,
                result=None,
                error=f"{type(exc).__name__}:{exc}",
            ))

    return {
        "schema": "BRODY_METHOD_SELECTION_V1",
        "query": context.query,
        "intent": context.intent,
        "keywords_used": kws[:10],
        "selected_count": len(selected),
        "selected_methods": [m.to_dict() for m in selected],
        "execution_results": [r.to_dict() for r in execution_results],
        "executed_count": sum(1 for r in execution_results if r.executed),
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
    }
