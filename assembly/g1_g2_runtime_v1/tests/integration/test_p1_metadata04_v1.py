"""P1-METADATA-04 : fermeture des lots, correctifs candidats, profondeur des trois chaînes, matrice et décisions."""
import copy
import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for p in (str(ROOT / "scripts"), str(ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)
import obsidia_p1_candidate_trials_v1 as T  # noqa: E402
import obsidia_p1_capacity_planning_v1 as K  # noqa: E402
import obsidia_p1_control_relations_v1 as R  # noqa: E402
import obsidia_p1_decision_options_v1 as X  # noqa: E402
import obsidia_p1_functional_matrix_v1 as M  # noqa: E402
import obsidia_p1_llvm_text_projection_v1 as L  # noqa: E402
import obsidia_p1_lots_closure_v1 as C  # noqa: E402
import obsidia_p1_functional01_evolution_v1 as V  # noqa: E402
import obsidia_p1_metadata04_state_v1 as E  # noqa: E402
import obsidia_p1_native_assembly_v1 as A  # noqa: E402
import obsidia_p1_optimization_depth_v1 as O  # noqa: E402
import obsidia_p1_organization_campaign_v1 as G  # noqa: E402
import obsidia_p1_reunification_v1 as U  # noqa: E402


@pytest.fixture(scope="module")
def etat():
    return E.construire()


def test_les_syntheses_se_recalculent_a_l_identique(etat):
    """Le dossier reste daté ; seules diffèrent les valeurs inscrites au registre avec la décision du Fondateur qui les explique."""
    assert V.relever(E.DOSSIER, etat) == V.registre("METADATA_04")


def test_chaque_lot_a_un_sort_et_aucun_n_est_autorise(etat):
    d = etat["FERMETURE_DES_LOTS.json"]
    assert d["examines"] == 109 == d["fermes"] + d["ouverts"] and d["autorises"] == 0
    assert all(x["motif"] and x["sort"] not in ("CAUSE_INCONNUE", "NON_CLASSE") for x in d["lots"])
    assert {x["sort"] for x in d["lots"] if x["fermeture"] == "OUVERT"} <= {"DECISION_DU_FONDATEUR", "ENVIRONNEMENT"}


def test_un_echec_sans_cause_relue_garde_le_lot_ouvert():
    x = {"disposition": "ANCIENNE_SUITE_REJOUEE_CONTRE_P1", "module": "m", "motif": "", "comparaison": {"source_normalisee_sha256": "0"}, "rejeu": {"echecs": ["FAILED t.py::test_inconnu - x"]}}
    assert C._sort(x, {}, {}, {})[:2] == ("OUVERT", "CAUSE_INCONNUE")
    x["rejeu"]["echecs"] = ["FAILED t.py::test_platform_catalogue_separates_windows_wsl_and_unavailable_targets - x"]
    assert C._sort(x, {}, {}, {})[:2] == ("OUVERT", "ENVIRONNEMENT")
    assert C._sort(x, {}, {}, {"0": {"test_platform_catalogue_separates_windows_wsl_and_unavailable_targets": False}})[0] == "OUVERT"      # une reprise ratée ne ferme rien


def test_aucun_essai_actuel_ne_depend_d_une_ancienne_version():
    assert not [v for v in E.lire("DIFFERENTIEL.json")["versions"] if v["verts_seulement_avec_l_ancienne"]]


def test_la_projection_llvm_est_le_corps_historique():
    assert L.identique_a_la_source() and L.projeter(R.EXEMPLE)["verifie_par_llvm"] is False


def test_succession_atteignabilite_et_chemin_restent_distincts():
    r = R.etude()
    assert r["conforme"], r["controles"]
    with pytest.raises(ValueError, match="CIBLE_DE_BRANCHEMENT_INCONNUE"):
        R.graphe(L.projeter("define void @f() {\n  br label %5\n}\n"), "f")


@pytest.mark.parametrize("essai", ["finalite", "rejeu", "grammaire", "analyseur"])
def test_les_correctifs_sont_integres_et_l_ancienne_version_reste_retrouvable(essai):
    """Avant le 28/12 : « applicables, non appliqués ». Depuis : intégrés, et retirer le correctif redonne l'empreinte d'avant à l'octet près."""
    x = T.ESSAIS[essai]
    source = (x.get("paquet", T.RUNTIME) / x["module"]).read_bytes().decode("utf-8")
    d = {f.split("/")[-1]: e for y in V.decisions().values() for f, e in y["fichiers"].items()}[Path(x["module"]).name]
    ancienne = T.corriger(source, x["correctif"], retirer=True)
    assert (hashlib.sha256(ancienne.encode()).hexdigest(), hashlib.sha256(source.encode()).hexdigest()) == (d["avant"], d["apres"])
    assert T.corriger(ancienne, x["correctif"]) == source
    with pytest.raises(ValueError, match="CORRECTIF_INAPPLICABLE"):
        T.corriger(source, x["correctif"])                                 # jamais appliqué deux fois


@pytest.mark.parametrize("dossier", ["EPREUVE_FINALITE_NEGATIVE", "EPREUVE_REJEU_R8_R12", "EPREUVE_F06", "EPREUVE_ANALYSEUR_CODEX2"])
def test_l_actuel_echoue_et_le_candidat_reussit(dossier):
    r = E.lire(dossier + "/RESULTAT.json")
    assert r["versions"]["actuel"]["echecs"] > 0 and r["candidat_conforme"] and not r["regressions_du_candidat"] and not r["suites_natives"]["changements"]
    assert not r["applique_au_canonique"] and not r["execution_authorized"]


def test_epreuve_analyseur_rejouee():
    r = T.eprouver("analyseur")
    assert r["candidat_conforme"] and sum(k.startswith("test_reconstruction_exacte") for k in r["corriges_par_le_candidat"]) == 3


def test_f06_distingue_modele_et_programme(etat):
    f = etat["F06.json"]
    assert E.lire("F06.json")["implementation"]["statuts_en_ecart"] == ["AVAILABLE_NOT_INVOKED", "EVENT_DECLARED"]      # constat du 27/12, conservé
    assert f["implementation"]["statuts_en_ecart"] == [] and f["obligation_originale"] == "INCHANGEE" and not f["candidat"]["applique"]


def test_campagne_enregistree():
    c = E.lire("CAMPAGNE_GOUVERNER.json")
    assert c["periodes_conformes"] == 5 and c["alterations_arretees"] == len(c["alterations"]) == 15 and c["autorisations"] == 0


def test_deux_alterations_sont_rejouees_et_arretees(tmp_path):
    orgs, precs, prec = G.organisations(), {}, None
    for t in G.T:
        precs[t] = prec
        prec = G.D.periode_suivante(orgs[t], G.T[t], prec, G.contexte_de(t, prec))
    porte = U.porte_noyau()
    for nom in ("histoire-reecrite", "preuve-perdue"):
        t = G.ALTERATIONS[nom][0]
        r = G._alterer((nom, orgs, precs, {t: G._vues(orgs[t], G.T[t], tmp_path)}, porte))
        assert r["arret"] and not r["autorisee"], r


def test_la_capacite_est_une_proposition_nouvelle_sans_allocation():
    o, at = G.organisations()["T3"], G.T["T3"]
    p = K.planifier(o, G.BESOINS, at)
    assert K.ORIGINE == "ACQUISITION_NOUVELLE_METADATA_04" and not p["refus"] and "AUTORISEE" != p["etat"] != "APPLIQUEE"


def test_organisation_des_taches():
    o, at = G.organisations()["T3"], G.T["T3"]
    q = copy.deepcopy(o)
    q["mission_extension"]["dependencies"].append({"dependency_ref": "d:r", "mission_ref": "mission:relecture", "from_task_ref": "task:verifier", "to_task_ref": "task:reception", "kind": "SEQUENTIAL"})
    r = O.organiser(q, G.BESOINS, at)
    assert r["etat"] == "ADMISSIBLE_A_LA_RELECTURE" and r["dependances"]["apres"] == r["dependances"]["avant"] - 1 and not r["allocation_effectuee"]
    assert any(x.startswith("ORDRE_PERDU") for x in O.organiser(q, G.BESOINS, at, proposition=[("task:verifier", "task:reception")])["refus"])


def test_propositions_enregistrees():
    r = E.lire("PROPOSITIONS_OPTIMISER.json")
    assert r["classement"] is None and "sans-controle" in r["refusees"] and "GARANTIE_RETIREE:LISTE_REQUISE" in r["propositions"]["sans-controle"]["refus"]
    assert "tri" in r["refusees"] and r["propositions"]["tri"]["preservation"]["doublons"] == "CONTRE_EXEMPLE"              # plus rapide, mais l'ordre change
    assert r["origine"]["croissance"] > 1.8 > 1.2 > r["propositions"]["ensemble"]["mesures"]["croissance"]       # quadratique contre linéaire
    assert r["propositions"]["compacte"]["mesures"]["croissance"] > 1.8                                             # moins de code n'est pas plus de vitesse


@pytest.mark.parametrize("nom", list(A.COMPOSITIONS))
def test_les_compositions_sont_faites_de_fragments_natifs_inchanges(nom):
    b, a = A.besoin(nom)
    assert not A.verifier(b["source"], a["provenance"]) and a["lignes_natives"] > a["lignes_de_liaison"] and len(a["origines"]) >= 2
    p = a["provenance"][-1]["nom"]
    faux = b["source"].replace(f"def {p}(", f"def {p}_autre(").replace(f"class {p}", f"class {p}_autre")
    assert "FRAGMENT_MODIFIE:" + p in A.verifier(faux, a["provenance"])


def test_une_liaison_ne_peut_pas_redefinir_une_fonction_native():
    c = A.COMPOSITIONS["journal-sans-secret"]
    with pytest.raises(A.AssemblyError, match="LA_LIAISON_REDEFINIT"):
        A.assembler(c["pieces"], "def _redact_structure(v):\n    return v\n")


def test_compositions_enregistrees():
    d = E.lire("COMPOSITIONS_CONSTRUIRE.json")
    assert {c["nom"] for c in d["compositions"]} == set(A.COMPOSITIONS)
    for c in d["compositions"]:
        assert c["statut"] == "CHAINE_EXECUTEE_EN_LABORATOIRE" and c["bac_a_sable"] == "ALL_PASS" and not c["fidelite"] and not c["autorisee"]
        assert c["candidat_sha256"] == A.besoin(c["nom"])[1]["source_sha256"]


def test_un_grand_module_est_traduit_par_parties_sans_rien_omettre():
    vus = []
    source = "\n\n".join(f"def f{i}():\n    return {i}" for i in range(5))
    U.par_unites(source, lambda x: vus.append(x) or x, lambda x: x.count("def ") > 2)
    assert [x.count("def ") for x in vus] == [5, 2, 3, 1, 2]
    assert U.traduire_structure("def f(:")["status"] == "HOLD"


def test_l_analyseur_relit_une_lambda_en_argument_et_refuse_toujours_l_invalide():
    """Refusé (RECONSTRUCTION_REFUSEE) jusqu'à la décision 7 ; le rejet d'un code invalide, lui, n'a pas changé."""
    a, b = (U.analyser_code(s, source_ref="x") for s in ("f(lambda d: d)", "f(lambda d: e)"))
    assert a["source_sha256"] != b["source_sha256"]
    with pytest.raises((U.ReunificationError, SyntaxError, ValueError)):
        U.analyser_code("f(lambda d: )", source_ref="x")


def test_attestation_et_obsidure():
    a = X.eprouver_attestation()
    assert a["reussis"] == a["nombre"] == 13 and not a["production_authority"]
    o = X.obsidure()
    assert not o["garanties_perdues_en_gardant"] and "refuse_un_hote_distant" in o["garanties_perdues_en_restaurant"]


def test_la_matrice_ne_declare_rien_d_integral(etat):
    m = etat["MATRICE_15_27.json"]
    assert not m["defauts"] and len(m["fonctions"]) == 15 and len(m["capacites"]) == 27 and set(M.PREUVES) == {x["id"] for x in m["fonctions"] + m["capacites"]}
    assert not any(x["qualification_fonctionnelle"]["integrale"] for x in m["fonctions"] + m["capacites"]) and m["autorisees"] == 0


def test_les_decisions_ne_sont_pas_prises(etat):
    d = etat["OPTIONS_DE_DECISION.json"]
    assert d["applique"] is False and d["empreintes_modifiees"] == 0 and len(d["correctifs_candidats"]) == 4 and [x["id"] for x in d["portabilite"]] == ["OBSIDURE", "ATTESTATION", "GOBJECT"]


def test_cli(tmp_path, capsys):
    import obsidia_p1_functions_cli_v1 as F
    run = lambda *a: F.main(["--base", str(tmp_path), "reunification", *a])  # noqa: E731
    assert run("decisions") == run("fermeture", "--ouverts") == run("matrice") == run("composer") == 0
    assert run("controle", "--garde", "verifier", "--effet", "effet") == 0
    f = tmp_path / "x.ll"
    f.write_text(R.EXEMPLE.replace("%ok = call i1 @verifier(i32 %m)", "%ok = icmp eq i32 %m, 0"), encoding="utf-8")
    assert run("controle", str(f), "--garde", "verifier", "--effet", "effet") == 2 and run("composer", "inconnu") == 2
    capsys.readouterr()
