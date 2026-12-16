"""P1 Genesis to G4P/G4Q/C655/C675/C875 candidate convergence.

Uses recovered native verifiers read-only. Prepares unsigned transition records;
it never signs evidence, writes an anchor, registers a mandate, or authorizes
execution. C655/C675/C875 sources remain the existing lab implementations.
"""
from __future__ import annotations

import base64
from dataclasses import asdict
import hashlib
import importlib.util
import json
import os
import secrets
import sqlite3
import sys
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


DOWNLOADS = Path.home() / "Downloads"
G4P_PUBLIC = DOWNLOADS / "G4Q_Q3_RECOVERED_G4P_PUBLIC"
G4Q_RECON = DOWNLOADS / "G4Q_Q_P1_FOUNDER_TRUST_RECONCILIATION"
C655_ROOT = DOWNLOADS / "P1_C655001_C665000_G4Q_SOVEREIGN_PROMOTION_GATES"
C675_ROOT = DOWNLOADS / "P1_C665001_C675000_G4Q_EXTERNAL_STATE_ANCHOR"
C875_ROOT = DOWNLOADS / "P1_C865001_C875000_G4Q_PERSISTENT_TRUST_CANDIDATE"
G4QM_ARCHIVE = G4Q_RECON / "evidence" / "public" / "OBSIDIA_G4QM_FIXED_PUBLIC_EVIDENCE.zip"
G4QM_MODULE = (C655_ROOT / "reference" / "C585000" / "g4q_reference" /
               "sources" / "g4q" / "obsidure_founder_evidence_bridge_g4qm_v1.py")
G4Q_REFERENCE = C675_ROOT / "reference" / "C585000" / "g4q_reference"
G4Q_SOURCES = G4Q_REFERENCE / "sources" / "g4q"
G4Q_LAB_REGISTRY = C675_ROOT / "src" / "g4q_lab_registry.py"
C675_ANCHOR = C675_ROOT / "src" / "g4q_external_state_anchor.py"
C875_ADAPTER = (C875_ROOT / "reference" / "C715000" / "src" /
                "persistent_g4q_trust.py")
BOOTSTRAP_POLICY = C675_ROOT / "G4Q_BOOTSTRAP_POLICY_CANDIDATE.json"
P1_R06B_G4P_RECEIPT = (Path(__file__).resolve().parents[1] / "candidate_artifacts" /
                       "p1_r06b" / "g4p" / "native_possession_result_pc2.json")
P1_R06B_G4P_RECEIPT_SHA256 = "6261864f7b0480ec129f634fdd72073d2646f3433f9eab9aa5a5c4e9bbdd26fe"
# No constituent trust root has been recognized in the P1 candidate config.
PINNED_G4Q_CONSTITUENT_ROOT_SHA256: str | None = "3482ccfe2d182d89ce7266a25387d0511c6c8e22ff9623ef2c04ca1cfa65e7a2"
CONSTITUENT_POLICY_AUTH_SCHEMA = "OBSIDIA_CONSTITUENT_POLICY_AUTHENTICATION_V2"
CONSTITUENT_POLICY_AUTH_DOMAIN = b"OBSIDIA-CONSTITUENT-POLICY-AUTHENTICATION-V2\x00"
CONSTITUENT_POLICY_SIGNATURE_DOSSIER_SCHEMA = "OBSIDIA_G4Q_CONSTITUENT_POLICY_SIGNATURE_DOSSIER_V1"
CONSTITUENT_POLICY_SIGNATURE_RESPONSE_SCHEMA = "OBSIDIA_G4Q_CONSTITUENT_POLICY_SIGNATURE_RESPONSE_V1"
CONSTITUENT_POLICY_RSA_ALGORITHM = "RSASSA-PKCS1-v1_5-SHA256"
G4Q_CHALLENGE_SCHEMA = "OBSIDIA_G4Q_ISSUER_CHALLENGE_V1"
G4Q_CHALLENGE_PURPOSE = "CIVIL_IDENTITY_TO_EXISTING_FOUNDER_KEY_BINDING"
G4Q_CHALLENGE_AUDIENCE = "OBSIDIA:G4Q:FOUNDER_KEY_BINDING"
G4Q_CHALLENGE_SCOPE = "HUMAN_IDENTITY_TO_KEY"
G4P_FOUNDER_CERTIFICATE_SHA256 = "3482ccfe2d182d89ce7266a25387d0511c6c8e22ff9623ef2c04ca1cfa65e7a2"
G4P_FOUNDER_SPKI_SHA256 = "574af12da7e5f5c4e2fd68f4ba0554ce9c5be456053226cc5f00a02c115f7312"


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical(value: Any) -> bytes:
    """Return the stable UTF-8 encoding used by signed P1 evidence envelopes."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode("utf-8")


def _valid_hash(value: Any) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(ch in "0123456789abcdef" for ch in value.lower())


def inspect_constituent_root_certificate(certificate_der: bytes, *, now: datetime | None = None,
                                         expected_der_sha256: str | None = None,
                                         expected_spki_sha256: str | None = None) -> dict[str, Any]:
    """Check a directly pinned constituent signing certificate, not a CA issuer."""
    try:
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding, rsa
        from cryptography.x509.oid import ExtensionOID, NameOID
        cert = x509.load_der_x509_certificate(certificate_der)
        der_hash = _sha(certificate_der)
        spki = cert.public_key().public_bytes(serialization.Encoding.DER,
            serialization.PublicFormat.SubjectPublicKeyInfo)
        spki_hash = _sha(spki)
        current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        common_names = cert.subject.get_attributes_for_oid(NameOID.COMMON_NAME)
        if (expected_der_sha256 and der_hash != expected_der_sha256.lower()) or (
                expected_spki_sha256 and spki_hash != expected_spki_sha256.lower()):
            return {"status": "HOLD_ROOT_CERTIFICATE_FINGERPRINT_MISMATCH",
                "certificate_der_sha256": der_hash, "spki_sha256": spki_hash,
                "root_recognized": False, "authorizing": False}
        if cert.issuer != cert.subject:
            return {"status": "HOLD_ROOT_CERTIFICATE_NOT_SELF_ISSUED",
                "certificate_der_sha256": der_hash, "spki_sha256": spki_hash,
                "root_recognized": False, "authorizing": False}
        key = cert.public_key()
        if not isinstance(key, rsa.RSAPublicKey) or key.key_size < 3072:
            return {"status": "HOLD_ROOT_CERTIFICATE_RSA_REQUIREMENT_FAILED",
                "certificate_der_sha256": der_hash, "spki_sha256": spki_hash,
                "root_recognized": False, "authorizing": False}
        try:
            usage = cert.extensions.get_extension_for_oid(ExtensionOID.KEY_USAGE).value
            if not usage.digital_signature or usage.key_cert_sign or usage.crl_sign:
                return {"status": "HOLD_ROOT_CERTIFICATE_KEY_USAGE_INCOMPATIBLE",
                    "certificate_der_sha256": der_hash, "spki_sha256": spki_hash,
                    "key_usage": {"digital_signature": usage.digital_signature,
                        "key_cert_sign": usage.key_cert_sign, "crl_sign": usage.crl_sign},
                    "root_recognized": False, "authorizing": False}
        except x509.ExtensionNotFound:
            return {"status": "HOLD_ROOT_CERTIFICATE_KEY_USAGE_MISSING",
                "certificate_der_sha256": der_hash, "spki_sha256": spki_hash,
                "root_recognized": False, "authorizing": False}
        try:
            constraints = cert.extensions.get_extension_for_oid(ExtensionOID.BASIC_CONSTRAINTS).value
            if constraints.ca:
                return {"status": "HOLD_ROOT_CERTIFICATE_MUST_NOT_BE_A_CIVIL_ISSUING_CA",
                    "certificate_der_sha256": der_hash, "spki_sha256": spki_hash,
                    "root_recognized": False, "authorizing": False}
        except x509.ExtensionNotFound:
            constraints = None
        if not cert.not_valid_before_utc <= current < cert.not_valid_after_utc:
            return {"status": "HOLD_ROOT_CERTIFICATE_OUTSIDE_VALIDITY_WINDOW",
                "certificate_der_sha256": der_hash, "spki_sha256": spki_hash,
                "not_before_utc": cert.not_valid_before_utc.isoformat(),
                "not_after_utc": cert.not_valid_after_utc.isoformat(),
                "root_recognized": False, "authorizing": False}
        key.verify(cert.signature, cert.tbs_certificate_bytes,
            padding.PKCS1v15(), cert.signature_hash_algorithm)
        return {"status": "ROOT_CERTIFICATE_COMPATIBLE_FOR_DIRECT_POLICY_SIGNATURE",
            "certificate_der_sha256": der_hash, "spki_sha256": spki_hash,
            "subject": cert.subject.rfc4514_string(), "issuer": cert.issuer.rfc4514_string(),
            "common_name": common_names[0].value if common_names else None,
            "signature_algorithm": cert.signature_algorithm_oid.dotted_string,
            "signature_hash": cert.signature_hash_algorithm.name,
            "public_key_algorithm": "RSA", "public_key_size": key.key_size,
            "key_usage": {"digital_signature": True, "key_cert_sign": False,
                "crl_sign": False},
            "basic_constraints_ca": constraints.ca if constraints else None,
            "not_before_utc": cert.not_valid_before_utc.isoformat(),
            "not_after_utc": cert.not_valid_after_utc.isoformat(),
            "root_recognized": False, "authorizing": False,
            "issuer_certificate_capability": False}
    except Exception as exc:
        return {"status": f"HOLD_ROOT_CERTIFICATE_INVALID:{type(exc).__name__}",
            "root_recognized": False, "authorizing": False}


def _constituent_policy_auth_payload(policy_body: dict[str, Any], *, root_der_sha256: str,
                                     issued_utc: str, expires_utc: str,
                                     signature_algorithm: str) -> dict[str, Any]:
    return {"schema": CONSTITUENT_POLICY_AUTH_SCHEMA,
        "policy_schema": policy_body.get("schema"),
        "signed_policy_sha256": _sha(_canonical(policy_body)),
        "root_certificate_der_sha256": root_der_sha256,
        "issued_utc": issued_utc, "expires_utc": expires_utc,
        "signature_algorithm": signature_algorithm}


def prepare_g4q_constituent_policy_signature_dossier(*, policy_body: dict[str, Any],
        root_certificate_der: bytes, now: datetime | None = None,
        expires_utc: str | None = None,
        expected_der_sha256: str | None = "3482ccfe2d182d89ce7266a25387d0511c6c8e22ff9623ef2c04ca1cfa65e7a2",
        expected_spki_sha256: str | None = "574af12da7e5f5c4e2fd68f4ba0554ce9c5be456053226cc5f00a02c115f7312") -> dict[str, Any]:
    """Prepare precise v2 policy-authentication bytes; never accesses a private key."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes
    cert_review = inspect_constituent_root_certificate(root_certificate_der, now=now,
        expected_der_sha256=expected_der_sha256, expected_spki_sha256=expected_spki_sha256)
    if cert_review.get("status") != "ROOT_CERTIFICATE_COMPATIBLE_FOR_DIRECT_POLICY_SIGNATURE":
        raise ValueError(cert_review.get("status", "ROOT_CERTIFICATE_NOT_COMPATIBLE"))
    if (type(policy_body) is not dict or policy_body.get("schema") != "OBSIDIA_G4Q_BOOTSTRAP_POLICY_V1"
            or policy_body.get("status") != "CONSTITUENTLY_RECOGNIZED"
            or policy_body.get("sovereign_activation") is not False
            or not isinstance(policy_body.get("issuers"), list)
            or policy_body.get("founder_decision_ids") != [f"D{i}" for i in range(1, 9)]):
        raise ValueError("G4Q_INITIAL_CONSTITUENT_POLICY_BODY_INVALID")
    current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    cert = x509.load_der_x509_certificate(root_certificate_der)
    issued = current.replace(microsecond=0)
    if expires_utc is None:
        expiry = cert.not_valid_after_utc.replace(microsecond=0)
    else:
        expiry = datetime.fromisoformat(expires_utc.replace("Z", "+00:00"))
        if expiry.tzinfo is None:
            raise ValueError("POLICY_EXPIRY_MUST_BE_TIMEZONE_AWARE")
        expiry = expiry.astimezone(timezone.utc).replace(microsecond=0)
    if not issued < expiry <= cert.not_valid_after_utc:
        raise ValueError("POLICY_VALIDITY_WINDOW_OUTSIDE_ROOT_CERTIFICATE")
    issued_text = issued.isoformat().replace("+00:00", "Z")
    expiry_text = expiry.isoformat().replace("+00:00", "Z")
    payload = _constituent_policy_auth_payload(policy_body,
        root_der_sha256=cert_review["certificate_der_sha256"], issued_utc=issued_text,
        expires_utc=expiry_text, signature_algorithm=CONSTITUENT_POLICY_RSA_ALGORITHM)
    signing_input = CONSTITUENT_POLICY_AUTH_DOMAIN + _canonical(payload)
    return {"schema": CONSTITUENT_POLICY_SIGNATURE_DOSSIER_SCHEMA,
        "status": "PREPARED_AWAITING_HUMAN_SIGNATURE",
        "policy_body": policy_body,
        "policy_body_sha256": _sha(_canonical(policy_body)),
        "root_certificate_der_base64": base64.b64encode(root_certificate_der).decode("ascii"),
        "root_certificate_der_sha256": cert_review["certificate_der_sha256"],
        "certificate_der_sha256": cert_review["certificate_der_sha256"],
        "root_spki_sha256": cert_review["spki_sha256"],
        "signed_authentication_payload": payload,
        "signed_authentication_payload_sha256": _sha(_canonical(payload)),
        "signature_algorithm": CONSTITUENT_POLICY_RSA_ALGORITHM,
        "signing_input_base64": base64.b64encode(signing_input).decode("ascii"),
        "signing_input_sha256": _sha(signing_input),
        "certificate_thumbprint_sha1": cert.fingerprint(hashes.SHA1()).hex().upper(),
        "issued_utc": issued_text, "expires_utc": expiry_text,
        "private_key_loaded": False, "signature_created": False,
        "root_recognized": False, "authorizing": False}


