from copy import deepcopy
from datetime import datetime,timezone
import hashlib,os
from pathlib import Path
import pytest
from fixture_pre import signed_candidate,native,genesis,digest
from fixture_full import sign_policy
from test_qualification_pre import world,invoke,ProductionGuard
from test_native_pre_lot import load
from s34_qualification_profile import ACTIVE
from s34_measurements import sign_measurement
from post_profile import PostQualification,CATALOG
import post_decision_candidate as DS
from sigma import protocols
from scripts import obsidia_test_contract as TC

@pytest.fixture
def post(world,signed_candidate,monkeypatch,tmp_path):
    w=world;pre=invoke(w,monkeypatch);assert pre['x108_gate']=='ALLOW';q=w['q'];m=w['m'];env=w['env'];kw=w['kw'];child=env['children'][0]
    # Only a synthetic postimage fixture; do not treat as a Writer receipt.
    w['target'].write_bytes(b'new\n')
    results=tmp_path/'results';out=TC.run_and_persist_test_contract(env['test_contract'],w['target'].parent,env['batch_execution_id'],child['child_execution_id'],env['execution_authority_hash'],kw['approval_id'],results_dir=results)
    assert out['verify_ok'] and out['record']['aggregate_status']==TC.AGGREGATE_ALL_REQUIRED_PASS
    _,template,root,der,verifier=signed_candidate
    pq=PostQualification(ds=m.DS,pre_id=pre['decision_record_id'],pre_dir=w['dec'],result_id=out['result_id'],result_dir=results,kw=kw,policy=q.policy,pin=q.pin,predecessors=q.predecessors+[q.policy],replay_store=w['store'],lab_root=tmp_path,root_sha=digest(der))
    body=deepcopy(q.policy);body.pop('policy_authentication');body['s34_post_qualification_profile']=pq.body()
    succ=genesis.prepare_constituent_policy_successor_body(predecessor_envelopes=pq.predecessors,successor_source=body,successor_version='3')
    pq.policy=sign_policy(succ['policy_body'],root,der);pq.pin=pq.policy['policy_authentication']['signed_policy_sha256']
    b,state,phase,binding=pq.inputs();rows=[]
    for c,prev in zip(CATALOG,w['rows']):
        row=native.RuleMeasurement(rule_id=c.rule_id,rule_version=c.version,domain='tooling_build',observed_value=pq.expected_value(),producer_id=native.PRODUCER_ID,provenance=deepcopy(prev['provenance']),**w['bindings'],measured_at=datetime.now(timezone.utc).isoformat(),measure_age_s=0,measure_valid=True,integrity_sha256='').with_integrity().__dict__
        rows.append(sign_measurement(row,template,verifier,policy=pq.policy,context=dict(execution_authority_hash=b['execution_authority_hash'],pre_context_id=b['pre_execution_context_id'],pre_context_record_hash=b['pre_execution_context_record_hash'])))
    monkeypatch.setattr(DS,'_kernel_key',lambda k:w['key'])
    return dict(w=w,q=pq,rows=rows,state=state,binding=binding,pre=pre,post_dir=tmp_path/'post',result=out)

def run(p,monkeypatch,*,state=None,binding=None,rows=None,active=True,production=False):
    w=p['w'];q=p['q'];monkeypatch.setattr(protocols,'GuardX108',ProductionGuard if production else w['candidate'])
    token=ACTIVE.set(q if active else None)
    try:return DS.run_and_persist_kx108_post_execution_decision(p['state'] if state is None else state,p['binding'] if binding is None else binding,p['pre']['decision_record_id'],execution_dir=w['kw']['execution_dir'],pre_decision_store_dir=w['dec'],post_decision_store_dir=p['post_dir'],qualification=q,rule_measurements=p['rows'] if rows is None else rows,expected_measurement_bindings=w['bindings'])
    finally:ACTIVE.reset(token)

