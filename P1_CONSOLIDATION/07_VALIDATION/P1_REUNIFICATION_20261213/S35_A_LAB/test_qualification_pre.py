"""One real native PRE call under a versioned *test-only* policy profile.
No mocking the verdict or the attestation return values. Native production
Guard remains unchanged. No target execution, no real ticket or key.
"""
import importlib.util,sys,os,secrets,hashlib
from pathlib import Path
from copy import deepcopy
from dataclasses import replace
from datetime import datetime,timezone
import pytest
from fixture_pre import signed_candidate,native,genesis,digest
from fixture_full import sign_policy
from test_native_pre_lot import load
from s34_measurements import sign_measurement
from s34_qualification_profile import ACTIVE,Qualification,CATALOG,profile_body,phase_inputs
from sigma import protocols
from sigma.guard import GuardX108 as ProductionGuard

@pytest.fixture
def world(tmp_path,signed_candidate,monkeypatch):
    m=load('tests/cli/test_kx108_pre_execution_gate_v0.py')
    work=tmp_path/'worktree';work.mkdir();target=work/'target.py';target.write_bytes(b'old\n')
    before=digest(target.read_bytes());after=digest(b'new\n')
    ctx=m._make_pre_ctx_record(manifest={'execution_worktree_path':str(work),'target_path':'target.py','approved_scope':['target.py'],'source_sha256':after,'target_pre_sha256':before},repository_root=str(tmp_path/'main'))
    env=m._make_envelope(ctx,child={'source_content_sha256':after,'target_pre_sha256':before})
    tc=env['test_contract'];tc['checks']=[m.TC.build_check('target-hash',m.TC.CHECK_TYPE_TARGET_SHA256,target_path='target.py',expected_target_sha256=after)]
    env['test_contract_hash']=m.TC.compute_test_contract_hash(tc);env['execution_authority_hash']=m.E.compute_execution_authority_hash(env)
    ex,cx,dec=(tmp_path/x for x in ('execution','contexts','decisions'))
    m._store_pre_ctx(ctx,cx);m._store_envelope(env,ex);aid=m._store_canonical_approval(env,ex)
    kw=dict(batch_execution_id=env['batch_execution_id'],child_execution_id='child-1',approval_id=aid,execution_dir=ex,pre_execution_context_dir=cx)
    b,state,phase=phase_inputs(kw)
    _,template,root,der,verifier=signed_candidate
    body=deepcopy(template['trust_policy_candidate']);body.pop('policy_authentication')
    body['founder_decision_ids']=[f'D{i}' for i in range(1,9)];body['decision_principles']={k:'LAB-ONLY '+k for k in body['founder_decision_ids']}
    prior=sign_policy({**body,'schema':'OBSIDIA_G4Q_BOOTSTRAP_POLICY_V1','issuers':[],'verifiers':[]},root,der)
    body['s34_qualification_profile']=profile_body(kw,digest(der))
    successor=genesis.prepare_constituent_policy_successor_body(predecessor_envelopes=[prior],successor_source=body,successor_version='2')
    policy=sign_policy(successor['policy_body'],root,der);pin=policy['policy_authentication']['signed_policy_sha256']
    store=native.CandidateSQLiteNonceStore(tmp_path/'replay.sqlite',allowed_root=tmp_path)
    q=Qualification(kw=kw,policy=policy,pin=pin,predecessors=[prior],replay_store=store,lab_root=tmp_path,root_sha=digest(der))
    bindings={'proposal_id':'LAB-PROPOSAL','batch_execution_id':env['batch_execution_id'],'proposal_hash':digest(b'LAB PROPOSAL'),'candidate_patch_hash':after,'scope_hash':native.scope_fingerprint(['target.py'])}
    # Provenance points at actual local artifacts. The synthetic PRE context is
    # still a fixture, not evidence that the host's Git/ACL guards are enforced.
    source=Path(__file__).resolve();prov={'source':str(source),'sha256':digest(source.read_bytes()),'status':'OBSERVED_SOURCE_BYTES',
        'input_evidence_refs':[{'evidence_id':'fixture','source':str(source),'sha256':digest(source.read_bytes())}],
        'proposal_binding':{**bindings,'proposed_touched_files':['target.py']}}
    ctx_binding=dict(execution_authority_hash=b['execution_authority_hash'],pre_context_id=b['pre_execution_context_id'],pre_context_record_hash=b['pre_execution_context_record_hash'])
    def make_rows(value=None,*,pol=None,version=None):
        rows=[]
        for c in CATALOG:
            row=native.RuleMeasurement(rule_id=c.rule_id,rule_version=version or c.version,domain='tooling_build',observed_value=deepcopy(q.expected_value() if value is None else value),producer_id=native.PRODUCER_ID,provenance=deepcopy(prov),**bindings,measured_at=datetime.now(timezone.utc).isoformat(),measure_age_s=0,measure_valid=True,integrity_sha256='').with_integrity().__dict__
            rows.append(sign_measurement(row,template,verifier,policy=pol or policy,context=ctx_binding))
        return rows
    # Load the *candidate* copy of native Guard source. Never replace the
    # original module on disk or change its registry. Candidate code itself
    # calculates the verdict, with a different lab-only qualification profile.
    spec=importlib.util.spec_from_file_location('sigma._s34_qualification_guard',Path(__file__).with_name('qualification_guard.py'))
    candidate=importlib.util.module_from_spec(spec);monkeypatch.setitem(sys.modules,spec.name,candidate);spec.loader.exec_module(candidate)
    key=secrets.token_bytes(32);monkeypatch.setattr(m.DS,'_kernel_key',lambda key_id:key)
    return dict(m=m,q=q,rows=make_rows(),bindings=bindings,dec=dec,kw=kw,make_rows=make_rows,candidate=candidate.GuardX108,store=store,target=target,key=key,ctx=ctx,env=env)

