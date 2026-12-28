import hashlib,json,os,shutil,subprocess,sys,tempfile,zipfile
from pathlib import Path
import xml.etree.ElementTree as ET
pack=Path(__file__).resolve().parent
src=Path(sys.argv[1]).resolve(strict=True)
assert src.name=='g1_g2_runtime_v1' and src.parent.name=='assembly'
base=src.parent.parent
assert (base/'.git').exists() and (base/'P1_CONSOLIDATION').exists(), 'CONTEXT_MISSING'
manifest=json.loads((pack/'MANIFEST.json').read_text())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
for rel,h in manifest['files'].items():
    assert sha(src/rel)==h['before_sha256'] and sha(pack/'patch'/rel)==h['after_sha256'], rel
assert sha(src/'scripts/obsidia_governed_apply_v0.py')==manifest['c2_sha256']
dest=Path(tempfile.mkdtemp(prefix='P1_B2H2A_',dir=base.parent))
shutil.copytree(base,dest,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','.pytest_cache','.venv','venv'))
runtime=dest/'assembly/g1_g2_runtime_v1'
for rel,h in manifest['files'].items():
    assert sha(runtime/rel)==h['before_sha256']
    (runtime/rel).write_bytes((pack/'patch'/rel).read_bytes())
    assert sha(runtime/rel)==h['after_sha256']; compile((runtime/rel).read_bytes(),rel,'exec')
report=Path(tempfile.mkdtemp(prefix='P1_S35_B2H2A_REPORT_',dir=base.parent))
shutil.copyfile(pack/'MANIFEST.json',report/'MANIFEST.json')
env=os.environ.copy(); env['B2H1_RUNTIME']=str(runtime); env['PYTHONDONTWRITEBYTECODE']='1'; env.pop('PYTEST_ADDOPTS',None)
def run(name,args,cwd,env):
    p=subprocess.run([sys.executable,'-B','-m','pytest','-q','-p','no:cacheprovider',*args,'--junitxml='+str(report/(name+'.xml'))],cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding='utf-8',errors='replace')
    (report/(name+'.txt')).write_text(p.stdout,encoding='utf-8'); print(p.stdout,flush=True)
    counts={}
    if (report/(name+'.xml')).exists():
        for c in ET.parse(report/(name+'.xml')).findall('.//testcase'):
            status=next((x for x in ('failure','error','skipped') if c.find(x) is not None),'pass'); counts[status]=counts.get(status,0)+1
    return {'exit':p.returncode,'counts':counts}
component_env=env.copy(); component_env['PYTEST_DISABLE_PLUGIN_AUTOLOAD']='1'
print('CANDIDATE='+str(runtime),flush=True)
component=run('component',[str(pack/'test_b2h2.py'),str(pack/'test_b2h1_q_late_flush.py')],report,component_env)
native=run('native',[],runtime,env)
unchanged=all(sha(src/r)==h['before_sha256'] and sha(runtime/r)==h['after_sha256'] for r,h in manifest['files'].items()) and sha(src/'scripts/obsidia_governed_apply_v0.py')==sha(runtime/'scripts/obsidia_governed_apply_v0.py')==manifest['c2_sha256']
result=dict(candidate=str(runtime),component=component,native=native,checked_hashes_unchanged=unchanged,component_green=component=={'exit':0,'counts':{'pass':40}} and unchanged,authenticated_store=False,anti_rollback=False,physical_three_rail_concurrency=False,authority='KX108_ONLY',freeze='HOLD',release='HOLD')
(report/'RESULT.json').write_text(json.dumps(result,indent=2)); print(json.dumps(result,indent=2))
zpath=report.with_suffix('.zip')
with zipfile.ZipFile(zpath,'w',zipfile.ZIP_DEFLATED) as z:
    for f in report.iterdir():
        if f.is_file(): z.write(f,f.name)
print('REPORT_ZIP='+str(zpath)); sys.exit(0 if result['component_green'] and native['exit']==0 else 1)
