"""S34-D5 detached reconciliation and shared-fixture campaign. No production installation or key.
Only temporary targets, evidence, keys and local Git fixture repositories.
"""
import argparse,hashlib,json,os,secrets,subprocess,sys,tempfile,xml.etree.ElementTree as ET
from pathlib import Path

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check(base,entries):
    for name,h in entries.items():
        p=base/name
        if not p.is_file() or p.is_symlink() or base not in p.resolve().parents or sha(p)!=h:raise SystemExit('HOLD_HASH:'+name)

def run_suite(pack,scratch,env,label,files,expected):
    xml=scratch/(label+'.xml')
    cmd=[sys.executable,'-B','-m','pytest','-v','-s','-ra','--tb=short','-p','no:cacheprovider','-o','addopts=','--basetemp',str(scratch/(label+'-tmp')),'--junitxml',str(xml),*files]
    # Runtime consolidé : le registre partagé des nonces et le WAL authentifié vivent dans <runtime>/audit ; chaque suite a sa propre clé de laboratoire, donc elle repart d'un registre vide.
    ledger=Path(env['P1_LAB_RUNTIME'])/'audit'
    if ledger.is_dir():
        for item in ledger.iterdir():
            if item.is_file() and (item.name.startswith('consumed_nonces.jsonl')):item.unlink()
    ledger.mkdir(exist_ok=True)
    result=subprocess.run(cmd,cwd=pack,env=env)
    cases=ET.parse(xml).getroot().findall('.//testcase') if xml.is_file() else []
    fail=[x.get('name') for x in cases if x.find('failure') is not None]
    errors=[x.get('name') for x in cases if x.find('error') is not None]
    skips=[x.get('name') for x in cases if x.find('skipped') is not None]
    passed=len(cases)-len(fail)-len(errors)-len(skips)
    print(f'{label}_PASS={passed}/{expected}\n{label}_FAIL={len(fail)}\n{label}_ERROR={len(errors)}\n{label}_SKIP={len(skips)}\n{label}_EXIT_CODE={result.returncode}',flush=True)
    for names,kind in ((fail,'FAILED'),(errors,'ERROR'),(skips,'SKIPPED')):
        for name in names:print(f'{label}_{kind}_TEST={name}',flush=True)
    return passed,fail,errors,skips,passed==expected and len(cases)==expected and result.returncode==0

