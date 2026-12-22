"""R06B candidate wiring: fresh G4P challenge, Sigma packets, replay and C132 fail-closed."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import sqlite3
import sys

from scripts.obsidia_p1_genesis_g4q_v1 import prepare_fresh_g4p_challenge
from scripts.obsidia_tooling_build_rule_candidates_v1 import build_tooling_build_atomic_qualification_packets
from sigma.contracts import AgentVote, DomainAggregate
from sigma.guard import GuardX108


def test_fresh_g4p_challenge_uses_existing_public_key_and_stays_unsigned(tmp_path):
    result = prepare_fresh_g4p_challenge(output_path=tmp_path / "challenge.json")
    assert result["status"] == "FRESH_G4P_CHALLENGE_PREPARED_UNSIGNED"
    assert result["signature_created"] is False
    assert result["civil_identity_verified"] is False
    assert result["authorizing"] is False
    assert Path(result["challenge_path"]).is_file()


def test_exactly_nine_candidate_rule_qualification_packets(tmp_path):
    packets = build_tooling_build_atomic_qualification_packets()
    assert len(packets) == 9
    assert len({packet["rule_id"] for packet in packets}) == 9
    assert all(packet["registry_state"] == "NOT_REGISTERED" for packet in packets)
    assert all(packet["approval"] is None and packet["sovereign_authority"] is False for packet in packets)


def test_native_g4q_sqlite_replay_store_rejects_second_consumption(tmp_path):
    downloads = Path.home() / "Downloads"
    source = downloads / "P1_C655001_C665000_G4Q_SOVEREIGN_PROMOTION_GATES" / "reference" / "C585000" / "g4q_reference" / "g4q_q_candidate.py"
    spec = importlib.util.spec_from_file_location("r06b_g4q_replay_store", source)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    store = module.SQLiteChallengeReplayStore(tmp_path / "nonce-ledger.sqlite")
    store.consume("challenge-nonce-test", "a" * 64, "2026-12-03T00:00:00+00:00")
    try:
        store.consume("challenge-nonce-test", "a" * 64, "2026-12-03T00:00:01+00:00")
    except sqlite3.IntegrityError:
        pass
    else:
        raise AssertionError("native replay store accepted duplicate nonce")


def test_tooling_build_without_measurements_hits_c132_hold():
    vote = AgentVote(
        agent_id="candidate_rule_probe", domain="tooling_build", proposed_verdict="AUTHORIZE",
        confidence=1.0, rule_id="INV_GPS_DRIFT_MAX", rule_version="1.0",
        measure_valid=True, measure_provenance="test-fixture-only", measure_age_s=0.0,
        observed_value=0.0,
    )
    aggregate = DomainAggregate(domain="tooling_build", agent_votes=[vote],
                                market_verdict="AUTHORIZE", confidence=1.0)
    decision = GuardX108().decide(aggregate)
    gate = getattr(decision.x108_gate, "value", decision.x108_gate)
    assert gate == "HOLD"
    assert decision.reason_code == "INDEPENDENT_MEASURE_ATTESTATION_REQUIRED"
    assert decision.ticket_required is False
