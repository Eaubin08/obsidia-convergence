"""Execute all 56 historical K1 test bodies unchanged, with D3 PRE fixture.
The original case fixture is replaced, not original assertions or skips.
The two late key-provenance tests still request case inside their own scope.
"""
from fixture_pre import signed_candidate
from k1_world import kworld,qualified_k1
from test_native_pre_lot import load
import pytest

@pytest.fixture
def case(qualified_k1):
    w=qualified_k1
    return w['world'],w['target'],w['proposal'],w['ticket_args']

_original=load('tests/cli/test_k1_governed_singlewrite_v1.py')
for _name in dir(_original):
    if _name.startswith('test_') and callable(getattr(_original,_name)):
        globals()[_name]=getattr(_original,_name)
assert len([n for n in globals() if n.startswith('test_')])==56
