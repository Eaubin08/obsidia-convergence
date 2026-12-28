"""Detached C2/K1 WAL bridge. No authority is created by a failure code.
Uses native K1 ticket, WAL, state machine and Windows compare/write/recovery.
Single executor in temporary lab only. Not a production recovery service.
"""
from pathlib import Path
from datetime import datetime, timezone
import hashlib, hmac, json, os, subprocess
from periphery.world_calls import sovereign_ticket as ST, ticket_store as TS
from sigma.tooling import governed_bounded_apply as K
from k1_evidence import ACTIVE_EVIDENCE, _literal_inside
from s34_qualification_profile import inside
from fixture_pre import digest
import ticket_candidate
import obsidia_kx108_decision_store as DS
import obsidia_sealed_evidence_v0 as SEV

class Recovery:
    def __init__(self,w,monkeypatch):
        self.w=w;self.mp=monkeypatch;self.wal=None;self.evidence=None;self.ticket=None;self.att=None;self.post_started=False
        root=Path(w['root']).resolve(strict=True);lab=Path(os.environ['S34_D_LAB_ROOT']).resolve(strict=True)
        if not inside(root,lab):raise PermissionError('C2_RECOVERY_OUTSIDE_LAB')
        self.root=root;self.repo=_literal_inside(w['repo'],root)
        self.target=_literal_inside(w['target_abs'],self.repo,regular=True)
        for p in (w['ex'],w['cx'],w['dc']):_literal_inside(p,root)
        for p in (w['post'],w['sar'],w['sre'],w['tcr'],w['rbk']):
            if p.parent!=root or p.exists():raise PermissionError('C2_RECOVERY_STORE_NOT_FRESH')
        if w['old']==w['new']:raise PermissionError('C2_RECOVERY_NOOP_UNSUPPORTED')
        self.rel=w['child']['target_path'];self.pid=w['mk']['proposal_id']
        self.proposal=K.PatchProposal(proposal_id=self.pid,base_sha=w['base'],target_worktree=str(self.repo),approved_scope=[self.rel],operations=[K.PatchOperation(self.rel,w['new'].decode('utf-8'),'WRITE')])
        if self.proposal.patch_hash!=w['bindings']['candidate_patch_hash']:raise PermissionError('C2_RECOVERY_PATCH_HASH_MISMATCH')
        self.proof=root/'pre_rehydration.json'
        self.proof.write_text(json.dumps({'schema':'P1_S34_D3_PRE_EVIDENCE_V1','decision_record_id':w['pre_id'],'decision_record_hash':w['record']['decision_record_hash'],'execution_dir':str(w['ex'].resolve()),'context_dir':str(w['cx'].resolve()),'measurements':w['rows'],'bindings':w['bindings']}),encoding='utf-8')
        monkeypatch.setattr(TS,'_DEFAULT_STORE',str(root/'tickets.jsonl'))
        monkeypatch.setattr(TS,'_DEFAULT_CONSUMED_STORE',str(root/'nonces.jsonl'))
        self.ticket_args=dict(action_id=self.pid,scope='bounded_apply',input_hash=self.proposal.patch_hash,action_hash=digest(f'{self.repo}:{w["base"]}'.encode()),action_payload=self.proposal.raw_payload,target_worktree=str(self.repo),base_sha=w['base'],approved_scope=[self.rel],execution_dir=w['ex'],pre_execution_context_dir=w['cx'],decision_store_dir=w['dc'],repo_root=self.repo,world_call_class='GOVERNED_WRITE')

    def validate_call(self, batch, child, approval, pre, *, execution_dir, context_dir, decision_dir, post_dir, receipt_dir, evidence_dir, results_dir, rollback_dir, repo):
        w=self.w
        if (batch,child,approval,pre)!=(w['env']['batch_execution_id'],w['child']['child_execution_id'],w['approval_id'],w['pre_id']):raise PermissionError('C2_RECOVERY_CALL_ID_MISMATCH')
        for value,key in ((execution_dir,'ex'),(context_dir,'cx'),(decision_dir,'dc'),(post_dir,'post'),(receipt_dir,'sar'),(evidence_dir,'sre'),(results_dir,'tcr'),(rollback_dir,'rbk'),(repo,'repo')):
            if value is None or Path(value)!=w[key]:raise PermissionError('C2_RECOVERY_CALL_STORE_MISMATCH')

    def _review_wal(self):
        if self.wal is None or self.ticket is None:raise PermissionError('C2_RECOVERY_WAL_MISSING')
        _literal_inside(self.wal,self.repo,regular=True)
        stored=json.loads(self.wal.read_bytes())
        if stored!=self.data or not hmac.compare_digest(stored['authenticator'],ST.compute_authenticator(K._k1_wal_v2_bytes(stored))):raise PermissionError('C2_RECOVERY_WAL_AUTH_INVALID')
        nonces=TS.load_consumed_nonces()
        for key in (self.ticket.nonce,'kx108-decision-record:'+self.w['pre_id']):
            record=nonces.get(key,{})
            if record.get('state')!='COMMITTED' or record.get('ticket_id')!=self.ticket.ticket_id:raise PermissionError('C2_RECOVERY_NONCE_INVALID')

    def _no_post(self):
        # Only a fresh empty dedicated POST directory is accepted; uncertainty holds.
        p=self.w['post']
        if p.is_symlink():raise PermissionError('C2_RECOVERY_POST_STORE_REDIRECTED')
        if p.exists():
            _literal_inside(p,self.root)
            if not p.is_dir() or any(p.iterdir()):raise PermissionError('C2_RECOVERY_POST_STORE_NOT_EMPTY')

    def prepare(self,sre_id,sre_hash):
        if self.wal is not None:raise PermissionError('C2_RECOVERY_ALREADY_PREPARED')
        w=self.w;self._no_post()
        pre=DS.load_kx108_decision_record(w['pre_id'],w['dc'])
        if DS.verify_kx108_decision_record_authenticity(pre)!=(True,None) or pre.get('x108_gate')!='ALLOW' or pre.get('decision_record_hash')!=w['record']['decision_record_hash']:raise PermissionError('C2_RECOVERY_PRE_INVALID')
        raw=pre.get('canonical_envelope',{}).get('raw_engine',{})
        if raw.get('qualification_only') is not True or raw.get('production_authority') is not False:raise PermissionError('C2_RECOVERY_NOT_LAB_PRE')
        sre=SEV.load_sealed_rollback_evidence(sre_id,w['sre'])
        if not SEV.verify_sealed_rollback_evidence(sre)[0] or sre.get('sealed_rollback_evidence_hash')!=sre_hash or sre.get('kx108_pre_decision_record_id')!=w['pre_id'] or sre.get('kx108_pre_decision_record_hash')!=pre['decision_record_hash']:raise PermissionError('C2_RECOVERY_SRE_BINDING')
        for key,expected in dict(batch_execution_id=w['env']['batch_execution_id'],child_execution_id=w['child']['child_execution_id'],execution_authority_hash=w['env']['execution_authority_hash'],approval_id=w['approval_id'],target_path=self.rel,source_content_sha256=w['sha_B'],decision_authority='KX108_ONLY').items():
            if sre.get(key)!=expected:raise PermissionError('C2_RECOVERY_SRE_FIELD:'+key)
        old,why=SEV.decode_sealed_preimage(sre)
        if old is None or digest(old)!=w['sha_A'] or self.target.read_bytes()!=old:raise PermissionError('C2_RECOVERY_PREIMAGE_MISMATCH')
        if old.decode('utf-8').encode('utf-8')!=old:raise PermissionError('C2_RECOVERY_UTF8_REQUIRED')
        self.att=K._k1_attest_existing_write_target(self.repo,self.rel)
        if self.att[0]!=w['sha_A']:raise PermissionError('C2_RECOVERY_TARGET_DRIFT')
        head=subprocess.run(['git','rev-parse','HEAD'],cwd=self.repo,capture_output=True,text=True,check=True).stdout.strip()
        if head!=w['base']:raise PermissionError('C2_RECOVERY_HEAD_DRIFT')
        # Native K1 verifier checks key provenance, ticket and exact input.
        if not os.environ.get('OBSIDIA_KX108_SECRET_KEY'):raise PermissionError('C2_RECOVERY_LAB_KEY_REQUIRED')
        ST.require_persistent_kernel_keys([ST._DEFAULT_KEY_ID,pre.get('decision_record_key_id') or ST._DEFAULT_KEY_ID])
        with self.mp.context() as m:
            m.setattr(ST,'_assert_pre_action_binding',ticket_candidate._assert_pre_action_binding)
            tok=ACTIVE_EVIDENCE.set((self.root,self.proof,w['pre_id']))
            try:
                t=ST.issue_sovereign_ticket_from_decision_record(w['pre_id'],**self.ticket_args)
                kw=self.ticket_args
                self.ticket=TS.verify_and_consume_sovereign_ticket(t,required_scope='bounded_apply',expected_action_id=self.pid,action_payload=kw['action_payload'],decision_store_dir=w['dc'],target_worktree=str(self.repo),base_sha=w['base'],approved_scope=[self.rel],execution_dir=w['ex'],pre_execution_context_dir=w['cx'],repo_root=self.repo)
            finally:ACTIVE_EVIDENCE.reset(tok)
        self.evidence=K.SealedRollbackEvidence(evidence_id=sre_id,proposal_id=self.pid,created_at=datetime.now(timezone.utc).isoformat(),original_files={self.rel:old.decode('utf-8')},pre_state_hashes={self.rel:w['sha_A']})
        self.wal=self.evidence.persist_wal(str(self.repo),verified_ticket=self.ticket,decision_store_dir=w['dc'],base_sha=w['base'],patch_hash=self.proposal.patch_hash,approved_scope=[self.rel],post_state_hashes={self.rel:w['sha_B']})
        self._review_wal()
        if K._k1_wal_current_state(self.data)!='PREPARED':raise PermissionError('C2_RECOVERY_NOT_PREPARED')

    @property
    def data(self):return self.evidence._k1_wal_v2_data

    def write(self,target,content,expected_pre):
        if os.name!='nt':raise PermissionError('C2_RECOVERY_WINDOWS_NATIVE_REQUIRED')
        if self.wal is None or K._k1_wal_current_state(self.data)!='PREPARED' or self.post_started:raise PermissionError('C2_RECOVERY_WRITE_NOT_PREPARED')
        if Path(target)!=self.target or expected_pre!=self.w['sha_A'] or digest(content)!=self.w['sha_B']:raise PermissionError('C2_RECOVERY_WRITE_BINDING')
        self._no_post();self._review_wal()
        # Revalidate native ticket/decision and physical inputs again, but do not consume twice.
        kw=self.ticket_args
        with self.mp.context() as m:
            m.setattr(ST,'_assert_pre_action_binding',ticket_candidate._assert_pre_action_binding)
            tok=ACTIVE_EVIDENCE.set((self.root,self.proof,self.w['pre_id']))
            try:ST.verify_ticket_decision_binding(self.ticket,decision_store_dir=kw['decision_store_dir'],action_payload=kw['action_payload'],target_worktree=kw['target_worktree'],base_sha=kw['base_sha'],approved_scope=kw['approved_scope'],execution_dir=kw['execution_dir'],pre_execution_context_dir=kw['pre_execution_context_dir'],repo_root=kw['repo_root'])
            finally:ACTIVE_EVIDENCE.reset(tok)
        if not ST.verify_authenticator(self.ticket) or self.ticket.is_expired():raise PermissionError('C2_RECOVERY_TICKET_STALE')
        count=K._k1_physical_write_bytes(self.target,content,self.att,self.repo)
        if count!=len(content):raise OSError('C2_RECOVERY_SHORT_WRITE')
        return {'status':'CONTENT_APPLIED','target_pre_sha256':expected_pre,'target_post_sha256':self.w['sha_B'],'bytes_written':count}

    def recover(self):
        # No public failure signal is an authority; native WAL alone decides.
        if self.wal is None or self.post_started:return False
        try:
            self._no_post();self._review_wal()
            if K._k1_wal_current_state(self.data) not in ('PREPARED','RECOVERING','RECOVERED'):return False
            if K._k1_attest_existing_write_target(self.repo,self.rel)[1:3]!=self.att[1:3]:return False
            result=K.SealedRollbackEvidence.recover_dangling_wal(str(self.repo))
            return result==[self.pid] and not self.wal.exists() and self.target.read_bytes()==self.w['old'] and K._k1_wal_current_state(self.data)=='RECOVERED'
        except (OSError,ValueError,TypeError,KeyError):return False

    def fence_post(self):
        if self.wal is None or self.post_started or K._k1_wal_current_state(self.data)!='PREPARED':raise PermissionError('C2_POST_FENCE_NOT_PREPARED')
        self._no_post();self._review_wal()
        # Fail closed even if metadata flush fails after publishing FINALIZING.
        self.post_started=True
        K._k1_wal_record_state(self.data,'FINALIZING')
        K._k1_wal_flush_metadata_parents(K._k1_wal_lifecycle_path())

    def finalize(self,post_id,link):
        # K1 COMMITTED is transaction finality, not Git commit.
        w=self.w;p=DS.load_kx108_decision_record(post_id,w['post'])
        if not self.post_started or DS.verify_kx108_decision_record_authenticity(p)!=(True,None) or p.get('x108_gate')!='ALLOW' or p.get('kx108_pre_decision_record_id')!=w['pre_id'] or p.get('kx108_pre_decision_record_hash')!=w['record']['decision_record_hash']:raise PermissionError('C2_FINALITY_POST_INVALID')
        self._review_wal()
        if K._k1_wal_current_state(self.data)!='FINALIZING' or DS.decision_phase_of(p)!=DS.POST_DECISION_PHASE:raise PermissionError('C2_FINALITY_STATE_INVALID')
        for k in ('execution_authority_hash','sealed_apply_receipt_id','sealed_apply_receipt_hash','sealed_rollback_evidence_id','sealed_rollback_evidence_hash','kx108_input_translation_hash'):
            if p.get(k)!=link.get(k):raise PermissionError('C2_FINALITY_LINK_MISMATCH:'+k)
        if p.get('child_execution_id')!=w['child']['child_execution_id'] or p.get('approval_id')!=w['approval_id'] or p.get('test_result_id')!=link['test_contract_result_id']:raise PermissionError('C2_FINALITY_POST_BINDING')
        with K.pin_verified_windows_postimage(self.target,self.repo,w['sha_B'],self.att[1:3]):
            K._k1_wal_write_finality_receipt(self.data);K._k1_wal_flush_metadata_parents(K._k1_wal_finality_receipt_path(self.data))
            K._k1_wal_write_terminal_receipt(self.data);K._k1_wal_flush_metadata_parents(K._k1_wal_terminal_receipt_path(self.data))
            K._k1_wal_record_state(self.data,'COMMITTED');self.evidence.clear_wal(str(self.repo))
