"""Candidate-only, evidence-bound Sigma RuleMeasurement channel for P1.

This module does not add rules to RULE_CONTRACT_REGISTRY, add votes to
DomainAggregate.agent_votes, or invoke KX108.  It produces auditable
observations and a Guard-side non-authorizing validation result.  An
independent signature verifier is deliberately required for qualification;
P1 currently has no connected verifier for these candidate measurements.
"""
from __future__ import annotations

from contextlib import closing
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
import base64
import hashlib
import json
import os
from pathlib import Path
import secrets
import sqlite3
import subprocess
from typing import Any, Callable, Iterable


MEASUREMENT_CHANNEL = "TOOLING_BUILD_RULE_MEASUREMENTS_CANDIDATE_V1"
DECISION_AUTHORITY = "KX108_ONLY"
PRODUCER_ID = "P1_NATIVE_PRE_GIT_OBSERVER_V1"


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _sha256(value: Any) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


class CandidateSQLiteNonceStore:
    """Atomic candidate ledger with a local hash/Merkle continuity journal.

    The local journal detects internal truncation, corruption and forks, but a
    restored whole-database image can restore the journal too. It is not an
    anti-rollback anchor; that requires an independent monotonic witness.
    """
    def __init__(self, path: str | Path, *, allowed_root: str | Path, existing_only: bool = False):
        root = Path(allowed_root).resolve()
        target = Path(path).resolve()
        try:
            target.relative_to(root)
        except ValueError as exc:
            raise ValueError("C132_CANDIDATE_REPLAY_STORE_OUTSIDE_ALLOWED_ROOT") from exc
        if target == root or target.suffix.lower() not in {".sqlite", ".sqlite3", ".db"}:
            raise ValueError("C132_CANDIDATE_REPLAY_DATABASE_REQUIRED")
        self.path = target
        self._existing_only = existing_only
        if existing_only:
            if not target.is_file():
                raise ValueError("C132_EXISTING_REPLAY_DATABASE_REQUIRED")
            with closing(self._connect()) as con, con:
                con.row_factory = sqlite3.Row
                objects = {(row[0], row[1]) for row in con.execute(
                    "SELECT type,name FROM sqlite_master")}
                required = {("table", name) for name in (
                    "consumed_c132_nonces", "c132_nonce_events", "c132_nonce_head")}
                required |= {("trigger", name) for name in (
                    "c132_consumed_nonces_no_update", "c132_consumed_nonces_no_delete",
                    "c132_events_no_update", "c132_events_no_delete",
                    "c132_events_sequence_guard", "c132_head_no_delete", "c132_head_sequence_guard")}
                if not required <= objects:
                    raise ValueError("C132_EXISTING_REPLAY_SCHEMA_INCOMPLETE")
                if self._checkpoint_from_connection(con).get("valid") is not True:
                    raise ValueError("C132_EXISTING_REPLAY_CHAIN_INVALID")
            return
        target.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(target, timeout=15, isolation_level=None)) as con, con:
            con.execute("PRAGMA journal_mode=WAL")
            con.execute("PRAGMA synchronous=FULL")
            con.execute("CREATE TABLE IF NOT EXISTS consumed_c132_nonces (nonce TEXT PRIMARY KEY, verifier_certificate_sha256 TEXT NOT NULL, challenge_sha256 TEXT NOT NULL, consumed_utc TEXT NOT NULL)")
            con.execute("CREATE TABLE IF NOT EXISTS c132_nonce_events (sequence INTEGER PRIMARY KEY, nonce_sha256 TEXT NOT NULL UNIQUE, event_json TEXT NOT NULL, event_sha256 TEXT NOT NULL UNIQUE)")
            con.execute("CREATE TABLE IF NOT EXISTS c132_nonce_head (id INTEGER PRIMARY KEY CHECK(id=1), schema_name TEXT NOT NULL, sequence INTEGER NOT NULL, chain_head_sha256 TEXT NOT NULL)")
            con.execute("CREATE TRIGGER IF NOT EXISTS c132_consumed_nonces_no_update BEFORE UPDATE ON consumed_c132_nonces BEGIN SELECT RAISE(ABORT,'C132_APPEND_ONLY_LEDGER'); END")
            con.execute("CREATE TRIGGER IF NOT EXISTS c132_consumed_nonces_no_delete BEFORE DELETE ON consumed_c132_nonces BEGIN SELECT RAISE(ABORT,'C132_APPEND_ONLY_LEDGER'); END")
            con.execute("CREATE TRIGGER IF NOT EXISTS c132_events_no_update BEFORE UPDATE ON c132_nonce_events BEGIN SELECT RAISE(ABORT,'C132_APPEND_ONLY_EVENTS'); END")
            con.execute("CREATE TRIGGER IF NOT EXISTS c132_events_no_delete BEFORE DELETE ON c132_nonce_events BEGIN SELECT RAISE(ABORT,'C132_APPEND_ONLY_EVENTS'); END")
            con.execute("CREATE TRIGGER IF NOT EXISTS c132_events_sequence_guard BEFORE INSERT ON c132_nonce_events WHEN NEW.sequence != COALESCE((SELECT MAX(sequence)+1 FROM c132_nonce_events),1) BEGIN SELECT RAISE(ABORT,'C132_EVENT_SEQUENCE_MUST_INCREASE'); END")
            con.execute("CREATE TRIGGER IF NOT EXISTS c132_head_no_delete BEFORE DELETE ON c132_nonce_head BEGIN SELECT RAISE(ABORT,'C132_HEAD_CANNOT_BE_DELETED'); END")
            con.execute("CREATE TRIGGER IF NOT EXISTS c132_head_sequence_guard BEFORE UPDATE ON c132_nonce_head WHEN NEW.id != OLD.id OR NEW.sequence != OLD.sequence+1 BEGIN SELECT RAISE(ABORT,'C132_HEAD_SEQUENCE_MUST_INCREASE'); END")
            empty_head = _sha256({"schema": "OBSIDIA_C132_NONCE_EVENT_CHAIN_V1", "events": []})
            con.execute("INSERT OR IGNORE INTO c132_nonce_head VALUES(1,?,?,?)",
                ("OBSIDIA_C132_NONCE_EVENT_CHAIN_V1", 0, empty_head))

    def _connect(self, **kwargs):
        # mode=rw never creates a replacement if the configured ledger disappears.
        if self._existing_only:
            return sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True, **kwargs)
        return sqlite3.connect(self.path, **kwargs)

    def consume(self, nonce: str, certificate_sha256: str, challenge_sha256: str,
                consumed_utc: str) -> dict[str, Any]:
        if (not isinstance(nonce, str) or len(nonce) < 16
                or not isinstance(certificate_sha256, str) or len(certificate_sha256) != 64
                or not isinstance(challenge_sha256, str) or len(challenge_sha256) != 64):
            raise ValueError("C132_REPLAY_CONTEXT_INVALID")
        with closing(self._connect(timeout=15, isolation_level=None)) as con, con:
            con.row_factory = sqlite3.Row
            con.execute("PRAGMA synchronous=FULL")
            con.execute("BEGIN IMMEDIATE")
            integrity = self._checkpoint_from_connection(con)
            if integrity.get("valid") is not True:
                con.rollback()
                raise ValueError("C132_LOCAL_REPLAY_CHAIN_INVALID:" + str(integrity.get("reason")))
            con.execute("INSERT INTO consumed_c132_nonces VALUES(?,?,?,?)",
                (nonce, certificate_sha256, challenge_sha256, consumed_utc))
            prior = con.execute("SELECT sequence,chain_head_sha256 FROM c132_nonce_head WHERE id=1").fetchone()
            sequence = int(prior[0]) + 1
            nonce_hash = hashlib.sha256(nonce.encode("utf-8")).hexdigest()
            event = {"schema": "OBSIDIA_C132_NONCE_EVENT_V1", "sequence": sequence,
                "nonce_sha256": nonce_hash, "certificate_sha256": certificate_sha256,
                "challenge_sha256": challenge_sha256, "consumed_utc": consumed_utc,
                "previous_chain_head_sha256": str(prior[1])}
            event_hash = _sha256(event)
            con.execute("INSERT INTO c132_nonce_events VALUES(?,?,?,?)",
                (sequence, nonce_hash, _canonical(event).decode("utf-8"), event_hash))
            con.execute("UPDATE c132_nonce_head SET sequence=?,chain_head_sha256=? WHERE id=1",
                (sequence, event_hash))
            con.commit()
        return self.checkpoint()

    @staticmethod
    def _checkpoint_from_connection(con: sqlite3.Connection) -> dict[str, Any]:
        rows = con.execute("SELECT sequence,nonce_sha256,event_json,event_sha256 FROM c132_nonce_events ORDER BY sequence").fetchall()
        head = con.execute("SELECT schema_name,sequence,chain_head_sha256 FROM c132_nonce_head WHERE id=1").fetchone()
        empty_head = _sha256({"schema": "OBSIDIA_C132_NONCE_EVENT_CHAIN_V1", "events": []})
        previous = empty_head
        event_hashes: list[str] = []
        reason = None
        for expected_seq, row in enumerate(rows, 1):
            try:
                event = json.loads(row["event_json"])
                if (int(row["sequence"]) != expected_seq or event.get("sequence") != expected_seq
                        or event.get("schema") != "OBSIDIA_C132_NONCE_EVENT_V1"
                        or event.get("previous_chain_head_sha256") != previous
                        or event.get("nonce_sha256") != row["nonce_sha256"]
                        or _sha256({k: v for k, v in event.items()}) != row["event_sha256"]):
                    reason = "C132_NONCE_EVENT_CHAIN_BROKEN"
                    break
                previous = row["event_sha256"]
                event_hashes.append(previous)
            except Exception:
                reason = "C132_NONCE_EVENT_UNREADABLE"
                break
        ledger_rows = con.execute(
            "SELECT nonce,verifier_certificate_sha256,challenge_sha256,consumed_utc "
            "FROM consumed_c132_nonces ORDER BY nonce").fetchall()
        ledger_by_nonce_hash = {
            hashlib.sha256(str(item[0]).encode("utf-8")).hexdigest(): item for item in ledger_rows
        }
        for expected_seq, row in enumerate(rows, 1):
            try:
                event = json.loads(row["event_json"])
                ledger_row = ledger_by_nonce_hash.get(row["nonce_sha256"])
                if (ledger_row is None
                        or event.get("certificate_sha256") != ledger_row[1]
                        or event.get("challenge_sha256") != ledger_row[2]
                        or event.get("consumed_utc") != ledger_row[3]):
                    reason = "C132_NONCE_EVENT_LEDGER_BINDING_MISMATCH"
                    break
            except Exception:
                reason = "C132_NONCE_LEDGER_BINDING_UNREADABLE"
                break
        nonce_count = len(ledger_rows)
        if reason is None and (not head or head[0] != "OBSIDIA_C132_NONCE_EVENT_CHAIN_V1"
                or int(head[1]) != len(rows) or head[2] != previous or nonce_count != len(rows)):
            reason = "C132_NONCE_HEAD_OR_LEDGER_COUNT_MISMATCH"
        merkle_root = _merkle_root(event_hashes)
        result = {"schema": "OBSIDIA_C132_NONCE_CHECKPOINT_V1", "valid": reason is None,
            "reason": reason, "sequence": len(rows), "chain_head_sha256": previous,
            "merkle_root_sha256": merkle_root, "event_count": len(rows),
            "ledger_count": nonce_count, "rollback_resistance": False,
            "local_integrity_status": "LOCAL_INTEGRITY_VERIFIED" if reason is None else "LOCAL_INTEGRITY_HOLD",
            "external_anchor_status": "EXTERNAL_ANCHOR_PENDING",
            "anti_rollback_status": "ANTI_ROLLBACK_NOT_PROVEN",
            "guarantee": "LOCAL_HASH_CHAIN_AND_MERKLE_ONLY_RESTORABLE_WITH_DATABASE"}
        result["checkpoint_sha256"] = _sha256(result)
        return result

    def checkpoint(self) -> dict[str, Any]:
        with closing(self._connect(timeout=15)) as con, con:
            con.row_factory = sqlite3.Row
            return self._checkpoint_from_connection(con)

    def export_checkpoint(self, destination: str | Path) -> dict[str, Any]:
        """Export a deterministic local checkpoint without replacing prior evidence.

        The file is a portable local-integrity record, not an independent anchor.
        """
        checkpoint = self.checkpoint()
        target = Path(destination).resolve()
        payload = _canonical(checkpoint) + b"\n"
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            with os.fdopen(fd, "wb", closefd=False) as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
        finally:
            os.close(fd)
        return {"schema": "OBSIDIA_C132_CHECKPOINT_EXPORT_RECEIPT_V1",
            "status": checkpoint["local_integrity_status"], "path": str(target),
            "checkpoint_sha256": checkpoint["checkpoint_sha256"],
            "export_sha256": hashlib.sha256(payload).hexdigest(),
            "external_anchor_status": "EXTERNAL_ANCHOR_PENDING",
            "anti_rollback_status": "ANTI_ROLLBACK_NOT_PROVEN",
            "authorizing": False}

    def prepare_external_checkpoint_request(self, namespace: str = "P1_C132_NONCE_REPLAY", *,
                                           previous_receipt_sha256: str | None = None,
                                           consumer_binding: dict[str, Any] | None = None) -> dict[str, Any]:
        checkpoint = self.checkpoint()
        if checkpoint.get("valid") is not True:
            return {"schema": "OBSIDIA_C132_EXTERNAL_CHECKPOINT_REQUEST_V1", "status": "HOLD",
                "reason": checkpoint.get("reason"), "published": False}
        if (previous_receipt_sha256 is not None
                and (not isinstance(previous_receipt_sha256, str)
                     or len(previous_receipt_sha256) != 64
                     or any(c not in "0123456789abcdef" for c in previous_receipt_sha256.lower()))):
            return {"schema": "OBSIDIA_C132_EXTERNAL_CHECKPOINT_REQUEST_V1", "status": "HOLD",
                "reason": "PREVIOUS_EXTERNAL_RECEIPT_REFERENCE_INVALID", "published": False}
        request = {"schema": "OBSIDIA_C132_EXTERNAL_CHECKPOINT_REQUEST_V1",
            "namespace": namespace, "checkpoint": checkpoint,
            "requested_guard": {"independent_storage": True, "monotonic_counter": True,
                "anti_rollback": True, "merkle_root_continuity": True,
                "independent_replication": True},
            "supported_anchor_mechanisms": ["RECOGNIZED_INDEPENDENT_WITNESS",
                "ATTESTED_NONRESTORABLE_HARDWARE_COUNTER"],
            "previous_receipt_sha256": previous_receipt_sha256,
            "checkpoint_commitment": {"sequence": checkpoint["sequence"],
                "chain_head_sha256": checkpoint["chain_head_sha256"],
                "merkle_root_sha256": checkpoint["merkle_root_sha256"],
                "checkpoint_sha256": checkpoint["checkpoint_sha256"]},
            "consumer_binding": (json.loads(_canonical(consumer_binding))
                if isinstance(consumer_binding, dict) else None),
            "status": "PREPARED_NOT_PUBLISHED", "published": False, "authorizing": False}
        request["request_sha256"] = _sha256(request)
        return request

    def count(self) -> int:
        with closing(self._connect()) as con, con:
            return int(con.execute("SELECT COUNT(*) FROM consumed_c132_nonces").fetchone()[0])


