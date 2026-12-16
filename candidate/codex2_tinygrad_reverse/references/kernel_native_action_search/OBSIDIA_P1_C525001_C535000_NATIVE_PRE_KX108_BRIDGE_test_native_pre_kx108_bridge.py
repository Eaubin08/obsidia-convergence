from pathlib import Path
import sys
import uuid
import pytest
LAB=Path(__file__).resolve().parents[1]
if str(LAB) not in sys.path: sys.path.insert(0,str(LAB))
from native_pre_kx108_bridge import NativePRERequest, verify_native_pre, invoke_native_kx108, NativePREVerificationResult, NativePREEvidenceBundle

@pytest.fixture
def lab_dirs(tmp_path):
    execution=tmp_path/"execution"; context=tmp_path/"pre_context"; decisions=tmp_path/"decision_records"
    execution.mkdir(); context.mkdir(); decisions.mkdir()
    return execution,context,decisions

def request(**kw):
    base=dict(request_id=str(uuid.uuid4()),proposal_sha256="a"*64,candidate_patch_sha256="b"*64,candidate_source_sha256="c"*64,target_path="periphery/p1_candidates/candidate.py")
    base.update(kw); return NativePRERequest(**base)

def test_no_native_pre_artifacts_rejected_by_real_verifier(lab_dirs):
    execution,context,_=lab_dirs
    req=request(batch_execution_id="ABSENT_TEST_SELECTOR",child_execution_id="ABSENT_CHILD",approval_id="ABSENT_APPROVAL",
        execution_authority_hash="test-only-eah",pre_execution_context_id="ABSENT_CONTEXT",
        pre_execution_context_record_hash="test-only-context-hash",test_contract_hash="test-only-contract-hash",
        kx108_input_translation_hash="test-only-translation-hash")
    result,verified=verify_native_pre(req,execution_dir=execution,pre_context_dir=context,repo_root=LAB/"runtime")
    assert result.status=="HOLD_PRE_EVIDENCE_INCOMPLETE"
    assert result.verified is False and verified is None
    assert result.evidence_bundle.reason=="ENVELOPE_NOT_FOUND"

def test_missing_pre_fields_hold_before_native_entry(lab_dirs):
    execution,context,decisions=lab_dirs
    req=request()
    result,verified=verify_native_pre(req,execution_dir=execution,pre_context_dir=context,repo_root=LAB/"runtime")
    assert result.status=="HOLD_PRE_EVIDENCE_INCOMPLETE"
    assert result.evidence_bundle.reason=="PRE_BINDING_FIELDS_MISSING"
    receipt=invoke_native_kx108(req,verified,execution_dir=execution,pre_context_dir=context,decision_store_dir=decisions)
    assert receipt.status=="HOLD_PRE_EVIDENCE_INCOMPLETE"
    assert receipt.native_entrypoint_called is True
    assert receipt.reason_code=="PRE_BINDING_CONTEXT_FIELD_MISSING:batch_execution_id"
    assert receipt.native_kernel_call_count==0
    assert receipt.writer_called is False and receipt.target_effect_performed is False

def test_malformed_candidate_hash_holds(lab_dirs):
    execution,context,_=lab_dirs
    result,_=verify_native_pre(request(candidate_patch_sha256="bad"),execution_dir=execution,pre_context_dir=context)
    assert result.reason=="PROPOSAL_OR_PATCH_HASH_MALFORMED"
    result,_=verify_native_pre(request(candidate_source_sha256="bad"),execution_dir=execution,pre_context_dir=context)
    assert result.reason=="PROPOSAL_OR_PATCH_HASH_MALFORMED"
    assert not result.verified

def test_undeclared_or_unsafe_target_holds(lab_dirs):
    execution,context,_=lab_dirs
    for target in ("", "../outside.py", "/absolute.py"):
        result,_=verify_native_pre(request(target_path=target),execution_dir=execution,pre_context_dir=context)
        assert result.status=="HOLD_PRE_EVIDENCE_INCOMPLETE"
        assert result.reason=="TARGET_NOT_DECLARED_OR_UNSAFE"

def test_receipt_never_claims_writer_effects():
    # Native decision receipts are decision-only by schema; there is no writer reference/API.
    from dataclasses import asdict
    from native_pre_kx108_bridge import KX108DecisionReceipt, verify_receipt
    assert verify_receipt(asdict(KX108DecisionReceipt("HOLD_PRE_EVIDENCE_INCOMPLETE","test")))


def test_native_ticket_nonce_replay_refused_in_temporary_store(tmp_path):
    runtime=LAB/"runtime"
    if str(runtime) not in sys.path: sys.path.insert(0,str(runtime))
    from periphery.world_calls.ticket_store import reserve_ticket_nonce
    store=tmp_path/"consumed_nonces.jsonl"
    # Test-only nonce strings exercise the native local anti-replay primitive;
    # no ticket, signature, PRE proof, or authorization is created.
    assert reserve_ticket_nonce("TEST_ONLY_NONCE_C535", "TEST_ONLY_ID", str(store)) is True
    assert reserve_ticket_nonce("TEST_ONLY_NONCE_C535", "TEST_ONLY_ID", str(store)) is False
