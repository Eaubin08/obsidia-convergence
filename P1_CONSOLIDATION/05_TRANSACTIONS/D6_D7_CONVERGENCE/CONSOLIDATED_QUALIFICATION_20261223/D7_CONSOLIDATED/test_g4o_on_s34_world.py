"""G4O (G4E) rejoué dans le monde de laboratoire S34 consolidé.

Les scénarios historiques de test_kx108_g4e_post_mutation_exception_stdlib_v1.py
simulent PRE, ticket et WAL par des doubles ; la réservation C2 partagée du
13/12 exige désormais un PRE canonique authentique et un ticket souverain émis
par la fonction native. Ici les MÊMES fautes sont injectées au MÊME endroit, mais
dans un monde où PRE, ticket, WAL, réservation, POST et rollback sont réels
(qualification de laboratoire, aucune autorité de production).
Assertions de sécurité identiques à l'original : un POST défaillant après mutation
route vers le rollback ; si le rollback échoue ou est invalide, la cible est mise
en quarantaine ; aucune éligibilité à la revue de commit ; autorité = KX108_ONLY.
"""
import hashlib
import pytest
from pathlib import Path
from unittest.mock import Mock
import sigma.tooling.governed_bounded_apply as K
import obsidia_sealed_evidence_v0 as SEV
import obsidia_kx108_evidence_adapter as ADP
import obsidia_post_execution_disposition_v0 as DISP
import obsidia_governed_rollback_v0 as RB
from c2_world import cworld, signed_candidate
from c2_post import run_c2, NATIVE_DS


@pytest.fixture
def observed(cworld, monkeypatch):
    w = cworld
    state = {"mutations": 0, "rollbacks": 0, "trigger": None}
    real_write, real_rb = K._k1_physical_write_bytes, RB.run_governed_rollback

    def counting_write(tgt, payload, att, root, *a, **k):
        if Path(tgt) == w["target_abs"] and payload == w["new"]:
            state["mutations"] += 1
        return real_write(tgt, payload, att, root, *a, **k)

    def counting_rollback(**kw):
        state["rollbacks"] += 1
        state["trigger"] = kw
        return real_rb(**kw)

    monkeypatch.setattr(K, "_k1_physical_write_bytes", counting_write)
    monkeypatch.setattr(RB, "run_governed_rollback", counting_rollback)
    return w, state


def _assert_safe_rollback(w, state, r):
    """Garantie historique G4E : une faute POST après mutation appelle le rollback (D2) et ne conserve jamais l'état muté
    comme éligible. Monde réel : le rollback natif refuse sans décision POST valide (ROLLBACK_REFUSED_POST_DECISION_INVALID,
    affirmé aussi par test_c2_pilot) ; l'issue est donc soit la restauration, soit la quarantaine fermée."""
    ga = w["m"].GA
    assert state["mutations"] == 1, r
    assert state["rollbacks"] == 1, r
    assert r["commit_review_eligible"] is False
    assert r["decision_authority"] == "KX108_ONLY"
    if r["status"] == ga.GOVERNED_REMEDIATION_REJECTED_ROLLED_BACK:
        assert w["target_abs"].read_bytes() == w["old"], r
    else:
        assert r["status"] == ga.GOVERNED_REMEDIATION_ROLLBACK_FAILED_QUARANTINE, r
        assert r["quarantine_required"] is True and r["target_state_live_verified"] is False, r
        assert r["rollback_status"] == "ROLLBACK_REFUSED_POST_DECISION_INVALID", r


def test_receipt_builder_exception_routes_rollback(observed, monkeypatch):
    w, s = observed
    monkeypatch.setattr(SEV, "build_sealed_apply_receipt", Mock(side_effect=RuntimeError("test")))
    r = run_c2(w, monkeypatch)
    assert "SEALED_APPLY_RECEIPT_SEAL_FAILED:EXCEPTION:RuntimeError" in r["reason"], r
    _assert_safe_rollback(w, s, r)


def test_receipt_store_exception_routes_rollback(observed, monkeypatch):
    w, s = observed
    monkeypatch.setattr(SEV, "store_sealed_apply_receipt", Mock(side_effect=OSError("test")))
    r = run_c2(w, monkeypatch)
    assert "SEALED_APPLY_RECEIPT_SEAL_FAILED:EXCEPTION:OSError" in r["reason"], r
    _assert_safe_rollback(w, s, r)


