from __future__ import annotations

import sys
import asyncio
import json
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests" / "fixtures"))

from fastapi.testclient import TestClient

from obsidia_ir_trace_v1 import LabProbe, capture_python_transition, verify_trace_ir
from p1_rest_lab_application import create_lab_app
from obsidia_http_openapi_adapter_v1 import capture_openapi_http_sequence
from p1_plain_openapi_lab_application import create_plain_app


def test_openapi_http_transition_is_captured_as_structure_without_domain_interpretation():
    probe = LabProbe()
    app, state = create_lab_app(probe)
    observed: dict[str, object] = {}

    def exercise_http_app():
        with TestClient(app) as client:
            openapi = client.get("/openapi.json").json()
            operation = openapi["paths"]["/increment"]["post"]
            observed["openapi_operation_id"] = operation["operationId"]
            observed["openapi_request_schema"] = operation["requestBody"]["content"]["application/json"]["schema"]
            probe.emit("VALUE", source_ref="lab:openapi:increment-contract",
                       payload={"operation_id": operation["operationId"],
                                "request_schema": observed["openapi_request_schema"],
                                "responses": operation["responses"]})
            initial = client.get("/state").json()
            result = client.post("/increment", json={"amount": 2})
            final = client.get("/state").json()
            observed["initial"] = initial
            observed["action_response"] = result.json()
            observed["final"] = final
            observed["http_status"] = result.status_code
        return dict(observed)

    result, ir = capture_python_transition(
        exercise_http_app, source_ref="lab:openapi-http-transition", probe=probe,
        profile_modules={__name__, "p1_rest_lab_application"})
    report = verify_trace_ir(ir)
    assert result["initial"] == {"counter": 0, "revision": 0}
    assert result["action_response"] == {
        "before": {"counter": 0, "revision": 0},
        "after": {"counter": 2, "revision": 1}}
    assert result["final"] == {"counter": 2, "revision": 1}
    assert result["http_status"] == 200
    assert "increment_increment_post" in result["openapi_operation_id"]
    assert state == {"counter": 2, "revision": 1}
    sources = {event["source_ref"] for event in ir["events"]}
    assert {"lab:http:request", "lab:http:response", "lab:state:read",
            "lab:state:before", "lab:state:write", "lab:state:changed",
            "lab:response:value", "lab:openapi:increment-contract"} <= sources
    assert report["structural_validation"] == "PASS"
    assert report["authenticity"] == "NOT_AUTHENTICATED"
    assert ir["authority"]["decision_authority"] == "KX108_ONLY"
    assert ir["authority"]["execution_authorized"] is False


def test_generic_openapi_adapter_observes_two_apps_without_handler_instrumentation():
    import httpx

    probe = LabProbe()
    specialized_app, specialized_state = create_lab_app(probe)
    plain_app, plain_state = create_plain_app()

    async def run_app(app, exchanges):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport,
                                     base_url="http://127.0.0.1") as client:
            # This is the application's generated OpenAPI document. No
            # endpoint or handler is patched by the P1 adapter.
            openapi = (await client.get("/openapi.json")).json()
            return await capture_openapi_http_sequence(
                client, openapi,
                exchanges, source_ref="lab:openapi-generic-sequence")

    specialized = asyncio.run(run_app(specialized_app, [
        {"method": "GET", "path": "/state", "source_ref": "lab:state:before"},
        {"method": "POST", "path": "/increment", "json": {"amount": 2},
         "source_ref": "lab:operation:increment"},
        {"method": "GET", "path": "/state", "source_ref": "lab:state:after"},
        {"method": "POST", "path": "/increment", "json": {"amount": 9},
         "source_ref": "lab:operation:rejected-input"},
    ]))
    plain = asyncio.run(run_app(plain_app, [
        {"method": "GET", "path": "/items/demo?include_revision=true",
         "source_ref": "lab:state:before"},
        {"method": "POST", "path": "/items/demo/increment", "json": {"amount": 2},
         "source_ref": "lab:operation:increment"},
        {"method": "GET", "path": "/items/demo?include_revision=true",
         "source_ref": "lab:state:after"},
        {"method": "POST", "path": "/items/demo/increment", "json": {"amount": 9},
         "source_ref": "lab:operation:rejected-input"},
    ]))

    for capture in (specialized, plain):
        assert capture["application_instrumentation_required"] is False
        assert capture["hidden_server_transformations_inferred"] is False
        assert capture["verification"]["structural_validation"] == "PASS"
        assert capture["ir"]["profile"] == "HTTPX_OPENAPI_LOCAL_CAPTURE_V1"
        assert {event["primitive"] for event in capture["ir"]["events"]} == {
            "CALL", "RETURN"}
        assert capture["ir"]["authority"]["decision_authority"] == "KX108_ONLY"
        assert capture["ir"]["authority"]["execution_authorized"] is False
        before = next(e for e in capture["ir"]["events"]
                      if e["source_ref"] == "lab:state:before"
                      and e["primitive"] == "RETURN")
        write = next(e for e in capture["ir"]["events"]
                     if e["source_ref"] == "lab:operation:increment"
                     and e["primitive"] == "CALL")
        after = next(e for e in capture["ir"]["events"]
                     if e["source_ref"] == "lab:state:after"
                     and e["primitive"] == "RETURN")
        assert before["sequence"] < write["sequence"] < after["sequence"]
        assert write["payload"]["operation_id"]
        assert write["payload"]["request_body"] == {"amount": 2}
        assert write["payload"]["request_body_contract"]["content"][
            "application/json"]["schema"]["$ref"]
        if capture is plain:
            assert write["payload"]["path_parameters"] == {"item_id": "demo"}
            before_call = next(e for e in capture["ir"]["events"]
                               if e["source_ref"] == "lab:state:before"
                               and e["primitive"] == "CALL")
            assert before_call["payload"]["parameters"]["query"] == {
                "include_revision": "true"}
        assert write["payload"]["response_contracts"]["200"]["description"]
        assert after["payload"]["response_body"]["counter"] == 2
        rejected = next(e for e in capture["ir"]["events"]
                        if e["source_ref"] == "lab:operation:rejected-input"
                        and e["primitive"] == "RETURN")
        assert rejected["payload"]["status_code"] == 422
        assert rejected["payload"]["http_status_is_error_class"] is True

    assert specialized_state["counter"] == 2
    assert plain_state["counter"] == 2
    # The second application has no LabProbe and still yields the same
    # structural request/response capture through HTTPX/OpenAPI.
    assert not hasattr(plain_app, "state_probe")


