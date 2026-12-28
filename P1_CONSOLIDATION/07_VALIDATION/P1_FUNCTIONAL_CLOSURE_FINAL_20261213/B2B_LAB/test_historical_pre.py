"""Replay original assertion tails with new authenticated lab fixture.
No change to the original files, assertions or skip predicates. The original
fixture setup was replaced, so this is not a native global test count.
"""
import ast,os
from pathlib import Path
from fixture_pre import signed_candidate
from test_qualification_pre import world,invoke
from periphery.world_calls.sovereign_ticket import issue_sovereign_ticket_from_decision_record
import pytest

def tail(path,name,marker):
    p=Path(os.environ['P1_LAB_RUNTIME'])/path
    tree=ast.parse(p.read_text(encoding='utf-8'),filename=str(p));fn=next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name==name)
    indices=[i for i,n in enumerate(fn.body) if marker in ast.unparse(n)]
    assert len(indices)==1,(name,indices)
    return compile(ast.Module(body=fn.body[indices[0]:],type_ignores=[]),str(p),'exec')

def test_original_pre_allow_assertions(world,monkeypatch):
    out=invoke(world,monkeypatch);m=world['m']
    code=tail('tests/cli/test_kx108_pre_execution_gate_v0.py','test_16_17_real_clean_approved_pre_state_yields_allow',"rec = out['record']")
    exec(code,{'out':out,'_skip_if_expected_c132_hold':m._skip_if_expected_c132_hold})
    assert world['store'].count()==9

def test_original_unrelated_action_denial_assertions(world,monkeypatch):
    result=invoke(world,monkeypatch);m=world['m'];dc=world['dec']
    code=tail('tests/cli/test_k1_pre_action_binding_red_v1.py','test_canonical_pre_cannot_authorize_unrelated_action','_skip_if_expected_c132_hold')
    exec(code,{'result':result,'helpers':{'_skip_if_expected_c132_hold':m._skip_if_expected_c132_hold},'DS':m.DS,'dc':dc,'pytest':pytest,'issue_sovereign_ticket_from_decision_record':issue_sovereign_ticket_from_decision_record})
    # More precise than the historic broad AssertionError: the actual consumer
    # authenticates the lab receipt, then rejects the action binding.
    with pytest.raises(AssertionError,match='SOVEREIGN_TICKET_PRE_ACTION_BINDING:'):
        issue_sovereign_ticket_from_decision_record(result['decision_record_id'],action_id='UNRELATED_ACTION_B',scope='bounded_apply',input_hash='f'*64,decision_store_dir=dc,world_call_class='GOVERNED_WRITE')
