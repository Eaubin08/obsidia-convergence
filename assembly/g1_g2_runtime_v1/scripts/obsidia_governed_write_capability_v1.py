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
import hmac
import re
import json
import os
import stat
import time
from dataclasses import dataclass, asdict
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


def _safe_dir(path: Path) -> Path:
    p = Path(path)
    if not p.is_absolute() or ".." in p.parts:
        raise PermissionError("CAPABILITY_DIRECTORY_NOT_ABSOLUTE")
    for q in (p, *p.parents):
        if _is_reparse(q) or not q.is_dir():
            raise PermissionError("CAPABILITY_DIRECTORY_REDIRECTED_OR_MISSING")
    if p != p.resolve(strict=True):
        raise PermissionError("CAPABILITY_DIRECTORY_NOT_CANONICAL")
    return p


def _validate_journal_dir(journal_dir: Path, target_root: Optional[Path] = None) -> Path:
    p = _safe_dir(journal_dir)
    if target_root is not None:
        r = _safe_dir(target_root)
        if p.is_relative_to(r) or r.is_relative_to(p):
            raise PermissionError("CAPABILITY_JOURNAL_OVERLAPS_TARGET")
    return p


def _journal_path(journal_dir: Path, decision_record_id: str) -> Path:
    return journal_dir / (hashlib.sha256(decision_record_id.encode()).hexdigest() + ".capability.json")


def _lock_path(journal_dir: Path, decision_record_id: str) -> Path:
    return journal_dir / (hashlib.sha256(decision_record_id.encode()).hexdigest() + ".lock")


def _single_regular(path: Path) -> bool:
    if _is_reparse(path):
        return False
    try:
        st = path.lstat()
        return stat.S_ISREG(st.st_mode) and st.st_nlink == 1
    except OSError:
        return False


