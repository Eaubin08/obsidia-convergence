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
    # Un processus Client est introuvable depuis l'espace Fondateur (organisations séparées).
    assert client.post(f"/api/v16/workflows/{loop}/run", json={"environment": "FOUNDER"}).status_code == 404


FOUNDER = {"X-Obsidia-Environment": "FOUNDER"}


def test_founder_has_its_own_blank_organization_separate_from_client(tmp_path):
    client = _client(tmp_path)
    founder = client.get("/api/v13/nova", headers=FOUNDER).json()
    assert founder["company"]["name"] == "Obsidia" and founder["is_synthetic_demo"] is False
    assert [o["name"] for o in founder["organizations"]] == ["Obsidia"]
    assert founder["collaborators"] == [] and founder["workflows"] == []
    customer = client.get("/api/v13/nova").json()
    assert customer["is_synthetic_demo"] is True and all(o["name"] != "Obsidia" for o in customer["organizations"])


def test_organizations_and_workflows_do_not_cross_environments(tmp_path):
    client = _client(tmp_path)
    created = client.post("/api/v13/nova/organizations", json={"name": "Ma boutique"}).json()
    client_org = created["active_organization_id"]
    founder_orgs = client.get("/api/v13/nova", headers=FOUNDER).json()["organizations"]
    assert all(o["organization_id"] != client_org for o in founder_orgs)
    # sélectionner depuis l'autre espace est refusé
    assert client.post(f"/api/v13/nova/organizations/{client_org}/select", json={}, headers=FOUNDER).status_code == 404
    founder_workflow = client.post("/api/v13/nova/workflows", json={"name": "Processus Obsidia", "objective": "x"}, headers=FOUNDER).json()["workflow"]["id"]
    assert all(w["id"] != founder_workflow for w in client.get("/api/v13/nova").json()["workflows"])
    assert any(w["id"] == founder_workflow for w in client.get("/api/v13/nova", headers=FOUNDER).json()["workflows"])


def test_founder_can_save_and_run_its_own_workflow_read_only(tmp_path):
    client = _client(tmp_path)
    wid = client.post("/api/v13/nova/workflows", json={"name": "Essai fondateur", "objective": "Lecture"}, headers=FOUNDER).json()["workflow"]["id"]
    saved = client.post(f"/api/v13/nova/workflows/{wid}", headers=FOUNDER, json={"name": "Essai fondateur", "objective": "Lecture", "graph_nodes": [_node("a", "Note")], "graph_edges": []})
    assert saved.status_code == 200, saved.text
    run = client.post(f"/api/v16/workflows/{wid}/run", json={"environment": "FOUNDER"}, headers=FOUNDER).json()["run"]
    assert run["environment"] == "FOUNDER" and run["real_client_effect"] is False
    assert client.get(f"/api/v16/workflows/{wid}/runs?environment=CLIENT").json()["runs"] == []
    assert len(client.get(f"/api/v16/workflows/{wid}/runs?environment=FOUNDER").json()["runs"]) == 1
    # la démonstration NOVA ne peut pas être réinitialisée depuis l'espace Fondateur
    assert client.post("/api/v13/nova/reset", json={"confirm": True}, headers=FOUNDER).status_code == 422


def test_capability_matrix_is_served_read_only_with_published_counts(tmp_path):
    data = _client(tmp_path).get("/api/v16/capability-matrix").json()
    assert len(data["capabilities"]) == 27 and data["read_only"] is True
    assert data["counts"] == {"Construite et qualifiée (sandbox)": 8, "Construite, qualification partielle": 12, "Envisagée": 3, "Non établie": 4}
    assert data["production_authorization"] == "HOLD" and all(c["operational_authorization"] == "HOLD" for c in data["capabilities"])
    assert len(data["sha256"]) == 64


def test_kx108_decisions_are_held_traced_and_never_authorize(tmp_path):
    client = _client(tmp_path)
    status = client.get("/api/v16/kx108/status").json()
    assert status["decision_authority"] == "KX108_ONLY" and status["frontend_authority"] == "NONE" and status["read_only"] is True
    for operation in ("CREATE_TARGET_FROM_SOURCE", "UPDATE_TARGET_FROM_SOURCE", "WORLD_ACTION"):
        verdict = client.post("/api/governed/execute-attempt", json={"operation": operation}).json()["native_verdict"]
        assert verdict["status"] == "HOLD" and verdict["execution_authorized"] is False and verdict["target_mutated"] is False
    traced = [o for o in client.get("/api/audit").json()["operations"] if o["kind"] == "GOVERNED_EXECUTE_ATTEMPT"]
    assert len(traced) == 3 and all(o["status"] == "HOLD" for o in traced)
    root = client.post("/api/audit/merkle", json={"digests": ["a" * 64, "b" * 64]}).json()["result"]
    assert root["status"] == "MERKLE_ROOT_COMPUTED_READ_ONLY" and root["root"].startswith("fa0dafbf")
    assert client.post("/api/audit/merkle", json={"digests": ["xyz"]}).json()["result"]["status"] == "HOLD"


