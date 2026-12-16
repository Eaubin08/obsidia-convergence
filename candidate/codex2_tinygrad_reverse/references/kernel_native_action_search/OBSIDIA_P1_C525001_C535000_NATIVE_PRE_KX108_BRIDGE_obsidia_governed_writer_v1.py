"""
obsidia_governed_writer_v1.py
=============================
Contrat préparatoire du writer Windows isolé (P1 C16251-C85000) :
OBSIDIA_GOVERNED_WRITER_V1.

Architecture :
  ObsidiaRequester --(IPC local authentifié, INACTIF)--> ObsidiaWriterSvc
      --> DOCTRINE BOUNDARY --> KX108_PRE --> CAPABILITY --> ÉCRITURE BORNÉE --> COMMIT

Aucun service OS installé. Aucun canal IPC actif ouvert. Aucun secret provisionné.
Sous Windows sans identités OS distinctes (OS_ISOLATION_PRECONDITIONS=NOT_MET),
ce module valide la logique du processus writer séparé, le contrat IPC préparatoire
et la séquence transactionnelle bornée, sans prétendre prouver l'isolation par ACL Windows.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import stat
import time
from pathlib import Path
from typing import Optional

WRITER_CONTRACT_ID = "OBSIDIA_GOVERNED_WRITER_V1"
IPC_SCHEMA_VERSION = 1
MAX_IPC_MESSAGE_BYTES = 65536
MAX_CLOCK_SKEW_SECONDS = 300
ACTIVE_IPC_CHANNEL = False

_PROTECTED_SEGMENTS = frozenset({".git", "sigma", "kx108", "obsidia_build.py"})
_FORBIDDEN_CALLER_FIELDS = frozenset({
    "allow",
    "x108_gate",
    "kx108_override",
    "bypass_kx108",
    "founder_override",
    "admin_override",
    "self_granted_permission",
})

OBSIDIA_WRITER_REQUEST_SCHEMA_V1 = {
    "schema_id": "OBSIDIA_WRITER_REQUEST_SCHEMA_V1",
    "schema_version": IPC_SCHEMA_VERSION,
    "required_fields": [
        "ipc_schema_version",
        "ipc_hmac",
        "requester_id",
        "batch_execution_id",
        "child_execution_id",
        "approval_id",
        "kx108_pre_decision_record_id",
        "kx108_pre_decision_record_hash",
        "execution_authority_hash",
        "target_rel_path",
        "source_content_sha256",
        "target_pre_sha256",
        "pre_execution_context_id",
    ],
    "optional_fields": [
        "ipc_nonce",
        "issued_at",
        "expires_at",
        "actor_role",
        "actor_id",
        "independently_authenticated",
        "delegated_mandate_actions",
        "delegation_revoked",
        "delegation_expires_at",
        "mandate_scope",
        "target_scope",
        "violates_prohibition",
        "human_risk_accepted",
        "retroactive_policy_claim",
        "cross_layer_transfer_attempt",
    ],
    "forbidden_fields": sorted(_FORBIDDEN_CALLER_FIELDS),
}

OBSIDIA_WRITER_RESPONSE_SCHEMA_V1 = {
    "schema_id": "OBSIDIA_WRITER_RESPONSE_SCHEMA_V1",
    "schema_version": IPC_SCHEMA_VERSION,
    "fields": {
        "status": "WRITER_COMMITTED | WRITER_RESERVED_READY_FOR_BOUNDED_WRITE | WRITER_HOLD",
        "reason": "str",
        "mutated": "bool",
        "capability_state": "Optional[str]",
        "target_post_sha256": "Optional[str]",
        "writer_contract": "str",
    },
}

OBSIDIA_WRITER_IPC_CONTRACT_V1 = {
    "contract_id": "OBSIDIA_WRITER_IPC_CONTRACT_V1",
    "writer_contract_id": WRITER_CONTRACT_ID,
    "schema_version": IPC_SCHEMA_VERSION,
    "transport_mode": "NAMED_PIPE_PREPARED_INACTIVE",
    "active_ipc_channel": ACTIVE_IPC_CHANNEL,
    "max_message_bytes": MAX_IPC_MESSAGE_BYTES,
    "max_clock_skew_seconds": MAX_CLOCK_SKEW_SECONDS,
    "authentication": "HMAC-SHA256 + canonical JSON + nonce anti-replay + TTL",
    "request_schema": OBSIDIA_WRITER_REQUEST_SCHEMA_V1,
    "response_schema": OBSIDIA_WRITER_RESPONSE_SCHEMA_V1,
    "error_codes": [
        "IPC_MALFORMED_NOT_DICT",
        "IPC_MESSAGE_TOO_LARGE",
        "IPC_SCHEMA_VERSION_MISMATCH",
        "IPC_FORBIDDEN_AUTHORITY_FIELD_FROM_REQUESTER",
        "IPC_HMAC_MISSING_OR_MALFORMED",
        "IPC_HMAC_INVALID",
        "IPC_NONCE_COLLISION_OR_REPLAY",
        "IPC_REQUEST_EXPIRED_OR_CLOCK_SKEW",
        "IPC_TIMEOUT_HOLD",
        "IPC_DISCONNECT_HOLD",
        "WRITER_UNAVAILABLE_HOLD",
        "DOCTRINE_HOLD",
        "TARGET_PATH_TRAVERSAL_REFUSED",
        "TARGET_PATH_PROTECTED_REFUSED",
        "HOLD_REPARSE_TARGET_OR_PARENT",
        "TARGET_ESCAPES_ALLOWED_ROOT",
        "SOURCE_BYTES_SHA256_MISMATCH",
        "TARGET_PREIMAGE_TOCTOU_MISMATCH",
        "WRITE_OR_FSYNC_FAILED_UNCERTAIN_HOLD",
    ],
}


def _is_reparse(p: Path) -> bool:
    try:
        if p.is_symlink():
            return True
        st = os.lstat(p)
        if getattr(st, "st_file_attributes", 0) & 0x0400:
            return True
        if stat.S_ISLNK(st.st_mode):
            return True
    except FileNotFoundError:
        return False
    except OSError:
        return True
    return False


def _validate_confined_dir(d: Path, label: str) -> Path:
    p = Path(d)
    if _is_reparse(p):
        raise PermissionError(f"HOLD_REPARSE_REFUSED:{label}")
    for parent in p.parents:
        if _is_reparse(parent):
            raise PermissionError(f"HOLD_REPARSE_PARENT_REFUSED:{label}")
    return p.resolve(strict=False)


def _canonical_ipc_body(msg: dict) -> bytes:
    filtered = {k: v for k, v in msg.items() if k != "ipc_hmac"}
    return json.dumps(filtered, sort_keys=True, separators=(",", ":")).encode("utf-8")


def sign_ipc_request(msg: dict, ipc_secret: bytes) -> dict:
    out = dict(msg)
    out["ipc_schema_version"] = IPC_SCHEMA_VERSION
    out["ipc_hmac"] = hmac.new(ipc_secret, _canonical_ipc_body(out), hashlib.sha256).hexdigest()
    return out


def verify_ipc_request(msg: dict, ipc_secret: bytes) -> tuple[bool, str]:
    if not isinstance(msg, dict):
        return False, "IPC_MALFORMED_NOT_DICT"
    try:
        raw_bytes = json.dumps(msg, sort_keys=True, separators=(",", ":")).encode("utf-8")
    except (TypeError, ValueError):
        return False, "IPC_MALFORMED_NOT_SERIALIZABLE"
    if len(raw_bytes) > MAX_IPC_MESSAGE_BYTES:
        return False, "IPC_MESSAGE_TOO_LARGE"
    if msg.get("ipc_schema_version") != IPC_SCHEMA_VERSION:
        return False, "IPC_SCHEMA_VERSION_MISMATCH"
    if any(k in msg for k in _FORBIDDEN_CALLER_FIELDS):
        return False, "IPC_FORBIDDEN_AUTHORITY_FIELD_FROM_REQUESTER"
    mac = msg.get("ipc_hmac")
    if not isinstance(mac, str) or len(mac) != 64:
        return False, "IPC_HMAC_MISSING_OR_MALFORMED"
    expected = hmac.new(ipc_secret, _canonical_ipc_body(msg), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(mac, expected):
        return False, "IPC_HMAC_INVALID"
    return True, "OK"


class ObsidiaRequester:
    """Demandeur sans capacité souveraine ni droit d'écriture cible."""

    def __init__(self, requester_id: str, ipc_secret: bytes) -> None:
        self.requester_id = requester_id
        self._ipc_secret = ipc_secret

    def build_request(self, payload: dict) -> dict:
        msg = dict(payload)
        msg["requester_id"] = self.requester_id
        return sign_ipc_request(msg, self._ipc_secret)


