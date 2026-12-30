"""P1-REAL-USAGE-01 : Première exploitation métier du runtime canonique sur la réunification de Brody (M01 à M12)."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import obsidia_domain_translator_v0 as DT  # noqa: E402
import obsidia_p1_canonical_runtime_v1 as CR  # noqa: E402
import obsidia_p1_client_service_v1 as S  # noqa: E402
import obsidia_p1_resources_v1 as RES  # noqa: E402
import obsidia_product_structural_optimization_v1 as OPT  # noqa: E402
from test_p1_functional01_service_v1 import A, L  # noqa: E402


def test_m01_cli_service_expose_besoin_soumettre():
    proc = subprocess.run(
        [sys.executable, str(ROOT / "obsidia_p1_cli_v1.py"), "fonctions", "service", "operations"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    assert "besoin.soumettre" in proc.stdout
    assert "resultat.lire" in proc.stdout


def test_m03_a_m12_mission_brody_dans_runtime_canonique(tmp_path):
    # M03 : Requête conforme au contrat authentique OBSIDIA_PRODUCT_REQUEST_V1 (aucun contournement du traducteur)
    req_valide = {
        "schema": "OBSIDIA_PRODUCT_REQUEST_V1",
        "request_id": "brody-reunif-01",
        "domain": "obsidia_brody",
        "intent": "gouverner_reunification_brody",
        "operation": "PROPOSER_REUNIFICATION",
        "actor_ref": "actor:ada",
        "organization_ref": "org:alpha",
    }
    c1 = DT.canonicalize_product_request(req_valide)
    assert c1["status"] == "PRODUCT_REQUEST_CANDIDATE"
    assert c1["execution_authorized"] is False

    svc_dir = tmp_path / "svc_brody"
    svc = S.Service(svc_dir)
    L.etablir(svc, A)
    ada = svc.operateur(A, "actor:ada")

    soum = svc.appeler(ada, "besoin.soumettre", {
        "mission_ref": "brody:reunif:01",
        "besoin": req_valide,
        "finalites": ["GOUVERNER", "OPTIMISER", "CONSTRUIRE"],
    })["resultat"]
    assert soum["sorties"]["codex1"]["status"] == "PRODUCT_REQUEST_CANDIDATE"

    # M04–M10 : Graphe métier réel Brody exécuté et persisté dans Magasin
    noeuds = [
        {"id": "OBS_BRODY", "entrees": {"nb_sous_modules": 20, "branche": "obsidia/x138-native-convergence-20261215"}},
        {"id": "CARTO_CAPACITES", "entrees": {"surfaces": ["kernel", "cognition", "linguistic", "orchestration", "workflow", "adapters", "agents"]}},
        {"id": "RELATIONS_REUNIF", "entrees": {}},
        {"id": "OPT_SCENARIOS", "entrees": {}},
        {"id": "PLAN_RESOURCES", "entrees": {}},
        {"id": "PROP_GOUVERNANCE", "entrees": {}},
        {"id": "SEPARATION_EDUCATION", "entrees": {"chantier_separe": "education"}},
    ]
    liens = [
        {"from": "OBS_BRODY", "to": "CARTO_CAPACITES", "type": "DEPENDANCE_OBLIGATOIRE"},
        {"from": "CARTO_CAPACITES", "to": "RELATIONS_REUNIF", "type": "DEPENDANCE_OBLIGATOIRE"},
        {"from": "RELATIONS_REUNIF", "to": "OPT_SCENARIOS", "type": "DEPENDANCE_OBLIGATOIRE"},
        {"from": "OPT_SCENARIOS", "to": "PLAN_RESOURCES", "type": "DEPENDANCE_OBLIGATOIRE"},
        {"from": "PLAN_RESOURCES", "to": "PROP_GOUVERNANCE", "type": "DEPENDANCE_OBLIGATOIRE"},
        {"from": "OPT_SCENARIOS", "to": "PROP_GOUVERNANCE", "type": "DEPENDANCE_OBLIGATOIRE"},
    ]

    def h_opt(ent):
        cands = [
            OPT.make_candidate(candidate_id="S1_REUTILISATION_MAX", objective="reutiliser_existant", baseline={"metrics": {"risque": 5}}, transformation={"cible": "S1"}, resources=[], dependencies=[], constraints=[{"id": "no_break", "non_negotiable": True, "satisfied": True}], preserve=["acquis"], expected_effects={"risque": -2}, adverse_effects=[], validation_method="lecture_seule", rollback={}, provenance={"source": "brody"}),
            OPT.make_candidate(candidate_id="S2_FERMETURE_CRITIQUE", objective="fermer_dependances", baseline={"metrics": {"risque": 5}}, transformation={"cible": "S2"}, resources=[], dependencies=[], constraints=[{"id": "no_break", "non_negotiable": True, "satisfied": True}], preserve=["acquis"], expected_effects={"risque": -3}, adverse_effects=[], validation_method="lecture_seule", rollback={}, provenance={"source": "brody"}),
        ]
        tri = OPT.compare_candidates(cands, criteria=[{"id": "risque"}])
        return {"scenarios": [c["candidate_id"] for c in tri["candidates"]], "score": float(len(tri["candidates"]))}

    def h_res(ent):
        org_r = {"mission_extension": {"missions": [{"mission_ref": "m_b", "deadline_utc": "2026-12-30T12:00:00Z"}], "tasks": [{"task_ref": "t_b", "mission_ref": "m_b", "resource_refs": ["r_cpu"]}], "dependencies": [], "resource_observations": [{"resource_ref": "r_cpu", "valid_from_utc": "2026-12-30T09:00:00Z", "valid_to_utc": "2026-12-30T12:00:00Z", "capacity_value": 4.0, "capacity_unit": "h", "evidence_refs": ["obs:cpu"]}]}}
        pl = RES.placer(org_r, {"t_b": {"duree_h": 2.0, "origine": "SUPPOSEE", "ressources": {"r_cpu": {"quantite": 1.0, "unite": "h"}}}}, "2026-12-30T09:00:00Z")
        return {"etat_plan": pl["etat"], "score": 10.0}

    handlers = {
        "OBS_BRODY": lambda ent: {"nb_sous_modules": ent["nb_sous_modules"], "branche": ent["branche"]},
        "CARTO_CAPACITES": lambda ent: {"surfaces_observees": ent["surfaces"], "total_surfaces": len(ent["surfaces"])},
        "RELATIONS_REUNIF": lambda ent: {"complementaires": ent["CARTO_CAPACITES"]["total_surfaces"], "doublon_nominal_interdit": True},
        "OPT_SCENARIOS": h_opt,
        "PLAN_RESOURCES": h_res,
        "PROP_GOUVERNANCE": lambda ent: {"scenarios": ent["OPT_SCENARIOS"]["scenarios"], "resources": ent["PLAN_RESOURCES"]["etat_plan"], "execution_authorized": False},
        "SEPARATION_EDUCATION": lambda ent: {"statut": "SEPARE_NON_MELANGE", "chantier": ent["chantier_separe"]},
    }
    dag = CR.executer_graphe_dans_service(svc, ada, "brody:reunif:01", noeuds, liens, handlers)
    assert dag["mission_complete"] is True
    pid_1 = os.getpid()
    mag_path = str(svc.magasin.chemin)
    svc.fermer()

    # M11 : Reprise dans un nouveau processus isolé depuis Magasin (sans passage d'argument métier)
    p2 = CR.executer_etape_dans_processus_isole(svc_dir, mag_path, A, "brody:reunif:01", "COMPLEMENT_REPRISE", "PLAN_RESOURCES")
    assert p2["pid"] != pid_1
    assert p2["sortie_ecrite"]["score"] == 15.0

    # M12 : Actualisation sélective sur copie de laboratoire (branche SEPARATION_EDUCATION préservée)
    svc2 = S.Service(svc_dir, magasin=mag_path)
    ada2 = svc2.operateur(A, "actor:ada")
    rec = CR.invalider_et_recalculer_generique(svc2, ada2, "brody:reunif:01", "CARTO_CAPACITES", handlers, nouvelles_entrees={"surfaces": ["kernel", "cognition", "orchestration", "workflow", "adapters"]})
    assert "SEPARATION_EDUCATION" in rec["preserves"]
    assert rec["exec_counts"]["SEPARATION_EDUCATION"] == 1
    assert "PROP_GOUVERNANCE" in rec["recalcules"]
    svc2.fermer()
