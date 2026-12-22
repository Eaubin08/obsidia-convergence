from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from obsidia_product_resource_admission_v1 import evaluate_resource_request  # noqa: E402
from periphery.world_calls.ticket_store import reserve_ticket_nonce, load_consumed_nonces  # noqa: E402
from obsidia_canonical_receipt_replay_v1 import replay_action_evidence  # noqa: E402


def _mission(resources=None):
    return {"mission_id": "lab-mission", "objective": "test a bounded preflight", "scope": ["lab"],
            "agent": "lab-agent", "tools": ["lab-tool"], "skills": [],
            "resources": ["lab-db"] if resources is None else resources,
            "environment": "isolated-temp", "source_refs": ["fixture:synthetic"],
            "effect_policy": "NO_CLIENT_REAL_EFFECT"}


def test_undeclared_resource_is_refused_before_any_effect(tmp_path):
    effect_marker = tmp_path / "effect.json"
    result = evaluate_resource_request(_mission(), "customer-production-db")
    assert result["status"] == "REJECTED"
    assert result["reason"] == "RESOURCE_OUTSIDE_MISSION_RESOURCE_SET"
    assert result["effect"] is False and result["authorizing"] is False
    assert result["os_isolation_demonstrated"] is False
    assert not effect_marker.exists()


def test_explicit_restriction_overrides_declared_resource():
    result = evaluate_resource_request(_mission(), "lab-db", restricted_resources=["lab-db"])
    assert result["status"] == "REJECTED"
    assert result["reason"] == "RESOURCE_EXPLICITLY_RESTRICTED"
    assert result["effect"] is False


def test_declared_resource_without_native_mandate_remains_hold():
    result = evaluate_resource_request(_mission(), "lab-db")
    assert result["status"] == "HOLD"
    assert result["reason"] == "NATIVE_RESOURCE_MANDATE_NOT_VERIFIED"
    assert result["authorizing"] is False and result["effect"] is False


def test_caller_label_cannot_promote_resource_to_authorized():
    result = evaluate_resource_request(_mission(), "lab-db", mandate_evidence={"native_resolution": "VERIFIED"})
    assert result["status"] == "HOLD"
    assert result["reason"] == "NATIVE_KX108_DECISION_REQUIRED"
    assert result["authorizing"] is False and result["effect"] is False


def test_resource_reference_and_contract_fail_closed():
    assert evaluate_resource_request(_mission(), "") ["reason"] == "RESOURCE_REFERENCE_INVALID"
    bad = _mission(); bad["effect_policy"] = "ALLOW"
    assert evaluate_resource_request(bad, "lab-db")["status"] == "REJECTED"


def test_native_nonce_store_rejects_reuse_and_cross_ticket_substitution(tmp_path):
    store = str(tmp_path / "nonces.jsonl")
    assert reserve_ticket_nonce("n-build11-1", "ticket-A", store_path=store)
    assert not reserve_ticket_nonce("n-build11-1", "ticket-A", store_path=store)
    assert not reserve_ticket_nonce("n-build11-1", "ticket-B", store_path=store)
    assert load_consumed_nonces(store)["n-build11-1"]["ticket_id"] == "ticket-A"


def test_native_decision_marker_rejects_second_execution_attempt(tmp_path):
    store = str(tmp_path / "nonces.jsonl")
    marker = "kx108-decision-record:synthetic-unapproved-record"
    assert reserve_ticket_nonce(marker, "ticket-A", store_path=store)
    assert not reserve_ticket_nonce(marker, "ticket-B", store_path=store)
    # This is a raw test of the native uniqueness primitive, not a decision record or authorization.
    assert load_consumed_nonces(store)[marker]["state"] == "RESERVED"


def test_proof_replay_is_read_only_and_never_dispatches_effect(tmp_path):
    before = sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*"))
    receipt_id = "aev-" + "1" * 32
    first = replay_action_evidence(receipt_id, stores_base_dir=tmp_path)
    second = replay_action_evidence(receipt_id, stores_base_dir=tmp_path)
    after = sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*"))
    assert first["replay_verdict"] == second["replay_verdict"] == "NOT_FOUND"
    assert first["physical_effect_dispatched"] is None
    assert before == after


def test_changed_or_missing_receipt_context_is_not_replayed_as_execution(tmp_path):
    receipts = tmp_path / "receipts"
    receipts.mkdir()
    receipt_id = "aev-" + "2" * 32
    path = receipts / f"{receipt_id}.json"
    original = f'{{"action_evidence_id":"{receipt_id}","context":"A"}}\n'.encode()
    path.write_bytes(original)
    result = replay_action_evidence(receipt_id, stores_base_dir=tmp_path)
    assert result["replay_verdict"] == "TAMPERED"
    assert result["physical_effect_dispatched"] is None
    assert path.read_bytes() == original

