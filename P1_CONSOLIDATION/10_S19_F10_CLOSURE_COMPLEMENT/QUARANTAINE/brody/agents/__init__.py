"""brody/agents — Agents natifs Obsidia (Obsidure, AGY).

Gouvernance : tous les agents sont non-décisionnels, advisory_only=True, KX108_ONLY.
Aucun agent ne déclenche d'ACT, ne mute le kernel, n'écrit en mémoire persistante.
"""
from __future__ import annotations

from brody.agents.obsidure_plan import (
    PRIMITIVES,
    NativePlanStep,
    NativePlan,
    compile_engineering_spec_to_native_plan,
    obsidure_self_check,
)
from brody.agents.obsidure_decomposer import (
    NativeDelta,
    NativeDecompositionError,
    decompose_deltas,
)
from brody.agents.obsidure_math_memory import (
    ObsidureMathMemoryProvider,
    get_math_memory_provider,
)
from brody.agents.obsidure_native_executor import (
    NativeExecutionError,
    NativeExecutionResult,
    execute_native_step,
    executor_self_check,
)
from brody.agents.obsidure_desired_state_bridge import (
    DesiredStateBridgeResult,
    compile_desired_state_to_native_plan,
    bridge_self_check,
)
from brody.agents.obsidure_native_engineering_consumer import (
    NativeEngineeringResult,
    consume_brody_engineering_spec,
    consumer_self_check,
)

__all__ = [
    # Plan natif
    "PRIMITIVES", "NativePlanStep", "NativePlan",
    "compile_engineering_spec_to_native_plan",
    "obsidure_self_check",
    # Décomposition de deltas
    "NativeDelta", "NativeDecompositionError", "decompose_deltas",
    # Fournisseur mémoire mathématique
    "ObsidureMathMemoryProvider", "get_math_memory_provider",
    # Executor natif
    "NativeExecutionError", "NativeExecutionResult",
    "execute_native_step", "executor_self_check",
    # Bridge desired state
    "DesiredStateBridgeResult", "compile_desired_state_to_native_plan",
    "bridge_self_check",
    # Engineering consumer
    "NativeEngineeringResult", "consume_brody_engineering_spec",
    "consumer_self_check",
]
