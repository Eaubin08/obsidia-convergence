from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

from scripts.obsidia_caisson_vide_v1 import ProvisionalExperienceStore
from scripts.obsidia_os_authority_bindings_v1 import bind_mcp_capability_observation
from scripts.obsidia_constitutional_jurisdiction_v1 import (
    build_action_effect_record,
    prepare_active_hold_request_from_signal,
    prepare_passive_signal,
    route_passive_signal_to_sigma,
    verify_action_effect_record,
)


def _context(*, capability: str, action: str = "action:invoke_mcp_tool") -> dict:
    return {
        "actor_ref": "actor:fixture", "declared_identity_ref": None,
        "identity_state": "NOT_REQUIRED", "identity_evidence_refs": [],
        "function_ref": "function:tool_consumer", "active_hat_ref": "hat:tool_consumer",
        "jurisdiction_ref": "jurisdiction:fixture", "domain_ref": "domain:fixture",
        "requested_action_ref": action, "capability_ref": capability,
        "habilitation_ref": None, "provenance_ref": "provenance:fixture",
        "information_class": "PUBLIC", "purpose_ref": "purpose:fixture",
        "obligation_refs": ["obligation:no_unapproved_action"],
        "limit_refs": ["limit:no_execution_without_resolver"],
        "competent_authority_ref": None, "evidence_refs": [],
    }


def test_caisson_consumes_representation_referent_correction_and_context_review_candidates():
    result = ProvisionalExperienceStore().ingest_untrusted({
        "observation": "fixture", "declared_representation_class": "INDEPENDENTLY_VERIFIED",
        "referent_types": {"belief": "BELIEF", "physical": "PHYSICAL_FACT"},
        "error_correction_candidate": {
            "correction_ref": "correction:fixture", "evidence_refs": ["sha256:correction"]},
        "contextual_review_candidate": {
            "context_ref": "context:fixture",
            "referents": {"jurisdiction": ["jurisdiction:fixture"], "actor": ["actor:fixture"]},
            "required_axes": ["jurisdiction", "actor"],
            "jurisdiction_ref": "jurisdiction:fixture", "authority_ref": "authority:fixture",
            "policy_version_ref": "policy:fixture:v1",
        },
    }, source_id="r07d-fixture")
    assert result["status"] == "CONFINED_PROVISIONAL"
    assert result["representation_classification"]["declared_class"] == "DECLARED_CLAIM"
    assert result["representation_classification"]["input_claimed_class"] == "INDEPENDENTLY_VERIFIED"
    assert result["representation_classification"]["truth_inferred_from_label"] is False
    assert result["representation_classification"]["independent_verification_consumed"] is False
    assert result["referent_boundary"]["cross_type_equivalence_inferred"] is False
    assert result["error_correction_candidate"]["status"] == "CORRECTION_CANDIDATE_RECORDED"
    assert result["error_correction_candidate"]["fault_assigned"] is False
    assert result["contextual_review_candidate"]["status"] == "CONTEXT_BOUND_REVIEW_CANDIDATE"
    assert result["contextual_review_candidate"]["authority_verified"] is False
    assert result["contextual_review_candidate"]["execution_authorized"] is False
    assert result["native_memory_written"] is False


def test_caisson_rejects_malformed_referent_or_correction_request_before_storing():
    store = ProvisionalExperienceStore()
    bad_referents = store.ingest_untrusted({"observation": "fixture",
        "referent_types": {"claim": "UNSUPPORTED"}}, source_id="r07d-bad-referent")
    assert bad_referents["status"] == "HOLD"
    assert bad_referents["reason"] == "REFERENT_TYPE_UNKNOWN"
    bad_correction = store.ingest_untrusted({"observation": "fixture",
        "error_correction_candidate": {"correction_ref": "correction:fixture", "evidence_refs": []}},
        source_id="r07d-bad-correction")
    assert bad_correction["status"] == "HOLD"
    assert bad_correction["reason"] == "ERROR_CORRECTION_EVIDENCE_MISSING"
    assert not store.experiences


