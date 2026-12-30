"""P1-USAGE-01 : tests ciblés (persistance, protection chantier actif, traducteur, propositions, contrat API/UI)."""
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import obsidia_p1_usage_pilot_v1 as UP  # noqa: E402
from apps.p1_governance_console.backend.api import create_app  # noqa: E402


def test_protection_chantier_actif_et_persistance(tmp_path):
    p = UP.PiloteUsage(tmp_path / "usage")
    assert p.etat()["chantier_actif"] == "C01_P1_GOUVERNANCE"
    with pytest.raises(UP.RefusUsage) as exc:
        p.changer_chantier_actif("C05_INTERFACE_RUST_UIR08", explicit_founder_action=False)
    assert exc.value.code == "ACTION_FONDATEUR_EXPLICITE_REQUISE"
    assert p.etat()["chantier_actif"] == "C01_P1_GOUVERNANCE"

    p.changer_chantier_actif("C05_INTERFACE_RUST_UIR08", explicit_founder_action=True)
    p2 = UP.PiloteUsage(tmp_path / "usage")
    assert p2.etat()["chantier_actif"] == "C05_INTERFACE_RUST_UIR08"


def test_traducteur_abstention_et_proposition_sans_autorite():
    abst = UP.traduire_besoin_reel({"titre": "", "description": "x"})
    assert abst["statut"] == "ABSTENTION_INFORMATION_INSUFFISANTE"
    assert abst["execution_authorized"] is False

    res = UP.traduire_besoin_reel({
        "id": "BESOIN_01",
        "titre": "Raccordement UI-R08",
        "classe": "qualification_raccordement",
        "chantier": "C05_INTERFACE_RUST_UIR08",
        "description": "Exposer les vues lecture/propositions sans autorité UI",
    })
    assert res["statut"] == "TRADUIT_EN_PROPOSITION"
    assert res["execution_authorized"] is False
    assert res["decision_authority"] == "KX108_ONLY"
    assert res["codex3"]["statut"] == "PROPOSITION_CANDIDATE_HOLD"


def test_propositions_et_dossier_transmission_sans_application_auto(tmp_path):
    props = UP.generer_propositions_optimisation([
        {"id": "obsidia-ui-r08-build08", "statut_observation": "OBSERVE", "chemin": "C:/x", "branche": "ui-r08", "dirty_count": 0},
        {"id": "obsidia-convergence-p1-build-repair", "statut_observation": "OBSERVE", "chemin": "C:/y", "branche": "codex1", "dirty_count": 532},
    ])
    assert len(props) == 2
    assert all(pr["appliquee"] is False and pr["execution_authorized"] is False for pr in props)

    p = UP.PiloteUsage(tmp_path / "usage")
    dos = p.preparer_dossier_transmission(
        "m1",
        instruction_originale="P1-USAGE-01",
        plan_directeur="01_PLAN_DIRECTEUR.md",
        etat_reel={"lot": "U06"},
        acquis=["U01"],
        sources=["git"],
        checkpoint={"U06": "FAIT"},
        limites=["READ_AND_PROPOSE"],
        prochaine_action="Validation Fondateur",
    )
    assert dos["envoi_automatique"] is False
    assert dos["invariants"]["KX108_ONLY"] is True


def test_contrat_api_usage_sans_autorite_ui(tmp_path):
    app = create_app(db_path=tmp_path / "console.db")
    client = TestClient(app)

    r1 = client.get("/api/p1/usage/summary")
    assert r1.status_code == 200
    assert r1.json()["execution_authorized"] is False
    assert r1.json()["invariants"]["FRONTEND_AUTHORITY"] == "NONE"

    r_refus = client.post("/api/p1/usage/active-project", json={"chantier_id": "C05_INTERFACE_RUST_UIR08", "explicit_founder_action": False})
    assert r_refus.status_code == 403

    r_ok = client.post("/api/p1/usage/active-project", json={"chantier_id": "C05_INTERFACE_RUST_UIR08", "explicit_founder_action": True})
    assert r_ok.status_code == 200
    assert r_ok.json()["chantier_actif"] == "C05_INTERFACE_RUST_UIR08"
    assert r_ok.json()["execution_authorized"] is False
