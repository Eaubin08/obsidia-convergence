"""Integrate shared native ticket consumption for Writer into verified B2F candidate."""
import argparse, json, os, secrets, shutil, subprocess, sys, tempfile, uuid, zipfile
from datetime import datetime
from pathlib import Path
import run_s35b1 as B
import run_s35b2a as R
import run_s35b2a_r3 as C
import run_s35b2a_diagnostic as D
import public_artifacts as A

POST='scripts/obsidia_kx108_decision_store.py'
C357='tests/integration/test_p1_c357_kx108_post_authenticity_v1.py'
K1='tests/integration/test_kx108_world_action_additive_v0.py'
WRITER='scripts/obsidia_governed_writer_v1.py'
CAP='scripts/obsidia_governed_write_capability_v1.py'
P=Path(__file__).resolve().parent

def load_plan(pack):
    report=B.load(pack/'B2F_RESULT.json');m=B.load(pack/'B2F_CANDIDATE_CONTEXT_MANIFEST.json');patches=B.load(pack/'B2G_PATCHSET.json')
    if report.get('qualification_outcomes')!={'PASS':160,'FAIL':0,'ERROR':0,'SKIP':0} or report.get('migration_outcomes')!={'PASS':3} or not report.get('complete'):raise ValueError('B2F_QUALIFICATION_NOT_GREEN')
    if report['native_outcomes']!={'PASS':711,'SKIP':124} or not report['native_reference_matches'] or not report['checked_inputs_unchanged'] or not report['qualification_green'] or not report['migration_green'] or report['sovereign_registry_changed'] or report['sovereign_gate_logic_changed'] or report['phase_candidate_authorizing']:raise ValueError('B2F_REFERENCE_NOT_GREEN')
    pins=m['source']['candidate_sha256'];extra=m['extra_repo_sources'];public=m['public']
    if len(pins)!=231 or len(extra)!=34 or set(patches)!={CAP}:raise ValueError('B2F_MANIFEST_SHAPE')
    if any(pins[n]!=v['before'] for n,v in patches.items()):raise ValueError('PATCH_PREIMAGE_MISMATCH')
    if set(extra)-set(B.load(pack/'F10_ARCHIVE_REFERENCE_SHA256.json'))!={C.BASELINES[0]}:raise ValueError('EXTRA_REPO_SOURCE_SET')
    if set(public['runtime']['copied_or_present_sha256'])!=set(A.RUNTIME_PUBLIC) or set(public['repo']['copied_or_present_sha256'])!=set(A.REPO_PUBLIC):raise ValueError('PUBLIC_SET')
    if R.compare_reference(B.load(pack/'R2_NATIVE_NODE_INVENTORY.json'),B.load(pack/'B2F_NATIVE_NODE_INVENTORY.json'))['baseline_matches'] is not True:raise ValueError('B2F_NODE_DRIFT')
    return report,m,patches

def review(root,m,pins):
    B.check(root,pins);B.check(root.parents[1],m['extra_repo_sources'])
    for scope,src in [('runtime',root),('repo',root.parents[1])]:B.check(src,m['public'][scope]['copied_or_present_sha256'])

def clone(root,candidate,m,patches,pack):
    pins=m['source']['candidate_sha256'];review(root,m,pins)
    inv=R.stage_source(root,candidate,pins,pins,patches,pack)
    for scope,src,dst in [('runtime',root,candidate),('repo',root.parents[1],candidate.parents[1])]:
        wanted=m['public'][scope]['copied_or_present_sha256'];r=A.stage_public(src,dst,wanted)
        if r['missing'] or r['copied_or_present_sha256']!=wanted:raise ValueError('PUBLIC_COPY_DRIFT')
    for n,h in m['extra_repo_sources'].items():
        if C.copy_code(root.parents[1],candidate.parents[1],n)!=h:raise ValueError('REPO_COPY_DRIFT')
    review(root,m,pins);review(candidate,m,inv['candidate_sha256']);return inv

