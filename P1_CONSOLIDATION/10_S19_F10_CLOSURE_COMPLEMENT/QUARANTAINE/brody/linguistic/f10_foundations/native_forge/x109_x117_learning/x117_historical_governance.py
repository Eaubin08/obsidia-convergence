from __future__ import annotations
from typing import Any, Dict

from brody.agents.obsidure_repair_contract import REPAIR_BOUNDARY, assert_repair_boundary

def run_12_step_gate(cand: Dict[str, Any], sigma_ok: bool, guard_pkt: Dict[str, Any]) -> Dict[str, Any]:
    """Execute P4 12-step governance gate before sandbox admission."""
    assert_repair_boundary(REPAIR_BOUNDARY)
    steps = {'1_provenance': cand['teacher_provenance'] in ('NONE', 'TEACHER_SUPPLIED_E4', 'TEACHER_SUPPLIED_QWEN'), '2_context_compat': bool(cand['applicability_domain']), '3_sigma_consistency': sigma_ok and cand['sigma_consistency_status'] == 'CONSISTENT', '4_preconditions': bool(cand['preconditions']), '5_sandbox_permissions': REPAIR_BOUNDARY['decision_authority'] == 'KX108_ONLY' and (not REPAIR_BOUNDARY['auto_apply']), '6_red_green': cand['red_green_passed'], '7_independent_exam': cand['independent_exam_passed'], '8_no_historical_regression': cand['historical_regressions'] == 0, '9_ambiguities_preserved': cand['ambiguities_preserved'], '10_no_false_attachments': cand['false_attachments'] == 0, '11_evidence_integrity': bool(cand['source_sha256']), '12_admission_authority': guard_pkt['memory_promotion_guard_packet']['decision_authority'] == 'KX108_ONLY'}
    passed = all(steps.values())
    if not steps['3_sigma_consistency'] or not steps['9_ambiguities_preserved'] or (not steps['10_no_false_attachments']) or (not steps['8_no_historical_regression']):
        decision = 'METHOD_REJECTED'
    elif not steps['6_red_green'] or not steps['7_independent_exam']:
        decision = 'METHOD_HOLD'
    elif passed:
        decision = cand['target_lifecycle']
    else:
        decision = 'METHOD_HOLD'
    return {'method_id': cand['method_id'], 'decision': decision, 'steps': steps, 'passed_all': passed}
