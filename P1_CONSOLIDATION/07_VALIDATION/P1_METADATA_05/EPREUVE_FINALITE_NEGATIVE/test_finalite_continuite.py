"""Continuité après une finalité négative C2/K1 : une SECONDE opération gouvernée, complète, dans le même dépôt, avec les mêmes registres de tickets (P1-METADATA-05).

La première écrit réellement, échoue au contrat et est annulée. La seconde a son propre contenu, son propre PRE de laboratoire et son propre ticket.
"""
import json
from pathlib import Path

import pytest
from c2_post import run_c2
from c2_world import make_world
from fixture_pre import signed_candidate  # noqa: F401
from test_finalite_negative_native import _recus, _wal, monde, sha  # noqa: F401

import obsidia_governed_apply_v0 as GA
from periphery.world_calls import ticket_store as TS


def _seconde(tmp_path, signed_candidate, monkeypatch, **k):  # noqa: F811
    for n in ("empty-hooks", "replay.sqlite", "ex", "cx", "dc"):              # le montage a un identifiant d'approbation fixe : la seconde opération a ses propres dossiers PRE.
        (tmp_path / n).rename(tmp_path / (n + ".premiere"))                  # restent COMMUNS : dépôt, journal d'intention, reçus, décisions POST, annulations, tickets et nonces
    return make_world(tmp_path, signed_candidate, monkeypatch, recovery_profile=True, target_bytes=b"# cible, seconde operation\nVALUE = 1\n", src_bytes=b"# contenu de la seconde operation\nVALUE = 216\n", **k)


@pytest.mark.parametrize("echoue", [False, True])
def test_seconde_operation_complete_apres_un_refus(monde, tmp_path, signed_candidate, monkeypatch, echoue):  # noqa: F811
    w = monde()
    assert run_c2(w, monkeypatch)["status"] == GA.GOVERNED_REMEDIATION_REJECTED_ROLLED_BACK
    premier = {p.name: p.read_bytes() for p in _recus(w)}
    s = _seconde(tmp_path, signed_candidate, monkeypatch, failing_contract=echoue)
    assert s["repo"] == w["repo"]
    out = run_c2(s, monkeypatch)
    attendu = (GA.GOVERNED_REMEDIATION_REJECTED_ROLLED_BACK, s["sha_A"]) if echoue else (GA.GOVERNED_REMEDIATION_KEPT_ELIGIBLE_FOR_HUMAN_COMMIT_REVIEW, s["sha_B"])
    assert (out["status"], sha(s["target_abs"].read_bytes())) == attendu, out
    assert _wal(s) == [] and premier and all((_recus(w)[0].parent / n).read_bytes() == b for n, b in premier.items())      # le premier reçu survit, inchangé
    commis = {json.loads(x)["ticket_id"] for x in Path(TS._DEFAULT_CONSUMED_STORE).read_text(encoding="utf-8").splitlines() if json.loads(x)["state"] == "COMMITTED"}
    assert len(commis) == 2                                                  # un ticket par opération, jamais réutilisé