def _merkle_root(leaves: list[str]) -> str:
    if not leaves:
        return _sha256({"schema": "OBSIDIA_C132_NONCE_MERKLE_V1", "leaves": []})
    layer = [bytes.fromhex(v) for v in leaves]
    while len(layer) > 1:
        if len(layer) % 2:
            layer.append(layer[-1])
        layer = [hashlib.sha256(layer[i] + layer[i + 1]).digest() for i in range(0, len(layer), 2)]
    return layer[0].hex()


def compare_c132_external_checkpoint(local_checkpoint: dict[str, Any],
                                     external_checkpoint: dict[str, Any]) -> dict[str, Any]:
    """Classify continuity against a monotonic external checkpoint.

    This comparison detects restoration only while the external witness's
    state remains independently preserved. It does not claim that a SQLite
    witness or signed file is hardware-backed or rollback-resistant.
    """
    local_unsigned = ({k: v for k, v in local_checkpoint.items() if k != "checkpoint_sha256"}
                      if isinstance(local_checkpoint, dict) else None)
    if (not isinstance(local_checkpoint, dict) or local_checkpoint.get("valid") is not True
            or local_checkpoint.get("local_integrity_status") != "LOCAL_INTEGRITY_VERIFIED"
            or local_checkpoint.get("checkpoint_sha256") != _sha256(local_unsigned)):
        return {"status": "HOLD_LOCAL_CHECKPOINT_INVALID", "rollback_detected": False,
            "local_integrity_status": "LOCAL_INTEGRITY_HOLD",
            "signature_verified": False, "signature_verification_performed": False,
            "external_anchor_status": "EXTERNAL_ANCHOR_PENDING",
            "anti_rollback_status": "ANTI_ROLLBACK_NOT_PROVEN", "anti_rollback_proven": False}
    if not isinstance(external_checkpoint, dict) or external_checkpoint.get("schema") != "OBSIDIA_C132_MONOTONIC_WITNESS_RECEIPT_V1":
        return {"status": "HOLD_EXTERNAL_WITNESS_RECEIPT_MISSING_OR_INVALID", "rollback_detected": False,
            "local_integrity_status": "LOCAL_INTEGRITY_VERIFIED",
            "signature_verified": False, "signature_verification_performed": False,
            "external_anchor_status": "EXTERNAL_ANCHOR_PENDING",
            "anti_rollback_status": "ANTI_ROLLBACK_NOT_PROVEN", "anti_rollback_proven": False}
    try:
        counter_value = external_checkpoint["monotonic_counter"]
        if type(counter_value) is not int or counter_value < 0:
            raise ValueError("EXTERNAL_MONOTONIC_COUNTER_INVALID")
        external_counter = counter_value
        local_counter = int(local_checkpoint["sequence"])
        if external_checkpoint.get("namespace") != "P1_C132_NONCE_REPLAY":
            status = "HOLD_EXTERNAL_WITNESS_NAMESPACE_MISMATCH"
        elif external_counter > local_counter:
            status = "LOCAL_ROLLBACK_DETECTED_EXTERNAL_AHEAD"
        elif external_counter < local_counter:
            status = "LOCAL_STATE_AHEAD_OF_EXTERNAL_ANCHOR"
        elif (external_checkpoint.get("checkpoint_sha256") != local_checkpoint.get("checkpoint_sha256")
                or external_checkpoint.get("chain_head_sha256") != local_checkpoint.get("chain_head_sha256")
                or external_checkpoint.get("merkle_root_sha256") != local_checkpoint.get("merkle_root_sha256")):
            status = "EXTERNAL_CHECKPOINT_FORK_OR_LOCAL_MUTATION"
        else:
            status = "CHECKPOINT_MATCHES_EXTERNAL_COUNTER_BUT_ROLLBACK_GUARANTEE_UNPROVEN"
    except (KeyError, TypeError, ValueError):
        status = "HOLD_EXTERNAL_WITNESS_FIELDS_INVALID"
    return {"status": status, "local_counter": local_checkpoint.get("sequence"),
        "external_counter": external_checkpoint.get("monotonic_counter"),
        "rollback_detected": status == "LOCAL_ROLLBACK_DETECTED_EXTERNAL_AHEAD",
        # This comparison is deliberately signature-agnostic. Never copy a
        # caller-declared signature flag into a verification result.
        "signature_verified": False,
        "signature_verification_performed": False,
        "local_integrity_status": "LOCAL_INTEGRITY_VERIFIED",
        "external_anchor_status": "EXTERNAL_ANCHOR_PENDING",
        "anti_rollback_status": "ANTI_ROLLBACK_NOT_PROVEN",
        "witness_recognized": False, "hardware_monotonicity_verified": False,
        "anti_rollback_proven": False,
        "limitation": "requires independently recognized witness or hardware monotonic counter with non-restorable state"}


