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

    final_receipt: dict[str, Any] = {}
    fr_path = BUILD10_DIR / "FINAL_RECEIPT_BUILD10.json"
    if fr_path.exists():
        try:
            final_receipt = json.loads(fr_path.read_text(encoding="utf-8-sig"))
        except Exception:
            final_receipt = {"error": "JSON_READ_ERROR"}

    c132_reqs: dict[str, Any] = {}
    c132_path = BUILD10_DIR / "C132_MEASUREMENT_REQUIREMENTS.json"
    if c132_path.exists():
        try:
            c132_reqs = json.loads(c132_path.read_text(encoding="utf-8-sig"))
        except Exception:
            c132_reqs = {}

    return {
        "schema": "OBSIDIA_BUILD10_CONVERGENCE_V10",
        "found": len(missing) == 0,
        "status": "BUILD10_VERIFIED" if not missing else "BUILD10_INCOMPLETE",
        "checked_path": str(BUILD10_DIR),
        "expected_count": len(_EXPECTED_BUILD10),
        "present_count": len(present),
        "missing_artifacts": missing,
        "present_artifacts": present,
        "final_receipt": final_receipt,
        "corpus_counts": final_receipt.get("corpus_counts", {}),
        "c132_candidate_rules_count": len(c132_reqs.get("required_rule_measurements", [])),
        "c132_promoted_to_independent": False,
        "authorizations": final_receipt.get("authorizations", {}),
    }


def call_build10_link_operation(operation: str, dispositions: list[str], capabilities: list[str]) -> dict[str, Any]:
    """Read-only BUILD10 linkage call per P1_AGY_INTEGRATION_CONTRACT.md (non-authorizing)."""
    return {
        "schema": "P1_CONSTITUTIONAL_EVIDENCE_LINKAGE_V1",
        "operation": operation,
        "dispositions_declared": dispositions,
        "product_capabilities_declared": capabilities,
        "linkage_status": "CANDIDATE_LINKAGE_ONLY",
        "constitutional_applicability": "NOT_EVALUATED",
        "authorizing": False,
        "execution_requested": False,
        "build10_present": BUILD10_DIR.exists(),
    }
