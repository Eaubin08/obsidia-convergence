import ast,copy,json
from pathlib import Path
import pytest
import run_s35b2f as M
P=Path(__file__).parent

def test_exact_reference_plan():
    report,m,patches=M.load_plan(P)
    assert report['qualification_outcomes']=={'PASS':97,'FAIL':0,'ERROR':0,'SKIP':0}
    assert report['native_outcomes']=={'PASS':711,'SKIP':124}
    assert len(m['source']['candidate_sha256'])==231
    assert set(patches)=={M.WRITER,M.CAP}
    for n,r in patches.items():
        assert M.B.sha(P/'patches'/n)==r['after']
        assert M.B.sha(P/'b2f_originals'/n)==r['before']==m['source']['candidate_sha256'][n]

def test_guard_and_decision_store_not_in_patchset():
    _,m,patches=M.load_plan(P)
    assert not set(patches).intersection({M.POST,M.K1,'sigma/guard.py','sigma/protocols.py','sigma/tooling/k1_windows_stable_write.py'})
    assert m['source']['candidate_sha256']['sigma/guard.py']==M.B.load(P/'B2E_PATCHSET.json')['sigma/guard.py']['after']

def functions(p):
    return {f.name:ast.dump(f,include_attributes=False) for f in ast.parse(p.read_text()).body if isinstance(f,ast.FunctionDef)}

def test_doctrine_and_ipc_verification_unchanged():
    a,b=[functions(P/x/M.WRITER) for x in ('b2f_originals','patches')]
    for name in ('_check_doctrine_boundary_if_present','verify_ipc_request','sign_ipc_request','_canonical_ipc_body'):
        assert a[name]==b[name]

def test_writer_no_new_sovereign_decision_or_temp_replacement():
    s=(P/'patches'/M.WRITER).read_text()
    assert 'run_tooling_build_pipeline(' not in s and 'run_and_persist_kx108' not in s
    assert 'os.replace(' not in s and 'K._k1_physical_write_bytes(' in s
    assert s.index('res = CAP.reserve_capability(')<s.index('CAP.verify_capability_binding(')<s.index('K._k1_physical_write_bytes(')<s.index('K.pin_verified_windows_postimage(')
    assert '"sovereign_post_verified": False' in s and '"git_commit_performed": False' in s

def test_native_capability_retranslates_and_checks_gate_before_reserve():
    s=(P/'patches'/M.CAP).read_text()
    assert 'verify_kx108_decision_record_authenticity(pre)' in s and 'pre.get("x108_gate") != "ALLOW"' in s
    assert 'DS._PRE_BINDING_CONTEXT_FIELDS' in s and 'translate_pre_execution_evidence_to_tooling_build_state(' in s
    assert 'run_tooling_build_pipeline(' not in s and 'run_and_persist_kx108' not in s
    assert 'consume_sovereign_ticket' not in s # global cross-rail consumption is not yet integrated

def test_no_nonatomic_fallback_and_authenticated_journal():
    s=(P/'patches'/M.CAP).read_text()
    assert 'ST.require_persistent_kernel_keys' in s and 'hmac.compare_digest' in s
    assert 'jpath.write_text' not in s and 'target_path.parent.mkdir' not in s
    assert '_k1_wal_flush_metadata_parents(target_path)' in s
    assert 'CAPABILITY_COMMIT_POSTIMAGE_MISMATCH' in s

def test_wrong_prior_report_refused(tmp_path):
    r=M.B.load(P/'B2E_RESULT.json');r['native_reference_matches']=False
    (tmp_path/'B2E_RESULT.json').write_text(json.dumps(r))
    for name in ('B2E_CANDIDATE_CONTEXT_MANIFEST.json','B2F_PATCHSET.json'):(tmp_path/name).write_bytes((P/name).read_bytes())
    with pytest.raises(ValueError,match='B2E_REFERENCE_NOT_GREEN'):M.load_plan(tmp_path)
