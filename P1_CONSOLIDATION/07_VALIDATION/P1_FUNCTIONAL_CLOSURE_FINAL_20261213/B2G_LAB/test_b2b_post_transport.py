"""Exercise native POST using an isolated lab PRE; production Guard is unchanged."""
import pytest
from fixture_pre import signed_candidate
from test_qualification_pre import world,ProductionGuard
from test_post_refusal_reconciliation import chain
from sigma import protocols

def args(chain):
    w,m,c=chain
    return dict(tooling_build_state_kwargs=m._clean_post_kwargs(c['child']['child_execution_id'],c['target']),binding_context=c['post_binding'],kx108_pre_decision_record_id=c['pre_id'],execution_dir=c['ex'],pre_decision_store_dir=c['pre_dc'],post_decision_store_dir=c['post_dc'])

def evidence(chain):
    w,m,c=chain;q=w['q']
    return dict(rule_measurements=w['rows'],expected_measurement_bindings=w['bindings'],c132_replay_store=w['store'],c132_expected_policy_sha256=q.pin,c132_policy_predecessors=q.predecessors)

def test_native_transport_nine_unqualified_measures(chain):
    w,m,c=chain;assert protocols.GuardX108 is ProductionGuard
    from test_native_phase_contract import real_result
    kw,_=real_result(chain)
    r=m.DS.run_and_persist_kx108_post_execution_decision(**kw,**evidence(chain))
    assert r['status']=='STORED' and r['verify_ok'] and r['kx108_kernel_call_count']==1,r
    assert r['x108_gate']!='ALLOW',r
    channel=r['record']['canonical_envelope']['raw_engine']['rule_measurement_channel']
    assert channel['measurement_count']==9 and channel['authorizes_execution'] is False,channel
    assert w['store'].count()==9 # previously consumed PRE; no fresh admission
    assert m.DS.verify_kx108_decision_record_authenticity(r['record'])==(True,None)

@pytest.mark.parametrize('bad',[{'rule_measurements':None},{'rule_measurements':[]},{'expected_measurement_bindings':None},{'expected_measurement_bindings':{'batch_execution_id':'other'}},{'c132_replay_store':None},{'c132_expected_policy_sha256':'invalid'},{'c132_policy_predecessors':None}])
def test_native_post_incomplete_context_refused(chain,bad):
    w,m,c=chain;r=m.DS.run_and_persist_kx108_post_execution_decision(**args(chain),**{**evidence(chain),**bad})
    assert r=={'status':'REJECTED','reason':'POST_C132_CONTEXT_INCOMPLETE_OR_MISMATCHED','kx108_kernel_call_count':0},r
    assert not c['post_dc'].exists() and w['store'].count()==9
