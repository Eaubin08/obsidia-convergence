"""Point d'entrée unique P1 : les zones existent, les 15 fonctionnalités sont décrites, le scénario de démonstration ne référence que des fichiers réels."""
import importlib.util
import json
from pathlib import Path

CONSOLE = Path(__file__).resolve().parents[1]
RUNTIME = CONSOLE.parents[1]
REPO = RUNTIME.parents[1]
spec = importlib.util.spec_from_file_location("p1cli", RUNTIME / "obsidia_p1_cli_v1.py")
cli = importlib.util.module_from_spec(spec); spec.loader.exec_module(cli)


def test_les_cli_d_origine_existent():
    manquants = [z for z, (p, _) in cli.ZONES.items() if not p.is_file()]
    assert manquants == []


def test_quinze_fonctionnalites_decrites():
    ref = json.loads((CONSOLE / "reference" / "P1_CLI_ENTRYPOINTS.json").read_text(encoding="utf-8"))
    assert [f["n"] for f in ref["fonctionnalites"]] == list(range(1, 16))
    assert all(f["commande"] and f["preconditions"] and f["limites"] for f in ref["fonctionnalites"])


def test_scenario_demo_reference_des_fichiers_reels():
    sc = json.loads((CONSOLE / "reference" / "P1_DEMO_SCENARIO.json").read_text(encoding="utf-8"))
    assert (REPO / sc["entree_synthetique"]).is_file()
    for e in sc["etapes"]:
        assert e["sens"] and e["role"] and e["native"]
        if e.get("script"):
            assert (REPO / e["script"]).is_file(), e["script"]
        if e.get("zone"):
            assert e["zone"] in cli.ZONES
        assert e.get("zone") or e.get("code") or e.get("script") or e.get("indisponible")


def test_commandes_et_zones(capsys):
    assert cli.main(["zones"]) == 0
    assert cli.main(["commandes", "--fonction", "8"]) == 0
    assert "sigma" in capsys.readouterr().out.lower()


def test_pause_ne_bloque_jamais_hors_terminal_et_permet_d_arreter(monkeypatch, capsys):
    """Correction du blocage de `demo --pause` : sans clavier la pause est désactivée ; au terminal, Entrée continue, q ou Ctrl+C arrête proprement ; fin d'entrée = on continue."""
    monkeypatch.setattr(cli, "_PAUSE_DESACTIVEE", False)
    assert cli._pause(1, 5, interactif=False) is True                       # aucune lecture du clavier : pas de blocage
    assert cli._PAUSE_DESACTIVEE is True and cli._pause(2, 5, interactif=True) is True   # désactivée pour la suite : plus aucun message ni lecture
    monkeypatch.setattr(cli, "_PAUSE_DESACTIVEE", False)
    monkeypatch.setattr("builtins.input", lambda *_: "")
    assert cli._pause(1, 5, interactif=True) is True
    monkeypatch.setattr("builtins.input", lambda *_: "q")
    assert cli._pause(1, 5, interactif=True) is False
    def eof(*_):
        raise EOFError
    monkeypatch.setattr("builtins.input", eof)
    assert cli._pause(1, 5, interactif=True) is True                        # fin de l'entrée (ex. NUL) : la démonstration CONTINUE
    assert cli._PAUSE_DESACTIVEE is True
    monkeypatch.setattr(cli, "_PAUSE_DESACTIVEE", False)
    def ctrl_c(*_):
        raise KeyboardInterrupt
    monkeypatch.setattr("builtins.input", ctrl_c)
    assert cli._pause(1, 5, interactif=True) is False                       # Ctrl+C : arrêt propre
    assert "pause ignorée" in capsys.readouterr().out


def test_nul_n_est_pas_un_clavier():
    """Sous Windows, isatty() est vrai pour NUL : seule l'API console distingue un vrai clavier."""
    if cli.os.name == "nt":
        import subprocess, sys as _sys
        r = subprocess.run([_sys.executable, "-c", "import importlib.util as u,sys;s=u.spec_from_file_location('c',sys.argv[1]);m=u.module_from_spec(s);s.loader.exec_module(m);print(m._stdin_est_une_console())", str(RUNTIME / "obsidia_p1_cli_v1.py")],
                           stdin=subprocess.DEVNULL, capture_output=True, text=True)
        assert r.stdout.strip() == "False"                                   # NUL n'est PAS une console

def test_les_processus_de_la_demonstration_n_heritent_pas_du_clavier():
    src = (RUNTIME / "obsidia_p1_cli_v1.py").read_text(encoding="utf-8")
    assert "stdin=subprocess.DEVNULL" in src                                 # sinon Windows peut consommer la touche Entrée de la pause


def test_chaque_etape_de_la_demonstration_est_etiquetee_executee_ou_consultee():
    sc = json.loads((CONSOLE / "reference" / "P1_DEMO_SCENARIO.json").read_text(encoding="utf-8"))
    for e in sc["etapes"]:
        assert e.get("indisponible") or e.get("nature") in ("EXÉCUTÉ", "CONSULTÉ"), e["titre"]
    consultees = [e["titre"] for e in sc["etapes"] if e.get("nature") == "CONSULTÉ"]
    assert len(consultees) == 11 and any("S34" in t for t in consultees) and any("SKIP" in t for t in consultees)
