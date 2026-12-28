import json
from datetime import datetime, timezone
from pathlib import Path

from scripts import obsidia_p1_genesis_g4q_v1 as genesis
from scripts.obsidia_kx108_constitutional_input_contract_candidate_v1 import (
    _PinnedPolicyRegistrarResolver,
)
from scripts import obsidia_kx108_constitutional_input_contract_candidate_v1 as kx108
from scripts import obsidia_p1_authority_registry_extension_v1 as c655


ROOT = Path(__file__).resolve().parents[4]
CANDIDATES = ROOT / "P1_CONSOLIDATION/13_S22_TECHNICAL_CLOSURE/CANDIDATES"


def _policy_evidence():
    initial = json.loads((ROOT / "P1_CONSOLIDATION/03_AUTORITES/G4Q_CONSTITUENT_ROOT_SIGNED_POLICY_CANDIDATE.json").read_text(encoding="utf-8"))
    d4_v1 = json.loads((CANDIDATES / "C655_REGISTRAR_D4_G4Q_POLICY_SIGNED_CANDIDATE.json").read_text(encoding="utf-8"))
    v2 = json.loads((CANDIDATES / "C655_G4Q_POLICY_V2_SUCCESSOR_SIGNED_CANDIDATE.json").read_text(encoding="utf-8"))
    return initial, d4_v1, v2


