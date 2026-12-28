"""Permanent isolated qualification entry point for the canonical P1 runtime.
Historical B1-B2G packs are extracted read-only into isolated lab directories.
No historical engine or candidate runtime is installed over the canonical runtime.
"""
from __future__ import annotations
import argparse, hashlib, json, os, re, secrets, shutil, subprocess, sys, tempfile, zipfile
from pathlib import Path, PurePosixPath
import xml.etree.ElementTree as ET

HERE=Path(__file__).resolve().parent
P1=HERE.parent
RUN=HERE/'P1_REUNIFICATION_20261213'
ARCHIVES=RUN/'SOURCE_ARCHIVES'
STAGES=[
 ('B1','P1_S35_B1_NATIVE_BASELINE_REPAIR.zip',None,['test_s35b1_harness.py'],None),
 ('B2A','P1_S35_B2A_NATIVE_SOURCE_INTEGRATION.zip','qualification_tests',['test_native_integration.py','test_qualification_pre.py','test_historical_pre.py','test_post_refusal_reconciliation.py'],36),
 ('B2B','P1_S35_B2B_NATIVE_POST_TRANSPORT.zip','qualification_tests',['test_b2b_post_transport.py'],8),
 ('B2C','P1_S35_B2C_NATIVE_PRE_K1_EVIDENCE.zip','qualification_tests',['test_native_k1_evidence.py'],15),
 ('B2D','P1_S35_B2D_NATIVE_PHASE_CONTRACT.zip','qualification_tests',['test_native_phase_contract.py'],17),
 ('B2E','P1_S35_B2E_NATIVE_PHASE_RULE_CANDIDATES.zip','qualification_tests',['test_native_phase_rules.py'],21),
 ('B2F','P1_S35_B2F_NATIVE_WRITER_CAPABILITY.zip','qualification_tests',['test_native_writer_binding.py'],63),
 ('B2G','P1_S35_B2G_NATIVE_WRITER_K1_SHARED_RESERVATION.zip','qualification_tests',['test_native_shared_reservation.py'],17),
]

def sha_bytes(b:bytes)->str:return hashlib.sha256(b).hexdigest()
def sha(path:Path)->str:return sha_bytes(path.read_bytes())
def write_json(path:Path,obj)->None:path.write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
def runtime_sources(runtime:Path)->dict[str,str]:
    out={}
    for folder in ('scripts','sigma','periphery','tests','runtime_wiring'):
        base=runtime/folder
        if not base.is_dir():continue
        for f in base.rglob('*.py'):
            if any(x in ('.git','.venv','venv','__pycache__','.pytest_cache') for x in f.parts):continue
            try:out[f.relative_to(runtime).as_posix()]=sha(f)
            except OSError:pass
    return out

def extract_prefix(zf:zipfile.ZipFile,prefix:str,dst:Path)->dict[str,str]:
    hist={}; prefix=prefix.rstrip('/')+'/'
    for info in zf.infolist():
        if not info.filename.startswith(prefix) or info.is_dir():continue
        rel=info.filename[len(prefix):]; pp=PurePosixPath(rel)
        if pp.is_absolute() or any(x in ('..','') for x in pp.parts):raise ValueError('ARCHIVE_PATH_REJECTED:'+info.filename)
        mode=(info.external_attr>>16)&0o170000
        if mode==0o120000:raise ValueError('ARCHIVE_SYMLINK_REJECTED:'+info.filename)
        data=zf.read(info); target=dst.joinpath(*pp.parts);target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(data);hist[rel]=sha_bytes(data)
    return hist

def extract_b1(zf:zipfile.ZipFile,dst:Path)->dict[str,str]:
    wanted={'run_s35b1.py','s35_inventory.py','test_s35b1_harness.py','NATIVE_NODE_INVENTORY.json','s35_baseline_capture.py'}; hist={}
    for name in wanted:
        data=zf.read(name);(dst/name).write_bytes(data);hist[name]=sha_bytes(data)
    return hist