def _vote(index, verdict, confidence, **extra):
    return {"agent_id": f"avis-{index}", "domain": "tooling_build", "claim": f"constat {index}", "proposed_verdict": verdict, "confidence": confidence, **extra}


def test_sigma_tooling_advisory_is_consultative_traced_and_never_authorizes(tmp_path):
    client = _client(tmp_path)
    ok = client.post("/api/v16/sigma/tooling-advisory", json={"votes": [_vote(i, "ACT", 0.9) for i in range(4)]}).json()
    assert ok["ok"] is True and ok["execution_authorized"] is False and ok["action_ticket_issued"] is False and ok["target_mutated"] is False
    assert ok["advisory"]["guard_gate_observed"] == "HOLD" and ok["input_provenance"] == "CALLER_SUPPLIED_UNATTESTED"
    mixed = client.post("/api/v16/sigma/tooling-advisory", json={"votes": [_vote(0, "ACT", 0.9), _vote(1, "HOLD", 0.6, unknowns=["inconnu"]), _vote(2, "ACT", 0.8), _vote(3, "BLOCK", 0.7, risk_flags=["risque"])]}).json()
    assert mixed["advisory"]["market_verdict"] == "BUILD_HOLD" and mixed["advisory"]["risk_flags"] == ["risque"]
    traced = [o for o in client.get("/api/audit").json()["operations"] if o["kind"] == "SIGMA_TOOLING_ADVISORY"]
    assert len(traced) == 2 and all(o["status"] == "ADVISORY_ONLY" for o in traced)


def test_sigma_tooling_advisory_refuses_wrong_quorum_duplicates_and_forged_fields(tmp_path):
    client = _client(tmp_path)
    assert client.post("/api/v16/sigma/tooling-advisory", json={"votes": [_vote(i, "ACT", 0.9) for i in range(3)]}).status_code == 422
    duplicate = [_vote(0, "ACT", 0.9)] * 4
    assert client.post("/api/v16/sigma/tooling-advisory", json={"votes": duplicate}).status_code == 422
    forged = [_vote(i, "ACT", 0.9) for i in range(4)]
    forged[0]["authority_level"] = "mandatory"
    assert client.post("/api/v16/sigma/tooling-advisory", json={"votes": forged}).status_code == 422
    assert client.post("/api/v16/sigma/tooling-advisory", json={"votes": [_vote(i, "OUI", 0.9) for i in range(4)]}).status_code == 422
    assert client.post("/api/v16/sigma/tooling-advisory", json={}).status_code == 422


def test_organization_completeness_uses_native_build_profile_and_grants_nothing(tmp_path):
    client = _client(tmp_path)
    for environment, headers in (("FOUNDER", FOUNDER), ("CLIENT", {})):
        data = client.get(f"/api/v16/organization/completeness?environment={environment}", headers=headers).json()
        profile = data["profile"]
        assert data["connected"] is True and data["read_only"] is True and data["grants_authority"] is False
        assert profile["schema"] == "P1_PRODUCT_ORGANIZATION_COMPLETENESS_V1"
        assert profile["organization_recognized"] is False and profile["authority_granted"] is False
        assert profile["mandate_activated"] is False and profile["execution_authorized"] is False and profile["registry_mutated"] is False
        assert "MANDATE_CANDIDACY_ACTIVATION_AND_REVOCATION_NOT_REPRESENTED_BY_C1" in profile["contract_limits"]
    founder = client.get("/api/v16/organization/completeness?environment=FOUNDER", headers=FOUNDER).json()
    assert founder["organization_name"] == "Obsidia"
    # le Fondateur peut désormais relier ses propres objets (organisation séparée)
    composition = client.get("/api/v16/composition?environment=FOUNDER", headers=FOUNDER).json()
    assert composition["available"] is True and composition["organization_id"] == "ORG-FOUNDER"


