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


def test_try_intent_runs_capability_in_isolation_and_is_founder_only(tmp_path, monkeypatch):
    import shutil
    base = tmp_path / "OBSIDIA_UNIFIED"
    src = Path.home() / "OBSIDIA_UNIFIED" / "capabilities"
    cap = next(src.glob("CAP-ORCH-01_*"), None)
    if cap is None:
        import pytest
        pytest.skip("OBSIDIA_UNIFIED absent")
    shutil.copytree(cap, base / "capabilities" / cap.name, ignore=shutil.ignore_patterns("__pycache__", "tests"))
    monkeypatch.setenv("OBSIDIA_UNIFIED_PATH", str(base))
    client = _client(tmp_path)
    ok = client.post("/api/v16/convergence/try-intent?environment=FOUNDER", json={"message": "Supprime le dépôt maintenant"}).json()
    assert ok["available"] and ok["result"]["needs_human_confirmation"] is True and ok["authority"] == "NONE"
    assert client.post("/api/v16/convergence/try-intent?environment=FOUNDER", json={"message": "Quel est l'état du runtime ?"}).json()["result"]["needs_human_confirmation"] is False
    assert client.post("/api/v16/convergence/try-intent?environment=CLIENT", json={"message": "x"}).status_code == 403
