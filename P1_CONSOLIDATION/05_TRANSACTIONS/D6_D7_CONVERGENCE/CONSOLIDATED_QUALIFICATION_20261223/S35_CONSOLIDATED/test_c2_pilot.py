from c2_world import cworld, signed_candidate, make_world

def test_native_c2_preflight(cworld):
    w=cworld; r=w['m'].GA.validate_governed_apply_preflight(w['env']['batch_execution_id'],w['child']['child_execution_id'],w['approval_id'],w['pre_id'],execution_dir=w['ex'],pre_execution_context_dir=w['cx'],kx108_decision_dir=w['dc'],repo_root=w['repo'])
    assert r['status']==w['m'].GA.STATUS_PASS,r
    assert w['target_abs'].read_bytes()==w['old'] and w['store'].count()==9

from c2_post import run_c2,NATIVE_DS,SEV

def test_c2_physical_transaction(cworld,monkeypatch):
    w=cworld;r=run_c2(w,monkeypatch);assert r['status']==w['m'].GA.GOVERNED_REMEDIATION_KEPT_ELIGIBLE_FOR_HUMAN_COMMIT_REVIEW,r
    assert w['target_abs'].read_bytes()==w['new'] and w['store'].count()==18
    post=NATIVE_DS.load_kx108_decision_record(r['kx108_post_decision_record_id'],w['post'])
    assert NATIVE_DS.verify_kx108_decision_record_authenticity(post)==(True,None)
    assert post['x108_gate']=='ALLOW' and post['canonical_envelope']['raw_engine']['production_authority'] is False
    assert post['sealed_apply_receipt_id']==r['sealed_apply_receipt_id'] and post['sealed_rollback_evidence_hash']==r['sealed_rollback_evidence_hash']
    print('C2_NATIVE_PHYSICAL_PRE_POST_LAB_ONLY=True')

def test_c2_failed_contract_rollback(tmp_path,signed_candidate,monkeypatch):
    w=make_world(tmp_path,signed_candidate,monkeypatch,failing_contract=True);r=run_c2(w,monkeypatch)
    assert r['status']==w['m'].GA.GOVERNED_REMEDIATION_REJECTED_ROLLED_BACK,r
    assert w['target_abs'].read_bytes()==w['old'] and r['kx108_post_gate'] in ('HOLD','BLOCK')

import pytest,json,hashlib,os
from pathlib import Path
import obsidia_governed_rollback_v0 as RB
from obsidia_tooling_build_phase_contract_candidate_v2 import validate_post_contract_definition

@pytest.mark.parametrize('case',['source_drift','target_drift','pre_tamper','approval_tamper'])
def test_c2_refusal_before_mutation(cworld,monkeypatch,case):
    w=cworld
    if case=='source_drift':w['mk']['sandbox'].write_bytes(b'drift')
    elif case=='target_drift':w['target_abs'].write_bytes(b'foreign')
    elif case=='pre_tamper':
        p=w['dc']/(w['pre_id']+'.json');r=json.loads(p.read_bytes());r['x108_gate']='HOLD';p.write_text(json.dumps(r),encoding='utf-8')
    elif case=='approval_tamper':
        p=w['ex']/'approvals'/w['approval_id']/'approval.json';r=json.loads(p.read_bytes());r['execution_authority_hash']='0'*64;p.write_text(json.dumps(r),encoding='utf-8')
    before=w['target_abs'].read_bytes();r=run_c2(w,monkeypatch)
    assert r['status']==w['m'].GA.GOVERNED_REMEDIATION_APPLY_REJECTED_NO_MUTATION,r
    assert w['target_abs'].read_bytes()==before and w['store'].count()==9

def test_c2_repeat_refuses_changed_preimage(cworld,monkeypatch):
    w=cworld;r=run_c2(w,monkeypatch);assert r['kx108_post_gate']=='ALLOW'
    again=run_c2(w,monkeypatch);assert again['status']==w['m'].GA.GOVERNED_REMEDIATION_APPLY_REJECTED_NO_MUTATION,again
    assert w['target_abs'].read_bytes()==w['new'] and w['store'].count()==18

def test_c2_bare_failure_signal_cannot_restore_after_allow(cworld,monkeypatch):
    w=cworld;r=run_c2(w,monkeypatch);assert r['kx108_post_gate']=='ALLOW'
    rb=RB.run_governed_rollback(w['child']['child_execution_id'],w['pre_id'],rollback_trigger_code='TEST_INFRA_FAILURE',execution_dir=w['ex'],pre_decision_store_dir=w['dc'],post_decision_store_dir=w['post'],rollback_result_dir=w['rbk'],repo_root=w['repo'],sealed_rollback_evidence_id=r['sealed_rollback_evidence_id'],sealed_apply_receipt_id=r['sealed_apply_receipt_id'],sealed_receipt_dir=w['sar'],sealed_rollback_evidence_dir=w['sre'])
    assert rb['reason']=='AUTHENTIC_KX108_POST_REQUIRED_FOR_ROLLBACK',rb
    assert w['target_abs'].read_bytes()==w['new']

