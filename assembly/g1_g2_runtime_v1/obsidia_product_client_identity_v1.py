"""BUILD06 isolated synthetic client identity and in-memory session helpers.

This module accepts only explicitly enabled qualification-lab proofs. It does
not identify a civil person, recognize an external issuer, create permissions,
or persist credentials/sessions. Ed25519 operations are provided by the
installed ``cryptography`` package; no cryptographic primitive is implemented
here.
"""
from __future__ import annotations

import base64
import hashlib
import json
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

try:
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import (
        Ed25519PrivateKey,
        Ed25519PublicKey,
    )
except ImportError as exc:  # no crypto fallback
    raise RuntimeError("BUILD06_CRYPTOGRAPHY_DEPENDENCY_REQUIRED") from exc

TRUST_SCHEMA = "P1_BUILD06_LAB_IDENTITY_TRUST_V1"
CREDENTIAL_SCHEMA = "P1_BUILD06_LAB_IDENTITY_CREDENTIAL_V1"
PROOF_SCHEMA = "P1_BUILD06_LAB_IDENTITY_PROOF_V1"
REVOCATION_SCHEMA = "P1_BUILD06_LAB_REVOCATION_SNAPSHOT_V1"
LAB_CONTEXT = "P1_BUILD06_SYNTHETIC_QUALIFICATION_ONLY"
_TRUST_FIELDS = {"schema", "environment", "issuer_ref", "issuer_public_key_b64", "production_trust"}
_CREDENTIAL_FIELDS = {
    "schema", "issuer_ref", "principal_ref", "identity_ref", "principal_kind", "principal_public_key_b64",
    "organization_refs", "actor_bindings", "audience", "issued_utc", "expires_utc", "lab_context",
}
_PROOF_FIELDS = {
    "schema", "credential", "credential_signature_b64", "organization_ref", "audience",
    "challenge", "proved_utc", "proof_signature_b64",
}
_REVOCATION_FIELDS = {
    "schema", "issuer_ref", "issued_utc", "expires_utc", "revoked_principal_refs", "signature_b64",
}


class IdentityInputError(ValueError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def canonical_bytes(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def _unb64(value: Any) -> bytes:
    if type(value) is not str or len(value) > 32768:
        raise ValueError("BASE64_FIELD_INVALID")
    raw = base64.b64decode(value, validate=True)
    if _b64(raw) != value:
        raise ValueError("BASE64_FIELD_NONCANONICAL")
    return raw


def _time(value: Any) -> datetime | None:
    if type(value) is not str:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, OverflowError):
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return None
    return parsed.astimezone(timezone.utc)


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _public_bytes(key: Ed25519PublicKey) -> bytes:
    return key.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)


def _verify(public_key_b64: str, message: bytes, signature_b64: str) -> bool:
    try:
        key = Ed25519PublicKey.from_public_bytes(_unb64(public_key_b64))
        key.verify(_unb64(signature_b64), message)
        return True
    except (ValueError, TypeError, InvalidSignature):
        return False


