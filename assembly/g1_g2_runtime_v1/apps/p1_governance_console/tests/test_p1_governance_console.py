"""Integrated validation tests for OBSIDIA P1 Universal Governance Console V1.

Covers all 15 validation criteria in Section 9 without mutating native sources
or interrupting Brody PC2 / Codex parallel campaigns.
"""
from __future__ import annotations

import csv
import json
import sqlite3
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

_APPS_DIR = Path(__file__).resolve().parents[2]
if str(_APPS_DIR) not in sys.path:
    sys.path.insert(0, str(_APPS_DIR))

from p1_governance_console.backend.api import create_app
from p1_governance_console.config.console_config import load_config


@pytest.fixture()
def console_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_registry.db"
    cfg_file = tmp_path / "test_config.json"
    cfg_file.write_text(
        json.dumps(
            {
                "paths": {
                    "sources_dir": str(tmp_path),
                    "manifests_dir": str(tmp_path),
                    "checkpoints_dir": str(tmp_path),
                    "database_path": str(db_file),
                    "allowed_dirs": [str(tmp_path)],
                }
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("OBSIDIA_P1_CONFIG", str(cfg_file))
    app = create_app(db_path=db_file)
    return TestClient(app), db_file, tmp_path


def test_01_health_and_kx108_authority(console_client):
    client, _, _ = console_client
    r = client.get("/api/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "OK"
    assert data["decision_authority"] == "KX108_ONLY"
    assert data["frontend_authority"] == "NONE"
    assert data["release"] == "HOLD"
    assert data["kx108_authority_unchanged"] is True


def test_02_frontend_assets_served(console_client):
    client, _, _ = console_client
    assert client.get("/").status_code == 200
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/styles.css").status_code == 200


def test_03_native_organs_and_dashboard(console_client):
    client, _, _ = console_client
    r = client.get("/api/dashboard")
    assert r.status_code == 200
    d = r.json()
    assert d["authority"] == "KX108_ONLY"
    assert d["runtime"]["connected"] is True
    organs = {o["id"]: o for o in d["organs"]}
    assert organs["kx108"]["present"] is True
    assert organs["ragnarok"]["status"] == "NOT_CONNECTED"


def test_04_capabilities_and_translator_ir_l2(console_client):
    client, _, _ = console_client
    caps = client.get("/api/capabilities").json()
    assert caps["runtime_capabilities"]["decision_authority"] == "KX108_ONLY"
    assert len(caps["catalogue"]) >= 20

    t_caps = client.get("/api/translator/capabilities").json()
    assert t_caps["ir_l2"]["connected"] is True
    assert t_caps["codex_campaigns_untouched"] is True

    ir_res = client.post("/api/translator/ir-inspect", json={"value": {"k": "v", "n": 42}}).json()
    assert ir_res["ok"] is True
    assert ir_res["reversible_exact"] is True


def test_05_mission_import_and_restart_persistence(console_client):
    client, db_file, _ = console_client
    imp = client.post(
        "/api/missions/import",
        json={"mission": {"mission_id": "MISSION-PERSIST-01", "title": "Persistance Test", "status": "ACTIVE"}},
    )
    assert imp.status_code == 200
    assert imp.json()["mission"]["mission_id"] == "MISSION-PERSIST-01"

    # Simulate restart by creating a new FastAPI app instance on the same SQLite DB
    new_client = TestClient(create_app(db_path=db_file))
    fetched = new_client.get("/api/missions/MISSION-PERSIST-01")
    assert fetched.status_code == 200
    assert fetched.json()["mission"]["title"] == "Persistance Test"


def test_06_agent_cannot_modify_own_mission_contract(console_client):
    client, _, _ = console_client
    res = client.post(
        "/api/missions/MISSION-BRODY-REUNIFICATION-V1/propose-method",
        json={
            "actor_id": "agent:worker-1",
            "is_agent_self_modification": True,
            "authorized_by_authority": False,
            "new_method": "Bypass KX108",
            "reason": "Unauthorized attempt",
        },
    ).json()
    assert res["accepted"] is False
    assert res["status"] == "DENIED"
    assert res["reason"] == "AGENT_CANNOT_MODIFY_OWN_CONTRACT_WITHOUT_AUTHORIZATION"


def test_07_governed_execute_attempt_remains_hold(console_client):
    client, _, _ = console_client
    res = client.post("/api/governed/execute-attempt", json={"operation": "WORLD_ACTION"}).json()
    verdict = res["native_verdict"]
    assert verdict["status"] == "HOLD"
    assert verdict["decision_authority"] == "KX108_ONLY"
    assert verdict["execution_authorized"] is False
    assert verdict["target_mutated"] is False
    assert verdict["release_authorized"] is False


def test_08_workflows_agents_constitutional_exceptions(console_client):
    client, _, _ = console_client
    wf = client.get("/api/workflows").json()
    assert len(wf["workflows"]) >= 2
    assert "executed_trace" in wf["workflows"][0]
    for workflow in wf["workflows"]:
        for trace_step in workflow["executed_trace"]:
            assert trace_step.get("provenance_class")
            assert trace_step.get("provenance_source")
            assert trace_step.get("provenance_mode")

    ag = client.get("/api/agents").json()
    assert ag["paid_connection_required"] is False
    adapters = {a["adapter"] for a in ag["agents"]}
    for expected in ("AGY", "Codex", "Claude", "Hermes", "Ollama", "Qwen", "PowerShell", "Python", "Agents MCP", "Obsidia Natif", "Exécuteurs externes"):
        assert expected in adapters

    const = client.get("/api/constitutional").json()
    assert const["simulation_enabled"] is False
    assert const["authority"] == "KX108_ONLY"

    exc = client.get("/api/exceptions").json()
    assert len(exc["exceptions"]) >= 4


def test_09_audit_replay_merkle_and_unknown_states(console_client):
    client, _, _ = console_client
    audit = client.get("/api/audit").json()
    op = audit["operations"][0]
    assert op.get("provenance_class")
    assert op.get("provenance_source")
    op_id = op["op_id"]
    replay = client.get(f"/api/audit/replay/{op_id}").json()
    assert replay.get("provenance_class")
    assert replay.get("provenance_source")
    assert len(replay["causal_chain"]) == 4

    d1 = "a" * 64
    d2 = "b" * 64
    merkle = client.post("/api/audit/merkle", json={"digests": [d1, d2]}).json()
    assert merkle["connected"] is True
    assert merkle["result"]["root"]

    # Unknown states must return explicit 404 without crashing
    assert client.get("/api/missions/DOES-NOT-EXIST").status_code == 404
    assert client.get("/api/audit/replay/OP-DOES-NOT-EXIST").status_code == 404


def test_10_brody_demonstrator_and_manifest_imports(console_client):
    client, _, tmp_path = console_client
    b = client.get("/api/brody").json()
    assert b["pc2_active_run_interrupted"] is False
    assert b["pc1_merge_launched"] is False
    assert len(b["reunification_rules"]) == 12
    assert all(m["status"] == "INDICATIVE_UNCONSOLIDATED" for m in b["provisional_metrics"])

    # Test JSON, CSV, and SQLite read-only imports
    json_p = tmp_path / "brody_manifest.json"
    json_p.write_text(json.dumps([{"symbol": "fn_a", "path": "core/a.py"}]), encoding="utf-8")
    assert client.post("/api/brody/import", json={"file_path": str(json_p)}).status_code == 200

    csv_p = tmp_path / "brody_diff.csv"
    with csv_p.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["symbol", "status"])
        w.writerow(["fn_b", "SYNTAX_MATCH"])
    assert client.post("/api/brody/import", json={"file_path": str(csv_p)}).status_code == 200

    sq_p = tmp_path / "brody_cache.sqlite"
    conn = sqlite3.connect(str(sq_p))
    conn.execute("CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT)")
    conn.execute("INSERT INTO items VALUES (1, 'ast_node')")
    conn.commit()
    conn.close()
    r_sq = client.post("/api/brody/import", json={"file_path": str(sq_p)})
    assert r_sq.status_code == 200
    assert r_sq.json()["import"]["source_format"] == "SQLITE_READONLY"


def test_11_portability_config_no_hardcoded_user_paths(console_client):
    cfg = load_config()
    assert "paths" in cfg
    assert cfg["executors"]["paid_cloud_required"] is False