def invoke(w,monkeypatch,rows=None,*,active=True,candidate=True):
    rows=w['rows'] if rows is None else rows;m=w['m'];q=w['q']
    tr=m.ADP.translate_pre_execution_evidence_to_tooling_build_state(**w['kw'],rule_measurements=rows,expected_measurement_bindings=w['bindings'])
    assert tr['status']==m.ADP.STATUS_READY,tr
    monkeypatch.setattr(protocols,'GuardX108',w['candidate'] if candidate else ProductionGuard)
    tok=ACTIVE.set(q if active else None)
    try:
        out=m.DS.run_and_persist_kx108_pre_execution_decision(tr['pre_tooling_build_state_kwargs'],tr['pre_binding_context'],store_dir=w['dec'],execution_dir=w['kw']['execution_dir'],pre_execution_context_dir=w['kw']['pre_execution_context_dir'],rule_measurements=rows,expected_measurement_bindings=w['bindings'],c132_replay_store=w['store'],c132_expected_policy_sha256=q.pin,c132_policy_predecessors=q.predecessors)
    finally:ACTIVE.reset(tok)
    assert out['verify_ok'] is True,out
    assert w['target'].read_bytes()==b'old\n'
    return out

def test_first_candidate_native_pre_allow(world,monkeypatch):
    out=invoke(world,monkeypatch);r=out['record'];raw=r['canonical_envelope']['raw_engine'];channel=raw['rule_measurement_channel']
    assert out['record']['x108_gate']=='ALLOW', (r['reason_code'],channel)
    assert r['reason_code']=='LAB_ONLY_GUARD_ALLOW' and raw['qualification_only'] and raw['production_authority'] is False
    assert channel['status']=='LAB_QUALIFICATION_REVIEW_ONLY' and channel['measurement_count']==9 and len(channel['validation']['results'])==9
    assert all(x['status']=='MEASURED_NO_REFUSAL' for x in channel['validation']['results'])
    assert out['kx108_kernel_call_count']==1 and world['store'].count()==9
    assert r['decision_phase']=='PRE_EXECUTION' and r['decision_authority']=='KX108_ONLY'
    # Actual native record verification with a different key rejects the receipt.
    monkeypatch.setattr(world['m'].DS,'_kernel_key',lambda k:secrets.token_bytes(32))
    assert world['m'].DS.verify_kx108_decision_record_authenticity(r)==(False,'DECISION_RECORD_AUTHENTICATOR_INVALID')
    print('DETACHED_CANDIDATE_PRE_ALLOW=True; PRODUCTION_AUTHORITY=False; TARGET_UNCHANGED=True')

def test_replay_holds(world,monkeypatch):
    assert invoke(world,monkeypatch)['record']['x108_gate']=='ALLOW'
    out=invoke(world,monkeypatch);assert out['x108_gate']=='HOLD' and world['store'].count()==9

@pytest.mark.parametrize('case',['no_profile','production_guard','missing_measure','duplicate_measure','v1_version','tampered_signature','signed_other_state','bad_pin','unsigned_profile','missing_lineage','production_pin','no_lab_root','physical_drift'])
def test_refusal(world,monkeypatch,case):
    q=world['q'];rows=deepcopy(world['rows']);opts={}
    if case=='no_profile':opts['active']=False
    elif case=='production_guard':opts['candidate']=False
    elif case=='missing_measure':rows.pop()
    elif case=='duplicate_measure':rows.append(deepcopy(rows[0]))
    elif case=='v1_version':rows=world['make_rows'](version='1.0-candidate')
    elif case=='tampered_signature':
        b=rows[0]['independent_attestation']['bundle'];sig=b['signature_base64'];b['signature_base64']=('B' if sig[0]=='A' else 'A')+sig[1:];rows[0].pop('integrity_sha256');rows[0]['integrity_sha256']=native._sha256(rows[0])
    elif case=='signed_other_state':
        value=q.expected_value();value['tests_results']='PASS';rows=world['make_rows'](value)
    elif case=='bad_pin':q.pin='0'*64
    elif case=='unsigned_profile':q.policy['s34_qualification_profile']['production_authority']=True
    elif case=='missing_lineage':q.predecessors=[]
    elif case=='production_pin':monkeypatch.setattr(genesis,'PINNED_G4Q_CONSTITUENT_ROOT_SHA256','3482ccfe2d182d89ce7266a25387d0511c6c8e22ff9623ef2c04ca1cfa65e7a2')
    elif case=='no_lab_root':monkeypatch.delenv('S34_D_LAB_ROOT')
    elif case=='physical_drift':
        # Do not call invoke's unchanged-byte check until original bytes restored.
        world['target'].write_bytes(b'drift\n')
        try:assert not q.ready(world['candidate'](c132_replay_store=world['store'],c132_expected_policy_sha256=q.pin,c132_policy_predecessors=q.predecessors))
        finally:world['target'].write_bytes(b'old\n')
        return
    out=invoke(world,monkeypatch,rows,**opts);assert out['x108_gate']!='ALLOW', (case,out)
    assert out['record']['canonical_envelope']['ticket_required'] is False
