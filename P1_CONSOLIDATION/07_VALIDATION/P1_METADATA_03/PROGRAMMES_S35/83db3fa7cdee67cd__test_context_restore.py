import json,os,subprocess,sys
from pathlib import Path
import pytest
import run_s35b2a_r2 as C
P=Path(__file__).parent

def test_baseline_precedence(tmp_path):
    src=tmp_path/'src';dst=tmp_path/'dst';src.mkdir();dst.mkdir()
    for i,n in enumerate(C.BASELINES):
        p=src/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(f'x={i}\n')
    inv=C.baseline(src,dst)
    assert list(inv)==[C.BASELINES[0]] and (dst/C.BASELINES[0]).read_text()=='x=0\n'

def test_baseline_fallback(tmp_path):
    src=tmp_path/'src';dst=tmp_path/'dst';src.mkdir();dst.mkdir();p=src/C.BASELINES[1];p.parent.mkdir(parents=True);p.write_text('x=1\n')
    assert list(C.baseline(src,dst))==[C.BASELINES[1]]

def test_missing_baseline(tmp_path):
    with pytest.raises(FileNotFoundError):C.baseline(tmp_path,tmp_path/'dst')

def test_source_copy_rejects_marker(tmp_path):
    src=tmp_path/'src';dst=tmp_path/'dst';src.mkdir();dst.mkdir();(src/'a.py').write_text('x="-----BEGIN PRIVATE KEY-----"\n')
    with pytest.raises(ValueError):C.copy_code(src,dst,'a.py')
    assert not list(dst.iterdir())

def test_traced_source_limits(tmp_path):
    src=tmp_path/'src';dst=tmp_path/'dst';src.mkdir();dst.mkdir();(src/'brody').mkdir();(src/'brody'/'native.py').write_text('x=1\n')
    found,refused=C.traced_sources(src,dst,['brody/native.py','keys/a.py','../bad.py','unrelated.json','assembly/g1_g2_runtime_v1/a.py','absent.py'])
    assert list(found)==['brody/native.py'] and len(refused)==5

def test_local_git_anchor(tmp_path):
    repo=tmp_path/'repo';rt=repo/'assembly'/'g1_g2_runtime_v1';rt.mkdir(parents=True)
    h=C.git_snapshot(repo); assert len(h)==40
    def git(*args):return subprocess.check_output(['git','-C',str(rt),*args],text=True).strip()
    assert Path(git('rev-parse','--show-toplevel')).resolve()==repo.resolve();assert git('rev-parse','HEAD')==h;assert not git('remote');assert not git('ls-files')
    with pytest.raises(ValueError):C.git_snapshot(repo)

def test_real_source_trace(tmp_path):
    root=tmp_path/'repo';rt=root/'assembly'/'g1_g2_runtime_v1';rt.mkdir(parents=True);src=root/'brody.py';src.write_text('SENTINEL_SOURCE_CONTENT=1\n')
    (rt/'test_probe.py').write_text('from pathlib import Path\ndef test_probe():\n    assert Path('+repr(str(src))+').read_text()\n')
    report=tmp_path/'report.json';env=dict(os.environ,PYTHONPATH=str(P),PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',S35_TRACE_REPO=str(root),S35_FRAME_ROOT=str(rt),S35_TRACE_REPORT=str(report))
    proc=subprocess.run([sys.executable,'-B','-m','pytest','-q','-p','s35_source_trace','-p','no:cacheprovider'],cwd=rt,env=env,capture_output=True,text=True)
    assert proc.returncode==0,proc.stdout+proc.stderr
    assert json.loads(report.read_text())==['brody.py'];assert 'SENTINEL' not in report.read_text()

def test_real_report_and_retained_patch():
    result=C.B.load(P/'DIFF_RESULT.json');assert result['classification']=={'COPY_CONTEXT_ASSOCIATED':24,'PATCH_ASSOCIATED':1}
    pins=C.B.load(P/'R1_CANDIDATE_SOURCE_MANIFEST.json')['source_sha256'];patches=C.B.load(P/'PATCHSET.json');pending=patches.pop(C.POST)
    assert len(patches)==2 and pins[C.POST]==pending['before']
    assert all(n in pins for n in C.EXPORT)