def import_g4q_constituent_policy_signature(*, dossier: dict[str, Any],
                                             response: dict[str, Any],
                                             now: datetime | None = None) -> dict[str, Any]:
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import padding
    if dossier.get("schema") != CONSTITUENT_POLICY_SIGNATURE_DOSSIER_SCHEMA:
        raise ValueError("G4Q_POLICY_SIGNATURE_DOSSIER_INVALID")
    expected_fields = {"schema", "signed_authentication_payload_sha256",
        "signing_input_sha256", "certificate_der_sha256", "certificate_thumbprint_sha1",
        "signature_algorithm", "signature_base64"}
    if (type(response) is not dict or response.get("schema") != CONSTITUENT_POLICY_SIGNATURE_RESPONSE_SCHEMA
            or set(response) != expected_fields):
        raise ValueError("G4Q_POLICY_SIGNATURE_RESPONSE_SCHEMA_INVALID")
    for field in ("signed_authentication_payload_sha256", "signing_input_sha256",
                  "certificate_der_sha256", "certificate_thumbprint_sha1", "signature_algorithm"):
        expected = (dossier.get("signed_authentication_payload_sha256") if field == "signed_authentication_payload_sha256"
            else dossier.get(field))
        if response.get(field) != expected:
            raise ValueError(f"G4Q_POLICY_SIGNATURE_RESPONSE_BINDING_INVALID:{field}")
    signing_input = base64.b64decode(dossier["signing_input_base64"], validate=True)
    payload = dossier.get("signed_authentication_payload")
    if (_sha(signing_input) != dossier.get("signing_input_sha256")
            or signing_input != CONSTITUENT_POLICY_AUTH_DOMAIN + _canonical(payload)
            or _sha(_canonical(payload)) != dossier.get("signed_authentication_payload_sha256")
            or _sha(_canonical(dossier.get("policy_body"))) != dossier.get("policy_body_sha256")):
        raise ValueError("G4Q_POLICY_SIGNATURE_DOSSIER_INTEGRITY_INVALID")
    cert_der = base64.b64decode(dossier["root_certificate_der_base64"], validate=True)
    cert = x509.load_der_x509_certificate(cert_der)
    if (cert.fingerprint(hashes.SHA1()).hex().upper() != dossier.get("certificate_thumbprint_sha1")
            or _sha(cert_der) != dossier.get("root_certificate_der_sha256")
            or dossier.get("certificate_der_sha256") != _sha(cert_der)):
        raise ValueError("G4Q_POLICY_SIGNATURE_DOSSIER_CERTIFICATE_BINDING_INVALID")
    expected_payload = _constituent_policy_auth_payload(dossier["policy_body"],
        root_der_sha256=_sha(cert_der), issued_utc=dossier.get("issued_utc"),
        expires_utc=dossier.get("expires_utc"),
        signature_algorithm=dossier.get("signature_algorithm"))
    if payload != expected_payload:
        raise ValueError("G4Q_POLICY_SIGNATURE_DOSSIER_AUTHENTICATION_FIELDS_INVALID")
    cert_review = inspect_constituent_root_certificate(cert_der, now=now,
        expected_der_sha256=dossier.get("root_certificate_der_sha256"),
        expected_spki_sha256=dossier.get("root_spki_sha256"))
    if cert_review.get("status") != "ROOT_CERTIFICATE_COMPATIBLE_FOR_DIRECT_POLICY_SIGNATURE":
        raise ValueError(cert_review.get("status", "ROOT_CERTIFICATE_INVALID"))
    signature = base64.b64decode(response.get("signature_base64", ""), validate=True)
    try:
        cert.public_key().verify(signature, signing_input, padding.PKCS1v15(), hashes.SHA256())
    except Exception as exc:
        raise ValueError("G4Q_POLICY_SIGNATURE_CRYPTOGRAPHIC_INVALID") from exc
    auth = {"schema": CONSTITUENT_POLICY_AUTH_SCHEMA,
        "root_certificate_der_base64": dossier["root_certificate_der_base64"],
        "root_certificate_der_sha256": dossier["root_certificate_der_sha256"],
        "issued_utc": dossier["issued_utc"], "expires_utc": dossier["expires_utc"],
        "signature_algorithm": dossier["signature_algorithm"],
        "signed_policy_sha256": dossier["policy_body_sha256"],
        "signed_authentication_payload_sha256": dossier["signed_authentication_payload_sha256"],
        "signature_base64": response["signature_base64"]}
    policy = {**dossier["policy_body"], "policy_authentication": auth}
    verification = verify_constituent_policy_candidate(policy, now=now)
    if verification.get("cryptographic_signature_valid") is not True:
        raise ValueError(f"G4Q_IMPORTED_POLICY_CANDIDATE_INVALID:{verification.get('reason')}")
    return {"schema": "OBSIDIA_G4Q_SIGNED_CONSTITUENT_POLICY_CANDIDATE_V1",
        "status": "IMPORTED_CRYPTOGRAPHICALLY_VALID_UNRECOGNIZED_CANDIDATE",
        "policy": policy, "signature_cryptographically_valid": True,
        "verification": verification,
        "root_recognized": False, "authorizing": False}


def verify_constituent_policy_candidate(policy: dict[str, Any] | None, *,
                                        now: datetime | None = None) -> dict[str, Any]:
    return _verify_constituent_policy_signature(policy, pinned_root_sha256=None,
        require_pin=False, now=now)


def _verify_constituent_policy_signature(policy: dict[str, Any] | None, *,
        pinned_root_sha256: str | None, require_pin: bool,
        now: datetime | None = None) -> dict[str, Any]:
    """Verify v2 authentication: policy body, dates and crypto parameters are all signed."""
    hold = {"status": "HOLD", "cryptographic_signature_valid": False,
            "root_recognized": False, "authorizing": False, "sovereign_activation": False}
    if not isinstance(policy, dict):
        return {**hold, "reason": "CONSTITUENT_POLICY_MISSING"}
    auth = policy.get("policy_authentication")
    if not isinstance(auth, dict):
        return {**hold, "reason": "CONSTITUENT_POLICY_AUTHENTICATION_MISSING"}
    try:
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding, rsa
        from cryptography.x509.oid import ExtensionOID
        if auth.get("schema") != CONSTITUENT_POLICY_AUTH_SCHEMA:
            return {**hold, "reason": "CONSTITUENT_POLICY_AUTHENTICATION_SCHEMA_UNSUPPORTED"}
        if auth.get("signature_algorithm") != CONSTITUENT_POLICY_RSA_ALGORITHM:
            return {**hold, "reason": "CONSTITUENT_POLICY_SIGNATURE_ALGORITHM_UNSUPPORTED"}
        root_der = base64.b64decode(auth["root_certificate_der_base64"], validate=True)
        root_hash = _sha(root_der)
        if auth.get("root_certificate_der_sha256") != root_hash:
            return {**hold, "reason": "CONSTITUENT_POLICY_ROOT_FINGERPRINT_MISMATCH"}
        if require_pin and (not isinstance(pinned_root_sha256, str) or len(pinned_root_sha256) != 64):
            return {**hold, "reason": "G4Q_PINNED_CONSTITUENT_ROOT_NOT_CONFIGURED"}
        if pinned_root_sha256 and root_hash != pinned_root_sha256.lower():
            return {**hold, "reason": "CONSTITUENT_POLICY_ROOT_FINGERPRINT_MISMATCH"}
        root = x509.load_der_x509_certificate(root_der)
        key = root.public_key()
        if not isinstance(key, rsa.RSAPublicKey) or key.key_size < 3072:
            return {**hold, "reason": "CONSTITUENT_POLICY_ROOT_KEY_INCOMPATIBLE"}
        if root.issuer != root.subject:
            return {**hold, "reason": "CONSTITUENT_POLICY_ROOT_NOT_SELF_ISSUED"}
        try:
            usage = root.extensions.get_extension_for_oid(ExtensionOID.KEY_USAGE).value
            if not usage.digital_signature or usage.key_cert_sign or usage.crl_sign:
                return {**hold, "reason": "CONSTITUENT_POLICY_ROOT_KEY_USAGE_INCOMPATIBLE"}
        except x509.ExtensionNotFound:
            return {**hold, "reason": "CONSTITUENT_POLICY_ROOT_KEY_USAGE_MISSING"}
        try:
            if root.extensions.get_extension_for_oid(ExtensionOID.BASIC_CONSTRAINTS).value.ca:
                return {**hold, "reason": "CONSTITUENT_POLICY_ROOT_CA_NOT_ALLOWED"}
        except x509.ExtensionNotFound:
            pass
        try:
            key.verify(root.signature, root.tbs_certificate_bytes,
                padding.PKCS1v15(), root.signature_hash_algorithm)
        except Exception:
            return {**hold, "reason": "CONSTITUENT_POLICY_ROOT_SELF_SIGNATURE_INVALID"}
        body = {k: v for k, v in policy.items() if k != "policy_authentication"}
        body_hash = _sha(_canonical(body))
        issued_text, expires_text = auth.get("issued_utc"), auth.get("expires_utc")
        issued = datetime.fromisoformat(str(issued_text).replace("Z", "+00:00"))
        expires = datetime.fromisoformat(str(expires_text).replace("Z", "+00:00"))
        if not issued.tzinfo or not expires.tzinfo:
            return {**hold, "reason": "CONSTITUENT_POLICY_AUTHENTICATION_TIMEZONE_REQUIRED"}
        issued = issued.astimezone(timezone.utc)
        expires = expires.astimezone(timezone.utc)
        canonical_issued = issued.replace(microsecond=0).isoformat().replace("+00:00", "Z")
        canonical_expires = expires.replace(microsecond=0).isoformat().replace("+00:00", "Z")
        now_utc = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        if (issued_text != canonical_issued or expires_text != canonical_expires
                or not issued < expires or not issued <= now_utc < expires):
            return {**hold, "reason": "CONSTITUENT_POLICY_AUTHENTICATION_STALE"}
        if (not root.not_valid_before_utc <= now_utc < root.not_valid_after_utc
                or issued < root.not_valid_before_utc or expires > root.not_valid_after_utc):
            return {**hold, "reason": "CONSTITUENT_POLICY_ROOT_CERTIFICATE_STALE"}
        spki = key.public_bytes(serialization.Encoding.DER,
            serialization.PublicFormat.SubjectPublicKeyInfo)
        payload = _constituent_policy_auth_payload(body,
            root_der_sha256=root_hash, issued_utc=issued_text,
            expires_utc=expires_text, signature_algorithm=CONSTITUENT_POLICY_RSA_ALGORITHM)
        payload_hash = _sha(_canonical(payload))
        if (auth.get("signed_policy_sha256") != body_hash
                or auth.get("signed_authentication_payload_sha256") != payload_hash):
            return {**hold, "reason": "CONSTITUENT_POLICY_SIGNED_BINDING_MISMATCH"}
        signing_input = CONSTITUENT_POLICY_AUTH_DOMAIN + _canonical(payload)
        signature = base64.b64decode(auth["signature_base64"], validate=True)
        key.verify(signature, signing_input, padding.PKCS1v15(), hashes.SHA256())
        return {"status": "CRYPTOGRAPHICALLY_VERIFIED_POLICY_CANDIDATE",
            "reason": None, "cryptographic_signature_valid": True,
            "root_recognized": bool(pinned_root_sha256 and root_hash == pinned_root_sha256.lower()),
            "root_sha256": root_hash, "root_spki_sha256": _sha(spki),
            "policy_sha256": body_hash, "authentication_payload_sha256": payload_hash,
            "valid_until_utc": expires_text, "authorizing": False,
            "sovereign_activation": False}
    except Exception as exc:
        return {**hold, "reason": f"CONSTITUENT_POLICY_AUTHENTICATION_INVALID:{type(exc).__name__}"}


def _verify_preserved_genesis_history(reference: dict[str, Any]) -> dict[str, Any]:
    runtime = Path(__file__).resolve().parents[1]
    expected = {
        "T93": ("candidate_artifacts/p1_r08/genesis/founder_declaration_candidate.json",
                "e1c05f2c1b17b8c83a307a91ee9c52eae945dba9e521f3426ca7e11acd82b023"),
        "T98B": ("candidate_artifacts/p1_t97/constituent_signature_response.json",
                 "b71c5656fefafc5aabe1b8c44c5f0c48cb91b481568d2fc991110e315ba238e7"),
        "T98B_PACKAGE": ("candidate_artifacts/p1_t97/constituent_signature_package.json",
                         "6b821fa29552b69553ecb9bccfa4b2b408a57159a316f73fdb57957c25d26997"),
        "T99": ("candidate_artifacts/p1_t97/constituent_signature_verification_receipt.json",
                "872c4b4692c9f4eaa71f009586cc0179db7adc2824338aed4ba00192c4a1aef9"),
        "T100": ("candidate_artifacts/p1_t97/genesis_g4q_transition_with_signature_candidate.json",
                 "1f62e8ed8d3aa570041f7efd63647602bbcd86e21a4054e13a1f93f25bc6ecc3"),
    }
    supplied = reference.get("evidence_sha256_by_id") if isinstance(reference, dict) else None
    observed: dict[str, str] = {}
    for evidence_id, (relative, expected_hash) in expected.items():
        path = runtime / relative
        if not path.is_file():
            return {"verified": False, "reason": f"PRESERVED_GENESIS_EVIDENCE_MISSING:{evidence_id}"}
        actual = _sha(path.read_bytes())
        if actual != expected_hash or not isinstance(supplied, dict) or supplied.get(evidence_id) != actual:
            return {"verified": False, "reason": f"PRESERVED_GENESIS_EVIDENCE_HASH_MISMATCH:{evidence_id}"}
        observed[evidence_id] = actual
    try:
        receipt = _load_json(runtime / expected["T99"][0])
        declaration = _load_json(runtime / expected["T93"][0])
        t100 = _load_json(runtime / expected["T100"][0])
    except Exception as exc:
        return {"verified": False, "reason": f"PRESERVED_GENESIS_EVIDENCE_PARSE_ERROR:{type(exc).__name__}"}
    receipt_ok = bool(receipt.get("schema") == "OBSIDIA_FOUNDER_CONSTITUENT_SIGNATURE_VERIFICATION_RECEIPT_V1"
        and receipt.get("status") == "CONSTITUENT_SIGNATURE_CRYPTOGRAPHICALLY_VALID"
        and receipt.get("cryptographic_signature_valid") is True
        and receipt.get("authorizing") is False
        and receipt.get("identity_civilly_verified") is False)
    declaration_hash = declaration.get("provenance", {}).get("payload_sha256")
    transition_hash = t100.get("source_transition_sha256") or _sha((runtime / expected["T100"][0]).read_bytes())
    linked = bool(reference.get("declaration_payload_sha256") == declaration_hash
        and reference.get("transition_sha256") == transition_hash
        and receipt_ok)
    return {"verified": linked, "reason": "HISTORICAL_GENESIS_EVIDENCE_HASH_MATCHED" if linked else "GENESIS_HISTORY_LINK_MISMATCH",
        "evidence_sha256_by_id": observed, "signature_cryptographically_verified_historically": receipt_ok,
        "signature_currently_fresh": False, "nonce_consumed": True, "authorizing": False}