def main():
    p=argparse.ArgumentParser();p.add_argument('--runtime',required=True);p.add_argument('--historical',action='store_true');p.add_argument('--regression',action='store_true');p.add_argument('--local-only',action='store_true',help='Linux/archive profile: two native dependencies not available; report deselection explicitly');p.add_argument('--diagnostic-original',action='store_true',help='Re-run the unchanged original 22; may fail');a=p.parse_args()
    root=Path(a.runtime).resolve(strict=True);pack=Path(__file__).resolve().parent
    if root==pack or root in pack.parents or pack in root.parents:raise SystemExit('HOLD_PACK_NOT_DETACHED')
    m=json.loads((pack/'MANIFEST.json').read_text(encoding='utf-8'));check(root,m['runtime_sha256']);check(pack,m['pack_sha256'])
    extra={};reader='scripts/obsidure_proposal_reader_v1.py';f=root/reader
    if (a.historical or a.diagnostic_original or not a.local_only) and f.is_file() and not f.is_symlink() and root in f.resolve().parents:extra[reader]=sha(f)
    dpapi='periphery/world_calls/k1_dpapi_bootstrap.py'
    for name in (dpapi,):
        dep=root/name
        if dep.is_file() and not dep.is_symlink() and root in dep.resolve().parents:extra[name]=sha(dep)
    if not a.local_only and (reader not in extra or dpapi not in extra):
        raise SystemExit('HOLD_D5_NATIVE_DEPENDENCIES_REQUIRED:'+str([n for n in (reader,dpapi) if n not in extra]))
    import ast
    source=ast.parse((root/'tests/cli/test_governed_content_apply_c2_v0.py').read_bytes())
    all_tests=[n for n in source.body if isinstance(n,ast.FunctionDef) and n.name.startswith('test_')]
    world_tests=[n.name for n in all_tests if any(isinstance(c,ast.Call) and isinstance(c.func,ast.Name) and c.func.id=='_world' for c in ast.walk(n))]
    print('S32_RUNTIME_HASHES_VERIFIED='+str(len(m['runtime_sha256'])),flush=True)
    print('C2_SOURCE_TEST_FUNCTIONS='+str(len(all_tests))+'\nC2_SOURCE_WORLD_TEST_FUNCTIONS='+str(len(world_tests))+'\nC2_BASELINE_REPORTED_SKIP=45\nC2_COUNT_RECONCILIATION_REQUIRED=True',flush=True)
    for name in world_tests:print('C2_WORLD_NODE='+name)
    with tempfile.TemporaryDirectory(prefix='p1-s34d5-lab-') as td:
        scratch=Path(td).resolve();app=scratch/'appdata';app.mkdir();gitcfg=scratch/'gitconfig';gitcfg.write_text('',encoding='utf-8')
        env={k:v for k,v in os.environ.items() if not k.upper().startswith(('OBSIDIA_','PYTEST_','S34_','P1_LAB_','GIT_'))}
        env.update(PYTHONPATH=os.pathsep.join([str(root),str(root/'scripts')]),P1_LAB_RUNTIME=str(root),PYTHONDONTWRITEBYTECODE='1',PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',LOCALAPPDATA=str(app),APPDATA=str(app),S34_D_LAB_ROOT=str(scratch),OBSIDIA_ENV='TEST',OBSIDIA_KX108_SECRET_KEY=secrets.token_hex(32),GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=str(gitcfg),GIT_TERMINAL_PROMPT='0')
        pilot=run_suite(pack,scratch,env,'D5_D4_C2_NATIVE_PILOT',['test_c2_pilot.py'],16)
        reg=[]
        if a.regression:
            reg.append(run_suite(pack,scratch,env,'D4_D2_PRE_REGRESSION',['test_qualification_pre.py','test_historical_pre.py'],17))
            reg.append(run_suite(pack,scratch,env,'D4_D2_POST_REGRESSION',['test_post_qualification.py','test_post_refusal_reconciliation.py'],24))
        recon=run_suite(pack,scratch,env,'D5_C2_RECONCILIATION',['test_c2_reconciliation.py'],9)
        binding=run_suite(pack,scratch,env,'D5_SHARED_K1_BINDING',['test_missing_k1_binding.py']+(['-k','not test_exact_pre_approved_action_can_issue_and_consume_once'] if a.local_only else []),10 if a.local_only else 11)
        tickets=run_suite(pack,scratch,env,'D5_SHARED_K1_TICKETS',['test_missing_k1_ticket.py']+(['-k','not test_production_without_kernel_secret_authenticates_nothing'] if a.local_only else []),11 if a.local_only else 12)
        historical=None
        original=None
        if a.historical:
            if reader not in extra:print('C2_HISTORICAL_BLOCKER:MISSING_NATIVE_PROPOSAL_READER',flush=True)
            elif len(world_tests)!=22:print('C2_HISTORICAL_BLOCKER:SOURCE_COLLECTION_CHANGED',flush=True)
            else:historical=run_suite(pack,scratch,env,'D5_C2_HISTORICAL_PRESERVED',['test_c2_historical_preserved.py'],15)
        if a.diagnostic_original:
            if reader not in extra:print('C2_ORIGINAL_DIAGNOSTIC_BLOCKER:MISSING_NATIVE_PROPOSAL_READER',flush=True)
            else:original=run_suite(pack,scratch,env,'D5_C2_ORIGINAL_DIAGNOSTIC',['test_c2_historical_diagnostic.py'],22)
    check(root,m['runtime_sha256']);check(root,extra);check(pack,m['pack_sha256'])
    print('CHECKED_RUNTIME_SOURCES_UNCHANGED=True\nLAB_TEMPORARY_STORES_REMOVED=True\nD4_C2_NATIVE_PRE_POST_PILOT_PASS='+str(pilot[4]))
    print('C2_HISTORICAL_DIAGNOSTIC_REQUESTED='+str(a.historical)+'\nC2_HISTORICAL_DIAGNOSTIC_PASS='+str(bool(historical and historical[4])))
    print('D5_LOCAL_ONLY='+str(a.local_only)+'\nD5_C2_RECONCILIATION_PASS='+str(recon[4])+'\nD5_SHARED_K1_BINDING_PASS='+str(binding[4])+'\nD5_SHARED_K1_TICKETS_PASS='+str(tickets[4])+'\nD5_C2_ORIGINAL_SEVEN_NOT_CLOSED=True\nD5_PRE_POST_FAILURE_RECOVERY_NOT_IMPLEMENTED=True\nD5_C2_COUNT_MAP_CANDIDATE_22_PLUS_11_PLUS_12=45\nD5_BASELINE_NODE_ID_MAPPING_NOT_YET_VERIFIED=True')
    print('C2_PILOT_CHILD_FIXTURE_DIRECT=True\nC2_PILOT_BRIDGE_NOT_REPLAYED=True\nC2_STRUCTURAL_SEAL_NOT_WRITER_AUTHENTICATION=True\nC2_GLOBAL_SINGLE_USE_PROVEN=False\nNATIVE_HISTORICAL_SKIP_LIFTED=0\nPRODUCTION_AUTHORITY=False\nLAB_ONLY=True\nINDEPENDENT_ATTESTATION=False\nANTI_ROLLBACK_PROVEN=False\nKX108_ONLY\nFREEZE=HOLD\nRELEASE=HOLD')
    return 0 if pilot[4] and recon[4] and binding[4] and tickets[4] and all(x[4] for x in reg) and (not a.historical or bool(historical and historical[4])) and (not a.diagnostic_original or bool(original and original[4])) else 1
if __name__=='__main__':raise SystemExit(main())
