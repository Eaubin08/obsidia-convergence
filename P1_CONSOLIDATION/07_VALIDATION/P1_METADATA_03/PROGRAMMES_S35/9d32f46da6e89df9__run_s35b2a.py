"""S35-B2A: first native source integration, in a separate source-only candidate.
No production checkout modification, no key/store transfer, no Git history copy.
The optional full native regression is observed, not declared green in advance.
"""
import ast,io,re,tokenize
import argparse,hashlib,json,os,shutil,stat,subprocess,sys,tempfile,uuid,zipfile,secrets,xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
import run_s35b1 as B

ALLOWED_EXT={'.py','.pyi','.json','.toml','.ini','.cfg','.yaml','.yml','.md','.txt','.rst','.lean','.csv','.sql','.ps1','.sh','.xml','.html','.jinja','.jinja2','.j2','.lock','.example','.schema'}
EXCLUDED_DIRS={'.git','.venv','venv','__pycache__','.pytest_cache','.mypy_cache','node_modules','appdata','secrets','keys','credentials','kx108_decisions','capability_journal','acl_backups','deploy_logs','replay_store','wal','registries','logs'}
EXCLUDED_FILE_WORDS=('private_key','private-key','secret_key','secret-key','credentials','id_rsa','id_ed25519','password','token_store','nonce_store')
EXPORT_SOURCE='tools/export_k1_missing_deps_portable_v1.py'
ABI_SNAPSHOT='contracts/K1_CANONICAL_ABI_SNAPSHOT_20261118.json'
REQUIRED_ADDITIONS=(EXPORT_SOURCE,ABI_SNAPSHOT)
MARKERS=(b'PRIVATE KEY-----',b'BEGIN PKCS12')
# Accept only known, short marker literals used by scanners, not a PEM body.
MARKER_LITERAL=re.compile(r'(?:-{5}(?:BEGIN|END) )?(?:(?:RSA|EC|DSA|OPENSSH|ENCRYPTED) )?PRIVATE KEY-{5}|(?:-{5})?BEGIN PKCS12(?:-{5})?')

def marker_literal(value):
    if isinstance(value,bytes):
        try:value=value.decode('ascii')
        except UnicodeDecodeError:return False
    return isinstance(value,str) and MARKER_LITERAL.fullmatch(value) is not None

def marker_only_export(name,b):
    if name!=EXPORT_SOURCE:return False
    try:
        tree=ast.parse(b,filename=name)
        for node in ast.walk(tree):
            if isinstance(node,ast.Constant) and isinstance(node.value,(str,bytes)):
                val=node.value.encode('utf-8') if isinstance(node.value,str) else node.value
                if any(m in val for m in MARKERS) and not marker_literal(node.value):return False
        tokens=list(tokenize.tokenize(io.BytesIO(b).readline))
        clean=[];found=False
        for tok in tokens:
            if any(m.decode('ascii') in tok.string for m in MARKERS):
                if tok.type!=tokenize.STRING or not marker_literal(ast.literal_eval(tok.string)):return False
                found=True
                tok=tok._replace(string="''")
            clean.append(tok)
        rest=tokenize.untokenize(clean)
        return found and not any(m in rest for m in MARKERS)
    except (SyntaxError,ValueError,TypeError,UnicodeError,tokenize.TokenError):return False

MAX_COUNT=10000;MAX_BYTES=256*1024*1024;MAX_FILE=16*1024*1024

def select_path(name):
    p=Path(name); parts=[x.lower() for x in p.parts]
    if not parts or p.is_absolute() or any(x in ('.','..') or ':' in x for x in parts):return False
    if any(x in EXCLUDED_DIRS or x.startswith('.env') for x in parts):return False
    if any(x in parts[-1] for x in EXCLUDED_FILE_WORDS):return False
    if p.suffix.lower()=='.json' and not (parts[0] in ('tests','data','config','configs','schemas','proofs','sigma','app','apps','brody','periphery','runtime_wiring','scripts','formal') or len(parts)==1 or name==ABI_SNAPSHOT):return False
    if p.suffix.lower()=='.json' and any(x in parts[-1] for x in ('decision_record','private','capability_journal','replay_store','active_registry','session_ledger')):return False
    return p.suffix.lower() in ALLOWED_EXT or parts[-1] in ('.gitignore','.gitattributes','makefile','dockerfile','license')

