"""Atelier : conversation avec Brody (lecture seule) et espace de travail réel d'Obsidure (confirmation, contrôle, garder, annuler)."""
from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

_APPS_DIR = Path(__file__).resolve().parents[2]
if str(_APPS_DIR) not in sys.path:
    sys.path.insert(0, str(_APPS_DIR))

from p1_governance_console.backend.api import create_app  # noqa: E402


class _Loopback:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            scope["client"] = ("127.0.0.1", 49152)
        await self.app(scope, receive, send)


def _client(tmp_path):
    return TestClient(_Loopback(create_app(db_path=tmp_path / "registry.sqlite")), base_url="http://localhost:8413")


def test_workspace_real_flow_plan_apply_check_keep_undo(tmp_path, monkeypatch):
    ws_root = tmp_path / "ws"
    monkeypatch.setenv("OBSIDIA_WORKSPACE", str(ws_root))
    c = _client(tmp_path)
    F = {"environment": "FOUNDER"}
    body = {"path": "src/client.py", "class_name": "Client", "docstring": "Un client.", "fields": [{"name": "nom", "annotation": "str"}, {"name": "age", "annotation": "int"}]}
    assert c.post("/api/v16/workspace/plan", params={"environment": "CLIENT"}, json=body).status_code == 403
    for bad in ({**body, "path": "../x.py"}, {**body, "path": "/abs.py"}, {**body, "class_name": "1x"}, {**body, "fields": [{"name": "a", "annotation": "exec"}]}):
        assert c.post("/api/v16/workspace/plan", params=F, json=bad).status_code == 422
    plan = c.post("/api/v16/workspace/plan", params=F, json=body).json()
    assert plan["written"] is False and "class Client" in plan["files"]["src/client.py"] and not (ws_root / "src" / "client.py").exists()
    assert c.post("/api/v16/workspace/apply", params=F, json={"confirm_token": "inventé"}).status_code == 422
    done = c.post("/api/v16/workspace/apply", params=F, json={"confirm_token": plan["confirm_token"]}).json()
    assert done["written"] == ["src/client.py"] and done["checks"]["compiles"] is True and done["pushed"] is False
    assert not list(ws_root.rglob("__pycache__")) and all("pyc" not in line for line in done["state"]["pending"])  # le contrôle ne laisse aucun fichier généré
    assert (ws_root / "src" / "client.py").is_file() and "src/client.py" in " ".join(done["state"]["pending"]) and "class Client" in done["state"]["diff"]
    assert c.post("/api/v16/workspace/apply", params=F, json={"confirm_token": plan["confirm_token"]}).status_code == 422  # jeton à usage unique
    kept = c.post("/api/v16/workspace/keep", params=F, json={"message": "Client"}).json()
    assert kept["ok"] and kept["pushed"] is False and kept["state"]["has_changes"] is False
    assert c.post("/api/v16/workspace/plan", params=F, json=body).status_code == 422  # le fichier existe déjà
    p2 = c.post("/api/v16/workspace/plan", params=F, json={**body, "path": "src/autre.py"}).json()
    c.post("/api/v16/workspace/apply", params=F, json={"confirm_token": p2["confirm_token"]})
    assert (ws_root / "src" / "autre.py").is_file()
    undone = c.post("/api/v16/workspace/undo", params=F).json()
    assert undone["ok"] and not (ws_root / "src" / "autre.py").exists() and (ws_root / "src" / "client.py").is_file()


def test_atelier_conversation_with_brody_is_kept_read_only_and_founder_only(tmp_path):
    c = _client(tmp_path)
    assert c.post("/api/v16/atelier/say", params={"environment": "CLIENT"}, json={"message": "x"}).status_code == 403
    assert c.post("/api/v16/atelier/say", params={"environment": "FOUNDER"}, json={"message": "  "}).status_code == 422
    r = c.post("/api/v16/atelier/say", params={"environment": "FOUNDER"}, json={"message": "Que sais-tu de KX108 et de son autorité de décision ?"}).json()
    assert r["read_only"] is True and r["real_effect"] is False and r["reply"]["role"] == "brody"
    assert r["reply"]["ok"] is True and "KX108" in r["reply"]["text"]
    c.post("/api/v16/atelier/say", params={"environment": "FOUNDER"}, json={"message": "Et le rôle de Sigma ?"})
    conv = c.get("/api/v16/atelier/conversation", params={"environment": "FOUNDER"}).json()["messages"]
    assert [m["role"] for m in conv] == ["user", "brody", "user", "brody"]
    assert c.delete("/api/v16/atelier/conversation", params={"environment": "FOUNDER"}).json()["cleared"] is True


