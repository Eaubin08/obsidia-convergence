"""UI-R03 : le service P1 voit les terminaux tenus par l'hôte Rust, en lecture seule. Données synthétiques."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from p1_governance_console.backend.workstation import terminals  # noqa: E402


def test_host_sessions_are_listed_and_never_controlled(tmp_path, monkeypatch):
    cards = tmp_path / "sessions.json"
    card = {"id": "a1", "kind": "powershell", "label": "PowerShell", "title": "Essai", "cwd": str(tmp_path), "created_at": 1.0, "ended_at": None, "state": "RUNNING"}
    cards.write_text(json.dumps([card, {**card, "id": "b2", "state": "STOPPED", "ended_at": 2.0}]), encoding="utf-8")
    monkeypatch.setenv("OBSIDIA_HOST_SESSIONS", str(cards))
    rows = {r["id"]: r for r in terminals.TerminalManager(lambda: [], lambda *_: None, tmp_path).list()}
    assert rows["a1"]["alive"] is True and rows["b2"]["alive"] is False


def test_without_host_nothing_changes(tmp_path, monkeypatch):
    monkeypatch.delenv("OBSIDIA_HOST_SESSIONS", raising=False)
    assert terminals.TerminalManager(lambda: [], lambda *_: None, tmp_path).list() == []