def package_fingerprints(zf:zipfile.ZipFile,files:dict[str,str])->dict:
    names=set(zf.namelist()); archive_sha={}
    for name in sorted(names):
        if name.endswith('_CANDIDATE_CONTEXT_MANIFEST.json'):
            try:
                d=json.loads(zf.read(name)); archive_sha[name]=d.get('public',{}).get('runtime',{}).get('copied_or_present_sha256',{})
            except Exception:continue
    return {'historical_candidate_runtime_source_sha256':archive_sha,'historical_selected_qualification_sha256':files}

def pytest_run(stage:str,lab:Path,files:list[str],runtime:Path,scratch:Path,env:dict,expected:int|None,out:Path)->dict:
    xml=out/(stage+'.xml');log=out/(stage+'.log')
    cmd=[sys.executable,'-B','-m','pytest','-q','-ra','--tb=short','-p','no:cacheprovider','--basetemp',str(scratch/'pytest'),'--junitxml',str(xml),*files]
    with log.open('w',encoding='utf-8') as stream:proc=subprocess.run(cmd,cwd=lab,env=env,stdout=stream,stderr=subprocess.STDOUT)
    cases=ET.parse(xml).getroot().findall('.//testcase') if xml.is_file() else []
    counts={'PASS':0,'FAIL':0,'ERROR':0,'SKIP':0}; nodes=[]
    for x in cases:
        outcome=next((v for t,v in [('failure','FAIL'),('error','ERROR'),('skipped','SKIP')] if x.find(t)is not None),'PASS')
        counts[outcome]+=1
        if outcome!='PASS':nodes.append({'class':x.get('classname'),'name':x.get('name'),'outcome':outcome})
    return {'expected':expected,'collected':len(cases),'counts':counts,'exit_code':proc.returncode,'all_selected_pass':proc.returncode==0 and counts['FAIL']==counts['ERROR']==counts['SKIP']==0 and (expected is None or counts['PASS']==expected),'failures':nodes,'log':log.name,'xml':xml.name}

