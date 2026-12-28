"""Native Writer integration with genuine signed qualification PRE in temporary stores."""
import os,json,hashlib
from dataclasses import replace,asdict
from pathlib import Path
import pytest
from k1_world import kworld
from fixture_pre import signed_candidate
import obsidia_governed_writer_v1 as W
import obsidia_governed_write_capability_v1 as C
from sigma.tooling import governed_bounded_apply as K
SECRET=b'qualification-only-ipc-key'
@pytest.fixture
def writer_world(kworld,monkeypatch):
    monkeypatch.setenv('OBSIDIA_GOVERNED_TEST_MODE','1')
    w=kworld;v=w['world'];j=w['root']/'writer_journal';j.mkdir()
    root=Path(w['proposal'].target_worktree)
    cap=C.GovernedWriteCapability('wcap-'+v['pre_id'],v['pre_id'],w['record']['decision_record_hash'],v['env']['execution_authority_hash'],v['approval_id'],v['env']['batch_execution_id'],v['child']['child_execution_id'],'UPDATE_TARGET_FROM_SOURCE',v['child']['target_path'],v['sha_B'],v['sha_A'],v['env']['pre_execution_context_id'])
    args=dict(allowed_target_root=root,journal_dir=j,kx108_decision_dir=v['dc'],execution_dir=v['ex'],pre_execution_context_dir=v['cx'])
    msg={k:x for k,x in asdict(cap).items() if k not in ('capability_id','operation_type')};msg.update(requester_id='executor-lab',actor_id='executor-lab',actor_role='EXECUTOR')
    return w,cap,args,W.sign_ipc_request(msg,SECRET)
def submit(f,**extra):
    w,cap,args,msg=f
    return W.handle_writer_ipc_request(msg,ipc_secret=SECRET,**{**args,**extra})
def reservation(f,cap=None,**extra):
    w,c,args,msg=f
    return C.reserve_capability(cap or c,**{**args,**extra})
def journal(f):
    w,c,args,msg=f;return C._journal_path(args['journal_dir'],c.kx108_pre_decision_record_id)
def unchanged(f):
    w,c,args,msg=f;assert hashlib.sha256(w['target'].read_bytes()).hexdigest()==c.target_pre_sha256

def test_exact_native_binding_and_reservation(writer_world):
    w,c,args,msg=writer_world;r=submit(writer_world);assert r['status']=='WRITER_RESERVED_READY_FOR_BOUNDED_WRITE',r
    body=C._read_journal(journal(writer_world),c);assert body['state']==C.STATE_RESERVED and body['capability']==asdict(c)
    assert body['target_root']==str(args['allowed_target_root'])
    assert submit(writer_world)['status']=='WRITER_HOLD';unchanged(writer_world);assert w['store'].count()==9

@pytest.mark.parametrize('field,value',[('child_execution_id','child-other'),('batch_execution_id','batch-other'),('approval_id','appr-other'),('pre_execution_context_id','pec-other'),('execution_authority_hash','a'*64),('kx108_pre_decision_record_hash','b'*64),('target_rel_path','periphery/xdomain/other.py'),('source_content_sha256','c'*64),('target_pre_sha256','d'*64),('operation_type','DELETE'),('capability_id','other')])
def test_exact_binding_refusals(writer_world,field,value):
    w,c,args,msg=writer_world;r=reservation(writer_world,replace(c,**{field:value}));assert r['ok'] is False,r
    assert list(args['journal_dir'].iterdir())==[];unchanged(writer_world)

def test_other_root_with_same_bytes_refused(writer_world):
    w,c,args,msg=writer_world;other=w['root']/'other';t=other/c.target_rel_path;t.parent.mkdir(parents=True);t.write_bytes(w['target'].read_bytes())
    r=reservation(writer_world,allowed_target_root=other);assert r['ok'] is False and r['reason']=='CAPABILITY_WORKTREE_MISMATCH',r
    assert list(args['journal_dir'].iterdir())==[]

@pytest.mark.parametrize('case',['source_drift','target_drift','approval_missing','source_hardlink','journal_overlap','missing_journal','qualification_wrong_env'])
def test_real_evidence_refusals(writer_world,case,monkeypatch):
    w,c,args,msg=writer_world;v=w['world'];kw={}
    if case=='source_drift':v['mk']['sandbox'].write_bytes(b'drift')
    elif case=='target_drift':w['target'].write_bytes(b'drift')
    elif case=='approval_missing':
        import obsidia_batch_execution as E
        E._approval_path(v['approval_id'],v['ex']).unlink()
    elif case=='source_hardlink':os.link(v['mk']['sandbox'],w['root']/'other-source')
    elif case=='journal_overlap':kw['journal_dir']=args['allowed_target_root']
    elif case=='missing_journal':kw['journal_dir']=w['root']/'absent'
    elif case=='qualification_wrong_env':monkeypatch.setenv('OBSIDIA_ENV','PRODUCTION')
    before=w['target'].read_bytes();r=reservation(writer_world,**kw);assert not r['ok'],r
    assert w['target'].read_bytes()==before and not list(args['journal_dir'].iterdir())

