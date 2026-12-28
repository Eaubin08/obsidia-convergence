from __future__ import annotations

import copy
import hashlib
import json
import os
import sys
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import pytest
from obsidia_ir_l2_v1 import IR_TOKENS
from obsidia_ir_l2_v1 import encode_value_to_ir
from obsidia_ir_operation_graph_v1 import trace_to_operation_graph
from obsidia_ir_trace_v1 import (
    IRTraceError,
    LabProbe,
    capture_python_transition,
    capture_python_control_flow,
    append_post_capture_probe_events,
    project_verified_ir_to_os3_readonly,
    verify_trace_ir,
    encode_trace_events,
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
        probe.emit("STATE", source_ref="lab:state:after", payload=dict(app_state))
        return app_state["status"]

    result, ir = capture_python_transition(lab_action, source_ref="lab:app:transition", probe=probe)
    verification = verify_trace_ir(ir)
    assert result == "after"
    assert app_state == {"status": "after", "revision": 1}
    assert {"CALL", "RETURN", "TIME", "FLOW", "READ", "WRITE", "EVENT", "STATE", "VALUE"} <= set(verification["primitives"])
    assert set(verification["primitives"]) <= IR_TOKENS
    assert ir["source"]["raw_source_bytes_observed"] is False
    assert ir["source"]["authenticity"] == "NOT_AUTHENTICATED"
    assert ir["authority"]["decision_authority"] == "KX108_ONLY"
    assert ir["authority"]["execution_authorized"] is False
    assert all(event["phase"] == "DURING_EXECUTION" for event in ir["events"])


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


def test_probe_snapshots_nested_payload_at_observation_time():
    probe = LabProbe()
    mutable = {"outer": {"items": ["observed"]}}

    def app():
        probe.emit("STATE", source_ref="lab:snapshot", payload=mutable)
        mutable["outer"]["items"].append("mutated-during-call")
        return "done"

    _, ir = capture_python_transition(app, source_ref="lab:snapshot", probe=probe)
    mutable["outer"]["items"].append("mutated-after-capture")
    event = next(e for e in ir["events"] if e["primitive"] == "STATE"
                 and e["source_ref"] == "lab:snapshot")
    assert event["payload"] == {"outer": {"items": ["observed"]}}
    assert verify_trace_ir(ir)["structural_validation"] == "PASS"


def test_unknown_capture_provenance_never_qualifies_as_observed():
    ir = encode_trace_events([{"primitive": "COND", "source_ref": "client:cond",
        "payload": {}, "capture": "ARBITRARY_CLIENT_STRING"}], source_ref="client:trace")
    verified = verify_trace_ir(ir)
    assert ir["events"][0]["epistemic_status"] == "UNQUALIFIED_PROVENANCE"
    assert verified["status"] == "VERIFIED_STRUCTURE_ONLY"
    assert verified["provenance_qualification"] == "UNQUALIFIED_PROVENANCE_PRESENT"
    assert verified["authenticity"] == "NOT_AUTHENTICATED"
    assert verified["chronology_qualification"] == "ORDER_NOT_QUALIFIED"


def test_rehashed_declared_probe_cannot_be_promoted_to_observed():
    ir = encode_trace_events([{"primitive": "READ", "source_ref": "lab:declaration",
        "payload": {"source": "client declaration"},
        "capture": "LAB_PROBE_CALLBACK", "phase": "DURING_EXECUTION"}],
        source_ref="lab:trace")
    assert ir["events"][0]["epistemic_status"] == "DECLARED_NOT_OBSERVED"
    ir["events"][0]["epistemic_status"] = "OBSERVED_IN_LOCAL_LAB"
    body = {key: value for key, value in ir.items() if key != "ir_sha256"}
    ir["ir_sha256"] = hashlib.sha256(json.dumps(
        body, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
        allow_nan=False).encode("utf-8")).hexdigest()
    with pytest.raises(IRTraceError, match="IR_TRACE_EPISTEMIC_STATUS_MISMATCH"):
        verify_trace_ir(ir)


def test_cond_cannot_claim_lab_probe_provenance_after_rehash():
    ir = encode_trace_events([{"primitive": "COND", "source_ref": "lab:condition",
        "payload": {"source": "client declaration"},
        "capture": "ARBITRARY_CLIENT_STRING"}], source_ref="lab:trace")
    ir["events"][0]["capture"] = "LAB_PROBE_CALLBACK"
    ir["events"][0]["epistemic_status"] = "OBSERVED_IN_LOCAL_LAB"
    body = {key: value for key, value in ir.items() if key != "ir_sha256"}
    ir["ir_sha256"] = hashlib.sha256(json.dumps(
        body, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
        allow_nan=False).encode("utf-8")).hexdigest()
    with pytest.raises(IRTraceError, match="IR_TRACE_PRODUCER_PRIMITIVE_MISMATCH"):
        verify_trace_ir(ir)


def test_capture_and_probe_events_share_monotonic_order_with_pre_and_post_phases():
    probe = LabProbe()
    probe.emit("STATE", source_ref="lab:before", payload={"phase": "before"})

    def app():
        probe.emit("EVENT", source_ref="lab:during", payload={"phase": "during"})
        return "done"

    _, ir = capture_python_transition(app, source_ref="lab:chronology", probe=probe)
    probe.emit("STATE", source_ref="lab:after", payload={"phase": "after"})
    ir = append_post_capture_probe_events(ir, probe)
    verified = verify_trace_ir(ir)
    before = next(e for e in ir["events"] if e["source_ref"] == "lab:before")
    call = next(e for e in ir["events"] if e["primitive"] == "CALL")
    during = next(e for e in ir["events"] if e["source_ref"] == "lab:during")
    returned = next(e for e in ir["events"] if e["primitive"] == "RETURN"
                    and e["payload"].get("qualname") == "test_capture_and_probe_events_share_monotonic_order_with_pre_and_post_phases.<locals>.app")
    after = next(e for e in ir["events"] if e["source_ref"] == "lab:after")
    assert before["phase"] == "BEFORE_CAPTURE" and before["sequence"] < call["sequence"]
    assert during["phase"] == "DURING_EXECUTION" and during["sequence"] < returned["sequence"]
    assert after["phase"] == "AFTER_CAPTURE" and after["sequence"] > returned["sequence"]
    assert verified["provenance_qualification"] == "LOCAL_CAPTURE_PROFILE_MATCHED_NOT_AUTHENTICATED"
    assert verified["chronology_qualification"] == "MONOTONIC_CAPTURE_ORDER_VERIFIED"


def _ast_bytecode_lab(flag):
    state = {"path": [], "total": 0}
    if flag:
        state["path"].append("true")
    else:
        state["path"].append("false")
    for value in (1, 2, 3):
        state["total"] += value
    return state


def _ast_bytecode_empty_loop():
    observed = []
    for item in range(0):
        observed.append(item)
    return observed


def test_ast_and_bytecode_distinguish_static_condition_from_taken_branch_and_iterations():
    result, ir = capture_python_control_flow(_ast_bytecode_lab, True,
                                              source_ref="lab:ast-bytecode")
    verified = verify_trace_ir(ir)
    static_conditions = [e for e in ir["events"] if e["primitive"] == "COND"
                         and e["capture"] == "AST_STATIC_STRUCTURE"]
    observed_conditions = [e for e in ir["events"] if e["primitive"] == "COND"
                           and e["capture"] == "PYTHON_OPCODE_TRACE"]
    static_loops = [e for e in ir["events"] if e["primitive"] == "LOOP"
                    and e["capture"] == "AST_STATIC_STRUCTURE"]
    observed_loops = [e for e in ir["events"] if e["primitive"] == "LOOP"
                      and e["capture"] == "PYTHON_OPCODE_TRACE"]
    assert result == {"path": ["true"], "total": 6}
    assert static_conditions and observed_conditions
    assert any(e["payload"]["condition_value"] is True for e in observed_conditions)
    assert static_loops
    assert sum(e["payload"]["status"] == "ITERATION_OBSERVED" for e in observed_loops) == 3
    assert sum(e["payload"]["status"] == "ITERATION_TERMINATION_OBSERVED" for e in observed_loops) == 1
    assert verified["provenance_qualification"] == "LOCAL_CAPTURE_PROFILE_MATCHED_NOT_AUTHENTICATED"
    false_result, false_ir = capture_python_control_flow(
        _ast_bytecode_lab, False, source_ref="lab:ast-bytecode-false")
    false_branches = [e for e in false_ir["events"] if e["primitive"] == "COND"
                      and e["capture"] == "PYTHON_OPCODE_TRACE"]
    assert false_result["path"] == ["false"]
    assert any(e["payload"]["condition_value"] is False for e in false_branches)


def test_ast_bytecode_represents_empty_loop_termination_with_zero_iterations():
    result, ir = capture_python_control_flow(
        _ast_bytecode_empty_loop, source_ref="lab:ast-bytecode-empty-loop")
    terminations = [e for e in ir["events"] if e["primitive"] == "LOOP"
                    and e["capture"] == "PYTHON_OPCODE_TRACE"
                    and e["payload"].get("status") == "ITERATION_TERMINATION_OBSERVED"]
    assert result == []
    assert len(terminations) == 1
    assert terminations[0]["payload"]["iteration_index"] == 0
    assert verify_trace_ir(ir)["structural_validation"] == "PASS"


def test_existing_os3_client_fallback_is_explicitly_offline():
    from periphery.agents.agent_obsidure import OSTradClient

    client = OSTradClient(api_base="http://127.0.0.1:1", timeout=0.1)
    reverse = client.project_readonly("readonly lab projection")
    assert reverse["status"] == "OFFLINE"
    assert reverse["source"] == "OFFLINE"
    assert reverse["execution_authorized"] is False
    ir = encode_value_to_ir({"status": "observed"})
    result = project_verified_ir_to_os3_readonly(
        ir, text="offline lab projection", client=client)
    assert result["structural_projection_built"] is True
    assert result["transmission_attempted"] is True
    assert result["transmission_confirmed"] is False
    assert result["response_received"] is False
    assert result["client_result_received"] is True
    assert result["projection_consumed"] is False
    assert result["structural_projection_forwarded"] is False


def test_os3_reverse_remote_endpoint_is_refused_without_network_request():
    from periphery.agents.agent_obsidure import OSTradClient

    reverse = OSTradClient(api_base="https://os3.example.invalid").project_readonly("text")
    assert reverse["status"] == "OFFLINE"
    assert reverse["source"] == "OFFLINE"
    assert reverse["reason"] == "OS3_REMOTE_FLOW_AUTHORITY_NOT_RECOGNIZED"
    assert reverse["transmission_attempted"] is False
    assert reverse["transmission_confirmed"] is False
    assert reverse["transport_response_received"] is False


def test_verified_ir_is_projected_through_existing_os3_client_without_forwarding_raw_ir():
    class Client:
        def __init__(self):
            self.received = None

        def project_readonly(self, text, *, ir_candidate):
            self.received = (text, ir_candidate)
            return {"status": "READONLY_PROJECTION", "source": "REAL_BACKEND",
                    "route": "/api/os-reverse/project",
                    "execution_authorized": False}

    client = Client()
    ir = encode_value_to_ir({"status": "observed", "count": 1})
    result = project_verified_ir_to_os3_readonly(ir, text="structural lab projection", client=client)
    assert result["input_ir_verified"] is True
    assert result["input_ir_sha256"] == ir["ir_sha256"]
    assert result["structural_projection_built"] is True
    assert result["transmission_attempted"] is True
    assert result["transmission_confirmed"] is True
    assert result["response_received"] is True
    assert result["projection_consumed"] is False
    assert result["projection_consumption_status"] == "NOT_ATTESTED_BY_PRODUCER"
    assert result["structural_projection_forwarded"] is True
    assert result["raw_ir_envelope_forwarded"] is False
    assert client.received[1]["verified_ir_sha256"] == ir["ir_sha256"]
    assert client.received[1]["structural_projection"]["root_value"] == {
        "status": "observed", "count": 1}
    assert '"status":"observed"' in client.received[0]


def test_os3_client_exception_does_not_claim_transmission_or_consumption():
    class BrokenClient:
        def project_readonly(self, *args, **kwargs):
            raise TimeoutError("lab transport timeout")

    result = project_verified_ir_to_os3_readonly(
        encode_value_to_ir({"state": "known"}), text="lab timeout",
        client=BrokenClient())
    assert result["structural_projection_built"] is True
    assert result["transmission_attempted"] is True
    assert result["transmission_confirmed"] is False
    assert result["response_received"] is False
    assert result["projection_consumed"] is False
    assert result["status"] == "CLIENT_CALL_FAILED"


def test_os3_handoff_sends_reversible_ir_operation_graph_but_no_consumption_claim():
    class HistoricalShapeClient:
        def __init__(self):
            self.received = None

        def project_readonly(self, text, *, ir_candidate):
            self.received = (text, ir_candidate)
            # Matches the historical producer's readonly response: it does
            # not acknowledge a consumed IR digest.
            return {"status": "READONLY_PROJECTION", "source": "REAL_BACKEND",
                    "route": "/api/os-reverse/project",
                    "execution_authorized": False}

    client = HistoricalShapeClient()
    trace = encode_trace_events([
        {"primitive": token, "source_ref": f"lab:{token}", "payload": {"token": token},
         "capture": "UNQUALIFIED_TEST_DECLARATION"}
        for token in sorted(IR_TOKENS)
    ], source_ref="lab:os3:all-primitives")
    result = project_verified_ir_to_os3_readonly(
        trace, text="structural IR graph", client=client)
    projection = client.received[1]["structural_projection"]
    assert projection["schema"] == "OBSIDIA_IR_OPERATION_GRAPH_CANDIDATE_V1"
    assert {node["primitive"] for node in projection["nodes"]} == IR_TOKENS
    assert all(edge["causal"] is False for edge in projection["relations"])
    assert result["transmission_confirmed"] is True
    assert result["projection_consumed"] is False
    assert result["historical_os3_performs_structural_inverse"] is False


def test_os3_consumption_is_claimed_only_after_digest_linked_readonly_receipt():
    class AcknowledgingClient:
        def __init__(self):
            self.received = None

        def project_readonly(self, text, *, ir_candidate):
            self.received = ir_candidate
            graph = ir_candidate["structural_projection"]
            return {"status": "READONLY_PROJECTION", "source": "REAL_BACKEND",
                    "route": "/api/os-reverse/project", "execution_authorized": False,
                    "payload": {
                        "structural_projection_consumed": True,
                        "consumed_ir_sha256": graph["source_ir_sha256"],
                        "ir_structural_consumption": {
                            "status": "CONSUMED_READONLY_STRUCTURAL_GRAPH"}}}

    client = AcknowledgingClient()
    trace = encode_trace_events([
        {"primitive": "EVENT", "source_ref": "lab:event", "payload": {"x": 1},
         "capture": "UNQUALIFIED_TEST_DECLARATION"}
    ], source_ref="lab:os3:receipt")
    result = project_verified_ir_to_os3_readonly(trace, text="event", client=client)
    assert result["projection_consumed"] is True
    assert result["projection_consumption_status"] == "PRODUCER_ACKNOWLEDGED_DIGEST"


def test_os3_digest_without_consumed_status_is_not_a_consumption_receipt():
    class DigestOnlyClient:
        def project_readonly(self, text, *, ir_candidate):
            return {"status": "READONLY_PROJECTION", "source": "REAL_BACKEND",
                    "route": "/api/os-reverse/project", "execution_authorized": False,
                    "payload": {"consumed_ir_sha256": ir_candidate[
                        "structural_projection"]["source_ir_sha256"]}}

    trace = encode_trace_events([
        {"primitive": "EVENT", "source_ref": "lab:event", "payload": {},
         "capture": "UNQUALIFIED_TEST_DECLARATION"}
    ], source_ref="lab:os3:digest-only")
    result = project_verified_ir_to_os3_readonly(
        trace, text="event", client=DigestOnlyClient())
    assert result["projection_consumed"] is False
    assert result["projection_consumption_status"] == "NOT_ATTESTED_BY_PRODUCER"


def test_historical_os3_route_consumes_and_acknowledges_verified_p1_graph():
    historical_root = os.environ.get("P1_HISTORICAL_OS3_ROOT",
        r"C:\Users\User\Downloads\G575_OBSIDURE_PC2_VERIFY")

    def invoke(text, ir_candidate):
        code = (
            "import asyncio,json,sys; "
            f"sys.path.insert(0,{historical_root!r}); "
            "from apps.obsidia_api.routes.os_trad_ir_reverse import "
            "OSReverseProjectRequest,os_reverse_project; "
            "p=json.load(sys.stdin); "
            "r=asyncio.run(os_reverse_project(OSReverseProjectRequest(**p))); "
            "print(json.dumps(r,ensure_ascii=False))"
        )
        output = subprocess.run([sys.executable, "-c", code],
            input=json.dumps({"text": text, "ir_candidate": ir_candidate}),
            text=True, capture_output=True, check=True)
        return json.loads(output.stdout)

    class HistoricalRouteClient:
        def project_readonly(self, text, *, ir_candidate):
            payload = invoke(text, ir_candidate)
            return {"status": "READONLY_PROJECTION", "source": "REAL_BACKEND",
                    "route": "/api/os-reverse/project",
                    "response_route": "/api/os-reverse/project",
                    "transmission_attempted": True,
                    "transmission_confirmed": True,
                    "transport_response_received": True,
                    "payload": payload,
                    "execution_authorized": False}

    trace = encode_trace_events([
        {"primitive": token, "source_ref": f"lab:os3:{token}",
         "payload": {"token": token}, "capture": "UNQUALIFIED_TEST_DECLARATION"}
        for token in sorted(IR_TOKENS)
    ], source_ref="lab:actual-os3-route")
    result = project_verified_ir_to_os3_readonly(
        trace, text="readonly structural graph", client=HistoricalRouteClient())
    assert result["transmission_confirmed"] is True
    assert result["projection_consumed"] is True
    assert result["projection_consumption_status"] == \
        "PRODUCER_ACKNOWLEDGED_DIGEST"
    assert result["consumed_ir_sha256"] == trace["ir_sha256"]
    assert result["payload"]["ir_structural_consumption"][
        "provenance_reauthenticated"] is False
    assert result["payload"]["ir_structural_consumption"][
        "execution_performed"] is False


def test_historical_os3_route_refuses_graph_with_valid_graph_hash_but_wrong_ir_hash():
    historical_root = os.environ.get("P1_HISTORICAL_OS3_ROOT",
        r"C:\Users\User\Downloads\G575_OBSIDURE_PC2_VERIFY")
    trace = encode_trace_events([
        {"primitive": "EVENT", "source_ref": "lab:event", "payload": {"x": 1},
         "capture": "UNQUALIFIED_TEST_DECLARATION"}
    ], source_ref="lab:tamper-os3")
    graph = trace_to_operation_graph(trace)
    graph["nodes"][0]["payload"]["x"] = 2
    graph_body = {key: value for key, value in graph.items() if key != "graph_sha256"}
    graph["graph_sha256"] = hashlib.sha256(json.dumps(
        graph_body, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()
    code = (
        "import asyncio,json,sys; "
        f"sys.path.insert(0,{historical_root!r}); "
        "from apps.obsidia_api.routes.os_trad_ir_reverse import "
        "OSReverseProjectRequest,os_reverse_project; "
        "p=json.load(sys.stdin); "
        "r=asyncio.run(os_reverse_project(OSReverseProjectRequest(**p))); "
        "print(json.dumps(r,ensure_ascii=False))"
    )
    output = subprocess.run([sys.executable, "-c", code],
        input=json.dumps({"text": "tampered", "ir_candidate": {
            "intent": "analysis", "verified_ir_sha256": trace["ir_sha256"],
            "structural_projection": graph}}), text=True, capture_output=True,
        check=True)
    response = json.loads(output.stdout)
    assert response["structural_projection_consumed"] is False
    assert response["ir_structural_consumption"]["status"] == \
        "REFUSED_INVALID_IR_GRAPH"
    assert response["ir_structural_consumption"]["reason"] == \
        "IR_GRAPH_SOURCE_TRACE_DIGEST_MISMATCH"
    assert response["allowed_to_act"] is False
    assert response["real_action"] is False
    assert response["decision_authority"] == "KX108_ONLY"


def test_tampered_ir_stays_hold_and_never_reaches_os3_client():
    class Client:
        def project_readonly(self, *args, **kwargs):
            raise AssertionError("unverified IR reached OS3")

    ir = encode_value_to_ir({"status": "observed"})
    ir["nodes"][-1]["value"] = "tampered"
    result = project_verified_ir_to_os3_readonly(ir, text="projection", client=Client())
    assert result["status"] == "HOLD"
    assert result["input_ir_verified"] is not True
