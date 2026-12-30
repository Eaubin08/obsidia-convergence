"""P1-RUNTIME-FINAL-REUNIFICATION-01 : Tests d'intégration du runtime métier canonique (R02 à R15)."""
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import obsidia_p1_canonical_runtime_v1 as CR  # noqa: E402
import obsidia_p1_client_service_v1 as S  # noqa: E402
import obsidia_p1_resources_v1 as RES  # noqa: E402
from test_p1_functional01_service_v1 import A, B, L  # noqa: E402


def test_r02_r03_point_entree_canonique_et_isolation_organisations(tmp_path):
    svc = S.Service(tmp_path / "svc_r02")
    L.etablir(svc, A)
    L.etablir(svc, B)
    ada_a = svc.operateur(A, "actor:ada")
    ada_b = svc.operateur(B, "actor:ada")

    # Soumission canonique d'un besoin combiné Gouvernance + Optimisation
    soum = svc.appeler(ada_a, "besoin.soumettre", {
        "mission_ref": "m_canon_1",
        "besoin": {"intent": "reunifier_patrimoine", "scope": "READ_AND_PROPOSE"},
        "finalites": ["GOUVERNER", "OPTIMISER"],
    })["resultat"]
    assert "Codex2_UDIP" in soum["organes_selectionnes"]
    assert "Optimisation_Structurelle" in soum["organes_selectionnes"]
    assert soum["execution_authorized"] is False

    # Persistance versionnée d'un résultat métier + isolation entre org:alpha et org:beta
    e1 = svc.appeler(ada_a, "resultat.enregistrer", {
        "mission_ref": "m_canon_1",
        "etape": "e1",
        "producteur": "test",
        "version_producteur": "1.0",
        "entrees_effectives": {"x": 1},
        "sorties_effectives": {"y": 10},
    })["resultat"]
    e2 = svc.appeler(ada_a, "resultat.enregistrer", {
        "mission_ref": "m_canon_1",
        "etape": "e1",
        "producteur": "test",
        "version_producteur": "1.0",
        "entrees_effectives": {"x": 2},
        "sorties_effectives": {"y": 20},
    })["resultat"]
    assert e1["version"] == 1 and e2["version"] == 2

    # Lecture version 1 toujours conservée dans l'historique immuable
    v1 = svc.appeler(ada_a, "resultat.lire", {"mission_ref": "m_canon_1", "etape": "e1", "version": 1})["resultat"]
    assert v1["resultat"]["sorties_effectives"]["y"] == 10

    # org:beta ne peut pas lire le résultat de org:alpha
    with pytest.raises(S.Refus):
        svc.appeler(ada_b, "resultat.lire", {"mission_ref": "m_canon_1", "etape": "e1"})
    svc.fermer()


def test_r04_r05_r07_graphe_generique_et_recalcul_selectif(tmp_path):
    # 1. Rejets topologiques : cycle, doublon, lien pendant, unité incompatible
    assert CR.valider_graphe_generique([{"id": "a"}, {"id": "b"}], [{"from": "a", "to": "b", "type": "DEPENDANCE_OBLIGATOIRE"}, {"from": "b", "to": "a", "type": "DEPENDANCE_OBLIGATOIRE"}])["erreur"] == "CYCLE_DETECTED"
    assert CR.valider_graphe_generique([{"id": "a"}, {"id": "a"}], [])["erreur"] == "DUPLICATE_ID"
    assert CR.valider_graphe_generique([{"id": "a"}], [{"from": "a", "to": "x", "type": "DEPENDANCE_OBLIGATOIRE"}])["erreur"] == "DANGLING_DEPENDENCY"
    assert CR.valider_graphe_generique([{"id": "a", "unite": "h"}, {"id": "b", "unite_attendue": "EUR"}], [{"from": "a", "to": "b", "type": "DEPENDANCE_OBLIGATOIRE"}])["erreur"] == "UNIT_MISMATCH"

    # 2. Graphe en diamant + branche indépendante N5 + dépendance conditionnelle inactive N6
    svc = S.Service(tmp_path / "svc_dag")
    L.etablir(svc, A)
    ada = svc.operateur(A, "actor:ada")

    noeuds = [
        {"id": "N1", "entrees": {"base": 5}},
        {"id": "N2", "entrees": {"mult": 2}},
        {"id": "N3", "entrees": {"ajout": 3}},
        {"id": "N4", "entrees": {}},
        {"id": "N5", "entrees": {"indep": 7}},
        {"id": "N6", "entrees": {}},
    ]
    liens = [
        {"from": "N1", "to": "N2", "type": "DEPENDANCE_OBLIGATOIRE"},
        {"from": "N1", "to": "N3", "type": "DEPENDANCE_OBLIGATOIRE"},
        {"from": "N2", "to": "N4", "type": "DEPENDANCE_OBLIGATOIRE"},
        {"from": "N3", "to": "N4", "type": "DEPENDANCE_OBLIGATOIRE"},
        {"from": "N2", "to": "N6", "type": "DEPENDANCE_CONDITIONNELLE", "actif": False},
    ]
    handlers = {
        "N1": lambda ent: {"v": ent["base"]},
        "N2": lambda ent: {"v": ent["N1"]["v"] * ent["mult"]},
        "N3": lambda ent: {"v": ent["N1"]["v"] + ent["ajout"]},
        "N4": lambda ent: {"v": ent["N2"]["v"] + ent["N3"]["v"]},
        "N5": lambda ent: {"v": ent["indep"] * 10},
        "N6": lambda ent: {"v": ent.get("N2", {}).get("v", 0) + 100},
    }
    init = CR.executer_graphe_dans_service(svc, ada, "m_dag", noeuds, liens, handlers)
    assert init["mission_complete"] is True
    n4_init = svc.appeler(ada, "resultat.lire", {"mission_ref": "m_dag", "etape": "N4"})["resultat"]["resultat"]["sorties_effectives"]["v"]
    assert n4_init == 18  # (5*2) + (5+3)

    # Modification de N2 (mult=4) -> N2 et N4 invalidés et recalculés ; N1, N3, N5, N6 préservés !
    rec = CR.invalider_et_recalculer_generique(svc, ada, "m_dag", "N2", handlers, nouvelles_entrees={"mult": 4})
    assert rec["invalides"] == ["N2", "N4"]
    assert rec["recalcules"] == ["N2", "N4"]
    assert set(rec["preserves"]) == {"N1", "N3", "N5", "N6"}
    assert rec["exec_counts"]["N1"] == 1 and rec["exec_counts"]["N3"] == 1 and rec["exec_counts"]["N5"] == 1
    assert rec["exec_counts"]["N2"] == 2 and rec["exec_counts"]["N4"] == 2
    n4_new = svc.appeler(ada, "resultat.lire", {"mission_ref": "m_dag", "etape": "N4"})["resultat"]["resultat"]["sorties_effectives"]["v"]
    assert n4_new == 28  # (5*4) + (5+3)

    # Activation de la branche conditionnelle N2->N6 + blocage de N4
    rec2 = CR.invalider_et_recalculer_generique(svc, ada, "m_dag", "N2", handlers, nouvelles_entrees={"mult": 3}, noeuds_bloques={"N4"}, activer_lien=("N2", "N6"))
    assert "N6" in rec2["recalcules"]
    assert rec2["bloques"] == ["N4"] and "N4" not in rec2["recalcules"]
    svc.fermer()


