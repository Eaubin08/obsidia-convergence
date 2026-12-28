import ast,json,copy
from pathlib import Path
import pytest
import run_s35b2g as M
P=Path(__file__).parent

def test_prior_exact_report_and_patch():
    report,m,patches=M.load_plan(P)
    assert report['qualification_outcomes']=={'PASS':160,'FAIL':0,'ERROR':0,'SKIP':0}
    assert report['native_outcomes']=={'PASS':711,'SKIP':124}
    assert set(patches)=={M.CAP}
    for n,r in patches.items():
        assert M.B.sha(P/'patches'/n)==r['after']
        assert M.B.sha(P/'b2g_originals'/n)==r['before']==m['source']['candidate_sha256'][n]

def test_unchanged_native_authority_and_k1():
    _,m,patches=M.load_plan(P)
    assert set(patches).isdisjoint({'sigma/guard.py','sigma/protocols.py','sigma/tooling/governed_bounded_apply.py','periphery/world_calls/sovereign_ticket.py','periphery/world_calls/ticket_store.py',M.WRITER,M.POST})
    for n in ('sigma/guard.py','sigma/protocols.py','periphery/world_calls/sovereign_ticket.py',M.WRITER,M.POST):
        assert n in m['source']['candidate_sha256']

def funcs(p):return {f.name:ast.dump(f,include_attributes=False) for f in ast.parse(p.read_text()).body if isinstance(f,ast.FunctionDef)}

def test_capability_verifier_unchanged():
    a,b=(funcs(P/x/M.CAP) for x in ('b2g_originals','patches'))
    assert a['verify_capability_binding']==b['verify_capability_binding']
    assert a['_validate_journal_dir']==b['_validate_journal_dir']
    assert a['_atomic_write_json_fsync']==b['_atomic_write_json_fsync']

def test_native_consumption_before_local_reservation_and_flush():
    s=(P/'patches'/M.CAP).read_text()
    assert 'ST.issue_sovereign_ticket_from_decision_record(' in s
    assert 'TS.verify_and_consume_sovereign_ticket(' in s
    assert 'consumed_store_path=' not in s
    assert s.index('TS.verify_and_consume_sovereign_ticket(')<s.index('os.fsync(f.fileno())')<s.index('_k1_wal_flush_metadata_parents(ledger)')
    assert s.index('claim=_consume_shared_pre(')<s.index('_atomic_write_json_fsync(p,rec)')
    assert '_review_shared_claim(data.get("shared_claim"),cap)' in s
    assert 'run_and_persist_kx108' not in s and 'run_tooling_build_pipeline(' not in s

def test_prior_reference_failure_refused(tmp_path):
    r=M.B.load(P/'B2F_RESULT.json');r['native_reference_matches']=False
    (tmp_path/'B2F_RESULT.json').write_text(json.dumps(r))
    for name in ('B2F_CANDIDATE_CONTEXT_MANIFEST.json','B2G_PATCHSET.json'):(tmp_path/name).write_bytes((P/name).read_bytes())
    with pytest.raises(ValueError,match='B2F_REFERENCE_NOT_GREEN'):M.load_plan(tmp_path)

def test_wrong_patch_preimage_refused(tmp_path):
    for name in ('B2F_RESULT.json','B2F_CANDIDATE_CONTEXT_MANIFEST.json'):(tmp_path/name).write_bytes((P/name).read_bytes())
    p=M.B.load(P/'B2G_PATCHSET.json');p[M.CAP]['before']='0'*64
    (tmp_path/'B2G_PATCHSET.json').write_text(json.dumps(p))
    with pytest.raises(ValueError,match='PATCH_PREIMAGE_MISMATCH'):M.load_plan(tmp_path)
