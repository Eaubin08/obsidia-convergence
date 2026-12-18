"""Exécution de processus en lecture seule : ordre, refus, historique. Aucun appel externe."""
from __future__ import annotations

from pathlib import Path
import sys

from fastapi.testclient import TestClient

_APPS_DIR = Path(__file__).resolve().parents[2]
if str(_APPS_DIR) not in sys.path:
    sys.path.insert(0, str(_APPS_DIR))

from p1_governance_console.backend.api import create_app


class _LoopbackClient:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            scope["client"] = ("127.0.0.1", 49152)
        await self.app(scope, receive, send)


def _client(tmp_path):
    return TestClient(_LoopbackClient(create_app(db_path=tmp_path / "registry.sqlite")), base_url="http://localhost:8413")


def _workflow(client, nodes, edges):
    created = client.post("/api/v13/nova/workflows", json={"name": "Essai", "objective": "Lecture"})
    assert created.status_code == 200, created.text
    wid = created.json()["workflow"]["id"]
    saved = client.post(f"/api/v13/nova/workflows/{wid}", json={"name": "Essai", "objective": "Lecture", "graph_nodes": nodes, "graph_edges": edges})
    assert saved.status_code == 200, saved.text
    return wid


def _node(node_id, label):
    return {"node_id": node_id, "label": label, "capability_id": "", "agent_id": "", "responsible": "", "condition": "", "inputs": "", "outputs": ""}


def test_run_follows_edge_order_records_history_and_has_no_real_effect(tmp_path):
    client = _client(tmp_path)
    wid = _workflow(client, [_node("a", "Premier"), _node("b", "Second")], [{"edge_id": "e1", "source": "b", "target": "a", "condition": ""}])
    run = client.post(f"/api/v16/workflows/{wid}/run", json={"environment": "CLIENT"}).json()["run"]
    assert [s["label"] for s in run["steps"]] == ["Second", "Premier"]
    assert all(s["status"] == "SKIPPED" for s in run["steps"])
    assert run["real_client_effect"] is False and run["mode"] == "READ_ONLY" and run["authority"] == "NONE"
    assert run["outcome"] == "INCOMPLETE"  # rien n'a été réellement lu : pas présenté comme réussi
    runs = client.get(f"/api/v16/workflows/{wid}/runs?environment=CLIENT").json()["runs"]
    assert len(runs) == 1 and runs[0]["run_id"] == run["run_id"]


def test_run_refuses_loops_empty_unknown_and_founder(tmp_path):
    client = _client(tmp_path)
    loop = _workflow(client, [_node("a", "A"), _node("b", "B")], [
        {"edge_id": "e1", "source": "a", "target": "b", "condition": ""}, {"edge_id": "e2", "source": "b", "target": "a", "condition": ""}])
    assert client.post(f"/api/v16/workflows/{loop}/run", json={"environment": "CLIENT"}).status_code == 422
    empty = _workflow(client, [], [])
    assert client.post(f"/api/v16/workflows/{empty}/run", json={"environment": "CLIENT"}).status_code == 422
    assert client.post("/api/v16/workflows/WF-UNKNOWN/run", json={"environment": "CLIENT"}).status_code == 404
    assert client.post(f"/api/v16/workflows/{loop}/run", json={"environment": "FOUNDER"}).status_code == 422
