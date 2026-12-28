from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import pytest
from obsidia_ir_l2_v1 import IR_TOKENS
from obsidia_ir_l2_v1 import encode_value_to_ir
from obsidia_ir_trace_v1 import (
    IRTraceError,
    LabProbe,
    capture_python_transition,
    project_verified_ir_to_os3_readonly,
    verify_trace_ir,
)


def test_local_lab_transition_captures_call_return_probe_and_state_change():
    app_state = {"status": "before", "revision": 0}
    probe = LabProbe()

    def lab_action():
        probe.emit("STATE", source_ref="lab:state:before", payload=dict(app_state))
        before = app_state["status"]
        probe.emit("READ", source_ref="lab:read:status", payload={"value": before})
        app_state["status"] = "after"
        app_state["revision"] += 1
        probe.emit("WRITE", source_ref="lab:write:status",
                   payload={"before": before, "after": app_state["status"]})
        probe.emit("EVENT", source_ref="lab:event:status_changed",
                   payload={"revision": app_state["revision"]})
        probe.emit("VALUE", source_ref="lab:return:value", payload=app_state["status"])
        probe.emit("COND", source_ref="lab:condition:declared", payload={"source": "client declaration"})
        probe.emit("LOOP", source_ref="lab:loop:declared", payload={"source": "client declaration"})
        probe.emit("STATE", source_ref="lab:state:after", payload=dict(app_state))
        return app_state["status"]

    result, ir = capture_python_transition(lab_action, source_ref="lab:app:transition", probe=probe)
    verification = verify_trace_ir(ir)
    assert result == "after"
    assert app_state == {"status": "after", "revision": 1}
    assert {"CALL", "RETURN", "TIME", "FLOW", "READ", "WRITE", "EVENT", "STATE", "VALUE", "COND", "LOOP"} <= set(verification["primitives"])
    assert set(verification["primitives"]) <= IR_TOKENS
    assert ir["source"]["raw_source_bytes_observed"] is False
    assert ir["source"]["authenticity"] == "LOCAL_CAPTURE_NOT_EXTERNALLY_ATTESTED"
    assert ir["authority"]["decision_authority"] == "KX108_ONLY"
    assert ir["authority"]["execution_authorized"] is False
    declaration_status = {event["primitive"]: event["epistemic_status"]
                          for event in ir["events"] if event["primitive"] in {"COND", "LOOP"}}
    assert declaration_status == {"COND": "DECLARED_NOT_OBSERVED",
                                  "LOOP": "DECLARED_NOT_OBSERVED"}


def test_lab_exception_is_captured_as_error_without_hiding_failure():
    def failing_lab_action():
        raise ValueError("lab failure")

    outcome, ir = capture_python_transition(failing_lab_action, source_ref="lab:app:error")
    assert outcome == {"status": "LAB_CALL_ERROR", "exception_type": "ValueError",
                       "exception_message": "lab failure"}
    assert "ERROR" in verify_trace_ir(ir)["primitives"]


def test_trace_integrity_and_provenance_tampering_are_rejected():
    _, ir = capture_python_transition(lambda: 3, source_ref="lab:integrity")
    changed = copy.deepcopy(ir)
    changed["source"]["authenticity"] = "AUTHENTICATED_EXTERNAL"
    with pytest.raises(IRTraceError, match="IR_TRACE_DIGEST_MISMATCH"):
        verify_trace_ir(changed)
    changed = copy.deepcopy(ir)
    changed["events"][0]["primitive"] = "WRITE"
    with pytest.raises(IRTraceError, match="IR_TRACE_DIGEST_MISMATCH"):
        verify_trace_ir(changed)
    changed = copy.deepcopy(ir)
    changed["source"]["authenticity"] = "AUTHENTICATED_EXTERNAL"
    body = {key: value for key, value in changed.items() if key != "ir_sha256"}
    changed["ir_sha256"] = hashlib.sha256(json.dumps(
        body, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
        allow_nan=False).encode("utf-8")).hexdigest()
    with pytest.raises(IRTraceError, match="IR_TRACE_PROVENANCE_INVALID"):
        verify_trace_ir(changed)


def test_probe_cannot_introduce_a_second_ir_token():
    probe = LabProbe()
    with pytest.raises(IRTraceError, match="IR_TRACE_PRIMITIVE_NOT_IN_HISTORICAL_ALPHABET"):
        probe.emit("EXECUTE", source_ref="client:claim", payload={})


def test_existing_os3_client_fallback_is_explicitly_offline():
    from periphery.agents.agent_obsidure import OSTradClient

    client = OSTradClient(api_base="http://127.0.0.1:1", timeout=0.1)
    reverse = client.project_readonly("readonly lab projection")
    assert reverse["status"] == "OFFLINE"
    assert reverse["source"] == "OFFLINE"
    assert reverse["execution_authorized"] is False


def test_os3_reverse_remote_endpoint_is_refused_without_network_request():
    from periphery.agents.agent_obsidure import OSTradClient

    reverse = OSTradClient(api_base="https://os3.example.invalid").project_readonly("text")
    assert reverse["status"] == "OFFLINE"
    assert reverse["source"] == "OFFLINE"
    assert reverse["reason"] == "OS3_REMOTE_FLOW_AUTHORITY_NOT_RECOGNIZED"


def test_verified_ir_is_projected_through_existing_os3_client_without_forwarding_raw_ir():
    class Client:
        def __init__(self):
            self.received = None

        def project_readonly(self, text, *, ir_candidate):
            self.received = (text, ir_candidate)
            return {"status": "READONLY_PROJECTION", "source": "REAL_BACKEND",
                    "execution_authorized": False}

    client = Client()
    ir = encode_value_to_ir({"status": "observed", "count": 1})
    result = project_verified_ir_to_os3_readonly(ir, text="structural lab projection", client=client)
    assert result["input_ir_verified"] is True
    assert result["input_ir_sha256"] == ir["ir_sha256"]
    assert result["raw_ir_forwarded"] is False
    assert client.received[1]["verified_ir_sha256"] == ir["ir_sha256"]
    assert "nodes" not in client.received[1]


def test_tampered_ir_stays_hold_and_never_reaches_os3_client():
    class Client:
        def project_readonly(self, *args, **kwargs):
            raise AssertionError("unverified IR reached OS3")

    ir = encode_value_to_ir({"status": "observed"})
    ir["nodes"][-1]["value"] = "tampered"
    result = project_verified_ir_to_os3_readonly(ir, text="projection", client=Client())
    assert result["status"] == "HOLD"
    assert result["input_ir_verified"] is not True
