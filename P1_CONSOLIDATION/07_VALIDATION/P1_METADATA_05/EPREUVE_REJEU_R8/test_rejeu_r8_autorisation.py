"""Rejeu R8 (P1-METADATA-05) : un reçu ne doit jamais être VERIFIED si l'effet déclaré n'a pas l'autorisation exacte qu'il invoque.

Fiches synthétiques, dossiers temporaires, signataire natif et clé éphémère. Chaque pièce est authentique : seule leur combinaison est fausse. Aucune décision réelle.
Les règles attendues sont celles que le noyau natif applique déjà avant KX108_POST (run_and_persist_kx108_post_decision) : phase PRE, même exécution, même enfant, même contrat, ALLOW.
"""
import json

import pytest
import r8_b3_fixture_upstream as F

import obsidia_batch_execution as E
import obsidia_canonical_receipt_envelope_v1 as CRE
import obsidia_canonical_receipt_replay_v1 as RPL
import obsidia_kx108_decision_store as DS

VERIFIES = (RPL.VERDICT_VERIFIED, RPL.VERDICT_VERIFIED_WITH_LIMITS)
APRES = "2099-01-01T00:00:00+00:00"


@pytest.fixture
def monter(monkeypatch, tmp_path):
    """Chaîne de pièces complète et signée ; `kx` et `approbation` altèrent une pièce AVANT sa signature, `recu` altère le reçu avant son empreinte."""
    vrai, vraie = DS.store_kx108_decision_record, E.store_approval_artifact
    construire = CRE.build_canonical_receipt_envelope

    def faire(*, kx=None, approbation=None, recu=None, nom="s", **k):
        def ranger(rec, d, *a, **q):
            rec.update(kx or {})
            rec["canonical_envelope"] = {**rec["canonical_envelope"], **{c: rec[c] for c in DS._ENVELOPE_COHERENCE_FIELDS}}
            rec["decision_record_hash"] = DS.compute_kx108_decision_record_hash(rec)
            DS._authenticate_decision_record(rec, "run_and_persist_kx108_pre_execution_decision")
            return vrai(rec, d, *a, **q)

        def approuver(rec, d):
            rec.update(approbation or {})
            rec["approval_record_hash"] = E.compute_approval_record_hash(rec)
            return vraie(rec, d)
        monkeypatch.setattr(DS, "store_kx108_decision_record", ranger)
        monkeypatch.setattr(E, "store_approval_artifact", approuver)
        monkeypatch.setattr(CRE, "build_canonical_receipt_envelope", lambda **q: construire(**{**q, **(recu(q) if recu else {})}))
        env, magasins = F._store_envelope(tmp_path / nom, **k)
        return RPL.replay_action_evidence(env["action_evidence_id"], stores_base_dir=tmp_path / nom), env, magasins
    return faire


def refuse(r, code=None):
    assert r["replay_verdict"] not in VERIFIES, r
    assert code is None or code in r["evidence_conflicts"], r["evidence_conflicts"]


# ── rejeu légitime, absence d'effet, refus légitime : restent vérifiables ──
@pytest.mark.parametrize("issue, mutation, porte", [(CRE.OUTCOME_SUCCESS, True, "ALLOW"), (CRE.OUTCOME_NOOP, False, "ALLOW"), (CRE.OUTCOME_KX108_BLOCK, False, "BLOCK"), (CRE.OUTCOME_KX108_HOLD, False, "HOLD"), (CRE.OUTCOME_TOCTOU_ABORTED, False, "ALLOW")])
def test_legitime(monter, issue, mutation, porte):
    r, _, _ = monter(outcome=issue, mutation=mutation, gate=porte)
    assert r["replay_verdict"] in VERIFIES and r["evidence_conflicts"] == [] and r["KX108_ref_valid"] == RPL.YES


def test_rejouer_deux_fois_ne_change_rien(monter, tmp_path):
    r, env, _ = monter()
    assert r == RPL.replay_action_evidence(env["action_evidence_id"], stores_base_dir=tmp_path / "s")


# ── effet sans ALLOW ──
@pytest.mark.parametrize("porte", ["HOLD", "BLOCK"])
def test_effet_sans_allow(monter, porte):
    refuse(monter(gate=porte)[0], "EXECUTION_WITHOUT_KX108_ALLOW")


def test_executant_appele_sans_allow_meme_sans_effet(monter):
    refuse(monter(outcome=CRE.OUTCOME_NOOP, mutation=False, gate="HOLD")[0], "EXECUTION_WITHOUT_KX108_ALLOW")


def test_decision_d_une_autre_phase(monter):
    refuse(monter(kx={"decision_phase": "POST_EXECUTION"})[0])


