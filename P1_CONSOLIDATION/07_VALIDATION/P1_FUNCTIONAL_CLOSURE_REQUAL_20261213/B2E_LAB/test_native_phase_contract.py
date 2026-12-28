"""Native structural phase checks. Test-only signed PRE and actual TCR bytes.
A fixture-written postimage does not constitute a governed physical action.
"""
import copy,json,os
from pathlib import Path
import pytest
from scripts import obsidia_tooling_build_phase_contract_v2 as P,obsidia_test_contract as TC
from test_qualification_pre import world,invoke,ProductionGuard
from fixture_pre import signed_candidate,native
from test_post_refusal_reconciliation import chain
from test_b2b_post_transport import evidence,args
from test_native_pre_lot import load
from s34_measurements import prepare_native_lot
from sigma import protocols


def real_result(chain, *, positive=True):
    w,m,c=chain
    if positive:w['target'].write_bytes(b'new\n') # fixture, not ACT
    binding={k:c['post_binding'][k] for k in ('batch_execution_id','child_execution_id','execution_authority_hash','approval_id')}
    directory=w['target'].parent.parent/'results'
    r=TC.run_and_persist_test_contract(c['env']['test_contract'],w['target'].parent,**binding,results_dir=directory)
    assert r['verify_ok'];rec=r['record']
    kw=args(chain);kw['binding_context']={**c['post_binding'],'test_result_id':rec['result_id'],'test_result_record_hash':rec['result_record_hash']};kw['phase_result_dir']=directory
    if not positive:kw['tooling_build_state_kwargs'].update(tests_results='FAIL',gates_results='FAIL',first_failure='target-hash:FAIL')
    return kw,rec


def test_native_phase_module_and_pre_no_post_read(world,monkeypatch):
    assert Path(P.__file__).resolve().is_relative_to(Path(os.environ['P1_LAB_RUNTIME']).resolve())
    def forbidden(*a,**k):raise AssertionError('PRE must not read/execute future tests')
    for module in (TC,world['m'].TC):
        monkeypatch.setattr(module,'load_test_contract_result',forbidden);monkeypatch.setattr(module,'run_test_contract',forbidden)
    r=invoke(world,monkeypatch,candidate=False)
    assert r['x108_gate']=='HOLD' and r['verify_ok'] and world['store'].count()==0 # original Guard rejects the unqualified V2 test lot
    assert world['target'].read_bytes()==b'old\n'

@pytest.mark.parametrize('bad,reason',[
    ('empty','POST_CONTRACT_EMPTY_OR_INVALID'),('optional','POST_REQUIRED_CHECKS_EMPTY'),
    ('target','CHECK_TARGET_BINDING_INVALID'),('duplicate','CHECK_ID_MISSING_OR_DUPLICATE'),
    ('extra','CHECK_SCHEMA_OR_UNBOUND_FIELDS')])
def test_native_pre_rejects_bad_contract_before_kernel(tmp_path,signed_candidate,monkeypatch,bad,reason):
    m=load('tests/cli/test_kx108_pre_execution_gate_v0.py');canon=m.canon.__wrapped__(tmp_path);env=canon['env'];tc=env['test_contract'];c=TC.build_check('x',TC.CHECK_TYPE_TARGET_SHA256,target_path=tc['target_path'],expected_target_sha256='a'*64)
    tc['checks']=[c]
    if bad=='empty':tc['checks']=[]
    elif bad=='optional':c['required']=False
    elif bad=='target':c['target_path']='other.py'
    elif bad=='duplicate':tc['checks'].append(copy.deepcopy(c))
    elif bad=='extra':c['unbound']='surprise'
    env['test_contract_hash']=TC.compute_test_contract_hash(tc);env['execution_authority_hash']=m.E.compute_execution_authority_hash(env);m._store_envelope(env,canon['exec_dir'])
    # A new genuine native approval artifact for the changed obligation.
    aid=m._store_canonical_approval(env,canon['exec_dir'],approval_id='appr-phase-new')
    fixtures=load('tests/integration/test_sigma_rule_measurements_candidate_v1.py');items,bindings=fixtures._measurements(tmp_path)
    rows,bindings,history,pin=prepare_native_lot(canon,items,bindings,signed_candidate)
    store=native.CandidateSQLiteNonceStore(tmp_path/'phase_nonce.sqlite',allowed_root=tmp_path)
    tr=m.ADP.translate_pre_execution_evidence_to_tooling_build_state(env['batch_execution_id'],env['children'][0]['child_execution_id'],aid,execution_dir=canon['exec_dir'],pre_execution_context_dir=canon['ctx_dir'],rule_measurements=rows,expected_measurement_bindings=bindings)
    assert tr['status']==m.ADP.STATUS_READY,tr
    r=m.DS.run_and_persist_kx108_pre_execution_decision(tr['pre_tooling_build_state_kwargs'],tr['pre_binding_context'],store_dir=canon['dec_dir'],execution_dir=canon['exec_dir'],pre_execution_context_dir=canon['ctx_dir'],rule_measurements=rows,expected_measurement_bindings=bindings,c132_replay_store=store,c132_expected_policy_sha256=pin,c132_policy_predecessors=history)
    assert r['reason']=='PRE_PHASE_CONTRACT:'+reason and r['kx108_kernel_call_count']==0 and not r['decision_record_persisted'],r
    assert store.count()==0 and not list(canon['dec_dir'].glob('*.json'))

