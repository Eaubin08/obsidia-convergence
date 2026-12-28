"""Detached C2 negative finality. K1 FINALIZING remains a permanent fence.
No change to the K1 state machine or to its recovery eligibility.
The terminal receipt is separate from the K1 positive COMMITTED receipt.
Single executor, Windows stable handle, lab keys only.
"""
import hashlib,hmac,json,os
from pathlib import Path
from fixture_pre import digest
from k1_evidence import _literal_inside
from c2_recovery_candidate import K,ST,DS,SEV
import obsidia_governed_rollback_v0 as RB
import obsidia_post_execution_disposition_v0 as DISP

LINK=('execution_authority_hash','sealed_apply_receipt_id','sealed_apply_receipt_hash','sealed_rollback_evidence_id','sealed_rollback_evidence_hash','kx108_input_translation_hash')

def review_post(w,post_id,link):
    _literal_inside(DS._decision_record_path(post_id,w['post']),w['root'],regular=True)
    _literal_inside(DS._decision_record_path(w['pre_id'],w['dc']),w['root'],regular=True)
    p=DS.load_kx108_decision_record(post_id,w['post'])
    pre=DS.load_kx108_decision_record(w['pre_id'],w['dc'])
    if DS.verify_kx108_decision_record_authenticity(pre)!=(True,None) or pre.get('decision_record_hash')!=w['record']['decision_record_hash'] or pre.get('x108_gate')!='ALLOW':raise PermissionError('D7_PRE_INVALID')
    if pre.get('canonical_envelope',{}).get('raw_engine',{}).get('qualification_only') is not True:raise PermissionError('D7_LAB_PRE_REQUIRED')
    if DS.verify_kx108_decision_record_authenticity(p)!=(True,None) or DS.decision_phase_of(p)!=DS.POST_DECISION_PHASE or p.get('x108_gate') not in ('HOLD','BLOCK'):raise PermissionError('D7_NEGATIVE_POST_REQUIRED')
    expected=dict(batch_execution_id=w['env']['batch_execution_id'],child_execution_id=w['child']['child_execution_id'],approval_id=w['approval_id'],execution_authority_hash=w['env']['execution_authority_hash'],kx108_pre_decision_record_id=w['pre_id'],kx108_pre_decision_record_hash=pre['decision_record_hash'],test_contract_hash=w['env']['test_contract_hash'],test_result_id=link['test_contract_result_id'])
    if any(p.get(k)!=v for k,v in expected.items()) or any(p.get(k)!=link.get(k) or not p.get(k) for k in LINK):raise PermissionError('D7_POST_BINDING')
    if set(w['post'].iterdir())!={DS._decision_record_path(post_id,w['post'])}:raise PermissionError('D7_AMBIGUOUS_POST_STORE')
    if DISP.classify_post_execution_disposition(post_decision_record_id=post_id,post_decision_store_dir=w['post']).get('disposition')!=DISP.MUST_ROLLBACK:raise PermissionError('D7_DISPOSITION')
    sar=SEV.load_sealed_apply_receipt(link['sealed_apply_receipt_id'],w['sar']);sre=SEV.load_sealed_rollback_evidence(link['sealed_rollback_evidence_id'],w['sre'])
    if not SEV.verify_sealed_apply_receipt(sar)[0] or not SEV.verify_sealed_rollback_evidence(sre)[0]:raise PermissionError('D7_SEAL_INVALID')
    for rec,fields in ((sar,('sealed_apply_receipt_id','sealed_apply_receipt_hash')),(sre,('sealed_rollback_evidence_id','sealed_rollback_evidence_hash'))):
        if any(rec.get(k)!=link.get(k) for k in fields) or any(rec.get(k)!=expected[k] for k in ('batch_execution_id','child_execution_id','approval_id','execution_authority_hash','kx108_pre_decision_record_id','kx108_pre_decision_record_hash')):raise PermissionError('D7_SEAL_BINDING')
    if SEV.decode_sealed_preimage(sre)[0]!=w['old'] or sar.get('target_post_sha256')!=w['sha_B'] or sre.get('source_content_sha256')!=w['sha_B']:raise PermissionError('D7_SEAL_BYTES')
    return p

