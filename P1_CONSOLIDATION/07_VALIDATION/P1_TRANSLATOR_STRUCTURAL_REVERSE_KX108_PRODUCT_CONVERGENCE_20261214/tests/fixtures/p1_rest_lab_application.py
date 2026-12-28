"""Small FastAPI/OpenAPI lab app for read/write/event translation tests."""
from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel, Field

from obsidia_ir_trace_v1 import LabProbe


class IncrementRequest(BaseModel):
    amount: int = Field(ge=1, le=5)


def create_lab_app(probe: LabProbe) -> tuple[FastAPI, dict[str, Any]]:
    state: dict[str, Any] = {"counter": 0, "revision": 0}
    app = FastAPI(title="P1 structural translation lab", version="1.0")

    @app.middleware("http")
    async def observe_http_exchange(request, call_next):
        probe.emit("EVENT", source_ref="lab:http:request",
                   payload={"method": request.method, "path": request.url.path,
                            "stage": "request_received"})
        response = await call_next(request)
        probe.emit("EVENT", source_ref="lab:http:response",
                   payload={"method": request.method, "path": request.url.path,
                            "status_code": response.status_code,
                            "stage": "response_returned"})
        return response

    @app.get("/state")
    async def get_state():
        snapshot = dict(state)
        probe.emit("READ", source_ref="lab:state:read",
                   payload={"value": snapshot})
        return snapshot

    @app.post("/increment")
    async def increment(request: IncrementRequest):
        before = dict(state)
        probe.emit("STATE", source_ref="lab:state:before",
                   payload={"value": before})
        state["counter"] += request.amount
        state["revision"] += 1
        after = dict(state)
        probe.emit("WRITE", source_ref="lab:state:write",
                   payload={"before": before, "after": after,
                            "request_amount": request.amount})
        probe.emit("VALUE", source_ref="lab:response:value",
                   payload={"counter": after["counter"],
                            "revision": after["revision"]})
        probe.emit("EVENT", source_ref="lab:state:changed",
                   payload={"before": before, "after": after})
        return {"before": before, "after": after}

    return app, state
