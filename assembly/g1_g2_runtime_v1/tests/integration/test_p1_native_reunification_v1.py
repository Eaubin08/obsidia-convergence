"""P1-METADATA-03 : organes natifs dans les chaînes, influence démontrée, mesures, lots, programmes retrouvés. Aucune autorité fabriquée."""
import hashlib
import json
import os
import shutil
import sys
import zipfile
from pathlib import Path

import pytest

RUNTIME = Path(__file__).resolve().parents[2]
for p in (str(RUNTIME), str(RUNTIME / "scripts")):
    if p not in sys.path:
        sys.path.insert(0, p)

import obsidia_p1_chain_organs_v1 as B  # noqa: E402
import obsidia_p1_functions_cli_v1 as F  # noqa: E402
import obsidia_p1_lots_depth_v1 as D  # noqa: E402
import obsidia_p1_functional01_evolution_v1 as V  # noqa: E402
import obsidia_p1_native_reunification_state_v1 as E  # noqa: E402
import obsidia_p1_organ_trials_v1 as T  # noqa: E402
import obsidia_p1_s35_programs_v1 as P  # noqa: E402
import obsidia_p1_structural_obligations_v1 as Q  # noqa: E402

wsl = pytest.mark.skipif(shutil.which("wsl.exe") is None and os.name == "nt", reason="WSL absent")
SANS_WSL = [n for n, v in T.EPREUVES.items() if v[0] == "GOUVERNER"]


def _run(base, *argv):
    return F.main(["--base", str(base), *argv])


# ── influence des organes ──
def test_every_governance_organ_changes_the_result_when_its_input_is_altered():
    r = T.eprouver(SANS_WSL)
    assert r["sans_influence"] == [] and r["influents"] == 20 and r["autorisations"] == 0
    assert all(x["sain"]["status"] == "CHAINE_EXECUTEE_EN_LABORATOIRE" for x in r["epreuves"])
    assert next(x for x in r["epreuves"] if x["epreuve"] == "G.sigma")["influence"] == "DOSSIER_DE_RELECTURE_MODIFIE"      # Sigma conseille, il n'arrête rien


@wsl
def test_construction_and_measure_organs_change_the_result():
    r = T.eprouver(["O.mesure", "C.traduction", "C.composition", "C.ressource", "C.pre", "C.binder", "C.journal"])
    assert r["sans_influence"] == [] and r["autorisations"] == 0


def test_an_exception_is_not_counted_as_an_influence(monkeypatch):
    def casse(*a, **k):
        raise RuntimeError("panne")
    monkeypatch.setattr(T.U, "chaine_gouverner", casse)
    x = T._epreuve(("G.workflow", {"org": {}, "vues": {}, "porte": {}}))
    assert x["influence"] == "AUCUNE" and x["sain"]["status"] == "EXCEPTION"


# ── mesure ──
@wsl
def test_measure_tells_a_gain_from_a_loss_and_never_from_size():
    import obsidia_p1_engineering_projects_v1 as EP
    gain = B.mesurer(T.LENT, T.VITE, T.CAS, EP.run_sandbox_tests)["mesures"]
    perte = B.mesurer(T.VITE, T.LENT, T.CAS, EP.run_sandbox_tests)["mesures"]
    for k in ("duree", "instructions_executees"):
        assert (gain[k]["verdict"], perte[k]["verdict"]) == ("AMELIORATION_MESUREE", "REGRESSION_MESUREE")
    assert gain["instructions_executees"]["avant"] == perte["instructions_executees"]["apres"] > 0      # compte déterministe


# ── comparaison des lots ──
@pytest.mark.parametrize("apres, verdict", [
    ("def f(a):\n    # note\n    return a + 1\n", "EQUIVALENT_SYNTAXIQUE"),
    ("def f(a):\n    return a + 1\n\ndef g():\n    return 0\n", "INCLUS_A_L_IDENTIQUE"),
    ("def f(a):\n    return 1 + a\n", "CORPS_MODIFIES_CONTRAT_CONSERVE"),
    ("def f():\n    return 1\n", "DIVERGENCE_A_QUALIFIER"),
    ("def g(a):\n    return a + 1\n", "DIVERGENCE_A_QUALIFIER")])
def test_same_names_are_not_equivalence(apres, verdict):
    assert D.comparer(b"def f(a):\n    return a + 1\n", apres.encode())["verdict"] == verdict


