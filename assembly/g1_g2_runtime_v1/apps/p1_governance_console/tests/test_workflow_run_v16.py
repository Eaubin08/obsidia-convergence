"""Exécution de processus en lecture seule : ordre, refus, historique. Aucun appel externe."""
from __future__ import annotations

import json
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


def _org_with_two_people(client):
    client.post("/api/v13/nova", json={"add_service": "Support"}, headers=FOUNDER)
    client.post("/api/v13/nova", json={"add_service": "Ventes"}, headers=FOUNDER)
    client.post("/api/v13/nova/collaborators", json={"name": "Ana", "role": "Responsable support", "service": "Support"}, headers=FOUNDER)
    client.post("/api/v13/nova/collaborators", json={"name": "Bob", "role": "Commercial", "service": "Ventes"}, headers=FOUNDER)
    data = client.get("/api/v16/build/records?environment=FOUNDER", headers=FOUNDER).json()
    return {p["name"]: p for p in data["people"]}, {u["name"]: u for u in data["units"]}


def test_build03_04_05_guided_declarations_and_native_journey_are_honest(tmp_path):
    client = _client(tmp_path)
    people, units = _org_with_two_people(client)
    ana, bob = people["Ana"], people["Bob"]
    post = lambda path, body: client.post(path, json={"environment": "FOUNDER", **body}, headers=FOUNDER)
    mission = post("/api/v16/build/missions", {"title": "Reprise du support", "requester_id": ana["id"], "lead_id": bob["id"], "unit_ref": units["Ventes"]["id"]}).json()["mission"]
    delegation = post("/api/v16/build/delegations", {"mission_ref": mission["mission_ref"], "assignor_id": ana["id"], "delegatee_id": bob["id"], "scope": ["Lire les tickets"]}).json()
    assert delegation["delegation_activated"] is False and delegation["grants_authority"] is False
    transition = post("/api/v16/build/transitions", {"person_id": bob["id"], "transition_kind": "TRANSFER_ASSIGNMENT", "target_unit_ref": units["Support"]["id"],
                                                      "effective_at": "2099-01-10", "assignment_start": "2026-01-01"}).json()["transition"]
    journey = lambda op, **extra: client.post("/api/v16/build/journey", json={"environment": "FOUNDER", "operation": op, **extra}, headers=FOUNDER)
    overview = journey("overview").json()
    assert overview["grants_authority"] is False and overview["mandate_activated"] is False
    assert overview["result"]["mandate_activated"] is False and overview["result"]["execution_authorized"] is False
    delegations = journey("delegations").json()["result"]["result"]
    assert delegations[0]["candidate_only"] is True and delegations[0]["state"] == "EXTERNAL_REVIEW_REQUIRED"
    assert any(d["code"] == "EXPLICIT_PARENT_MANDATE_REQUIRED" for d in delegations[0]["diagnostics"])  # aucun mandat parent inventé
    projection = journey("project-change", transition_refs=[transition["transition_ref"]]).json()["result"]["result"]
    assert projection["status"] == "PROJECTED_CANDIDATE" and projection["applied_transition_refs"] == [transition["transition_ref"]]
    assert projection["mandate_activated"] is False and projection["authority_granted"] is False
    review = journey("review", mission_ref=mission["mission_ref"]).json()["result"]["result"]
    assert review["authority_granted"] is False and review["execution_authorized"] is False and review["registry_mutated"] is False
    assert client.delete(f"/api/v16/build/records/missions/{mission['mission_ref']}?environment=FOUNDER", headers=FOUNDER).status_code == 200
    assert client.get("/api/v16/build/records?environment=FOUNDER", headers=FOUNDER).json()["delegations"] == []  # la délégation suit sa mission


