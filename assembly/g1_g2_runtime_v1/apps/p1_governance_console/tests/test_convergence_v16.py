"""Convergence : lecture seule du dépôt OBSIDIA_UNIFIED, Fondateur seulement, aucun chemin fourni par l'appelant."""
from __future__ import annotations

import json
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


def _unified(tmp_path):
    base = tmp_path / "U"
    (base / "registry").mkdir(parents=True)
    (base / "registry" / "CAPABILITIES.csv").write_text(
        "capability_id,capability,domain,original_status,proposed_owner,proposed_action,unified_status,source_ref,target_path,p1_adapter,tests,notes\n"
        "CAP-A-01,Capacité A,Dom,TESTED,x,y,MERGED_IN_LAB,snap-1; snap-2,,,,note\n"
        "CAP-B-01,Capacité B,Dom,TESTED,x,y,NOT_IMPORTED,,,,,\n", encoding="utf-8")
    cap = base / "capabilities" / "CAP-A-01_test"
    cap.mkdir(parents=True)
    (cap / "STATUS.json").write_text(json.dumps({"passed": 11, "failed": 0, "when": "2026-12-18T19:15:00+00:00", "deselected": [{"test": "t.py::test_x", "reason": "r"}]}), encoding="utf-8")
    (base / "sources" / "snap-1").mkdir(parents=True)
    (base / "sources" / "snap-1" / "MANIFEST.json").write_text("{}", encoding="utf-8")
    return base


def test_convergence_reads_registry_and_test_status_without_any_caller_path(tmp_path, monkeypatch):
    monkeypatch.setenv("OBSIDIA_UNIFIED_PATH", str(_unified(tmp_path)))
    c = _client(tmp_path)
    d = c.get("/api/v16/convergence", params={"environment": "FOUNDER"}).json()
    assert d["available"] and d["counts"] == {"MERGED_IN_LAB": 1, "NOT_IMPORTED": 1} and d["snapshots"] == 1
    a = next(x for x in d["capabilities"] if x["id"] == "CAP-A-01")
    assert a["tests"] == {"passed": 11, "failed": 0, "set_aside": ["test_x"], "when": "2026-12-18"} and a["sources"] == ["snap-1", "snap-2"]
    assert d["read_only"] is True and d["authority"] == "NONE"
    assert c.get("/api/v16/convergence", params={"environment": "FOUNDER", "path": "C:/Windows"}).json()["available"] is True  # un chemin fourni est ignoré


def test_convergence_is_founder_only_and_degrades_cleanly(tmp_path, monkeypatch):
    c = _client(tmp_path)
    assert c.get("/api/v16/convergence", params={"environment": "CLIENT"}).status_code == 403
    monkeypatch.setenv("OBSIDIA_UNIFIED_PATH", str(tmp_path / "absent"))
    d = c.get("/api/v16/convergence", params={"environment": "FOUNDER"}).json()
    assert d == {"available": False, "reason": "OBSIDIA_UNIFIED_NOT_FOUND", "read_only": True, "authority": "NONE"}


def _need_unified():
    import pytest
    if not (Path.home() / "OBSIDIA_UNIFIED" / "capabilities").is_dir():
        pytest.skip("OBSIDIA_UNIFIED absent")


def test_try_intent_runs_capability_in_isolation_and_is_founder_only(tmp_path, monkeypatch):
    _need_unified()
    monkeypatch.setenv("OBSIDIA_CAPABILITY_LABS", str(tmp_path / "labs"))
    client = _client(tmp_path)
    ok = client.post("/api/v16/convergence/try-intent?environment=FOUNDER", json={"message": "Supprime le dépôt maintenant"}).json()
    assert ok["available"] and ok["result"]["needs_human_confirmation"] is True and ok["authority"] == "NONE"
    assert client.post("/api/v16/convergence/try-intent?environment=FOUNDER", json={"message": "Quel est l'état du runtime ?"}).json()["result"]["needs_human_confirmation"] is False
    assert client.post("/api/v16/convergence/try-intent?environment=CLIENT", json={"message": "x"}).status_code == 403


