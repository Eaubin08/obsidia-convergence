"""P1-USAGE-02 : tests bout-en-bout (U11-U18) sur les organes natifs, API/cockpit et continuité."""
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import obsidia_p1_usage_pilot_v1 as UP  # noqa: E402
from apps.p1_governance_console.backend.api import create_app  # noqa: E402
from test_p1_functional01_service_v1 import A, L, M, S  # noqa: E401


def test_u11_cartographie_et_distinction_dirty():
    carto = UP.charger_cartographie()
    ids = {p["id"] for p in carto["projects"]}
    assert {"p1", "brody", "uwg", "world-physique", "millenaire", "application"} <= ids

    obs = UP.observer_chantier_git("OBSIDIA_CONSOLIDATION_P1_TMP", ROOT.parents[1], deja_sauvegardes=0)
    assert obs["statut_observation"] == "OBSERVE"
    assert "modifies_suivis" in obs and "non_suivis" in obs and "ignores" in obs


def test_u14_continuite_native_service_sans_duplication(tmp_path):
    svc = S.Service(tmp_path / "svc")
    L.etablir(svc, A)
    lab = L.Laboratoire(svc)
    ada = svc.appelant(lab.session(A, "actor:ada"))
    svc.appeler(ada, "mission.creer", {"mission_ref": M, "workflow": L.workflow_simple()})
    svc.fermer()

    svc2 = S.Service(tmp_path / "svc", magasin=svc.magasin.chemin)
    lab.s = svc2
    ada2 = svc2.appelant(lab.session(A, "actor:ada"))
    j = svc2.appeler(ada2, "preuves.journal")["resultat"]
    assert len(j) >= 2
    svc2.fermer()


def test_u15_u16_traducteur_udip_et_optimisation_native():
    res = UP.traduire_besoin_reel({
        "id": "B_U15",
        "titre": "Raccordement cockpit",
        "classe": "qualification_raccordement",
        "chantier": "p1",
        "source": "OBSIDIA_CONSOLIDATION_P1_TMP",
        "description": "Valider l'operation UDIP PROPOSER_RACCORD et composer les contraintes",
    })
    assert res["statut"] == "TRADUIT_PAR_MOTEURS_NATIFS"
    assert res["etapes_natives"][0]["fonction_appelee"] == "translate_udip_operation"
    assert res["etapes_natives"][0]["sortie_native_statut"] in ("PRODUCT_REQUEST_CANDIDATE", "HOLD")
    assert res["etapes_natives"][1]["fonction_appelee"] == "compose_constraints"
    assert res["execution_authorized"] is False

    opt = UP.analyser_optimisation_native([
        {"id": "p1", "statut_observation": "OBSERVE", "chemin": "C:/x", "date_observation": "2026-12-30T00:00:00Z", "modifies_suivis": 2, "non_suivis": 3, "ignores": 1, "deja_sauvegardes_ref": 0, "conservation_inconnue": 5}
    ])
    assert opt["fonction_appelee"] == "analyze_structure"
    assert opt["analyse_native"]["status"] == "ANALYZED"
    assert opt["propositions"][0]["appliquee"] is False


def test_u18_parcours_cockpit_et_refus(tmp_path):
    app = create_app(db_path=tmp_path / "console.db")
    client = TestClient(app)

    assert client.get("/usage").status_code == 200
    assert client.get("/api/p1/usage/summary").json()["chantier_actif"] == "p1"
    assert client.post("/api/p1/usage/projects", json={"id": "chantier_demo", "name": "Chantier Demo"}).status_code == 200
    assert client.post("/api/p1/usage/active-project", json={"chantier_id": "chantier_demo", "explicit_founder_action": False}).status_code == 403
    assert client.get("/api/p1/usage/summary").json()["chantier_actif"] == "p1"

    r_tr = client.post("/api/p1/usage/translate", json={"titre": "Besoin", "classe": "reunification_fonctionnelle", "description": "Test UDIP"})
    assert r_tr.status_code == 200 and r_tr.json()["execution_authorized"] is False

    r_ho = client.post("/api/p1/usage/handoff", json={"mission_id": "m1", "instruction_originale": "U18", "plan_directeur": "USAGE-02", "prochaine_action": "Revue"})
    assert r_ho.status_code == 200 and r_ho.json()["envoi_automatique"] is False
