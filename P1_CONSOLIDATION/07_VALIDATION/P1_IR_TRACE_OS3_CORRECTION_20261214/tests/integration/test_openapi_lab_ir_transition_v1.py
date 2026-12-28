from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests" / "fixtures"))

from fastapi.testclient import TestClient

from obsidia_ir_trace_v1 import LabProbe, capture_python_transition, verify_trace_ir
from p1_rest_lab_application import create_lab_app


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