def test_action_effect_record_integrity_is_rechecked_by_native_consumer_contract():
    record = build_action_effect_record(
        actor_ref="actor:integrity", action_ref="action:review",
        declared_intent_ref="intent:review", direct_effect_refs=["effect:direct"],
        indirect_effect_refs=["effect:indirect"], evidence_refs=["proof:fixture"],
        necessity_state="UNKNOWN", proportionality_state="UNKNOWN")
    verified = verify_action_effect_record(record)
    assert verified["status"] == "ACTION_EFFECT_RECORD_INTEGRITY_VERIFIED"
    assert verified["facts_authenticated"] is False
    assert verified["authority_authenticated"] is False
    assert verified["execution_authorized"] is False

    altered = dict(record, direct_effect_refs=["effect:substituted"])
    rejected = verify_action_effect_record(altered)
    assert rejected["status"] == "HOLD"
    assert rejected["reason"] == "ACTION_EFFECT_RECORD_INTEGRITY_FAILURE"


def test_org_action_context_is_consumed_by_cognitive_bridge_but_unresolved_authority_holds(tmp_path):
    from scripts.obsidia_cognitive_runtime_bridge_v1 import run_isolated_cognitive_p1_pipeline

    output = run_isolated_cognitive_p1_pipeline(
        {"observation": "organization review fixture"}, isolated_m1_root=tmp_path,
        source_id="r07d-org",
        operation_context={
            "actor_ref": "actor:org", "declared_identity_ref": None,
            "identity_state": "DECLARED_UNVERIFIED", "identity_evidence_refs": [],
            "function_ref": "function:review", "active_hat_ref": "hat:review",
            "jurisdiction_ref": "jurisdiction:org:fixture", "domain_ref": "domain:org",
            "requested_action_ref": "action:organization_review", "capability_ref": "capability:review",
            "habilitation_ref": None, "provenance_ref": "provenance:fixture",
            "information_class": "ORGANIZATION_CONFIDENTIAL", "purpose_ref": "purpose:review",
            "obligation_refs": ["obligation:record_reasons"], "limit_refs": ["limit:no_individual_override"],
            "competent_authority_ref": "authority:org", "evidence_refs": ["evidence:org"],
        },
        organization_action_context={
            "organization": {
                "organization_ref": "org:fixture", "organization_jurisdiction": "jurisdiction:org:fixture",
                "functions": ["function:review"], "rights": ["operation:review"],
                "duties": ["duty:record_reasons"], "limits": ["limit:no_individual_override"],
            },
            "review": {
                "operation": "operation:review", "target_jurisdiction": "jurisdiction:org:fixture",
                "affected_individual_ref": "person:fixture", "evidence_refs": ["evidence:review"],
                "actor_ref": "org:fixture", "action_ref": "action:review",
                "direct_effect_refs": ["effect:review"], "indirect_effect_refs": [],
                "causal_contributions": [{"actor_ref": "org:manager", "causal_role": "conditions_set",
                                           "evidence_refs": ["evidence:conditions"]}],
            },
        })
    assert output["status"] == "HOLD"
    assert output["reason"] == "JURISDICTION_REQUIRES_TRUSTED_RESOLVER"
    assert output["organization_review_candidate"]["status"] == "ORGANIZATION_ACTION_REVIEW_CANDIDATE_NOT_AUTHORIZED"
    assert output["organization_review_candidate"]["execution_authorized"] is False
    assert output["provisional_experience_created"] is False


def test_passive_signal_flows_to_sigma_and_prepares_but_never_opens_native_hold():
    signal = prepare_passive_signal(
        signal_id="signal:r07d-fixture", source_ref="source:fixture",
        jurisdiction_ref="jurisdiction:fixture", subject_ref="subject:fixture",
        evidence_refs=["sha256:evidence"], source_kind="EXTERNAL")
    sigma = route_passive_signal_to_sigma(signal)
    request = prepare_active_hold_request_from_signal(
        signal=signal, mission_id="mission:fixture", reason="reason:review_required",
        question_for_human="question:review_trigger", native_hold_type="SECURITY_OR_PROTECTED_BOUNDARY",
        trigger_claim="trigger:fixture", evidence_refs=["sha256:trigger-claim"])
    assert sigma["advisory_only"] is True
    assert sigma["can_decide"] is False
    assert request["status"] == "PREPARED_ACTIVE_HOLD_REQUEST_PENDING_VERIFICATION"
    assert request["native_contract_ref"] == "obsidia_bounded_mission_v0.open_mission_hold"
    assert request["trigger_independently_verified"] is False
    assert request["competent_authority_verified"] is False
    assert request["native_hold_opened"] is False
    assert request["native_write_performed"] is False
    assert set(request["activation_blockers"]) == {
        "INDEPENDENT_TRIGGER_VERIFICATION_MISSING",
        "COMPETENT_AUTHORITY_OR_ARCHITECTURAL_MANDATE_UNVERIFIED",
    }


