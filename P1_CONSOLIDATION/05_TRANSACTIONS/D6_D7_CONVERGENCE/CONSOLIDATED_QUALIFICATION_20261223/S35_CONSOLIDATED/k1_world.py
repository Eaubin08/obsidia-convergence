"""Fixture with native PRE, canonical source/target, real key provenance in
process environment. No mock verdict, receipt, physical write, or nonce.
Historical test head provider and modeled host facts remain fixtures.
"""
import importlib.util,sys,json,hashlib,os
from pathlib import Path
from copy import deepcopy
from datetime import datetime,timezone
import pytest
from fixture_pre import signed_candidate,native,genesis,digest
from fixture_full import sign_policy
from test_native_pre_lot import load
from s34_measurements import sign_measurement
from s34_qualification_profile import ACTIVE,Qualification,CATALOG,profile_body,phase_inputs
from k1_evidence import ACTIVE_EVIDENCE
from sigma import protocols
from periphery.world_calls import sovereign_ticket as ST,ticket_store as TS
from sigma.tooling.governed_bounded_apply import PatchProposal,PatchOperation

@pytest.fixture
def kworld(tmp_path,signed_candidate,monkeypatch):
    m=load('tests/cli/test_kx108_pre_execution_gate_v0.py')
    repo=tmp_path/'iso_repo';work=repo/'wt';rel='periphery/xdomain/c2_target_v0.py';pid='prop-c2-001';old=b'# stale target\nVALUE = 0\n';new=b'# governed remediation content C2\nVALUE = 108\n'
    source=repo/'_PATCH_PROPOSALS'/pid/'sandbox'/rel;target=work/rel
    for p,data in ((source,new),(target,old)):
        p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
    before,after=digest(old),digest(new);src=source.relative_to(repo).as_posix()
    cid='child-'+digest('|'.join((pid,rel,after)).encode())[:24]
    ctx=m._make_pre_ctx_record(manifest={'repository_identity':str(repo),'source_repository_identity':str(repo),'execution_worktree_path':str(work),'target_path':rel,'approved_scope':[rel],'source_kind':'FILESYSTEM_FILE','source_path':src,'source_sha256':after,'target_pre_sha256':before},repository_root=str(repo))
    env=m._make_envelope(ctx,child={'child_execution_id':cid,'source_kind':'FILESYSTEM_FILE','source_path':src,'source_content_sha256':after,'target_pre_sha256':before,'source_repository_identity':str(repo),'operation_type':'UPDATE_TARGET_FROM_SOURCE'})
    tc=env['test_contract'];tc['checks']=[m.TC.build_check('target-hash',m.TC.CHECK_TYPE_TARGET_SHA256,target_path=rel,expected_target_sha256=after)]
    env['test_contract_hash']=m.TC.compute_test_contract_hash(tc);env['execution_authority_hash']=m.E.compute_execution_authority_hash(env)
    ex,cx,dec=(tmp_path/x for x in ('ex','cx','dc'))
    m._store_pre_ctx(ctx,cx);m._store_envelope(env,ex);aid=m._store_canonical_approval(env,ex)
    kw=dict(batch_execution_id=env['batch_execution_id'],child_execution_id=cid,approval_id=aid,execution_dir=ex,pre_execution_context_dir=cx)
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
    proposal=PatchProposal(proposal_id=pid,base_sha='a'*40,target_worktree=str(work),approved_scope=[rel],operations=[PatchOperation(rel,new.decode(),'WRITE')])
    bindings={'proposal_id':pid,'batch_execution_id':env['batch_execution_id'],'proposal_hash':digest(b'D3 LAB PROPOSAL'),'candidate_patch_hash':proposal.patch_hash,'scope_hash':native.scope_fingerprint([rel])}
    evidence=Path(__file__).resolve();prov={'source':str(evidence),'sha256':digest(evidence.read_bytes()),'status':'OBSERVED_SOURCE_BYTES','input_evidence_refs':[{'evidence_id':'fixture','source':str(evidence),'sha256':digest(evidence.read_bytes())}],'proposal_binding':{**bindings,'proposed_touched_files':[rel]}}
    ctx_binding=dict(execution_authority_hash=b['execution_authority_hash'],pre_context_id=b['pre_execution_context_id'],pre_context_record_hash=b['pre_execution_context_record_hash'])
    rows=[]
    for c in CATALOG:
        row=native.RuleMeasurement(rule_id=c.rule_id,rule_version=c.version,domain='tooling_build',observed_value=q.expected_value(),producer_id=native.PRODUCER_ID,provenance=deepcopy(prov),**bindings,measured_at=datetime.now(timezone.utc).isoformat(),measure_age_s=0,measure_valid=True,integrity_sha256='').with_integrity().__dict__
        rows.append(sign_measurement(row,template,verifier,policy=policy,context=ctx_binding))
    spec=importlib.util.spec_from_file_location('sigma._s34_d3_guard',Path(__file__).with_name('qualification_guard.py'))
    candidate=importlib.util.module_from_spec(spec);monkeypatch.setitem(sys.modules,spec.name,candidate);spec.loader.exec_module(candidate)
    tr=m.ADP.translate_pre_execution_evidence_to_tooling_build_state(**kw,rule_measurements=rows,expected_measurement_bindings=bindings)
    assert tr['status']==m.ADP.STATUS_READY,tr
    # Do NOT patch _kernel_key: native K1 must observe the same configured
    # per-run key used to authenticate PRE (or the historical no-key fixture).
    monkeypatch.setattr(TS,'_DEFAULT_STORE',str(tmp_path/'tickets.jsonl'));monkeypatch.setattr(TS,'_DEFAULT_CONSUMED_STORE',str(tmp_path/'nonces.jsonl'))
    with monkeypatch.context() as patch:
        patch.setattr(protocols,'GuardX108',candidate.GuardX108)
        tok=ACTIVE.set(q)
        try:out=m.DS.run_and_persist_kx108_pre_execution_decision(tr['pre_tooling_build_state_kwargs'],tr['pre_binding_context'],store_dir=dec,execution_dir=ex,pre_execution_context_dir=cx,rule_measurements=rows,expected_measurement_bindings=bindings,c132_replay_store=store,c132_expected_policy_sha256=pin,c132_policy_predecessors=[prior])
        finally:ACTIVE.reset(tok)
    assert out['verify_ok'] and out['x108_gate']=='ALLOW',out
    r=out['record'];assert r['canonical_envelope']['raw_engine']['production_authority'] is False
    assert target.read_bytes()==old and store.count()==9
    proof=tmp_path/'pre_evidence.json';proof.write_text(json.dumps({'schema':'P1_S34_D3_PRE_EVIDENCE_V1','decision_record_id':r['decision_record_id'],'decision_record_hash':r['decision_record_hash'],'execution_dir':str(ex.resolve()),'context_dir':str(cx.resolve()),'measurements':rows,'bindings':bindings}),encoding='utf-8')
    ticket_args=dict(action_id=pid,scope='bounded_apply',input_hash=proposal.patch_hash,action_hash=digest(f'{work}:{proposal.base_sha}'.encode()),action_payload=proposal.raw_payload,target_worktree=str(work),base_sha=proposal.base_sha,approved_scope=[rel],execution_dir=ex,pre_execution_context_dir=cx,decision_store_dir=dec,repo_root=repo,world_call_class='GOVERNED_WRITE')
    world=dict(mk={'sandbox':source,'proposal_id':pid,'repo':repo},repo=repo,child=env['children'][0],env=env,contract=tc,approval_id=aid,pre_id=r['decision_record_id'],target_abs=repo/rel,sha_A=before,sha_B=after,ex=ex,cx=cx,dc=dec)
    return dict(world=world,target=target,proposal=proposal,ticket_args=ticket_args,proof=proof,root=tmp_path,store=store,record=r,original=ST._assert_pre_action_binding)

@pytest.fixture
def qualified_k1(kworld,monkeypatch):
    import ticket_candidate
    w=kworld
    tok=ACTIVE_EVIDENCE.set((w['root'],w['proof'],w['world']['pre_id']))
    monkeypatch.setattr(ST,'_assert_pre_action_binding',ticket_candidate._assert_pre_action_binding)
    try:yield w
    finally:ACTIVE_EVIDENCE.reset(tok)
