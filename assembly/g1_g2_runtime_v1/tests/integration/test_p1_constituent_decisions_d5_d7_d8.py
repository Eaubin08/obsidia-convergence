from __future__ import annotations

import json
import sys
from pathlib import Path
from datetime import datetime, timezone

RUNTIME = Path(__file__).resolve().parents[2]
if str(RUNTIME) not in sys.path:
    sys.path.insert(0, str(RUNTIME))


def test_g4q_empty_multi_issuer_candidate_remains_non_authorizing():
    from scripts import obsidia_p1_genesis_g4q_v1 as genesis
    from scripts.obsidia_p1_genesis_g4q_v1 import validate_g4q_trust_policy_configuration

    path = RUNTIME.parents[1] / "P1_CONSOLIDATION" / "03_AUTORITES" / "CONFIGURATION_CONFIANCE_G4Q_C132_CANDIDATE.json"
    configuration = json.loads(path.read_text(encoding="utf-8"))["g4q"]
    result = validate_g4q_trust_policy_configuration(configuration)
    assert result["status"] == "VALID_EMPTY_CANDIDATE_CONFIGURATION"
    assert result["root_recognized"] is False
    assert result["issuer_recognized"] is False
    assert result["authorizing"] is False

    injected_root = {**configuration, "root_certificate_sha256": "a" * 64}
    assert validate_g4q_trust_policy_configuration(injected_root)["status"] == "HOLD"


def test_g4q_signed_issuer_policy_requires_explicit_jurisdiction(monkeypatch):
    import base64
    import hashlib
    from datetime import timedelta
    from cryptography import x509
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ed25519, rsa
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import padding
    from cryptography.x509.oid import NameOID
    from scripts import obsidia_p1_genesis_g4q_v1 as genesis

    now = datetime.now(timezone.utc)
    key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    cert = (x509.CertificateBuilder().subject_name(x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, "synthetic isolated G4Q root")]))
        .issuer_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "synthetic isolated G4Q root")]))
        .public_key(key.public_key()).serial_number(x509.random_serial_number())
        .not_valid_before(now.replace(tzinfo=None) - timedelta(days=1))
        .not_valid_after(now.replace(tzinfo=None) + timedelta(days=30))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(x509.KeyUsage(digital_signature=True, content_commitment=False,
            key_encipherment=False, data_encipherment=False, key_agreement=False,
            key_cert_sign=False, crl_sign=False, encipher_only=False, decipher_only=False), critical=True)
        .sign(key, algorithm=hashes.SHA256()))
    cert_der = cert.public_bytes(serialization.Encoding.DER)
    key_der = key.public_key().public_bytes(serialization.Encoding.DER,
        serialization.PublicFormat.SubjectPublicKeyInfo)
    monkeypatch.setattr(genesis, "PINNED_G4Q_CONSTITUENT_ROOT_SHA256",
        hashlib.sha256(cert_der).hexdigest())

    def policy_row(jurisdictions, expires=None):
        # Expiration relative à l'horloge du test : la valeur fixe « 2026-12-20 » rendait le test périmé après cette date.
        expires = expires or (now + timedelta(days=30)).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        body = {"schema": "OBSIDIA_G4Q_BOOTSTRAP_POLICY_V1",
            "status": "CONSTITUENTLY_RECOGNIZED", "sovereign_activation": False,
            "issuers": [{"issuer_id": "issuer:synthetic",
                "status": "RECOGNIZED", "public_key_der_sha256": hashlib.sha256(key_der).hexdigest(),
                "scopes": ["HUMAN_IDENTITY_TO_KEY", "REVOCATION"],
                **({"jurisdictions": jurisdictions} if jurisdictions is not None else {})}]}
        issued_text = (now - timedelta(minutes=1)).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        expires_text = datetime.fromisoformat(expires.replace("Z", "+00:00")).replace(
            microsecond=0).isoformat().replace("+00:00", "Z")
        payload = genesis._constituent_policy_auth_payload(body,
            root_der_sha256=hashlib.sha256(cert_der).hexdigest(), issued_utc=issued_text,
            expires_utc=expires_text, signature_algorithm=genesis.CONSTITUENT_POLICY_RSA_ALGORITHM)
        signing_input = genesis.CONSTITUENT_POLICY_AUTH_DOMAIN + genesis._canonical(payload)
        body["policy_authentication"] = {
            "schema": genesis.CONSTITUENT_POLICY_AUTH_SCHEMA,
            "root_certificate_der_base64": base64.b64encode(cert_der).decode("ascii"),
            "root_certificate_der_sha256": hashlib.sha256(cert_der).hexdigest(),
            "issued_utc": issued_text, "expires_utc": expires_text,
            "signature_algorithm": genesis.CONSTITUENT_POLICY_RSA_ALGORITHM,
            "signed_policy_sha256": hashlib.sha256(genesis._canonical(body)).hexdigest(),
            "signed_authentication_payload_sha256": hashlib.sha256(genesis._canonical(payload)).hexdigest(),
            "signature_base64": base64.b64encode(key.sign(signing_input, padding.PKCS1v15(), hashes.SHA256())).decode("ascii")}
        return body

    denied, _, _ = genesis._g4q_policy_issuer(policy_row(None), issuer_id="issuer:synthetic",
        issuer_key_der=key_der, trusted_constituent_root_sha256=hashlib.sha256(cert_der).hexdigest(), now=now)
    accepted, _, _ = genesis._g4q_policy_issuer(policy_row(["synthetic:test-jurisdiction"]),
        issuer_id="issuer:synthetic", issuer_key_der=key_der,
        trusted_constituent_root_sha256=hashlib.sha256(cert_der).hexdigest(), now=now)
    assert denied is False
    assert accepted is True