@pytest.mark.parametrize('positive',[True,False])
def test_measured_post_actual_contract_result(chain,positive):
    w,m,c=chain;kw,rec=real_result(chain,positive=positive)
    r=m.DS.run_and_persist_kx108_post_execution_decision(**kw,**evidence(chain))
    assert r['verify_ok'] and r['kx108_kernel_call_count']==1 and r['x108_gate']!='ALLOW',r
    assert r['record']['test_result_record_hash']==rec['result_record_hash'] and w['store'].count()==9
    assert protocols.GuardX108 is ProductionGuard

@pytest.mark.parametrize('bad,reason',[
    ('missing_dir','POST_RESULT_STORE_REQUIRED'),('missing_result','RESULT_MISSING'),
    ('changed_hash','POST_RESULT_HASH_BINDING_MISMATCH'),('fake_pass','POST_RESULT_STATE_MISMATCH'),
    ('fake_failure','POST_RESULT_STATE_MISMATCH'),('result_tamper','RESULT_RECORD_HASH_MISMATCH'),
    ('rehashed','RESULT_BINDING_MISMATCH')])
def test_measured_post_refuses_missing_or_incoherent_proof(chain,bad,reason):
    w,m,c=chain;kw,rec=real_result(chain,positive=bad!='fake_pass');path=kw['phase_result_dir']/(rec['result_id']+'.json')
    if bad=='missing_dir':kw.pop('phase_result_dir')
    elif bad=='missing_result':path.unlink()
    elif bad=='changed_hash':kw['binding_context']['test_result_record_hash']='e'*64
    elif bad=='fake_pass':kw['tooling_build_state_kwargs'].update(tests_results='PASS',gates_results='PASS',first_failure='')
    elif bad=='fake_failure':kw['tooling_build_state_kwargs']['first_failure']='invented'
    elif bad in ('result_tamper','rehashed'):
        rec['checks'][0]['actual_target_sha256']='e'*64
        if bad=='rehashed':rec['result_record_hash']=TC.compute_test_contract_result_hash(rec);kw['binding_context']['test_result_record_hash']=rec['result_record_hash']
        path.write_text(json.dumps(rec),encoding='utf-8')
    r=m.DS.run_and_persist_kx108_post_execution_decision(**kw,**evidence(chain))
    assert r['reason']=='POST_PHASE_CONTRACT:'+reason and r['kx108_kernel_call_count']==0,r
    assert not c['post_dc'].exists() and w['store'].count()==9


def test_structurally_valid_result_before_pre_is_refused(chain):
    w,m,c=chain;kw,rec=real_result(chain);pre=m.DS.load_kx108_decision_record(c['pre_id'],c['pre_dc']);pre=copy.deepcopy(pre);pre['created_at']='9999-12-31T23:59:59+00:00'
    r=P.review_measured_post(c['env'],kw['binding_context'],pre,kw['tooling_build_state_kwargs'],kw['phase_result_dir'])
    assert r['reason']=='POST_RESULT_PREDATES_PRE' and not r['execution_authorized']


def test_structural_review_does_not_authenticate_writer(chain):
    w,m,c=chain;kw,rec=real_result(chain);pre=m.DS.load_kx108_decision_record(c['pre_id'],c['pre_dc'])
    r=P.review_measured_post(c['env'],kw['binding_context'],pre,kw['tooling_build_state_kwargs'],kw['phase_result_dir'])
    assert r['structural_valid'] and r['status']=='CANDIDATE_REVIEW_READY'
    assert all(r[k] is False for k in ('execution_authorized','sovereign_allow','writer_receipt_authenticated','independent_attestation'))
