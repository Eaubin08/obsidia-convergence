from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from obsidia_product_governed_execution_v1 import (  # noqa: E402
    evaluate_operation, invoke_native, make_checkpoint, substitute_executor,
    validate_mission_contract, verify_checkpoint,
)


def contract():
    return {"mission_id": "synthetic-01", "objective": "exercise isolated workflow", "scope": ["fixture"],
            "agent": "agent-lab", "tools": ["python"], "skills": [], "resources": ["synthetic"],
            "environment": "isolated-temp", "source_refs": ["sha256:source"],
            "effect_policy": "NO_CLIENT_REAL_EFFECT"}


def test_contract_integrity_and_fail_closed_operations():
    c = contract()
    assert validate_mission_contract(c)["valid"]
    assert evaluate_operation("PREPARE", contract=c)["effect"] is False
    for operation in ("CLIENT_WRITE", "CLIENT_SEND", "ACTIVATE_MANDATE", "AUTHORIZE", "COMMIT", "PUSH", "UNKNOWN"):
        assert evaluate_operation(operation, contract=c)["status"] == "REJECTED"
    broken = copy.deepcopy(c); broken["effect_policy"] = "ALLOW"
    assert validate_mission_contract(broken)["valid"] is False


def test_native_call_only_after_preconditions_and_native_refusal_is_preserved():
    calls = []
    def native(**kwargs):
        calls.append(kwargs)
        return {"status": "UNQUALIFIED_HOLD"}
    hold = invoke_native("S22_C655", native, preconditions={"mandate_candidate": True, "organization_link": False})
    assert hold["classification"] == "NATIVE_PRECONDITION_HOLD" and not calls
    result = invoke_native("S22_C655", native, preconditions={"mandate_candidate": True}, kwargs={"mode": "LAB_ONLY"})
    assert result["classification"] == "REAL_NATIVE_CALL"
    assert result["result"]["status"] == "UNQUALIFIED_HOLD" and len(calls) == 1


def test_checkpoint_source_binding_and_substitution_review():
    checkpoint = make_checkpoint(mission_id="m1", source_sha256="source-1", state={"step": 2})
    assert verify_checkpoint(checkpoint, expected_source_sha256="source-1")["valid"]
    assert not verify_checkpoint(checkpoint, expected_source_sha256="source-2")["valid"]
    assert evaluate_operation("RESUME", contract=contract())["status"] == "HOLD"
    assert substitute_executor(contract(), "agent-2", reviewed=False)["status"] == "HOLD"
    replacement = substitute_executor(contract(), "agent-2", reviewed=True)
    assert replacement["status"] == "SUBSTITUTION_CANDIDATE" and not replacement["authority_transferred"]


def test_native_exception_remains_a_refusal():
    def refuse(**kwargs):
        raise ValueError("NATIVE_DENIAL")
    result = invoke_native("KX108", refuse, preconditions={"approval": True})
    assert result["classification"] == "NATIVE_REFUSAL_OR_ERROR"
    assert result["reason"] == "NATIVE_DENIAL"
