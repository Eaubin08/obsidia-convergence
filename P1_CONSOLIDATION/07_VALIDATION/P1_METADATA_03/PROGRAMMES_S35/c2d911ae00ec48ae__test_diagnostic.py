import json,os,subprocess,sys
from pathlib import Path
import pytest
import run_s35b2a_diagnostic as D
P=Path(__file__).parent

def test_real_report_selection():
    nodes=D.select_nodes(D.B.load(P/'R1_NATIVE_DELTA_R2.json'),D.B.load(P/'R2_NATIVE_NODE_INVENTORY.json'),D.B.load(P/'R1_NATIVE_NODE_INVENTORY.json'))
    assert len(nodes)==25 and len(set(nodes))==25

def test_delta_tamper_refused():
    d=D.B.load(P/'R1_NATIVE_DELTA_R2.json');d['changed_nodes'].pop()
    with pytest.raises(ValueError):D.select_nodes(d,D.B.load(P/'R2_NATIVE_NODE_INVENTORY.json'),D.B.load(P/'R1_NATIVE_NODE_INVENTORY.json'))

@pytest.mark.parametrize('o,u,p,expected',[('PASS','PASS','FAIL','PATCH_ASSOCIATED'),('PASS','FAIL','FAIL','COPY_CONTEXT_ASSOCIATED'),('FAIL','FAIL','FAIL','ORIGINAL_NOT_REPRODUCED'),('PASS','PASS','PASS','NOT_REPRODUCED_IN_SELECTION'),('PASS','FAIL','PASS','COPY_FAILURE_PATCH_REPAIRED'),('PASS','SKIP','FAIL','OTHER_OUTCOME_REQUIRES_REVIEW')])
def test_classification(o,u,p,expected):
    arms={k:{'nodes':[{'nodeid':'n','outcome':v}]} for k,v in zip(('original','unpatched','patched'),(o,u,p))}
    assert D.classify(['n'],arms)[0]['classification']==expected

def test_observer_real_pytest(tmp_path):
    (tmp_path/'test_probe.py').write_text('def test_fail():\n    raise ValueError("SECRET_SENTINEL_NOT_EXPORTED")\n\ndef test_pass():\n    assert True\n')
    env=dict(os.environ,PYTHONPATH=str(P),PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',S35_FRAME_ROOT=str(tmp_path),S35_FRAME_REPORT=str(tmp_path/'frames.json'),S35_BASELINE_REPORT=str(tmp_path/'nodes.json'))
    r=subprocess.run([sys.executable,'-B','-m','pytest','-q','-p','s35_failure_frames','-p','s35_baseline_capture','-p','no:cacheprovider'],cwd=tmp_path,env=env,capture_output=True,text=True)
    assert r.returncode==1
    frames=(tmp_path/'frames.json').read_text();assert 'SECRET_SENTINEL' not in frames
    v=json.loads(frames);assert v[0]['exception']=='ValueError' and v[0]['frames'][-1]['file']=='test_probe.py' and v[0]['frames'][-1]['line']==2
    assert json.loads((tmp_path/'nodes.json').read_text())['outcomes']=={'FAIL':1,'PASS':1}

def test_stage_public_exact(tmp_path):
    from public_artifacts import stage_public
    root=tmp_path/'root';root.mkdir();dst=tmp_path/'dst';dst.mkdir()
    (root/'public.json').write_text('{"candidate": true}');(root/'other.json').write_text('{}')
    pin=D.B.sha(root/'public.json');r=stage_public(root,dst,{'public.json':pin,'missing.json':None})
    assert r=={'copied_or_present_sha256':{'public.json':pin},'missing':['missing.json']}
    assert sorted(x.name for x in dst.iterdir())==['public.json']
    assert stage_public(root,dst,{'public.json':pin})['copied_or_present_sha256']=={'public.json':pin}

@pytest.mark.parametrize('bad',[b'{"key":"-----BEGIN PRIVATE KEY-----"}',b'not-json',b'[]'])
def test_stage_public_refuses_invalid(tmp_path,bad):
    from public_artifacts import stage_public
    root=tmp_path/'root';root.mkdir();dst=tmp_path/'dst';dst.mkdir();(root/'bad.json').write_bytes(bad)
    with pytest.raises(ValueError):stage_public(root,dst,{'bad.json':None})
    assert not list(dst.iterdir())

def test_stage_public_wrong_pin(tmp_path):
    from public_artifacts import stage_public
    root=tmp_path/'root';root.mkdir();dst=tmp_path/'dst';dst.mkdir();(root/'public.json').write_text('{}')
    with pytest.raises(ValueError,match='HISTORICAL_PIN_MISMATCH'):stage_public(root,dst,{'public.json':'0'*64})
    assert not list(dst.iterdir())
