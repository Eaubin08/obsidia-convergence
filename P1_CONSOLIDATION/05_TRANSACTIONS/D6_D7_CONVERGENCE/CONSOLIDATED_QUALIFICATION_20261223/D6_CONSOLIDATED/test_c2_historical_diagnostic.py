"""Original C2 bodies are NOT changed. Only 22 functions call _world.
The fixture uses the real bridge, a bound hash-only contract instead of
arbitrary subprocess checks, and signed detached PRE/POST qualification.
Old injection targets and unauthenticated rollback requests stay unchanged
so their failures are visible, never converted into green results.
"""
import ast,inspect
from pathlib import Path
import pytest
from fixture_pre import signed_candidate
from c2_world import make_world
from c2_post import run_c2
from test_native_pre_lot import load
_original=load('tests/cli/test_governed_content_apply_c2_v0.py')
@pytest.fixture(autouse=True)
def adapted_world(signed_candidate,monkeypatch):
    monkeypatch.setattr(_original,'_world',lambda p,**kw:make_world(p,signed_candidate,monkeypatch,use_bridge=True,**kw))
    monkeypatch.setattr(_original,'_run',lambda w,**kw:run_c2(w,monkeypatch,**kw))
for node in ast.parse(Path(_original.__file__).read_bytes()).body:
    if isinstance(node,ast.FunctionDef) and node.name.startswith('test_') and any(isinstance(c,ast.Call) and isinstance(c.func,ast.Name) and c.func.id=='_world' for c in ast.walk(node)):
        globals()[node.name]=getattr(_original,node.name)
assert len([n for n in globals() if n.startswith('test_')])==22
