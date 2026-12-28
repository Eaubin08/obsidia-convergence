import os, sys, json, time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import pytest
sys.path.insert(0, os.environ['B2H1_RUNTIME'])
from periphery.world_calls import ticket_store as T

@pytest.fixture
def ledger(tmp_path): return str(tmp_path/'ledger.jsonl')

@pytest.mark.parametrize('state',['RESERVED','COMMITTED','FAILED'])
def test_no_reuse(ledger,state):
    assert T.reserve_ticket_nonce('n','a',ledger)
    if state=='COMMITTED': T.commit_ticket_nonce('n','a',ledger)
    if state=='FAILED': T.fail_ticket_nonce('n','a',store_path=ledger)
    before=Path(ledger).read_bytes()
    assert not T.reserve_ticket_nonce('n','b',ledger)
    assert Path(ledger).read_bytes()==before

@pytest.mark.parametrize('bad',[b'{bad\n',b'[]\n',b'{}\n',b'\n',b'{"nonce":"n","ticket_id":"t","state":"RESERVED"}',b'{"nonce":"n","ticket_id":"t","state":"COMMITTED"}\n'])
def test_invalid_history(ledger,bad):
    Path(ledger).write_bytes(bad)
    with pytest.raises(ValueError): T.reserve_ticket_nonce('new','t',ledger)
    assert Path(ledger).read_bytes()==bad
    assert Path(ledger+'.lock').exists()

@pytest.mark.parametrize('second',[('b','COMMITTED'),('a','RESERVED'),('a','BAD')])
def test_invalid_transition(ledger,second):
    T.reserve_ticket_nonce('n','a',ledger)
    with open(ledger,'a') as f: f.write(json.dumps(dict(nonce='n',ticket_id=second[0],state=second[1]))+'\n')
    with pytest.raises(ValueError): T.load_consumed_nonces(ledger)

def test_commit_owner(ledger):
    T.reserve_ticket_nonce('n','a',ledger)
    before=Path(ledger).read_bytes()
    with pytest.raises(ValueError,match='OWNER'): T.commit_ticket_nonce('n','b',ledger)
    assert Path(ledger).read_bytes()==before

def test_failed_after_commit(ledger):
    T.reserve_ticket_nonce('n','a',ledger); T.commit_ticket_nonce('n','a',ledger)
    T.fail_ticket_nonce('n','a',store_path=ledger)
    assert T.load_consumed_nonces(ledger)['n']['state']=='FAILED'
    assert not T.reserve_ticket_nonce('n','a',ledger)

def test_old_lock_not_removed(ledger):
    path=Path(ledger+'.lock'); path.write_text('held'); os.utime(path,(time.time()-30,)*2)
    with pytest.raises(TimeoutError):
        with T.FileLock(str(path),timeout_s=.03): pytest.fail('acquired held lock')
    assert path.read_text()=='held'

def test_concurrent(ledger):
    with ThreadPoolExecutor(max_workers=8) as pool:
        assert sum(pool.map(lambda i:T.reserve_ticket_nonce('n',str(i),ledger),range(8)))==1

def test_early_flush_failure(ledger,monkeypatch):
    def fail(*a): raise OSError('injected flush')
    monkeypatch.setattr(T.os,'fsync',fail)
    with pytest.raises(OSError,match='injected flush'): T.reserve_ticket_nonce('n','a',ledger)
    assert Path(ledger+'.lock').exists()
    with pytest.raises(TimeoutError):
        with T.FileLock(ledger+'.lock',timeout_s=.03): pytest.fail('acquired poisoned lock')

def test_hardlink_rejected(ledger):
    Path(ledger).touch(); os.link(ledger,ledger+'.alias')
    with pytest.raises(PermissionError): T.reserve_ticket_nonce('n','a',ledger)
