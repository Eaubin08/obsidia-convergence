"""Gestes de laboratoire : deux temps, liste blanche, jeton à usage unique, dépôt de laboratoire seulement."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

_APPS_DIR = Path(__file__).resolve().parents[2]
if str(_APPS_DIR) not in sys.path:
    sys.path.insert(0, str(_APPS_DIR))

from p1_governance_console.adapters import lab_actions_v16 as lab  # noqa: E402


@pytest.fixture()
def fake_root(tmp_path, monkeypatch):
    root = tmp_path / "U"
    (root / "tools").mkdir(parents=True)
    (root / "capabilities" / "CAP-A-01_test").mkdir(parents=True)
    (root / "sources").mkdir()
    (root / "tools" / "run_capability_tests.py").write_text("import sys; print('OK ' + sys.argv[1])\n", encoding="utf-8")
    (root / "tools" / "import_source.py").write_text("import sys; print('IMPORT ' + ' '.join(sys.argv[1:]))\n", encoding="utf-8")
    monkeypatch.setattr(lab, "unified_root", lambda: root)
    monkeypatch.setattr(lab, "run_capability", lambda *a, **k: {"merkle_root": "seal"})
    return root


def test_plan_then_run_once_with_token(fake_root):
    pending: dict = {}
    p = lab.plan("retest", {"capability_dir": "CAP-A-01_test"}, pending)
    assert p["ok"] and p["executed"] is False and p["confirm_token"]
    r = lab.run(p["confirm_token"], pending)
    assert r["ok"] and r["executed"] and r["committed"] is False and r["pushed"] is False and "OK CAP-A-01_test" in r["output_tail"][-1]
    assert lab.run(p["confirm_token"], pending)["ok"] is False  # jeton déjà utilisé
    assert lab.run("inventé", pending)["ok"] is False


def test_whitelist_rejects_everything_else(fake_root, tmp_path):
    pending: dict = {}
    for kind, params in (("retest", {"capability_dir": "../evil"}), ("retest", {"capability_dir": "CAP-Z-9_absent"}), ("rm", {}), ("import_github", {"repo": "autre/depot", "label": "essai-abc"}),
                         ("import_github", {"repo": "Eaubin08/x", "label": "BAD LABEL"}), ("import_local", {"path": str(tmp_path / "nope"), "label": "essai-abc"}),
                         ("import_local", {"path": "C:\\Windows", "label": "essai-abc"})):
        assert lab.plan(kind, params, pending)["ok"] is False
    assert pending == {}


def test_import_local_plan_shows_size_and_keeps_inside_home(fake_root, tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    (src / "a.py").write_text("x=1\n", encoding="utf-8")
    pending: dict = {}
    p = lab.plan("import_local", {"path": str(src), "label": "essai-abc"}, pending)
    assert p["ok"] and "1 fichier" in " ".join(p["lines"])
    r = lab.run(p["confirm_token"], pending)
    assert r["ok"] and "--readonly" in r["output_tail"][-1]
