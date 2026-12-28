import ast,copy,hashlib,json
from pathlib import Path
import pytest
import run_s35b2b as M
P=Path(__file__).parent

def test_exact_report_plan():
    report,m,patches=M.load_plan(P)
    assert len(m['source']['candidate_sha256'])==229 and len(m['extra_repo_sources'])==34
    assert len(patches)==3 and report['native_reference_matches']
    for n,row in patches.items():assert M.B.sha(P/'patches'/n)==row['after']

def test_migration_assertions_unchanged():
    n=M.C357
    def assertions(p):return [ast.dump(x,include_attributes=False) for x in ast.walk(ast.parse(p.read_text())) if isinstance(x,ast.Assert)]
    assert assertions(P/'originals'/n)==assertions(P/'patches'/n)

def test_k1_comparison_not_removed():
    n=M.K1
    old=ast.parse((P/'originals'/n).read_text());new=ast.parse((P/'patches'/n).read_text())
    # Exactly one new allowed_changes += statement, and no removed statement.
    f=next(x for x in new.body if isinstance(x,ast.FunctionDef) and x.name=='test_all_existing_k1_function_bodies_unchanged_except_phase_dispatch')
    target=next(x for x in ast.walk(f) if isinstance(x,ast.If) and ast.unparse(x.test)=="name == 'run_and_persist_kx108_post_execution_decision'")
    add=[x for x in target.body if isinstance(x,ast.AugAssign) and ast.unparse(x.target)=='allowed_changes'];assert len(add)==1
    assert len(ast.literal_eval(add[0].value))==3
    target.body.remove(add[0]);assert ast.dump(old,include_attributes=False)==ast.dump(new,include_attributes=False)

def test_post_only_function_delta():
    # Patchset bytes already hash-pinned; verify the new function exists, with no lab profile imports.
    s=(P/'patches'/M.POST).read_text();f=next(x for x in ast.parse(s).body if isinstance(x,ast.FunctionDef) and x.name=='run_and_persist_kx108_post_execution_decision')
    assert [a.arg for a in f.args.kwonlyargs]==['rule_measurements','expected_measurement_bindings','c132_replay_store','c132_expected_policy_sha256','c132_policy_predecessors']
    assert 'qualification_guard' not in s and 's34_qualification_profile' not in s

def test_other_native_functions_and_module_unchanged():
    n=M.POST
    old=ast.parse((P/'originals'/n).read_text());new=ast.parse((P/'patches'/n).read_text())
    def rest(tree):
        tree.body=[x for x in tree.body if not (isinstance(x,ast.FunctionDef) and x.name=='run_and_persist_kx108_post_execution_decision')]
        return ast.dump(tree,include_attributes=False)
    assert rest(old)==rest(new)