def test_assignments_profile_is_native_honest_and_actionable(tmp_path):
    client = _client(tmp_path)
    client.post("/api/v13/nova", json={"add_service": "Support client"}, headers=FOUNDER)
    client.post("/api/v13/nova/collaborators", json={"name": "Camille Martin", "role": "Responsable du support", "service": "Support client"}, headers=FOUNDER)
    first = client.get("/api/v16/organization/assignments?environment=FOUNDER", headers=FOUNDER).json()
    assert first["connected"] is True and first["grants_authority"] is False and first["mandate_activated"] is False and first["identity_authenticated"] is False
    person = first["people"][0]
    codes = {d["code"] for d in person["diagnostics"]}
    assert "ROLE_ORGANIZATION_LINK_MISSING" in codes and "ACTOR_IDENTITY_NOT_AUTHENTICATED" in codes
    assert "ASSIGNMENT_INTERVAL_INVALID" not in codes  # aucune période n'est inventée
    org = client.get("/api/v13/nova", headers=FOUNDER).json()
    link = client.post("/api/v16/composition/relations", headers=FOUNDER, json={"environment": "FOUNDER", "relation_kind": "HAS_ROLE", "from_record_id": "ORG-FOUNDER", "to_record_id": person["id"]})
    assert link.status_code == 200 and link.json()["authorizes_action"] is False, link.text
    after = client.get("/api/v16/organization/assignments?environment=FOUNDER", headers=FOUNDER).json()["people"][0]
    assert "ROLE_ORGANIZATION_LINK_MISSING" not in {d["code"] for d in after["diagnostics"]}
    assert org["company"]["name"] == "Obsidia"


def test_workflow_structure_analysis_uses_native_build08_and_flags_unassigned_steps(tmp_path):
    client = _client(tmp_path)
    people = client.post("/api/v13/nova/collaborators", json={"name": "Ana", "role": "Analyste", "service": "X"}, headers=FOUNDER)
    nodes = [_node("a", "Premier"), {**_node("b", "Second"), "responsible": ""}]
    wid = _workflow_in(client, nodes, [{"edge_id": "e1", "source": "a", "target": "b", "condition": ""}])
    data = client.post(f"/api/v16/workflows/{wid}/analysis", json={"environment": "FOUNDER"}, headers=FOUNDER).json()
    assert data["connected"] is True and data["authorizing"] is False and data["status"] == "ANALYZED"
    kinds = [(f["kind"], f["entity"]) for f in data["findings"]]
    assert ("RESPONSIBILITY_UNASSIGNED", "RESP-a") in kinds and ("RESPONSIBILITY_UNASSIGNED", "RESP-b") in kinds
    assert data["labels"]["RESP-a"] == "Premier"
    assert client.post("/api/v16/workflows/WF-NOPE/analysis", json={"environment": "FOUNDER"}, headers=FOUNDER).status_code == 404
    assert people.status_code in (200, 422)


def _workflow_in(client, nodes, edges):
    wid = client.post("/api/v13/nova/workflows", json={"name": "Analyse", "objective": "x"}, headers=FOUNDER).json()["workflow"]["id"]
    saved = client.post(f"/api/v13/nova/workflows/{wid}", headers=FOUNDER, json={"name": "Analyse", "objective": "x", "graph_nodes": nodes, "graph_edges": edges})
    assert saved.status_code == 200, saved.text
    return wid


def test_build11_resource_admission_never_authorizes_and_is_traced(tmp_path):
    client = _client(tmp_path)
    contract = {"mission_id": "M-1", "objective": "Lire", "scope": ["lecture"], "agent": "Claude", "tools": [], "skills": [], "resources": ["depot-a"],
                "environment": "LAB", "source_refs": ["p1:ui"], "effect_policy": "NO_CLIENT_REAL_EFFECT"}
    declared = client.post("/api/v16/build11/resource-admission", json={"contract": contract, "resource_id": "depot-a"}).json()
    assert declared["result"]["status"] == "HOLD" and declared["result"]["authorizing"] is False and declared["result"]["effect"] is False
    assert declared["result"]["reason"] == "NATIVE_RESOURCE_MANDATE_NOT_VERIFIED"
    outside = client.post("/api/v16/build11/resource-admission", json={"contract": contract, "resource_id": "autre"}).json()["result"]
    assert outside["status"] == "REJECTED" and outside["reason"] == "RESOURCE_OUTSIDE_MISSION_RESOURCE_SET"
    restricted = client.post("/api/v16/build11/resource-admission", json={"contract": contract, "resource_id": "depot-a", "restricted_resources": ["depot-a"]}).json()["result"]
    assert restricted["reason"] == "RESOURCE_EXPLICITLY_RESTRICTED"
    assert client.post("/api/v16/build11/resource-admission", json={"contract": contract, "resource_id": "depot-a", "restricted_resources": "x"}).status_code == 422
    traced = [o for o in client.get("/api/audit").json()["operations"] if o["kind"] == "BUILD11_RESOURCE_ADMISSION"]
    assert len(traced) == 3
