"""
obsidia_governed_apply_v0.py
============================
CONTENT_BOUND_GOVERNED_PREFLIGHT_C1_V0 — préflight de gouvernance
pré-mutation, STRICTEMENT READ_ONLY et NON_SOVEREIGN.

Ce module ne mute AUCUNE cible et ne contient AUCUNE fonction d'écriture.
`run_governed_content_apply` N'EXISTE PAS ici (Checkpoint C2).

`validate_governed_apply_preflight(...)` prouve que TOUTES les liaisons
d'exécution courantes concordent encore, dans l'ordre canonique gelé :

  ExecutionEnvelope → execution_authority_hash (recalculé)
  → HumanApproval canonique (chargée/vérifiée/validée)
  → KX108_PRE decision (decision_phase=PRE_EXECUTION, x108_gate=ALLOW,
    lié au même execution_authority_hash + au même approval_id)
  → PreExecutionContext canonique vérifié
  → confinement du chemin source + SHA256 COMPLET du contenu source
  → précondition de cible (SHA256 complet) + scope/protection
  → PREFLIGHT_PASS

decision_authority reste KX108_ONLY. KX108_PRE est le seul ALLOW souverain ;
ce préflight n'émet JAMAIS "ALLOW". Un PREFLIGHT_PASS n'est PAS un jeton
d'autorisation d'exécution : C2 devra tout RECHARGER/REVÉRIFIER juste avant
la mutation (PREFLIGHT_CACHE_AUTHORITY = NONE).
"""
from __future__ import annotations

import hashlib
import os
import sys
from pathlib import Path
from typing import Optional

_SCRIPTS_DIR = Path(__file__).resolve().parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

import obsidia_batch_execution as _E
import obsidia_content_apply as _C
import obsidia_pre_execution_context as _PEC
import obsidia_kx108_decision_store as _DS
import obsidia_batch_selector as _S

AUTHORITY = "NON_SOVEREIGN"
DECISION_AUTHORITY = "KX108_ONLY"
OPERATION_TYPE = "UPDATE_TARGET_FROM_SOURCE"
PREFLIGHT_CACHE_AUTHORITY = "NONE"

STATUS_PASS = "PREFLIGHT_PASS"
STATUS_HOLD = "PREFLIGHT_HOLD"

_SHA256_HEX_LEN = 64


def _hold(reason: str, **extra) -> dict:
    return {
        "status": STATUS_HOLD,
        "reason": reason,
        "authority": AUTHORITY,
        "write_capability": False,
        **extra,
    }


def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _is_full_sha256(v) -> bool:
    return isinstance(v, str) and len(v) == _SHA256_HEX_LEN and all(
        c in "0123456789abcdef" for c in v.lower()
    )


def validate_governed_apply_preflight(
    batch_execution_id: str,
    child_execution_id: str,
    approval_id: str,
    kx108_pre_decision_record_id: str,
    execution_dir: Optional[Path] = None,
    pre_execution_context_dir: Optional[Path] = None,
    kx108_decision_dir: Optional[Path] = None,
    selector_dir: Optional[Path] = None,
    ledger_dir: Optional[Path] = None,
    repo_root: Optional[Path] = None,
    *,
    derived_authority_context=None,
) -> dict:
    """
    Retourne un dict {status: PREFLIGHT_PASS | PREFLIGHT_HOLD, reason, ...}.
    L'appelant fournit UNIQUEMENT des identifiants ; cette fonction charge
    elle-même les artefacts canoniques depuis leurs magasins et recalcule
    les hash d'autorité. Aucun dict/hash/octet fourni par l'appelant n'est
    traité comme autorité. Aucune mutation, aucune écriture.
    """
    root = Path(repo_root or _C._REPO_ROOT).resolve()

    # ── 1. ExecutionEnvelope ────────────────────────────────────────────
    envelope = _E._load_execution(batch_execution_id, execution_dir)
    if envelope is None:
        return _hold("ENVELOPE_NOT_FOUND")
    if not isinstance(envelope, dict):
        return _hold("ENVELOPE_MALFORMED")
    if not envelope.get("integrity_verified"):
        return _hold("ENVELOPE_INTEGRITY_NOT_VERIFIED")
    if envelope.get("decision_authority") != DECISION_AUTHORITY:
        return _hold("ENVELOPE_DECISION_AUTHORITY_NOT_KX108_ONLY")

    stored_eah = envelope.get("execution_authority_hash")
    recomputed_eah = _E.compute_execution_authority_hash(envelope)
    if not stored_eah or recomputed_eah != stored_eah:
        return _hold("EXECUTION_AUTHORITY_HASH_DRIFT",
                     expected=stored_eah, recomputed=recomputed_eah)

    # ── 2. ChildExecutionRecord exact ──────────────────────────────────
    child = next(
        (c for c in (envelope.get("children") or [])
         if c.get("child_execution_id") == child_execution_id),
        None,
    )
    if child is None:
        return _hold("CHILD_NOT_FOUND")
    if child.get("execution_status") != _E.PLANNED:
        return _hold("CHILD_NOT_PLANNED", actual=child.get("execution_status"))
    if child.get("operation_type") != OPERATION_TYPE:
        # couvre l'absence de support DELETE / toute autre opération
        return _hold("UNSUPPORTED_OPERATION", operation_type=child.get("operation_type"))

    # ── 3. HumanApproval canonique ────────────────────────────────────
    approval = _E.load_approval_artifact(approval_id, execution_dir)
    if approval is None:
        return _hold("HUMAN_APPROVAL_NOT_FOUND")
    ok_a, reason_a = _E.verify_approval_artifact(approval)
    if not ok_a:
        return _hold(f"HUMAN_APPROVAL_ARTIFACT_INVALID:{reason_a}")
    ok_v, reason_v = _E._validate_approval(
        approval, envelope, derived_authority_context=derived_authority_context)
    if not ok_v:
        return _hold(f"HUMAN_APPROVAL_NOT_BOUND_TO_EXECUTION:{reason_v}")
    if approval.get("execution_authority_hash") != recomputed_eah:
        return _hold("HUMAN_APPROVAL_EXECUTION_AUTHORITY_HASH_MISMATCH")

    # ── 4. KX108_PRE decision record ─────────────────────────────────
    pre = _DS.load_kx108_decision_record(kx108_pre_decision_record_id, kx108_decision_dir)
    if pre is None:
        return _hold("KX108_PRE_DECISION_NOT_FOUND")
    # Un hash structurel est recalculable par l'appelant : exiger HMAC K1.
    ok_p, reason_p = _DS.verify_kx108_decision_record_authenticity(pre)
    if not ok_p:
        return _hold(f"KX108_PRE_DECISION_INVALID:{reason_p}")
    if _DS.decision_phase_of(pre) != _DS.PRE_DECISION_PHASE:
        return _hold("KX108_DECISION_NOT_PRE_EXECUTION_PHASE", phase=_DS.decision_phase_of(pre))
    if pre.get("x108_gate") != "ALLOW":
        return _hold("KX108_PRE_GATE_NOT_ALLOW", x108_gate=pre.get("x108_gate"))
    if pre.get("execution_authority_hash") != recomputed_eah:
        return _hold("KX108_PRE_EXECUTION_AUTHORITY_HASH_MISMATCH")
    if pre.get("approval_id") != approval_id:
        return _hold("KX108_PRE_APPROVAL_ID_MISMATCH",
                     pre_approval_id=pre.get("approval_id"), approval_id=approval_id)

    # ── 5. PreExecutionContext canonique ────────────────────────────
    pcid = envelope.get("pre_execution_context_id")
    if not pcid:
        return _hold("PRE_EXECUTION_CONTEXT_REQUIRED")
    pctx = _PEC.load_pre_execution_context_record(pcid, pre_execution_context_dir)
    ok_c, reason_c = _PEC.verify_pre_execution_context_record(pctx)
    if not ok_c:
        return _hold(f"PRE_EXECUTION_CONTEXT_INVALID:{reason_c}")
    if pctx.get("context_record_hash") != envelope.get("pre_execution_context_record_hash"):
        return _hold("PRE_EXECUTION_CONTEXT_HASH_MISMATCH")
    if pctx.get("decision_authority") != DECISION_AUTHORITY:
        return _hold("PRE_EXECUTION_CONTEXT_DECISION_AUTHORITY_NOT_KX108_ONLY")
    if not (pctx.get("worktree_isolated") and pctx.get("branch_isolated")):
        return _hold("PRE_EXECUTION_CONTEXT_ISOLATION_NOT_VERIFIED")
    if pctx.get("protected_scope_status") != "CLEAN":
        return _hold("PRE_EXECUTION_CONTEXT_PROTECTED_SCOPE_NOT_CLEAN")

    # ── 6. Confinement du chemin source (durcissement C1) ──────────
    source_path = child.get("source_path")
    if not source_path or not str(source_path).strip():
        return _hold("SOURCE_PATH_MISSING")
    sp = Path(str(source_path).strip())
    sp = sp if sp.is_absolute() else (root / str(source_path).strip())
    try:
        sp_resolved = sp.resolve()
    except OSError as exc:
        return _hold(f"SOURCE_PATH_UNRESOLVABLE:{exc}")
    try:
        sp_resolved.relative_to(root)
    except ValueError:
        return _hold("SOURCE_PATH_ESCAPE", resolved=str(sp_resolved))
    if os.path.islink(str(sp)) and not str(sp_resolved).startswith(str(root) + os.sep):
        return _hold("SOURCE_SYMLINK_ESCAPE", resolved=str(sp_resolved))
    if not sp_resolved.exists():
        return _hold("SOURCE_FILE_MISSING", resolved=str(sp_resolved))
    if not sp_resolved.is_file():
        return _hold("SOURCE_NOT_REGULAR_FILE", resolved=str(sp_resolved))
    source_path_confined = True

    # ── 7. Contenu source : octets relus MAINTENANT + SHA256 COMPLET ──
    bound_source_sha256 = child.get("source_content_sha256")
    if not _is_full_sha256(bound_source_sha256):
        return _hold("SOURCE_CONTENT_SHA256_NOT_FULL_64_HEX")
    src_bytes, src_reason = _C.resolve_source_bytes(child, root)
    if src_bytes is None:
        return _hold(f"SOURCE_RESOLVE_FAILED:{src_reason}")
    actual_source_sha256 = _sha256_hex(src_bytes)          # comparaison INDÉPENDANTE, complète
    if actual_source_sha256 != bound_source_sha256:
        return _hold("SOURCE_CONTENT_SHA256_MISMATCH",
                     expected=bound_source_sha256, actual=actual_source_sha256)
    source_content_sha256_verified = True

    # ── 8. Cible : canonicalisation + protection + précondition ─────
    target_abs, target_reason = _C.canonicalize_write_target(child.get("target_path"), root)
    if target_reason == "REFUSED_PROTECTED_TARGET":
        return _hold("PROTECTED_TARGET", target_path=child.get("target_path"))
    if target_reason:
        return _hold(f"TARGET_SCOPE_REJECTED:{target_reason}", target_path=child.get("target_path"))

    if target_abs.exists() and target_abs.is_file():
        try:
            cur_target_sha256 = _sha256_hex(target_abs.read_bytes())
        except OSError:
            return _hold("TARGET_UNREADABLE")
    elif target_abs.exists():
        return _hold("TARGET_NOT_REGULAR_FILE")
    else:
        cur_target_sha256 = None

    expected_pre = child.get("target_pre_sha256")
    if expected_pre is None:
        # CREATE : la cible DOIT être absente
        if cur_target_sha256 is not None:
            return _hold("TARGET_EXISTS_FOR_CREATE", actual=cur_target_sha256)
        target_operation = "CREATE"
    else:
        # REPLACE : SHA256 complet de la cible relue == précondition liée
        if not _is_full_sha256(expected_pre):
            return _hold("TARGET_PRE_SHA256_NOT_FULL_64_HEX")
        if cur_target_sha256 != expected_pre:
            return _hold("TARGET_PRECONDITION_MISMATCH",
                         expected=expected_pre, actual=cur_target_sha256)
        expected_pre16 = child.get("target_pre_hash")
        if expected_pre16 is not None and (cur_target_sha256 or "")[:16] != expected_pre16:
            return _hold("TARGET_PRE_HASH16_MISMATCH")
        target_operation = "REPLACE"
    target_pre_sha256_verified = True

    # ── 9. Scope / BatchProposal ──────────────────────────────────
    batch_id = envelope.get("batch_id")
    batch_integrity_checked = False
    scope_source = None
    if selector_dir is not None and batch_id:
        batch = _S._load_batch(batch_id, selector_dir)
        if batch is None:
            return _hold("BATCH_PROPOSAL_NOT_FOUND", batch_id=batch_id)
        if batch.get("batch_hash") != envelope.get("batch_hash"):
            return _hold("BATCH_HASH_MISMATCH")
        ok_b, reason_b = _E.verify_batch_integrity(batch, ledger_dir)
        if not ok_b:
            return _hold(f"BATCH_INTEGRITY_FAILED:{reason_b}")
        sel_target = next(
            (e.get("target_path") for e in (batch.get("selected_entries") or [])
             if e.get("candidate_id") == child.get("candidate_entry_id")),
            None,
        )
        sel_abs, _ = _C.canonicalize_write_target(sel_target, root)
        if sel_abs is None or sel_abs != target_abs:
            return _hold("TARGET_NOT_IN_APPROVED_BATCH_SCOPE", batch_target=sel_target)
        batch_integrity_checked = True
        scope_source = "BATCH_PROPOSAL"
    else:
        # Aucun batch dans la chaîne d'autorité fournie : scope vérifié
        # contre le PreExecutionContext canonique (approved_scope) —
        # jamais un pass silencieux : batch_integrity_checked reste FALSE.
        approved = pctx.get("approved_scope") or []
        if child.get("target_path") not in approved:
            return _hold("TARGET_NOT_IN_PRE_EXECUTION_CONTEXT_SCOPE", approved_scope=approved)
        scope_source = "PRE_EXECUTION_CONTEXT"
    scope_verified = True

    # ── 10. PREFLIGHT_PASS — aucune mutation, non-souverain ─────────
    return {
        "status": STATUS_PASS,
        "reason": None,
        "batch_execution_id": batch_execution_id,
        "child_execution_id": child_execution_id,
        "operation_type": OPERATION_TYPE,
        "target_operation": target_operation,
        "execution_authority_hash": recomputed_eah,
        "approval_id": approval_id,
        "kx108_pre_decision_record_id": kx108_pre_decision_record_id,
        "kx108_pre_gate": pre.get("x108_gate"),
        "source_content_sha256_verified": source_content_sha256_verified,
        "target_pre_sha256_verified": target_pre_sha256_verified,
        "source_path_confined": source_path_confined,
        "scope_verified": scope_verified,
        "scope_source": scope_source,
        "batch_integrity_checked": batch_integrity_checked,
        "protected_scope_status": "CLEAN",
        "pre_execution_context_verified": True,
        "authority": AUTHORITY,
        "write_capability": False,
        "preflight_cache_authority": PREFLIGHT_CACHE_AUTHORITY,
        # jamais d'octets source bruts, jamais de jeton d'exécution réutilisable
    }


