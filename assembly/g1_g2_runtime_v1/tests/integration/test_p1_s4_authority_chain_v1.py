import hashlib
import json
from datetime import datetime, timezone
import base64
from datetime import timedelta
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ed25519
from cryptography.x509.oid import NameOID

from scripts.obsidia_p1_authority_registry_extension_v1 import (
    prepare_mandate_registration_request,
    validate_candidate_mandate,
)
from scripts.obsidia_p1_genesis_g4q_v1 import (
    PINNED_G4Q_CONSTITUENT_ROOT_SHA256,
    _verify_preserved_genesis_history,
    _g4q_policy_issuer,
)
from scripts.obsidia_p1_vertical_convergence_v1 import resolve_c875_mandate_chain
from scripts.obsidia_sigma_rule_measurements_v1 import (
    CandidateSQLiteNonceStore,
    RuleMeasurement,
    _canonical,
    _sha256,
    verify_c132_measurement_attestation,
)


def _mandate():
    return {
        "schema": "OBSIDIA_INTERNAL_AUTHORITY_MANDATE_CANDIDATE_V1",
        "mandate_id": "S4-LAB-MANDATE",
        "holder": "synthetic-holder",
        "function": "synthetic-reviewer",
        "jurisdiction": "P1_LAB",
        "origin_authority_ref": "unconstituted-origin",
        "rights": ["review"],
        "duties": ["record"],
        "limits": ["no-execution"],
        "delegable_rights": [],
        "parent_mandate_ref": None,
        "valid_from_utc": "2026-01-01T00:00:00Z",
        "expires_utc": "2030-01-01T00:00:00Z",
        "status": "CANDIDATE",
        "authorizing": False,
        "registration": {"registered": False, "c675_anchored": False, "c875_consumed": False},
        "provenance": {"source_constituent_declaration_sha256": "a" * 64,
                       "evidence_refs": ["synthetic:test-only"]},
    }


def test_historical_genesis_reader_verifies_pinned_bytes_but_keeps_historical_status():
    runtime = __import__("pathlib").Path(__file__).resolve().parents[2]
    paths = {
        "T93": "candidate_artifacts/p1_r08/genesis/founder_declaration_candidate.json",
        "T98B": "candidate_artifacts/p1_t97/constituent_signature_response.json",
        "T98B_PACKAGE": "candidate_artifacts/p1_t97/constituent_signature_package.json",
        "T99": "candidate_artifacts/p1_t97/constituent_signature_verification_receipt.json",
        "T100": "candidate_artifacts/p1_t97/genesis_g4q_transition_with_signature_candidate.json",
    }
    refs = {key: hashlib.sha256((runtime / path).read_bytes()).hexdigest()
            for key, path in paths.items()}
    declaration = json.loads((runtime / paths["T93"]).read_text(encoding="utf-8"))
    t100 = json.loads((runtime / paths["T100"]).read_text(encoding="utf-8"))
    verified = _verify_preserved_genesis_history({
        "evidence_sha256_by_id": refs,
        "declaration_payload_sha256": declaration["provenance"]["payload_sha256"],
        "transition_sha256": t100.get("source_transition_sha256") or refs["T100"],
    })
    assert verified["verified"] is True
    assert verified["signature_cryptographically_verified_historically"] is True
    assert verified["signature_currently_fresh"] is False
    assert verified["authorizing"] is False
    refs["T99"] = "0" * 64
    assert _verify_preserved_genesis_history({"evidence_sha256_by_id": refs})["verified"] is False


def test_g4q_cli_supplied_root_digest_cannot_recognize_an_issuer():
    recognized, reason, row = _g4q_policy_issuer(
        {"schema": "OBSIDIA_G4Q_BOOTSTRAP_POLICY_V1", "policy_authentication": {}},
        issuer_id="claimed", issuer_key_der=b"synthetic", 
        trusted_constituent_root_sha256="f" * 64, now=datetime.now(timezone.utc),
    )
    assert PINNED_G4Q_CONSTITUENT_ROOT_SHA256 == "3482ccfe2d182d89ce7266a25387d0511c6c8e22ff9623ef2c04ca1cfa65e7a2"
    assert recognized is False
    assert reason == "CONSTITUENT_POLICY_AUTHENTICATION_SCHEMA_UNSUPPORTED"
    assert row is None


