"""Fixture with native PRE, canonical source/target, real key provenance in
process environment. No mock verdict, receipt, physical write, or nonce.
Host isolation and proposal provenance remain laboratory fixtures. Optional bridge mode calls the native proposal reader.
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
from sigma import protocols

def make_world(tmp_path,signed_candidate,monkeypatch,*,failing_contract=False,target_bytes=None,src_bytes=None,use_bridge=False,recovery_profile=False):
    import subprocess
    lab=Path(os.environ['S34_D_LAB_ROOT']).resolve(strict=True)
    if lab not in Path(tmp_path).resolve().parents:raise ValueError('C2_FIXTURE_OUTSIDE_LAB')
    import obsidia_governed_apply_v0 as GA
    # The current shared K1/C2 ledger contract requires an existing, literal
    # parent directory. Keep both stores inside this per-test laboratory root.
    from periphery.world_calls import ticket_store as TS
    native_audit=tmp_path/'native-audit'; native_audit.mkdir(parents=True,exist_ok=True)
    monkeypatch.setattr(TS,'_DEFAULT_STORE',str(native_audit/'sovereign_tickets.jsonl'))
    monkeypatch.setattr(TS,'_DEFAULT_CONSUMED_STORE',str(native_audit/'consumed_nonces.jsonl'))
    m=load('tests/cli/test_kx108_pre_execution_gate_v0.py')
    m.GA=GA
    old=b'# stale target\nVALUE = 0\n' if target_bytes is None else target_bytes
    new=b'# governed remediation content C2\nVALUE = 108\n' if src_bytes is None else src_bytes
    repo=tmp_path/'iso_repo';rel='periphery/xdomain/c2_target_v0.py';pid='prop-c2-001'
    source=repo/'_PATCH_PROPOSALS'/pid/'sandbox'/rel;target=repo/rel
    for p,data in ((target,old),(source,new)):
        p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
    def git(*args):
        r=subprocess.run(['git',*args],cwd=repo,capture_output=True,text=True,check=True);return r.stdout.strip()
    hooks=tmp_path/'empty-hooks';hooks.mkdir();git('init','-q','--template=');git('config','core.hooksPath',str(hooks));git('config','core.autocrlf','false');git('-c','user.name=LAB','-c','user.email=lab@example.invalid','add',rel);git('-c','user.name=LAB','-c','user.email=lab@example.invalid','commit','-qm','seed temporary target')
    base=git('rev-parse','HEAD');src=source.relative_to(repo).as_posix();before,after=digest(old),digest(new)
    ctx=m._make_pre_ctx_record(manifest={'repository_identity':str(repo),'source_repository_identity':str(repo),'execution_worktree_path':str(repo),'target_path':rel,'approved_scope':[rel],'source_kind':'FILESYSTEM_FILE','source_path':src,'source_sha256':after,'target_pre_sha256':before,'base_sha':base},repository_root=str(repo))
    # Current sovereign-ticket PRE binding derives the child identity from
    # action, target and content; legacy fixtures used a synthetic child-1.
    cid='child-'+digest('|'.join((pid,rel,after)).encode())[:24]
    env=m._make_envelope(ctx,batch_id=None,batch_hash=None,candidate_scope_hash=None,child={'child_execution_id':cid,'source_kind':'FILESYSTEM_FILE','source_path':src,'source_content_sha256':after,'source_hash':after[:16],'target_pre_hash':before[:16],'target_pre_sha256':before,'source_repository_identity':str(repo),'operation_type':'UPDATE_TARGET_FROM_SOURCE'})
    if use_bridge:
        import obsidia_family_wiring_apply_bridge_v0 as BRIDGE
        pdir=repo/'_PATCH_PROPOSALS';proposal=pdir/pid/'proposal.json'
        proposal.write_text(json.dumps({'proposal_id':pid,'session_id':'sess-c2','base_sha':base,'worktree':str(repo),'objective':'C2 detached bridge qualification','status':'AWAITING_HUMAN_APPROVED_WRITE','patches':[{'path':rel,'action':'REPLACE','sandbox_path':str(source)}]}),encoding='utf-8')
        br=BRIDGE.build_child_execution_from_obsidure_proposal(proposal_id=pid,session_id='sess-c2',base_sha=base,worktree=str(repo),approved_scope=[rel],proposals_dir=pdir,repo_root=repo)
        assert br['status']==BRIDGE.STATUS_READY,br
        env['children']=[br['child']];env['execution_order']=[br['child']['candidate_entry_id']]
    child=env['children'][0]
    if recovery_profile:
        from sigma.tooling.governed_bounded_apply import PatchProposal,PatchOperation
        child['child_execution_id']='child-'+digest('|'.join((pid,rel,after)).encode())[:24]
        k1_proposal=PatchProposal(proposal_id=pid,base_sha=base,target_worktree=str(repo),approved_scope=[rel],operations=[PatchOperation(rel,new.decode('utf-8'),'WRITE')])
    cid=child['child_execution_id']
    tc=m.TC.build_test_contract('c2-hash-contract',child['candidate_entry_id'],None,rel,[m.TC.build_check('c2-target-hash',m.TC.CHECK_TYPE_TARGET_SHA256,target_path=rel,expected_target_sha256=('0'*64 if failing_contract else after))])
    env['test_contract']=tc;env['test_contract_hash']=m.TC.compute_test_contract_hash(tc);env['execution_authority_hash']=m.E.compute_execution_authority_hash(env)
    dirs={k:tmp_path/k for k in ('ex','cx','dc','post','tcr','sar','sre','rbk')}
    ex,cx,dec=(dirs[k] for k in ('ex','cx','dc'))
    m._store_pre_ctx(ctx,cx);m._store_envelope(env,ex);aid=m._store_canonical_approval(env,ex)
    kw=dict(batch_execution_id=env['batch_execution_id'],child_execution_id=cid,approval_id=aid,execution_dir=ex,pre_execution_context_dir=cx)
    mk={'repo':repo,'proposal_id':pid,'sandbox':source}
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
    bindings={'proposal_id':pid,'batch_execution_id':env['batch_execution_id'],'proposal_hash':(digest(proposal.read_bytes()) if use_bridge else digest(b'S34-D4 detached direct child fixture')),'candidate_patch_hash':(k1_proposal.patch_hash if recovery_profile else digest(new)),'scope_hash':native.scope_fingerprint([rel])}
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
    # Native receipt authentication uses only the per-run laboratory key.
    with monkeypatch.context() as patch:
        patch.setattr(protocols,'GuardX108',candidate.GuardX108)
        tok=ACTIVE.set(q)
        try:out=m.DS.run_and_persist_kx108_pre_execution_decision(tr['pre_tooling_build_state_kwargs'],tr['pre_binding_context'],store_dir=dec,execution_dir=ex,pre_execution_context_dir=cx,rule_measurements=rows,expected_measurement_bindings=bindings,c132_replay_store=store,c132_expected_policy_sha256=pin,c132_policy_predecessors=[prior])
        finally:ACTIVE.reset(tok)
    assert out['verify_ok'] and out['x108_gate']=='ALLOW',out
    r=out['record'];assert r['canonical_envelope']['raw_engine']['production_authority'] is False
    assert target.read_bytes()==old and store.count()==9
    return dict(base=base,m=m,mk=mk,repo=repo,child=child,env=env,contract=tc,approval_id=aid,pre_id=r['decision_record_id'],target_abs=target,sha_A=before,sha_B=after,**dirs,root=tmp_path,store=store,record=r,q=q,rows=rows,bindings=bindings,kw=kw,candidate=candidate,old=old,new=new,signed=signed_candidate)

@pytest.fixture
def cworld(tmp_path,signed_candidate,monkeypatch):
    return make_world(tmp_path,signed_candidate,monkeypatch)
