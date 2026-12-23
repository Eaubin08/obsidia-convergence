"""Exercise the installed candidate modules through native import paths.
Only the PRE reachability fixture uses the earlier detached lab Guard.
"""
import os,subprocess,sys,ast
from pathlib import Path
import pytest
from scripts import obsidia_test_contract as TC
from scripts import obsidia_windows_acl_scope_v1 as ACL
from test_post_refusal_reconciliation import chain
from test_qualification_pre import world
from fixture_pre import signed_candidate

@pytest.fixture
def clean_git(monkeypatch,tmp_path):
    for key in list(os.environ):
        if key.startswith('GIT_'):monkeypatch.delenv(key,raising=False)
    monkeypatch.setenv('GIT_CONFIG_NOSYSTEM','1');monkeypatch.setenv('GIT_CONFIG_GLOBAL',os.devnull)
    monkeypatch.setenv('GIT_CEILING_DIRECTORIES',str(tmp_path.parent))
    return tmp_path

def test_git_failure_never_passes(clean_git):
    c=TC.build_check('diff',TC.CHECK_TYPE_DIFF_SCOPE,expected_diff_paths=[])
    r=TC._run_diff_scope_check(c,clean_git)
    assert r['result']==TC.RESULT_ERROR and r['reason']=='GIT_DIFF_FAILED' and r['exit_code']!=0,r

def test_git_success_preserved(clean_git):
    subprocess.run(['git','init','-q',str(clean_git)],check=True)
    c=TC.build_check('diff',TC.CHECK_TYPE_DIFF_SCOPE,expected_diff_paths=[])
    assert TC._run_diff_scope_check(c,clean_git)['result']==TC.RESULT_PASS

def test_git_error_aggregate_not_pass(clean_git):
    c=TC.build_test_contract('tc','candidate','batch','target.py',[TC.build_check('diff',TC.CHECK_TYPE_DIFF_SCOPE,expected_diff_paths=[])])
    r=TC.run_test_contract(c,clean_git)
    assert r['aggregate_status']!=TC.AGGREGATE_ALL_REQUIRED_PASS,r
    assert r['kx108_decision'] is None

def test_acl_abi_source():
    source=Path(ACL.__file__).read_text(encoding='utf-8');ast.parse(source)
    assert 'ctypes.POINTER(dword), ctypes.POINTER(dword), ctypes.POINTER(wintypes.BOOL)' in source
    assert 'granted = dword(0)' in source
    assert 'kernel.CloseHandle.argtypes = [wintypes.HANDLE]' in source
    assert 'kernel.CloseHandle.restype = wintypes.BOOL' in source

def test_windows_acl_probe(tmp_path):
    from s34_windows_probe import run_probe
    r=run_probe(tmp_path/'disposable_acl',ACL.observe_effective_file_rights)
    assert r['RESTRICTED_TOKEN_ALLOWED_FILE_WRITE'] and r['RESTRICTED_TOKEN_FORBIDDEN_FILE_WRITE_DENIED'] and not r['os_writer_confinement_proven']

@pytest.mark.parametrize('field,value,reason',[
    ('child_execution_id','child-other','KX108_PRE_CHILD_ID_MISMATCH'),
    ('test_contract_hash','f'*64,'KX108_PRE_TEST_CONTRACT_HASH_MISMATCH'),
    ('batch_execution_id','batch-other','EXECUTION_ENVELOPE_NOT_FOUND'),
])
def test_native_post_exact_binding(chain,field,value,reason):
    w,m,c=chain
    r=m._run_post(c,binding={**c['post_binding'],field:value})
    assert r['status']=='REJECTED' and r['reason']==reason and r['kx108_kernel_call_count']==0,r
    assert not c['post_dc'].exists()

def test_native_post_original_guard_remains_hold(chain):
    w,m,c=chain;r=m._run_post(c)
    assert r['status']=='STORED' and r['verify_ok'] and r['kx108_kernel_call_count']==1,r
    assert r['x108_gate']!='ALLOW',r
    assert m.DS.verify_kx108_decision_record_authenticity(r['record'])==(True,None)

def test_candidate_module_paths(chain):
    root=Path(os.environ['P1_LAB_RUNTIME']).resolve();w,m,c=chain
    for module in (TC,ACL,m.DS):assert Path(module.__file__).resolve().is_relative_to(root)
    # The test profile is not installed into the native candidate tree.
    assert not (root/'sigma/qualification_guard.py').exists()
