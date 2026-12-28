from pathlib import Path
import os,json
import pytest
from c2_world import make_world,signed_candidate
from c2_post import run_c2,NATIVE_DS,SEV
from c2_recovery_candidate import Recovery,K,ST,TS
import c2_apply_candidate as GA

@pytest.fixture
def rw(tmp_path,signed_candidate,monkeypatch):
    w=make_world(tmp_path,signed_candidate,monkeypatch,recovery_profile=True)
    r=Recovery(w,monkeypatch);w['m'].GA=GA
    return w,r

def run(w,r,mp):return run_c2(w,mp,recovery=r)

def prepare(w,r):
    sre,why=SEV.build_sealed_rollback_evidence(batch_execution_id=w['env']['batch_execution_id'],child=w['child'],execution_authority_hash=w['env']['execution_authority_hash'],approval_id=w['approval_id'],kx108_pre_decision_record_id=w['pre_id'],kx108_pre_decision_record_hash=w['record']['decision_record_hash'],preimage_bytes=w['old'])
    assert sre is not None,why
    assert SEV.store_sealed_rollback_evidence(sre,w['sre'])['status']==SEV.STATUS_STORED
    r.prepare(sre['sealed_rollback_evidence_id'],sre['sealed_rollback_evidence_hash'])

def test_prepare_native_wal(rw):
    w,r=rw;prepare(w,r)
    assert r.wal.is_file() and K._k1_wal_current_state(r.data)=='PREPARED'
    assert TS.load_consumed_nonces()['kx108-decision-record:'+w['pre_id']]['state']=='COMMITTED'
    assert w['target_abs'].read_bytes()==w['old'] and w['store'].count()==9
    with pytest.raises(PermissionError):r.prepare(r.evidence.evidence_id,'bad')

def test_wal_replay_refusal(rw):
    w,r=rw;prepare(w,r)
    data=r.wal.read_bytes();bad=json.loads(data);bad['post_state_hashes'][r.rel]='0'*64;r.wal.write_text(json.dumps(bad),encoding='utf-8')
    assert not r.recover() and w['target_abs'].read_bytes()==w['old'] and r.wal.exists()

def test_fence_disables_recovery(rw):
    w,r=rw;prepare(w,r);r.fence_post()
    assert K._k1_wal_current_state(r.data)=='FINALIZING'
    assert not r.recover() and K.SealedRollbackEvidence.recover_dangling_wal(str(r.repo))==[]
    assert r.wal.is_file() and w['target_abs'].read_bytes()==w['old']

def test_unprepared_never_recovers(rw):
    w,r=rw;assert not r.recover()
    with pytest.raises(PermissionError):r.fence_post()
    assert w['target_abs'].read_bytes()==w['old']

def test_changed_source_before_wal_refused(rw,monkeypatch):
    w,r=rw;w['mk']['sandbox'].write_bytes(b'drift');out=run(w,r,monkeypatch)
    assert out['status']==GA.GOVERNED_REMEDIATION_APPLY_REJECTED_NO_MUTATION and r.wal is None and w['target_abs'].read_bytes()==w['old'],out

def test_existing_post_store_blocks_recovery(rw):
    w,r=rw;prepare(w,r);w['post'].mkdir();(w['post']/'uncertain.json').write_text('{}')
    assert not r.recover() and w['target_abs'].read_bytes()==w['old'] and r.wal.exists()

def test_no_physical_on_nonwindows_or_invalid_binding(rw):
    w,r=rw;prepare(w,r)
    with pytest.raises(PermissionError):r.write(w['target_abs'],b'wrong',w['sha_A'])
    assert w['target_abs'].read_bytes()==w['old']

@pytest.mark.parametrize('fault',['seal','after_act'])
def test_windows_recovery_before_post(rw,monkeypatch,fault):
    assert os.name=='nt'
    w,r=rw;seen=[];real=K._k1_physical_write_bytes
    if fault=='seal':
        def fail(*a,**kw):
            assert w['target_abs'].read_bytes()==w['new'] and K._k1_wal_current_state(r.data)=='PREPARED';seen.append(fault);return {'status':SEV.STATUS_TEMP_WRITE_FAILED}
        monkeypatch.setattr(SEV,'store_sealed_apply_receipt',fail)
    else:
        def write_then_fail(target,payload,att,root):
            n=real(target,payload,att,root)
            if payload==w['new']:
                assert K._k1_wal_current_state(r.data)=='PREPARED';seen.append(fault);raise OSError('injected after native ACT')
            return n
        monkeypatch.setattr(K,'_k1_physical_write_bytes',write_then_fail)
    out=run(w,r,monkeypatch)
    assert seen==[fault],out
    assert out['status']==GA.GOVERNED_REMEDIATION_REJECTED_ROLLED_BACK and out['rollback_status']=='K1_WAL_RECOVERED',out
    assert w['target_abs'].read_bytes()==w['old'] and K._k1_wal_current_state(r.data)=='RECOVERED' and not r.wal.exists()
    assert not list(w['post'].glob('*.json')) and w['store'].count()==9
    print('C2_AUTHENTICATED_WAL_RECOVERY_LAB_ONLY='+fault)

