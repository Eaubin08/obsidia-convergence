import ast,copy,json
from pathlib import Path
import pytest
import run_s35b2d as M
P=Path(__file__).parent

def test_exact_reference_plan():
    report,m,patches=M.load_plan(P)
    assert report['qualification_outcomes']=={'PASS':59,'FAIL':0,'ERROR':0,'SKIP':0}
    assert report['native_outcomes']=={'PASS':711,'SKIP':124}
    assert set(patches)=={M.POST,M.K1}
    for n,r in patches.items():
        assert M.B.sha(P/'patches'/n)==r['after']
        assert M.B.sha(P/'b2d_originals'/n)==r['before']
    assert M.B.load(P/'B2D_ADDITIONS.json')=={M.PHASE:M.B.sha(P/'patches'/M.PHASE)}


def trees(n):
    return [ast.parse((P/folder/n).read_text(encoding='utf-8')) for folder in ('b2d_originals','patches')]


def funcs(t):return {n.name:n for n in t.body if isinstance(n,ast.FunctionDef)}

def check_function_delta(name,allowed):
    old,new=trees(name)
    assert set(funcs(old))==set(funcs(new))
    for t in (old,new):t.body=[n for n in t.body if not (isinstance(n,ast.FunctionDef) and n.name in allowed)]
    assert ast.dump(old,include_attributes=False)==ast.dump(new,include_attributes=False)


def test_only_phase_decision_functions_changed():
    check_function_delta(M.POST,{'run_and_persist_kx108_pre_execution_decision','run_and_persist_kx108_post_execution_decision'})


def test_only_historical_comparator_changed():
    check_function_delta(M.K1,{'test_all_existing_k1_function_bodies_unchanged_except_phase_dispatch'})


def test_migration_admits_exact_deltas_and_no_wildcard():
    old,new=trees(M.K1)
    # Verify the only changes to the historical comparison itself are the
    # two exact POST string substitutions and one exact PRE substitution.
    deltas={}
    for node in ast.walk(new):
        if isinstance(node,ast.AugAssign) and ast.unparse(node.target)=='allowed_changes':
            v=ast.literal_eval(node.value)
            if any('phase_result_dir' in b for a,b in v):
                deltas['post']=v
                parent=next(x for x in ast.walk(new) if isinstance(getattr(x,'body',None),list) and node in x.body)
                parent.body.remove(node);break
    for node in ast.walk(new):
        if isinstance(node,ast.Assert) and isinstance(node.msg,ast.Constant) and node.msg.value=='B2D PRE phase delta mismatch':
            parent=next(x for x in ast.walk(new) if isinstance(getattr(x,'body',None),list) and node in x.body)
            i=parent.body.index(node);deltas['pre']=(ast.literal_eval(parent.body[i-1].value),)
            del parent.body[i-1:i+2];break
    assert set(deltas)=={'pre','post'}
    assert ast.dump(old,include_attributes=False)==ast.dump(new,include_attributes=False)
    oldsrc=(P/'b2d_originals'/M.POST).read_text(encoding='utf-8');newsrc=(P/'patches'/M.POST).read_text(encoding='utf-8')
    for name,pairs in [('run_and_persist_kx108_pre_execution_decision',deltas['pre']),('run_and_persist_kx108_post_execution_decision',deltas['post'])]:
        s=ast.get_source_segment(oldsrc,funcs(ast.parse(oldsrc))[name]);actual=funcs(ast.parse(newsrc))[name]
        for a,b in pairs:
            assert s.count(a)==1
            s=s.replace(a,b,1)
        assert ast.dump(ast.parse(s).body[0],include_attributes=False)==ast.dump(actual,include_attributes=False)


def test_native_module_is_non_authorizing_and_no_lab_import():
    s=(P/'patches'/M.PHASE).read_text(encoding='utf-8')
    assert 'RuleContract' not in s and 'qualification_guard' not in s and 'run_tooling_build_pipeline' not in s
    assert 'run_test_contract(' not in s and 'store_test_contract_result(' not in s
    assert "'execution_authorized':False" in s and "'independent_attestation':False" in s


def test_b2d_preimage_migration_is_exact():
    _,m,patches=M.load_plan(P);assert len(m['source']['candidate_sha256'])==229
    for n in patches:assert M.B.sha(P/'b2d_originals'/n)==m['source']['candidate_sha256'][n]
