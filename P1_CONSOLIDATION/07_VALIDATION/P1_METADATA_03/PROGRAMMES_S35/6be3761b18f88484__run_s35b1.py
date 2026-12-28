"""S35-B1: native baseline dependency restoration; no candidate installation.
Only named public historical artifacts and code are staged locally. Never copy
AppData, live decisions, registries, credentials or signing keys. The historical
PRE authenticity test is explicitly deselected, not counted as passed or skipped.
"""
import argparse, collections, hashlib, json, os, shutil, stat, subprocess, sys, tempfile, uuid, zipfile
from datetime import datetime
from pathlib import Path
from s35_inventory import reconcile

C655='P1_C655001_C665000_G4Q_SOVEREIGN_PROMOTION_GATES'
C675='P1_C665001_C675000_G4Q_EXTERNAL_STATE_ANCHOR'
C875='P1_C865001_C875000_G4Q_PERSISTENT_TRUST_CANDIDATE'
BOOT='P1_C645001_C655000_G4Q_AUTHORITY_BOOTSTRAP'
G4P='G4Q_Q3_RECOVERED_G4P_PUBLIC'
RECON='G4Q_Q_P1_FOUNDER_TRUST_RECONCILIATION'
REF='reference/C585000/g4q_reference'
CREATE=('P1_C565001_C575000_CREATE_PRE_AUTHORITY_READINESS','P1_C545001_C555000_CREATE_TARGET_PRE_CONTRACT')
PENDING='tests/integration/test_p1_admin_cli_v1.py::test_current_pre_status_revalidates_the_persisted_hold_and_build_approval'
PUBLIC_REQUIRED=[f'{G4P}/{n}' for n in ('OBSIDURE_G4P_FIXED_CHALLENGE.json','OBSIDURE_G4P_FOUNDER_CHALLENGE_RESPONSE.json','OBSIDURE_G4P_FOUNDER_POSSESSION_RECEIPT.json')]+[f'{RECON}/G4Q_Q_RECONCILIATION.json',f'{RECON}/evidence/public/OBSIDIA_G4QM_FIXED_PUBLIC_EVIDENCE.zip',f'{BOOT}/G4Q_BOOTSTRAP_POLICY_CANDIDATE.json',f'{BOOT}/MISSING_NATIVE_AUTHORITY_CONTRACT.json',f'{C675}/G4Q_INITIAL_AUTHORITY_CONTRACT.json',f'{C675}/FOUNDER_KEY_BINDING_CONTRACT.json',f'{C675}/G4Q_BOOTSTRAP_POLICY_CANDIDATE.json']
PUBLIC_OPTIONAL=[f'{C655}/G4Q_NATIVE_COMPATIBILITY.json']
CODE_ROOTS=[f'{r}/{sub}' for r in (C655,C675) for sub in ('src',REF)]+[f'{C875}/reference/C715000/src']
CODE_REQUIRED=[f'{C655}/src/g4q_lab_registry.py',f'{C655}/{REF}/g4q_q_candidate.py',f'{C655}/{REF}/sources/g4q/obsidure_founder_evidence_bridge_g4qm_v1.py',f'{C675}/src/g4q_lab_registry.py',f'{C675}/src/g4q_external_state_anchor.py',f'{C675}/src/evidence_ingestion.py',f'{C675}/src/founder_identity_g4q_bridge.py']
MAX_FILE=16*1024*1024; MAX_TOTAL=96*1024*1024; MAX_COUNT=800

def digest(b):return hashlib.sha256(b).hexdigest()
def sha(p):return digest(p.read_bytes())
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def dump(p,data):
    with p.open('x',encoding='utf-8') as f:json.dump(data,f,indent=2,ensure_ascii=False)
def safe(base,rel,*,directory=False):
    rel=Path(rel)
    if rel.is_absolute() or not rel.parts or any(x in ('.','..') or ':' in x for x in rel.parts):raise ValueError('UNSAFE_RELATIVE_PATH')
    p=base
    for part in rel.parts:
        p=p/part;st=p.lstat()
        if stat.S_ISLNK(st.st_mode) or getattr(st,'st_file_attributes',0)&0x400:raise ValueError('REPARSE_REFUSED:'+str(rel))
    if base not in p.resolve(strict=True).parents:raise ValueError('OUTSIDE_ROOT')
    if directory and not p.is_dir():raise ValueError('DIRECTORY_REQUIRED:'+str(rel))
    if not directory and not stat.S_ISREG(p.stat().st_mode):raise ValueError('REGULAR_FILE_REQUIRED:'+str(rel))
    return p

