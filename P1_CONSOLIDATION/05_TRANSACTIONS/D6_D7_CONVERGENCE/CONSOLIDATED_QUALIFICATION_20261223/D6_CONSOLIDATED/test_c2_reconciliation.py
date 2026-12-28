"""D5: separate legacy expectations from authenticated recovery.
No success fabricated, no rollback authority from an unsigned failure code.
All writes use detached fixture roots only. Original test bodies remain archived.
"""
from pathlib import Path
import os
import pytest
from c2_world import cworld, signed_candidate, make_world
from c2_post import run_c2, NATIVE_DS, SEV
import obsidia_governed_rollback_v0 as RB

@pytest.mark.parametrize('kind',['deleted','changed'])
def test_source_independence_on_authentic_negative_post(tmp_path,signed_candidate,monkeypatch,kind):
    w=make_world(tmp_path,signed_candidate,monkeypatch,failing_contract=True)
    real=RB.run_governed_rollback;calls=[]
    def capture(*args,**kwargs):
        pid=kwargs['kx108_post_decision_record_id']
        post=NATIVE_DS.load_kx108_decision_record(pid,w['post'])
        assert NATIVE_DS.verify_kx108_decision_record_authenticity(post)==(True,None)
        assert post['x108_gate'] in ('HOLD','BLOCK') and post['kx108_pre_decision_record_id']==w['pre_id']
        assert w['target_abs'].read_bytes()==w['new']
        source=w['mk']['sandbox']
        if kind=='deleted':source.unlink()
        else:source.write_bytes(b'changed source after POST')
        r=real(*args,**kwargs);calls.append(r);return r
    monkeypatch.setattr(RB,'run_governed_rollback',capture)
    out=run_c2(w,monkeypatch)
    assert len(calls)==1 and out['status']==w['m'].GA.GOVERNED_REMEDIATION_REJECTED_ROLLED_BACK,out
    assert w['target_abs'].read_bytes()==w['old']
    assert calls[0]['rollback_expected_b_authority']=='EXECUTION_ENVELOPE_CHILD_SOURCE_CONTENT_SHA256'
    assert calls[0]['expected_post_sha256']==w['sha_B']
    assert not w['mk']['sandbox'].exists() if kind=='deleted' else w['mk']['sandbox'].read_bytes()==b'changed source after POST'

@pytest.mark.parametrize('kind',['deleted','changed'])
def test_bare_signal_after_positive_post_never_authorizes_restore(cworld,monkeypatch,kind):
    w=cworld;out=run_c2(w,monkeypatch);assert out['kx108_post_gate']=='ALLOW'
    src=w['mk']['sandbox']
    if kind=='deleted':src.unlink()
    else:src.write_bytes(b'changed source after ALLOW')
    params=dict(execution_dir=w['ex'],pre_decision_store_dir=w['dc'],post_decision_store_dir=w['post'],rollback_result_dir=w['rbk'],repo_root=w['repo'],sealed_rollback_evidence_id=out['sealed_rollback_evidence_id'],sealed_apply_receipt_id=out['sealed_apply_receipt_id'],sealed_receipt_dir=w['sar'],sealed_rollback_evidence_dir=w['sre'])
    r=RB.run_governed_rollback(w['child']['child_execution_id'],w['pre_id'],rollback_trigger_code='TEST_INFRA_FAILURE',**params)
    assert r['reason']=='AUTHENTIC_KX108_POST_REQUIRED_FOR_ROLLBACK',r
    r=RB.run_governed_rollback(w['child']['child_execution_id'],w['pre_id'],kx108_post_decision_record_id=out['kx108_post_decision_record_id'],**params)
    assert r['status']==RB.ROLLBACK_REFUSED_NOT_MUST_ROLLBACK,r
    assert w['target_abs'].read_bytes()==w['new']

@pytest.mark.parametrize('fault',['before_replace','after_replace','foreign_bytes','raise_on_write'])
def test_real_c2_failure_seam(cworld,monkeypatch,fault):
    import sigma.tooling.governed_bounded_apply as K
    w=cworld;t=w['target_abs'];real=K._k1_physical_write_bytes;seen=[];ga=w['m'].GA
    def inject(tgt,payload,att,root,*a,**k):
        # S34 consolidé : seam physique natif K1 (remplace l'ancien os.replace de S32) ; seule l'écriture du contenu NEW est perturbée
        if Path(tgt)==t and payload==w['new']:
            seen.append(fault)
            if fault=='after_replace':real(tgt,payload,att,root,*a,**k)
            elif fault=='foreign_bytes':t.write_bytes(b'foreign')
            if fault=='raise_on_write':raise RuntimeError('injected non-OS failure')
            raise OSError('injected physical failure')
        return real(tgt,payload,att,root,*a,**k)
    monkeypatch.setattr(K,'_k1_physical_write_bytes',inject)
    out=run_c2(w,monkeypatch)
    assert seen==[fault],out
    expected={'before_replace':(ga.GOVERNED_REMEDIATION_APPLY_REJECTED_NO_MUTATION,w['old']),'raise_on_write':(ga.GOVERNED_REMEDIATION_APPLY_REJECTED_NO_MUTATION,w['old']),'after_replace':(ga.GOVERNED_REMEDIATION_ROLLBACK_FAILED_QUARANTINE,w['new']),'foreign_bytes':(ga.GOVERNED_REMEDIATION_APPLY_STATE_UNKNOWN_QUARANTINE,b'foreign')}[fault]
    assert (out['status'],t.read_bytes())==expected,out
    assert not out.get('commit_review_eligible') and w['store'].count()==9
    if fault=='after_replace':assert out['rollback_status']==RB.ROLLBACK_REFUSED_POST_DECISION_INVALID
    if fault=='raise_on_write':assert 'ATOMIC_REPLACE_RAISED' in out['reason']
    if fault=='before_replace':assert 'APPLY_FAILED_NO_CONFIRMED_MUTATION' in out['reason']

def test_seal_failure_keeps_recovery_evidence_but_no_authority(cworld,monkeypatch):
    w=cworld;seen=[]
    def refuse(rec,store_dir=None):
        seen.append(rec['sealed_apply_receipt_id']);return {'status':SEV.STATUS_TEMP_WRITE_FAILED}
    monkeypatch.setattr(SEV,'store_sealed_apply_receipt',refuse)
    out=run_c2(w,monkeypatch)
    assert len(seen)==1 and out['status']==w['m'].GA.GOVERNED_REMEDIATION_ROLLBACK_FAILED_QUARANTINE,out
    assert w['target_abs'].read_bytes()==w['new'] and w['store'].count()==9
    assert out['rollback_status']==RB.ROLLBACK_REFUSED_POST_DECISION_INVALID
    assert not list(w['post'].glob('*.json')) and not list(w['sar'].glob('*.json'))
    sre=SEV.load_sealed_rollback_evidence(out['sealed_rollback_evidence_id'],w['sre'])
    assert SEV.verify_sealed_rollback_evidence(sre)[0]
    assert SEV.decode_sealed_preimage(sre)[0]==w['old']
