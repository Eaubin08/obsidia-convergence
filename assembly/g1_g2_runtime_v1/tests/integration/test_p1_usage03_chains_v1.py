"""P1-USAGE-03 : Parcours complets A-G (Gouvernance, Optimisation, Construction, Composition, Continuité, Apprentissage, Refus)."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import obsidia_p1_unified_chains_v1 as UC  # noqa: E402
from test_p1_functional01_service_v1 import A, L, M, S  # noqa: E402

SUBSTANTIAL_CODE = """def verifier_equilibre_ressources(capacite_h, demandes):
    total = 0.0
    non_couvertes = []
    for d in demandes:
        besoin = float(d.get("heures", 0.0))
        if besoin <= 0.0 or total + besoin > capacite_h:
            non_couvertes.append(d.get("id"))
        else:
            total += besoin
    return {"charge_totale": round(total, 2), "non_couvertes": non_couvertes, "admissible": len(non_couvertes) == 0}
"""


def _org_et_besoins():
    org = {
        "mission_extension": {
            "missions": [{"mission_ref": "m1", "deadline_utc": "2026-12-30T12:00:00Z"}],
            "tasks": [{"task_ref": "t1", "mission_ref": "m1", "resource_refs": ["r1"]}],
            "dependencies": [],
            "resource_observations": [
                {
                    "resource_ref": "r1",
                    "valid_from_utc": "2026-12-30T09:00:00Z",
                    "valid_to_utc": "2026-12-30T12:00:00Z",
                    "capacity_value": 2.0,
                    "capacity_unit": "h",
                    "evidence_refs": ["obs:1"],
                }
            ],
        },
    }
    besoins = {"t1": {"duree_h": 1.0, "origine": "MESUREE", "ressources": {"r1": {"quantite": 1.0, "unite": "h"}}}}
    return org, besoins, "2026-12-30T09:00:00Z"


def test_parcours_a_gouvernance():
    org, besoins, at = _org_et_besoins()
    res = UC.executer_chaine_gouvernance(
        {"intent": "observer_chantiers", "actor": "fondateur", "target": "org:obsidia", "scope": "READ_AND_PROPOSE"},
        org,
        besoins,
        at,
    )
    assert res["parcours"] == "A_GOUVERNANCE"
    assert len(res["traces"]) == 4
    assert res["execution_authorized"] is False
    assert res["decision_authority"] == "KX108_ONLY"


def test_parcours_b_optimisation():
    modele = {
        "scope": "READ_AND_PROPOSE",
        "entities": [
            {"id": "e1", "kind": "task", "status": "BLOCKED", "source_refs": ["audit.json"]},
            {"id": "e2", "kind": "task", "status": "READY", "source_refs": ["audit.json"]},
        ],
        "relations": [{"source": "e1", "target": "e2", "kind": "depends_on", "source_ref": "audit.json"}],
        "facts": [{"subject": "e1", "epistemic_state": "OBSERVED", "sources": ["audit.json"]}],
    }
    contraintes = {
        "dom1": [{"id": "delai_max", "value": 10, "unit": "h", "scope": "lot", "satisfied": True}],
        "dom2": [{"id": "delai_max", "value": 10, "unit": "h", "scope": "lot", "satisfied": True}],
    }
    mesure = {
        "baseline": {"etapes": 5, "couverture": 1},
        "projected": {"etapes": 3, "couverture": 1},
        "measured": {"etapes": 3, "couverture": 1},
        "required_preserve": ["couverture"],
    }
    res = UC.executer_chaine_optimisation(modele, contraintes, mesure)
    assert res["analyse_status"] == "ANALYZED"
    assert any(f["kind"] == "TASK_BLOCKED" for f in res["findings"])
    assert res["execution_authorized"] is False


def test_parcours_c_construction_substantielle():
    cas = [
        {"nom": "nominal", "expression": "verifier_equilibre_ressources(5.0, [{'id':'a','heures':2.0},{'id':'b','heures':2.5}])", "attendu": {"charge_totale": 4.5, "non_couvertes": [], "admissible": True}},
        {"nom": "depassement", "expression": "verifier_equilibre_ressources(3.0, [{'id':'a','heures':2.0},{'id':'b','heures':2.0}])", "attendu": {"charge_totale": 2.0, "non_couvertes": ["b"], "admissible": False}},
    ]
    res = UC.executer_chaine_construction({"intent": "verifier_ressources", "scope": "READ_AND_PROPOSE"}, SUBSTANTIAL_CODE, cas)
    assert res["obsidure_status"] == "ALL_PASS"
    assert res["observation_separee_uniquement"] is True
    assert res["execution_authorized"] is False


def test_parcours_d_composition_trois_finalites(tmp_path):
    # 1. Optimisation produit un constat de tâche bloquée
    opt = UC.executer_chaine_optimisation(
        {"scope": "READ_AND_PROPOSE", "entities": [{"id": "t_blk", "kind": "task", "status": "BLOCKED", "source_refs": ["s1"]}], "relations": [], "facts": []},
        {"d1": [{"id": "c1", "value": 3.0, "unit": "h", "satisfied": True}]},
        {"baseline": {"x": 2, "p": 1}, "projected": {"x": 1, "p": 1}, "measured": {"x": 1, "p": 1}, "required_preserve": ["p"]},
    )
    nb_blk = sum(1 for f in opt["findings"] if f["kind"] == "TASK_BLOCKED")
    # 2. Construction vérifie un candidat utilisant le constat d'optimisation
    c_res = UC.executer_chaine_construction(
        {"intent": "resoudre_blocage", "nb_bloques": nb_blk},
        SUBSTANTIAL_CODE,
        [{"nom": "avec_blocage", "expression": f"verifier_equilibre_ressources(2.0, [{{'id':'blk','heures':{float(nb_blk)}}}])", "attendu": {"charge_totale": float(nb_blk), "non_couvertes": [], "admissible": True}}],
    )
    # 3. Gouvernance enregistre la mission et la proposition dans Service
    svc = S.Service(tmp_path / "svc")
    L.etablir(svc, A)
    lab = L.Laboratoire(svc)
    ada = svc.appelant(lab.session(A, "actor:ada"))
    cr = svc.appeler(ada, "mission.creer", {"mission_ref": M, "workflow": L.workflow_simple()})
    assert cr["resultat"]["etat"] == "OUVERTE" and c_res["obsidure_status"] == "ALL_PASS"
    svc.fermer()


def test_parcours_e_continuite_et_parcours_f_apprentissage(tmp_path):
    # Continuité E
    svc = S.Service(tmp_path / "svc_e")
    L.etablir(svc, A)
    lab = L.Laboratoire(svc)
    ada = svc.appelant(lab.session(A, "actor:ada"))
    svc.appeler(ada, "mission.creer", {"mission_ref": M, "workflow": L.workflow_simple()})
    av = svc.appeler(ada, "mission.avancer", {"mission_ref": M})
    assert av["resultat"]["etat"] == "EN_ATTENTE"
    svc.fermer()

    svc2 = S.Service(tmp_path / "svc_e", magasin=svc.magasin.chemin)
    lab.s = svc2
    ada2 = svc2.appelant(lab.session(A, "actor:ada"))
    assert svc2.appeler(ada2, "mission.lire", {"mission_ref": M})["resultat"]["etat"] == "EN_ATTENTE"
    svc2.fermer()

    # Apprentissage structurel F
    app_st = UC.ApprentissageStructurelPersistant(tmp_path / "apprentissage.json")
    t1 = UC.TraceAppels()
    pat = {"ops": ["LOAD", "CHECK"], "constraints": ["READ_AND_PROPOSE"]}
    a1 = app_st.acquerir_ou_reutiliser("besoin_1", pat, t1)
    a2 = app_st.acquerir_ou_reutiliser("besoin_2", pat, t1)
    assert a1["statut"] == "NOUVEL_ACQUIS_PERSISTE"
    assert a2["statut"] == "REUTILISE_DEPUIS_ACQUIS"
    assert a2["provenance_originale"] == "besoin_1"


def test_parcours_g_refus_et_abstention(tmp_path):
    # 1. Donnée indispensable absente -> HOLD
    r_obs = UC.DT.translate_domain_observation({"domain": "inconnu"})
    assert r_obs["status"] == "HOLD"

    # 2. Contraintes incompatibles -> contradictoire
    comp = UC.COMP.compose_constraints({"d1": [{"id": "m", "value": 1, "scope": "s"}], "d2": [{"id": "m", "value": 2, "scope": "s"}]})
    assert len(comp["contradictoire"]) == 1

    # 3. Ressource insuffisante -> BESOIN_SUPERIEUR_A_LA_CAPACITE
    org, _, at = _org_et_besoins()
    pl = UC.RES.placer(org, {"t1": {"duree_h": 1.0, "origine": "MESUREE", "ressources": {"r1": {"quantite": 5.0, "unite": "h"}}}}, at)
    assert any("BESOIN_SUPERIEUR_A_LA_CAPACITE" in r for r in pl["refus"])

    # 4. Autorisation absente -> Refus
    svc = S.Service(tmp_path / "svc_g")
    L.etablir(svc, A)
    lab = L.Laboratoire(svc)
    ada = svc.appelant(lab.session(A, "actor:ada"))
    svc.appeler(ada, "mission.creer", {"mission_ref": M, "workflow": L.workflow_simple()})
    dem = svc.appeler(ada, "mission.avancer", {"mission_ref": M})["resultat"]["demande_ref"]
    lin = svc.appelant(lab.session(A, "actor:lin"))
    liaison = svc.appeler(lin, "approbation.lire", {"demande_ref": dem})["resultat"]["liaison_sha256"]
    with pytest.raises(S.Refus) as exc:
        svc.appeler(ada, "approbation.decider", {"demande_ref": dem, "liaison_sha256": liaison, "choix": "APPROUVER", "motif": "test"})
    assert exc.value.code == "DROIT_ABSENT:APPROUVER"
    svc.fermer()
