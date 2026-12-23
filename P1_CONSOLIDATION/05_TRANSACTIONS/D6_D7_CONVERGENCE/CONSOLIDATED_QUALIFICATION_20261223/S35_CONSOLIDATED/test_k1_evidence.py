from fixture_pre import signed_candidate
import json,os,copy
import pytest
from k1_world import kworld,qualified_k1
from periphery.world_calls import sovereign_ticket as ST,ticket_store as TS
from k1_evidence import ACTIVE_EVIDENCE
from sigma.tooling.governed_bounded_apply import GovernedBoundedApply
from scripts import obsidia_kx108_decision_store as DS

def issue(w):return ST.issue_sovereign_ticket_from_decision_record(w['world']['pre_id'],**w['ticket_args'])
def consume(w,ticket):
    kw=w['ticket_args'];return TS.verify_and_consume_sovereign_ticket(ticket,required_scope='bounded_apply',expected_action_id=kw['action_id'],action_payload=kw['action_payload'],decision_store_dir=kw['decision_store_dir'],target_worktree=kw['target_worktree'],base_sha=kw['base_sha'],approved_scope=kw['approved_scope'],execution_dir=kw['execution_dir'],pre_execution_context_dir=kw['pre_execution_context_dir'],repo_root=kw['repo_root'])
def test_original_ticket_loses_signed_measurement_binding(kworld):
    # The current PRE schema authenticates its signed measurement envelope in
    # the decision record itself; the old detached-sidecar refusal is obsolete.
    record=DS.load_kx108_decision_record(kworld['world']['pre_id'],kworld['world']['dc'])
    assert DS.verify_kx108_decision_record_authenticity(record)==(True,None)
    altered=copy.deepcopy(record)
    altered['pre_c132_evidence']['measurements'][0]['observed_value']['tests_results']='ALTERED'
    altered['decision_record_hash']=DS.compute_kx108_decision_record_hash(altered)
    assert DS.verify_kx108_decision_record_authenticity(altered)[0] is False
    ticket=issue(kworld)
    assert ticket.decision_record_id==kworld['world']['pre_id']
    assert kworld['target'].read_bytes().startswith(b'# stale target') and kworld['store'].count()==9

def test_exact_ticket_issue_consume_and_no_measurement_replay(qualified_k1):
    w=qualified_k1;t=issue(w);assert consume(w,t).ticket_id==t.ticket_id
    with pytest.raises(AssertionError):consume(w,t)
    assert w['store'].count()==9 and w['target'].read_bytes().startswith(b'# stale target')

@pytest.mark.parametrize('case',['missing','changed','reordered','other_record','no_context','other_source','target_drift','other_action'])
def test_rehydration_refusals(qualified_k1,case):
    w=qualified_k1;d=json.loads(w['proof'].read_bytes());kw=w['ticket_args'];t=None
    if case=='missing':w['proof'].unlink()
    elif case=='changed':d['measurements'][0]['observed_value']['tests_results']='PASS'
    elif case=='reordered':d['measurements'].reverse()
    elif case=='other_record':d['decision_record_id']='other'
    elif case=='no_context':t=ACTIVE_EVIDENCE.set(None)
    elif case=='other_source':w['world']['mk']['sandbox'].write_bytes(b'drift')
    elif case=='target_drift':w['target'].write_bytes(b'drift')
    elif case=='other_action':kw['action_id']='other'
    if case in ('changed','reordered','other_record'):w['proof'].write_text(json.dumps(d),encoding='utf-8')
    try:
        with pytest.raises(AssertionError,match='SOVEREIGN_TICKET_PRE_ACTION_BINDING:'):issue(w)
    finally:
        if t is not None:ACTIVE_EVIDENCE.reset(t)
    assert w['store'].count()==9

def test_windows_native_k1_first_transaction(qualified_k1):
    assert os.name=='nt','Windows stable-handle write required'
    w=qualified_k1;v=w['world'];p=w['proposal'];before=w['target'].read_bytes()
    out=GovernedBoundedApply(worktree_head_provider=lambda _:p.base_sha).apply_proposal_governed(p,decision_record_id=v['pre_id'],decision_store_dir=v['dc'],execution_dir=v['ex'],pre_execution_context_dir=v['cx'],repo_root=v['repo'])
    assert out.status=='COMMITTED' and out.disk_written and not out.rolled_back,(out.status,out.kx108_reason,out.error_detail)
    assert w['target'].read_bytes()==p.operations[0].content.encode() and w['target'].read_bytes()!=before
    assert TS.load_consumed_nonces()['kx108-decision-record:'+v['pre_id']]['state']=='COMMITTED'
    assert w['store'].count()==9
    print('K1_NATIVE_TRANSACTION_COMMITTED_LAB_ONLY=True')
