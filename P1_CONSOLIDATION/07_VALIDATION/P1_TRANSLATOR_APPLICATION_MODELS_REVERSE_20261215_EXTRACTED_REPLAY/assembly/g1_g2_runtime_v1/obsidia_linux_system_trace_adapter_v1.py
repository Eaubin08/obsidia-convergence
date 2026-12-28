"""Read-only projection of the bounded WSL strace file-lab receipt into P1 IR.

This consumes an existing, fixed-scope qualification receipt. It cannot launch
commands, choose paths, access user files, or elevate authority.
"""
from __future__ import annotations

import re
from typing import Any

from obsidia_ir_trace_v1 import encode_trace_events, verify_trace_ir


_LINE = re.compile(
    r"^\s*(?:(?P<pid>\d+)\s+)?(?P<timestamp>\d+\.\d+)\s+"
    r"(?P<syscall>openat|read|write|close)\((?P<args>.*)\)\s+=\s+"
    r"(?P<result>-?\d+)(?:\s+(?P<errno>[A-Z][A-Z0-9_]+)\s+\((?P<error>.*?)\))?\s+"
    r"<(?P<duration>\d+\.\d+)>$"
)


def project_wsl_strace_file_receipt(receipt: Any, *, source_ref: str) -> dict[str, Any]:
    """Project only the known disposable-chroot file transition receipt.

    Native strace lines are already captured on the WSL side. This function
    refuses receipts outside that profile and retains per-syscall time domain,
    call arguments, result/error, before/after hashes, and unknown causality.
    """
    if type(receipt) is not dict or type(source_ref) is not str or not source_ref.strip():
        raise ValueError("STRACE_RECEIPT_OR_SOURCE_REF_INVALID")
    if (receipt.get("status") != "PROFILE_QUALIFIED" or
            receipt.get("platform") != "Ubuntu_WSL2_guest" or
            receipt.get("platform_claim") != "WSL2_GUEST_NOT_NATIVE_LINUX_QUALIFICATION" or
            receipt.get("user_files_modified") is not False or
            receipt.get("network_available_to_fixture") is not False or
            receipt.get("strace_execution", {}).get("scope") != "CONTROLLED_STATIC_FILE_FIXTURE_ONLY"):
        raise ValueError("STRACE_RECEIPT_SCOPE_OR_QUALIFICATION_INVALID")
    fs = receipt.get("filesystem_transition")
    if (type(fs) is not dict or fs.get("path") != "/tmp/p1-file-transition (inside disposable chroot)" or
            fs.get("existed_before") is not False or fs.get("exists_after") is not True or
            fs.get("contents_match") is not True or
            fs.get("contents_sha256") != fs.get("expected_contents_sha256") or
            type(fs.get("opened_fd")) is not int):
        raise ValueError("STRACE_FILE_STATE_RECEIPT_INVALID")
    lines = fs.get("strace_lines")
    if type(lines) is not list or not 1 <= len(lines) <= 64:
        raise ValueError("STRACE_FILE_OPERATION_LINES_INVALID")
    parsed = []
    file_fd = fs["opened_fd"]
    for line in lines:
        if type(line) is not str or len(line) > 1200:
            raise ValueError("STRACE_LINE_INVALID")
        match = _LINE.fullmatch(line)
        if not match:
            raise ValueError("STRACE_LINE_UNPARSED")
        syscall, args = match.group("syscall"), match.group("args")
        if syscall == "openat":
            if '"/tmp/p1-file-transition"' not in args or int(match.group("result")) != file_fd:
                raise ValueError("STRACE_FILE_PATH_OR_FD_MISMATCH")
        elif not re.match(rf"\s*{file_fd}(?:\s*,|\s*$)", args):
            raise ValueError("STRACE_OPERATION_FD_MISMATCH")
        parsed.append({"syscall": syscall, "args": args,
            "result": int(match.group("result")), "errno": match.group("errno"),
            "error": match.group("error"),
            "timestamp_epoch_seconds": float(match.group("timestamp")),
            "duration_seconds": float(match.group("duration")),
            "pid": int(match.group("pid")) if match.group("pid") else None,
            "native_line": line})
    if [row["syscall"] for row in parsed] != ["openat", "write", "close", "openat", "read", "close"]:
        raise ValueError("STRACE_FILE_PROFILE_SEQUENCE_MISMATCH")
    if any(row["result"] < 0 for row in parsed):
        raise ValueError("STRACE_FILE_PROFILE_HAS_FAILED_SYSCALL")
    events = [{"primitive": "STATE", "source_ref": f"{source_ref}#before",
        "payload": {"path": fs["path"], "exists": False,
            "state_provenance": "HOST_CHECK_BEFORE_SANDBOX_EXECUTION"},
        "capture": "WSL_FILE_STATE_SNAPSHOT", "phase": "PHASE_UNKNOWN"}]
    for index, row in enumerate(parsed):
        ref = f"{source_ref}#syscall:{index}"
        events.append({"primitive": "CALL", "source_ref": ref,
            "payload": {"syscall": row["syscall"], "arguments": row["args"],
                "pid": row["pid"], "native_line": row["native_line"]},
            "capture": "STRACE_SYSCALL_RECORD", "phase": "PHASE_UNKNOWN"})
        events.append({"primitive": "RETURN", "source_ref": ref+"#return",
            "payload": {"syscall": row["syscall"], "result": row["result"],
                "errno": row["errno"], "error": row["error"]},
            "capture": "STRACE_SYSCALL_RECORD", "phase": "PHASE_UNKNOWN"})
        if row["errno"]:
            events.append({"primitive": "ERROR", "source_ref": ref+"#error",
                "payload": {"syscall": row["syscall"], "errno": row["errno"],
                    "message": row["error"]},
                "capture": "STRACE_SYSCALL_RECORD", "phase": "PHASE_UNKNOWN"})
        events.append({"primitive": "TIME", "source_ref": ref+"#time",
            "payload": {"timestamp_epoch_seconds": row["timestamp_epoch_seconds"],
                "duration_seconds": row["duration_seconds"],
                "timestamp_clock_domain": "UNIX_REALTIME_EPOCH",
                "duration_clock_domain": "STRACE_ELAPSED_DURATION",
                "unit": "seconds"},
            "capture": "STRACE_SYSCALL_TIME", "phase": "PHASE_UNKNOWN"})
    events.append({"primitive": "STATE", "source_ref": f"{source_ref}#after",
        "payload": {"path": fs["path"], "exists": True,
            "contents_sha256": fs["contents_sha256"],
            "state_provenance": fs["state_provenance"]},
        "capture": "WSL_FILE_STATE_SNAPSHOT", "phase": "PHASE_UNKNOWN"})
    ir = encode_trace_events(events, source_ref=source_ref,
        profile="LOCAL_PYTHON_TRANSITION_TRACE_V1")
    verification = verify_trace_ir(ir)
    return {"representation": "IR_TRACE", "ir": ir, "verification": verification,
        "native_calls": len(parsed), "native_returns": len(parsed),
        "state_transition": "DISPOSABLE_CHROOT_FILE_ABSENT_TO_HASHED_CONTENT",
        "relations_semantic": "STRACE_CAPTURE_ORDER_NOT_APPLICATION_CAUSALITY",
        "execution_scope": "CONTROLLED_STATIC_FILE_FIXTURE_ONLY",
        "user_files_modified": False, "network_available_to_fixture": False,
        "execution_authorized": False, "allowed_to_act": False,
        "decision_authority": "KX108_ONLY"}


__all__ = ["project_wsl_strace_file_receipt"]
