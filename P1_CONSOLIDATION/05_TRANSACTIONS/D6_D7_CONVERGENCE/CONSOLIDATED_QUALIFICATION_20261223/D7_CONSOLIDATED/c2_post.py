"""C2 sealed-evidence qualification: detached, temporary Git repository only.
Native C2 produces the write and seal; native adapter re-reads them. The seal
is a structural hash, not independent writer authentication.
"""
from copy import deepcopy
from pathlib import Path
from datetime import datetime,timezone
import hashlib,os
from fixture_pre import native,genesis,digest
from fixture_full import sign_policy
from s34_measurements import sign_measurement
from s34_qualification_profile import ACTIVE,sha,inside,phase_inputs
from post_profile import PostQualification,CATALOG
from obsidia_tooling_build_phase_contract_candidate_v2 import review_post_result
import post_decision_candidate as DS
from sigma import protocols
import obsidia_kx108_evidence_adapter as ADP
import obsidia_kx108_decision_store as NATIVE_DS
import obsidia_sealed_evidence_v0 as SEV
import obsidia_test_contract as TC

class C2PostQualification(PostQualification):
    def __init__(self,w,link,**kw):
        super().__init__(**kw);self.w=w;self.link=dict(link)
    def inputs(self):
        w=self.w;root=w['root'];repo=w['repo'];target=w['target_abs'];child=w['child'];env=w['env']
        allowed=Path(os.environ['S34_D_LAB_ROOT']).resolve(strict=True)
        if not inside(root,allowed) or not all(inside(p,root) for p in (repo,self.pre_dir,self.result_dir,w['sar'],w['sre'],w['ex'],w['cx'],self.replay_store.path)):
            raise ValueError('C2_POST_OUTSIDE_LAB')
        b,_,_=phase_inputs(self.kw)
        pre=self.ds.load_kx108_decision_record(self.pre_id,self.pre_dir)
        if self.ds.verify_kx108_decision_record_authenticity(pre)!=(True,None) or pre.get('x108_gate')!='ALLOW' or pre.get('reason_code')!='LAB_ONLY_GUARD_ALLOW' or any(pre.get(k)!=v for k,v in b.items()):raise ValueError('C2_POST_PRE_BINDING')
        raw=pre['canonical_envelope']['raw_engine']
        if raw.get('qualification_only') is not True or raw.get('production_authority') is not False:raise ValueError('C2_POST_PRE_PROFILE')
        sar=SEV.load_sealed_apply_receipt(self.link['sealed_apply_receipt_id'],w['sar']);sre=SEV.load_sealed_rollback_evidence(self.link['sealed_rollback_evidence_id'],w['sre'])
        if not SEV.verify_sealed_apply_receipt(sar)[0] or not SEV.verify_sealed_rollback_evidence(sre)[0]:raise ValueError('C2_POST_SEAL_INVALID')
        for rec in (sar,sre):
            if rec['kx108_pre_decision_record_id']!=self.pre_id or rec['kx108_pre_decision_record_hash']!=pre['decision_record_hash']:raise ValueError('C2_POST_SEAL_PRE_MISMATCH')
        for rec,fields in ((sar,('sealed_apply_receipt_id','sealed_apply_receipt_hash')),(sre,('sealed_rollback_evidence_id','sealed_rollback_evidence_hash'))):
            if any(rec[k]!=self.link[k] for k in fields):raise ValueError('C2_POST_LINK_MISMATCH')
        if not inside(target,repo) or target.is_symlink() or not target.is_file() or target.stat().st_nlink!=1:raise ValueError('C2_POST_TARGET')
        actual=digest(target.read_bytes())
        if actual!=child['source_content_sha256']:raise ValueError('C2_POST_LIVE_IMAGE')
        if any(c['check_type']!=TC.CHECK_TYPE_TARGET_SHA256 or c['target_path']!=child['target_path'] or c['expected_target_sha256']!=actual for c in env['test_contract']['checks']):raise ValueError('C2_POST_CONTRACT')
        eb={k:b[k] for k in ('batch_execution_id','child_execution_id','execution_authority_hash','approval_id','test_contract_hash')}
        reviewed=review_post_result(env['test_contract'],expected_binding=eb,target_path=child['target_path'],candidate_entry_id=child['candidate_entry_id'],batch_id=env['batch_id'],result_id=self.result_id,results_dir=self.result_dir)
        if reviewed['status']!='CANDIDATE_REVIEW_READY':raise ValueError('C2_POST_RESULT:'+str(reviewed['reason']))
        result=TC.load_test_contract_result(self.result_id,self.result_dir)
        if datetime.fromisoformat(result['started_at'].replace('Z','+00:00')) < datetime.fromisoformat(pre['created_at'].replace('Z','+00:00')):raise ValueError('C2_POST_RESULT_TIME')
        tr=ADP.translate_evidence_to_tooling_build_state(b['batch_execution_id'],b['child_execution_id'],b['approval_id'],self.result_id,execution_dir=w['ex'],results_dir=w['tcr'],repo_root=repo,pre_execution_context_dir=w['cx'],sealed_apply_receipt_id=sar['sealed_apply_receipt_id'],sealed_rollback_evidence_id=sre['sealed_rollback_evidence_id'],sealed_receipt_dir=w['sar'],sealed_rollback_evidence_dir=w['sre'])
        if tr['status']!=ADP.READY_FOR_KX108_SUBMISSION:raise ValueError('C2_POST_NATIVE_TRANSLATION:'+str(tr.get('reason')))
        state=tr['tooling_build_state_kwargs'];report=tr['translation_report']
        if state['tests_results']!='PASS' or state['gates_results']!='PASS' or state['actual_touched_files']!=[child['target_path']] or any(report.get(k)!=v for k,v in self.link.items()):raise ValueError('C2_POST_NATIVE_STATE')
        binding={**eb,'test_result_id':self.result_id,'test_result_record_hash':reviewed['result_record_hash'],'kx108_input_translation_hash':report['kx108_input_translation_hash']}
        phase={'phase':'POST_EXECUTION','binding':binding,'pre_id':self.pre_id,'pre_hash':pre['decision_record_hash'],'actual_target_sha256':actual,'state_sha256':sha(state),'evidence_mode':'C2_NATIVE_WRITE_STRUCTURAL_SEAL_LAB_ONLY','sealed_link':self.link}
        return b,state,phase,binding
    def body(self):
        body=super().body();body['scope']='DETACHED_C2_POST_TEST_ONLY';body['sealed_link']=self.link;body['implementation_sha256']['c2_post.py']=digest(Path(__file__).read_bytes());return body

