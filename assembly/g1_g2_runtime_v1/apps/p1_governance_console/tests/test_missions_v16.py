"""Missions du projet : déclaratives, Fondateur seulement, statuts bornés."""
from __future__ import annotations

from pathlib import Path
import sys

from fastapi.testclient import TestClient

_APPS_DIR = Path(__file__).resolve().parents[2]
if str(_APPS_DIR) not in sys.path:
    sys.path.insert(0, str(_APPS_DIR))

from p1_governance_console.backend.api import create_app


class _Loopback:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            scope["client"] = ("127.0.0.1", 49152)
        await self.app(scope, receive, send)


def _client(tmp_path):
    return TestClient(_Loopback(create_app(db_path=tmp_path / "registry.sqlite")), base_url="http://localhost:8413")


def test_client_space_has_no_missions(tmp_path):
    c = _client(tmp_path)
    assert c.get("/api/v16/missions", params={"environment": "CLIENT"}).status_code == 403
    assert c.post("/api/v16/missions", json={"environment": "CLIENT", "title": "x"}).status_code == 403


def test_create_move_edit_archive(tmp_path):
    c = _client(tmp_path)
    assert c.post("/api/v16/missions", json={"environment": "FOUNDER", "title": "  "}).status_code == 422
    m = c.post("/api/v16/missions", json={"environment": "FOUNDER", "title": "Brancher Brody", "details": "plus tard", "owner": "Etienne"}).json()["mission"]
    assert m["status"] == "TODO" and m["authority"] == "NONE" and m["id"].startswith("MIS-")
    assert c.post(f"/api/v16/missions/{m['id']}", json={"environment": "FOUNDER", "status": "DOING"}).json()["mission"]["status"] == "DOING"
    assert c.post(f"/api/v16/missions/{m['id']}", json={"environment": "FOUNDER", "status": "INVENTÉ"}).status_code == 422
    assert c.post(f"/api/v16/missions/{m['id']}", json={"environment": "FOUNDER", "title": ""}).status_code == 422
    assert c.post(f"/api/v16/missions/{m['id']}", json={"environment": "FOUNDER", "handoff_id": "H-1", "title": "Brancher Brody (v2)"}).json()["mission"]["handoff_id"] == "H-1"
    assert c.post("/api/v16/missions/MIS-NOPE", json={"environment": "FOUNDER", "status": "DONE"}).status_code == 404
    listed = c.get("/api/v16/missions", params={"environment": "FOUNDER"}).json()
    assert [x["title"] for x in listed["missions"]] == ["Brancher Brody (v2)"] and listed["declarative"] is True
    c.post(f"/api/v16/missions/{m['id']}", json={"environment": "FOUNDER", "status": "ARCHIVED"})
    assert c.get("/api/v16/missions", params={"environment": "FOUNDER"}).json()["missions"] == []


def test_run_local_sends_instruction_only_and_marks_answer_unattested(tmp_path, monkeypatch):
    import json as _json
    from p1_governance_console.adapters import guide_v16
    sent = {}

    class R:
        def __init__(self, d):
            self.d = _json.dumps(d).encode()

        def read(self):
            return self.d

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake(req, timeout=0):
        url = req if isinstance(req, str) else req.full_url
        if url.endswith("/api/tags"):
            return R({"models": [{"name": "qwen2.5:7b-instruct"}]})
        sent["body"] = _json.loads(req.data.decode())
        return R({"message": {"content": "Fait. {\"summary\":\"ok\"}"}})

    monkeypatch.setattr(guide_v16.urllib.request, "urlopen", fake)
    c = _client(tmp_path)
    res = c.post("/api/v16/missions/run-local", json={"instruction": "Résume ceci"}).json()
    assert res["ok"] and res["attested"] is False and res["authority"] == "NONE" and res["actions"] is False
    assert [m["role"] for m in sent["body"]["messages"]] == ["system", "user"] and sent["body"]["stream"] is False
    assert c.post("/api/v16/missions/run-local", json={"instruction": " "}).json()["reason"] == "INSTRUCTION_REQUIRED"
    assert c.post("/api/v16/missions/run-local", json={"instruction": "x" * 12001}).json()["reason"] == "INSTRUCTION_TOO_LONG"