class SyntheticLabIdentityProvider:
    """Ephemeral test fixture issuer; keys live only in this Python process."""

    def __init__(self, issuer_ref: str = "lab:build06-ephemeral-issuer") -> None:
        if not issuer_ref.startswith("lab:"):
            raise ValueError("LAB_ISSUER_REFERENCE_REQUIRED")
        self.issuer_ref = issuer_ref
        self._issuer_key = Ed25519PrivateKey.generate()
        self._subject_keys: dict[str, Ed25519PrivateKey] = {}

    def trust_context(self) -> dict[str, Any]:
        return {
            "schema": TRUST_SCHEMA,
            "environment": LAB_CONTEXT,
            "issuer_ref": self.issuer_ref,
            "issuer_public_key_b64": _b64(_public_bytes(self._issuer_key.public_key())),
            "production_trust": False,
        }

    def issue(
        self, *, principal_ref: str, principal_kind: str,
        organization_refs: list[str], actor_bindings: list[dict[str, str]],
        audience: str, issued_utc: str, expires_utc: str,
        challenge: str | None = None, proof_organization_ref: str | None = None,
    ) -> dict[str, Any]:
        if not principal_ref.startswith("principal:") or not organization_refs:
            raise ValueError("SYNTHETIC_PRINCIPAL_FIELDS_INVALID")
        subject = Ed25519PrivateKey.generate()
        self._subject_keys[principal_ref] = subject
        public = _b64(_public_bytes(subject.public_key()))
        credential = {
            "schema": CREDENTIAL_SCHEMA,
            "issuer_ref": self.issuer_ref,
            "principal_ref": principal_ref,
            "identity_ref": principal_ref.removeprefix("principal:"),
            "principal_kind": principal_kind,
            "principal_public_key_b64": public,
            "organization_refs": sorted(set(organization_refs)),
            "actor_bindings": sorted(actor_bindings, key=lambda x: (x["organization_ref"], x["actor_ref"])),
            "audience": audience,
            "issued_utc": issued_utc,
            "expires_utc": expires_utc,
            "lab_context": LAB_CONTEXT,
        }
        if set(credential) != _CREDENTIAL_FIELDS:
            raise ValueError("SYNTHETIC_CREDENTIAL_FIELDS_INVALID")
        credential_signature = _b64(self._issuer_key.sign(canonical_bytes(credential)))
        selected_org = proof_organization_ref or organization_refs[0]
        nonce = challenge or secrets.token_urlsafe(24)
        proof_time = issued_utc
        signed = {
            "credential_sha256": hashlib.sha256(canonical_bytes(credential)).hexdigest(),
            "organization_ref": selected_org,
            "audience": audience,
            "challenge": nonce,
            "proved_utc": proof_time,
        }
        return {
            "schema": PROOF_SCHEMA,
            "credential": credential,
            "credential_signature_b64": credential_signature,
            "organization_ref": selected_org,
            "audience": audience,
            "challenge": nonce,
            "proved_utc": proof_time,
            "proof_signature_b64": _b64(subject.sign(canonical_bytes(signed))),
        }

    def revocation_snapshot(
        self, *, revoked_principal_refs: list[str], issued_utc: str, expires_utc: str,
    ) -> dict[str, Any]:
        body = {
            "schema": REVOCATION_SCHEMA,
            "issuer_ref": self.issuer_ref,
            "issued_utc": issued_utc,
            "expires_utc": expires_utc,
            "revoked_principal_refs": sorted(set(revoked_principal_refs)),
        }
        return {**body, "signature_b64": _b64(self._issuer_key.sign(canonical_bytes(body)))}