def test_build_declarations_refuse_invalid_input_and_hidden_operations(tmp_path):
    client = _client(tmp_path)
    people, units = _org_with_two_people(client)
    ana, bob = people["Ana"], people["Bob"]
    post = lambda path, body: client.post(path, json={"environment": "FOUNDER", **body}, headers=FOUNDER)
    assert post("/api/v16/build/missions", {"title": "x", "requester_id": "COL-INCONNU", "lead_id": bob["id"]}).status_code == 422
    mission = post("/api/v16/build/missions", {"title": "Ok", "requester_id": ana["id"], "lead_id": bob["id"]}).json()["mission"]
    assert post("/api/v16/build/delegations", {"mission_ref": mission["mission_ref"], "assignor_id": ana["id"], "delegatee_id": ana["id"], "scope": ["x"]}).status_code == 422
    assert post("/api/v16/build/delegations", {"mission_ref": "MIS-NOPE", "assignor_id": ana["id"], "delegatee_id": bob["id"], "scope": ["x"]}).status_code == 422
    assert post("/api/v16/build/transitions", {"person_id": bob["id"], "transition_kind": "TRANSFER_ASSIGNMENT", "effective_at": "2099-01-01", "assignment_start": "2026-01-01"}).status_code == 422
    assert post("/api/v16/build/transitions", {"person_id": bob["id"], "transition_kind": "END_ASSIGNMENT", "effective_at": "2099-01-01"}).status_code == 422  # début d'affectation requis
    assert post("/api/v16/build/transitions", {"person_id": bob["id"], "transition_kind": "ACTIVATE_MANDATE", "effective_at": "2099-01-01", "assignment_start": "2026-01-01"}).status_code == 422
    assert client.post("/api/v16/build/journey", json={"environment": "FOUNDER", "operation": "export"}, headers=FOUNDER).status_code == 422
    assert client.delete("/api/v16/build/records/missions/MIS-NOPE?environment=FOUNDER", headers=FOUNDER).status_code == 404
    # espaces séparés : le Client ne voit rien de ce que le Fondateur a déclaré
    assert client.get("/api/v16/build/records?environment=CLIENT").json()["missions"] == []


def test_build06_lab_demo_runs_on_the_org_dossier_and_keeps_every_guarantee_false(tmp_path):
    client = _client(tmp_path)
    _org_with_two_people(client)
    data = client.post("/api/v16/build06/lab-demo", json={"environment": "FOUNDER"}, headers=FOUNDER).json()
    assert data["connected"] is True and data["synthetic"] is True and data["scenario_count"] == len(data["scenarios"]) >= 10
    guarantees = data["guarantees"]
    for key in ("organization_recognized", "externally_verified_identity", "authority_granted", "permission_granted", "delegation_activated", "mandate_activated",
                "registry_mutated", "execution_authorized", "synthetic_keys_persisted", "credential_or_session_token_exported"):
        assert guarantees[key] is False, key


def test_build09_engineering_contract_is_valid_fail_closed_traced_and_revisable(tmp_path):
    client = _client(tmp_path)
    pre = client.get("/api/v16/build09/preconditions").json()
    assert pre["connected"] is True and pre["status"]["authority_mutation"] is False and "REPAIR" in pre["operation_types"]
    made = client.post("/api/v16/build09/contract", json={"objective": "Réparer le module de relance", "operation_type": "REPAIR", "authorized_sources": ["src/relance.py"],
                                                          "protected_sources": ["src/noyau.py"], "preserve_features": ["envoi planifié"], "validation_criteria": ["tests verts"]}).json()
    assert made["connected"] is True and made["validation"]["valid"] is True and made["applied"] is False
    assert made["contract"]["revision"] == 1 and "AUTO_APPLY" in made["contract"]["forbidden_effects"]
    assert client.post("/api/v16/build09/contract", json={"objective": ""}).status_code == 422
    unsupported = client.post("/api/v16/build09/contract", json={"objective": "x", "operation_type": "DESTROY"}).json()
    assert unsupported["validation"]["valid"] is False
    revised = client.post("/api/v16/build09/contract/revise", json={"contract": made["contract"], "changes": {"objective": "Réparer et tester la relance"}}).json()
    assert revised["status"] == "CANDIDATE_REVISION" and revised["contract"]["revision"] == 2 and revised["validation"]["valid"] is True
    forged = {**made["contract"], "objective": "Autre objectif"}  # empreinte invalide
    assert client.post("/api/v16/build09/contract/revise", json={"contract": forged, "changes": {}}).json()["status"] == "REJECTED"
    traced = [o for o in client.get("/api/audit").json()["operations"] if o["kind"] == "BUILD09_ENGINEERING_CONTRACT"]
    assert len(traced) == 2


