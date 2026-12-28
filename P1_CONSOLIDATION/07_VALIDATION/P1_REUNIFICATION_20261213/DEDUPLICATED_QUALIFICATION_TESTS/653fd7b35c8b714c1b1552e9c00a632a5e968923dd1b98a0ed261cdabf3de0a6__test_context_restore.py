import json,os,subprocess,sys
from pathlib import Path
import pytest
import run_s35b2a_r3 as C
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

def f10_fixture(tmp_path):
    src=tmp_path/'src';dst=tmp_path/'dst';src.mkdir();dst.mkdir()
    paths=C.B.load(P/'R2_TRACE_PATHS.json')
    for n in paths:
        f=src/n;f.parent.mkdir(parents=True,exist_ok=True);f.write_text('x=1\n')
    return src,dst,paths

def test_exact_33_source_copy(tmp_path):
    src,dst,paths=f10_fixture(tmp_path)
    found,refused=C.traced_sources(src,dst,paths,paths)
    assert len(found)==33 and refused==[]
    C.B.check(dst,found)

@pytest.mark.parametrize('kind',['extra','missing','duplicate','unrelated','outside'])
def test_trace_source_set_limits(tmp_path,kind):
    src,dst,paths=f10_fixture(tmp_path);actual=list(paths);expected=list(paths)
    if kind=='extra':actual.append(C.F10_PREFIX+'extra.py')
    if kind=='missing':actual.pop()
    if kind=='duplicate':actual.append(actual[0])
    if kind=='unrelated':actual[-1]=expected[-1]='brody/unrelated.py'
    if kind=='outside':actual[-1]=expected[-1]='../outside.py'
    with pytest.raises(ValueError):C.traced_sources(src,dst,actual,expected)
    assert not list(dst.iterdir())

def test_trace_marker_refusal_before_copy(tmp_path):
    src,dst,paths=f10_fixture(tmp_path);(src/paths[-1]).write_text('x="-----BEGIN PRIVATE KEY-----"\n')
    with pytest.raises(ValueError,match='TRACE_SOURCE_CONTENT_REFUSED'):C.traced_sources(src,dst,paths,paths)
    assert not list(dst.iterdir())

def test_trace_missing_source_before_copy(tmp_path):
    src,dst,paths=f10_fixture(tmp_path);(src/paths[-1]).unlink()
    with pytest.raises(FileNotFoundError):C.traced_sources(src,dst,paths,paths)
    assert not list(dst.iterdir())

def test_trace_bytes_limit(tmp_path,monkeypatch):
    src,dst,paths=f10_fixture(tmp_path);monkeypatch.setattr(C,'F10_MAX_BYTES',10)
    with pytest.raises(ValueError,match='TRACE_SOURCE_BYTES_LIMIT'):C.traced_sources(src,dst,paths,paths)
    assert not list(dst.iterdir())

def test_archive_reference_closed():
    paths=C.B.load(P/'R2_TRACE_PATHS.json');pins=C.B.load(P/'F10_ARCHIVE_REFERENCE_SHA256.json')
    assert len(paths)==len(pins)==33 and set(paths)==set(pins)
    assert all(n.startswith(C.F10_PREFIX) and len(h)==64 for n,h in pins.items())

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
