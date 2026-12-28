from __future__ import annotations

import hashlib
import json
import os
import time
import stat
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set

from .sovereign_ticket import (
    SovereignTicket,
    verify_authenticator,
    verify_ticket_decision_binding,
    TICKET_VERSION_V1,
    TICKET_VERSION_V2,
)

_DEFAULT_STORE = os.path.join(
    os.path.dirname(__file__), "..", "..", "audit", "sovereign_tickets.jsonl"
)
_DEFAULT_CONSUMED_STORE = os.path.join(
    os.path.dirname(__file__), "..", "..", "audit", "consumed_nonces.jsonl"
)


class FileLock:
    """Verrou de fichier atomique compatible Windows et multi-processus."""
    def __init__(self, lock_path: str, timeout_s: float = 5.0, poll_interval_s: float = 0.01):
        self.lock_path = lock_path
        self.timeout_s = timeout_s
        self.poll_interval_s = poll_interval_s
        self.fd: Optional[int] = None
        self.poisoned = False

    def __enter__(self):
        start = time.monotonic()
        while True:
            try:
                self.fd = os.open(self.lock_path, os.O_CREAT | os.O_EXCL | os.O_RDWR)
                return self
            except (FileExistsError, PermissionError):
                if time.monotonic() - start > self.timeout_s:
                    raise TimeoutError(f"LOCK_TIMEOUT:{self.lock_path}")
                time.sleep(self.poll_interval_s)

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.fd is not None:
            try:
                held = os.fstat(self.fd)
                named = os.lstat(self.lock_path)
                same = (held.st_dev, held.st_ino) == (named.st_dev, named.st_ino)
            except OSError:
                same = False
            finally:
                os.close(self.fd)
                self.fd = None
            if same and not self.poisoned:
                os.remove(self.lock_path)


def store_ticket(ticket: SovereignTicket, store_path: str | None = None) -> None:
    path = store_path or _DEFAULT_STORE
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(ticket.to_dict(), ensure_ascii=False) + "\n")


def load_tickets(store_path: str | None = None) -> list[dict[str, Any]]:
    path = store_path or _DEFAULT_STORE
    if not os.path.exists(path):
        return []
    entries = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                entries.append(json.loads(line))
    return entries


def _identity(st):
    if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or getattr(st, "st_file_attributes", 0) & 0x400:
        raise PermissionError("NONCE_STORE_NOT_SINGLE_REGULAR")
    return (st.st_dev, st.st_ino)


def _read_records(fh):
    records = {}
    for line in fh:
        if not line.endswith("\n"):
            raise ValueError("NONCE_STORE_TORN_ROW")
        row = json.loads(line)
        if not isinstance(row, dict):
            raise ValueError("NONCE_STORE_INVALID_ROW")
        nonce, ticket, state = (row.get(k) for k in ("nonce", "ticket_id", "state"))
        if not isinstance(nonce, str) or not nonce or not isinstance(ticket, str) or not ticket or state not in ("RESERVED", "COMMITTED", "FAILED"):
            raise ValueError("NONCE_STORE_INVALID_ROW")
        prior = records.get(nonce)
        if prior is None:
            if state != "RESERVED":
                raise ValueError("NONCE_STORE_INVALID_INITIAL_STATE")
        elif prior["ticket_id"] != ticket or state == "RESERVED" or (prior["state"], state) not in (("RESERVED", "COMMITTED"), ("RESERVED", "FAILED"), ("COMMITTED", "FAILED"), ("FAILED", "FAILED")):
            raise ValueError("NONCE_STORE_INVALID_TRANSITION")
        records[nonce] = row
    return records


def load_consumed_nonces(store_path: str | None = None) -> dict[str, dict[str, Any]]:
    path = store_path or _DEFAULT_CONSUMED_STORE
    if not os.path.lexists(path):
        return {}
    identity = _identity(os.lstat(path))
    with open(path, "r", encoding="utf-8", newline="") as fh:
        if _identity(os.fstat(fh.fileno())) != identity:
            raise PermissionError("NONCE_STORE_IDENTITY_DRIFT")
        records = _read_records(fh)
        if _identity(os.lstat(path)) != identity:
            raise PermissionError("NONCE_STORE_IDENTITY_DRIFT")
        return records