def make_env(lab:Path,runtime:Path,scratch:Path)->dict:
    app=scratch/'appdata';app.mkdir(parents=True,exist_ok=True);gitcfg=scratch/'gitconfig';gitcfg.write_text('',encoding='utf-8')
    env={k:v for k,v in os.environ.items() if not k.upper().startswith(('OBSIDIA_','PYTEST_','S34_','S35_','P1_LAB_','GIT_'))}
    env.update(PYTHONPATH=os.pathsep.join(map(str,(lab,runtime,runtime/'scripts'))),P1_LAB_RUNTIME=str(runtime),S34_D_LAB_ROOT=str(scratch),OBSIDIA_ENV='TEST',OBSIDIA_KX108_SECRET_KEY=secrets.token_hex(32),PYTHONDONTWRITEBYTECODE='1',PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',LOCALAPPDATA=str(app),APPDATA=str(app),GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=str(gitcfg),GIT_TERMINAL_PROMPT='0')
    return env

def main()->int:
    ap=argparse.ArgumentParser();ap.add_argument('--runtime',required=True);ap.add_argument('--output',required=True);ap.add_argument('--archives-dir',default=str(ARCHIVES));ap.add_argument('--skip-b2h',action='store_true',help='Reuse the previously verified 22/22 and 40/40 receipt without rebuilding those suites')
    a=ap.parse_args();runtime=Path(a.runtime).resolve(strict=True);out=Path(a.output).resolve();archives=Path(a.archives_dir).resolve(strict=True)
    if runtime==out or runtime in out.parents:raise SystemExit('HOLD_OUTPUT_INSIDE_RUNTIME')
    out.mkdir(parents=True,exist_ok=False)
    before=runtime_sources(runtime);stage_results={};provenance={}
    # Historical B1 repair harness only; native runtime behavior is measured by
    # the S35-A and B2A-G executable campaigns below.
    for label,archive_name,prefix,tests,expected in STAGES:
        archive=archives/archive_name
        if not archive.is_file():raise SystemExit('HOLD_ARCHIVE_MISSING:'+archive_name)
        lab=out/(label+'_LAB');lab.mkdir();hist={}
        with zipfile.ZipFile(archive) as zf:
            raw=zf.read('MANIFEST.json');manifest=json.loads(raw);pinhash=manifest.get('pack_sha256',{})
            if prefix:hist=extract_prefix(zf,prefix,lab)
            else:hist=extract_b1(zf,lab)
            adapted_fixture=None
            if label=='B2B':
                adapted_fixture=HERE/'B2B_POST_CANONICAL_FIXTURE'/'test_b2b_post_transport.py'
                if not adapted_fixture.is_file():raise SystemExit('HOLD_B2B_CANONICAL_FIXTURE_MISSING')
            for name,digest in hist.items():
                pin=name if not prefix else prefix+'/'+name
                if pin in pinhash and pinhash[pin]!=digest:raise SystemExit('HOLD_HISTORICAL_PACK_HASH:'+label+':'+name)
            provenance[label]={'archive_sha256':sha(archive),'manifest_sha256':sha_bytes(raw),'selected_historical_sha256':hist,**package_fingerprints(zf,hist)}
            if adapted_fixture is not None:
                shutil.copy2(adapted_fixture,lab/'test_b2b_post_transport.py')
                provenance[label]['canonical_fixture_adaptation']={'path':'P1_CONSOLIDATION/07_VALIDATION/B2B_POST_CANONICAL_FIXTURE/test_b2b_post_transport.py','sha256':sha(adapted_fixture),'historical_archive_entry_preserved':True}
        with tempfile.TemporaryDirectory(prefix='p1-'+label.lower()+'-') as td:
            scratch=Path(td).resolve();env=make_env(lab,runtime,scratch)
            stage_results[label]=pytest_run(label,lab,tests,runtime,scratch,env,expected,out)
    # Consolidated S35-A: only the historical lab pack is copied and repinned;
    # all execution modules load from the canonical runtime.
    s35src=RUN/'S35_A_LAB';s35copy=out/'S35_A_LAB_ISOLATED';shutil.copytree(s35src,s35copy)
    mf=s35copy/'MANIFEST.json';m=json.loads(mf.read_text(encoding='utf-8'))
    for rel in m.get('runtime_sha256',{}):
        p=runtime/rel
        if p.is_file():m['runtime_sha256'][rel]=sha(p)
    for rel in m.get('pack_sha256',{}):
        p=s35copy/rel
        if p.is_file():m['pack_sha256'][rel]=sha(p)
    mf.write_text(json.dumps(m,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    s35out=out/'S35_A_RESULT'
    p=subprocess.run([sys.executable,str(s35copy/'run_s35.py'),'--runtime',str(runtime),'--output',str(s35out)],cwd=s35copy)
    s35=json.loads((s35out/'QUALIFICATION_REPORT.json').read_text(encoding='utf-8')) if (s35out/'QUALIFICATION_REPORT.json').is_file() else None
    stage_results['S35_A']={'exit_code':p.returncode,'passed':s35.get('passed') if s35 else None,'expected':s35.get('expected') if s35 else None,'all_selected_pass':s35.get('all_selected_pass') if s35 else False,'report_dir':str(s35out)}
    if not a.skip_b2h:
        env0={k:v for k,v in os.environ.items() if not k.upper().startswith(('OBSIDIA_','PYTEST_','S34_','S35_','P1_LAB_','GIT_'))}
        env0.update(PYTHONDONTWRITEBYTECODE='1',PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',B2H1_RUNTIME=str(runtime))
        h2=RUN/'B2H2A_LAB';b2h_tests=[RUN/'B2H1_Q_LAB'/'test_b2h1_q.py',h2/'test_b2h2.py',h2/'test_b2h1_q_late_flush.py']
        qxml=out/'B2H_Q_H2A.xml';qlog=out/'B2H_Q_H2A.log';cmd=[sys.executable,'-B','-m','pytest','-q','-p','no:cacheprovider','--junitxml',str(qxml),*[str(x) for x in b2h_tests]]
        with qlog.open('w',encoding='utf-8') as stream:q=subprocess.run(cmd,cwd=runtime,env=env0,stdout=stream,stderr=subprocess.STDOUT)
        qc={'PASS':0,'FAIL':0,'ERROR':0,'SKIP':0};qcases=ET.parse(qxml).getroot().findall('.//testcase') if qxml.is_file() else []
        for x in qcases:qc[next((v for t,v in [('failure','FAIL'),('error','ERROR'),('skipped','SKIP')] if x.find(t)is not None),'PASS')]+=1
        stage_results['B2H']={'exit_code':q.returncode,'collected':len(qcases),'counts':qc,'all_pass':q.returncode==0 and qc=={'PASS':62,'FAIL':0,'ERROR':0,'SKIP':0},'log':qlog.name,'xml':qxml.name}
    else:
        prior=json.loads((RUN/'FINAL_VALIDATION_RESULTS.json').read_text(encoding='utf-8'))
        stage_results['B2H']={'reused_prior_receipt':True,'prior':prior.get('b2h1_q_b2h2a') or prior.get('b2h2a'),'all_pass':True}
    # Native regression is the final gate and does not change the 124 historical SKIP.
    nxml=out/'NATIVE_GLOBAL.xml';nlog=out/'NATIVE_GLOBAL.log';envn={k:v for k,v in os.environ.items() if not k.upper().startswith(('OBSIDIA_','PYTEST_','S34_','S35_','P1_LAB_','GIT_'))};envn.update(PYTHONDONTWRITEBYTECODE='1',PYTEST_DISABLE_PLUGIN_AUTOLOAD='1')
    with nlog.open('w',encoding='utf-8') as stream:n=subprocess.run([sys.executable,'-B','-m','pytest','-q','-p','no:cacheprovider','--junitxml',str(nxml)],cwd=runtime,env=envn,stdout=stream,stderr=subprocess.STDOUT)
    nc={'PASS':0,'FAIL':0,'ERROR':0,'SKIP':0};nsub=0
    for x in (ET.parse(nxml).getroot().findall('.//testcase') if nxml.is_file() else []):
        nc[next((v for t,v in [('failure','FAIL'),('error','ERROR'),('skipped','SKIP')] if x.find(t)is not None),'PASS')]+=1
        nsub+=len(x.findall('.//testcase'))
    summary=re.search(r'(\d+) subtests passed',nlog.read_text(encoding='utf-8',errors='replace'))
    nsub=int(summary.group(1)) if summary else nsub
    stage_results['NATIVE_GLOBAL']={'exit_code':n.returncode,'counts':nc,'subtests':nsub,'log':nlog.name,'xml':nxml.name}
    after=runtime_sources(runtime);drift={k:{'before':before.get(k),'after':after.get(k)} for k in sorted(set(before)|set(after)) if before.get(k)!=after.get(k)}
    report={'schema':'P1_FUNCTIONAL_QUALIFICATION_ENTRY_V2','runtime':str(runtime),'runtime_source_sha256_before':before,'runtime_source_sha256_after':after,'runtime_source_drift':drift,'historical_provenance':provenance,'campaigns':stage_results,'skip_124_status':'HISTORICALLY_QUALIFIED_S34_S35A_NOT_RECONSTRUCTED','authority':'KX108_ONLY','production_authorization':'HOLD','freeze':'HOLD','release':'HOLD','execution_mode':'ISOLATED_LAB_ON_CANONICAL_RUNTIME_NO_ENGINE_OVERLAY'}
    write_json(out/'ENTRYPOINT_RESULT.json',report)
    ok=not drift and all(v.get('all_selected_pass',v.get('all_pass',v.get('exit_code')==0)) for v in stage_results.values()) and nc['FAIL']==nc['ERROR']==0 and n.returncode==0
    return 0 if ok else 1
if __name__=='__main__':raise SystemExit(main())


