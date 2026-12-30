"""P1-USAGE-05 : Tests d'intégration — Exploitation longitudinale (Lots U41 à U51)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import obsidia_p1_longitudinal_v1 as LG  # noqa: E402
import obsidia_udip_contract_v1 as UDIP  # noqa: E402
from test_p1_functional01_service_v1 import A, L, M  # noqa: E402


def test_u41_qualification_et_preuves_authentiques():
    rev = LG.qualifier_codex3_revue(
        objective="revue_u41",
        baseline_metrics={"latence": 10.0},
        projected_metrics={"latence": 5.0},
        constraints=[{"id": "read_only", "non_negotiable": True, "satisfied": True}],
        preserve=["invariants"],
    )
    assert rev["disposition"] == "CANDIDAT_ADMISSIBLE_POUR_REVUE"
    assert rev["disposition"] != "CANDIDAT_QUALIFIE"
    assert rev["execution_authorized"] is False

    # Preuve manquante -> absence conservée dans c2['preuves']['resolues'] (jamais substituée par c1_sha)
    u_missing = LG.traduire_udip_authentique(
        {"intent": "observer", "scope": "READ_AND_PROPOSE"},
        operation_name="OBSERVER_CHANTIERS",
        payload={"depot_cible": "OBSIDIA", "branche": "p1-usage-05"},
        dependency_states={"git_readonly": True},
        resolved_proofs={},
    )
    assert u_missing["c2"]["preuves"]["exigees"] == ["sha256_observation"]
    assert u_missing["c2"]["preuves"]["resolues"] == []

    # Dépendance non vérifiée -> HOLD natif conservé
    obs_hash = UDIP.canonical_sha256({"observation": "authentique"})
    u_dep_ko = LG.traduire_udip_authentique(
        {"intent": "observer", "scope": "READ_AND_PROPOSE"},
        operation_name="OBSERVER_CHANTIERS",
        payload={"depot_cible": "OBSIDIA", "branche": "p1-usage-05"},
        dependency_states={},
        resolved_proofs={"sha256_observation": obs_hash},
    )
    assert u_dep_ko["c2_status"] == "HOLD"

    # Preuve et dépendance authentiques -> UDIP_TRANSLATED_CANDIDATE (mandat labo != autorité réelle)
    u_ok = LG.traduire_udip_authentique(
        {"intent": "observer", "scope": "READ_AND_PROPOSE"},
        operation_name="OBSERVER_CHANTIERS",
        payload={"depot_cible": "OBSIDIA", "branche": "p1-usage-05"},
        dependency_states={"git_readonly": True},
        resolved_proofs={"sha256_observation": obs_hash},
    )
    assert u_ok["c2_status"] == "UDIP_TRANSLATED_CANDIDATE"
    assert u_ok["mandate_origin"] == "LAB_FIXTURE_MANDATE"
    assert u_ok["is_real_authority"] is False


def test_u41_obsidure_deux_architectures_et_composition_stricte(tmp_path):
    r1 = LG.construire_et_preparer_obsidure(
        tmp_path / "ep_a",
        "agreg",
        "AGREGATEUR_ETAT_SEUIL",
        {"objectif": "agreger_seuil", "nom_fonction": "agreger", "seuil_max": 5.0},
        [{"nom": "nom", "expression": "agreger([{'id':'a','valeur':2.0},{'id':'b','valeur':4.0}])", "attendu": {"cumul": 2.0, "retenus": ["a"], "rejetes": ["b"], "admissible": False}}],
    )
    r2 = LG.construire_et_preparer_obsidure(
        tmp_path / "ep_b",
        "filtre",
        "FILTRE_TRANSFORMATION_CHAINE",
        {"objectif": "filtrer_normaliser", "nom_fonction": "pipeline", "min_val": 2.0, "facteur": 0.5},
        [{"nom": "pipe", "expression": "pipeline([{'id':'x','score':1.0},{'id':'y','score':4.0}])", "attendu": {"nb_entrees": 2, "nb_retenues": 1, "sorties": [{"id": "y", "norm": 2.0}]}}],
    )
    r_bad = LG.construire_et_preparer_obsidure(tmp_path / "ep_bad", "bad", "INCONNUE", {}, [])
    assert r1["ep_create_status"] == "CREATED" and r1["ep_prepare"]["obsidure"] == "REPAIR_PROPOSAL_READY"
    assert r2["ep_create_status"] == "CREATED" and r2["ep_prepare"]["obsidure"] == "REPAIR_PROPOSAL_READY"
    assert r1["code_sha256"] != r2["code_sha256"]
    assert r1["disposition"] in ("CANDIDAT_TESTE", "CANDIDAT_QUALIFIE")
    assert r_bad["status"] == "REFUSED_NON_REPRESENTABLE"

    # Composition stricte : doublon, lien pendant, producteurs incompatibles, et résultat attendu != produit
    dup = LG.composer_besoins_strict([{"id": "a", "domaine": "D", "objectif": "o"}, {"id": "a", "domaine": "D", "objectif": "o"}], [])
    assert dup["status"] == "DUPLICATE_ID"
    dang = LG.composer_besoins_strict([{"id": "a", "domaine": "D", "objectif": "o"}], [{"from": "a", "to": "missing", "type": "DEPENDANCE_OBLIGATOIRE"}])
    assert dang["status"] == "DANGLING_DEPENDENCY"
    incomp = LG.composer_besoins_strict(
        [{"id": "a", "domaine": "D1", "objectif": "o1", "produit_cles": ["k"], "unite": "h"}, {"id": "b", "domaine": "D2", "objectif": "o2", "produit_cles": ["k"], "unite": "EUR"}],
        [],
    )
    assert incomp["status"] == "INCOMPATIBLE_PRODUCERS"

    comp = LG.composer_besoins_strict(
        [
            {"id": "s1", "domaine": "Industrie", "objectif": "mesurer", "sorties_attendues": {"qte": 99}},
            {"id": "s2", "domaine": "Logistique", "objectif": "planifier", "sorties_attendues": {"ok": True}},
        ],
        [{"from": "s1", "to": "s2", "type": "DEPENDANCE_OBLIGATOIRE"}],
        producteurs_reels={"s1": lambda _e: {"qte_reelle": 42}},
    )
    assert comp["resultats_par_sous_besoin"]["s1"]["nature"] == "RESULTAT_EFFECTIVEMENT_PRODUIT"
    assert comp["resultats_par_sous_besoin"]["s2"]["nature"] == "RESULTAT_INDISPONIBLE"


def test_u43_continuite_effective_nouveau_processus(tmp_path):
    r1 = LG.executer_etape1_service(tmp_path / "svc_mp", A, M, L.workflow_simple(), {"mesure": 12.5})
    assert r1["etat_etape1"] == "EN_ATTENTE"

    r2 = LG.reprendre_etape2_nouveau_processus(tmp_path / "svc_mp", r1["magasin_path"], A, M, r1["resultat_etape1"])
    assert r2["pid_2"] != r1["pid_1"]
    assert r2["resultat_etape2"]["base_sha256"] == r1["resultat_etape1_sha256"]
    assert r2["resultat_etape2"]["valeur_derivee"] == 25.0
    assert r2["resultat_etape2"]["decision"] == "APPROUVEE"
    assert r2["etat_etape2"] == "TERMINEE"


def test_u45_invalidation_transitive_et_recalcul_selectif():
    m = LG.MoteurGrapheCalcul()
    init = m.executer_initial(x_a=5.0, x_e=4.0, coeff_b=2.0)
    hash_a0, hash_e0 = m.hashes["A"], m.hashes["E"]
    assert init["D"]["val"] == 10.0  # ((5*2)+10)/2

    rec = m.propager_et_recalculer(nouveau_coeff_b=4.0, bloquer_d=False)
    assert rec["etapes_invalidees"] == ["B", "C", "D"]
    assert rec["etapes_effectivement_recalculees"] == ["B", "C", "D"]
    assert rec["etapes_preservees"] == ["A", "E", "F_cond"]
    assert rec["exec_counts"]["A"] == 1 and rec["exec_counts"]["E"] == 1 and rec["exec_counts"]["F_cond"] == 0
    assert rec["exec_counts"]["B"] == 2 and rec["exec_counts"]["C"] == 2 and rec["exec_counts"]["D"] == 2
    assert rec["hashes"]["A"] == hash_a0 and rec["hashes"]["E"] == hash_e0
    assert rec["outputs"]["D"]["val"] == 15.0  # ((5*4)+10)/2

    # Étape bloquée -> reste dans etapes_bloquees, jamais marquée recalculée
    rec_blk = m.propager_et_recalculer(nouveau_coeff_b=6.0, bloquer_d=True)
    assert rec_blk["etapes_bloquees"] == ["D"]
    assert "D" not in rec_blk["etapes_effectivement_recalculees"]


def test_u47_u48_apprentissage_5_cycles_et_influence_causale(tmp_path):
    res = LG.executer_apprentissage_5_cycles(tmp_path / "acquis_5c.json")
    assert res["cycle1"] == "NOUVEL_ACQUIS_PERSISTE"
    assert res["cycle2"] == "REUTILISE_DEPUIS_ACQUIS"
    assert res["cycle3"] == "NOUVEL_ACQUIS_PERSISTE"
    assert res["cycle4_transfert"] == "TRANSFERT_REFUSE"
    assert res["cycle5_reouverture"] == "REUTILISE_DEPUIS_ACQUIS"
    assert res["provenance_c5"] == "cycle1_besoin"

    sans = LG.comparer_avec_et_sans_acquis(None, {"id": "b"})
    avec = LG.comparer_avec_et_sans_acquis({"constraints": ["MAX_2H"]}, {"id": "b"})
    assert sans["recalculs_evites"] == 0 and sans["contraintes_heritees"] == []
    assert avec["recalculs_evites"] > 0 and avec["contraintes_heritees"] == ["MAX_2H"]