class ObsidiaWriterSvc:
    """Service writer logique borné (aucun service Windows réel installé)."""

    def __init__(
        self,
        *,
        ipc_secret: bytes,
        allowed_target_root: Path,
        journal_dir: Path,
        kx108_decision_dir: Path,
        execution_dir: Path,
        pre_execution_context_dir: Optional[Path] = None,
        available: bool = True,
    ) -> None:
        self._ipc_secret = ipc_secret
        self.allowed_target_root = allowed_target_root
        self.journal_dir = journal_dir
        self.kx108_decision_dir = kx108_decision_dir
        self.execution_dir = execution_dir
        self.pre_execution_context_dir = pre_execution_context_dir
        self.available = available
        self._seen_nonces: set[str] = set()

    def submit(
        self,
        msg: dict,
        *,
        now_ts: Optional[int] = None,
        timed_out: bool = False,
        disconnected: bool = False,
        execute_bounded_write: bool = False,
        source_bytes: Optional[bytes] = None,
    ) -> dict:
        if disconnected:
            return {
                "status": "WRITER_HOLD",
                "reason": "IPC_DISCONNECT_HOLD",
                "mutated": False,
                "writer_contract": WRITER_CONTRACT_ID,
            }
        if timed_out:
            return {
                "status": "WRITER_HOLD",
                "reason": "IPC_TIMEOUT_HOLD",
                "mutated": False,
                "writer_contract": WRITER_CONTRACT_ID,
            }
        if not self.available:
            return {
                "status": "WRITER_HOLD",
                "reason": "WRITER_UNAVAILABLE_HOLD",
                "mutated": False,
                "writer_contract": WRITER_CONTRACT_ID,
            }
        nonce = msg.get("ipc_nonce") if isinstance(msg, dict) else None
        if isinstance(nonce, str) and nonce:
            if nonce in self._seen_nonces:
                return {
                    "status": "WRITER_HOLD",
                    "reason": "IPC_NONCE_COLLISION_OR_REPLAY",
                    "mutated": False,
                    "writer_contract": WRITER_CONTRACT_ID,
                }
        cur = int(time.time()) if now_ts is None else now_ts
        issued_at = msg.get("issued_at") if isinstance(msg, dict) else None
        if issued_at is not None:
            if not isinstance(issued_at, int) or (issued_at - cur) > MAX_CLOCK_SKEW_SECONDS:
                return {
                    "status": "WRITER_HOLD",
                    "reason": "IPC_REQUEST_EXPIRED_OR_CLOCK_SKEW",
                    "mutated": False,
                    "writer_contract": WRITER_CONTRACT_ID,
                }
        exp = msg.get("expires_at") if isinstance(msg, dict) else None
        if exp is not None:
            if not isinstance(exp, int) or cur >= exp:
                return {
                    "status": "WRITER_HOLD",
                    "reason": "IPC_REQUEST_EXPIRED_OR_CLOCK_SKEW",
                    "mutated": False,
                    "writer_contract": WRITER_CONTRACT_ID,
                }
        res = handle_writer_ipc_request(
            msg,
            ipc_secret=self._ipc_secret,
            allowed_target_root=self.allowed_target_root,
            journal_dir=self.journal_dir,
            kx108_decision_dir=self.kx108_decision_dir,
            execution_dir=self.execution_dir,
            pre_execution_context_dir=self.pre_execution_context_dir,
            now_ts=cur,
            execute_bounded_write=execute_bounded_write,
            source_bytes=source_bytes,
        )
        if isinstance(nonce, str) and nonce:
            self._seen_nonces.add(nonce)
        return res


