"""Detached qualification experiment only. Never import in production.
The profile tests decision reachability with synthetic trust and modeled host
facts. It does NOT authenticate real independence or protected storage.
"""
from contextvars import ContextVar
from dataclasses import replace
from pathlib import Path
from copy import deepcopy
import os,hashlib,base64
from cryptography import x509
from cryptography.x509.oid import NameOID
from scripts import obsidia_sigma_rule_measurements_v1 as native
from scripts import obsidia_p1_genesis_g4q_v1 as genesis
from scripts import obsidia_kx108_pre_execution_evidence_adapter_v0 as adapter
from scripts import obsidia_pre_execution_context as pec
from scripts import obsidia_batch_execution as execution
from scripts import obsidia_test_contract as tc
from scripts.obsidia_tooling_build_rule_candidates_v1 import TOOLING_BUILD_ATOMIC_RULE_CANDIDATES
from obsidia_tooling_build_phase_contract_candidate_v2 import review_native_pre

ACTIVE = ContextVar('S34_DETACHED_QUALIFICATION',default=None)
# Explicitly a different contract version. Known failures remain failures.
def _pre_incomplete(v):
    return (v.get('tests_results')!='UNKNOWN' or v.get('gates_results')!='UNKNOWN'
            or v.get('qualification_phase')!='PRE_EXECUTION'
            or not v.get('qualification_phase_sha256'))

CATALOG = tuple(replace(c, version='2.0-lab-qualification',
    predicate=_pre_incomplete if c.rule_id=='CAND_TB_TEST_OR_GATE_NOT_PASS_HOLD_V1' else c.predicate)
    for c in TOOLING_BUILD_ATOMIC_RULE_CANDIDATES)

def sha(x):return native._sha256(x)
def catalogue():
    return [{"rule_id":c.rule_id,"version":c.version,"obligation":c.obligation.value,
             "scope":c.applicable_scope} for c in CATALOG]

def inside(p,root):
    p=Path(p).resolve(strict=True); root=Path(root).resolve(strict=True)
    return root in p.parents

def phase_inputs(kw):
    r=review_native_pre(**kw)
    if r.get('status')!='CANDIDATE_REVIEW_READY':raise ValueError('PRE_PHASE_NOT_READY')
    tr=adapter.translate_pre_execution_evidence_to_tooling_build_state(**kw)
    if tr.get('status')!=adapter.STATUS_READY:raise ValueError('PRE_NATIVE_NOT_READY')
    b=tr['pre_binding_context']; state=tr['pre_tooling_build_state_kwargs']
    stable={k:v for k,v in b.items() if k!='kx108_input_translation_hash'}
    # No circular hash of the measurement lot in its own signature.
    phase={"phase":"PRE_EXECUTION","binding":stable,"state_sha256":sha(state),
           "post_contract_status":"BOUND","post_tests_status":"NOT_YET_OBSERVABLE"}
    return stable,state,phase

def profile_body(kw,root_sha):
    b,state,phase=phase_inputs(kw)
    return {'schema':'P1_S34_SIGNED_QUALIFICATION_PROFILE_V1','scope':'DETACHED_PRE_TEST_ONLY',
            'root_sha256':root_sha,'binding':b,'state_sha256':sha(state),
            'phase_sha256':sha(phase),'catalogue':catalogue(),
            'implementation_sha256':{name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest() for name in ('qualification_guard.py','s34_qualification_profile.py','obsidia_tooling_build_phase_contract_candidate_v2.py')},
            'independence_mode':'SYNTHETIC_LAB_NOT_EXTERNAL','host_facts_mode':'NATIVE_FIXTURE_MODELED',
            'production_authority':False,'ruleless_votes_authorize':False}

