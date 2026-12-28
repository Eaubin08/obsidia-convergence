import ast,copy,json
from pathlib import Path
import pytest
import run_s35b2e as M
P=Path(__file__).parent

def dump(t):return ast.dump(t,include_attributes=False)
def trees(n):return [ast.parse((P/folder/n).read_text(encoding='utf-8')) for folder in ('b2e_originals','patches')]
def funcs(t):return {n.name:n for n in t.body if isinstance(n,ast.FunctionDef)}

def test_exact_reference_plan():
    report,m,patches=M.load_plan(P)
    assert report['qualification_outcomes']=={'PASS':76,'FAIL':0,'ERROR':0,'SKIP':0}
    assert report['native_outcomes']=={'PASS':711,'SKIP':124}
    assert len(m['source']['candidate_sha256'])==230
    for n,r in patches.items():
        assert M.B.sha(P/'patches'/n)==r['after']
        assert M.B.sha(P/'b2e_originals'/n)==r['before']==m['source']['candidate_sha256'][n]
    assert M.B.load(P/'B2E_ADDITIONS.json')=={M.PHASE:M.B.sha(P/'patches'/M.PHASE)}


def test_only_two_decision_functions_changed():
    old,new=trees(M.POST);allowed={'run_and_persist_kx108_pre_execution_decision','run_and_persist_kx108_post_execution_decision'}
    assert set(funcs(old))==set(funcs(new))
    for t in (old,new):t.body=[n for n in t.body if not (isinstance(n,ast.FunctionDef) and n.name in allowed)]
    assert dump(old)==dump(new)


def test_historical_comparator_exact_deltas():
    old,new=trees(M.K1);deltas={}
    for node in ast.walk(new):
        if isinstance(node,ast.AugAssign) and ast.unparse(node.target)=='allowed_changes':
            v=ast.literal_eval(node.value)
            if any('phase_rule_context' in b for a,b in v):
                deltas['post']=v;parent=next(x for x in ast.walk(new) if isinstance(getattr(x,'body',None),list) and node in x.body);parent.body.remove(node);break
    for node in ast.walk(new):
        if isinstance(node,ast.Assert) and isinstance(node.msg,ast.Constant) and node.msg.value=='B2E PRE rule delta mismatch':
            parent=next(x for x in ast.walk(new) if isinstance(getattr(x,'body',None),list) and node in x.body)
            i=parent.body.index(node);deltas['pre']=(ast.literal_eval(parent.body[i-1].value),);del parent.body[i-1:i+2];break
    assert set(deltas)=={'pre','post'} and dump(old)==dump(new)
    a=(P/'b2e_originals'/M.POST).read_text();b=(P/'patches'/M.POST).read_text()
    for name,pairs in [('run_and_persist_kx108_pre_execution_decision',deltas['pre']),('run_and_persist_kx108_post_execution_decision',deltas['post'])]:
        s=ast.get_source_segment(a,funcs(ast.parse(a))[name])
        for before,after in pairs:
            assert s.count(before)==1;s=s.replace(before,after,1)
        assert dump(ast.parse(s).body[0])==dump(funcs(ast.parse(b))[name])


def test_guard_decision_logic_identical_except_candidate_context_transport():
    old,new=trees(M.GUARD)
    oc,nc=[next(x for x in t.body if isinstance(x,ast.ClassDef) and x.name=='GuardX108') for t in (old,new)]
    of,nf=[next(x for x in c.body if isinstance(x,ast.FunctionDef) and x.name=='decide') for c in (oc,nc)]
    calls=[x for x in ast.walk(nf) if isinstance(x,ast.Call) and isinstance(x.func,ast.Attribute) and x.func.attr=='validate_candidate_rule_measurements']
    assert len(calls)==1
    call=calls[0];kw=[x for x in call.keywords if x.arg=='phase_rule_context'];assert len(kw)==1;call.keywords.remove(kw[0])
    assert dump(of)==dump(nf)
    for c in (oc,nc):c.body=[x for x in c.body if not isinstance(x,ast.FunctionDef) or x.name!='validate_candidate_rule_measurements']
    assert dump(old)==dump(new)


def test_protocol_only_transports_review_not_authority():
    old,new=trees(M.PROTOCOLS);a=funcs(old)['run_tooling_build_pipeline'];b=funcs(new)['run_tooling_build_pipeline']
    k=[(i,x) for i,x in enumerate(b.args.kwonlyargs) if x.arg=='phase_rule_context'];assert len(k)==1
    i,_=k[0];del b.args.kwonlyargs[i];del b.args.kw_defaults[i]
    nodes=[x for x in b.body if isinstance(x,ast.If) and ast.unparse(x.test)=='phase_rule_context is not None'];assert len(nodes)==1;b.body.remove(nodes[0]);assert dump(old)==dump(new)


def test_new_module_no_registry_or_act():
    s=(P/'patches'/M.PHASE).read_text();assert 'RULE_CONTRACT_REGISTRY' not in s and 'qualification_guard' not in s and 'run_tooling_build_pipeline' not in s
    assert 'run_test_contract(' not in s and 'store_test_contract_result(' not in s
    assert '"authorizes_execution":False' in s and 'host_protection_authenticated=False' in s


def test_only_four_pinned_changes_and_one_addition():
    _,m,patches=M.load_plan(P)
    assert set(patches)=={M.POST,M.K1,M.GUARD,M.PROTOCOLS}
    assert set(M.B.load(P/'B2E_ADDITIONS.json'))=={M.PHASE}
    assert M.PHASE not in m['source']['candidate_sha256']
