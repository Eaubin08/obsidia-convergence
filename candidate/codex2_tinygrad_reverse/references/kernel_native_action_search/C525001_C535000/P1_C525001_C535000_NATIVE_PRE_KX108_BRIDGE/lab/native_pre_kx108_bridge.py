"""Lab-only PRE evidence and native KX108 decision bridge.

Uses the existing C525 Obsidure/BUILD/Sigma chain and native KX108 PRE
verifier/decision-store entrypoint. It never writes candidate targets or calls
any writer. Native decision persistence, if ever reached with authentic
proofs, is redirected to a lab-local decision store.
"""
from __future__ import annotations
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any
import hashlib
import json
import sys

LAB = Path(__file__).resolve().parent
RUNTIME = LAB / "runtime"
if str(RUNTIME) not in sys.path: sys.path.insert(0, str(RUNTIME))
if str(RUNTIME / "scripts") not in sys.path: sys.path.insert(0, str(RUNTIME / "scripts"))

@dataclass(frozen=True)
class NativePRERequest:
    request_id: str
    proposal_sha256: str
    candidate_patch_sha256: str
    candidate_source_sha256: str
    target_path: str
    batch_execution_id: str | None = None
    child_execution_id: str | None = None
    approval_id: str | None = None
    execution_authority_hash: str | None = None
    pre_execution_context_id: str | None = None
    pre_execution_context_record_hash: str | None = None
    test_contract_hash: str | None = None
    kx108_input_translation_hash: str | None = None

@dataclass(frozen=True)
class NativePREEvidenceBundle:
    status: str
    producer: str
    producer_version: str
    evidence_refs: tuple[str, ...] = ()
    verified_state_sha256: str | None = None
    reason: str | None = None
    native_verifier_status: str | None = None

@dataclass(frozen=True)
class NativePREVerificationResult:
    status: str
    verified: bool
    reason: str | None
    evidence_bundle: NativePREEvidenceBundle
    native_kx_entrypoint_called: bool = False
    native_kernel_call_count: int = 0

@dataclass(frozen=True)
class SigmaQualificationRequest:
    request_id: str
    candidate_patch_sha256: str
    sigma_status: str
    advisory: dict[str, Any] = field(default_factory=dict)
    vote_agent_ids: tuple[str, ...] = ()

@dataclass(frozen=True)
class KX108DecisionRequest:
    request_id: str
    proposal_sha256: str
    candidate_patch_sha256: str
    candidate_source_sha256: str
    target_path: str
    pre_binding_context: dict[str, str | None]
    evidence_roots: dict[str, str]

@dataclass(frozen=True)
class KX108DecisionReceipt:
    status: str
    request_id: str
    decision_record_id: str | None = None
    decision_phase: str | None = None
    x108_gate: str | None = None
    reason_code: str | None = None
    native_entrypoint_called: bool = False
    native_kernel_call_count: int = 0
    record_authenticity_verified: bool = False
    target_effect_performed: bool = False
    writer_called: bool = False
    safe_record: dict[str, Any] = field(default_factory=dict)


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _required_pre_context(req: NativePRERequest) -> dict[str, str | None]:
    return {
        "batch_execution_id": req.batch_execution_id,
        "child_execution_id": req.child_execution_id,
        "execution_authority_hash": req.execution_authority_hash,
        "approval_id": req.approval_id,
        "pre_execution_context_id": req.pre_execution_context_id,
        "pre_execution_context_record_hash": req.pre_execution_context_record_hash,
        "test_contract_hash": req.test_contract_hash,
        "kx108_input_translation_hash": req.kx108_input_translation_hash,
    }