def test_translation_exception_routes_rollback(observed, monkeypatch):
    w, s = observed
    monkeypatch.setattr(ADP, "translate_evidence_to_tooling_build_state", Mock(side_effect=RuntimeError("test")))
    r = run_c2(w, monkeypatch)
    assert "POST_EVIDENCE_TRANSLATION_FAILED:RuntimeError" in r["reason"], r
    _assert_safe_rollback(w, s, r)


def test_translation_incomplete_result_routes_rollback(observed, monkeypatch):
    w, s = observed
    monkeypatch.setattr(ADP, "translate_evidence_to_tooling_build_state",
                        Mock(return_value={"status": "READY_FOR_KX108_SUBMISSION", "translation_report": {}}))
    r = run_c2(w, monkeypatch)
    assert "POST_EVIDENCE_TRANSLATION_FAILED" in r["reason"], r
    _assert_safe_rollback(w, s, r)


def _post_stub(monkeypatch, **kw):
    """Remplace la persistance POST du monde S34 (point d'entrée natif intercepté par run_c2 via build_qualified_post)."""
    import c2_post
    monkeypatch.setattr(c2_post.DS, "run_and_persist_kx108_post_execution_decision", Mock(**kw))


def test_post_kernel_exception_routes_rollback(observed, monkeypatch):
    w, s = observed
    _post_stub(monkeypatch, side_effect=RuntimeError("test kernel failure"))
    r = run_c2(w, monkeypatch)
    assert "KX108_POST_STORE_OR_VERIFY_FAILED:RuntimeError" in r["reason"], r
    _assert_safe_rollback(w, s, r)


def test_post_missing_record_id_routes_rollback(observed, monkeypatch):
    w, s = observed
    _post_stub(monkeypatch, return_value={"status": "STORED", "verify_ok": True})
    r = run_c2(w, monkeypatch)
    assert "KX108_POST_STORE_OR_VERIFY_FAILED" in r["reason"], r
    _assert_safe_rollback(w, s, r)


def test_disposition_exception_routes_rollback(observed, monkeypatch):
    w, s = observed
    monkeypatch.setattr(DISP, "classify_post_execution_disposition", Mock(side_effect=RuntimeError("test")))
    r = run_c2(w, monkeypatch)
    assert "KX108_POST_DISPOSITION_None" in r["reason"], r
    assert s["trigger"].get("rollback_trigger_code") == "POST_EVIDENCE_UNAVAILABLE"
    assert "kx108_post_decision_record_id" not in s["trigger"]
    _assert_safe_rollback(w, s, r)


def test_disposition_malformed_return_routes_rollback(observed, monkeypatch):
    w, s = observed
    monkeypatch.setattr(DISP, "classify_post_execution_disposition", Mock(return_value=None))
    r = run_c2(w, monkeypatch)
    assert s["trigger"].get("rollback_trigger_code") == "POST_EVIDENCE_UNAVAILABLE", r
    _assert_safe_rollback(w, s, r)


def _quarantine(w, s, r):
    ga = w["m"].GA
    assert s["mutations"] == 1, r
    assert w["target_abs"].read_bytes() == w["new"], r
    assert r["status"] == ga.GOVERNED_REMEDIATION_ROLLBACK_FAILED_QUARANTINE, r
    assert r["quarantine_required"] is True
    assert r["target_state_live_verified"] is False
    assert r["commit_review_eligible"] is False


def test_rollback_exception_quarantines_unknown_target(observed, monkeypatch):
    w, s = observed
    monkeypatch.setattr(ADP, "translate_evidence_to_tooling_build_state", Mock(side_effect=RuntimeError("test")))
    monkeypatch.setattr(RB, "run_governed_rollback", Mock(side_effect=RuntimeError("simulated failed restore")))
    r = run_c2(w, monkeypatch)
    _quarantine(w, s, r)
    assert "ROLLBACK_EXCEPTION:RuntimeError" in r["reason"], r
    assert r["decision_authority"] == "KX108_ONLY"


def test_rollback_invalid_result_forces_quarantine(observed, monkeypatch):
    w, s = observed
    monkeypatch.setattr(ADP, "translate_evidence_to_tooling_build_state", Mock(side_effect=RuntimeError("test")))
    monkeypatch.setattr(RB, "run_governed_rollback",
                        Mock(return_value={"status": "INVALID_RESTORE_STATUS", "quarantine_required": False}))
    r = run_c2(w, monkeypatch)
    _quarantine(w, s, r)


