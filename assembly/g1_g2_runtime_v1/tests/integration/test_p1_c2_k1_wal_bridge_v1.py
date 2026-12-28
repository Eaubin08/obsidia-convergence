from types import SimpleNamespace

import pytest

from scripts import obsidia_governed_apply_v0 as c2
from sigma.tooling import governed_bounded_apply as k1
from periphery.world_calls import sovereign_ticket as ticket


def test_empty_wal_directory_does_not_trigger_recovery(tmp_path):
    result = c2._recover_c2_k1_wal_before_apply(tmp_path)
    assert result == {"ok": True, "recovered": []}


def test_unresolved_wal_fails_closed_when_k1_cannot_recover(tmp_path, monkeypatch):
    wal_dir = tmp_path / ".obsidia_wal"
    wal_dir.mkdir()
    (wal_dir / "wal_unresolved.json").write_text("{}", encoding="utf-8")
    calls = []
    monkeypatch.setattr(
        k1.SealedRollbackEvidence,
        "recover_dangling_wal",
        staticmethod(lambda root: calls.append(root) or []),
    )

    result = c2._recover_c2_k1_wal_before_apply(tmp_path)

    assert result == {"ok": False, "reason": "C2_K1_WAL_UNRESOLVED"}
    assert calls == [str(tmp_path)]
    assert (wal_dir / "wal_unresolved.json").exists()


def test_positive_finality_refuses_before_finalizing_state(tmp_path, monkeypatch):
    evidence = SimpleNamespace(_k1_wal_v2_data={})
    monkeypatch.setattr(k1, "_k1_wal_current_state", lambda data: "PREPARED")

    with pytest.raises(PermissionError, match="C2_K1_FINALITY_REQUIRES_FINALIZING"):
        c2._finalize_c2_k1_positive(
            evidence, tmp_path, "target.txt", (1, 2),
            post_record={}, test_result_id="tcr", translation_hash="hash",
        )


def test_negative_finality_refuses_before_finalizing_state(tmp_path, monkeypatch):
    evidence = SimpleNamespace(_k1_wal_v2_data={})
    monkeypatch.setattr(k1, "_k1_wal_current_state", lambda data: "PREPARED")

    with pytest.raises(PermissionError, match="C2_K1_NEGATIVE_FINALITY_REQUIRES_FINALIZING"):
        c2._finalize_c2_k1_negative(
            evidence, tmp_path, "target.txt", (1, 2),
            post_record={}, rollback_record={},
        )


def test_finalizing_wal_without_negative_terminal_remains_held(tmp_path, monkeypatch):
    wal_dir = tmp_path / ".obsidia_wal"
    wal_dir.mkdir()
    wal_path = wal_dir / "wal_proposal.json"
    data = {
        "wal_version": "K1_WAL_V2",
        "proposal_id": "proposal",
        "evidence_id": "sre-test",
        "worktree": str(tmp_path.resolve()),
        "state": "MUTATION_IN_PROGRESS",
        "ticket_id": "ticket-test",
        "decision_record_id": "pre-test",
        "c2_binding": {
            "batch_execution_id": "batch-test",
            "child_execution_id": "child-test",
            "execution_authority_hash": "eah-test",
            "approval_id": "approval-test",
            "sealed_rollback_evidence_id": "sre-test",
            "sealed_rollback_evidence_hash": "sre-hash-test",
        },
    }
    monkeypatch.setattr(ticket, "compute_authenticator", lambda raw: "test-auth")
    monkeypatch.setattr(k1, "_k1_wal_current_state", lambda record: "FINALIZING")
    monkeypatch.setattr(k1, "_k1_wal_finality_receipt_present", lambda record: False)
    monkeypatch.setattr(k1, "_k1_wal_terminal_receipt_present", lambda record: False)
    data["authenticator"] = "test-auth"
    wal_path.write_text(__import__("json").dumps(data), encoding="utf-8")

    result = c2._reconcile_c2_negative_terminal_wal(tmp_path)

    assert result == {
        "state": "HOLD",
        "reason": "C2_NEGATIVE_TERMINAL_NOT_FOUND_OR_NOT_REGULAR",
    }
    assert wal_path.exists()