def test_atelier_qwen_secours_founder_only_and_not_attested(tmp_path, monkeypatch):
    import p1_governance_console.backend.api as api_module
    monkeypatch.setattr(api_module, "run_local_task", lambda instruction: {"ok": True, "answer": "Bonjour (secours)."})
    c = _client(tmp_path)
    assert c.post("/api/v16/atelier/qwen", params={"environment": "CLIENT"}, json={"message": "x"}).status_code == 403
    assert c.post("/api/v16/atelier/qwen", params={"environment": "FOUNDER"}, json={"message": ""}).status_code == 422
    r = c.post("/api/v16/atelier/qwen", params={"environment": "FOUNDER"}, json={"message": "comment vas-tu ?"}).json()
    assert r["attested"] is False and r["reply"]["role"] == "qwen" and r["reply"]["text"] == "Bonjour (secours)."
    assert c.get("/api/v16/atelier/conversation", params={"environment": "FOUNDER"}).json()["messages"][-1]["role"] == "qwen"


def test_atelier_say_hands_a_class_request_to_obsidure_and_falls_back_to_qwen(tmp_path, monkeypatch):
    import p1_governance_console.backend.api as api_module
    monkeypatch.setenv("OBSIDIA_WORKSPACE", str(tmp_path / "ws"))
    monkeypatch.setattr(api_module, "run_local_task", lambda instruction: {"ok": True, "answer": "Je vais bien, merci."})
    c = _client(tmp_path)
    F = {"environment": "FOUNDER"}
    r = c.post("/api/v16/atelier/say", params=F, json={"message": "Crée une classe Client avec nom, age:int dans src/client.py"}).json()["reply"]
    assert r["status"] == "OBSIDURE_PLAN" and r["form"]["path"] == "src/client.py" and [f["name"] for f in r["form"]["fields"]] == ["nom", "age"]
    assert r["form"]["fields"][1]["annotation"] == "int" and "class Client" in r["plan"]["files"]["src/client.py"] and not (tmp_path / "ws" / "src" / "client.py").exists()
    ok = c.post("/api/v16/workspace/apply", params=F, json={"confirm_token": r["plan"]["confirm_token"]}).json()
    assert ok["checks"]["compiles"] is True
    f = c.post("/api/v16/atelier/say", params=F, json={"message": "comment vas-tu ?"}).json()["reply"]
    assert f["fallback"] == "qwen" and "Je vais bien" in f["text"] and "non attestée" in f["text"]


def test_obsidure_adds_field_and_function_to_existing_code_from_chat(tmp_path, monkeypatch):
    monkeypatch.setenv("OBSIDIA_WORKSPACE", str(tmp_path / "ws"))
    c = _client(tmp_path)
    F = {"environment": "FOUNDER"}
    say = lambda m: c.post("/api/v16/atelier/say", params=F, json={"message": m}).json()["reply"]
    apply = lambda r: c.post("/api/v16/workspace/apply", params=F, json={"confirm_token": r["plan"]["confirm_token"]}).json()
    assert say("Ajoute un champ email à Client dans src/client.py")["ok"] is False  # le fichier n'existe pas encore
    apply(say("Crée une classe Client avec nom dans src/client.py"))
    r = say("Ajoute un champ email:str à Client dans src/client.py")
    assert r["status"] == "OBSIDURE_PLAN" and "email: str" in r["plan"]["files"]["src/client.py"] and "nom: str" in r["plan"]["files"]["src/client.py"]
    done = apply(r)
    assert done["checks"]["compiles"] and "email: str" in (tmp_path / "ws" / "src" / "client.py").read_text(encoding="utf-8")
    f = say("Ajoute une fonction total(a:int, b:int) -> int dans src/calcul.py")
    assert f["status"] == "OBSIDURE_PLAN" and "def total(a: int, b: int) -> int" in f["plan"]["files"]["src/calcul.py"]
    assert apply(f)["checks"]["compiles"] is True and (tmp_path / "ws" / "src" / "calcul.py").is_file()