def _check_doctrine_boundary_if_present(msg: dict, now_ts: int) -> Optional[str]:
    if "actor_role" not in msg:
        return None
    import obsidia_doctrine_authority_boundary_v1 as DAB

    req = DAB.ActorRequest(
        actor_id=str(msg.get("actor_id") or msg.get("requester_id") or ""),
        actor_role=str(msg.get("actor_role") or ""),
        requested_action="EXECUTE_WRITE",
        target_domain="TOOLING_BUILD",
        independently_authenticated=bool(msg.get("independently_authenticated", False)),
        has_verified_kx108_pre=True,  # Vérifié ensuite indépendamment par reserve_capability
        violates_prohibition=bool(msg.get("violates_prohibition", False)),
        human_risk_accepted=bool(msg.get("human_risk_accepted", False)),
        retroactive_policy_claim=bool(msg.get("retroactive_policy_claim", False)),
        self_granted_permission=False,
        delegated_mandate_actions=frozenset(msg.get("delegated_mandate_actions") or ()),
        delegation_revoked=bool(msg.get("delegation_revoked", False)),
        delegation_expires_at=msg.get("delegation_expires_at"),
        current_timestamp=now_ts,
        cross_layer_transfer_attempt=bool(msg.get("cross_layer_transfer_attempt", False)),
        target_scope=str(msg.get("target_scope") or ""),
        mandate_scope=frozenset(msg.get("mandate_scope") or ()),
    )
    out = DAB.evaluate_doctrine_boundary(req)
    if out.get("verdict") != "DOCTRINE_ADMISSIBLE_PENDING_KX108":
        return f"DOCTRINE_HOLD:{out.get('reason')}"
    return None