def verify_native_pre(req: NativePRERequest, *, execution_dir: Path, pre_context_dir: Path,
                      repo_root: Path = RUNTIME) -> tuple[NativePREVerificationResult, dict | None]:
    """Read and verify native evidence; no caller-provided proof is trusted."""
    if any(len(value) != 64 or any(c not in "0123456789abcdef" for c in value.lower())
           for value in (req.proposal_sha256, req.candidate_patch_sha256, req.candidate_source_sha256)):
        bundle = NativePREEvidenceBundle("INCOMPLETE", "obsidia_kx108_pre_execution_evidence_adapter_v0",
            "native", reason="PROPOSAL_OR_PATCH_HASH_MALFORMED")
        return NativePREVerificationResult("HOLD_PRE_EVIDENCE_INCOMPLETE", False, bundle.reason, bundle), None
    if not req.target_path or req.target_path.startswith(("/", "\\")) or ".." in Path(req.target_path).parts:
        bundle = NativePREEvidenceBundle("INCOMPLETE", "obsidia_kx108_pre_execution_evidence_adapter_v0",
            "native", reason="TARGET_NOT_DECLARED_OR_UNSAFE")
        return NativePREVerificationResult("HOLD_PRE_EVIDENCE_INCOMPLETE", False, bundle.reason, bundle), None
    ctx = _required_pre_context(req)
    if any(not value for value in ctx.values()):
        bundle = NativePREEvidenceBundle("INCOMPLETE", "obsidia_kx108_pre_execution_evidence_adapter_v0",
            "native", reason="PRE_BINDING_FIELDS_MISSING")
        return NativePREVerificationResult("HOLD_PRE_EVIDENCE_INCOMPLETE", False, bundle.reason, bundle), None
    try:
        from scripts.obsidia_kx108_pre_execution_evidence_adapter_v0 import translate_pre_execution_evidence_to_tooling_build_state
        verified = translate_pre_execution_evidence_to_tooling_build_state(
            batch_execution_id=req.batch_execution_id, child_execution_id=req.child_execution_id,
            approval_id=req.approval_id, execution_dir=execution_dir,
            pre_execution_context_dir=pre_context_dir, repo_root=repo_root)
    except Exception as exc:
        bundle = NativePREEvidenceBundle("UNAVAILABLE", "obsidia_kx108_pre_execution_evidence_adapter_v0",
            "native", reason="NATIVE_PRE_VERIFIER_ERROR:" + type(exc).__name__)
        return NativePREVerificationResult("HOLD_PRE_EVIDENCE_INCOMPLETE", False, bundle.reason, bundle), None
    state = verified.get("pre_tooling_build_state_kwargs") if isinstance(verified, dict) else None
    ready = isinstance(verified, dict) and verified.get("status") == "READY_FOR_KX108_PRE_SUBMISSION"
    if not ready or not isinstance(state, dict):
        reason = str(verified.get("reason", "PRE_VERIFICATION_NOT_READY")) if isinstance(verified, dict) else "PRE_VERIFICATION_MALFORMED"
        bundle = NativePREEvidenceBundle("INCOMPLETE", "obsidia_kx108_pre_execution_evidence_adapter_v0",
            "native", reason=reason, native_verifier_status=verified.get("status") if isinstance(verified, dict) else None)
        return NativePREVerificationResult("HOLD_PRE_EVIDENCE_INCOMPLETE", False, reason, bundle), None
    # Bind target and exact candidate source bytes to the reloaded native envelope.
    # The proposal JSON and unified-diff hashes are retained for traceability; only
    # values actually present in the authenticated native envelope can authorize.
    try:
        import obsidia_batch_execution as _execution
        envelope = _execution._load_execution(req.batch_execution_id, execution_dir)
    except Exception as exc:
        bundle = NativePREEvidenceBundle("INCOMPLETE", "obsidia_kx108_pre_execution_evidence_adapter_v0",
            "native", reason="NATIVE_ENVELOPE_RELOAD_FAILED:" + type(exc).__name__)
        return NativePREVerificationResult("HOLD_PRE_EVIDENCE_INCOMPLETE", False, bundle.reason, bundle), None
    child = next((item for item in (envelope.get("children") or [])
                  if item.get("child_execution_id") == req.child_execution_id), None) if isinstance(envelope, dict) else None
    if child is None or child.get("target_path") != req.target_path:
        bundle = NativePREEvidenceBundle("INCOMPLETE", "obsidia_kx108_pre_execution_evidence_adapter_v0",
            "native", reason="NATIVE_ENVELOPE_TARGET_BINDING_MISMATCH", native_verifier_status=verified.get("status"))
        return NativePREVerificationResult("HOLD_PRE_EVIDENCE_INCOMPLETE", False, bundle.reason, bundle), None
    if child.get("source_content_sha256") != req.candidate_source_sha256:
        bundle = NativePREEvidenceBundle("INCOMPLETE", "obsidia_kx108_pre_execution_evidence_adapter_v0",
            "native", reason="NATIVE_ENVELOPE_CANDIDATE_SOURCE_HASH_MISMATCH", native_verifier_status=verified.get("status"))
        return NativePREVerificationResult("HOLD_PRE_EVIDENCE_INCOMPLETE", False, bundle.reason, bundle), None
    if envelope.get("execution_authority_hash") != req.execution_authority_hash:
        bundle = NativePREEvidenceBundle("INCOMPLETE", "obsidia_kx108_pre_execution_evidence_adapter_v0",
            "native", reason="NATIVE_ENVELOPE_EAH_MISMATCH", native_verifier_status=verified.get("status"))
        return NativePREVerificationResult("HOLD_PRE_EVIDENCE_INCOMPLETE", False, bundle.reason, bundle), None
    # Bind candidate identity to the PRE approval scope. Approval and execution context remain native artifacts.
    if req.target_path not in (state.get("approved_scope") or []):
        bundle = NativePREEvidenceBundle("INCOMPLETE", "obsidia_kx108_pre_execution_evidence_adapter_v0",
            "native", reason="TARGET_NOT_BOUND_BY_PRE_APPROVAL", native_verifier_status=verified.get("status"))
        return NativePREVerificationResult("HOLD_PRE_EVIDENCE_INCOMPLETE", False, bundle.reason, bundle), None
    state_bytes = json.dumps(state, sort_keys=True, separators=(",", ":")).encode()
    bundle = NativePREEvidenceBundle("VERIFIED", "obsidia_kx108_pre_execution_evidence_adapter_v0",
        "native", evidence_refs=(req.batch_execution_id, req.child_execution_id,
        req.pre_execution_context_id, req.approval_id), verified_state_sha256=hashlib.sha256(state_bytes).hexdigest(),
        native_verifier_status=verified.get("status"))
    return NativePREVerificationResult("READY_FOR_KX108_PRE_SUBMISSION", True, None, bundle), verified