def test_g4q_v2_policy_dossier_binds_dates_and_candidate_root_stays_unrecognized():
    import base64
    import hashlib
    from datetime import timedelta
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding, rsa
    from cryptography.x509.oid import NameOID
    from scripts import obsidia_p1_genesis_g4q_v1 as genesis

    now = datetime.now(timezone.utc).replace(microsecond=0)
    key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "isolated synthetic policy signer")])
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
        .public_key(key.public_key()).serial_number(x509.random_serial_number())
        .not_valid_before((now - timedelta(days=1)).replace(tzinfo=None))
        .not_valid_after((now + timedelta(days=30)).replace(tzinfo=None))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(x509.KeyUsage(digital_signature=True, content_commitment=False,
            key_encipherment=False, data_encipherment=False, key_agreement=False,
            key_cert_sign=False, crl_sign=False, encipher_only=False, decipher_only=False), critical=True)
        .sign(key, algorithm=hashes.SHA256()))
    cert_der = cert.public_bytes(serialization.Encoding.DER)
    body = {"schema": "OBSIDIA_G4Q_BOOTSTRAP_POLICY_V1",
        "policy_id": "lab-policy", "status": "CONSTITUENTLY_RECOGNIZED",
        "sovereign_activation": False, "founder_decision_ids": [f"D{i}" for i in range(1, 9)],
        "issuers": []}
    dossier = genesis.prepare_g4q_constituent_policy_signature_dossier(
        policy_body=body, root_certificate_der=cert_der, now=now,
        expires_utc=(now + timedelta(days=7)).isoformat().replace("+00:00", "Z"),
        expected_der_sha256=hashlib.sha256(cert_der).hexdigest(),
        expected_spki_sha256=hashlib.sha256(key.public_key().public_bytes(
            serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)).hexdigest())
    assert dossier["private_key_loaded"] is False and dossier["signature_created"] is False
    signing_input = base64.b64decode(dossier["signing_input_base64"], validate=True)
    signature = key.sign(signing_input, padding.PKCS1v15(), hashes.SHA256())
    response = {"schema": genesis.CONSTITUENT_POLICY_SIGNATURE_RESPONSE_SCHEMA,
        "signed_authentication_payload_sha256": dossier["signed_authentication_payload_sha256"],
        "signing_input_sha256": dossier["signing_input_sha256"],
        "certificate_der_sha256": dossier["root_certificate_der_sha256"],
        "certificate_thumbprint_sha1": dossier["certificate_thumbprint_sha1"],
        "signature_algorithm": dossier["signature_algorithm"],
        "signature_base64": base64.b64encode(signature).decode("ascii")}
    imported = genesis.import_g4q_constituent_policy_signature(
        dossier=dossier, response=response, now=now)
    policy = imported["policy"]
    candidate = genesis.verify_constituent_policy_candidate(policy, now=now)
    assert candidate["cryptographic_signature_valid"] is True
    assert candidate["root_recognized"] is False and candidate["authorizing"] is False

    altered_dossier = json.loads(json.dumps(dossier))
    altered_dossier["expires_utc"] = (now + timedelta(days=8)).isoformat().replace("+00:00", "Z")
    try:
        genesis.import_g4q_constituent_policy_signature(
            dossier=altered_dossier, response=response, now=now)
    except ValueError as exc:
        assert "DOSSIER_AUTHENTICATION_FIELDS_INVALID" in str(exc)
    else:
        raise AssertionError("unsigned dossier expiry change must be rejected")

    tampered = json.loads(json.dumps(policy))
    tampered["policy_authentication"]["expires_utc"] = (now + timedelta(days=8)).isoformat().replace("+00:00", "Z")
    assert genesis.verify_constituent_policy_candidate(tampered, now=now)["reason"] == (
        "CONSTITUENT_POLICY_SIGNED_BINDING_MISMATCH")


