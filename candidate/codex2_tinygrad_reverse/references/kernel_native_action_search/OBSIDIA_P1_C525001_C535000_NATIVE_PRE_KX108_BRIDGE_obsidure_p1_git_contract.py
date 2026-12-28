"""Static provenance check for the Obsidure/P1 lab; never imports engine code."""
from __future__ import annotations
import hashlib, subprocess
from pathlib import Path

PIN_SHA256 = "fbf8f84de0f21e74f2b5faa55a6e6cef38b2a3fc812e26a6636935da06030d25"
SOURCE_COMMIT = "2dbe4c27191feb532ca397abfbfa0404736a870c"
SOURCE_PATH = "periphery/agents/agent_obsidure.py"

def inspect_agent(candidate: Path, repo: Path) -> dict:
    candidate = Path(candidate)
    repo = Path(repo)
    if candidate.is_symlink() or not candidate.is_file():
        return {"status":"HOLD_COMPONENT_UNAVAILABLE","execution_authorized":False}
    actual = hashlib.sha256(candidate.read_bytes()).hexdigest()
    if actual != PIN_SHA256:
        return {"status":"HOLD_PIN_MISMATCH","actual_sha256":actual,"execution_authorized":False}
    try:
        subprocess.run(["git","cat-file","-e",f"{SOURCE_COMMIT}^{{commit}}"],cwd=repo,check=True,capture_output=True,timeout=10)
        blob = subprocess.run(["git","show",f"{SOURCE_COMMIT}:{SOURCE_PATH}"],cwd=repo,check=True,capture_output=True,timeout=10).stdout
    except (subprocess.CalledProcessError,subprocess.TimeoutExpired,OSError):
        return {"status":"HOLD_GIT_OBJECT_UNAVAILABLE","actual_sha256":actual,"execution_authorized":False}
    blob_sha = hashlib.sha256(blob).hexdigest()
    if blob_sha != PIN_SHA256:
        return {"status":"HOLD_GIT_BLOB_MISMATCH","actual_sha256":actual,"git_blob_sha256":blob_sha,"execution_authorized":False}
    signature = subprocess.run(["git","verify-commit",SOURCE_COMMIT],cwd=repo,capture_output=True,timeout=10)
    return {"status":"HOLD_COMMIT_SIGNATURE_UNVERIFIED" if signature.returncode else "SOURCE_COMMIT_SIGNATURE_VERIFIED",
            "actual_sha256":actual,"git_blob_sha256":blob_sha,"commit":SOURCE_COMMIT,
            "commit_signature_verified":signature.returncode == 0,"execution_authorized":False,
            "decision_authority":"KX108_ONLY"}
