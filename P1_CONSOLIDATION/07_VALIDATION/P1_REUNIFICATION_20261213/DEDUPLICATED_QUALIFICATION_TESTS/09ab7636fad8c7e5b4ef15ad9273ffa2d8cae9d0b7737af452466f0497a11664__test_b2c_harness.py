import ast,copy,json
from pathlib import Path
import pytest
import run_s35b2c as M
P=Path(__file__).parent

def test_exact_report_plan():
    report,m,patches=M.load_plan(P)
    assert report['native_outcomes']=={'PASS':711,'SKIP':124}
    assert len(m['source']['candidate_sha256'])==229
    assert set(patches)=={M.POST,M.TICKET,M.K1}
    for n,r in patches.items():
        assert M.B.sha(P/'patches'/n)==r['after']
        assert M.B.sha(P/'b2c_originals'/n)==r['before']

def check_function_delta(name,allowed):
    def tree(folder):return ast.parse((P/folder/name).read_text(encoding='utf-8'))
    def rest(t):
        t.body=[n for n in t.body if not (isinstance(n,ast.FunctionDef) and n.name in allowed)]
        return ast.dump(t,include_attributes=False)
    assert rest(tree('patches'))==rest(tree('b2c_originals'))

def test_decision_store_exact_scope():
    check_function_delta(M.POST,{'_record_bound_fields_for','run_and_persist_kx108_pre_execution_decision'})

def test_ticket_exact_scope():
    check_function_delta(M.TICKET,{'_assert_pre_action_binding'})

def test_historical_migration_exact_scope():
    check_function_delta(M.K1,{'test_all_existing_k1_function_bodies_unchanged_except_phase_dispatch'})
    old=ast.parse((P/'b2c_originals'/M.K1).read_text());new=ast.parse((P/'patches'/M.K1).read_text())
    node=next(n for n in ast.walk(new) if isinstance(n,ast.For) and isinstance(n.iter,ast.Tuple) and 'B2C PRE baseline delta mismatch' in ast.unparse(n) and ast.unparse(n.target)=='(before, after)')
    parent=next(x for x in ast.walk(new) if isinstance(getattr(x,'body',None),list) and node in x.body)
    parent.body.remove(node)
    assert ast.dump(new,include_attributes=False)==ast.dump(old,include_attributes=False)

def test_no_lab_import_in_integrated_modules():
    for n in (M.POST,M.TICKET):
        s=(P/'patches'/n).read_text();assert 'qualification_guard' not in s and 's34_qualification_profile' not in s and 'ACTIVE_EVIDENCE' not in s