def invoke_native_kx108(req: NativePRERequest, verified: dict | None, *, execution_dir: Path,
                         pre_context_dir: Path, decision_store_dir: Path, repo_root: Path = RUNTIME,
                         sigma: SigmaQualificationRequest | None = None) -> KX108DecisionReceipt:
    """Call the native decision-store entrypoint only after PRE verifies.

    The native entrypoint re-verifies proof and invokes the native KX108 kernel.
    It receives no requested gate, and this adapter never calls a writer.
    """
    if verified is None or verified.get("status") != "READY_FOR_KX108_PRE_SUBMISSION":
        # Exercise the actual native entrypoint with an empty binding. Its own
        # fail-closed precondition must reject before evidence lookup/kernel call.
        # Empty inputs are not represented as evidence and cannot reach KX108.
        try:
            from scripts.obsidia_kx108_decision_store import run_and_persist_kx108_pre_execution_decision
            native = run_and_persist_kx108_pre_execution_decision(
                {}, {}, store_dir=decision_store_dir,
                execution_dir=execution_dir, pre_execution_context_dir=pre_context_dir,
                repo_root=repo_root)
            reason = str(native.get("reason", native.get("status", "NATIVE_PRE_REJECTED")))
            calls = int(native.get("kx108_kernel_call_count", 0) or 0)
            return KX108DecisionReceipt("HOLD_PRE_EVIDENCE_INCOMPLETE", req.request_id,
                reason_code=reason, native_entrypoint_called=True,
                native_kernel_call_count=calls)
        except Exception as exc:
            return KX108DecisionReceipt("HOLD_KX108_NATIVE_UNAVAILABLE", req.request_id,
                reason_code="NATIVE_KX108_ENTRYPOINT_EXCEPTION:" + type(exc).__name__,
                native_entrypoint_called=False)
    # Avoid accepting a caller state: pass only the state and binding produced by native verifier.
    kwargs = verified.get("pre_tooling_build_state_kwargs")
    binding = verified.get("pre_binding_context")
    if not isinstance(kwargs, dict) or not isinstance(binding, dict):
        return KX108DecisionReceipt("HOLD_PRE_EVIDENCE_INCOMPLETE", req.request_id,
            reason_code="NATIVE_PRE_OUTPUT_MALFORMED", native_entrypoint_called=False)
    try:
        from scripts.obsidia_kx108_decision_store import run_and_persist_kx108_pre_execution_decision, verify_kx108_decision_record_authenticity
        result = run_and_persist_kx108_pre_execution_decision(
            kwargs, binding, store_dir=decision_store_dir,
            execution_dir=execution_dir, pre_execution_context_dir=pre_context_dir, repo_root=repo_root)
    except Exception as exc:
        return KX108DecisionReceipt("HOLD_KX108_NATIVE_UNAVAILABLE", req.request_id,
            reason_code="NATIVE_KX108_EXCEPTION:" + type(exc).__name__, native_entrypoint_called=True)
    record = result.get("record") if isinstance(result, dict) else None
    if isinstance(record, dict):
        authentic, _why = verify_kx108_decision_record_authenticity(record)
        safe = {k: record.get(k) for k in ("decision_record_id", "decision_phase", "x108_gate", "reason_code", "decision_authority", "decision_record_hash")}
        return KX108DecisionReceipt("NATIVE_DECISION_RECEIPT", req.request_id,
            decision_record_id=record.get("decision_record_id"), decision_phase=record.get("decision_phase"),
            x108_gate=record.get("x108_gate"), reason_code=record.get("reason_code"),
            native_entrypoint_called=True, native_kernel_call_count=1,
            record_authenticity_verified=bool(authentic), safe_record=safe)
    reason = result.get("reason", result.get("status", "NATIVE_KX108_REJECTED")) if isinstance(result, dict) else "NATIVE_KX108_MALFORMED_RESULT"
    kernel_calls = int(result.get("kx108_kernel_call_count", 0) or 0) if isinstance(result, dict) else 0
    return KX108DecisionReceipt("HOLD_PRE_EVIDENCE_INCOMPLETE", req.request_id,
        reason_code=str(reason), native_entrypoint_called=True, native_kernel_call_count=kernel_calls)