def verify_c132_external_checkpoint_receipt(local_checkpoint: dict[str, Any],
                                            receipt: dict[str, Any], *,
                                            witness_public_key_path: str | Path,
                                            previous_receipt: dict[str, Any] | None = None,
                                            expected_request_sha256: str | None = None,
                                            expected_consumer_binding: dict[str, Any] | None = None,
                                            now: datetime | None = None) -> dict[str, Any]:
    """Verify a signed external witness response without recognizing its issuer."""
    if type(receipt) is not dict or receipt.get("schema") != "OBSIDIA_C132_MONOTONIC_WITNESS_RECEIPT_V1":
        return {"status": "HOLD_EXTERNAL_WITNESS_RECEIPT_SCHEMA_INVALID",
            "cryptographic_signature_valid": False, "signature_verified": False,
            "signature_verification_performed": True, "witness_recognized": False,
            "local_integrity_status": "LOCAL_INTEGRITY_HOLD",
            "external_anchor_status": "EXTERNAL_ANCHOR_PENDING",
            "anti_rollback_status": "ANTI_ROLLBACK_NOT_PROVEN", "anti_rollback_proven": False}
    current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    try:
        issued = datetime.fromisoformat(str(receipt["issued_utc"]).replace("Z", "+00:00"))
        expires = datetime.fromisoformat(str(receipt["expires_utc"]).replace("Z", "+00:00"))
        if not issued.tzinfo or not expires.tzinfo or not issued <= current < expires:
            raise ValueError("EXTERNAL_WITNESS_RECEIPT_STALE")
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import ed25519, rsa, padding
        from cryptography.hazmat.primitives import hashes
        key = serialization.load_pem_public_key(Path(witness_public_key_path).resolve(strict=True).read_bytes())
        signature = base64.b64decode(receipt["signature_base64"], validate=True)
        body = {k: v for k, v in receipt.items() if k != "signature_base64"}
        if isinstance(key, ed25519.Ed25519PublicKey):
            key.verify(signature, _canonical(body))
        elif isinstance(key, rsa.RSAPublicKey):
            key.verify(signature, _canonical(body), padding.PKCS1v15(), hashes.SHA256())
        else:
            raise ValueError("EXTERNAL_WITNESS_KEY_ALGORITHM_UNSUPPORTED")
    except Exception as exc:
        return {"status": "HOLD_EXTERNAL_WITNESS_SIGNATURE_OR_TIME_INVALID",
            "reason": f"{type(exc).__name__}:{exc}", "cryptographic_signature_valid": False,
            "signature_verified": False, "signature_verification_performed": True,
            "witness_recognized": False,
            "local_integrity_status": local_checkpoint.get("local_integrity_status", "LOCAL_INTEGRITY_HOLD") if isinstance(local_checkpoint, dict) else "LOCAL_INTEGRITY_HOLD",
            "external_anchor_status": "EXTERNAL_ANCHOR_PENDING",
            "anti_rollback_status": "ANTI_ROLLBACK_NOT_PROVEN", "anti_rollback_proven": False}
    compared = compare_c132_external_checkpoint(local_checkpoint, receipt)
    if expected_request_sha256 is not None and receipt.get("request_sha256") != expected_request_sha256:
        return {**compared, "status": "HOLD_EXTERNAL_RECEIPT_REQUEST_BINDING_INVALID",
            "cryptographic_signature_valid": True, "signature_verified": True,
            "signature_verification_performed": True, "witness_recognized": False,
            "anti_rollback_proven": False, "reason": "EXTERNAL_RECEIPT_REQUEST_HASH_MISMATCH"}
    if expected_consumer_binding is not None:
        binding_hash = _sha256(expected_consumer_binding)
        if (receipt.get("consumer_binding") != expected_consumer_binding
                or receipt.get("consumer_binding_sha256") != binding_hash):
            return {**compared, "status": "HOLD_EXTERNAL_RECEIPT_CONSUMER_BINDING_INVALID",
                "cryptographic_signature_valid": True, "signature_verified": True,
                "signature_verification_performed": True, "witness_recognized": False,
                "anti_rollback_proven": False, "reason": "EXTERNAL_RECEIPT_CONSUMER_BINDING_MISMATCH"}
    continuity_status = "NOT_REQUESTED"
    previous_signature_verified = False
    if previous_receipt is not None:
        previous_ref = _sha256(previous_receipt)
        try:
            previous_counter = previous_receipt["monotonic_counter"]
            current_counter = receipt["monotonic_counter"]
            previous_body = {k: v for k, v in previous_receipt.items() if k != "signature_base64"}
            previous_signature = base64.b64decode(previous_receipt["signature_base64"], validate=True)
            if isinstance(key, ed25519.Ed25519PublicKey):
                key.verify(previous_signature, _canonical(previous_body))
            elif isinstance(key, rsa.RSAPublicKey):
                key.verify(previous_signature, _canonical(previous_body), padding.PKCS1v15(), hashes.SHA256())
            else:
                raise ValueError("EXTERNAL_WITNESS_KEY_ALGORITHM_UNSUPPORTED")
            previous_signature_verified = True
            if (previous_receipt.get("schema") != "OBSIDIA_C132_MONOTONIC_WITNESS_RECEIPT_V1"
                    or previous_receipt.get("namespace") != receipt.get("namespace")
                    or previous_receipt.get("witness_id") != receipt.get("witness_id")
                    or type(previous_counter) is not int or type(current_counter) is not int
                    or current_counter <= previous_counter
                    or receipt.get("previous_receipt_sha256") != previous_ref
                    or receipt.get("previous_checkpoint_sha256") != previous_receipt.get("checkpoint_sha256")):
                continuity_status = "HOLD_EXTERNAL_RECEIPT_CONTINUITY_INVALID"
            else:
                continuity_status = "PREVIOUS_RECEIPT_LINK_VALID_UNRECOGNIZED_WITNESS"
        except Exception:
            continuity_status = "HOLD_EXTERNAL_RECEIPT_CONTINUITY_INVALID"
    elif receipt.get("previous_receipt_sha256") is not None:
        continuity_status = "HOLD_PREVIOUS_EXTERNAL_RECEIPT_REQUIRED"
    returned_status = ("HOLD_EXTERNAL_RECEIPT_CONTINUITY_INVALID"
        if continuity_status.startswith("HOLD_") else
        "EXTERNAL_SIGNATURE_VALID_UNTRUSTED" if compared["status"].startswith("CHECKPOINT_MATCHES")
        else compared["status"])
    return {**compared,
        "status": returned_status,
        "signature_verified": True,
        "signature_verification_performed": True,
        "cryptographic_signature_valid": True, "witness_id": receipt.get("witness_id"),
        "receipt_continuity_status": continuity_status,
        "previous_receipt_cryptographic_signature_verified": previous_signature_verified,
        "local_integrity_status": local_checkpoint.get("local_integrity_status", "LOCAL_INTEGRITY_HOLD"),
        "external_anchor_status": "EXTERNAL_ANCHOR_PENDING",
        "anti_rollback_status": "ANTI_ROLLBACK_NOT_PROVEN",
        "witness_recognized": False, "hardware_monotonicity_verified": False,
        "anti_rollback_proven": False,
        "reason": "external signature verified; no recognized trust root or hardware guarantee configured"}


def c132_c675_consumer_binding(c675_request: dict[str, Any],
                               c675_receipt: dict[str, Any]) -> dict[str, Any]:
    """Return the exact C675 state that an external C132 checkpoint must cover."""
    anchor = c675_receipt.get("anchor") if isinstance(c675_receipt, dict) else None
    native_input = c675_request.get("native_publisher_input") if isinstance(c675_request, dict) else None
    snapshot = native_input.get("snapshot") if isinstance(native_input, dict) else None
    seal = c675_request.get("merkle_seal") if isinstance(c675_request, dict) else None
    if (not isinstance(anchor, dict) or not isinstance(snapshot, dict)
            or not isinstance(seal, dict)
            or c675_request.get("schema") != "OBSIDIA_C675_AUTHORITY_EXTENSION_ANCHOR_REQUEST_CANDIDATE_V1"
            or c675_request.get("request_sha256") != _sha256(
                {k: v for k, v in c675_request.items() if k != "request_sha256"})
            or anchor.get("anchor_id") != _sha256({k: v for k, v in anchor.items() if k != "anchor_id"})):
        raise ValueError("C132_C675_CONSUMER_BINDING_SOURCE_INVALID")
    root = seal.get("merkle_root_sha256")
    if not isinstance(root, str) or len(root) != 64:
        raise ValueError("C132_C675_MERKLE_ROOT_INVALID")
    return {"schema": "OBSIDIA_C132_C675_CURRENT_STATE_BINDING_V1",
        "c675_request_sha256": c675_request["request_sha256"],
        "c675_anchor_id": anchor["anchor_id"],
        "c675_merkle_root_sha256": root,
        "c655_registry_id": snapshot.get("registry_id"),
        "c655_registry_version": snapshot.get("registry_version"),
        "c655_state_sha256": snapshot.get("state_sha256")}


def verify_c132_external_checkpoint_for_c675(*, local_checkpoint: dict[str, Any],
                                              external_request: dict[str, Any],
                                              receipt: dict[str, Any],
                                              witness_public_key_path: str | Path,
                                              c675_request: dict[str, Any],
                                              c675_receipt: dict[str, Any],
                                              previous_receipt: dict[str, Any] | None = None,
                                              now: datetime | None = None) -> dict[str, Any]:
    """Verify a witness receipt bound to both C132 state and the exact C675 anchor.

    Cryptographic validity is reported separately from witness recognition and
    rollback resistance. This local consumer can never promote D8 by itself.
    """
    if (type(external_request) is not dict
            or external_request.get("schema") != "OBSIDIA_C132_EXTERNAL_CHECKPOINT_REQUEST_V1"
            or external_request.get("status") != "PREPARED_NOT_PUBLISHED"
            or external_request.get("published") is not False):
        return {"status": "HOLD_C132_EXTERNAL_REQUEST_INVALID",
            "cryptographic_signature_valid": False, "c675_binding_verified": False,
            "witness_recognized": False, "anti_rollback_proven": False,
            "authorizing": False}
    request_hash = external_request.get("request_sha256")
    unsigned_request = {k: v for k, v in external_request.items() if k != "request_sha256"}
    previous_hash = None
    if previous_receipt is not None:
        previous_hash = _sha256(previous_receipt)
    try:
        binding = c132_c675_consumer_binding(c675_request, c675_receipt)
    except Exception as exc:
        return {"status": "HOLD_C132_C675_BINDING_INVALID",
            "reason": f"{type(exc).__name__}:{exc}", "cryptographic_signature_valid": False,
            "c675_binding_verified": False, "witness_recognized": False,
            "anti_rollback_proven": False, "authorizing": False}
    checkpoint_commitment = external_request.get("checkpoint_commitment")
    cp_fields = ("sequence", "chain_head_sha256", "merkle_root_sha256", "checkpoint_sha256")
    expected_commitment = {key: local_checkpoint.get(key) for key in cp_fields}
    if (request_hash != _sha256(unsigned_request)
            or external_request.get("checkpoint") != local_checkpoint
            or checkpoint_commitment != expected_commitment
            or external_request.get("consumer_binding") != binding
            or external_request.get("previous_receipt_sha256") != previous_hash):
        return {"status": "HOLD_C132_EXTERNAL_REQUEST_BINDING_MISMATCH",
            "cryptographic_signature_valid": False, "c675_binding_verified": False,
            "witness_recognized": False, "anti_rollback_proven": False,
            "authorizing": False}
    result = verify_c132_external_checkpoint_receipt(local_checkpoint, receipt,
        witness_public_key_path=witness_public_key_path,
        previous_receipt=previous_receipt, expected_request_sha256=request_hash,
        expected_consumer_binding=binding, now=now)
    binding_ok = bool(result.get("cryptographic_signature_valid") is True
        and result.get("signature_verified") is True
        and result.get("status") == "EXTERNAL_SIGNATURE_VALID_UNTRUSTED")
    return {**result, "status": ("C132_C675_CHECKPOINT_CRYPTOGRAPHICALLY_BOUND_UNTRUSTED"
            if binding_ok else result.get("status", "HOLD_C132_EXTERNAL_CHECKPOINT_INVALID")),
        "c675_binding_verified": binding_ok,
        "expected_c675_binding_sha256": _sha256(binding),
        "witness_recognized": False, "anti_rollback_proven": False,
        "independent_replication_verified": False, "authorizing": False,
        "decision_authority": "KX108_ONLY"}


