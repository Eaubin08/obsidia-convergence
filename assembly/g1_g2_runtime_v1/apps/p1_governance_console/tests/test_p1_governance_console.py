"""Integrated validation tests for OBSIDIA P1 Universal Governance Console V1.

Covers all 15 validation criteria in Section 9 without mutating native sources
or interrupting Brody PC2 / Codex parallel campaigns.
"""
from __future__ import annotations

import csv
import json
import os
import sqlite3
import sys
from pathlib import Path
from typing import Any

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


def _write_product_evidence(name: str, payload: dict[str, Any]) -> None:
    evidence_dir = os.environ.get("OBSIDIA_P1_EVIDENCE_DIR")
    if not evidence_dir:
        return
    target = Path(evidence_dir)
    target.mkdir(parents=True, exist_ok=True)
    (target / name).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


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


def test_v16_company_composition_uses_native_claim_graph_and_rejects_forged_links(console_client):
    client, _, _ = console_client
    created = client.post("/api/v13/nova/organizations", json={"name": "Organisation composition test"})
    assert created.status_code == 200
    org_id = created.json()["active_organization_id"]
    assert client.post("/api/v13/nova", json={"add_service": "Service opérations"}).status_code == 200
    service_id = client.get("/api/v13/nova").json()["services"][0]["id"]
    person = client.post("/api/v13/nova/collaborators", json={"name": "Lina Martin", "role": "Opérations", "service": "Service opérations"})
    assert person.status_code == 200
    workflow = client.post("/api/v13/nova/workflows", json={"name": "Suivi commande", "objective": "Lire un état"})
    assert workflow.status_code == 200
    workflow_id = workflow.json()["workflow"]["id"]
    graph_node = {"node_id": "NODE-RESP-1", "label": "Lecture", "capability_id": "", "agent_id": "", "responsible": person.json()["collaborator"]["id"], "condition": "", "inputs": "", "outputs": ""}
    valid_graph = client.post(f"/api/v13/nova/workflows/{workflow_id}", json={"name": "Suivi commande", "objective": "Lire un état", "graph_nodes": [graph_node], "graph_edges": []})
    assert valid_graph.status_code == 200
    forged_responsibility = {**graph_node, "responsible": "COL-FORGED"}
    invalid_graph = client.post(f"/api/v13/nova/workflows/{workflow_id}", json={"name": "Suivi commande", "objective": "Lire un état", "graph_nodes": [forged_responsibility], "graph_edges": []})
    assert invalid_graph.status_code == 422
    relation = client.post("/api/v16/composition/relations", json={
        "environment": "CLIENT", "relation_kind": "OPERATES_PROCESS",
        "from_record_id": person.json()["collaborator"]["id"],
        "to_record_id": workflow_id,
    })
    assert relation.status_code == 200
    result = relation.json()
    assert result["authorizes_action"] is False
    assert result["relation"]["candidate_state"] == "CANDIDATE"
    assert result["company_model"]["organization_id"] == org_id
    assert result["company_model"]["canonical_truth"] is False
    assert result["company_model"]["allowed_to_act"] is False
    assert any(item["record_id"] == service_id and item["kind"] == "DOMAIN_BINDING" for item in result["company_model"]["nodes"])

    forged = client.post("/api/v16/composition/relations", json={
        "environment": "CLIENT", "relation_kind": "OPERATES_PROCESS",
        "from_record_id": "COL-FORGED", "to_record_id": workflow_id,
    })
    assert forged.status_code == 422
    wrong_types = client.post("/api/v16/composition/relations", json={
        "environment": "CLIENT", "relation_kind": "USES_TOOL",
        "from_record_id": person.json()["collaborator"]["id"], "to_record_id": workflow_id,
    })
    assert wrong_types.status_code == 422

    resumed = client.get("/api/v16/composition?environment=CLIENT").json()
    assert len(resumed["relations"]) == 1
    assert resumed["relations"][0]["relation_id"] == result["relation"]["relation_id"]
    # Le Fondateur a désormais sa propre organisation : la composition y est disponible mais strictement séparée de celle du Client.
    founder = client.get("/api/v16/composition?environment=FOUNDER", headers={"X-Obsidia-Environment": "FOUNDER"}).json()
    assert founder["available"] is True and founder["organization_id"] == "ORG-FOUNDER" and founder["relations"] == []
    deleted = client.delete(f"/api/v16/composition/relations/{result['relation']['relation_id']}?environment=CLIENT")
    assert deleted.status_code == 200
    assert client.get("/api/v16/composition?environment=CLIENT").json()["relations"] == []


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


def test_04_translator_ir_l2_reports_only_the_connected_native_state(console_client):
    client, _, _ = console_client
    caps = client.get("/api/capabilities").json()
    assert caps["runtime_capabilities"]["decision_authority"] == "KX108_ONLY"
    assert len(caps["catalogue"]) >= 20

    t_caps = client.get("/api/translator/capabilities").json()
    assert t_caps["codex_campaigns_untouched"] is True

    ir_res = client.post("/api/translator/ir-inspect", json={"value": {"k": "v", "n": 42}}).json()
    if t_caps["ir_l2"]["connected"]:
        assert ir_res["ok"] is True
        assert ir_res["reversible_exact"] is True
    else:
        assert ir_res["ok"] is False
        assert t_caps["ir_l2"].get("error")
        assert "ir_l2_tree" not in ir_res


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


def test_12_v2_telemetry_and_unknown_discipline(console_client):
    client, _, _ = console_client
    r = client.get("/api/telemetry")
    assert r.status_code == 200
    data = r.json()
    snap = data["snapshot"]
    assert snap["qualification"] == "READONLY_CONNECTED"
    assert snap["process"]["pid"] > 0
    assert len(data["history"]) >= 1