def run_c2(w,monkeypatch,**over):
    # Native apply performs the write. Only the POST decision consumer is
    # supplied with signed, phase-specific laboratory measurements.
    ga=w['m'].GA;original=NATIVE_DS.run_and_persist_kx108_post_execution_decision
    def build_qualified_post(state,binding,pre_id,**kw):
        link=kw.get('sealed_evidence_link')
        if state['tests_results']!='PASS' or state['gates_results']!='PASS':
            # Genuine native negative decision, with no positive profile.
            return original(state,binding,pre_id,**kw)
        q=w['q'];_,template,root,der,verifier=w['signed']
        pq=C2PostQualification(w,link,ds=NATIVE_DS,pre_id=pre_id,pre_dir=w['dc'],result_id=binding['test_result_id'],result_dir=w['tcr'],kw=w['kw'],policy=q.policy,pin=q.pin,predecessors=q.predecessors+[q.policy],replay_store=w['store'],lab_root=w['root'],root_sha=digest(der))
        body=deepcopy(q.policy);body.pop('policy_authentication');body['s34_post_qualification_profile']=pq.body()
        succ=genesis.prepare_constituent_policy_successor_body(predecessor_envelopes=pq.predecessors,successor_source=body,successor_version='3')
        pq.policy=sign_policy(succ['policy_body'],root,der);pq.pin=pq.policy['policy_authentication']['signed_policy_sha256']
        b,expected,phase,expected_binding=pq.inputs();assert state==expected and binding==expected_binding
        rows=[]
        for c,prev in zip(CATALOG,w['rows']):
            row=native.RuleMeasurement(rule_id=c.rule_id,rule_version=c.version,domain='tooling_build',observed_value=pq.expected_value(),producer_id=native.PRODUCER_ID,provenance=deepcopy(prev['provenance']),**w['bindings'],measured_at=datetime.now(timezone.utc).isoformat(),measure_age_s=0,measure_valid=True,integrity_sha256='').with_integrity().__dict__
            rows.append(sign_measurement(row,template,verifier,policy=pq.policy,context=dict(execution_authority_hash=b['execution_authority_hash'],pre_context_id=b['pre_execution_context_id'],pre_context_record_hash=b['pre_execution_context_record_hash'])))
        with monkeypatch.context() as mp:
            mp.setattr(protocols,'GuardX108',w['candidate'].GuardX108);token=ACTIVE.set(pq)
            try:return DS.run_and_persist_kx108_post_execution_decision(state,binding,pre_id,**kw,qualification=pq,rule_measurements=rows,expected_measurement_bindings=w['bindings'],phase_result_dir=w['tcr'])
            finally:ACTIVE.reset(token)
    def qualified_post(state,binding,pre_id,**kw):
        try:return build_qualified_post(state,binding,pre_id,**kw)
        except (ValueError,TypeError,KeyError,OSError,AttributeError,StopIteration) as exc:
            return {'status':'REJECTED','reason':'C2_LAB_POST_REVIEW_FAILED:'+str(exc),'kx108_kernel_call_count':0}
    params=dict(batch_execution_id=w['env']['batch_execution_id'],child_execution_id=w['child']['child_execution_id'],approval_id=w['approval_id'],kx108_pre_decision_record_id=w['pre_id'],execution_dir=w['ex'],pre_execution_context_dir=w['cx'],kx108_decision_dir=w['dc'],post_decision_store_dir=w['post'],test_contract_results_dir=w['tcr'],sealed_receipt_dir=w['sar'],sealed_rollback_evidence_dir=w['sre'],rollback_result_dir=w['rbk'],repo_root=w['repo']);params.update(over)
    # Only the lab's canonical temporary root and stores may be used.
    lab=Path(os.environ['S34_D_LAB_ROOT']).resolve(strict=True)
    if not inside(w['root'],lab) or not inside(w['repo'],w['root']):raise ValueError('C2_LAB_ROOT_REQUIRED')
    if any(params[k]!=v for k,v in (('batch_execution_id',w['env']['batch_execution_id']),('child_execution_id',w['child']['child_execution_id']),('approval_id',w['approval_id']),('kx108_pre_decision_record_id',w['pre_id']))):raise ValueError('C2_LAB_ID_SUBSTITUTION')
    for key in ('execution_dir','pre_execution_context_dir','kx108_decision_dir','post_decision_store_dir','test_contract_results_dir','sealed_receipt_dir','sealed_rollback_evidence_dir','rollback_result_dir','repo_root'):
        if Path(params[key]).resolve()!=Path(dict(execution_dir=w['ex'],pre_execution_context_dir=w['cx'],kx108_decision_dir=w['dc'],post_decision_store_dir=w['post'],test_contract_results_dir=w['tcr'],sealed_receipt_dir=w['sar'],sealed_rollback_evidence_dir=w['sre'],rollback_result_dir=w['rbk'],repo_root=w['repo'])[key]).resolve():raise ValueError('C2_LAB_STORE_SUBSTITUTION')
    with monkeypatch.context() as mp:
        mp.setattr(NATIVE_DS,'run_and_persist_kx108_post_execution_decision',qualified_post)
        return ga.run_governed_content_apply(**params)