def _literal_file(root: Path, rel: str) -> Path:
    reserved = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(10)), *(f"LPT{i}" for i in range(10))}
    if not isinstance(rel, str) or any(not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", p) or p.endswith(".") or p.split(".")[0].upper() in reserved for p in rel.split("/")):
        raise PermissionError("CAPABILITY_SOURCE_PATH_INVALID")
    path = root.joinpath(*rel.split("/"))
    _safe_dir(path.parent)
    if not _single_regular(path) or not path.resolve(strict=True).is_relative_to(root):
        raise PermissionError("CAPABILITY_SOURCE_NOT_SINGLE_REGULAR_FILE")
    return path


def verify_capability_binding(cap: GovernedWriteCapability, *, allowed_target_root: Path,
                              kx108_decision_dir: Path, execution_dir: Path,
                              pre_execution_context_dir: Optional[Path] = None) -> dict:
    """Re-read authentic PRE and canonical evidence; no vote and no nonce use."""
    import obsidia_kx108_decision_store as DS
    import obsidia_batch_execution as E
    import obsidia_pre_execution_context as PEC
    import obsidia_kx108_pre_execution_evidence_adapter_v0 as ADP
    from obsidia_governed_writer_v1 import _validate_writer_target
    def fail(reason): return {"ok": False, "reason": reason}
    try:
        if pre_execution_context_dir is None:
            return fail("PRE_EXECUTION_CONTEXT_STORE_REQUIRED")
        for name in (cap.kx108_pre_decision_record_id, cap.batch_execution_id, cap.child_execution_id, cap.approval_id, cap.pre_execution_context_id):
            if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", name):
                return fail("CAPABILITY_ID_INVALID")
        ds, ex, cx = map(_safe_dir, (kx108_decision_dir, execution_dir, pre_execution_context_dir))
        for directory, rel in ((ds,cap.kx108_pre_decision_record_id+".json"),
                               (ex,"executions/"+cap.batch_execution_id+"/execution.json"),
                               (cx,cap.pre_execution_context_id+".json")):
            _literal_file(directory,rel)
        pre = DS.load_kx108_decision_record(cap.kx108_pre_decision_record_id, ds)
        ok, why = DS.verify_kx108_decision_record_authenticity(pre)
        if not ok: return fail("KX108_PRE_INVALID:"+str(why))
        if DS.decision_phase_of(pre) != DS.PRE_DECISION_PHASE: return fail("KX108_PRE_WRONG_PHASE")
        if pre.get("x108_gate") != "ALLOW": return fail("KX108_PRE_NOT_ALLOW:"+str(pre.get("x108_gate")))
        exact = {"decision_record_id":cap.kx108_pre_decision_record_id,
                 "decision_record_hash":cap.kx108_pre_decision_record_hash,
                 "batch_execution_id":cap.batch_execution_id,"child_execution_id":cap.child_execution_id,
                 "approval_id":cap.approval_id,"execution_authority_hash":cap.execution_authority_hash,
                 "pre_execution_context_id":cap.pre_execution_context_id,"decision_authority":"KX108_ONLY"}
        if any(pre.get(k)!=v for k,v in exact.items()): return fail("CAPABILITY_PRE_BINDING_MISMATCH")
        if cap.capability_id!="wcap-"+cap.kx108_pre_decision_record_id or cap.operation_type!="UPDATE_TARGET_FROM_SOURCE":
            return fail("CAPABILITY_OPERATION_OR_ID_INVALID")
        root = _safe_dir(allowed_target_root)
        if any(root.is_relative_to(d) or d.is_relative_to(root) for d in (ds,ex,cx)):
            return fail("CAPABILITY_STORES_OVERLAP_TARGET")
        env=E._load_execution(cap.batch_execution_id,ex)
        ctx=PEC.load_pre_execution_context_record(cap.pre_execution_context_id,cx)
        if not isinstance(env,dict) or not isinstance(ctx,dict): return fail("CAPABILITY_CANONICAL_RECORD_MISSING")
        if not env.get("integrity_verified") or env.get("decision_authority")!="KX108_ONLY" or ctx.get("decision_authority")!="KX108_ONLY": return fail("CAPABILITY_AUTHORITY_INVALID")
        if env.get("execution_authority_hash")!=cap.execution_authority_hash or E.compute_execution_authority_hash(env)!=cap.execution_authority_hash: return fail("EAH_MISMATCH")
        if not PEC.verify_pre_execution_context_record(ctx)[0]:return fail("PRE_EXECUTION_CONTEXT_INVALID")
        if ctx.get("execution_worktree_path") is None or _safe_dir(Path(ctx["execution_worktree_path"]))!=root:return fail("CAPABILITY_WORKTREE_MISMATCH")
        children=[c for c in env.get("children",[]) if c.get("child_execution_id")==cap.child_execution_id]
        if len(children)!=1:return fail("CAPABILITY_CHILD_AMBIGUOUS")
        child=children[0]
        expected={"target_path":cap.target_rel_path,"source_content_sha256":cap.source_content_sha256,"target_pre_sha256":cap.target_pre_sha256,"operation_type":cap.operation_type,"source_kind":"FILESYSTEM_FILE"}
        if any(child.get(k)!=v for k,v in expected.items()):return fail("CAPABILITY_CHILD_BINDING_MISMATCH")
        if (ctx.get("target_path")!=cap.target_rel_path or ctx.get("approved_scope")!=[cap.target_rel_path] or ctx.get("source_kind")!="FILESYSTEM_FILE" or ctx.get("source_path")!=child.get("source_path") or ctx.get("source_sha256")!=cap.source_content_sha256 or ctx.get("target_pre_sha256")!=cap.target_pre_sha256 or ctx.get("operation") not in ("REPLACE","UPDATE","UPDATE_TARGET_FROM_SOURCE")):
            return fail("CAPABILITY_CONTEXT_BINDING_MISMATCH")
        if ctx.get("repository_identity")!=ctx.get("source_repository_identity") or child.get("source_repository_identity")!=ctx.get("source_repository_identity"):return fail("CAPABILITY_SOURCE_REPOSITORY_MISMATCH")
        approval_path=E._approval_path(cap.approval_id,ex)
        _literal_file(ex,approval_path.relative_to(ex).as_posix())
        approval=E.load_approval_artifact(cap.approval_id,ex)
        if not isinstance(approval,dict) or approval.get("approved_by")!="HUMAN":return fail("CAPABILITY_HUMAN_APPROVAL_REQUIRED")
        # B2C stores the signed C132 bytes; reproduce the native translation without replaying them.
        evidence=pre.get("pre_c132_evidence")
        if not isinstance(evidence,dict) or set(evidence)!={"measurements","bindings"} or not evidence["measurements"] or not isinstance(evidence["bindings"],dict):return fail("CAPABILITY_MEASURED_PRE_REQUIRED")
        tr=ADP.translate_pre_execution_evidence_to_tooling_build_state(cap.batch_execution_id,cap.child_execution_id,cap.approval_id,execution_dir=ex,pre_execution_context_dir=cx,rule_measurements=evidence["measurements"],expected_measurement_bindings=evidence["bindings"])
        if tr.get("status")!=ADP.STATUS_READY or any(pre.get(k)!=tr.get("pre_binding_context",{}).get(k) for k in DS._PRE_BINDING_CONTEXT_FIELDS):return fail("CAPABILITY_PRE_TRANSLATION_MISMATCH")
        repo=_safe_dir(Path(ctx["repository_root"]))
        if repo==root or repo.is_relative_to(root):return fail("CAPABILITY_WORKTREE_NOT_DISTINCT")
        source=_literal_file(repo,child["source_path"])
        target=_validate_writer_target(root,cap.target_rel_path)
        if source==target or source.is_relative_to(root):return fail("CAPABILITY_SOURCE_TARGET_OVERLAP")
        if hashlib.sha256(source.read_bytes()).hexdigest()!=cap.source_content_sha256:return fail("CAPABILITY_SOURCE_DRIFT")
        if not _single_regular(target) or hashlib.sha256(target.read_bytes()).hexdigest()!=cap.target_pre_sha256:return fail("CAPABILITY_TARGET_DRIFT")
        raw=pre.get("canonical_envelope",{}).get("raw_engine",{})
        if raw.get("qualification_only") is True or raw.get("production_authority") is False:
            # Test qualification cannot be used to address a canonical repository/store.
            if os.environ.get("OBSIDIA_ENV")!="TEST":return fail("CAPABILITY_QUALIFICATION_ONLY")
            from obsidia_governed_write_guard_v0 import assert_isolated_non_canonical_write_root
            assert_isolated_non_canonical_write_root(root,execution_dir=ex,kx108_decision_dir=ds,extra_store_dirs=[cx])
        return {"ok": True,"root":str(root)}
    except Exception as exc:
        return fail("CAPABILITY_VERIFICATION_REFUSED:"+type(exc).__name__)


def _shared_ledger_path() -> Path:
    """Use exactly the default nonce store consumed by native K1, not IPC input."""
    from periphery.world_calls import ticket_store as TS
    path=Path(os.path.abspath(TS._DEFAULT_CONSUMED_STORE))
    _safe_dir(path.parent)
    if os.path.lexists(path) and not _single_regular(path):
        raise PermissionError("SHARED_LEDGER_NOT_REGULAR")
    return path


def _review_shared_claim(claim: dict, cap: GovernedWriteCapability) -> None:
    from periphery.world_calls import ticket_store as TS
    path=_shared_ledger_path()
    if not isinstance(claim,dict) or set(claim)!={"ledger_path","ledger_identity","ticket_id","ticket_nonce"} or claim["ledger_path"]!=str(path) or not _single_regular(path):
        raise PermissionError("SHARED_LEDGER_BINDING_INVALID")
    st=path.lstat()
    if claim["ledger_identity"]!=[st.st_dev,st.st_ino]:
        raise PermissionError("SHARED_LEDGER_IDENTITY_DRIFT")
    # The legacy native ledger is JSONL, not an authenticated anti-rollback store.
    # Refuse torn/invalid rows here; never reconstruct or repair it automatically.
    with path.open("r",encoding="utf-8") as f:
        for line in f:
            row=json.loads(line)
            if not isinstance(row,dict) or not isinstance(row.get("nonce"),str) or not isinstance(row.get("ticket_id"),str) or row.get("state") not in ("RESERVED","COMMITTED","FAILED"):
                raise PermissionError("SHARED_LEDGER_INVALID_ROW")
    records=TS.load_consumed_nonces(str(path))
    for nonce in (claim["ticket_nonce"],"kx108-decision-record:"+cap.kx108_pre_decision_record_id):
        r=records.get(nonce,{})
        if r.get("state")!="COMMITTED" or r.get("ticket_id")!=claim["ticket_id"]:
            raise PermissionError("SHARED_DECISION_CLAIM_MISSING")


def _consume_shared_pre(cap: GovernedWriteCapability, *, root: Path, jdir: Path,
                        kx108_decision_dir: Path, execution_dir: Path,
                        pre_execution_context_dir: Path) -> dict:
    """Issue and consume a real native K1 ticket before local Writer reservation."""
    import obsidia_kx108_decision_store as DS
    import obsidia_pre_execution_context as PEC
    from periphery.world_calls import sovereign_ticket as ST, ticket_store as TS
    from sigma.tooling.governed_bounded_apply import _k1_wal_flush_metadata_parents
    ledger=_shared_ledger_path()
    for d in (root,jdir,kx108_decision_dir,execution_dir,pre_execution_context_dir):
        if ledger.is_relative_to(_safe_dir(d)):
            raise PermissionError("SHARED_LEDGER_OVERLAPS_TRANSACTION")
    # Fail closed on malformed existing ledger before the native consumer runs.
    if ledger.exists():
        with ledger.open("r",encoding="utf-8") as f:
            for line in f:
                row=json.loads(line)
                if not isinstance(row,dict) or not isinstance(row.get("nonce"),str) or not isinstance(row.get("ticket_id"),str) or row.get("state") not in ("RESERVED","COMMITTED","FAILED"):
                    raise PermissionError("SHARED_LEDGER_INVALID_ROW")
                if row["nonce"]=="kx108-decision-record:"+cap.kx108_pre_decision_record_id:
                    raise PermissionError("SHARED_DECISION_ALREADY_USED")
    ST.require_persistent_kernel_keys([ST._DEFAULT_KEY_ID])
    pre=DS.load_kx108_decision_record(cap.kx108_pre_decision_record_id,kx108_decision_dir)
    if not DS.verify_kx108_decision_record_authenticity(pre)[0] or pre.get("decision_record_hash")!=cap.kx108_pre_decision_record_hash:
        raise PermissionError("SHARED_PRE_AUTH_INVALID")
    ctx=PEC.load_pre_execution_context_record(cap.pre_execution_context_id,pre_execution_context_dir)
    proposal=pre["pre_c132_evidence"]["bindings"]["proposal_id"]
    repo=_safe_dir(Path(ctx["repository_root"]))
    source=_literal_file(repo,ctx["source_path"])
    data=source.read_bytes()
    if hashlib.sha256(data).hexdigest()!=cap.source_content_sha256:
        raise PermissionError("SHARED_SOURCE_DRIFT")
    content=data.decode("utf-8",errors="strict")
    payload=[{"path":cap.target_rel_path,"content":content,"type":"WRITE"}]
    input_hash=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()
    base=ctx["base_sha"]
    args=dict(action_payload=payload,decision_store_dir=kx108_decision_dir,target_worktree=str(root),base_sha=base,approved_scope=[cap.target_rel_path],execution_dir=execution_dir,pre_execution_context_dir=pre_execution_context_dir,repo_root=repo)
    ticket=ST.issue_sovereign_ticket_from_decision_record(cap.kx108_pre_decision_record_id,action_id=proposal,scope="bounded_apply",input_hash=input_hash,action_hash=hashlib.sha256(f"{root}:{base}".encode()).hexdigest(),**args)
    # Use the same configured store as K1. A failure burns the claim, never releases it.
    TS.verify_and_consume_sovereign_ticket(ticket,required_scope="bounded_apply",expected_action_id=proposal,**args)
    if _shared_ledger_path()!=ledger or not _single_regular(ledger):
        raise PermissionError("SHARED_LEDGER_PATH_DRIFT")
    st=ledger.lstat()
    claim={"ledger_path":str(ledger),"ledger_identity":[st.st_dev,st.st_ino],"ticket_id":ticket.ticket_id,"ticket_nonce":ticket.nonce}
    _review_shared_claim(claim,cap)
    with ledger.open("r+b") as f:
        opened=os.fstat(f.fileno())
        if [opened.st_dev,opened.st_ino]!=claim["ledger_identity"]:
            raise PermissionError("SHARED_LEDGER_OPEN_DRIFT")
        os.fsync(f.fileno())
    _k1_wal_flush_metadata_parents(ledger)
    _review_shared_claim(claim,cap)
    return claim


def _auth(body: dict) -> str:
    from periphery.world_calls import sovereign_ticket as ST
    ST.require_persistent_kernel_keys([ST._DEFAULT_KEY_ID])
    return ST.compute_authenticator(b"OBSIDIA_WRITER_CAPABILITY_JOURNAL_V3\x00"+json.dumps(body,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode())


def _read_journal(path: Path, cap: GovernedWriteCapability) -> dict:
    _safe_dir(path.parent)
    if not _single_regular(path):raise PermissionError("CAPABILITY_JOURNAL_NOT_REGULAR")
    data=json.loads(path.read_text(encoding="utf-8"));mac=data.pop("authenticator",None)
    if not isinstance(mac,str) or not hmac.compare_digest(mac,_auth(data)) or data.get("capability")!=asdict(cap) or data.get("contract")!=CONTRACT_ID or data.get("journal_schema_version")!=3 or data.get("journal_dir")!=str(path.parent):
        raise PermissionError("CAPABILITY_JOURNAL_AUTH_OR_BINDING_INVALID")
    _review_shared_claim(data.get("shared_claim"),cap)
    return data


def _atomic_write_json_fsync(target_path: Path, data: dict) -> None:
    from sigma.tooling.governed_bounded_apply import _k1_wal_flush_metadata_parents
    _safe_dir(target_path.parent)
    if os.path.lexists(target_path) and not _single_regular(target_path):raise PermissionError("CAPABILITY_JOURNAL_NOT_REGULAR")
    tmp_path=target_path.with_name(f".{target_path.name}.{os.getpid()}.{time.time_ns()}.tmp")
    payload=json.dumps({**data,"authenticator":_auth(data)},sort_keys=True,ensure_ascii=False).encode("utf-8")
    created=False
    try:
        with tmp_path.open("xb") as f:
            created=True
            if f.write(payload)!=len(payload):raise OSError("CAPABILITY_JOURNAL_SHORT_WRITE")
            f.flush();os.fsync(f.fileno())
        if not _single_regular(tmp_path) or tmp_path.read_bytes()!=payload:raise OSError("CAPABILITY_JOURNAL_TEMP_DRIFT")
        _safe_dir(target_path.parent)
        if os.path.lexists(target_path) and not _single_regular(target_path):raise PermissionError("CAPABILITY_JOURNAL_NOT_REGULAR")
        os.replace(tmp_path,target_path);created=False
        _k1_wal_flush_metadata_parents(target_path)
        if not _single_regular(target_path) or target_path.read_bytes()!=payload:raise OSError("CAPABILITY_JOURNAL_PUBLICATION_DRIFT")
    finally:
        if created and _single_regular(tmp_path):tmp_path.unlink(missing_ok=True)


def _acquire_exclusive_lock(lock_file: Path) -> int:
    _safe_dir(lock_file.parent)
    try:return os.open(lock_file,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    except FileExistsError as exc:raise PermissionError("HOLD_CAPABILITY_LOCK_CONTENTION_OR_ACTIVE") from exc


def _release_exclusive_lock(fd: int, lock_file: Path) -> None:
    try:
        before=os.fstat(fd)
        if _single_regular(lock_file):
            after=lock_file.lstat()
            if (before.st_dev,before.st_ino)==(after.st_dev,after.st_ino):
                os.close(fd);fd=None;lock_file.unlink()
    finally:
        if fd is not None:os.close(fd)


def reserve_capability(cap: GovernedWriteCapability,journal_dir: Path,*,kx108_decision_dir: Path,execution_dir: Path,pre_execution_context_dir: Optional[Path]=None,allowed_target_root: Optional[Path]=None) -> dict:
    if allowed_target_root is None:return {"ok":False,"reason":"CAPABILITY_TARGET_ROOT_REQUIRED"}
    fd=None
    try:
        jdir=_validate_journal_dir(journal_dir,allowed_target_root)
        if any(jdir.is_relative_to(_safe_dir(d)) or _safe_dir(d).is_relative_to(jdir) for d in (kx108_decision_dir,execution_dir,pre_execution_context_dir) if d is not None):return {"ok":False,"reason":"CAPABILITY_JOURNAL_OVERLAPS_EVIDENCE"}
        verified=verify_capability_binding(cap,allowed_target_root=allowed_target_root,kx108_decision_dir=kx108_decision_dir,execution_dir=execution_dir,pre_execution_context_dir=pre_execution_context_dir)
        if not verified.get("ok"):return verified
        p=_journal_path(jdir,cap.kx108_pre_decision_record_id);lock=_lock_path(jdir,cap.kx108_pre_decision_record_id);fd=_acquire_exclusive_lock(lock)
        if os.path.lexists(p):return {"ok":False,"reason":"HOLD_CAPABILITY_REPLAY_OR_UNCERTAIN_STATE"}
        verified=verify_capability_binding(cap,allowed_target_root=allowed_target_root,kx108_decision_dir=kx108_decision_dir,execution_dir=execution_dir,pre_execution_context_dir=pre_execution_context_dir)
        if not verified.get("ok"):return verified
        from obsidia_governed_writer_v1 import _validate_writer_target
        target=_validate_writer_target(Path(verified["root"]),cap.target_rel_path)
        meta=target.lstat()
        if not _single_regular(target) or hashlib.sha256(target.read_bytes()).hexdigest()!=cap.target_pre_sha256:
            return {"ok":False,"reason":"CAPABILITY_TARGET_DRIFT_AT_RESERVE"}
        claim=_consume_shared_pre(cap,root=Path(verified["root"]),jdir=jdir,kx108_decision_dir=kx108_decision_dir,execution_dir=execution_dir,pre_execution_context_dir=pre_execution_context_dir)
        rec={"shared_claim":claim,"contract":CONTRACT_ID,"journal_schema_version":3,"target_identity":[meta.st_dev,meta.st_ino],"capability":asdict(cap),"target_root":verified["root"],"journal_dir":str(jdir),"state":STATE_RESERVED,"reserved_at_ns":time.time_ns()}
        _atomic_write_json_fsync(p,rec)
        if _read_journal(p,cap)!=rec:raise PermissionError("CAPABILITY_JOURNAL_READBACK")
        return {"ok":True,"state":STATE_RESERVED,"journal_path":str(p)}
    except Exception as exc:return {"ok":False,"reason":"CAPABILITY_RESERVATION_REFUSED:"+type(exc).__name__}
    finally:
        if fd is not None:
            try:_release_exclusive_lock(fd,lock)
            except OSError:pass # retained lock fences later calls


def transition_capability_state(decision_record_id: str,new_state: str,journal_dir: Path,*,detail: Optional[str]=None,expected_capability: Optional[GovernedWriteCapability]=None) -> dict:
    cap=expected_capability
    if cap is None or decision_record_id!=cap.kx108_pre_decision_record_id:return {"ok":False,"reason":"CAPABILITY_EXACT_BINDING_REQUIRED"}
    fd=None
    try:
        jdir=_validate_journal_dir(journal_dir);p=_journal_path(jdir,decision_record_id);lock=_lock_path(jdir,decision_record_id);fd=_acquire_exclusive_lock(lock)
        rec=_read_journal(p,cap);_validate_journal_dir(jdir,Path(rec["target_root"]))
        if new_state not in _ALLOWED_TRANSITIONS.get(rec.get("state"),set()):return {"ok":False,"reason":"HOLD_ILLEGAL_STATE_TRANSITION"}
        if new_state==STATE_COMMITTED:
            from obsidia_governed_writer_v1 import _validate_writer_target
            target=_validate_writer_target(Path(rec["target_root"]),cap.target_rel_path)
            before=target.lstat()
            if [before.st_dev,before.st_ino]!=rec.get("target_identity") or hashlib.sha256(target.read_bytes()).hexdigest()!=cap.source_content_sha256:
                return {"ok":False,"reason":"CAPABILITY_COMMIT_POSTIMAGE_MISMATCH"}
            after=target.lstat()
            if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns):
                return {"ok":False,"reason":"CAPABILITY_COMMIT_POSTIMAGE_DRIFT"}
        rec.update(state=new_state,updated_at_ns=time.time_ns())
        if detail:rec["detail"]=detail
        _atomic_write_json_fsync(p,rec)
        if _read_journal(p,cap)!=rec:raise PermissionError("CAPABILITY_JOURNAL_READBACK")
        return {"ok":True,"state":new_state}
    except Exception as exc:return {"ok":False,"reason":"CAPABILITY_TRANSITION_REFUSED:"+type(exc).__name__,"state":"UNVERIFIED"}
    finally:
        if fd is not None:
            try:_release_exclusive_lock(fd,lock)
            except OSError:pass # retained lock fences later calls


def review_pending_capability(cap: GovernedWriteCapability,journal_dir: Path,root: Path) -> bool:
    try:
        jdir=_validate_journal_dir(journal_dir,root);rec=_read_journal(_journal_path(jdir,cap.kx108_pre_decision_record_id),cap)
        from obsidia_governed_writer_v1 import _validate_writer_target
        target=_validate_writer_target(root,cap.target_rel_path);meta=target.lstat()
        return (rec.get("state")==STATE_WRITTEN_PENDING_COMMIT and rec.get("target_root")==str(_safe_dir(root))
                and rec.get("target_identity")==[meta.st_dev,meta.st_ino])
    except Exception:return False