def test_j_positive_post(post,monkeypatch):
    r=run(post,monkeypatch);assert r['status']=='STORED' and r['kx108_kernel_call_count']==1 and r['decision_phase']=='POST_EXECUTION' and r['decision_record_id'].startswith('kxpost-') and r['x108_gate']=='ALLOW' and r['verify_ok'],r
    assert r['record']['reason_code']=='LAB_ONLY_GUARD_ALLOW' and r['record']['canonical_envelope']['raw_engine']['production_authority'] is False
    assert post['w']['store'].count()==18

def test_22_disposition(post,monkeypatch):
    monkeypatch.syspath_prepend(str(Path(os.environ['P1_LAB_RUNTIME'])/'tests/cli'));mod=load('tests/cli/test_kx108_post_pre_binding_v0.py');r=run(post,monkeypatch);d=mod.DISP.classify_post_execution_disposition(r['decision_record_id'],post_decision_store_dir=post['post_dir'])
    assert d['status']==mod.DISP.DISPOSITION_CLASSIFIED and d['disposition']==mod.DISP.KEEP_ELIGIBLE_FOR_HUMAN_COMMIT_REVIEW and d['commit_review_eligible'] is True and d['rollback_required'] is False and d['kx108_post_gate']=='ALLOW' and d['authority']=='NON_SOVEREIGN' and d['write_capability'] is False,d

@pytest.mark.parametrize('case',['state','binding','target_drift','missing_profile','missing_measure','pre_measure_reuse','production_guard','replay'])
def test_post_refusals(post,monkeypatch,case):
    opts={};w=post['w'];before=w['store'].count()
    if case=='state':opts['state']={**post['state'],'tests_results':'FAIL'}
    elif case=='binding':opts['binding']={**post['binding'],'test_result_record_hash':'0'*64}
    elif case=='target_drift':w['target'].write_bytes(b'drift')
    elif case=='missing_profile':opts['active']=False
    elif case=='missing_measure':opts['rows']=post['rows'][:-1]
    elif case=='pre_measure_reuse':opts['rows']=w['rows']
    elif case=='production_guard':opts['production']=True
    elif case=='replay':assert run(post,monkeypatch)['x108_gate']=='ALLOW';before=18
    r=run(post,monkeypatch,**opts);assert r.get('x108_gate')!='ALLOW',r
    if case in ('state','binding','target_drift','missing_profile'):assert r['kx108_kernel_call_count']==0 and w['store'].count()==before,r
    if case=='replay':assert w['store'].count()==18

@pytest.mark.parametrize('case',['result_deleted','result_rehashed','bad_policy','signature','failed_contract'])
def test_post_evidence_refusals(post,monkeypatch,case):
    import json
    q=post['q'];w=post['w'];opts={};before=w['store'].count()
    if case=='result_deleted':
        TC._result_path(q.result_id,q.result_dir).unlink()
    elif case=='result_rehashed':
        path=TC._result_path(q.result_id,q.result_dir);r=json.loads(path.read_bytes());r['checks'][0]['actual_target_sha256']='0'*64;r['result_record_hash']=TC.compute_test_contract_result_hash(r);path.write_text(json.dumps(r),encoding='utf-8')
    elif case=='bad_policy':q.policy['s34_post_qualification_profile']['production_authority']=True
    elif case=='signature':
        rows=deepcopy(post['rows']);r=rows[0];b=r['independent_attestation']['bundle'];sig=b['signature_base64'];b['signature_base64']=('B' if sig[0]=='A' else 'A')+sig[1:];r.pop('integrity_sha256');r['integrity_sha256']=native._sha256(r);opts['rows']=rows
    elif case=='failed_contract':
        w['target'].write_bytes(b'wrong postimage');env=w['env'];kw=w['kw'];out=TC.run_and_persist_test_contract(env['test_contract'],w['target'].parent,env['batch_execution_id'],env['children'][0]['child_execution_id'],env['execution_authority_hash'],kw['approval_id'],results_dir=q.result_dir);assert out['verify_ok'] and out['record']['aggregate_status']==TC.AGGREGATE_REQUIRED_TEST_FAILED;q.result_id=out['result_id']
    r=run(post,monkeypatch,**opts);assert r.get('x108_gate')!='ALLOW',r
    if case in ('result_deleted','result_rehashed','failed_contract'):assert r['kx108_kernel_call_count']==0 and w['store'].count()==before,r
