"""Component tests: simulated sovereign boundary, real native JSONL primitives.
No sovereign ALLOW issued, no production keys or stores, no physical C2 ACT.
"""
import ast
import hashlib
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from concurrent.futures import ThreadPoolExecutor
import threading
import pytest

ROOT = Path(os.environ['B2H1_RUNTIME']).resolve(strict=True)
sys.path[:0] = [str(ROOT/'scripts'), str(ROOT)]
import obsidia_governed_apply_v0 as C
import obsidia_governed_write_capability_v1 as W
from periphery.world_calls import ticket_store as TS, sovereign_ticket as ST
from sigma.tooling import governed_bounded_apply as G

@pytest.fixture
def rig(tmp_path, monkeypatch):
    root = tmp_path.resolve()
    dirs = {n: root/n for n in ('work','repo','exec','decisions','context','store')}
    for p in dirs.values(): p.mkdir()
    ledger = dirs['store']/'nonces.jsonl'
    monkeypatch.setattr(TS, '_DEFAULT_CONSUMED_STORE', str(ledger))
    pre = {'decision_record_id':'test-component-pre', 'decision_record_hash':'test-hash', 'pre_c132_evidence':{'bindings':{'proposal_id':'component-proposal'}}}
    data = b'VALUE = 108\n'
    args = dict(pre=pre,pctx={'repository_root':str(dirs['repo']),'base_sha':'a'*40},child={'target_path':'test.py','source_content_sha256':hashlib.sha256(data).hexdigest()},src_bytes=data,root=dirs['work'],execution_dir=dirs['exec'],kx108_decision_dir=dirs['decisions'],pre_execution_context_dir=dirs['context'],derived_authority_context=None)
    calls=[]
    monkeypatch.setattr(ST,'require_persistent_kernel_keys',lambda keys: None)
    monkeypatch.setattr(C._DS,'load_kx108_decision_record',lambda *a: pre.copy())
    monkeypatch.setattr(C._DS,'verify_kx108_decision_record_authenticity',lambda *a:(True,'SIMULATED_BOUNDARY'))
    def issue(rid, **kw):
        calls.append(('issue',rid,kw))
        return SimpleNamespace(ticket_id='component-ticket',nonce='component-nonce')
    def consume(ticket, **kw):
        calls.append(('consume',kw))
        for nonce in (ticket.nonce,'kx108-decision-record:'+pre['decision_record_id']):
            if not TS.reserve_ticket_nonce(nonce,ticket.ticket_id): raise PermissionError('COMPONENT_REPLAY')
            TS.commit_ticket_nonce(nonce,ticket.ticket_id)
        return ticket
    monkeypatch.setattr(ST,'issue_sovereign_ticket_from_decision_record',issue)
    monkeypatch.setattr(TS,'verify_and_consume_sovereign_ticket',consume)
    return SimpleNamespace(args=args,ledger=ledger,calls=calls,dirs=dirs,pre=pre)

def reserve(r): return C._reserve_c2_shared_pre(**r.args)

def test_claim_and_payload(rig):
    claim=reserve(rig)
    assert claim['ledger_path']==str(rig.ledger)
    rows=TS.load_consumed_nonces()
    assert len(rows)==2 and all(r['state']=='COMMITTED' for r in rows.values())
    assert rig.calls[0][2]['action_payload']==[{'path':'test.py','content':'VALUE = 108\n','type':'WRITE'}]
    assert rig.calls[1][1]['expected_action_id']=='component-proposal'
    assert not (rig.dirs['work']/'test.py').exists()

def test_replay(rig):
    reserve(rig); old=rig.ledger.read_bytes()
    with pytest.raises(PermissionError,match='ALREADY_USED'): reserve(rig)
    assert rig.ledger.read_bytes()==old

@pytest.mark.parametrize('state',['RESERVED','COMMITTED','FAILED'])
def test_existing_marker(rig,state):
    rig.ledger.write_text(json.dumps({'nonce':'kx108-decision-record:'+rig.pre['decision_record_id'],'ticket_id':'prior','state':state})+'\n')
    with pytest.raises(PermissionError,match='ALREADY_USED'): reserve(rig)
    assert not rig.calls

@pytest.mark.parametrize('row',['{bad','[]','{}','{"nonce":"n","ticket_id":"t","state":"BAD"}'])
def test_malformed(rig,row):
    rig.ledger.write_text(row+'\n')
    with pytest.raises((ValueError,PermissionError)): reserve(rig)
    assert not rig.calls

def test_source_drift(rig):
    rig.args['src_bytes']=b'changed'
    with pytest.raises(PermissionError,match='SOURCE_DRIFT'): reserve(rig)
    assert not rig.calls and not rig.ledger.exists()

def test_auth_refusal(rig,monkeypatch):
    monkeypatch.setattr(C._DS,'verify_kx108_decision_record_authenticity',lambda *a:(False,'denied'))
    with pytest.raises(PermissionError,match='PRE_AUTH_INVALID'): reserve(rig)
    assert not rig.calls and not rig.ledger.exists()

def test_hash_drift(rig,monkeypatch):
    monkeypatch.setattr(C._DS,'load_kx108_decision_record',lambda *a:dict(rig.pre,decision_record_hash='different'))
    with pytest.raises(PermissionError,match='PRE_AUTH_INVALID'): reserve(rig)
    assert not rig.calls

