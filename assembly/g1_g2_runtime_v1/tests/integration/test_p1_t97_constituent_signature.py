from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
import hashlib
import json

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.x509.oid import NameOID

from scripts.obsidia_founder_constituent_signature_v1 import (
    ALGORITHM,
    RESPONSE_SCHEMA,
)
from scripts.obsidia_founder_genesis_candidate_v1 import (
    import_constituent_signature,
    prepare_constituent_declaration,
    prepare_constituent_signature_dossier,
    verify_constituent_signature,
)
from scripts.obsidia_p1_genesis_g4q_v1 import prepare_genesis_g4q_transition


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _fixture(tmp_path, *, scope="INITIAL_INTERNAL_AUTHORITY_DECLARATION"):
    constitution = tmp_path / "constitution.bin"
    constitution.write_bytes(b"synthetic constitution v1")
    private = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "LAB-FOUNDER")])
    now = datetime.now(timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(private.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=3))
            .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
            .sign(private, hashes.SHA256()))
    der = cert.public_bytes(serialization.Encoding.DER)
    sha1 = cert.fingerprint(hashes.SHA1()).hex().upper()
    declaration = prepare_constituent_declaration(
        declared_identity_id="LAB-FOUNDER",
        constitution_ref=f"LAB-CONSTITUTION:SHA256:{_sha(constitution.read_bytes())}",
        g4p_public_key_id=_sha(der), constituent_scope=scope,
        contract_version="1.0-candidate", source_ref="LAB_FIXTURE")
    dossier = prepare_constituent_signature_dossier(
        declaration=declaration, constitution_path=constitution,
        public_certificate_der=der, now=now,
        expected_certificate_thumbprint=sha1, expected_certificate_cn="LAB-FOUNDER")
    signing_input = base64.b64decode(dossier["signing_input_base64"])
    signature = private.sign(signing_input, padding.PKCS1v15(), hashes.SHA256())
    response = {
        "schema": RESPONSE_SCHEMA,
        "signed_payload_sha256": dossier["signed_payload_sha256"],
        "signing_input_sha256": dossier["signing_input_sha256"],
        "signature_algorithm": ALGORITHM,
        "certificate_der_sha256": _sha(der),
        "certificate_thumbprint_sha1": sha1,
        "signature_base64": base64.b64encode(signature).decode("ascii"),
    }
    return constitution, private, der, sha1, declaration, dossier, response


def test_constituent_signature_valid_and_separate_from_g4p(tmp_path):
    constitution, _, _, _, declaration, dossier, response = _fixture(tmp_path)
    assert dossier["signature_g4p_reusable"] is False
    assert dossier["signing_input_base64"]
    package = import_constituent_signature(dossier=dossier, response=response)
    assert package["status"] == "IMPORTED_UNVERIFIED"
    receipt = verify_constituent_signature(
        declaration=declaration, constitution_path=constitution,
        dossier=dossier, response=response, replay_db=tmp_path / "nonce.sqlite")
    assert receipt["status"] == "CONSTITUENT_SIGNATURE_CRYPTOGRAPHICALLY_VALID"
    assert receipt["identity_civilly_verified"] is False
    assert receipt["identity_key_binding_verified"] is False
    assert receipt["constituent_authority_qualified"] is False
    assert receipt["authority_registered"] is False
    assert receipt["authority_activated"] is False
    assert receipt["authorizing"] is False


