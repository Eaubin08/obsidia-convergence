"""P3-C dormant native-memory runtime boundary.

This module deliberately has no database imports, filesystem I/O, or producer
imports. It cannot activate storage. Later activation needs a separate review.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

SCHEMA_VERSION = "OBSIDIA_NATIVE_MEMORY_RUNTIME_GATE_P3C_V1"
CAPABILITIES = (
    "native_graph", "temporal_ars_ard", "swarm_graph",
    "graph_consolidation", "balance_21d_memzum",
    "tree_34d", "symbolic_interlanguage",
)


def evaluate_native_memory_runtime_gate(
    config: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Inspect a proposed configuration without touching any storage.

    Enabled mode is always denied in P3-C, even with a storage path.
    Unknown fields fail closed. No precomputed source is certified here.
    """
    if config is None:
        config = {}
    if not isinstance(config, Mapping):
        raise TypeError("P3C_CONFIG_MAPPING_REQUIRED")
    allowed = {"native_memory_runtime_enabled", "storage_path"}
    if set(config) - allowed:
        raise ValueError("P3C_UNKNOWN_CONFIG_FIELDS_HOLD")
    enabled = config.get("native_memory_runtime_enabled", False)
    if type(enabled) is not bool:
        raise ValueError("P3C_ENABLED_FLAG_MUST_BE_BOOL")
    path = config.get("storage_path")
    if path is not None and (not isinstance(path, str) or not path.strip()):
        raise ValueError("P3C_STORAGE_PATH_INVALID")
    return {
        "schema_version": SCHEMA_VERSION,
        "runtime_status": "HOLD_ACTIVATION_NOT_IMPLEMENTED" if enabled else "DISABLED",
        "storage_path_configured": bool(path),
        "storage_initialized": False,
        "producers_started": False,
        "runtime_wiring_active": False,
        "memory_write": False,
        "emits_act": False,
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
        "freeze": "HOLD",
        "prepared_capabilities": list(CAPABILITIES),
        "translation_certification": "NOT_CLAIMED",
    }