def run_bridge(objective: str, *, runtime: Path = RUNTIME) -> dict:
    """Execute native Obsidure/BUILD/four Sigma chain, then native PRE/KX bridge."""
    from obsidure_native_p1_adapter import run_native_chain
    chain = run_native_chain(objective)
    if chain.get("status") != "PROPOSAL_READY_GOVERNANCE_HOLD":
        return {"status":"HOLD_UPSTREAM_CHAIN", "chain":chain, "native_kx_entrypoint_called":False,
                "writer_called":False, "target_applied":False}
    proposal_path=Path(chain["proposal_path"])
    patch_path=Path(chain["candidate_patch_path"])
    candidate_files=chain.get("candidate_files") or []
    patch_hash=chain.get("candidate_patch_sha256")
    proposal_hash=_sha256_file(proposal_path)
    req=NativePRERequest(request_id=chain["request_id"], proposal_sha256=proposal_hash,
        candidate_patch_sha256=patch_hash, candidate_source_sha256=chain.get("proposal_source_sha256") or "",
        target_path=candidate_files[0] if candidate_files else "")
    exec_dir=LAB/"native_evidence"/"execution"; pre_dir=LAB/"native_evidence"/"pre_context"
    decision_dir=LAB/"native_evidence"/"decision_records"
    exec_dir.mkdir(parents=True,exist_ok=True); pre_dir.mkdir(parents=True,exist_ok=True); decision_dir.mkdir(parents=True,exist_ok=True)
    verification, verified=verify_native_pre(req,execution_dir=exec_dir,pre_context_dir=pre_dir,repo_root=runtime)
    sigma_raw=chain.get("sigma") or {}
    votes=sigma_raw.get("votes") or []
    sigma=SigmaQualificationRequest(req.request_id,patch_hash or "",sigma_raw.get("status","UNKNOWN"),
        sigma_raw.get("advisory") or {},tuple(v.get("agent_id","") for v in votes))
    receipt=invoke_native_kx108(req,verified,execution_dir=exec_dir,pre_context_dir=pre_dir,
        decision_store_dir=decision_dir,repo_root=runtime,sigma=sigma)
    return {"status": "DECISION_RECEIPT_READY" if receipt.native_kernel_call_count else verification.status,
        "request":asdict(req),"pre_verification":asdict(verification),"sigma_qualification":asdict(sigma),
        "kx108_receipt":asdict(receipt),"chain":chain,
        "native_decision_store_entrypoint_available":True,
        "native_decision_store_entrypoint_called":receipt.native_entrypoint_called,
        "native_kx108_kernel_call_count":receipt.native_kernel_call_count,
        "native_kx108_kernel_invoked":receipt.native_kernel_call_count>0,
        "writer_called":receipt.writer_called,"target_applied":receipt.target_effect_performed,
        "canonical_mutation":False,"release":"HOLD"}


def verify_receipt(receipt: dict) -> bool:
    """Check receipt's explicit no-side-effect contract."""
    return (receipt.get("writer_called") is False and receipt.get("target_effect_performed") is False
            and receipt.get("native_kernel_call_count", 0) in (0,1))