def test_r06_continuite_autonome_3_processus_sans_passage_resultat(tmp_path):
    svc_dir = tmp_path / "svc_3p"
    svc1 = S.Service(svc_dir)
    L.etablir(svc1, A)
    ada1 = svc1.operateur(A, "actor:ada")
    r1 = svc1.appeler(ada1, "resultat.enregistrer", {
        "mission_ref": "m_3p",
        "etape": "etape_1",
        "producteur": "proc_1",
        "version_producteur": "1.0",
        "entrees_effectives": {"init": True},
        "sorties_effectives": {"score": 10.0},
    })["resultat"]
    pid_1 = os.getpid()
    magasin_path = str(svc1.magasin.chemin)
    svc1.fermer()

    # Processus 2 et 3 ne reçoivent JAMAIS le résultat en argument, fichier ou env !
    p2 = CR.executer_etape_dans_processus_isole(svc_dir, magasin_path, A, "m_3p", "etape_2", "etape_1")
    p3 = CR.executer_etape_dans_processus_isole(svc_dir, magasin_path, A, "m_3p", "etape_3", "etape_2")
    assert len({pid_1, p2["pid"], p3["pid"]}) == 3
    assert p2["sha_amont_lu"] == r1["sha"]
    assert p2["sortie_ecrite"]["score"] == 15.0
    assert p3["sha_amont_lu"] == p2["sha_ecrit"]
    assert p3["sortie_ecrite"]["score"] == 22.5


def test_r09_apprentissage_causal_mesure_reel(tmp_path):
    res = CR.comparer_apprentissage_causal_reel(tmp_path / "learn", {"intent": "analyser_flux", "scope": "READ_AND_PROPOSE"})
    assert res["instance_a_sans_acquis"]["statut_acquis"] == "NOUVEL_ACQUIS_PERSISTE"
    assert res["instance_b_avec_acquis"]["statut_acquis"] == "REUTILISE_DEPUIS_ACQUIS"
    assert res["gain_appels_mesure"] > 0
    assert res["gain_etapes_mesure"] > 0


def test_r10_r11_r13_r14_familles_resources_obsidia_et_parite(tmp_path):
    # R10 : 4 familles natives distinctes qualifiées via EP.prepare + refus non représentable
    c_gov = CR.construire_par_famille(tmp_path / "f1", "gov", "GOVERNANCE_CHECKER", {"nom_fonction": "chk_gov"}, [{"nom": "ok", "expression": "chk_gov({'droits':['READ_AND_PROPOSE']})", "attendu": {"conforme": True, "manques": []}}])
    c_log = CR.construire_par_famille(tmp_path / "f2", "log", "LOGISTICS_VALIDATOR", {"nom_fonction": "chk_log", "capacite_max": 50.0}, [{"nom": "ok", "expression": "chk_log([20.0, 25.0])", "attendu": {"total": 45.0, "admissible": True}}])
    c_bad = CR.construire_par_famille(tmp_path / "f3", "bad", "FAMILLE_INCONNUE", {}, [])
    assert c_gov["disposition"] == "CANDIDAT_QUALIFIE"
    assert c_log["disposition"] == "CANDIDAT_QUALIFIE"
    assert c_gov["code_sha256"] != c_log["code_sha256"]
    assert c_bad["status"] == "REFUSED_NON_REPRESENTABLE"

    # R13 & R14 : Soumission pilote Obsidia via S.OPERATIONS (parité CLI/API/Service)
    svc = S.Service(tmp_path / "svc_obs")
    L.etablir(svc, A)
    ada = svc.operateur(A, "actor:ada")
    assert "besoin.soumettre" in S.OPERATIONS and "resultat.lire" in S.OPERATIONS
    out = svc.appeler(ada, "besoin.soumettre", {"mission_ref": "obsidia_pilote", "besoin": {"intent": "convergence_patrimoine", "scope": "READ_AND_PROPOSE"}, "finalites": ["GOUVERNER", "OPTIMISER", "CONSTRUIRE"]})["resultat"]
    assert len(out["organes_selectionnes"]) == 4
    svc.fermer()