def test_candidate_mandate_is_validated_but_registration_remains_hold():
    mandate = _mandate()
    assert validate_candidate_mandate(mandate)["valid"] is True
    request = prepare_mandate_registration_request(
        mandate,
        g4q_evidence={"issuer_policy_recognized": True, "identity_key_bound": True,
                      "revocation_current": True, "evidence_admitted": True,
                      "status": "G4Q_EVIDENCE_ADMITTED_CANDIDATE", "authorizing": False},
        genesis_transition={"declaration_ref": {"payload_sha256": "b" * 64,
            "constituent_signature_verification": {"cryptographic_signature_valid": True}},
            "preserved_historical_evidence_verification": {"verified": True}},
        origin_authority={"status": "RECOGNIZED_CONSTITUENT_AUTHORITY", "verified": True,
                          "authority_id": "unconstituted-origin"},
    )
    assert request["status"] == "HOLD_REGISTRATION_PRECONDITIONS"
    assert "C655_ORIGIN_AUTHORITY_PROOF_PACKAGE_MISSING_OR_INVALID" in request["blockers"]
    assert request["registry_mutated"] is False
    assert request["authorizing"] is False


def test_c875_resolver_holds_without_registered_anchored_mandates():
    result = resolve_c875_mandate_chain(
        mandate_records=[], c675_request=None, c675_anchor_verification=None,
        g4q_evidence=None, genesis_transition=None, origin_authority=None,
        identity="synthetic-holder", function="synthetic-reviewer",
        jurisdiction="P1_LAB", operation="review",
    )
    assert result["status"] == "HOLD"
    assert result["authority_granted"] is False
    assert result["execution_authorized"] is False
    assert "C655_MANDATE_RECORDS_MISSING" in result["blockers"]


def test_c132_candidate_nonce_store_is_atomic_and_scoped_to_lab_root(tmp_path):
    store = CandidateSQLiteNonceStore(tmp_path / "lab" / "c132.sqlite", allowed_root=tmp_path / "lab")
    empty_checkpoint = store.checkpoint()
    nonce = "synthetic-nonce-unique"
    checkpoint = store.consume(nonce, "a" * 64, "b" * 64, "2026-12-08T00:00:00Z")
    assert checkpoint["sequence"] == 1
    assert checkpoint["valid"] is True
    assert checkpoint["rollback_resistance"] is False
    assert checkpoint["local_integrity_status"] == "LOCAL_INTEGRITY_VERIFIED"
    assert checkpoint["external_anchor_status"] == "EXTERNAL_ANCHOR_PENDING"
    assert checkpoint["anti_rollback_status"] == "ANTI_ROLLBACK_NOT_PROVEN"
    exported = store.export_checkpoint(tmp_path / "lab" / "checkpoint-0001.json")
    assert exported["checkpoint_sha256"] == checkpoint["checkpoint_sha256"]
    assert json.loads((tmp_path / "lab" / "checkpoint-0001.json").read_text()) == checkpoint
    request = store.prepare_external_checkpoint_request()
    assert request["requested_guard"]["monotonic_counter"] is True
    import pytest
    import sqlite3
    with pytest.raises(sqlite3.IntegrityError):
        store.consume(nonce, "a" * 64, "b" * 64, "2026-12-08T00:00:01Z")
    with sqlite3.connect(store.path) as con:
        with pytest.raises(sqlite3.IntegrityError, match="C132_APPEND_ONLY_LEDGER"):
            con.execute("UPDATE consumed_c132_nonces SET challenge_sha256=? WHERE nonce=?",
                ("c" * 64, nonce))
    with pytest.raises(ValueError, match="OUTSIDE_ALLOWED_ROOT"):
        CandidateSQLiteNonceStore(tmp_path / "outside.sqlite", allowed_root=tmp_path / "lab")
    from datetime import timedelta
    import base64
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ed25519
    from scripts.obsidia_sigma_rule_measurements_v1 import (
        _canonical, compare_c132_external_checkpoint,
        verify_c132_external_checkpoint_receipt,
    )
    now = datetime.now(timezone.utc)
    key = ed25519.Ed25519PrivateKey.generate()
    receipt = {"schema": "OBSIDIA_C132_MONOTONIC_WITNESS_RECEIPT_V1",
        "namespace": "P1_C132_NONCE_REPLAY", "witness_id": "SYNTHETIC-WITNESS",
        "monotonic_counter": 1, "chain_head_sha256": checkpoint["chain_head_sha256"],
        "merkle_root_sha256": checkpoint["merkle_root_sha256"],
        "checkpoint_sha256": checkpoint["checkpoint_sha256"],
        "issued_utc": (now - timedelta(seconds=1)).isoformat(),
        "expires_utc": (now + timedelta(minutes=5)).isoformat()}
    receipt["signature_base64"] = base64.b64encode(key.sign(_canonical(receipt))).decode()
    public = tmp_path / "lab" / "witness-public.pem"
    public.write_bytes(key.public_key().public_bytes(serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo))
    review = verify_c132_external_checkpoint_receipt(checkpoint, receipt,
        witness_public_key_path=public, now=now)
    assert review["cryptographic_signature_valid"] is True
    assert review["witness_recognized"] is False
    assert review["anti_rollback_proven"] is False
    assert review["local_integrity_status"] == "LOCAL_INTEGRITY_VERIFIED"
    assert review["external_anchor_status"] == "EXTERNAL_ANCHOR_PENDING"
    assert review["anti_rollback_status"] == "ANTI_ROLLBACK_NOT_PROVEN"
    restored = compare_c132_external_checkpoint(empty_checkpoint, receipt)
    assert restored["status"] == "LOCAL_ROLLBACK_DETECTED_EXTERNAL_AHEAD"
    assert restored["rollback_detected"] is True


