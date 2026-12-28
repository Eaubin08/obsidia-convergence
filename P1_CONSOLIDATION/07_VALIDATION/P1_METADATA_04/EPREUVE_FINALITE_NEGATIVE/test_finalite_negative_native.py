"""Épreuve dédiée de la finalité négative C2/K1, sur le module NATIF obsidia_governed_apply_v0 (P1-METADATA-04).

Montage repris sans changement de S35_CONSOLIDATED : dépôt Git jetable, clé de laboratoire, PRE de qualification (production_authority=False).
Le programme écrit réellement la cible, le contrat de test échoue, POST répond non : la restauration et le reçu sont contrôlés sur le disque.
"""
import hashlib
import json
from pathlib import Path

import pytest
from c2_post import run_c2
from c2_world import make_world
from fixture_pre import signed_candidate  # noqa: F401

import obsidia_governed_apply_v0 as GA
import obsidia_governed_rollback_v0 as RB
import obsidia_kx108_decision_store as DS
from periphery.world_calls import ticket_store as TS
from sigma.tooling import governed_bounded_apply as K1

sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731


def _wal(w):
    d = w["repo"] / ".obsidia_wal"
    return sorted(d.iterdir()) if d.is_dir() else []


def _recus(w):
    base = K1._k1_wal_terminal_receipt_path(w["wal_data"]).parent
    return [p for p in base.glob("c2-negative-*.json")] if base.is_dir() else []


@pytest.fixture
def monde(tmp_path, signed_candidate, monkeypatch):  # noqa: F811
    monkeypatch.setattr(TS, "_DEFAULT_STORE", str(tmp_path / "tickets.jsonl"))
    monkeypatch.setattr(TS, "_DEFAULT_CONSUMED_STORE", str(tmp_path / "nonces.jsonl"))

    def faire(**k):
        w = make_world(tmp_path, signed_candidate, monkeypatch, recovery_profile=True, **{"failing_contract": True, **k})
        assert w["m"].GA is GA and Path(GA.__file__).name == "obsidia_governed_apply_v0.py"
        ecrits, vrai = [], K1._k1_physical_write_bytes

        def temoin(cible, contenu, *a, **k):                                 # témoin : la vraie primitive écrit ; il note le journal puis l'état du disque
            if "wal_data" not in w:
                w["wal_octets"] = _wal(w)[0].read_bytes()
                w["wal_data"] = json.loads(w["wal_octets"])
            r = vrai(cible, contenu, *a, **k)
            ecrits.append(sha(w["target_abs"].read_bytes()))
            return r
        monkeypatch.setattr(K1, "_k1_physical_write_bytes", temoin)
        w["ecrits"] = ecrits
        return w
    return faire


def test_restauration_physique_effective(monde, monkeypatch):
    w = monde()
    out = run_c2(w, monkeypatch)
    assert w["ecrits"][:1] == [w["sha_B"]], out                                  # la cible a réellement changé…
    assert w["target_abs"].read_bytes() == w["old"]                          # … puis est réellement revenue
    assert out["status"] == GA.GOVERNED_REMEDIATION_REJECTED_ROLLED_BACK, out
    assert out["kx108_post_gate"] in ("HOLD", "BLOCK") and not out.get("commit_review_eligible")


def test_recu_scelle_produit_coherent_et_journal_clos(monde, monkeypatch):
    w = monde()
    out = run_c2(w, monkeypatch)
    recus = _recus(w)
    assert len(recus) == 1, f"RECU_ABSENT ; journal restant : {[p.name for p in _wal(w)]}"
    r = json.loads(recus[0].read_text(encoding="utf-8"))
    disque = sha(w["target_abs"].read_bytes())
    rb = RB.load_rollback_result(out["rollback_result_id"], w["rbk"])
    post = DS.load_kx108_decision_record(out["kx108_post_decision_record_id"], w["post"])
    assert r["state"] == "POST_ROLLED_BACK" and r["restored_sha256"] == disque == w["sha_A"] == rb["observed_after_rollback_sha256"]
    assert r["expected_post_sha256"] == w["sha_B"] and r["rollback_result_hash"] == rb["rollback_result_hash"]
    assert r["post_decision_record_hash"] == post["decision_record_hash"] and r["post_gate"] == post["x108_gate"] in ("HOLD", "BLOCK")
    assert _wal(w) == []                                                     # opération close
    assert not K1._k1_wal_finality_receipt_present(w["wal_data"]) and not K1._k1_wal_terminal_receipt_present(w["wal_data"])      # jamais une finalité positive


def _rejeu(w):
    return GA._reconcile_c2_negative_terminal_wal(w["repo"], post_decision_store_dir=w["post"], rollback_result_dir=w["rbk"])


def _remettre_journal(w):
    d = w["repo"] / ".obsidia_wal"
    d.mkdir(exist_ok=True)
    f = d / f"wal_{w['wal_data']['proposal_id']}.json"
    f.write_bytes(w["wal_octets"])
    return f