def test_state_is_reproducible_and_claims_no_authorization():
    d = E.construire(E.S._lire(E.DOSSIER / "REJEU_ANCIENNES_SUITES.json")["suites"], E.S._lire(E.DOSSIER / "REJEU_PROGRAMMES_S35.json")["harnais"])
    assert V.relever(E.DOSSIER, d) == V.registre("METADATA_03")             # seules diffèrent les valeurs expliquées par une décision du Fondateur
    lots, cov = d["ETAT_LOTS.json"], d["COUVERTURE_15_27_105.json"]
    assert len(lots["lots"]) == 172 and lots["autorisees"] == 0 and not any(x["etat"] == "AUTORISEE" for x in lots["lots"])
    assert lots["variantes_strictement_equivalentes"] == 0 and lots["symboles"]["revenus"] == 158 and lots["symboles"]["nombre"] == 194
    assert cov["non_exercees"] == ["C27"] and cov["dispositions_constitutionnelles"]["nombre"] == 105
    assert d["PORTABILITE_PROVENANCE.json"]["statut_du_controle"] == "HOLD" and d["PORTABILITE_PROVENANCE.json"]["elements"][0]["version_attendue_retrouvee"]["conforme_au_manifeste"]


def test_the_inactive_negative_finality_is_reported_not_hidden():
    """Le dossier garde le constat daté (inatteignable) ; depuis la décision 1, le programme atteint la finalité négative."""
    f = "    r = roll()\n    _finalize_c2_k1_negative(r)\n    return r\n"
    assert E.finalite_negative_c2("def a():\n" + f)["atteignable"] and not E.finalite_negative_c2("def a():\n    return roll()\n" + f)["atteignable"]
    assert E.S._lire(E.DOSSIER / "ETAT_LOTS.json")["finalite_negative_c2"]["atteignable"] is False
    assert E.finalite_negative_c2((E.S.RUNTIME / "scripts/obsidia_governed_apply_v0.py").read_text(encoding="utf-8"))["atteignable"] is True


# ── questions structurelles ──
def test_f06_is_split_and_the_implementation_gaps_are_shown():
    f = Q.f06()
    assert [x["id"] for x in f["obligations_preparees"]] == ["F-06-M", "F-06-I"]
    avant = E.S._lire(E.DOSSIER / "OBLIGATIONS_STRUCTURELLES.json")["elements"][0]["obligations_preparees"][1]
    assert len(avant["controle"]["ecarts"]) == 2 and avant["statut_propose"] == "OUVERTE"                  # constat daté
    i = f["obligations_preparees"][1]
    assert i["controle"]["ecarts"] == [] and i["statut_propose"] == "TESTEE_NON_PROUVEE" and "aucune preuve ne relie" in i["non_couvert"]      # testé n'est pas démontré


def test_successor_and_reachability_keep_separate_contracts():
    c = Q.controle()
    assert c["conforme"] and [x["transitive"] for x in c["contrats"]] == [False, True]


# ── programmes S35 ──
def test_recovered_programs_are_named_by_their_own_digest():
    fs = list(P.DOSSIER.glob("*__*.py"))
    assert len(fs) == 34 and all(hashlib.sha256(f.read_bytes()).hexdigest().startswith(f.name.split("__")[0]) for f in fs)


def test_archive_extraction_refuses_an_escape_and_a_missing_package(tmp_path):
    z = tmp_path / "x.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("../hors.py", "x")
    with pytest.raises(P.ArchiveError, match="CHEMIN_HORS_DU_DOSSIER"):
        P.extraire(z.read_bytes(), tmp_path / "d")
    with pytest.raises(P.ArchiveError, match="PAQUETS_ABSENTS"):
        P.paquets(z)
    assert not (tmp_path / "hors.py").exists()


# ── CLI : continuité entre deux passages ──
def test_cli_resumes_from_a_sealed_checkpoint_and_refuses_a_changed_one(tmp_path):
    a, b = tmp_path / "1.json", tmp_path / "2.json"
    g = ("reunification", "gouverner", "--contexte")
    assert _run(tmp_path, *g, "--sortie", str(a)) == 0
    assert _run(tmp_path, *g, "--reprise", str(a)) == 0
    d = json.loads(a.read_text(encoding="utf-8"))
    d["candidate"]["dossier_de_relecture"]["points_de_reprise"] = []
    b.write_text(json.dumps(d), encoding="utf-8")
    assert _run(tmp_path, *g, "--reprise", str(b)) == 2
    assert _run(tmp_path, "reunification", "gouverner", "--reprise", str(a)) == 2      # --contexte requis


def test_cli_questions_and_unknown_trial(tmp_path, capsys):
    assert _run(tmp_path, "reunification", "questions") == 0 and _run(tmp_path, "reunification", "organes", "X.inconnu") == 2
    assert "Aucune loi canonique" in capsys.readouterr().out
