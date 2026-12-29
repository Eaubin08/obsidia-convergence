"""P1-OPERATIONAL-01 (O02 à O04) : accueil, diagnostic, paliers. Chaque donnée déclarée doit changer quelque chose, chaque limite doit arrêter quelque chose."""
from __future__ import annotations

import copy

import pytest

import obsidia_p1_operation_v1 as X
import obsidia_p1_operational01_data_v1 as DA
import obsidia_p1_operational01_runs_v1 as R
import obsidia_p1_service_lab_v1 as L
import obsidia_p1_workflow_functions_v1 as WF
from obsidia_p1_client_service_v1 import Service
from obsidia_p1_service_store_v1 import Refus

ORG = DA.CAS["COMMERCE"]["org"]


@pytest.fixture
def s(tmp_path):
    s = Service(tmp_path / "s", horloge=L.Horloge())
    R.accueil(s, "COMMERCE")
    return s


@pytest.mark.parametrize("cas", list(DA.CAS))
def test_trois_organisations_recevables_et_natives(cas):
    d = DA.declaration(cas)
    v = X.verifier(d)
    assert v["recevable"] and v["signalements"] == ["responsabilité sans titulaire : responsibility:donnees"]
    o = X.compiler(d)
    assert {o[k]["organization_id"] for k in ("company_model_snapshot", "actor_assignment_extension", "organization_lifecycle_extension", "mission_extension")} == {d["organisation"]} and len(o["mission_extension"]["missions"]) == 7


def _m(chemin, v):
    d = copy.deepcopy(DA.declaration("COMMERCE"))
    x = d
    for k in chemin[:-1]:
        x = x[k]
    if v is KeyError:
        del x[chemin[-1]]
    else:
        x[chemin[-1]] = v
    return d


@pytest.mark.parametrize("chemin,v,code", [
    (["retrait"], KeyError, "SECTION_ABSENTE:retrait"), (["prix"], 3, "CHAMP_INCONNU:prix"), (["unites"], [], "SECTION_VIDE:unites"), (["affectations", 0, "acteur"], "actor:x", "REFERENCE_INCONNUE:affectation"), (["affectations", 0, "jusqu_a"], None, "AFFECTATION_SANS_FONCTION_OU_SANS_FIN"),
    (["affectations", 0, "mandats"], [{"mandat": "mandat:a:b"}], "MANDAT_SANS_FIN"), (["delegations", 0, "a"], "actor:ada", "DELEGATION_SANS_FIN_OU_A_SOI_MEME"), (["objectifs", 0, "verificateur"], "actor:ada", "RESPONSABLE_VERIFICATEUR"), (["objectifs", 0, "taches"], [], "OBJECTIF_SANS_TACHE"),
    (["donnees_confiees", 0, "personnelles"], True, "DONNEES_PERSONNELLES"), (["donnees_confiees", 0, "retrait"], None, "DONNEE_SANS_FINALITE"), (["interdictions", 0, "fonction"], "inventee", "FONCTION_INCONNUE"), (["acteurs", 2, "droits"], ["LIRE"], "AUCUNE_PERSONNE_NE_PEUT:APPROUVER"), (["acteurs", 1, "ref"], "actor:ada", "REFERENCE_EN_DOUBLE")])
def test_declaration_refusee_avec_son_motif(tmp_path, chemin, v, code):
    d = _m(chemin, v)
    r = X.verifier(d)
    assert not r["recevable"] and any(x.startswith(code) for x in r["erreurs"]), r
    s = Service(tmp_path / "s")
    with pytest.raises(Refus, match="ACCUEIL_REFUSE"):
        X.accueillir(s, d)
    assert s.magasin.organisations("client") == []                            # rien d'écrit


def test_accueil_repris_apres_interruption_et_jamais_ecrase(tmp_path, monkeypatch):
    s, d = Service(tmp_path / "s"), DA.declaration("COMMERCE")
    monkeypatch.setattr(s, "appeler", lambda *a, **k: (_ for _ in ()).throw(KeyboardInterrupt()))
    with pytest.raises(KeyboardInterrupt):
        X.accueillir(s, d)
    monkeypatch.undo()
    assert X.accueillir(s, d)["etat"] == "ACCUEILLIE" == X.accueillir(s, d)["etat"]
    d["contraintes"] = []
    with pytest.raises(Refus, match="ORGANISATION_DEJA_ACCUEILLIE"):
        X.accueillir(s, d)


