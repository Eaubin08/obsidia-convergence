"""Approbations du Fondateur : confirmation au terminal, aucune autorité, aucun secret."""
from __future__ import annotations

from pathlib import Path
import sys

from fastapi.testclient import TestClient

_APPS_DIR = Path(__file__).resolve().parents[2]
if str(_APPS_DIR) not in sys.path:
    sys.path.insert(0, str(_APPS_DIR))

from p1_governance_console.backend.api import create_app
from p1_governance_console.cli import obsidia_p1


class _LoopbackClient:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            scope["client"] = ("127.0.0.1", 49152)
        await self.app(scope, receive, send)


def _client(tmp_path):
    return TestClient(_LoopbackClient(create_app(db_path=tmp_path / "registry.sqlite")), base_url="http://localhost:8413")


def _create(client, subject="Autoriser un essai"):
    res = client.post("/api/v16/approvals", json={"environment": "FOUNDER", "subject": subject, "details": "détail"})
    assert res.status_code == 200, res.text
    return res.json()["approval"]


def test_client_space_cannot_use_approvals(tmp_path):
    client = _client(tmp_path)
    assert client.post("/api/v16/approvals", json={"environment": "CLIENT", "subject": "x"}).status_code == 403
    assert client.get("/api/v16/approvals", params={"environment": "CLIENT"}).status_code == 403


def test_created_request_hides_nonce_and_claims_no_authority(tmp_path):
    client = _client(tmp_path)
    item = _create(client)
    assert "nonce" not in item and item["status"] == "PENDING"
    assert item["authority"] == "NONE" and item["cryptographic_signature"] is False and item["real_client_effect"] is False
    listed = client.get("/api/v16/approvals", params={"environment": "FOUNDER"}).json()
    assert all("nonce" not in a for a in listed["approvals"])


def test_wrong_code_is_refused_and_right_code_is_recorded_once(tmp_path):
    client = _client(tmp_path)
    item = _create(client)
    challenge = client.get(f"/api/v16/approvals/{item['id']}/challenge", params={"environment": "FOUNDER"}).json()
    bad = client.post(f"/api/v16/approvals/{item['id']}/confirm", json={"environment": "FOUNDER", "decision": "APPROVE", "typed": "APPROUVER 000000"})
    assert bad.status_code == 403
    assert client.get("/api/v16/approvals", params={"environment": "FOUNDER"}).json()["approvals"][0]["status"] == "PENDING"
    wrong_verb = client.post(f"/api/v16/approvals/{item['id']}/confirm", json={"environment": "FOUNDER", "decision": "APPROVE", "typed": f"REFUSER {challenge['nonce']}"})
    assert wrong_verb.status_code == 403
    ok = client.post(f"/api/v16/approvals/{item['id']}/confirm", json={"environment": "FOUNDER", "decision": "APPROVE", "typed": f"APPROUVER {challenge['nonce']}"})
    assert ok.status_code == 200 and ok.json()["approval"]["status"] == "CONFIRMED"
    again = client.post(f"/api/v16/approvals/{item['id']}/confirm", json={"environment": "FOUNDER", "decision": "APPROVE", "typed": f"APPROUVER {challenge['nonce']}"})
    assert again.status_code == 409
    assert client.get(f"/api/v16/approvals/{item['id']}/challenge", params={"environment": "FOUNDER"}).status_code == 409


def test_refusal_and_empty_subject(tmp_path):
    client = _client(tmp_path)
    assert client.post("/api/v16/approvals", json={"environment": "FOUNDER", "subject": "  "}).status_code == 422
    item = _create(client)
    nonce = client.get(f"/api/v16/approvals/{item['id']}/challenge", params={"environment": "FOUNDER"}).json()["nonce"]
    res = client.post(f"/api/v16/approvals/{item['id']}/confirm", json={"environment": "FOUNDER", "decision": "REFUSE", "typed": f"REFUSER {nonce}"})
    assert res.json()["approval"]["status"] == "REFUSED"


def test_cli_cancel_records_nothing_and_confirm_works(tmp_path, monkeypatch):
    client = _client(tmp_path)
    item = _create(client)

    def caller(_env, method, path, body=None):
        res = client.request(method, path, json=body)
        assert res.status_code == 200, res.text
        return res.json()

    args = obsidia_p1.build_parser().parse_args(["--espace", "fondateur", "approuver", item["id"]])
    monkeypatch.setattr("builtins.input", lambda _prompt="": "")
    obsidia_p1.cmd_approuver(caller, "FOUNDER", args)
    assert client.get("/api/v16/approvals", params={"environment": "FOUNDER"}).json()["approvals"][0]["status"] == "PENDING"
    nonce = client.get(f"/api/v16/approvals/{item['id']}/challenge", params={"environment": "FOUNDER"}).json()["nonce"]
    monkeypatch.setattr("builtins.input", lambda _prompt="": f"APPROUVER {nonce}")
    obsidia_p1.cmd_approuver(caller, "FOUNDER", args)
    assert client.get("/api/v16/approvals", params={"environment": "FOUNDER"}).json()["approvals"][0]["status"] == "CONFIRMED"

