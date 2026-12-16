"""Layer 3: Codex 3 BUILD10 Convergence Probe (V9 Section 5).

Checks P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD10/ read-only.
Never fabricates substitute native constitutional matrices when absent.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

from ..config.console_config import REPO_ROOT

BUILD10_DIR = REPO_ROOT / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_PRODUCT_BUILD10"

_EXPECTED_BUILD10 = (
    "CONSTITUTION_SOURCE_MANIFEST.json",
    "CONSTITUTION_COVERAGE_MATRIX.json",
    "CONSTITUTION_ARTICLE_NATIVE_MAPPING.json",
    "LAWS_RULES_INVARIANTS_REGISTRY.json",
    "ARCHITECTURAL_JURISDICTION_MAP.json",
    "CONSTITUTIONAL_ORGANS_REGISTRY.json",
    "PRODUCT_CONSTITUTIONAL_CONVERGENCE_MATRIX.json",
    "CONSTITUTIONAL_APPLICATION_REPORT.json",
    "CONSTITUTIONAL_NON_BYPASS_REPORT.json",
    "NATIVE_PRECONDITION_CLOSURE_MATRIX.json",
    "C132_MEASUREMENT_REQUIREMENTS.json",
    "HUMAN_AUTHORITY_ACTIONS_REQUIRED.md",
    "EXTERNAL_EVIDENCE_REQUIRED.md",
    "UNIVERSAL_TRANSLATOR_DEPENDENCIES.json",
    "P1_NATIVE_CAPABILITY_REGISTRY.json",
    "P1_AGY_INTEGRATION_CONTRACT.md",
    "FINAL_RECEIPT_BUILD10.json",
)


def inspect_build10_convergence() -> dict[str, Any]:
    if not BUILD10_DIR.exists():
        return {
            "schema": "OBSIDIA_BUILD10_CONVERGENCE_V10",
            "found": False,
            "status": "NATIVE_BUILD10_NOT_DELIVERED",
            "checked_path": str(BUILD10_DIR),
            "expected_count": len(_EXPECTED_BUILD10),
            "present_count": 0,
            "missing_artifacts": list(_EXPECTED_BUILD10),
            "present_artifacts": {},
        }

    present: dict[str, Any] = {}
    missing: list[str] = []
    for name in _EXPECTED_BUILD10:
        p = BUILD10_DIR / name
        if p.exists() and p.is_file():
            present[name] = {"sha256": hashlib.sha256(p.read_bytes()).hexdigest(), "size_bytes": p.stat().st_size}
        else:
            missing.append(name)

    return {
        "schema": "OBSIDIA_BUILD10_CONVERGENCE_V10",
        "found": len(missing) == 0,
        "status": "BUILD10_VERIFIED" if not missing else "BUILD10_INCOMPLETE",
        "checked_path": str(BUILD10_DIR),
        "expected_count": len(_EXPECTED_BUILD10),
        "present_count": len(present),
        "missing_artifacts": missing,
        "present_artifacts": present,
    }
