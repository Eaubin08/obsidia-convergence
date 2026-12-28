"""Qualifications COMPLÉMENTAIRES du binder selon le contrat natif ACTUEL (les deux tests historiques sont conservés, inchangés).

Contrat actuel : un PRE reconstructible est un PRE SANS mesures C132 ⇒ HOLD/RULELESS_VOTE_CANNOT_AUTHORIZE. Un reçu de succès avec mutation
ne peut donc pas reposer sur un PRE reconstructible. Ces tests ne retournent PAS un test positif en test négatif : ils qualifient ce que le
natif garantit aujourd'hui pour ce même reçu synthétique (preuves originales préservées : voir P1_G4O_AND_FAILURE_CLOSURE.md)."""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts"), str(ROOT / "tests"), str(Path(__file__).resolve().parent)]
import test_r12_r8_apply_patch_binder_stdlib_v1 as H  # noqa: E402


def _world():
    t = tempfile.TemporaryDirectory(prefix="obsidia-binder-contract-")
    env, stores, kx = H._synthetic_patch_evidence(Path(t.name))
    return t, Path(t.name), env, stores, kx


def test_reconstructible_pre_without_c132_measurements_is_hold_and_receipt_is_pre_dispatch_failure():
    t, base, env, stores, kx = _world()
    with t:
        integrity = H.R8.replay_action_evidence(env["action_evidence_id"], stores_base_dir=base)
        decision = H.DECISION.replay_governance_decision(env["action_evidence_id"], stores_base_dir=base)
        runtime = H.ObsidiaGovernanceRuntime()
        result = runtime.inspect_obsidure_r12_r8_outcome(
            action_evidence_id=env["action_evidence_id"], stores_base_dir=base,
            r10_inspection={"status": "OBSIDURE_R10_CANDIDATES_INSPECTED_READONLY", **H.REPAIR},
            prepared_repair={"repair_lineage": dict(H.REPAIR), "prepared_action": {"builder_lineage": dict(H.BUILDER), "v2_exec_id": env["session_ref"]["v2_exec_id"]}})
        # préconditions actuelles : PRE authentique, sans mesures C132 ⇒ HOLD
        assert kx["x108_gate"] == "HOLD" and kx["reason_code"] == "RULELESS_VOTE_CANNOT_AUTHORIZE"
        assert H.DS.verify_kx108_decision_record_authenticity(kx) == (True, None)
        channel = kx["canonical_envelope"]["raw_engine"]["rule_measurement_channel"]
        assert channel["status"] == "NOT_PROVIDED" and channel["measurement_count"] == 0
        # le binder reste reconstructible et la liaison est vérifiée (garantie conservée)
        assert integrity["binder_replay_status"] == "RECONSTRUCTED_MATCH" and integrity["replay_verdict"] == "VERIFIED"
        assert decision["binder_match"] == "YES" and decision["policy_identity_status"] == "MATCH"
        # un reçu qui prétend un succès avec mutation sur un PRE HOLD n'est PAS un succès : classé avant exécution, non autorisant
        assert result["derived_outcome_classification"] == "PRE_DISPATCH_FAILURE"
        assert result["execution_authorized"] is False and result["decision_authority"] == "KX108_ONLY"
        assert result["evidence_provenance_verified"] is False


def test_pre_with_c132_measurements_declares_binder_reconstruction_not_available():
    """Préconditions inverses : dès que le PRE porte des mesures C132, le replay refuse de prétendre reconstruire (INLINE_STATUS_ONLY)."""
    t, base, env, stores, kx = _world()
    with t:
        import json
        kx2 = json.loads(json.dumps(kx))
        kx2["canonical_envelope"]["raw_engine"]["rule_measurement_channel"] = {"status": "VALIDATED", "measurement_count": 3}
        kx2["decision_record_hash"] = H.DS.compute_kx108_decision_record_hash(kx2)
        H.DS._authenticate_decision_record(kx2, "run_and_persist_kx108_pre_execution_decision")
        (stores["kxpre"] / (kx2["decision_record_id"] + ".json")).write_text(json.dumps(kx2, sort_keys=True), encoding="utf-8")
        # la liaison du reçu (hash du PRE) change : le replay doit le dire, jamais reconstruire silencieusement
        r = H.R8.replay_action_evidence(env["action_evidence_id"], stores_base_dir=base)
        assert r["binder_replay_status"] != "RECONSTRUCTED_MATCH"
        assert r["replay_verdict"] != "VERIFIED"