def test_memory_context_voice_chain_runs_end_to_end_read_only(tmp_path, monkeypatch):
    """Chaîne réelle CAP-MEM-01 -> CAP-CTX-01 -> CAP-COMP-01, avec les vraies données de mémoire (copiées dans un labo jetable)."""
    _need_unified()
    if not (Path.home() / "OBSIDIA_UNIFIED" / "sources" / "x138-fixe-native-memory-index-data-20261208").is_dir():
        import pytest
        pytest.skip("instantané de la mémoire absent")
    monkeypatch.setenv("OBSIDIA_CAPABILITY_LABS", str(tmp_path / "labs"))
    client = _client(tmp_path)
    r = client.post("/api/v16/convergence/ask?environment=FOUNDER", json={"message": "KX108 autorité de décision"}).json()
    assert r["available"] is True and r["read_only"] is True and r["authority"] == "NONE" and r["kernel_authority"] == "KX108_ONLY"
    assert r["steps"]["memory"]["ok"] and r["steps"]["context"]["ok"] and r["steps"]["voice"]["ran"]
    assert len(r["results"]) >= 1 and r["steps"]["context"]["states"] == len(r["results"])
    assert any("Sources récupérées" in line for line in r["sources_lines"]) and r["qualification_lines"]
    assert r["creator_authority_granted"] is False
    assert client.post("/api/v16/convergence/ask?environment=CLIENT", json={"message": "x"}).status_code == 403
    empty = client.post("/api/v16/convergence/ask?environment=FOUNDER", json={"message": "   "}).status_code
    assert empty in (200, 422)


def test_only_whitelisted_functions_can_be_run():
    from p1_governance_console.adapters.convergence_runner_v16 import ALLOWED, run_capability
    assert set(ALLOWED) == {"CAP-MEM-01", "CAP-CTX-01", "CAP-ORCH-01", "CAP-COMP-01", "CAP-PROV-01", "CAP-SIG-01", "CAP-LEAN-01", "CAP-BRD-06", "CAP-OBS-03", "CAP-BRD-06:converse", "CAP-OBS-03:apply",
                            "CAP-OBS-03:describe", "CAP-MEM-01:status", "CAP-JRV-01"}  # BUILD 06 : trois lectures de plus, aucune écriture
    assert "CAP-KX108-CORE" not in ALLOWED and "CAP-P1-GOVERNANCE" not in ALLOWED  # le noyau et la chaîne d'écriture ne sont jamais appelables depuis l'interface
    assert run_capability("CAP-API-01", query="x") is None and run_capability("../../etc", query="x") is None


def _have_unified():
    import os
    return (Path(os.environ.get("OBSIDIA_UNIFIED_PATH") or (Path.home() / "OBSIDIA_UNIFIED")) / "capabilities").is_dir()


def test_new_capabilities_are_founder_only_and_whitelisted(tmp_path):
    from p1_governance_console.adapters.convergence_runner_v16 import ALLOWED
    assert {"CAP-PROV-01", "CAP-SIG-01", "CAP-LEAN-01"} <= set(ALLOWED)
    c = _client(tmp_path)
    assert c.post("/api/v16/convergence/seal", params={"environment": "CLIENT"}, json={"items": ["a"]}).status_code == 403
    assert c.post("/api/v16/convergence/sigma", params={"environment": "CLIENT"}, json={"domain": "bank"}).status_code == 403
    assert c.get("/api/v16/convergence/proofs", params={"environment": "CLIENT"}).status_code == 403
    assert c.post("/api/v16/convergence/seal", params={"environment": "FOUNDER"}, json={"items": []}).status_code == 422