def verify_lab_identity(
    proof: Any, trust_context: Any, revocation_snapshot: Any, *,
    reference_time_utc: str, qualification_mode: bool,
) -> dict[str, Any]:
    """Verify lab issuer assertion and subject proof, never external identity."""
    base = {
        "schema": "P1_BUILD06_IDENTITY_VERIFICATION_V1",
        "identity_status": "UNKNOWN_IDENTITY",
        "lab_identity_authenticated": False,
        "externally_verified_identity": False,
        "issuer_recognized": False,
        "revocation_current": False,
        "authority_granted": False,
        "permission_granted": False,
        "execution_authorized": False,
    }
    if qualification_mode is not True:
        return {**base, "identity_status": "LAB_PROOF_OUTSIDE_QUALIFICATION_CONTEXT", "reason": "LAB_MODE_REQUIRED"}
    now = _time(reference_time_utc)
    if now is None:
        return {**base, "identity_status": "INVALID_IDENTITY", "reason": "REFERENCE_TIME_INVALID"}
    if type(trust_context) is not dict or set(trust_context) != _TRUST_FIELDS:
        return {**base, "identity_status": "UNTRUSTED_ISSUER", "reason": "LAB_TRUST_CONTEXT_INVALID"}
    if (trust_context.get("schema") != TRUST_SCHEMA or trust_context.get("environment") != LAB_CONTEXT
            or trust_context.get("production_trust") is not False
            or not str(trust_context.get("issuer_ref", "")).startswith("lab:")):
        return {**base, "identity_status": "UNTRUSTED_ISSUER", "reason": "LAB_ISSUER_NOT_ALLOWED"}
    if proof is None:
        return {**base, "identity_status": "UNKNOWN_IDENTITY", "reason": "IDENTITY_PROOF_MISSING"}
    if type(proof) is not dict or set(proof) != _PROOF_FIELDS:
        return {**base, "identity_status": "INVALID_IDENTITY", "reason": "IDENTITY_PROOF_FIELDS_INVALID"}
    credential = proof.get("credential")
    if type(credential) is not dict or set(credential) != _CREDENTIAL_FIELDS:
        return {**base, "identity_status": "INVALID_IDENTITY", "reason": "CREDENTIAL_FIELDS_INVALID"}
    issuer_ref = trust_context["issuer_ref"]
    if credential.get("issuer_ref") != issuer_ref:
        return {**base, "identity_status": "UNTRUSTED_ISSUER", "reason": "ISSUER_REFERENCE_MISMATCH"}
    if credential.get("schema") != CREDENTIAL_SCHEMA or credential.get("lab_context") != LAB_CONTEXT:
        return {**base, "identity_status": "INVALID_IDENTITY", "reason": "CREDENTIAL_CONTEXT_INVALID"}
    if not _verify(trust_context["issuer_public_key_b64"], canonical_bytes(credential), proof.get("credential_signature_b64")):
        return {**base, "identity_status": "INVALID_IDENTITY", "reason": "ISSUER_SIGNATURE_INVALID"}
    if (type(credential.get("organization_refs")) is not list
            or type(credential.get("actor_bindings")) is not list
            or any(type(x) is not dict or set(x) != {"organization_ref", "actor_ref", "identity_ref"}
                   for x in credential.get("actor_bindings", []))):
        return {**base, "identity_status": "INVALID_IDENTITY", "reason": "IDENTITY_BINDINGS_INVALID"}
    issued, expires, proved = (_time(credential.get("issued_utc")), _time(credential.get("expires_utc")), _time(proof.get("proved_utc")))
    if issued is None or expires is None or expires <= issued or proved is None:
        return {**base, "identity_status": "INVALID_IDENTITY", "reason": "IDENTITY_TIME_WINDOW_INVALID"}
    if now >= expires:
        return {**base, "identity_status": "EXPIRED_IDENTITY", "reason": "IDENTITY_CREDENTIAL_EXPIRED", "expires_utc": _iso(expires)}
    if now < issued or proved < issued or proved > now:
        return {**base, "identity_status": "INVALID_IDENTITY", "reason": "IDENTITY_PROOF_TIME_INVALID"}
    audience = proof.get("audience")
    if type(audience) is not str or not audience or audience != credential.get("audience"):
        return {**base, "identity_status": "INVALID_IDENTITY", "reason": "IDENTITY_AUDIENCE_MISMATCH"}
    challenge = proof.get("challenge")
    if type(challenge) is not str or not 16 <= len(challenge) <= 256:
        return {**base, "identity_status": "INVALID_IDENTITY", "reason": "IDENTITY_CHALLENGE_INVALID"}
    signed = {
        "credential_sha256": hashlib.sha256(canonical_bytes(credential)).hexdigest(),
        "organization_ref": proof.get("organization_ref"),
        "audience": audience,
        "challenge": challenge,
        "proved_utc": proof.get("proved_utc"),
    }
    if not _verify(credential.get("principal_public_key_b64"), canonical_bytes(signed), proof.get("proof_signature_b64")):
        return {**base, "identity_status": "INVALID_IDENTITY", "reason": "SUBJECT_PROOF_INVALID"}
    rev = revocation_snapshot
    if type(rev) is not dict or set(rev) != _REVOCATION_FIELDS:
        return {**base, "identity_status": "UNKNOWN_IDENTITY", "reason": "CURRENT_REVOCATION_SNAPSHOT_REQUIRED"}
    rev_body = {k: v for k, v in rev.items() if k != "signature_b64"}
    rev_issued, rev_expires = _time(rev.get("issued_utc")), _time(rev.get("expires_utc"))
    if (rev.get("schema") != REVOCATION_SCHEMA or rev.get("issuer_ref") != issuer_ref
            or rev_issued is None or rev_expires is None or not rev_issued <= now < rev_expires
            or type(rev.get("revoked_principal_refs")) is not list
            or not _verify(trust_context["issuer_public_key_b64"], canonical_bytes(rev_body), rev.get("signature_b64"))):
        return {**base, "identity_status": "UNKNOWN_IDENTITY", "reason": "REVOCATION_SNAPSHOT_INVALID_OR_STALE"}
    principal = credential.get("principal_ref")
    if principal in rev["revoked_principal_refs"]:
        return {**base, "identity_status": "REVOKED_IDENTITY", "reason": "PRINCIPAL_REVOKED_IN_LAB_FIXTURE"}
    principal_ref = proof.get("organization_ref")
    if type(principal_ref) is not str or not principal_ref:
        return {**base, "identity_status": "INVALID_IDENTITY", "reason": "PROOF_ORGANIZATION_REFERENCE_INVALID"}
    if credential.get("principal_kind") not in {"NATURAL_PERSON", "LEGAL_PERSON", "AI_AGENT", "SERVICE_ACCOUNT", "UNKNOWN"}:
        return {**base, "identity_status": "INVALID_IDENTITY", "reason": "PRINCIPAL_KIND_INVALID"}
    return {
        **base,
        "identity_status": "VERIFIED_LAB_IDENTITY",
        "lab_identity_authenticated": True,
        "issuer_recognized": True,
        "revocation_current": True,
        "principal_ref": principal,
        "identity_reference": credential["identity_ref"],
        "principal_kind": credential["principal_kind"],
        "organization_ref_in_proof": principal_ref,
        "organization_refs": sorted(set(credential["organization_refs"])),
        "actor_bindings": credential["actor_bindings"],
        "audience": audience,
        "expires_utc": _iso(expires),
        "challenge_sha256": hashlib.sha256(challenge.encode("utf-8")).hexdigest(),
        "proof_sha256": hashlib.sha256(canonical_bytes(proof)).hexdigest(),
        "trust_context": LAB_CONTEXT,
        "assertion_is_not_civil_identity": True,
    }