def test_build10_links_a_trace_only_to_articles_the_user_declares(tmp_path):
    client = _client(tmp_path)
    catalogue = client.get("/api/v16/build10/dispositions").json()
    assert catalogue["found"] is True and catalogue["count"] == 105 and catalogue["constitutional_meaning_evaluated"] is False
    op_id = client.post("/api/governed/execute-attempt", json={"operation": "WORLD_ACTION"}).json()["op_id"]
    linked = client.post("/api/v16/build10/link", json={"op_id": op_id, "refs": ["ART-1", "ART-999"]}).json()
    assert linked["authorizing"] is False and linked["constitutional_applicability"] == "NOT_EVALUATED"
    statuses = {l["canonical_id"]: l["linkage_status"] for l in linked["linkage"]["links"]}
    assert statuses == {"ART-1": "EXPLICIT_REFERENCE_FOUND", "ART-999": "REFERENCE_UNRESOLVED"}  # l'inconnu reste inconnu
    assert linked["linkage"]["authorizing"] is False and len(linked["linkage"]["linkage_sha256"]) == 64
    assert client.post("/api/v16/build10/link", json={"op_id": "OP-NOPE", "refs": ["ART-1"]}).status_code == 404
    assert client.post("/api/v16/build10/link", json={"op_id": op_id, "refs": []}).status_code == 422


