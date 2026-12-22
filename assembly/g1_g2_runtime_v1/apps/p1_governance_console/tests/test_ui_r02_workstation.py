"""UI-R02 : séparation Fondateur / Client côté serveur, terminaux réels, fichiers protégés, provenance. Clés synthétiques, base jetable."""
from __future__ import annotations

import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from p1_governance_console.backend.api import create_app  # noqa: E402
from p1_governance_console.backend.workstation import capabilities, files, machine, terminals  # noqa: E402
from p1_governance_console.backend.workstation.access import FounderAccess, client_may  # noqa: E402

KEY = "cle-synthetique-de-test-" * 3
BASE = "http://127.0.0.1:8420"
F = {"X-Obsidia-Environment": "FOUNDER", "X-Obsidia-Founder-Key": KEY}
C = {"X-Obsidia-Environment": "CLIENT"}
WS = {"Host": "127.0.0.1:8420", "Origin": BASE}


@pytest.fixture()
def web(tmp_path):
    return TestClient(create_app(tmp_path / "t.db", founder_access=FounderAccess(KEY)), base_url=BASE)


def test_space_header_alone_gives_no_founder_right(web):
    for path in ("/api/ws/live", "/api/ws/files/roots", "/api/projects", "/api/audit", "/api/brody", "/api/ws/sessions"):
        for headers in ({}, {"X-Obsidia-Environment": "FOUNDER"}, C, {**F, "X-Obsidia-Founder-Key": "x" * 60}):
            assert web.get(path, headers=headers).status_code == 403, (path, headers)
        assert web.get(path, headers=F).status_code == 200, path


def test_client_scope_wins_even_with_founder_witness(web):
    assert web.post("/api/access/open", json={"key": KEY}).status_code == 200
    assert web.get("/api/ws/live", headers={"X-Obsidia-Environment": "FOUNDER"}).status_code == 200
    assert web.get("/api/ws/live", headers=C).status_code == 403
    web.post("/api/access/close", json={})
    assert web.get("/api/ws/live", headers={"X-Obsidia-Environment": "FOUNDER"}).status_code == 403


def test_foreign_origin_and_host_refused(web):
    assert web.get("/api/ws/live", headers={**F, "Origin": "https://exemple.invalid"}).status_code == 403
    assert web.get("/api/ws/live", headers={**F, "Host": "exemple.invalid"}).status_code in (400, 403)


def test_every_workstation_route_is_refused_to_client(web):
    spec = web.get("/openapi.json", headers=F).json()["paths"]
    ours = [(m.upper(), p) for p, ops in spec.items() if p.startswith("/api/ws/") for m in ops]
    assert len(ours) > 40
    assert not [x for x in ours if client_may(*x)]


def test_client_starts_empty_and_demo_is_identified(web):
    n = web.get("/api/v13/nova", headers=C).json()
    assert n["is_synthetic_demo"] is False and n["collaborators"] == []
    web.post("/api/client/demo", headers=C, json={"active": True})
    assert web.get("/api/v13/nova", headers=C).json()["is_synthetic_demo"] is True
    web.post("/api/client/demo", headers=C, json={"active": False})
    assert web.get("/api/v13/nova", headers=C).json()["organization_id"] == n["organization_id"]


def test_client_journal_never_contains_founder_writes(web):
    web.post("/api/ws/projects", headers=F, json={"name": "Projet interne"})
    web.post("/api/v16/projects", headers=C, json={"environment": "CLIENT", "name": "Besoin", "objective": "Essai"})
    text = web.get("/api/client/journal", headers=C).text
    assert "interne" not in text and "/api/ws" not in text and web.get("/api/client/journal", headers=C).json()["items"]


def test_governed_attempt_stays_hold(web):
    v = web.post("/api/governed/execute-attempt", headers=C, json={"operation": "WORLD_ACTION"}).json()["native_verdict"]
    assert v["status"] == "HOLD" and not v.get("execution_authorized")


def test_historical_mode_without_key_keeps_console(tmp_path):
    web = TestClient(create_app(tmp_path / "h.db"), base_url=BASE)
    assert web.get("/api/access/state").json()["enforced"] is False
    assert web.get("/api/audit").status_code == 200
    assert web.get("/api/ws/live").status_code == 404


def test_protected_files_are_never_served(web, tmp_path):
    for name in (".ssh/id_ed25519", ".env", "secrets_vault.json", ".credentials.json", "oauth_creds.json", "founder_access.local"):
        p = tmp_path / name
        p.parent.mkdir(exist_ok=True)
        p.write_text("VALEUR-SYNTHETIQUE", encoding="utf-8")
        for route in ("text", "raw", "info"):
            r = web.get(f"/api/ws/files/{route}", headers=F, params={"path": str(p)})
            assert "VALEUR-SYNTHETIQUE" not in r.text, (name, route)
            if route != "info":
                assert r.status_code == 403, (name, route)


def test_executables_are_not_opened(tmp_path):
    p = tmp_path / "x.ps1"
    p.write_text("exit", encoding="utf-8")
    with pytest.raises(files.FileError):
        files.open_with_system(str(p))


def test_transform_keeps_original(web, tmp_path):
    from PIL import Image
    p = tmp_path / "a.png"
    Image.new("RGB", (60, 40), "red").save(p)
    before = p.read_bytes()
    r = web.post("/api/ws/capabilities/transform", headers=F, json={"path": str(p), "operation": "resize", "width": 30, "format": "webp"}).json()
    with Image.open(r["result"]) as im:
        assert im.size == (30, 20)
    assert p.read_bytes() == before and Path(r["result"]).parent != p.parent