def _transition(nonce, ticket_id, state, store_path, reason=""):
    if not isinstance(nonce, str) or not nonce or not isinstance(ticket_id, str) or not ticket_id:
        raise ValueError("NONCE_STORE_INVALID_IDENTITY")
    path = store_path or _DEFAULT_CONSUMED_STORE
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with FileLock(path + ".lock") as lock:
        # Never truncate or repair a ledger. Retain the lock on uncertain I/O.
        try:
            if os.path.lexists(path):
                identity = _identity(os.lstat(path))
                fh = open(path, "r+", encoding="utf-8", newline="")
            else:
                fh = open(path, "x+", encoding="utf-8", newline="")
                identity = _identity(os.fstat(fh.fileno()))
            with fh:
                if _identity(os.fstat(fh.fileno())) != identity:
                    raise PermissionError("NONCE_STORE_IDENTITY_DRIFT")
                records = _read_records(fh)
                prior = records.get(nonce)
                if state == "RESERVED":
                    if prior is not None:
                        return False
                else:
                    if prior is None or prior["ticket_id"] != ticket_id:
                        raise ValueError("NONCE_STORE_TRANSITION_OWNER")
                    if state == "COMMITTED" and prior["state"] != "RESERVED":
                        raise ValueError("NONCE_STORE_INVALID_TRANSITION")
                    if state == "FAILED" and prior["state"] == "FAILED":
                        return True
                if _identity(os.lstat(path)) != identity:
                    raise PermissionError("NONCE_STORE_IDENTITY_DRIFT")
                entry = {"nonce": nonce, "ticket_id": ticket_id, "state": state,
                         "timestamp": datetime.now(timezone.utc).isoformat()}
                if state == "FAILED":
                    entry["reason"] = reason
                fh.seek(0, os.SEEK_END)
                fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
                fh.flush()
                os.fsync(fh.fileno())
                if _identity(os.lstat(path)) != identity:
                    raise PermissionError("NONCE_STORE_IDENTITY_DRIFT")
            return True
        except (OSError, ValueError):
            lock.poisoned = True
            raise


def reserve_ticket_nonce(nonce: str, ticket_id: str, store_path: str | None = None) -> bool:
    if not nonce:
        return False
    return _transition(nonce, ticket_id, "RESERVED", store_path)


def commit_ticket_nonce(nonce: str, ticket_id: str, store_path: str | None = None) -> None:
    _transition(nonce, ticket_id, "COMMITTED", store_path)


def fail_ticket_nonce(nonce: str, ticket_id: str, reason: str = "", store_path: str | None = None) -> None:
    _transition(nonce, ticket_id, "FAILED", store_path, reason)


