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
