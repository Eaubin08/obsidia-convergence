"""Domain-separated, non-authorizing Genesis constituent signatures.

The contract reuses the native G4P RSA/PKCS#1 v1.5 + SHA-256 primitive, but
signs a different domain-prefixed message and uses a Genesis-only nonce ledger.
It never accesses a private key or creates a signature.
"""
from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import secrets
import sqlite3
from typing import Any

from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.x509.oid import NameOID


SIGNATURE_SCHEMA = "OBSIDIA_FOUNDER_CONSTITUENT_SIGNATURE_V1"
RESPONSE_SCHEMA = "OBSIDIA_FOUNDER_CONSTITUENT_SIGNATURE_RESPONSE_V1"
RECEIPT_SCHEMA = "OBSIDIA_FOUNDER_CONSTITUENT_SIGNATURE_VERIFICATION_RECEIPT_V1"
CONTRACT_VERSION = "1.0-candidate"
ALGORITHM = "RSASSA-PKCS1-v1_5-SHA256"
DOMAIN_PREFIX = b"OBSIDIA-FOUNDER-CONSTITUENT-SIGNATURE-V1\x00"
EXPECTED_CERT_THUMBPRINT = "227AEFB3999E8963EC5639C3538DC3CA03D76510"
EXPECTED_CERT_SHA256 = "3482ccfe2d182d89ce7266a25387d0511c6c8e22ff9623ef2c04ca1cfa65e7a2"
EXPECTED_CERT_CN = "OBSIDIA-ADMIN-FOUNDER-ETIENNE"