def check(base,entries):
    for name,h in entries.items():
        if sha(safe(base,name))!=h:raise ValueError('HASH_MISMATCH:'+name)

def check_public(name,b):
    # Defense in depth for the explicitly named public evidence. Not a general
    # secret scanner; these artifacts never leave the local machine.
    if b'PRIVATE KEY-----' in b or b'BEGIN PKCS12' in b:raise ValueError('PRIVATE_MATERIAL_MARKER:'+name)
    if name.endswith('.json'):
        if not isinstance(json.loads(b.decode('utf-8-sig')),dict):raise ValueError('PUBLIC_OBJECT_REQUIRED:'+name)
    elif name.endswith('.zip'):
        import io
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            entries=z.infolist()
            if len(entries)>200 or sum(x.file_size for x in entries)>MAX_TOTAL:raise ValueError('PUBLIC_ZIP_LIMIT')
            for i in entries:
                leaf=i.filename.replace('\\','/').rsplit('/',1)[-1].lower()
                if i.flag_bits&1 or leaf.endswith(('.pfx','.p12','.key','.sqlite','.db')) or 'private_key' in leaf or 'private-key' in leaf:raise ValueError('PUBLIC_ZIP_REFUSED_MEMBER')
                if not i.is_dir() and b'PRIVATE KEY-----' in z.read(i):raise ValueError('PUBLIC_ZIP_PRIVATE_MARKER')
            if z.testzip() is not None:raise ValueError('PUBLIC_ZIP_CRC')

def stage(downloads,dest):
    files={};missing=[];optional_missing=[];total=0
    def add(rel,kind):
        nonlocal total
        if rel in files:return
        p=safe(downloads,rel);size=p.stat().st_size
        if size>MAX_FILE or total+size>MAX_TOTAL or len(files)>=MAX_COUNT:raise ValueError(f'STAGING_LIMIT:{rel}:files={len(files)}:bytes={total}:next_bytes={size}')
        b=p.read_bytes()
        if len(b)!=size:raise ValueError('SOURCE_CHANGED_DURING_READ:'+rel)
        if kind=='public':check_public(rel,b)
        else:compile(b,rel,'exec')
        target=dest/rel;target.parent.mkdir(parents=True,exist_ok=True)
        with target.open('xb') as f:f.write(b)
        h=digest(b)
        if sha(target)!=h or sha(p)!=h:raise ValueError('COPY_HASH_MISMATCH:'+rel)
        files[rel]={'kind':kind,'sha256':h,'bytes':size};total+=size
    for n in PUBLIC_REQUIRED+PUBLIC_OPTIONAL:
        try:add(n,'public')
        except FileNotFoundError:(missing if n in PUBLIC_REQUIRED else optional_missing).append(n)
    for root in CODE_ROOTS:
        try:p=safe(downloads,root,directory=True)
        except FileNotFoundError:optional_missing.append(root);continue
        # No following links or junctions, no copying non-source files.
        for parent,dirs,names in os.walk(p,followlinks=False):
            dirs[:]=sorted(d for d in dirs if d not in ('__pycache__','.git','.venv','venv','keys','secrets'))
            for d in dirs:safe(downloads,(Path(parent)/d).relative_to(downloads),directory=True)
            for n in sorted(names):
                if n.endswith('.py'):add((Path(parent)/n).relative_to(downloads).as_posix(),'source')
    missing.extend(n for n in CODE_REQUIRED if n not in files)
    # The native loader imports exactly this file, in the same precedence order.
    # Never traverse the old lab/regression_before or lab/regression_after snapshots.
    for r in CREATE:
        rel=f'{r}/lab/create_target_pre_contract.py'
        try:
            add(rel,'source')
            break
        except FileNotFoundError:
            optional_missing.append(rel)
    else:
        missing.append('CREATE_PRE_CONTRACT_BOTH_CANDIDATES_MISSING')
    return {'staged':files,'required_missing':missing,'optional_missing':optional_missing,'total_bytes':total}