def test_windows_positive_finality(rw,monkeypatch):
    assert os.name=='nt'
    w,r=rw;out=run(w,r,monkeypatch)
    assert out['status']==GA.GOVERNED_REMEDIATION_KEPT_ELIGIBLE_FOR_HUMAN_COMMIT_REVIEW,out
    assert w['target_abs'].read_bytes()==w['new'] and w['store'].count()==18
    assert K._k1_wal_current_state(r.data)=='COMMITTED' and K._k1_wal_finality_receipt_present(r.data) and K._k1_wal_terminal_receipt_present(r.data) and not r.wal.exists()
    assert not r.recover()

def test_windows_foreign_bytes_quarantined(rw,monkeypatch):
    assert os.name=='nt'
    w,r=rw;real=K._k1_physical_write_bytes;seen=[]
    def inject(target,payload,att,root):
        real(target,payload,att,root);target.write_bytes(b'foreign');seen.append(True);raise OSError('external edit')
    monkeypatch.setattr(K,'_k1_physical_write_bytes',inject)
    out=run(w,r,monkeypatch)
    assert seen==[True] and out['status']==GA.GOVERNED_REMEDIATION_APPLY_STATE_UNKNOWN_QUARANTINE,out
    assert w['target_abs'].read_bytes()==b'foreign' and r.wal.exists() and not r.recover()

def test_windows_post_store_failure_fenced(rw,monkeypatch):
    assert os.name=='nt'
    w,r=rw
    # C2 calls a qualified POST callback; fail native storage at the candidate DS seam.
    import c2_post
    def fail(*a,**kw):return {'status':'REJECTED','reason':'injected POST persistence failure'}
    monkeypatch.setattr(c2_post.DS,'run_and_persist_kx108_post_execution_decision',fail)
    out=run(w,r,monkeypatch)
    assert out['status']!=GA.GOVERNED_REMEDIATION_KEPT_ELIGIBLE_FOR_HUMAN_COMMIT_REVIEW,out
    assert w['target_abs'].read_bytes()==w['new'] and K._k1_wal_current_state(r.data)=='FINALIZING' and r.wal.exists() and not r.recover()

def test_wal_auth_before_post_fence(rw):
    w,r=rw;prepare(w,r)
    record=json.loads(r.wal.read_bytes());record['authenticator']='0'*64;r.wal.write_text(json.dumps(record),encoding='utf-8')
    with pytest.raises(PermissionError,match='WAL_AUTH_INVALID'):r.fence_post()
    assert K._k1_wal_current_state(r.data)=='PREPARED' and not r.recover() and w['target_abs'].read_bytes()==w['old']

def test_c2_requires_recovery_profile(rw):
    w,r=rw
    out=GA.run_governed_content_apply(w['env']['batch_execution_id'],w['child']['child_execution_id'],w['approval_id'],w['pre_id'],repo_root=w['repo'])
    assert out['reason']=='D6_DETACHED_RECOVERY_PROFILE_REQUIRED' and w['target_abs'].read_bytes()==w['old']

def test_windows_native_wal_recovery_fresh_process(rw):
    assert os.name=='nt'
    import subprocess,sys
    w,r=rw;prepare(w,r);r.write(w['target_abs'],w['new'],w['sha_A'])
    assert w['target_abs'].read_bytes()==w['new'] and not w['post'].exists()
    # Simulate a process boundary without altering the authenticated WAL.
    # The fresh process uses the same configured lab key and native ledger.
    code='''import json,sys
from periphery.world_calls import ticket_store as TS
from sigma.tooling.governed_bounded_apply import SealedRollbackEvidence
TS._DEFAULT_CONSUMED_STORE=sys.argv[2]
print('RECOVERY='+json.dumps(SealedRollbackEvidence.recover_dangling_wal(sys.argv[1])))
'''
    result=subprocess.run([sys.executable,'-B','-c',code,str(r.repo),str(r.root/'nonces.jsonl')],cwd=r.root,capture_output=True,text=True,check=True)
    line=next(x for x in result.stdout.splitlines() if x.startswith('RECOVERY='))
    assert json.loads(line.split('=',1)[1])==[r.pid],result.stdout+result.stderr
    assert w['target_abs'].read_bytes()==w['old'] and K._k1_wal_current_state(r.data)=='RECOVERED' and not r.wal.exists()
    print('C2_K1_WAL_FRESH_PROCESS_RECOVERED_LAB_ONLY=True')

def test_windows_negative_post_fenced_pending_integration(tmp_path,signed_candidate,monkeypatch):
    assert os.name=='nt'
    w=make_world(tmp_path,signed_candidate,monkeypatch,failing_contract=True,recovery_profile=True);r=Recovery(w,monkeypatch);w['m'].GA=GA
    out=run(w,r,monkeypatch)
    assert out['reason']=='D6_NEGATIVE_POST_FINALITY_PENDING' and out['rollback_required'] and not out['commit_review_eligible'],out
    post=NATIVE_DS.load_kx108_decision_record(out['kx108_post_decision_record_id'],w['post'])
    assert NATIVE_DS.verify_kx108_decision_record_authenticity(post)==(True,None) and post['x108_gate'] in ('HOLD','BLOCK')
    assert w['target_abs'].read_bytes()==w['new'] and K._k1_wal_current_state(r.data)=='FINALIZING' and r.wal.exists() and not r.recover()
