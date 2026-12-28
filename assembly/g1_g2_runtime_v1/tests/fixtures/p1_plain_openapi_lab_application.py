"""Ordinary FastAPI lab application with no Obsidia-specific instrumentation."""
from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel, Field


class PlainIncrementRequest(BaseModel):
    amount: int = Field(ge=1, le=3)


def create_plain_app() -> tuple[FastAPI, dict[str, Any]]:
    state: dict[str, Any] = {"counter": 0, "revision": 0}
    app = FastAPI(title="Uninstrumented HTTP lab", version="1.0")

    @app.get("/items/{item_id}")
    async def read_item(item_id: str, include_revision: bool = True):
        value = {"item_id": item_id, "counter": state["counter"]}
        if include_revision:
            value["revision"] = state["revision"]
        return value

    @app.post("/items/{item_id}/increment")
    async def increment_item(item_id: str, request: PlainIncrementRequest):
        before = dict(state)
        state["counter"] += request.amount
        state["revision"] += 1
        return {"item_id": item_id, "before": before, "after": dict(state)}

    return app, state
