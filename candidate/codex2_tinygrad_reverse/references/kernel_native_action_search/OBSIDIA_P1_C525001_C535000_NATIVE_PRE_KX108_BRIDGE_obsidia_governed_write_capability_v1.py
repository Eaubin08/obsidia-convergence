"""
obsidia_governed_write_capability_v1.py
=======================================
Contrat candidat isolé (P1 C14431-C14760) : OBSIDIA_GOVERNED_WRITE_CAPABILITY_V1.

Cycle transactionnel : VERIFY -> RESERVE -> REVALIDATE -> WRITE -> COMMIT.
Aucune autorité nouvelle. Aucun secret ou vérificateur fourni par l'appelant.
Aucun rejeu automatique sur réservation abandonnée ou état incertain.
"""
from __future__ import annotations

import hashlib
import json
import os
import stat
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

CONTRACT_ID = "OBSIDIA_GOVERNED_WRITE_CAPABILITY_V1"

STATE_RESERVED = "RESERVED"
STATE_WRITTEN_PENDING_COMMIT = "WRITTEN_PENDING_COMMIT"
STATE_COMMITTED = "COMMITTED"
STATE_UNCERTAIN_CRASH_HOLD = "UNCERTAIN_CRASH_HOLD"

_ALLOWED_TRANSITIONS = {
    STATE_RESERVED: {STATE_WRITTEN_PENDING_COMMIT, STATE_UNCERTAIN_CRASH_HOLD},
    STATE_WRITTEN_PENDING_COMMIT: {STATE_COMMITTED, STATE_UNCERTAIN_CRASH_HOLD},
}


@dataclass(frozen=True)
class GovernedWriteCapability:
    capability_id: str
    kx108_pre_decision_record_id: str
    kx108_pre_decision_record_hash: str
    execution_authority_hash: str
    approval_id: str
    batch_execution_id: str
    child_execution_id: str
    operation_type: str
    target_rel_path: str
    source_content_sha256: str
    target_pre_sha256: str
    pre_execution_context_id: str


def _is_reparse(p: Path) -> bool:
    try:
        if p.is_symlink():
            return True
        st = os.lstat(p)
        attrs = getattr(st, "st_file_attributes", 0)
        if attrs & 0x0400:
            return True
        if stat.S_ISLNK(st.st_mode):
            return True
    except FileNotFoundError:
        return False
    except OSError:
        return True
    return False


def _validate_journal_dir(journal_dir: Path) -> Path:
    jdir = Path(journal_dir)
    if _is_reparse(jdir):
        raise PermissionError("HOLD_CAPABILITY_JOURNAL_REPARSE_REFUSED:journal_dir")
    for parent in jdir.parents:
        if _is_reparse(parent):
            raise PermissionError("HOLD_CAPABILITY_JOURNAL_REPARSE_REFUSED:parent")
    return jdir


def _journal_path(journal_dir: Path, decision_record_id: str) -> Path:
    safe_id = hashlib.sha256(decision_record_id.encode("utf-8")).hexdigest()
    return journal_dir / f"{safe_id}.capability.json"


def _lock_path(journal_dir: Path, decision_record_id: str) -> Path:
    safe_id = hashlib.sha256(decision_record_id.encode("utf-8")).hexdigest()
    return journal_dir / f"{safe_id}.lock"


def _atomic_write_json_fsync(target_path: Path, data: dict) -> None:
    target_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target_path.with_name(f".{target_path.name}.{os.getpid()}.{time.time_ns()}.tmp")
    payload = json.dumps(data, indent=2).encode("utf-8")
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0)
    fd = os.open(str(tmp_path), flags, 0o600)
    try:
        os.write(fd, payload)
        os.fsync(fd)
    finally:
        os.close(fd)
    os.replace(str(tmp_path), str(target_path))