def test_product_backup_roundtrip_excludes_secrets_and_connections_and_refuses_tampering(tmp_path):
    client = _client(tmp_path)
    people, units = _org_with_two_people(client)
    _workflow_in(client, [_node("a", "Étape")], [])
    backup = client.get("/api/v16/backup/export").json()
    assert backup["secrets_included"] is False and backup["connection_states_included"] is False
    assert backup["counts"]["organizations"] >= 1 and backup["counts"]["workflows"] == 1 and backup["counts"]["collaborators"] == 2
    keys = [e["key"] for e in backup["entries"]]
    assert all(k.startswith(("nova_", "p1_client_projects", "github_project_links_", "workflow_runs_")) for k in keys)
    assert not any("connection" in k or "gmail" in k or "oauth" in k or "config" in k for k in keys)
    assert "token" not in json.dumps(backup).lower() and "client_secret" not in json.dumps(backup).lower()
    # modification puis restauration : l'état sauvegardé revient
    client.post("/api/v13/nova/collaborators", json={"name": "Zoé", "role": "Testeuse", "service": "Support"}, headers=FOUNDER)
    assert len(client.get("/api/v13/nova", headers=FOUNDER).json()["collaborators"]) == 3
    assert client.post("/api/v16/backup/restore", json={"backup": backup}).status_code == 400  # confirmation requise
    restored = client.post("/api/v16/backup/restore", json={"backup": backup, "confirm": True}).json()
    assert restored["ok"] is True and restored["secrets_touched"] is False and restored["connections_touched"] is False
    assert len(client.get("/api/v13/nova", headers=FOUNDER).json()["collaborators"]) == 2
    tampered = json.loads(json.dumps(backup))
    tampered["entries"][0]["value"] = {"evil": True}
    assert client.post("/api/v16/backup/restore", json={"backup": tampered, "confirm": True}).status_code == 422
    forged_key = json.loads(json.dumps(backup))
    forged_key["entries"].append({"key": "github_connection_CLIENT", "value": {"status": "AUTHENTICATED_READ_ONLY"}})
    import hashlib as _h
    forged_key["backup_sha256"] = _h.sha256(json.dumps(forged_key["entries"], sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()
    assert client.post("/api/v16/backup/restore", json={"backup": forged_key, "confirm": True}).status_code == 422  # clé de connexion refusée même avec une empreinte recalculée
    assert client.post("/api/v16/backup/restore", json={"backup": {"schema": "X"}, "confirm": True}).status_code == 422


def test_gmail_steps_in_a_process_keep_only_counts_and_never_run_without_a_connection(tmp_path):
    client = _client(tmp_path)
    nodes = [{**_node("a", "Compter"), "capability_id": "GMAIL:test@example.com/LIST_MESSAGES"}]
    wid = client.post("/api/v13/nova/workflows", json={"name": "Gmail", "objective": "x"}, headers=FOUNDER).json()["workflow"]["id"]
    saved = client.post(f"/api/v13/nova/workflows/{wid}", headers=FOUNDER, json={"name": "Gmail", "objective": "x", "graph_nodes": nodes, "graph_edges": []})
    # sans connexion Gmail observée, la capacité n'existe pas : le serveur refuse de l'enregistrer comme outil découvert
    assert saved.status_code in (200, 422)
    if saved.status_code == 200:
        run = client.post(f"/api/v16/workflows/{wid}/run", json={"environment": "FOUNDER"}, headers=FOUNDER).json()["run"]
        assert run["steps"][0]["status"] in {"NOT_AVAILABLE", "FAILED"} and run["steps"][0]["lines"] == []


def test_workflow_and_agent_validators_use_the_requests_own_environment(tmp_path):
    """Régression : les validations cherchaient les capacités côté Client en dur ; une capacité propre au Fondateur était refusée."""
    client = _client(tmp_path)
    wid = client.post("/api/v13/nova/workflows", json={"name": "Fondateur", "objective": "x"}, headers=FOUNDER).json()["workflow"]["id"]
    node = {**_node("a", "Outil inconnu"), "capability_id": "GMAIL:personne@example.com/LIST_MESSAGES"}
    refused = client.post(f"/api/v13/nova/workflows/{wid}", headers=FOUNDER, json={"name": "F", "objective": "x", "graph_nodes": [node], "graph_edges": []})
    assert refused.status_code == 422 and refused.json()["detail"]["reason"] == "WORKFLOW_CAPABILITY_NOT_DISCOVERED_IN_CLIENT_ENVIRONMENT"
    agent = client.post("/api/v13/nova/agents", json={"name": "Aide", "role": "Support", "objective": "Aider", "restrictions": ""}, headers=FOUNDER).json()["agent"]["id"]
    bad = client.post(f"/api/v13/nova/agents/{agent}", json={"usable_tools": ["GMAIL:personne@example.com/PROFILE"]}, headers=FOUNDER)
    assert bad.status_code == 422


def test_goal_intake_and_strategy_comparison_never_authorize_or_invent_gains(tmp_path):
    client = _client(tmp_path)
    goal = client.post("/api/v11/client/goal-intake", json={"goal_text": "Réduire le temps de réponse au support"}).json()
    assert goal["authorization"] == "NOT_GRANTED" and goal["release"] == "HOLD"
    assert goal["build07_validation"]["native_result"]["valid"] is True
    assert goal["contract_candidate"]["effect_policy"] == "NO_CLIENT_REAL_EFFECT"
    assert {"what_can_i_do", "how", "what_system_did", "next_action"} <= set(goal["ux_4_questions"])
    strategies = client.post("/api/v12/compare-strategies", json={"need": "Suivre les commandes"}).json()
    assert strategies["gains_fabricated"] is False and [o["strategy"] for o in strategies["options"]] == ["REUTILISER", "INTEGRER", "ADAPTER", "CONSTRUIRE"]
    assert all("GRANTED" in o["authorization"] or "HOLD" in o["authorization"] or "NOT_CONNECTED" in o["authorization"] for o in strategies["options"])
