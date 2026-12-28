import json,os
from pathlib import Path
import pytest
from c2_world import make_world,signed_candidate
from c2_post import run_c2,NATIVE_DS
from c2_recovery_candidate import Recovery,K
import c2_apply_candidate as GA
import c2_negative_terminal as N
from test_c2_recovery import prepare

@pytest.fixture
def negative_world(tmp_path,signed_candidate,monkeypatch):
    w=make_world(tmp_path,signed_candidate,monkeypatch,failing_contract=True)
    out=run_c2(w,monkeypatch)
    assert out['status']==w['m'].GA.GOVERNED_REMEDIATION_REJECTED_ROLLED_BACK,out
    return w,out

def test_negative_review_native_post_and_result(negative_world):
    w,out=negative_world;p=N.review_post(w,out['kx108_post_decision_record_id'],out)
    result=N.review_result(w,p,out,out['rollback_result_id'])
    assert p['x108_gate'] in ('HOLD','BLOCK') and result['observed_after_rollback_sha256']==w['sha_A']

@pytest.mark.parametrize('field',['sealed_apply_receipt_hash','sealed_rollback_evidence_hash','kx108_input_translation_hash','test_contract_result_id'])
def test_negative_review_rejects_substituted_link(negative_world,field):
    w,out=negative_world;bad={**out,field:'0'*64}
    with pytest.raises(PermissionError):N.review_post(w,out['kx108_post_decision_record_id'],bad)

def test_negative_review_rejects_allow(tmp_path,signed_candidate,monkeypatch):
    w=make_world(tmp_path,signed_candidate,monkeypatch);out=run_c2(w,monkeypatch)
    assert out['kx108_post_gate']=='ALLOW'
    with pytest.raises(PermissionError,match='NEGATIVE_POST_REQUIRED'):N.review_post(w,out['kx108_post_decision_record_id'],out)
    assert w['target_abs'].read_bytes()==w['new']

def test_negative_review_rejects_ambiguous_store(negative_world):
    w,out=negative_world;(w['post']/'uncertain.json').write_text('{}')
    with pytest.raises(PermissionError,match='AMBIGUOUS_POST_STORE'):N.review_post(w,out['kx108_post_decision_record_id'],out)

def test_terminal_authentication_only(negative_world):
    # Format test only: real negative POST/result, synthetic WAL identity.
    # No actual transaction terminal is asserted or used for recovery.
    w,out=negative_world;p=N.review_post(w,out['kx108_post_decision_record_id'],out);result=N.review_result(w,p,out,out['rollback_result_id'])
    data={'ticket_id':'FORMAT-TEST-NOT-A-TICKET','decision_record_id':w['pre_id'],'worktree':str(w['repo'])}
    body=N.receipt_body(w,data,p,result);t=w['root']/'terminal-format-test.json'
    t.write_text(json.dumps({**body,'authenticator':N.auth(body)}),encoding='utf-8')
    assert N.verify_terminal(t,body)
    record=json.loads(t.read_bytes());record['restored_sha256']='0'*64;t.write_text(json.dumps(record),encoding='utf-8')
    with pytest.raises(PermissionError):N.verify_terminal(t,body)
    with pytest.raises(PermissionError):N.verify_terminal(t,{**body,'restored_sha256':'0'*64})
    assert w['target_abs'].read_bytes()==w['old']

@pytest.fixture
def neg_recovery(tmp_path,signed_candidate,monkeypatch):
    w=make_world(tmp_path,signed_candidate,monkeypatch,failing_contract=True,recovery_profile=True);r=Recovery(w,monkeypatch);w['m'].GA=GA
    return w,r

@pytest.mark.parametrize('source_change',['none','deleted','changed'])
def test_windows_negative_terminal(neg_recovery,monkeypatch,source_change):
    assert os.name=='nt';w,r=neg_recovery;real=N.finish_negative;calls=[];saved=[]
    def finish(recovery,post_id,link):
        saved.append(r.wal.read_bytes())
        if source_change=='deleted':w['mk']['sandbox'].unlink()
        elif source_change=='changed':w['mk']['sandbox'].write_bytes(b'changed source')
        assert K._k1_wal_current_state(r.data)=='FINALIZING' and w['target_abs'].read_bytes()==w['new']
        res=real(recovery,post_id,link);calls.append(res);return res
    monkeypatch.setattr(N,'finish_negative',finish)
    out=run_c2(w,monkeypatch,recovery=r)
    assert len(calls)==1 and out['status']==GA.GOVERNED_REMEDIATION_REJECTED_ROLLED_BACK,out
    assert out['negative_terminal_state']=='POST_ROLLED_BACK' and out['target_final_sha256']==w['sha_A'] and not out['commit_review_eligible']
    assert w['target_abs'].read_bytes()==w['old'] and not r.wal.exists() and K._k1_wal_current_state(r.data)=='FINALIZING'
    assert not K._k1_wal_finality_receipt_present(r.data) and not K._k1_wal_terminal_receipt_present(r.data)
    p=N.review_post(w,out['kx108_post_decision_record_id'],out);result=N.review_result(w,p,out,out['rollback_result_id']);assert N.verify_terminal(Path(out['negative_terminal_path']),N.receipt_body(w,r.data,p,result))
    assert not r.recover() and K.SealedRollbackEvidence.recover_dangling_wal(str(r.repo))==[]
    # Restoring the old authenticated WAL alone cannot undo a negative terminal.
    r.wal.write_bytes(saved[0]);assert K.SealedRollbackEvidence.recover_dangling_wal(str(r.repo))==[]
    assert r.wal.exists() and w['target_abs'].read_bytes()==w['old']
    print('C2_NEGATIVE_POST_AUTHENTICATED_TERMINAL_LAB_ONLY='+source_change)

@pytest.mark.parametrize('fault',['foreign','post_tamper','terminal_failure','result_failure'])
def test_windows_negative_failure_keeps_fence(neg_recovery,monkeypatch,fault):
    assert os.name=='nt';w,r=neg_recovery;real=N.finish_negative;calls=[]
    def finish(recovery,post_id,link):
        calls.append(fault)
        if fault=='foreign':w['target_abs'].write_bytes(b'foreign')
        elif fault=='post_tamper':
            p=w['post']/(post_id+'.json');rec=json.loads(p.read_bytes());rec['x108_gate']='HOLD';p.write_text(json.dumps(rec),encoding='utf-8')
        return real(recovery,post_id,link)
    monkeypatch.setattr(N,'finish_negative',finish)
    if fault=='terminal_failure':
        def fail(*a,**kw):raise OSError('injected terminal write failure')
        monkeypatch.setattr(N,'persist_terminal',fail)
    if fault=='result_failure':
        def fail(*a,**kw):return {'status':'INJECTED_STORE_FAILURE'}
        monkeypatch.setattr(N.RB,'store_rollback_result',fail)
    out=run_c2(w,monkeypatch,recovery=r)
    assert calls==[fault] and out['status']==GA.GOVERNED_REMEDIATION_APPLY_STATE_UNKNOWN_QUARANTINE,out
    assert out['rollback_required'] and not out['commit_review_eligible'] and r.wal.exists() and K._k1_wal_current_state(r.data)=='FINALIZING'
    assert w['target_abs'].read_bytes()=={'foreign':b'foreign','post_tamper':w['new'],'terminal_failure':w['old'],'result_failure':w['old']}[fault]
    assert not r.recover() and K.SealedRollbackEvidence.recover_dangling_wal(str(r.repo))==[]
    assert not K._k1_wal_finality_receipt_present(r.data) and not K._k1_wal_terminal_receipt_present(r.data)