def compare(old,new):
    oldmap={x['nodeid']:x['outcome'] for x in old['nodes']};newmap={x['nodeid']:x['outcome'] for x in new['nodes']}
    if len(oldmap)!=836 or len(old['nodes'])!=836 or len(newmap)!=len(new['nodes']) or oldmap.get(PENDING)!='FAIL':raise ValueError('INVALID_NODE_INVENTORY')
    required=set(oldmap)-{PENDING};target={n for n in required if oldmap[n]=='FAIL'}
    return {'missing_nodes':sorted(required-set(newmap)),'unexpected_nodes':sorted(set(newmap)-required),
        'original_fail_target':len(target),'original_fail_recovered':sorted(n for n in target if newmap.get(n)=='PASS'),
        'original_fail_remaining':sorted(n for n in target if newmap.get(n)!='PASS'),
        'previous_pass_regressions':sorted(n for n in required if oldmap[n]=='PASS' and newmap.get(n)!='PASS'),
        'previous_skip_changed':sorted(n for n in required if oldmap[n]=='SKIP' and newmap.get(n)!='SKIP'),
        'historical_authentication_pending':PENDING,'historical_authentication_test_executed':PENDING in newmap}

def make_env(root,scratch,observer,output):
    home=scratch/'home';home.mkdir();local=home/'AppData'/'Local';local.mkdir(parents=True);roaming=home/'AppData'/'Roaming';roaming.mkdir();temp=scratch/'temp';temp.mkdir()
    downloads=home/'Downloads';downloads.mkdir();git=scratch/'gitconfig';git.write_text('',encoding='utf-8')
    allow={'PATH','SYSTEMROOT','WINDIR','SYSTEMDRIVE','COMSPEC','PATHEXT','NUMBER_OF_PROCESSORS','PROCESSOR_ARCHITECTURE','OS','USERNAME','USERDOMAIN','COMPUTERNAME','PROGRAMFILES','PROGRAMFILES(X86)','PROGRAMW6432','COMMONPROGRAMFILES','COMMONPROGRAMFILES(X86)','COMMONPROGRAMW6432'}
    env={k:v for k,v in os.environ.items() if k.upper() in allow}
    env.update(HOME=str(home),USERPROFILE=str(home),LOCALAPPDATA=str(local),APPDATA=str(roaming),TEMP=str(temp),TMP=str(temp),TMPDIR=str(temp),PYTHONPATH=os.pathsep.join(map(str,(observer,root,root/'scripts'))),PYTHONDONTWRITEBYTECODE='1',PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=str(git),GIT_TERMINAL_PROMPT='0',S35_BASELINE_REPORT=str(output/'NATIVE_NODE_INVENTORY.json'))
    return env,downloads

def native_pytest_command(env,scratch):
    # The native C655/C875 lab guards use tempfile.gettempdir() in the
    # child process. All pytest tmp_path fixtures must live beneath it.
    root=Path(env['TEMP']).resolve(strict=True)
    if root!=scratch/'temp' or any(Path(env[k]).resolve(strict=True)!=root for k in ('TMP','TMPDIR')):
        raise ValueError('NATIVE_TEMP_ROOT_MISMATCH')
    safe(scratch,'temp',directory=True)
    base=root/'pytest'
    if base.exists() or base.is_symlink():raise ValueError('NATIVE_PYTEST_BASE_ALREADY_EXISTS')
    return [sys.executable,'-B','-m','pytest','-q','-ra','--tb=short','--show-capture=no','-p','s35_baseline_capture','-p','no:cacheprovider','--basetemp',str(base),'--deselect='+PENDING]

