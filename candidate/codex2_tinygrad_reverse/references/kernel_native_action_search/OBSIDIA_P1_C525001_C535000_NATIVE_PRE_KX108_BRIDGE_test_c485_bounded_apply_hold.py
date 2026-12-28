from pathlib import Path

import pytest

from periphery.agents.agent_obsidure import AgentObsidure
from scripts.obsidure_bounded_apply import BoundedApplySession, run_bounded_apply


def test_legacy_bounded_apply_is_blocked_before_agent_writer(tmp_path):
    target = tmp_path / "target.txt"
    target.write_text("unchanged", encoding="utf-8")
    session = BoundedApplySession(
        session_id="c485-lab",
        proposal_id="no-write",
        objective="negative boundary probe",
        base_sha="0" * 40,
        worktree_path=str(tmp_path),
        approved_scope=["target.txt"],
        proposal_files=["target.txt"],
        operations=[],
        protected_paths_check="CLEAN",
        proposal_hash="lab-only",
        dryrun_status="OBSIDURE_DRYRUN_READY_FOR_PROPOSAL_REVIEW",
    )
    agent = AgentObsidure(verbose=False)
    with pytest.raises(PermissionError, match="P1_P0_LEGACY_APPLY_DISABLED"):
        run_bounded_apply(session, agent, tmp_path)
    assert target.read_text(encoding="utf-8") == "unchanged"
    assert session.actual_modified_files == []
    assert session.apply_status == "PENDING"
