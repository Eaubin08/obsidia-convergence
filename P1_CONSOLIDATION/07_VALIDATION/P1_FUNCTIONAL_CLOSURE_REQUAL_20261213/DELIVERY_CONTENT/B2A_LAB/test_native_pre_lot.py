"""Windows full-runtime pilot. All decisions come from unmodified GuardX108."""
import importlib.util, os
from pathlib import Path
from fixture_pre import signed_candidate, native
from s34_measurements import prepare_native_lot
import pytest


def load(relative):
    path=Path(os.environ['P1_LAB_RUNTIME'])/relative
    spec=importlib.util.spec_from_file_location('s34_'+path.stem,path)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod

@pytest.fixture
def lot(signed_candidate,tmp_path,monkeypatch):
    mod=load('tests/cli/test_kx108_pre_execution_gate_v0.py')
    canon=mod.canon.__wrapped__(tmp_path)
    # Receipt MAC is test-key-only (same convention as the validated S32 full test).
    monkeypatch.setattr(mod.DS,'_kernel_key',lambda key_id:b'S34-LAB-ONLY-receipt-key-32-bytes!')
    fixtures=load('tests/integration/test_sigma_rule_measurements_candidate_v1.py')
    items,bindings=fixtures._measurements(tmp_path)
    rows,bindings,history,pin=prepare_native_lot(canon,items,bindings,signed_candidate)
    s=native.CandidateSQLiteNonceStore(tmp_path/'replay.sqlite',allowed_root=tmp_path)
    return mod,canon,rows,bindings,history,pin,s


def run(lot,rows=None):
    mod,canon,measures,bindings,history,pin,s=lot
    if rows is None:rows=measures
    tr=mod._translate(canon,rule_measurements=rows,expected_measurement_bindings=bindings)
    assert tr['status']==mod.ADP.STATUS_READY,tr
    out=mod.DS.run_and_persist_kx108_pre_execution_decision(tr['pre_tooling_build_state_kwargs'],tr['pre_binding_context'],
        store_dir=canon['dec_dir'],execution_dir=canon['exec_dir'],pre_execution_context_dir=canon['ctx_dir'],
        rule_measurements=rows,expected_measurement_bindings=bindings,c132_replay_store=s,
        c132_expected_policy_sha256=pin,c132_policy_predecessors=history)
    assert out['verify_ok'] is True,out
    return out


def test_complete_native_nine_rule_pre_and_replay(lot,monkeypatch):
    mod,canon,rows,bindings,history,pin,s=lot
    observed=[];real=native.native_c132_attestation_verifier
    def capture(*a,**kw):
        r=real(*a,**kw);observed.append(r);return r
    monkeypatch.setattr(native,'native_c132_attestation_verifier',capture)
    out=run(lot); channel=out['record']['canonical_envelope']['raw_engine']['rule_measurement_channel']
    print('S34_NATIVE_GATE=',out['x108_gate'],'REASON=',out['record']['reason_code'],'CHANNEL=',channel['status'])
    assert out['x108_gate']=='HOLD' and channel['measurement_count']==9 and len(observed)==9,(out,observed)
    assert all(r.get('nonce_consumed_once') and r.get('policy_lineage_verified') for r in observed),observed
    assert all(not r['independent_attestation'] and not r['rollback_resistance_proven'] for r in observed)
    assert s.checkpoint()['sequence']==9
    record=mod.DS.load_kx108_decision_record(out['decision_record_id'],canon['dec_dir'])
    assert mod.DS.verify_kx108_decision_record_authenticity(record)==(True,None)
    assert s.count()==9
    again=run(lot);assert again['x108_gate']=='HOLD'
    assert len(observed)==18 and all(r['status']=='HOLD_C132_CHALLENGE_REPLAYED' for r in observed[9:]),observed
    assert s.count()==9


def test_hypothetical_qualified_channel_still_ruleless(lot,monkeypatch):
    # Explicit test double ONLY of the validation channel. No signed receipt,
    # no PRE persistence, no writer, no simulated real independence flags.
    from sigma.guard import GuardX108
    from sigma.protocols import run_tooling_build_pipeline
    from sigma.contracts import ToolingBuildState
    mod,canon,rows,bindings,_,_,s=lot
    tr=mod._translate(canon,rule_measurements=rows,expected_measurement_bindings=bindings)
    assert tr['status']==mod.ADP.STATUS_READY
    def hypothetical(*a,**kw):
        return {'status':'CANDIDATE_REVIEW_ONLY','measurement_count':9,'required_measurement_count':9,
                'results':[],'missing_rule_ids':[],'sovereign_allow':False,'S34_TEST_DOUBLE':True}
    monkeypatch.setattr(GuardX108,'validate_candidate_rule_measurements',staticmethod(hypothetical))
    decision=run_tooling_build_pipeline(ToolingBuildState(**tr['pre_tooling_build_state_kwargs']),rule_measurements=rows,expected_measurement_bindings=bindings)
    print('S34_HYPOTHETICAL_CHANNEL_ONLY=',decision.x108_gate,decision.reason_code)
    assert decision.x108_gate=='HOLD' and decision.reason_code=='RULELESS_VOTE_CANNOT_AUTHORIZE',decision
    assert s.count()==0


def test_other_pre_context_refused_before_any_nonce(lot):
    from copy import deepcopy
    mod,canon,rows,bindings,_,_,s=lot
    bad=deepcopy(rows)
    outer=bad[0];ch=outer['independent_attestation']['challenge']
    ch['pre_context_id']='LAB-OTHER-CONTEXT'
    ch.pop('challenge_sha256');ch['challenge_sha256']=native._sha256(ch)
    outer.pop('integrity_sha256');outer['integrity_sha256']=native._sha256(outer)
    tr=mod._translate(canon,rule_measurements=bad,expected_measurement_bindings=bindings)
    assert tr['status']==mod.ADP.STATUS_NOT_READY,tr
    assert tr['reason']=='SIGMA_C132_CHALLENGE_PRE_CONTEXT_BINDING_MISMATCH',tr
    assert s.count()==0


def test_pre_phase_catalog_observation(lot):
    """Diagnostic: classify actual native predicates, not a proof of admissibility."""
    import json
    from scripts.obsidia_tooling_build_rule_candidates_v1 import TOOLING_BUILD_ATOMIC_RULE_CANDIDATES as rules
    mod,canon,_,_,_,_,s=lot
    tr=mod._translate(canon)
    assert tr['status']==mod.ADP.STATUS_READY,tr
    pre=dict(tr['pre_tooling_build_state_kwargs'])
    assert pre['tests_results']=='UNKNOWN' and pre['gates_results']=='UNKNOWN'
    assert pre['actual_touched_files']==[]
    report=[]
    for r in rules:
        try:result='PREDICATE_TRUE' if r.predicate(pre) else 'PREDICATE_FALSE'
        except Exception as e:result='PREDICATE_EXCEPTION:'+type(e).__name__
        report.append({'rule_id':r.rule_id,'obligation':str(r.obligation),'pre_result':result})
    assert len(report)==9 and len({r['rule_id'] for r in report})==9
    print('S34_PRE_PHASE_CATALOG='+json.dumps(report,ensure_ascii=False))
    assert s.count()==0
