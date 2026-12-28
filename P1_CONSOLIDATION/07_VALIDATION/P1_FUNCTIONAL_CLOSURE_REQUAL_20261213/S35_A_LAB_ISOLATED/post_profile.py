"""Detached POST evidence profile. Fixture bytes only, no governed write claimed."""
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
import hashlib,os,base64
from datetime import datetime
from cryptography import x509
from cryptography.x509.oid import NameOID
from s34_qualification_profile import Qualification,inside,sha,phase_inputs
from scripts import obsidia_sigma_rule_measurements_v1 as native, obsidia_p1_genesis_g4q_v1 as genesis, obsidia_batch_execution as E, obsidia_pre_execution_context as PEC, obsidia_test_contract as TC
from scripts.obsidia_tooling_build_rule_candidates_v1 import TOOLING_BUILD_ATOMIC_RULE_CANDIDATES
from obsidia_tooling_build_phase_contract_candidate_v2 import review_post_result
CATALOG=tuple(replace(c,version='2.0-lab-post-qualification') for c in TOOLING_BUILD_ATOMIC_RULE_CANDIDATES)

def catalogue():return [{'rule_id':c.rule_id,'version':c.version,'obligation':c.obligation.value,'scope':c.applicable_scope} for c in CATALOG]

class PostQualification(Qualification):
    catalog=CATALOG
    def __init__(self,*,ds,pre_id,pre_dir,result_id,result_dir,**kw):
        super().__init__(**kw);self.ds=ds;self.pre_id=pre_id;self.pre_dir=Path(pre_dir);self.result_id=result_id;self.result_dir=Path(result_dir)
    def inputs(self):
        allowed=Path(os.environ['S34_D_LAB_ROOT']).resolve(strict=True)
        if not inside(self.lab_root,allowed) or not all(inside(p,self.lab_root) for p in (self.kw['execution_dir'],self.kw['pre_execution_context_dir'],self.replay_store.path,self.pre_dir,self.result_dir)):raise ValueError('POST_PATH')
        b,state,_=phase_inputs(self.kw)
        p=self.ds.load_kx108_decision_record(self.pre_id,self.pre_dir)
        if self.ds.verify_kx108_decision_record_authenticity(p)!=(True,None) or p.get('decision_phase')!='PRE_EXECUTION' or p.get('x108_gate')!='ALLOW' or p.get('reason_code')!='LAB_ONLY_GUARD_ALLOW' or any(p.get(k)!=v for k,v in b.items()):raise ValueError('POST_PRE_BINDING')
        raw=p['canonical_envelope']['raw_engine']
        if raw.get('qualification_only') is not True or raw.get('production_authority') is not False:raise ValueError('POST_PRE_PROFILE')
        env=E._load_execution(b['batch_execution_id'],self.kw['execution_dir']);ctx=PEC.load_pre_execution_context_record(b['pre_execution_context_id'],self.kw['pre_execution_context_dir']);child=next(c for c in env['children'] if c['child_execution_id']==b['child_execution_id'])
        work=Path(ctx['execution_worktree_path']);target=work/ctx['target_path']
        if not inside(work,self.lab_root) or not inside(target,work) or target.is_symlink() or not target.is_file() or target.stat().st_nlink!=1:raise ValueError('POST_TARGET')
        if ctx['approved_scope']!=[ctx['target_path']] or any(c['check_type']!=TC.CHECK_TYPE_TARGET_SHA256 for c in env['test_contract']['checks']):raise ValueError('POST_CONTRACT_SCOPE')
        eb={k:b[k] for k in ('batch_execution_id','child_execution_id','execution_authority_hash','approval_id','test_contract_hash')}
        r=review_post_result(env['test_contract'],expected_binding=eb,target_path=child['target_path'],candidate_entry_id=child['candidate_entry_id'],batch_id=env['batch_id'],result_id=self.result_id,results_dir=self.result_dir)
        if r['status']!='CANDIDATE_REVIEW_READY':raise ValueError('POST_RESULT:'+str(r['reason']))
        result=TC.load_test_contract_result(self.result_id,self.result_dir)
        if datetime.fromisoformat(result['started_at'].replace('Z','+00:00')) < datetime.fromisoformat(p['created_at'].replace('Z','+00:00')):raise ValueError('POST_RESULT_PREDATES_PRE')
        actual=hashlib.sha256(target.read_bytes()).hexdigest()
        if actual!=child['source_content_sha256'] or any(c['expected_target_sha256']!=actual for c in env['test_contract']['checks']):raise ValueError('POST_LIVE_POSTIMAGE')
        # Gates here are the bounded structural+live-image review above, not OS confinement.
        state.update(actual_touched_files=[ctx['target_path']],tests_results='PASS',gates_results='PASS',first_failure='')
        binding={**eb,'test_result_id':self.result_id,'test_result_record_hash':r['result_record_hash']}
        phase={'phase':'POST_EXECUTION','binding':dict(binding),'pre_id':self.pre_id,'pre_hash':p['decision_record_hash'],'actual_target_sha256':actual,'state_sha256':sha(state),'evidence_mode':'FIXTURE_POSTIMAGE_NOT_GOVERNED_WRITE'}
        binding['kx108_input_translation_hash']=sha(phase)
        return b,state,phase,binding
    def body(self):
        b,state,phase,binding=self.inputs()
        return {'schema':'P1_S34_SIGNED_POST_QUALIFICATION_PROFILE_V1','scope':'DETACHED_POST_TEST_ONLY','root_sha256':self.root_sha,'binding':dict(binding),'pre_id':self.pre_id,'pre_hash':phase['pre_hash'],'state_sha256':sha(state),'phase_sha256':sha(phase),'catalogue':catalogue(),'implementation_sha256':{n:hashlib.sha256(Path(__file__).with_name(n).read_bytes()).hexdigest() for n in ('qualification_guard.py','post_profile.py','post_decision_candidate.py','obsidia_tooling_build_phase_contract_candidate_v2.py')},'independence_mode':'SYNTHETIC_LAB_NOT_EXTERNAL','production_authority':False,'writer_receipt_authenticated':False,'ruleless_votes_authorize':False}
    def ready(self,guard):
        try:
            if guard._c132_replay_store is not self.replay_store or guard._c132_expected_policy_sha256!=self.pin or guard._c132_policy_predecessors!=self.predecessors:return False
            der=base64.b64decode(self.policy['policy_authentication']['root_certificate_der_base64'],validate=True)
            if hashlib.sha256(der).hexdigest()!=self.root_sha or self.root_sha!=genesis.PINNED_G4Q_CONSTITUENT_ROOT_SHA256 or self.root_sha=='3482ccfe2d182d89ce7266a25387d0511c6c8e22ff9623ef2c04ca1cfa65e7a2':return False
            if [x.value for x in x509.load_der_x509_certificate(der).subject.get_attributes_for_oid(NameOID.COMMON_NAME)]!=['LAB-ONLY constituent']:return False
            r=native.resolve_c132_consumption_policy(self.policy,expected_policy_sha256=self.pin,predecessor_envelopes=self.predecessors)
            return r.get('policy_consumption_valid') is True and self.policy.get('s34_post_qualification_profile')==self.body()
        except (ValueError,TypeError,KeyError,OSError,AttributeError,StopIteration):return False
    def expected_value(self):
        _,state,phase,_=self.inputs();return {**state,'qualification_phase':'POST_EXECUTION','qualification_phase_sha256':sha(phase)}
    def measure_ok(self,value):
        try:
            b,_,_,_=self.inputs();a=value['independent_attestation'];ch=a['challenge']
            return a['trust_policy_candidate']==self.policy and value['observed_value']==self.expected_value() and ch['execution_authority_hash']==b['execution_authority_hash'] and ch['pre_context_id']==b['pre_execution_context_id'] and ch['pre_context_record_hash']==b['pre_execution_context_record_hash'] and value['batch_execution_id']==b['batch_execution_id']
        except (ValueError,TypeError,KeyError,OSError,AttributeError,StopIteration):return False