def verify_and_consume_sovereign_ticket(
    ticket: SovereignTicket | dict[str, Any] | None,
    required_scope: str | None = None,
    expected_action_id: str | None = None,
    action_payload: Any = None,
    store_path: str | None = None,
    consumed_store_path: str | None = None,
    decision_store_dir: Any = None,
    target_worktree: Any = None,
    base_sha: str = "",
    approved_scope: Any = None,
    execution_dir: Any = None,
    pre_execution_context_dir: Any = None,
    repo_root: Any = None,
    derived_authority_context: Any = None,
) -> SovereignTicket:
    """
    Validateur canonique unique des tickets souverains (Phase 2G).
    Exécute tous les contrôles d'authenticité, d'intégrité, de fraîcheur et d'anti-rejeu.

    KX108-K1 : la signature ne suffit pas. Avant toute réservation de nonce, la décision
    liée est rechargée depuis le magasin canonique et vérifiée (authentificateur du noyau,
    verdict ALLOW, identifiants, domaine, périmètre) ; la liaison d'entrée est obligatoire ;
    une décision n'adosse qu'une seule exécution.
    """
    if ticket is None:
        raise AssertionError("SOVEREIGN_TICKET_MISSING")

    if isinstance(ticket, dict):
        ticket = SovereignTicket.from_dict(ticket)

    # 1. Vérification de version
    if not ticket.version or ticket.version not in (TICKET_VERSION_V1, TICKET_VERSION_V2):
        raise AssertionError(f"SOVEREIGN_TICKET_UNSUPPORTED_VERSION:{ticket.version}")

    # 2. Vérification d'expiration & horodatage
    if not ticket.expires_at:
        raise AssertionError(f"SOVEREIGN_TICKET_NO_EXPIRATION:{ticket.ticket_id}")
    if ticket.is_expired():
        raise AssertionError(f"SOVEREIGN_TICKET_EXPIRED:{ticket.ticket_id}")

    # 3. Vérification de la porte décisionnelle
    if ticket.x108_gate != "ALLOW":
        raise AssertionError(f"SOVEREIGN_TICKET_NOT_ALLOW:{ticket.x108_gate}")

    # 4. Vérification du périmètre / scope
    if required_scope:
        if not ticket.is_valid_scope(required_scope):
            raise AssertionError(f"SOVEREIGN_TICKET_INVALID_SCOPE:{ticket.scope}!={required_scope}")

    # 5. Vérification de l'identifiant d'action
    if expected_action_id and ticket.action_id != expected_action_id:
        raise AssertionError(f"SOVEREIGN_TICKET_ACTION_MISMATCH:{ticket.action_id}!={expected_action_id}")

    # 6. Vérification du payload d'entrée (Input binding) — rendue obligatoire à l'étape 8 (K1)
    if action_payload is not None:
        if isinstance(action_payload, (dict, list)):
            calc_input_hash = hashlib.sha256(
                json.dumps(action_payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
            ).hexdigest()
        elif isinstance(action_payload, str):
            calc_input_hash = hashlib.sha256(action_payload.encode("utf-8")).hexdigest()
        elif isinstance(action_payload, bytes):
            calc_input_hash = hashlib.sha256(action_payload).hexdigest()
        else:
            calc_input_hash = hashlib.sha256(str(action_payload).encode("utf-8")).hexdigest()

        if not ticket.input_hash or ticket.input_hash != calc_input_hash:
            raise AssertionError(f"SOVEREIGN_TICKET_INPUT_MISMATCH:{ticket.input_hash}!={calc_input_hash}")

    # 7. Vérification de l'authenticité cryptographique (HMAC)
    if not verify_authenticator(ticket):
        raise AssertionError(f"SOVEREIGN_TICKET_AUTHENTICATOR_INVALID:{ticket.ticket_id}")

    # 8. Provenance souveraine (K1) : décision vérifiée et liaison d'entrée exigée AVANT toute réservation de nonce
    record = verify_ticket_decision_binding(
        ticket, decision_store_dir=decision_store_dir,
        action_payload=action_payload, target_worktree=target_worktree,
        base_sha=base_sha, approved_scope=approved_scope,
        execution_dir=execution_dir,
        pre_execution_context_dir=pre_execution_context_dir, repo_root=repo_root,
        derived_authority_context=derived_authority_context,
    )
    if action_payload is None:
        raise AssertionError(f"SOVEREIGN_TICKET_INPUT_BINDING_REQUIRED:{ticket.ticket_id}")

    # 9. Anti-rejeu atomique (Vérification et réservation du nonce)
    if not ticket.nonce:
        raise AssertionError(f"SOVEREIGN_TICKET_MISSING_NONCE:{ticket.ticket_id}")

    claimed = reserve_ticket_nonce(ticket.nonce, ticket.ticket_id, store_path=consumed_store_path)
    if not claimed:
        raise AssertionError(f"SOVEREIGN_TICKET_REPLAY_DETECTED:{ticket.nonce}")

    # 10. Une décision n'adosse qu'une seule exécution (K1)
    decision_marker = f"kx108-decision-record:{record['decision_record_id']}"
    if not reserve_ticket_nonce(decision_marker, ticket.ticket_id, store_path=consumed_store_path):
        fail_ticket_nonce(ticket.nonce, ticket.ticket_id, reason="DECISION_ALREADY_USED",
                          store_path=consumed_store_path)
        raise AssertionError(f"SOVEREIGN_TICKET_DECISION_ALREADY_USED:{record['decision_record_id']}")

    commit_ticket_nonce(ticket.nonce, ticket.ticket_id, store_path=consumed_store_path)
    commit_ticket_nonce(decision_marker, ticket.ticket_id, store_path=consumed_store_path)
    return ticket