def test_symbolic_is_calculation_not_proof():
    assert capabilities.symbolic("x**2-5*x+6", "solve") == {"result": "[2, 3]", "engine": "SymPy", "status": "CALCULATED_NOT_PROVED"}
    for bad in ("__import__('os')", "open(1)", "x.__class__"):
        with pytest.raises(files.FileError):
            capabilities.symbolic(bad, "simplify")


def test_project_links_do_not_move_anything(web, tmp_path):
    d = tmp_path / "dossier"
    d.mkdir()
    (d / "f.txt").write_text("x")
    pid = web.post("/api/ws/projects", headers=F, json={"name": "Essai", "folders": [str(d)], "tags": ["a"]}).json()["id"]
    p = web.get(f"/api/ws/projects/{pid}", headers=F).json()
    assert p["tags"] == ["a"] and len(p["folders"]) == 1 and (d / "f.txt").exists()


def test_cpu_measure_is_shared_between_threads():
    from concurrent.futures import ThreadPoolExecutor
    machine.telemetry()
    time.sleep(1.1)
    machine.telemetry()
    with ThreadPoolExecutor(6) as pool:
        values = list(pool.map(lambda _: machine.telemetry()["cpu_percent"], range(6)))
    assert len(set(values)) == 1 and values[0] is not None


def test_uwg_relay_is_read_only_and_bounded(web):
    assert web.get("/api/ws/uwg/get", headers=F, params={"path": "/v1/admin/write"}).status_code == 403
    assert web.get("/api/ws/uwg/get", headers=F, params={"path": "http://exemple.invalid/v1/explore/x"}).status_code == 403
    assert web.post("/api/ws/uwg/url", headers=F, json={"url": "http://exemple.invalid"}).status_code == 422


@pytest.mark.skipif(not terminals.available(), reason="pywinpty absent")
def test_terminal_real_output_stop_and_no_secret_in_environment(web, monkeypatch):
    monkeypatch.setenv("OBSIDIA_FOUNDER_ACCESS_FILE", "C:/ne-doit-pas-passer")
    with web:
        r = web.post("/api/ws/sessions", headers=F, json={"kind": "powershell", "prompt": "Write-Output ('fait-' + (6*7)); Write-Output \"[$env:OBSIDIA_FOUNDER_ACCESS_FILE]\""}).json()
        out = ""
        with web.websocket_connect(f"/api/ws/terminal/{r['id']}", headers={**F, **WS}) as ws:
            end = time.time() + 25
            while "[]" not in out and time.time() < end:
                out += ws.receive_json().get("d", "")
        assert "fait-42" in out and "ne-doit-pas-passer" not in out
        assert web.post(f"/api/ws/sessions/here/{r['id']}/stop", headers=F, json={}).status_code == 200
        end = time.time() + 10
        while (s := web.get(f"/api/ws/sessions/here/{r['id']}", headers=F).json())["alive"] and time.time() < end:
            time.sleep(0.2)
        assert s["state"] == "STOPPED"


@pytest.mark.skipif(not terminals.available(), reason="pywinpty absent")
def test_terminal_socket_refused_without_key(web):
    from starlette.websockets import WebSocketDisconnect
    for headers in (WS, {**F, **WS, "Origin": "https://exemple.invalid"}, {**F, **WS, **C}):
        with pytest.raises(WebSocketDisconnect) as refused:
            with web.websocket_connect("/api/ws/terminal/inconnu", headers=headers) as ws:
                ws.receive_json()
        assert refused.value.code == 4403


def test_launch_never_offers_permission_bypass():
    assert not [m for k in terminals.KINDS.values() for m in k["modes"] if "bypass" in m.lower() or "danger" in m.lower() or "yolo" in m.lower()]


def test_question_on_screen_is_reported_not_answered():
    screen = "\x1b[2GTrust\x1b[8Gthis\x1b[13Gfolder?\r\n\x1b[4GNo,\x1b[8Gexit\r\n\x1b[2Genter\x1b[8Gto\x1b[11Gconfirm"
    assert terminals._SCREEN_ASK.search(terminals.plain(screen)).group(0) == "Trust this folder?"
    assert not terminals._SCREEN_ASK.search(terminals.plain("\x1b[32mBuild terminé, 12 tests passent\x1b[0m\r\n"))


def test_log_is_read_incrementally_and_partial_line_waits(tmp_path):
    import json
    from p1_governance_console.backend.workstation import agents
    line = json.dumps({"type": "user", "timestamp": "2026-12-22T10:00:00Z", "message": {"role": "user", "content": "un"}}) + "\n"
    p = tmp_path / "s.jsonl"
    p.write_text(line + line[:30], encoding="utf-8")
    assert len(agents.read_log(p, "claude")) == 1
    p.write_text(line + line, encoding="utf-8")
    assert [e["i"] for e in agents.read_log(p, "claude")] == [0, 1]


@pytest.mark.skipif(not terminals.available(), reason="pywinpty absent")
def test_project_card_and_sheet_count_the_same_sessions(web, tmp_path):
    d = tmp_path / "chantier"
    d.mkdir()
    with web:
        pid = web.post("/api/ws/projects", headers=F, json={"name": "Compte", "folders": [str(d)]}).json()["id"]
        sid = web.post("/api/ws/sessions", headers=F, json={"kind": "powershell", "cwd": str(d)}).json()["id"]
        card = next(p for p in web.get("/api/ws/projects", headers=F).json()["items"] if p["id"] == pid)
        sheet = web.get(f"/api/ws/projects/{pid}", headers=F).json()
        web.post(f"/api/ws/sessions/here/{sid}/stop", headers=F, json={})
    assert card["sessions"] == card["active"] == len(sheet["terminals"]) == 1
