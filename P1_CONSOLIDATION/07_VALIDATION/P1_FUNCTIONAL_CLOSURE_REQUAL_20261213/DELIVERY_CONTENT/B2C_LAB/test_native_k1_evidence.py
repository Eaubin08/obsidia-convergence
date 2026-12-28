"""Native PRE persistence and ticket retranslation, no sidecar or patched binder.
Only the earlier signed test profile exercises the ALLOW path in temporary stores.
"""
import os,json,copy
from pathlib import Path
import pytest
from k1_world import kworld
from fixture_pre import signed_candidate
from periphery.world_calls import sovereign_ticket as ST,ticket_store as TS
from scripts import obsidia_kx108_decision_store as DS
from sigma.tooling.governed_bounded_apply import GovernedBoundedApply

def issue(w):return ST.issue_sovereign_ticket_from_decision_record(w['world']['pre_id'],**w['ticket_args'])
def consume(w,ticket):
    kw=w['ticket_args'];return TS.verify_and_consume_sovereign_ticket(ticket,required_scope='bounded_apply',expected_action_id=kw['action_id'],action_payload=kw['action_payload'],decision_store_dir=kw['decision_store_dir'],target_worktree=kw['target_worktree'],base_sha=kw['base_sha'],approved_scope=kw['approved_scope'],execution_dir=kw['execution_dir'],pre_execution_context_dir=kw['pre_execution_context_dir'],repo_root=kw['repo_root'])
def test_native_record_contains_signed_evidence(kworld):
    w=kworld;r=DS.load_kx108_decision_record(w['world']['pre_id'],w['world']['dc']);assert r==w['record'];assert DS.verify_kx108_decision_record_authenticity(r)==(True,None)
    assert len(r['pre_c132_evidence']['measurements'])==9
    assert 'pre_c132_evidence' in DS._record_bound_fields_for(r)
    assert Path(ST.__file__).resolve().is_relative_to(Path(os.environ['P1_LAB_RUNTIME']).resolve())
    assert ST._assert_pre_action_binding is w['original'] and not (w['root']/'pre_evidence.json').exists()

def test_native_ticket_issue_consume_once(kworld):
    w=kworld;t=issue(w);assert consume(w,t).ticket_id==t.ticket_id
    with pytest.raises(AssertionError):consume(w,t)
    assert w['store'].count()==9 and w['target'].read_bytes().startswith(b'# stale target')

@pytest.mark.parametrize('case',['remove','change','reorder','bindings','replace','rehash'])
def test_signed_evidence_tamper_refused(kworld,case):
    w=kworld;r=copy.deepcopy(w['record']);e=r['pre_c132_evidence']
    if case=='remove':r.pop('pre_c132_evidence')
    elif case=='change' or case=='rehash':e['measurements'][0]['observed_value']['tests_results']='PASS'
    elif case=='reorder':e['measurements'].reverse()
    elif case=='bindings':e['bindings']['proposal_id']='other'
    elif case=='replace':r['pre_c132_evidence']={}
    if case=='rehash':r['decision_record_hash']=DS.compute_kx108_decision_record_hash(r)
    path=w['world']['dc']/(r['decision_record_id']+'.json');path.write_text(json.dumps(r),encoding='utf-8')
    assert not DS.verify_kx108_decision_record_authenticity(r)[0]
    with pytest.raises(AssertionError):issue(w)
    assert w['store'].count()==9 and w['target'].read_bytes().startswith(b'# stale target')

@pytest.mark.parametrize('case',['other_source','target_drift','other_action'])
def test_native_binding_refusal(kworld,case):
    w=kworld
    if case=='other_source':w['world']['mk']['sandbox'].write_bytes(b'drift')
    elif case=='target_drift':w['target'].write_bytes(b'drift')
    else:w['ticket_args']['action_id']='other'
    with pytest.raises(AssertionError):issue(w)
    assert w['store'].count()==9

def test_windows_native_k1_transaction(kworld):
    assert os.name=='nt';w=kworld;v=w['world'];p=w['proposal'];before=w['target'].read_bytes()
    out=GovernedBoundedApply(worktree_head_provider=lambda _:p.base_sha).apply_proposal_governed(p,decision_record_id=v['pre_id'],decision_store_dir=v['dc'],execution_dir=v['ex'],pre_execution_context_dir=v['cx'],repo_root=v['repo'])
    assert out.status=='COMMITTED' and out.disk_written and not out.rolled_back,(out.status,out.kx108_reason,out.error_detail)
    assert w['target'].read_bytes()==p.operations[0].content.encode() and w['target'].read_bytes()!=before
    assert TS.load_consumed_nonces()['kx108-decision-record:'+v['pre_id']]['state']=='COMMITTED'
    assert w['store'].count()==9

# Legacy PRE shape is preserved and the unqualified native Guard remains HOLD.
from test_qualification_pre import world,ProductionGuard,invoke
from sigma import protocols

def test_legacy_pre_hash_and_auth_unchanged(world):
    m=world['m'];kw=world['kw'];tr=m.ADP.translate_pre_execution_evidence_to_tooling_build_state(**kw)
    out=m.DS.run_and_persist_kx108_pre_execution_decision(tr['pre_tooling_build_state_kwargs'],tr['pre_binding_context'],store_dir=world['dec'],execution_dir=kw['execution_dir'],pre_execution_context_dir=kw['pre_execution_context_dir'])
    r=out['record'];assert out['verify_ok'] and out['x108_gate']=='HOLD'
    assert 'pre_c132_evidence' not in r and m.DS._record_bound_fields_for(r)==m.DS._PRE_RECORD_BOUND_FIELDS
    import hashlib
    assert r['decision_record_hash']==hashlib.sha256(json.dumps({k:r.get(k) for k in m.DS._PRE_RECORD_BOUND_FIELDS},sort_keys=True).encode()).hexdigest()

def test_nonserializable_measure_refused_before_kernel(world):
    m=world['m'];kw=world['kw'];tr=m.ADP.translate_pre_execution_evidence_to_tooling_build_state(**kw)
    out=m.DS.run_and_persist_kx108_pre_execution_decision(tr['pre_tooling_build_state_kwargs'],tr['pre_binding_context'],store_dir=world['dec'],execution_dir=kw['execution_dir'],pre_execution_context_dir=kw['pre_execution_context_dir'],rule_measurements=[{'bad':object()}],expected_measurement_bindings={})
    assert out['reason']=='PRE_C132_EVIDENCE_NOT_SERIALIZABLE' and out['kx108_kernel_call_count']==0 and not out['decision_record_persisted']

def test_native_guard_signed_lot_still_hold(world,monkeypatch):
    out=invoke(world,monkeypatch,candidate=False);assert out['x108_gate']=='HOLD' and out['verify_ok']
    assert protocols.GuardX108 is ProductionGuard and len(out['record']['pre_c132_evidence']['measurements'])==9