def _validate_c132_trust_policy(bundle: dict[str, Any], *, trust_policy: dict[str, Any],
                                now: datetime) -> tuple[bool, str, dict[str, Any]]:
    """Validate verifier/issuer/revocation bindings from an already resolved policy.

    The production CLI does not load an unpinned policy. This function accepts
    only policy snapshots supplied by an internal resolver; callers must retain
    that resolver's provenance. Synthetic policy returns lab-only status.
    """
    lab_only = trust_policy.get("schema") == "P1_C132_SYNTHETIC_LAB_POLICY_V1"
    if lab_only:
        if trust_policy.get("lab_only") is not True:
            return False, "SYNTHETIC_POLICY_MARKER_INVALID", {}
    elif (trust_policy.get("schema") not in {"P1_C132_RECOGNIZED_TRUST_POLICY_V1",
                                               "OBSIDIA_G4Q_BOOTSTRAP_POLICY_V1"}
          or trust_policy.get("status") != "CONSTITUENTLY_RECOGNIZED"
          or trust_policy.get("policy_authentication") != "VERIFIED_BY_PINNED_CONSTITUENT_ROOT"
          or trust_policy.get("native_policy_verification", {}).get("cryptographic_signature_valid") is not True
          or trust_policy.get("native_policy_verification", {}).get("root_recognized") is not True
          or not isinstance(trust_policy.get("native_policy_verification", {}).get("policy_sha256"), str)
          or len(trust_policy["native_policy_verification"]["policy_sha256"]) != 64):
        return False, "C132_POLICY_ROOT_NOT_RECOGNIZED", {}
    else:
        # Production callers pass only a policy resolved below against the
        # native G4Q pin. A serialized status string alone is rejected.
        pass
    verifier = next((v for v in trust_policy.get("verifiers", [])
        if isinstance(v, dict) and v.get("verifier_id") == bundle.get("verifier_id")
        and v.get("machine_id") == bundle.get("machine_id")), None)
    if not isinstance(verifier, dict):
        return False, "C132_VERIFIER_NOT_REGISTERED_IN_POLICY", {}
    if not lab_only:
        required_independence = {
            "no_self_review", "distinct_keys_and_signatures", "no_admin_control_by_operator",
            "isolated_environment", "mandate_and_competence", "replayable_measurements",
            "traceable_results_and_contradictions", "cannot_modify_evaluated_results",
            "kx108_remains_exclusive_execution_authority",
        }
        profile = verifier.get("independence_contract")
        if not isinstance(profile, dict) or set(profile) != required_independence:
            return False, "C132_INDEPENDENCE_CONTRACT_INCOMPLETE", {"lab_only": False}
        for requirement in required_independence:
            evidence = profile.get(requirement)
            if (not isinstance(evidence, dict) or not isinstance(evidence.get("evidence_ref"), str)
                    or not evidence["evidence_ref"].strip()
                    or not isinstance(evidence.get("sha256"), str)
                    or len(evidence["sha256"]) != 64
                    or any(c not in "0123456789abcdef" for c in evidence["sha256"].lower())):
                return False, f"C132_INDEPENDENCE_EVIDENCE_INVALID:{requirement}", {"lab_only": False}
        supplied_profile = bundle.get("independence_contract_evidence")
        if not isinstance(supplied_profile, dict) or set(supplied_profile) != required_independence:
            return False, "C132_INDEPENDENCE_EVIDENCE_NOT_BOUND_TO_ATTESTATION", {"lab_only": False}
        for requirement in required_independence:
            expected_evidence = profile[requirement]
            supplied_evidence = supplied_profile[requirement]
            if (not isinstance(supplied_evidence, dict)
                    or set(supplied_evidence) != {"evidence_ref", "sha256"}
                    or supplied_evidence != expected_evidence):
                return False, f"C132_INDEPENDENCE_POLICY_MISMATCH:{requirement}", {"lab_only": False}
    if (verifier.get("issuer_id") != bundle.get("issuer_id")
            or verifier.get("scope") != bundle.get("scope")
            or bundle.get("scope") != "TOOLING_BUILD_RULE_MEASUREMENTS"
            or verifier.get("certificate_der_sha256") != bundle.get("certificate_der_sha256")):
        return False, "C132_VERIFIER_IDENTITY_SCOPE_OR_CERTIFICATE_MISMATCH", {}
    independence = bundle.get("independence_evidence") if isinstance(bundle.get("independence_evidence"), dict) else {}
    for level in ("physical", "cryptographic", "administrative"):
        expected = verifier.get("independence_evidence_sha256", {}).get(level)
        evidence = independence.get(level)
        if not (isinstance(evidence, dict) and isinstance(evidence.get("evidence_ref"), str)
                and evidence.get("sha256") == expected and isinstance(expected, str)):
            return False, f"C132_INDEPENDENCE_POLICY_MISMATCH:{level}", {"lab_only": lab_only}
    rev = bundle.get("revocation_snapshot")
    if not isinstance(rev, dict):
        return False, "C132_REVOCATION_SNAPSHOT_MISSING", {"lab_only": lab_only}
    required = {"schema", "issuer_id", "issued_at_utc", "expires_at_utc",
                "revoked_certificate_der_sha256", "signature_base64"}
    if set(rev) != required or rev.get("schema") != "P1_C132_REVOCATION_SNAPSHOT_V1":
        return False, "C132_REVOCATION_SNAPSHOT_SCHEMA_INVALID", {"lab_only": lab_only}
    issuer = next((v for v in trust_policy.get("issuers", []) if isinstance(v, dict)
                   and v.get("issuer_id") == rev.get("issuer_id")
                   and v.get("issuer_id") == bundle.get("issuer_id")), None)
    if not isinstance(issuer, dict):
        return False, "C132_REVOCATION_ISSUER_NOT_RECOGNIZED", {"lab_only": lab_only}
    try:
        issued = datetime.fromisoformat(str(rev["issued_at_utc"]).replace("Z", "+00:00"))
        expires = datetime.fromisoformat(str(rev["expires_at_utc"]).replace("Z", "+00:00"))
        if not issued.tzinfo or not expires.tzinfo or not issued <= now < expires:
            return False, "C132_REVOCATION_SNAPSHOT_STALE", {"lab_only": lab_only}
        pub = base64.b64decode(issuer["public_key_der_or_raw_base64"], validate=True)
        sig = base64.b64decode(rev["signature_base64"], validate=True)
        payload = {k: v for k, v in rev.items() if k != "signature_base64"}
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding, ed25519, rsa
        if len(pub) == 32:
            ed25519.Ed25519PublicKey.from_public_bytes(pub).verify(sig, _canonical(payload))
        else:
            key = serialization.load_der_public_key(pub)
            if not isinstance(key, rsa.RSAPublicKey):
                return False, "C132_REVOCATION_KEY_ALGORITHM_UNSUPPORTED", {"lab_only": lab_only}
            key.verify(sig, _canonical(payload), padding.PKCS1v15(), hashes.SHA256())
        revoked = rev.get("revoked_certificate_der_sha256")
        if not isinstance(revoked, list) or bundle.get("certificate_der_sha256") in revoked:
            return False, "C132_VERIFIER_CERTIFICATE_REVOKED_OR_REVOCATION_LIST_INVALID", {"lab_only": lab_only}
    except Exception as exc:
        return False, f"C132_REVOCATION_SIGNATURE_OR_TIME_INVALID:{type(exc).__name__}", {"lab_only": lab_only}
    return True, "C132_POLICY_AND_REVOCATION_VALID", {"lab_only": lab_only,
        "policy_sha256": trust_policy.get("policy_sha256"), "verifier_id": verifier.get("verifier_id"),
        "issuer_id": issuer.get("issuer_id"), "revocation_expires_at_utc": rev.get("expires_at_utc")}


def resolve_native_c132_trust_policy(policy_candidate: dict[str, Any] | None, *,
                                     now: datetime | None = None) -> dict[str, Any]:
    """Resolve a C132 policy using the pinned G4Q constituent-root verifier.

    No root can be supplied by this call. The resolver can verify future
    configured policies, while the current unconfigured root remains HOLD.
    """
    if not isinstance(policy_candidate, dict):
        return {"status": "HOLD", "reason": "C132_TRUST_POLICY_CANDIDATE_MISSING",
                "cryptographic_signature_valid": False, "root_recognized": False,
                "policy_admitted": False, "authorizing": False}
    if policy_candidate.get("schema") == "P1_C132_SYNTHETIC_LAB_POLICY_V1":
        if policy_candidate.get("lab_only") is True:
            return {"status": "VERIFIED_LAB_POLICY", "reason": "SYNTHETIC_LAB_POLICY",
                    "cryptographic_signature_valid": False, "root_recognized": False,
                    "policy_admitted": True, "laboratory_only": True, "authorizing": False}
        return {"status": "HOLD", "reason": "SYNTHETIC_POLICY_MARKER_INVALID",
                "cryptographic_signature_valid": False, "root_recognized": False,
                "policy_admitted": False, "authorizing": False}
    if (policy_candidate.get("schema") not in {"P1_C132_RECOGNIZED_TRUST_POLICY_V1",
                                                 "OBSIDIA_G4Q_BOOTSTRAP_POLICY_V1"}
            or policy_candidate.get("status") != "CONSTITUENTLY_RECOGNIZED"
            or policy_candidate.get("sovereign_activation") is not False):
        return {"status": "HOLD", "reason": "C132_TRUST_POLICY_CONTRACT_INVALID",
                "cryptographic_signature_valid": False, "root_recognized": False,
                "policy_admitted": False, "authorizing": False}
    from scripts.obsidia_p1_genesis_g4q_v1 import verify_pinned_constituent_policy
    verification = verify_pinned_constituent_policy(policy_candidate, now=now)
    if verification.get("cryptographic_signature_valid") is not True:
        return {**verification, "policy_admitted": False, "authorizing": False}
    resolved = {key: value for key, value in policy_candidate.items()
                if key != "policy_authentication"}
    resolved["policy_authentication"] = "VERIFIED_BY_PINNED_CONSTITUENT_ROOT"
    resolved["native_policy_verification"] = verification
    return {"status": "CRYPTOGRAPHICALLY_VERIFIED_POLICY_CANDIDATE",
            "reason": None, "cryptographic_signature_valid": True,
            "root_recognized": True, "policy_admitted": False,
            "resolved_policy": resolved, "verification": verification,
            "authorizing": False, "sovereign_activation": False}


def prepare_c132_measurement_challenge(
    measurement: RuleMeasurement | dict[str, Any], *,
    execution_authority_hash: str, pre_context_id: str,
    pre_context_record_hash: str, ttl_seconds: int = 300,
) -> dict[str, Any]:
    """Prepare an unsigned one-measure challenge; create no trust or signature."""
    value = asdict(measurement) if hasattr(measurement, "__dataclass_fields__") else dict(measurement)
    claimed_integrity = value.get("integrity_sha256")
    payload = dict(value)
    payload.pop("integrity_sha256", None)
    if not isinstance(claimed_integrity, str) or _sha256(payload) != claimed_integrity:
        return {"schema": "P1_SIGMA_C132_MEASUREMENT_CHALLENGE_V1", "status": "HOLD_MEASUREMENT_INTEGRITY_INVALID",
                "attestation_created": False, "registry_mutated": False}
    if ttl_seconds < 30 or ttl_seconds > 900:
        return {"schema": "P1_SIGMA_C132_MEASUREMENT_CHALLENGE_V1", "status": "HOLD_CHALLENGE_TTL_OUT_OF_RANGE",
                "attestation_created": False, "registry_mutated": False}
    now = datetime.now(timezone.utc)
    challenge = {
        "schema": "P1_SIGMA_C132_MEASUREMENT_CHALLENGE_V1",
        "challenge_id": "c132-ch-" + secrets.token_hex(16),
        "nonce": secrets.token_urlsafe(32),
        "scope": "TOOLING_BUILD_RULE_MEASUREMENTS",
        "rule_id": value.get("rule_id"), "rule_version": value.get("rule_version"),
        "measurement_sha256": _sha256(value), "measurement_integrity_sha256": claimed_integrity,
        "producer_id": value.get("producer_id"), "provenance_sha256": _sha256(value.get("provenance")),
        "observed_value_sha256": _sha256(value.get("observed_value")),
        "proposal_id": value.get("proposal_id"), "proposal_hash": value.get("proposal_hash"),
        "candidate_patch_hash": value.get("candidate_patch_hash"), "scope_hash": value.get("scope_hash"),
        "batch_execution_id": value.get("batch_execution_id"),
        "execution_authority_hash": execution_authority_hash,
        "pre_context_id": pre_context_id, "pre_context_record_hash": pre_context_record_hash,
        "issued_at_utc": now.isoformat(), "expires_at_utc": (now + timedelta(seconds=ttl_seconds)).isoformat(),
        "status": "UNSIGNED_AWAITING_INDEPENDENT_C132_ATTESTATION",
        "attestation_created": False, "identity_created": False, "registry_mutated": False,
        "anti_replay_state": "DURABLE_C132_NONCE_REGISTRY_REQUIRED", "decision_authority": "KX108_ONLY",
    }
    challenge["challenge_sha256"] = _sha256(challenge)
    return challenge