def test_generic_openapi_adapter_refuses_remote_target_before_sending():
    import httpx

    from obsidia_http_openapi_adapter_v1 import OpenAPIAdapterError

    async def verify_refusal():
        async with httpx.AsyncClient(base_url="https://api.example.invalid") as client:
            with pytest.raises(OpenAPIAdapterError, match="HTTP_TARGET_NOT_LOCAL_LAB"):
                await capture_openapi_http_sequence(
                    client, {"openapi": "3.1.0", "paths": {"/state": {
                        "get": {"operationId": "read_state", "responses": {"200": {
                            "description": "ok"}}}}}},
                    [{"method": "GET", "path": "/state",
                      "source_ref": "test:remote-refusal"}],
                    source_ref="test:remote-refusal")

    asyncio.run(verify_refusal())


def test_transport_error_is_attributed_to_current_operation_and_later_is_not_executed():
    import httpx

    async def verify():
        async def handler(request):
            if request.url.path == "/bad":
                raise httpx.ConnectError("lab disconnected", request=request)
            return httpx.Response(200, json={"ok": True})

        document = {"openapi": "3.1.0", "paths": {
            f"/{name}": {"get": {"operationId": name,
                                   "responses": {"200": {"description": "ok"}}}}
            for name in ("good", "bad", "later")}}
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler),
                                     base_url="http://127.0.0.1") as client:
            return await capture_openapi_http_sequence(
                client, document,
                [{"method": "GET", "path": "/good", "source_ref": "op:good"},
                 {"method": "GET", "path": "/bad", "source_ref": "op:bad"},
                 {"method": "GET", "path": "/later", "source_ref": "op:later"}],
                source_ref="test:transport-attribution")

    capture = asyncio.run(verify())
    states = {item["source_ref"]: item["status"]
              for item in capture["operation_statuses"]}
    assert states == {"op:good": "COMPLETED_RESPONSE",
                      "op:bad": "TRANSPORT_FAILED",
                      "op:later": "NOT_EXECUTED"}
    stages = {item["source_ref"]: item["stages"]
              for item in capture["operation_statuses"]}
    assert stages["op:good"] == ["PREPARED", "ATTEMPTED", "REQUEST_OBSERVED",
                                  "COMPLETED_RESPONSE"]
    assert stages["op:bad"] == ["PREPARED", "ATTEMPTED", "REQUEST_OBSERVED",
                                 "TRANSPORT_FAILED"]
    assert stages["op:later"] == ["NOT_EXECUTED"]
    error = next(event for event in capture["ir"]["events"]
                 if event["primitive"] == "ERROR")
    assert error["source_ref"] == "op:bad"
    assert "op:later" not in {event["source_ref"] for event in capture["ir"]["events"]}


def test_sensitive_query_url_and_json_payload_values_are_redacted_with_loss_markers():
    import httpx

    async def verify():
        async def handler(request):
            return httpx.Response(200, json={"credential": "RESPONSE_SECRET",
                                             "kept": "structure"})

        document = {"openapi": "3.1.0", "paths": {
            "/good": {"post": {"operationId": "good", "responses": {
                "200": {"description": "ok"}}}}}}
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler),
                                     base_url="http://127.0.0.1") as client:
            return await capture_openapi_http_sequence(
                client, document,
                [{"method": "POST", "path": "/good?token=LAB_TEST_ONLY&view=full",
                  "json": {"api_token": "BODY_SECRET", "item": {"name": "x"}},
                  "source_ref": "op:private"}],
                source_ref="test:privacy")

    capture = asyncio.run(verify())
    call = next(event for event in capture["ir"]["events"]
                if event["primitive"] == "CALL")
    returned = next(event for event in capture["ir"]["events"]
                    if event["primitive"] == "RETURN")
    serialized = json.dumps(capture["ir"], sort_keys=True)
    assert "LAB_TEST_ONLY" not in serialized
    assert "BODY_SECRET" not in serialized
    assert "RESPONSE_SECRET" not in serialized
    assert call["payload"]["parameters"]["query"]["token"] == {
        "omitted": "SENSITIVE_VALUE"}
    assert call["payload"]["parameters"]["query"]["view"] == "full"
    assert "token=%5BREDACTED%5D" in call["payload"]["url"]
    assert "token=%5BREDACTED%5D" in returned["payload"]["url"]
    assert call["payload"]["request_body"]["api_token"] == {
        "omitted": "SENSITIVE_VALUE"}
    assert returned["payload"]["response_body"]["credential"] == {
        "omitted": "SENSITIVE_VALUE"}
    assert "BODY_FIELD_REDACTED:api_token" in call["payload"]["redaction_and_loss"]