def canonical_json(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _utc(value: datetime | None) -> datetime:
    current = value or datetime.now(timezone.utc)
    if current.tzinfo is None:
        raise ValueError("SIGNATURE_TIME_MUST_BE_TIMEZONE_AWARE")
    return current.astimezone(timezone.utc)


def _constitution_digest_from_ref(ref: str) -> str:
    marker = ":SHA256:"
    if not isinstance(ref, str) or marker not in ref:
        raise ValueError("CONSTITUTION_REF_MUST_BIND_SHA256")
    expected = ref.rsplit(marker, 1)[1].lower()
    if len(expected) != 64 or any(ch not in "0123456789abcdef" for ch in expected):
        raise ValueError("CONSTITUTION_REF_SHA256_INVALID")
    return expected


def _validate_declaration(declaration: dict[str, Any]) -> tuple[dict[str, Any], str, str]:
    if (type(declaration) is not dict
            or declaration.get("schema") != "OBSIDIA_FOUNDER_CONSTITUENT_DECLARATION_CANDIDATE_V1"
            or declaration.get("authorizing") is not False):
        raise ValueError("FOUNDER_DECLARATION_SCHEMA_INVALID")
    content = declaration.get("declaration")
    if type(content) is not dict:
        raise ValueError("FOUNDER_DECLARATION_CONTENT_INVALID")
    required = ("declared_identity_id", "constitution_ref", "g4p_public_key_id",
                "constituent_scope", "contract_version")
    if any(not isinstance(content.get(k), str) or not content[k].strip() for k in required):
        raise ValueError("FOUNDER_DECLARATION_FIELDS_INVALID")
    content_hash = sha256(canonical_json(content))
    if declaration.get("provenance", {}).get("payload_sha256") != content_hash:
        raise ValueError("FOUNDER_DECLARATION_PAYLOAD_HASH_MISMATCH")
    return content, content_hash, _constitution_digest_from_ref(content["constitution_ref"])


def prepare_constituent_signature_dossier(*, declaration: dict[str, Any],
                                          constitution_path: str | Path,
                                          public_certificate_der: bytes,
                                          now: datetime | None = None,
                                          lifetime_seconds: int = 3600,
                                          expected_certificate_thumbprint: str = EXPECTED_CERT_THUMBPRINT,
                                          expected_certificate_cn: str = EXPECTED_CERT_CN) -> dict[str, Any]:
    """Prepare precise bytes for a human signature; no private key is loaded."""
    if type(lifetime_seconds) is not int or not 60 <= lifetime_seconds <= 86400:
        raise ValueError("CONSTITUENT_SIGNATURE_LIFETIME_OUT_OF_RANGE")
    content, content_hash, expected_constitution_hash = _validate_declaration(declaration)
    constitution_bytes = Path(constitution_path).read_bytes()
    observed_constitution_hash = sha256(constitution_bytes)
    if observed_constitution_hash != expected_constitution_hash:
        raise ValueError("CONSTITUTION_REFERENCE_INTEGRITY_MISMATCH")
    cert_hash = sha256(public_certificate_der)
    if cert_hash != content["g4p_public_key_id"]:
        raise ValueError("DECLARED_CERTIFICATE_REFERENCE_MISMATCH")
    cert = x509.load_der_x509_certificate(public_certificate_der)
    common_names = cert.subject.get_attributes_for_oid(NameOID.COMMON_NAME)
    thumbprint = cert.fingerprint(hashes.SHA1()).hex().upper()
    if thumbprint != expected_certificate_thumbprint or not any(
            attr.value == expected_certificate_cn for attr in common_names):
        raise ValueError("FOUNDER_WINDOWS_CERTIFICATE_REFERENCE_MISMATCH")
    if not isinstance(cert.public_key(), rsa.RSAPublicKey) or cert.public_key().key_size < 3072:
        raise ValueError("CONSTITUENT_SIGNATURE_RSA_KEY_CONTRACT_INVALID")
    created = _utc(now)
    expires = created + timedelta(seconds=lifetime_seconds)
    if not (cert.not_valid_before_utc <= created < cert.not_valid_after_utc
            and expires <= cert.not_valid_after_utc):
        raise ValueError("FOUNDER_CERTIFICATE_NOT_VALID_FOR_SIGNATURE_WINDOW")
    payload = {
        "contract": SIGNATURE_SCHEMA,
        "contract_version": CONTRACT_VERSION,
        "declaration_schema": declaration["schema"],
        "declaration_payload_sha256": content_hash,
        "constitution_ref": content["constitution_ref"],
        "constitution_file_sha256": observed_constitution_hash,
        "declared_identity_id": content["declared_identity_id"],
        "certificate_ref": f"WINDOWS_CURRENT_USER_MY_SHA1:{thumbprint}",
        "certificate_der_sha256": cert_hash,
        "constituent_scope": content["constituent_scope"],
        "issued_at_utc": created.isoformat().replace("+00:00", "Z"),
        "expires_at_utc": expires.isoformat().replace("+00:00", "Z"),
        "signature_nonce": secrets.token_hex(32),
    }
    signing_bytes = DOMAIN_PREFIX + canonical_json(payload)
    return {
        "schema": "OBSIDIA_FOUNDER_CONSTITUENT_SIGNATURE_DOSSIER_V1",
        "status": "PREPARED_AWAITING_HUMAN_SIGNATURE",
        "signature_algorithm": ALGORITHM,
        "signed_payload": payload,
        "signed_payload_sha256": sha256(canonical_json(payload)),
        "signing_input_base64": base64.b64encode(signing_bytes).decode("ascii"),
        "signing_input_sha256": sha256(signing_bytes),
        "public_certificate_der_base64": base64.b64encode(public_certificate_der).decode("ascii"),
        "private_key_loaded": False,
        "signature_created": False,
        "signature_g4p_reusable": False,
        "identity_civilly_verified": False,
        "identity_key_binding_verified": False,
        "constituent_authority_qualified": False,
        "authority_registered": False,
        "authority_activated": False,
        "authorizing": False,
    }


def import_constituent_signature(*, dossier: dict[str, Any],
                                 response: dict[str, Any]) -> dict[str, Any]:
    """Structurally bind a human-produced signature response to a dossier."""
    if dossier.get("schema") != "OBSIDIA_FOUNDER_CONSTITUENT_SIGNATURE_DOSSIER_V1":
        raise ValueError("CONSTITUENT_SIGNATURE_DOSSIER_INVALID")
    if type(response) is not dict or response.get("schema") != RESPONSE_SCHEMA:
        raise ValueError("CONSTITUENT_SIGNATURE_RESPONSE_SCHEMA_INVALID")
    expected = {
        "schema", "signed_payload_sha256", "signing_input_sha256",
        "signature_algorithm", "certificate_der_sha256", "certificate_thumbprint_sha1",
        "signature_base64",
    }
    if set(response) != expected:
        raise ValueError("CONSTITUENT_SIGNATURE_RESPONSE_FIELDS_INVALID")
    if (response.get("signed_payload_sha256") != dossier.get("signed_payload_sha256")
            or response.get("signing_input_sha256") != dossier.get("signing_input_sha256")
            or response.get("signature_algorithm") != ALGORITHM
            or response.get("certificate_der_sha256") != dossier["signed_payload"].get("certificate_der_sha256")
            or response.get("certificate_thumbprint_sha1") != dossier["signed_payload"].get("certificate_ref", "").rsplit(":", 1)[-1]):
        raise ValueError("CONSTITUENT_SIGNATURE_RESPONSE_BINDING_INVALID")
    try:
        base64.b64decode(response.get("signature_base64", ""), validate=True)
    except Exception as exc:
        raise ValueError("CONSTITUENT_SIGNATURE_ENCODING_INVALID") from exc
    return {
        "schema": "OBSIDIA_FOUNDER_CONSTITUENT_SIGNATURE_PACKAGE_V1",
        "status": "IMPORTED_UNVERIFIED",
        "dossier": dossier,
        "response": response,
        "cryptographic_signature_valid": False,
        "authorizing": False,
    }


def _receipt_body(*, dossier: dict[str, Any], response: dict[str, Any],
                  declaration: dict[str, Any], verification_time: datetime) -> dict[str, Any]:
    payload = dossier["signed_payload"]
    return {
        "schema": RECEIPT_SCHEMA,
        "status": "CONSTITUENT_SIGNATURE_CRYPTOGRAPHICALLY_VALID",
        "contract_version": CONTRACT_VERSION,
        "declaration_payload_sha256": payload["declaration_payload_sha256"],
        "constitution_ref": payload["constitution_ref"],
        "constitution_file_sha256": payload["constitution_file_sha256"],
        "declared_identity_id": payload["declared_identity_id"],
        "certificate_der_sha256": payload["certificate_der_sha256"],
        "certificate_thumbprint_sha1": payload["certificate_ref"].rsplit(":", 1)[-1],
        "constituent_scope": payload["constituent_scope"],
        "signature_nonce": payload["signature_nonce"],
        "signature_sha256": sha256(base64.b64decode(response["signature_base64"], validate=True)),
        "dossier_sha256": sha256(canonical_json(dossier)),
        "response_sha256": sha256(canonical_json(response)),
        "declaration_matches": True,
        "certificate_matches_declared_g4p_key_reference": True,
        "constitution_integrity_verified": True,
        "signature_algorithm": ALGORITHM,
        "g4p_proof_reused_as_signature": False,
        "verified_at_utc": verification_time.isoformat().replace("+00:00", "Z"),
        "identity_civilly_verified": False,
        "identity_key_binding_verified": False,
        "constituent_authority_qualified": False,
        "authority_registered": False,
        "authority_activated": False,
        "execution_authorized": False,
        "authorizing": False,
        "decision_authority": "KX108_ONLY",
    }


def _consume_nonce(replay_db: str | Path, *, payload: dict[str, Any],
                   signature_sha256: str, now: datetime, consume: bool) -> tuple[bool, str]:
    path = Path(replay_db)
    if consume:
        path.parent.mkdir(parents=True, exist_ok=True)
    elif not path.is_file():
        return False, "CONSTITUENT_SIGNATURE_VERIFICATION_RECEIPT_NOT_RECORDED"
    with sqlite3.connect(path) as con:
        if consume:
            con.execute("""CREATE TABLE IF NOT EXISTS genesis_constituent_signature_nonces (
            signature_nonce TEXT PRIMARY KEY,
            declaration_payload_sha256 TEXT NOT NULL,
            constitution_file_sha256 TEXT NOT NULL,
            certificate_der_sha256 TEXT NOT NULL,
            constituent_scope TEXT NOT NULL,
            signature_sha256 TEXT NOT NULL,
            consumed_at_utc TEXT NOT NULL,
            schema_name TEXT NOT NULL
            )""")
        else:
            table = con.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                                "AND name='genesis_constituent_signature_nonces'").fetchone()
            if table is None:
                return False, "CONSTITUENT_SIGNATURE_VERIFICATION_RECEIPT_NOT_RECORDED"
        key = payload["signature_nonce"]
        binding = (payload["declaration_payload_sha256"], payload["constitution_file_sha256"],
                   payload["certificate_der_sha256"], payload["constituent_scope"], signature_sha256)
        row = con.execute("SELECT declaration_payload_sha256,constitution_file_sha256,"
                          "certificate_der_sha256,constituent_scope,signature_sha256,schema_name "
                          "FROM genesis_constituent_signature_nonces WHERE signature_nonce=?", (key,)).fetchone()
        if consume:
            if row is not None:
                return False, "CONSTITUENT_SIGNATURE_NONCE_REPLAYED"
            con.execute("INSERT INTO genesis_constituent_signature_nonces VALUES(?,?,?,?,?,?,?,?)",
                        (key, *binding, now.isoformat().replace("+00:00", "Z"),
                         "OBSIDIA_GENESIS_CONSTITUENT_SIGNATURE_NONCE_V1"))
            return True, "NONCE_CONSUMED_CANDIDATE_LOCAL"
        if row is None:
            return False, "CONSTITUENT_SIGNATURE_VERIFICATION_RECEIPT_NOT_RECORDED"
        if tuple(row[:5]) != binding or row[5] != "OBSIDIA_GENESIS_CONSTITUENT_SIGNATURE_NONCE_V1":
            return False, "CONSTITUENT_SIGNATURE_REPLAY_CONTEXT_MISMATCH"
        return True, "PREVIOUSLY_CONSUMED_EXACT_CONTEXT"