@pytest.mark.parametrize('case',['alter_state','alter_root','alter_capability','bad_mac','hardlink','old_schema','wrong_expected'])
def test_authenticated_journal_refusals(writer_world,case):
    w,c,args,msg=writer_world;assert reservation(writer_world)['ok']
    j=journal(writer_world);data=json.loads(j.read_text());expected=c
    if case=='alter_state':data['state']=C.STATE_WRITTEN_PENDING_COMMIT
    elif case=='alter_root':data['target_root']=str(w['root'])
    elif case=='alter_capability':data['capability']['target_rel_path']='other.py'
    elif case=='bad_mac':data['authenticator']='0'*64
    elif case=='old_schema':data['journal_schema_version']=1
    elif case=='hardlink':os.link(j,w['root']/'linked-journal')
    elif case=='wrong_expected':expected=replace(c,source_content_sha256='e'*64)
    if case not in ('hardlink','wrong_expected'):j.write_text(json.dumps(data))
    before=j.read_bytes();r=C.transition_capability_state(c.kx108_pre_decision_record_id,C.STATE_WRITTEN_PENDING_COMMIT,args['journal_dir'],expected_capability=expected)
    assert not r['ok'] and j.read_bytes()==before;unchanged(writer_world)

def test_pending_state_exact_transition_and_no_unbound_transition(writer_world):
    w,c,args,msg=writer_world;j=args['journal_dir'];assert reservation(writer_world)['ok']
    assert not C.transition_capability_state(c.kx108_pre_decision_record_id,C.STATE_WRITTEN_PENDING_COMMIT,j)['ok']
    assert not C.review_pending_capability(c,j,args['allowed_target_root'])
    assert C.transition_capability_state(c.kx108_pre_decision_record_id,C.STATE_WRITTEN_PENDING_COMMIT,j,expected_capability=c)['ok']
    assert C.review_pending_capability(c,j,args['allowed_target_root'])
    assert not C.review_pending_capability(c,j,w['root'])
    assert C.transition_capability_state(c.kx108_pre_decision_record_id,C.STATE_UNCERTAIN_CRASH_HOLD,j,expected_capability=c)['ok']
    assert not C.review_pending_capability(c,j,args['allowed_target_root']) and not reservation(writer_world)['ok']

def test_reservation_flush_failure_no_act(writer_world,monkeypatch):
    w,c,args,msg=writer_world;calls=[]
    def fail(p):calls.append(p);raise OSError('injected flush')
    monkeypatch.setattr(K,'_k1_wal_flush_metadata_parents',fail)
    r=submit(writer_world,execute_bounded_write=True,source_bytes=w['world']['mk']['sandbox'].read_bytes())
    assert r['status']=='WRITER_HOLD' and r['mutated'] is False and len(calls)==1,r
    unchanged(writer_world);assert not reservation(writer_world)['ok']

def test_wrong_source_bytes_fences_reservation(writer_world):
    w,c,args,msg=writer_world;r=submit(writer_world,execute_bounded_write=True,source_bytes=b'not approved')
    assert r['reason']=='SOURCE_BYTES_SHA256_MISMATCH' and not r['mutated'],r
    assert C._read_journal(journal(writer_world),c)['state']==C.STATE_UNCERTAIN_CRASH_HOLD
    assert not reservation(writer_world)['ok']

def test_windows_native_writer_real_act(writer_world):
    assert os.name=='nt';w,c,args,msg=writer_world;identity=(w['target'].stat().st_dev,w['target'].stat().st_ino)
    payload=w['world']['mk']['sandbox'].read_bytes();r=submit(writer_world,execute_bounded_write=True,source_bytes=payload)
    assert r['status']=='WRITER_COMMITTED' and r['mutated'] and not r['sovereign_post_verified'] and not r['git_commit_performed'],r
    assert w['target'].read_bytes()==payload and (w['target'].stat().st_dev,w['target'].stat().st_ino)==identity
    assert C._read_journal(journal(writer_world),c)['state']==C.STATE_COMMITTED
    assert submit(writer_world,execute_bounded_write=True,source_bytes=payload)['status']=='WRITER_HOLD' and w['store'].count()==9

