"""Épreuve R8/R12 (P1-METADATA-04). Fiches synthétiques en dossiers temporaires, signées par le signataire natif avec une clé éphémère : aucune décision réelle, aucune autorité."""
import json

import pytest
import r8_b3_fixture_upstream as F

import obsidia_canonical_receipt_envelope_v1 as CRE
import obsidia_canonical_receipt_replay_v1 as RPL
import obsidia_kx108_decision_store as DS

PRODUCTEUR = "run_and_persist_kx108_pre_execution_decision"


@pytest.fixture
def signe(monkeypatch):
    """La fixture du 19/11 précède l'authentification du 25/11 (c21203a) : on ajoute ce que tout PRE porte aujourd'hui, rien d'autre."""
    vrai = DS.store_kx108_decision_record

    def ranger(rec, d, *a, **k):
        rec["canonical_envelope"] = {**rec["canonical_envelope"], **{c: rec[c] for c in DS._ENVELOPE_COHERENCE_FIELDS}}
        rec["decision_record_hash"] = DS.compute_kx108_decision_record_hash(rec)
        DS._authenticate_decision_record(rec, PRODUCTEUR)
        return vrai(rec, d, *a, **k)
    monkeypatch.setattr(DS, "store_kx108_decision_record", ranger)


# ── les corps historiques, inchangés, sur des fiches signées ──
def test_corps_historique_issues(signe, tmp_path):
    F.test_replays_success_noop_negative_and_uncertain_outcomes(tmp_path)


def test_corps_historique_piece_absente(signe, tmp_path):
    F.test_missing_artifact_is_incomplete_not_tampered(tmp_path)


def test_corps_historique_r12_limites(signe):
    import integration.test_obsidure_r12_r8_canonical_stdlib_v1 as R12
    t = R12.ObsidureR12R8ReadOnly("test_real_r8_complete_fixture_with_binder_limits_stays_on_hold")
    t.setUp()
    try:
        t.test_real_r8_complete_fixture_with_binder_limits_stays_on_hold()
    finally:
        t.doCleanups()


# ── le durcissement reste entier ──
def test_fiche_non_signee_refusee(tmp_path):
    env, _ = F._store_envelope(tmp_path / "s")
    r = F._replay(env, tmp_path)
    assert r["replay_verdict"] == RPL.VERDICT_CONFLICTING and r["evidence_conflicts"] == ["DECISION_RECORD_NOT_AUTHENTICATED"]


@pytest.mark.parametrize("cas", ["autre_cle", "contenu"])
def test_fiche_falsifiee_refusee(signe, tmp_path, monkeypatch, cas):
    env, stores = F._store_envelope(tmp_path / "s")
    if cas == "autre_cle":
        monkeypatch.setattr(DS, "_kernel_key", lambda k: b"autre cle de laboratoire" * 2)
    else:
        p = next(stores["kxpre"].glob("*.json"))
        d = json.loads(p.read_text(encoding="utf-8"))
        d["reason_code"] = "FAUX"
        d["decision_record_hash"] = DS.compute_kx108_decision_record_hash(d)
        p.write_text(json.dumps(d), encoding="utf-8")
    r = F._replay(env, tmp_path)
    assert r["KX108_ref_valid"] == RPL.NO and r["replay_verdict"] in (RPL.VERDICT_TAMPERED, RPL.VERDICT_CONFLICTING)


# ── garantie manquante : exécuté sans ALLOW ──
@pytest.mark.parametrize("porte", ["HOLD", "BLOCK"])
def test_execution_declaree_malgre_un_refus_est_un_conflit(signe, tmp_path, porte):
    env, _ = F._store_envelope(tmp_path / "s", gate=porte)                   # verdict HOLD ou BLOCK, mais « exécuté, muté, succès »
    r = F._replay(env, tmp_path)
    assert r["KX108_ref_valid"] == RPL.YES                                    # la fiche est authentique : c'est le reçu qui se contredit
    assert "EXECUTION_WITHOUT_KX108_ALLOW" in r["evidence_conflicts"] and r["replay_verdict"] == RPL.VERDICT_CONFLICTING


def test_execution_sans_aucune_decision_est_un_conflit(signe, tmp_path):
    env, _ = F._store_envelope(tmp_path / "s", include_kx=False)
    assert "EXECUTION_WITHOUT_KX108_ALLOW" in F._replay(env, tmp_path)["evidence_conflicts"]


@pytest.mark.parametrize("porte, issue", [("HOLD", CRE.OUTCOME_KX108_HOLD), ("BLOCK", CRE.OUTCOME_KX108_BLOCK)])
def test_refus_reellement_non_execute_reste_verifie(signe, tmp_path, porte, issue):
    env, _ = F._store_envelope(tmp_path / "s", outcome=issue, mutation=False, gate=porte)
    r = F._replay(env, tmp_path)
    assert r["replay_verdict"] == RPL.VERDICT_VERIFIED_WITH_LIMITS and r["evidence_conflicts"] == []


def test_r12_ne_dit_plus_echec_avant_envoi_pour_une_action_envoyee():
    import integration.test_r12_r8_apply_patch_binder_stdlib_v1 as R12
    t = R12.R12R8ApplyPatchBinderTest("test_real_binder_reconstructs_but_policy_coverage_stays_limited")
    t.setUp()
    try:
        assert t.env["authorization"]["kx108_verdict"] == "HOLD" and t.env["execution"]["physical_effect_dispatched"] is True      # le montage lui-même est contradictoire
        r = t._replay_r12()
        t._assert_no_authority(r)
        assert (r["derived_outcome_classification"], r["recommendation"]) == ("EVIDENCE_TAMPERED", "STOP_BLOCKED")
    finally:
        t.doCleanups()
