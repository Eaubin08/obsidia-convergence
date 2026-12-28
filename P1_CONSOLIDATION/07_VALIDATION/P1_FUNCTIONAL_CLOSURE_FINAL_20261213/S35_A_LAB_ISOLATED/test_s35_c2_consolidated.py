"""S35-A: same D7 WAL path for 20 unchanged historical C2 test bodies.
07/08 are intentionally NOT replayed as positive: they demand a restore after
an authentic POST ALLOW without new authority. Their negative-post variants
are covered in test_c2_negative_terminal.py. Test-only injection forwarding
never enables the retired public write function in production.
"""
import ast,os
from pathlib import Path
import pytest
from fixture_pre import signed_candidate
from c2_world import make_world
from c2_post import run_c2
from c2_recovery_candidate import Recovery
import c2_apply_candidate as GA
from test_native_pre_lot import load
_original=load('tests/cli/test_governed_content_apply_c2_v0.py')
@pytest.fixture(autouse=True)
def consolidated(signed_candidate,monkeypatch):
    assert os.name=='nt'
    original_injection=_original.C.atomic_replace_with_bytes
    def world(p,**kw):
        w=make_world(p,signed_candidate,monkeypatch,use_bridge=True,recovery_profile=True,**kw)
        w['m'].GA=GA
        w['_s35_recovery']=Recovery(w,monkeypatch)
        return w
    def run(w,**kw):
        r=w['_s35_recovery']
        # Only a historical test-injected replacement is forwarded. This
        # does not call the disabled historical native function by default.
        injected=_original.C.atomic_replace_with_bytes
        if injected is not original_injection:
            def invoke(target,content,expected_pre):
                assert Path(target)==r.target and expected_pre==w['sha_A']
                assert r.wal is not None and r.wal.exists()
                return injected(target,content,expected_pre)
            monkeypatch.setattr(r,'write',invoke)
        return run_c2(w,monkeypatch,recovery=r,**kw)
    monkeypatch.setattr(_original,'GA',GA)
    monkeypatch.setattr(_original,'_world',world)
    monkeypatch.setattr(_original,'_run',run)
for node in ast.parse(Path(_original.__file__).read_bytes()).body:
    if isinstance(node,ast.FunctionDef) and node.name.startswith('test_') and any(isinstance(c,ast.Call) and isinstance(c.func,ast.Name) and c.func.id=='_world' for c in ast.walk(node)) and int(node.name.split('_')[1]) not in (7,8):
        globals()[node.name]=getattr(_original,node.name)
assert len([n for n in globals() if n.startswith('test_')])==20