def test_c132_checkpoint_detects_cross_ledger_divergence_and_tampered_export(tmp_path):
    import sqlite3
    store = CandidateSQLiteNonceStore(tmp_path / "lab" / "c132.sqlite", allowed_root=tmp_path / "lab")
    store.consume("synthetic-c132-nonce-0002", "d" * 64, "e" * 64, "2026-12-08T00:00:00Z")
    with sqlite3.connect(store.path) as con:
        con.execute("DROP TRIGGER c132_consumed_nonces_no_update")
        con.execute("UPDATE consumed_c132_nonces SET challenge_sha256=? WHERE nonce=?",
            ("f" * 64, "synthetic-c132-nonce-0002"))
    checkpoint = store.checkpoint()
    assert checkpoint["valid"] is False
    assert checkpoint["reason"] == "C132_NONCE_EVENT_LEDGER_BINDING_MISMATCH"
    assert checkpoint["local_integrity_status"] == "LOCAL_INTEGRITY_HOLD"


def test_c132_synthetic_signature_and_policy_are_lab_only_and_replay_protected(tmp_path):
    import pytest
    now = datetime.now(timezone.utc)
    verifier_key = ed25519.Ed25519PrivateKey.generate()
    verifier_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "synthetic-c132-verifier")])
    certificate = (x509.CertificateBuilder().subject_name(verifier_name).issuer_name(verifier_name)
        .public_key(verifier_key.public_key()).serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=1)).not_valid_after(now + timedelta(minutes=10))
        .sign(verifier_key, algorithm=None))
    cert_der = certificate.public_bytes(serialization.Encoding.DER)
    cert_hash = hashlib.sha256(cert_der).hexdigest()
    spki = verifier_key.public_key().public_bytes(serialization.Encoding.DER,
        serialization.PublicFormat.SubjectPublicKeyInfo)
    spki_hash = hashlib.sha256(spki).hexdigest()

    issuer_key = ed25519.Ed25519PrivateKey.generate()
    issuer_public = issuer_key.public_key().public_bytes(serialization.Encoding.Raw,
        serialization.PublicFormat.Raw)
    measurement = RuleMeasurement(
        rule_id="SYNTHETIC-RULE", rule_version="1", domain="TOOLING_BUILD",
        observed_value={"result": "synthetic"}, producer_id="synthetic-producer",
        provenance={"source": "lab-fixture"}, proposal_id="SYNTHETIC-PROPOSAL",
        batch_execution_id="SYNTHETIC-BATCH", proposal_hash="a" * 64,
        candidate_patch_hash="b" * 64, scope_hash="c" * 64,
        measured_at=now.isoformat(), measure_age_s=0, measure_valid=True,
        integrity_sha256="",
    ).with_integrity()
    value = measurement.__dict__
    expected = {
        "measurement_sha256": _sha256(value),
        "measurement_integrity_sha256": value["integrity_sha256"],
        "rule_id": value["rule_id"], "rule_version": value["rule_version"],
        "producer_id": value["producer_id"], "provenance_sha256": _sha256(value["provenance"]),
        "observed_value_sha256": _sha256(value["observed_value"]),
        "proposal_id": value["proposal_id"], "proposal_hash": value["proposal_hash"],
        "candidate_patch_hash": value["candidate_patch_hash"], "scope_hash": value["scope_hash"],
        "batch_execution_id": value["batch_execution_id"],
    }
    challenge = {
        "schema": "P1_SIGMA_C132_MEASUREMENT_CHALLENGE_V1",
        "challenge_id": "synthetic-challenge-01", "nonce": "synthetic-nonce-value-01",
        "scope": "TOOLING_BUILD_RULE_MEASUREMENTS", **expected,
        "execution_authority_hash": "d" * 64, "pre_context_id": "synthetic-pre-context",
        "pre_context_record_hash": "e" * 64,
        "issued_at_utc": (now - timedelta(seconds=2)).isoformat(),
        "expires_at_utc": (now + timedelta(minutes=5)).isoformat(),
    }
    challenge["challenge_sha256"] = _sha256(challenge)
    independence = {level: {"evidence_ref": f"synthetic:{level}", "sha256": (ch * 64)}
                    for level, ch in zip(("physical", "cryptographic", "administrative"), "fgh")}
    revocation = {
        "schema": "P1_C132_REVOCATION_SNAPSHOT_V1", "issuer_id": "SYNTHETIC-ISSUER",
        "issued_at_utc": (now - timedelta(minutes=1)).isoformat(),
        "expires_at_utc": (now + timedelta(minutes=5)).isoformat(),
        "revoked_certificate_der_sha256": [],
    }
    revocation["signature_base64"] = base64.b64encode(issuer_key.sign(_canonical(revocation))).decode()
    bundle = {
        "verifier_id": "SYNTHETIC-VERIFIER", "machine_id": "SYNTHETIC-MACHINE",
        "issuer_id": "SYNTHETIC-ISSUER", "scope": challenge["scope"],
        "nonce": challenge["nonce"], "issued_at_utc": (now - timedelta(seconds=1)).isoformat(),
        "expires_at_utc": (now + timedelta(minutes=4)).isoformat(),
        "certificate_der_base64": base64.b64encode(cert_der).decode(),
        "certificate_der_sha256": cert_hash, "public_key_fingerprint_sha256": spki_hash,
        "revocation_snapshot": revocation, "independence_evidence": independence,
    }
    signed_payload = {
        "challenge_id": challenge["challenge_id"], "nonce": challenge["nonce"],
        "scope": challenge["scope"], "challenge_sha256": challenge["challenge_sha256"], **expected,
        "execution_authority_hash": challenge["execution_authority_hash"],
        "pre_context_id": challenge["pre_context_id"],
        "pre_context_record_hash": challenge["pre_context_record_hash"],
        "verifier_id": bundle["verifier_id"], "machine_id": bundle["machine_id"],
        "issuer_id": bundle["issuer_id"], "certificate_der_sha256": cert_hash,
        "public_key_fingerprint_sha256": spki_hash,
        "revocation_snapshot_sha256": _sha256(revocation),
        "independence_evidence_sha256": _sha256(independence),
        "issued_at_utc": bundle["issued_at_utc"], "expires_at_utc": bundle["expires_at_utc"],
    }
    bundle["signed_payload"] = signed_payload
    bundle["signature_base64"] = base64.b64encode(verifier_key.sign(_canonical(signed_payload))).decode()
    trust_policy = {
        "schema": "P1_C132_SYNTHETIC_LAB_POLICY_V1", "lab_only": True,
        "verifiers": [{"verifier_id": bundle["verifier_id"], "machine_id": bundle["machine_id"],
            "issuer_id": bundle["issuer_id"], "scope": bundle["scope"],
            "certificate_der_sha256": cert_hash,
            "independence_evidence_sha256": {k: v["sha256"] for k,v in independence.items()}}],
        "issuers": [{"issuer_id": "SYNTHETIC-ISSUER",
            "public_key_der_or_raw_base64": base64.b64encode(issuer_public).decode()}],
    }
    replay = CandidateSQLiteNonceStore(tmp_path / "c132-lab" / "replay.sqlite", allowed_root=tmp_path / "c132-lab")
    verified = verify_c132_measurement_attestation(measurement, challenge=challenge,
        bundle=bundle, now=now, replay_store=replay, trust_policy=trust_policy)
    assert verified["status"] == "VERIFIED_LAB_ONLY"
    assert verified["nonce_consumed_once"] is True
    assert verified["independent_attestation"] is False
    assert verified["independence_claims_authenticated"] is False
    assert verified["authorizing"] is False
    replayed = verify_c132_measurement_attestation(measurement, challenge=challenge,
        bundle=bundle, now=now, replay_store=replay, trust_policy=trust_policy)
    assert replayed["status"] == "HOLD_C132_CHALLENGE_REPLAYED"
