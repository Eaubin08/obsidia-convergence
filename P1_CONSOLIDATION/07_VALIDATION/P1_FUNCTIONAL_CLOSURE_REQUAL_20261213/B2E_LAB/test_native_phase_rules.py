"""B2E: real native Guard candidate channel, ephemeral C132 signer/nonce store.
Only the prior PRE for POST tests uses the historical detached qualification fixture.
No external independence, real sovereign ALLOW or writer proof is claimed.
"""
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
import pytest
from scripts import obsidia_tooling_build_phase_rules_v2 as V
from scripts import obsidia_tooling_build_phase_contract_v2 as P
from scripts import obsidia_batch_execution as E
from sigma.contracts import RULE_CONTRACT_REGISTRY, AuthorityLevel
from sigma.guard import GuardX108
from sigma import protocols
from fixture_pre import signed_candidate,native
from test_qualification_pre import world,invoke
from test_post_refusal_reconciliation import chain
from test_native_phase_contract import real_result
from test_b2b_post_transport import evidence
from s34_measurements import sign_measurement

def pre_obs(w):
    m=w['m'];t=m.ADP.translate_pre_execution_evidence_to_tooling_build_state(**w['kw']);assert t['status']==m.ADP.STATUS_READY,t
    state=t['pre_tooling_build_state_kwargs'];b=t['pre_binding_context']
    rev=P.review_pre_definition(E._load_execution(b['batch_execution_id'],w['kw']['execution_dir']),b,state)
    return V.expected_observation(state,b,rev,phase='PRE_EXECUTION')

def results(r):
    assert r['verify_ok'] and r['kx108_kernel_call_count']==1 and r['x108_gate']!='ALLOW',r
    channel=r['record']['canonical_envelope']['raw_engine']['rule_measurement_channel']
    assert channel['status']=='HOLD' and channel['authorizes_execution'] is False,channel
    assert channel['validation']['phase_candidate_only'] is True,channel
    return channel['validation']['results']

def assert_qualified(rows,*,test_trigger):
    assert len(rows)==9,rows
    assert all(x.get('cryptographic_candidate_verified') is True and x['independent_attestation'] is False and x['authorizing'] is False for x in rows),rows
    byid={x['rule_id']:x for x in rows}
    assert byid[V.TEST_RULE]['candidate_predicate_triggered'] is test_trigger,rows
    assert byid['CAND_TB_ACTION_EVIDENCE_HOLD_V1']['candidate_predicate_triggered'] is True,rows

def test_catalogue_distinct_and_not_registered():
    assert len(V.CATALOG)==9 and len({c.rule_id for c in V.CATALOG})==9
    assert all(c.version==V.VERSION and c.authority_level==AuthorityLevel.CONTRACT_UNRESOLVED for c in V.CATALOG)
    assert not set(RULE_CONTRACT_REGISTRY).intersection(c.rule_id for c in V.CATALOG)


def test_pre_nine_signed_phase_measures_native_guard(world,monkeypatch):
    obs=pre_obs(world);assert obs['tests_results']==obs['gates_results']=='UNKNOWN'
    assert all(obs[k] is None for k in ('auto_commit_disabled','auto_push_disabled','auto_merge_disabled'))
    rows=world['make_rows'](obs,version=V.VERSION)
    r=invoke(world,monkeypatch,rows,candidate=False)
    assert_qualified(results(r),test_trigger=False)
    assert world['store'].count()==9 and world['target'].read_bytes()==b'old\n'
    rec=r['record'];ctx=rec['canonical_envelope']['metrics']['tooling_build_phase_rule_context']
    assert ctx==V.build_context(obs,rows) and rec['pre_c132_evidence']['measurements']==rows
    assert protocols.GuardX108 is GuardX108
    assert world['m'].DS.verify_kx108_decision_record_authenticity(rec)==(True,None)

@pytest.mark.parametrize('bad,reason',[
    ('future_pass','PHASE_OBSERVATION_OR_VERSION_MISMATCH'),('fake_protection','PHASE_OBSERVATION_OR_VERSION_MISMATCH'),
    ('other_phase','PHASE_OBSERVATION_OR_VERSION_MISMATCH'),('other_child','PHASE_OBSERVATION_OR_VERSION_MISMATCH'),
    ('missing','PHASE_RULE_SET_MISMATCH'),('duplicate','PHASE_RULE_SET_MISMATCH'),
    ('mixed_version','PHASE_OBSERVATION_OR_VERSION_MISMATCH')])
def test_pre_v2_lot_refusals(world,monkeypatch,bad,reason):
    obs=pre_obs(world)
    if bad=='future_pass':obs['tests_results']='PASS'
    elif bad=='fake_protection':obs['auto_commit_disabled']=True
    elif bad=='other_phase':obs['phase']='POST_EXECUTION'
    elif bad=='other_child':obs['phase_binding']['child_execution_id']='other'
    rows=world['make_rows'](obs,version=V.VERSION)
    if bad=='missing':rows.pop()
    elif bad=='duplicate':rows[-1]=deepcopy(rows[0])
    elif bad=='mixed_version':rows[-1]=world['make_rows'](obs,version='1.0-candidate')[-1]
    r=invoke(world,monkeypatch,rows,candidate=False);rr=results(r)
    assert rr[0]['reason']==reason,rr
    assert world['store'].count()==0


