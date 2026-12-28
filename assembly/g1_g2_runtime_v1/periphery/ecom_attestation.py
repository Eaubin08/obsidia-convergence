"""
Ecom Upstream Attestation & Qualification Module (Phase E3).

Establishes the cryptographic and temporal trust boundary:
Authorized Ingestion Source -> Attestation Token -> Runtime Verification -> EcomState

Ensures that no Ecom data can reach ALLOW without a verified, fresh, non-replayed
cryptographic attestation from an authorized ingestion gateway.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import math
import os
import secrets
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional, Set

from periphery.world_calls.ticket_store import FileLock

_REPO_ROOT = Path(__file__).resolve().parents[1]
_DEFAULT_ECOM_NONCE_STORE = str(_REPO_ROOT / "audit" / "ecom_consumed_nonces.jsonl")

AUTHORIZED_ECOM_SOURCES: Set[str] = {
    "pos_gateway_alpha",
    "merchant_feed_verified",
    "shopify_connector_v1",
}

DEFAULT_MAX_STALENESS_S: float = 300.0

# The current host key registry maps a source to one secret, not a versioned
# key identity. Never let a signed packet choose an arbitrary alias for it.
SOURCE_ONLY_KEY_ID = "k1"
SOURCE_ONLY_KEY_VERSION = "1.0"

ECOM_BUSINESS_METRIC_NAMES = (
    "traffic_quality",
    "basket_intent_score",
    "stock_ok",
    "margin_rate",
    "roas",
    "customer_trust",
    "conversion_readiness",
    "fulfillment_risk",
    "intent_conflict_score",
    "checkout_friction_score",
    "merchant_policy_score",
    "order_value",
    "x108_compliance_rate",
)

_DEFAULT_ECOM_REVOCATION_STORE = str(_REPO_ROOT / "audit" / "ecom_key_revocations.jsonl")

_ECOM_KEY_REGISTRY: Dict[str, bytes] = {}
_REVOKED_KEYS: Set[str] = set()


class RevocationStoreCorruptedError(RuntimeError):
    """Raised when the persistent key revocation log is unreadable, malformed, or corrupt."""
    pass


def load_ecom_revocations(store_path: Optional[str] = None) -> Set[str]:
    """
    Loads all revoked key identifiers from the persistent append-only JSONL log.
    Strict fail-closed: if any line is malformed, truncated, or has an invalid schema,
    raises RevocationStoreCorruptedError.
    """
    path = store_path or _DEFAULT_ECOM_REVOCATION_STORE
    if not os.path.isfile(path) or os.path.islink(path):
        raise RevocationStoreCorruptedError("REVOCATION_STORE_MISSING_OR_UNSAFE")

    revoked_set: Set[str] = set()
    try:
        with open(path, "r", encoding="utf-8") as fh:
            line_idx = 0
            for line in fh:
                line_idx += 1
                stripped = line.strip()
                if not stripped or not line.endswith("\n"):
                    raise RevocationStoreCorruptedError(f"EMPTY_OR_TRUNCATED_LINE:{line_idx}")
                try:
                    data = json.loads(stripped)
                except Exception as exc:
                    raise RevocationStoreCorruptedError(f"MALFORMED_OR_TRUNCATED_REVOCATION_LINE:{line_idx}:{exc}")

                if not isinstance(data, dict):
                    raise RevocationStoreCorruptedError(f"INVALID_REVOCATION_SCHEMA_NOT_DICT:{line_idx}")

                src = data.get("source_id")
                k_id = data.get("key_id")
                rev_id = data.get("revocation_id")
                rev_at = data.get("revoked_at")

                if not (isinstance(src, str) and src.strip()):
                    raise RevocationStoreCorruptedError(f"INVALID_SOURCE_ID_FIELD:{line_idx}")
                if not (isinstance(rev_id, str) and rev_id.strip()):
                    raise RevocationStoreCorruptedError(f"INVALID_REVOCATION_ID_FIELD:{line_idx}")
                if not _finite_number(rev_at) or rev_at <= 0:
                    raise RevocationStoreCorruptedError(f"INVALID_REVOKED_AT_FIELD:{line_idx}")

                if k_id and isinstance(k_id, str) and k_id != "*":
                    revoked_set.add(f"{src}:{k_id}")
                else:
                    revoked_set.add(src)
    except OSError as io_exc:
        raise RevocationStoreCorruptedError(f"REVOCATION_STORE_READ_IO_ERROR:{io_exc}")

    return revoked_set


def is_ecom_source_key_revoked(
    source_id: str,
    key_id: Optional[str] = None,
    store_path: Optional[str] = None,
) -> tuple[bool, Optional[str]]:
    """
    Checks whether a source key has been revoked.
    Returns (is_revoked, error_if_any).
    Strict fail-closed: if the revocation store is unreadable or corrupt,
    returns (True, error_reason) so that no unverified key can be used.
    """
    # 1. Ephemeral in-memory revocations (e.g. per-test overrides)
    if source_id in _REVOKED_KEYS:
        return True, "REVOKED_IN_MEMORY"
    if key_id and f"{source_id}:{key_id}" in _REVOKED_KEYS:
        return True, "REVOKED_IN_MEMORY"

    # 2. Persistent on-disk revocations
    try:
        persisted = load_ecom_revocations(store_path)
        if source_id in persisted:
            return True, f"REVOKED_PERSISTENT:{source_id}"
        if key_id and f"{source_id}:{key_id}" in persisted:
            return True, f"REVOKED_PERSISTENT:{source_id}:{key_id}"
        return False, None
    except RevocationStoreCorruptedError as c_err:
        return True, f"REVOCATION_STORE_CORRUPTED:{c_err}"
    except Exception as exc:
        return True, f"REVOCATION_STORE_READ_FAILED:{exc}"


def revoke_ecom_source_key(
    source_id: str,
    key_id: Optional[str] = None,
    reason: str = "administrative_revocation",
    store_path: Optional[str] = None,
) -> bool:
    """
    Persistently and durably revokes a source key in the append-only JSONL log.
    Enforces FileLock, atomic append, flush(), and os.fsync().
    NEVER writes secret keys to the revocation log.
    Returns True ONLY after durable physical persistence.
    """
    if not source_id:
        return False
    path = store_path or _DEFAULT_ECOM_REVOCATION_STORE
    if not os.path.isfile(path) or os.path.islink(path):
        return False
    lock_path = path + ".lock"

    entry = {
        "revocation_id": f"cclrev-ecom-{secrets.token_hex(16)}",
        "source_id": source_id,
        "key_id": key_id or "*",
        "reason": reason[:400],
        "revoked_at": time.time(),
    }
    line = json.dumps(entry, ensure_ascii=False) + "\n"

    try:
        with FileLock(lock_path):
            load_ecom_revocations(path)
            with open(path, "r+", encoding="utf-8") as fh:
                fh.seek(0, os.SEEK_END)
                fh.write(line)
                fh.flush()
                os.fsync(fh.fileno())

        if key_id and key_id != "*":
            _REVOKED_KEYS.add(f"{source_id}:{key_id}")
        else:
            _REVOKED_KEYS.add(source_id)
        return True
    except Exception:
        return False


def get_ecom_source_key(
    source_id: str,
    key_id: Optional[str] = None,
    revocation_store_path: Optional[str] = None,
) -> Optional[bytes]:
    """
    Retrieves secret key for an authorized Ecom ingestion source.
    Production: Loaded exclusively from environment variable OBSIDIA_ECOM_KEY_<SOURCE_ID>.
    Tests / Ingestion Providers: Registered explicitly via register_ecom_source_key.
    Any missing or revoked key returns None (fail-closed, no hardcoded defaults).
    """
    revoked, rev_err = is_ecom_source_key_revoked(source_id, key_id, store_path=revocation_store_path)
    if revoked:
        return None

    env_var = f"OBSIDIA_ECOM_KEY_{source_id.upper().replace('-', '_')}"
    env_val = os.environ.get(env_var)
    if env_val:
        return env_val.encode("utf-8")
    return _ECOM_KEY_REGISTRY.get(source_id)


def register_ecom_source_key(source_id: str, key_bytes: bytes) -> None:
    """Registers key explicitly for testing or authorized provider bootstrap."""
    _ECOM_KEY_REGISTRY[source_id] = key_bytes


def clear_ecom_key_registry() -> None:
    """Clears all in-memory keys and ephemeral revocation state (for strict test isolation)."""
    _ECOM_KEY_REGISTRY.clear()
    _REVOKED_KEYS.clear()


# ── Attestation Data Model ───────────────────────────────────────────────────


@dataclass(frozen=True)
class EcomSourceAttestation:
    """
    Cryptographic proof binding an evaluated EcomState to an authorized upstream source.
    """
    source_id: str
    source_channel: str
    domain: str
    session_id: str
    measure_id: str
    observed_at_utc: float
    nonce: str
    payload_digest: str
    source_signature: str
    key_id: str = "k1"
    key_version: str = "1.0"
    max_staleness_s: float = DEFAULT_MAX_STALENESS_S
    verification_status: str = "UNVERIFIED"  # "UNVERIFIED" | "VERIFIED" | "STALE" | "INVALID"
    verification_reason: str = ""

    def is_fresh(self, current_time: float) -> bool:
        if not _finite_number(current_time) or not _finite_number(self.observed_at_utc) or not _valid_staleness(self.max_staleness_s):
            return False
        age = current_time - self.observed_at_utc
        # Clock skew tolerance of 5 seconds into the future
        if age < -5.0:
            return False
        return age <= self.max_staleness_s

    def compute_attestation_digest(self) -> str:
        return hashlib.sha256(_signed_body(self.source_id, self.source_channel, self.domain, self.session_id, self.measure_id, self.nonce, self.observed_at_utc, self.payload_digest, self.key_id, self.key_version, self.max_staleness_s)).hexdigest()


# ── Canonical Payload Digest & Signature ─────────────────────────────────────


def extract_ecom_metrics(state_or_dict: Any) -> Dict[str, Any]:
    """Extracts the 13 canonical business metrics from an EcomState or dict."""
    if isinstance(state_or_dict, dict):
        return {
            k: state_or_dict[k]
            for k in ECOM_BUSINESS_METRIC_NAMES
            if k in state_or_dict and state_or_dict[k] is not None
        }
    metrics = {}
    for k in ECOM_BUSINESS_METRIC_NAMES:
        val = getattr(state_or_dict, k, None)
        # Exclude SmartAttribute list substitutions
        if val is not None and not isinstance(val, list):
            metrics[k] = val
    return metrics


def compute_ecom_payload_digest(metrics: Dict[str, Any]) -> str:
    """Canonical deterministic SHA-256 digest over the 13 Ecom metrics."""
    # Ensure keys are present and canonical JSON formatting
    if not isinstance(metrics, dict) or any(type(k) is not str or k not in ECOM_BUSINESS_METRIC_NAMES for k in metrics):
        raise ValueError("INVALID_ECOM_METRIC_NAMES")
    if any(not (type(v) is bool or _finite_number(v)) for v in metrics.values()):
        raise ValueError("INVALID_ECOM_METRIC_VALUE")
    canonical = json.dumps(metrics, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


# V2 deliberately rejects legacy V1 signatures: no implicit upgrade.
ECOM_ATTESTATION_SIGNATURE_PROFILE = "OBSIDIA_ECOM_ATTESTATION_V2"


def _finite_number(value):
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except (OverflowError, TypeError):
        return False


def _valid_staleness(value):
    # Conservative candidate ceiling; not a new operational authorization.
    return _finite_number(value) and 0 < value <= DEFAULT_MAX_STALENESS_S


def _signed_body(source_id, source_channel, domain, session_id, measure_id,
                 nonce, observed_at, digest, key_id, key_version, max_staleness):
    strings = (source_id, source_channel, domain, session_id, measure_id,
               nonce, digest, key_id, key_version)
    if not all(type(v) is str and v.strip() for v in strings):
        raise ValueError("INVALID_ATTESTATION_STRING")
    if not _finite_number(observed_at) or observed_at <= 0 or not _valid_staleness(max_staleness):
        raise ValueError("INVALID_ATTESTATION_TIME")
    return (ECOM_ATTESTATION_SIGNATURE_PROFILE.encode("ascii") + b"\x00" +
            json.dumps([*strings, float(observed_at), float(max_staleness)],
                       ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8"))


def sign_ecom_attestation(
    source_id: str,
    source_channel: str,
    session_id: str,
    metrics: Dict[str, Any],
    secret_key: Optional[bytes] = None,
    measure_id: Optional[str] = None,
    nonce: Optional[str] = None,
    observed_at_utc: Optional[float] = None,
    max_staleness_s: float = DEFAULT_MAX_STALENESS_S,
    key_id: str = "k1",
    key_version: str = "1.0",
) -> EcomSourceAttestation:
    """
    Creates and signs an upstream source attestation for Ecom metrics.
    """
    if key_id != SOURCE_ONLY_KEY_ID or key_version != SOURCE_ONLY_KEY_VERSION:
        raise ValueError("VERSIONED_KEY_PROFILE_NOT_CONFIGURED")
    key = secret_key or get_ecom_source_key(source_id, key_id=key_id)
    if not key:
        raise ValueError(f"No key registered for source '{source_id}'")

    m_id = measure_id or f"meas-{secrets.token_hex(8)}"
    n = nonce or secrets.token_hex(16)
    t = observed_at_utc if observed_at_utc is not None else time.time()
    digest = compute_ecom_payload_digest(metrics)

    body = _signed_body(source_id, source_channel, "ecom", session_id, m_id, n, t, digest, key_id, key_version, max_staleness_s)
    sig = hmac.new(key, body, hashlib.sha256).hexdigest()

    return EcomSourceAttestation(
        source_id=source_id,
        source_channel=source_channel,
        domain="ecom",
        session_id=session_id,
        measure_id=m_id,
        observed_at_utc=t,
        nonce=n,
        payload_digest=digest,
        source_signature=sig,
        key_id=key_id,
        key_version=key_version,
        max_staleness_s=max_staleness_s,
        verification_status="UNVERIFIED",
    )


# ── Persistent Nonce Store (Anti-Replay) ─────────────────────────────────────


class NonceStoreCorruptedError(RuntimeError):
    """Raised when the persistent nonce storage is unreadable, malformed, or corrupt."""
    pass


def load_ecom_consumed_nonces(store_path: Optional[str] = None) -> Dict[str, Dict[str, Any]]:
    """
    Loads all consumed nonces from the persistent JSONL store.
    Strict fail-closed: if the store cannot be read, contains malformed JSON,
    truncated lines, or an invalid nonce entry schema, raises NonceStoreCorruptedError.
    Never ignores corrupt lines.
    """
    path = store_path or _DEFAULT_ECOM_NONCE_STORE
    if not os.path.isfile(path) or os.path.islink(path):
        raise NonceStoreCorruptedError("NONCE_STORE_MISSING_OR_UNSAFE")

    records = {}
    try:
        with open(path, "r", encoding="utf-8") as fh:
            line_idx = 0
            for line in fh:
                line_idx += 1
                stripped = line.strip()
                if not stripped or not line.endswith("\n"):
                    raise NonceStoreCorruptedError(f"EMPTY_OR_TRUNCATED_LINE:{line_idx}")
                try:
                    data = json.loads(stripped)
                except Exception as exc:
                    raise NonceStoreCorruptedError(f"MALFORMED_OR_TRUNCATED_JSON_LINE:{line_idx}:{exc}")

                if not isinstance(data, dict):
                    raise NonceStoreCorruptedError(f"INVALID_NONCE_SCHEMA_NOT_DICT:{line_idx}")

                n = data.get("nonce")
                sess = data.get("session_id")
                src = data.get("source_id")
                consumed_at = data.get("consumed_at")

                if not (isinstance(n, str) and n.strip()):
                    raise NonceStoreCorruptedError(f"INVALID_NONCE_FIELD:{line_idx}")
                if not (isinstance(sess, str) and sess.strip()):
                    raise NonceStoreCorruptedError(f"INVALID_SESSION_ID_FIELD:{line_idx}")
                if not (isinstance(src, str) and src.strip()):
                    raise NonceStoreCorruptedError(f"INVALID_SOURCE_ID_FIELD:{line_idx}")
                if not _finite_number(consumed_at) or consumed_at <= 0:
                    raise NonceStoreCorruptedError(f"INVALID_CONSUMED_AT_FIELD:{line_idx}")

                if n in records:
                    raise NonceStoreCorruptedError(f"DUPLICATE_NONCE:{line_idx}")
                records[n] = data
    except OSError as io_exc:
        raise NonceStoreCorruptedError(f"NONCE_STORE_READ_IO_ERROR:{io_exc}")

    return records


def is_ecom_nonce_consumed(nonce: str, store_path: Optional[str] = None) -> tuple[bool, Optional[str]]:
    """
    Checks if a nonce is already consumed or if the store is untrusted/corrupt.
    Returns (is_consumed_or_untrusted, error_reason).
    Fail-closed: if the store is corrupted, returns (True, error_reason).
    """
    if not nonce:
        return True, "NONCE_EMPTY"
    try:
        records = load_ecom_consumed_nonces(store_path)
        if nonce in records:
            return True, None
        return False, None
    except NonceStoreCorruptedError as err:
        return True, str(err)
    except Exception as exc:
        return True, f"UNEXPECTED_STORE_ERROR:{exc}"


def consume_ecom_nonce(
    nonce: str,
    session_id: str,
    source_id: str,
    store_path: Optional[str] = None,
) -> bool:
    """
    Atomically and durably consumes an attestation nonce in persistent storage.
    Enforces exclusive FileLock, verification of existing nonces, atomic append,
    flush(), and os.fsync().
    Fails closed: if the store is corrupted, returns False WITHOUT modifying,
    truncating, or overwriting existing data.
    """
    if not nonce:
        return False
    path = store_path or _DEFAULT_ECOM_NONCE_STORE
    if not os.path.isfile(path) or os.path.islink(path):
        return False
    lock_path = path + ".lock"

    try:
        with FileLock(lock_path):
            try:
                records = load_ecom_consumed_nonces(path)
            except NonceStoreCorruptedError:
                # Store is corrupt: preserve file intact, fail-closed without writing!
                return False

            if nonce in records:
                return False  # Already consumed (replay detected)

            entry = {
                "nonce": nonce,
                "session_id": session_id,
                "source_id": source_id,
                "consumed_at": time.time(),
            }
            line = json.dumps(entry, ensure_ascii=False) + "\n"
            with open(path, "r+", encoding="utf-8") as fh:
                fh.seek(0, os.SEEK_END)
                fh.write(line)
                fh.flush()
                os.fsync(fh.fileno())  # Durable write to physical disk
            return True
    except Exception:
        return False


# ── Verification Core ────────────────────────────────────────────────────────


def verify_ecom_attestation(
    attestation: Optional[EcomSourceAttestation],
    metrics: Dict[str, Any],
    session_id: str,
    nonce_store_path: Optional[str] = None,
    revocation_store_path: Optional[str] = None,
    current_time: Optional[float] = None,
    consume_nonce: bool = True,
) -> tuple[str, str, Optional[float]]:
    """
    Verifies upstream source attestation against the 5 epistemic states:
    Returns (status, reason, calculated_age_s).
    """
    if attestation is None:
        return "PRESENT_UNVERIFIED", "NO_UPSTREAM_ATTESTATION", None

    if type(attestation) is not EcomSourceAttestation:
        return "INVALID", "ATTESTATION_TYPE_INVALID", None

    if getattr(attestation, "domain", None) != "ecom":
        return "INVALID", f"DOMAIN_MISMATCH:{getattr(attestation, 'domain', None)}", None

    if getattr(attestation, "session_id", None) != session_id:
        return "INVALID", f"SESSION_MISMATCH:{getattr(attestation, 'session_id', None)}!={session_id}", None

    source_id = getattr(attestation, "source_id", None)
    if type(source_id) is not str or source_id not in AUTHORIZED_ECOM_SOURCES:
        return "INVALID", f"UNAUTHORIZED_SOURCE:{source_id}", None

    k_id = getattr(attestation, "key_id", "k1")
    if type(k_id) is not str or not k_id.strip():
        return "INVALID", "KEY_ID_INVALID", None
    if k_id != SOURCE_ONLY_KEY_ID or attestation.key_version != SOURCE_ONLY_KEY_VERSION:
        return "INVALID", "VERSIONED_KEY_PROFILE_NOT_CONFIGURED", None

    # 1. Check persistent revocation registry (Strict fail-closed)
    is_rev, rev_err = is_ecom_source_key_revoked(source_id, k_id, store_path=revocation_store_path)
    if rev_err:
        return "INVALID", f"REVOCATION_STORE_CORRUPTED:{rev_err}", None
    if is_rev:
        return "INVALID", f"SOURCE_KEY_REVOKED:{source_id}:{k_id}", None

    key = get_ecom_source_key(source_id, key_id=k_id, revocation_store_path=revocation_store_path)
    if not key:
        return "INVALID", f"SOURCE_KEY_MISSING_OR_REVOKED:{source_id}", None

    # 2. Payload Digest match
    try:
        expected_digest = compute_ecom_payload_digest(metrics)
    except (ValueError, TypeError, OverflowError):
        return "INVALID", "PAYLOAD_METRICS_INVALID", None
    if getattr(attestation, "payload_digest", None) != expected_digest:
        return "INVALID", "PAYLOAD_DIGEST_MISMATCH", None

    # 3. Cryptographic signature match
    m_id = getattr(attestation, "measure_id", "")
    n = getattr(attestation, "nonce", "")
    t = getattr(attestation, "observed_at_utc", 0.0)
    k_ver = getattr(attestation, "key_version", "1.0")

    try:
        body = _signed_body(source_id, attestation.source_channel, "ecom", session_id, m_id, n, t, expected_digest, k_id, k_ver, attestation.max_staleness_s)
        signature = attestation.source_signature
        if type(signature) is not str or len(signature) != 64 or not signature.isascii():
            raise ValueError("INVALID_SIGNATURE_FORMAT")
    except (ValueError, TypeError, UnicodeError, OverflowError):
        return "INVALID", "ATTESTATION_SIGNED_FIELDS_INVALID", None
    expected_sig = hmac.new(key, body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected_sig):
        return "INVALID", "SIGNATURE_VERIFICATION_FAILED", None

    now = current_time if current_time is not None else time.time()
    if not _finite_number(now) or now <= 0:
        return "INVALID", "INVALID_CLOCK", None
    age_s = now - t

    # 4. Clock skew into future beyond 5.0 seconds is invalid
    if age_s < -5.0:
        return "INVALID", f"FUTURE_TIMESTAMP_DETECTED:age={age_s:.1f}s", age_s

    # 5. Freshness
    max_stale = getattr(attestation, "max_staleness_s", DEFAULT_MAX_STALENESS_S)
    if age_s > max_stale:
        return "STALE", f"MEASURE_STALE_AGE_{age_s:.1f}s_EXCEEDS_{max_stale}s", age_s

    # 6. Nonce store integrity & anti-replay check
    is_consumed, nonce_err = is_ecom_nonce_consumed(n, nonce_store_path)
    if nonce_err:
        return "INVALID", f"NONCE_STORE_CORRUPTED:{nonce_err}", age_s
    if is_consumed:
        return "INVALID", f"REPLAY_NONCE_DETECTED:{n}", age_s

    # 7. Consume nonce
    if consume_nonce:
        consumed_ok = consume_ecom_nonce(n, session_id, source_id, nonce_store_path)
        if not consumed_ok:
            return "INVALID", f"NONCE_PERSISTENCE_FAILED:{n}", age_s

    else:
        return "PRESENT_UNVERIFIED", "DIAGNOSTIC_NON_CONSUMING", max(0.0, age_s)
    return "VERIFIED", "ATTESTATION_VALID", max(0.0, age_s)


def get_or_verify_state_attestation(
    state: Any, *, nonce_store_path: Optional[str] = None,
    revocation_store_path: Optional[str] = None,
) -> tuple[str, str, Optional[float]]:
    """Never trust state caches or state-selected paths. One call = one admission.

    Callers that need to share a verified result across multiple agents require
    a separate scoped evaluation contract; do not silently reuse a nonce.
    """
    attestation = getattr(state, "attestation", None)
    if attestation is None or type(attestation).__name__ == "SmartAttribute":
        return "PRESENT_UNVERIFIED", "NO_UPSTREAM_ATTESTATION", None
    if nonce_store_path is None or revocation_store_path is None:
        return "PRESENT_UNVERIFIED", "ECOM_HOST_STORES_NOT_CONFIGURED", None
    session_id = getattr(state, "session_id", None)
    if type(session_id) is not str or not session_id.strip():
        return "INVALID", "SESSION_INVALID", None
    return verify_ecom_attestation(
        attestation, extract_ecom_metrics(state), session_id,
        nonce_store_path=nonce_store_path, revocation_store_path=revocation_store_path,
        consume_nonce=True,
    )