class InMemoryLabSessionStore:
    """Per-process test session state; no disk writes or bearer token export."""

    def __init__(self) -> None:
        self._sessions: dict[str, dict[str, Any]] = {}
        self._used_challenges: set[str] = set()

    def open_session(
        self, identity_result: dict[str, Any], *, requested_organization_ref: str,
        snapshot_reference: str, reference_time_utc: str, max_age_seconds: int = 900,
    ) -> dict[str, Any]:
        now = _time(reference_time_utc)
        if identity_result.get("identity_status") != "VERIFIED_LAB_IDENTITY" or now is None:
            return {"status": "HOLD", "reason": "VERIFIED_LAB_IDENTITY_AND_EXPLICIT_TIME_REQUIRED"}
        if identity_result.get("challenge_sha256") in self._used_challenges:
            return {"status": "HOLD", "reason": "IDENTITY_PROOF_REPLAYED"}
        org = identity_result.get("organization_ref_in_proof")
        if requested_organization_ref != org or org not in identity_result.get("organization_refs", []):
            return {"status": "HOLD", "reason": "ORGANIZATION_CONTEXT_MISMATCH"}
        if type(max_age_seconds) is not int or not 1 <= max_age_seconds <= 900:
            return {"status": "HOLD", "reason": "LAB_SESSION_DURATION_INVALID"}
        proof_expiry = _time(identity_result.get("expires_utc"))
        if proof_expiry is None or now >= proof_expiry:
            return {"status": "HOLD", "reason": "SESSION_EXPIRED"}
        session_ref = "lab-session:" + secrets.token_hex(16)
        expires = min(now + timedelta(seconds=max_age_seconds), proof_expiry)
        session = {
            "session_ref": session_ref,
            "principal_ref": identity_result["principal_ref"],
            "identity_reference": identity_result.get("identity_reference"),
            "organization_ref": org,
            "snapshot_reference": snapshot_reference,
            "created_utc": _iso(now),
            "expires_utc": _iso(expires),
            "challenge_sha256": identity_result["challenge_sha256"],
            "session_state": "ACTIVE_IN_MEMORY_LAB_ONLY",
            "consultation_scope": "SYNTHETIC_FIXTURE_READ_ONLY",
            "externally_authenticated": False,
            "permission_granted": False,
            "authority_granted": False,
            "execution_authorized": False,
        }
        self._sessions[session_ref] = session
        self._used_challenges.add(identity_result["challenge_sha256"])
        return {"status": "SESSION_OPEN_LAB_ONLY", "session": dict(session)}

    def inspect_session(
        self, session_ref: str, *, organization_ref: str, snapshot_reference: str,
        reference_time_utc: str,
    ) -> dict[str, Any]:
        session = self._sessions.get(session_ref)
        if session is None:
            return {"status": "SESSION_ABSENT", "reason": "SESSION_NOT_IN_THIS_PROCESS"}
        now, expiry = _time(reference_time_utc), _time(session["expires_utc"])
        if now is None:
            return {"status": "SESSION_INVALID", "reason": "REFERENCE_TIME_INVALID"}
        if session.get("session_state") == "INVALIDATED_IN_MEMORY":
            return {"status": "SESSION_INVALID", "reason": "SESSION_INVALIDATED"}
        if expiry is None or now >= expiry:
            return {"status": "SESSION_EXPIRED", "reason": "SESSION_DEADLINE_REACHED"}
        if session.get("organization_ref") != organization_ref:
            return {"status": "SESSION_INVALID", "reason": "SESSION_ORGANIZATION_MISMATCH"}
        if session.get("snapshot_reference") != snapshot_reference:
            return {"status": "SESSION_OBSOLETE", "reason": "SESSION_SNAPSHOT_CHANGED"}
        return {"status": "SESSION_ACTIVE_LAB_ONLY", "session": dict(session)}

    def invalidate(self, session_ref: str) -> bool:
        session = self._sessions.get(session_ref)
        if session is None:
            return False
        session["session_state"] = "INVALIDATED_IN_MEMORY"
        return True

