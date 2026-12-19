"""Garde-fou Claude Code : bloque push/fusion/visibilité/secrets, laisse passer le travail normal."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "hooks"))
import obsidia_guard as guard  # noqa: E402

FAKE_TOKEN = "github_pat_" + "A1b2C3d4E5f6G7h8I9j0K1l2"


def bash(command):
    return {"tool_name": "Bash", "tool_input": {"command": command}}


def test_blocks_push_merge_visibility_and_backup_deletion():
    for command in ["git push", "git push origin p1-product-engineering", "cd /x && git push -u origin b", "git -C /x push",
                    "git merge main", "gh pr merge 12", "gh repo edit Eaubin08/obsidia-convergence --visibility private",
                    "gh repo delete Eaubin08/x", "rm -rf C:/Users/User/ObsidiaP1Backups"]:
        assert guard.check(bash(command)), command


def test_lets_normal_work_through():
    for command in ["git status", "git commit -m 'fix: push du bouton'", "git log --oneline | head -3", "python -m pytest -q",
                    "git merge feature/x", "grep -n 'git push' README.md", "gh repo view Eaubin08/x", "npm run build"]:
        assert guard.check(bash(command)) is None, command


def test_blocks_secrets_in_commands_and_writes_but_not_synthetic_text():
    assert guard.check(bash(f"echo {FAKE_TOKEN}"))
    assert guard.check({"tool_name": "Write", "tool_input": {"file_path": "a.txt", "content": f"token={FAKE_TOKEN}"}})
    assert guard.check({"tool_name": "Edit", "tool_input": {"new_string": "-----BEGIN PRIVATE KEY-----"}})
    assert guard.check({"tool_name": "MultiEdit", "tool_input": {"edits": [{"new_string": "ok"}, {"new_string": FAKE_TOKEN}]}})
    assert guard.check({"tool_name": "Write", "tool_input": {"file_path": "a.txt", "content": "valeur synthétique de test"}}) is None
    assert guard.check({"tool_name": "Read", "tool_input": {"file_path": "x"}}) is None


def test_script_exit_codes():
    run = lambda payload: subprocess.run([sys.executable, "-I", str(Path(guard.__file__))], input=payload, capture_output=True, text=True)
    blocked = run(json.dumps(bash("git push")))
    assert blocked.returncode == 2 and "Bloqué" in blocked.stderr
    assert run(json.dumps(bash("git status"))).returncode == 0
    assert run("pas du json").returncode == 0


# --- autorisation temporaire de push (accordée par l'utilisateur seul) ---
import time  # noqa: E402


def _grant(tmp_path, monkeypatch, seconds):
    f = tmp_path / "allow"
    f.write_text(str(time.time() + seconds), encoding="utf-8")
    monkeypatch.setenv("OBSIDIA_ALLOW_FILE", str(f))
    return f


def test_push_is_blocked_without_authorization(tmp_path, monkeypatch):
    monkeypatch.setenv("OBSIDIA_ALLOW_FILE", str(tmp_path / "absent"))
    assert guard.check(bash("git push origin x"))


def test_valid_authorization_lifts_push_merge_and_visibility_but_never_backup_deletion(tmp_path, monkeypatch):
    _grant(tmp_path, monkeypatch, 600)
    for command in ["git push origin x", "gh pr merge 3", "gh repo edit a/b --visibility private"]:
        assert guard.check(bash(command)) is None, command
    assert guard.check(bash("rm -rf C:/Users/User/ObsidiaP1Backups"))


def test_authorization_does_not_lift_secret_detection(tmp_path, monkeypatch):
    _grant(tmp_path, monkeypatch, 600)
    assert guard.check(bash("git push https://x:" + FAKE_TOKEN + "@github.com/a/b"))


def test_expired_or_too_long_or_garbage_authorization_is_ignored(tmp_path, monkeypatch):
    f = _grant(tmp_path, monkeypatch, -5)
    assert guard.check(bash("git push"))
    f.write_text(str(time.time() + 10 * 3600), encoding="utf-8")   # plus d'une heure : refusée
    assert guard.check(bash("git push"))
    f.write_text("n'importe quoi", encoding="utf-8")
    assert guard.check(bash("git push"))


def test_the_ai_cannot_grant_itself_the_authorization(tmp_path, monkeypatch):
    monkeypatch.setenv("OBSIDIA_ALLOW_FILE", str(tmp_path / "absent"))
    for command in ["python hooks/autoriser_push.py", "echo 1 > ~/.obsidia_allow_push", "OBSIDIA_ALLOW_FILE=/tmp/x git push"]:
        assert guard.check(bash(command)), command
    assert guard.check({"tool_name": "PowerShell", "tool_input": {"command": "Set-Content $HOME\\.obsidia_allow_push 9999999999"}})
    assert guard.check({"tool_name": "Write", "tool_input": {"file_path": "C:/Users/User/.obsidia_allow_push", "content": "9999999999"}})


def test_powershell_push_is_also_blocked(tmp_path, monkeypatch):
    monkeypatch.setenv("OBSIDIA_ALLOW_FILE", str(tmp_path / "absent"))
    assert guard.check({"tool_name": "PowerShell", "tool_input": {"command": "git push origin main"}})