def test_c132_production_policy_requires_structural_independence_evidence():
    from scripts.obsidia_sigma_rule_measurements_v1 import _validate_c132_trust_policy

    now = datetime.now(timezone.utc)
    bundle = {"verifier_id": "verifier-x", "machine_id": "machine-x",
        "issuer_id": "issuer-x", "scope": "TOOLING_BUILD_RULE_MEASUREMENTS",
        "certificate_der_sha256": "a" * 64}
    policy = {"schema": "P1_C132_RECOGNIZED_TRUST_POLICY_V1",
        "status": "CONSTITUENTLY_RECOGNIZED",
        "policy_authentication": "VERIFIED_BY_PINNED_CONSTITUENT_ROOT",
        "native_policy_verification": {"cryptographic_signature_valid": True,
            "root_recognized": True, "policy_sha256": "b" * 64},
        "verifiers": [{"verifier_id": "verifier-x", "machine_id": "machine-x",
            "issuer_id": "issuer-x", "scope": "TOOLING_BUILD_RULE_MEASUREMENTS",
            "certificate_der_sha256": "a" * 64}]}
    valid, reason, _ = _validate_c132_trust_policy(bundle, trust_policy=policy, now=now)
    assert valid is False
    assert reason == "C132_INDEPENDENCE_CONTRACT_INCOMPLETE"

    verifier = policy["verifiers"][0]
    requirements = ["no_self_review", "distinct_keys_and_signatures",
        "no_admin_control_by_operator", "isolated_environment", "mandate_and_competence",
        "replayable_measurements", "traceable_results_and_contradictions",
        "cannot_modify_evaluated_results", "kx108_remains_exclusive_execution_authority"]
    verifier["independence_contract"] = {key: {"evidence_ref": f"candidate:{key}",
        "sha256": "c" * 64} for key in requirements}
    valid, reason, _ = _validate_c132_trust_policy(bundle, trust_policy=policy, now=now)
    assert valid is False
    assert reason == "C132_INDEPENDENCE_EVIDENCE_NOT_BOUND_TO_ATTESTATION"
    bundle["independence_contract_evidence"] = verifier["independence_contract"]
    valid, reason, _ = _validate_c132_trust_policy(bundle, trust_policy=policy, now=now)
    assert valid is False
    assert reason == "C132_INDEPENDENCE_POLICY_MISMATCH:physical"


def test_c132_checkpoint_request_prepares_cumulative_anchor_requirements(tmp_path):
    from scripts.obsidia_sigma_rule_measurements_v1 import CandidateSQLiteNonceStore

    store = CandidateSQLiteNonceStore(tmp_path / "c132" / "replay.sqlite",
        allowed_root=tmp_path / "c132")
    store.consume("n-lab-unique-synthetic", "a" * 64, "b" * 64, "2026-12-09T00:00:00Z")
    request = store.prepare_external_checkpoint_request(previous_receipt_sha256="d" * 64)
    assert request["status"] == "PREPARED_NOT_PUBLISHED"
    assert request["published"] is False and request["authorizing"] is False
    assert request["requested_guard"]["merkle_root_continuity"] is True
    assert "RECOGNIZED_INDEPENDENT_WITNESS" in request["supported_anchor_mechanisms"]
    assert request["checkpoint_commitment"]["merkle_root_sha256"]