def test_v2_without_native_phase_context_refused(world):
    rows=world['make_rows'](pre_obs(world),version=V.VERSION)
    r=GuardX108.validate_candidate_rule_measurements(rows,expected_bindings=world['bindings'])
    assert r['status']=='HOLD' and r['results'][0]['reason']=='PHASE_CONTEXT_REQUIRED' and world['store'].count()==0


def test_pre_v2_replay_never_promoted(world,monkeypatch):
    rows=world['make_rows'](pre_obs(world),version=V.VERSION)
    assert_qualified(results(invoke(world,monkeypatch,rows,candidate=False)),test_trigger=False)
    r=results(invoke(world,monkeypatch,rows,candidate=False))
    assert all(not x.get('cryptographic_candidate_verified') for x in r) and world['store'].count()==9


def post_obs(chain,positive=True):
    w,m,c=chain;kw,rec=real_result(chain,positive=positive)
    pre=m.DS.load_kx108_decision_record(c['pre_id'],c['pre_dc'])
    rev=P.review_measured_post(c['env'],kw['binding_context'],pre,kw['tooling_build_state_kwargs'],kw['phase_result_dir'])
    obs=V.expected_observation(kw['tooling_build_state_kwargs'],kw['binding_context'],rev,phase='POST_EXECUTION',pre=pre)
    return kw,obs

@pytest.mark.parametrize('positive',[True,False])
def test_post_fresh_signed_phase_lot_native_guard(chain,positive):
    w,m,c=chain;kw,obs=post_obs(chain,positive)
    rows=w['make_rows'](obs,version=V.VERSION)
    r=m.DS.run_and_persist_kx108_post_execution_decision(**kw,**{**evidence(chain),'rule_measurements':rows})
    assert_qualified(results(r),test_trigger=not positive)
    assert w['store'].count()==18
    assert r['record']['canonical_envelope']['metrics']['tooling_build_phase_rule_context']==V.build_context(obs,rows)
    assert obs['post_evidence']['pre_decision_record_id']==c['pre_id']
    assert obs['post_evidence']['result_record_hash']==r['record']['test_result_record_hash']
    assert obs['writer_provenance_authenticated'] is False

@pytest.mark.parametrize('bad',['pre_projection','wrong_result','wrong_pre','wrong_translation','fake_protection'])
def test_post_wrong_phase_binding_refused(chain,bad):
    w,m,c=chain;kw,obs=post_obs(chain)
    if bad=='pre_projection':obs=pre_obs(w)
    elif bad=='wrong_result':obs['post_evidence']['result_record_hash']='e'*64
    elif bad=='wrong_pre':obs['post_evidence']['pre_decision_record_hash']='e'*64
    elif bad=='wrong_translation':obs['phase_binding']['kx108_input_translation_hash']='e'*64
    elif bad=='fake_protection':obs['auto_push_disabled']=True
    rows=w['make_rows'](obs,version=V.VERSION)
    r=m.DS.run_and_persist_kx108_post_execution_decision(**kw,**{**evidence(chain),'rule_measurements':rows})
    assert results(r)[0]['reason']=='PHASE_OBSERVATION_OR_VERSION_MISMATCH'
    assert w['store'].count()==9


def test_invalid_signature_never_qualified(world,monkeypatch):
    rows=world['make_rows'](pre_obs(world),version=V.VERSION)
    att=rows[0]['independent_attestation']['bundle'];sig=att['signature_base64'];att['signature_base64']=('B' if sig[0]=='A' else 'A')+sig[1:]
    rows[0].pop('integrity_sha256');rows[0]['integrity_sha256']=native._sha256(rows[0])
    r=results(invoke(world,monkeypatch,rows,candidate=False));assert not r[0].get('cryptographic_candidate_verified');assert world['store'].count()==8


def test_post_different_proposal_binding_refused(chain):
    w,m,c=chain;kw,obs=post_obs(chain)
    rows=w['make_rows'](obs,version=V.VERSION)
    # Native Guard refuses changed proposal/patch before verifying any new nonce.
    ev={**evidence(chain),'rule_measurements':rows,
        'expected_measurement_bindings':{**w['bindings'],'candidate_patch_hash':'f'*64}}
    r=m.DS.run_and_persist_kx108_post_execution_decision(**kw,**ev)
    assert results(r)[0]['reason']=='POST_PRE_MEASUREMENT_BINDINGS_MISMATCH'
    assert w['store'].count()==9


def test_post_nonserializable_lot_refused(chain):
    w,m,c=chain;kw,obs=post_obs(chain);rows=w['make_rows'](obs,version=V.VERSION)
    rows[0]['bad']=object()
    r=m.DS.run_and_persist_kx108_post_execution_decision(**kw,**{**evidence(chain),'rule_measurements':rows})
    assert r=={'status':'REJECTED','reason':'POST_PHASE_RULE_CONTEXT_INVALID','kx108_kernel_call_count':0}
    assert w['store'].count()==9 and not c['post_dc'].exists()