def review_result(w,post,link,result_id):
    result=RB.load_rollback_result(result_id,w['rbk'])
    if RB.verify_rollback_result(result)!=(True,None) or result.get('status') not in (RB.ROLLBACK_SUCCEEDED,RB.ALREADY_ROLLED_BACK):raise PermissionError('D7_ROLLBACK_RESULT_INVALID')
    fields=dict(batch_execution_id=w['env']['batch_execution_id'],child_execution_id=w['child']['child_execution_id'],approval_id=w['approval_id'],execution_authority_hash=w['env']['execution_authority_hash'],kx108_pre_decision_record_id=w['pre_id'],kx108_pre_decision_record_hash=w['record']['decision_record_hash'],kx108_post_decision_record_id=post['decision_record_id'],kx108_post_decision_record_hash=post['decision_record_hash'],target_path=w['child']['target_path'],expected_post_sha256=w['sha_B'],restored_pre_sha256=w['sha_A'],observed_after_rollback_sha256=w['sha_A'],apply_receipt_sha256=link['sealed_apply_receipt_hash'],rollback_evidence_sha256=link['sealed_rollback_evidence_hash'],evidence_sealed=True,decision_authority='KX108_ONLY',rollback_trigger_type=RB.TRIGGER_KX108_POST_DECISION,rollback_trigger_code=post['x108_gate'])
    if any(result.get(k)!=v for k,v in fields.items()):raise PermissionError('D7_ROLLBACK_RESULT_BINDING')
    return result

def receipt_body(w,data,post,result):
    return {'schema':'S34_D7_C2_NEGATIVE_TERMINAL_V1','state':'POST_ROLLED_BACK','qualification_only':True,'production_authority':False,'wal_identity':K._k1_wal_lifecycle_identity(data),'pre_id':w['pre_id'],'pre_hash':w['record']['decision_record_hash'],'post_id':post['decision_record_id'],'post_hash':post['decision_record_hash'],'post_gate':post['x108_gate'],'rollback_id':result['rollback_result_id'],'rollback_hash':result['rollback_result_hash'],'target_path':w['child']['target_path'],'restored_sha256':w['sha_A'],'expected_post_sha256':w['sha_B']}

