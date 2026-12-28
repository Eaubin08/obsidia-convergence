"""Restore candidate context, holding the incompatible POST patch out of the selected build."""
import argparse,os,sys,subprocess,tempfile,shutil,uuid,zipfile,json
from pathlib import Path
from datetime import datetime
import run_s35b1 as B
import run_s35b2a as R
import run_s35b2a_diagnostic as D
import public_artifacts as A
POST='scripts/obsidia_kx108_decision_store.py'
BASELINES=('imports/k1-zero-vote-guard/scripts/obsidia_kx108_decision_store.py','reference/k1/obsidia_kx108_decision_store.py')
EXPORT=('scripts/obsidia_constitutional_jurisdiction_v1.py','scripts/obsidia_cognitive_runtime_bridge_v1.py','tests/integration/test_p1_s31_article11_semantic_neutrality.py','tests/integration/test_p1_s30_last_dispositions.py','tests/integration/test_p1_c357_kx108_post_authenticity_v1.py','tests/integration/test_kx108_world_action_additive_v0.py')

def copy_code(src,dst,name):
    p=B.safe(src,name); data=p.read_bytes(); h=B.digest(data)
    if len(data)>R.MAX_FILE or any(m in data for m in R.MARKERS):raise ValueError('SOURCE_REFUSED:'+name)
    compile(data,name,'exec')
    q=dst/name;q.parent.mkdir(parents=True,exist_ok=True)
    with q.open('xb') as f:f.write(data)
    B.check(src,{name:h});B.check(dst,{name:h});return h

def baseline(src,dst):
    for n in BASELINES:
        try:B.safe(src,n)
        except FileNotFoundError:continue
        return {n:copy_code(src,dst,n)}
    raise FileNotFoundError('HISTORICAL_K1_BASELINE_ABSENT')

F10_PREFIX='P1_CONSOLIDATION/10_S19_F10_CLOSURE_COMPLEMENT/QUARANTAINE/'
F10_MAX_COUNT=33
F10_MAX_BYTES=16*1024*1024

def traced_sources(src,dst,paths,expected):
    # Closed set from the observed original Article 11 run, not a directory scan.
    if not isinstance(paths,list) or not isinstance(expected,list) or any(type(n) is not str for n in paths+expected):raise ValueError('TRACE_SOURCE_SCHEMA')
    if len(expected)!=F10_MAX_COUNT or len(set(expected))!=F10_MAX_COUNT or len(paths)!=len(set(paths)) or set(paths)!=set(expected):raise ValueError('TRACE_SOURCE_SET_DRIFT')
    prepared={};size=0
    for n in sorted(expected):
        if not n.startswith(F10_PREFIX) or not R.select_path(n) or not n.endswith('.py') or any(x.startswith('.') for x in Path(n).parts):raise ValueError('TRACE_SOURCE_REFUSED:'+n)
        path=B.safe(src,n); count=path.stat().st_size
        if count>R.MAX_FILE or size+count>F10_MAX_BYTES:raise ValueError('TRACE_SOURCE_BYTES_LIMIT')
        data=path.read_bytes()
        if len(data)!=count or any(m in data for m in R.MARKERS):raise ValueError('TRACE_SOURCE_CONTENT_REFUSED:'+n)
        compile(data,n,'exec');prepared[n]=B.digest(data);size+=count
        if (dst/n).exists() or (dst/n).is_symlink():raise ValueError('TRACE_DEST_EXISTS:'+n)
    # All source paths and bytes are checked before the first copy. Recheck each
    # actual copied digest against this preflight snapshot, then both full sets.
    for n,h in prepared.items():
        B.check(src,{n:h})
        if copy_code(src,dst,n)!=h:raise ValueError('TRACE_SOURCE_DRIFT:'+n)
    B.check(src,prepared);B.check(dst,prepared)
    return prepared,[]

def git_snapshot(repo):
    # Fresh local test repository, never a copy of the historical Git database.
    if (repo/'.git').exists():raise ValueError('GIT_ALREADY_PRESENT')
    env={k:v for k,v in os.environ.items() if not k.upper().startswith('GIT_')};env.update(GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull,GIT_TERMINAL_PROMPT='0',GIT_OPTIONAL_LOCKS='0')
    def run(*args):return subprocess.run(['git','-C',str(repo),'-c','core.autocrlf=false','-c','core.hooksPath='+str(repo/'.git'/'no-hooks'),'-c','commit.gpgsign=false',*args],env=env,check=True,capture_output=True,text=True).stdout.strip()
    run('init','--template=','-b','s35-b2a-r2-lab')
    # No git add of source or evidence: empty local anchor is sufficient for
    # repository identity, HEAD, branch and worktree topology checks.
    run('-c','user.name=S35 Local Test','-c','user.email=s35-lab@example.invalid','commit','--allow-empty','--no-gpg-sign','-m','Isolated S35 test anchor; not historical provenance')
    if run('remote'):raise ValueError('GIT_REMOTE_UNEXPECTED')
    if Path(run('rev-parse','--show-toplevel')).resolve()!=repo.resolve():raise ValueError('GIT_ROOT_MISMATCH')
    return run('rev-parse','HEAD')

