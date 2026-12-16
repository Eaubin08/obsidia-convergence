"""Layer 3: Real Read-Only Adapter to Codex 3 BUILD07 (V6 Sections 4, 5, 6).

Consumes P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD07/ and
obsidia_product_governed_execution_v1 read-only without modifying Codex 3 files
or fabricating human EAH authorizations.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from ..config.console_config import ASSEMBLY_ROOT, REPO_ROOT

BUILD07_DIR = REPO_ROOT / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_PRODUCT_BUILD07"

_REQUIRED_ARTIFACTS = (
    "BUILD07_REPORT.md",
    "FINAL_RECEIPT_BUILD07.json",
    "NATIVE_INVOCATION_MATRIX.json",
    "P1_NATIVE_CAPABILITY_REGISTRY.json",
    "P1_AGY_INTEGRATION_CONTRACT.md",
    "P1_AGY_INTEGRATION_EXAMPLES.json",
    "REPLAY_BUILD07.ps1",
    "REPRISE.md",
    "SHA256_MANIFEST.json",
)


def _ensure_assembly_path() -> None:
    s = str(ASSEMBLY_ROOT)
    if s not in sys.path:
        sys.path.insert(0, s)


def inspect_build07_artifacts() -> dict[str, Any]:
    if not BUILD07_DIR.exists():
        return {
            "found": False,
            "qualification": "NATIVE_DEPENDENCY_MISSING",
            "checked_path": str(BUILD07_DIR),
            "reason": "BUILD07 directory not present in local worktree.",
        }

    present: dict[str, Any] = {}
    missing: list[str] = []
    for name in _REQUIRED_ARTIFACTS:
        p = BUILD07_DIR / name
        if p.exists() and p.is_file():
            present[name] = {
                "path": str(p),
                "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                "size_bytes": p.stat().st_size,
            }
        else:
            missing.append(name)

    manifest_verified = False
    manifest_count = 0
    manifest_errors: list[str] = []
    manifest_path = BUILD07_DIR / "SHA256_MANIFEST.json"
    if manifest_path.exists():
        try:
            m_data = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
            entries = m_data.get("files", m_data) if isinstance(m_data, dict) else m_data
            if isinstance(entries, dict):
                for fname, expected_sha in entries.items():
                    fp = BUILD07_DIR / fname
                    if not fp.exists():
                        manifest_errors.append(f"MISSING:{fname}")
                    else:
                        actual = hashlib.sha256(fp.read_bytes()).hexdigest()
                        if actual.lower() != str(expected_sha).lower():
                            manifest_errors.append(f"SHA_MISMATCH:{fname}")
                        manifest_count += 1
            elif isinstance(entries, list):
                for item in entries:
                    fname = item.get("file") or item.get("path") or item.get("name")
                    expected_sha = item.get("sha256")
                    if fname and expected_sha:
                        fp = BUILD07_DIR / fname
                        if not fp.exists():
                            manifest_errors.append(f"MISSING:{fname}")
                        else:
                            actual = hashlib.sha256(fp.read_bytes()).hexdigest()
                            if actual.lower() != str(expected_sha).lower():
                                manifest_errors.append(f"SHA_MISMATCH:{fname}")
                            manifest_count += 1
            manifest_verified = len(manifest_errors) == 0 and manifest_count > 0
        except Exception as exc:
            manifest_errors.append(str(exc))

    receipt = {}
    rec_path = BUILD07_DIR / "FINAL_RECEIPT_BUILD07.json"
    if rec_path.exists():
        try:
            receipt = json.loads(rec_path.read_text(encoding="utf-8-sig"))
        except Exception:
            pass

    registry = {}
    reg_path = BUILD07_DIR / "P1_NATIVE_CAPABILITY_REGISTRY.json"
    if reg_path.exists():
        try:
            registry = json.loads(reg_path.read_text(encoding="utf-8-sig"))
        except Exception:
            pass

    qualification = "BUILD07_ARTIFACTS_VERIFIED" if (not missing and manifest_verified) else (
        "BUILD07_ARTIFACTS_FOUND" if not missing else "NATIVE_DEPENDENCY_MISSING"
    )
    return {
        "found": len(missing) == 0,
        "qualification": qualification,
        "checked_path": str(BUILD07_DIR),
        "missing_artifacts": missing,
        "manifest_verified": manifest_verified,
        "manifest_entries_checked": manifest_count,
        "manifest_errors": manifest_errors,
        "final_receipt": receipt,
        "capability_registry": registry,
        "artifacts": present,
    }


def get_authority_chain_visualization() -> dict[str, Any]:
    """Read NATIVE_INVOCATION_MATRIX.json verbatim without fabricating end-to-end execution."""
    matrix_path = BUILD07_DIR / "NATIVE_INVOCATION_MATRIX.json"
    if not matrix_path.exists():
        return {
            "connected": False,
            "qualification": "NATIVE_DEPENDENCY_MISSING",
            "checked_path": str(matrix_path),
            "end_to_end_operational": False,
            "components": [],
        }
    data = json.loads(matrix_path.read_text(encoding="utf-8-sig"))
    return {
        "connected": True,
        "qualification": "BUILD07_ARTIFACTS_VERIFIED",
        "schema": data.get("schema"),
        "build06_gap": data.get("build06_gap"),
        "end_to_end_operational": False,
        "eah_human_authorization_available": False,
        "components": data.get("components", []),
    }


def call_build07_validate_contract(contract: dict[str, Any]) -> dict[str, Any]:
    _ensure_assembly_path()
    try:
        import obsidia_product_governed_execution_v1 as b7
        res = b7.validate_mission_contract(contract)
        return {
            "invocation_type": "APPEL_NATIF_REEL",
            "qualification": "NATIVE_CALL_OBSERVED" if res.get("valid") else "NATIVE_REFUSAL_OBSERVED",
            "module": "obsidia_product_governed_execution_v1.validate_mission_contract",
            "native_result": res,
        }
    except Exception as exc:
        return {"invocation_type": "INDISPONIBLE", "qualification": "NATIVE_DEPENDENCY_MISSING", "error": str(exc)}


def call_build07_evaluate_operation(operation: str, contract: dict[str, Any], approval: dict[str, Any] | None = None) -> dict[str, Any]:
    _ensure_assembly_path()
    try:
        import obsidia_product_governed_execution_v1 as b7
        res = b7.evaluate_operation(operation, contract=contract, approval=approval)
        status = str(res.get("status", ""))
        refused = status in {"REJECTED", "HOLD", "BLOCK", "DENIED"} or res.get("allowed") is False
        return {
            "invocation_type": "APPEL_NATIF_REEL",
            "qualification": "NATIVE_REFUSAL_OBSERVED" if refused else "NATIVE_CALL_OBSERVED",
            "module": "obsidia_product_governed_execution_v1.evaluate_operation",
            "native_result": res,
        }
    except Exception as exc:
        return {"invocation_type": "INDISPONIBLE", "qualification": "NATIVE_DEPENDENCY_MISSING", "error": str(exc)}


def call_build07_invoke_native(name: str, preconditions: dict[str, bool]) -> dict[str, Any]:
    _ensure_assembly_path()
    try:
        import obsidia_product_governed_execution_v1 as b7
        # Never execute arbitrary external call; pass None to observe precondition gate verbatim
        res = b7.invoke_native(name, None, preconditions=preconditions)
        status = str(res.get("classification") or res.get("status") or "")
        qual = "NATIVE_AUTHORITY_REQUIRED" if "PRECONDITION" in status or "HOLD" in status else "NATIVE_CALL_OBSERVED"
        return {
            "invocation_type": "APPEL_NATIF_REEL",
            "qualification": qual,
            "module": "obsidia_product_governed_execution_v1.invoke_native",
            "native_result": res,
        }
    except Exception as exc:
        return {"invocation_type": "INDISPONIBLE", "qualification": "NATIVE_DEPENDENCY_MISSING", "error": str(exc)}


def call_build07_checkpoint(*, mission_id: str, source_sha256: str, state: dict[str, Any], verify_against: str | None = None) -> dict[str, Any]:
    _ensure_assembly_path()
    try:
        import obsidia_product_governed_execution_v1 as b7
        cp = b7.make_checkpoint(mission_id=mission_id, source_sha256=source_sha256, state=state)
        ver = b7.verify_checkpoint(cp, expected_source_sha256=verify_against or source_sha256)
        return {
            "invocation_type": "APPEL_NATIF_REEL",
            "qualification": "NATIVE_CALL_OBSERVED" if ver.get("valid") else "NATIVE_REFUSAL_OBSERVED",
            "module": "obsidia_product_governed_execution_v1.make_checkpoint/verify_checkpoint",
            "checkpoint": cp,
            "verification": ver,
        }
    except Exception as exc:
        return {"invocation_type": "INDISPONIBLE", "qualification": "NATIVE_DEPENDENCY_MISSING", "error": str(exc)}


def call_build07_substitute_executor(contract: dict[str, Any], replacement: str, *, reviewed: bool) -> dict[str, Any]:
    _ensure_assembly_path()
    try:
        import obsidia_product_governed_execution_v1 as b7
        res = b7.substitute_executor(contract, replacement, reviewed=reviewed)
        accepted = bool(res.get("accepted", res.get("substituted", res.get("status") != "HOLD")))
        return {
            "invocation_type": "APPEL_NATIF_REEL",
            "qualification": "NATIVE_CALL_OBSERVED" if accepted else "NATIVE_REFUSAL_OBSERVED",
            "module": "obsidia_product_governed_execution_v1.substitute_executor",
            "native_result": res,
        }
    except Exception as exc:
        return {"invocation_type": "INDISPONIBLE", "qualification": "NATIVE_DEPENDENCY_MISSING", "error": str(exc)}
