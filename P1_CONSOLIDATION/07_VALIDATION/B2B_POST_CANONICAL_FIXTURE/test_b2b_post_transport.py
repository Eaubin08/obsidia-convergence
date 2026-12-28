"""Exercise native POST using an isolated lab PRE; production Guard is unchanged."""
import pytest
from pathlib import Path
from scripts import obsidia_test_contract as TC
from fixture_pre import signed_candidate
from test_qualification_pre import world,ProductionGuard
from test_post_refusal_reconciliation import chain
from sigma import protocols

def args(chain):
    w,m,c=chain
    return dict(tooling_build_state_kwargs=m._clean_post_kwargs(c['child']['child_execution_id'],c['target']),binding_context=c['post_binding'],kx108_pre_decision_record_id=c['pre_id'],execution_dir=c['ex'],pre_decision_store_dir=c['pre_dc'],post_decision_store_dir=c['post_dc'],phase_result_dir=c.get('phase_result_dir'))

def evidence(chain):
    w,m,c=chain;q=w['q']
    return dict(rule_measurements=w['rows'],expected_measurement_bindings=w['bindings'],c132_replay_store=w['store'],c132_expected_policy_sha256=q.pin,c132_policy_predecessors=q.predecessors)

def test_native_transport_nine_unqualified_measures(chain):
    w,m,c=chain;assert protocols.GuardX108 is ProductionGuard
    c['phase_result_dir']=c['tmp']/'post_results'
    w['target'].write_bytes(b'new\n')
    result=TC.run_and_persist_test_contract(c['env']['test_contract'],w['target'].parent,c['env']['batch_execution_id'],c['child']['child_execution_id'],c['env']['execution_authority_hash'],c['approval_id'],results_dir=c['phase_result_dir'])
    assert result['store_result']['status']=='STORED' and result['verify_ok'] and result['record']['aggregate_status']==TC.AGGREGATE_ALL_REQUIRED_PASS,result
    c['post_binding']['test_result_id']=result['result_id']
    c['post_binding']['test_result_record_hash']=result['record']['result_record_hash']
    c132_count_before_post=w['store'].count()
    assert c132_count_before_post==9
    r=m.DS.run_and_persist_kx108_post_execution_decision(**args(chain),**evidence(chain))
    assert r['status']=='STORED' and r['verify_ok'] and r['kx108_kernel_call_count']==1,r
    assert r['x108_gate']!='ALLOW',r
    channel=r['record']['canonical_envelope']['raw_engine']['rule_measurement_channel']
    assert channel['measurement_count']==9 and channel['authorizes_execution'] is False,channel
    assert w['store'].count()==9 # previously consumed PRE; no fresh admission
    assert w['store'].count()==c132_count_before_post
    assert m.DS.verify_kx108_decision_record_authenticity(r['record'])==(True,None)

@pytest.mark.parametrize('bad',[{'rule_measurements':None},{'rule_measurements':[]},{'expected_measurement_bindings':None},{'expected_measurement_bindings':{'batch_execution_id':'other'}},{'c132_replay_store':None},{'c132_expected_policy_sha256':'invalid'},{'c132_policy_predecessors':None}])
def test_native_post_incomplete_context_refused(chain,bad):
    w,m,c=chain;r=m.DS.run_and_persist_kx108_post_execution_decision(**args(chain),**{**evidence(chain),**bad})
    assert r=={'status':'REJECTED','reason':'POST_C132_CONTEXT_INCOMPLETE_OR_MISMATCHED','kx108_kernel_call_count':0},r
    assert not c['post_dc'].exists() and w['store'].count()==9