def test_c2_receipt_seal_failure_holds_without_fabricated_post(cworld,monkeypatch):
    w=cworld;monkeypatch.setattr(SEV,'store_sealed_apply_receipt',lambda *a,**k:{'status':SEV.STATUS_TEMP_WRITE_FAILED})
    r=run_c2(w,monkeypatch)
    assert r['status']==w['m'].GA.GOVERNED_REMEDIATION_ROLLBACK_FAILED_QUARANTINE,r
    assert w['target_abs'].read_bytes()==w['new'] and w['store'].count()==9
    assert r['rollback_status']==RB.ROLLBACK_REFUSED_POST_DECISION_INVALID

@pytest.mark.parametrize('fault',['before_replace','after_replace','foreign_bytes'])
def test_c2_injection_actual_physical_seam(cworld,monkeypatch,fault):
    from sigma.tooling import governed_bounded_apply as K1
    w=cworld;real=K1._k1_physical_write_bytes;seen=[];target=w['target_abs']
    def inject(path,content,attestation,root):
        if Path(path)==target:
            seen.append(fault)
            if fault=='after_replace':real(path,content,attestation,root)
            elif fault=='foreign_bytes':target.write_bytes(b'foreign')
            raise OSError('detached physical failure injection')
        return real(path,content,attestation,root)
    monkeypatch.setattr(K1,'_k1_physical_write_bytes',inject)
    r=run_c2(w,monkeypatch);ga=w['m'].GA
    assert seen==[fault],r
    expected={'before_replace':(ga.GOVERNED_REMEDIATION_APPLY_REJECTED_NO_MUTATION,w['old']),'after_replace':(ga.GOVERNED_REMEDIATION_ROLLBACK_FAILED_QUARANTINE,w['new']),'foreign_bytes':(ga.GOVERNED_REMEDIATION_APPLY_STATE_UNKNOWN_QUARANTINE,b'foreign')}[fault]
    assert (r['status'],target.read_bytes())==expected,r
    assert w['store'].count()==9

def test_batchless_contract_bound_to_null_only(cworld):
    w=cworld;kw=dict(target_path=w['child']['target_path'],candidate_entry_id=w['child']['candidate_entry_id'],batch_id=None)
    assert validate_post_contract_definition(w['contract'],w['env']['test_contract_hash'],**kw) is None
    assert validate_post_contract_definition(w['contract'],w['env']['test_contract_hash'],**{**kw,'batch_id':'other'})=='CONTRACT_EXECUTION_BINDING_MISMATCH'
    assert validate_post_contract_definition(w['contract'],w['env']['test_contract_hash'],**{**kw,'batch_id':''})=='CONTRACT_ID_INVALID'

def test_c2_seal_tamper_after_translation_quarantines(cworld,monkeypatch):
    import obsidia_kx108_evidence_adapter as adapter
    w=cworld;real=adapter.translate_evidence_to_tooling_build_state;seen=[]
    def mutate(*a,**kw):
        r=real(*a,**kw)
        if r['status']==adapter.READY_FOR_KX108_SUBMISSION and not seen:
            seen.append(True)
            paths=list(w['sar'].glob('*.json'));assert len(paths)==1
            rec=json.loads(paths[0].read_bytes());rec['kx108_pre_decision_record_hash']='0'*64
            paths[0].write_text(json.dumps(rec),encoding='utf-8')
        return r
    monkeypatch.setattr(adapter,'translate_evidence_to_tooling_build_state',mutate)
    r=run_c2(w,monkeypatch)
    assert seen and r['status']==w['m'].GA.GOVERNED_REMEDIATION_ROLLBACK_FAILED_QUARANTINE,r   # RUNTIME CONSOLIDÉ : libellé de quarantaine natif différent de S32 (S32 : APPLY_STATE_UNKNOWN_QUARANTINE) ; même garantie : quarantaine, aucune restauration prétendue
    # Tampered sealed evidence leaves application state unknown; quarantine is not rollback proof.
    assert w['target_abs'].read_bytes()==w['new'] and w['store'].count()==9

def test_git_head_and_index_unchanged(cworld,monkeypatch):
    import subprocess
    w=cworld
    def git(*args):return subprocess.check_output(['git',*args],cwd=w['repo'])
    before=git('rev-parse','HEAD');index=git('diff','--cached','--name-only')
    r=run_c2(w,monkeypatch);assert r['kx108_post_gate']=='ALLOW'
    assert git('rev-parse','HEAD')==before and git('diff','--cached','--name-only')==index==b''
    assert git('diff','--name-only').decode().strip()==w['child']['target_path']

