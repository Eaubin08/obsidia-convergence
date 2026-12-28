"""Finalité négative C2/K1 coupée ENTRE deux étapes, puis reprise par le mécanisme natif (P1-FUNCTIONAL-01).

La coupure est une BaseException : aucun `except Exception` du module ne la rattrape, comme pour un processus tué. Clé de laboratoire, dépôt jetable.
"""
import json
from pathlib import Path

import pytest
from c2_post import run_c2
from fixture_pre import signed_candidate  # noqa: F401
from test_finalite_continuite import _seconde
from test_finalite_negative_native import _recus, _wal, monde, sha  # noqa: F401

import obsidia_governed_apply_v0 as GA
from periphery.world_calls import ticket_store as TS
from sigma.tooling import governed_bounded_apply as K1


class Coupure(BaseException):
    pass


def _couper(w, monkeypatch, etape):
    def stop(*a, **k):
        raise Coupure
    with monkeypatch.context() as m:
        if etape == "avant-restauration":
            m.setattr(GA, "_rollback_after_mutation", stop)
        elif etape == "avant-recu":
            m.setattr(GA, "_finalize_c2_k1_negative", stop)
        elif etape == "recu-incomplet":
            vrai = GA.os.open

            def ouvrir(p, *a, **k):
                fd = vrai(p, *a, **k)
                if "c2-negative-" in str(p):
                    GA.os.write(fd, b'{"schema": "C2_K1_NEG')
                    GA.os.close(fd)
                    raise Coupure
                return fd
            m.setattr(GA.os, "open", ouvrir)
        else:
            m.setattr(K1.SealedRollbackEvidence, "clear_wal", stop)
        with pytest.raises(Coupure):
            run_c2(w, m)


def _reprendre(w):
    return GA._recover_c2_k1_wal_before_apply(w["repo"], post_decision_store_dir=w["post"], rollback_result_dir=w["rbk"])


def _commis():
    return {json.loads(x)["ticket_id"] for x in Path(TS._DEFAULT_CONSUMED_STORE).read_text(encoding="utf-8").splitlines() if json.loads(x)["state"] == "COMMITTED"}


@pytest.mark.parametrize("etape,disque,recus", [("avant-restauration", "sha_B", 0), ("avant-recu", "sha_A", 0), ("recu-incomplet", "sha_A", 1)])
def test_etat_incertain_reste_bloque(monde, tmp_path, signed_candidate, monkeypatch, etape, disque, recus):  # noqa: F811
    """Sans reçu authentique, la reprise ne devine rien : elle refuse, ne touche pas au fichier et bloque l'opération suivante."""
    w = monde()
    _couper(w, monkeypatch, etape)
    assert sha(w["target_abs"].read_bytes()) == w[disque] and len(_recus(w)) == recus and len(_wal(w)) == 1
    journal, tickets = _wal(w)[0].read_bytes(), _commis()
    for _ in range(2):
        r = _reprendre(w)
        assert not r["ok"], r
        assert sha(w["target_abs"].read_bytes()) == w[disque] and _wal(w)[0].read_bytes() == journal and _commis() == tickets


def test_recu_durable_la_reprise_termine(monde, tmp_path, signed_candidate, monkeypatch):  # noqa: F811
    """Coupure après le reçu, avant l'effacement du journal : la reprise ferme l'opération et la suivante aboutit."""
    w = monde()
    _couper(w, monkeypatch, "avant-effacement-du-journal")
    assert len(_recus(w)) == 1 and len(_wal(w)) == 1 and w["target_abs"].read_bytes() == w["old"]
    recu = _recus(w)[0].read_bytes()
    r = _reprendre(w)                                                        # la seconde opération change la cible de départ : la reprise doit donc venir avant
    assert r == {"ok": True, "recovered": ["C2_NEGATIVE_TERMINAL_RECONCILED"]} and _wal(w) == []
    s = _seconde(tmp_path, signed_candidate, monkeypatch, failing_contract=False)
    out = run_c2(s, monkeypatch)
    assert out["status"] == GA.GOVERNED_REMEDIATION_KEPT_ELIGIBLE_FOR_HUMAN_COMMIT_REVIEW, out
    assert _wal(s) == [] and _recus(w)[0].read_bytes() == recu and len(_commis()) == 2


def test_recu_durable_mais_fichier_change_entre_temps(monde, monkeypatch):
    w = monde()
    _couper(w, monkeypatch, "avant-effacement-du-journal")
    w["target_abs"].write_bytes(b"tiers\n")
    r = _reprendre(w)
    assert not r["ok"] and "TARGET_NOT_PREIMAGE" in r["reason"] and w["target_abs"].read_bytes() == b"tiers\n" and len(_wal(w)) == 1