def test_identite_declaree_authentifiee_et_autorite_ne_se_confondent_pas(s):
    a = R.client(s, ORG)
    L.Laboratoire(s).session(ORG, "actor:mia", principal=X.principal(ORG, "actor:mia"))
    i = a("ada", "accueil.identites")["identites"]
    assert (i["actor:mia"]["authentifiee"], i["actor:mia"]["autorite_reconnue_dans_le_service"]["mandats"]) == ("CLE_DE_LABORATOIRE", [])
    assert (i["actor:lin"]["authentifiee"], i["actor:lin"]["autorite_reconnue_dans_le_service"]["mandats"]) == ("NON", ["mandat:e02:reservation_stock"])
    assert {x["identite_civile"] for x in i.values()} == {"NON_ETABLIE"} and {x["autorite_souveraine"] for x in i.values()} == {"AUCUNE"}


def _creer(a, n, w):
    return a("ada", "mission.creer", mission_ref=DA.MISSIONS[n], workflow=w)


def test_palier_interdiction_contrainte_et_autorisation_arretent_une_etape(s):
    a = R.client(s, ORG)
    un = lambda f, **x: {"etapes": [{"id": "e", "fonction": f, **x}]}  # noqa: E731
    for w, raison in ((un("optimisation.etape"), "PALIER_INSUFFISANT:optimisation.etape:PROPOSER"), (un("connecteur.appeler", entree={"connecteur": "labo-http", "operation": "x"}), "INTERDIT_PAR_L_ORGANISATION:connecteur.appeler"),
                      (un("besoin.traduire", ressources={"tool:poste": {"quantite": 2, "unite": "poste"}}), "CONTRAINTE_DEPASSEE:contrainte:un-poste-libre")):
        with pytest.raises(Refus) as x:
            _creer(a, "observer", w)
        assert raison in x.value.detail
    a("ada", "accueil.reviser", motif="liste blanche", autorisations=["organisation.examiner"], contraintes=[])
    with pytest.raises(Refus) as x:
        _creer(a, "observer", un("besoin.traduire", ressources={"tool:poste": {"quantite": 2, "unite": "poste"}}))
    assert x.value.detail == ["NON_AUTORISE_PAR_L_ORGANISATION:besoin.traduire"]


def test_palier_franchi_sur_preuve_humaine_recente_et_une_seule_fois(s):
    a = R.client(s, ORG)
    natif = a("ada", "organisation.lire")["organisation"]
    with pytest.raises(Refus, match="OBJET_INCONNU"):
        a("ada", "progression.passer", mission_ref=DA.MISSIONS["observer"])
    sans = {"etapes": [{"id": "e", "fonction": "besoin.traduire", "entree": {"valeur": 1}}]}
    R.mener(s, ORG, DA.MISSIONS["proposer"], sans)
    with pytest.raises(Refus) as x:
        a("ada", "progression.passer", mission_ref=DA.MISSIONS["proposer"])
    assert x.value.detail == ["AUCUNE_APPROBATION_HUMAINE"]
    R.mener(s, ORG, DA.MISSIONS["observer"], DA.workflow("COMMERCE", "observer", natif))
    s.horloge.avancer(minutes=1)
    a("ada", "accueil.reviser", motif="contrainte levée", contraintes=[])
    with pytest.raises(Refus) as x:
        a("ada", "progression.passer", mission_ref=DA.MISSIONS["observer"])
    assert x.value.detail == ["PREUVE_ANTERIEURE_AU_PALIER_OU_A_LA_DERNIERE_REVISION"]
    R.mener(s, ORG, DA.MISSIONS["diagnostiquer"], DA.workflow("COMMERCE", "observer", natif))
    assert a("ada", "progression.passer", mission_ref=DA.MISSIONS["diagnostiquer"])["palier"] == "DIAGNOSTIQUER"
    with pytest.raises(Refus) as x:                                           # la preuve d'un palier ne vaut pas pour le suivant
        a("ada", "progression.passer", mission_ref=DA.MISSIONS["diagnostiquer"])
    assert "AUCUNE_ETAPE_DU_PALIER:DIAGNOSTIQUER" in x.value.detail
    s.horloge.avancer(minutes=1)
    assert a("ada", "progression.revenir", palier="OBSERVER", motif="doute")["palier"] == "OBSERVER"
    with pytest.raises(Refus) as x:
        a("ada", "progression.passer", mission_ref=DA.MISSIONS["diagnostiquer"])
    assert "PREUVE_DEJA_UTILISEE" in x.value.detail