def test_key_failure(rig,monkeypatch):
    def denied(*a): raise PermissionError('KEY_UNAVAILABLE')
    monkeypatch.setattr(ST,'require_persistent_kernel_keys',denied)
    with pytest.raises(PermissionError,match='KEY_UNAVAILABLE'): reserve(rig)
    assert not rig.calls

def test_derived_context_forwarded(rig):
    ctx={'mission_id':'component-only','authority_lock_root':'test-only'}
    rig.args['derived_authority_context']=ctx
    reserve(rig)
    assert rig.calls[0][2]['derived_authority_context'] is ctx
    assert rig.calls[1][1]['derived_authority_context'] is ctx

def test_overlap(rig,monkeypatch):
    monkeypatch.setattr(TS,'_DEFAULT_CONSUMED_STORE',str(rig.dirs['work']/'nonces.jsonl'))
    with pytest.raises(PermissionError,match='OVERLAPS'): reserve(rig)
    assert not rig.calls

def test_replacement(rig,monkeypatch):
    rig.ledger.write_text('')
    consume=TS.verify_and_consume_sovereign_ticket
    def replace(*a,**kw):
        ticket=consume(*a,**kw)
        data=rig.ledger.read_bytes(); rig.ledger.rename(rig.ledger.with_suffix('.old')); rig.ledger.write_bytes(data)
        return ticket
    monkeypatch.setattr(TS,'verify_and_consume_sovereign_ticket',replace)
    with pytest.raises(PermissionError,match='REPLACED'): reserve(rig)

def test_metadata_failure_burns_marker(rig,monkeypatch):
    def fail(*a): raise OSError('component flush fault')
    monkeypatch.setattr(G,'_k1_wal_flush_metadata_parents',fail)
    with pytest.raises(OSError): reserve(rig)
    assert TS.load_consumed_nonces()['kx108-decision-record:'+rig.pre['decision_record_id']]['state']=='COMMITTED'
    with pytest.raises(PermissionError,match='ALREADY_USED'): reserve(rig)

def test_concurrent_native_marker(rig):
    barrier=threading.Barrier(3)
    def rail(i):
        barrier.wait(timeout=5)
        return TS.reserve_ticket_nonce('kx108-decision-record:component-race',str(i))
    with ThreadPoolExecutor(max_workers=3) as pool:
        assert sum(pool.map(rail,range(3)))==1

def test_both_mutation_sites_ordered():
    tree=ast.parse(Path(C.__file__).read_text(encoding='utf-8'))
    f=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='run_governed_content_apply')
    pairs=[]
    for n in ast.walk(f):
        if isinstance(n,ast.Try):
            for i,stmt in enumerate(n.body[:-1]):
                if isinstance(stmt,ast.Try) and isinstance(n.body[i+1],ast.Try):
                    def names(x): return {c.func.id for c in ast.walk(x) if isinstance(c,ast.Call) and isinstance(c.func,ast.Name)}
                    if '_reserve_c2_shared_pre' in names(stmt) and '_governed_inline_atomic_replace' in names(n.body[i+1]): pairs.append(stmt)
    # Direct branch uses adjacent tries at function/if body, not necessarily try body.
    pairs=[]
    for n in ast.walk(f):
        for field in ('body','orelse'):
            body=getattr(n,field,[])
            if not isinstance(body,list): continue
            for a,b in zip(body,body[1:]):
                if not isinstance(a,ast.Try) or not isinstance(b,ast.Try): continue
                def names(x): return {c.func.id for c in ast.walk(x) if isinstance(c,ast.Call) and isinstance(c.func,ast.Name)}
                if '_reserve_c2_shared_pre' in names(a) and '_governed_inline_atomic_replace' in names(b):
                    assert any(isinstance(x,ast.Return) for h in a.handlers for x in ast.walk(h)); pairs.append(a)
    assert len(pairs)==2

def test_file_flush_failure(rig,monkeypatch):
    original = C.os.fsync
    count = 0
    def fail(*a):
        nonlocal count
        count += 1
        if count == 5: raise OSError('component fsync fault')
        return original(*a)
    monkeypatch.setattr(C.os,'fsync',fail)
    with pytest.raises(OSError,match='fsync fault'): reserve(rig)
    assert TS.load_consumed_nonces()['kx108-decision-record:'+rig.pre['decision_record_id']]['state']=='COMMITTED'
    with pytest.raises(PermissionError,match='ALREADY_USED'): reserve(rig)

def test_marker_tamper_after_consume(rig,monkeypatch):
    consume=TS.verify_and_consume_sovereign_ticket
    def corrupt(*a,**kw):
        ticket=consume(*a,**kw)
        TS.fail_ticket_nonce('kx108-decision-record:'+rig.pre['decision_record_id'],ticket.ticket_id)
        return ticket
    monkeypatch.setattr(TS,'verify_and_consume_sovereign_ticket',corrupt)
    with pytest.raises(PermissionError,match='CLAIM_MISSING'): reserve(rig)

def test_consumer_denial(rig,monkeypatch):
    def refuse(*a,**kw): raise AssertionError('component sovereign denial')
    monkeypatch.setattr(TS,'verify_and_consume_sovereign_ticket',refuse)
    with pytest.raises(AssertionError,match='sovereign denial'): reserve(rig)
    assert not rig.ledger.exists()