def verify_c132_measurement_attestation(
    measurement: RuleMeasurement | dict[str, Any], *, challenge: dict[str, Any],
    bundle: dict[str, Any], now: datetime | None = None, replay_store: Any | None = None,
    trust_policy: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Verify native crypto and bindings while requiring missing trust closed."""
    value = asdict(measurement) if hasattr(measurement, "__dataclass_fields__") else dict(measurement)
    integrity = value.get("integrity_sha256")
    payload_value = dict(value)
    payload_value.pop("integrity_sha256", None)
    if not isinstance(integrity, str) or _sha256(payload_value) != integrity:
        return {"status": "HOLD_MEASUREMENT_INTEGRITY_INVALID", "verified": False,
                "independent_attestation": False, "reason": "MEASUREMENT_INTEGRITY_INVALID"}
    if challenge.get("schema") != "P1_SIGMA_C132_MEASUREMENT_CHALLENGE_V1":
        return {"status": "HOLD_CHALLENGE_SCHEMA_INVALID", "verified": False,
                "independent_attestation": False, "reason": "C132_CHALLENGE_SCHEMA_INVALID"}
    if challenge.get("challenge_sha256") != _sha256({k: v for k, v in challenge.items() if k != "challenge_sha256"}):
        return {"status": "HOLD_CHALLENGE_HASH_INVALID", "verified": False,
                "independent_attestation": False, "reason": "C132_CHALLENGE_HASH_INVALID"}
    expected = {
        "measurement_sha256": _sha256(value), "measurement_integrity_sha256": integrity,
        "rule_id": value.get("rule_id"), "rule_version": value.get("rule_version"),
        "producer_id": value.get("producer_id"), "provenance_sha256": _sha256(value.get("provenance")),
        "observed_value_sha256": _sha256(value.get("observed_value")),
        "proposal_id": value.get("proposal_id"), "proposal_hash": value.get("proposal_hash"),
        "candidate_patch_hash": value.get("candidate_patch_hash"), "scope_hash": value.get("scope_hash"),
        "batch_execution_id": value.get("batch_execution_id"),
    }
    if any(challenge.get(key) != actual for key, actual in expected.items()):
        return {"status": "HOLD_CHALLENGE_MEASUREMENT_BINDING_MISMATCH", "verified": False,
                "independent_attestation": False, "reason": "C132_CHALLENGE_MEASUREMENT_BINDING_MISMATCH"}
    now = now or datetime.now(timezone.utc)
    try:
        issued = datetime.fromisoformat(str(challenge["issued_at_utc"]).replace("Z", "+00:00"))
        expires = datetime.fromisoformat(str(challenge["expires_at_utc"]).replace("Z", "+00:00"))
        if not issued.tzinfo or not expires.tzinfo or not (issued <= now < expires):
            raise ValueError("stale")
    except Exception:
        return {"status": "HOLD_CHALLENGE_STALE_OR_INVALID", "verified": False,
                "independent_attestation": False, "reason": "C132_CHALLENGE_STALE_OR_INVALID"}
    try:
        from scripts.obsidia_p1_admin_cli_v1 import _verify_bundle_signature
        signature_ok, signature_reason = _verify_bundle_signature(bundle)
    except Exception as exc:
        signature_ok, signature_reason = False, f"C132_NATIVE_VERIFIER_UNAVAILABLE:{type(exc).__name__}"
    signed = bundle.get("signed_payload") if isinstance(bundle.get("signed_payload"), dict) else {}
    signed_fields = {
        "challenge_id": challenge.get("challenge_id"), "nonce": challenge.get("nonce"),
        "scope": challenge.get("scope"), "challenge_sha256": challenge.get("challenge_sha256"), **expected,
        "execution_authority_hash": challenge.get("execution_authority_hash"),
        "pre_context_id": challenge.get("pre_context_id"),
        "pre_context_record_hash": challenge.get("pre_context_record_hash"),
        # Trust-bearing claims must be covered by the verifier signature too;
        # otherwise an unsigned wrapper could swap the certificate, issuer,
        # revocation state, or independence dossier after signing.
        "verifier_id": bundle.get("verifier_id"),
        "machine_id": bundle.get("machine_id"),
        "issuer_id": bundle.get("issuer_id"),
        "certificate_der_sha256": bundle.get("certificate_der_sha256"),
        "public_key_fingerprint_sha256": bundle.get("public_key_fingerprint_sha256"),
        "revocation_snapshot_sha256": _sha256(bundle.get("revocation_snapshot")),
        "independence_evidence_sha256": _sha256(bundle.get("independence_evidence")),
    }
    if "independence_contract_evidence" in bundle:
        signed_fields["independence_contract_evidence_sha256"] = _sha256(
            bundle.get("independence_contract_evidence"))
    binding_ok = bool(signature_ok and all(signed.get(k) == v for k, v in signed_fields.items())
                      and bundle.get("nonce") == challenge.get("nonce")
                      and bundle.get("scope") == challenge.get("scope"))
    if not binding_ok:
        return {"status": "HOLD_C132_SIGNATURE_OR_BINDING_INVALID", "verified": False,
                "independent_attestation": False, "cryptographic_signature_valid": signature_ok,
                "signature_reason": signature_reason, "reason": "C132_SIGNATURE_OR_BINDING_INVALID"}
    bundle_fresh = False
    try:
        bundle_issued = datetime.fromisoformat(str(bundle.get("issued_at_utc")).replace("Z", "+00:00"))
        bundle_expires = datetime.fromisoformat(str(bundle.get("expires_at_utc")).replace("Z", "+00:00"))
        bundle_fresh = bool(bundle_issued.tzinfo and bundle_expires.tzinfo and bundle_issued <= now < bundle_expires)
    except (TypeError, ValueError):
        pass
    if not bundle_fresh:
        return {"status": "HOLD_C132_ATTESTATION_STALE_OR_INVALID", "verified": False,
                "independent_attestation": False, "cryptographic_signature_valid": True,
                "challenge_and_measurement_binding_valid": True,
                "reason": "C132_ATTESTATION_STALE_OR_INVALID"}
    try:
        from cryptography import x509
        from cryptography.hazmat.primitives import serialization
        cert_der = base64.b64decode(bundle["certificate_der_base64"], validate=True)
        if hashlib.sha256(cert_der).hexdigest() != bundle.get("certificate_der_sha256"):
            raise ValueError("C132_VERIFIER_CERTIFICATE_HASH_MISMATCH")
        cert = x509.load_der_x509_certificate(cert_der)
        spki = cert.public_key().public_bytes(serialization.Encoding.DER,
            serialization.PublicFormat.SubjectPublicKeyInfo)
        if hashlib.sha256(spki).hexdigest() != bundle.get("public_key_fingerprint_sha256"):
            raise ValueError("C132_VERIFIER_PUBLIC_KEY_FINGERPRINT_MISMATCH")
        if not (cert.not_valid_before_utc <= now < cert.not_valid_after_utc):
            raise ValueError("C132_VERIFIER_CERTIFICATE_STALE")
    except Exception as exc:
        return {"status": "HOLD_C132_VERIFIER_CERTIFICATE_INVALID", "verified": False,
                "cryptographic_signature_valid": True, "challenge_and_measurement_binding_valid": True,
                "independent_attestation": False, "reason": f"{type(exc).__name__}:{exc}"}
    if not isinstance(trust_policy, dict):
        return {"status": "CRYPTOGRAPHICALLY_VALID_UNTRUSTED", "verified": False,
            "cryptographic_signature_valid": True, "signature_reason": signature_reason,
            "challenge_and_measurement_binding_valid": True, "challenge_fresh_at_verification": True,
            "verifier_certificate_valid_now": True, "issuer_policy_recognized": False,
            "revocation_snapshot_trusted_and_fresh": False, "independence_claims_authenticated": False,
            "nonce_consumed_once": False, "replay_store_updated": False,
            "registration_gate": "NATIVE_AUTHORITY_REGISTRAR_UNAVAILABLE",
            "independent_attestation": False,
            "reason": "C132_POLICY_ROOT_NOT_CONNECTED; NONCE_NOT_CONSUMED",
            "decision_authority": "KX108_ONLY"}
    if trust_policy.get("schema") == "P1_C132_SYNTHETIC_LAB_POLICY_V1":
        resolved_trust_policy = trust_policy
        policy_resolution = None
    else:
        policy_resolution = resolve_native_c132_trust_policy(trust_policy, now=now)
        if policy_resolution.get("cryptographic_signature_valid") is not True:
            return {"status": "HOLD_C132_POLICY_OR_REVOCATION", "verified": False,
                "cryptographic_signature_valid": True, "challenge_and_measurement_binding_valid": True,
                "issuer_policy_recognized": False, "revocation_snapshot_trusted_and_fresh": False,
                "independence_claims_authenticated": False, "nonce_consumed_once": False,
                "replay_store_updated": False, "independent_attestation": False,
                "reason": policy_resolution.get("reason"), "policy_resolution": policy_resolution,
                "decision_authority": "KX108_ONLY"}
        resolved_trust_policy = policy_resolution["resolved_policy"]
    policy_ok, policy_reason, policy_info = _validate_c132_trust_policy(
        bundle, trust_policy=resolved_trust_policy, now=now)
    if policy_resolution is not None:
        policy_info["policy_resolution"] = policy_resolution["status"]
    if not policy_ok:
        return {"status": "HOLD_C132_POLICY_OR_REVOCATION", "verified": False,
            "cryptographic_signature_valid": True, "challenge_and_measurement_binding_valid": True,
            "issuer_policy_recognized": False, "revocation_snapshot_trusted_and_fresh": False,
            "independence_claims_authenticated": False, "nonce_consumed_once": False,
            "replay_store_updated": False, "independent_attestation": False,
            "reason": policy_reason, "policy_evidence": policy_info, "decision_authority": "KX108_ONLY"}
    if replay_store is None:
        return {"status": "HOLD_C132_DURABLE_REPLAY_STORE_REQUIRED", "verified": False,
            "cryptographic_signature_valid": True, "challenge_and_measurement_binding_valid": True,
            "issuer_policy_recognized": not policy_info.get("lab_only", False),
            "revocation_snapshot_trusted_and_fresh": True, "nonce_consumed_once": False,
            "replay_store_updated": False, "independent_attestation": False,
            "reason": "DURABLE_ATOMIC_REPLAY_STORE_REQUIRED", "decision_authority": "KX108_ONLY"}
    replay_consumed = False
    try:
        replay_checkpoint = replay_store.consume(str(challenge.get("nonce") or ""),
            str(bundle.get("certificate_der_sha256") or ""),
            str(challenge.get("challenge_sha256") or ""), now.isoformat())
        replay_consumed = True
    except Exception as exc:
        if isinstance(exc, sqlite3.IntegrityError) or type(exc).__name__ == "IntegrityError":
            return {"status": "HOLD_C132_CHALLENGE_REPLAYED", "verified": False,
                    "independent_attestation": False, "reason": "C132_CHALLENGE_NONCE_REPLAYED",
                    "durable_nonce_replay_registry_available": True}
        return {"status": "HOLD_C132_REPLAY_STORE_UNAVAILABLE", "verified": False,
                "independent_attestation": False, "reason": f"C132_REPLAY_STORE_UNAVAILABLE:{type(exc).__name__}",
                "durable_nonce_replay_registry_available": False}
    independence = bundle.get("independence_evidence") or {}
    independence_refs_present = all(
        isinstance(independence.get(kind), dict) and independence[kind].get("evidence_ref")
        and independence[kind].get("sha256") for kind in ("physical", "cryptographic", "administrative")
    )
    revocation_present = isinstance(bundle.get("revocation_snapshot"), dict) and bool(bundle["revocation_snapshot"])
    lab_only = bool(policy_info.get("lab_only"))
    return {
        "status": "VERIFIED_LAB_ONLY" if lab_only else "C132_ATTESTATION_VERIFIED_CANDIDATE",
        "verified": True,
        "cryptographic_signature_valid": True, "signature_reason": signature_reason,
        "challenge_and_measurement_binding_valid": True, "challenge_fresh_at_verification": True,
        "independence_references_structurally_present": independence_refs_present,
        # References are bound to a lab policy, but their external content and
        # the verifier's real-world independence have not been independently
        # authenticated by this local consumer.
        "independence_claims_authenticated": False,
        "independence_references_bound_to_policy": independence_refs_present,
        "revocation_snapshot_structurally_present": revocation_present,
        "revocation_snapshot_trusted_and_fresh": True, "issuer_policy_recognized": not lab_only,
        "durable_nonce_replay_registry_available": replay_consumed,
        "nonce_consumed_once": replay_consumed,
        "replay_store_guarantee": "ATOMIC_SQLITE_CANDIDATE_NO_ROLLBACK_RESISTANCE",
        "local_replay_checkpoint": replay_checkpoint if isinstance(replay_checkpoint, dict) else None,
        "external_rollback_checkpoint_request": (replay_store.prepare_external_checkpoint_request()
            if hasattr(replay_store, "prepare_external_checkpoint_request") else None),
        "rollback_resistance_proven": False,
        "external_monotonic_witness_required": True,
        "registration_gate": "NATIVE_AUTHORITY_REGISTRAR_UNAVAILABLE" if lab_only else "CANDIDATE_ONLY_NO_SOVEREIGN_REGISTRATION",
        # Signature, certificate, policy binding and revocation checks do not
        # authenticate the verifier's real-world independence. The evidence
        # references are structurally bound only; C132 must remain HOLD for
        # consumers that require an independent attestation until their
        # evidence is independently qualified.
        "independent_attestation": False,
        "independence_verification_status": "HOLD_INDEPENDENCE_EVIDENCE_CONTENT_NOT_AUTHENTICATED",
        "candidate_lab_attestation": lab_only,
        "policy_evidence": policy_info,
        "authorizing": False,
        "reason": "SYNTHETIC_LAB_ONLY" if lab_only else "VERIFIED_CANDIDATE_NOT_SOVEREIGN",
        "decision_authority": "KX108_ONLY",
    }


def resolve_c132_consumption_policy(policy_candidate: dict[str, Any], *,
                                    expected_policy_sha256: str | None,
                                    predecessor_envelopes: list[dict[str, Any]] | None,
                                    now: datetime | None = None) -> dict[str, Any]:
    """Check caller-pinned policy identity and the native signed succession.

    This is not a D8 freshness proof or an independence qualification.
    No configuration is sourced from the attestation envelope.
    """
    hold = {"policy_consumption_valid": False, "authorizing": False,
            "anti_rollback_proven": False}
    if (not isinstance(expected_policy_sha256, str) or len(expected_policy_sha256) != 64
            or any(c not in "0123456789abcdef" for c in expected_policy_sha256)):
        return {**hold, "reason": "C132_EXPECTED_POLICY_HASH_REQUIRED"}
    try:
        from scripts.obsidia_p1_genesis_g4q_v1 import verify_constituent_policy_for_consumption
        review = verify_constituent_policy_for_consumption(policy=policy_candidate,
            predecessor_envelopes=predecessor_envelopes, now=now)
    except Exception as exc:
        return {**hold, "reason": "C132_POLICY_LINEAGE_UNAVAILABLE:" + type(exc).__name__}
    if review.get("cryptographic_signature_valid") is not True or review.get("root_recognized") is not True:
        return {**hold, "reason": review.get("reason") or "C132_POLICY_SIGNATURE_REQUIRED"}
    if review.get("policy_sha256") != expected_policy_sha256:
        return {**hold, "reason": "C132_CONFIGURED_POLICY_HASH_MISMATCH"}
    if review.get("policy_consumption_valid") is not True:
        return {**hold, "reason": review.get("policy_consumption_reason") or "C132_POLICY_SUCCESSION_REQUIRED"}
    # The G4Q bootstrap exception must never apply to a C132 verifier policy.
    if not isinstance(review.get("succession_review"), dict) or review["succession_review"].get("successor_signature_verified") is not True:
        return {**hold, "reason": "C132_OPERATIONAL_POLICY_SUCCESSION_REQUIRED"}
    return {**hold, "policy_consumption_valid": True, "reason": None,
            "policy_sha256": expected_policy_sha256}


def native_c132_attestation_verifier(measurement: dict[str, Any], attestation: dict[str, Any], *,
                                    replay_store: CandidateSQLiteNonceStore | None = None,
                                    require_policy_lineage: bool = False,
                                    expected_policy_sha256: str | None = None,
                                    policy_predecessors: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Use caller-owned configuration. Direct diagnostic calls remain candidate-only;
    Guard always requires signed lineage. Neither path establishes independence."""
    challenge = attestation.get("challenge") if isinstance(attestation, dict) else None
    bundle = attestation.get("bundle") if isinstance(attestation, dict) else None
    if not isinstance(challenge, dict) or not isinstance(bundle, dict):
        return {"verified": False, "status": "HOLD_C132_ENVELOPE_INVALID",
                "reason": "C132_CHALLENGE_AND_BUNDLE_REQUIRED"}
    policy_candidate = attestation.get("trust_policy_candidate")
    if not isinstance(policy_candidate, dict):
        return {"verified": False, "status": "HOLD_C132_PINNED_TRUST_POLICY_UNAVAILABLE",
                "reason": "C132_TRUST_POLICY_CANDIDATE_REQUIRED",
                "nonce_consumed_once": False, "replay_store_updated": False,
                "authorizing": False, "decision_authority": "KX108_ONLY"}
    if policy_candidate.get("schema") == "P1_C132_SYNTHETIC_LAB_POLICY_V1":
        return {"verified": False, "status": "HOLD_PRODUCTION_CONSUMER_REJECTS_LAB_POLICY",
                "reason": "USE_EXPLICIT_LAB_VALIDATION_PATH",
                "nonce_consumed_once": False, "replay_store_updated": False,
                "authorizing": False, "decision_authority": "KX108_ONLY"}
    resolution = resolve_native_c132_trust_policy(policy_candidate)
    if resolution.get("cryptographic_signature_valid") is not True:
        return {"verified": False, "status": "HOLD_C132_PINNED_TRUST_POLICY_UNRESOLVED",
                "reason": resolution.get("reason"), "policy_resolution": resolution,
                "nonce_consumed_once": False, "replay_store_updated": False,
                "authorizing": False, "decision_authority": "KX108_ONLY"}
    # The producer signs the measurement before attaching the signed envelope.
    # Validate outer integrity before recovering that original projection.
    if not isinstance(measurement, dict):
        return {"verified": False, "status": "HOLD_MEASUREMENT_INTEGRITY_INVALID",
                "reason": "MEASUREMENT_INTEGRITY_INVALID", "authorizing": False}
    original = dict(measurement)
    outer_integrity = original.pop("integrity_sha256", None)
    if not isinstance(outer_integrity, str) or _sha256(original) != outer_integrity:
        return {"verified": False, "status": "HOLD_MEASUREMENT_INTEGRITY_INVALID",
                "reason": "MEASUREMENT_INTEGRITY_INVALID", "authorizing": False}
    if original.get("independent_attestation") is not None:
        if original["independent_attestation"] != attestation:
            return {"verified": False, "status": "HOLD_C132_ENVELOPE_BINDING_MISMATCH",
                    "reason": "C132_ENVELOPE_BINDING_MISMATCH", "authorizing": False}
        original["independent_attestation"] = None
    original["integrity_sha256"] = _sha256(original)
    if replay_store is not None and type(replay_store) is not CandidateSQLiteNonceStore:
        return {"verified": False, "status": "HOLD_C132_REPLAY_STORE_TYPE_INVALID",
                "reason": "C132_NATIVE_SQLITE_REPLAY_STORE_REQUIRED", "authorizing": False}
    now = datetime.now(timezone.utc)
    if require_policy_lineage:
        lineage = resolve_c132_consumption_policy(policy_candidate,
            expected_policy_sha256=expected_policy_sha256,
            predecessor_envelopes=policy_predecessors, now=now)
        if lineage.get("policy_consumption_valid") is not True:
            return {"verified": False, "status": "HOLD_C132_POLICY_SUCCESSION_NOT_VERIFIED",
                    "reason": lineage.get("reason"), "nonce_consumed_once": False,
                    "replay_store_updated": False, "independent_attestation": False,
                    "authorizing": False, "decision_authority": "KX108_ONLY"}
    result = verify_c132_measurement_attestation(original, challenge=challenge,
        bundle=bundle, trust_policy=policy_candidate, replay_store=replay_store, now=now)
    result["policy_lineage_verified"] = bool(require_policy_lineage)
    result["configured_policy_sha256"] = expected_policy_sha256 if require_policy_lineage else None
    return result


@dataclass(frozen=True)
class RuleMeasurement:
    rule_id: str
    rule_version: str
    domain: str
    observed_value: Any
    producer_id: str
    provenance: dict[str, Any]
    proposal_id: str
    batch_execution_id: str
    proposal_hash: str
    candidate_patch_hash: str
    scope_hash: str
    measured_at: str
    measure_age_s: float
    measure_valid: bool
    integrity_sha256: str
    independent_attestation: dict[str, Any] | None = None

    def payload(self) -> dict[str, Any]:
        value = asdict(self)
        value.pop("integrity_sha256")
        return value

    def with_integrity(self) -> "RuleMeasurement":
        from dataclasses import replace
        return replace(self, integrity_sha256=_sha256(self.payload()))


def scope_fingerprint(scope: Iterable[str]) -> str:
    return _sha256(sorted(str(p).replace("\\", "/") for p in scope))


def _run_git(args: list[str], cwd: Path) -> tuple[bool, str, str]:
    try:
        proc = subprocess.run(["git", *args], cwd=str(cwd), capture_output=True,
                              text=True, timeout=15, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, "", f"{type(exc).__name__}:{exc}"
    return proc.returncode == 0, proc.stdout.strip(), proc.stderr.strip()


def _source_provenance(path: Path, *, line_hint: str) -> dict[str, Any]:
    if not path.is_file():
        return {"source": str(path), "sha256": None, "line_hint": line_hint, "status": "MISSING"}
    return {"source": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "line_hint": line_hint, "status": "OBSERVED_SOURCE_BYTES"}


def collect_native_protection_observations(
    *, context_id: str, context_record_hash: str, batch_execution_id: str,
    child_execution_id: str, approval_id: str | None, test_result_id: str | None,
    proposal_id: str, proposal_hash: str, approved_scope: list[str],
    execution_dir: str | Path, pre_context_dir: str | Path,
    test_results_dir: str | Path, approval_request_path: str | Path | None = None,
) -> dict[str, Any]:
    """Read native P1 records and local Git facts; no writes, network, or writer.

    Legacy session booleans are intentionally not consumed: native adapters in
    this tree contain hard-coded compatibility defaults for those fields.
    """
    from scripts import obsidia_batch_execution as execution
    from scripts import obsidia_pre_execution_context as pre_context
    from scripts import obsidia_test_contract as test_contracts

    observed_at = datetime.now(timezone.utc).isoformat()
    ctx = pre_context.load_pre_execution_context_record(context_id, Path(pre_context_dir))
    ctx_ok, ctx_reason = pre_context.verify_pre_execution_context_record(ctx)
    if not ctx_ok or not ctx or ctx.get("context_record_hash") != context_record_hash:
        return {"status": "HOLD", "reason": f"PRE_CONTEXT_UNVERIFIED:{ctx_reason}",
                "observed_at": observed_at, "provenance": {"producer_id": PRODUCER_ID}}

    envelope = execution._load_execution(batch_execution_id, Path(execution_dir))
    child = next((c for c in (envelope or {}).get("children", [])
                  if c.get("child_execution_id") == child_execution_id), None)
    envelope_ok = bool(
        envelope and envelope.get("integrity_verified") is True and child
        and envelope.get("execution_authority_hash") == execution.compute_execution_authority_hash(envelope)
        and child.get("precondition_integrity_hash") == execution.compute_child_precondition_integrity_hash(child)
        and envelope.get("pre_execution_context_id") == context_id
        and envelope.get("pre_execution_context_record_hash") == context_record_hash
    )
    if not envelope_ok:
        return {"status": "HOLD", "reason": "EXECUTION_OR_CHILD_BINDING_UNVERIFIED",
                "observed_at": observed_at, "provenance": {"producer_id": PRODUCER_ID}}

    approval = execution.load_approval_artifact(approval_id, execution_dir=Path(execution_dir))
    approval_ok, approval_reason = execution.verify_approval_artifact(approval)
    approval_bound = bool(approval_ok and approval
                          and approval.get("execution_authority_hash") == envelope.get("execution_authority_hash")
                          and approval.get("approval_id") == approval_id)

    test_result = test_contracts.load_test_contract_result(test_result_id, Path(test_results_dir))
    test_ok, test_reason = test_contracts.verify_test_contract_result_artifact(test_result)
    test_bound = bool(test_ok and test_result
                      and test_result.get("batch_execution_id") == batch_execution_id
                      and test_result.get("child_execution_id") == child_execution_id
                      and test_result.get("approval_id") == approval_id
                      and test_result.get("execution_authority_hash") == envelope.get("execution_authority_hash"))

    request = None
    request_ok = False
    interaction_ok = False
    request_reason = "APPROVAL_REQUEST_PATH_NOT_PROVIDED"
    candidate_patch_paths: list[str] = []
    candidate_patch_hash = None
    evidence_refs: list[dict[str, Any]] = []
    if approval_request_path is not None:
        try:
            from scripts.obsidia_build_pre_approval_cli_v1 import validate_request
            requested_path = Path(approval_request_path).resolve()
            request_candidates = [requested_path] + sorted(
                p.resolve() for p in requested_path.parent.glob("approval_request*.json")
                if p.resolve() != requested_path
            )
            validated = None
            for candidate_request_path in request_candidates:
                try:
                    candidate_request, candidate_envelope, candidate_child = validate_request(
                        candidate_request_path, execution_dir, enforce_expiry=False,
                    )
                    candidate_patch = Path(candidate_request["candidate_patch_path"])
                    candidate_marker = candidate_patch.resolve().parent / "approval_consumed.once"
                    candidate_interaction_path = candidate_patch.resolve().parent / "approval_interaction_result.json"
                    candidate_interaction = json.loads(candidate_interaction_path.read_text(encoding="utf-8")) if candidate_interaction_path.is_file() else {}
                    if (candidate_marker.is_file()
                            and candidate_marker.read_text(encoding="utf-8") == candidate_request.get("nonce")
                            and candidate_interaction.get("approval_id") == approval_id):
                        validated = (candidate_request_path, candidate_request, candidate_envelope,
                                     candidate_child, candidate_patch, candidate_marker,
                                     candidate_interaction_path, candidate_interaction)
                        break
                except Exception:
                    continue
            if validated is None:
                raise ValueError("NO_CONSUMED_APPROVAL_REQUEST_MATCHES_NONCE_AND_APPROVAL")
            (validated_request_path, request, request_envelope, request_child, patch_path,
             consumed_path, interaction_path, interaction) = validated
            patch_path = Path(request["candidate_patch_path"])
            patch_bytes = patch_path.read_bytes()
            candidate_patch_hash = hashlib.sha256(patch_bytes).hexdigest()
            patch_digest_ok = candidate_patch_hash == request.get("candidate_patch_sha256")
            candidate_patch_paths = sorted({
                line[6:].strip() for line in patch_bytes.decode("utf-8", errors="strict").splitlines()
                if line.startswith("+++ b/")
            })
            interaction_ok = bool(
                consumed_path.is_file()
                and consumed_path.read_text(encoding="utf-8") == request.get("nonce")
                and interaction.get("status") == "HUMAN_INTERACTIVE_APPROVAL_STORED_AND_NATIVE_VALIDATED"
                and interaction.get("approval_id") == approval_id
                and interaction.get("approval_record_hash") == (approval or {}).get("approval_record_hash")
                and interaction.get("native_structure_valid") is True
                and interaction.get("native_envelope_binding_valid") is True
            )
            request_ok = bool(
                patch_digest_ok and candidate_patch_paths
                and set(candidate_patch_paths).issubset(set(approved_scope))
                and interaction_ok and approval_bound
                and request.get("proposal_id") == proposal_id
                and request.get("proposal_sha256") == proposal_hash
                and request.get("batch_execution_id") == batch_execution_id
                and request.get("child_execution_id") == child_execution_id
                and request.get("candidate_scope") == approved_scope
                and request_envelope.get("execution_authority_hash") == envelope.get("execution_authority_hash")
                and request_child.get("child_execution_id") == child_execution_id
            )
            request_reason = None if request_ok else "APPROVAL_REQUEST_BINDING_MISMATCH"
            if request_ok:
                evidence_refs.extend([
                    {"evidence_id": "proposal", "source": request["proposal_path"], "sha256": request["proposal_sha256"]},
                    {"evidence_id": "candidate_patch", "source": str(patch_path), "sha256": candidate_patch_hash},
                    {"evidence_id": "approval_request", "source": str(validated_request_path),
                     "sha256": hashlib.sha256(validated_request_path.read_bytes()).hexdigest()},
                    {"evidence_id": "approval_interaction", "source": str(interaction_path),
                     "sha256": hashlib.sha256(interaction_path.read_bytes()).hexdigest()},
                ])
        except Exception as exc:
            request_reason = f"APPROVAL_REQUEST_INVALID:{type(exc).__name__}:{exc}"

    execution_root = Path(ctx["execution_worktree_path"]).resolve()
    main_root = Path(ctx["repository_root"]).resolve()
    isolation = pre_context.derive_isolation_evidence(
        execution_root, ctx["branch_name"], ctx["base_sha"], ctx["target_path"],
        ctx["target_pre_sha256"], main_root,
    )
    # Read-only Git observations distinguish current repository facts from
    # application policy and from operating-system confinement.
    top_ok, git_root, top_err = _run_git(["rev-parse", "--show-toplevel"], execution_root)
    head_ok, head, head_err = _run_git(["rev-parse", "HEAD"], execution_root)
    branch_ok, branch, branch_err = _run_git(["branch", "--show-current"], execution_root)
    status_ok, status, status_err = _run_git(["status", "--porcelain=v1", "-uall"], execution_root)
    base = str(ctx.get("base_sha") or "")
    ahead_ok, commits_ahead, ahead_err = _run_git(["rev-list", "--count", f"{base}..HEAD"], execution_root) if base else (False, "", "BASE_SHA_MISSING")
    merges_ok, merges, merges_err = _run_git(["rev-list", "--merges", f"{base}..HEAD"], execution_root) if base else (False, "", "BASE_SHA_MISSING")

    runtime_rel = Path(*Path(__file__).resolve().parents[1].parts[-2:])
    scripts = execution_root / runtime_rel / "scripts"
    legacy_guard_source = _source_provenance(scripts / "obsidure_bounded_apply.py",
                                             line_hint="run_bounded_apply P1_P0_LEGACY_APPLY_DISABLED")
    governed_write_guard_source = _source_provenance(scripts / "obsidia_governed_write_guard_v0.py",
                                                     line_hint="assert_isolated_non_canonical_write_root")
    acl_producer_source = _source_provenance(scripts / "obsidia_windows_acl_scope_v1.py",
                                             line_hint="observe_effective_file_rights")
    writer_source = _source_provenance(scripts / "obsidia_governed_writer_v1.py",
                                       line_hint="ACTIVE_IPC_CHANNEL")
    try:
        from scripts.obsidia_windows_acl_scope_v1 import observe_effective_file_rights
        execution_acl = observe_effective_file_rights(execution_root)
        repository_acl = observe_effective_file_rights(main_root)
    except Exception as exc:
        execution_acl = {"status": "UNKNOWN_ACL_OBSERVER_ERROR", "reason": type(exc).__name__,
                         "effective_rights": None, "permission_mutated": False}
        repository_acl = dict(execution_acl)
    writer_text = ((execution_root / runtime_rel / "scripts" / "obsidia_governed_writer_v1.py")
                   .read_text(encoding="utf-8", errors="replace") if writer_source["status"] != "MISSING" else "")
    writer_channel_active = 'ACTIVE_IPC_CHANNEL = True' in writer_text
    build_policy_path = execution_root / runtime_rel / "scripts" / "obsidia_build.py"
    build_policy_text = (build_policy_path.read_text(encoding="utf-8", errors="replace")
                         if build_policy_path.is_file() else "")
    declared_auto_flags = {
        name: ("DECLARED_TRUE_IN_BUILD_PLAN_SOURCE" if f'"{name}":  True' in build_policy_text
               or f'"{name}": True' in build_policy_text else "NOT_FOUND_IN_BUILD_PLAN_SOURCE")
        for name in ("auto_commit_disabled", "auto_push_disabled", "auto_merge_disabled")
    }
    legacy_guard_text = (scripts / "obsidure_bounded_apply.py").read_text(encoding="utf-8", errors="replace") if legacy_guard_source["status"] != "MISSING" else ""
    application_legacy_apply_disabled = "raise PermissionError(\"P1_P0_LEGACY_APPLY_DISABLED\")" in legacy_guard_text

    proposal_digest_valid = len(proposal_hash) == 64 and all(c in "0123456789abcdef" for c in proposal_hash.lower())
    scope_hash = scope_fingerprint(approved_scope)
    bindings_valid = bool(request_ok and proposal_id and proposal_digest_valid and approved_scope
                          and child.get("target_path") in approved_scope
                          and ctx.get("approved_scope") == approved_scope)
    commit_status = "NOT_COMMITTED" if ahead_ok and commits_ahead == "0" else (
        "COMMITTED" if ahead_ok and commits_ahead.isdigit() and int(commits_ahead) > 0 else "UNKNOWN")
    merge_status = "NOT_MERGED" if merges_ok and not merges else (
        "MERGED" if merges_ok and merges else "UNKNOWN")
    # Pushing cannot be established from local Git state without a remote
    # query or an authenticated execution receipt. Network is deliberately off.
    push_status = "UNKNOWN_REMOTE_NOT_QUERIED"

    context_file = pre_context._context_path(context_id, Path(pre_context_dir))
    envelope_file = execution._execution_path(batch_execution_id, Path(execution_dir))
    try:
        approval_file = execution._approval_path(approval_id, Path(execution_dir)) if approval_id else None
    except (ValueError, TypeError):
        approval_file = None
    try:
        test_result_file = test_contracts._result_path(test_result_id, Path(test_results_dir)) if test_result_id else None
    except (ValueError, TypeError):
        test_result_file = None
    for evidence_id, evidence_path in (
        ("pre_execution_context", context_file), ("execution_envelope", envelope_file),
        ("approval_record", approval_file), ("test_contract_result", test_result_file),
    ):
        present = bool(evidence_path and evidence_path.is_file())
        evidence_refs.append({
            "evidence_id": evidence_id,
            "source": str(evidence_path) if evidence_path else None,
            "sha256": hashlib.sha256(evidence_path.read_bytes()).hexdigest() if present else None,
            "status": "OBSERVED_SOURCE_BYTES" if present else "MISSING_REQUIRED_EVIDENCE",
        })

    return {
        "schema": "P1_NATIVE_PROTECTION_OBSERVATIONS_V1",
        "status": "OBSERVED_WITH_UNKNOWN_PROTECTIONS",
        "observed_at": observed_at,
        "binding": {"proposal_id": proposal_id, "proposal_hash": proposal_hash,
                    "candidate_patch_hash": candidate_patch_hash,
                    "proposed_touched_files": candidate_patch_paths,
                    "batch_execution_id": batch_execution_id, "child_execution_id": child_execution_id,
                    "approval_id": approval_id, "context_id": context_id,
                    "context_record_hash": context_record_hash, "scope_hash": scope_hash,
                    "binding_valid": bindings_valid},
        "native_records": {"execution_envelope_verified": envelope_ok,
                           "approval_verified": approval_bound,
                           "approval_reason": approval_reason,
                           "approval_request_verified": request_ok,
                           "approval_interaction_nonce_and_record_link_verified": interaction_ok,
                           "approval_request_reason": request_reason,
                           "test_result_verified": test_bound,
                           "test_result_reason": test_reason,
                           "test_result_status": (test_result or {}).get("aggregate_status")},
        "evidence_refs": evidence_refs,
        "pre_context": {k: ctx.get(k) for k in ("base_sha", "manifest_sha256", "approved_scope",
                                                  "protected_scope_status", "target_path",
                                                  "target_pre_sha256", "repository_root",
                                                  "execution_worktree_path", "branch_name")},
        "application_protection": {
            "legacy_direct_apply_disabled": application_legacy_apply_disabled,
            "legacy_guard_source": legacy_guard_source,
            "governed_write_guard_source": governed_write_guard_source,
            "declared_configuration": declared_auto_flags,
            "effective_auto_action_protection": "UNKNOWN_DECLARATION_IS_NOT_EFFECTIVE_ENFORCEMENT",
        },
        "git_protection_and_state": {
            "isolation": isolation, "repo_root": git_root if top_ok else None,
            "head": head if head_ok else None, "branch": branch if branch_ok else None,
            "dirty": bool(status) if status_ok else None, "status_output_sha256": hashlib.sha256(status.encode()).hexdigest() if status_ok else None,
            "commit_status": commit_status, "push_status": push_status, "merge_status": merge_status,
            "command_errors": {"repo_root": top_err, "head": head_err, "branch": branch_err,
                               "status": status_err, "commit": ahead_err, "merge": merges_err},
        },
        "os_isolation": {
            "status": "OBSERVED_CURRENT_TOKEN_ONLY_NOT_INDEPENDENTLY_ATTESTED",
            "declared_isolation": {
                "worktree_isolated": ctx.get("worktree_isolated"),
                "branch_isolated": ctx.get("branch_isolated"),
            },
            "configured_or_applicable_protection": {
                "writer_ipc_active": writer_channel_active,
                "writer_service_identity_separation": "NOT_ESTABLISHED_BY_SOURCE_OR_PRE_CONTEXT",
                "acl_contract_source": acl_producer_source,
                "writer_source": writer_source,
            },
            "observed_effective_rights": {
                "execution_worktree": execution_acl,
                "repository_root": repository_acl,
            },
            "independent_attestation": False,
            "no_host_permissions_changed": True,
        },
        "action_observation": {
            "configuration_declared": declared_auto_flags,
            "protection_effective": "UNKNOWN_NO_ENFORCEMENT_PROOF",
            "commit": {"status": commit_status, "meaning": "OBSERVED_SINCE_BOUND_BASE_ONLY"},
            "merge": {"status": merge_status, "meaning": "OBSERVED_SINCE_BOUND_BASE_ONLY"},
            "push": {"status": push_status, "meaning": "NO_REMOTE_OPERATION_PERFORMED_OR_QUERIED"},
            "absence_is_not_effective_prohibition": True,
        },
        "writer_invoked": False,
        "network_used": False,
        "decision_authority": DECISION_AUTHORITY,
        "sovereign_allow": False,
    }


def build_measurement_set_from_native_observations(
    observations: dict[str, Any], *, proposal_id: str, proposal_hash: str,
    batch_execution_id: str, approved_scope: list[str],
) -> list[RuleMeasurement]:
    """Project authentic native observations into the nine atomic contracts.

    Unknown protection configuration is retained as None/UNKNOWN. This
    function never infers a disabled guard from the absence of an action.
    """
    from scripts.obsidia_tooling_build_rule_candidates_v1 import TOOLING_BUILD_ATOMIC_RULE_CANDIDATES
    if observations.get("status") != "OBSERVED_WITH_UNKNOWN_PROTECTIONS":
        return []
    native = observations.get("native_records") or {}
    ctx = observations.get("git_protection_and_state") or {}
    isolation = ctx.get("isolation") or {}
    binding = observations.get("binding") or {}
    actual_touched_files = sorted(set(binding.get("proposed_touched_files") or []))
    observed_context = observations.get("pre_context") or {}
    approved_scope = sorted(set(observed_context.get("approved_scope") or []))
    context_protected_status = observed_context.get("protected_scope_status")
    if context_protected_status == "VIOLATED" or (
        actual_touched_files and not set(actual_touched_files).issubset(set(approved_scope))
    ):
        measured_protected_status = "VIOLATED"
    elif (context_protected_status == "CLEAN" and binding.get("binding_valid")
          and actual_touched_files and isolation.get("status") == "ISOLATION_VERIFIED"):
        measured_protected_status = "CLEAN"
    else:
        measured_protected_status = "UNKNOWN"
    tests_status = "PASS" if native.get("test_result_verified") and native.get("test_result_status") == "ALL_REQUIRED_PASS" else "UNKNOWN"
    gates_status = "PASS" if (native.get("execution_envelope_verified") and native.get("approval_verified")
                              and native.get("approval_request_verified")) else "UNKNOWN"
    # This candidate record observes current Git state; it says nothing about
    # whether future commit/push/merge operations are prohibited.
    state = {
        "protected_scope_status": measured_protected_status,
        "approved_scope": approved_scope,
        "actual_touched_files": actual_touched_files,
        "tests_results": tests_status,
        "gates_results": gates_status,
        "contradictions": [],
        "unknowns": [] if measured_protected_status == "CLEAN" and tests_status == "PASS" and gates_status == "PASS" else ["NATIVE_EVIDENCE_INCOMPLETE"],
        "human_approval_status": "APPROVED" if native.get("approval_verified") else "UNKNOWN",
        "base_sha": (observations.get("pre_context") or {}).get("base_sha"),
        "manifest_hash": (observations.get("pre_context") or {}).get("manifest_sha256"),
        "worktree_isolated": isolation.get("worktree_isolated"),
        "branch_isolated": isolation.get("branch_isolated"),
        "decision_authority": observations.get("decision_authority"),
        "auto_commit_disabled": None,
        "auto_push_disabled": None,
        "auto_merge_disabled": None,
        "commit_status": ctx.get("commit_status", "UNKNOWN"),
        "push_status": ctx.get("push_status", "UNKNOWN"),
        "merge_status": ctx.get("merge_status", "UNKNOWN"),
    }
    # The measure producer implementation itself is identified by its bytes.
    producer_source = Path(__file__).resolve()
    producer_provenance = _source_provenance(producer_source, line_hint="collect_native_protection_observations")
    values = {contract.rule_id: dict(state) for contract in TOOLING_BUILD_ATOMIC_RULE_CANDIDATES}
    provenances = {
        contract.rule_id: {
            **producer_provenance,
            "channel": MEASUREMENT_CHANNEL,
            "input_evidence_refs": observations.get("evidence_refs", []),
            "proposal_binding": binding,
        }
        for contract in TOOLING_BUILD_ATOMIC_RULE_CANDIDATES
    }
    return build_candidate_rule_measurements(
        observed_value_by_rule=values, provenance_by_rule=provenances,
        proposal_id=proposal_id, batch_execution_id=batch_execution_id,
        proposal_hash=proposal_hash,
        candidate_patch_hash=str(binding.get("candidate_patch_hash") or ""),
        scope_hash=scope_fingerprint(approved_scope),
    )


def build_candidate_rule_measurements(
    *, observed_value_by_rule: dict[str, Any], provenance_by_rule: dict[str, dict[str, Any]],
    proposal_id: str, batch_execution_id: str, proposal_hash: str,
    candidate_patch_hash: str, scope_hash: str,
    producer_id: str = PRODUCER_ID, measured_at: str | None = None,
) -> list[RuleMeasurement]:
    """Create candidate payloads; the returned integrity hashes are not signatures."""
    from scripts.obsidia_tooling_build_rule_candidates_v1 import TOOLING_BUILD_ATOMIC_RULE_CANDIDATES
    timestamp = measured_at or datetime.now(timezone.utc).isoformat()
    measurements = []
    for contract in TOOLING_BUILD_ATOMIC_RULE_CANDIDATES:
        if contract.rule_id not in observed_value_by_rule or contract.rule_id not in provenance_by_rule:
            continue
        item = RuleMeasurement(
            rule_id=contract.rule_id, rule_version=contract.version, domain="tooling_build",
            observed_value=observed_value_by_rule[contract.rule_id], producer_id=producer_id,
            provenance=provenance_by_rule[contract.rule_id], proposal_id=proposal_id,
            batch_execution_id=batch_execution_id, proposal_hash=proposal_hash,
            candidate_patch_hash=candidate_patch_hash,
            scope_hash=scope_hash, measured_at=timestamp, measure_age_s=0.0,
            measure_valid=True, integrity_sha256="", independent_attestation=None,
        ).with_integrity()
        measurements.append(item)
    return measurements


def evaluate_candidate_measurements_with_guard(
    guard: Any, measurements: list[RuleMeasurement], *, expected_bindings: dict[str, str],
    attestation_verifier: Callable[[dict[str, Any], dict[str, Any]], bool] | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Delegate to Guard's explicitly non-authorizing candidate validator."""
    return guard.validate_candidate_rule_measurements(
        measurements, expected_bindings=expected_bindings,
        attestation_verifier=attestation_verifier, now=now,
    )