def test_suspension_arrete_et_une_autre_personne_rouvre(s):
    a = R.client(s, ORG)
    a("mia", "progression.suspendre", motif="doute")
    with pytest.raises(Refus) as x:
        _creer(a, "observer", {"etapes": [{"id": "e", "fonction": "besoin.traduire"}]})
    assert x.value.detail == ["EXPLOITATION_SUSPENDUE"]
    with pytest.raises(Refus, match="SEPARATION_DES_ROLES"):
        a("mia", "progression.rouvrir", motif="x")
    s.inscrire(ORG, "principal:o1-librairie:lin", "actor:lin", ["LIRE", "APPROUVER"])
    assert a("lin", "progression.rouvrir", motif="levé")["etat"] == "OUVERT"


def test_retrait_ferme_les_acces_et_nomme_la_limite(s):
    a = R.client(s, ORG)
    r = a("ada", "accueil.retirer", motif="fin")
    assert "immuable" in r["limite"] and r["a_restituer"]["donnees_confiees"][0]["ref"] == "donnee:exports"
    with pytest.raises(Refus, match="ACCES_REFUSE"):
        s.operateur(ORG, "actor:mia")
    with pytest.raises(Refus, match="ORGANISATION_RETIREE|ORGANISATION_DEJA"):
        X.accueillir(s, DA.declaration("COMMERCE"))


def _diag(cas="ADMINISTRATION", **x):
    e = {k: v for k, v in DA.etat_initial(cas).items() if k not in ("optimisations", "besoins_outils")} | x
    return WF.executer("diagnostic.initial", e, {"org": X.compiler(DA.declaration(cas)), "at": DA.A0})


def test_diagnostic_dit_ce_qu_il_voit_et_ce_qui_manque():
    r = _diag()["sortie"]
    codes = {x["code"] for x in r["risques"]}
    assert {"DEPENDENCY_CYCLE", "RESPONSIBILITY_UNASSIGNED", "RESPONSABILITE_SANS_SUPPLEANT"} <= codes and len(r["domaines"]) == 14
    assert r["domaines"]["organisationnel"]["etat"] == "PROCESSUS_DECLARES_SANS_MESURE" and r["domaines"]["energetique"]["etat"] == "NON_ETABLI" and len(r["insuffisances"]) == 14
    assert all(p["critere"]["mesure"] and p["preuves"] and p["limites"] and p["autorise"] is False for p in r["propositions"]) and r["classement"] is None


def test_diagnostic_change_avec_ses_donnees():
    ps = DA.etat_initial("INDUSTRIE")["processus"]
    assert "OUTIL_SATURE" in {x["code"] for x in _diag("INDUSTRIE")["sortie"]["risques"]}
    ps[0]["fois_par_semaine"] = 2
    assert "OUTIL_SATURE" not in {x["code"] for x in _diag("INDUSTRIE", processus=ps)["sortie"]["risques"]}
    ps[0]["etapes"][0]["acteur"] = "actor:parti"
    assert "TASK_BLOCKED" in {x["code"] for x in _diag("INDUSTRIE", processus=ps)["sortie"]["risques"]}


@pytest.mark.parametrize("x", [{"origine": "REELLE"}, {"processus": []}, {"inconnu": 1}])
def test_diagnostic_refuse_un_etat_illisible(x):
    assert not _diag(**x)["conforme"]


def test_organisation_hors_accueil_inchangee(tmp_path):
    s = Service(tmp_path / "s", horloge=L.Horloge())
    L.etablir(s, "org:alpha")
    a = s.appeler(s.operateur("org:alpha", "actor:ada"), "mission.creer", {"mission_ref": "mission:relecture", "workflow": L.workflow_simple()})
    assert a["statut"] == "OK" and X.droits(s.espace("org:alpha", "x"), {"fonction": "effet.demander"}) == []


def test_toute_fonction_a_un_palier():
    assert set(WF.FONCTIONS) == set(X.NIVEAU)


def test_aucune_operation_ni_fonction_anterieure_retiree():
    """Le contrat figé ne garde qu'un nombre : ici, les noms de FUNCTIONAL-03 sont comparés un à un, droits et champs compris."""
    import subprocess
    from pathlib import Path

    import obsidia_p1_client_service_v1 as S
    rt = Path(__file__).resolve().parents[2]
    p = subprocess.run(["git", "--no-optional-locks", "show", "549f340:./obsidia_p1_client_service_v1.py"], cwd=rt, capture_output=True)
    if p.returncode:
        pytest.skip("commit FUNCTIONAL-03 absent de cette copie")
    import re
    t = p.stdout.decode("utf-8")
    bloc = t[t.index("OPERATIONS = {"):]
    noms = re.findall(r'^    "([a-z_.]+)": \((?:Service\.)?\w+, "([A-Z]+)"', bloc, re.M)
    assert len(noms) >= 26 and all(S.OPERATIONS[n][1] == d for n, d in noms)
    assert len(S.OPERATIONS) == 41 + len(X.OPERATIONS)