def auth(body):
    return ST.compute_authenticator(b'OBSIDIA_C2_NEGATIVE_TERMINAL_V1\x00'+json.dumps(body,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode())

def verify_terminal(path,body):
    if path.is_symlink() or getattr(path,'is_junction',lambda:False)() or not path.is_file() or path.stat().st_nlink!=1:raise PermissionError('D7_TERMINAL_PATH')
    rec=json.loads(path.read_bytes());supplied=rec.pop('authenticator',None)
    if rec!=body or not isinstance(supplied,str) or not hmac.compare_digest(supplied,auth(rec)):raise PermissionError('D7_TERMINAL_AUTH')
    return True

def persist_terminal(path,body):
    if path.exists():raise PermissionError('D7_TERMINAL_EXISTS')
    raw=(json.dumps({**body,'authenticator':auth(body)},sort_keys=True,ensure_ascii=False)+'\n').encode()
    with os.fdopen(os.open(str(path),os.O_CREAT|os.O_EXCL|os.O_WRONLY|getattr(os,'O_BINARY',0),0o600),'wb') as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    K._k1_wal_flush_metadata_parents(path)
    verify_terminal(path,body)

def finish_negative(r,post_id,link):
    """Use native C2 authority verification; only physical restore seam is replaced.
    No K1 state rollback, no positive finality, no unsigned failure authority.
    A failure leaves FINALIZING and does not permit automatic recovery.
    """
    w=r.w
    if os.name!='nt' or not r.post_started or K._k1_wal_current_state(r.data)!='FINALIZING':raise PermissionError('D7_FINALIZING_WINDOWS_REQUIRED')
    r._review_wal()
    if K._k1_wal_finality_receipt_present(r.data) or K._k1_wal_terminal_receipt_present(r.data):raise PermissionError('D7_POSITIVE_TERMINAL_EXISTS')
    post=review_post(w,post_id,link)
    terminal=r.root/('c2-negative-'+K._k1_wal_lifecycle_identity(r.data)['wal_digest']+'.json')
    if terminal.exists() or terminal.is_symlink():raise PermissionError('D7_TERMINAL_ALREADY_EXISTS')
    original_tail=RB._sealed_rollback_tail
    def restore(target,canonical,preimage,pre_hash,post_hash,root):
        # Called only by native sealed tail after authenticated POST and evidence verification.
        try:
            r._review_wal();review_post(w,post_id,link)
            if Path(target)!=r.target or Path(canonical)!=r.target or Path(root)!=r.repo or (pre_hash,post_hash)!=(w['sha_A'],w['sha_B']) or digest(preimage)!=pre_hash:raise PermissionError('D7_RESTORE_BINDING')
            att=K._k1_attest_existing_write_target(r.repo,r.rel)
            if att[0]!=post_hash or att[1:3]!=r.att[1:3]:raise PermissionError('D7_RESTORE_DRIFT')
            if K._k1_physical_write_bytes(r.target,preimage,att,r.repo)!=len(preimage):raise OSError('D7_SHORT_RESTORE')
            after=K._k1_attest_existing_write_target(r.repo,r.rel)
            if after[0]!=pre_hash or after[1:3]!=r.att[1:3]:raise OSError('D7_RESTORE_UNCONFIRMED')
            return {'status':RB.ROLLBACK_SUCCEEDED,'reason':None,'observed_after':after[0]}
        except Exception as exc:return {'status':RB.ROLLBACK_FAILED,'reason':'D7_STABLE_RESTORE:'+str(exc)}
    def sealed_tail(**kw):
        kw['restore_atomic']=restore
        return original_tail(**kw)
    with r.mp.context() as mp:
        mp.setattr(RB,'_sealed_rollback_tail',sealed_tail)
        out=RB.run_governed_rollback(w['child']['child_execution_id'],w['pre_id'],kx108_post_decision_record_id=post_id,execution_dir=w['ex'],pre_decision_store_dir=w['dc'],post_decision_store_dir=w['post'],rollback_result_dir=w['rbk'],repo_root=r.repo,sealed_apply_receipt_id=link['sealed_apply_receipt_id'],sealed_rollback_evidence_id=link['sealed_rollback_evidence_id'],sealed_receipt_dir=w['sar'],sealed_rollback_evidence_dir=w['sre'])
    if not out.get('rollback_result_persisted') or out.get('status') not in (RB.ROLLBACK_SUCCEEDED,RB.ALREADY_ROLLED_BACK):raise PermissionError('D7_ROLLBACK_UNCONFIRMED:'+str(out.get('reason')))
    result=review_result(w,post,link,out['rollback_result_id']);body=receipt_body(w,r.data,post,result)
    with K.pin_verified_windows_postimage(r.target,r.repo,w['sha_A'],r.att[1:3]):
        r._review_wal();review_post(w,post_id,link);review_result(w,post,link,result['rollback_result_id'])
        K._k1_wal_flush_metadata_parents(r.target)
        persist_terminal(terminal,body)
        # The native lifecycle stays FINALIZING; the C2-specific authenticated receipt is finality.
        r.evidence.clear_wal(str(r.repo))
        if r.wal.exists():raise OSError('D7_WAL_CLEANUP_UNCONFIRMED')
    return {'rollback_status':out['status'],'rollback_result_id':result['rollback_result_id'],'negative_terminal_path':str(terminal),'negative_terminal_state':'POST_ROLLED_BACK','target_final_sha256':w['sha_A'],'kx108_invocations_during_rollback':out['kx108_invocations_during_rollback']}
