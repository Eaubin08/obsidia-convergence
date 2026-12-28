"""Controlled four-arm differential. No installation or policy change."""
import argparse,json,os,shutil,subprocess,sys,tempfile,uuid,zipfile
from datetime import datetime
from pathlib import Path
import run_s35b1 as B
import run_s35b2a as R
import public_artifacts as A

def select_nodes(delta,reference,observed):
    a={r['nodeid']:r['outcome'] for r in reference['nodes']};b={r['nodeid']:r['outcome'] for r in observed['nodes']}
    if len(a)!=835 or set(a)!=set(b) or len(b)!=835:raise ValueError('INVENTORY_MISMATCH')
    nodes=[r['nodeid'] for r in delta['changed_nodes']]
    actual={n for n in a if a[n]!=b[n]}
    if len(nodes)!=25 or len(set(nodes))!=25 or actual!=set(nodes) or any(a[n]!='PASS' or b[n]!='FAIL' for n in nodes):raise ValueError('DELTA_MISMATCH')
    # Preserve native collection order instead of alphabetically reordering.
    return [n for n in a if n in actual]

def classify(nodes,arms):
    maps={k:{r['nodeid']:r['outcome'] for r in v['nodes']} for k,v in arms.items()}
    if any(set(m)!=set(nodes) for m in maps.values()):raise ValueError('ARM_NODE_MISMATCH')
    result=[]
    for n in nodes:
        o,u,p=(maps[k][n] for k in ('original','unpatched','patched'))
        if o!='PASS':label='ORIGINAL_NOT_REPRODUCED'
        elif u=='PASS' and p=='FAIL':label='PATCH_ASSOCIATED'
        elif u=='FAIL' and p=='FAIL':label='COPY_CONTEXT_ASSOCIATED'
        elif u=='PASS' and p=='PASS':label='NOT_REPRODUCED_IN_SELECTION'
        elif u=='FAIL' and p=='PASS':label='COPY_FAILURE_PATCH_REPAIRED'
        else:label='OTHER_OUTCOME_REQUIRES_REVIEW'
        result.append(dict(nodeid=n,original=o,unpatched=u,patched=p,classification=label))
    return result

def arm(root,downloads,pack,out,nodes,expected_staged,ceiling=None):
    out.mkdir()
    with tempfile.TemporaryDirectory(prefix='p1-s35-diff-') as td:
        scratch=Path(td).resolve();observer=scratch/'observer';observer.mkdir()
        for n in ('s35_baseline_capture.py','s35_failure_frames.py'):shutil.copy2(pack/n,observer/n)
        env,stage_dir=B.make_env(root,scratch,observer,out)
        if ceiling is not None:env['GIT_CEILING_DIRECTORIES']=str(ceiling)
        staged=B.stage(downloads,stage_dir)
        if staged['required_missing'] or staged['staged']!=expected_staged:raise ValueError('HISTORICAL_INPUT_DRIFT')
        env.update(S35_FRAME_ROOT=str(root),S35_FRAME_REPORT=str(out/'FAILURE_FRAMES.json'))
        cmd=B.native_pytest_command(env,scratch)+['-p','s35_failure_frames',*nodes]
        # Full exception text is shown locally by pytest, but not included in report ZIP.
        proc=subprocess.run(cmd,cwd=root,env=env)
        inv=B.load(out/'NATIVE_NODE_INVENTORY.json')
        if set(r['nodeid'] for r in inv['nodes'])!=set(nodes) or inv['collected']!=len(nodes):raise ValueError('ARM_COLLECTION_MISMATCH')
        if proc.returncode not in (0,1):raise ValueError('ARM_PYTEST_INTERRUPTED:'+str(proc.returncode))
        B.check(downloads,{n:v['sha256'] for n,v in staged['staged'].items()})
        return inv