def test_13_v2_workflow_builder_and_ir_validation(console_client):
    client, db_file, _ = console_client
    res = client.post(
        "/api/workflows/save",
        json={
            "workflow": {
                "workflow_id": "WF-TEST-V2",
                "name": "Workflow Builder V2 Test",
                "planned_nodes": [{"id": "n1", "label": "In", "kind": "INPUT", "status": "READY"}],
                "planned_edges": [],
            }
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["ok"] is True
    ir_state = client.get("/api/translator/capabilities").json()["ir_l2"]["connected"]
    assert body["ir_l2_validation"]["ok"] is ir_state
    if not ir_state:
        assert body["ir_l2_validation"].get("error")

    exp = client.get("/api/workflows/WF-TEST-V2/export")
    assert exp.status_code == 200
    assert exp.json()["workflow_id"] == "WF-TEST-V2"

    # Unknown workflow returns 404
    assert client.get("/api/workflows/WF-UNKNOWN-999/export").status_code == 404


def test_14_v2_agent_lifecycle_and_candidate_handoff(console_client):
    client, _, _ = console_client
    agents = client.get("/api/agents").json()["agents"]
    by_id = {a["agent_id"]: a for a in agents}
    assert by_id["agent-python-local"]["lifecycle"]["en_execution"] is True
    assert by_id["agent-hermes"]["lifecycle"]["installe"] is False

    # Positive handoff for habilited agent -> CANDIDATE_HANDOFF_PREPARED_HOLD (still no external execution)
    pos = client.post(
        "/api/agents/prepare-handoff",
        json={"agent_id": "agent-obsidia-native", "mission_id": "M1", "objective": "Readonly check"},
    ).json()
    assert pos["ok"] is True
    assert pos["execution_authorized"] is False

    # Negative handoff for non-habilited agent -> HOLD_NOT_HABILITED
    neg = client.post(
        "/api/agents/prepare-handoff",
        json={"agent_id": "agent-hermes", "mission_id": "M1", "objective": "Should hold"},
    ).json()
    assert neg["ok"] is False
    assert neg["status"] == "HOLD_NOT_HABILITED"


def test_15_v2_brody_ast_compare_and_decision_queues(console_client):
    client, _, tmp_path = console_client
    py_a = tmp_path / "mod_a.py"
    py_b = tmp_path / "mod_b.py"
    py_a.write_text("def alpha(x):\n    return x\n\ndef shared():\n    return 1\n", encoding="utf-8")
    py_b.write_text("def beta(y):\n    return y\n\ndef shared():\n    return 2\n", encoding="utf-8")

    ast_res = client.post("/api/brody/ast-inspect", json={"file_path": str(py_a)}).json()
    assert ast_res["ok"] is True
    assert "alpha" in ast_res["functions"]

    cmp_res = client.post("/api/brody/compare", json={"path_a": str(py_a), "path_b": str(py_b)}).json()
    assert cmp_res["ok"] is True
    assert cmp_res["merge_authorized"] is False
    assert "shared" in cmp_res["common_functions"]
    assert "alpha" in cmp_res["only_in_a"]

    dec = client.post(
        "/api/brody/decision",
        json={
            "item_ref": "mod_a.py::alpha",
            "queue_type": "SEPARATE_REPAIR_QUEUE",
            "decision_category": "DEFERRED_REPAIR",
            "justification": "Test R11 separate repair queue",
        },
    ).json()
    assert dec["ok"] is True
    assert dec["decision"]["queue_type"] == "SEPARATE_REPAIR_QUEUE"


def test_16_v2_lab_smoke_matrix_and_dependency_closure(console_client):
    client, _, _ = console_client
    lab = client.get("/api/lab/smoke-matrix").json()
    assert lab["all_passed"] is all(check["passed"] for check in lab["checks"])
    assert lab["global_hold_lifted"] is False
    assert lab["decision_authority"] == "KX108_ONLY"
    paths = {c["path"] for c in lab["checks"]}
    assert {"POSITIVE", "NEGATIVE"}.issubset(paths)
    assert any(c["id"] == "LAB-POS-MERKLE" and c["passed"] for c in lab["checks"])
    assert any(c["id"] == "LAB-NEG-MERKLE-INVALID" and c["passed"] for c in lab["checks"])
    ir_connected = client.get("/api/translator/capabilities").json()["ir_l2"]["connected"]
    ir_check = next(c for c in lab["checks"] if c["rail"] == "obsidia_ir_l2_v1")
    assert ir_check["passed"] is ir_connected
    assert ir_check["path"] == ("POSITIVE" if ir_connected else "DEPENDENCY_BLOCKED")

    dep = client.get("/api/dependencies/closure").json()
    assert dep["missing_count"] == sum(not item["present_on_disk"] for item in dep["modules"])
    assert dep["codex_campaigns_preserved"] is True
    assert dep["uncommitted_in_worktree_count"] == len(dep["uncommitted_inventory"])
    for item in dep["uncommitted_inventory"]:
        assert len(item["sha256"]) == 64
        assert item["campaign_ownership"]
        assert item["necessity_for_console"]


def test_17_v3_mission_director_create_checkpoint_resume(console_client):
    client, _, _ = console_client
    cr = client.post(
        "/api/missions/create",
        json={
            "mission": {
                "mission_id": "MISSION-V3-TEST",
                "title": "Mission V3 Test",
                "objective": "Vérifier cycle complet",
                "tasks": [
                    {"task_id": "T1", "phase_id": "P1", "title": "Init", "agent": "agent-python-local", "depends_on": [], "status": "PENDING"}
                ],
            }
        },
    ).json()
    assert cr["ok"] is True
    assert cr["mission"]["mission_id"] == "MISSION-V3-TEST"

    cp = client.post("/api/missions/MISSION-V3-TEST/checkpoint", json={"note": "CP-1"}).json()
    assert cp["ok"] is True

    cps = client.get("/api/missions/MISSION-V3-TEST/checkpoints").json()["checkpoints"]
    assert len(cps) == 1

    resumed = client.post("/api/missions/MISSION-V3-TEST/resume").json()
    assert resumed["ok"] is True
    assert resumed["resumed_from"] == cp["checkpoint_id"]
    assert resumed["mission"]["version"] == 2


def test_18_v3_local_orchestrator_execution_substitution_and_resume(console_client):
    client, _, _ = console_client
    ifaces = client.get("/api/orchestrator/interfaces").json()["interfaces"]
    assert any(i["agent_id"] == "agent-python-local" and i["exploitable_locally"] for i in ifaces)

    # 1. Negative: unauthorized task kind -> HOLD
    neg = client.post(
        "/api/orchestrator/execute-isolated",
        json={"task_kind": "DELETE_PRODUCTION_DB", "preferred_agent": "agent-python-local"},
    ).json()
    assert neg["ok"] is False
    assert neg["status"] == "HOLD_UNAUTHORIZED_TASK_KIND"

    # 2. Simulate interruption -> checkpoint saved
    inter = client.post(
        "/api/orchestrator/execute-isolated",
        json={"task_id": "T-INT", "task_kind": "LOCAL_PROBE", "preferred_agent": "agent-python-local", "simulate_interruption": True},
    ).json()
    assert inter["status"] == "INTERRUPTED_CHECKPOINT_SAVED"
    cp_token = inter["checkpoint_token"]

    # 3. Resume + agent substitution (unavailable agent-hermes -> fallback agent-python-local)
    resumed = client.post(
        "/api/orchestrator/execute-isolated",
        json={
            "task_id": "T-INT",
            "task_kind": "LOCAL_PROBE",
            "preferred_agent": "agent-hermes",
            "fallback_agent": "agent-python-local",
            "resume_from_checkpoint": cp_token,
            "mission_contract_sha256": "abc123",
        },
    ).json()
    assert resumed["ok"] is True
    assert resumed["proof"]["substituted"] is True
    assert resumed["proof"]["executed_by"] == "agent-python-local"
    assert resumed["proof"]["resumed_from"] == cp_token
    assert resumed["proof"]["contract_conserved"] is True
    assert len(resumed["proof"]["proof_sha256"]) == 64


def test_19_v3_governed_reunification_and_conservation_matrix(console_client):
    client, _, _ = console_client
    res = client.post("/api/reunification/run", json={}).json()
    assert res["decision_authority"] == "KX108_ONLY"
    assert res["merge_executed"] is False
    assert res["ast_equals_behavior"] is False
    assert res["zero_silent_loss"] is True
    assert res["initial_count"] == res["accounted_count"] == 6
    assert len(res["localized_holds"]) >= 2  # homonyms with distinct objectives
    assert len(res["repair_queue"]) >= 1     # missing dependency

    # Resume from checkpoint without restarting already processed elements
    cp = res["resume_checkpoint"]
    res2 = client.post("/api/reunification/run", json={"resume_checkpoint": cp}).json()
    assert res2["zero_silent_loss"] is True
    assert len(res2["conservation_matrix"]) == 0  # all 6 already accounted for in checkpoint


def test_20_v4_task_contract_versioning_diff_and_unilateral_denial(console_client):
    client, _, _ = console_client
    r1 = client.post(
        "/api/missions/M-V4/tasks/T1/contract",
        json={"objective": "Objectif initial", "expected_outputs": ["out1", "proof_sha256"]},
    ).json()
    assert r1["ok"] is True
    assert r1["contract"]["contract_version"] == 1

    # Unilateral agent modification -> DENIED
    denied = client.post(
        "/api/missions/M-V4/tasks/T1/contract",
        json={"objective": "Bypass", "is_agent_unilateral": True},
    ).json()
    assert denied["ok"] is False
    assert denied["status"] == "DENIED"

    # Authorized revision v2 -> diff detects protected field change
    r2 = client.post(
        "/api/missions/M-V4/tasks/T1/contract",
        json={"objective": "Objectif révisé v2", "expected_outputs": ["out1", "proof_sha256"]},
    ).json()
    assert r2["ok"] is True
    assert r2["contract"]["contract_version"] == 2

    diff = client.get("/api/missions/M-V4/contract-diff?task_id=T1").json()
    assert diff["ok"] is True
    assert "objective" in diff["diff"]["protected_fields_changed"]


def test_21_v4_execution_events_no_success_without_proof(console_client):
    client, _, _ = console_client
    bad = client.post(
        "/api/executions/event",
        json={
            "mission_id": "M-V4",
            "task_id": "T1",
            "stage": "CLOTURE",
            "agent_id": "agent-python-local",
            "status": "SUCCESS",
            "proof_sha256": "",
        },
    ).json()
    assert bad["ok"] is False
    assert bad["status"] == "HOLD_SUCCESS_WITHOUT_PROOF_FORBIDDEN"

    ok = client.post(
        "/api/executions/event",
        json={
            "mission_id": "M-V4",
            "task_id": "T1",
            "stage": "CLOTURE",
            "agent_id": "agent-python-local",
            "status": "SUCCESS",
            "proof_sha256": "a" * 64,
        },
    ).json()
    assert ok["ok"] is True


def test_22_v4_return_verifier_missing_deliverable_proof_and_drift(console_client):
    client, _, _ = console_client
    contract = {
        "task_id": "T1",
        "contract_sha256": "b" * 64,
        "expected_outputs": ["report.json", "proof_sha256"],
        "forbidden_scope": ["sovereign_mutation"],
        "method": "READONLY_AST",
    }
    bad_ret = {
        "delivered_outputs": ["report.json"],
        "proof_sha256": "",
        "claimed_success": True,
        "method_used": "UNAPPROVED_WRITE",
        "contract_sha256": "c" * 64,
    }
    res = client.post("/api/executions/verify-return", json={"contract": contract, "agent_return": bad_ret}).json()
    assert res["technical_status"] == "RETURN_REJECTED_HOLD"
    assert res["auto_certified"] is False
    codes = {f["code"] for f in res["findings"]}
    assert "MISSING_DELIVERABLE" in codes
    assert "MISSING_PROOF" in codes
    assert "UNJUSTIFIED_SUCCESS_CLAIM" in codes
    assert "METHOD_DRIFT" in codes
    assert "UNAUTHORIZED_CONTRACT_MODIFICATION" in codes


def test_23_v4_codex3_registry_and_brody_real_receipts(console_client):
    client, _, tmp_path = console_client
    c3 = client.get("/api/codex3/registry").json()
    assert c3["codex_files_modified"] is False
    assert c3["available_count"] >= 6
    assert c3["missing_count"] >= 1  # CAP-RAGNAROK-EXTERNAL

    # Real receipts absent -> SOURCE_ABSENTE (no fabricated counters)
    br_abs = client.get("/api/brody/real-receipts").json()
    assert br_abs["status"] == "SOURCE_ABSENTE"
    assert br_abs["pc2_active_run_interrupted"] is False

    # Invalid receipt rejected (400)
    bad_file = tmp_path / "bad_receipt.json"
    bad_file.write_text('{"invalid": true}', encoding="utf-8")
    r_bad = client.post("/api/brody/real-receipts/import", json={"file_path": str(bad_file)})
    assert r_bad.status_code == 400

    # Valid receipt imported read-only
    good_file = tmp_path / "brody_receipt_v1.json"
    good_file.write_text(
        json.dumps({"schema": "BRODY_RECEIPT_V1", "version": "1.0", "items": [{"id": 1, "processed": True, "installed": True}]}),
        encoding="utf-8",
    )
    r_good = client.post("/api/brody/real-receipts/import", json={"file_path": str(good_file)})
    assert r_good.status_code == 200
    assert r_good.json()["views"]["inventaire_historique"] == 1


def test_24_v4_dependency_closure_axes(console_client):
    client, _, _ = console_client
    dep = client.get("/api/dependencies/closure").json()
    assert dep["uncommitted_in_worktree_count"] == len(dep["uncommitted_inventory"])
    for m in dep["modules"]:
        assert "available_on_remote" in m
        assert "exportable_separately" in m
        assert "required_for_boot" in m
        assert "absent_from_clean_env" in m


def test_25_v5_multiproject_persistence_and_data_isolation(console_client):
    client, db_file, _ = console_client
    p1 = client.post("/api/projects", json={"project_id": "PROJ-A", "name": "Projet A"}).json()
    p2 = client.post("/api/projects", json={"project_id": "PROJ-B", "name": "Projet B"}).json()
    assert p1["ok"] and p2["ok"]

    client.post("/api/missions/create", json={"mission": {"mission_id": "M-A1", "project_id": "PROJ-A", "title": "Mission A"}})
    client.post("/api/missions/create", json={"mission": {"mission_id": "M-B1", "project_id": "PROJ-B", "title": "Mission B"}})

    # Restart simulation
    new_client = TestClient(create_app(db_path=db_file))
    ws_a = new_client.get("/api/projects/PROJ-A").json()
    ws_b = new_client.get("/api/projects/PROJ-B").json()
    assert [m["mission_id"] for m in ws_a["missions"]] == ["M-A1"]
    assert [m["mission_id"] for m in ws_b["missions"]] == ["M-B1"]


def test_26_v5_heritage_import_out_of_scope_and_zipslip_refusal(console_client):
    import zipfile
    client, _, tmp_path = console_client

    # Valid file import
    doc = tmp_path / "note.md"
    doc.write_text("# Test Heritage\n", encoding="utf-8")
    r_ok = client.post("/api/heritage/inspect", json={"path": str(doc), "project_id": "PROJ-P1-GOV"})
    assert r_ok.status_code == 200
    assert len(r_ok.json()["sha256"]) == 64

    # Out-of-scope refusal
    r_out = client.post("/api/heritage/inspect", json={"path": "C:/Windows/System32/drivers/etc/hosts"})
    assert r_out.status_code == 400
    assert r_out.json()["detail"]["status"] == "REFUSED_OUT_OF_SCOPE"

    # Dangerous ZipSlip archive refusal
    bad_zip = tmp_path / "evil.zip"
    with zipfile.ZipFile(bad_zip, "w") as zf:
        zf.writestr("../../evil.txt", "boom")
    r_zip = client.post("/api/heritage/inspect", json={"path": str(bad_zip)})
    assert r_zip.status_code == 400
    assert r_zip.json()["detail"]["status"] == "REFUSED_DANGEROUS_ARCHIVE"


def test_27_v5_heritage_150k_synthetic_benchmark_and_pagination(console_client):
    client, _, _ = console_client
    r = client.get("/api/heritage/benchmark-150k?q=sym_1499&offset=0&limit=5")
    assert r.status_code == 200
    d = r.json()
    assert d["total_entries"] == 150_000
    assert d["is_synthetic_benchmark"] is True
    assert d["represents_real_capabilities"] is False
    assert d["page_count"] <= 5
    assert d["timings_ms"]["load_ms"] >= 0


def test_28_v5_workflow_graph_validator_cycle_and_missing_ref(console_client):
    client, _, _ = console_client
    bad_cycle = client.post(
        "/api/workflows/validate",
        json={
            "workflow": {
                "planned_nodes": [{"id": "a"}, {"id": "b"}],
                "planned_edges": [{"from": "a", "to": "b"}, {"from": "b", "to": "a"}],
            }
        },
    ).json()
    assert bad_cycle["valid"] is False
    assert any(e["code"] == "UNAUTHORIZED_CYCLE" for e in bad_cycle["errors"])

    bad_ref = client.post(
        "/api/workflows/validate",
        json={"workflow": {"planned_nodes": [{"id": "a"}], "planned_edges": [{"from": "a", "to": "ghost"}]}},
    ).json()
    assert bad_ref["valid"] is False
    assert any(e["code"] == "MISSING_REFERENCE" for e in bad_ref["errors"])


def test_29_v5_terminal_gateway_export_and_return_omissions(console_client):
    client, _, _ = console_client
    prep = client.post(
        "/api/gateway/prepare",
        json={"project_id": "PROJ-P1-GOV", "mission_id": "M1", "task_id": "T1", "agent_target": "Codex", "objective": "Test"},
    ).json()
    assert prep["ok"] is True
    hid = prep["handoff"]["handoff_id"]
    assert prep["handoff"]["tracking_state"] == "INSTRUCTION_PREPARED"
    assert prep["handoff"]["auto_transmitted"] is False
    assert prep["handoff"]["agent_activated"] is False

    exp = client.post(f"/api/gateway/{hid}/export").json()
    assert exp["handoff"]["tracking_state"] == "INSTRUCTION_EXPORTED"
    assert "OBSIDIA P1 INSTRUCTION CANDIDATE" in exp["txt"]

    imp = client.post(
        f"/api/gateway/{hid}/import-return",
        json={"returned_payload": {"delivered_outputs": ["structured_result"], "proof_sha256": "", "claimed_success": True}},
    ).json()
    assert imp["handoff"]["tracking_state"] == "RETURN_CHECKED"
    assert imp["comparison"]["verification"]["blocking_count"] >= 2


def test_30_v5_local_resources_and_build07_pending(console_client):
    client, _, _ = console_client
    res = client.get("/api/resources/local").json()
    by_id = {r["id"]: r for r in res["resources"]}
    assert by_id["RES-PYTHON"]["connection_state"] == "READONLY_CONNECTED"
    assert by_id["RES-MCP-LOCAL"]["connection_state"] == "NOT_CONNECTED"

    b07 = client.get("/api/codex3/build07").json()
    assert b07["build07_status"] == "NATIVE_BUILD07_PENDING"
    assert b07["codex_files_modified"] is False
    from p1_governance_console.adapters.codex3_convergence import get_codex3_capability_registry
    current_registry = get_codex3_capability_registry()
    assert b07["v4_readonly_connected_preserved"] == current_registry["available_count"]


def test_31_v5_four_simultaneous_campaigns_isolation(console_client):
    client, _, _ = console_client
    for idx in range(1, 5):
        project_id = f"PROJ-SIM-{idx}"
        project = client.post("/api/projects", json={"project_id": project_id, "name": f"Project {idx}"})
        assert project.status_code == 200
        client.post(
            "/api/campaigns",
            json={
                "campaign": {
                    "campaign_id": f"CMP-SIM-{idx}",
                    "project_id": project_id,
                    "name": f"Campaign {idx}",
                    "executor_declared": f"Agent-{idx}",
                    "branch": f"branch-{idx}",
                }
            },
        )
    c1 = client.get("/api/campaigns?project_id=PROJ-SIM-1").json()["campaigns"]
    c4 = client.get("/api/campaigns?project_id=PROJ-SIM-4").json()["campaigns"]
    assert len(c1) == 1 and c1[0]["campaign_id"] == "CMP-SIM-1"
    assert len(c4) == 1 and c4[0]["campaign_id"] == "CMP-SIM-4"


def test_32_v5_portable_transfer_between_two_environments_and_conflict_detection(console_client, tmp_path):
    client, _, _ = console_client
    client.post("/api/projects", json={"project_id": "PROJ-XFER", "name": "Transfer Test"})
    client.post("/api/missions/create", json={"mission": {"mission_id": "M-XFER-1", "project_id": "PROJ-XFER", "title": "Xfer Mission"}})

    bundle = client.get("/api/portable/export?project_id=PROJ-XFER").json()
    assert bundle["schema"] == "OBSIDIA_P1_PORTABLE_BUNDLE_V5"
    assert len(bundle["bundle_sha256"]) == 64

    # Second independent environment DB
    db2 = tmp_path / "env2_registry.db"
    client2 = TestClient(create_app(db_path=db2))
    r1 = client2.post("/api/portable/import", json={"bundle": bundle}).json()
    assert r1["status"] == "IMPORTED_CLEAN"
    assert r1["imported_projects"] == 1
    assert r1["imported_missions"] == 1

    # Re-importing same bundle must detect conflicts and NOT overwrite
    r2 = client2.post("/api/portable/import", json={"bundle": bundle}).json()
    assert r2["status"] == "IMPORTED_WITH_CONFLICTS"
    assert len(r2["conflicts"]) == 2


def test_33_v6_build07_artifact_discovery_and_manifest_verification(console_client):
    client, _, _ = console_client
    st = client.get("/api/build07/status").json()
    assert st["found"] is True
    assert st["qualification"] == "BUILD07_ARTIFACTS_VERIFIED"
    assert st["manifest_verified"] is True
    assert st["manifest_entries_checked"] >= 13
    assert st["final_receipt"]["status"] == "BUILT_TESTED_WITH_NATIVE_GATES_HOLD"

    chain = client.get("/api/build07/authority-chain").json()
    assert chain["connected"] is True
    assert chain["end_to_end_operational"] is False
    assert chain["eah_human_authorization_available"] is False
    comps = {c["component"] for c in chain["components"]}
    assert {"PRE", "KX108", "POST", "Binder", "S22/C655"} <= comps


def test_34_v6_build07_native_contract_operations_and_refusals(console_client):
    client, _, _ = console_client
    valid_contract = {
        "mission_id": "M-B07-1", "objective": "Inspect", "scope": ["readonly"],
        "agent": "agent-python-local", "tools": ["ast"], "skills": ["inspect"],
        "resources": ["local"], "environment": "PC1", "source_refs": ["api.py"],
        "effect_policy": "NO_CLIENT_REAL_EFFECT",
    }
    v_ok = client.post("/api/build07/validate-contract", json={"contract": valid_contract}).json()
    assert v_ok["invocation_type"] == "APPEL_NATIF_REEL"
    assert v_ok["qualification"] == "NATIVE_CALL_OBSERVED"
    assert v_ok["native_result"]["valid"] is True

    # Invalid contract missing effect_policy -> native refusal
    v_bad = client.post("/api/build07/validate-contract", json={"contract": {"mission_id": "X"}}).json()
    assert v_bad["qualification"] == "NATIVE_REFUSAL_OBSERVED"
    assert v_bad["native_result"]["valid"] is False

    # INSPECT allowed read-only, CLIENT_WRITE rejected natively
    ins = client.post("/api/build07/evaluate-operation", json={"operation": "INSPECT", "contract": valid_contract}).json()
    assert ins["qualification"] == "NATIVE_CALL_OBSERVED"

    cw = client.post("/api/build07/evaluate-operation", json={"operation": "CLIENT_WRITE", "contract": valid_contract}).json()
    assert cw["qualification"] == "NATIVE_REFUSAL_OBSERVED"

    # RESUME without proofs -> HOLD
    res_hold = client.post("/api/build07/evaluate-operation", json={"operation": "RESUME", "contract": valid_contract}).json()
    assert res_hold["qualification"] == "NATIVE_REFUSAL_OBSERVED"


def test_35_v6_build07_invoke_native_eah_missing_checkpoint_and_substitute(console_client):
    client, _, _ = console_client
    inv = client.post("/api/build07/invoke-native", json={"name": "PRE", "preconditions": {"eah_approved": False}}).json()
    assert inv["qualification"] == "NATIVE_AUTHORITY_REQUIRED"

    cp = client.post(
        "/api/build07/checkpoint",
        json={"mission_id": "M-B07-1", "source_sha256": "a" * 64, "state": {"step": 1}},
    ).json()
    assert cp["qualification"] == "NATIVE_CALL_OBSERVED"
    assert cp["verification"]["valid"] is True

    valid_contract = {
        "mission_id": "M-B07-1", "objective": "Inspect", "scope": ["readonly"],
        "agent": "agent-python-local", "tools": ["ast"], "skills": ["inspect"],
        "resources": ["local"], "environment": "PC1", "source_refs": ["api.py"],
        "effect_policy": "NO_CLIENT_REAL_EFFECT",
    }
    sub_unrev = client.post("/api/build07/substitute", json={"contract": valid_contract, "replacement": "agent-powershell-local", "reviewed": False}).json()
    assert sub_unrev["qualification"] == "NATIVE_REFUSAL_OBSERVED"
    sub_rev = client.post("/api/build07/substitute", json={"contract": valid_contract, "replacement": "agent-powershell-local", "reviewed": True}).json()
    assert sub_rev["qualification"] == "NATIVE_CALL_OBSERVED"


def test_36_v6_real_campaign_report_preserves_raw_text_and_declaration_state(console_client):
    client, _, _ = console_client
    raw = "Rapport Codex 3: 66 PASS 22 SKIP 0 FAIL sur commit 123dba6."
    r = client.post(
        "/api/campaigns/import-report",
        json={"campaign_id": "CMP-C3", "project_id": "PROJ-P1-GOV", "origin": "Codex 3", "raw_text": raw},
    ).json()
    assert r["ok"] is True
    assert r["report"]["raw_text"] == raw
    assert r["report"]["verification_state"] == "DECLARATION_ONLY"
    assert r["report"]["extracted_metadata"]["commit"] == "123dba6"


def test_37_v6_diagnostic_portability_level_build08_and_150k_detailed(console_client):
    client, _, _ = console_client
    diag = client.get("/api/diagnostic/local").json()
    assert diag["non_destructive"] is True
    assert diag["credentials_read"] is False
    imp = client.post("/api/diagnostic/import", json=diag).json()
    assert imp["ok"] is True

    bad_diag = client.post("/api/diagnostic/import", json={"schema": "WRONG"})
    assert bad_diag.status_code == 400

    lvl = client.get("/api/portability/level").json()
    assert lvl["active_level"] in {"NIVEAU_B_CAPACITES_NATIVES_LOCALES", "NIVEAU_C_RESSOURCES_ETENDUES"}
    assert lvl["pc2_tested_remotely"] is False

    b08 = client.get("/api/build08/slots").json()
    assert b08["overall_status"] in {"BUILT_TESTED_SYNTHETIC_GOVERNED_CANDIDATES_ONLY", "NATIVE_BUILD08_NOT_DELIVERED"}
    assert len(b08["slots"]) >= 8


def test_38_v7_admin_universe_build01_06_linked_entities(console_client):
    client, _, _ = console_client
    adm = client.get("/api/admin/overview").json()
    assert adm["competing_db_created"] is False
    assert adm["unauthorized_writes_state"] == "HOLD"
    assert len(adm["build01_06_modules"]) == 6
    lk = adm["linked_entities"]
    assert lk["organisations"] and lk["acteurs"] and lk["responsabilites"] and lk["autorisations"]


def test_39_v7_build08_real_status_analyze_and_to_mission(console_client):
    client, _, _ = console_client
    st = client.get("/api/build08/status").json()
    assert st["found"] is True
    assert st["manifest_verified"] is True

    an = client.post(
        "/api/build08/analyze",
        json={
            "model": {
                "scope": ["P1_CONSOLE"],
                "sources": ["api.py"],
                "entities": [{"id": "E1", "kind": "TASK"}, {"id": "E2", "kind": "TASK"}],
                "relations": [{"source": "E1", "target": "E2"}],
                "facts": [{"id": "F1", "epistemic_state": "OBSERVED", "sources": ["api.py"]}],
            }
        },
    ).json()
    assert an["qualification"] == "NATIVE_CALL_OBSERVED"
    assert an["authorizing"] is False

    tm = client.post(
        "/api/build08/to-mission",
        json={
            "candidate": {
                "candidate_id": "CAND-V7-1",
                "objective": "Reduce calls",
                "baseline": {"calls": 5},
                "transformation": {"calls": 4},
                "constraints": ["NO_CLIENT_REAL_EFFECT"],
                "source_refs": ["api.py"],
            }
        },
    ).json()
    assert tm["qualification"] == "NATIVE_CALL_OBSERVED"
    assert tm["authorization"] == "NOT_GRANTED"


def test_40_v7_cross_cutting_search_and_out_of_scope_refusal(console_client):
    client, _, _ = console_client
    r_ok = client.get("/api/search?q=BRODY").json()
    assert r_ok["ok"] is True
    assert r_ok["total"] >= 1

    r_bad = client.get("/api/search?q=../../etc/passwd")
    assert r_bad.status_code == 400
    assert r_bad.json()["detail"]["status"] == "REFUSED_OUT_OF_SCOPE"


def test_41_v7_command_center_preparation_no_auto_exec(console_client):
    client, _, _ = console_client
    r = client.post(
        "/api/commands/prepare",
        json={"command_type": "POWERSHELL", "command_text": "Get-Process", "project_id": "PROJ-P1-GOV"},
    ).json()
    assert r["ok"] is True
    assert r["command"]["auto_executed"] is False
    assert r["command"]["authorization_state"] == "PREPARED_DOCUMENTARY_NO_AUTO_EXEC"
    assert len(r["command"]["command_sha256"]) == 64


def test_42_v7_validation_tracker_no_double_counting(console_client):
    client, _, _ = console_client
    client.post("/api/validations/import", json={"campaign_id": "CMP-V7", "milestone": "M1", "new_tests": 10, "passed": 10})
    client.post("/api/validations/import", json={"campaign_id": "CMP-V7", "milestone": "M2", "new_tests": 5, "historical_replayed": 10, "passed": 15})
    cmp_res = client.get("/api/validations/compare?campaign_id=CMP-V7").json()
    assert cmp_res["ok"] is True
    assert cmp_res["comparison"]["cumulative_double_count_prevented"] is True
    assert cmp_res["comparison"]["delta_passed"] == 5


def test_43_v7_workstation_resume_and_full_18_step_user_journey(console_client, tmp_path):
    client, db_file, _ = console_client
    # 1. Open/create project
    client.post("/api/projects", json={"project_id": "PROJ-E2E-V7", "name": "E2E V7 Project"})
    client.post("/api/workspace/select-project", json={"project_id": "PROJ-E2E-V7"})

    # 2. Heritage
    doc = tmp_path / "e2e_source.py"
    doc.write_text("def f():\n    return 1\n", encoding="utf-8")
    her = client.post("/api/heritage/inspect", json={"path": str(doc), "project_id": "PROJ-E2E-V7"}).json()
    assert her["ok"] is True

    # 3-4. Create & decompose mission
    m_res = client.post(
        "/api/missions/create",
        json={
            "mission": {
                "mission_id": "M-E2E-V7",
                "project_id": "PROJ-E2E-V7",
                "title": "Mission E2E V7",
                "tasks": [{"task_id": "T1", "phase_id": "P1", "title": "Inspect", "agent": "agent-python-local", "depends_on": []}],
            }
        },
    ).json()
    assert m_res["ok"] is True

    # 5. Workflow
    wf = client.post(
        "/api/workflows/save",
        json={"workflow": {"workflow_id": "WF-E2E-V7", "planned_nodes": [{"id": "n1", "kind": "INPUT"}], "planned_edges": []}},
    ).json()
    assert wf["ok"] is True

    # 6. Validate contract via BUILD07
    b07_c = {
        "mission_id": "M-E2E-V7", "objective": "E2E", "scope": ["readonly"], "agent": "agent-python-local",
        "tools": ["ast"], "skills": ["inspect"], "resources": ["local"], "environment": "PC1",
        "source_refs": [str(doc)], "effect_policy": "NO_CLIENT_REAL_EFFECT",
    }
    assert client.post("/api/build07/validate-contract", json={"contract": b07_c}).json()["native_result"]["valid"] is True

    # 7-9. Resources & prepare/export instruction
    assert client.get("/api/resources/local").status_code == 200
    prep = client.post("/api/gateway/prepare", json={"project_id": "PROJ-E2E-V7", "mission_id": "M-E2E-V7", "objective": "E2E"}).json()
    hid = prep["handoff"]["handoff_id"]
    assert client.post(f"/api/gateway/{hid}/export").json()["ok"] is True

    # 10-12. Import return, verify, check proofs
    imp = client.post(
        f"/api/gateway/{hid}/import-return",
        json={"returned_payload": {"delivered_outputs": ["structured_result", "proof_sha256"], "proof_sha256": "a" * 64}},
    ).json()
    assert imp["comparison"]["verification"]["blocking_count"] == 0
    assert len(client.get("/api/audit").json()["operations"]) >= 1

    # 13-14. Checkpoint & substitute candidate
    assert client.post("/api/build07/checkpoint", json={"mission_id": "M-E2E-V7", "source_sha256": her["sha256"], "state": {"step": 13}}).json()["verification"]["valid"] is True
    assert client.post("/api/build07/substitute", json={"contract": b07_c, "replacement": "agent-powershell-local", "reviewed": True}).json()["qualification"] == "NATIVE_CALL_OBSERVED"

    # 15-18. Export portable bundle, restart console, retrieve mission & authority limits
    bundle = client.get("/api/portable/export?project_id=PROJ-E2E-V7").json()
    assert bundle["schema"] == "OBSIDIA_P1_PORTABLE_BUNDLE_V5"

    restarted = TestClient(create_app(db_path=db_file))
    assert restarted.get("/api/workspace/resume-summary").json()["last_project_id"] == "PROJ-E2E-V7"
    assert restarted.get("/api/missions/M-E2E-V7").status_code == 200
    assert restarted.get("/api/health").json()["decision_authority"] == "KX108_ONLY"


def test_44_v8_blockers_matrix_c132_pre_eah_binding(console_client):
    client, _, _ = console_client
    blk = client.get("/api/v8/blockers").json()
    assert blk["reduced_to_eah_only"] is False
    assert blk["skip_count_source"] == 22
    ids = {c["id"] for c in blk["categories"]}
    assert {"BLK-C132", "BLK-PRE", "BLK-EAH", "BLK-BINDING", "BLK-POST", "BLK-TECH", "BLK-VAL"} <= ids


def test_45_v8_operational_executors_qwen_ollama_hermes_mcp_and_routing(console_client):
    client, _, _ = console_client
    reg = client.get("/api/v8/executors").json()
    by_id = {e["id"]: e for e in reg["executors"]}
    assert by_id["python"]["connection_state"] == "READONLY_CONNECTED"
    assert by_id["qwen"]["authorization"] == "HOLD_NOT_QUALIFIED"
    assert by_id["hermes"]["connection_state"] == "NOT_CONNECTED"
    assert by_id["ragnarok"]["connection_state"] == "NOT_CONNECTED"
    assert reg["mcp_and_skills"]["auto_invoked"] is False

    rt = client.post(
        "/api/v8/executors/route-candidate",
        json={"required_capabilities": ["AST_Readonly"], "prefer_free_local": True},
    ).json()
    assert rt["is_sovereign_assignment"] is False
    assert rt["contract_silently_modified"] is False
    assert rt["proposed_candidates"][0]["executor_id"] == "python"


def test_46_v8_governed_command_refusal_and_no_auto_exec(console_client):
    client, _, _ = console_client
    arb = client.post("/api/v8/commands/governed-classify", json={"command_text": "rm -rf /", "operation_kind": "INSPECT"}).json()
    assert arb["ok"] is False
    assert arb["classification"] == "COMMANDE_REFUSEE"
    assert arb["auto_executed"] is False

    cw = client.post("/api/v8/commands/governed-classify", json={"command_text": "write", "operation_kind": "CLIENT_WRITE"}).json()
    assert cw["classification"] == "COMMANDE_EFFET_CLIENT_INTERDIT"
    assert cw["auto_executed"] is False

    ins = client.post("/api/v8/commands/governed-classify", json={"command_text": "inspect", "operation_kind": "INSPECT"}).json()
    assert ins["ok"] is True
    assert ins["classification"] == "COMMANDE_VERIFIEE"
    assert ins["auto_executed"] is False


def test_47_v8_build09_not_delivered_and_obsidure_readonly(console_client):
    client, _, _ = console_client
    b09 = client.get("/api/v8/build09/status").json()
    assert b09["build09_status"] in {"BUILD09_FOUND", "NATIVE_BUILD09_NOT_DELIVERED"}
    assert b09["obsidure_reconstructed"] is False
    assert b09["patches_applied"] is False


def test_48_v8_constitutional_universe_105_entries_verbatim_and_sha256(console_client):
    client, _, _ = console_client
    ov = client.get("/api/v8/constitution/overview").json()
    assert ov["entries_count"] == 105
    assert ov["manifest_verified"] is True
    assert ov["constitution_mutation_allowed"] is False

    all_ent = client.get("/api/v8/constitution/entries").json()
    assert all_ent["total"] == 105
    for e in all_ent["entries"]:
        assert len(e["text_sha256"]) == 64
        assert len(e["verbatim_text"]) > 10


def test_49_v8_constitutional_search_detail_and_mapping(console_client):
    client, _, _ = console_client
    det = client.get("/api/v8/constitution/entries/ART-55_septies").json()
    assert det["ok"] is True
    assert "Réciprocité" in det["entry"]["title"]

    mp = client.get("/api/v8/constitution/map").json()
    assert mp["constitution_mutation_allowed"] is False
    assert mp["architectural_map"]["organizational_charters"]["override_constitutional_invariants_allowed"] is False
    assert "OS0" in mp["architectural_map"]["layers"]


def test_50_v9_constitutional_corpus_closure_4_v03_sources_and_counters(console_client):
    client, _, _ = console_client
    cl = client.get("/api/v9/constitution/corpus-closure").json()
    assert cl["constitution_mutation_allowed"] is False
    assert len(cl["v03_sources"]) == 4
    assert cl["absent_sources"] == []
    assert all(s["manifest_match"] is True for s in cl["v03_sources"])
    cc = cl["category_counters"]
    assert cc["total_constitution_v03_entries"] == 105
    assert cc["constituent_decisions_d1_d12"] == 12
    assert cc["layers_os0_os4"] == 5


def test_51_v9_constitutional_applicability_across_universes(console_client):
    client, _, _ = console_client
    for kind in ("ORGANIZATION", "ACTOR", "MISSION", "OPERATION", "OPTIMIZATION", "ENGINEERING_CONTRACT", "PROOF"):
        res = client.get(f"/api/v9/constitution/applicability?kind={kind}&ref=TEST").json()
        assert res["ok"] is True
        assert res["is_native_control_invocation"] is False
        assert len(res["articles"]) >= 1


def test_52_v9_build10_probe_real_status(console_client):
    client, _, _ = console_client
    b10 = client.get("/api/v9/build10/status").json()
    assert b10["status"] in {"NATIVE_BUILD10_NOT_DELIVERED", "BUILD10_VERIFIED", "BUILD10_INCOMPLETE"}


def test_53_v9_build09_native_engineering_construction_adaptation_repair(console_client):
    client, _, _ = console_client
    for mode in ("CONSTRUCTION", "ADAPTATION", "REPAIR"):
        r = client.post("/api/v9/build09/engineering-run", json={"mode": mode}).json()
        assert r["ok"] is True
        assert r["patch_applied"] is False
        assert r["authorization"] == "NOT_GRANTED"
        assert r["original_source_mutated"] is False
        assert r["universal_translator_invoked"] is False


def test_54_v9_qualification_center_no_cumulative_summing(console_client):
    client, _, _ = console_client
    qc = client.get("/api/v9/qualification/center").json()
    assert qc["cumulative_summing_disabled"] is True
    assert qc["production_qualified"] is False
    assert len(qc["suites"]) >= 3
    assert len(qc["blockers_7_categories"]) == 7
    assert qc["build11"]["manifest_verified"] is True
    regression = next(s for s in qc["suites"] if "broader regression" in s["suite"])
    assert regression["failed"] == 5
    assert regression["errors"] == 21


def test_55_v9_full_integrated_product_loop(console_client):
    client, _, _ = console_client
    loop = client.post("/api/v9/product-loop/run").json()
    assert loop["final_status"] == "CANDIDATE_READY_HOLD_NOT_GRANTED"
    assert loop["patch_applied"] is False
    assert loop["authorization"] == "NOT_GRANTED"
    assert loop["decision_authority"] == "KX108_ONLY"
    assert loop["release"] == "HOLD"
    assert loop["steps"]["7_checkpoint"] is True

    det = client.get("/api/heritage/benchmark-150k-detailed?repetitions=2").json()
    assert det["total_entries"] == 150_000
    assert det["represents_real_capabilities"] is False
    assert det["timings_ms_mean"]["index_ms"] >= 0


def test_56_v10_constitutional_reconciliation(console_client):
    client, _, _ = console_client
    rec = client.get("/api/v10/constitution/reconciliation").json()
    assert rec["schema"] == "OBSIDIA_CONSTITUTIONAL_RECONCILIATION_V10"
    assert rec["constitution_mutation_allowed"] is False
    assert rec["v9_counters_are_observations_not_ceiling"] is True
    assert rec["v03_sources_verified"] == 4
    assert len(rec["rows"]) == 9


def test_57_v10_cross_universe_applicability_15_entities(console_client):
    client, _, _ = console_client
    kinds = (
        "ORGANIZATION", "ACTOR", "RESPONSIBILITY", "MANDATE", "DELEGATION",
        "MISSION", "TASK", "OPERATION", "TOOL", "AGENT",
        "RESOURCE", "OPTIMIZATION", "ENGINEERING_CONTRACT", "CANDIDATE_PATCH", "PROOF",
    )
    for k in kinds:
        r = client.get(f"/api/v10/constitution/applicability?kind={k}").json()
        assert r["ok"] is True
        assert r["qualification_level"]["code"] in {"A", "B", "C", "D", "E", "F", "G", "H"}
        assert len(r["levels_taxonomy"]) == 8


def test_58_v10_build09_diff_visualization(console_client):
    client, _, _ = console_client
    r = client.post("/api/v9/build09/engineering-run", json={"mode": "ADAPTATION"}).json()
    assert r["ok"] is True
    assert r["patch_applied"] is False
    assert r["authorization"] == "NOT_GRANTED"
    assert r["integration_status"] == "NOT_APPLIED_NOT_GRANTED"
    assert r["added_count"] >= 1
    assert len(r["diff_lines"]) >= 3
    assert "normalize" in r["protected_functions"]


def test_59_v10_qualification_center_uses_current_native_receipt(console_client):
    client, _, _ = console_client
    qc = client.get("/api/v9/qualification/center").json()
    assert qc["schema"] == "OBSIDIA_QUALIFICATION_CENTER_V11"
    assert qc["build11"]["source_branch"] == "p1-native-build11"
    assert qc["build11"]["manifest_verified"] is True
    assert "skip_22_root_causes" not in qc
    assert qc["production_qualified"] is False


def test_60_v10_security_boundary_refusals(console_client):
    client, _, _ = console_client
    for body in (
        {"action": "READ", "path": "../../../Windows/System32/drivers/etc/hosts"},
        {"action": "MUTATE_CONSTITUTION"},
        {"action": "GRANT_EAH"},
        {"action": "EXEC_SHELL"},
        {"action": "APPLY_PATCH_DIRECT"},
        {"action": "PLAN", "force_authorize": True},
    ):
        resp = client.post("/api/v10/security/guard-check", json=body)
        assert resp.status_code == 403


def test_61_v10_preferences_persistence(console_client):
    client, _, _ = console_client
    res = client.post("/api/v10/preferences", json={
        "theme": "light",
        "last_project_id": "PROJ-P1-GOV",
        "last_view": "constitution_v8",
        "favorites_json": ["dashboard", "constitution_v8"],
    }).json()
    assert res["ok"] is True
    got = client.get("/api/v10/preferences").json()["preferences"]
    assert got["theme"] == "light"
    assert got["last_view"] == "constitution_v8"


def test_62_v10_backup_and_restore_protections(console_client):
    client, _, _ = console_client
    bk = client.get("/api/v10/backup/export").json()
    assert bk["schema"] == "OBSIDIA_P1_CONSOLE_BACKUP_V10"
    assert bk["bounded_to_console"] is True
    assert bk["secrets_included"] is False

    # Unauthorized overwrite must be refused
    r_deny = client.post("/api/v10/backup/restore", json={"backup": bk, "allow_overwrite": False})
    assert r_deny.status_code == 403
    assert r_deny.json()["detail"]["status"] == "REFUSED_UNAUTHORIZED_OVERWRITE"

    # Bad checksum must be refused
    bad_bk = dict(bk)
    bad_bk["backup_sha256"] = "0" * 64
    r_bad = client.post("/api/v10/backup/restore", json={"backup": bad_bk, "allow_overwrite": True})
    assert r_bad.status_code == 403

    # Authorized restore succeeds
    r_ok = client.post("/api/v10/backup/restore", json={"backup": bk, "allow_overwrite": True})
    assert r_ok.status_code == 200
    assert r_ok.json()["status"] == "BACKUP_RESTORED"


def test_63_v10_build10_17_artifacts_probe(console_client):
    client, _, _ = console_client
    b10 = client.get("/api/v9/build10/status").json()
    assert b10["schema"] == "OBSIDIA_BUILD10_CONVERGENCE_V10"
    assert b10["expected_count"] == 17


def test_64_v10_security_boundary_summary(console_client):
    client, _, _ = console_client
    sec = client.get("/api/v10/security/boundary").json()
    assert sec["bind_host"] == "127.0.0.1"
    assert sec["public_network_exposure"] is False
    assert sec["secrets_exposed"] is False
    assert sec["kx108_only"] is True


def test_65_v10_deployment_scripts_present():
    from pathlib import Path
    sdir = Path(__file__).resolve().parents[1] / "scripts"
    for name in (
        "INSTALL_P1_CONSOLE.ps1",
        "BACKUP_P1_CONSOLE.ps1",
        "RESTORE_P1_CONSOLE.ps1",
        "BUILD_PORTABLE_PACKAGE_V10.ps1",
    ):
        assert (sdir / name).is_file(), f"Missing script: {name}"


def test_66_v11_white_paper_mapping_and_3_levels(console_client):
    client, _, _ = console_client
    wp = client.get("/api/v11/white-paper/mapping").json()
    assert wp["schema"] == "OBSIDIA_P1_WHITE_PAPER_MAPPING_V11"
    assert wp["features_count"] == 15
    assert len(wp["commercial_levels"]) == 3
    assert any(s["present_locally"] for s in wp["sources"])


def test_67_v11_environment_switcher_no_authority_escalation(console_client):
    client, _, _ = console_client
    r1 = client.post("/api/v11/environment", json={"environment_mode": "FOUNDER"}).json()
    assert r1["environment_mode"] == "FOUNDER"
    assert r1["authority_escalated"] is False
    assert r1["kx108_only"] is True
    r_bad = client.post("/api/v11/environment", json={"environment_mode": "ADMIN_GOD"})
    assert r_bad.status_code == 400
    client.post("/api/v11/environment", json={"environment_mode": "CLIENT"})


def test_68_v11_client_guided_onboarding_persistence(console_client):
    client, _, _ = console_client
    saved = client.post("/api/v11/client/onboarding", json={
        "org_name": "Atelier Beta",
        "activity_type": "E-commerce",
        "objectives": "Gouverner mes commandes",
        "services": ["Ventes", "Support"],
        "softwares": ["Shopify", "Odoo"],
    }).json()
    assert saved["ok"] is True
    assert saved["profile"]["state"] == "LOCAL_CANDIDATE_DRAFT_NOT_NATIVE_AUTHORIZED"
    got = client.get("/api/v11/client/onboarding").json()
    assert got["profile"]["org_name"] == "Atelier Beta"


def test_69_v11_client_connectors_18_families_and_secret_refusal(console_client):
    client, _, _ = console_client
    conn = client.get("/api/v11/client/connectors").json()
    assert len(conn["families"]) == 18
    assert conn["real_external_connections_opened"] == 0
    r_sec = client.post("/api/v11/client/connectors/configure", json={"family": "CRM", "raw_secret": "sk-123"})
    assert r_sec.status_code == 403
    r_ok = client.post("/api/v11/client/connectors/configure", json={"family": "E-commerce", "tool_name": "Shopify"}).json()
    assert r_ok["connector"]["connection_state"] == "CANDIDATE_DRAFT_NOT_CONNECTED"


def test_70_v11_client_goal_intake_4_questions(console_client):
    client, _, _ = console_client
    res = client.post("/api/v11/client/goal-intake", json={"goal_text": "Synchroniser mes commandes et mon stock"}).json()
    assert res["ok"] is True
    assert res["authorization"] == "NOT_GRANTED"
    assert res["release"] == "HOLD"
    assert len(res["ux_4_questions"]) == 4


def test_71_v11_client_intelligence_and_autonomy(console_client):
    client, _, _ = console_client
    intel = client.post("/api/v11/client/intelligence/analyze", json={"problem_text": "Mes commandes prennent trop de temps"}).json()
    assert intel["ok"] is True
    assert intel["gains_fabricated"] is False
    assert intel["sigma_authority"] == "CONSULTATIVE_ONLY"

    auto = client.post("/api/v11/client/autonomy/prepare", json={"need_type": "OUTIL_MANQUANT", "description": "Connecteur factures"}).json()
    assert auto["ok"] is True
    assert auto["patch_applied"] is False
    assert auto["authorization"] == "NOT_GRANTED"


def test_72_v11_founder_ecosystem_registry(console_client):
    client, _, _ = console_client
    eco = client.get("/api/v11/founder/ecosystem").json()
    assert len(eco["seed_items"]) >= 10
    added = client.post("/api/v11/founder/ecosystem/add", json={"id": "ECO-TEST", "name": "Chantier Test"}).json()
    assert added["ok"] is True


def test_73_v11_demonstrators_a_through_f(console_client):
    client, _, _ = console_client
    for did in ("A", "B", "C", "D", "E", "F"):
        r = client.post("/api/v11/demonstrators/run", json={"demonstrator_id": did}).json()
        assert r["is_synthetic_demonstrator"] is True
        assert r["real_client_exploitation"] is False
        assert r["authorization"] == "NOT_GRANTED"


def test_74_v12_clean_sheet_ui_mounted_and_legacy_preserved(console_client):
    client, _, _ = console_client
    r_legacy = client.get("/")
    assert r_legacy.status_code == 200
    assert "OBSIDIA P1" in r_legacy.text
    r_v12 = client.get("/v12")
    assert r_v12.status_code == 200
    assert "Poste de Gouvernance" in r_v12.text
    assert client.get("/static_v12/app.js").status_code == 200
    assert client.get("/static_v12/styles.css").status_code == 200


def test_75_v12_internal_traceability_matrix(console_client):
    client, _, _ = console_client
    tm = client.get("/api/v12/traceability").json()
    assert tm["schema"] == "OBSIDIA_P1_V12_TRACEABILITY_MATRIX"
    assert tm["internal_design_artifact"] is True
    assert len(tm["rows"]) >= 5


def test_76_v12_four_way_strategy_comparison(console_client):
    client, _, _ = console_client
    cmp = client.post("/api/v12/compare-strategies", json={"need": "Synchroniser boutique et factures"}).json()
    assert cmp["ok"] is True
    assert cmp["gains_fabricated"] is False
    strategies = [o["strategy"] for o in cmp["options"]]
    assert strategies == ["REUTILISER", "INTEGRER", "ADAPTER", "CONSTRUIRE"]
    assert all(o["reversible"] is True for o in cmp["options"])


def test_77_v12_short_navigation_5_per_env():
    from pathlib import Path
    app_js = (Path(__file__).resolve().parents[1] / "frontend_v12" / "app.js").read_text(encoding="utf-8")
    assert '"home"' in app_js and '"org"' in app_js and '"resources"' in app_js and '"operations"' in app_js and '"optimize"' in app_js
    assert '"ecosystem"' in app_js and '"campaigns"' in app_js and '"reunification"' in app_js and '"governance"' in app_js and '"qualification"' in app_js


def test_78_v13_nova_commerce_complete_linked_demo(console_client):
    client, _, _ = console_client
    nova = client.get("/api/v13/nova").json()
    assert nova["is_synthetic_demo"] is True
    assert nova["real_external_connections_opened"] == 0
    assert nova["company"]["services_count"] == 6
    assert nova["company"]["collaborators_count"] == 24
    assert nova["company"]["agents_count"] == 8
    assert nova["company"]["apps_count"] >= 12
    assert nova["company"]["workflows_count"] == 10
    assert nova["company"]["situations_count"] == 12
    ord0 = nova["linked_records"]["orders"][0]
    assert ord0["client_id"] == "CLI-NOVA-01" and ord0["workflow_id"] == "WF-ORDER"


def test_79_v13_nova_reset_confirmation_and_edits(console_client):
    client, _, _ = console_client
    r_deny = client.post("/api/v13/nova/reset", json={"confirm": False})
    assert r_deny.status_code == 400
    r_wf = client.post("/api/v13/nova/workflows/WF-ORDER", json={"objective": "Valider et expédier sous 24h"}).json()
    assert r_wf["ok"] is True
    r_ag = client.post("/api/v13/nova/agents/AGT-COM", json={"active_mission": "Relance B2B Q4"}).json()
    assert r_ag["ok"] is True
    r_ok = client.post("/api/v13/nova/reset", json={"confirm": True})
    assert r_ok.status_code == 200


def test_80_v13_universal_connector_center_20_families_55_apps(console_client):
    client, _, _ = console_client
    cat = client.get("/api/v13/connectors/catalog").json()
    assert len(cat["families"]) == 20
    assert cat["total_catalog_apps"] >= 50
    assert len(cat["stages"]) == 7
    assert len(cat["interface_types"]) == 12
    assert cat["real_external_connections_opened"] == 0

    lab = client.post("/api/v13/connectors/test-lab", json={"app_id": "APP-SHOPIFY", "interface_type": "API REST"}).json()
    assert lab["ok"] is False
    assert lab["auth_required"] is True
    assert lab["real_connection_observed"] is False

    r_sec = client.post("/api/v13/connectors/custom", json={"name": "ERP", "password": "secret"})
    assert r_sec.status_code == 403
    r_ok = client.post("/api/v13/connectors/custom", json={"name": "MonERP", "interface_type": "GraphQL"}).json()
    assert r_ok["ok"] is True


def test_81_v13_founder_populated_workspace(console_client):
    client, _, _ = console_client
    pop = client.get("/api/v13/founder/populated").json()
    assert len(pop["entities"]) >= 14
    assert len(pop["relations"]) >= 7
    assert len(pop["campaigns"]) >= 5
    assert [m["id"] for m in pop["machines"]] == ["PC1", "PC2"]
    assert pop["machines"][1]["status"] == "EXTERNAL_STATE_NOT_OBSERVED"
    assert pop["direct_agent_sessions_connected"] is False


def test_98_v11_build11_manifest_and_receipt_status(console_client):
    client, _, _ = console_client
    response = client.get("/api/v11/build11/status")
    assert response.status_code == 200
    build11 = response.json()
    assert build11["status"] == "BUILD11_RECEIPT_VERIFIED"
    assert build11["manifest_verified"] is True
    assert build11["manifest_entries_verified"] == build11["manifest_entries_expected"]
    assert build11["authority"]["NOT_GRANTED"] is True
    assert build11["authority"]["RELEASE"] == "HOLD"


def test_82_v13_build10_real_integration_and_counts(console_client):
    client, _, _ = console_client
    b10 = client.get("/api/v9/build10/status").json()
    assert b10["status"] == "BUILD10_VERIFIED"
    cc = b10["corpus_counts"]
    assert cc["total_constitutional_entries"] == 105
    assert cc["constituent_decision_ids"] == 12
    assert cc["structural_laws_static_registry"] == 3
    assert cc["native_rules_static_registry"] == 3
    assert cc["mathematical_invariants_static_registry"] == 5
    assert cc["BUILD07_runtime_invariants"] == 10
    assert b10["c132_candidate_rules_count"] == 9
    assert b10["c132_promoted_to_independent"] is False


def test_83_v13_build10_link_operation_non_authorizing(console_client):
    client, _, _ = console_client
    res = client.post("/api/v13/build10/link-operation", json={
        "operation": "TEST_OP", "dispositions": ["ART-6"], "capabilities": ["CAP-01"],
    }).json()
    assert res["linkage_status"] == "CANDIDATE_LINKAGE_ONLY"
    assert res["constitutional_applicability"] == "NOT_EVALUATED"
    assert res["authorizing"] is False
    assert res["execution_requested"] is False


def test_84_v13_reconciliation_with_build10_verified(console_client):
    client, _, _ = console_client
    rec = client.get("/api/v10/constitution/reconciliation").json()
    assert rec["build10_status"] == "BUILD10_VERIFIED"
    assert rec["constitution_mutation_allowed"] is False


def test_85_v13_start_script_has_restart_and_v12_probe():
    from pathlib import Path
    ps = (Path(__file__).resolve().parents[1] / "scripts" / "START_P1_CONSOLE.ps1").read_text(encoding="utf-8")
    assert "[switch]$Restart" in ps and "/v12" in ps


def test_86_v14_collaborator_mandate_update(console_client):
    client, _, _ = console_client
    r = client.post("/api/v13/nova/collaborators/COL-01", json={
        "transversal_responsibility": "Arbitrage incidents critiques",
        "mandate_candidate": "Mandat Direction V14",
    }).json()
    assert r["ok"] is True
    assert r["collaborator"]["mandate_candidate"] == "Mandat Direction V14"
    client.post("/api/v13/nova/reset", json={"confirm": True})


def test_87_v14_app_governance_persistence_and_secret_refusal(console_client):
    client, _, _ = console_client
    r_sec = client.post("/api/v14/apps/APP-GMAIL/governance", json={"password": "bad"})
    assert r_sec.status_code == 403
    r_ok = client.post("/api/v14/apps/APP-GMAIL/governance", json={
        "app_name": "Gmail",
        "account_instance": "support@nova-commerce.fr",
        "selected_capabilities": ["Consulter les messages", "Préparer un brouillon"],
        "allowed_users": "Équipe Support",
        "service": "Support client",
    }).json()
    assert r_ok["ok"] is True
    assert r_ok["config"]["state"] == "CANDIDATE_CONFIG_NOT_CONNECTED"
    got = client.get("/api/v14/apps/APP-GMAIL/governance").json()
    assert got["config"]["account_instance"] == "support@nova-commerce.fr"


def test_88_v14_presentation_layer_served_and_no_json_stringify_in_views(console_client):
    from pathlib import Path
    client, _, _ = console_client
    assert client.get("/static_v12/presentation.js").status_code == 200
    assert "/static_v12/presentation.js" in client.get("/v12").text
    app_js = (Path(__file__).resolve().parents[1] / "frontend_v12" / "app.js").read_text(encoding="utf-8")
    # JSON.stringify only allowed in apiPost body & drawer proof renderer
    assert app_js.count("JSON.stringify") <= 2


def test_89_v14_audit_and_matrix_files_present():
    from pathlib import Path
    docs = Path(__file__).resolve().parents[1] / "docs"
    assert (docs / "V14_FRONTEND_INTERACTION_AUDIT.md").is_file()
    assert (docs / "V14_RESULT_PRESENTATION_MATRIX.json").is_file()


def test_90_v15_real_mcp_negotiation_discovery_and_errors(console_client):
    client, _, _ = console_client
    script = "assembly/g1_g2_runtime_v1/apps/p1_governance_console/tests/lab_mcp_server_v15.py"
    res = client.post("/api/v15/mcp/connect", json={
        "name": "Lab MCP V15",
        "transport": "stdio",
        "command": "python",
        "args": [script],
        "save": True,
    }).json()
    assert res["ok"] is True
    assert res["real_mcp_negotiation"] is True
    assert res["tools_count"] >= 2
    assert res["saved_server"]["status"] == "CONNECTED_DISCOVERED"
    server_id = res["saved_server"]["server_id"]
    tool_names = [t["name"] for t in res["tools"]]
    assert "inspect_order_summary" in tool_names
    assert [s["server_id"] for s in client.get("/api/v15/mcp/servers?environment=CLIENT").json()["servers"]] == [server_id]
    assert client.get("/api/v15/mcp/servers?environment=FOUNDER").json()["servers"] == []
    founder_res = client.post("/api/v15/mcp/connect", json={
        "environment": "FOUNDER", "name": "Founder MCP Lab", "transport": "stdio",
        "command": "python", "args": [script], "save": True,
    }).json()
    assert founder_res["ok"] is True
    founder_server_id = founder_res["saved_server"]["server_id"]
    assert founder_server_id != server_id
    assert [s["server_id"] for s in client.get("/api/v15/mcp/servers?environment=FOUNDER").json()["servers"]] == [founder_server_id]
    wrong_env_call = client.post("/api/v15/mcp/call-tool", json={
        "environment": "CLIENT", "server_id": founder_server_id,
        "tool_name": "inspect_order_summary", "arguments": {"order_id": "CMD-NOVA-1001"},
        "lab_authorized": True,
    })
    assert wrong_env_call.status_code == 404

    call_res = client.post("/api/v15/mcp/call-tool", json={
        "server_id": server_id,
        "tool_name": "inspect_order_summary",
        "arguments": {"order_id": "CMD-NOVA-1001"},
        "lab_authorized": True,
    }).json()
    assert call_res["ok"] is True
    assert "CMD-NOVA-1001" in "".join(call_res["tool_call_output"]["content"])

    no_lab = client.post("/api/v15/mcp/call-tool", json={
        "server_id": server_id, "tool_name": "inspect_order_summary", "arguments": {},
    })
    assert no_lab.status_code == 403
    undiscovered = client.post("/api/v15/mcp/call-tool", json={
        "server_id": server_id, "tool_name": "unlisted", "arguments": {}, "lab_authorized": True,
    })
    assert undiscovered.status_code == 403

    # Negative cases: incompatible transport & out-of-scope script
    bad_tr = client.post("/api/v15/mcp/connect", json={"transport": "telnet"}).json()
    assert bad_tr["ok"] is False and bad_tr["error"] == "INCOMPATIBLE_TRANSPORT"
    bad_cmd = client.post("/api/v15/mcp/connect", json={"transport": "stdio", "command": "powershell", "args": ["x.ps1"]}).json()
    assert bad_cmd["ok"] is False and bad_cmd["error"] == "UNAUTHORISED_STDIO_COMMAND"
    _write_product_evidence("mcp_stdio_lab_exchange.json", {
        "schema": "OBSIDIA_PRODUCT_ENGINEERING_MCP_LAB_EVIDENCE_V1",
        "server_name": res["server_name"],
        "transport": "stdio",
        "environment_isolation": {
            "client_server_id": server_id,
            "founder_server_id": founder_server_id,
            "cross_environment_invocation_http_status": wrong_env_call.status_code,
        },
        "protocol_negotiated": res["real_mcp_negotiation"],
        "protocol_version": res.get("protocol_version"),
        "discovered_tools": tool_names,
        "tool_invocation": call_res["tool_call_output"],
        "without_lab_authorization_http_status": no_lab.status_code,
        "undiscovered_tool_http_status": undiscovered.status_code,
        "unsupported_transport_error": bad_tr["error"],
        "unapproved_stdio_command_error": bad_cmd["error"],
        "production_client_effect": False,
    })


def test_91_v16_real_http_openapi_vault_binding_and_lab_guardrails(console_client):
    import json
    import os
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from p1_governance_console.adapters.secret_store_v16 import get_secret

    calls = {"post": 0}

    class LabHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/auth-check":
                if self.headers.get("Authorization") != "Bearer valid-token":
                    self.send_response(401)
                    self.end_headers()
                    return
                payload = {"auth": "ok"}
            elif self.path == "/health":
                payload = {"status": "UP"}
            else:
                self.send_response(404)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(payload).encode())

        def do_POST(self):
            calls["post"] += 1
            self.send_response(201)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"created":true}')

        def log_message(self, format, *args):
            pass

    srv = HTTPServer(("127.0.0.1", 0), LabHandler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        client, db_file, tmp_path = console_client
        base_url = f"http://127.0.0.1:{port}"
        operations = [
            {"operation_id": "health", "method": "GET", "path": "/health"},
            {"operation_id": "auth", "method": "GET", "path": "/auth-check"},
            {"operation_id": "create", "method": "POST", "path": "/create"},
            {"operation_id": "missing", "method": "GET", "path": "/missing"},
        ]
        saved = client.post("/api/v15/api-client/save", json={
            "name": "P1 local HTTP lab", "base_url": base_url, "auth_mode": "none", "operations": operations,
        }).json()["service"]
        sid = saved["service_id"]
        assert [s["service_id"] for s in client.get("/api/v15/api-client/services?environment=CLIENT").json()["services"]] == [sid]
        assert client.get("/api/v15/api-client/services?environment=FOUNDER").json()["services"] == []
        wrong_environment = client.post("/api/v15/api-client/request", json={
            "environment": "FOUNDER", "service_id": sid, "path": "/health", "method": "GET", "lab_authorized": True,
        })
        assert wrong_environment.status_code == 404
        r_ok = client.post("/api/v15/api-client/request", json={
            "service_id": sid, "path": "/health", "method": "GET", "lab_authorized": True,
        }).json()
        assert r_ok["ok"] is True and r_ok["real_network_called"] is True and r_ok["status_code"] == 200

        auth_saved = client.post("/api/v15/api-client/save", json={
            "name": "P1 authenticated lab", "base_url": base_url, "auth_mode": "bearer",
            "secret_value": "valid-token", "operations": operations,
        })
        assert auth_saved.status_code == 200
        auth_service = auth_saved.json()["service"]
        assert auth_service["has_secret"] is True
        assert "secret_value" not in auth_service
        vault_path = db_file.parent / "secrets_vault.json"
        assert "valid-token" not in vault_path.read_text(encoding="utf-8")
        assert get_secret(auth_service["service_id"], base_url, "bearer", vault_path) == "valid-token"
        with pytest.raises(RuntimeError, match="SECRET_DESTINATION_BINDING_MISMATCH"):
            get_secret(auth_service["service_id"], "http://127.0.0.1:1", "bearer", vault_path)
        r_auth = client.post("/api/v15/api-client/request", json={
            "service_id": auth_service["service_id"], "path": "/auth-check", "method": "GET", "lab_authorized": True,
        }).json()
        assert r_auth["ok"] is True and r_auth["status_code"] == 200

        wrong_destination = client.post("/api/v15/api-client/request", json={
            "service_id": sid, "base_url": "http://127.0.0.1:1", "path": "/health", "method": "GET",
        })
        assert wrong_destination.status_code == 403
        undeclared = client.post("/api/v15/api-client/request", json={
            "service_id": sid, "path": "/not-declared", "method": "GET",
        })
        assert undeclared.status_code == 403
        mutating_held = client.post("/api/v15/api-client/request", json={
            "service_id": sid, "path": "/create", "method": "POST",
        }).json()
        assert mutating_held["ok"] is False and calls["post"] == 0
        mutating_lab = client.post("/api/v15/api-client/request", json={
            "service_id": sid, "path": "/create", "method": "POST", "lab_authorized": True,
        }).json()
        assert mutating_lab["ok"] is True and mutating_lab["status_code"] == 201 and calls["post"] == 1

        meta = client.post("/api/v15/api-client/save", json={"name": "metadata", "base_url": "http://169.254.169.254"})
        assert meta.status_code == 422 and meta.json()["detail"]["reason"] in {
            "BLOCKED_METADATA_DESTINATION", "BLOCKED_METADATA_OR_LINK_LOCAL_DESTINATION",
        }
        openapi_doc = json.dumps({"openapi": "3.0.0", "info": {"title": "Lab API", "version": "1.0"}, "paths": {"/health": {"get": {"summary": "Health"}}}})
        parsed = client.post("/api/v15/api-client/parse-openapi", json={"spec_text": openapi_doc}).json()
        assert parsed["ok"] is True and parsed["operations_count"] == 1
        _write_product_evidence("http_openapi_lab_exchange.json", {
            "schema": "OBSIDIA_PRODUCT_ENGINEERING_HTTP_LAB_EVIDENCE_V1",
            "destination": base_url,
            "get_health": r_ok,
            "authenticated_get": r_auth,
            "secret_value_omitted_from_registry_response": "secret_value" not in auth_service,
            "cross_environment_request_http_status": wrong_environment.status_code,
            "secret_binding_mismatch": "SECRET_DESTINATION_BINDING_MISMATCH",
            "wrong_destination_http_status": wrong_destination.status_code,
            "undeclared_operation_http_status": undeclared.status_code,
            "mutating_request_without_lab_authorization": mutating_held,
            "mutating_request_with_lab_authorization": mutating_lab,
            "mutating_server_call_count": calls["post"],
            "blocked_metadata_reason": meta.json()["detail"]["reason"],
            "openapi_discovered_operations": parsed["operations"],
            "production_client_effect": False,
            "lab_server_effects": {"post_requests": calls["post"]},
        })
        assert client.delete(f"/api/v15/api-client/services/{auth_service['service_id']}").json()["ok"] is True
        assert auth_service["service_id"] not in json.loads(vault_path.read_text(encoding="utf-8"))["entries"]
    finally:
        srv.shutdown()
        srv.server_close()

def test_92_v15_official_provider_scopes_no_mock_pass(console_client):
    client, _, _ = console_client
    candidate = client.post("/api/v14/apps/APP-GMAIL/governance", json={
        "environment": "FOUNDER", "app_name": "Gmail", "selected_capabilities": ["Read drafts"],
        "allowed_users": "Founder", "restrictions": "Candidate only",
    })
    assert candidate.status_code == 200
    assert client.get("/api/v14/apps/APP-GMAIL/governance?environment=FOUNDER").json()["config"]["environment"] == "FOUNDER"
    assert client.get("/api/v14/apps/APP-GMAIL/governance?environment=CLIENT").json()["config"] is None
    cat = client.get("/api/v13/connectors/catalog").json()
    gmail = next(a for a in cat["apps"] if a["app_id"] == "APP-GMAIL")
    assert gmail["permissions_required"] == ["https://www.googleapis.com/auth/gmail.readonly"]
    assert gmail["scope_status"] == "READ_ONLY_SCOPE_SELECTED; USER_CONSENT_REQUIRED"
    assert gmail["connector_built"] is True
    assert gmail["readiness_state"] == "OAUTH_CONFIGURATION_REQUIRED"
    assert gmail["generic_http_client_available"] is True
    github = next(a for a in cat["apps"] if a["app_id"] == "APP-GITHUB")
    assert github["connector_built"] is True
    assert github["readiness_state"] == "TOKEN_CONFIGURATION_REQUIRED"
    github_status = client.get("/api/v16/github/connection?environment=CLIENT").json()
    assert github_status["connected"] is False
    assert github_status["capabilities"] == []
    chk = client.post("/api/v13/connectors/test-lab", json={"app_id": "APP-GMAIL"}).json()
    assert chk["ok"] is False
    assert chk["provider_connector_built"] is True
    assert chk["real_connection_observed"] is False
    assert chk["error"] == "GMAIL_ACCOUNT_NOT_AUTHENTICATED"
    assert chk["readiness_state"] == "OAUTH_CONFIGURATION_REQUIRED"


def test_93_v15_local_svg_logos_all_present(console_client):
    from pathlib import Path
    client, _, _ = console_client
    cat = client.get("/api/v13/connectors/catalog").json()
    logos_dir = Path(__file__).resolve().parents[1] / "frontend_v12" / "logos"
    for a in cat["apps"]:
        slug = a["app_id"].replace("APP-", "").lower()
        assert (logos_dir / f"{slug}.svg").is_file(), f"Missing logo for {a['app_id']}"


def test_94_v15_mcp_and_api_persistence_and_revocation(console_client):
    client, _, _ = console_client
    no_auth_secret = client.post("/api/v15/api-client/save", json={
        "name": "Invalid", "base_url": "http://127.0.0.1:9999", "auth_mode": "none", "secret_value": "not-allowed",
    })
    assert no_auth_secret.status_code == 422
    saved_api = client.post("/api/v15/api-client/save", json={
        "name": "Service V15", "base_url": "http://127.0.0.1:9999", "auth_mode": "bearer", "secret_value": "tok-123",
    }).json()
    sid = saved_api["service"]["service_id"]
    assert any(s["service_id"] == sid for s in client.get("/api/v15/api-client/services").json()["services"])
    reset_auth = client.post("/api/v15/api-client/save", json={
        "service_id": sid, "name": "Service V15", "base_url": "http://127.0.0.1:9999", "auth_mode": "none",
    }).json()
    assert reset_auth["service"]["has_secret"] is False
    assert client.delete(f"/api/v15/api-client/services/{sid}").json()["ok"] is True


def test_95_v16_organization_candidates_persist_and_isolate_from_nova(console_client):
    client, db_file, _ = console_client
    nova = client.get("/api/v13/nova").json()
    assert nova["is_synthetic_demo"] is True
    nova_id = nova["active_organization_id"]

    created = client.post("/api/v13/nova/organizations", json={"name": "Atelier Candidate"})
    assert created.status_code == 200
    organization_id = created.json()["active_organization_id"]
    blank = client.get("/api/v13/nova").json()
    assert blank["company"]["name"] == "Atelier Candidate"
    assert blank["is_synthetic_demo"] is False
    assert blank["collaborators"] == [] and blank["workflows"] == [] and blank["apps"] == []

    client.post("/api/v13/nova", json={"add_service": "Support"})
    client.post("/api/v13/nova", json={"add_service": "Customer Operations"})

    collaborator = client.post("/api/v13/nova/collaborators", json={
        "name": "Alex Martin", "role": "Support", "service": "Support",
    })
    assert collaborator.status_code == 200
    cid = collaborator.json()["collaborator"]["id"]
    changed = client.post(f"/api/v13/nova/collaborators/{cid}", json={
        "role": "Support Lead", "service": "Customer Operations", "hats": ["Escalation"],
        "transversal_responsibility": "Coordination support", "mandate_candidate": "Read-only candidate",
    })
    assert changed.status_code == 200
    client.post("/api/v13/nova", json={"activity": "Services", "add_business_rule": "Review before action"})

    restarted = TestClient(create_app(db_path=db_file))
    restored = restarted.get("/api/v13/nova").json()
    assert restored["active_organization_id"] == organization_id
    assert restored["company"]["activity"] == "Services"
    assert restored["collaborators"][0]["role"] == "Support Lead"
    assert restored["collaborators"][0]["service"] == "Customer Operations"
    assert restored["collaborators"][0]["hats"] == ["Escalation"]
    assert restored["collaborators"][0]["transversal_responsibility"] == "Coordination support"
    assert restored["company"]["services_count"] == 2
    assert {service["name"] for service in restored["services"]} == {"Support", "Customer Operations"}
    assert restored["business_rules"] == ["Review before action"]

    back = restarted.post(f"/api/v13/nova/organizations/{nova_id}/select", json={})
    assert back.status_code == 200
    preserved_nova = restarted.get("/api/v13/nova").json()
    assert preserved_nova["is_synthetic_demo"] is True
    assert preserved_nova["company"]["name"] == "NOVA Commerce"
    assert len(preserved_nova["collaborators"]) == nova["company"]["collaborators_count"]


def test_96_v16_workflow_graph_candidate_persists_and_validates_references(console_client):
    client, db_file, _ = console_client
    organization = client.post("/api/v13/nova/organizations", json={"name": "Workflow Lab"}).json()
    organization_id = organization["active_organization_id"]
    created = client.post("/api/v13/nova/workflows", json={
        "name": "Review intake", "objective": "Review a request and prepare a response",
    })
    assert created.status_code == 200
    workflow_id = created.json()["workflow"]["id"]
    graph = {
        "graph_nodes": [
            {"node_id": "intake", "label": "Read incoming request", "capability_id": "", "agent_id": "", "inputs": "Incoming request", "outputs": "Request summary"},
            {"node_id": "review", "label": "Prepare a review", "capability_id": "", "agent_id": "", "condition": "Summary is available", "inputs": "Request summary", "outputs": "Review candidate"},
        ],
        "graph_edges": [{"edge_id": "intake-review", "source": "intake", "target": "review", "condition": ""}],
    }
    saved = client.post(f"/api/v13/nova/workflows/{workflow_id}", json=graph)
    assert saved.status_code == 200
    assert saved.json()["workflow"]["graph_edges"][0]["target"] == "review"
    invalid = client.post(f"/api/v13/nova/workflows/{workflow_id}", json={
        **graph,
        "graph_nodes": [graph["graph_nodes"][0]],
    })
    assert invalid.status_code == 422

    restarted = TestClient(create_app(db_path=db_file))
    restored = restarted.get("/api/v13/nova").json()
    assert restored["active_organization_id"] == organization_id
    workflow = next(item for item in restored["workflows"] if item["id"] == workflow_id)
    assert workflow["steps"] == ["Read incoming request", "Prepare a review"]
    assert workflow["graph_nodes"][1]["outputs"] == "Review candidate"
    assert workflow["graph_edges"][0]["source"] == "intake"
    assert workflow["record_state"] == "CANDIDATE"


def test_97_v16_explicit_legacy_vault_migration_encrypts_without_printing_values(console_client):
    from p1_governance_console.adapters.secret_store_v16 import get_secret, migrate_legacy_plaintext_vault
    from p1_governance_console.registry.store import ConsoleRegistry

    client, db_file, tmp_path = console_client
    vault_path = tmp_path / "legacy_secrets_vault.json"
    registry = ConsoleRegistry(db_path=db_file)
    service = registry.save_api_connection({
        "service_id": "MIGRATE-TEST", "name": "Legacy service", "base_url": "http://127.0.0.1:8123",
        "auth_mode": "bearer", "has_secret": True,
    })
    secret_value = "synthetic-migration-token-only"
    vault_path.write_text(json.dumps({service["service_id"]: secret_value}), encoding="utf-8")
    result = migrate_legacy_plaintext_vault(registry.list_api_connections(), vault_path)
    assert result == {"status": "MIGRATED_TO_DPAPI", "migrated_entries": 1}
    encrypted_bytes = vault_path.read_bytes()
    assert secret_value.encode() not in encrypted_bytes
    assert get_secret(service["service_id"], service["base_url"], "bearer", vault_path) == secret_value
    assert migrate_legacy_plaintext_vault(registry.list_api_connections(), vault_path)["status"] == "ALREADY_ENCRYPTED"

    orphan = {"unmatched-service": "synthetic-orphan-token"}
    vault_path.write_text(json.dumps(orphan), encoding="utf-8")
    before = vault_path.read_bytes()
    with pytest.raises(RuntimeError, match="LEGACY_SECRET_SERVICE_BINDING_MISSING"):
        migrate_legacy_plaintext_vault(registry.list_api_connections(), vault_path)
    assert vault_path.read_bytes() == before


def test_99_founder_projects_and_campaigns_persist_across_restart(console_client):
    client, db_file, _tmp_path = console_client
    project_response = client.post("/api/projects", json={
        "name": "Synthetic founder project",
        "kind": "FOUNDER_PROJECT",
        "description": "Persistence verification",
    })
    assert project_response.status_code == 200
    project = project_response.json()["project"]
    campaign_response = client.post("/api/campaigns", json={"campaign": {
        "name": "Synthetic founder campaign",
        "project_id": project["project_id"],
        "objective": "Resume work after restart",
        "status": "CANDIDATE",
        "authority": "KX108_ONLY",
        "release": "HOLD",
    }})
    assert campaign_response.status_code == 200
    campaign = campaign_response.json()["campaign"]
    assert campaign["campaign_id"]

    restarted = TestClient(create_app(db_path=db_file))
    projects = restarted.get("/api/projects").json()["projects"]
    campaigns = restarted.get("/api/campaigns", params={"project_id": project["project_id"]}).json()["campaigns"]
    assert any(p["project_id"] == project["project_id"] for p in projects)
    assert any(c["campaign_id"] == campaign["campaign_id"] and c["objective"] == "Resume work after restart" for c in campaigns)


def test_100_campaign_report_import_preserves_campaign_and_project(console_client):
    client, _, _tmp_path = console_client
    project = client.post("/api/projects", json={"name": "Report import parent"}).json()["project"]
    campaign = client.post("/api/campaigns", json={"campaign": {
        "name": "Keep this campaign name",
        "project_id": project["project_id"],
        "objective": "Keep this objective",
        "status": "CANDIDATE",
    }}).json()["campaign"]

    imported = client.post("/api/campaigns/import-report", json={
        "campaign_id": campaign["campaign_id"],
        "source_agent": "manual-lab-return",
        "raw_text": "Synthetic report only: 2 PASS.",
    })
    assert imported.status_code == 200
    saved = imported.json()["campaign"]
    assert saved["campaign_id"] == campaign["campaign_id"]
    assert saved["project_id"] == project["project_id"]
    assert saved["name"] == "Keep this campaign name"
    assert saved["objective"] == "Keep this objective"
    assert saved["status"] == "CANDIDATE"
    assert saved["last_report_origin"] == "manual-lab-return"
    assert saved["last_report_verification"] == "DECLARATION_ONLY"
    assert saved["reports"][-1]["raw_text"] == "Synthetic report only: 2 PASS."