def git_inventory(root):
    env={k:v for k,v in os.environ.items() if not k.upper().startswith('GIT_')};env.update(GIT_OPTIONAL_LOCKS='0',GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull,GIT_TERMINAL_PROMPT='0')
    def entries(*flags):
        p=subprocess.run(['git','-C',str(root),'ls-files','-z',*flags,'--','.'],env=env,capture_output=True,check=True)
        return {n.decode('utf-8') for n in p.stdout.split(b'\0') if n}
    tracked=entries('--cached')
    # Untracked data and local stores never enter the candidate. New Python
    # sources are eligible; explicit pins and collected tests remain required.
    return sorted(tracked | {n for n in entries('--others','--exclude-standard') if Path(n).suffix.lower() in ('.py','.pyi')})

def safe_root(p):
    for x in (p,*p.parents):
        st=x.lstat()
        if stat.S_ISLNK(st.st_mode) or getattr(st,'st_file_attributes',0)&0x400:raise ValueError('ROOT_REPARSE:'+str(x))
    return p.resolve(strict=True)

def stage_source(root,dest,names,required,patches,pack):
    source_hashes={};candidate_hashes={};omitted=[];size=0
    if dest.exists() or dest.is_symlink():raise ValueError('CANDIDATE_ALREADY_EXISTS')
    dest.mkdir(parents=True,exist_ok=False)
    for name in sorted(set(names)|set(required)):
        if not select_path(name):
            if name in required:raise ValueError('REQUIRED_FILE_EXCLUDED:'+name)
            omitted.append({'path':name,'reason':'NOT_SOURCE_PROFILE'});continue
        try:p=B.safe(root,name)
        except FileNotFoundError:
            if name in required:raise
            omitted.append({'path':name,'reason':'TRACKED_BUT_ABSENT'});continue
        n=p.stat().st_size
        if n>MAX_FILE or size+n>MAX_BYTES or len(source_hashes)>=MAX_COUNT:raise ValueError('SOURCE_COPY_LIMIT:'+name)
        b=p.read_bytes();h=B.digest(b)
        if len(b)!=n or B.sha(p)!=h:raise ValueError('SOURCE_DRIFT:'+name)
        if any(m in b for m in MARKERS) and not marker_only_export(name,b):
            if name in required:raise ValueError('REQUIRED_PRIVATE_MATERIAL_MARKER:'+name)
            omitted.append({'path':name,'reason':'PRIVATE_MATERIAL_MARKER'});continue
        if name==ABI_SNAPSHOT:B.check_public(name,b)
        if name==EXPORT_SOURCE:compile(b,name,'exec')
        if name in required and required[name] and h!=required[name]:raise ValueError('SOURCE_PIN_DRIFT:'+name)
        if name in patches:
            row=patches[name]
            if h!=row['before']:raise ValueError('PATCH_PREIMAGE_MISMATCH:'+name)
            b=B.safe(pack,'patches/'+name).read_bytes()
            if B.digest(b)!=row['after']:raise ValueError('PATCH_POSTIMAGE_MISMATCH:'+name)
            compile(b,name,'exec')
        target=dest/name;target.parent.mkdir(parents=True,exist_ok=True)
        with target.open('xb') as f:f.write(b)
        candidate_hashes[name]=B.digest(b);source_hashes[name]=h;size+=n
    if not set(required).issubset(source_hashes) or not set(patches).issubset(source_hashes):raise ValueError('REQUIRED_COPY_MISSING')
    B.check(root,source_hashes);B.check(dest,candidate_hashes)
    return {'source_sha256':source_hashes,'candidate_sha256':candidate_hashes,'omitted':omitted,'bytes':size,'git_metadata_copied':False,'runtime_source_only':True,'patches':patches}

def compare_reference(old,new):
    a={r['nodeid']:r['outcome'] for r in old['nodes']};b={r['nodeid']:r['outcome'] for r in new['nodes']}
    if len(a)!=835 or len(a)!=len(old['nodes']) or len(b)!=len(new['nodes']):raise ValueError('INVALID_NODE_INVENTORY')
    return {'missing_nodes':sorted(set(a)-set(b)),'unexpected_nodes':sorted(set(b)-set(a)), 'changed_nodes':[{'nodeid':n,'before':a[n],'after':b[n]} for n in sorted(set(a)&set(b)) if a[n]!=b[n]],'baseline_matches':a==b}