def test_modified_content_or_scope_is_rejected(tmp_path):
    constitution, _, _, _, declaration, dossier, response = _fixture(tmp_path)
    changed = json.loads(json.dumps(declaration))
    changed["declaration"]["constituent_scope"] = "EXPANDED_SCOPE"
    changed["provenance"]["payload_sha256"] = _sha(json.dumps(
        changed["declaration"], sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode())
    with pytest.raises(ValueError, match="CONSTITUENT_SIGNATURE_DECLARATION_BINDING_MISMATCH"):
        verify_constituent_signature(
            declaration=changed, constitution_path=constitution,
            dossier=dossier, response=response, replay_db=tmp_path / "nonce.sqlite")


def test_wrong_signing_key_and_wrong_certificate_are_rejected(tmp_path):
    constitution, _, der, _, declaration, dossier, response = _fixture(tmp_path)
    wrong_key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    wrong_sig = wrong_key.sign(base64.b64decode(dossier["signing_input_base64"]),
                               padding.PKCS1v15(), hashes.SHA256())
    wrong_response = dict(response, signature_base64=base64.b64encode(wrong_sig).decode("ascii"))
    with pytest.raises(ValueError, match="CONSTITUENT_SIGNATURE_CRYPTOGRAPHIC_INVALID"):
        verify_constituent_signature(
            declaration=declaration, constitution_path=constitution,
            dossier=dossier, response=wrong_response, replay_db=tmp_path / "nonce.sqlite")
    tampered_dossier = dict(dossier, public_certificate_der_base64=base64.b64encode(b"other cert").decode())
    with pytest.raises(ValueError):
        verify_constituent_signature(
            declaration=declaration, constitution_path=constitution,
            dossier=tampered_dossier, response=response, replay_db=tmp_path / "nonce.sqlite")


def test_wrong_constitution_reference_and_modified_constitution_are_rejected(tmp_path):
    constitution, _, _, _, declaration, dossier, response = _fixture(tmp_path)
    changed_ref = json.loads(json.dumps(declaration))
    changed_ref["declaration"]["constitution_ref"] = "OTHER-CONSTITUTION:SHA256:" + "0" * 64
    changed_ref["provenance"]["payload_sha256"] = _sha(json.dumps(
        changed_ref["declaration"], sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode())
    with pytest.raises(ValueError, match="CONSTITUENT_SIGNATURE_DECLARATION_BINDING_MISMATCH"):
        verify_constituent_signature(
            declaration=changed_ref, constitution_path=constitution,
            dossier=dossier, response=response, replay_db=tmp_path / "wrong-ref.sqlite")
    constitution.write_bytes(b"modified constitution")
    with pytest.raises(ValueError, match="CONSTITUTION_REFERENCE_INTEGRITY_MISMATCH"):
        verify_constituent_signature(
            declaration=declaration, constitution_path=constitution,
            dossier=dossier, response=response, replay_db=tmp_path / "nonce.sqlite")


def test_g4p_response_cannot_be_imported_as_genesis_signature(tmp_path):
    _, _, _, _, _, dossier, _ = _fixture(tmp_path)
    g4p_response = {"schema": "OBSIDIA_G4P_FOUNDER_CHALLENGE_RESPONSE_V1",
                    "signature_base64": "AA=="}
    with pytest.raises(ValueError, match="CONSTITUENT_SIGNATURE_RESPONSE_SCHEMA_INVALID"):
        import_constituent_signature(dossier=dossier, response=g4p_response)


def test_replay_is_rejected_and_g4q_requires_prior_receipt(tmp_path):
    constitution, _, _, _, declaration, dossier, response = _fixture(tmp_path)
    replay_db = tmp_path / "nonce.sqlite"
    receipt = verify_constituent_signature(
        declaration=declaration, constitution_path=constitution,
        dossier=dossier, response=response, replay_db=replay_db)
    replay = verify_constituent_signature(
        declaration=declaration, constitution_path=constitution,
        dossier=dossier, response=response, replay_db=replay_db)
    assert replay["status"] == "HOLD"
    assert replay["reason"] == "CONSTITUENT_SIGNATURE_NONCE_REPLAYED"
    transition = prepare_genesis_g4q_transition(
        declaration=declaration,
        g4p_dir="C:/Users/User/Downloads/G4Q_Q3_RECOVERED_G4P_PUBLIC",
        constituent_signature_dossier=dossier,
        constituent_signature_response=response,
        constituent_signature_receipt=receipt,
        constitution_path=constitution,
        constituent_signature_replay_db=replay_db)
    consumed = transition["constituent_signature"]["verification"]
    assert consumed["status"] == "CONSTITUENT_SIGNATURE_CRYPTOGRAPHICALLY_VALID"
    assert consumed["authorizing"] is False
    assert transition["constituent_signature"]["authority_registered"] is False
    assert transition["constituent_signature"]["authority_activated"] is False
    assert transition["status"] == "PREPARED_WITH_BLOCKERS"
    assert "CIVIL_IDENTITY_CERTIFICATION_MISSING" in transition["blockers"]
    assert transition["registration_request"]["registered"] is False


def test_missing_signature_stays_a_g4q_blocker(tmp_path):
    _, _, _, _, declaration, _, _ = _fixture(tmp_path)
    transition = prepare_genesis_g4q_transition(
        declaration=declaration,
        g4p_dir="C:/Users/User/Downloads/G4Q_Q3_RECOVERED_G4P_PUBLIC")
    assert "CONSTITUENT_DECLARATION_SIGNATURE_MISSING" in transition["blockers"]
    assert transition["constituent_signature"]["cryptographic_signature_valid"] is False


def test_native_cli_import_and_verify_write_distinct_candidate_receipts(tmp_path):
    from scripts.obsidia_p1_admin_cli_v1 import main as admin_main

    constitution, _, _, _, declaration, dossier, response = _fixture(tmp_path)
    declaration_path = tmp_path / "declaration.json"
    dossier_path = tmp_path / "dossier.json"
    response_path = tmp_path / "response.json"
    package_path = tmp_path / "package.json"
    receipt_path = tmp_path / "receipt.json"
    replay_db = tmp_path / "replay.sqlite"
    for path, obj in ((declaration_path, declaration), (dossier_path, dossier), (response_path, response)):
        path.write_text(json.dumps(obj), encoding="utf-8")
    assert admin_main(["founder", "signature-import", "--dossier", str(dossier_path),
                       "--response", str(response_path), "--output", str(package_path)]) == 0
    assert admin_main(["founder", "signature-verify", "--declaration", str(declaration_path),
                       "--constitution", str(constitution), "--package", str(package_path),
                       "--replay-db", str(replay_db), "--output", str(receipt_path)]) == 0
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    assert receipt["cryptographic_signature_valid"] is True
    assert receipt["authorizing"] is False
