import hashlib, json, os, subprocess, sys, tempfile, zipfile, shutil
from pathlib import Path
from datetime import datetime
import xml.etree.ElementTree as ET
pack=Path(__file__).resolve().parent
runtime=Path(sys.argv[1]).resolve(strict=True)
manifest=json.loads((pack/'MANIFEST.json').read_text())
def snapshot(): return {p:hashlib.sha256((runtime/p).read_bytes()).hexdigest() for p in manifest}
if snapshot()!=manifest: raise SystemExit('CANDIDATE_HASH_MISMATCH')
report=Path(tempfile.mkdtemp(prefix='P1_S35_B2H1_Q_REPORT_',dir=str(Path.home()/'Downloads')))
shutil.copyfile(pack/'MANIFEST.json',report/'MANIFEST.json')
env=os.environ.copy(); env['B2H1_RUNTIME']=str(runtime); env['PYTHONDONTWRITEBYTECODE']='1'; env['PYTEST_DISABLE_PLUGIN_AUTOLOAD']='1'; env.pop('PYTEST_ADDOPTS',None)
cmd=[sys.executable,'-B','-m','pytest','-q','-p','no:cacheprovider',str(pack/'test_b2h1_q.py'),'--junitxml='+str(report/'qualification.xml')]
p=subprocess.run(cmd,cwd=report,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding='utf-8',errors='replace')
(report/'qualification.txt').write_text(p.stdout,encoding='utf-8'); print(p.stdout)
counts={}
if (report/'qualification.xml').exists():
    cases=ET.parse(report/'qualification.xml').findall('.//testcase')
    for c in cases:
        status=next((x for x in ('failure','error','skipped') if c.find(x) is not None),'pass'); counts[status]=counts.get(status,0)+1
unchanged=snapshot()==manifest
result=dict(candidate=str(runtime),exit=p.returncode,outcomes=counts,checked_source_hashes_unchanged=unchanged,component_green=p.returncode==0 and counts=={'pass':22} and unchanged,sovereign_boundary_simulated=True,authentic_allow_proven=False,physical_three_rail_concurrency_proven=False,full_c2_qualification=False,authority='KX108_ONLY',freeze='HOLD',release='HOLD')
(report/'RESULT.json').write_text(json.dumps(result,indent=2),encoding='utf-8'); print(json.dumps(result,indent=2))
zip_path=report.with_suffix('.zip')
with zipfile.ZipFile(zip_path,'w',zipfile.ZIP_DEFLATED) as z:
    for f in report.iterdir():
        if f.is_file(): z.write(f,f.name)
print('REPORT_ZIP='+str(zip_path))
sys.exit(0 if result['component_green'] else 1)