class G4QCandidateNonceStore:
    """Append-only local candidate ledger; it does not resist database rollback."""
    def __init__(self, path: str | Path, *, allowed_root: str | Path):
        root = Path(allowed_root).resolve()
        target = Path(path).resolve()
        try:
            target.relative_to(root)
        except ValueError as exc:
            raise ValueError("G4Q_CANDIDATE_REPLAY_STORE_OUTSIDE_ALLOWED_ROOT") from exc
        if target == root or target.suffix.lower() not in {".sqlite", ".sqlite3", ".db"}:
            raise ValueError("G4Q_CANDIDATE_REPLAY_DATABASE_REQUIRED")
        target.parent.mkdir(parents=True, exist_ok=True)
        self.path = target
        with sqlite3.connect(target, timeout=15, isolation_level=None) as con:
            con.execute("PRAGMA journal_mode=WAL")
            con.execute("PRAGMA synchronous=FULL")
            con.execute("CREATE TABLE IF NOT EXISTS consumed_g4q_nonces (nonce TEXT PRIMARY KEY, certificate_sha256 TEXT NOT NULL, consumed_utc TEXT NOT NULL)")
            con.execute("CREATE TABLE IF NOT EXISTS issued_g4q_challenges (nonce TEXT PRIMARY KEY, challenge_id TEXT NOT NULL UNIQUE, challenge_sha256 TEXT NOT NULL UNIQUE, subject_id TEXT NOT NULL, certificate_sha256 TEXT NOT NULL, spki_sha256 TEXT NOT NULL, issuer_id TEXT NOT NULL, issuer_public_key_sha256 TEXT NOT NULL, jurisdiction_ref TEXT NOT NULL, scope TEXT NOT NULL, purpose TEXT NOT NULL, issued_utc TEXT NOT NULL, expires_utc TEXT NOT NULL)")

    def issue_challenge(self, challenge: dict[str, Any]) -> None:
        fields = {"schema", "challenge_id", "subject_id", "public_certificate_sha256",
            "public_key_spki_sha256", "issuer_id", "issuer_jurisdiction_ref", "scope",
            "required_issuer_scopes", "purpose", "audience", "nonce", "issuer_public_key_sha256", "issued_utc",
            "expires_utc", "policy_id", "policy_version", "policy_sha256",
            "issuer_certificate_chain_sha256"}
        if type(challenge) is not dict or set(challenge) != fields:
            raise ValueError("G4Q_CHALLENGE_FIELDS_INVALID")
        if (challenge.get("schema") != G4Q_CHALLENGE_SCHEMA
                or challenge.get("subject_id") != "FOUNDER-ETIENNE"
                or challenge.get("public_certificate_sha256") != G4P_FOUNDER_CERTIFICATE_SHA256
                or challenge.get("public_key_spki_sha256") != G4P_FOUNDER_SPKI_SHA256
                or challenge.get("scope") != G4Q_CHALLENGE_SCOPE
                or challenge.get("required_issuer_scopes") != ["HUMAN_IDENTITY_TO_KEY", "REVOCATION"]
                or challenge.get("purpose") != G4Q_CHALLENGE_PURPOSE
                or challenge.get("audience") != G4Q_CHALLENGE_AUDIENCE
                or not _valid_hash(challenge.get("nonce"))
                or not _valid_hash(challenge.get("issuer_public_key_sha256"))
                or not _valid_hash(challenge.get("policy_sha256"))
                or not _valid_hash(challenge.get("issuer_certificate_chain_sha256"))):
            raise ValueError("G4Q_CHALLENGE_CONTEXT_INVALID")
        if not all(_valid_hash(challenge.get(key)) for key in (
                "public_certificate_sha256", "public_key_spki_sha256")):
            raise ValueError("G4Q_CHALLENGE_KEY_REFERENCE_INVALID")
        with sqlite3.connect(self.path, timeout=15, isolation_level=None) as con:
            con.execute("PRAGMA synchronous=FULL")
            con.execute("BEGIN IMMEDIATE")
            con.execute("INSERT INTO issued_g4q_challenges VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (challenge["nonce"], challenge["challenge_id"], _sha(_canonical(challenge)),
                 challenge["subject_id"], challenge["public_certificate_sha256"],
                 challenge["public_key_spki_sha256"], challenge["issuer_id"],
                 challenge["issuer_public_key_sha256"],
                 challenge["issuer_jurisdiction_ref"], challenge["scope"], challenge["purpose"],
                 challenge["issued_utc"], challenge["expires_utc"]))
            con.commit()

    def verify_issued_challenge(self, challenge: dict[str, Any], *, now: datetime) -> dict[str, Any]:
        if type(challenge) is not dict or challenge.get("schema") != G4Q_CHALLENGE_SCHEMA:
            return {"valid": False, "reason": "G4Q_CHALLENGE_SCHEMA_INVALID", "authorizing": False}
        try:
            issued = datetime.fromisoformat(str(challenge["issued_utc"]).replace("Z", "+00:00"))
            expires = datetime.fromisoformat(str(challenge["expires_utc"]).replace("Z", "+00:00"))
            current = now.astimezone(timezone.utc)
            if (not issued.tzinfo or not expires.tzinfo or expires <= issued
                    or expires - issued > timedelta(minutes=15)
                    or not issued.astimezone(timezone.utc) <= current < expires.astimezone(timezone.utc)):
                return {"valid": False, "reason": "G4Q_CHALLENGE_EXPIRED_OR_INVALID_WINDOW", "authorizing": False}
        except Exception:
            return {"valid": False, "reason": "G4Q_CHALLENGE_TIME_INVALID", "authorizing": False}
        with sqlite3.connect(self.path, timeout=15) as con:
            row = con.execute("SELECT challenge_id,challenge_sha256,subject_id,certificate_sha256,spki_sha256,issuer_id,issuer_public_key_sha256,jurisdiction_ref,scope,purpose,issued_utc,expires_utc FROM issued_g4q_challenges WHERE nonce=?",
                (challenge.get("nonce"),)).fetchone()
            used = con.execute("SELECT 1 FROM consumed_g4q_nonces WHERE nonce=?", (challenge.get("nonce"),)).fetchone()
        if row is None:
            return {"valid": False, "reason": "G4Q_CHALLENGE_NOT_ISSUED_BY_NATIVE_PRODUCER", "authorizing": False}
        digest = _sha(_canonical(challenge))
        expected = (challenge.get("challenge_id"), digest, challenge.get("subject_id"),
            challenge.get("public_certificate_sha256"), challenge.get("public_key_spki_sha256"),
            challenge.get("issuer_id"), challenge.get("issuer_public_key_sha256"), challenge.get("issuer_jurisdiction_ref"),
            challenge.get("scope"), challenge.get("purpose"), challenge.get("issued_utc"),
            challenge.get("expires_utc"))
        if tuple(row) != expected:
            return {"valid": False, "reason": "G4Q_CHALLENGE_STORE_BINDING_MISMATCH", "authorizing": False}
        if used:
            return {"valid": False, "reason": "G4Q_CHALLENGE_REPLAYED", "authorizing": False}
        return {"valid": True, "reason": None, "challenge_sha256": digest, "authorizing": False}

    def consume(self, nonce: str, certificate_sha256: str, consumed_utc: str) -> None:
        if not nonce or not _valid_hash(certificate_sha256):
            raise ValueError("G4Q_REPLAY_CONTEXT_INVALID")
        with sqlite3.connect(self.path, timeout=15, isolation_level=None) as con:
            con.execute("PRAGMA synchronous=FULL")
            con.execute("BEGIN IMMEDIATE")
            con.execute("INSERT INTO consumed_g4q_nonces VALUES(?,?,?)",
                (nonce, certificate_sha256, consumed_utc))
            con.commit()


def _existing_g4p_founder_certificate_der() -> bytes:
    """Load only the preserved public G4P certificate and enforce its pinned refs."""
    response = _load_json(G4P_PUBLIC / "OBSIDURE_G4P_FOUNDER_CHALLENGE_RESPONSE.json")
    encoded = response.get("public_certificate_der_base64")
    der = base64.b64decode(encoded, validate=True)
    review = inspect_constituent_root_certificate(der,
        expected_der_sha256=G4P_FOUNDER_CERTIFICATE_SHA256,
        expected_spki_sha256=G4P_FOUNDER_SPKI_SHA256)
    if review.get("status") != "ROOT_CERTIFICATE_COMPATIBLE_FOR_DIRECT_POLICY_SIGNATURE":
        raise ValueError("G4Q_CHALLENGE_EXISTING_G4P_CERTIFICATE_NOT_VERIFIED")
    if response.get("founder_admin_id") != "FOUNDER-ETIENNE":
        raise ValueError("G4Q_CHALLENGE_G4P_SUBJECT_MISMATCH")
    return der


def prepare_g4q_identity_key_challenge(*, issuer_id: str,
        issuer_jurisdiction_ref: str, issuer_certificate_chain_der_base64: list[str],
        policy: dict[str, Any], policy_predecessor_envelopes: list[dict[str, Any]],
        replay_store: G4QCandidateNonceStore, ttl_seconds: int = 300,
        now: datetime | None = None) -> dict[str, Any]:
    """Issue a candidate G4Q challenge bound to the existing G4P key and recognized issuer."""
    current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    if type(ttl_seconds) is not int or not 30 <= ttl_seconds <= 900:
        raise ValueError("G4Q_CHALLENGE_TTL_OUTSIDE_30_TO_900_SECONDS")
    if not isinstance(issuer_id, str) or not issuer_id.strip() or not isinstance(issuer_jurisdiction_ref, str) or not issuer_jurisdiction_ref.strip():
        raise ValueError("G4Q_CHALLENGE_ISSUER_REFERENCE_REQUIRED")
    lineage = verify_constituent_policy_for_consumption(policy=_policy_value(policy),
        predecessor_envelopes=policy_predecessor_envelopes, now=current)
    if lineage.get("policy_consumption_valid") is not True:
        raise ValueError("G4Q_CHALLENGE_POLICY_SUCCESSION_NOT_VERIFIED")
    issuer_key_der, chain_error = _g4q_public_key_from_chain(
        issuer_certificate_chain_der_base64, now=current)
    if chain_error or issuer_key_der is None:
        raise ValueError(f"G4Q_CHALLENGE_ISSUER_CERTIFICATE_CHAIN_INVALID:{chain_error}")
    recognized, reason, row = _g4q_policy_issuer(_policy_value(policy), issuer_id=issuer_id,
        issuer_key_der=issuer_key_der, trusted_constituent_root_sha256=lineage.get("root_sha256"),
        now=current)
    if not recognized or not isinstance(row, dict):
        raise ValueError(f"G4Q_CHALLENGE_ISSUER_NOT_RECOGNIZED:{reason}")
    if issuer_jurisdiction_ref not in row.get("jurisdictions", []):
        raise ValueError("G4Q_CHALLENGE_ISSUER_JURISDICTION_NOT_RECOGNIZED")
    if not {"HUMAN_IDENTITY_TO_KEY", "REVOCATION"}.issubset(set(row.get("scopes", []))):
        raise ValueError("G4Q_CHALLENGE_ISSUER_REQUIRED_SCOPES_MISSING")
    founder_cert_der = _existing_g4p_founder_certificate_der()
    cert_review = inspect_constituent_root_certificate(founder_cert_der,
        expected_der_sha256=G4P_FOUNDER_CERTIFICATE_SHA256,
        expected_spki_sha256=G4P_FOUNDER_SPKI_SHA256)
    expires = current + timedelta(seconds=ttl_seconds)
    chain_digest = _sha(_canonical(issuer_certificate_chain_der_base64))
    challenge = {
        "schema": G4Q_CHALLENGE_SCHEMA,
        "challenge_id": secrets.token_hex(16),
        "subject_id": "FOUNDER-ETIENNE",
        "public_certificate_sha256": cert_review["certificate_der_sha256"],
        "public_key_spki_sha256": cert_review["spki_sha256"],
        "issuer_id": issuer_id,
        "issuer_jurisdiction_ref": issuer_jurisdiction_ref,
        "scope": G4Q_CHALLENGE_SCOPE,
        "required_issuer_scopes": ["HUMAN_IDENTITY_TO_KEY", "REVOCATION"],
        "purpose": G4Q_CHALLENGE_PURPOSE,
        "audience": G4Q_CHALLENGE_AUDIENCE,
        "nonce": secrets.token_hex(32),
        "issuer_public_key_sha256": _sha(issuer_key_der),
        "issued_utc": current.replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "expires_utc": expires.replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "policy_id": _policy_value(policy).get("policy_id"),
        "policy_version": _policy_value(policy).get("policy_version"),
        "policy_sha256": lineage["policy_sha256"],
        "issuer_certificate_chain_sha256": chain_digest,
    }
    replay_store.issue_challenge(challenge)
    return {"schema": "OBSIDIA_G4Q_CHALLENGE_PREPARATION_RESULT_V1",
        "status": "G4Q_CHALLENGE_ISSUED_CANDIDATE_NONAUTHORIZING",
        "challenge": challenge, "challenge_sha256": _sha(_canonical(challenge)),
        "policy_lineage_verified": True, "issuer_recognized": True,
        "nonce_consumed": False, "rollback_resistance": False,
        "civil_proof_created": False, "authorizing": False,
        "decision_authority": "KX108_ONLY"}


def verify_g4q_identity_key_challenge(*, challenge: dict[str, Any] | None,
        evidence: dict[str, Any], expected_nonce: str, policy: dict[str, Any],
        issuer_key_der: bytes, challenge_store: G4QCandidateNonceStore | None,
        now: datetime) -> dict[str, Any]:
    """Check issued challenge, exact signed-evidence bindings, issuer and current window."""
    if not isinstance(challenge, dict) or evidence.get("g4q_challenge") != challenge:
        return {"valid": False, "reason": "G4Q_CHALLENGE_MISSING_OR_PACKAGE_MISMATCH", "authorizing": False}
    if challenge_store is None:
        return {"valid": False, "reason": "G4Q_CHALLENGE_NATIVE_STORE_REQUIRED", "authorizing": False}
    issued_review = challenge_store.verify_issued_challenge(challenge, now=now)
    if issued_review.get("valid") is not True:
        return {**issued_review, "valid": False, "authorizing": False}
    binding = evidence.get("founder_key_binding", {})
    identity = evidence.get("civil_identity_attestation", {})
    revocation = evidence.get("revocation_snapshot", {})
    policy_body = _policy_value(policy)
    expected_chain_hash = _sha(_canonical(evidence.get("issuer_certificate_chain_der_base64")))
    if (challenge.get("subject_id") != "FOUNDER-ETIENNE"
            or challenge.get("public_certificate_sha256") != G4P_FOUNDER_CERTIFICATE_SHA256
            or challenge.get("public_key_spki_sha256") != G4P_FOUNDER_SPKI_SHA256
            or challenge.get("issuer_id") != binding.get("issuer_id")
            or challenge.get("issuer_id") != identity.get("issuer_id")
            or challenge.get("issuer_id") != revocation.get("issuer_id")
            or challenge.get("issuer_certificate_chain_sha256") != expected_chain_hash
            or challenge.get("issuer_public_key_sha256") != _sha(issuer_key_der)
            or challenge.get("scope") != G4Q_CHALLENGE_SCOPE
            or challenge.get("purpose") != G4Q_CHALLENGE_PURPOSE
            or challenge.get("audience") != G4Q_CHALLENGE_AUDIENCE
            or challenge.get("required_issuer_scopes") != ["HUMAN_IDENTITY_TO_KEY", "REVOCATION"]
            or challenge.get("nonce") != expected_nonce
            or challenge.get("nonce") != binding.get("challenge_nonce")
            or challenge.get("nonce") != identity.get("nonce")
            or challenge.get("public_certificate_sha256") != binding.get("public_certificate_sha256")
            or challenge.get("public_certificate_sha256") != identity.get("public_certificate_sha256")
            or identity.get("founder_id") != challenge.get("subject_id")
            or binding.get("founder_id") != challenge.get("subject_id")
            or binding.get("audience") != challenge.get("audience")
            or identity.get("audience") != challenge.get("audience")
            or identity.get("issuer_scope") != challenge.get("scope")
            or challenge.get("policy_id") != policy_body.get("policy_id")
            or challenge.get("policy_version") != policy_body.get("policy_version")
            or challenge.get("policy_sha256") != _sha(_canonical({k:v for k,v in policy_body.items() if k != "policy_authentication"}))
            or not isinstance(challenge.get("issuer_jurisdiction_ref"), str)
            or challenge.get("issuer_jurisdiction_ref") not in next((row.get("jurisdictions", [])
                for row in policy_body.get("issuers", []) if isinstance(row, dict)
                and row.get("issuer_id") == challenge.get("issuer_id")), [])):
        return {"valid": False, "reason": "G4Q_CHALLENGE_CONTEXT_DIVERGENCE", "authorizing": False}
    try:
        start = datetime.fromisoformat(str(challenge["issued_utc"]).replace("Z", "+00:00"))
        end = datetime.fromisoformat(str(challenge["expires_utc"]).replace("Z", "+00:00"))
        binding_start = datetime.fromisoformat(str(binding["issued_utc"]).replace("Z", "+00:00"))
        binding_end = datetime.fromisoformat(str(binding["expires_utc"]).replace("Z", "+00:00"))
        identity_start = datetime.fromisoformat(str(identity["issued_utc"]).replace("Z", "+00:00"))
        identity_end = datetime.fromisoformat(str(identity["expires_utc"]).replace("Z", "+00:00"))
        current = now.astimezone(timezone.utc)
        if (not all(x.tzinfo for x in (start, end, binding_start, binding_end, identity_start, identity_end))
                or not start <= current < end
                or not start <= binding_start <= binding_end <= end
                or not start <= identity_start <= identity_end <= end):
            return {"valid": False, "reason": "G4Q_CHALLENGE_OR_EVIDENCE_WINDOW_DIVERGENCE", "authorizing": False}
    except Exception:
        return {"valid": False, "reason": "G4Q_CHALLENGE_CONTEXT_TIME_INVALID", "authorizing": False}
    return {"valid": True, "reason": None, "challenge_sha256": issued_review.get("challenge_sha256"),
        "issuer_public_key_sha256": _sha(issuer_key_der), "authorizing": False}