@pytest.mark.parametrize('path',['../x','x/../y','/abs','C:/x','x\\y','target.py:stream','CON.txt','NUL','aux.csv','COM1.py','LPT9','file.','foo~1.py','x//y','.git/config','SIGMA/a.py','KX108/x','obsidia_build.py','PROOFS/x','Formal/x','MERKLE_SEAL.JSON','runtime_terrain_bank_trading_gps/server.kernel.sealed.cjs'])
def test_native_writer_path_restrictions(tmp_path,path):
    with pytest.raises((OSError,ValueError)):W._validate_writer_target(tmp_path,path)

@pytest.mark.parametrize('kind',['hardlink','ancestor','file_link','missing_parent','directory'])
def test_native_writer_actual_file_refusals(tmp_path,kind):
    root=tmp_path/'root';root.mkdir();out=tmp_path/'outside';out.write_bytes(b'old');rel='target.py'
    if kind=='hardlink':os.link(out,root/rel)
    elif kind=='ancestor':
        real=tmp_path/'real';real.mkdir();(real/'target.py').write_bytes(b'old');(root/'alias').symlink_to(real,target_is_directory=True);rel='alias/target.py'
    elif kind=='file_link':(root/rel).symlink_to(out)
    elif kind=='missing_parent':rel='missing/target.py'
    elif kind=='directory':(root/rel).mkdir()
    with pytest.raises((OSError,ValueError)):W._validate_writer_target(root,rel)
    assert out.read_bytes()==b'old'

def test_authentic_native_hold_cannot_reserve(writer_world):
    w,c,args,msg=writer_world;v=w['world']
    import obsidia_kx108_pre_execution_evidence_adapter_v0 as ADP
    import obsidia_kx108_decision_store as DS
    tr=ADP.translate_pre_execution_evidence_to_tooling_build_state(c.batch_execution_id,c.child_execution_id,c.approval_id,execution_dir=v['ex'],pre_execution_context_dir=v['cx'])
    assert tr['status']==ADP.STATUS_READY
    hold=DS.run_and_persist_kx108_pre_execution_decision(tr['pre_tooling_build_state_kwargs'],tr['pre_binding_context'],store_dir=v['dc'],execution_dir=v['ex'],pre_execution_context_dir=v['cx'])
    assert hold['verify_ok'] and hold['x108_gate']=='HOLD'
    rec=hold['record'];cap=replace(c,capability_id='wcap-'+rec['decision_record_id'],kx108_pre_decision_record_id=rec['decision_record_id'],kx108_pre_decision_record_hash=rec['decision_record_hash'])
    r=reservation(writer_world,cap);assert r=={'ok':False,'reason':'KX108_PRE_NOT_ALLOW:HOLD'},r
    unchanged(writer_world);assert not list(args['journal_dir'].iterdir())

def test_copied_journal_not_valid_in_other_directory(writer_world):
    w,c,args,msg=writer_world;assert reservation(writer_world)['ok'];other=w['root']/'other-journal';other.mkdir();dst=other/journal(writer_world).name;dst.write_bytes(journal(writer_world).read_bytes())
    assert not C.transition_capability_state(c.kx108_pre_decision_record_id,C.STATE_WRITTEN_PENDING_COMMIT,other,expected_capability=c)['ok'];unchanged(writer_world)

def test_existing_lock_blocks_reservation(writer_world):
    w,c,args,msg=writer_world;lock=C._lock_path(args['journal_dir'],c.kx108_pre_decision_record_id);lock.write_text('existing')
    assert not reservation(writer_world)['ok'] and lock.read_text()=='existing' and not journal(writer_world).exists();unchanged(writer_world)

def test_local_commit_cannot_claim_unwritten_payload(writer_world):
    w,c,args,msg=writer_world;j=args['journal_dir'];assert reservation(writer_world)['ok']
    assert C.transition_capability_state(c.kx108_pre_decision_record_id,C.STATE_WRITTEN_PENDING_COMMIT,j,expected_capability=c)['ok']
    r=C.transition_capability_state(c.kx108_pre_decision_record_id,C.STATE_COMMITTED,j,expected_capability=c)
    assert not r['ok'] and r['reason']=='CAPABILITY_COMMIT_POSTIMAGE_MISMATCH',r
    assert C._read_journal(journal(writer_world),c)['state']==C.STATE_WRITTEN_PENDING_COMMIT;unchanged(writer_world)

def test_same_bytes_replacement_after_reservation_refused(writer_world):
    w,c,args,msg=writer_world;j=args['journal_dir'];assert reservation(writer_world)['ok']
    assert C.transition_capability_state(c.kx108_pre_decision_record_id,C.STATE_WRITTEN_PENDING_COMMIT,j,expected_capability=c)['ok']
    other=w['target'].with_name('replacement.py');other.write_bytes(w['target'].read_bytes());os.replace(other,w['target'])
    assert not C.review_pending_capability(c,j,args['allowed_target_root']);unchanged(writer_world)
