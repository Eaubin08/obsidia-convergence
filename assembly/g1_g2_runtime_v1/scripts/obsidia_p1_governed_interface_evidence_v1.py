"""Read-only evidence for the scope of P1 governed write interfaces.

This module records source-byte hashes and interface-level facts. It does not
claim that Git actions are globally prohibited, and it does not attest OS
isolation or sovereign authority.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
from pathlib import Path
from typing import Any


SCHEMA = "P1_GOVERNED_INTERFACE_EVIDENCE_V1"


def _file_record(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {"path": str(path), "status": "UNKNOWN_SOURCE_MISSING", "sha256": None}
    data = path.read_bytes()
    return {"path": str(path), "status": "SOURCE_BYTES_OBSERVED",
            "sha256": hashlib.sha256(data).hexdigest(), "size_bytes": len(data)}


def collect_governed_interface_evidence(runtime_root: str | Path) -> dict[str, Any]:
    """Observe bounded interface sources without executing them or Git actions."""
    root = Path(runtime_root).resolve()
    scripts = root / "scripts"
    paths = {
        "legacy_bounded_apply": scripts / "obsidure_bounded_apply.py",
        "write_guard": scripts / "obsidia_governed_write_guard_v0.py",
        "capability": scripts / "obsidia_governed_write_capability_v1.py",
        "writer": scripts / "obsidia_governed_writer_v1.py",
        "governed_apply": scripts / "obsidia_governed_apply_v0.py",
        "execution_driver": scripts / "obsidia_governed_execution_driver_v0.py",
    }
    records = {name: _file_record(path) for name, path in paths.items()}
    texts = {
        name: path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
        for name, path in paths.items()
    }
    legacy = texts["legacy_bounded_apply"]
    driver = texts["execution_driver"]
    apply = texts["governed_apply"]
    writer = texts["writer"]

    legacy_disabled = 'raise PermissionError("P1_P0_LEGACY_APPLY_DISABLED")' in legacy
    driver_no_git_disposition = '"driver_git_disposition": False' in driver
    human_commit_review_flag = '"commit_review_eligible": True' in apply
    bounded_write_state = 'detail="bounded_write_committed"' in writer
    # This is deliberately interface-scoped. The collector does not enumerate
    # caller processes, shell access, hooks, external policies, or OS controls.
    interface_status = (
        "SOURCE_CONFIRMED_NO_GIT_DISPOSITION_IN_DRIVER"
        if driver_no_git_disposition else "UNKNOWN_DRIVER_GIT_DISPOSITION"
    )
    return {
        "schema": SCHEMA,
        "observed_at_utc": datetime.now(timezone.utc).isoformat(),
        "runtime_root": str(root),
        "source_files": records,
        "observed_interface_facts": {
            "legacy_bounded_apply_fail_closed": legacy_disabled,
            "execution_driver_git_disposition": False if driver_no_git_disposition else None,
            "governed_apply_exposes_human_commit_review_eligibility": human_commit_review_flag,
            "writer_commit_word_refers_to_capability_state": bounded_write_state,
            "source_scoped_status": interface_status,
        },
        "action_guarantees": {
            "global_commit_prohibition": "UNKNOWN",
            "global_push_prohibition": "UNKNOWN",
            "global_merge_prohibition": "UNKNOWN",
            "application_interface_scope": "GOVERNED_DRIVER_AND_BOUNDED_CONTENT_WRITER_ONLY",
            "os_isolation": "UNKNOWN_NOT_ATTESTED_BY_THIS_PRODUCER",
            "git_actions_executed": False,
        },
        "authority": {
            "independent_attestation": "NOT_PROVIDED",
            "sovereign_authority": False,
            "kx108_invoked": False,
            "writer_invoked": False,
        },
    }