def main():
    p=argparse.ArgumentParser();p.add_argument('--runtime',required=True);p.add_argument('--downloads',default=str(Path.home()/'Downloads'));a=p.parse_args()
    if os.name!='nt':raise SystemExit('HOLD_WINDOWS_RUNTIME_REQUIRED')
    root=Path(a.runtime).resolve(strict=True);downloads=Path(a.downloads).resolve(strict=True);pack=Path(__file__).resolve().parent
    if root==pack or root in pack.parents or pack in root.parents or root==downloads or root in downloads.parents or downloads in root.parents:raise SystemExit('HOLD_PATH_ISOLATION')
    manifest=load(pack/'MANIFEST.json');pins=load(pack/'RUNTIME_SHA256.json');check(pack,manifest['pack_sha256']);check(root,pins)
    old=load(pack/'NATIVE_NODE_INVENTORY.json');oldqual=load(pack/'QUALIFICATION_REPORT.json')
    if old['outcomes']!={'PASS':663,'SKIP':124,'FAIL':49} or oldqual['passed']!=223 or not oldqual['all_selected_pass']:raise SystemExit('HOLD_PRIOR_REPORT_MISMATCH')
    # Record current bytes of every collected native test source, in addition to
    # the 56 previous pinned sources. Not an all-files integrity attestation.
    observed=dict(pins)
    for row in old['nodes']:
        name=row['nodeid'].split('::')[0]
        if name not in observed:observed[name]=sha(safe(root,name))
    output=downloads/('P1_S35_B1_FIX_REPORT_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:6]);output.mkdir(exist_ok=False)
    print('S35_B1_FIX_REPORT_DIR='+str(output),flush=True)
    info={'schema':'P1_S35_B1_BASELINE_REPAIR_V3','prior_qualification_pass':223,'pending_historical_authentication':PENDING,'native_historical_skip_lifted':0,'production_installation':False,'production_authority':False,'independent_attestation':False,'anti_rollback_proven':False,'freeze':'HOLD','release':'HOLD','native_baseline_complete':False}
    try:
        with tempfile.TemporaryDirectory(prefix='p1-s35b1-') as td:
            scratch=Path(td).resolve();observer=scratch/'observer';observer.mkdir();shutil.copy2(pack/'s35_baseline_capture.py',observer/'s35_baseline_capture.py')
            env,stage_dir=make_env(root,scratch,observer,output);staged=stage(downloads,stage_dir);dump(output/'STAGED_DEPENDENCY_INVENTORY.json',staged)
            print('HISTORICAL_FILES_STAGED='+str(len(staged['staged'])),flush=True)
            if staged['required_missing']:
                for name in staged['required_missing']:print('MISSING_HISTORICAL_DEPENDENCY='+name,flush=True)
                info['blocker']='HISTORICAL_DEPENDENCIES_MISSING'
            else:
                print('HISTORICAL_AUTH_TEST_DESELECTED='+PENDING,flush=True)
                cmd=native_pytest_command(env,scratch)
                print('NATIVE_PYTEST_BASE_INSIDE_TEMP=True',flush=True)
                proc=subprocess.run(cmd,cwd=root,env=env);info['pytest_exit']=proc.returncode
                if (output/'NATIVE_NODE_INVENTORY.json').is_file():
                    new=load(output/'NATIVE_NODE_INVENTORY.json');diff=compare(old,new);dump(output/'NODE_DELTA.json',diff)
                    rec=reconcile(new,root,pack);dump(output/'NATIVE_SKIP_RECONCILIATION.json',rec)
                    info.update(native_collected_selected=new['collected'],native_outcomes=new['outcomes'],original_fail_recovered=len(diff['original_fail_recovered']),original_fail_remaining=len(diff['original_fail_remaining']),skip_mapping_verified=rec['baseline_node_id_mapping_verified'])
                    info['isolated_reference_except_historical_auth_restored']=(proc.returncode==0 and new['collected']==835 and new['outcomes']=={'PASS':711,'SKIP':124} and rec['baseline_node_id_mapping_verified'] and not any(diff[k] for k in ('missing_nodes','unexpected_nodes','original_fail_remaining','previous_pass_regressions','previous_skip_changed','historical_authentication_test_executed')))
                    print('S35_B1_NATIVE_OUTCOMES='+json.dumps(new['outcomes'])+'\nS35_B1_RECOVERED_PREVIOUS_FAILURES='+str(info['original_fail_recovered'])+'/48',flush=True)
                else:info['blocker']='NATIVE_INVENTORY_MISSING'
            check(downloads,{n:v['sha256'] for n,v in staged['staged'].items()});info['historical_input_hashes_unchanged']=True
    except Exception as e:
        info['blocker']=type(e).__name__+':'+str(e);print('HOLD:'+info['blocker'],flush=True)
    finally:
        try:check(root,observed);check(pack,manifest['pack_sha256']);info['checked_runtime_and_pack_sources_unchanged']=True;info['checked_runtime_file_count']=len(observed)
        except Exception as e:info['checked_runtime_and_pack_sources_unchanged']=False;info['integrity_blocker']=str(e)
        dump(output/'S35_B1_RESULT.json',info)
        archive=output.with_suffix('.zip')
        with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED) as z:
            for f in sorted(output.glob('*.json')):z.write(f,f.name)
        print('S35_B1_RESULT='+json.dumps(info,ensure_ascii=False)+'\nS35_B1_FIX_REPORT_ZIP='+str(archive)+'\nKX108_ONLY\nFREEZE=HOLD\nRELEASE=HOLD',flush=True)
    # Even on successful 835 selection, full reference remains incomplete.
    return 0 if info.get('isolated_reference_except_historical_auth_restored') and info.get('checked_runtime_and_pack_sources_unchanged') and info.get('historical_input_hashes_unchanged') and not info.get('blocker') else 1
if __name__=='__main__':raise SystemExit(main())
