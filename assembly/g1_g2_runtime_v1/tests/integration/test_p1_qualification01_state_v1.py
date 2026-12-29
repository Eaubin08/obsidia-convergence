"""P1-QUALIFICATION-01, Q09 : les livrables disent exactement ce que disent les preuves, et ne déclarent rien d'indépendant."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
import obsidia_p1_qualification01_data_v1 as D  # noqa: E402
import obsidia_p1_qualification01_state_v1 as E  # noqa: E402

VOLATILS = {"11_Q07_QUALIFICATION_FORMELLE"}      # lit l'historique Git, qui grandit


def test_les_livrables_sont_ceux_que_les_preuves_donnent():
    for n, v in E.construire().items():
        if n not in VOLATILS:
            fige, v = json.loads((E.DOSSIER / f"{n}.json").read_text(encoding="utf-8")), json.loads(json.dumps(v))
            if n == "15_REGISTRE_DES_PREUVES":                                   # QUALIFICATION-02 : un guide cité a évolué ; la pièce figée se vérifie alors dans SON commit
                for k, x in fige["pieces"].items():
                    if x["sha256"] != v["pieces"][k]["sha256"]:
                        alors = subprocess.run(["git", "show", "9f76e518cd879219e5b8049648736b1af48b04dd:" + x["chemin"]], cwd=E.RACINE, capture_output=True, check=True).stdout
                        assert E._sha(alors) == x["sha256"], k
                        v["pieces"][k]["sha256"] = x["sha256"]
            assert fige == v, n
    assert (E.DOSSIER / "13_Q09_DOSSIER_CONTRADICTOIRE.md").read_text(encoding="utf-8") == E.dossier_md(E.garanties(), E.pieces())


def test_rien_n_est_declare_independant_ni_autorise():
    G = E.garanties()
    assert all("independante" not in x["qualification"] and "autorisation" not in x["qualification"] for x in G.values())
    assert all(v["independante"] == "NON REALISEE" and v["autorisation"] == "AUCUNE" and all(v["blocage"].values()) for v in E.lots(G)["lots"].values())
    assert E.manifeste()["sources_du_noyau_modifiees_depuis_la_base"] == []


def test_une_garantie_contredite_par_un_essai_n_est_plus_tenue():
    res = E._p("ESSAIS")["resultats"]
    t = D.GARANTIES["G17"]["contre_epreuves"][0]
    k = next(k for k in res if k.startswith(t))
    assert E.resultat(t, {**res, k: "ECHEC"})["resultat"] != "REUSSI"
    with pytest.raises(ValueError, match="NON_REJOUE"):
        E.resultat("test_inexistant::test_x", res)


def test_les_vingt_cinq_livrables_existent():
    assert sorted({f.name[:2] for f in E.DOSSIER.iterdir() if f.is_file()}) == [f"{i:02d}" for i in range(1, 26)]