def test_seal_sigma_and_proofs_end_to_end_with_real_capabilities(tmp_path):
    import pytest
    if not _have_unified():
        pytest.skip("OBSIDIA_UNIFIED absent")
    c = _client(tmp_path)
    s = c.post("/api/v16/convergence/seal", params={"environment": "FOUNDER"}, json={"items": ["a", "b", "c"]}).json()
    assert s["available"] and len(s["result"]["merkle_root"]) == 64 and s["authority"] == "NONE"
    again = c.post("/api/v16/convergence/seal", params={"environment": "FOUNDER"}, json={"items": ["a", "b", "c"], "expected_root": s["result"]["merkle_root"]}).json()
    swapped = c.post("/api/v16/convergence/seal", params={"environment": "FOUNDER"}, json={"items": ["a", "c", "b"], "expected_root": s["result"]["merkle_root"]}).json()
    assert again["result"]["matches"] is True and swapped["result"]["matches"] is False
    g = c.post("/api/v16/convergence/sigma", params={"environment": "FOUNDER"}, json={"domain": "bank", "payload": {"amount": 5000}}).json()
    assert g["available"] and g["result"]["allowed_to_decide"] is False and g["result"]["emits_act"] is False and g["result"]["sigma_authority"] == "CONSULTATIVE_ONLY"
    assert c.post("/api/v16/convergence/sigma", params={"environment": "FOUNDER"}, json={"domain": "nope"}).json()["result"]["reason"] == "UNSUPPORTED_DOMAIN"
    p = c.get("/api/v16/convergence/proofs", params={"environment": "FOUNDER"}).json()
    assert p["available"] and p["result"]["modules"] > 100 and p["result"]["method"] == "TEXT_SCAN_NOT_A_COMPILATION"


def test_saved_results_roundtrip_founder_only(tmp_path):
    c = _client(tmp_path)
    body = {"kind": "seal", "title": "Code d'une liste", "summary": "2 éléments", "details": {"merkle_root": "ab" * 32}}
    assert c.post("/api/v16/convergence/saved", params={"environment": "CLIENT"}, json=body).status_code == 403
    r = c.post("/api/v16/convergence/saved", params={"environment": "FOUNDER"}, json=body).json()
    assert r["saved"] and r["real_effect"] is False and r["authority"] == "NONE"
    items = c.get("/api/v16/convergence/saved", params={"environment": "FOUNDER"}).json()["items"]
    assert len(items) == 1 and items[0]["title"] == "Code d'une liste"
    assert c.get("/api/v16/convergence/saved", params={"environment": "CLIENT"}).status_code == 403
    assert c.delete(f"/api/v16/convergence/saved/{items[0]['id']}", params={"environment": "FOUNDER"}).json()["removed"] == 1
    assert c.get("/api/v16/convergence/saved", params={"environment": "FOUNDER"}).json()["items"] == []


def test_pilot_picks_the_right_tool_without_running_actions():
    from p1_governance_console.adapters.pilot_router_v16 import pick_tool, _domain, _amount, _items
    assert pick_tool("Les preuves du noyau sont-elles complètes ?") == "proofs"
    assert pick_tool("Crée un code : décision A ; décision B") == "seal"
    assert pick_tool("Quel est le risque d'un virement de 5 000 € ?") == "sigma"
    assert pick_tool("Que dit la mémoire sur KX108 ?") == "memory"
    assert _domain("avis sur une vente en ligne") == "ecom" and _domain("risque trading") == "trading" and _domain("virement") == "bank"
    assert _amount("virement de 5 000 €") == 5000.0 and _amount("sans chiffre") is None
    assert _items("Crée un code : décision A ; décision B") == ["décision A", "décision B"]


def test_pilot_end_to_end_and_blocks_actions(tmp_path):
    import pytest
    if not _have_unified():
        pytest.skip("OBSIDIA_UNIFIED absent")
    c = _client(tmp_path)
    ask = lambda m, env="FOUNDER": c.post("/api/v16/convergence/pilot", params={"environment": env}, json={"message": m})
    assert ask("x", "CLIENT").status_code == 403
    blocked = ask("Supprime le dépôt maintenant").json()
    assert blocked["tool"] == "action_blocked" and blocked["real_effect"] is False and "exécute pas" in blocked["answer"]
    proofs = ask("Les preuves du noyau sont-elles complètes ?").json()
    assert proofs["tool"] == "proofs" and proofs["available"] and "théorèmes" in proofs["answer"]
    seal = ask("Crée un code : décision A ; décision B").json()
    assert seal["tool"] == "seal" and seal["available"] and len(seal["details"]) == 2
    sigma = ask("Quel est le risque d'un virement de 5000 euros ?").json()
    assert sigma["tool"] == "sigma" and "autorise rien" in sigma["answer"]
    assert ask("Crée un code sans liste").json()["tool"] in ("need_input", "memory", "seal")


