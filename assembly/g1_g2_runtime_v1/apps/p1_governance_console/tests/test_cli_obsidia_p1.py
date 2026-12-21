"""Terminal produit : même API que l'interface, aucun pouvoir en plus. Aucun appel externe."""
from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

_APPS_DIR = Path(__file__).resolve().parents[2]
if str(_APPS_DIR) not in sys.path:
    sys.path.insert(0, str(_APPS_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cli"))

import obsidia_p1 as cli  # noqa: E402
from p1_governance_console.backend.api import create_app  # noqa: E402


class _Loopback:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            scope["client"] = ("127.0.0.1", 49152)
        await self.app(scope, receive, send)


@pytest.fixture()
def caller(tmp_path):
    client = TestClient(_Loopback(create_app(db_path=tmp_path / "registry.sqlite")), base_url="http://localhost:8413")

    def call(env, method, path, body=None):
        response = client.request(method, path, json=body, headers={"X-Obsidia-Environment": env})
        if response.status_code >= 400:
            raise cli.CliError(f"HTTP {response.status_code}")
        return response.json()

    return call


def test_etat_lists_the_27_capabilities_and_states_production_hold(caller, capsys):
    assert cli.main(["etat"], caller=caller) == 0
    text = capsys.readouterr().out
    assert "production : HOLD" in text and "C04" in text and "C27" in text
    assert cli.main(["etat", "--detail", "C04"], caller=caller) == 0
    assert "KX108" in capsys.readouterr().out


def test_founder_and_client_spaces_are_separate_in_the_terminal(caller, capsys):
    cli.main(["--espace", "fondateur", "organisation"], caller=caller)
    assert "Obsidia  (organisation réelle)" in capsys.readouterr().out
    cli.main(["--espace", "client", "organisation"], caller=caller)
    assert "exemple" in capsys.readouterr().out


def test_processus_lancer_runs_read_only_and_reports_each_step(caller, capsys):
    node = {"node_id": "a", "label": "Note", "capability_id": "", "agent_id": "", "responsible": "", "condition": "", "inputs": "", "outputs": ""}
    wid = caller("FOUNDER", "POST", "/api/v13/nova/workflows", {"name": "Essai terminal", "objective": "x"})["workflow"]["id"]
    caller("FOUNDER", "POST", f"/api/v13/nova/workflows/{wid}", {"name": "Essai terminal", "objective": "x", "graph_nodes": [node], "graph_edges": []})
    assert cli.main(["processus", "lancer", "essai"], caller=caller) == 0
    text = capsys.readouterr().out
    assert "aucun effet réel" in text and "1. Note — ignorée" in text
    assert cli.main(["processus", "lancer", "inconnu"], caller=caller) == 1


def test_terminal_refuses_non_local_servers_and_has_no_dangerous_options():
    with pytest.raises(cli.CliError):
        cli.make_caller("http://example.com:8413", "CLIENT")
    source = (Path(cli.__file__)).read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported = {n.names[0].name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import)} | {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    assert "subprocess" not in imported and "os" in imported
    options = {a for action in cli.build_parser()._actions for a in action.option_strings}
    assert not options & {"--apply", "--commit", "--deploy", "--act"}


def test_noyau_demande_and_racine_through_the_terminal(caller, capsys):
    assert cli.main(["noyau"], caller=caller) == 0
    assert "KX108_ONLY" in capsys.readouterr().out
    assert cli.main(["demande", "WORLD_ACTION"], caller=caller) == 0
    text = capsys.readouterr().out
    assert "HOLD" in text and "action autorisée : non" in text and "cible modifiée : non" in text
    assert cli.main(["preuves", "racine", "a" * 64, "b" * 64], caller=caller) == 0
    assert "fa0dafbf43f1f551e536353e9d1a942a8e86e41a0b58dfeaf264ef217f6b862a" in capsys.readouterr().out
    assert cli.main(["preuves", "racine", "pas-une-empreinte"], caller=caller) == 1


def test_chantiers_suite_travailler_gouverner_journal_same_answers_as_the_page(caller, capsys):
    m = caller("FOUNDER", "POST", "/api/v16/missions", {"environment": "FOUNDER", "title": "BRODY · Terminal essai"})["mission"]
    caller("FOUNDER", "POST", f"/api/v16/missions/{m['id']}", {"environment": "FOUNDER", "status": "DOING"})
    assert cli.main(["chantiers"], caller=caller) == 0
    assert m["id"] in capsys.readouterr().out
    assert cli.main(["suite", m["id"]], caller=caller) == 0
    text = capsys.readouterr().out
    assert "À faire" in text and "Avec quoi" in text and f"obsidia travailler {m['id']}" in text
    page = caller("FOUNDER", "GET", f"/api/v16/convergence/next?environment=FOUNDER&site_id={m['id']}")["items"][0]
    assert page["headline"] in text  # même réponse que l'interface
    assert cli.main(["travailler", m["id"]], caller=caller) == 0
    assert "non attesté" in capsys.readouterr().out
    assert cli.main(["gouverner", m["id"], "Reprendre un module", "--effet", "creer"], caller=caller) == 0
    text = capsys.readouterr().out
    assert "HOLD" in text and "KX108 seul" in text
    assert cli.main(["journal", m["id"]], caller=caller) == 0
    assert "suspendue" in capsys.readouterr().out
    assert cli.main(["--espace", "client", "chantiers"], caller=caller) == 1


def test_parler_brody_outils_obsidure_and_atelier_commands(caller, capsys, monkeypatch, tmp_path):
    monkeypatch.setenv("OBSIDIA_WORKSPACE", str(tmp_path / "ws"))
    assert cli.main(["parler", "Que", "sais-tu", "de", "KX108", "?"], caller=caller) == 0
    assert "Brody :" in capsys.readouterr().out
    assert cli.main(["outils", "Supprime", "le", "dépôt", "maintenant"], caller=caller) == 0
    assert "demande une action" in capsys.readouterr().out
    assert cli.main(["obsidure", "periphery/exemple.py", "Client", "nom:str", "age:int"], caller=caller) == 0
    out_text = capsys.readouterr().out
    assert "class Client" in out_text and "rien n'est écrit" in out_text
    assert cli.main(["obsidure", "../evil.py", "Client"], caller=caller) == 1
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda *_: "OUI")
    assert cli.main(["obsidure", "src/client.py", "Client", "nom:str", "--appliquer"], caller=caller) == 0
    assert "le code compile" in capsys.readouterr().out and (tmp_path / "ws" / "src" / "client.py").is_file()
    assert cli.main(["atelier", "etat"], caller=caller) == 0
    assert "src/client.py" in capsys.readouterr().out
    assert cli.main(["atelier", "garder"], caller=caller) == 0
    assert "Gardé" in capsys.readouterr().out
    monkeypatch.setattr("builtins.input", lambda *_: "non")
    assert cli.main(["obsidure", "src/autre.py", "Autre", "--appliquer"], caller=caller) == 0
    assert "Annulé" in capsys.readouterr().out and not (tmp_path / "ws" / "src" / "autre.py").exists()


def test_labo_refuses_without_a_terminal(caller, capsys, monkeypatch):
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False)
    assert cli.main(["labo", "retester", "CAP-INCONNU_xxx"], caller=caller) == 1
