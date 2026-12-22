"""Terminal P1 sans serveur : la matrice des 27 fonctions et leurs tests reliés sont cohérents."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("p1_capacites", ROOT / "cli" / "p1_capacites.py")
cli = importlib.util.module_from_spec(spec); spec.loader.exec_module(cli)


def test_liste_couvre_les_27_fonctions(capsys):
    assert cli.main(["liste"]) == 0
    out = capsys.readouterr().out
    assert out.count("\nC") + out.startswith("C") >= 27 and "HOLD" in out


def test_tous_les_tests_relies_existent():
    lk = json.loads((ROOT / "reference" / "P1_CLI_ACTIVATION.json").read_text(encoding="utf-8"))
    tests_dir = ROOT.parents[1] / "tests"
    manquants = [t for v in list(lk["fonctions"].values()) + [lk["transversal"]] for t in v if not (tests_dir / t).is_file()]
    assert manquants == []
    assert set(lk["fonctions"]) == {r["id"] for r in cli.rows()}


def test_fiche_inconnue_refusee(capsys):
    assert cli.main(["fiche", "C99"]) == 1
    assert cli.main(["fiche", "C04"]) == 0
