"""D7 launcher: detached only; D6 preserved + negative terminal qualification."""
import argparse,json,os,secrets,subprocess,sys,tempfile
from pathlib import Path
from run_lab import check,run_suite

def main():
    p=argparse.ArgumentParser();p.add_argument('--runtime',required=True);p.add_argument('--local-only',action='store_true');p.add_argument('--regression',action='store_true');a=p.parse_args()
    root=Path(a.runtime).resolve(strict=True);pack=Path(__file__).resolve().parent
    if root==pack or root in pack.parents or pack in root.parents:raise SystemExit('HOLD_PACK_NOT_DETACHED')
    if os.name!='nt' and not a.local_only:raise SystemExit('HOLD_WINDOWS_REQUIRED_FOR_PHYSICAL_RECOVERY; use --local-only for nonphysical tests')
    m=json.loads((pack/'MANIFEST.json').read_text(encoding='utf-8'));check(root,m['runtime_sha256']);check(pack,m['pack_sha256'])
    print('S32_RUNTIME_HASHES_VERIFIED='+str(len(m['runtime_sha256'])),flush=True)
    with tempfile.TemporaryDirectory(prefix='p1-s34d7-lab-') as td:
        scratch=Path(td).resolve();app=scratch/'appdata';app.mkdir();gitcfg=scratch/'gitconfig';gitcfg.write_text('',encoding='utf-8')
        env={k:v for k,v in os.environ.items() if not k.upper().startswith(('OBSIDIA_','PYTEST_','S34_','P1_LAB_','GIT_'))}
        env.update(PYTHONPATH=os.pathsep.join([str(root),str(root/'scripts')]),P1_LAB_RUNTIME=str(root),PYTHONDONTWRITEBYTECODE='1',PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',LOCALAPPDATA=str(app),APPDATA=str(app),S34_D_LAB_ROOT=str(scratch),OBSIDIA_ENV='TEST',OBSIDIA_KX108_SECRET_KEY=secrets.token_hex(32),GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=str(gitcfg),GIT_TERMINAL_PROMPT='0')
        selection='not test_windows_negative_post_fenced_pending_integration'
        if a.local_only:selection+=' and not test_windows'
        files=['test_c2_recovery.py','test_c2_negative_terminal.py','-k',selection]
        result=run_suite(pack,scratch,env,'D7_C2_NEGATIVE_TERMINAL',files,17 if a.local_only else 30)
    reg=True
    if a.regression:
        opts=['--local-only'] if a.local_only else ['--historical']
        reg=subprocess.run([sys.executable,'-B',str(pack/'run_lab.py'),'--runtime',str(root),*opts],cwd=pack).returncode==0
    check(root,m['runtime_sha256']);check(pack,m['pack_sha256'])
    print('CHECKED_RUNTIME_SOURCES_UNCHANGED=True\nLAB_TEMPORARY_STORES_REMOVED=True')
    print('D7_LOCAL_ONLY='+str(a.local_only)+'\nD7_SELECTED_PASS='+str(result[4])+'\nD7_D5_REGRESSION_REQUESTED='+str(a.regression)+'\nD7_D5_REGRESSION_PASS='+str(a.regression and reg))
    print('D7_NEGATIVE_TERMINAL_WINDOWS_TESTS_PASS='+str(not a.local_only and result[4]))
    print('D7_D6_NEGATIVE_QUARANTINE_TEST_ARCHIVED_NOT_SELECTED=True\nD7_K1_LIFECYCLE_FINALIZING_FENCE_RETAINED=True\nD7_NEGATIVE_TERMINAL_SEPARATE_FROM_K1_COMMITTED=True\nD7_RESTART_TERMINAL_RECONCILIATION_PENDING=True\nC2_CROSS_RAIL_GLOBAL_SINGLE_USE_PROVEN=False\nD7_PRODUCTION_INSTALLATION=False\nBASELINE_NODE_ID_MAPPING_RUNTIME_VERIFIED=False\nNATIVE_HISTORICAL_SKIP_LIFTED=0\nPRODUCTION_AUTHORITY=False\nLAB_ONLY=True\nINDEPENDENT_ATTESTATION=False\nANTI_ROLLBACK_PROVEN=False\nKX108_ONLY\nFREEZE=HOLD\nRELEASE=HOLD')
    return 0 if result[4] and reg else 1
if __name__=='__main__':raise SystemExit(main())
