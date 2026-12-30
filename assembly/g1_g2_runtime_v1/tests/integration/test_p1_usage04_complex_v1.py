"""P1-USAGE-04 : Tests d'intégration — Composition métier complexe (U31 à U39)."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import obsidia_p1_client_service_v1 as S  # noqa: E402
import obsidia_p1_complex_composition_v1 as CC  # noqa: E402
from test_p1_functional01_service_v1 import A, L  # noqa: E402


def test_u31_udip_discriminant_et_codex3_qualification():
    r1 = CC.traduire_udip_discriminant(
        {"intent": "gouverner_obsidia", "scope": "READ_AND_PROPOSE"},
        operation_name="OBSERVER_CHANTIERS",
        payload={"depot_cible": "OBSIDIA", "branche": "p1-usage-04"},
    )
    r2 = CC.traduire_udip_discriminant(
        {"intent": "proposer_raccord", "scope": "READ_AND_PROPOSE"},
        operation_name="PROPOSER_RACCORD",
        mandate_ref="mandat:e01:proposition",
        payload={"chaine_dormante": "u31", "module_cible": "codex3"},
    )
    assert r1["c2_status"] == "UDIP_TRANSLATED_CANDIDATE"
    assert r2["c2_status"] == "UDIP_TRANSLATED_CANDIDATE"
    assert r1["c2_sha256"] != r2["c2_sha256"]
    assert r1["execution_authorized"] is False

    q = CC.qualifier_codex3_candidat(
        objective="raccord_codex3",
        baseline_metrics={"latence": 10.0, "erreurs": 2.0},
        projected_metrics={"latence": 6.0, "erreurs": 0.0},
        constraints=[{"id": "read_only", "non_negotiable": True, "satisfied": True}],
        preserve=["invariants"],
    )
    assert q["disposition"] == "CANDIDAT_QUALIFIE"
    assert q["execution_authorized"] is False


def test_u32_composition_multidomaines_cycles_et_abstention_partielle():
    # 1. Cycle détecté
    cyc = CC.composer_besoins_multidomaines(
        [
            {"id": "sb1", "domaine": "Industrie", "objectif": "prod"},
            {"id": "sb2", "domaine": "Maintenance", "objectif": "maint"},
        ],
        [
            {"from": "sb1", "to": "sb2", "type": "DEPENDANCE_OBLIGATOIRE"},
            {"from": "sb2", "to": "sb1", "type": "DEPENDANCE_OBLIGATOIRE"},
        ],
    )
    assert cyc["status"] == "CYCLE_DETECTED"
    assert cyc["global_authorized"] is False

    # 2. Composition partielle multi-domaines avec propagation amont -> aval et abstention locale
    comp = CC.composer_besoins_multidomaines(
        [
            {"id": "sb_org", "domaine": "Organisation", "objectif": "cadrer", "entrees": {"nb": 3}, "sorties_attendues": {"cadre": "ok"}},
            {"id": "sb_log", "domaine": "Logistique", "objectif": "acheminer", "entrees": {"capacite": 5}},
            {"id": "sb_fin", "domaine": "Finance", "objectif": "valider_budget", "informations_manquantes": ["plafond_reel"]},
        ],
        [
            {"from": "sb_org", "to": "sb_log", "type": "DEPENDANCE_OBLIGATOIRE"},
            {"from": "sb_fin", "to": "sb_log", "type": "DEPENDANCE_OPTIONNELLE"},
        ],
    )
    assert comp["status"] == "COMPOSE_PARTIEL"
    assert comp["exploitables"] == ["sb_org", "sb_log"]
    assert comp["abstentions"] == ["sb_fin"]
    assert "dep_sb_org" in comp["sorties_propagees"]["sb_log"]["entrees_recues"]
    assert comp["global_authorized"] is False


def test_u33_gouvernance_missions_interdependantes(tmp_path):
    svc = S.Service(tmp_path / "svc_u33")
    L.etablir(svc, A, missions_en_plus=2)
    lab = L.Laboratoire(svc)
    ada = svc.appelant(lab.session(A, "actor:ada"))
    res = CC.gouverner_missions_interdependantes(
        svc,
        ada,
        [
            {"mission_ref": "mission:relecture", "workflow": L.workflow_simple(), "ressources": ["r1"], "objectif": "socle"},
            {"mission_ref": "mission:lot-0", "workflow": L.workflow_simple(), "dependances": ["mission:relecture"], "ressources": ["r1"], "objectif": "suite"},
            {"mission_ref": "mission:lot-1", "workflow": L.workflow_simple(), "ressources": ["r2"], "objectif": "autre", "independante": True},
        ],
        variation_contrainte={"mission_cible": "mission:relecture"},
    )
    svc.fermer()
    assert res["consequences"]["missions_affectees"] == ["mission:relecture", "mission:lot-0"]
    assert res["consequences"]["resultats_obsoletes"] == ["mission:lot-0"]
    assert res["consequences"]["missions_independantes_preservees"] == ["mission:lot-1"]
    assert len(res["conflits"]) == 1 and res["conflits"][0]["ressource"] == "r1"
    assert res["execution_authorized"] is False


def test_u34_optimisation_multiobjectifs_pareto():
    res = CC.optimiser_multiobjectifs(
        options=[
            {"id": "opt_rejetee", "contraintes": {"qualite": False}, "metriques": {"delai": 1.0, "cout": 1.0}},
            {"id": "opt_dominee", "contraintes": {"qualite": True}, "metriques": {"delai": 5.0, "cout": 5.0}},
            {"id": "opt_rapide", "contraintes": {"qualite": True}, "metriques": {"delai": 2.0, "cout": 4.0}},
            {"id": "opt_eco", "contraintes": {"qualite": True}, "metriques": {"delai": 4.0, "cout": 2.0}},
        ],
        contraintes_strictes=["qualite"],
        metriques_a_minimiser=["delai", "cout"],
    )
    assert res["rejetees"][0]["id"] == "opt_rejetee"
    assert res["dominees"] == ["opt_dominee"]
    assert set(res["non_dominees"]) == {"opt_rapide", "opt_eco"}
    assert res["optimum_unique_impose"] is False
    assert res["effets_synthetiques"] is True


def test_u35_construction_composee_dynamique_et_incompatibilite(tmp_path):
    # Variation du besoin -> candidat généré différent + qualification Obsidure
    c1 = CC.construire_candidat_compose(
        tmp_path / "ep1",
        "proj_a",
        {"objectif": "controle_seuil_10", "seuil_max": 10.0, "nom_fonction": "ctrl_a"},
        [{"nom": "capteur", "fournit": {"valeurs": "list[float]"}}, {"nom": "regle", "requiert": {"valeurs": "list[float]"}}],
        [{"nom": "ok", "expression": "ctrl_a([4.0, 5.0])", "attendu": {"total": 9.0, "seuil": 10.0, "admissible": True}}],
    )
    c2 = CC.construire_candidat_compose(
        tmp_path / "ep2",
        "proj_b",
        {"objectif": "controle_seuil_5", "seuil_max": 5.0, "nom_fonction": "ctrl_b"},
        [{"nom": "capteur", "fournit": {"valeurs": "list[float]"}}, {"nom": "regle", "requiert": {"valeurs": "list[float]"}}],
        [{"nom": "ko", "expression": "ctrl_b([4.0, 5.0])", "attendu": {"total": 9.0, "seuil": 5.0, "admissible": False}}],
    )
    assert c1["statut_candidat"] == "CANDIDAT_QUALIFIE"
    assert c2["statut_candidat"] == "CANDIDAT_QUALIFIE"
    assert c1["code_sha256"] != c2["code_sha256"]
    assert c1["observation_separee_uniquement"] is True

    # Composants individuellement valides mais incompatiblement câblés
    incomp = CC.construire_candidat_compose(
        tmp_path / "ep3",
        "proj_incomp",
        {"objectif": "incomp", "seuil_max": 5.0},
        [{"nom": "prod", "fournit": {"flux": "str"}}, {"nom": "cons", "requiert": {"flux": "float"}}],
        [],
    )
    assert incomp["statut_candidat"] == "CANDIDAT_NON_ADMISSIBLE"
    assert len(incomp["incompatibilites_composees"]) == 1


def test_u36_resources_concurrentes_et_conflits():
    org = {
        "mission_extension": {
            "missions": [
                {"mission_ref": "m1", "deadline_utc": "2026-12-30T12:00:00Z"},
                {"mission_ref": "m2", "deadline_utc": "2026-12-30T12:00:00Z"},
            ],
            "tasks": [
                {"task_ref": "t1", "mission_ref": "m1", "resource_refs": ["r1"]},
                {"task_ref": "t2", "mission_ref": "m2", "resource_refs": ["r1"]},
            ],
            "dependencies": [],
            "resource_observations": [
                {
                    "resource_ref": "r1",
                    "valid_from_utc": "2026-12-30T09:00:00Z",
                    "valid_to_utc": "2026-12-30T12:00:00Z",
                    "capacity_value": 2.0,
                    "capacity_unit": "h",
                    "evidence_refs": ["obs:r1"],
                }
            ],
        }
    }
    b_a = {
        "t1": {"duree_h": 2.0, "origine": "MESUREE", "ressources": {"r1": {"quantite": 1.5, "unite": "h"}}},
        "t2": {"duree_h": 1.0, "origine": "MESUREE", "ressources": {"r1": {"quantite": 0.4, "unite": "h"}}},
    }
    b_b = {
        "t1": {"duree_h": 1.0, "origine": "MESUREE", "ressources": {"r1": {"quantite": 0.4, "unite": "h"}}},
        "t2": {"duree_h": 2.0, "origine": "MESUREE", "ressources": {"r1": {"quantite": 1.5, "unite": "h"}}},
    }
    res = CC.planifier_resources_concurrentes(org, b_a, b_b, "2026-12-30T09:00:00Z")
    assert res["plan_a_etat"] == "PROPOSE"
    assert res["plan_b_etat"] == "PROPOSE"
    assert res["conflit_detecte"] is True
    assert res["allocation_authority"] == "NONE"


def test_u37_scenarios_et_u38_transfert_intersectoriel():
    sc = CC.comparer_scenarios_alternatifs(
        [
            {"id": "s_indet", "informations_manquantes": ["delai"], "metriques": {}},
            {"id": "s_incomp", "incompatibilites": ["unite"], "metriques": {}},
            {"id": "s_domine", "structure": "B", "metriques": {"cout": 8, "delai": 8}},
            {"id": "s_adm", "structure": "A", "metriques": {"cout": 3, "delai": 4}},
        ],
        ["cout", "delai"],
    )
    etats = {x["id"]: x["etat"] for x in sc["scenarios"]}
    assert etats == {
        "s_indet": "SCENARIO_INDETERMINE",
        "s_incomp": "SCENARIO_INCOMPATIBLE",
        "s_domine": "SCENARIO_DOMINE",
        "s_adm": "SCENARIO_ADMISSIBLE",
    }
    assert sc["decision_automatique"] is False

    src = {"id": "acquis_ind", "unite": "h", "invariants": ["NO_OVERLOAD"], "pattern": {"ops": ["CHECK", "PLACE"], "constraints": ["MAX_2H"]}}
    t_ok = CC.transferer_acquis_intersectoriel(src, {"id": "log_1", "unite": "h", "invariants": ["NO_OVERLOAD"], "pattern": {"ops": ["CHECK", "PLACE"]}})
    t_part = CC.transferer_acquis_intersectoriel(src, {"id": "adm_1", "unite": "h", "invariants": ["NO_OVERLOAD"], "pattern": {"ops": ["SIGN"]}})
    t_ref = CC.transferer_acquis_intersectoriel(src, {"id": "fin_1", "unite": "EUR", "invariants": ["NO_OVERLOAD"], "pattern": {"ops": ["CHECK", "PLACE"]}})
    assert t_ok["statut_transfert"] == "TRANSFERT_VALIDE" and t_ok["influence_appliquee"] is True
    assert t_part["statut_transfert"] == "TRANSFERT_PARTIEL"
    assert t_ref["statut_transfert"] == "TRANSFERT_REFUSE" and t_ref["influence_appliquee"] is False


def test_u39_cas_f_continuite_et_invalidation_selective(tmp_path):
    state = {"lab": None}

    def mk_caller(svc, initial):
        if initial:
            L.etablir(svc, A)
            state["lab"] = L.Laboratoire(svc)
        else:
            state["lab"].s = svc
        return svc.appelant(state["lab"].session(A, "actor:ada"))

    res = CC.executer_continuite_et_invalidation(
        tmp_path / "svc_f",
        mk_caller,
        "mission:relecture",
        L.workflow_simple(),
        {
            "etape_1_cadrage": {"depend_de": ["objectif"], "valeur": "ok"},
            "etape_2_placement": {"depend_de": ["capacite_r1"], "valeur": [0, 2]},
            "etape_3_audit": {"depend_de": ["objectif"], "valeur": "conforme"},
        },
        contrainte_modifiee="capacite_r1",
    )
    assert res["etat_apres_reouverture"] == "EN_ATTENTE"
    assert res["etapes_invalidees_recalculees"] == ["etape_2_placement"]
    assert set(res["etapes_independantes_preservees"]) == {"etape_1_cadrage", "etape_3_audit"}
    assert res["execution_authorized"] is False


def test_u39_cas_a_e_et_contre_epreuves_causales(tmp_path):
    # Cas A (Obsidia) + Cas B (Industrie) + Cas C (Commerce/Logistique) + Cas D (Administration) + Cas E (Transfert)
    comp_a = CC.composer_besoins_multidomaines(
        [
            {"id": "obs_gov", "domaine": "Organisation", "objectif": "reunifier_contrats", "entrees": {"scope": "READ_AND_PROPOSE"}},
            {"id": "obs_opt", "domaine": "Informatique", "objectif": "reduire_doublons", "entrees": {"cible": "codex"}},
        ],
        [{"from": "obs_gov", "to": "obs_opt", "type": "DEPENDANCE_OBLIGATOIRE"}],
    )
    assert comp_a["status"] == "COMPOSE_COMPLET"

    # Cas B & C : Commerce/Logistique + Industrie via optimisation multiobjectifs et construction
    opt_b = CC.optimiser_multiobjectifs(
        [
            {"id": "ind_1", "contraintes": {"securite": True}, "metriques": {"conso": 4.0, "delai": 2.0}},
            {"id": "ind_2", "contraintes": {"securite": True}, "metriques": {"conso": 2.0, "delai": 4.0}},
        ],
        ["securite"],
        ["conso", "delai"],
    )
    assert set(opt_b["non_dominees"]) == {"ind_1", "ind_2"}

    # Cas G : Contre-épreuves causales (variation d'entrée -> variation de sortie)
    u1 = CC.traduire_udip_discriminant({"intent": "besoin_alpha", "scope": "READ_AND_PROPOSE"}, payload={"depot_cible": "OBSIDIA_A", "branche": "b1"})
    u2 = CC.traduire_udip_discriminant({"intent": "besoin_beta", "scope": "READ_AND_PROPOSE"}, payload={"depot_cible": "OBSIDIA_B", "branche": "b2"})
    assert u1["c2_status"] == "UDIP_TRANSLATED_CANDIDATE" and u2["c2_status"] == "UDIP_TRANSLATED_CANDIDATE"
    assert u1["c2_sha256"] != u2["c2_sha256"]

    # Contre-épreuve capacité : disponible vs insuffisante
    org_cap = {
        "mission_extension": {
            "missions": [{"mission_ref": "m1", "deadline_utc": "2026-12-30T12:00:00Z"}],
            "tasks": [{"task_ref": "t1", "mission_ref": "m1", "resource_refs": ["r1"]}],
            "dependencies": [],
            "resource_observations": [{"resource_ref": "r1", "valid_from_utc": "2026-12-30T09:00:00Z", "valid_to_utc": "2026-12-30T12:00:00Z", "capacity_value": 2.0, "capacity_unit": "h", "evidence_refs": ["obs:1"]}],
        }
    }
    p_ok = CC.RES.placer(org_cap, {"t1": {"duree_h": 1.0, "origine": "MESUREE", "ressources": {"r1": {"quantite": 1.5, "unite": "h"}}}}, "2026-12-30T09:00:00Z")
    p_ko = CC.RES.placer(org_cap, {"t1": {"duree_h": 1.0, "origine": "MESUREE", "ressources": {"r1": {"quantite": 3.0, "unite": "h"}}}}, "2026-12-30T09:00:00Z")
    assert p_ok["etat"] == "PROPOSE" and p_ko["etat"] == "REFUSE"
