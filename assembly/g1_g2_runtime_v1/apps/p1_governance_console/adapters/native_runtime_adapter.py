"""Layer 3: Read-only adapter to native Obsidia G1/G2 Governance Runtime."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from ..config.console_config import ASSEMBLY_ROOT


def _ensure_assembly_path() -> None:
    root_str = str(ASSEMBLY_ROOT)
    if root_str not in sys.path:
        sys.path.insert(0, root_str)


def get_runtime_status() -> dict[str, Any]:
    """Query native ObsidiaGovernanceRuntime.capabilities() read-only."""
    _ensure_assembly_path()
    try:
        from obsidia_governance_runtime_v1 import get_runtime
        rt = get_runtime()
        caps = rt.capabilities()
        return {
            "connected": True,
            "provenance_class": "REAL_NATIVE",
            "capabilities": caps,
        }
    except Exception as exc:
        return {
            "connected": False,
            "provenance_class": "NOT_CONNECTED",
            "error": str(exc),
            "capabilities": {
                "decision_authority": "KX108_ONLY",
                "target_mutated": False,
                "status": "RUNTIME_UNAVAILABLE",
            },
        }


def get_sigma_descriptor() -> dict[str, Any]:
    """Inspect native Sigma registry descriptor read-only."""
    _ensure_assembly_path()
    try:
        from sigma_registry_descriptor_v1 import inspect_sigma_registry_descriptor
        data = inspect_sigma_registry_descriptor()
        return {"connected": True, "provenance_class": "REAL_NATIVE", "descriptor": data}
    except Exception as exc:
        return {"connected": False, "provenance_class": "NOT_CONNECTED", "error": str(exc)}


def compute_merkle_readonly(digests: list[str]) -> dict[str, Any]:
    """Compute Merkle root using native proofs/audit_merkle_readonly_4a1.py."""
    _ensure_assembly_path()
    try:
        from obsidia_governance_runtime_v1 import get_runtime
        rt = get_runtime()
        res = rt.compute_proof_root(digests)
        return {"connected": True, "provenance_class": "REAL_NATIVE", "result": res}
    except Exception as exc:
        return {"connected": False, "provenance_class": "NOT_CONNECTED", "error": str(exc)}


def evaluate_governed_execute_attempt(operation: str) -> dict[str, Any]:
    """Delegate execute attempt to native CLI/runtime. Always preserves KX108_ONLY & HOLD."""
    _ensure_assembly_path()
    try:
        from obsidia_governance_cli_v1 import dispatch_command
        res = dispatch_command("execute", operation=operation)
        return {"connected": True, "provenance_class": "REAL_NATIVE", "verdict": res}
    except Exception as exc:
        return {
            "connected": False,
            "provenance_class": "NOT_CONNECTED",
            "verdict": {
                "status": "HOLD",
                "reason": f"NATIVE_RUNTIME_UNAVAILABLE: {exc}",
                "decision_authority": "KX108_ONLY",
                "execution_authorized": False,
                "target_mutated": False,
                "release_authorized": False,
            },
        }
