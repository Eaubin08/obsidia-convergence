"""11 historical tests whose SKIP origin is the shared C2 fixture.
Only _fixture changes, never the original bodies or their assertions.
"""
import pytest
from fixture_pre import signed_candidate
from k1_world import kworld,qualified_k1
from test_native_pre_lot import load
_original=load('tests/cli/test_k1_pre_action_binding_positive_v1.py')
@pytest.fixture(autouse=True)
def adapted(qualified_k1,monkeypatch):
    w=qualified_k1
    monkeypatch.setattr(_original,'_fixture',lambda p:(w['world'],w['target'],w['proposal'],w['ticket_args']))
for name in dir(_original):
    if name.startswith('test_'):globals()[name]=getattr(_original,name)