def handle_writer_ipc_request(
    msg: dict,
    *,
    ipc_secret: bytes,
    allowed_target_root: Path,
    journal_dir: Path,
    kx108_decision_dir: Path,
    execution_dir: Path,
    pre_execution_context_dir: Optional[Path] = None,
    now_ts: Optional[int] = None,
    execute_bounded_write: bool = False,
    source_bytes: Optional[bytes] = None,
) -> dict:
    """
    Point d'entrée unique du processus writer isolé.
    Recharge indépendamment toutes les preuves depuis les magasins canoniques.
    """
    ok_ipc, why_ipc = verify_ipc_request(msg, ipc_secret)
    if not ok_ipc:
        return {
            "status": "WRITER_HOLD",
            "reason": why_ipc,
            "mutated": False,
            "writer_contract": WRITER_CONTRACT_ID,
        }

    req_fields = (
        "batch_execution_id", "child_execution_id", "approval_id",
        "kx108_pre_decision_record_id", "kx108_pre_decision_record_hash",
        "execution_authority_hash", "target_rel_path",
        "source_content_sha256", "target_pre_sha256", "pre_execution_context_id",
    )
    for f in req_fields:
        if not isinstance(msg.get(f), str) or not msg[f]:
            return {
                "status": "WRITER_HOLD",
                "reason": f"IPC_MISSING_FIELD:{f}",
                "mutated": False,
                "writer_contract": WRITER_CONTRACT_ID,
            }

    cur_ts = int(time.time()) if now_ts is None else now_ts
    doc_err = _check_doctrine_boundary_if_present(msg, cur_ts)
    if doc_err is not None:
        return {
            "status": "WRITER_HOLD",
            "reason": doc_err,
            "mutated": False,
            "writer_contract": WRITER_CONTRACT_ID,
        }

    rel = msg["target_rel_path"].replace("\\", "/")
    if rel.startswith("/") or ".." in rel.split("/") or ":" in rel:
        return {
            "status": "WRITER_HOLD",
            "reason": "TARGET_PATH_TRAVERSAL_REFUSED",
            "mutated": False,
            "writer_contract": WRITER_CONTRACT_ID,
        }
    if any(seg.lower() in _PROTECTED_SEGMENTS for seg in rel.split("/")):
        return {
            "status": "WRITER_HOLD",
            "reason": "TARGET_PATH_PROTECTED_REFUSED",
            "mutated": False,
            "writer_contract": WRITER_CONTRACT_ID,
        }

    try:
        root_res = _validate_confined_dir(allowed_target_root, "allowed_target_root")
        jdir_res = _validate_confined_dir(journal_dir, "journal_dir")
    except PermissionError as exc:
        return {
            "status": "WRITER_HOLD",
            "reason": str(exc),
            "mutated": False,
            "writer_contract": WRITER_CONTRACT_ID,
        }

    tgt = root_res / rel
    if _is_reparse(tgt) or _is_reparse(tgt.parent):
        return {
            "status": "WRITER_HOLD",
            "reason": "HOLD_REPARSE_TARGET_OR_PARENT",
            "mutated": False,
            "writer_contract": WRITER_CONTRACT_ID,
        }
    try:
        tgt.resolve(strict=False).relative_to(root_res)
    except Exception:
        return {
            "status": "WRITER_HOLD",
            "reason": "TARGET_ESCAPES_ALLOWED_ROOT",
            "mutated": False,
            "writer_contract": WRITER_CONTRACT_ID,
        }

    import obsidia_governed_write_capability_v1 as CAP
    cap = CAP.GovernedWriteCapability(
        capability_id=f"wcap-{msg['kx108_pre_decision_record_id']}",
        kx108_pre_decision_record_id=msg["kx108_pre_decision_record_id"],
        kx108_pre_decision_record_hash=msg["kx108_pre_decision_record_hash"],
        execution_authority_hash=msg["execution_authority_hash"],
        approval_id=msg["approval_id"],
        batch_execution_id=msg["batch_execution_id"],
        child_execution_id=msg["child_execution_id"],
        operation_type="UPDATE_TARGET_FROM_SOURCE",
        target_rel_path=rel,
        source_content_sha256=msg["source_content_sha256"],
        target_pre_sha256=msg["target_pre_sha256"],
        pre_execution_context_id=msg["pre_execution_context_id"],
    )
    res = CAP.reserve_capability(
        cap, jdir_res,
        kx108_decision_dir=kx108_decision_dir,
        execution_dir=execution_dir,
        pre_execution_context_dir=pre_execution_context_dir,
    )
    if not res.get("ok"):
        return {
            "status": "WRITER_HOLD",
            "reason": res.get("reason"),
            "mutated": False,
            "writer_contract": WRITER_CONTRACT_ID,
        }

    if not execute_bounded_write:
        return {
            "status": "WRITER_RESERVED_READY_FOR_BOUNDED_WRITE",
            "reason": "CAPABILITY_RESERVED",
            "mutated": False,
            "capability_state": CAP.STATE_RESERVED,
            "writer_contract": WRITER_CONTRACT_ID,
        }

    if source_bytes is None or hashlib.sha256(source_bytes).hexdigest() != msg["source_content_sha256"]:
        CAP.transition_capability_state(
            cap.kx108_pre_decision_record_id,
            CAP.STATE_UNCERTAIN_CRASH_HOLD,
            jdir_res,
            detail="source_bytes_sha256_mismatch",
        )
        return {
            "status": "WRITER_HOLD",
            "reason": "SOURCE_BYTES_SHA256_MISMATCH",
            "mutated": False,
            "capability_state": CAP.STATE_UNCERTAIN_CRASH_HOLD,
            "writer_contract": WRITER_CONTRACT_ID,
        }

    # Re-vérification TOCTOU de la pré-image juste avant écriture
    if _is_reparse(tgt) or _is_reparse(tgt.parent):
        CAP.transition_capability_state(
            cap.kx108_pre_decision_record_id,
            CAP.STATE_UNCERTAIN_CRASH_HOLD,
            jdir_res,
            detail="reparse_detected_before_write",
        )
        return {
            "status": "WRITER_HOLD",
            "reason": "HOLD_REPARSE_TARGET_OR_PARENT",
            "mutated": False,
            "capability_state": CAP.STATE_UNCERTAIN_CRASH_HOLD,
            "writer_contract": WRITER_CONTRACT_ID,
        }

    if msg["target_pre_sha256"] == "ABSENT":
        if tgt.exists():
            CAP.transition_capability_state(
                cap.kx108_pre_decision_record_id,
                CAP.STATE_UNCERTAIN_CRASH_HOLD,
                jdir_res,
                detail="target_unexpectedly_exists",
            )
            return {
                "status": "WRITER_HOLD",
                "reason": "TARGET_PREIMAGE_TOCTOU_MISMATCH",
                "mutated": False,
                "capability_state": CAP.STATE_UNCERTAIN_CRASH_HOLD,
                "writer_contract": WRITER_CONTRACT_ID,
            }
    else:
        if not tgt.exists():
            CAP.transition_capability_state(
                cap.kx108_pre_decision_record_id,
                CAP.STATE_UNCERTAIN_CRASH_HOLD,
                jdir_res,
                detail="target_missing_before_write",
            )
            return {
                "status": "WRITER_HOLD",
                "reason": "TARGET_PREIMAGE_TOCTOU_MISMATCH",
                "mutated": False,
                "capability_state": CAP.STATE_UNCERTAIN_CRASH_HOLD,
                "writer_contract": WRITER_CONTRACT_ID,
            }
        cur_pre_sha = hashlib.sha256(tgt.read_bytes()).hexdigest()
        if cur_pre_sha != msg["target_pre_sha256"]:
            CAP.transition_capability_state(
                cap.kx108_pre_decision_record_id,
                CAP.STATE_UNCERTAIN_CRASH_HOLD,
                jdir_res,
                detail="target_preimage_drifted",
            )
            return {
                "status": "WRITER_HOLD",
                "reason": "TARGET_PREIMAGE_TOCTOU_MISMATCH",
                "mutated": False,
                "capability_state": CAP.STATE_UNCERTAIN_CRASH_HOLD,
                "writer_contract": WRITER_CONTRACT_ID,
            }

    t_pending = CAP.transition_capability_state(
        cap.kx108_pre_decision_record_id,
        CAP.STATE_WRITTEN_PENDING_COMMIT,
        jdir_res,
        detail="bounded_write_starting",
    )
    if not t_pending.get("ok"):
        return {
            "status": "WRITER_HOLD",
            "reason": t_pending.get("reason"),
            "mutated": False,
            "capability_state": t_pending.get("state", CAP.STATE_UNCERTAIN_CRASH_HOLD),
            "writer_contract": WRITER_CONTRACT_ID,
        }

    # Target replacement is deliberately local to the fully validated IPC path.
    # There is no module-level write primitive that can be called without PRE,
    # envelope, context, replay reservation, source and target checks above.
    def _atomic_write_target_fsync(tgt: Path, data: bytes) -> None:
        tgt.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = tgt.with_name(f".{tgt.name}.{os.getpid()}.{time.time_ns()}.wtmp")
        flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0)
        fd = os.open(str(tmp_path), flags, 0o600)
        try:
            os.write(fd, data)
            os.fsync(fd)
        finally:
            os.close(fd)
        os.replace(str(tmp_path), str(tgt))

    try:
        _atomic_write_target_fsync(tgt, source_bytes)
        post_sha = hashlib.sha256(tgt.read_bytes()).hexdigest()
        if post_sha != msg["source_content_sha256"]:
            raise IOError("POST_WRITE_SHA256_MISMATCH")
    except Exception as exc:
        CAP.transition_capability_state(
            cap.kx108_pre_decision_record_id,
            CAP.STATE_UNCERTAIN_CRASH_HOLD,
            jdir_res,
            detail=f"write_or_postcheck_failed:{exc}",
        )
        return {
            "status": "WRITER_HOLD",
            "reason": "WRITE_OR_FSYNC_FAILED_UNCERTAIN_HOLD",
            "mutated": False,
            "capability_state": CAP.STATE_UNCERTAIN_CRASH_HOLD,
            "writer_contract": WRITER_CONTRACT_ID,
        }

    t_commit = CAP.transition_capability_state(
        cap.kx108_pre_decision_record_id,
        CAP.STATE_COMMITTED,
        jdir_res,
        detail="bounded_write_committed",
    )
    if not t_commit.get("ok"):
        return {
            "status": "WRITER_HOLD",
            "reason": t_commit.get("reason"),
            "mutated": True,
            "capability_state": t_commit.get("state", CAP.STATE_UNCERTAIN_CRASH_HOLD),
            "target_post_sha256": post_sha,
            "writer_contract": WRITER_CONTRACT_ID,
        }

    return {
        "status": "WRITER_COMMITTED",
        "reason": "BOUNDED_WRITE_COMMITTED",
        "mutated": True,
        "capability_state": CAP.STATE_COMMITTED,
        "target_post_sha256": post_sha,
        "writer_contract": WRITER_CONTRACT_ID,
    }