# ══════════════════════════════════════════════════════════════════════════
#  C2_D_ATOMIC_PRODUCTION_ACTIVATION_V1 — ENTRYPOINT GOUVERNÉ D'ÉCRITURE
# ══════════════════════════════════════════════════════════════════════════
#
# `run_governed_content_apply(...)` est le SEUL point du système qui porte
# `write_capability = True`. Entrées : identifiants + répertoires de magasin
# UNIQUEMENT. Aucun dict/octet/hash/chemin/EAH/record/disposition fourni par
# l'appelant n'est autorité. Aucun jeton PREFLIGHT_PASS réutilisable.
#
# Aucune issue publique de SUCCÈS avant KX108_POST ALLOW vérifié. La
# fonction poursuit SYNCHRONEMENT : preflight -> source/cible durcies ->
# SealedRollbackEvidence (persistée+vérifiée AVANT écriture) -> mutation ->
# B mesuré -> SealedApplyReceipt (persisté+vérifié) -> TestContractResult ->
# évidence POST liée cryptographiquement au scellé -> KX108_POST lié ->
# disposition D1 -> KEEP | rollback D2.

C2_INTERNAL_APPLY_STAGE_APPLIED = "INTERNAL_APPLY_STAGE_APPLIED_RECEIPT_SEALED"

GOVERNED_REMEDIATION_KEPT_ELIGIBLE_FOR_HUMAN_COMMIT_REVIEW = "GOVERNED_REMEDIATION_KEPT_ELIGIBLE_FOR_HUMAN_COMMIT_REVIEW"
GOVERNED_REMEDIATION_REJECTED_ROLLED_BACK = "GOVERNED_REMEDIATION_REJECTED_ROLLED_BACK"
GOVERNED_REMEDIATION_ROLLBACK_FAILED_QUARANTINE = "GOVERNED_REMEDIATION_ROLLBACK_FAILED_QUARANTINE"
GOVERNED_REMEDIATION_APPLY_REJECTED_NO_MUTATION = "GOVERNED_REMEDIATION_APPLY_REJECTED_NO_MUTATION"
GOVERNED_REMEDIATION_APPLY_STATE_UNKNOWN_QUARANTINE = "GOVERNED_REMEDIATION_APPLY_STATE_UNKNOWN_QUARANTINE"

_C2_PUBLIC_STATES = frozenset({
    GOVERNED_REMEDIATION_KEPT_ELIGIBLE_FOR_HUMAN_COMMIT_REVIEW,
    GOVERNED_REMEDIATION_REJECTED_ROLLED_BACK,
    GOVERNED_REMEDIATION_ROLLBACK_FAILED_QUARANTINE,
    GOVERNED_REMEDIATION_APPLY_REJECTED_NO_MUTATION,
    GOVERNED_REMEDIATION_APPLY_STATE_UNKNOWN_QUARANTINE,
})

KX108_PRE_REVERIFIED_IMMEDIATELY_BEFORE_WRITE = True
C2_SOURCE_CONTENT_REHASH_IMMEDIATELY_BEFORE_WRITE = True
C2_TARGET_PRESTATE_DOUBLE_CHECK = True
WRITE_EXCEPTION_TARGET_STATE_REMEASURED = True
PUBLIC_SUCCESS_BEFORE_KX108_POST_ALLOW = False


def _c2_mod():
    import sys as _s
    _d = str(Path(__file__).resolve().parent)
    if _d not in _s.path:
        _s.path.insert(0, _d)
    import obsidia_sealed_evidence_v0 as SEV
    import obsidia_test_contract as TC
    import obsidia_kx108_evidence_adapter as ADP
    import obsidia_post_execution_disposition_v0 as DISP
    import obsidia_governed_rollback_v0 as RB
    import obsidia_governed_write_guard_v0 as WG
    return SEV, TC, ADP, DISP, RB, WG


def _rej(reason: str, **extra) -> dict:
    return {"status": GOVERNED_REMEDIATION_APPLY_REJECTED_NO_MUTATION,
            "reason": reason, "target_mutated": False,
            "authority": AUTHORITY, "decision_authority": DECISION_AUTHORITY, **extra}


def _quarantine(reason: str, **extra) -> dict:
    return {"status": GOVERNED_REMEDIATION_APPLY_STATE_UNKNOWN_QUARANTINE,
            "reason": reason, "authority": AUTHORITY,
            "decision_authority": DECISION_AUTHORITY, **extra}


def _sha256_file(p: Path) -> "Optional[str]":
    try:
        if not p.exists() or not p.is_file():
            return None
        return hashlib.sha256(p.read_bytes()).hexdigest()
    except OSError:
        return None