def test_c132_external_checkpoint_receipt_chain_checks_signature_counter_and_link(tmp_path):
    import base64
    from datetime import timedelta
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ed25519
    from scripts.obsidia_sigma_rule_measurements_v1 import (
        CandidateSQLiteNonceStore, _canonical, _sha256,
        compare_c132_external_checkpoint,
        verify_c132_external_checkpoint_receipt,
    )

    store = CandidateSQLiteNonceStore(tmp_path / "c132" / "replay.sqlite",
        allowed_root=tmp_path / "c132")
    store.consume("n-lab-sequence-one", "a" * 64, "b" * 64, "2026-12-09T00:00:00Z")
    previous_checkpoint = store.checkpoint()
    store.consume("n-lab-sequence-two", "c" * 64, "d" * 64, "2026-12-09T00:00:01Z")
    current_checkpoint = store.checkpoint()

    now = datetime.now(timezone.utc)
    key = ed25519.Ed25519PrivateKey.generate()
    def signed_receipt(body):
        return {**body, "signature_base64": base64.b64encode(key.sign(_canonical(body))).decode("ascii")}

    previous = signed_receipt({"schema": "OBSIDIA_C132_MONOTONIC_WITNESS_RECEIPT_V1",
        "namespace": "P1_C132_NONCE_REPLAY", "witness_id": "SYNTHETIC-WITNESS",
        "monotonic_counter": 1, "checkpoint_sha256": previous_checkpoint["checkpoint_sha256"],
        "chain_head_sha256": previous_checkpoint["chain_head_sha256"],
        "merkle_root_sha256": previous_checkpoint["merkle_root_sha256"],
        "issued_utc": (now - timedelta(minutes=2)).isoformat(),
        "expires_utc": (now + timedelta(minutes=10)).isoformat()})
    current = signed_receipt({"schema": "OBSIDIA_C132_MONOTONIC_WITNESS_RECEIPT_V1",
        "namespace": "P1_C132_NONCE_REPLAY", "witness_id": "SYNTHETIC-WITNESS",
        "signature_verified": True,
        "monotonic_counter": 2, "checkpoint_sha256": current_checkpoint["checkpoint_sha256"],
        "chain_head_sha256": current_checkpoint["chain_head_sha256"],
        "merkle_root_sha256": current_checkpoint["merkle_root_sha256"],
        "previous_checkpoint_sha256": previous["checkpoint_sha256"],
        "previous_receipt_sha256": _sha256(previous),
        "issued_utc": (now - timedelta(seconds=1)).isoformat(),
        "expires_utc": (now + timedelta(minutes=5)).isoformat()})
    public = tmp_path / "witness-public.pem"
    public.write_bytes(key.public_key().public_bytes(serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo))
    compared_without_crypto = compare_c132_external_checkpoint(current_checkpoint, current)
    assert compared_without_crypto["signature_verified"] is False
    assert compared_without_crypto["signature_verification_performed"] is False
    review = verify_c132_external_checkpoint_receipt(current_checkpoint, current,
        witness_public_key_path=public, previous_receipt=previous, now=now)
    assert review["cryptographic_signature_valid"] is True
    assert review["signature_verified"] is True
    assert review["signature_verification_performed"] is True
    assert review["previous_receipt_cryptographic_signature_verified"] is True
    assert review["receipt_continuity_status"] == "PREVIOUS_RECEIPT_LINK_VALID_UNRECOGNIZED_WITNESS"
    assert review["anti_rollback_proven"] is False
    tampered_previous = {**previous, "monotonic_counter": 0}
    rejected = verify_c132_external_checkpoint_receipt(current_checkpoint, current,
        witness_public_key_path=public, previous_receipt=tampered_previous, now=now)
    assert rejected["status"] == "HOLD_EXTERNAL_RECEIPT_CONTINUITY_INVALID"
    assert rejected["previous_receipt_cryptographic_signature_verified"] is False