def main():
    a=argparse.ArgumentParser();a.add_argument('--runtime',required=True);a.add_argument('--downloads',default=str(Path.home()/'Downloads'));a=a.parse_args()
    if os.name!='nt':raise SystemExit('HOLD_WINDOWS_REQUIRED')
    root=R.safe_root(Path(a.runtime).absolute());downloads=R.safe_root(Path(a.downloads).absolute());pack=R.safe_root(Path(__file__).absolute().parent)
    if any(root==p or root in p.parents or p in root.parents for p in (downloads,pack)):raise SystemExit('HOLD_PATH_ISOLATION')
    B.check(pack,B.load(pack/'MANIFEST.json')['pack_sha256'])
    m=B.load(pack/'R1_CANDIDATE_SOURCE_MANIFEST.json');prior=B.load(pack/'R1_S35_B2A_RESULT.json');patches=B.load(pack/'PATCHSET.json')
    if len(m['source_sha256'])!=229 or m['patches']!=patches or prior['targeted_outcomes']!={'PASS':36,'FAIL':0,'ERROR':0,'SKIP':0} or prior['native_outcomes']!={'PASS':686,'SKIP':124,'FAIL':25}:raise SystemExit('HOLD_R1_REPORT_MISMATCH')
    B.check(root,m['source_sha256'])
    nodes=select_nodes(B.load(pack/'R1_NATIVE_DELTA_R2.json'),B.load(pack/'R2_NATIVE_NODE_INVENTORY.json'),B.load(pack/'R1_NATIVE_NODE_INVENTORY.json'))
    staged=B.load(pack/'R2_STAGED_DEPENDENCY_INVENTORY.json')['staged'];B.check(downloads,{n:v['sha256'] for n,v in staged.items()})
    output=downloads/('P1_S35_B2A_DIFFERENTIAL_REPORT_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:6]);output.mkdir()
    print('S35_DIFFERENTIAL_REPORT_DIR='+str(output),flush=True)
    info={'schema':'P1_S35_B2A_DIFFERENTIAL_V2','selected_nodes':25,'production_installation':False,'production_authority':False,'native_historical_skip_lifted':0,'freeze':'HOLD','release':'HOLD','independent_attestation':False,'anti_rollback_proven':False,'diagnostic_complete':False}
    arms={};public=None
    try:
        print('DIFFERENTIAL_ARM=original',flush=True)
        arms['original']=arm(root,downloads,pack,output/'original',nodes,staged)
        # Both copies have identical layout and source inventory, differing only by three pinned patches.
        with tempfile.TemporaryDirectory(prefix='p1dx-') as td:
            base=Path(td).resolve()
            for k,ps in (('unpatched',{}),('patched',patches)):
                dest=base/k/'assembly'/'g1_g2_runtime_v1'
                inv=R.stage_source(root,dest,m['source_sha256'],m['source_sha256'],ps,pack)
                if inv['candidate_sha256']!=(m['candidate_sha256'] if ps else m['source_sha256']):raise ValueError('COPY_HASH_MISMATCH')
                print('DIFFERENTIAL_ARM='+k,flush=True)
                arms[k]=arm(dest,downloads,pack,output/k,nodes,staged,base/k)
                B.check(dest,inv['candidate_sha256'])
            rows=classify(nodes,arms);B.dump(output/'THREE_ARM_NODE_RESULTS.json',rows)
            # Fourth arm: restore only ten named public dependencies, no Git metadata.
            k='patched_public';dest=base/k/'assembly'/'g1_g2_runtime_v1'
            inv=R.stage_source(root,dest,m['source_sha256'],m['source_sha256'],patches,pack)
            if inv['candidate_sha256']!=m['candidate_sha256']:raise ValueError('PUBLIC_ARM_SOURCE_MISMATCH')
            public={'runtime':A.stage_public(root,dest,A.RUNTIME_PUBLIC),'repo':A.stage_public(root.parents[1],dest.parents[1],A.REPO_PUBLIC)}
            B.dump(output/'PUBLIC_DEPENDENCY_INVENTORY.json',public)
            print('DIFFERENTIAL_ARM='+k,flush=True)
            arms[k]=arm(dest,downloads,pack,output/k,nodes,staged,base/k)
            B.check(dest,inv['candidate_sha256']);B.check(dest,public['runtime']['copied_or_present_sha256']);B.check(dest.parents[1],public['repo']['copied_or_present_sha256'])
        rows=classify(nodes,arms)
        public_map={r['nodeid']:r['outcome'] for r in arms['patched_public']['nodes']}
        for r in rows:r['patched_public']=public_map[r['nodeid']];r['public_restoration_recovered']=r['patched']=='FAIL' and r['patched_public']=='PASS'
        B.dump(output/'DIFFERENTIAL_NODE_RESULTS.json',rows)
        info['public_restoration_recovered']=sum(r['public_restoration_recovered'] for r in rows)
        from collections import Counter
        info['classification']=dict(Counter(r['classification'] for r in rows));info['arms']={k:v['outcomes'] for k,v in arms.items()};info['diagnostic_complete']=True
    except Exception as e:info['blocker']=type(e).__name__+':'+str(e);print('HOLD:'+info['blocker'],flush=True)
    finally:
        try:
            B.check(root,m['source_sha256']);B.check(pack,B.load(pack/'MANIFEST.json')['pack_sha256']);B.check(downloads,{n:v['sha256'] for n,v in staged.items()})
            if public is not None:B.check(root,public['runtime']['copied_or_present_sha256']);B.check(root.parents[1],public['repo']['copied_or_present_sha256'])
            info['checked_inputs_unchanged']=True
        except Exception as e:info['checked_inputs_unchanged']=False;info['integrity_blocker']=str(e)
        B.dump(output/'RESULT.json',info)
        archive=output.with_suffix('.zip')
        with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED) as z:
            for f in sorted(output.rglob('*.json')):z.write(f,f.relative_to(output).as_posix())
        print('S35_DIFFERENTIAL_RESULT='+json.dumps(info,ensure_ascii=False)+'\nS35_DIFFERENTIAL_REPORT_ZIP='+str(archive)+'\nKX108_ONLY\nFREEZE=HOLD\nRELEASE=HOLD',flush=True)
    return 0 if info['diagnostic_complete'] and info['checked_inputs_unchanged'] and not info.get('blocker') else 1
if __name__=='__main__':raise SystemExit(main())