def _reserve_c2_shared_pre(*, pre, pctx, child, src_bytes, root,
                           execution_dir, kx108_decision_dir,
                           pre_execution_context_dir, derived_authority_context):
    """Consume the native K1 PRE identity; not a new authorization or finality."""
    import json
    from types import SimpleNamespace
    from periphery.world_calls import sovereign_ticket as ST, ticket_store as TS
    from obsidia_governed_write_capability_v1 import (
        _shared_ledger_path, _safe_dir, _single_regular, _review_shared_claim,
    )
    from sigma.tooling.governed_bounded_apply import _k1_wal_flush_metadata_parents
    ledger = _shared_ledger_path()
    ex = _safe_dir(Path(execution_dir or _E.EXECUTION_DIR).absolute())
    ds = _safe_dir(Path(kx108_decision_dir or _DS.KX108_DECISION_DIR).absolute())
    cx = _safe_dir(Path(pre_execution_context_dir or _PEC.PRE_EXECUTION_CONTEXT_DIR).absolute())
    worktree = _safe_dir(Path(root))
    repo = _safe_dir(Path(pctx["repository_root"]))
    for directory in (worktree, ex, ds, cx):
        if ledger.is_relative_to(directory):
            raise PermissionError("C2_SHARED_LEDGER_OVERLAPS_TRANSACTION")
    record_id = pre["decision_record_id"]
    marker = "kx108-decision-record:" + record_id
    before = None
    if ledger.exists():
        st = ledger.lstat()
        before = (st.st_dev, st.st_ino)
        with ledger.open("r", encoding="utf-8") as f:
            for line in f:
                row = json.loads(line)
                if (not isinstance(row, dict) or not isinstance(row.get("nonce"), str)
                        or not isinstance(row.get("ticket_id"), str)
                        or row.get("state") not in ("RESERVED", "COMMITTED", "FAILED")):
                    raise PermissionError("C2_SHARED_LEDGER_INVALID_ROW")
                if row["nonce"] == marker:
                    raise PermissionError("C2_SHARED_DECISION_ALREADY_USED")
    ST.require_persistent_kernel_keys([ST._DEFAULT_KEY_ID])
    fresh = _DS.load_kx108_decision_record(record_id, ds)
    if (not _DS.verify_kx108_decision_record_authenticity(fresh)[0]
            or fresh.get("decision_record_hash") != pre.get("decision_record_hash")):
        raise PermissionError("C2_SHARED_PRE_AUTH_INVALID")
    proposal = fresh["pre_c132_evidence"]["bindings"]["proposal_id"]
    target = child["target_path"]
    if hashlib.sha256(src_bytes).hexdigest() != child["source_content_sha256"]:
        raise PermissionError("C2_SHARED_SOURCE_DRIFT")
    payload = [{"path": target, "content": src_bytes.decode("utf-8", errors="strict"), "type": "WRITE"}]
    input_hash = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()
    base = pctx["base_sha"]
    args = dict(action_payload=payload, decision_store_dir=ds,
                target_worktree=str(worktree), base_sha=base, approved_scope=[target],
                execution_dir=ex, pre_execution_context_dir=cx, repo_root=repo,
                derived_authority_context=derived_authority_context)
    ticket = ST.issue_sovereign_ticket_from_decision_record(
        record_id, action_id=proposal, scope="bounded_apply", input_hash=input_hash,
        action_hash=hashlib.sha256(f"{worktree}:{base}".encode()).hexdigest(), **args)
    verified_ticket = TS.verify_and_consume_sovereign_ticket(
        ticket, required_scope="bounded_apply", expected_action_id=proposal, **args)
    if _shared_ledger_path() != ledger or not _single_regular(ledger):
        raise PermissionError("C2_SHARED_LEDGER_DRIFT")
    st = ledger.lstat()
    if before is not None and before != (st.st_dev, st.st_ino):
        raise PermissionError("C2_SHARED_LEDGER_REPLACED")
    claim = {"ledger_path": str(ledger), "ledger_identity": [st.st_dev, st.st_ino],
             "ticket_id": ticket.ticket_id, "ticket_nonce": ticket.nonce,
             "verified_ticket": verified_ticket, "input_hash": input_hash,
             "base_sha": base, "approved_scope": [target],
             "decision_store_dir": ds, "proposal_id": proposal,
             "decision_record_id": record_id}
    # The existing Writer reviewer needs only the canonical decision ID here.
    # This descriptor is not a Writer capability and grants no authority.
    descriptor = SimpleNamespace(kx108_pre_decision_record_id=record_id)
    # Writer's reviewer contract is deliberately the four-field ledger claim.
    # C2 carries additional transaction metadata in its own claim; pass only
    # the canonical shared-reservation projection to the unchanged reviewer.
    _review_shared_claim({key: claim[key] for key in (
        "ledger_path", "ledger_identity", "ticket_id", "ticket_nonce",
    )}, descriptor)
    with ledger.open("r+b") as f:
        opened = os.fstat(f.fileno())
        if [opened.st_dev, opened.st_ino] != claim["ledger_identity"]:
            raise PermissionError("C2_SHARED_LEDGER_OPEN_DRIFT")
        os.fsync(f.fileno())
    _k1_wal_flush_metadata_parents(ledger)
    _review_shared_claim({key: claim[key] for key in (
        "ledger_path", "ledger_identity", "ticket_id", "ticket_nonce",
    )}, descriptor)
    return claim


def _persist_c2_k1_wal(*, shared_claim, preimage, preimage_sha256,
                       postimage_sha256, target_path, root, created_at,
                       c2_binding):
    """Persist the native K1 authenticated WAL before C2 mutates its target.

    The bridge stores only an existing UTF-8 write target, matching K1's
    native rollback contract. It does not create authorization: the ticket
    has already been consumed from the canonical PRE and is revalidated by
    SealedRollbackEvidence.persist_wal.
    """
    from periphery.world_calls import ticket_store as TS
    from sigma.tooling.governed_bounded_apply import SealedRollbackEvidence
    ticket = shared_claim.get("verified_ticket")
    if ticket is None:
        raise PermissionError("C2_K1_VERIFIED_TICKET_REQUIRED")
    consumed = TS.load_consumed_nonces()
    for nonce in (ticket.nonce,
                  "kx108-decision-record:" + str(shared_claim["decision_record_id"])):
        row = consumed.get(nonce, {})
        if row.get("state") != "COMMITTED" or row.get("ticket_id") != ticket.ticket_id:
            raise PermissionError("C2_K1_TICKET_CONSUMPTION_NOT_COMMITTED")
    try:
        preimage_text = preimage.decode("utf-8", errors="strict")
    except UnicodeError as exc:
        raise PermissionError("C2_K1_WAL_UTF8_TARGET_REQUIRED") from exc
    evidence = SealedRollbackEvidence(
        evidence_id=str(c2_binding["sealed_rollback_evidence_id"]),
        proposal_id=str(shared_claim["proposal_id"]),
        created_at=created_at,
        original_files={str(target_path): preimage_text},
        pre_state_hashes={str(target_path): str(preimage_sha256)},
    )
    wal_path = evidence.persist_wal(
        str(root), verified_ticket=ticket,
        decision_store_dir=shared_claim["decision_store_dir"],
        base_sha=shared_claim["base_sha"],
        patch_hash=shared_claim["input_hash"],
        approved_scope=shared_claim["approved_scope"],
        post_state_hashes={str(target_path): str(postimage_sha256)},
        c2_binding=c2_binding,
    )
    return evidence, wal_path


def _finalize_c2_k1_positive(evidence, root, target_path, target_identity,
                             *, post_record, test_result_id, translation_hash):
    """Publish the native K1 positive finality after authenticated POST ALLOW."""
    from sigma.tooling import governed_bounded_apply as K1
    data = evidence._k1_wal_v2_data
    if K1._k1_wal_current_state(data) != "FINALIZING":
        raise PermissionError("C2_K1_FINALITY_REQUIRES_FINALIZING")
    binding = data.get("c2_binding")
    ok_post, reason_post = _DS.verify_kx108_decision_record_authenticity(post_record)
    if not ok_post or _DS.decision_phase_of(post_record) != _DS.POST_DECISION_PHASE:
        raise PermissionError("C2_K1_POSITIVE_POST_INVALID:" + str(reason_post))
    post_fields = {
        "x108_gate": "ALLOW",
        "kx108_pre_decision_record_id": data.get("decision_record_id"),
        "kx108_pre_decision_record_hash": data.get("decision_record_hash"),
        "execution_authority_hash": (binding or {}).get("execution_authority_hash"),
        "approval_id": (binding or {}).get("approval_id"),
        "child_execution_id": (binding or {}).get("child_execution_id"),
        "test_result_id": test_result_id,
        "sealed_rollback_evidence_id": (binding or {}).get("sealed_rollback_evidence_id"),
        "sealed_rollback_evidence_hash": (binding or {}).get("sealed_rollback_evidence_hash"),
        "kx108_input_translation_hash": translation_hash,
    }
    if any(post_record.get(key) != value for key, value in post_fields.items()):
        raise PermissionError("C2_K1_POSITIVE_POST_WAL_BINDING_MISMATCH")
    target = Path(root) / str(target_path)
    with K1.pin_verified_windows_postimage(
        target, Path(root), data["post_state_hashes"][str(target_path)],
        target_identity,
    ):
        K1._k1_wal_write_finality_receipt(data)
        K1._k1_wal_flush_metadata_parents(K1._k1_wal_finality_receipt_path(data))
        K1._k1_wal_write_terminal_receipt(data)
        K1._k1_wal_flush_metadata_parents(K1._k1_wal_terminal_receipt_path(data))
        K1._k1_wal_record_state(data, "COMMITTED")
        evidence.clear_wal(str(root))


