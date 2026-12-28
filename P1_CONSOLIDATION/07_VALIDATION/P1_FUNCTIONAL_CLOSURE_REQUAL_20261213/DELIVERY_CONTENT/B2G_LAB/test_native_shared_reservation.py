"""Writer and K1 consume one genuine native decision marker in the same store."""
import os,json,hashlib
from pathlib import Path
import pytest
from test_native_writer_binding import writer_world, reservation, submit, journal, unchanged, C
from k1_world import kworld
from fixture_pre import signed_candidate
from test_native_k1_evidence import issue,consume
from periphery.world_calls import ticket_store as TS
from sigma.tooling import governed_bounded_apply as K

def marker(f):
    return 'kx108-decision-record:'+f[1].kx108_pre_decision_record_id

def ledger():return Path(TS._DEFAULT_CONSUMED_STORE)

def test_writer_claim_blocks_native_k1(writer_world):
    w,c,args,msg=writer_world;t=issue(w)
    assert reservation(writer_world)['ok']
    claim=C._read_journal(journal(writer_world),c)['shared_claim']
    assert TS.load_consumed_nonces()[marker(writer_world)]['ticket_id']==claim['ticket_id']
    with pytest.raises(AssertionError,match='DECISION_ALREADY_USED'):consume(w,t)
    assert TS.load_consumed_nonces()[marker(writer_world)]['ticket_id']==claim['ticket_id']
    unchanged(writer_world);assert w['store'].count()==9

def test_native_k1_claim_blocks_writer(writer_world):
    w,c,args,msg=writer_world;t=issue(w);consume(w,t)
    before=ledger().read_bytes();r=reservation(writer_world)
    assert not r['ok'] and not journal(writer_world).exists() and ledger().read_bytes()==before
    unchanged(writer_world);assert w['store'].count()==9

def test_writer_second_directory_does_not_restore_authority(writer_world):
    w,c,args,msg=writer_world;assert reservation(writer_world)['ok']
    other=w['root']/'other-journal';other.mkdir();assert not reservation(writer_world,journal_dir=other)['ok'];assert not list(other.iterdir())
    journal(writer_world).unlink();assert not reservation(writer_world)['ok'];unchanged(writer_world)

@pytest.mark.parametrize('case',['missing','identity','wrong_owner','bad_state','torn','alternate_default'])
def test_pending_requires_original_shared_claim(writer_world,case,monkeypatch):
    w,c,args,msg=writer_world;assert reservation(writer_world)['ok'];j=args['journal_dir']
    assert C.transition_capability_state(c.kx108_pre_decision_record_id,C.STATE_WRITTEN_PENDING_COMMIT,j,expected_capability=c)['ok']
    p=ledger();data=p.read_bytes()
    if case=='missing':p.unlink()
    elif case=='identity':other=p.with_name('replacement.jsonl');other.write_bytes(data);os.replace(other,p)
    elif case in ('wrong_owner','bad_state'):
        row=TS.load_consumed_nonces()[marker(writer_world)].copy()
        if case=='wrong_owner':row['ticket_id']='different-ticket'
        else:row['state']='FAILED'
        with p.open('a',encoding='utf-8') as f:f.write(json.dumps(row)+'\n')
    elif case=='torn':
        with p.open('ab') as f:f.write(b'{')
    else:
        other=p.with_name('alternate.jsonl');other.write_bytes(data);monkeypatch.setattr(TS,'_DEFAULT_CONSUMED_STORE',str(other))
    assert not C.review_pending_capability(c,j,args['allowed_target_root']);unchanged(writer_world)
    assert not C.transition_capability_state(c.kx108_pre_decision_record_id,C.STATE_COMMITTED,j,expected_capability=c)['ok']

@pytest.mark.parametrize('case',['malformed','failed_marker','reserved_marker','hardlink','overlap'])
def test_invalid_shared_store_refuses_before_local_reserve(writer_world,case,monkeypatch):
    w,c,args,msg=writer_world;p=ledger()
    if case=='malformed':p.write_text('{')
    elif case in ('failed_marker','reserved_marker'):
        p.write_text(json.dumps({'nonce':marker(writer_world),'ticket_id':'old','state':'FAILED' if case=='failed_marker' else 'RESERVED'})+'\n')
    elif case=='hardlink':p.write_text('');os.link(p,p.with_name('alias.jsonl'))
    else:p=args['allowed_target_root']/'nonces.jsonl';monkeypatch.setattr(TS,'_DEFAULT_CONSUMED_STORE',str(p))
    assert not reservation(writer_world)['ok'];assert not journal(writer_world).exists();unchanged(writer_world)

def test_failed_local_journal_burns_shared_claim(writer_world,monkeypatch):
    w,c,args,msg=writer_world;t=issue(w)
    def fail(*a,**k):raise OSError('injected local journal failure')
    monkeypatch.setattr(C,'_atomic_write_json_fsync',fail)
    assert not reservation(writer_world)['ok'];assert not journal(writer_world).exists()
    assert TS.load_consumed_nonces()[marker(writer_world)]['state']=='COMMITTED'
    with pytest.raises(AssertionError,match='DECISION_ALREADY_USED'):consume(w,t)
    assert not reservation(writer_world)['ok'];unchanged(writer_world)

def test_shared_flush_failure_prevents_writer_action(writer_world,monkeypatch):
    w,c,args,msg=writer_world;t=issue(w)
    def fail(path):raise OSError('injected ledger metadata flush failure')
    monkeypatch.setattr(K,'_k1_wal_flush_metadata_parents',fail)
    r=submit(writer_world,execute_bounded_write=True,source_bytes=w['world']['mk']['sandbox'].read_bytes())
    assert r['status']=='WRITER_HOLD' and r['mutated'] is False
    assert not journal(writer_world).exists();unchanged(writer_world)
    assert TS.load_consumed_nonces()[marker(writer_world)]['state']=='COMMITTED'
    with pytest.raises(AssertionError,match='DECISION_ALREADY_USED'):consume(w,t)

def test_writer_k1_concurrent_claim_has_one_winner(writer_world,monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    w,c,args,msg=writer_world;t=issue(w);barrier=Barrier(2)
    native=TS.verify_and_consume_sovereign_ticket
    def synchronized(*a,**kw):
        barrier.wait(timeout=10)
        return native(*a,**kw)
    monkeypatch.setattr(TS,'verify_and_consume_sovereign_ticket',synchronized)
    def k1():
        try:consume(w,t);return True
        except AssertionError as exc:
            assert 'DECISION_ALREADY_USED' in str(exc);return False
    with ThreadPoolExecutor(max_workers=2) as pool:
        a=pool.submit(reservation,writer_world);b=pool.submit(k1)
        writer=a.result(timeout=30)['ok'];k=b.result(timeout=30)
    assert writer!=k
    winner=TS.load_consumed_nonces()[marker(writer_world)]
    assert winner['state']=='COMMITTED'
    if writer:assert winner['ticket_id']==C._read_journal(journal(writer_world),c)['shared_claim']['ticket_id']
    else:assert winner['ticket_id']==t.ticket_id and not journal(writer_world).exists()
    unchanged(writer_world);assert w['store'].count()==9