def _load_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(value, dict):
        raise ValueError("JSON_OBJECT_REQUIRED")
    return value


def _load_module(name: str, path: Path):
    if not path.is_file():
        raise FileNotFoundError(f"NATIVE_SOURCE_MISSING:{path}")
    for root in (path.parent, G4Q_REFERENCE, G4Q_SOURCES, C675_ROOT / "src"):
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError("NATIVE_MODULE_SPEC_MISSING")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def inspect_g4p_evidence(*, g4p_dir: str | Path = G4P_PUBLIC,
                         fixed_bundle: str | Path = G4QM_ARCHIVE,
                         now: datetime | None = None) -> dict[str, Any]:
    """Consume existing public G4P evidence and native G4QM cross-file verifier."""
    g4p_dir, fixed_bundle = Path(g4p_dir), Path(fixed_bundle)
    base_names = (
        "OBSIDURE_G4P_FIXED_CHALLENGE.json",
        "OBSIDURE_G4P_FOUNDER_CHALLENGE_RESPONSE.json",
        "OBSIDURE_G4P_FOUNDER_POSSESSION_RECEIPT.json",
    )
    present = {name: (g4p_dir / name).is_file() for name in base_names}
    if not all(present.values()) or not fixed_bundle.is_file():
        missing = [name for name, exists in present.items() if not exists]
        if not fixed_bundle.is_file():
            missing.append("OBSIDIA_G4QM_FIXED_PUBLIC_EVIDENCE.zip")
        return {
            "status": "HOLD_G4P_EVIDENCE_INCOMPLETE",
            "historical_proof_present": bool(any(present.values())),
            "missing_evidence": missing,
            "cryptographic_validity": "NOT_VERIFIED",
            "fresh_possession": "NOT_DEMONSTRATED",
            "civil_identity": "UNVERIFIED",
            "identity_key_binding": "MISSING",
            "time_validity": "UNKNOWN",
            "revocation_state": "MISSING_CURRENT_SNAPSHOT",
            "authorizing": False,
        }
    g4qm = _load_module("p1_native_g4qm_readonly", G4QM_MODULE)
    expected_names = (
        "OBSIDURE_G4P_FIXED_CHALLENGE.json",
        "OBSIDURE_G4P_FOUNDER_CHALLENGE_RESPONSE.json",
        g4qm.NONCE + ".consumed",
        "G4Q_FOUNDER_TRUST_ANCHOR_PROPOSAL.json",
        "OBSIDURE_G4P_FOUNDER_POSSESSION_RECEIPT.json",
    )
    with zipfile.ZipFile(fixed_bundle, "r") as archive:
        member_by_basename = {Path(name).name: name for name in archive.namelist()}
        missing_members = [name for name in expected_names if name not in member_by_basename]
        if missing_members:
            return {
                "status": "HOLD_G4P_FIXED_BUNDLE_INCOMPLETE",
                "missing_evidence": missing_members,
                "cryptographic_validity": "NOT_VERIFIED",
                "fresh_possession": "NOT_DEMONSTRATED",
                "civil_identity": "UNVERIFIED",
                "identity_key_binding": "MISSING",
                "time_validity": "UNKNOWN",
                "revocation_state": "MISSING_CURRENT_SNAPSHOT",
                "authorizing": False,
            }
        challenge, response, marker, proposal, possession = (
            archive.read(member_by_basename[name]) for name in expected_names
        )
    result = g4qm.inspect_evidence(
        challenge_bytes=challenge, response_bytes=response,
        nonce_marker_bytes=marker, proposal_bytes=proposal,
        possession_bytes=possession,
    )
    current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    challenge_obj = json.loads(challenge.decode("utf-8-sig"))
    response_obj = json.loads(response.decode("utf-8-sig"))
    certificate_info: dict[str, Any] = {}
    try:
        from cryptography import x509
        der = base64.b64decode(response_obj["public_certificate_der_base64"], validate=True)
        cert = x509.load_der_x509_certificate(der)
        cert_valid_now = cert.not_valid_before_utc <= current < cert.not_valid_after_utc
        certificate_info = {
            "certificate_der_sha256": _sha(der),
            "certificate_time_valid_now": cert_valid_now,
            "spki_sha256": _sha(cert.public_key().public_bytes(
                __import__("cryptography.hazmat.primitives.serialization", fromlist=["Encoding"]).Encoding.DER,
                __import__("cryptography.hazmat.primitives.serialization", fromlist=["PublicFormat"]).PublicFormat.SubjectPublicKeyInfo,
            )),
        }
    except Exception as exc:
        cert_valid_now = False
        certificate_info = {"certificate_parse_error": type(exc).__name__}
    try:
        challenge_expiry = datetime.fromisoformat(challenge_obj["expires_utc"].replace("Z", "+00:00"))
        challenge_fresh_now = challenge_expiry.tzinfo is not None and current < challenge_expiry
    except (KeyError, TypeError, ValueError):
        challenge_fresh_now = False
    refs = {}
    for name in (*base_names, fixed_bundle.name):
        path = (g4p_dir / name) if name != fixed_bundle.name else fixed_bundle
        if path.is_file():
            refs[name] = {"path": str(path), "sha256": _sha(path.read_bytes())}
    return {
        "status": result.get("status", "HOLD"),
        "reason": result.get("reason"),
        "historical_proof_present": True,
        "cryptographic_validity": "VALID" if result.get("cryptographic_chain_verified") else "INVALID_OR_UNVERIFIED",
        "cryptographic_chain_verified": result.get("cryptographic_chain_verified") is True,
        "fresh_possession": "FRESH" if challenge_fresh_now and result.get("cryptographic_chain_verified") else "HISTORICAL_ONLY",
        "challenge_fresh_at_recorded_consumption": result.get("challenge_fresh_at_recorded_consumption") is True,
        "persistent_replay_protection": "VERIFIED" if result.get("persistent_replay_protection_verified") else "NOT_VERIFIED_FROM_EXPORTED_MARKER",
        "civil_identity": "UNVERIFIED",
        "identity_key_binding": "MISSING_INDEPENDENT_G4Q_BINDING",
        "certificate_time_valid_now": bool(cert_valid_now),
        "revocation_state": "MISSING_CURRENT_SIGNED_REVOCATION_SNAPSHOT",
        "trust_anchor_registered": result.get("trust_anchor_registered") is True,
        "founder_approval_synthesized": False,
        "decision_authority": "KX108_ONLY",
        "references": refs,
        "certificate": certificate_info,
        "native_g4qm_result": result,
        "authorizing": False,
    }