def _finalize_c2_k1_negative(evidence, root, target_path, target_identity,
                             *, post_record, rollback_record):
    """Seal authenticated negative POST plus verified rollback as C2 finality.

    K1 remains FINALIZING permanently; this receipt is C2-specific and never
    publishes a positive COMMITTED terminal.
    """
    import hmac
    import json
    from periphery.world_calls import sovereign_ticket as ST
    import obsidia_governed_rollback_v0 as RB
    from sigma.tooling import governed_bounded_apply as K1
    data = evidence._k1_wal_v2_data
    if K1._k1_wal_current_state(data) != "FINALIZING":
        raise PermissionError("C2_K1_NEGATIVE_FINALITY_REQUIRES_FINALIZING")
    if K1._k1_wal_finality_receipt_present(data) or K1._k1_wal_terminal_receipt_present(data):
        raise PermissionError("C2_K1_POSITIVE_FINALITY_ALREADY_EXISTS")
    if post_record.get("x108_gate") not in ("HOLD", "BLOCK"):
        raise PermissionError("C2_NEGATIVE_POST_GATE_REQUIRED")
    ok_post, reason_post = _DS.verify_kx108_decision_record_authenticity(post_record)
    if not ok_post or _DS.decision_phase_of(post_record) != _DS.POST_DECISION_PHASE:
        raise PermissionError("C2_NEGATIVE_POST_INVALID:" + str(reason_post))
    ok_rollback, reason_rollback = RB.verify_rollback_result(rollback_record)
    if not ok_rollback:
        raise PermissionError("C2_NEGATIVE_ROLLBACK_INVALID:" + str(reason_rollback))
    identity = K1._k1_wal_lifecycle_identity(data)
    c2_binding = data.get("c2_binding")
    if not isinstance(c2_binding, dict):
        raise PermissionError("C2_NEGATIVE_WAL_BINDING_MISSING")
    pre_id = data.get("decision_record_id")
    pre_hash = data.get("decision_record_hash")
    if (post_record.get("kx108_pre_decision_record_id") != pre_id
            or post_record.get("kx108_pre_decision_record_hash") != pre_hash
            or post_record.get("execution_authority_hash") != c2_binding["execution_authority_hash"]
            or post_record.get("sealed_rollback_evidence_id") != c2_binding["sealed_rollback_evidence_id"]
            or post_record.get("sealed_rollback_evidence_hash") != c2_binding["sealed_rollback_evidence_hash"]
            or post_record.get("child_execution_id") != c2_binding["child_execution_id"]
            or data.get("evidence_id") != c2_binding["sealed_rollback_evidence_id"]):
        raise PermissionError("C2_NEGATIVE_POST_WAL_BINDING_MISMATCH")
    expected_rollback = {
        "kx108_pre_decision_record_id": pre_id,
        "kx108_pre_decision_record_hash": pre_hash,
        "kx108_post_decision_record_id": post_record.get("decision_record_id"),
        "kx108_post_decision_record_hash": post_record.get("decision_record_hash"),
        "execution_authority_hash": c2_binding["execution_authority_hash"],
        "child_execution_id": c2_binding["child_execution_id"],
        "approval_id": c2_binding["approval_id"],
        "target_path": next(iter(data["pre_state_hashes"])),
        "expected_post_sha256": next(iter(data["post_state_hashes"].values())),
        "restored_pre_sha256": next(iter(data["pre_state_hashes"].values())),
        "observed_after_rollback_sha256": next(iter(data["pre_state_hashes"].values())),
        "apply_receipt_sha256": post_record.get("sealed_apply_receipt_hash"),
        "rollback_evidence_sha256": c2_binding["sealed_rollback_evidence_hash"],
    }
    if any(rollback_record.get(key) != value
           for key, value in expected_rollback.items()):
        raise PermissionError("C2_NEGATIVE_ROLLBACK_WAL_BINDING_MISMATCH")
    if rollback_record.get("status") not in ("ROLLBACK_SUCCEEDED", "ALREADY_ROLLED_BACK"):
        raise PermissionError("C2_NEGATIVE_ROLLBACK_NOT_CONFIRMED")
    body = {
        "schema": "C2_K1_NEGATIVE_TERMINAL_V1",
        "state": "POST_ROLLED_BACK",
        "wal_identity": identity,
        "c2_binding": c2_binding,
        "post_decision_record_id": post_record.get("decision_record_id"),
        "post_decision_record_hash": post_record.get("decision_record_hash"),
        "post_gate": post_record.get("x108_gate"),
        "rollback_result_id": rollback_record.get("rollback_result_id"),
        "rollback_result_hash": rollback_record.get("rollback_result_hash"),
        "target_path": str(target_path),
        "restored_sha256": data["pre_state_hashes"][str(target_path)],
        "expected_post_sha256": data["post_state_hashes"][str(target_path)],
    }
    if not all(isinstance(body[k], str) and body[k] for k in (
            "post_decision_record_id", "post_decision_record_hash",
            "rollback_result_id", "rollback_result_hash")):
        raise PermissionError("C2_NEGATIVE_TERMINAL_BINDING_INCOMPLETE")
    auth = ST.compute_authenticator(
        b"OBSIDIA_C2_K1_NEGATIVE_TERMINAL_V1\x00" +
        json.dumps(body, sort_keys=True, separators=(",", ":"),
                   ensure_ascii=False).encode("utf-8")
    )
    wal_file = K1._k1_wal_terminal_receipt_path(data)
    path = wal_file.with_name("c2-negative-" + data["evidence_id"] + ".json")
    K1._k1_wal_terminal_check_path(path)
    if path.exists() or path.is_symlink() or getattr(path, "is_junction", lambda: False)():
        raise PermissionError("C2_NEGATIVE_TERMINAL_ALREADY_EXISTS")
    path.parent.mkdir(parents=True, exist_ok=True)
    K1._k1_wal_terminal_check_path(path)
    K1._k1_wal_flush_metadata_parents(Path(root) / str(target_path))
    raw = (json.dumps({**body, "authenticator": auth}, sort_keys=True,
                      ensure_ascii=False) + "\n").encode("utf-8")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    fd = os.open(str(path), flags, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    K1._k1_wal_flush_metadata_parents(path)
    stored = json.loads(path.read_text(encoding="utf-8"))
    supplied = stored.pop("authenticator", None)
    if stored != body or not isinstance(supplied, str) or not hmac.compare_digest(supplied, auth):
        raise PermissionError("C2_NEGATIVE_TERMINAL_VERIFY_FAILED")
    target = Path(root) / str(target_path)
    with K1.pin_verified_windows_postimage(
        target, Path(root), data["pre_state_hashes"][str(target_path)],
        target_identity,
    ):
        evidence.clear_wal(str(root))
    return path


def _reconcile_c2_negative_terminal_wal(root, *, post_decision_store_dir=None,
                                       rollback_result_dir=None):
    """Finish cleanup only when authenticated negative finality is durable.

    A FINALIZING WAL without its C2 terminal receipt is never recovered or
    rolled back here. The terminal must bind an authentic negative POST and
    persisted rollback result, and the target must already measure as the
    sealed preimage before WAL cleanup is allowed.
    """
    import hmac
    import json
    from periphery.world_calls import sovereign_ticket as ST
    from sigma.tooling import governed_bounded_apply as K1
    root = Path(root).resolve()
    wal_dir = root / ".obsidia_wal"
    if not wal_dir.exists():
        return {"state": "NONE"}
    if wal_dir.is_symlink() or getattr(wal_dir, "is_junction", lambda: False)() \
            or not wal_dir.is_dir():
        return {"state": "HOLD", "reason": "C2_K1_WAL_DIRECTORY_UNSAFE"}
    entries = list(wal_dir.iterdir())
    if not entries:
        return {"state": "NONE"}
    if len(entries) != 1:
        return {"state": "NONE"}
    wal_path = entries[0]
    if wal_path.is_symlink() or getattr(wal_path, "is_junction", lambda: False)() \
            or not wal_path.is_file() or not wal_path.name.startswith("wal_"):
        return {"state": "HOLD", "reason": "C2_K1_WAL_ENTRY_UNSAFE"}
    try:
        data = json.loads(wal_path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.get("wal_version") != "K1_WAL_V2":
            return {"state": "NONE"}
        binding = data.get("c2_binding")
        if binding is None:
            return {"state": "NONE"}
        supplied_wal_auth = data.get("authenticator")
        if (not isinstance(supplied_wal_auth, str)
                or not hmac.compare_digest(
                    supplied_wal_auth,
                    ST.compute_authenticator(K1._k1_wal_v2_bytes(data)),
                )
                or data.get("worktree") != str(root)
                or data.get("state") != "MUTATION_IN_PROGRESS"
                or wal_path.name != f"wal_{data.get('proposal_id')}.json"):
            return {"state": "HOLD", "reason": "C2_NEGATIVE_WAL_AUTH_OR_STATE_INVALID"}
        lifecycle_state = K1._k1_wal_current_state(data)
        if lifecycle_state in ("PREPARED", "RECOVERING", "RECOVERED"):
            return {"state": "NONE"}
        if lifecycle_state != "FINALIZING":
            return {"state": "HOLD", "reason": "C2_NEGATIVE_WAL_STATE_UNRESOLVED"}
        if K1._k1_wal_finality_receipt_present(data) or K1._k1_wal_terminal_receipt_present(data):
            return {"state": "HOLD", "reason": "C2_NEGATIVE_WAL_POSITIVE_FINALITY_CONFLICT"}
        if (not isinstance(binding, dict)
                or set(binding) != {"batch_execution_id", "child_execution_id",
                                    "execution_authority_hash", "approval_id",
                                    "sealed_rollback_evidence_id", "sealed_rollback_evidence_hash"}
                or data.get("evidence_id") != binding.get("sealed_rollback_evidence_id")):
            return {"state": "HOLD", "reason": "C2_NEGATIVE_WAL_BINDING_INVALID"}

        terminal_path = K1._k1_wal_terminal_receipt_path(data).with_name(
            "c2-negative-" + data["evidence_id"] + ".json")
        K1._k1_wal_terminal_check_path(terminal_path)
        if terminal_path.is_symlink() or getattr(terminal_path, "is_junction", lambda: False)():
            return {"state": "HOLD", "reason": "C2_NEGATIVE_TERMINAL_PATH_UNSAFE"}
        if not terminal_path.is_file() or terminal_path.stat().st_nlink != 1:
            return {"state": "HOLD", "reason": "C2_NEGATIVE_TERMINAL_NOT_FOUND_OR_NOT_REGULAR"}
        terminal = json.loads(terminal_path.read_text(encoding="utf-8"))
        if not isinstance(terminal, dict):
            return {"state": "HOLD", "reason": "C2_NEGATIVE_TERMINAL_MALFORMED"}
        supplied_terminal_auth = terminal.pop("authenticator", None)
        post_id = terminal.get("post_decision_record_id")
        rollback_id = terminal.get("rollback_result_id")
        if (terminal.get("schema") != "C2_K1_NEGATIVE_TERMINAL_V1"
                or terminal.get("state") != "POST_ROLLED_BACK"
                or terminal.get("wal_identity") != K1._k1_wal_lifecycle_identity(data)
                or terminal.get("c2_binding") != binding
                or not isinstance(supplied_terminal_auth, str)
                or not hmac.compare_digest(
                    supplied_terminal_auth,
                    ST.compute_authenticator(
                        b"OBSIDIA_C2_K1_NEGATIVE_TERMINAL_V1\x00" +
                        json.dumps(terminal, sort_keys=True, separators=(",", ":"),
                                   ensure_ascii=False).encode("utf-8")),
                )):
            return {"state": "HOLD", "reason": "C2_NEGATIVE_TERMINAL_AUTH_OR_WAL_BINDING_INVALID"}

        path_map = data.get("pre_state_hashes")
        post_map = data.get("post_state_hashes")
        if (not isinstance(path_map, dict) or len(path_map) != 1
                or not isinstance(post_map, dict) or set(post_map) != set(path_map)):
            return {"state": "HOLD", "reason": "C2_NEGATIVE_WAL_TARGET_MAP_INVALID"}
        target_rel = next(iter(path_map))
        pre_hash = path_map[target_rel]
        post_hash = post_map[target_rel]
        if (terminal.get("target_path") != target_rel
                or terminal.get("restored_sha256") != pre_hash
                or terminal.get("expected_post_sha256") != post_hash):
            return {"state": "HOLD", "reason": "C2_NEGATIVE_TERMINAL_TARGET_BINDING_MISMATCH"}

        from scripts import obsidia_kx108_decision_store as DS
        from scripts import obsidia_governed_rollback_v0 as RB
        post = DS.load_kx108_decision_record(post_id, post_decision_store_dir)
        ok_post, reason_post = DS.verify_kx108_decision_record_authenticity(post)
        if (not ok_post or DS.decision_phase_of(post) != DS.POST_DECISION_PHASE
                or post.get("x108_gate") not in ("HOLD", "BLOCK")
                or post.get("kx108_pre_decision_record_id") != data.get("decision_record_id")
                or post.get("kx108_pre_decision_record_hash") != data.get("decision_record_hash")
                or post.get("batch_execution_id") != binding.get("batch_execution_id")
                or post.get("child_execution_id") != binding.get("child_execution_id")
                or post.get("approval_id") != binding.get("approval_id")
                or post.get("execution_authority_hash") != binding.get("execution_authority_hash")
                or post.get("sealed_rollback_evidence_id") != binding.get("sealed_rollback_evidence_id")
                or post.get("sealed_rollback_evidence_hash") != binding.get("sealed_rollback_evidence_hash")
                or terminal.get("post_gate") != post.get("x108_gate")
                or post.get("decision_record_hash") != terminal.get("post_decision_record_hash")
                or post_id != terminal.get("post_decision_record_id")):
            return {"state": "HOLD", "reason": "C2_NEGATIVE_POST_NOT_AUTHENTICALLY_BOUND" +
                    (":" + str(reason_post) if reason_post else "")}
        rollback = RB.load_rollback_result(rollback_id, rollback_result_dir)
        ok_rollback, reason_rollback = RB.verify_rollback_result(rollback)
        expected_rollback = {
            "rollback_result_id": rollback_id,
            "rollback_result_hash": terminal.get("rollback_result_hash"),
            "batch_execution_id": binding.get("batch_execution_id"),
            "child_execution_id": binding.get("child_execution_id"),
            "execution_authority_hash": binding.get("execution_authority_hash"),
            "approval_id": binding.get("approval_id"),
            "kx108_pre_decision_record_id": data.get("decision_record_id"),
            "kx108_pre_decision_record_hash": data.get("decision_record_hash"),
            "kx108_post_decision_record_id": post_id,
            "kx108_post_decision_record_hash": post.get("decision_record_hash"),
            "target_path": target_rel,
            "expected_post_sha256": post_hash,
            "restored_pre_sha256": pre_hash,
            "observed_after_rollback_sha256": pre_hash,
            "apply_receipt_sha256": post.get("sealed_apply_receipt_hash"),
            "rollback_evidence_sha256": binding.get("sealed_rollback_evidence_hash"),
            "decision_authority": "KX108_ONLY",
        }
        if (not ok_rollback or rollback.get("status") not in
                (RB.ROLLBACK_SUCCEEDED, RB.ALREADY_ROLLED_BACK)
                or any(rollback.get(k) != v for k, v in expected_rollback.items())):
            return {"state": "HOLD", "reason": "C2_NEGATIVE_ROLLBACK_NOT_AUTHENTICALLY_BOUND" +
                    (":" + str(reason_rollback) if reason_rollback else "")}

        if os.name != "nt":
            return {"state": "HOLD", "reason": "C2_NEGATIVE_RECONCILIATION_REQUIRES_WINDOWS_HANDLE"}
        from sigma.tooling.governed_bounded_apply import (
            _k1_attest_existing_write_target, pin_verified_windows_postimage,
        )
        targets = K1._validated_rollback_targets(root, data.get("original_files"))
        target = targets[target_rel]
        attestation = _k1_attest_existing_write_target(root, target_rel)
        if attestation[0] != pre_hash:
            return {"state": "HOLD", "reason": "C2_NEGATIVE_RECONCILIATION_TARGET_NOT_PREIMAGE"}
        with pin_verified_windows_postimage(target, root, pre_hash, attestation[1:3]):
            wal_path.unlink()
            K1._k1_wal_flush_metadata_parents(wal_path)
        return {"state": "RECONCILED", "post_decision_record_id": post_id,
                "rollback_result_id": rollback_id}
    except Exception as exc:
        return {"state": "HOLD", "reason": "C2_NEGATIVE_RECONCILIATION_FAILED:" +
                type(exc).__name__}


def _recover_c2_k1_wal_before_apply(root, *, post_decision_store_dir=None,
                                   rollback_result_dir=None):
    """Recover only through K1's authenticated recovery path; unresolved means HOLD."""
    from sigma.tooling.governed_bounded_apply import SealedRollbackEvidence
    wal_dir = Path(root) / ".obsidia_wal"
    if not wal_dir.exists():
        return {"ok": True, "recovered": []}
    if wal_dir.is_symlink() or getattr(wal_dir, "is_junction", lambda: False)() \
            or not wal_dir.is_dir():
        return {"ok": False, "reason": "C2_K1_WAL_DIRECTORY_UNSAFE"}
    negative = _reconcile_c2_negative_terminal_wal(
        root, post_decision_store_dir=post_decision_store_dir,
        rollback_result_dir=rollback_result_dir)
    if negative.get("state") == "HOLD":
        return {"ok": False, "reason": negative.get("reason")}
    if negative.get("state") == "RECONCILED":
        return {"ok": True, "recovered": ["C2_NEGATIVE_TERMINAL_RECONCILED"]}
    entries = list(wal_dir.iterdir())
    if not entries:
        return {"ok": True, "recovered": []}
    try:
        recovered = SealedRollbackEvidence.recover_dangling_wal(str(root))
    except Exception as exc:
        return {"ok": False, "reason": "C2_K1_WAL_RECOVERY_FAILED:" + type(exc).__name__}
    if list(wal_dir.iterdir()):
        return {"ok": False, "reason": "C2_K1_WAL_UNRESOLVED"}
    return {"ok": True, "recovered": recovered}


def run_governed_content_apply(
    batch_execution_id: str,
    child_execution_id: str,
    approval_id: str,
    kx108_pre_decision_record_id: str,
    *,
    execution_dir: Optional[Path] = None,
    pre_execution_context_dir: Optional[Path] = None,
    kx108_decision_dir: Optional[Path] = None,
    post_decision_store_dir: Optional[Path] = None,
    selector_dir: Optional[Path] = None,
    ledger_dir: Optional[Path] = None,
    test_contract_results_dir: Optional[Path] = None,
    sealed_receipt_dir: Optional[Path] = None,
    sealed_rollback_evidence_dir: Optional[Path] = None,
    rollback_result_dir: Optional[Path] = None,
    repo_root: Optional[Path] = None,
    derived_authority_context=None,
    c2_write_intent_dir: Optional[Path] = None,
) -> dict:
    """Chemin de PRODUCTION gouverné unique — cf. bannière ci-dessus.

    STAGE 4F REPAIR — `derived_authority_context` :
      * ABSENT + `approved_by == HUMAN`  → chemin historique STRICTEMENT
        inchangé (aucun verrou, aucune re-vérif d'autorité de mission).
      * ABSENT + `approved_by` dérivé    → `_validate_approval` échoue fermé
        (`DERIVED_APPROVAL_REQUIRES_CANONICAL_CONTEXT`).
      * PRÉSENT → l'approbation dérivée est re-vérifiée CANONIQUEMENT à
        l'entrée, PUIS la re-vérif finale de fraîcheur + la mutation
        physique + la mesure post-écriture s'exécutent SOUS LE MÊME verrou
        inter-processus (`mission_id`) que le writer de révocation HMA.
    """
    SEV, TC, ADP, DISP, RB, WG = _c2_mod()
    root = Path(repo_root or _C._REPO_ROOT).resolve()
    recovery = _recover_c2_k1_wal_before_apply(
        root, post_decision_store_dir=post_decision_store_dir,
        rollback_result_dir=rollback_result_dir)
    if not recovery.get("ok"):
        return _quarantine(recovery.get("reason", "C2_K1_WAL_RECOVERY_UNRESOLVED"))
    if recovery.get("recovered"):
        return _rej("C2_PRIOR_K1_WAL_RECOVERED_REAUTHORIZE",
                    recovered_proposal_ids=recovery["recovered"])

    def _governed_inline_atomic_replace(
        target_abs: Path,
        content: bytes,
        expected_target_pre_sha256: str,
    ) -> dict:
        from sigma.tooling.governed_bounded_apply import (
            _k1_attest_existing_write_target,
            _k1_physical_write_bytes,
        )
        if os.name != "nt":
            raise PermissionError("C2_K1_STABLE_WINDOWS_WRITE_REQUIRED")
        relative = str(target_abs.relative_to(root)).replace("\\", "/")
        attestation = _k1_attest_existing_write_target(root, relative)
        if attestation[0] != expected_target_pre_sha256:
            return {"status": _C.TARGET_PRECONDITION_MISMATCH,
                    "actual_target_sha256": attestation[0]}
        written = _k1_physical_write_bytes(target_abs, content, attestation, root)
        if written != len(content):
            return {"status": "K1_SHORT_WRITE", "bytes_written": written}
        return {"status": _C.CONTENT_APPLIED,
                "target_pre_sha256": expected_target_pre_sha256,
                "target_post_sha256": hashlib.sha256(content).hexdigest(),
                "bytes_written": written, "target_identity": attestation[1:3]}

    # ── 1. Revalidation pré-écriture COMPLÈTE (preflight_cache_authority = NONE) ──
    pf = validate_governed_apply_preflight(
        batch_execution_id, child_execution_id, approval_id, kx108_pre_decision_record_id,
        execution_dir=execution_dir, pre_execution_context_dir=pre_execution_context_dir,
        kx108_decision_dir=kx108_decision_dir, selector_dir=selector_dir,
        ledger_dir=ledger_dir, repo_root=root,
        derived_authority_context=derived_authority_context,
    )
    if pf.get("status") != STATUS_PASS:
        return _rej(f"PREFLIGHT_HOLD:{pf.get('reason')}", preflight=pf)

    # ── 2. Rechargement + revérification isolée (jamais le retour du preflight) ──
    envelope = _E._load_execution(batch_execution_id, execution_dir)
    if envelope is None or not envelope.get("integrity_verified") \
            or envelope.get("decision_authority") != DECISION_AUTHORITY:
        return _rej("ENVELOPE_INVALID_AT_WRITE_BOUNDARY")
    current_eah = _E.compute_execution_authority_hash(envelope)
    if not current_eah or current_eah != envelope.get("execution_authority_hash"):
        return _rej("EXECUTION_AUTHORITY_HASH_DRIFT_AT_WRITE_BOUNDARY")
    child = next((c for c in (envelope.get("children") or [])
                 if c.get("child_execution_id") == child_execution_id), None)
    if child is None:
        return _rej("CHILD_NOT_FOUND_AT_WRITE_BOUNDARY")
    if child.get("execution_status") != _E.PLANNED:
        return _rej("CHILD_NOT_PLANNED_AT_WRITE_BOUNDARY", actual=child.get("execution_status"))
    if child.get("operation_type") != OPERATION_TYPE:
        return _rej("UNSUPPORTED_OPERATION_AT_WRITE_BOUNDARY", op=child.get("operation_type"))
    child_source_sha = child.get("source_content_sha256")
    child_target_pre = child.get("target_pre_sha256")
    if not _is_full_sha256(child_source_sha):
        return _rej("CHILD_SOURCE_CONTENT_SHA256_NOT_FULL_64_HEX")
    if not _is_full_sha256(child_target_pre):
        return _rej("CHILD_TARGET_PRE_SHA256_NOT_FULL_64_HEX")  # C2 V0 = REPLACE only

    approval = _E.load_approval_artifact(approval_id, execution_dir)
    ok_a, r_a = _E.verify_approval_artifact(approval)
    if not ok_a:
        return _rej(f"HUMAN_APPROVAL_ARTIFACT_INVALID:{r_a}")
    ok_v, r_v = _E._validate_approval(
        approval, envelope, derived_authority_context=derived_authority_context)
    if not ok_v or approval.get("execution_authority_hash") != current_eah:
        return _rej(f"HUMAN_APPROVAL_NOT_BOUND:{r_v}")
    _stage4_derived = (approval.get("approved_by") == "HUMAN_MISSION_AUTHORITY_DERIVED")
    if _stage4_derived and derived_authority_context is None:
        return _rej("STAGE4_DERIVED_APPROVAL_WITHOUT_CANONICAL_CONTEXT")
    if (derived_authority_context is not None) and not _stage4_derived:
        return _rej("STAGE4_CONTEXT_WITH_NON_DERIVED_APPROVAL")

    pre = _DS.load_kx108_decision_record(kx108_pre_decision_record_id, kx108_decision_dir)
    # Refaire le contrôle HMAC juste avant la frontière de mutation :
    # le PREFLIGHT_PASS antérieur ne constitue jamais une autorité en cache.
    ok_p, r_p = _DS.verify_kx108_decision_record_authenticity(pre)
    if not ok_p:
        return _rej(f"KX108_PRE_DECISION_INVALID:{r_p}")
    if _DS.decision_phase_of(pre) != _DS.PRE_DECISION_PHASE:
        return _rej("KX108_PRE_NOT_PRE_EXECUTION_PHASE")
    if pre.get("x108_gate") != "ALLOW":
        return _rej("KX108_PRE_GATE_NOT_ALLOW", gate=pre.get("x108_gate"))
    if pre.get("execution_authority_hash") != current_eah:
        return _rej("KX108_PRE_EAH_MISMATCH")
    if pre.get("approval_id") != approval_id:
        return _rej("KX108_PRE_APPROVAL_ID_MISMATCH")
    pre_hash = pre["decision_record_hash"]

    pcid = envelope.get("pre_execution_context_id")
    if not pcid:
        return _rej("PRE_EXECUTION_CONTEXT_REQUIRED")
    pctx = _PEC.load_pre_execution_context_record(pcid, pre_execution_context_dir)
    ok_c, r_c = _PEC.verify_pre_execution_context_record(pctx)
    if not ok_c:
        return _rej(f"PRE_EXECUTION_CONTEXT_INVALID:{r_c}")
    if pctx.get("context_record_hash") != envelope.get("pre_execution_context_record_hash"):
        return _rej("PRE_EXECUTION_CONTEXT_HASH_MISMATCH")
    if not (pctx.get("worktree_isolated") and pctx.get("branch_isolated")):
        return _rej("PRE_EXECUTION_CONTEXT_ISOLATION_NOT_VERIFIED")
    if pctx.get("protected_scope_status") != "CLEAN":
        return _rej("PRE_EXECUTION_CONTEXT_PROTECTED_SCOPE_NOT_CLEAN")

    # ── 3. Source : confinement + reparse + SHA256 COMPLET, relu MAINTENANT ──
    src_bytes, r_src = _C.resolve_source_bytes(child, root)
    if src_bytes is None:
        return _rej(f"SOURCE_RESOLVE_FAILED:{r_src}")
    if hashlib.sha256(src_bytes).hexdigest() != child_source_sha:
        return _rej("SOURCE_CONTENT_SHA256_MISMATCH")
    # re-lecture ultime immédiatement avant l'écriture (fenêtre preflight->write)
    src_bytes2, r_src2 = _C.resolve_source_bytes(child, root)
    if src_bytes2 is None or src_bytes2 != src_bytes \
            or hashlib.sha256(src_bytes2).hexdigest() != child_source_sha:
        return _rej("SOURCE_CONTENT_DRIFT_BEFORE_WRITE")

    # ── 4. Cible : canonicalisation + protection + reparse + précondition ──
    target_abs, treason = _C.canonicalize_write_target(child.get("target_path"), root)
    if treason == "REFUSED_PROTECTED_TARGET":
        return _rej("PROTECTED_TARGET", target_path=child.get("target_path"))
    if treason or target_abs is None:
        return _rej(f"TARGET_SCOPE_REJECTED:{treason}", target_path=child.get("target_path"))
    target_literal = (root / Path(str(child.get("target_path")).replace("\\", "/")))
    try:
        target_literal.relative_to(root)
    except ValueError:
        return _rej("TARGET_LITERAL_OUTSIDE_REPO")
    if target_literal.exists() and target_literal.is_dir():
        return _rej("TARGET_IS_DIRECTORY")
    ok_rp, r_rp = WG.verify_path_reparse_safe(root, target_literal, kind="TARGET")
    if not ok_rp:
        return _rej(f"TARGET_REPARSE_UNSAFE:{r_rp}")
    cur_before = _sha256_file(target_literal)
    if cur_before != child_target_pre:
        return _rej("TARGET_PRECONDITION_MISMATCH", expected=child_target_pre, actual=cur_before)

    # ── 5. SealedRollbackEvidence — persistée + rechargée + vérifiée AVANT write ──
    preimage = target_literal.read_bytes()
    sre_rec, r_sre = SEV.build_sealed_rollback_evidence(
        batch_execution_id=batch_execution_id, child=child,
        execution_authority_hash=current_eah, approval_id=approval_id,
        kx108_pre_decision_record_id=kx108_pre_decision_record_id,
        kx108_pre_decision_record_hash=pre_hash, preimage_bytes=preimage,
    )
    if sre_rec is None:
        return _rej(f"ROLLBACK_EVIDENCE_SEAL_BUILD_FAILED:{r_sre}")
    sre_store = SEV.store_sealed_rollback_evidence(sre_rec, sealed_rollback_evidence_dir)
    if sre_store.get("status") not in (SEV.STATUS_STORED, SEV.STATUS_IDEMPOTENT):
        return _rej(f"ROLLBACK_EVIDENCE_SEAL_STORE_FAILED:{sre_store.get('status')}")
    sre_reloaded = SEV.load_sealed_rollback_evidence(sre_rec["sealed_rollback_evidence_id"],
                                                    sealed_rollback_evidence_dir)
    ok_sre, r_sre2 = SEV.verify_sealed_rollback_evidence(sre_reloaded)
    if not ok_sre:
        return _rej(f"ROLLBACK_EVIDENCE_SEAL_VERIFY_FAILED:{r_sre2}")
    sre_id = sre_rec["sealed_rollback_evidence_id"]
    sre_hash = sre_rec["sealed_rollback_evidence_hash"]
    k1_wal_evidence = None
    k1_wal_path = None
    from datetime import datetime, timezone

    # G4H — protocole WAL candidat, ACTIVÉ uniquement avec un magasin
    # explicitement fourni dans un test isolé. Le chemin historique n'est
    # pas modifié avant la preuve de l'issue/du crash-recovery complet.
    # Le journal est un témoin NON authentifié, jamais une autorisation.
    _g4h_intent = None
    _g4h_wal = None
    if c2_write_intent_dir is not None:
        if not isinstance(c2_write_intent_dir, Path):
            return _rej("G4H_WAL_DIR_NOT_EXPLICIT_PATH")
        try:
            import c2_write_intent_wal_v1 as _g4h_wal
            _g4h_intent = _g4h_wal.build_intent(
                batch_execution_id=batch_execution_id,
                child_execution_id=child_execution_id,
                execution_authority_hash=current_eah,
                approval_id=approval_id,
                pre_decision_record_id=kx108_pre_decision_record_id,
                pre_decision_record_hash=pre_hash,
                sealed_rollback_evidence_id=sre_id,
                sealed_rollback_evidence_hash=sre_hash,
                target_path=child.get("target_path"),
                target_pre_sha256=child_target_pre,
                target_post_sha256=child_source_sha,
            )
        except Exception as exc:
            return _rej(f"G4H_WAL_INTENT_BUILD_EXCEPTION:{type(exc).__name__}")
        if not isinstance(_g4h_intent, dict):
            return _rej("G4H_WAL_INTENT_BUILD_FAILED")

    def _g4h_publish_intent_before_write() -> tuple[bool, str | None]:
        if _g4h_intent is None:
            return True, None
        try:
            stored = _g4h_wal.store_intent(_g4h_intent, c2_write_intent_dir)
            # Un INTENT identique existe déjà : possible opération orpheline.
            # Refuser le replay, même si le payload est identique.
            if not isinstance(stored, dict) or stored.get("status") != _g4h_wal.STORED:
                return False, f"STORE_NOT_NEW:{stored.get('status') if isinstance(stored, dict) else 'INVALID'}"
            inspected = _g4h_wal.inspect_intent(c2_write_intent_dir, _g4h_intent["intent_id"])
            if not isinstance(inspected, dict) or inspected.get("reason") != "UNRESOLVED_INTENT":
                return False, "INTENT_RELOAD_NOT_VERIFIED"
        except Exception as exc:
            return False, f"PUBLISH_EXCEPTION:{type(exc).__name__}"
        return True, None

    # ── 6. MUTATION — double-check pré-état + reparse juste avant, remesure ──
    if derived_authority_context is not None:
        # STAGE 4F REPAIR — section critique LINÉARISÉE : la re-vérif canonique
        # finale de fraîcheur (révocations rechargées) + la mutation physique +
        # la mesure post-écriture s'exécutent sous le MÊME verrou inter-processus
        # (`mission_id`) que `record_mission_authority_revocation`. Aucun autre
        # processus ne peut committer une révocation entre le check et l'écriture.
        try:
            import obsidia_mission_authority_freshness_lock_v0 as _LK
            import obsidia_mission_authority_pre_adapter_v0 as _PADP
        except Exception as exc:  # noqa: BLE001
            return _rej(f"STAGE4_LINEARIZATION_PRIMITIVE_UNAVAILABLE:{exc!r}")
        _mid = (derived_authority_context or {}).get("mission_id")
        _lroot = (derived_authority_context or {}).get("authority_lock_root")
        if not (isinstance(_mid, str) and _mid and isinstance(_lroot, str) and _lroot):
            return _rej("STAGE4_LOCK_CONTEXT_INCOMPLETE")
        write_exc = None
        try:
            with _LK.mission_authority_lock(_mid, lock_root=_lroot):
                ok_fr, why_fr = _PADP.verify_derived_approval_with_context(
                    approval, envelope, derived_authority_context)
                if not ok_fr:
                    return _rej(f"STAGE4_AUTHORITY_STALE_UNDER_LOCK:{why_fr}")
                ok_rp2, r_rp2 = WG.verify_path_reparse_safe(root, target_literal, kind="TARGET")
                if not ok_rp2:
                    return _rej(f"TARGET_REPARSE_UNSAFE_PRE_REPLACE:{r_rp2}")
                if _sha256_file(target_literal) != child_target_pre:
                    return _rej("TARGET_DRIFT_BEFORE_REPLACE")
                ok_wal, why_wal = _g4h_publish_intent_before_write()
                if not ok_wal:
                    return _rej(f"G4H_WAL_PREWRITE_HOLD:{why_wal}")
                try:
                    shared_claim = _reserve_c2_shared_pre(
                        pre=pre, pctx=pctx, child=child, src_bytes=src_bytes, root=root,
                        execution_dir=execution_dir, kx108_decision_dir=kx108_decision_dir,
                        pre_execution_context_dir=pre_execution_context_dir,
                        derived_authority_context=derived_authority_context)
                except Exception as exc:
                    return _rej("C2_SHARED_RESERVATION_REFUSED:" + type(exc).__name__)
                try:
                    k1_wal_evidence, k1_wal_path = _persist_c2_k1_wal(
                        shared_claim=shared_claim, preimage=preimage,
                        preimage_sha256=child_target_pre,
                        postimage_sha256=child_source_sha,
                        target_path=child["target_path"], root=root,
                        created_at=datetime.now(timezone.utc).isoformat(),
                        c2_binding={
                            "batch_execution_id": batch_execution_id,
                            "child_execution_id": child_execution_id,
                            "execution_authority_hash": current_eah,
                            "approval_id": approval_id,
                            "sealed_rollback_evidence_id": sre_id,
                            "sealed_rollback_evidence_hash": sre_hash,
                        })
                except Exception as exc:
                    return _rej("C2_K1_WAL_PREPARE_REFUSED:" + type(exc).__name__)
                try:
                    wres = _governed_inline_atomic_replace(target_abs, src_bytes, child_target_pre)
                except Exception as exc:  # noqa: BLE001 — toute défaillance -> remesure
                    write_exc = repr(exc)
                    wres = {"status": "ATOMIC_REPLACE_RAISED", "exc": write_exc}
                measured = _sha256_file(target_literal)
        except _LK.MissionAuthorityLockTimeout as exc:
            return _rej(f"STAGE4_AUTHORITY_LOCK_TIMEOUT:{exc}")
    else:
        ok_rp2, r_rp2 = WG.verify_path_reparse_safe(root, target_literal, kind="TARGET")
        if not ok_rp2:
            return _rej(f"TARGET_REPARSE_UNSAFE_PRE_REPLACE:{r_rp2}")
        if _sha256_file(target_literal) != child_target_pre:
            return _rej("TARGET_DRIFT_BEFORE_REPLACE")

        ok_wal, why_wal = _g4h_publish_intent_before_write()
        if not ok_wal:
            return _rej(f"G4H_WAL_PREWRITE_HOLD:{why_wal}")

        write_exc = None
        try:
            shared_claim = _reserve_c2_shared_pre(
                pre=pre, pctx=pctx, child=child, src_bytes=src_bytes, root=root,
                execution_dir=execution_dir, kx108_decision_dir=kx108_decision_dir,
                pre_execution_context_dir=pre_execution_context_dir,
                derived_authority_context=derived_authority_context)
        except Exception as exc:
            return _rej("C2_SHARED_RESERVATION_REFUSED:" + type(exc).__name__)
        try:
            k1_wal_evidence, k1_wal_path = _persist_c2_k1_wal(
                shared_claim=shared_claim, preimage=preimage,
                preimage_sha256=child_target_pre,
                postimage_sha256=child_source_sha,
                target_path=child["target_path"], root=root,
                created_at=datetime.now(timezone.utc).isoformat(),
                c2_binding={
                    "batch_execution_id": batch_execution_id,
                    "child_execution_id": child_execution_id,
                    "execution_authority_hash": current_eah,
                    "approval_id": approval_id,
                    "sealed_rollback_evidence_id": sre_id,
                    "sealed_rollback_evidence_hash": sre_hash,
                })
        except Exception as exc:
            return _rej("C2_K1_WAL_PREPARE_REFUSED:" + type(exc).__name__)
        try:
            wres = _governed_inline_atomic_replace(target_abs, src_bytes, child_target_pre)
        except Exception as exc:  # noqa: BLE001 — toute défaillance -> remesure
            write_exc = repr(exc)
            wres = {"status": "ATOMIC_REPLACE_RAISED", "exc": write_exc}

        measured = _sha256_file(target_literal)
    ctx_common = {
        "batch_execution_id": batch_execution_id, "child_execution_id": child_execution_id,
        "execution_authority_hash": current_eah, "approval_id": approval_id,
        "kx108_pre_decision_record_id": kx108_pre_decision_record_id,
        "sealed_rollback_evidence_id": sre_id, "sealed_rollback_evidence_hash": sre_hash,
        "target_path": child.get("target_path"),
        "shared_reservation_ticket_id": shared_claim["ticket_id"],
        "k1_wal_path": str(k1_wal_path) if k1_wal_path else None,
    }

    if wres.get("status") != _C.CONTENT_APPLIED:
        # §13 — état re-MESURÉ, jamais supposé
        if measured == child_target_pre:
            return _rej(f"APPLY_FAILED_NO_CONFIRMED_MUTATION:{wres.get('status')}",
                        write_result=wres, write_exception=write_exc, **ctx_common)
        if measured == child_source_sha:
            return _rollback_after_mutation(
                RB, DISP, reason=f"WRITE_ANOMALY_MUTATION_OCCURRED:{wres.get('status')}",
                trigger_code="POST_EVIDENCE_UNAVAILABLE",
                child_execution_id=child_execution_id,
                kx108_pre_decision_record_id=kx108_pre_decision_record_id,
                execution_dir=execution_dir, pre_decision_store_dir=kx108_decision_dir,
                post_decision_store_dir=post_decision_store_dir,
                rollback_result_dir=rollback_result_dir, repo_root=root,
                sealed_rollback_evidence_id=sre_id,
                sealed_rollback_evidence_dir=sealed_rollback_evidence_dir,
                sealed_receipt_dir=sealed_receipt_dir, ctx_common=ctx_common)
        return _quarantine(f"APPLY_STATE_UNKNOWN:{wres.get('status')}",
                           measured_sha256=measured, write_exception=write_exc, **ctx_common)

    # §14 — mesure post-écriture ; ne jamais faire confiance au seul retour primitive
    if measured != child_source_sha:
        if measured == child_target_pre:
            return _rej("POST_WRITE_MEASUREMENT_STILL_PRE_STATE", **ctx_common)
        return _quarantine("POST_WRITE_MEASUREMENT_UNEXPECTED", measured_sha256=measured, **ctx_common)
    target_b = measured
    bytes_written = wres.get("bytes_written")

    # ── 7. SealedApplyReceipt — persisté + rechargé + vérifié ──
    try:
        sar_rec, r_sar = SEV.build_sealed_apply_receipt(
            batch_execution_id=batch_execution_id, child=child,
            execution_authority_hash=current_eah, approval_id=approval_id,
            kx108_pre_decision_record_id=kx108_pre_decision_record_id,
            kx108_pre_decision_record_hash=pre_hash,
            sealed_rollback_evidence_id=sre_id, sealed_rollback_evidence_hash=sre_hash,
            target_pre_sha256=child_target_pre, target_post_sha256=target_b,
            bytes_written=bytes_written,
        )
        sar_ok = sar_rec is not None
        if sar_ok:
            sar_store = SEV.store_sealed_apply_receipt(sar_rec, sealed_receipt_dir)
            sar_ok = sar_store.get("status") in (SEV.STATUS_STORED, SEV.STATUS_IDEMPOTENT)
            if sar_ok:
                sar_re = SEV.load_sealed_apply_receipt(sar_rec["sealed_apply_receipt_id"], sealed_receipt_dir)
                ok_sar_v, _ = SEV.verify_sealed_apply_receipt(sar_re)
                sar_ok = ok_sar_v
    except Exception as exc:  # aucune exception du scellage après mutation ne saute D2
        sar_ok = False
        r_sar = f"EXCEPTION:{type(exc).__name__}"
    if not sar_ok:
        # §22 — B existe mais le reçu scellé n'a pu être persisté/vérifié.
        return _rollback_after_mutation(
            RB, DISP, reason=f"SEALED_APPLY_RECEIPT_SEAL_FAILED:{r_sar}",
            trigger_code="POST_EVIDENCE_UNAVAILABLE",
            child_execution_id=child_execution_id,
            kx108_pre_decision_record_id=kx108_pre_decision_record_id,
            execution_dir=execution_dir, pre_decision_store_dir=kx108_decision_dir,
            post_decision_store_dir=post_decision_store_dir,
            rollback_result_dir=rollback_result_dir, repo_root=root,
            sealed_rollback_evidence_id=sre_id,
            sealed_rollback_evidence_dir=sealed_rollback_evidence_dir,
            sealed_receipt_dir=sealed_receipt_dir, ctx_common=ctx_common)
    sar_id = sar_rec["sealed_apply_receipt_id"]
    sar_hash = sar_rec["sealed_apply_receipt_hash"]

    # ── 8. TestContractResult — §23 : absence de preuve -> MUST_ROLLBACK ──
    contract = envelope.get("test_contract")
    tcr_id = None
    tcr_hash = None
    try:
        outcome = TC.run_and_persist_test_contract(
            contract, root,
            batch_execution_id=batch_execution_id,
            child_execution_id=child_execution_id,
            execution_authority_hash=current_eah,
            approval_id=approval_id,
            results_dir=test_contract_results_dir,
        )
        if outcome.get("verify_ok") and outcome.get("record"):
            tcr_id = outcome["result_id"]
            tcr_hash = outcome["record"]["result_record_hash"]
    except Exception:  # noqa: BLE001
        tcr_id = None
    if not tcr_id:
        return _rollback_after_mutation(
            RB, DISP, reason="TEST_CONTRACT_RESULT_UNAVAILABLE",
            trigger_code="TEST_INFRA_FAILURE",
            child_execution_id=child_execution_id,
            kx108_pre_decision_record_id=kx108_pre_decision_record_id,
            execution_dir=execution_dir, pre_decision_store_dir=kx108_decision_dir,
            post_decision_store_dir=post_decision_store_dir,
            rollback_result_dir=rollback_result_dir, repo_root=root,
            sealed_rollback_evidence_id=sre_id,
            sealed_rollback_evidence_dir=sealed_rollback_evidence_dir,
            sealed_apply_receipt_id=sar_id, sealed_receipt_dir=sealed_receipt_dir,
            ctx_common=ctx_common)

    # ── 9. Évidence POST liée cryptographiquement au scellé (§17) ──
    try:
        tr = ADP.translate_evidence_to_tooling_build_state(
            batch_execution_id, child_execution_id, approval_id, tcr_id,
            execution_dir=execution_dir, selector_dir=selector_dir, ledger_dir=ledger_dir,
            results_dir=test_contract_results_dir, evidence_dir=None, repo_root=root,
            pre_execution_context_dir=pre_execution_context_dir,
            sealed_apply_receipt_id=sar_id, sealed_rollback_evidence_id=sre_id,
            sealed_receipt_dir=sealed_receipt_dir,
            sealed_rollback_evidence_dir=sealed_rollback_evidence_dir,
        )
    except Exception as exc:
        tr = {"status": "EXCEPTION", "reason": f"{type(exc).__name__}"}
    if not isinstance(tr, dict):
        tr = {"status": "INVALID_RESULT", "reason": "NOT_A_DICT"}
    if (tr.get("status") != ADP.READY_FOR_KX108_SUBMISSION
            or not isinstance(tr.get("translation_report"), dict)
            or not tr["translation_report"].get("kx108_input_translation_hash")
            or not isinstance(tr.get("tooling_build_state_kwargs"), dict)):
        return _rollback_after_mutation(
            RB, DISP, reason=f"POST_EVIDENCE_TRANSLATION_FAILED:{tr.get('reason')}",
            trigger_code="POST_EVIDENCE_UNAVAILABLE",
            child_execution_id=child_execution_id,
            kx108_pre_decision_record_id=kx108_pre_decision_record_id,
            execution_dir=execution_dir, pre_decision_store_dir=kx108_decision_dir,
            post_decision_store_dir=post_decision_store_dir,
            rollback_result_dir=rollback_result_dir, repo_root=root,
            sealed_rollback_evidence_id=sre_id,
            sealed_rollback_evidence_dir=sealed_rollback_evidence_dir,
            sealed_apply_receipt_id=sar_id, sealed_receipt_dir=sealed_receipt_dir,
            ctx_common=ctx_common)
    translation_hash = tr["translation_report"]["kx108_input_translation_hash"]

    # ── 10. KX108_POST lié (D1 + lien d'évidence scellée) — kernel 1× ──
    try:
        from sigma.tooling import governed_bounded_apply as K1
        K1._k1_wal_record_state(k1_wal_evidence._k1_wal_v2_data, "FINALIZING")
        K1._k1_wal_flush_metadata_parents(K1._k1_wal_lifecycle_path())
    except Exception as exc:
        return _quarantine("C2_K1_POST_FENCE_FAILED:" + type(exc).__name__, **ctx_common)
    binding_context = {
        "batch_execution_id": batch_execution_id,
        "child_execution_id": child_execution_id,
        "execution_authority_hash": current_eah,
        "approval_id": approval_id,
        "test_contract_hash": envelope.get("test_contract_hash"),
        "test_result_id": tcr_id,
        "test_result_record_hash": tcr_hash,
        "kx108_input_translation_hash": translation_hash,
    }
    try:
        post_out = _DS.run_and_persist_kx108_post_execution_decision(
            tr["tooling_build_state_kwargs"], binding_context, kx108_pre_decision_record_id,
            execution_dir=execution_dir, pre_decision_store_dir=kx108_decision_dir,
            post_decision_store_dir=post_decision_store_dir,
            sealed_evidence_link={
                "sealed_apply_receipt_id": sar_id, "sealed_apply_receipt_hash": sar_hash,
                "sealed_rollback_evidence_id": sre_id, "sealed_rollback_evidence_hash": sre_hash,
            },
        )
    except Exception as exc:
        post_out = {"status": "EXCEPTION", "reason": f"{type(exc).__name__}",
                    "kx108_kernel_call_count": "UNKNOWN"}
    if not isinstance(post_out, dict):
        post_out = {"status": "INVALID_RESULT", "reason": "NOT_A_DICT"}
    if (post_out.get("status") != "STORED" or not post_out.get("verify_ok")
            or not isinstance(post_out.get("decision_record_id"), str)
            or not post_out["decision_record_id"]):
        return _rollback_after_mutation(
            RB, DISP, reason=f"KX108_POST_STORE_OR_VERIFY_FAILED:{post_out.get('reason') or post_out.get('verify_reason')}",
            trigger_code="KX108_POST_STORE_FAILURE",
            child_execution_id=child_execution_id,
            kx108_pre_decision_record_id=kx108_pre_decision_record_id,
            execution_dir=execution_dir, pre_decision_store_dir=kx108_decision_dir,
            post_decision_store_dir=post_decision_store_dir,
            rollback_result_dir=rollback_result_dir, repo_root=root,
            sealed_rollback_evidence_id=sre_id,
            sealed_rollback_evidence_dir=sealed_rollback_evidence_dir,
            sealed_apply_receipt_id=sar_id, sealed_receipt_dir=sealed_receipt_dir,
            ctx_common=ctx_common)
    post_id = post_out["decision_record_id"]

    # ── 11. Disposition D1 (recalculée, jamais fournie) ──
    try:
        disp = DISP.classify_post_execution_disposition(
            post_decision_record_id=post_id, post_decision_store_dir=post_decision_store_dir,
        )
    except Exception as exc:
        disp = {"status": "EXCEPTION", "reason": f"{type(exc).__name__}"}
    if not isinstance(disp, dict):
        disp = {"status": "INVALID_RESULT", "reason": "NOT_A_DICT"}
    common_out = {
        "execution_authority_hash": current_eah,
        "sealed_apply_receipt_id": sar_id, "sealed_apply_receipt_hash": sar_hash,
        "sealed_rollback_evidence_id": sre_id, "sealed_rollback_evidence_hash": sre_hash,
        "kx108_post_decision_record_id": post_id,
        "kx108_post_gate": post_out.get("x108_gate"),
        "kx108_input_translation_hash": translation_hash,
        "test_contract_result_id": tcr_id,
        "target_final_sha256": target_b,
        "authority": AUTHORITY, "decision_authority": DECISION_AUTHORITY,
    }
    if disp.get("status") == DISP.DISPOSITION_CLASSIFIED \
            and disp.get("disposition") == DISP.KEEP_ELIGIBLE_FOR_HUMAN_COMMIT_REVIEW \
            and post_out.get("x108_gate") == "ALLOW":
        try:
            post_record = _DS.load_kx108_decision_record(post_id, post_decision_store_dir)
            _finalize_c2_k1_positive(
                k1_wal_evidence, root, child["target_path"],
                wres.get("target_identity"), post_record=post_record,
                test_result_id=tcr_id, translation_hash=translation_hash)
        except Exception as exc:
            return _quarantine("C2_K1_POSITIVE_FINALITY_UNCONFIRMED:" +
                               type(exc).__name__, **ctx_common)
        return {"status": GOVERNED_REMEDIATION_KEPT_ELIGIBLE_FOR_HUMAN_COMMIT_REVIEW,
                "reason": "KX108_POST_GATE_ALLOW", "target_mutated": True,
                "commit_review_eligible": True, "rollback_required": False, **common_out}

    # Si la classification échoue ou contredit le gate, le POST ne peut pas
    # servir de déclencheur D2 (D2 refuse à juste titre un POST ALLOW).
    # Utiliser le signal canonique d'indisponibilité, jamais une autorisation.
    classified_rollback = (
        disp.get("status") == DISP.DISPOSITION_CLASSIFIED
        and disp.get("disposition") == "MUST_ROLLBACK"
        and post_out.get("x108_gate") in ("HOLD", "BLOCK")
    )
    trigger_kwargs = (
        {"post_decision_record_id": post_id} if classified_rollback
        else {"trigger_code": "POST_EVIDENCE_UNAVAILABLE"}
    )
    negative_result = _rollback_after_mutation(
        RB, DISP, reason=f"KX108_POST_DISPOSITION_{disp.get('disposition')}_GATE_{post_out.get('x108_gate')}",
        **trigger_kwargs,
        child_execution_id=child_execution_id,
        kx108_pre_decision_record_id=kx108_pre_decision_record_id,
        execution_dir=execution_dir, pre_decision_store_dir=kx108_decision_dir,
        post_decision_store_dir=post_decision_store_dir,
        rollback_result_dir=rollback_result_dir, repo_root=root,
        sealed_rollback_evidence_id=sre_id,
        sealed_rollback_evidence_dir=sealed_rollback_evidence_dir,
        sealed_apply_receipt_id=sar_id, sealed_receipt_dir=sealed_receipt_dir,
        ctx_common={**ctx_common, **common_out})
    if negative_result.get("rollback_required") or not classified_rollback:
        return negative_result
    try:
        post_record = _DS.load_kx108_decision_record(post_id, post_decision_store_dir)
        rollback_record = RB.load_rollback_result(
            negative_result.get("rollback_result_id"), rollback_result_dir)
        _finalize_c2_k1_negative(
            k1_wal_evidence, root, child["target_path"],
            wres.get("target_identity"), post_record=post_record,
            rollback_record=rollback_record)
    except Exception as exc:
        return _quarantine("C2_K1_NEGATIVE_FINALITY_UNCONFIRMED:" +
                           type(exc).__name__, **ctx_common)
    return negative_result


def _rollback_after_mutation(RB, DISP, *, reason, child_execution_id,
                             kx108_pre_decision_record_id, execution_dir,
                             pre_decision_store_dir, post_decision_store_dir,
                             rollback_result_dir, repo_root,
                             sealed_rollback_evidence_id, sealed_rollback_evidence_dir,
                             sealed_receipt_dir, ctx_common,
                             trigger_code=None, post_decision_record_id=None,
                             sealed_apply_receipt_id=None) -> dict:
    """Invoque D2 (jamais KX108) et projette le résultat vers une issue
    publique C2. B attendu par D2 = autorité EAH-liée child.source_content_sha256."""
    kw = dict(
        child_execution_id=child_execution_id,
        kx108_pre_decision_record_id=kx108_pre_decision_record_id,
        execution_dir=execution_dir, pre_decision_store_dir=pre_decision_store_dir,
        post_decision_store_dir=post_decision_store_dir,
        rollback_result_dir=rollback_result_dir, repo_root=repo_root,
        sealed_rollback_evidence_id=sealed_rollback_evidence_id,
        sealed_rollback_evidence_dir=sealed_rollback_evidence_dir,
        sealed_apply_receipt_id=sealed_apply_receipt_id,
        sealed_receipt_dir=sealed_receipt_dir,
    )
    if post_decision_record_id is not None:
        kw["kx108_post_decision_record_id"] = post_decision_record_id
    else:
        kw["rollback_trigger_code"] = trigger_code
    try:
        rb = RB.run_governed_rollback(**kw)
        if not isinstance(rb, dict):
            raise TypeError("ROLLBACK_INVALID_RESULT")
    except Exception as exc:
        # Une restauration interrompue ne peut jamais être présentée comme
        # un succès. L'état disque est inconnu ; intervention manuelle.
        return {
            "status": GOVERNED_REMEDIATION_ROLLBACK_FAILED_QUARANTINE,
            "reason": f"{reason}:ROLLBACK_EXCEPTION:{type(exc).__name__}",
            "target_mutated": True,
            "target_state_live_verified": False,
            "rollback_status": "ROLLBACK_UNAVAILABLE",
            "rollback_result_id": None,
            "quarantine_required": True,
            "kx108_invocations_during_rollback": 0,
            "commit_review_eligible": False,
            "rollback_required": True,
            "authority": AUTHORITY, "decision_authority": DECISION_AUTHORITY,
            **{k: v for k, v in ctx_common.items() if k not in ("status", "reason")},
        }
    st = rb.get("status")
    ok = st in (RB.ROLLBACK_SUCCEEDED, RB.ALREADY_ROLLED_BACK,
                RB.ROLLBACK_SUCCEEDED_RESULT_UNPERSISTED)
    public = (GOVERNED_REMEDIATION_REJECTED_ROLLED_BACK if ok
              else GOVERNED_REMEDIATION_ROLLBACK_FAILED_QUARANTINE)
    return {
        "status": public,
        "reason": reason,
        "target_mutated": True,
        "authority": AUTHORITY,
        "decision_authority": DECISION_AUTHORITY,
        "target_state_live_verified": bool(ok),
        "rollback_status": st,
        "rollback_result_id": rb.get("rollback_result_id"),
        "rollback_expected_b_authority": rb.get("rollback_expected_b_authority"),
        "expected_post_sha256": rb.get("expected_post_sha256"),
        # Un statut de restauration non reconnu reste en quarantaine, même si
        # un composant défaillant renvoie quarantine_required=False.
        "quarantine_required": (not ok) or bool(rb.get("quarantine_required")),
        "kx108_invocations_during_rollback": rb.get("kx108_invocations_during_rollback", 0),
        "commit_review_eligible": False,
        "rollback_required": not ok,
        **{k: v for k, v in ctx_common.items() if k not in ("status", "reason")},
    }