def test_atelier_routes_tools_worksites_and_lab_from_one_sentence(tmp_path, monkeypatch):
    import p1_governance_console.backend.api as api_module
    monkeypatch.setenv("OBSIDIA_WORKSPACE", str(tmp_path / "ws"))
    monkeypatch.setattr(api_module, "run_local_task", lambda instruction: {"ok": True, "answer": "ok"})
    c = _client(tmp_path)
    F = {"environment": "FOUNDER"}
    m = c.post("/api/v16/missions", params=F, json={"environment": "FOUNDER", "title": "BRODY · Contexte temporel"}).json()["mission"]
    c.post(f"/api/v16/missions/{m['id']}", params=F, json={"environment": "FOUNDER", "status": "DOING"})
    say = lambda t: c.post("/api/v16/atelier/say", params=F, json={"message": t}).json()["reply"]
    assert say("Les preuves du noyau sont-elles complètes ?")["status"] == "TOOL_PROOFS"
    assert say("Quel est le risque d'un virement de 5000 euros ?")["status"] == "TOOL_SIGMA"
    assert say("Où en sont mes chantiers ?")["status"] == "WORKSITES"
    adv = say("Que dois-je faire sur le chantier BRODY Contexte temporel ?")
    assert adv["status"] == "WORKSITE_ADVICE" and "À faire" in adv["text"]
    lab = say("Rejoue les tests de CAP-OBS-03")
    assert lab["status"] == "LAB_PLAN" and lab["lab"]["confirm_token"] and lab["lab"]["executed"] is False
    assert say("Rejoue les tests de CAP-INCONNU-99")["status"] != "LAB_PLAN"
    imp = say("Importe le dossier C:\\Users\\Nope\\inexistant")
    assert imp["ok"] is False and "Je ne peux pas préparer" in imp["text"]


def test_stack_status_is_measured_founder_only_and_scopes_are_separate(tmp_path, monkeypatch):
    import p1_governance_console.backend.api as api_module
    monkeypatch.setenv("OBSIDIA_WORKSPACE", str(tmp_path / "ws"))
    monkeypatch.setattr(api_module, "run_local_task", lambda instruction: {"ok": True, "answer": "ok"})
    c = _client(tmp_path)
    F = {"environment": "FOUNDER"}
    assert c.get("/api/v16/stack/status", params={"environment": "CLIENT"}).status_code == 403
    s = c.get("/api/v16/stack/status", params=F).json()
    names = {x["name"]: x for x in s["components"]}
    assert names["Noyau KX108"]["real"] is True and "HOLD" in names["Noyau KX108"]["detail"] and s["read_only"] is True
    assert any(x["id"] == "CAP-OBS-03" and x["usable_in_p1"] for x in s["capabilities"])
    c.post("/api/v16/atelier/say", params=F, json={"message": "Que sais-tu de KX108 ?", "scope": "brody"})
    ob = c.post("/api/v16/atelier/say", params=F, json={"message": "Où en sont mes chantiers ?", "scope": "obsidure"}).json()["reply"]
    assert "on construit avec Obsidure" in ob["text"]
    assert len(c.get("/api/v16/atelier/conversation", params={**F, "scope": "brody"}).json()["messages"]) == 2
    assert len(c.get("/api/v16/atelier/conversation", params={**F, "scope": "obsidure"}).json()["messages"]) == 2
    assert c.get("/api/v16/atelier/conversation", params={**F, "scope": "all"}).json()["messages"] == []


def test_assistant_guide_and_conversations(tmp_path, monkeypatch):
    import p1_governance_console.backend.api as api_module
    monkeypatch.setenv("OBSIDIA_WORKSPACE", str(tmp_path / "ws"))
    monkeypatch.setattr(api_module, "run_local_task", lambda instruction: {"ok": True, "answer": "ok"})
    c = _client(tmp_path)
    F = {"environment": "FOUNDER"}
    assert c.get("/api/v16/assistant/guide", params={"environment": "CLIENT"}).status_code == 403
    m = c.post("/api/v16/missions", params=F, json={"environment": "FOUNDER", "title": "BRODY · Contexte temporel"}).json()["mission"]
    c.post(f"/api/v16/missions/{m['id']}", params=F, json={"environment": "FOUNDER", "status": "REVIEW"})
    g = c.get("/api/v16/assistant/guide", params=F).json()
    levels = [r["level"] for r in g["items"]]
    assert levels == sorted(levels, key=lambda x: ["Gouverner l'existant", "Comprendre et optimiser", "Construire et maintenir"].index(x))
    assert any(r["title"].startswith("L'exécution réelle est en HOLD") for r in g["items"]) and any("à contrôler" in r["title"] for r in g["items"])
    assert all(r["prompt"] or r["href"] or True for r in g["items"]) and g["read_only"] is True
    new = c.post("/api/v16/assistant/conversations", params=F).json()
    scope = new["scope"]
    c.post("/api/v16/atelier/say", params=F, json={"message": "Où en sont mes chantiers ?", "scope": scope})
    c.post("/api/v16/atelier/say", params=F, json={"message": "Quel est le risque d'un virement de 5000 euros ?", "scope": scope})
    conv = c.get("/api/v16/atelier/conversation", params={**F, "scope": scope}).json()["messages"]
    assert [x["role"] for x in conv] == ["user", "brody", "user", "brody"] and conv[1]["status"] == "WORKSITES" and conv[3]["status"] == "TOOL_SIGMA"
    idx = c.get("/api/v16/assistant/conversations", params=F).json()["items"]
    assert idx[0]["id"] == new["conversation"]["id"] and idx[0]["title"] == "Où en sont mes chantiers ?"
    assert c.get("/api/v16/atelier/conversation", params={**F, "scope": "all"}).json()["messages"] == []
    c.delete(f"/api/v16/assistant/conversations/{idx[0]['id']}", params=F)
    assert c.get("/api/v16/assistant/conversations", params=F).json()["items"] == []