def prepare_fresh_g4p_challenge(*, output_path: str | Path,
                                ttl_seconds: int = 300,
                                g4p_dir: str | Path = G4P_PUBLIC,
                                now: datetime | None = None) -> dict[str, Any]:
    """Prepare a fresh, unsigned G4P possession challenge for the existing key.

    This candidate builder reuses the recovered public certificate and the
    fixed G4P challenge field contract. It never loads a private key, signs,
    certifies civil identity, or grants authority.
    """
    if not 30 <= int(ttl_seconds) <= 3600:
        raise ValueError("G4P_CHALLENGE_TTL_OUT_OF_RANGE")
    response = _load_json(Path(g4p_dir) / "OBSIDURE_G4P_FOUNDER_CHALLENGE_RESPONSE.json")
    cert_der = base64.b64decode(response.get("public_certificate_der_base64", ""), validate=True)
    cert_sha256 = _sha(cert_der)
    if cert_sha256 != response.get("founder_certificate_sha256"):
        raise ValueError("G4P_EXISTING_CERTIFICATE_FINGERPRINT_MISMATCH")
    from cryptography import x509
    certificate = x509.load_der_x509_certificate(cert_der)
    issued = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    if not certificate.not_valid_before_utc <= issued < certificate.not_valid_after_utc:
        raise ValueError("G4P_EXISTING_CERTIFICATE_NOT_CURRENTLY_VALID")
    machine_id = os.environ.get("COMPUTERNAME")
    if not machine_id:
        raise ValueError("G4P_VERIFIER_MACHINE_ID_UNAVAILABLE")
    challenge = {
        "schema": "OBSIDIA_G4P_INDEPENDENT_CHALLENGE_V1",
        "event": "FOUNDER_PROVE_KEY_POSSESSION",
        "verifier_machine_id": machine_id,
        "expected_founder_admin_id": response.get("founder_admin_id"),
        "expected_certificate_sha256": cert_sha256,
        "nonce": secrets.token_hex(32),
        "created_utc": issued.isoformat().replace("+00:00", "Z"),
        "expires_utc": (issued + timedelta(seconds=int(ttl_seconds))).isoformat().replace("+00:00", "Z"),
        "admin_scope": "OBSIDURE_MACHINE_ENROLLMENT_REVIEW_ONLY",
        "decision_authority": "KX108_ONLY",
        "founder_approved": False,
        "team_mode_activated": False,
        "release_authorized": False,
    }
    path = Path(output_path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(challenge, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    path.write_text(payload, encoding="utf-8")
    return {
        "status": "FRESH_G4P_CHALLENGE_PREPARED_UNSIGNED",
        "challenge_path": str(path),
        "challenge_sha256": _sha(payload.encode("utf-8")),
        "founder_id": challenge["expected_founder_admin_id"],
        "existing_certificate_sha256": cert_sha256,
        "verifier_machine_id": machine_id,
        "expires_utc": challenge["expires_utc"],
        "signature_created": False,
        "civil_identity_verified": False,
        "trust_registered": False,
        "authorizing": False,
        "decision_authority": "KX108_ONLY",
    }


def verify_fresh_g4p_response(*, challenge_path: str | Path,
                              response_path: str | Path,
                              replay_db: str | Path,
                              now: datetime | None = None) -> dict[str, Any]:
    """Verify a fresh response and consume its nonce through native G4Q SQLite.

    This proves only control of the pinned public key for this challenge. The
    replay store is local candidate evidence and is not rollback-resistant or
    an authority anchor.
    """
    challenge_file, response_file = Path(challenge_path), Path(response_path)
    challenge_bytes, response_bytes = challenge_file.read_bytes(), response_file.read_bytes()
    challenge, response = json.loads(challenge_bytes), json.loads(response_bytes)
    expected_challenge_keys = {
        "schema", "event", "verifier_machine_id", "expected_founder_admin_id",
        "expected_certificate_sha256", "nonce", "created_utc", "expires_utc",
        "admin_scope", "decision_authority", "founder_approved",
        "team_mode_activated", "release_authorized",
    }


def import_g4p_possession_receipt(*, receipt_path: str | Path,
                                  expected_sha256: str) -> dict[str, Any]:
    """Import the PC2 verifier receipt by content hash without replay consumption.

    The receipt has no PC2 signature or authenticated machine identity. This
    function verifies its exact bytes and strict non-authorizing result shape;
    it records a verifier-reported possession event and never upgrades the
    receipt to independently authenticated evidence.
    """
    path = Path(receipt_path).resolve(strict=True)
    raw = path.read_bytes()
    digest = _sha(raw)
    if not isinstance(expected_sha256, str) or digest != expected_sha256.lower():
        raise ValueError("G4P_RECEIPT_CONTENT_HASH_MISMATCH")
    receipt = json.loads(raw.decode("utf-8-sig"))
    fields = {
        "status", "fresh_possession", "challenge_sha256", "response_sha256",
        "certificate_sha256", "signer_machine_id", "signer_machine_identity_verified",
        "nonce_consumed_once", "replay_store", "rollback_resistance", "time_authority",
        "civil_identity_verified", "identity_key_binding", "issuer_trusted",
        "authorizing", "decision_authority",
    }
    if type(receipt) is not dict or set(receipt) != fields:
        raise ValueError("G4P_RECEIPT_SCHEMA_INVALID")
    if (receipt.get("status") != "FRESH_G4P_POSSESSION_CRYPTOGRAPHICALLY_VERIFIED_UNTRUSTED"
            or receipt.get("fresh_possession") is not True
            or receipt.get("certificate_sha256") != "3482ccfe2d182d89ce7266a25387d0511c6c8e22ff9623ef2c04ca1cfa65e7a2"
            or receipt.get("signer_machine_id") != "DESKTOP-Q5MD7J7"
            or receipt.get("signer_machine_identity_verified") is not False
            or receipt.get("nonce_consumed_once") is not True
            or receipt.get("replay_store") != "NATIVE_G4Q_SQLITE_CANDIDATE_LOCAL_ONLY"
            or receipt.get("rollback_resistance") is not False
            or receipt.get("time_authority") != "LOCAL_CLOCK_ONLY"
            or receipt.get("civil_identity_verified") is not False
            or receipt.get("identity_key_binding") is not False
            or receipt.get("issuer_trusted") is not False
            or receipt.get("authorizing") is not False
            or receipt.get("decision_authority") != "KX108_ONLY"):
        raise ValueError("G4P_RECEIPT_RESULT_CONTRACT_INVALID")
    for field in ("challenge_sha256", "response_sha256", "certificate_sha256"):
        value = receipt.get(field)
        if (not isinstance(value, str) or len(value) != 64
                or any(c not in "0123456789abcdef" for c in value.lower())):
            raise ValueError(f"G4P_RECEIPT_{field.upper()}_INVALID")
    return {
        "schema": "OBSIDIA_G4P_POSSESSION_RECEIPT_IMPORT_V1",
        "status": "IMPORTED_HASH_MATCHED_VERIFIER_REPORT_UNAUTHENTICATED",
        "source_path": str(path),
        "source_sha256": digest,
        "expected_sha256": expected_sha256.lower(),
        "integrity": "EXACT_BYTES_MATCHED_EXPECTED_HASH",
        "reported_result": {
            "fresh_possession": True,
            "challenge_sha256": receipt["challenge_sha256"],
            "response_sha256": receipt["response_sha256"],
            "certificate_sha256": receipt["certificate_sha256"],
            "signer_machine_id": receipt["signer_machine_id"],
            "nonce_consumed_once": True,
            "replay_store": "NATIVE_G4Q_SQLITE_CANDIDATE_LOCAL_ONLY",
        },
        "cryptographic_result_independently_reverified": False,
        "machine_identity_authenticated": False,
        "time_authority": "LOCAL_CLOCK_ONLY",
        "rollback_resistance": False,
        "civil_identity_verified": False,
        "identity_key_binding_verified": False,
        "issuer_trusted": False,
        "nonce_reconsumed": False,
        "authorizing": False,
        "decision_authority": "KX108_ONLY",
    }
    if type(challenge) is not dict or set(challenge) != expected_challenge_keys:
        raise ValueError("G4P_CHALLENGE_FIELDS_INVALID")
    if (challenge["schema"] != "OBSIDIA_G4P_INDEPENDENT_CHALLENGE_V1"
            or challenge["event"] != "FOUNDER_PROVE_KEY_POSSESSION"
            or challenge["admin_scope"] != "OBSIDURE_MACHINE_ENROLLMENT_REVIEW_ONLY"
            or challenge["expected_founder_admin_id"] != "FOUNDER-ETIENNE"
            or not isinstance(challenge["verifier_machine_id"], str) or not challenge["verifier_machine_id"]
            or not isinstance(challenge["expected_certificate_sha256"], str)
            or len(challenge["expected_certificate_sha256"]) != 64
            or not isinstance(challenge["nonce"], str) or len(challenge["nonce"]) != 64
            or any(ch not in "0123456789abcdef" for ch in challenge["nonce"])
            or challenge["decision_authority"] != "KX108_ONLY"
            or challenge["founder_approved"] is not False
            or challenge["team_mode_activated"] is not False
            or challenge["release_authorized"] is not False):
        raise ValueError("G4P_CHALLENGE_CONTRACT_INVALID")
    expected_response_keys = {
        "schema", "founder_admin_id", "signer_machine_id", "verifier_machine_id",
        "challenge_sha256", "challenge_nonce", "founder_certificate_sha256",
        "signature_algorithm", "signature_base64", "public_certificate_der_base64",
        "founder_approved", "team_mode_activated", "decision_authority", "release_authorized",
    }
    if type(response) is not dict or set(response) != expected_response_keys:
        raise ValueError("G4P_RESPONSE_FIELDS_INVALID")
    if (response["schema"] != "OBSIDIA_G4P_FOUNDER_CHALLENGE_RESPONSE_V1"
            or response["founder_admin_id"] != challenge["expected_founder_admin_id"]
            or response["verifier_machine_id"] != challenge["verifier_machine_id"]
            or response["challenge_sha256"] != _sha(challenge_bytes)
            or response["challenge_nonce"] != challenge["nonce"]
            or response["founder_certificate_sha256"] != challenge["expected_certificate_sha256"]
            or response["signature_algorithm"] != "RSASSA-PKCS1-v1_5-SHA256"
            or response["decision_authority"] != "KX108_ONLY"
            or response["founder_approved"] is not False
            or response["team_mode_activated"] is not False
            or response["release_authorized"] is not False):
        raise ValueError("G4P_RESPONSE_BINDING_INVALID")
    current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    created = datetime.fromisoformat(str(challenge["created_utc"]).replace("Z", "+00:00"))
    expires = datetime.fromisoformat(str(challenge["expires_utc"]).replace("Z", "+00:00"))
    if (not created.tzinfo or not expires.tzinfo or not created <= current < expires
            or expires <= created or expires - created > timedelta(hours=1)):
        raise ValueError("G4P_CHALLENGE_EXPIRED_OR_INVALID")
    if response["signer_machine_id"] == challenge["verifier_machine_id"]:
        raise ValueError("G4P_SIGNER_AND_VERIFIER_MUST_BE_DISTINCT_MACHINES")
    from cryptography import x509
    from cryptography.hazmat.primitives.asymmetric import padding, rsa
    from cryptography.hazmat.primitives import hashes
    cert_der = base64.b64decode(response["public_certificate_der_base64"], validate=True)
    if _sha(cert_der) != challenge["expected_certificate_sha256"]:
        raise ValueError("G4P_CERTIFICATE_FINGERPRINT_MISMATCH")
    cert = x509.load_der_x509_certificate(cert_der)
    if not (cert.not_valid_before_utc <= created < cert.not_valid_after_utc
            and cert.not_valid_before_utc <= current < cert.not_valid_after_utc
            and expires <= cert.not_valid_after_utc):
        raise ValueError("G4P_CERTIFICATE_EXPIRED_OR_NOT_YET_VALID")
    signature = base64.b64decode(response["signature_base64"], validate=True)
    public_key = cert.public_key()
    if not isinstance(public_key, rsa.RSAPublicKey) or public_key.key_size < 3072:
        raise ValueError("G4P_PUBLIC_KEY_CONTRACT_INVALID")
    public_key.verify(signature, challenge_bytes, padding.PKCS1v15(), hashes.SHA256())
    replay_source = C655_ROOT / "reference" / "C585000" / "g4q_reference" / "g4q_q_candidate.py"
    replay_module = _load_module("p1_native_g4q_replay_store", replay_source)
    replay_store = replay_module.SQLiteChallengeReplayStore(replay_db)
    try:
        replay_store.consume(challenge["nonce"], challenge["expected_certificate_sha256"], current.isoformat())
    except Exception as exc:
        if type(exc).__name__ == "IntegrityError":
            return {"status": "HOLD_G4P_CHALLENGE_REPLAYED", "fresh_possession": False,
                    "reason": "CHALLENGE_NONCE_REPLAYED", "authorizing": False,
                    "decision_authority": "KX108_ONLY"}
        return {"status": "HOLD_G4P_REPLAY_STORE_UNAVAILABLE", "fresh_possession": False,
                "reason": "NATIVE_G4Q_REPLAY_STORE_UNAVAILABLE", "authorizing": False,
                "decision_authority": "KX108_ONLY"}
    return {
        "status": "FRESH_G4P_POSSESSION_CRYPTOGRAPHICALLY_VERIFIED_UNTRUSTED",
        "fresh_possession": True,
        "challenge_sha256": _sha(challenge_bytes),
        "response_sha256": _sha(response_bytes),
        "certificate_sha256": challenge["expected_certificate_sha256"],
        "signer_machine_id": response["signer_machine_id"],
        "signer_machine_identity_verified": False,
        "nonce_consumed_once": True,
        "replay_store": "NATIVE_G4Q_SQLITE_CANDIDATE_LOCAL_ONLY",
        "rollback_resistance": False,
        "time_authority": "LOCAL_CLOCK_ONLY",
        "civil_identity_verified": False,
        "identity_key_binding": False,
        "issuer_trusted": False,
        "authorizing": False,
        "decision_authority": "KX108_ONLY",
    }


def inspect_g4q_proofs(*, binding_path: str | Path | None,
                       revocation_path: str | Path | None,
                       issuer_public_key_path: str | Path | None,
                       expected_nonce: str | None,
                       now: datetime | None = None) -> dict[str, Any]:
    """Use native evidence ingestion and G4Q-Q verification on supplied files."""
    if not binding_path or not revocation_path or not issuer_public_key_path or not expected_nonce:
        return {
            "status": "HOLD_MISSING_EVIDENCE_OR_VERIFIER_INPUT",
            "founder_key_binding": "MISSING" if not binding_path else "PROVIDED_NOT_CHECKED",
            "revocation_snapshot": "MISSING" if not revocation_path else "PROVIDED_NOT_CHECKED",
            "issuer_public_key": "MISSING" if not issuer_public_key_path else "PROVIDED_NOT_CHECKED",
            "expected_nonce": "MISSING" if not expected_nonce else "PROVIDED_NOT_CHECKED",
            "cryptographic_validity": "NOT_VERIFIED",
            "issuer_policy_recognized": False,
            "identity_key_bound": False,
            "revocation_current": False,
            "authorizing": False,
        }
    ingestion = _load_module("p1_native_evidence_ingestion", C675_ROOT / "src" / "evidence_ingestion.py")
    binding_receipt = ingestion.detect_file(binding_path, now=now)
    revocation_receipt = ingestion.detect_file(revocation_path, now=now)
    check = ingestion.verify_g4q_bundle(
        binding_receipt, revocation_receipt, issuer_public_key_path,
        expected_nonce=expected_nonce, issuer_source="EXPLICIT_KEY_INPUT_UNTRUSTED",
        now=now,
    )
    return {
        "status": check.get("status", "HOLD"),
        "reason": check.get("reason"),
        "binding_evidence": {key: binding_receipt.get(key) for key in
                             ("status", "reason", "source_basename", "source_sha256", "detected_type", "time_valid")},
        "revocation_evidence": {key: revocation_receipt.get(key) for key in
                                ("status", "reason", "source_basename", "source_sha256", "detected_type", "time_valid")},
        "cryptographic_validity": check.get("cryptographic_signature_valid") is True,
        "native_g4q_candidate_check": check.get("native_g4q_candidate_check"),
        "issuer_policy_recognized": check.get("issuer_trusted") is True,
        "identity_key_bound": check.get("identity_key_bound") is True,
        "revocation_current": check.get("revocation_verified") is True,
        "trust_anchor_registered": check.get("trust_anchor_registered") is True,
        "authorizing": False,
    }


def _g4q_public_key_from_chain(chain_der_base64: list[str], *, now: datetime) -> tuple[bytes | None, str | None]:
    """Verify a supplied public X.509 chain and return the leaf issuer key."""
    if not isinstance(chain_der_base64, list) or not chain_der_base64:
        return None, "ISSUER_CERTIFICATE_CHAIN_MISSING"
    try:
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding, rsa, ec, ed25519, ed448
        certs = [x509.load_der_x509_certificate(base64.b64decode(v, validate=True))
                 for v in chain_der_base64]
        for cert in certs:
            if not cert.not_valid_before_utc <= now < cert.not_valid_after_utc:
                return None, "ISSUER_CERTIFICATE_CHAIN_STALE"
        for child, parent in zip(certs, certs[1:]):
            if child.issuer != parent.subject:
                return None, "ISSUER_CERTIFICATE_CHAIN_NAME_MISMATCH"
            key = parent.public_key()
            if isinstance(key, rsa.RSAPublicKey):
                key.verify(child.signature, child.tbs_certificate_bytes,
                           padding.PKCS1v15(), child.signature_hash_algorithm)
            elif isinstance(key, ec.EllipticCurvePublicKey):
                key.verify(child.signature, child.tbs_certificate_bytes,
                           ec.ECDSA(child.signature_hash_algorithm))
            elif isinstance(key, (ed25519.Ed25519PublicKey, ed448.Ed448PublicKey)):
                key.verify(child.signature, child.tbs_certificate_bytes)
            else:
                return None, "ISSUER_CERTIFICATE_CHAIN_KEY_UNSUPPORTED"
        root = certs[-1]
        if root.issuer == root.subject:
            root_key = root.public_key()
            if isinstance(root_key, rsa.RSAPublicKey):
                root_key.verify(root.signature, root.tbs_certificate_bytes,
                                padding.PKCS1v15(), root.signature_hash_algorithm)
            elif isinstance(root_key, ec.EllipticCurvePublicKey):
                root_key.verify(root.signature, root.tbs_certificate_bytes,
                                ec.ECDSA(root.signature_hash_algorithm))
            elif isinstance(root_key, (ed25519.Ed25519PublicKey, ed448.Ed448PublicKey)):
                root_key.verify(root.signature, root.tbs_certificate_bytes)
        leaf_key = certs[0].public_key()
        if isinstance(leaf_key, ed25519.Ed25519PublicKey):
            key_der = leaf_key.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        elif isinstance(leaf_key, rsa.RSAPublicKey):
            key_der = leaf_key.public_bytes(serialization.Encoding.DER,
                serialization.PublicFormat.SubjectPublicKeyInfo)
        else:
            return None, "G4Q_ISSUER_SIGNATURE_KEY_UNSUPPORTED_BY_NATIVE_CONTRACT"
        return key_der, None
    except Exception as exc:
        return None, f"ISSUER_CERTIFICATE_CHAIN_INVALID:{type(exc).__name__}"


def _g4q_policy_issuer(policy: dict[str, Any] | None, *, issuer_id: str,
                       issuer_key_der: bytes, trusted_constituent_root_sha256: str | None,
                       now: datetime) -> tuple[bool, str, dict[str, Any] | None]:
    """Recognize an issuer only through a pinned, signed constituent policy."""
    if not isinstance(policy, dict):
        return False, "G4Q_POLICY_MISSING", None
    # A CLI argument is not a root-of-trust configuration. Until a recognized
    # native policy pins this value, cryptographic verification can only yield
    # an untrusted result, regardless of a caller-supplied digest.
    pinned_root = PINNED_G4Q_CONSTITUENT_ROOT_SHA256
    if not pinned_root:
        return False, "G4Q_PINNED_CONSTITUENT_ROOT_NOT_CONFIGURED", None
    try:
        verification = _verify_constituent_policy_signature(policy,
            pinned_root_sha256=pinned_root, require_pin=True, now=now)
        if verification.get("cryptographic_signature_valid") is not True:
            return False, str(verification.get("reason") or "CONSTITUENT_POLICY_AUTHENTICATION_INVALID"), None
        body = {k: v for k, v in policy.items() if k != "policy_authentication"}
        issuer_key_hash = _sha(issuer_key_der)
        row = next((item for item in policy.get("issuers", []) if isinstance(item, dict)
                    and item.get("issuer_id") == issuer_id), None)
        if (policy.get("schema") != "OBSIDIA_G4Q_BOOTSTRAP_POLICY_V1"
                or policy.get("status") != "CONSTITUENTLY_RECOGNIZED"
                or policy.get("sovereign_activation") is not False
                or not isinstance(row, dict) or row.get("status") != "RECOGNIZED"
                or issuer_key_hash not in {row.get("public_key_der_sha256"), row.get("certificate_public_key_sha256")}
                or not isinstance(row.get("jurisdictions"), list) or not row["jurisdictions"]
                or not all(isinstance(v, str) and v.strip() for v in row["jurisdictions"])
                or not {"HUMAN_IDENTITY_TO_KEY", "REVOCATION"}.issubset(set(row.get("scopes", [])))):
            return False, "ISSUER_NOT_RECOGNIZED_FOR_REQUIRED_G4Q_SCOPES", None
        return True, "ISSUER_RECOGNIZED_BY_PINNED_CONSTITUENT_POLICY", row
    except Exception as exc:
        return False, f"CONSTITUENT_POLICY_AUTHENTICATION_INVALID:{type(exc).__name__}", None


def validate_g4q_trust_policy_configuration(configuration: dict[str, Any] | None) -> dict[str, Any]:
    """Validate a non-operative, multi-issuer G4Q policy configuration scaffold.

    This accepts only a candidate description. It cannot set the native root
    pin, recognize an issuer, or admit evidence. Recognition remains bound to
    ``PINNED_G4Q_CONSTITUENT_ROOT_SHA256`` and a signed native policy.
    """
    if not isinstance(configuration, dict) or configuration.get("schema") != (
            "OBSIDIA_G4Q_TRUST_POLICY_CONFIGURATION_CANDIDATE_V1"):
        return {"status": "HOLD", "reason": "G4Q_CONFIGURATION_SCHEMA_INVALID",
                "root_recognized": False, "issuer_recognized": False, "authorizing": False}
    if (configuration.get("status") != "CANDIDATE_NOT_RECOGNIZED"
            or configuration.get("admission_mode") != "HOLD"
            or configuration.get("native_root_pin_configured") is not False
            or configuration.get("root_certificate_sha256") is not None
            or configuration.get("accept_cli_root") is not False):
        return {"status": "HOLD", "reason": "G4Q_CONFIGURATION_MUST_REMAIN_UNCONFIGURED",
                "root_recognized": False, "issuer_recognized": False, "authorizing": False}
    issuers = configuration.get("issuers")
    if not isinstance(issuers, list):
        return {"status": "HOLD", "reason": "G4Q_ISSUER_CANDIDATES_INVALID",
                "root_recognized": False, "issuer_recognized": False, "authorizing": False}
    seen: set[str] = set()
    for row in issuers:
        if (not isinstance(row, dict) or set(row) != {"issuer_id", "jurisdictions", "scopes",
                "certificate_chain_sha256", "revocation_source_ref", "status"}
                or not isinstance(row.get("issuer_id"), str) or not row["issuer_id"].strip()
                or row.get("issuer_id") in seen or not isinstance(row.get("jurisdictions"), list)
                or not row["jurisdictions"] or not all(isinstance(v, str) and v for v in row["jurisdictions"])
                or not isinstance(row.get("scopes"), list) or not row["scopes"]
                or not all(isinstance(v, str) and v for v in row["scopes"])
                or not isinstance(row.get("certificate_chain_sha256"), str)
                or len(row["certificate_chain_sha256"]) != 64
                or not isinstance(row.get("revocation_source_ref"), str)
                or not row["revocation_source_ref"]
                or row.get("status") != "CANDIDATE_NOT_RECOGNIZED"):
            return {"status": "HOLD", "reason": "G4Q_ISSUER_CANDIDATE_INVALID",
                    "root_recognized": False, "issuer_recognized": False, "authorizing": False}
        seen.add(row["issuer_id"])
    return {"status": "VALID_CANDIDATE_CONFIGURATION" if issuers else "VALID_EMPTY_CANDIDATE_CONFIGURATION",
        "reason": "ROOT_AND_ISSUERS_NOT_RECOGNIZED", "root_recognized": False,
        "issuer_recognized": False, "issuer_count": len(issuers), "authorizing": False,
        "supported_issuer_dimensions": ["jurisdiction", "scopes", "certificate_chain",
            "revocation_source", "validity_window"]}


def verify_pinned_constituent_policy(policy: dict[str, Any] | None, *,
                                     now: datetime | None = None) -> dict[str, Any]:
    """Verify a policy envelope against the native pinned G4Q root.

    The pin is read only from native configuration. No caller/CLI root is
    accepted. This helper verifies authenticity only; it does not recognize
    the policy's content or activate the root. An absent pin is a stable HOLD.
    """
    pinned_root = PINNED_G4Q_CONSTITUENT_ROOT_SHA256
    if not isinstance(pinned_root, str) or len(pinned_root) != 64:
        return {"status": "HOLD", "reason": "G4Q_PINNED_CONSTITUENT_ROOT_NOT_CONFIGURED",
                "cryptographic_signature_valid": False, "root_recognized": False,
                "authorizing": False, "sovereign_activation": False}
    verification = _verify_constituent_policy_signature(policy,
        pinned_root_sha256=pinned_root, require_pin=True, now=now)
    if verification.get("cryptographic_signature_valid") is True:
        verification["status"] = "CRYPTOGRAPHICALLY_VERIFIED_PINNED_POLICY_CANDIDATE"
    return verification


def verify_constituent_policy_for_consumption(*, policy: dict[str, Any] | None,
        predecessor_envelopes: list[dict[str, Any]] | None = None,
        now: datetime | None = None) -> dict[str, Any]:
    """Verify pinned authenticity and require lineage for non-bootstrap policy content.

    The initial empty bootstrap policy is the only version-1 policy that can be
    consumed without a predecessor set. Policies carrying issuers, registrars,
    or any later version require their signed predecessor envelopes.
    """
    body = _policy_value(policy)
    crypto = verify_pinned_constituent_policy(body, now=now)
    if crypto.get("cryptographic_signature_valid") is not True or body is None:
        return {**crypto, "policy_consumption_valid": False,
                "policy_consumption_reason": crypto.get("reason", "POLICY_AUTHENTICITY_REQUIRED"),
                "succession_review": None, "authorizing": False}
    version = _policy_version_number(body.get("policy_version"))
    needs_lineage = bool(version != 1 or body.get("issuers") or body.get("registrars")
                         or body.get("policy_succession"))
    if not needs_lineage:
        return {**crypto, "policy_consumption_valid": True,
                "policy_consumption_reason": "INITIAL_EMPTY_BOOTSTRAP_POLICY",
                "succession_review": None, "authorizing": False}
    if type(predecessor_envelopes) is not list or not predecessor_envelopes:
        return {**crypto, "policy_consumption_valid": False,
                "policy_consumption_reason": "POLICY_SUCCESSION_PREDECESSOR_HISTORY_REQUIRED",
                "succession_review": {"status": "HOLD",
                    "reason": "POLICY_SUCCESSION_PREDECESSOR_HISTORY_REQUIRED",
                    "authorizing": False}, "authorizing": False}
    lineage = verify_constituent_policy_successor(
        predecessor_envelopes=predecessor_envelopes, successor_policy=body,
        now=now, require_successor_signature=True)
    valid = lineage.get("status") == "POLICY_SUCCESSION_LINKS_VERIFIED_CANDIDATE"
    return {**crypto, "policy_consumption_valid": valid,
        "policy_consumption_reason": None if valid else lineage.get("reason"),
        "succession_review": lineage, "authorizing": False}


def _policy_value(envelope: dict[str, Any] | None) -> dict[str, Any] | None:
    """Return the signed policy body from either native envelope shape."""
    if not isinstance(envelope, dict):
        return None
    value = envelope.get("policy", envelope)
    return value if isinstance(value, dict) else None


def _policy_version_number(value: Any) -> int | None:
    """Accept canonical positive decimal versions only (no lexical ambiguity)."""
    if not isinstance(value, str) or not value.isascii() or not value.isdecimal():
        return None
    number = int(value)
    return number if number > 0 and str(number) == value else None


def verify_constituent_policy_successor(*, predecessor_envelopes: list[dict[str, Any]],
        successor_policy: dict[str, Any], now: datetime | None = None,
        require_successor_signature: bool = True) -> dict[str, Any]:
    """Verify policy lineage and explicit resolution of historic same-version forks.

    This proves signed content linkage and monotonic numbering only. It never
    claims independent anti-rollback, which requires the D8 protections.
    """
    hold = {"status": "HOLD", "reason": None, "authorizing": False,
            "policy_recognized": False, "anti_rollback_proven": False}
    if type(predecessor_envelopes) is not list or not predecessor_envelopes:
        return {**hold, "reason": "POLICY_SUCCESSION_PREDECESSORS_REQUIRED"}
    if type(successor_policy) is not dict:
        return {**hold, "reason": "POLICY_SUCCESSION_SUCCESSOR_REQUIRED"}
    successor = _policy_value(successor_policy)
    if successor is None:
        return {**hold, "reason": "POLICY_SUCCESSION_SUCCESSOR_BODY_INVALID"}
    policy_id = successor.get("policy_id")
    target_version = _policy_version_number(successor.get("policy_version"))
    if not isinstance(policy_id, str) or not policy_id or target_version is None:
        return {**hold, "reason": "POLICY_SUCCESSION_ID_OR_VERSION_INVALID"}
    verified = []
    for envelope in predecessor_envelopes:
        prior = _policy_value(envelope)
        review = verify_pinned_constituent_policy(prior, now=now)
        if review.get("cryptographic_signature_valid") is not True:
            return {**hold, "reason": "POLICY_SUCCESSION_PREDECESSOR_SIGNATURE_INVALID",
                    "predecessor_review": review}
        version = _policy_version_number(prior.get("policy_version")) if prior else None
        if prior is None or prior.get("policy_id") != policy_id or version is None:
            return {**hold, "reason": "POLICY_SUCCESSION_PREDECESSOR_ID_OR_VERSION_INVALID"}
        if version == target_version:
            prior_hash = review.get("policy_sha256")
            successor_body_hash = _sha(_canonical({k: v for k, v in successor.items()
                if k != "policy_authentication"}))
            reason = ("POLICY_VERSION_EQUIVOCATION" if prior_hash != successor_body_hash
                      else "POLICY_SUCCESSOR_VERSION_NOT_STRICTLY_GREATER")
            return {**hold, "reason": reason,
                    "conflicting_policy_body_sha256": [prior_hash, successor_body_hash]}
        if version > target_version:
            return {**hold, "reason": "POLICY_SUCCESSOR_VERSION_NOT_STRICTLY_GREATER"}
        verified.append((prior, review, version))
    if len({prior.get("policy_id") for prior, _, _ in verified}) != 1:
        return {**hold, "reason": "POLICY_SUCCESSION_ID_MISMATCH"}
    decisions = successor.get("decision_principles")
    if type(decisions) is not dict or any(
            successor.get("founder_decision_ids") != [f"D{i}" for i in range(1, 9)]
            or decisions.get(f"D{i}") != prior.get("decision_principles", {}).get(f"D{i}")
            for prior, _, _ in verified for i in range(1, 9)):
        return {**hold, "reason": "POLICY_SUCCESSION_D1_D8_CONTINUITY_FAILURE"}
    records = []
    for prior, review, version in verified:
        auth = prior.get("policy_authentication", {})
        records.append({"policy_id": policy_id, "policy_version": str(version),
            "policy_body_sha256": review.get("policy_sha256"),
            "authentication_payload_sha256": review.get("authentication_payload_sha256"),
            "signature_sha256": _sha(base64.b64decode(auth.get("signature_base64", ""), validate=True)),
            "root_certificate_der_sha256": auth.get("root_certificate_der_sha256")})
    records.sort(key=lambda row: (int(row["policy_version"]), row["policy_body_sha256"]))
    grouped: dict[str, set[str]] = {}
    for row in records:
        grouped.setdefault(row["policy_version"], set()).add(row["policy_body_sha256"])
    collisions = {version: sorted(hashes) for version, hashes in grouped.items() if len(hashes) > 1}
    succession = successor.get("policy_succession")
    if (not isinstance(succession, dict)
            or succession.get("schema") != "OBSIDIA_G4Q_POLICY_SUCCESSION_V1"
            or succession.get("predecessors") != records
            or succession.get("resolved_same_version_conflicts") != collisions):
        return {**hold, "reason": "POLICY_SUCCESSION_LINK_OR_EQUIVOCATION_RESOLUTION_INVALID",
                "predecessor_records": records, "same_version_conflicts": collisions}
    from proofs.audit_merkle_readonly_4a1 import build_merkle_root
    recomputed_merkle_root = build_merkle_root(sorted(row["policy_body_sha256"] for row in records))
    if (succession.get("predecessor_merkle_root_sha256") != recomputed_merkle_root
            or succession.get("expected_predecessor_merkle_root_sha256") != recomputed_merkle_root):
        return {**hold, "reason": "POLICY_SUCCESSION_PREDECESSOR_MERKLE_BINDING_INVALID",
                "predecessor_records": records, "same_version_conflicts": collisions}
    if require_successor_signature:
        successor_review = verify_pinned_constituent_policy(successor, now=now)
        if successor_review.get("cryptographic_signature_valid") is not True:
            return {**hold, "reason": "POLICY_SUCCESSOR_SIGNATURE_NOT_VERIFIED",
                    "successor_review": successor_review, "predecessor_records": records,
                    "same_version_conflicts": collisions}
    else:
        successor_review = {"status": "UNSIGNED_SUCCESSOR_BODY_CANDIDATE"}
    return {"status": "POLICY_SUCCESSION_LINKS_VERIFIED_CANDIDATE",
        "reason": None, "policy_id": policy_id,
        "successor_version": successor.get("policy_version"),
        "predecessor_records": records, "same_version_conflicts": collisions,
        "d1_d8_preserved": True,
        "cryptographic_predecessors_verified": True,
        "successor_signature_verified": require_successor_signature,
        "predecessor_merkle_root_sha256": succession.get("predecessor_merkle_root_sha256"),
        "anti_rollback_proven": False, "authorizing": False,
        "policy_recognized": False, "successor_review": successor_review}


def prepare_constituent_policy_successor_body(*, predecessor_envelopes: list[dict[str, Any]],
        successor_source: dict[str, Any], successor_version: str,
        now: datetime | None = None) -> dict[str, Any]:
    """Prepare an unsigned successor body after verifying all signed predecessors."""
    from proofs.audit_merkle_readonly_4a1 import build_merkle_root
    source = _policy_value(successor_source)
    version = _policy_version_number(successor_version)
    if source is None or version is None:
        raise ValueError("POLICY_SUCCESSION_SOURCE_OR_VERSION_INVALID")
    # First verify every predecessor and establish a strictly higher version.
    policy_id = source.get("policy_id")
    records = []
    for envelope in predecessor_envelopes:
        prior = _policy_value(envelope)
        review = verify_pinned_constituent_policy(prior, now=now)
        prior_version = _policy_version_number(prior.get("policy_version")) if prior else None
        if (review.get("cryptographic_signature_valid") is not True or prior is None
                or prior.get("policy_id") != policy_id or prior_version is None
                or prior_version >= version):
            raise ValueError("POLICY_SUCCESSION_PREDECESSOR_NOT_AUTHENTICATED_OR_NOT_OLDER")
        auth = prior.get("policy_authentication", {})
        records.append({"policy_id": policy_id, "policy_version": str(prior_version),
            "policy_body_sha256": review.get("policy_sha256"),
            "authentication_payload_sha256": review.get("authentication_payload_sha256"),
            "signature_sha256": _sha(base64.b64decode(auth.get("signature_base64", ""), validate=True)),
            "root_certificate_der_sha256": auth.get("root_certificate_der_sha256")})
    records.sort(key=lambda row: (int(row["policy_version"]), row["policy_body_sha256"]))
    versions: dict[str, set[str]] = {}
    for row in records:
        versions.setdefault(row["policy_version"], set()).add(row["policy_body_sha256"])
    conflicts = {key: sorted(value) for key, value in versions.items() if len(value) > 1}
    source_decisions = source.get("decision_principles", {})
    for envelope in predecessor_envelopes:
        prior = _policy_value(envelope)
        if (source.get("founder_decision_ids") != [f"D{i}" for i in range(1, 9)]
                or any(source_decisions.get(f"D{i}") != prior.get("decision_principles", {}).get(f"D{i}")
                       for i in range(1, 9))):
            raise ValueError("POLICY_SUCCESSION_D1_D8_CONTINUITY_FAILURE")
    body = {key: value for key, value in source.items() if key != "policy_authentication"}
    body["policy_version"] = str(version)
    leaves = [row["policy_body_sha256"] for row in records]
    merkle_root = build_merkle_root(sorted(leaves))
    body["policy_succession"] = {"schema": "OBSIDIA_G4Q_POLICY_SUCCESSION_V1",
        "predecessors": records, "resolved_same_version_conflicts": conflicts,
        "predecessor_merkle_root_sha256": merkle_root,
        "expected_predecessor_merkle_root_sha256": merkle_root,
        "merkle_scope": "LOCAL_SIGNED_PREDECESSOR_SET_INTEGRITY_ONLY",
        "independent_witness": False, "protected_monotonic_counter": False,
        "independent_replication": False, "anti_rollback_proven": False}
    review = verify_constituent_policy_successor(predecessor_envelopes=predecessor_envelopes,
        successor_policy=body, now=now, require_successor_signature=False)
    if review.get("status") != "POLICY_SUCCESSION_LINKS_VERIFIED_CANDIDATE":
        raise ValueError(review.get("reason", "POLICY_SUCCESSION_CANDIDATE_INVALID"))
    return {"schema": "OBSIDIA_G4Q_POLICY_SUCCESSOR_BODY_CANDIDATE_V1",
        "status": "SUCCESSOR_BODY_PREPARED_UNSIGNED_NON_AUTHORITATIVE",
        "policy_body": body, "policy_body_sha256": _sha(_canonical(body)),
        "continuity_review": review, "signature_created": False,
        "anti_rollback_proven": False, "authorizing": False}


def verify_g4q_evidence_candidate(evidence: dict[str, Any], *, expected_nonce: str,
                                  policy: dict[str, Any] | None = None,
                                  policy_predecessor_envelopes: list[dict[str, Any]] | None = None,
                                  trusted_constituent_root_sha256: str | None = None,
                                  now: datetime | None = None,
                                  replay_store: Any | None = None,
                                  challenge: dict[str, Any] | None = None,
                                  challenge_store: G4QCandidateNonceStore | None = None) -> dict[str, Any]:
    """Verify G4Q proof bytes while keeping trust recognition and admission distinct.

    All outputs are candidate/non-authorizing. A signed policy is recognized
    only when its constituent root fingerprint is supplied from pinned
    configuration. No issuer key passed by a CLI argument becomes trusted.
    """
    current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    required = {"schema", "founder_key_binding", "civil_identity_attestation",
        "revocation_snapshot", "issuer_certificate_chain_der_base64", "genesis_transition_ref",
        "g4p_evidence_ref", "g4q_challenge", "provenance"}
    missing = sorted(required - set(evidence)) if isinstance(evidence, dict) else sorted(required)
    if missing or evidence.get("schema") != "OBSIDIA_G4Q_EVIDENCE_PACKAGE_V1":
        return {"status": "HOLD_G4Q_EVIDENCE_PACKAGE_INVALID", "missing": missing,
            "cryptographic_validity": False, "issuer_policy_recognized": False,
            "evidence_admitted": False, "authorizing": False}
    binding_data = evidence.get("founder_key_binding")
    revocation_data = evidence.get("revocation_snapshot")
    identity = evidence.get("civil_identity_attestation")
    if not isinstance(binding_data, dict) or not isinstance(revocation_data, dict) or not isinstance(identity, dict):
        return {"status": "HOLD_G4Q_PROOF_OBJECT_INVALID", "cryptographic_validity": False,
            "issuer_policy_recognized": False, "evidence_admitted": False, "authorizing": False}
    issuer_id = binding_data.get("issuer_id")
    issuer_key_der, chain_error = _g4q_public_key_from_chain(
        evidence.get("issuer_certificate_chain_der_base64"), now=current)
    if chain_error or issuer_key_der is None:
        return {"status": "HOLD_G4Q_ISSUER_CHAIN_INVALID", "reason": chain_error,
            "cryptographic_validity": False, "issuer_policy_recognized": False,
            "evidence_admitted": False, "authorizing": False}
    if revocation_data.get("issuer_id") != issuer_id:
        return {"status": "HOLD_G4Q_ISSUER_MISMATCH", "cryptographic_validity": False,
            "issuer_policy_recognized": False, "evidence_admitted": False, "authorizing": False}
    try:
        native_path = C655_ROOT / "reference" / "C585000" / "g4q_reference" / "g4q_q_candidate.py"
        native = _load_module("p1_s4_native_g4q_q_candidate", native_path)
        trusted = native.TrustedIssuer(str(issuer_id), issuer_key_der,
            ("HUMAN_IDENTITY_TO_KEY", "REVOCATION"))
        binding = native.FounderKeyBinding(**binding_data)
        revocation = native.RevocationSnapshot(**{**revocation_data,
            "revoked_certificate_sha256": tuple(revocation_data.get("revoked_certificate_sha256", []))})
        revocation_check = native.verify_revocation_snapshot(revocation, {str(issuer_id): trusted}, current)
        binding_check = native.verify_founder_key_binding(binding, issuers={str(issuer_id): trusted},
            revocations=revocation, expected_certificate_sha256=str(binding_data.get("public_certificate_sha256")),
            expected_nonce=expected_nonce, now=current, replay_store=None)
        certificate_der_sha256 = binding_data.get("public_certificate_sha256")
        identity_required = {"schema", "founder_id", "public_certificate_sha256",
            "external_identity_verification_reference", "issuer_id", "issuer_scope", "audience",
            "nonce", "issued_utc", "expires_utc", "signature_base64", "status"}
        identity_shape = set(identity) == identity_required
        identity_payload = {k: v for k, v in identity.items() if k not in {"signature_base64", "status"}}
        identity_time_ok = False
        try:
            id_start = datetime.fromisoformat(str(identity["issued_utc"]).replace("Z", "+00:00"))
            id_end = datetime.fromisoformat(str(identity["expires_utc"]).replace("Z", "+00:00"))
            identity_time_ok = bool(id_start.tzinfo and id_end.tzinfo and id_start <= current < id_end)
        except Exception:
            pass
        identity_sig_ok = bool(identity_shape and identity.get("status") == "SIGNED"
            and native._signature_ok(issuer_key_der, native.canonical(identity_payload), identity.get("signature_base64", "")))
        identity_binding_ok = bool(identity.get("founder_id") == binding_data.get("founder_id")
            and identity.get("founder_id") == "FOUNDER-ETIENNE"
            and identity.get("public_certificate_sha256") == certificate_der_sha256
            and identity.get("issuer_id") == issuer_id
            and identity.get("issuer_scope") == "HUMAN_IDENTITY_TO_KEY"
            and identity.get("audience") == "OBSIDIA:G4Q:FOUNDER_KEY_BINDING"
            and identity.get("nonce") == expected_nonce
            and bool(identity.get("external_identity_verification_reference")))
        identity_valid = identity_sig_ok and identity_binding_ok and identity_time_ok
        issuer_key_hash = _sha(issuer_key_der)
        policy_body = _policy_value(policy)
        policy_lineage_review = verify_constituent_policy_for_consumption(
            policy=policy_body, predecessor_envelopes=policy_predecessor_envelopes, now=current)
        issuer_recognized, policy_reason, issuer_record = _g4q_policy_issuer(
            policy_body, issuer_id=str(issuer_id), issuer_key_der=issuer_key_der,
            trusted_constituent_root_sha256=trusted_constituent_root_sha256, now=current)
        if policy_lineage_review.get("policy_consumption_valid") is not True:
            issuer_recognized = False
            policy_reason = str(policy_lineage_review.get("policy_consumption_reason")
                or "G4Q_POLICY_SUCCESSION_NOT_VERIFIED")
        challenge_review = verify_g4q_identity_key_challenge(
            challenge=challenge, evidence=evidence, expected_nonce=expected_nonce,
            policy=policy_body or {}, issuer_key_der=issuer_key_der,
            challenge_store=challenge_store, now=current)
        if challenge_review.get("valid") is not True:
            return {"status": "HOLD_G4Q_CHALLENGE_INVALID",
                "reason": challenge_review.get("reason"),
                "cryptographic_validity": False,
                "issuer_policy_recognized": issuer_recognized,
                "policy_lineage_review": policy_lineage_review,
                "challenge_review": challenge_review,
                "evidence_admitted": False, "authorizing": False,
                "decision_authority": "KX108_ONLY"}
        g4p_ref = evidence.get("g4p_evidence_ref")
        genesis_ref = evidence.get("genesis_transition_ref")
        provenance = evidence.get("provenance")
        g4p_actual = _sha(P1_R06B_G4P_RECEIPT.read_bytes()) if P1_R06B_G4P_RECEIPT.is_file() else None
        g4p_preserved = bool(isinstance(g4p_ref, dict)
            and g4p_actual == P1_R06B_G4P_RECEIPT_SHA256
            and g4p_ref.get("sha256") == g4p_actual
            and g4p_ref.get("status") == "HISTORICALLY_VERIFIED_UNAUTHENTICATED_PROVENANCE")
        genesis_review = _verify_preserved_genesis_history(genesis_ref) if isinstance(genesis_ref, dict) else {"verified": False}
        genesis_bound = genesis_review.get("verified") is True
        provenance_ok = bool(isinstance(provenance, dict)
            and provenance.get("source_sha256") == _sha(_canonical({k: v for k, v in evidence.items() if k != "provenance"}))
            and provenance.get("preserved_originals") is True)
        crypto_ok = bool(revocation_check.verified and binding_check.verified and identity_valid
                         and g4p_preserved and genesis_bound and provenance_ok)
        replay_consumed = False
        if crypto_ok and issuer_recognized:
            if replay_store is None:
                policy_reason = "G4Q_REPLAY_STORE_REQUIRED"
            else:
                try:
                    replay_store.consume(binding.challenge_nonce, binding.public_certificate_sha256, current.isoformat())
                    replay_consumed = True
                except sqlite3.IntegrityError:
                    policy_reason = "G4Q_CHALLENGE_REPLAYED"
                    issuer_recognized = False
                except Exception as exc:
                    policy_reason = "G4Q_CHALLENGE_REPLAYED" if type(exc).__name__ == "IntegrityError" else "G4Q_REPLAY_STORE_UNAVAILABLE"
                    issuer_recognized = False
        admission = crypto_ok and issuer_recognized and replay_consumed
        return {"schema": "OBSIDIA_G4Q_EVIDENCE_REVIEW_V1",
            "status": "G4Q_EVIDENCE_ADMITTED_CANDIDATE" if admission else
                "CRYPTOGRAPHICALLY_VALID_UNTRUSTED" if crypto_ok else "HOLD_G4Q_EVIDENCE_INVALID",
            "cryptographic_validity": crypto_ok,
            "cryptographic_components": {"issuer_chain": True,
                "founder_key_binding": bool(binding_check.verified),
                "revocation_snapshot": bool(revocation_check.verified),
                "civil_identity_attestation": identity_sig_ok and identity_binding_ok,
                "civil_identity_current": identity_time_ok,
                "genesis_reference_present": genesis_bound,
                "genesis_historical_reference": genesis_review,
                "g4p_historical_reference_preserved": g4p_preserved,
                "package_provenance_integrity": provenance_ok},
            "issuer_policy_recognized": issuer_recognized,
            "issuer_policy_status": "RECOGNIZED" if issuer_recognized else policy_reason,
            "policy_lineage_review": policy_lineage_review,
            "challenge_review": challenge_review,
            "issuer_public_key_sha256": issuer_key_hash,
            "issuer_scopes": list(issuer_record.get("scopes", [])) if issuer_record else [],
            "identity_key_bound": bool(binding_check.verified and identity_valid),
            "revocation_current": bool(revocation_check.verified),
            "nonce_consumed_once": replay_consumed,
            "replay_store_class": "NATIVE_G4Q_SQLITE_CANDIDATE_NO_ROLLBACK_RESISTANCE" if replay_consumed else "NOT_CONSUMED",
            "evidence_package_sha256": _sha(_canonical({k: v for k, v in evidence.items() if k != "provenance"})),
            "g4p_evidence_ref": g4p_ref, "genesis_transition_ref": genesis_ref,
            "evidence_admitted": admission, "mandate_registered": False,
            "authorizing": False, "decision_authority": "KX108_ONLY"}
    except Exception as exc:
        return {"status": "HOLD_G4Q_EVIDENCE_REVIEW_ERROR", "reason": f"{type(exc).__name__}:{exc}",
            "cryptographic_validity": False, "issuer_policy_recognized": False,
            "identity_key_bound": False, "revocation_current": False,
            "evidence_admitted": False, "authorizing": False}


def native_convergence_status(*, registry_db: str | Path | None = None,
                             physical_witness_claim: dict[str, Any] | None = None) -> dict[str, Any]:
    """Current read-only evidence and native component capability snapshot."""
    g4p = inspect_g4p_evidence()
    registry = {"status": "NOT_CONFIGURED", "read_only": True,
                "sovereign_registry": False, "candidate_mandates": "NOT_STORED"}
    c675 = {"status": "NOT_CONFIGURED", "read_only": True, "verified": False}
    if registry_db is not None:
        path = Path(registry_db).resolve()
        if path.is_file():
            from urllib.parse import quote
            import sqlite3
            uri = f"file:{quote(str(path).replace('\\', '/'))}?mode=ro"
            try:
                with sqlite3.connect(uri, uri=True, timeout=5) as con:
                    con.row_factory = sqlite3.Row
                    names = {row[0] for row in con.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'")}
                    if {"registry_meta", "anchors", "used_nonces", "events"}.issubset(names):
                        meta = con.execute("SELECT version,state_sha256,schema_name FROM registry_meta WHERE id=1").fetchone()
                        count = int(con.execute("SELECT COUNT(*) FROM anchors").fetchone()[0])
                        extension = {}
                        if "authority_mandate_candidates" in names:
                            extension["candidate_mandate_count"] = int(con.execute(
                                "SELECT COUNT(*) FROM authority_mandate_candidates").fetchone()[0])
                            ext_meta = con.execute(
                                "SELECT version,state_sha256,schema_name FROM authority_candidate_extension_meta WHERE id=1").fetchone()
                            extension.update({
                                "candidate_extension_version": ext_meta["version"] if ext_meta else None,
                                "candidate_extension_state_sha256": ext_meta["state_sha256"] if ext_meta else None,
                                "extension_schema": ext_meta["schema_name"] if ext_meta else None,
                            })
                        registry = {"status": "C655_LAB_SCHEMA_OBSERVED_UNVERIFIED",
                                    "schema": meta["schema_name"] if meta else None,
                                    "version": meta["version"] if meta else None,
                                    "state_sha256": meta["state_sha256"] if meta else None,
                                    "anchor_count": count, "read_only": True,
                                    "candidate_mandates": ("CANDIDATE_EXTENSION_STORED_OUTSIDE_C655_AUTHENTICATED_HASH"
                                        if "authority_mandate_candidates" in names
                                        else "C655_NATIVE_SCHEMA_HAS_NO_MANDATE_TABLE"),
                                    "candidate_extension": extension,
                                    "c655_base_hash_includes_extension": False,
                                    "sovereign_registry": False}
                        anchor_path = path.with_name(path.stem + ".c675-anchor.sqlite")
                        if anchor_path.is_file():
                            with sqlite3.connect(f"file:{quote(str(anchor_path).replace('\\', '/'))}?mode=ro",
                                                 uri=True, timeout=5) as anchor_con:
                                anchor_tables = {row[0] for row in anchor_con.execute(
                                    "SELECT name FROM sqlite_master WHERE type='table'")}
                                c675 = {"status": "C675_LAB_STRUCTURE_OBSERVED_UNVERIFIED",
                                        "anchor_receipt_count": int(anchor_con.execute(
                                            "SELECT COUNT(*) FROM anchor_receipts").fetchone()[0])
                                            if "anchor_receipts" in anchor_tables else 0,
                                        "authority_extension_anchored": False,
                                        "read_only": True, "verified": False}
            except sqlite3.Error as exc:
                registry = {"status": "HOLD_REGISTRY_READ_FAILED",
                            "reason": type(exc).__name__, "read_only": True,
                            "sovereign_registry": False}
    c875 = {
        "status": "SOURCE_AVAILABLE_NOT_CONFIGURED",
        "source": str(C875_ADAPTER),
        "native_resolver": "PersistentG4QTrustAdapter.resolve",
        "native_scope": "G4Q_REMOTE_STATE_WITNESS_ONLY",
        "authority_mandate_consumer": False,
        "consumer_adapter_required": True,
        "authorizing": False,
    }
    return {
        "g4p": g4p,
        "g4q": {
            "binding": "MISSING_INDEPENDENT_FOUNDER_KEY_BINDING",
            "revocation": "MISSING_CURRENT_SIGNED_SNAPSHOT",
            "issuer_policy_lookup": "NOT_AVAILABLE_IN_RECOVERED_NATIVE_REGISTRY",
            "policy_status": "LAB_CONTRACT_ONLY_NOT_APPROVED" if BOOTSTRAP_POLICY.is_file() else "MISSING",
            "authorizing": False,
        },
        "c655": registry,
        "c675": c675,
        "c875": c875,
        "c685_c695": {
            "status": "WITNESSED_LAB_ONLY" if physical_witness_claim else "EVIDENCE_CLAIM_NOT_PROVIDED",
            "physical_witness_claim": physical_witness_claim,
            "network_campaign_repeated": False,
            "sovereign_authority": False,
        },
        "consumers": {"state": "NO_AUTHORITY_MANDATE_CONSUMER_LINKED",
                      "kx108": "EXCLUSIVE_FINAL_EXECUTION_ADMISSIBILITY",
                      "authorizing": False},
        "readiness": "HOLD_MISSING_IDENTITY_BINDING_AND_NATIVE_MANDATE_REGISTRAR",
        "sovereign_activation": False,
        "authorizing": False,
    }


def prepare_genesis_g4q_transition(*, declaration: dict[str, Any],
                                   mandate: dict[str, Any] | None = None,
                                   g4p_dir: str | Path = G4P_PUBLIC,
                                   fresh_challenge_path: str | Path | None = None,
                                   fresh_response_path: str | Path | None = None,
                                   replay_db: str | Path | None = None,
                                   g4p_receipt_path: str | Path | None = None,
                                   g4p_receipt_sha256: str | None = None,
                                   constituent_signature_dossier: dict[str, Any] | None = None,
                                   constituent_signature_response: dict[str, Any] | None = None,
                                   constituent_signature_receipt: dict[str, Any] | None = None,
                                   constitution_path: str | Path | None = None,
                                   constituent_signature_replay_db: str | Path | None = None) -> dict[str, Any]:
    """Bind existing Genesis/G4P references to explicit missing G4Q slots."""
    if declaration.get("schema") != "OBSIDIA_FOUNDER_CONSTITUENT_DECLARATION_CANDIDATE_V1":
        raise ValueError("FOUNDER_DECLARATION_SCHEMA_INVALID")
    g4p = inspect_g4p_evidence(g4p_dir=g4p_dir)
    response_path = Path(g4p_dir) / "OBSIDURE_G4P_FOUNDER_CHALLENGE_RESPONSE.json"
    certificate_sha256 = None
    spki_sha256 = None
    native_binding_candidate = None
    try:
        response = _load_json(response_path)
        bridge = _load_module("p1_native_founder_identity_g4q_bridge",
                              C675_ROOT / "src" / "founder_identity_g4q_bridge.py")
        native_candidate = bridge.build_binding_candidate(response["public_certificate_der_base64"])
        native_binding_candidate = asdict(native_candidate)
        der = base64.b64decode(response["public_certificate_der_base64"], validate=True)
        certificate_sha256 = _sha(der)
        from cryptography import x509
        from cryptography.hazmat.primitives import serialization
        cert = x509.load_der_x509_certificate(der)
        spki_sha256 = _sha(cert.public_key().public_bytes(
            serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo))
    except Exception:
        pass
    try:
        policy = _load_json(BOOTSTRAP_POLICY)
        policy_status = policy.get("status", "UNKNOWN")
        issuer_status = policy.get("identity_verification", {}).get("current_status", "MISSING")
    except Exception:
        policy_status, issuer_status = "UNAVAILABLE", "MISSING"
    blockers = [
        "FRESH_G4P_CHALLENGE_REQUIRED",
        "CONSTITUENT_DECLARATION_SIGNATURE_MISSING",
        "CIVIL_IDENTITY_CERTIFICATION_MISSING",
        "POLICY_RECOGNIZED_IDENTITY_ISSUER_MISSING",
        "SIGNED_FOUNDER_KEY_BINDING_MISSING",
        "CURRENT_SIGNED_REVOCATION_SNAPSHOT_MISSING",
        "C655_NATIVE_SCHEMA_HAS_NO_INTERNAL_AUTHORITY_MANDATE_RECORD",
        "C675_ANCHOR_COVERS_CURRENT_C655_SCHEMA_ONLY",
        "C875_CONSUMER_IS_PEER_TRUST_ONLY_AND_HAS_NO_MANDATE_RESOLVER",
    ]
    fresh_verified = None
    fresh_args = (fresh_challenge_path, fresh_response_path, replay_db)
    if any(value is not None for value in fresh_args):
        if any(value is None for value in fresh_args):
            raise ValueError("ALL_FRESH_G4P_BINDING_INPUTS_REQUIRED")
        fresh_verified = verify_fresh_g4p_response(
            challenge_path=fresh_challenge_path, response_path=fresh_response_path,
            replay_db=replay_db)
    imported_receipt = None
    if g4p_receipt_path is not None or g4p_receipt_sha256 is not None:
        if g4p_receipt_path is None or g4p_receipt_sha256 is None:
            raise ValueError("G4P_RECEIPT_PATH_AND_EXPECTED_HASH_REQUIRED")
        imported_receipt = import_g4p_possession_receipt(
            receipt_path=g4p_receipt_path, expected_sha256=g4p_receipt_sha256)
        # Preserve the historical report without treating its old challenge
        # as currently fresh or independently authenticating its source.
        blockers.append("G4P_RECEIPT_SOURCE_MACHINE_NOT_AUTHENTICATED")
    elif fresh_verified is None and P1_R06B_G4P_RECEIPT.is_file():
        # Genesis transition reconstruction must carry forward the known T95
        # proof. Hash pinning is read-only and does not touch the replay store.
        imported_receipt = import_g4p_possession_receipt(
            receipt_path=P1_R06B_G4P_RECEIPT,
            expected_sha256=P1_R06B_G4P_RECEIPT_SHA256)
        blockers.append("G4P_RECEIPT_SOURCE_MACHINE_NOT_AUTHENTICATED")
    elif fresh_verified and fresh_verified.get("nonce_consumed_once") is True:
        blockers.remove("FRESH_G4P_CHALLENGE_REQUIRED")
        if fresh_verified.get("signer_machine_identity_verified") is not True:
            blockers.append("G4P_SIGNER_MACHINE_IDENTITY_NOT_AUTHENTICATED")
    evidence_missing = ["fresh G4P challenge/nonce proof", "verified founder constituent signature",
        "civil identity certificate/attestation",
        "policy-recognized issuer key and scope", "FounderKeyBinding signed by that issuer",
        "fresh signed RevocationSnapshot", "native C655 mandate extension and registrar receipt",
        "C675 anchor covering the mandate extension", "C875 authority-mandate consumer contract"]
    if imported_receipt is not None:
        evidence_missing.append("authenticated PC2 verifier/machine provenance for imported receipt")
    elif fresh_verified and fresh_verified.get("nonce_consumed_once") is True:
        evidence_missing.remove("fresh G4P challenge/nonce proof")
        evidence_missing.append("authenticated G4P signer machine identity")
    declared_key_id = declaration.get("declaration", {}).get("g4p_public_key_id")
    observed_key_ids = {g4p.get("certificate", {}).get("certificate_der_sha256"),
                        g4p.get("certificate", {}).get("spki_sha256")}
    key_reference_matches = bool(declared_key_id and declared_key_id in observed_key_ids)
    if not key_reference_matches:
        blockers.insert(0, "GENESIS_G4P_PUBLIC_KEY_REFERENCE_MISMATCH")
    signature_args = (constituent_signature_dossier, constituent_signature_response,
                      constituent_signature_receipt, constitution_path,
                      constituent_signature_replay_db)
    constituent_signature = {"status": "MISSING", "cryptographic_signature_valid": False,
                              "constituent_authority_qualified": False,
                              "authority_registered": False, "authority_activated": False,
                              "authorizing": False}
    if any(value is not None for value in signature_args):
        if any(value is None for value in signature_args):
            raise ValueError("ALL_CONSTITUENT_SIGNATURE_G4Q_INPUTS_REQUIRED")
        from scripts.obsidia_founder_constituent_signature_v1 import verify_constituent_signature
        constituent_signature = verify_constituent_signature(
            declaration=declaration,
            constitution_path=constitution_path,
            dossier=constituent_signature_dossier,
            response=constituent_signature_response,
            replay_db=constituent_signature_replay_db,
            consume_nonce=False,
            expected_receipt=constituent_signature_receipt,
        )
        if (constituent_signature.get("status") == "CONSTITUENT_SIGNATURE_CRYPTOGRAPHICALLY_VALID"
                and constituent_signature.get("cryptographic_signature_valid") is True):
            blockers.remove("CONSTITUENT_DECLARATION_SIGNATURE_MISSING")
            evidence_missing.remove("verified founder constituent signature")
        else:
            blockers.append("CONSTITUENT_SIGNATURE_VERIFICATION_FAILED:" +
                            str(constituent_signature.get("reason", constituent_signature.get("status", "UNKNOWN"))))
    transition = {
        "schema": "OBSIDIA_P1_GENESIS_G4Q_TRANSITION_CANDIDATE_V1",
        "status": "PREPARED_WITH_BLOCKERS",
        "declaration_ref": {
            "schema": declaration["schema"],
            "payload_sha256": declaration.get("provenance", {}).get("payload_sha256"),
            "g4p_key_reference_matches_existing_certificate": key_reference_matches,
            "status": declaration.get("status"),
            "signature": declaration.get("signature"),
            "constituent_signature_verification": {
                "status": constituent_signature.get("status"),
                "cryptographic_signature_valid": constituent_signature.get("cryptographic_signature_valid") is True,
                "receipt_sha256": constituent_signature.get("receipt_sha256"),
                "authorizing": False,
            },
        },
        "g4p": g4p,
        "historical_g4p_evidence": imported_receipt or {
            "status": "NOT_IMPORTED", "authorizing": False},
        "fresh_g4p_possession": fresh_verified or {
            "status": "NOT_CURRENTLY_FRESH", "fresh_possession": False,
            "authorizing": False},
        "g4p_freshness": {
            "historical_proof_present": bool(imported_receipt) or g4p.get("historical_proof_present") is True,
            "fresh_at_recorded_verification": (
                imported_receipt is not None
                and imported_receipt.get("reported_result", {}).get("fresh_possession") is True
            ) or (fresh_verified is not None and fresh_verified.get("nonce_consumed_once") is True),
            "current_freshness": "CURRENTLY_FRESH" if fresh_verified is not None
                                 and fresh_verified.get("nonce_consumed_once") is True
                                 else "NOT_ESTABLISHED",
            "cryptographic_validity_reported": g4p.get("cryptographic_chain_verified") is True,
            "cryptographic_result_independently_reverified_now": fresh_verified is not None,
            "machine_identity_authenticated": bool(
                fresh_verified and fresh_verified.get("signer_machine_identity_verified") is True
            ),
            "authorizing": False,
        },
        "g4q": {
            "policy_ref": str(BOOTSTRAP_POLICY),
            "policy_status": policy_status,
            "identity_issuer_policy_status": issuer_status,
            "issuer_scope": "CIVIL_IDENTITY_TO_KEY_ONLY",
            "authority_constitution_by_issuer": False,
            "binding_input": {
                "native_type": "FounderKeyBinding",
                "required_fields": ["schema", "issuer_id", "founder_id", "public_certificate_sha256",
                                    "challenge_nonce", "audience", "issued_utc", "expires_utc", "signature_base64"],
                "founder_id": "FOUNDER-ETIENNE",
                "public_certificate_sha256": certificate_sha256,
                "public_key_spki_sha256": spki_sha256,
            "native_binding_candidate": native_binding_candidate,
                "challenge_nonce": None,
                "audience": "OBSIDIA:G4Q:FOUNDER_KEY_BINDING",
                "issued_utc": None,
                "expires_utc": None,
                "issuer_id": None,
                "signature_base64": None,
                "state": "MISSING_UNSIGNED_EXTERNAL_ASSERTION",
            },
            "revocation_input": {
                "native_type": "RevocationSnapshot",
                "required_fields": ["schema", "issuer_id", "issued_utc", "expires_utc",
                                    "revoked_certificate_sha256", "signature_base64"],
                "issuer_id": None, "issued_utc": None, "expires_utc": None,
                "revoked_certificate_sha256": None, "signature_base64": None,
                "state": "MISSING_SIGNED_CURRENT_SNAPSHOT",
            },
            "policy_recognized_issuer_lookup": "NOT_AVAILABLE_IN_RECOVERED_NATIVE_REGISTRY",
        },
        "constituent_signature": {
            "verification": constituent_signature,
            "cryptographic_signature_valid": constituent_signature.get("cryptographic_signature_valid") is True,
            "civil_identity_verified": False,
            "identity_key_binding_verified": False,
            "constituent_authority_qualified": False,
            "authority_registered": False,
            "authority_activated": False,
            "authorizing": False,
        },
        "internal_mandate": mandate or {"status": "NOT_PROVIDED", "authorizing": False},
        "registration_request": {
            "schema": "OBSIDIA_C655_AUTHORITY_MANDATE_REGISTRATION_REQUEST_CANDIDATE_V1",
            "status": "HOLD_NATIVE_REGISTRAR_CONTRACT_MISSING",
            "candidate_only": True,
            "target_database": "EXISTING_C655_DATABASE_IF_A_NATIVE_EXTENSION_IS_APPROVED",
            "parallel_registry_created": False,
            "existing_c655_anchor_schema_supports": ["founder_admin_id", "certificate_der_sha256",
                                                      "spki_sha256", "machine_scopes", "expiry", "status"],
            "existing_c655_anchor_schema_does_not_support": ["internal_function", "jurisdiction", "duties",
                "limits", "parent_mandate", "delegable_rights", "suspension_evidence", "authority_provenance"],
            "candidate_fields_to_register": ["origin_authority_ref", "holder", "function", "jurisdiction",
                "rights", "duties", "limits", "parent_mandate_ref", "delegation_conditions",
                "valid_from_utc", "expires_utc", "status", "suspension", "revocation", "provenance"],
            "request_hash": None,
            "approval": None,
            "registrar_receipt": None,
            "registered": False,
        },
        "c675": {
            "state": "NOT_ANCHORED",
            "native_api": "G4QExternalStateAnchorCandidate.registry_snapshot/verify_registry_against_anchor",
            "covers_current_c655_hash_only": True,
            "authority_extension_in_snapshot": False,
            "signing_or_publication_performed": False,
        },
        "c875": {
            "state": "NO_AUTHORITY_MANDATE_CONSUMER",
            "native_api": "PersistentG4QTrustAdapter.resolve/resolve_peer",
            "scope": "G4Q_REMOTE_STATE_WITNESS_ONLY",
            "consumes_machine_peer_trust_only": True,
            "mandate_permission_granted": False,
            "consumer_adapter_required": True,
        },
        "consumers": {
            "state": "NO_MANDATE_CONSUMER_LINKED",
            "kx108_authority": "EXCLUSIVE_UNCHANGED",
            "operation_approval_is_separate": True,
            "writer_or_execution_invoked": False,
        },
        "blockers": blockers,
        "evidence_missing": evidence_missing,
        "founder_approval_synthesized": False,
        "sovereign_activation": False,
        "decision_authority": "KX108_ONLY",
        "authorizing": False,
    }
    return transition


def review_c875_peer(config_path: str | Path, machine_id: str) -> dict[str, Any]:
    """Call the existing read-only C875 peer resolver for an explicit config."""
    config_path = Path(config_path).resolve(strict=True)
    module = _load_module("p1_native_c875_persistent_trust", C875_ADAPTER)
    config = _load_json(config_path)
    adapter = module.PersistentG4QTrustAdapter(config, base_dir=config_path.parent)
    result = adapter.resolve(machine_id)
    return {
        "status": result.get("status", "HOLD"),
        "reason": result.get("reason"),
        "scope": result.get("scope"),
        "lab_only": result.get("lab_only") is True,
        "sovereign_trust": result.get("sovereign_trust") is True,
        "peer_trust_is_authority_mandate": False,
        "authorizing": False,
        "native_result": result,
    }


def consume_mandate_candidate(c875_result: dict[str, Any] | None,
                              mandate: dict[str, Any] | None,
                              *, identity: str, function: str,
                              jurisdiction: str, operation: str,
                              proof_state: dict[str, Any] | None = None,
                              parent_mandate: dict[str, Any] | None = None) -> dict[str, Any]:
    """Join a C875 peer-trust observation to mandate resolution without conflation."""
    from scripts.obsidia_founder_genesis_candidate_v1 import resolve_authority_mandate
    peer_status = (c875_result or {}).get("status", "C875_STATE_MISSING")
    mandate_result = resolve_authority_mandate(
        mandate, identity=identity, function=function, jurisdiction=jurisdiction,
        operation=operation, proof_state=proof_state, parent_mandate=parent_mandate,
    )
    blockers = list(mandate_result.get("blockers", []))
    if peer_status != "TRUSTED_LAB_ONLY":
        blockers.insert(0, "C875_PEER_TRUST_NOT_VERIFIED")
    else:
        blockers.insert(0, "C875_LAB_PEER_TRUST_DOES_NOT_CONSTITUTE_INTERNAL_MANDATE")
    return {
        "status": "HOLD",
        "c875_peer_trust_status": peer_status,
        "mandate_resolution": mandate_result,
        "blockers": blockers,
        "permission_active": False,
        "execution_authorized": False,
        "decision_authority": "KX108_ONLY",
        "authorizing": False,
    }
