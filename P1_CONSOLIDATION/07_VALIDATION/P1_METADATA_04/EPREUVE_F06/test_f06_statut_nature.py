"""F-06, obligation I : le programme refuse tout terme dont le statut contredit sa nature. Matrice exhaustive ; aucun terme licite n'est perdu."""
import pytest

import obsidia_ir_candidate_grammar_v1 as G
import obsidia_p1_structural_obligations_v1 as Q

MATRICE = Q.conformite_des_phases()["matrice"]


@pytest.mark.parametrize("statut", ["DECLARED_NOT_EXECUTED", "AVAILABLE_NOT_INVOKED", "EVENT_DECLARED"])
def test_une_invocation_non_realisee_est_refusee(statut):
    assert MATRICE[statut]["invocation"].startswith("REFUSEE")


@pytest.mark.parametrize("statut", [e.value for e in G.Epistemic if e.value not in ("DECLARED_NOT_EXECUTED", "AVAILABLE_NOT_INVOKED", "EVENT_DECLARED")])
def test_une_invocation_realisee_ou_inconnue_reste_acceptee(statut):
    assert MATRICE[statut]["invocation"] == "ACCEPTEE"


def test_une_declaration_n_est_acceptee_que_declaree():
    assert [k for k, v in MATRICE.items() if v["declaration"] == "ACCEPTEE"] == ["DECLARED_NOT_EXECUTED"]
