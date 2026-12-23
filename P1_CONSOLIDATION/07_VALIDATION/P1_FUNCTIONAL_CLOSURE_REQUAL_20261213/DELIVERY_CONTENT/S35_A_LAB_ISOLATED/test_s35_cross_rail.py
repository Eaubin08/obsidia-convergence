"""Single shared native ticket store; no global or restored-store claim."""
import pytest
from fixture_pre import signed_candidate
from test_c2_recovery import rw,prepare
from c2_recovery_candidate import ST,TS,K
from k1_evidence import ACTIVE_EVIDENCE
import ticket_candidate

def issue_consume(r,mp):
    kw=r.ticket_args
    with mp.context() as m:
        m.setattr(ST,'_assert_pre_action_binding',ticket_candidate._assert_pre_action_binding)
        tok=ACTIVE_EVIDENCE.set((r.root,r.proof,r.w['pre_id']))
        try:
            t=ST.issue_sovereign_ticket_from_decision_record(r.w['pre_id'],**kw)
            return TS.verify_and_consume_sovereign_ticket(t,required_scope='bounded_apply',expected_action_id=r.pid,action_payload=kw['action_payload'],decision_store_dir=kw['decision_store_dir'],target_worktree=kw['target_worktree'],base_sha=kw['base_sha'],approved_scope=kw['approved_scope'],execution_dir=kw['execution_dir'],pre_execution_context_dir=kw['pre_execution_context_dir'],repo_root=kw['repo_root'])
        finally:ACTIVE_EVIDENCE.reset(tok)

def assert_second_refused(before):
    after=TS.load_consumed_nonces()
    assert all(after.get(k)==v for k,v in before.items())
    new=[v for k,v in after.items() if k not in before]
    assert len(new)==1 and new[0]['state']=='FAILED' and new[0]['reason']=='DECISION_ALREADY_USED'

def test_c2_reservation_blocks_second_k1_ticket(rw,monkeypatch):
    w,r=rw;prepare(w,r)
    before=TS.load_consumed_nonces()
    with pytest.raises(AssertionError):issue_consume(r,monkeypatch)
    assert_second_refused(before)
    assert w['store'].count()==9
    assert K._k1_wal_current_state(r.data)=='PREPARED' and w['target_abs'].read_bytes()==w['old']

def test_k1_reservation_blocks_c2_prepare(rw,monkeypatch):
    w,r=rw;t=issue_consume(r,monkeypatch);before=TS.load_consumed_nonces()
    with pytest.raises(AssertionError):prepare(w,r)
    assert_second_refused(before)
    assert w['store'].count()==9
    assert before['kx108-decision-record:'+w['pre_id']]['ticket_id']==t.ticket_id
    assert r.wal is None and w['target_abs'].read_bytes()==w['old']