def verify_constituent_signature(*, declaration: dict[str, Any],
                                 constitution_path: str | Path,
                                 dossier: dict[str, Any],
                                 response: dict[str, Any],
                                 replay_db: str | Path,
                                 now: datetime | None = None,
                                 consume_nonce: bool = True,
                                 expected_receipt: dict[str, Any] | None = None) -> dict[str, Any]:
    """Verify RSA signature, all content bindings, time, cert and replay state."""
    current = _utc(now)
    package = import_constituent_signature(dossier=dossier, response=response)
    content, content_hash, expected_constitution_hash = _validate_declaration(declaration)
    payload = dossier.get("signed_payload")
    if type(payload) is not dict:
        raise ValueError("CONSTITUENT_SIGNATURE_SIGNED_PAYLOAD_INVALID")
    if (dossier.get("signature_algorithm") != ALGORITHM
            or payload.get("contract") != SIGNATURE_SCHEMA
            or payload.get("contract_version") != CONTRACT_VERSION
            or payload.get("declaration_schema") != declaration.get("schema")
            or not str(payload.get("certificate_ref", "")).startswith("WINDOWS_CURRENT_USER_MY_SHA1:")):
        raise ValueError("CONSTITUENT_SIGNATURE_CONTRACT_VERSION_INVALID")
    checks = {
        "declaration_payload_sha256": content_hash,
        "constitution_ref": content["constitution_ref"],
        "declared_identity_id": content["declared_identity_id"],
        "constituent_scope": content["constituent_scope"],
        "certificate_der_sha256": content["g4p_public_key_id"],
        "constitution_file_sha256": expected_constitution_hash,
    }
    if any(payload.get(key) != value for key, value in checks.items()):
        raise ValueError("CONSTITUENT_SIGNATURE_DECLARATION_BINDING_MISMATCH")
    if (dossier.get("signed_payload_sha256") != sha256(canonical_json(payload))
            or response.get("signed_payload_sha256") != dossier.get("signed_payload_sha256")):
        raise ValueError("CONSTITUENT_SIGNATURE_PAYLOAD_HASH_MISMATCH")
    constitution_bytes = Path(constitution_path).read_bytes()
    if sha256(constitution_bytes) != expected_constitution_hash:
        raise ValueError("CONSTITUTION_REFERENCE_INTEGRITY_MISMATCH")
    cert_der = base64.b64decode(dossier["public_certificate_der_base64"], validate=True)
    cert = x509.load_der_x509_certificate(cert_der)
    cert_hash = sha256(cert_der)
    thumbprint = cert.fingerprint(hashes.SHA1()).hex().upper()
    expected_thumbprint = payload.get("certificate_ref", "").rsplit(":", 1)[-1].upper()
    if cert_hash != payload.get("certificate_der_sha256") or thumbprint != expected_thumbprint:
        raise ValueError("CONSTITUENT_SIGNATURE_CERTIFICATE_MISMATCH")
    if not isinstance(cert.public_key(), rsa.RSAPublicKey) or cert.public_key().key_size < 3072:
        raise ValueError("CONSTITUENT_SIGNATURE_RSA_KEY_CONTRACT_INVALID")
    issued = datetime.fromisoformat(payload["issued_at_utc"].replace("Z", "+00:00"))
    expires = datetime.fromisoformat(payload["expires_at_utc"].replace("Z", "+00:00"))
    nonce = payload.get("signature_nonce")
    if (not isinstance(nonce, str) or len(nonce) != 64
            or any(ch not in "0123456789abcdef" for ch in nonce)):
        raise ValueError("CONSTITUENT_SIGNATURE_NONCE_INVALID")
    if (issued.tzinfo is None or expires.tzinfo is None or not issued < expires
            or expires - issued > timedelta(hours=24) or not issued <= current < expires
            or not cert.not_valid_before_utc <= issued < cert.not_valid_after_utc
            or not cert.not_valid_before_utc <= current < cert.not_valid_after_utc
            or expires > cert.not_valid_after_utc):
        raise ValueError("CONSTITUENT_SIGNATURE_EXPIRED_OR_OUTSIDE_CERT_VALIDITY")
    signing_bytes = base64.b64decode(dossier["signing_input_base64"], validate=True)
    expected_bytes = DOMAIN_PREFIX + canonical_json(payload)
    if signing_bytes != expected_bytes or sha256(signing_bytes) != dossier.get("signing_input_sha256"):
        raise ValueError("CONSTITUENT_SIGNATURE_SIGNING_INPUT_MISMATCH")
    signature = base64.b64decode(response["signature_base64"], validate=True)
    try:
        cert.public_key().verify(signature, signing_bytes, padding.PKCS1v15(), hashes.SHA256())
    except Exception as exc:
        raise ValueError("CONSTITUENT_SIGNATURE_CRYPTOGRAPHIC_INVALID") from exc
    signature_hash = sha256(signature)
    consumed, replay_state = _consume_nonce(
        replay_db, payload=payload, signature_sha256=signature_hash,
        now=current, consume=consume_nonce)
    if not consumed:
        return {"schema": RECEIPT_SCHEMA, "status": "HOLD", "reason": replay_state,
                "cryptographic_signature_valid": True, "execution_authorized": False,
                "authorizing": False, "decision_authority": "KX108_ONLY"}
    receipt = _receipt_body(dossier=dossier, response=response,
                            declaration=declaration, verification_time=current)
    receipt["nonce_state"] = replay_state
    receipt["cryptographic_signature_valid"] = True
    receipt["receipt_sha256"] = sha256(canonical_json(receipt))
    if expected_receipt is not None:
        supplied = dict(expected_receipt)
        supplied_hash = supplied.pop("receipt_sha256", None)
        if (supplied_hash != sha256(canonical_json(supplied))
                or any(expected_receipt.get(key) != receipt.get(key) for key in (
                    "schema", "status", "declaration_payload_sha256", "constitution_ref",
                    "constitution_file_sha256", "certificate_der_sha256", "constituent_scope",
                    "signature_nonce", "signature_sha256", "dossier_sha256", "response_sha256",
                    "cryptographic_signature_valid"))):
            return {"schema": RECEIPT_SCHEMA, "status": "HOLD",
                    "reason": "CONSTITUENT_SIGNATURE_RECEIPT_BINDING_MISMATCH",
                    "cryptographic_signature_valid": True, "execution_authorized": False,
                    "authorizing": False, "decision_authority": "KX108_ONLY"}
    return receipt