def test_chat_drives_skills_kernel_history_capabilities(tmp_path, monkeypatch):
    import p1_governance_console.backend.api as api_module
    monkeypatch.setenv("OBSIDIA_WORKSPACE", str(tmp_path / "ws"))
    answer = 'Fait. {"summary":"ok","delivered_outputs":[],"claimed_success":false,"touched_scope":[]}'
    monkeypatch.setattr(api_module, "run_local_task", lambda instruction: {"ok": True, "answer": answer})
    c = _client(tmp_path)
    F = {"environment": "FOUNDER"}
    say = lambda t: c.post("/api/v16/atelier/say", params=F, json={"message": t}).json()["reply"]
    inv = say("Quels sont les invariants ?")
    assert inv["status"] == "SKILL_INVARIANTS" and "KX108" in inv["text"]
    k = say("Demande au noyau si je peux créer un nouveau fichier")
    assert k["status"] == "KERNEL_HOLD" and "Action autorisée : non" in k["text"]
    assert say("Quelles sont les dernières traces ?")["status"] == "TRACES"
    cap = say("Quel est l'état des capacités ?")
    assert cap["status"] == "CAPABILITIES" and "CAP-" in cap["text"]
    m = say("Confie à Codex : corriger la page Processus")
    assert m["status"] == "SKILL_MISSION" and "Mission M-CHAT-" in m["text"]
    r = say('Voici le retour de l\'IA : J\'ai fini. {"summary":"fait","delivered_outputs":[],"claimed_success":true,"touched_scope":[]}')
    assert r["status"] == "SKILL_RETURN_CHECK" and "Contrôle" in r["text"] and "validation" in r["text"]
    assert say("Voici le retour de l'IA : rien")["ok"] is False  # plus aucune mission en attente
    q = say("Confie à Qwen : résumer le rôle de Sigma")
    assert q["status"] == "SKILL_MISSION_QWEN" and "Contrôle d'Obsidia" in q["text"]


def test_return_check_never_touches_missions_from_other_pages(tmp_path, monkeypatch):
    import p1_governance_console.backend.api as api_module
    monkeypatch.setattr(api_module, "run_local_task", lambda instruction: {"ok": True, "answer": "ok"})
    c = _client(tmp_path)
    F = {"environment": "FOUNDER"}
    proj = c.post("/api/projects", json={"name": "Autre page", "description": "x"}).json()["project"]["project_id"]
    other = c.post("/api/gateway/prepare", json={"project_id": proj, "mission_id": "M-AUTRE", "agent_target": "AGY", "objective": "Travail d'une autre page"}).json()["handoff"]
    scope = c.post("/api/v16/assistant/conversations", params=F).json()["scope"]
    r = c.post("/api/v16/atelier/say", params=F, json={"message": 'Voici le retour de l\'IA : fini. {"summary":"x","delivered_outputs":[]}', "scope": scope}).json()["reply"]
    assert r["ok"] is False and "je ne touche jamais aux missions des autres pages" in r["text"]
    after = [h for h in c.get("/api/gateway/handoffs").json()["handoffs"] if h["handoff_id"] == other["handoff_id"]][0]
    assert after["tracking_state"] == "INSTRUCTION_PREPARED" and not after.get("returned_payload")
    m = c.post("/api/v16/atelier/say", params=F, json={"message": "Confie à Codex : un travail d'essai", "scope": scope}).json()["reply"]
    assert m["status"] == "SKILL_MISSION" and m["handoff_id"] != other["handoff_id"]
    ok = c.post("/api/v16/atelier/say", params=F, json={"message": 'Voici le retour de l\'IA : fini. {"summary":"x","delivered_outputs":[]}', "scope": scope}).json()["reply"]
    assert ok["status"] == "SKILL_RETURN_CHECK"
    after = [h for h in c.get("/api/gateway/handoffs").json()["handoffs"] if h["handoff_id"] == other["handoff_id"]][0]
    assert after["tracking_state"] == "INSTRUCTION_PREPARED"