def test_os2_real_mcp_matrix_result_is_context_gated_and_never_permission(tmp_path):
    producer_root = Path(r"C:/Users/User/Downloads/G575_OBSIDURE_PC2_VERIFY")
    source = producer_root / "periphery/mcp/mcp_permission_matrix.py"
    route_source = producer_root / "apps/obsidia_api/routes/periphery_ops.py"
    dependency = producer_root / "periphery/workflow_governance_readonly/integration/brody_workflow_governance_snapshot_adapter.py"
    if not (source.is_file() and route_source.is_file() and dependency.is_file()):
        pytest.skip(
            "PC2 OS2 authentic producer/dependency is unavailable on PC1; "
            "no substitute endpoint is permitted"
        )
    assert source.is_file() and route_source.is_file(), "The user-designated OS2 producer is absent"
    assert dependency.is_file(), "The authentic historical route dependency is absent"
    sys.dont_write_bytecode = True
    route_text = route_source.read_text(encoding="utf-8")
    assert "@router.post(\"/interface/mcp-access\")" in route_text
    assert "async def periphery_mcp_access(body: MCPPayload):" in route_text
    assert "access = evaluate_tool_access(body.tool_name, body.has_permission)" in route_text
    script = r'''import json, socket, sys, threading, time, urllib.request
from fastapi import FastAPI
import uvicorn
from apps.obsidia_api.routes.periphery_ops import router
app = FastAPI(); app.include_router(router)
sock = socket.socket(); sock.bind(("127.0.0.1", 0)); port = sock.getsockname()[1]; sock.close()
server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port,
    log_level="critical", access_log=False))
thread = threading.Thread(target=server.run, daemon=True); thread.start()
try:
    deadline = time.time() + 8
    while not server.started and time.time() < deadline:
        if not thread.is_alive(): raise RuntimeError("OS2_LOOPBACK_SERVER_EXITED")
        time.sleep(0.05)
    if not server.started: raise RuntimeError("OS2_LOOPBACK_SERVER_START_TIMEOUT")
    req = urllib.request.Request(f"http://127.0.0.1:{port}/api/periphery/interface/mcp-access",
        data=json.dumps({"tool_name":"write_file","has_permission":True}).encode(),
        headers={"Content-Type":"application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=3) as response:
        print(response.read().decode("utf-8"))
finally:
    server.should_exit = True; thread.join(timeout=5)
    if thread.is_alive(): raise RuntimeError("OS2_LOOPBACK_SERVER_DID_NOT_STOP")
'''
    route_result = subprocess.run([sys.executable, "-B", "-c", script], capture_output=True,
        text=True, timeout=30, cwd=str(producer_root), env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    assert route_result.returncode == 0, route_result.stderr or route_result.stdout
    native_route = json.loads(route_result.stdout.strip().splitlines()[-1])
    assert native_route["source"] == "REAL_BACKEND"
    assert native_route["decision_authority"] == "KX108_ONLY"
    assert native_route["real_action"] is False
    access = {key: native_route[key] for key in (
        "tool_name", "risk_level", "access_granted", "permission_required", "reason")}
    assert access == {
        "tool_name": "write_file", "risk_level": "HIGH", "access_granted": True,
        "permission_required": True, "reason": "ACCESS_GRANTED_WITH_PERMISSION",
    }
    blocked = bind_mcp_capability_observation(
        native_access_result=access, actor_ref="actor:fixture", operation_ref="operation:write_file",
        provenance_ref="provenance:G575-MCP", constitutional_context=None)
    assert blocked["status"] == "HOLD"
    assert blocked["permission_granted"] is False
    assert blocked["execution_authorized"] is False
    context = _context(capability="capability:mcp:write_file")
    held = bind_mcp_capability_observation(
        native_access_result=access, actor_ref="actor:fixture", operation_ref="operation:write_file",
        provenance_ref="provenance:G575-MCP", constitutional_context=context)
    assert held["status"] == "HOLD"
    assert held["reason"] == "JURISDICTION_REQUIRES_TRUSTED_RESOLVER"
    assert held["permission_granted"] is False
    assert held["native_capability_result"]["access_granted"] is True


def test_os3_p1_client_calls_authentic_historical_producer_in_loopback_confinement():
    runtime = Path(__file__).resolve().parents[2]
    producer_root = Path(r"C:/Users/User/Downloads/G575_OBSIDURE_PC2_VERIFY")
    route_file = producer_root / "apps/obsidia_api/routes/os_trad_ir_reverse.py"
    client_file = runtime / "periphery/agents/agent_obsidure.py"
    if not route_file.is_file():
        pytest.skip(
            "PC2 OS3 authentic historical producer is unavailable on PC1; "
            "no substitute endpoint is permitted"
        )
    assert route_file.is_file() and client_file.is_file()
    script = r'''import importlib.util, json, socket, sys, threading, time
from pathlib import Path
sys.dont_write_bytecode = True
producer_root = Path(r"C:/Users/User/Downloads/G575_OBSIDURE_PC2_VERIFY")
client_file = Path(sys.argv[1])
sys.path.insert(0, str(producer_root))
from fastapi import FastAPI
import uvicorn
from apps.obsidia_api.routes.os_trad_ir_reverse import router
app = FastAPI()
app.include_router(router)
sock = socket.socket(); sock.bind(("127.0.0.1", 0)); port = sock.getsockname()[1]; sock.close()
server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="critical", access_log=False))
thread = threading.Thread(target=server.run, daemon=True); thread.start()
try:
    deadline = time.time() + 8
    while not server.started and time.time() < deadline:
        if not thread.is_alive(): raise RuntimeError("OS3_LOOPBACK_SERVER_EXITED")
        time.sleep(0.05)
    if not server.started: raise RuntimeError("OS3_LOOPBACK_SERVER_START_TIMEOUT")
    spec = importlib.util.spec_from_file_location("p1_agent_obsidure_r07d", client_file)
    module = importlib.util.module_from_spec(spec); sys.modules[spec.name] = module; spec.loader.exec_module(module)
    client = module.OSTradClient(api_base=f"http://127.0.0.1:{port}", timeout=2)
    result = client.translate_and_build_ir(
        "Hello, what does this read-only observation mean?", session_id="r07d-os3-loopback")
    from obsidia_ir_l2_v1 import encode_value_to_ir
    from obsidia_ir_trace_v1 import project_verified_ir_to_os3_readonly
    reverse = project_verified_ir_to_os3_readonly(
        encode_value_to_ir({"observed": "read-only lab state"}),
        text="Hello, what does this read-only observation mean?", client=client)
    print(json.dumps({"source": result.source, "language": result.detected_language,
        "intent": result.intent, "constraints": result.constraints,
        "risk_flags": result.risk_flags, "contradictions": result.contradictions,
        "reverse_status": reverse["status"], "reverse_source": reverse["source"],
        "reverse_route": reverse.get("route"),
        "transmission_attempted": reverse.get("transmission_attempted"),
        "transmission_confirmed": reverse.get("transmission_confirmed"),
        "response_received": reverse.get("response_received"),
        "projection_consumed": reverse.get("projection_consumed"),
        "input_ir_verified": reverse.get("input_ir_verified"),
        "structural_projection_forwarded": reverse.get("structural_projection_forwarded"),
        "raw_ir_envelope_forwarded": reverse.get("raw_ir_envelope_forwarded"),
        "historical_os3_performs_structural_inverse": reverse.get("historical_os3_performs_structural_inverse"),
        "structural_projection": reverse.get("structural_projection")}))
finally:
    server.should_exit = True
    thread.join(timeout=5)
    if thread.is_alive(): raise RuntimeError("OS3_LOOPBACK_SERVER_DID_NOT_STOP")
'''
    result = subprocess.run([sys.executable, "-c", script, str(client_file)],
                            capture_output=True, text=True, timeout=30,
                            cwd=str(runtime), env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    assert result.returncode == 0, result.stderr or result.stdout
    output = json.loads(result.stdout.strip().splitlines()[-1])
    assert output["source"] == "REAL_BACKEND"
    assert output["language"] == "en"
    assert "READONLY" in output["constraints"]
    assert "ADVISORY_ONLY" in output["constraints"]
    assert output["reverse_status"] == "READONLY_PROJECTION"
    assert output["reverse_source"] == "REAL_BACKEND"
    assert output["reverse_route"] == "/api/os-reverse/project"
    assert output["transmission_attempted"] is True
    assert output["transmission_confirmed"] is True
    assert output["response_received"] is True
    assert output["projection_consumed"] is False
    assert output["input_ir_verified"] is True
    assert output["structural_projection_forwarded"] is True
    assert output["raw_ir_envelope_forwarded"] is False
    assert output["historical_os3_performs_structural_inverse"] is False
    assert output["structural_projection"]["root_value"] == {
        "observed": "read-only lab state"}