def test_c132_external_checkpoint_binds_exact_c675_snapshot_but_never_claims_independence(tmp_path):
    import base64
    from datetime import timedelta
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ed25519
    from scripts.obsidia_sigma_rule_measurements_v1 import (
        CandidateSQLiteNonceStore, _canonical, _sha256,
        c132_c675_consumer_binding, verify_c132_external_checkpoint_for_c675,
    )

    now = datetime.now(timezone.utc)
    store = CandidateSQLiteNonceStore(tmp_path / "c132-c675" / "replay.sqlite",
        allowed_root=tmp_path / "c132-c675")
    store.consume("n-c132-c675-lab-synthetic", "a" * 64, "b" * 64, now.isoformat())
    checkpoint = store.checkpoint()
    c675_request = {"schema": "OBSIDIA_C675_AUTHORITY_EXTENSION_ANCHOR_REQUEST_CANDIDATE_V1",
        "registry_id": "P1-C675-C132-LAB", "candidate_payload_includes_authority_extension": True,
        "native_publisher_input": {"snapshot": {"registry_id": "P1-C675-C132-LAB",
            "registry_version": 7, "state_sha256": "c" * 64}},
        "merkle_seal": {"merkle_root_sha256": "d" * 64}}
    c675_request["request_sha256"] = _sha256(c675_request)
    anchor_body = {"schema": "OBSIDIA_G4Q_EXTERNAL_STATE_ANCHOR_CANDIDATE_V1",
        "registry_id": "P1-C675-C132-LAB", "anchor_version": 4}
    anchor = {**anchor_body, "anchor_id": _sha256(anchor_body)}
    c675_receipt = {"anchor": anchor, "signature_base64": "not-verified-by-this-binding-helper"}
    consumer_binding = c132_c675_consumer_binding(c675_request, c675_receipt)
    external_request = store.prepare_external_checkpoint_request(consumer_binding=consumer_binding)

    witness = ed25519.Ed25519PrivateKey.generate()
    receipt_body = {"schema": "OBSIDIA_C132_MONOTONIC_WITNESS_RECEIPT_V1",
        "namespace": "P1_C132_NONCE_REPLAY", "witness_id": "SYNTHETIC-WITNESS",
        "monotonic_counter": checkpoint["sequence"],
        "checkpoint_sha256": checkpoint["checkpoint_sha256"],
        "chain_head_sha256": checkpoint["chain_head_sha256"],
        "merkle_root_sha256": checkpoint["merkle_root_sha256"],
        "request_sha256": external_request["request_sha256"],
        "consumer_binding": consumer_binding,
        "consumer_binding_sha256": _sha256(consumer_binding),
        "issued_utc": (now - timedelta(seconds=1)).isoformat(),
        "expires_utc": (now + timedelta(minutes=5)).isoformat()}
    receipt = {**receipt_body, "signature_base64": base64.b64encode(
        witness.sign(_canonical(receipt_body))).decode("ascii")}
    public_key = tmp_path / "c132-c675-witness-public.pem"
    public_key.write_bytes(witness.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))

    review = verify_c132_external_checkpoint_for_c675(
        local_checkpoint=checkpoint, external_request=external_request,
        receipt=receipt, witness_public_key_path=public_key,
        c675_request=c675_request, c675_receipt=c675_receipt, now=now)
    assert review["status"] == "C132_C675_CHECKPOINT_CRYPTOGRAPHICALLY_BOUND_UNTRUSTED"
    assert review["cryptographic_signature_valid"] is True
    assert review["c675_binding_verified"] is True
    assert review["witness_recognized"] is False
    assert review["anti_rollback_proven"] is False

    altered_c675 = {**c675_request, "merkle_seal": {"merkle_root_sha256": "e" * 64}}
    altered_c675["request_sha256"] = _sha256({k: v for k, v in altered_c675.items()
        if k != "request_sha256"})
    refused = verify_c132_external_checkpoint_for_c675(
        local_checkpoint=checkpoint, external_request=external_request,
        receipt=receipt, witness_public_key_path=public_key,
        c675_request=altered_c675, c675_receipt=c675_receipt, now=now)
    assert refused["status"] == "HOLD_C132_EXTERNAL_REQUEST_BINDING_MISMATCH"
    assert refused["c675_binding_verified"] is False
    assert refused["anti_rollback_proven"] is False
