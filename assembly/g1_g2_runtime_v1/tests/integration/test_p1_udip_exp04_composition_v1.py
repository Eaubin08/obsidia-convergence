"""Tests d'intégration P1-EXP-04 (C02-C14) : algèbre de composition, propagation E02+E03+E04,
optimisation transversale, contraintes, variations causales, SQL_SELECT et persistance Service."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import obsidia_udip_composition_v1 as COMP  # noqa: E402
import obsidia_udip_contract_v1 as UDIP  # noqa: E402
import obsidia_udip_packs_v1 as PACKS  # noqa: E402


def test_c02_residual_udip_fixes():
    # Identité bien formatée mais absente du registre organisationnel -> HOLD
    r_id = UDIP.translate_udip_operation(
        PACKS.PACK_E02_COMMERCE,
        operation_name="ANALYSER_PROSPECTS",
        actor_ref="actor:inexistant:99",
        organization_ref="org:commerce_lab",
        mandate={"mandate_ref": "mandat:e02:crm_lecture", "status": "DECLARED_ACTIVE"},
        payload={"export_crm_id": "e1", "fenetre_jours": 30},
        dependency_states={"connecteur_crm_labo": True},
        organization_registry={"organization_id": "org:commerce_lab", "actors": ["actor:com:1"]},
    )
    assert r_id["status"] == "HOLD" and r_id["reason"] == "UDIP_ACTOR_NOT_IN_ORGANIZATION"

    # Contrainte quantite_positive violée (quantite = 0) -> HOLD
    r_qty = UDIP.translate_udip_operation(
        PACKS.PACK_E02_COMMERCE,
        operation_name="RESERVER_RESSOURCE",
        actor_ref="actor:com:1",
        organization_ref="org:commerce_lab",
        mandate={"mandate_ref": "mandat:e02:reservation_stock", "status": "DECLARED_ACTIVE"},
        payload={"sku": "SKU-42", "quantite": 0, "unite": "boites", "commande_ref": "CMD-100"},
        dependency_states={"registre_stock_labo": True},
    )
    assert r_qty["status"] == "HOLD" and r_qty["reason"] == "UDIP_CONSTRAINT_UNSATISFIED:quantite_positive"

    # Preuves jamais auto-remplies avec preuves_exigees
    r_pr = UDIP.translate_udip_operation(
        PACKS.PACK_E02_COMMERCE,
        operation_name="ANALYSER_PROSPECTS",
        actor_ref="actor:com:1",
        organization_ref="org:commerce_lab",
        mandate={"mandate_ref": "mandat:e02:crm_lecture", "status": "DECLARED_ACTIVE"},
        payload={"export_crm_id": "e1", "fenetre_jours": 30},
        dependency_states={"connecteur_crm_labo": True},
    )
    assert r_pr["preuves"]["declarees"] == []
    assert r_pr["preuves"]["verifiees_independamment"] == []

    # Changement de statut/portée mandat -> même demande_stable_id, qualification_context_id distinct
    r_m2 = UDIP.translate_udip_operation(
        PACKS.PACK_E02_COMMERCE,
        operation_name="ANALYSER_PROSPECTS",
        actor_ref="actor:com:1",
        organization_ref="org:commerce_lab",
        mandate={"mandate_ref": "mandat:e02:crm_lecture", "status": "VERIFIED_ACTIVE"},
        payload={"export_crm_id": "e1", "fenetre_jours": 30},
        dependency_states={"connecteur_crm_labo": True},
    )
    assert r_pr["demande_stable_id"] == r_m2["demande_stable_id"]
    assert r_pr["qualification_context_id"] != r_m2["qualification_context_id"]


def test_c05_c06_e02_e03_e04_propagation_and_counter_cases():
    # Cas nominal
    nom = COMP.run_e02_e03_e04_propagated_mission()
    assert nom["composed_contract"]["etat_qualification_graphe"] == "GRAPHE_EXECUTABILE_SOUS_CONDITIONS"
    assert nom["composed_contract"]["execution_autorisee"] is False
    assert nom["resources_plan"]["etat"] == "PROPOSE"
    assert nom["e03"]["consumed_upstream_sha"] == nom["e02"]["canonical_request_sha256"]

    # Stock insuffisant -> propagation HOLD vers E03 et E04
    ins = COMP.run_e02_e03_e04_propagated_mission(requested_qty=15, available_stock=10)
    assert ins["e02"]["status"] == "HOLD"
    assert "PROPAGATION_BLOCKED_BY_UPSTREAM_HOLD" in ins["e03"]["reason"]
    assert "PROPAGATION_BLOCKED_BY_UPSTREAM_HOLD" in ins["e04"]["reason"]

    # Dépendance logicielle E03 indisponible -> propagation vers E04
    dep = COMP.run_e02_e03_e04_propagated_mission(e03_dep_ok=False)
    assert dep["e02"]["status"] == "UDIP_TRANSLATED_CANDIDATE"
    assert dep["e03"]["status"] == "HOLD"
    assert "PROPAGATION_BLOCKED_BY_UPSTREAM_HOLD" in dep["e04"]["reason"]

    # Observation industrielle inconnue -> E04 HOLD + inconnue propagée
    ind = COMP.run_e02_e03_e04_propagated_mission(e04_metric_valid=False)
    assert "CAPTEUR_TEMP_NON_MESURE" in ind["composed_contract"]["inconnues"]

    # Contrainte contradictoire, mandat inactif, preuve non résolue, version mismatch
    assert COMP.run_e02_e03_e04_propagated_mission(extra_constraint_contradiction=True)["constraints_composition"]["admissible"] is False
    assert COMP.run_e02_e03_e04_propagated_mission(mandate_active=False)["e02"]["status"] == "HOLD"
    assert COMP.run_e02_e03_e04_propagated_mission(proof_resolved=False)["e02"]["status"] == "HOLD"
    assert COMP.run_e02_e03_e04_propagated_mission(expected_e02_version="2.0.0")["e02"]["status"] == "HOLD"


def test_c07_c08_c09_c10_c12_c14():
    # C07 Optimisation transversale
    opt = COMP.run_transversal_optimization()
    assert opt["classement_souverain"] is None
    admissible_map = {c["candidate_id"]: c["admissible_for_review"] for c in opt["comparaison"]["candidates"]}
    assert admissible_map["cand-nominal-safe"] is True
    assert admissible_map["cand-bypass-hse-invalid"] is False

    # C08 Contraintes & conversions d'unités
    assert COMP.convert_unit_if_established(2.5, "kg", "g")["value"] == 2500.0
    assert COMP.convert_unit_if_established(1.0, "kg", "L")["converted"] is False
    c_res = COMP.compose_constraints({
        "E02": [{"id": "min_qty", "value": 10, "satisfied": True}, {"id": "aucun_paiement_reel", "value": True, "satisfied": True}],
        "E04": [{"id": "max_qty", "value": 5, "satisfied": True}],
    })
    assert c_res["admissible"] is False and len(c_res["contradictoire"]) >= 1

    # C09 Préservation du cache indépendant E03 quand seul E04 change
    m1 = COMP.run_e02_e03_e04_propagated_mission(e04_value=72.5)
    m2 = COMP.run_e02_e03_e04_propagated_mission(
        e04_value=75.0,
        previous_cache={"e02_sha": m1["e02"]["canonical_request_sha256"], "e03_res": m1["e03"]},
    )
    assert m2["composed_contract"]["operations"][1]["reused_cache"] is True

    # C10 Compositions A, B, C
    supp = COMP.run_additional_compositions()
    assert supp["composition_A_E01_E03_E06"] is True
    assert supp["composition_B_E02_E05_E03"] is True
    assert supp["composition_C_E04_E06_E05"] is True

    # C12 SQL_SELECT avec schéma
    sql_q = COMP.run_sql_select_qualification()
    for item in sql_q["essais"]:
        assert item["obtenu_ok"] == item["attendu_ok"]


def test_c14_composition_persistence(tmp_path: Path):
    res = COMP.run_composition_service_persistence(tmp_path)
    assert res["contrat_compose_identique_apres_reouverture"] is True
    assert res["preuves_verifier_ok"] is True
    assert res["execution_authorized"] is False