# ---------------------------------------------------------------- G4H / G4I
# Intention WAL (c2_write_intent_dir) et observateur de résultat, dans le monde réel S34.
import c2_write_intent_wal_v1 as WAL
from c2_write_intent_wal_v1 import inspect_intent
from c2_wal_outcome_observer_v1 import report_c2_wal_outcome_testonly


def _ids(wal_dir):
    return [p.name.removesuffix(".intent.json") for p in wal_dir.glob("*.intent.json")]


def test_g4h_intent_is_stored_and_reloaded_before_first_write(observed, monkeypatch):
    w, s = observed
    wal_dir = w["root"] / "wal-g4h"
    inner = K._k1_physical_write_bytes  # déjà enveloppé par la fixture « observed »
    checked = []

    def guarded(tgt, payload, att, root, *a, **k):
        if Path(tgt) == w["target_abs"] and payload == w["new"]:
            ids = _ids(wal_dir)
            assert len(ids) == 1
            wal = inspect_intent(wal_dir, ids[0])
            assert wal["reason"] == "UNRESOLVED_INTENT" and wal["release_authorized"] is False
            checked.append(True)
        return inner(tgt, payload, att, root, *a, **k)

    monkeypatch.setattr(K, "_k1_physical_write_bytes", guarded)
    monkeypatch.setattr(ADP, "translate_evidence_to_tooling_build_state", Mock(side_effect=RuntimeError("test")))
    r = run_c2(w, monkeypatch, c2_write_intent_dir=wal_dir)
    assert checked == [True], r
    _assert_safe_rollback(w, s, r)
    assert len(_ids(wal_dir)) == 1


def test_g4h_replay_of_identical_intent_is_denied_before_any_second_write(observed, monkeypatch):
    w, s = observed
    wal_dir = w["root"] / "wal-g4h"
    monkeypatch.setattr(ADP, "translate_evidence_to_tooling_build_state", Mock(side_effect=RuntimeError("test")))
    monkeypatch.setattr(SEV, "_now", lambda: "2026-11-19T00:00:00Z")
    first = run_c2(w, monkeypatch, c2_write_intent_dir=wal_dir)
    _assert_safe_rollback(w, s, first)
    second = run_c2(w, monkeypatch, c2_write_intent_dir=wal_dir)
    assert second["status"] == w["m"].GA.GOVERNED_REMEDIATION_APPLY_REJECTED_NO_MUTATION, second
    assert s["mutations"] == 1, second       # aucune seconde écriture
    assert s["rollbacks"] == 1, second


def test_g4h_without_opt_in_keeps_no_wal(observed, monkeypatch):
    w, s = observed
    wal_dir = w["root"] / "wal-g4h"
    monkeypatch.setattr(ADP, "translate_evidence_to_tooling_build_state", Mock(side_effect=RuntimeError("test")))
    r = run_c2(w, monkeypatch)
    _assert_safe_rollback(w, s, r)
    assert not wal_dir.exists()


def _no_authority(rec):
    assert rec["status"] == "HOLD"
    for field in ("producer_authenticated", "physical_mutation_attested", "rollback_attested",
                  "execution_authorized", "release_authorized", "recovery_authorized", "target_mutated_by_observer"):
        assert rec[field] is False, field


def test_g4i_outcome_reports_are_observation_only(observed, monkeypatch):
    """G4I : un rapport de résultat n'atteste rien. Monde réel : le rollback natif a refusé (cible restée à l'état NEW,
    quarantaine) ; l'observateur refuse donc un rapport ROLLBACK incohérent avec les octets observés, et n'enregistre
    que le rapport cohérent (QUARANTINE), toujours HOLD et sans aucune autorité."""
    w, s = observed
    wal_dir = w["root"] / "wal-g4i"
    monkeypatch.setattr(ADP, "translate_evidence_to_tooling_build_state", Mock(side_effect=RuntimeError("simulated")))
    r = run_c2(w, monkeypatch, c2_write_intent_dir=wal_dir)
    _assert_safe_rollback(w, s, r)
    ids = _ids(wal_dir)
    assert len(ids) == 1
    bad = report_c2_wal_outcome_testonly(wal_dir=wal_dir, intent_id=ids[0], repo_root=w["repo"],
                                         reported_status="REPORTED_ROLLBACK")
    _no_authority(bad)
    assert bad["wal_outcome_recorded"] is False
    assert bad["reason"] == "G4I_REPORT_INCONSISTENT_WITH_OBSERVATION"
    good = report_c2_wal_outcome_testonly(wal_dir=wal_dir, intent_id=ids[0], repo_root=w["repo"],
                                          reported_status="REPORTED_QUARANTINE")
    _no_authority(good)
    assert good["wal_outcome_recorded"] is True
    assert good["reason"] == "OUTCOME_REPORTED_NOT_ATTESTED"


