"""Diagnostic campaign: unchanged historic POST test bodies, adapted PRE fixture.
POST uses the unmodified S32 Guard. Synthetic POST input is the historic
fixture, not an actual applied write. Failures are retained and reported.
"""
from pathlib import Path
import os,inspect
import pytest
from fixture_pre import signed_candidate
from test_qualification_pre import world,invoke,ProductionGuard
from test_native_pre_lot import load
from sigma import protocols
NAMES=['test_a_pre_id_missing_rejected_no_kernel_call','test_a2_pre_id_empty_rejected','test_b_pre_record_integrity_invalid_rejected','test_c_referenced_record_is_post_phase_rejected','test_d_e_pre_gate_hold_or_block_rejected','test_f_pre_approval_id_mismatch_rejected','test_g_pre_eah_mismatch_rejected','test_h_post_binding_eah_mismatch_rejected','test_i_tampered_envelope_eah_drift_rejected','test_i2_missing_post_binding_field_rejected','test_j_valid_linked_post_executes_kernel_once','test_j2_kernel_invoked_exactly_once','test_19_pre_record_hash_bound_from_reloaded_record','test_19b_changing_pre_bytes_rejects_linked_post','test_11_linked_post_record_fields','test_22_post_allow_keeps_eligible','test_22b_post_hold_must_rollback','test_22c_post_block_must_rollback','test_23e_invalid_post_record_must_rollback','test_23f_unlinked_post_record_holds','test_25b_disposition_never_writes']
@pytest.mark.parametrize('name',NAMES)
def test_historical_post(world,monkeypatch,tmp_path,name):
    out=invoke(world,monkeypatch);assert out['record']['x108_gate']=='ALLOW'
    monkeypatch.setattr(protocols,'GuardX108',ProductionGuard)
    monkeypatch.syspath_prepend(str(Path(os.environ['P1_LAB_RUNTIME'])/'tests/cli'))
    mod=load('tests/cli/test_kx108_post_pre_binding_v0.py')
    env=world['env'];kw=world['kw'];child=env['children'][0]
    chain={'tmp':tmp_path,'ex':kw['execution_dir'],'cx':kw['pre_execution_context_dir'],'pre_dc':world['dec'],'post_dc':tmp_path/'post_dec','env':env,'child':child,'approval_id':kw['approval_id'],'pre_id':out['decision_record_id'],'target':child['target_path'],'post_binding':{'batch_execution_id':env['batch_execution_id'],'child_execution_id':child['child_execution_id'],'execution_authority_hash':env['execution_authority_hash'],'approval_id':kw['approval_id'],'test_contract_hash':env['test_contract_hash'],'test_result_id':'tr-d1-0001','test_result_record_hash':'trh-d1-0001-record-hash','kx108_input_translation_hash':'k'*64}}
    f=getattr(mod,name);args={k:{'chain':chain,'tmp_path':tmp_path,'monkeypatch':monkeypatch}[k] for k in inspect.signature(f).parameters}
    f(**args)