def qualification(candidate,out,pack):
    import xml.etree.ElementTree as ET
    out.mkdir()
    with tempfile.TemporaryDirectory(prefix='p1-s35b2g-qualification-') as td:
        scratch=Path(td).resolve();observer=scratch/'observer';observer.mkdir();env,_=B.make_env(candidate,scratch,observer,out);lab=pack/'qualification_tests'
        env.update(PYTHONPATH=os.pathsep.join(map(str,(lab,candidate,candidate/'scripts'))),P1_LAB_RUNTIME=str(candidate),S34_D_LAB_ROOT=str(scratch),OBSIDIA_ENV='TEST',OBSIDIA_KX108_SECRET_KEY=secrets.token_hex(32),GIT_CEILING_DIRECTORIES=str(candidate.parents[1].parent))
        xml=out/'QUALIFICATION.xml'
        cmd=[sys.executable,'-B','-m','pytest','-q','-ra','--tb=short','-p','no:cacheprovider','--basetemp',str(scratch/'temp'/'qualification'),'--junitxml',str(xml),'test_b2b_post_transport.py','test_native_integration.py','test_qualification_pre.py','test_historical_pre.py','test_post_refusal_reconciliation.py','test_native_k1_evidence.py','test_native_phase_contract.py','test_native_phase_rules.py','test_native_writer_binding.py','test_native_shared_reservation.py']
        proc=subprocess.run(cmd,cwd=lab,env=env)
        cases=ET.parse(xml).getroot().findall('.//testcase') if xml.is_file() else []
        counts={k:0 for k in ('PASS','FAIL','ERROR','SKIP')}
        for x in cases:counts[next((v for t,v in [('failure','FAIL'),('error','ERROR'),('skipped','SKIP')] if x.find(t)is not None),'PASS')]+=1
        B.dump(out/'FAILURE_CASES.json',[{'class':x.get('classname'),'name':x.get('name'),'outcome':next(v for t,v in [('failure','FAIL'),('error','ERROR'),('skipped','SKIP')] if x.find(t)is not None)} for x in cases if any(x.find(t)is not None for t in ('failure','error','skipped'))])
        xml.unlink(missing_ok=True);B.dump(out/'OUTCOMES.json',counts)
        return proc.returncode==0 and counts=={'PASS':177,'FAIL':0,'ERROR':0,'SKIP':0},counts