def test_v2_policy_is_consumed_only_after_native_successor_verification():
    initial, d4_v1, v2 = _policy_evidence()
    policy = v2["policy"]
    crypto = genesis.verify_constituent_policy_for_consumption(
        policy=policy, predecessor_envelopes=[initial, d4_v1])
    assert crypto["cryptographic_signature_valid"] is True
    assert crypto["root_recognized"] is True
    assert crypto["policy_consumption_valid"] is True
    assert crypto["succession_review"]["successor_signature_verified"] is True

    resolver = _PinnedPolicyRegistrarResolver(
        policy, crypto["policy_sha256"], predecessor_envelopes=[initial, d4_v1],
        now=datetime.now(timezone.utc))
    row = policy["registrars"][0]
    result = resolver.resolve_registrar(
        registrar_id="FOUNDER-ETIENNE",
        public_key_sha256="86bf92c3bab07d4a7191204886d970dcbfe63a86b432da611d9b5c26b1dcac43",
        scope="C655_MANDATE_REGISTRATION_AND_LIFECYCLE",
        jurisdiction_ref="jurisdiction:obsidia:internal",
        reviewed_at_utc=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"))
    assert result["recognized"] is True
    assert result["mandate_sha256"] == row["mandate_sha256"] == (
        "a7e4365307401c13c73e53370ca7b275e17f8b03578a075f8b0383616e4fb81a")
    assert result["authorizing"] is False


def test_d4_resolver_fails_closed_without_predecessor_history():
    _, _, v2 = _policy_evidence()
    policy = v2["policy"]
    digest = genesis.verify_pinned_constituent_policy(policy)["policy_sha256"]
    resolver = _PinnedPolicyRegistrarResolver(
        policy, digest, predecessor_envelopes=None, now=datetime.now(timezone.utc))
    result = resolver.resolve_registrar(
        registrar_id="FOUNDER-ETIENNE",
        public_key_sha256="86bf92c3bab07d4a7191204886d970dcbfe63a86b432da611d9b5c26b1dcac43",
        scope="C655_MANDATE_REGISTRATION_AND_LIFECYCLE",
        jurisdiction_ref="jurisdiction:obsidia:internal",
        reviewed_at_utc=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"))
    assert result["status"] == "HOLD_POLICY_SUCCESSION_NOT_VERIFIED"
    assert result["recognized"] is False
    assert result["authorizing"] is False


def test_same_version_conflict_and_invalid_successor_are_rejected():
    initial, d4_v1, v2 = _policy_evidence()
    conflict = genesis.verify_constituent_policy_successor(
        predecessor_envelopes=[initial], successor_policy=d4_v1["policy"])
    assert conflict["status"] == "HOLD"
    assert conflict["reason"] == "POLICY_VERSION_EQUIVOCATION"

    tampered = dict(v2["policy"])
    tampered["policy_version"] = "3"
    invalid = genesis.verify_constituent_policy_successor(
        predecessor_envelopes=[initial, d4_v1], successor_policy=tampered,
        require_successor_signature=True)
    assert invalid["status"] == "HOLD"
    assert invalid["reason"] == "POLICY_SUCCESSOR_SIGNATURE_NOT_VERIFIED"


def test_pinned_policy_consumption_requires_history_for_operational_policy_entries():
    initial, d4_v1, _ = _policy_evidence()
    no_history = genesis.verify_constituent_policy_for_consumption(policy=d4_v1["policy"])
    assert no_history["cryptographic_signature_valid"] is True
    assert no_history["policy_consumption_valid"] is False
    assert no_history["policy_consumption_reason"] == "POLICY_SUCCESSION_PREDECESSOR_HISTORY_REQUIRED"

    initial_review = genesis.verify_constituent_policy_for_consumption(policy=initial["policy"])
    assert initial_review["policy_consumption_valid"] is True
    assert initial_review["policy_consumption_reason"] == "INITIAL_EMPTY_BOOTSTRAP_POLICY"


def test_kx108_path_passes_policy_history_to_the_native_consumer(monkeypatch):
    initial, d4_v1, v2 = _policy_evidence()
    observed = []
    native_verify = genesis.verify_constituent_policy_for_consumption

    def capture(*, policy, predecessor_envelopes=None, now=None):
        review = native_verify(policy=policy,
            predecessor_envelopes=predecessor_envelopes, now=now)
        observed.append((predecessor_envelopes, review))
        return review

    monkeypatch.setattr(genesis, "verify_constituent_policy_for_consumption", capture)
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    payload = {
        "schema": kx108.STANDALONE_INPUT_SCHEMA,
        "evaluation_ref": "evaluation:g4q-policy-successor-lab",
        "evaluated_at_utc": now,
        "transaction_ref": "transaction:g4q-policy-successor-lab",
        "operation": {
            "transaction_ref": "transaction:g4q-policy-successor-lab",
            "actor_ref": "identity:FOUNDER-ETIENNE",
            "function_ref": "function:registrar",
            "jurisdiction_ref": "jurisdiction:obsidia:internal",
            "operation_ref": "operation:C655_MANDATE_REGISTRATION_AND_LIFECYCLE",
            "scope_ref": "scope:C655_MANDATE_REGISTRATION_AND_LIFECYCLE",
        },
        "required_constraint_refs": ["constitution:article-65"],
        "required_evidence_refs": [],
        "native_inputs": {
            "g4q_policy": v2["policy"],
            "g4q_policy_predecessors": [initial, d4_v1],
            "g4q_evidence": None,
            "c655_database_path": None, "c655_receipts": [],
            "c675_request": None, "c675_receipt": None, "c675_public_key_path": None,
            "c132_trust_policy": None, "c132_measurement": None,
            "c132_challenge": None, "c132_bundle": None,
            "c132_replay_database_path": None,
        },
    }
    kx108.evaluate_constitutional_admissibility(payload)
    assert observed
    assert observed[0][0] == [initial, d4_v1]
    assert observed[0][1]["policy_consumption_valid"] is True

    payload["native_inputs"].pop("g4q_policy_predecessors")
    observed.clear()
    kx108.evaluate_constitutional_admissibility(payload)
    assert observed
    assert observed[0][1]["policy_consumption_valid"] is False
    assert observed[0][1]["policy_consumption_reason"] == "POLICY_SUCCESSION_PREDECESSOR_HISTORY_REQUIRED"


def test_c655_genesis_origin_consumer_rejects_v2_without_predecessor_evidence():
    initial, d4_v1, v2 = _policy_evidence()
    mandate = v2["policy"]["registrars"][0]["mandate"]
    proof = {
        "schema": "OBSIDIA_C655_GENESIS_ORIGIN_AUTHORITY_PROOF_V1",
        "environment": "LAB_ONLY",
        "authority_ref": "FOUNDER_AS_INITIAL_CONSTITUENT_UNDER_ARTICLE_31",
        "constituent_policy": v2,
        "declaration": {}, "signature_dossier": {}, "signature_response": {},
        "signature_receipt": {}, "constitution_path": "unused",
        "constituent_replay_db": "unused", "g4q_evidence_package": {},
        "g4q_expected_nonce": "unused", "g4q_replay_db_path": "unused",
    }
    blocked = c655.verify_c655_genesis_origin_authority_proof(mandate, proof)
    assert blocked["status"] == "HOLD"
    assert "C655_ORIGIN_PINNED_CONSTITUENT_POLICY_NOT_VERIFIED" in blocked["blockers"]

    proof["constituent_policy_predecessors"] = [initial, d4_v1]
    advanced = c655.verify_c655_genesis_origin_authority_proof(mandate, proof)
    assert advanced["status"] == "HOLD"
    assert "C655_ORIGIN_SIGNED_DECLARATION_DOES_NOT_BIND_EXACT_MANDATE" in advanced["blockers"]
