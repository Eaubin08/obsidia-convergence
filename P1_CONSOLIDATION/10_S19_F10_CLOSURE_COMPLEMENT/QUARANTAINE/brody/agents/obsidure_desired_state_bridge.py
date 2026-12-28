"""brody/agents/obsidure_desired_state_bridge.py — Obsidure Desired State Bridge V1.

Source: periphery/agents/obsidure_desired_state_bridge.py

EngineeringSpec -> BrodyDesiredState -> read-only source observation
  -> semantic delta -> NativePlan

No repository mutation. Advisory only. KX108_ONLY.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Optional

BRIDGE_ID = "OBSIDURE_DESIRED_STATE_BRIDGE_V1"


@dataclass
class DesiredStateBridgeResult:
    status: str
    request_id: str = ""
    spec_id: str = ""
    semantic_operations: list = field(default_factory=list)
    native_plan: Optional[dict[str, Any]] = None
    missing_information: list = field(default_factory=list)
    decision_authority: str = "KX108_ONLY"
    emits_act: bool = False
    kernel_mutation: bool = False
    memory_write: bool = False
    canonical_write: bool = False
    repository_write: bool = False
    external_engine_called: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def compile_desired_state_to_native_plan(
    engineering_spec: dict[str, Any],
    *,
    repo_root: Optional[Path | str] = None,
) -> DesiredStateBridgeResult:
    """Bridge an EngineeringSpec to a NativePlan via desired-state analysis.

    Uses apps.obsidia_api.brody_desired_state_contract and planner if available.
    Preserves the desired-state verdict; coarse planning belongs to the engineering consumer.

    Args:
        engineering_spec: Spec dict with request_id, spec_id, objective, targets.
        repo_root: Optional Path to repository root for current-source reads.

    Returns:
        DesiredStateBridgeResult.
    """
    request_id = str(engineering_spec.get("request_id", "") or "")
    spec_id = str(engineering_spec.get("spec_id", "") or "")

    # Try the full desired-state pipeline if deps are available
    try:
        from apps.obsidia_api.brody_desired_state_contract import build_brody_desired_state
        from apps.obsidia_api.brody_desired_state_planner import DesiredTargetState, plan_desired_state, DesiredStatePlanningError
        from periphery.agents.obsidure_native_decomposer import compile_native_deltas_to_plan
        from periphery.agents.obsidure_native_semantic_compiler import compile_semantic_operations
        from apps.obsidia_api.brody_code_state import analyze_python_code_state
        _full_pipeline = True
    except ImportError as exc:
        return DesiredStateBridgeResult(
            status="NATIVE_PLAN_COMPILATION_BLOCKED",
            request_id=request_id,
            spec_id=spec_id,
            missing_information=[f"NATIVE_PLAN_COMPILATION_ERROR:{type(exc).__name__}:{exc}"],
        )

    if _full_pipeline:
        try:
            return _compile_full_pipeline(
                engineering_spec, request_id, spec_id, repo_root,
                build_brody_desired_state=build_brody_desired_state,
                DesiredTargetState=DesiredTargetState,
                plan_desired_state=plan_desired_state,
                compile_native_deltas_to_plan=compile_native_deltas_to_plan,
                compile_semantic_operations=compile_semantic_operations,
                analyze_python_code_state=analyze_python_code_state,
            )
        except DesiredStatePlanningError as exc:
            return DesiredStateBridgeResult(
                status="NATIVE_PLAN_COMPILATION_BLOCKED",
                request_id=request_id,
                spec_id=spec_id,
                missing_information=[f"NATIVE_PLAN_COMPILATION_ERROR:{type(exc).__name__}:{exc}"],
            )


def _compile_full_pipeline(
    engineering_spec: dict[str, Any],
    request_id: str,
    spec_id: str,
    repo_root: Optional[Any],
    *,
    build_brody_desired_state: Any,
    DesiredTargetState: Any,
    plan_desired_state: Any,
    compile_native_deltas_to_plan: Any,
    compile_semantic_operations: Any,
    analyze_python_code_state: Any,
) -> DesiredStateBridgeResult:
    """Full pipeline: desired-state -> semantic delta -> native plan."""
    desired_bundle = build_brody_desired_state(engineering_spec)
    if desired_bundle.status != "DESIRED_STATE_READY":
        return DesiredStateBridgeResult(
            status=desired_bundle.status,
            request_id=request_id,
            spec_id=spec_id,
            missing_information=list(desired_bundle.missing_information),
        )

    root = Path(repo_root) if repo_root is not None else None
    operations = []

    for desired_target in desired_bundle.targets:
        path = str(desired_target["path"]).replace("\\", "/")
        # Find target descriptor in spec
        descriptor = next(
            (t for t in (engineering_spec.get("targets") or [])
             if isinstance(t, dict) and str(t.get("path", "")).replace("\\", "/") == path),
            None,
        )
        if descriptor is None:
            return DesiredStateBridgeResult(
                status="INVALID_DESIRED_STATE",
                request_id=request_id,
                spec_id=spec_id,
                missing_information=[f"ENGINEERING_TARGET_NOT_FOUND:{path}"],
            )

        source: Optional[str] = None
        if descriptor.get("source_present", False):
            if root is None:
                return DesiredStateBridgeResult(
                    status="CURRENT_STATE_UNAVAILABLE",
                    request_id=request_id,
                    spec_id=spec_id,
                    missing_information=[f"REPO_ROOT_REQUIRED:{path}"],
                )
            absolute = root / Path(path)
            if not absolute.is_file():
                return DesiredStateBridgeResult(
                    status="CURRENT_STATE_UNAVAILABLE",
                    request_id=request_id,
                    spec_id=spec_id,
                    missing_information=[f"CURRENT_SOURCE_MISSING:{path}"],
                )
            try:
                source = absolute.read_text(encoding="utf-8")
            except Exception as exc:
                return DesiredStateBridgeResult(
                    status="CURRENT_STATE_UNAVAILABLE",
                    request_id=request_id,
                    spec_id=spec_id,
                    missing_information=[f"CURRENT_SOURCE_READ_FAILED:{path}:{type(exc).__name__}"],
                )

        current = analyze_python_code_state(path, source)
        if not current.parse_ok:
            return DesiredStateBridgeResult(
                status="CURRENT_STATE_INVALID",
                request_id=request_id,
                spec_id=spec_id,
                missing_information=[f"CURRENT_SOURCE_SYNTAX_ERROR:{path}:{current.syntax_error}"],
            )

        desired = DesiredTargetState(
            path=path,
            module_docstring=str(desired_target.get("module_docstring", "") or ""),
            imports=list(desired_target.get("imports", []) or []),
            classes=list(desired_target.get("classes", []) or []),
            functions=list(desired_target.get("functions", []) or []),
        )
        operations.extend(plan_desired_state(current, desired))

    if not operations:
        return DesiredStateBridgeResult(
            status="NO_CHANGE_REQUIRED",
            request_id=request_id,
            spec_id=spec_id,
        )

    try:
        deltas = compile_semantic_operations(operations)
        native_plan = compile_native_deltas_to_plan(
            request_id=request_id,
            spec_id=spec_id,
            objective=str(engineering_spec.get("objective", "") or ""),
            deltas=deltas,
            acceptance_criteria=list(engineering_spec.get("acceptance_criteria", []) or []),
        )
    except Exception as exc:
        return DesiredStateBridgeResult(
            status="NATIVE_PLAN_COMPILATION_BLOCKED",
            request_id=request_id,
            spec_id=spec_id,
            semantic_operations=[asdict(op) for op in operations],
            missing_information=[f"NATIVE_PLAN_COMPILATION_ERROR:{type(exc).__name__}:{exc}"],
        )

    return DesiredStateBridgeResult(
        status="NATIVE_PLAN_READY",
        request_id=request_id,
        spec_id=spec_id,
        semantic_operations=[asdict(op) for op in operations],
        native_plan=native_plan.to_dict(),
    )


def bridge_self_check() -> dict[str, Any]:
    return {
        "bridge_id": BRIDGE_ID,
        "role": "DESIRED_STATE_TO_NATIVE_PLAN",
        "repository_write": False,
        "decision_authority": "KX108_ONLY",
        "emits_act": False,
        "kernel_mutation": False,
        "memory_write": False,
        "canonical_write": False,
        "external_engine_called": False,
    }
