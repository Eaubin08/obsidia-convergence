"""F-06 : chaque case du tableau imprimé par Lean (10 statuts × 2 natures) contre le programme. Conformité sur un domaine fini, PAS une preuve du programme."""
import re
from pathlib import Path

import pytest

import obsidia_ir_candidate_grammar_v1 as G
import obsidia_p1_structural_obligations_v1 as Q

CAS = [(a, n, v == "true") for a, d, i in re.findall(r"CASE Statut\.(\w+) (true|false) (true|false)", Path(__file__).with_name("LEAN_SORTIE.txt").read_text(encoding="utf-8")) for n, v in (("declaration", d), ("invocation", i))]
MATRICE = Q.conformite_des_phases()["matrice"]


def test_le_tableau_couvre_tous_les_statuts_du_programme():
    assert len(CAS) == 20 and {a for a, _, _ in CAS} == {e.value for e in G.Epistemic}


@pytest.mark.parametrize("statut,nature,admis", CAS)
def test_meme_verdict_que_le_modele(statut, nature, admis):
    assert (MATRICE[statut][nature] == "ACCEPTEE") is admis


def test_l_obligation_originale_est_intacte():
    f = Q.f06()
    assert f["obligation_courante_inchangee"].endswith("proof open") and {o["id"] for o in f["obligations_preparees"]} == {"F-06-M", "F-06-I"}
    assert next(o for o in f["obligations_preparees"] if o["id"] == "F-06-I")["statut_propose"] in ("OUVERTE", "TESTEE_NON_PROUVEE")      # jamais « prouvée »
