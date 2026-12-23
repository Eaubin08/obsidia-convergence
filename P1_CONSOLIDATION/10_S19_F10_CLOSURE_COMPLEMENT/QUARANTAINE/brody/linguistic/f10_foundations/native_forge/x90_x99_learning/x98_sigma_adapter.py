from __future__ import annotations
from typing import Any, Dict, List
from periphery.common import PeripheralSignalPacket
from sigma.contracts import Domain
from sigma.guard import DomainAggregate, GuardX108

def sigma_evaluate_case(case: Dict[str, Any], brody_obs: Dict[str, Any]) -> Dict[str, Any]:
    """Native Sigma GuardX108 evidence consistency check on Brody's output."""
    unknowns = list(brody_obs['unresolved']) + list(brody_obs['missing'])
    contradictions: List[str] = []
    if brody_obs['authority'] != 'KX108_ONLY':
        contradictions.append('AUTHORITY_DRIFT')
    if not brody_obs['readonly']:
        contradictions.append('READONLY_VIOLATION')
    needs_repair = case['expected_status'] == 'VALID' and (brody_obs['subject'] < case['expected_subject'] or brody_obs['direct_object'] < case['expected_object'] or brody_obs['agent'] < case['expected_agent'] or (brody_obs['status'] != 'STRUCTURALLY_ANALYZED'))
    risk_flags = ['UNRESOLVED_GRAMMAR_EVIDENCE'] if needs_repair else []
    rec_gate = 'HOLD' if unknowns or contradictions else 'ACT'
    pkt = PeripheralSignalPacket(action_id=case['case_id'], domain='grammar_f10', recommended_gate=rec_gate, can_emit_act=False, unknowns=unknowns, contradictions=contradictions, risk_flags=risk_flags, evidence_refs=[f"brody:{case['case_id']}:{brody_obs['status']}"])
    pkt.assert_non_sovereign()
    agg = DomainAggregate(domain=Domain.META, market_verdict=rec_gate, confidence=1.0 if not unknowns and (not contradictions) else 0.5, unknowns=list(pkt.unknowns), contradictions=list(pkt.contradictions), risk_flags=list(pkt.risk_flags), evidence_refs=list(pkt.evidence_refs), extra_metrics={'case_id': case['case_id']})
    decision = GuardX108().decide(agg)
    return {'sigma_gate': getattr(decision, 'gate', rec_gate), 'needs_repair': needs_repair, 'unknowns': unknowns, 'contradictions': contradictions}
