"""P1-QUALIFICATION-02 : les livrables disent exactement ce que disent les preuves."""
import json
import sys
from pathlib import Path

D = Path(__file__).resolve().parents[4] / "P1_CONSOLIDATION/07_VALIDATION/P1_QUALIFICATION_02"
sys.path.insert(0, str(D / "PREUVES"))
import generer as G  # noqa: E402


def test_les_livrables_sont_ceux_que_les_preuves_donnent():
    for n, v in G.construire().items():
        assert json.loads((D / f"{n}.json").read_text(encoding="utf-8")) == json.loads(json.dumps(v)), n


def test_une_garantie_contredite_par_un_essai_n_est_plus_tenue(monkeypatch):
    monkeypatch.setitem(G.TOUS, "test_p1_qualification02_restauration_v1::test_un_dossier_copie_ailleurs_est_dit_non_reconnu", "ECHEC")
    assert G.garanties()["G36"]["resultat"] == "NON_TENUE"


def test_rien_n_est_declare_independant_ni_autorise():
    m = json.loads((D / "29_MANIFESTE_ET_REJEU.json").read_text(encoding="utf-8"))
    assert m["autorisation"].startswith("AUCUNE") and "indépendante" in m["nature"] and m["invariants"]["KX108_MUTATION"] == "FALSE"
