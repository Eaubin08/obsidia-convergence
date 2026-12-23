"""12 historical ticket tests using _approved_world -> C2 _world.
Preserve bodies. Reuse an authentic decision already produced by the isolated
PRE fixture instead of making a second PRE with the same consumed measures.
Native negative _decide calls stay intact. No positive record fabricated.
"""
import pytest
from fixture_pre import signed_candidate
from k1_world import kworld,qualified_k1
from test_native_pre_lot import load
_original=load('tests/test_kx108_k1_ticket_decision_binding.py')
NAMES=['test_record_altered_after_issuance_is_refused','test_forged_record_with_recomputed_structural_hash_is_refused','test_input_binding_mismatch_is_refused','test_scope_outside_the_decision_domain_is_refused','test_verified_non_allow_decision_cannot_authorize','test_expired_ticket_is_refused','test_consumed_nonce_is_refused','test_a_decision_backs_a_single_execution','test_unauthenticated_legacy_record_is_refused','test_unavailable_decision_store_fails_closed','test_production_without_kernel_secret_authenticates_nothing','test_verified_allow_decision_is_usable_once_with_its_provenance']
@pytest.fixture
def stores(qualified_k1,monkeypatch):
    w=qualified_k1;v=w['world'];s={'decisions':v['dc'],'nonces':str(w['root']/'nonces.jsonl'),'root':w['root']}
    real=_original._decide
    def approved(stores):return v,w['target'],w['proposal'],w['ticket_args']
    def decide(stores,**overrides):
        if overrides:return real(stores,**overrides)
        r=_original.S.load_kx108_decision_record(v['pre_id'],stores['decisions'])
        if _original.S.verify_kx108_decision_record_authenticity(r)!=(True,None):raise PermissionError('AUTHENTIC_PRE_REQUIRED')
        return r
    monkeypatch.setattr(_original,'_approved_world',approved)
    monkeypatch.setattr(_original,'_decide',decide)
    monkeypatch.setattr(_original.S,'KX108_DECISION_DIR',v['dc'])
    return s
for name in NAMES:globals()[name]=getattr(_original,name)