def main():
    p=argparse.ArgumentParser();p.add_argument('--runtime',required=True);p.add_argument('--downloads',default=str(Path.home()/'Downloads'));p.add_argument('--native-baseline',action='store_true');a=p.parse_args()
    if os.name!='nt':raise SystemExit('HOLD_WINDOWS_REQUIRED')
    root=safe_root(Path(a.runtime).absolute());downloads=safe_root(Path(a.downloads).absolute());pack=safe_root(Path(__file__).absolute().parent)
    if root==downloads or root in downloads.parents or downloads in root.parents or root==pack or root in pack.parents or pack in root.parents:raise SystemExit('HOLD_PATH_ISOLATION')
    manifest=B.load(pack/'MANIFEST.json');B.check(pack,manifest['pack_sha256']);pins=B.load(pack/'RUNTIME_SHA256.json');B.check(root,pins)
    patches=B.load(pack/'PATCHSET.json');prior=B.load(pack/'R2_S35_B1_RESULT.json');old=B.load(pack/'R2_NATIVE_NODE_INVENTORY.json')
    if prior.get('native_outcomes')!={'PASS':711,'SKIP':124} or prior.get('original_fail_recovered')!=48 or not prior.get('skip_mapping_verified'):raise SystemExit('HOLD_PRIOR_REFERENCE_INVALID')
    previous=B.load(pack/'B2A_PREVIOUS_CANDIDATE_SOURCE_MANIFEST.json');prior_b2a=B.load(pack/'B2A_PREVIOUS_S35_B2A_RESULT.json')
    if prior_b2a.get('targeted_outcomes')!={'PASS':36,'FAIL':0,'ERROR':0,'SKIP':0} or not prior_b2a.get('original_and_candidate_checked_sources_unchanged_after_tests'):raise SystemExit('HOLD_B2A_PRIOR_INVALID')
    if len(previous['source_sha256'])!=227 or previous['patches']!=patches or {x['path'] for x in previous['omitted']}!=set(REQUIRED_ADDITIONS):raise SystemExit('HOLD_B2A_INVENTORY_INVALID')
    B.check(root,previous['source_sha256'])
    required=dict(previous['source_sha256'])
    if any(required.get(n)!=h for n,h in pins.items()):raise SystemExit('HOLD_B2A_PIN_MISMATCH')
    for name in REQUIRED_ADDITIONS:required[name]=None
    for row in old['nodes']:required.setdefault(row['nodeid'].split('::')[0],None)
    ident=datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:6]
    output=downloads/('P1_S35_B2A_R1_REPORT_'+ident);output.mkdir(exist_ok=False)
    candidate=downloads/('P1_B2A_R1_'+ident)/'assembly'/'g1_g2_runtime_v1'
    info={'schema':'P1_S35_B2A_NATIVE_SOURCE_INTEGRATION_V2','candidate_path':str(candidate),'production_installation':False,'production_authority':False,'independent_attestation':False,'anti_rollback_proven':False,'freeze':'HOLD','release':'HOLD','native_historical_skip_lifted':0,'full_reference_complete':False}
    inv=None
    try:
        inv=stage_source(root,candidate,required,required,patches,pack);B.dump(output/'CANDIDATE_SOURCE_MANIFEST.json',inv)
        if len(inv['source_sha256'])!=229 or any(inv['candidate_sha256'].get(n)!=h for n,h in previous['candidate_sha256'].items()):raise ValueError('B2A_CONTINUITY_MISMATCH')
        print('B2A_PREVIOUS_CANDIDATE_HASHES_PRESERVED=227/227',flush=True)
        print('CANDIDATE_PATH='+str(candidate)+'\nNATIVE_PATCHES_INSTALLED='+str(len(patches))+'\nSOURCE_FILES_COPIED='+str(len(inv['source_sha256'])),flush=True)
        with tempfile.TemporaryDirectory(prefix='p1-s35b2a-') as td:
            scratch=Path(td).resolve();observer=scratch/'observer';observer.mkdir();shutil.copy2(pack/'s35_baseline_capture.py',observer/'s35_baseline_capture.py')
            env,_=B.make_env(candidate,scratch,observer,output);env['GIT_CEILING_DIRECTORIES']=str(candidate.parents[2]);lab=pack/'qualification_tests'
            labenv=dict(env);labenv.update(PYTHONPATH=os.pathsep.join(map(str,(lab,candidate,candidate/'scripts'))),P1_LAB_RUNTIME=str(candidate),S34_D_LAB_ROOT=str(scratch),OBSIDIA_ENV='TEST',OBSIDIA_KX108_SECRET_KEY=secrets.token_hex(32))
            xml=output/'QUALIFICATION.xml'
            cmd=[sys.executable,'-B','-m','pytest','-q','-ra','--tb=short','-p','no:cacheprovider','--basetemp',str(scratch/'temp'/'qualification'),'--junitxml',str(xml),'test_native_integration.py','test_qualification_pre.py','test_historical_pre.py','test_post_refusal_reconciliation.py']
            proc=subprocess.run(cmd,cwd=lab,env=labenv)
            cases=ET.parse(xml).getroot().findall('.//testcase') if xml.is_file() else []
            counts={k:0 for k in ('PASS','FAIL','ERROR','SKIP')}
            for x in cases:counts[next((v for t,v in [('failure','FAIL'),('error','ERROR'),('skipped','SKIP')] if x.find(t)is not None),'PASS')]+=1
            # No arbitrary pytest XML/log sent back: only counts and node outcomes.
            xml.unlink(missing_ok=True);info['targeted_outcomes']=counts;info['targeted_exit']=proc.returncode
            info['targeted_all_pass']=proc.returncode==0 and counts=={'PASS':36,'FAIL':0,'ERROR':0,'SKIP':0}
            print('S35_B2A_TARGETED_OUTCOMES='+json.dumps(counts),flush=True)
        if a.native_baseline and info['targeted_all_pass']:
            # Fresh, separate environment. No lab Guard or test signing key.
            with tempfile.TemporaryDirectory(prefix='p1-s35b2a-native-') as td:
                scratch=Path(td).resolve();observer=scratch/'observer';observer.mkdir();shutil.copy2(pack/'s35_baseline_capture.py',observer/'s35_baseline_capture.py')
                env,staged_dir=B.make_env(candidate,scratch,observer,output);env['GIT_CEILING_DIRECTORIES']=str(candidate.parents[2]);staged=B.stage(downloads,staged_dir);B.dump(output/'STAGED_DEPENDENCY_INVENTORY.json',staged)
                if staged['required_missing']:raise ValueError('HISTORICAL_DEPENDENCIES_MISSING')
                expected=B.load(pack/'R2_STAGED_DEPENDENCY_INVENTORY.json')['staged']
                if staged['staged']!=expected:raise ValueError('HISTORICAL_DEPENDENCIES_CHANGED_FROM_R2')
                proc=subprocess.run(B.native_pytest_command(env,scratch),cwd=candidate,env=env);info['native_exit']=proc.returncode
                new=B.load(output/'NATIVE_NODE_INVENTORY.json');delta=compare_reference(old,new);B.dump(output/'NATIVE_DELTA_R2.json',delta);info['native_outcomes']=new['outcomes'];info['native_reference_matches']=proc.returncode==0 and delta['baseline_matches']
                B.check(downloads,{n:v['sha256'] for n,v in staged['staged'].items()})
    except Exception as e:info['blocker']=type(e).__name__+':'+str(e);print('HOLD:'+info['blocker'],flush=True)
    finally:
        try:
            B.check(root,pins);B.check(root,previous['source_sha256']);B.check(pack,manifest['pack_sha256'])
            if inv is not None:B.check(root,inv['source_sha256']);B.check(candidate,inv['candidate_sha256'])
            info['original_and_candidate_checked_sources_unchanged_after_tests']=True
        except Exception as e:info['integrity_blocker']=str(e);info['original_and_candidate_checked_sources_unchanged_after_tests']=False
        B.dump(output/'S35_B2A_RESULT.json',info)
        archive=output.with_suffix('.zip')
        with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED) as z:
            for f in sorted(output.glob('*.json')):z.write(f,f.name)
        print('S35_B2A_RESULT='+json.dumps(info,ensure_ascii=False)+'\nS35_B2A_R1_REPORT_ZIP='+str(archive)+'\nKX108_ONLY\nFREEZE=HOLD\nRELEASE=HOLD',flush=True)
    return 0 if info.get('targeted_all_pass') and info.get('original_and_candidate_checked_sources_unchanged_after_tests') and not info.get('blocker') and (not a.native_baseline or info.get('native_reference_matches')) else 1
if __name__=='__main__':raise SystemExit(main())