def trace_article(root,downloads,pack,out,nodes,staged):
    out.mkdir()
    with tempfile.TemporaryDirectory(prefix='p1-s35-trace-') as td:
        scratch=Path(td).resolve();observer=scratch/'observer';observer.mkdir()
        for n in ('s35_baseline_capture.py','s35_failure_frames.py','s35_source_trace.py'):shutil.copy2(pack/n,observer/n)
        env,stage_dir=B.make_env(root,scratch,observer,out)
        inv=B.stage(downloads,stage_dir)
        if inv['required_missing'] or inv['staged']!=staged:raise ValueError('HISTORICAL_INPUT_DRIFT')
        env.update(S35_FRAME_ROOT=str(root),S35_FRAME_REPORT=str(out/'FAILURE_FRAMES.json'),S35_TRACE_REPO=str(root.parents[1]),S35_TRACE_REPORT=str(out/'SOURCE_PATHS.json'))
        proc=subprocess.run(B.native_pytest_command(env,scratch)+['-p','s35_failure_frames','-p','s35_source_trace',*nodes],cwd=root,env=env)
        result=B.load(out/'NATIVE_NODE_INVENTORY.json')
        if proc.returncode or result['outcomes']!={'PASS':len(nodes)}:raise ValueError('ARTICLE11_ORIGINAL_NOT_GREEN')
        return B.load(out/'SOURCE_PATHS.json')

def export_sources(root,out,pins):
    # Exact named source only, no data, no key files. Report may contain code;
    # source is hash-pinned and screened for private material markers.
    output=out/'SOURCE_REVIEW';output.mkdir();result={};refused=[]
    for n in EXPORT:
        B.check(root,{n:pins[n]})
        try:result[n]=copy_code(root,output,n)
        except ValueError:refused.append(n)
    return {'exported':result,'refused':refused}