def test_rejeu_du_recu_apres_interruption(monde, monkeypatch):
    """Journal authentique revenu après coup : le reçu suffit à clore de nouveau, sans rien réécrire."""
    w = monde()
    run_c2(w, monkeypatch)
    f = _remettre_journal(w)
    r = _rejeu(w)
    assert r["state"] == "RECONCILED", r
    assert not f.exists() and w["target_abs"].read_bytes() == w["old"] and w["ecrits"].count(w["sha_B"]) == 1


@pytest.mark.parametrize("cas", ["recu_modifie", "recu_supprime", "fichier_non_restaure", "resultat_modifie"])
def test_rejeu_refuse_une_fausse_restauration(monde, monkeypatch, cas):
    w = monde()
    out = run_c2(w, monkeypatch)
    recu = _recus(w)
    assert len(recu) == 1, "RECU_ABSENT"
    f = _remettre_journal(w)
    if cas == "recu_modifie":
        d = json.loads(recu[0].read_text(encoding="utf-8"))
        d["restored_sha256"] = w["sha_B"]
        recu[0].write_text(json.dumps(d), encoding="utf-8")
    elif cas == "recu_supprime":
        recu[0].unlink()
    elif cas == "fichier_non_restaure":
        w["target_abs"].write_bytes(w["new"])
    else:
        p = next(p for p in w["rbk"].rglob("*.json") if out["rollback_result_id"] in p.read_text(encoding="utf-8"))
        p.write_text(p.read_text(encoding="utf-8").replace(w["sha_A"], w["sha_B"]), encoding="utf-8")
    avant = w["target_abs"].read_bytes()
    assert _rejeu(w)["state"] == "HOLD" and f.exists() and w["target_abs"].read_bytes() == avant


def test_restauration_empechee_aucun_recu(monde, monkeypatch):
    """Le fichier est altéré par un tiers avant la restauration : ni reçu, ni annonce de restauration."""
    w = monde()
    vrai = GA._rollback_after_mutation

    def tiers(*a, **k):
        w["target_abs"].write_bytes(b"tiers\n")
        return vrai(*a, **k)
    monkeypatch.setattr(GA, "_rollback_after_mutation", tiers)
    out = run_c2(w, monkeypatch)
    assert out["status"] != GA.GOVERNED_REMEDIATION_REJECTED_ROLLED_BACK and out.get("rollback_required"), out
    assert _recus(w) == [] and _wal(w) and w["target_abs"].read_bytes() == b"tiers\n"


def test_echec_d_ecriture_du_recu_donne_une_quarantaine(monde, monkeypatch):
    w = monde()
    vrai = GA.os.open

    def panne(p, *a, **k):
        if "c2-negative-" in str(p):
            raise OSError("panne injectée")
        return vrai(p, *a, **k)
    monkeypatch.setattr(GA.os, "open", panne)
    out = run_c2(w, monkeypatch)
    assert out["status"] == GA.GOVERNED_REMEDIATION_APPLY_STATE_UNKNOWN_QUARANTINE and "NEGATIVE_FINALITY_UNCONFIRMED" in out["reason"], out
    assert w["target_abs"].read_bytes() == w["old"] and _wal(w)


def test_aucune_autorisation_supplementaire(monde, monkeypatch):
    w = monde()
    run_c2(w, monkeypatch)
    nonces = Path(TS._DEFAULT_CONSUMED_STORE).read_text(encoding="utf-8").splitlines()
    commis = [json.loads(x) for x in nonces if json.loads(x)["state"] == "COMMITTED"]
    assert len({x["ticket_id"] for x in commis}) == 1                        # un seul ticket, celui de l'écriture initiale
    pres = list(w["dc"].glob("*.json"))
    assert len(pres) == 1
    encore = run_c2(w, monkeypatch)                                          # même PRE présenté de nouveau
    assert encore["status"] in (GA.GOVERNED_REMEDIATION_APPLY_REJECTED_NO_MUTATION, GA.GOVERNED_REMEDIATION_APPLY_STATE_UNKNOWN_QUARANTINE) and w["target_abs"].read_bytes() == w["old"] and w["ecrits"].count(w["sha_B"]) == 1, encore


def test_une_operation_refusee_ne_bloque_pas_la_suivante(monde, monkeypatch):
    """Sans reçu, le journal reste ouvert et toute écriture gouvernée suivante est refusée pour cette seule raison."""
    w = monde()
    run_c2(w, monkeypatch)
    r = GA._recover_c2_k1_wal_before_apply(w["repo"], post_decision_store_dir=w["post"], rollback_result_dir=w["rbk"])
    assert r["ok"], r


def test_non_regression_finalite_positive(monde, monkeypatch):
    w = monde(failing_contract=False)
    out = run_c2(w, monkeypatch)
    assert out["status"] == GA.GOVERNED_REMEDIATION_KEPT_ELIGIBLE_FOR_HUMAN_COMMIT_REVIEW, out
    assert w["target_abs"].read_bytes() == w["new"] and _recus(w) == [] and _wal(w) == []
