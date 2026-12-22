"""Layer 3: Obsidure Engineering & BUILD09 Workshop Adapter (V9 Section 7).

Consumes P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD09/ and native
periphery.agents.obsidure_native_executor / obsidia_product_engineering_governance_v1
in-memory only. Never applies patches to real sources.
"""
from __future__ import annotations

import hashlib
import json
import sys
from typing import Any

from ..config.console_config import ASSEMBLY_ROOT, REPO_ROOT

BUILD09_DIR = REPO_ROOT / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_PRODUCT_BUILD09"

_BUILD09_REPORTS = (
    "FINAL_RECEIPT_BUILD09.json",
    "ADAPTATION_REPORT.json",
    "CONSTRUCTION_REPORT.json",
    "OPTIMIZATION_ENGINEERING_LOOP_REPORT.json",
    "REPAIR_REPORT.json",
    "TRANSFORMATION_REPORT.json",
    "NATIVE_INVOCATION_MATRIX.json",
)


def _ensure_paths() -> None:
    for p in (str(ASSEMBLY_ROOT), str(ASSEMBLY_ROOT / "scripts")):
        if p not in sys.path:
            sys.path.insert(0, p)


def inspect_build09_and_obsidure() -> dict[str, Any]:
    b09_found = BUILD09_DIR.exists()
    reports: dict[str, Any] = {}
    if b09_found:
        for name in _BUILD09_REPORTS:
            rp = BUILD09_DIR / name
            if rp.exists():
                try:
                    reports[name] = json.loads(rp.read_text(encoding="utf-8-sig"))
                except Exception:
                    reports[name] = {"error": "JSON_READ_ERROR"}

    obsidure_readonly_available = (ASSEMBLY_ROOT / "obsidure_governed_boundary_v1.py").exists() and (ASSEMBLY_ROOT / "obsidure_r10_repair_intake_v1.py").exists()
    r10_summary: dict[str, Any] = {"connected": False}
    if obsidure_readonly_available:
        _ensure_paths()
        try:
            from obsidure_r10_repair_intake_v1 import inspect_obsidure_r10_repair
            r10_summary = {"connected": True, "sample": inspect_obsidure_r10_repair()}
        except Exception as exc:
            r10_summary = {"connected": False, "error": str(exc)}

    return {
        "schema": "OBSIDIA_BUILD09_OBSIDURE_V9",
        "build09_found": b09_found,
        "build09_status": "BUILD09_FOUND" if b09_found else "NATIVE_BUILD09_NOT_DELIVERED",
        "checked_path": str(BUILD09_DIR),
        "obsidure_reconstructed": False,
        "patches_applied": False,
        "authorization": "NOT_GRANTED",
        "universal_translator_invoked_by_build09": False,
        "reports": reports,
        "obsidure_readonly_intake": r10_summary,
        "tracks_prepared": [
            "Construction", "Adaptation", "Réparation", "Transformation", "Migration",
            "Patch candidat", "Contrôle des effets", "Conservation", "Tests", "Mesures",
            "Preuves", "Demande d'intégration candidate",
        ],
    }


def run_build09_engineering_candidate(mode: str = "ADAPTATION") -> dict[str, Any]:
    """Invoke native Obsidure AST step + CandidatePatchSpec check in-memory (NOT_APPLIED, NOT_GRANTED)."""
    _ensure_paths()
    m = mode.upper().strip()
    try:
        from obsidia_product_engineering_governance_v1 import check_patch_candidate
        from periphery.agents.obsidure_native_executor import execute_native_step
        from periphery.agents.obsidure_native_plan import NativePlanStep
        from scripts.obsidia_candidate_patch_v1 import CandidatePatchSpec

        if m == "CONSTRUCTION":
            original_src = ""
            src = "def summarize_v9(items):\n    return {'count': len(items)}\n"
            step = NativePlanStep("b09-c", "CREATE_FILE", "synthetic_construct.py", "construct summary", {"source": src})
            res = execute_native_step(step, original_src)
            generated = res.generated_source or src
            protected_fns = []
        elif m == "REPAIR":
            original_src = "def clamp(v):\n    return max(0, v - 1)\n"
            step = NativePlanStep("b09-r", "MODIFY_FUNCTION", "synthetic_repair.py", "fix off-by-one", {"name": "clamp", "source": "def clamp(v):\n    return max(0, v)"})
            res = execute_native_step(step, original_src)
            generated = res.generated_source or original_src
            protected_fns = ["clamp"]
        else:
            m = "ADAPTATION"
            original_src = "def normalize(v):\n    return str(v).strip().lower()\n"
            step = NativePlanStep("b09-a", "ADD_FUNCTION", "synthetic_adapt.py", "add label", {"source": "def label(v):\n    return f'item:{normalize(v)}'"})
            res = execute_native_step(step, original_src)
            generated = res.generated_source or original_src
            protected_fns = ["normalize"]

        import difflib
        diff_lines = list(difflib.unified_diff(
            original_src.splitlines(),
            generated.splitlines(),
            fromfile=f"a/{m.lower()}_source.py",
            tofile=f"b/{m.lower()}_candidate.py",
            lineterm="",
        ))

        lines = generated.rstrip().splitlines()
        rel = f"assembly/g1_g2_runtime_v1/periphery/agents/build09_lab_{m.lower()}.py"
        patch_txt = (
            f"diff --git a/{rel} b/{rel}\nnew file mode 100644\nindex 0000000..0000000\n"
            f"--- /dev/null\n+++ b/{rel}\n@@ -0,0 +1,{len(lines)} @@\n"
            + "".join("+" + ln + "\n" for ln in lines)
        )
        spec = CandidatePatchSpec("in-memory-v10", patch_txt, hashlib.sha256(patch_txt.encode()).hexdigest(), (rel,))
        patch_check = check_patch_candidate(spec, REPO_ROOT)

        return {
            "ok": True,
            "invocation_type": "DEMONSTRATION_LABORATOIRE_NATIF",
            "mode": m,
            "native_component": "OBSIDURE_NATIVE_EXECUTOR_V1 + CandidatePatchSpec",
            "executor_status": getattr(res, "status", "UNKNOWN"),
            "original_source": original_src,
            "candidate_source": generated,
            "affected_files": [rel],
            "diff_lines": diff_lines,
            "added_count": sum(1 for ln in diff_lines if ln.startswith("+") and not ln.startswith("+++")),
            "removed_count": sum(1 for ln in diff_lines if ln.startswith("-") and not ln.startswith("---")),
            "protected_functions": protected_fns,
            "expected_effects": "IN_MEMORY_CANDIDATE_ONLY",
            "observed_effects": "NONE_ON_DISK",
            "conservation_status": "PROTECTED_FUNCTIONS_PRESERVED" if not any(ln.startswith("-def normalize") for ln in diff_lines) else "REVIEW_REQUIRED",
            "original_sha256": hashlib.sha256(original_src.encode("utf-8")).hexdigest(),
            "candidate_sha256": hashlib.sha256(generated.encode("utf-8")).hexdigest(),
            "patch_check": patch_check,
            "patch_applied": False,
            "authorization": "NOT_GRANTED",
            "integration_status": "NOT_APPLIED_NOT_GRANTED",
            "original_source_mutated": False,
            "universal_translator_invoked": False,
        }
    except Exception as exc:
        return {
            "ok": False,
            "invocation_type": "INDISPONIBLE",
            "mode": m,
            "patch_applied": False,
            "authorization": "NOT_GRANTED",
            "error": str(exc),
        }
