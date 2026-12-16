"""Read and verify the published BUILD11 receipt without granting authority."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from ..config.console_config import REPO_ROOT

BUILD11_DIR = REPO_ROOT / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_PRODUCT_BUILD11"


def _read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
        return value if isinstance(value, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def inspect_build11_convergence() -> dict[str, Any]:
    manifest_path = BUILD11_DIR / "SHA256_MANIFEST.json"
    manifest = _read_json(manifest_path)
    entries = manifest.get("files", [])
    errors: list[str] = []
    checked = 0
    if isinstance(entries, list):
        for item in entries:
            if not isinstance(item, dict):
                errors.append("INVALID_MANIFEST_ENTRY")
                continue
            relative = str(item.get("path") or "")
            expected = str(item.get("sha256") or "").lower()
            if not relative or len(expected) != 64:
                errors.append("INVALID_MANIFEST_PATH_OR_DIGEST")
                continue
            path = (REPO_ROOT / relative).resolve()
            if REPO_ROOT.resolve() not in path.parents:
                errors.append("MANIFEST_PATH_OUTSIDE_REPOSITORY")
                continue
            if not path.is_file():
                errors.append("MISSING:" + relative)
                continue
            actual = hashlib.sha256(path.read_bytes()).hexdigest()
            if actual != expected:
                errors.append("SHA_MISMATCH:" + relative)
                continue
            if item.get("bytes") is not None and path.stat().st_size != int(item["bytes"]):
                errors.append("SIZE_MISMATCH:" + relative)
                continue
            checked += 1
    else:
        errors.append("MANIFEST_FILES_NOT_A_LIST")

    receipt = _read_json(BUILD11_DIR / "FINAL_RECEIPT_BUILD11.json")
    test_report = _read_json(BUILD11_DIR / "TEST_REPORT.json")
    replay_path = BUILD11_DIR / "NATIVE_CLEAN_REPLAY_REPORT.md"
    replay_report = replay_path.read_text(encoding="utf-8-sig", errors="replace") if replay_path.is_file() else ""
    manifest_verified = bool(entries) and not errors and checked == int(manifest.get("file_count", checked))
    return {
        "schema": "OBSIDIA_BUILD11_READONLY_RECEIPT_V1",
        "found": receipt.get("branch") == "p1-native-build11",
        "status": "BUILD11_RECEIPT_VERIFIED" if manifest_verified else "BUILD11_RECEIPT_UNVERIFIED",
        "source_branch": receipt.get("branch"),
        "published_commit": receipt.get("published_commit"),
        "remote_branch": receipt.get("remote_branch"),
        "push_verified_in_source_receipt": receipt.get("push_verified") is True,
        "checked_path": str(BUILD11_DIR),
        "manifest_verified": manifest_verified,
        "manifest_entries_expected": manifest.get("file_count", 0),
        "manifest_entries_verified": checked,
        "manifest_errors": errors,
        "archive_sha256": receipt.get("archive_sha256"),
        "test_report": test_report,
        "clean_replay": receipt.get("clean_replay", {}),
        "replay_report_excerpt": replay_report[:6000],
        "authority": receipt.get("authority", {}),
        "invariants": receipt.get("invariants", {}),
        "authorizing": False,
        "release": receipt.get("authority", {}).get("RELEASE", "HOLD"),
    }