class Qualification:
    def __init__(self, *, kw, policy, pin, predecessors, replay_store, lab_root, root_sha):
        self.kw=deepcopy(kw);self.policy=deepcopy(policy);self.pin=pin
        self.predecessors=deepcopy(predecessors);self.replay_store=replay_store
        self.lab_root=Path(lab_root).resolve(strict=True);self.root_sha=root_sha
    def ready(self, guard):
        try:
            allowed=Path(os.environ['S34_D_LAB_ROOT']).resolve(strict=True)
            if not inside(self.lab_root,allowed):return False
            if not all(inside(p,self.lab_root) for p in (self.kw['execution_dir'],self.kw['pre_execution_context_dir'],self.replay_store.path)):return False
            b,state,phase=phase_inputs(self.kw)
            ctx=pec.load_pre_execution_context_record(b['pre_execution_context_id'],self.kw['pre_execution_context_dir'])
            env=execution._load_execution(b['batch_execution_id'],self.kw['execution_dir'])
            work=Path(ctx['execution_worktree_path'])
            target=work/ctx['target_path']
            if not inside(work,self.lab_root) or not inside(target,work):return False
            if target.is_symlink() or not target.is_file() or target.stat().st_nlink!=1:return False
            if hashlib.sha256(target.read_bytes()).hexdigest()!=ctx['target_pre_sha256']:return False
            if ctx['approved_scope']!=[ctx['target_path']]:return False
            checks=env['test_contract']['checks']
            if not checks or any(c['check_type']!=tc.CHECK_TYPE_TARGET_SHA256 for c in checks):return False
            if guard._c132_replay_store is not self.replay_store or guard._c132_expected_policy_sha256!=self.pin or guard._c132_policy_predecessors!=self.predecessors:return False
            a=self.policy['policy_authentication']; der=base64.b64decode(a['root_certificate_der_base64'],validate=True)
            cert=x509.load_der_x509_certificate(der)
            if hashlib.sha256(der).hexdigest()!=self.root_sha or self.root_sha!=genesis.PINNED_G4Q_CONSTITUENT_ROOT_SHA256:return False
            if [x.value for x in cert.subject.get_attributes_for_oid(NameOID.COMMON_NAME)]!=['LAB-ONLY constituent']:return False
            # The actual constituent pin in the reference source is prohibited,
            # even if a lab marker were added to its policy.
            if self.root_sha=='3482ccfe2d182d89ce7266a25387d0511c6c8e22ff9623ef2c04ca1cfa65e7a2':return False
            res=native.resolve_c132_consumption_policy(self.policy,expected_policy_sha256=self.pin,predecessor_envelopes=self.predecessors)
            if res.get('policy_consumption_valid') is not True:return False
            if self.policy.get('s34_qualification_profile')!=profile_body(self.kw,self.root_sha):return False
            return True
        except (ValueError,TypeError,KeyError,OSError,AttributeError):return False
    def expected_value(self):
        b,state,phase=phase_inputs(self.kw)
        return {**state,'qualification_phase':'PRE_EXECUTION','qualification_phase_sha256':sha(phase)}
    def measure_ok(self, value):
        try:
            b,state,phase=phase_inputs(self.kw); att=value['independent_attestation'];ch=att['challenge']
            return (att['trust_policy_candidate']==self.policy and value['observed_value']==self.expected_value()
                and ch['execution_authority_hash']==b['execution_authority_hash']
                and ch['pre_context_id']==b['pre_execution_context_id']
                and ch['pre_context_record_hash']==b['pre_execution_context_record_hash']
                and value['batch_execution_id']==b['batch_execution_id'])
        except (ValueError,TypeError,KeyError,OSError,AttributeError):return False
    def attestation_ok(self, r):
        # Never change these facts into an independence proof. Real C132
        # signature, lineage, nonce and revocation checks must have succeeded.
        keys=('verified','cryptographic_signature_valid','challenge_and_measurement_binding_valid',
              'challenge_fresh_at_verification','revocation_snapshot_trusted_and_fresh','nonce_consumed_once','policy_lineage_verified')
        return (type(r) is dict and r.get('status')=='C132_ATTESTATION_VERIFIED_CANDIDATE'
            and all(r.get(k) is True for k in keys) and r.get('configured_policy_sha256')==self.pin
            and all(r.get(k) is False for k in ('independent_attestation','independence_claims_authenticated','rollback_resistance_proven','authorizing')))
