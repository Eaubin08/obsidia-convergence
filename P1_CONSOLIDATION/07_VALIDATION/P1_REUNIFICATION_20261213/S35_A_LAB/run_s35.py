"""Consolidated qualification, optional unmodified native baseline. No installation."""
import argparse,json,os,secrets,subprocess,sys,tempfile,uuid,zipfile,shutil,xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from run_lab import check,sha,run_suite
from s35_inventory import reconcile

def write_json(path,value):
    with path.open('x',encoding='utf-8') as f:json.dump(value,f,indent=2,ensure_ascii=False)

def make_env(root,scratch,pack,*,lab):
    app=scratch/'appdata';app.mkdir();gitcfg=scratch/'gitconfig';gitcfg.write_text('',encoding='utf-8')
    env={k:v for k,v in os.environ.items() if not k.upper().startswith(('OBSIDIA_','PYTEST_','S34_','S35_','P1_LAB_','GIT_'))}
    env.update(PYTHONPATH=os.pathsep.join([str(pack),str(root),str(root/'scripts')]),P1_LAB_RUNTIME=str(root),PYTHONDONTWRITEBYTECODE='1',PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',LOCALAPPDATA=str(app),APPDATA=str(app),S34_D_LAB_ROOT=str(scratch),GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=str(gitcfg),GIT_TERMINAL_PROMPT='0')
    if lab:env.update(OBSIDIA_ENV='TEST',OBSIDIA_KX108_SECRET_KEY=secrets.token_hex(32))
    else:
        home=scratch/'home';home.mkdir();env.update(HOME=str(home),USERPROFILE=str(home))
    return env

def suites(local):
    post='not test_d_e_pre_gate_hold_or_block_rejected and not test_f_pre_approval_id_mismatch_rejected and not test_g_pre_eah_mismatch_rejected and not test_j_valid_linked_post_executes_kernel_once and not test_22_post_allow_keeps_eligible and not test_23f_unlinked_post_record_holds'
    sel='not test_windows_negative_post_fenced_pending_integration'+(' and not test_windows' if local else '')
    k1=['-k','crash_after_authorization_before_write or head_drift_after_authorization or unapproved_patch_bytes or multiple_operations or delete_is_not_authorized or changed_canonical_source or unresolved_wal_blocks'] if local else []
    rows=[('PRE',['test_qualification_pre.py','test_historical_pre.py'],17),('POST_HISTORICAL',['test_historical_post.py','-k',post],15),('POST_RECONCILIATION',['test_post_qualification.py','test_post_refusal_reconciliation.py'],24),('K1_TICKET',['test_k1_evidence.py']+(['-k','not windows_native'] if local else []),10 if local else 11),('K1_HISTORICAL',['test_k1_historical.py',*k1],7 if local else 56),('C2_D4_PILOT',['test_c2_pilot.py'],16),('C2_D5_RECONCILIATION',['test_c2_reconciliation.py'],9),('SHARED_K1_BINDING',['test_missing_k1_binding.py']+(['-k','not test_exact_pre_approved_action_can_issue_and_consume_once'] if local else []),10 if local else 11),('SHARED_K1_TICKETS',['test_missing_k1_ticket.py']+(['-k','not test_production_without_kernel_secret_authenticates_nothing'] if local else []),11 if local else 12),('C2_D7_WAL',['test_c2_recovery.py','test_c2_negative_terminal.py','-k',sel],17 if local else 30),('CROSS_RAIL_RESERVATION',['test_s35_cross_rail.py'],2)]
    if not local:rows.append(('C2_CONSOLIDATED_ORIGINAL_BODIES',['test_s35_c2_consolidated.py'],20))
    return rows

def main():
    p=argparse.ArgumentParser();p.add_argument('--runtime',required=True);p.add_argument('--local-only',action='store_true');p.add_argument('--native-baseline',action='store_true',help='ALSO execute the native global suite in its checkout, without candidate overlay, in isolated test environment');p.add_argument('--output');a=p.parse_args()
    root=Path(a.runtime).resolve(strict=True);pack=Path(__file__).resolve().parent
    if root==pack or root in pack.parents or pack in root.parents:raise SystemExit('HOLD_PACK_NOT_DETACHED')
    if os.name!='nt' and not a.local_only:raise SystemExit('HOLD_WINDOWS_REQUIRED')
    if a.native_baseline and a.local_only:raise SystemExit('HOLD_NATIVE_BASELINE_REQUIRES_WINDOWS')
    m=json.loads((pack/'MANIFEST.json').read_text(encoding='utf-8'));check(root,m['runtime_sha256']);check(pack,m['pack_sha256'])
    extra={}
    for name in ('scripts/obsidure_proposal_reader_v1.py','periphery/world_calls/k1_dpapi_bootstrap.py'):
        f=root/name
        if f.is_file() and not f.is_symlink() and root in f.resolve().parents:extra[name]=sha(f)
        elif not a.local_only:raise SystemExit('HOLD_NATIVE_DEPENDENCY:'+name)
    output=Path(a.output).resolve() if a.output else Path.home()/'Downloads'/('P1_S35_A_REPORT_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:6])
    if output==root or root in output.parents or output==pack or pack in output.parents:raise SystemExit('HOLD_REPORT_PATH')
    output.mkdir(parents=True,exist_ok=False)
    print('S32_RUNTIME_HASHES_VERIFIED='+str(len(m['runtime_sha256']))+'\nS35_REPORT_DIR='+str(output),flush=True)
    campaigns=[]
    for label,files,expected in suites(a.local_only):
        with tempfile.TemporaryDirectory(prefix='p1-s35a-'+label.lower()+'-') as td:
            scratch=Path(td).resolve();env=make_env(root,scratch,pack,lab=True)
            result=run_suite(pack,scratch,env,label,files,expected)
            xml=scratch/(label+'.xml');nodes=[]
            if xml.is_file():
                for x in ET.parse(xml).getroot().findall('.//testcase'):
                    outcome=next((k.upper() for k in ('failure','error','skipped') if x.find(k) is not None),'PASS')
                    nodes.append({'name':x.get('name'),'class':x.get('classname'),'outcome':outcome})
            campaigns.append({'label':label,'expected':expected,'passed':result[0],'failed':result[1],'errors':result[2],'skips':result[3],'complete':result[4],'nodes':nodes})
    check(root,m['runtime_sha256']);check(root,extra);check(pack,m['pack_sha256'])
    expected=sum(x['expected'] for x in campaigns);passed=sum(x['passed'] for x in campaigns);green=all(x['complete'] for x in campaigns)
    summary={'schema':'P1_S35_A_CONSOLIDATED_QUALIFICATION_V1','local_only':a.local_only,'expected':expected,'passed':passed,'all_selected_pass':green,'campaigns':campaigns,'native_historical_skip_lifted':0,'production_installation':False,'production_authority':False,'qualification_only':True,'independent_attestation':False,'anti_rollback_proven':False,'release':'HOLD','freeze':'HOLD','native_runtime_hashes_verified':len(m['runtime_sha256'])}
    write_json(output/'QUALIFICATION_REPORT.json',summary)
    print(f'S35_SELECTED_PASS={passed}/{expected}\nS35_SELECTED_ALL_PASS={green}',flush=True)
    baseline_ok=True
    if a.native_baseline:
        print('NATIVE_BASELINE_MODE=ORIGINAL_RUNTIME_WITHOUT_CANDIDATE_OVERLAY',flush=True)
        with tempfile.TemporaryDirectory(prefix='p1-s35a-native-baseline-') as td:
            scratch=Path(td).resolve();env=make_env(root,scratch,pack,lab=False);env['S35_BASELINE_REPORT']=str(output/'NATIVE_NODE_INVENTORY.json')
            plugin_dir=scratch/'observer';plugin_dir.mkdir();shutil.copy2(pack/'s35_baseline_capture.py',plugin_dir/'s35_baseline_capture.py')
            env['PYTHONPATH']=os.pathsep.join([str(plugin_dir),str(root),str(root/'scripts')])
            env.pop('S34_D_LAB_ROOT',None);env.pop('P1_LAB_RUNTIME',None)
            cmd=[sys.executable,'-B','-m','pytest','-q','-ra','--tb=short','-p','s35_baseline_capture','-p','no:cacheprovider','--basetemp',str(scratch/'pytest')]
            proc=subprocess.run(cmd,cwd=root,env=env)
        check(root,m['runtime_sha256']);check(root,extra);check(pack,m['pack_sha256'])
        if (output/'NATIVE_NODE_INVENTORY.json').is_file():
            report=json.loads((output/'NATIVE_NODE_INVENTORY.json').read_text(encoding='utf-8'));mapped=reconcile(report,root,pack);mapped['native_collected']=report['collected'];mapped['native_outcomes']=report['outcomes'];mapped['native_exit_code']=proc.returncode
            write_json(output/'NATIVE_SKIP_RECONCILIATION.json',mapped)
            baseline_ok=proc.returncode==0 and mapped['baseline_node_id_mapping_verified'] and report['collected']==836 and report['outcomes']=={'PASS':712,'SKIP':124}
            print('S35_NATIVE_BASELINE_OUTCOMES='+json.dumps(report['outcomes'])+'\nS35_NATIVE_BASELINE_MATCH='+str(baseline_ok)+'\nBASELINE_NODE_ID_MAPPING_RUNTIME_VERIFIED='+str(mapped['baseline_node_id_mapping_verified']),flush=True)
        else:baseline_ok=False;print('HOLD_NATIVE_INVENTORY_MISSING',flush=True)
    print('CHECKED_RUNTIME_SOURCES_UNCHANGED=True\nNATIVE_HISTORICAL_SKIP_LIFTED=0\nPRODUCTION_INSTALLATION=False\nPRODUCTION_AUTHORITY=False\nINDEPENDENT_ATTESTATION=False\nANTI_ROLLBACK_PROVEN=False\nKX108_ONLY\nFREEZE=HOLD\nRELEASE=HOLD\nS35_REPORT_DIR='+str(output),flush=True)
    archive=output.with_suffix('.zip')
    with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED) as z:
        for f in sorted(output.glob('*.json')):z.write(f,f.name)
    print('S35_REPORT_ZIP='+str(archive),flush=True)
    return 0 if green and baseline_ok else 1
if __name__=='__main__':raise SystemExit(main())
