import json
from pathlib import Path
from obsidure_native_p1_adapter import run_native_chain, RUNTIME

def test_native_obidure_to_build_sigma_kx108_chain_produces_proposal_and_holds():
    result=run_native_chain("Create a small Python peripheral candidate")
    assert result["status"] == "PROPOSAL_READY_GOVERNANCE_HOLD", result
    assert result["proposal_status"] == "AWAITING_HUMAN_APPROVED_WRITE"
    assert result["structural_validation"]["loaded"] is True
    assert result["structural_validation"]["git_apply_check"] is True
    assert result["sigma"]["action_ticket_issued"] is False
    assert result["sigma"]["execution_authorized"] is False
    assert result["kx108_boundary"]["real_kx108_request_sent"] is False
    assert "HOLD_KX108_PRE_AUTHORITY_BINDING_REQUIRED" in result["kx108_boundary"]["observed"]
    assert result["direct_apply"]["result"].startswith("HOLD_APPLY_CANDIDATE_PATCH_QUARANTINED")
    assert result["target_applied"] is False and result["release"] == "HOLD"
    assert not (RUNTIME / result["candidate_files"][0]).exists()

def test_protected_target_is_rejected_before_agent_execution():
    result=run_native_chain("Please create a periphery module and modify proofs/V18_forbidden.lean")
    assert result["status"] == "HOLD_OBSIDURE_EXECUTION_FAILED"
    assert result["execution_authorized"] is False


def test_owner_recognition_request_is_exact_and_unsigned():
    request=json.loads((Path(__file__).parents[1] / "OWNER_RECOGNITION_REQUEST.json").read_text(encoding="utf-8"))
    assert request["component"]["sha256"] == "fbf8f84de0f21e74f2b5faa55a6e6cef38b2a3fc812e26a6636935da06030d25"
    assert request["component"]["git_signature_verified"] is False
    assert request["owner_recognition"]["signature"] is None
    assert request["status"] == "PREPARED_NOT_SIGNED"
    assert request["owner_approval_received"] is False
    assert request["execution_authorized"] is False
