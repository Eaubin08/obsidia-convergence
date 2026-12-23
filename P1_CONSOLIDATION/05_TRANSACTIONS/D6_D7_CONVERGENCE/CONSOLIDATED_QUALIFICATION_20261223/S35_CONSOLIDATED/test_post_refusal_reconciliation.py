"""Four historical POST failure families: preserve authentic refusal priority.
No manually authenticated decision. The legacy producer is invoked for an
actual unlinked record; mismatched approvals/envelopes remain real artifacts.
"""
from copy import deepcopy
from pathlib import Path
import json,os
import pytest
from fixture_pre import signed_candidate
from test_qualification_pre import world,invoke,ProductionGuard
from test_native_pre_lot import load
from sigma import protocols

@pytest.fixture
def chain(world,monkeypatch,tmp_path):
    out=invoke(world,monkeypatch);assert out['x108_gate']=='ALLOW'
    monkeypatch.setattr(protocols,'GuardX108',ProductionGuard)
    monkeypatch.syspath_prepend(str(Path(os.environ['P1_LAB_RUNTIME'])/'tests/cli'))
    m=load('tests/cli/test_kx108_post_pre_binding_v0.py');env=world['env'];kw=world['kw'];child=env['children'][0]
    c={'tmp':tmp_path,'ex':kw['execution_dir'],'cx':kw['pre_execution_context_dir'],'pre_dc':world['dec'],'post_dc':tmp_path/'post_dec','env':env,'child':child,'approval_id':kw['approval_id'],'pre_id':out['decision_record_id'],'target':child['target_path'],'post_binding':{'batch_execution_id':env['batch_execution_id'],'child_execution_id':child['child_execution_id'],'execution_authority_hash':env['execution_authority_hash'],'approval_id':kw['approval_id'],'test_contract_hash':env['test_contract_hash'],'test_result_id':'tr-lab-only','test_result_record_hash':'a'*64,'kx108_input_translation_hash':'b'*64}}
    return world,m,c

def assert_refused(r,reason):
    assert r['status']=='REJECTED' and r['reason']==reason and r['kx108_kernel_call_count']==0,r

@pytest.mark.parametrize('field,value',[('x108_gate','HOLD'),('x108_gate','BLOCK'),('approval_id','some-other-approval'),('execution_authority_hash','e'*64)])
def test_original_tamper_refuses_before_kernel(chain,field,value):
    w,m,c=chain;p=c['pre_dc']/f"{c['pre_id']}.json";r=json.loads(p.read_bytes());r[field]=value;r['decision_record_hash']=m.DS.compute_kx108_decision_record_hash(r);p.write_text(json.dumps(r),encoding='utf-8')
    assert_refused(m._run_post(c),'KX108_PRE_DECISION_INVALID:DECISION_RECORD_AUTHENTICATOR_INVALID')
    assert not c['post_dc'].exists()

def test_d_e_authentic_pre_hold(chain,monkeypatch):
    w,m,c=chain;r=invoke(w,monkeypatch,candidate=False);assert r['x108_gate']=='HOLD' and r['verify_ok'];assert m.DS.verify_kx108_decision_record_authenticity(r['record'])==(True,None)
    assert_refused(m._run_post(c,pre_id=r['decision_record_id']),'KX108_PRE_GATE_NOT_ALLOW')

def test_f_authentic_pre_other_approval(chain):
    w,m,c=chain;other=w['m']._store_canonical_approval(c['env'],c['ex'],approval_id='appr-lab-other')
    assert_refused(m._run_post(c,binding={**c['post_binding'],'approval_id':other}),'KX108_PRE_APPROVAL_ID_MISMATCH')

def test_g_authentic_pre_other_eah(chain):
    w,m,c=chain;env=deepcopy(c['env']);env['children'][0]['source_content_sha256']='e'*64;env['execution_authority_hash']=m.E.compute_execution_authority_hash(env);assert env['execution_authority_hash']!=c['env']['execution_authority_hash']
    # Model replacement with a distinct structurally valid envelope in the same detached store.
    w['m']._store_envelope(env,c['ex']);assert m.E._load_execution(env['batch_execution_id'],c['ex'])['integrity_verified']
    assert_refused(m._run_post(c,binding={**c['post_binding'],'execution_authority_hash':env['execution_authority_hash']}),'KX108_PRE_EXECUTION_AUTHORITY_HASH_MISMATCH')

def test_23f_authentic_unlinked_post_holds(chain):
    w,m,c=chain;r=m.DS.run_and_persist_kx108_decision(m._clean_post_kwargs(c['child']['child_execution_id'],c['target']),c['post_binding'],store_dir=c['post_dc']);assert r['verify_ok']
    d=m.DISP.classify_post_execution_disposition(r['decision_record_id'],post_decision_store_dir=c['post_dc']);assert d['status']==m.DISP.DISPOSITION_HOLD and d['reason']=='POST_RECORD_NOT_LINKED_TO_PRE_DECISION',d

def test_23f_unsigned_legacy_refused(chain):
    w,m,c=chain;r=m.DS.run_and_persist_kx108_decision(m._clean_post_kwargs(c['child']['child_execution_id'],c['target']),c['post_binding'],store_dir=c['post_dc']);assert r['verify_ok'];rec=r['record'];rec.pop('decision_record_authenticator');p=c['post_dc']/f"{r['decision_record_id']}.json";p.write_text(json.dumps(rec),encoding='utf-8')
    d=m.DISP.classify_post_execution_disposition(r['decision_record_id'],post_decision_store_dir=c['post_dc']);assert d['disposition']==m.DISP.MUST_ROLLBACK and d['reason']=='KX108_POST_RECORD_INVALID:DECISION_RECORD_NOT_AUTHENTICATED',d