def test_effet_sans_decision(monter):
    refuse(monter(include_kx=False)[0], "EXECUTION_WITHOUT_KX108_ALLOW")


def test_effet_sans_approbation(monter):
    refuse(monter(include_approval=False, include_kx=False)[0])


@pytest.mark.parametrize("champs", [{"physical_effect_dispatched": False}, {"mutation_performed": False}])
def test_effet_cache_dans_un_seul_des_deux_volets(monter, champs):
    """L'état réalisé dit « aucun effet », le volet d'exécution dit le contraire."""
    refuse(monter(gate="HOLD", recu=lambda q: {"realized_state": {**q["realized_state"], "physical_effect_dispatched": False, "mutation_performed": False}, "execution": {**q["execution"], "physical_effect_dispatched": True, "mutation_performed": True, **champs}})[0])


# ── ALLOW authentique, mais qui n'est pas celui de cette action ──
@pytest.mark.parametrize("champs, code", [
    ({"child_execution_id": "chd-autre"}, "KX108_PRE_CHILD_ID_MISMATCH"),
    ({"batch_execution_id": "v2x-autre", "pre_execution_context_id": "v2x-autre"}, "KX108_PRE_BATCH_ID_MISMATCH"),
    ({"test_contract_hash": "0" * 16}, "KX108_PRE_TEST_CONTRACT_HASH_MISMATCH"),
    ({"pre_execution_context_record_hash": "0" * 64}, "KX108_PRE_CONTEXT_HASH_MISMATCH"),
    ({"execution_authority_hash": "0" * 64}, "KX108_BINDING_MISMATCH"),
    ({"approval_id": "apv-autre"}, "KX108_BINDING_MISMATCH"),
])
def test_allow_non_correspondant(monter, champs, code):
    refuse(monter(kx=champs)[0], code)


def test_allow_posterieur_n_autorise_pas_avant_coup(monter):
    refuse(monter(kx={"created_at": APRES})[0], "KX108_DECISION_AFTER_RECEIPT")


def test_approbation_posterieure_a_la_decision(monter):
    refuse(monter(approbation={"created_at": APRES})[0], "APPROVAL_AFTER_KX108_DECISION")


# ── autorisation expirée, retirée ou inconnue ──
@pytest.mark.parametrize("statut", ["EXPIRED", "REVOKED", "REJECTED"])
def test_approbation_plus_valable(monter, statut):
    refuse(monter(approbation={"approval_status": statut})[0], "EXECUTION_WITHOUT_VALID_APPROVAL")


def test_echeance_portee_par_le_recu(monter):
    """`expires_at` : nom natif du ticket souverain. L'heure d'exécution n'est pas portée par le reçu : entre la décision et le reçu, rien n'est prouvé."""
    avec = lambda t: lambda q: {"authorization": {**q["authorization"], "expires_at": t}}  # noqa: E731
    refuse(monter(recu=avec("2026-10-07T00:00:01+00:00"))[0], "AUTHORIZATION_EXPIRED_BEFORE_DECISION")
    refuse(monter(nom="s2", recu=avec("illisible"))[0], "AUTHORIZATION_EXPIRY_UNREADABLE")
    r = monter(nom="s3", recu=avec("2026-10-07T00:00:03+00:00"))[0]
    assert r["replay_verdict"] == RPL.VERDICT_INCOMPLETE and "EXECUTION_TIME_WITHIN_VALIDITY_NOT_PROVEN" in r["evidence_missing"]
    r = monter(nom="s4", recu=avec(APRES))[0]
    assert r["replay_verdict"] in VERIFIES and r["authorization_expiry"] == "WITHIN_VALIDITY"


def test_echeance_absente_est_dite(monter):
    assert monter()[0]["authorization_expiry"] == "NOT_CARRIED_BY_RECEIPT"


# ── reçu altéré ──
@pytest.mark.parametrize("recalcul", [False, True])
def test_recu_altere(monter, tmp_path, recalcul):
    """Avec empreinte recalculée, le HOLD maquillé en ALLOW est démenti par la fiche signée."""
    _, env, m = monter(gate="HOLD")
    p = m["receipts"] / f"{env['action_evidence_id']}.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    d["authorization"]["kx108_verdict"] = "ALLOW"
    if recalcul:
        d["envelope_hash"] = CRE.compute_envelope_hash(d)
    p.write_text(json.dumps(d), encoding="utf-8")
    refuse(RPL.replay_action_evidence(env["action_evidence_id"], stores_base_dir=tmp_path / "s"), "KX108_BINDING_MISMATCH" if recalcul else "ENVELOPE_HASH_MISMATCH")
