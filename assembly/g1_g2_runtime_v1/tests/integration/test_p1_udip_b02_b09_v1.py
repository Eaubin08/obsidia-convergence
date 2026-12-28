"""Tests d'intégration P1-EXP-03B (Blocs B02, B05-B09) : 7 correctifs UDIP, invocations réelles,
ablations contrôlées, fidélité structurelle, persistance complète et composition E02+E03+E04."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import obsidia_udip_b04_b09_runner_v1 as B  # noqa: E402
import obsidia_udip_contract_v1 as UDIP  # noqa: E402
import obsidia_udip_packs_v1 as PACKS  # noqa: E402


def test_b02_all_seven_udip_contract_fixes():
    # 1. Dépendance inconnue -> HOLD fail-closed
    r1 = UDIP.translate_udip_operation(
        PACKS.PACK_E02_COMMERCE,
        operation_name="ANALYSER_PROSPECTS",
        actor_ref="actor:com:1",
        organization_ref="org:commerce_lab",
        mandate={"mandate_ref": "mandat:e02:crm_lecture", "status": "DECLARED_ACTIVE"},
        payload={"export_crm_id": "e1", "fenetre_jours": 30},
    )
    assert r1["status"] == "HOLD" and r1["reason"] == "UDIP_DEPENDENCY_MISSING"

    # 2. Identité faible ('bad:1' / 'x') -> HOLD
    r2 = UDIP.translate_udip_operation(
        PACKS.PACK_E02_COMMERCE,
        operation_name="ANALYSER_PROSPECTS",
        actor_ref="bad:1",
        organization_ref="x",
        mandate={"mandate_ref": "mandat:e02:crm_lecture"},
        payload={"export_crm_id": "e1", "fenetre_jours": 30},
        dependency_states={"connecteur_crm_labo": True},
    )
    assert r2["status"] == "HOLD" and r2["reason"] == "UDIP_ACTOR_IDENTITY_INVALID"

    # 3. Mandat sans statut explicite -> HOLD (C02), révoqué ou expiré -> HOLD
    r3_nostat = UDIP.translate_udip_operation(
        PACKS.PACK_E02_COMMERCE,
        operation_name="ANALYSER_PROSPECTS",
        actor_ref="actor:com:1",
        organization_ref="org:commerce_lab",
        mandate={"mandate_ref": "mandat:e02:crm_lecture"},
        payload={"export_crm_id": "e1", "fenetre_jours": 30},
        dependency_states={"connecteur_crm_labo": True},
    )
    assert r3_nostat["status"] == "HOLD" and r3_nostat["reason"] == "UDIP_MANDATE_STATUS_MISSING"

    r3_rev = UDIP.translate_udip_operation(
        PACKS.PACK_E02_COMMERCE,
        operation_name="ANALYSER_PROSPECTS",
        actor_ref="actor:com:1",
        organization_ref="org:commerce_lab",
        mandate={"mandate_ref": "mandat:e02:crm_lecture", "status": "REVOKED"},
        payload={"export_crm_id": "e1", "fenetre_jours": 30},
        dependency_states={"connecteur_crm_labo": True},
    )
    assert r3_rev["status"] == "HOLD" and "UDIP_MANDATE_INACTIVE" in r3_rev["reason"]

    r3_exp = UDIP.translate_udip_operation(
        PACKS.PACK_E02_COMMERCE,
        operation_name="ANALYSER_PROSPECTS",
        actor_ref="actor:com:1",
        organization_ref="org:commerce_lab",
        mandate={"mandate_ref": "mandat:e02:crm_lecture", "status": "DECLARED_ACTIVE", "expires_at": "2020-01-01T00:00:00Z"},
        payload={"export_crm_id": "e1", "fenetre_jours": 30},
        dependency_states={"connecteur_crm_labo": True},
    )
    assert r3_exp["status"] == "HOLD" and r3_exp["reason"] == "UDIP_MANDATE_EXPIRED"

    # 4 & 7. Conservation structurelle des contraintes + séparation des preuves (5 états)
    r4 = UDIP.translate_udip_operation(
        PACKS.PACK_E02_COMMERCE,
        operation_name="ANALYSER_PROSPECTS",
        actor_ref="actor:com:1",
        organization_ref="org:commerce_lab",
        mandate={"mandate_ref": "mandat:e02:crm_lecture", "status": "DECLARED_ACTIVE"},
        payload={"export_crm_id": "e1", "fenetre_jours": 30, "evidence_refs": ["hash_export_crm"]},
        dependency_states={"connecteur_crm_labo": True},
    )
    assert r4["status"] == "UDIP_TRANSLATED_CANDIDATE"
    assert r4["constraints_structurally_verified"] is True
    assert r4["preuves"]["exigees"] == ["hash_export_crm"]
    assert r4["preuves"]["declarees"] == ["hash_export_crm"]
    assert r4["preuves"]["verifiees_independamment"] == []

    # 5. Propagation HOLD OS4 Domain Translator
    r5 = UDIP.translate_udip_operation(
        PACKS.PACK_E04_INDUSTRIE,
        operation_name="INGERER_MESURE_CAPTEUR",
        actor_ref="actor:m:1",
        organization_ref="org:usine_lab",
        mandate={"mandate_ref": "mandat:e04:telemetrie_lecture", "status": "DECLARED_ACTIVE"},
        payload={"capteur_id": "T1", "metric": "temp", "value": True, "unit": "C", "evidence_ref": "ev1"},
        dependency_states={"source_telemetrie_labo": True},
    )
    assert r5["status"] == "HOLD" and "UDIP_OS4_OBSERVATION_HOLD" in r5["reason"]

    # 6. Demande stable identique mais contexte de qualification distinct
    r6b = UDIP.translate_udip_operation(
        PACKS.PACK_E02_COMMERCE,
        operation_name="ANALYSER_PROSPECTS",
        actor_ref="actor:com:2",
        organization_ref="org:commerce_lab",
        mandate={"mandate_ref": "mandat:e02:crm_lecture", "status": "DECLARED_ACTIVE"},
        payload={"export_crm_id": "e1", "fenetre_jours": 30},
        dependency_states={"connecteur_crm_labo": True},
    )
    assert r4["request_id"] != r6b["request_id"]


def test_b05_real_invocations():
    res = B.run_b05_real_invocations()["resultats"]
    assert res["OPENAPI_LOOPBACK"]["invocation_reelle"] is True
    assert res["OPENAPI_LOOPBACK"]["contrat_vs_reponse_coherent"] is True
    assert res["SQLITE_REAL_READ"]["invocation_reelle"] is True
    assert res["SQLITE_REAL_READ"]["rows"] == [("SKU-42", 5)]
    assert res["WINMD_READER"]["invocation_reelle"] is True
    assert res["WINMD_READER"]["metadonnees_lues"] is True
    assert res["CODEX2_TINYGRAD"]["invocation_reelle"] is True
    assert res["DOCUMENTS_ALL"]["invocation_reelle"] is True
    assert res["DOCUMENTS_ALL"]["traduction_qualifiee"] is True


def test_b06_controlled_ablations():
    res = B.run_b06_controlled_ablations()["ablations"]
    assert len(res) == 4
    for ab in res:
        assert ab["influence_effective"] is True
        assert ab["invariants_preserves"] is True


def test_b07_structural_fidelity():
    res = B.run_b07_structural_fidelity()["comparaisons"]
    assert len(res) == 4
    assert res[0]["valeurs_identiques"] is True
    assert res[0]["types_identiques"] is True
    assert res[2]["commentaire_xml_perdu"] is True


def test_b08_complete_service_persistence(tmp_path: Path):
    res = B.run_b08_complete_service_persistence(tmp_path)
    assert res["org_relue"] is True
    assert res["tous_champs_udip_identiques_apres_reouverture"] is True
    assert res["preuves_verifier_ok"] is True
    assert res["execution_authorized"] is False


def test_b09_interdomain_composition():
    res = B.run_b09_interdomain_composition()
    assert res["toutes_etapes_candidates"] is True
    assert res["execution_authorized"] is False
    assert res["decision_authority"] == "KX108_ONLY"
