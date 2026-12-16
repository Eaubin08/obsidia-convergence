"""Receipt-driven, non-authorizing view of native P1 build evidence."""
from __future__ import annotations

from typing import Any

from .blockers_v8 import get_v8_blockers_matrix
from .build07_adapter import inspect_build07_artifacts
from .build08_adapter import inspect_build08_status
from .build09_obsidure_adapter import inspect_build09_and_obsidure
from .build10_adapter import inspect_build10_convergence
from .build11_adapter import inspect_build11_convergence
from .qualification_center_v9 import run_full_product_loop


def get_qualification_center() -> dict[str, Any]:
    b07 = inspect_build07_artifacts()
    b08 = inspect_build08_status()
    b09 = inspect_build09_and_obsidure()
    b10 = inspect_build10_convergence()
    b11 = inspect_build11_convergence()
    blk = get_v8_blockers_matrix()
    report = b11.get("test_report", {})
    suites = []
    for label, key in (
        ("BUILD11 additions", "new_tests"),
        ("BUILD10 native checks in BUILD11 replay", "BUILD10_native"),
        ("BUILD07–09 broader regression in BUILD11 replay", "targeted_historical_regression"),
    ):
        data = report.get(key) if isinstance(report, dict) else None
        if isinstance(data, dict):
            suites.append({
                "suite": label,
                "status": data.get("status", "REPORTED_IN_BUILD11_RECEIPT"),
                "passed": data.get("passed"),
                "failed": data.get("failed"),
                "errors": data.get("errors"),
                "skipped": data.get("skipped"),
                "subtests": data.get("subtests_passed"),
                "evidence": "P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD11/TEST_REPORT.json",
                "provenance": "PUBLISHED_NATIVE_RECEIPT",
            })

    capabilities = [
        {"capability": "Administration BUILD01–06", "receipt_present": True, "native_artifacts_verified": None, "activation": "HOLD"},
        {"capability": "Gouvernance BUILD07", "receipt_present": b07.get("found", False), "native_artifacts_verified": b07.get("manifest_verified", False), "activation": "HOLD"},
        {"capability": "Intelligence BUILD08", "receipt_present": b08.get("found", False), "native_artifacts_verified": b08.get("manifest_verified", False), "activation": "HOLD"},
        {"capability": "Ingénierie Obsidure BUILD09", "receipt_present": b09.get("build09_found", False), "native_artifacts_verified": None, "activation": "HOLD"},
        {"capability": "Convergence constitutionnelle BUILD10", "receipt_present": b10.get("found", False), "native_artifacts_verified": b10.get("found", False), "activation": "HOLD"},
        {"capability": "Reproductibilité native BUILD11", "receipt_present": b11.get("found", False), "native_artifacts_verified": b11.get("manifest_verified", False), "activation": "HOLD"},
    ]
    return {
        "schema": "OBSIDIA_QUALIFICATION_CENTER_V11",
        "cumulative_summing_disabled": True,
        "production_qualified": False,
        "decision_authority": "KX108_ONLY",
        "frontend_authority": "NONE",
        "suites": suites,
        "capabilities_matrix": capabilities,
        "build11": b11,
        "builds": {"BUILD07": b07, "BUILD08": b08, "BUILD09": b09, "BUILD10": b10, "BUILD11": b11},
        "blockers_7_categories": blk.get("categories", []),
        "release": "HOLD",
        "freeze": "HOLD",
        "voie_b": "HOLD",
        "authorizing": False,
    }
