"""Tests d'intégration P1-EXP-03 (Blocs A04-A10) : adaptateurs réels, couverture exhaustive, fidélité, ablations, E03 et Service P1."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import obsidia_udip_a04_a09_runner_v1 as RUNNER  # noqa: E402


def test_a04_real_software_and_formats():
    res = RUNNER.run_a04_software_and_formats()
    assert res["executes_avec_succes"] >= 10
    by_fam = {t["famille"]: t for t in res["essais"]}
    assert by_fam["API_OPENAPI"]["execute"] is True
    assert by_fam["PYTHON_AST"]["execute"] is True
    assert by_fam["GRAPHS_IR"]["execute"] is True
    assert by_fam["TRANSFORMATIONS_COMPOSITION"]["execute"] is True


def test_a05_exhaustive_operations_denominator():
    res = RUNNER.run_a05_exhaustive_operations()
    assert res["denominateur_packs_udip_v1"] == 12
    assert res["operations_traduites_udip_v1"] == 12
    assert res["packs_historiques_udip_v0"]["nombre_packs"] == 16


def test_a06_transformation_fidelity():
    res = RUNNER.run_a06_transformation_fidelity()
    assert len(res["essais"]) == 6
    for item in res["essais"]:
        assert item["champs_et_types_conserves"] is True


def test_a07_effective_influence_ablations():
    res = RUNNER.run_a07_ablations()
    assert len(res["ablations"]) == 4
    for ab in res["ablations"]:
        assert ab["influence_effective"] is True
        assert ab["gouvernance_intacte"] is True


def test_a08_e03_readonly_walkthrough():
    res = RUNNER.run_a08_e03_readonly_walkthrough()
    assert res["mode"] == "READ_ONLY"
    assert len(res["modules_analyses"]) == 3
    assert res["incompatibilite_detectee"]["status"] == "HOLD"
    assert res["proposition_amelioration_candidate"]["applied"] is False


def test_a09_service_p1_persistence_across_reopen(tmp_path: Path):
    res = RUNNER.run_a09_service_persistence(tmp_path)
    assert res["org_deposee"] is True
    assert res["mission_creee"] is True
    assert res["org_relue_apres_reouverture"] is True
    assert res["mission_relue_apres_reouverture"] is True
    assert res["preuves_verifier"] is True
    assert res["execution_authorized"] is False