def _acquire_exclusive_lock(lock_file: Path) -> int:
    lock_file.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(str(lock_file), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.write(fd, f"{os.getpid()}:{time.time_ns()}\n".encode("ascii"))
        return fd
    except FileExistsError as exc:
        raise PermissionError("HOLD_CAPABILITY_LOCK_CONTENTION_OR_ACTIVE") from exc


def _release_exclusive_lock(fd: int, lock_file: Path) -> None:
    try:
        os.close(fd)
    finally:
        try:
            lock_file.unlink(missing_ok=True)
        except OSError:
            pass


def reserve_capability(
    cap: GovernedWriteCapability,
    journal_dir: Path,
    *,
    kx108_decision_dir: Path,
    execution_dir: Path,
    pre_execution_context_dir: Optional[Path] = None,
) -> dict:
    """
    VERIFY -> RESERVE sous verrou exclusif.
    Recharge indépendamment KX108_PRE + ExecutionEnvelope + PreExecutionContext.
    Refuse toute seconde consommation, journal corrompu, jonction ou dérive.
    """
    import obsidia_kx108_decision_store as DS
    import obsidia_batch_execution as E
    import obsidia_pre_execution_context as PEC

    # The context store is mandatory. Matching an ID in the envelope alone
    # does not prove that the referenced, hashed context is present and valid.
    if pre_execution_context_dir is None:
        return {"ok": False, "reason": "PRE_EXECUTION_CONTEXT_STORE_REQUIRED"}

    jdir = _validate_journal_dir(journal_dir)

    pre = DS.load_kx108_decision_record(cap.kx108_pre_decision_record_id, kx108_decision_dir)
    ok_p, why_p = DS.verify_kx108_decision_record_authenticity(pre)
    if not ok_p:
        return {"ok": False, "reason": f"KX108_PRE_INVALID:{why_p}"}
    if DS.decision_phase_of(pre) != DS.PRE_DECISION_PHASE:
        return {"ok": False, "reason": "KX108_PRE_WRONG_PHASE"}
    if pre.get("x108_gate") != "ALLOW":
        return {"ok": False, "reason": f"KX108_PRE_NOT_ALLOW:{pre.get('x108_gate')}"}
    if pre.get("decision_record_hash") != cap.kx108_pre_decision_record_hash:
        return {"ok": False, "reason": "KX108_PRE_HASH_MISMATCH"}

    env = E._load_execution(cap.batch_execution_id, execution_dir)
    if env is None or not env.get("integrity_verified"):
        return {"ok": False, "reason": "ENVELOPE_INVALID"}
    eah = E.compute_execution_authority_hash(env)
    if eah != cap.execution_authority_hash or pre.get("execution_authority_hash") != eah:
        return {"ok": False, "reason": "EAH_MISMATCH"}
    if pre.get("approval_id") != cap.approval_id:
        return {"ok": False, "reason": "APPROVAL_ID_MISMATCH"}

    child = next((c for c in (env.get("children") or []) if c.get("child_execution_id") == cap.child_execution_id), None)
    if child is None:
        return {"ok": False, "reason": "CHILD_NOT_FOUND"}
    if child.get("operation_type") != cap.operation_type:
        return {"ok": False, "reason": "OPERATION_TYPE_MISMATCH"}
    if child.get("target_path") != cap.target_rel_path:
        return {"ok": False, "reason": "TARGET_PATH_MISMATCH"}
    if child.get("source_content_sha256") != cap.source_content_sha256:
        return {"ok": False, "reason": "SOURCE_SHA256_MISMATCH"}
    if child.get("target_pre_sha256") != cap.target_pre_sha256:
        return {"ok": False, "reason": "TARGET_PRE_SHA256_MISMATCH"}
    if env.get("pre_execution_context_id") != cap.pre_execution_context_id:
        return {"ok": False, "reason": "PRE_EXECUTION_CONTEXT_ID_MISMATCH"}
    pctx = PEC.load_pre_execution_context_record(cap.pre_execution_context_id, pre_execution_context_dir)
    ok_c, why_c = PEC.verify_pre_execution_context_record(pctx)
    if not ok_c:
        return {"ok": False, "reason": f"PRE_EXECUTION_CONTEXT_INVALID:{why_c}"}
    pctx_hash = pctx.get("context_record_hash")
    if pctx.get("context_id") != cap.pre_execution_context_id:
        return {"ok": False, "reason": "PRE_EXECUTION_CONTEXT_ID_MISMATCH"}
    if (env.get("pre_execution_context_record_hash") != pctx_hash
            or pre.get("pre_execution_context_id") != cap.pre_execution_context_id
            or pre.get("pre_execution_context_record_hash") != pctx_hash):
        return {"ok": False, "reason": "PRE_EXECUTION_CONTEXT_HASH_MISMATCH"}

    jpath = _journal_path(jdir, cap.kx108_pre_decision_record_id)
    lpath = _lock_path(jdir, cap.kx108_pre_decision_record_id)
    fd = _acquire_exclusive_lock(lpath)
    try:
        if jpath.exists():
            try:
                existing = json.loads(jpath.read_text(encoding="utf-8"))
                st = existing.get("state", "UNKNOWN")
            except Exception:
                return {"ok": False, "reason": "HOLD_CAPABILITY_JOURNAL_CORRUPTED"}
            return {
                "ok": False,
                "reason": f"HOLD_CAPABILITY_REPLAY_OR_UNCERTAIN_STATE:{st}",
                "existing_state": st,
            }
        rec = {
            "contract": CONTRACT_ID,
            "capability_id": cap.capability_id,
            "kx108_pre_decision_record_id": cap.kx108_pre_decision_record_id,
            "execution_authority_hash": cap.execution_authority_hash,
            "target_rel_path": cap.target_rel_path,
            "source_content_sha256": cap.source_content_sha256,
            "target_pre_sha256": cap.target_pre_sha256,
            "state": STATE_RESERVED,
            "reserved_at_ns": time.time_ns(),
        }
        try:
            _atomic_write_json_fsync(jpath, rec)
        except OSError as exc:
            return {"ok": False, "reason": f"HOLD_CAPABILITY_FSYNC_FAILED:{exc}"}
        return {"ok": True, "state": STATE_RESERVED, "journal_path": str(jpath)}
    finally:
        _release_exclusive_lock(fd, lpath)


def transition_capability_state(
    decision_record_id: str,
    new_state: str,
    journal_dir: Path,
    *,
    detail: Optional[str] = None,
) -> dict:
    jdir = _validate_journal_dir(journal_dir)
    jpath = _journal_path(jdir, decision_record_id)
    lpath = _lock_path(jdir, decision_record_id)
    fd = _acquire_exclusive_lock(lpath)
    try:
        if not jpath.exists():
            return {"ok": False, "reason": "CAPABILITY_NOT_RESERVED"}
        try:
            rec = json.loads(jpath.read_text(encoding="utf-8"))
        except Exception:
            return {"ok": False, "reason": "HOLD_CAPABILITY_JOURNAL_CORRUPTED"}
        cur = rec.get("state")
        if new_state not in _ALLOWED_TRANSITIONS.get(cur, set()):
            return {"ok": False, "reason": f"HOLD_ILLEGAL_STATE_TRANSITION:{cur}->{new_state}"}
        rec["state"] = new_state
        if detail:
            rec["detail"] = detail
        rec["updated_at_ns"] = time.time_ns()
        try:
            _atomic_write_json_fsync(jpath, rec)
        except OSError as exc:
            rec["state"] = STATE_UNCERTAIN_CRASH_HOLD
            rec["detail"] = f"fsync_failed:{exc}"
            try:
                jpath.write_text(json.dumps(rec, indent=2), encoding="utf-8")
            except OSError:
                pass
            return {
                "ok": False,
                "reason": "HOLD_CAPABILITY_FSYNC_FAILED",
                "state": STATE_UNCERTAIN_CRASH_HOLD,
            }
        return {"ok": True, "state": new_state}
    finally:
        _release_exclusive_lock(fd, lpath)