def test_worksites_link_missions_to_registry_and_pilot_answers(tmp_path, monkeypatch):
    from p1_governance_console.adapters.worksites_v16 import board, match_capabilities
    rows = [{"id": "CAP-1", "name": "Mémoire Brody", "domain": "Brody", "status": "MERGED_IN_LAB"},
            {"id": "CAP-2", "name": "Monde", "domain": "Brody World", "status": "NOT_IMPORTED"},
            {"id": "CAP-3", "name": "Sources", "domain": "Obsidure", "status": "SOURCES_IMPORTED"}]
    assert [c["id"] for c in match_capabilities("BRODY · Contexte", rows)] == ["CAP-1", "CAP-2"]  # Brody World fait partie de Brody
    assert [c["id"] for c in match_capabilities("OBSIDURE · Fusion", rows)] == ["CAP-3"]
    data = board([{"id": "M1", "title": "BRODY · Contexte", "status": "DOING"}, {"id": "M2", "title": "OBSIDURE · Fusion", "status": "TODO"},
                  {"id": "M3", "title": "X", "status": "DONE"}], rows)
    assert data["counts"] == {"DOING": 1, "REVIEW": 0, "TODO": 1} and [i["id"] for i in data["items"]] == ["M1", "M2"]
    assert data["items"][0]["progress"] == {"total": 2, "reprises": 1, "sources": 0, "restantes": 1} and data["authority"] == "NONE"
    c = _client(tmp_path)
    assert c.get("/api/v16/convergence/worksites", params={"environment": "CLIENT"}).status_code == 403
    mission = c.post("/api/v16/missions", json={"environment": "FOUNDER", "title": "BRODY · Test chantier"}).json()["mission"]
    c.post(f"/api/v16/missions/{mission['id']}", json={"environment": "FOUNDER", "status": "DOING"})
    w = c.get("/api/v16/convergence/worksites", params={"environment": "FOUNDER"}).json()
    assert any(i["id"] == mission["id"] and i["status"] == "DOING" for i in w["items"])
    p = c.post("/api/v16/convergence/pilot", params={"environment": "FOUNDER"}, json={"message": "Où en sont mes chantiers ?"}).json()
    assert p["tool"] == "worksites" and "chantiers actifs" in p["answer"]


def test_work_on_site_obsidia_first_qwen_secondary():
    from p1_governance_console.adapters.worksite_work_v16 import work_on
    site = {"id": "MIS-T", "title": "SOCLE · Preuves formelles et reçus", "capabilities": [
        {"id": "CAP-LEAN-01", "name": "Preuves", "status": "MERGED_IN_LAB"}, {"id": "CAP-BRD-09", "name": "Orchestration", "status": "SOURCES_IMPORTED"}]}
    calls = []
    r = work_on(site)
    assert r["by"] == "OBSIDIA" and r["qwen"] is None and r["attested"] is False and r["authority"] == "NONE" and r["real_effect"] is False
    assert any("CAP-BRD-09" in line for line in r["lines"]) and any("Utilisable maintenant" in line for line in r["lines"])
    r2 = work_on(site, qwen=lambda text: calls.append(text) or {"ok": True, "answer": "résumé"})
    assert r2["qwen"]["ok"] and len(calls) == 1 and "CAP-BRD-09" in calls[0]