def main():
    p=argparse.ArgumentParser();p.add_argument('--runtime',required=True);p.add_argument('--downloads',default=str(Path.home()/'Downloads'));p.add_argument('--full-if-green',action='store_true');a=p.parse_args()
    if os.name!='nt':raise SystemExit('HOLD_WINDOWS_REQUIRED')
    root=R.safe_root(Path(a.runtime).absolute());downloads=R.safe_root(Path(a.downloads).absolute());pack=R.safe_root(Path(__file__).absolute().parent)
    if any(root==p or root in p.parents or p in root.parents for p in (downloads,pack)):raise SystemExit('HOLD_PATH_ISOLATION')
    B.check(pack,B.load(pack/'MANIFEST.json')['pack_sha256']);m=B.load(pack/'R1_CANDIDATE_SOURCE_MANIFEST.json');pins=m['source_sha256'];B.check(root,pins)
    diff=B.load(pack/'DIFF_RESULT.json');rows=B.load(pack/'DIFF_DIFFERENTIAL_NODE_RESULTS.json')
    if diff['classification']!={'COPY_CONTEXT_ASSOCIATED':24,'PATCH_ASSOCIATED':1} or diff['arms']['patched_public']!={'FAIL':11,'PASS':14} or not diff['checked_inputs_unchanged']:raise ValueError('DIFFERENTIAL_REPORT_INVALID')
    nodes=D.select_nodes(B.load(pack/'R1_NATIVE_DELTA_R2.json'),B.load(pack/'R2_NATIVE_NODE_INVENTORY.json'),B.load(pack/'R1_NATIVE_NODE_INVENTORY.json'))
    if set(nodes)!={r['nodeid'] for r in rows}:raise ValueError('DIFFERENTIAL_NODE_MISMATCH')
    articles=[n for n in nodes if 'test_p1_s30_last_dispositions.py' in n or 'test_p1_s31_article11_semantic_neutrality.py' in n]
    if len(articles)!=5:raise ValueError('ARTICLE_NODE_MISMATCH')
    public=B.load(pack/'DIFF_PUBLIC_DEPENDENCY_INVENTORY.json');staged=B.load(pack/'R2_STAGED_DEPENDENCY_INVENTORY.json')['staged'];B.check(downloads,{n:v['sha256'] for n,v in staged.items()})
    patches=dict(B.load(pack/'PATCHSET.json'));pending=patches.pop(POST)
    ident=datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:6];out=downloads/('P1_S35_B2A_R3_REPORT_'+ident);out.mkdir();candidate=downloads/('P1_B2A_R3_'+ident)/'assembly'/'g1_g2_runtime_v1'
    info={'schema':'P1_S35_B2A_CONTEXT_RESTORE_V2','candidate_path':str(candidate),'production_installation':False,'production_authority':False,'native_historical_skip_lifted':0,'freeze':'HOLD','release':'HOLD','independent_attestation':False,'anti_rollback_proven':False,'post_patch_pending':pending,'native_patches_installed':len(patches),'complete':False};extra={};inv=None
    print('S35_B2A_R3_REPORT_DIR='+str(out),flush=True)
    try:
        info['source_review']=export_sources(root,out,pins)
        inv=R.stage_source(root,candidate,pins,pins,patches,pack)
        for scope,src,dst in [('runtime',root,candidate),('repo',root.parents[1],candidate.parents[1])]:
            v=public[scope]['copied_or_present_sha256'];r=A.stage_public(src,dst,v)
            if r['missing'] or r['copied_or_present_sha256']!=v:raise ValueError('PUBLIC_DEPENDENCY_DRIFT')
        extra.update(baseline(root.parents[1],candidate.parents[1]));paths=trace_article(root,downloads,pack,out/'article11_original',articles,staged)
        expected=B.load(pack/'R2_TRACE_PATHS.json');archive_ref=B.load(pack/'F10_ARCHIVE_REFERENCE_SHA256.json')
        if set(archive_ref)!=set(expected):raise ValueError('F10_ARCHIVE_REFERENCE_MISMATCH')
        additional,refused=traced_sources(root.parents[1],candidate.parents[1],paths,expected);extra.update(additional);info['trace_sources_refused']=refused
        info['article11_source_count']=len(additional);info['article11_archive_matching_count']=sum(h==archive_ref[n] for n,h in additional.items());info['article11_archive_differing_paths']=[n for n,h in additional.items() if h!=archive_ref[n]]
        B.dump(out/'F10_SOURCE_SHA256.json',additional)
        print('ARTICLE11_SOURCE_COUNT='+str(len(additional)),flush=True)
        info['synthetic_git_head']=git_snapshot(candidate.parents[1]);info['historical_git_provenance_copied']=False
        B.dump(out/'CANDIDATE_CONTEXT_MANIFEST.json',{'source':inv,'public':public,'extra_repo_sources':extra})
        result=D.arm(candidate,downloads,pack,out/'candidate_targeted',nodes,staged,candidate.parents[1].parent);info['targeted_outcomes']=result['outcomes'];info['targeted_green']=result['outcomes']=={'PASS':25}
        if a.full_if_green and info['targeted_green']:
            full=out/'native_full';full.mkdir()
            with tempfile.TemporaryDirectory(prefix='p1-s35-r2-full-') as td:
                scratch=Path(td).resolve();observer=scratch/'observer';observer.mkdir();shutil.copy2(pack/'s35_baseline_capture.py',observer/'s35_baseline_capture.py')
                env,stage_dir=B.make_env(candidate,scratch,observer,full);env['GIT_CEILING_DIRECTORIES']=str(candidate.parents[1].parent)
                stage=B.stage(downloads,stage_dir)
                if stage['required_missing'] or stage['staged']!=staged:raise ValueError('HISTORICAL_INPUT_DRIFT')
                proc=subprocess.run(B.native_pytest_command(env,scratch),cwd=candidate,env=env)
                native=B.load(full/'NATIVE_NODE_INVENTORY.json');delta=R.compare_reference(B.load(pack/'R2_NATIVE_NODE_INVENTORY.json'),native);B.dump(full/'NATIVE_DELTA_R2.json',delta);info['native_outcomes']=native['outcomes'];info['native_reference_matches']=proc.returncode==0 and delta['baseline_matches']
        info['complete']=True
    except Exception as e:info['blocker']=type(e).__name__+':'+str(e);print('HOLD:'+info['blocker'],flush=True)
    finally:
        try:
            B.check(root,pins);B.check(pack,B.load(pack/'MANIFEST.json')['pack_sha256']);B.check(downloads,{n:v['sha256'] for n,v in staged.items()});B.check(root.parents[1],extra)
            if inv is not None:B.check(candidate,inv['candidate_sha256']);B.check(candidate.parents[1],extra)
            for scope,src,dst in [('runtime',root,candidate),('repo',root.parents[1],candidate.parents[1])]:
                B.check(src,public[scope]['copied_or_present_sha256'])
                if info.get('complete'):B.check(dst,public[scope]['copied_or_present_sha256'])
            info['checked_inputs_unchanged']=True
        except Exception as e:info['checked_inputs_unchanged']=False;info['integrity_blocker']=str(e)
        B.dump(out/'RESULT.json',info);archive=out.with_suffix('.zip')
        with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED) as z:
            for f in sorted(out.rglob('*')):
                if f.is_file() and (f.suffix=='.json' or (f.suffix=='.py' and out/'SOURCE_REVIEW' in f.parents)):z.write(f,f.relative_to(out).as_posix())
        print('S35_B2A_R3_RESULT='+json.dumps(info,ensure_ascii=False)+'\nS35_B2A_R3_REPORT_ZIP='+str(archive)+'\nKX108_ONLY\nFREEZE=HOLD\nRELEASE=HOLD',flush=True)
    return 0 if info['complete'] and info['checked_inputs_unchanged'] and info.get('targeted_green') else 1
if __name__=='__main__':raise SystemExit(main())