def main():
    a=argparse.ArgumentParser();a.add_argument('--candidate',required=True);a.add_argument('--downloads',default=str(Path.home()/'Downloads'));a.add_argument('--native-baseline',action='store_true');args=a.parse_args()
    if os.name!='nt':raise SystemExit('HOLD_WINDOWS_REQUIRED')
    root=R.safe_root(Path(args.candidate).absolute());downloads=R.safe_root(Path(args.downloads).absolute());pack=R.safe_root(P)
    if root.parents[2]!=downloads or not root.parents[1].name.startswith('P1_B2F_') or root.name!='g1_g2_runtime_v1' or root.parent.name!='assembly' or root==pack or root in pack.parents or pack in root.parents:raise SystemExit('HOLD_B2F_PATH_ISOLATION')
    B.check(pack,B.load(pack/'MANIFEST.json')['pack_sha256']);report,m,patches=load_plan(pack)
    if root!=Path(report['candidate_path']).resolve(strict=True):raise SystemExit('HOLD_B2F_PATH_MISMATCH')
    staged=B.load(pack/'R2_STAGED_DEPENDENCY_INVENTORY.json')['staged'];B.check(downloads,{n:v['sha256'] for n,v in staged.items()})
    ident=datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:6];out=downloads/('P1_S35_B2G_REPORT_'+ident);out.mkdir();candidate=downloads/('P1_B2G_'+ident)/'assembly'/'g1_g2_runtime_v1'
    info={'schema':'P1_S35_B2G_NATIVE_WRITER_K1_SHARED_RESERVATION_V1','candidate_path':str(candidate),'prior_candidate_path':str(root),'production_installation':False,'production_authority':False,'independent_attestation':False,'anti_rollback_proven':False,'freeze':'HOLD','release':'HOLD','native_historical_skip_lifted':0,'complete':False,'phase_specific_post_qualification_integrated':False,'full_post_writer_provenance_authenticated':False,'unmeasured_legacy_path_changed':False,'guard_changed':False,'writer_capability_binding_integrated':False,'writer_stable_handle_integrated':False,'writer_journal_authentication_integrated':False,'writer_os_confinement_proven':False,'global_cross_rail_single_use_proven':False,'writer_k1_shared_default_store_integrated':False,'c2_shared_reservation_integrated':False,'shared_nonce_store_authenticated':False,'writer_sovereign_post_verified':False,'writer_existing_file_windows_only':True,'writer_legacy_profile_narrowed':True,'writer_recovery_integrated':False,'writer_journal_global_antirollback_proven':False,'sovereign_registry_changed':False,'sovereign_gate_logic_changed':False,'phase_candidate_rules_integrated':False,'phase_candidate_crypto_review_integrated':False,'phase_candidate_authorizing':False};inv=None
    print('S35_B2G_REPORT_DIR='+str(out),flush=True)
    try:
        inv=clone(root,candidate,m,patches,pack);info['synthetic_git_head']=C.git_snapshot(candidate.parents[1]);info['native_modules_changed']=1;info['native_modules_added']=0;info['phase_candidate_rules_integrated']=True;info['phase_candidate_crypto_review_integrated']=True;info['writer_k1_shared_default_store_integrated']=True;info['writer_capability_binding_integrated']=True;info['writer_stable_handle_integrated']=True;info['writer_journal_authentication_integrated']=True;info['historical_test_files_migrated']=0;info['measured_pre_contract_review_integrated']=True;info['measured_post_structural_result_review_integrated']=True;info['historical_git_provenance_copied']=False
        B.dump(out/'CANDIDATE_CONTEXT_MANIFEST.json',{'source':inv,'public':m['public'],'extra_repo_sources':m['extra_repo_sources']})
        info['qualification_green'],info['qualification_outcomes']=qualification(candidate,out/'qualification',pack)
        info['writer_physical_windows_qualification']=info['qualification_green']
        nodes=[n['nodeid'] for n in B.load(pack/'R2_NATIVE_NODE_INVENTORY.json')['nodes'] if n['nodeid'].startswith(C357+'::') or n['nodeid']==K1+'::test_all_existing_k1_function_bodies_unchanged_except_phase_dispatch']
        if len(nodes)!=3:raise ValueError('MIGRATION_NODE_SET')
        r=D.arm(candidate,downloads,pack,out/'historical_migration',nodes,staged,candidate.parents[1].parent);info['migration_outcomes']=r['outcomes'];info['migration_green']=r['outcomes']=={'PASS':3}
        if args.native_baseline and info['qualification_green'] and info['migration_green']:
            full=out/'native_full';full.mkdir()
            with tempfile.TemporaryDirectory(prefix='p1-s35b2g-native-') as td:
                scratch=Path(td).resolve();observer=scratch/'observer';observer.mkdir();shutil.copy2(pack/'s35_baseline_capture.py',observer/'s35_baseline_capture.py')
                env,stage_dir=B.make_env(candidate,scratch,observer,full);env['GIT_CEILING_DIRECTORIES']=str(candidate.parents[1].parent);s=B.stage(downloads,stage_dir)
                if s['required_missing'] or s['staged']!=staged:raise ValueError('HISTORICAL_INPUT_DRIFT')
                proc=subprocess.run(B.native_pytest_command(env,scratch),cwd=candidate,env=env);r=B.load(full/'NATIVE_NODE_INVENTORY.json');delta=R.compare_reference(B.load(pack/'R2_NATIVE_NODE_INVENTORY.json'),r);B.dump(full/'NATIVE_DELTA_R2.json',delta);info['native_outcomes']=r['outcomes'];info['native_reference_matches']=proc.returncode==0 and delta['baseline_matches']
        info['complete']=True
    except Exception as e:info['blocker']=type(e).__name__+':'+str(e);print('HOLD:'+info['blocker'],flush=True)
    finally:
        try:
            review(root,m,m['source']['candidate_sha256']);B.check(pack,B.load(pack/'MANIFEST.json')['pack_sha256']);B.check(downloads,{n:v['sha256'] for n,v in staged.items()})
            if inv is not None:review(candidate,m,inv['candidate_sha256'])
            info['checked_inputs_unchanged']=True
        except Exception as e:info['checked_inputs_unchanged']=False;info['integrity_blocker']=str(e)
        B.dump(out/'RESULT.json',info);archive=out.with_suffix('.zip')
        with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED) as z:
            for f in sorted(out.rglob('*.json')):z.write(f,f.relative_to(out).as_posix())
        print('S35_B2G_RESULT='+json.dumps(info,ensure_ascii=False)+'\nS35_B2G_REPORT_ZIP='+str(archive)+'\nKX108_ONLY\nFREEZE=HOLD\nRELEASE=HOLD',flush=True)
    return 0 if info['complete'] and info['checked_inputs_unchanged'] and info.get('qualification_green') and info.get('migration_green') and (not args.native_baseline or info.get('native_reference_matches')) else 1
if __name__=='__main__':raise SystemExit(main())