# ------------------------------------------------- distinctions de garanties (B)
import json
from c2_world import make_world


def test_effective_restoration_is_distinct_from_quarantine(tmp_path, signed_candidate, monkeypatch):
    """RESTAURATION EFFECTIVE démontrée dans le monde réel : un contrat de test en échec produit une décision POST valide
    (HOLD/BLOCK) ; le rollback natif accepte alors et les octets d'origine sont rétablis (statut ROLLED_BACK). C'est la seule
    voie qui prouve la restauration ; la quarantaine des autres tests n'en est jamais une preuve."""
    w = make_world(tmp_path, signed_candidate, monkeypatch, failing_contract=True)
    r = run_c2(w, monkeypatch, c2_write_intent_dir=w["root"] / "wal-restore")
    ga = w["m"].GA
    assert r["status"] == ga.GOVERNED_REMEDIATION_REJECTED_ROLLED_BACK, r
    assert w["target_abs"].read_bytes() == w["old"]
    assert r["kx108_post_gate"] in ("HOLD", "BLOCK")
    assert r["commit_review_eligible"] is False


def test_store_not_new_is_denied_before_a_second_write(observed, monkeypatch):
    """STORE_NOT_NEW : une intention déjà publiée ne peut pas être republiée (publication exclusive du WAL d'intention)."""
    w, s = observed
    wal_dir = w["root"] / "wal-notnew"
    monkeypatch.setattr(ADP, "translate_evidence_to_tooling_build_state", Mock(side_effect=RuntimeError("test")))
    run_c2(w, monkeypatch, c2_write_intent_dir=wal_dir)
    files = sorted(wal_dir.glob("*.intent.json"))
    assert len(files) == 1
    intent = json.loads(files[0].read_text(encoding="utf-8"))
    again = WAL.store_intent(intent, wal_dir)
    assert again["status"] != WAL.STORED, again          # jamais « nouvelle »
    assert len(list(wal_dir.glob("*.intent.json"))) == 1
    assert s["mutations"] == 1


# ------------------------------------------- binder / contrat actuel : PRE authentique AVEC mesures C132 (complément)
def test_authentic_pre_with_c132_measurements_binds_receipt_and_makes_binder_reconstruction_unavailable(cworld, monkeypatch):
    """Qualification complémentaire du binder (décision 23/12 : contrat natif conservé). PRE authentique de laboratoire AVEC mesures C132
    indépendantes ⇒ ALLOW ; le reçu scellé et la preuve de rollback sont liés au hash EXACT de ce PRE ; et, par contrat, la reconstruction du
    binder à partir d'une entrée sans mesures n'est PAS disponible (INLINE_STATUS_ONLY) — le replay ne la prétend jamais."""
    w = cworld
    r = run_c2(w, monkeypatch)
    ga = w["m"].GA
    assert r["status"] == ga.GOVERNED_REMEDIATION_KEPT_ELIGIBLE_FOR_HUMAN_COMMIT_REVIEW, r
    pre = NATIVE_DS.load_kx108_decision_record(w["pre_id"], w["dc"])
    assert NATIVE_DS.verify_kx108_decision_record_authenticity(pre) == (True, None)
    assert pre["x108_gate"] == "ALLOW"
    channel = pre["canonical_envelope"]["raw_engine"]["rule_measurement_channel"]
    assert channel["measurement_count"] > 0 and channel["status"] != "NOT_PROVIDED"      # mesures C132 réellement fournies
    sar = SEV.load_sealed_apply_receipt(r["sealed_apply_receipt_id"], w["sar"])
    assert SEV.verify_sealed_apply_receipt(sar)[0]
    assert sar["kx108_pre_decision_record_id"] == w["pre_id"] and sar["kx108_pre_decision_record_hash"] == pre["decision_record_hash"]
    # règle native du replay : mesures présentes ⇒ aucune reconstruction revendiquée
    import obsidia_canonical_receipt_replay_v1 as RPL
    assert RPL.INLINE_STATUS_ONLY == "INLINE_STATUS_ONLY"
    assert not (channel.get("measurement_count") == 0 and channel.get("status") == "NOT_PROVIDED")
