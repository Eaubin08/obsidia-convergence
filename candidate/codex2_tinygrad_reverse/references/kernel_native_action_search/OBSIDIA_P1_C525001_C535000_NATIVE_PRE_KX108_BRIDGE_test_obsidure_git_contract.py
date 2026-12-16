from pathlib import Path
import shutil
from obsidure_p1_git_contract import inspect_agent, PIN_SHA256, SOURCE_COMMIT

REPO = Path(r"C:\Users\User\Desktop\OBSIDIA_REORGANISATION\X108\WORKTREES\obsidia-f7-cli-handoff")
PINNED = Path(__file__).parents[1] / "runtime" / "periphery" / "agents" / "agent_obsidure.py"

def test_exact_g575_source_matches_historical_git_blob_but_is_not_activated():
    result = inspect_agent(PINNED, REPO)
    assert result["actual_sha256"] == PIN_SHA256
    assert result["git_blob_sha256"] == PIN_SHA256
    assert result["commit"] == SOURCE_COMMIT
    assert result["status"] == "HOLD_COMMIT_SIGNATURE_UNVERIFIED"
    assert result["commit_signature_verified"] is False
    assert result["execution_authorized"] is False

def test_tampered_pin_is_rejected(tmp_path):
    changed = tmp_path / "agent_obsidure.py"
    changed.write_bytes(PINNED.read_bytes() + b"\n# altered\n")
    result = inspect_agent(changed, REPO)
    assert result["status"] == "HOLD_PIN_MISMATCH"
    assert result["execution_authorized"] is False

def test_missing_source_is_rejected(tmp_path):
    result = inspect_agent(tmp_path / "missing.py", REPO)
    assert result["status"] == "HOLD_COMPONENT_UNAVAILABLE"
    assert result["execution_authorized"] is False