def test_governed_path_suspends_and_never_applies():
    from p1_governance_console.adapters.governed_path_v16 import govern
    site = {"id": "MIS-T", "title": "BRODY · Orchestration", "capabilities": [{"id": "CAP-BRD-06", "name": "Orchestration", "status": "MERGED_IN_LAB"}, {"id": "CAP-BRD-09", "name": "Modules", "status": "NOT_IMPORTED"}]}
    seen = []
    hold = lambda effect: seen.append(effect) or {"verdict": {"status": "HOLD", "reason": "G1_G2_EXECUTION_NOT_RELEASED", "execution_authorized": False}}
    r = govern(site, "Virement de 500 € vers un fournisseur", "WORLD_ACTION", hold)
    assert r["ok"] and r["suspended"] and r["target_mutated"] is False and r["real_effect"] is False and seen == ["WORLD_ACTION"]
    assert [s["n"] for s in r["steps"]] == [1, 2, 3, 4, 5, 6] and r["seal"]
    assert "Sigma" in r["steps"][3]["name"] and "HOLD" in r["steps"][4]["result"] or "BLOCK" in r["steps"][3]["result"] or "ALLOW" in r["steps"][3]["result"]
    assert govern(site, "", "WORLD_ACTION", hold)["ok"] is False and govern(site, "x", "INCONNU", hold)["ok"] is False


def test_govern_route_end_to_end_isolated_registry(tmp_path):
    c = _client(tmp_path)
    mission = c.post("/api/v16/missions", json={"environment": "FOUNDER", "title": "BRODY · Test gouverné"}).json()["mission"]
    body = {"site_id": mission["id"], "action": "Reprendre un module dans le dépôt unique", "effect": "CREATE_TARGET_FROM_SOURCE"}
    assert c.post("/api/v16/convergence/govern", params={"environment": "CLIENT"}, json=body).status_code == 403
    assert c.post("/api/v16/convergence/govern", params={"environment": "FOUNDER"}, json={**body, "site_id": "inconnu"}).status_code == 404
    assert c.post("/api/v16/convergence/govern", params={"environment": "FOUNDER"}, json={**body, "effect": "FAIRE_N_IMPORTE_QUOI"}).status_code == 422
    r = c.post("/api/v16/convergence/govern", params={"environment": "FOUNDER"}, json=body).json()
    assert r["status"] == "HOLD" and r["suspended"] is True and r["execution_authorized"] is False and r["target_mutated"] is False and r["op_id"]
    j = c.get("/api/v16/convergence/governed", params={"environment": "FOUNDER", "site_id": mission["id"]}).json()
    assert len(j["items"]) == 1 and j["items"][0]["seal"] == r["seal"]
    w = c.post("/api/v16/convergence/work", params={"environment": "FOUNDER"}, json={"site_id": mission["id"]}).json()
    assert w["by"] == "OBSIDIA" and w["attested"] is False


def test_compile_preview_route_founder_only_and_validated(tmp_path):
    c = _client(tmp_path)
    body = {"path": "periphery/exemple.py", "class_name": "Client", "docstring": "Essai.", "fields": [{"name": "nom", "annotation": "str"}]}
    assert c.post("/api/v16/convergence/compile-preview", params={"environment": "CLIENT"}, json=body).status_code == 403
    for bad in ({**body, "path": "../evil.py"}, {**body, "path": "/etc/x.py"}, {**body, "class_name": "1 bad"}, {**body, "fields": [{"name": "x", "annotation": "exec"}]}):
        assert c.post("/api/v16/convergence/compile-preview", params={"environment": "FOUNDER"}, json=bad).status_code == 422
    r = c.post("/api/v16/convergence/compile-preview", params={"environment": "FOUNDER"}, json=body).json()
    assert r["available"] and r["result"]["ok"] and r["result"]["applied"] is False
    assert any("class Client" in d["preview"] for d in r["result"]["deltas"]) and not (tmp_path / "periphery").exists()


def test_lab_routes_founder_only_and_two_steps(tmp_path):
    c = _client(tmp_path)
    plan = {"kind": "retest", "params": {"capability_dir": "CAP-Z-9_absent"}}
    assert c.post("/api/v16/lab/plan", params={"environment": "CLIENT"}, json=plan).status_code == 403
    assert c.post("/api/v16/lab/run", params={"environment": "CLIENT"}, json={"confirm_token": "x"}).status_code == 403
    assert c.post("/api/v16/lab/plan", params={"environment": "FOUNDER"}, json=plan).status_code == 422
    assert c.post("/api/v16/lab/run", params={"environment": "FOUNDER"}, json={"confirm_token": "inventé"}).status_code == 422
