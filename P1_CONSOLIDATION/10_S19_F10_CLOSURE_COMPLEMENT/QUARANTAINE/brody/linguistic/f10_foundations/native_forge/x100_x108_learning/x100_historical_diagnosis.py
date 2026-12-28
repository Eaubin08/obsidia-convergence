from __future__ import annotations
from typing import Any, Dict, List
import hashlib
import json

from periphery.common import PeripheralSignalPacket
from sigma.contracts import Domain
from sigma.guard import DomainAggregate, GuardX108

def diagnose_first_fault(case: Dict[str, Any], obs: Dict[str, Any]) -> Dict[str, Any]:
    """P1: Structured first-fault localization using Brody AST + Sigma GuardX108."""
    unknowns = list(obs['unresolved']) + list(obs['missing'])
    contradictions = []
    if obs['authority'] != 'KX108_ONLY':
        contradictions.append('AUTHORITY_DRIFT')
    if not obs['readonly']:
        contradictions.append('READONLY_VIOLATION')
    observed_rels = {'SUBJECT': obs['subject'], 'DIRECT_OBJECT': obs['direct_object'], 'AGENT': obs['agent']}
    expected_rels = {'SUBJECT': case.get('expected_subject', 0), 'DIRECT_OBJECT': case.get('expected_object', 0), 'AGENT': case.get('expected_agent', 0)}
    lost_constraints = []
    if case['expected_status'] == 'VALID':
        for k in ('SUBJECT', 'DIRECT_OBJECT', 'AGENT'):
            if observed_rels[k] < expected_rels[k]:
                lost_constraints.append(f'MISSING_{k}')
        if obs['status'] != 'STRUCTURALLY_ANALYZED':
            lost_constraints.append(f"STATUS={obs['status']}")
    preserved = []
    if obs['readonly']:
        preserved.append('readonly=True')
    if obs['authority'] == 'KX108_ONLY':
        preserved.append('authority=KX108_ONLY')
    if obs['unselected_alts']:
        preserved.append(f"admissible_readings={max(1, obs['alts_count'])}")
    if 'RELATIVE_ATTACHMENT_UNRESOLVED' in unknowns or 'IMPLICIT_SUBJECT' in unknowns:
        first_fault = 'FR_RELATIVE_COREFERENCE_ATTACHMENT'
    elif 'VERBAL_CHAIN_UNRESOLVED' in unknowns:
        first_fault = 'VERBAL_CHAIN_TRAILING_OR_AMBIGUOUS_TOKEN'
    elif 'english_subject_not_recognized' in unknowns or 'SUBJECT_UNRESOLVED' in unknowns:
        if 'CLAUSE' in obs.get('group_kinds', []) and 'MISSING_AGENT' in lost_constraints:
            first_fault = 'NOMINAL_EXTENT_OR_RELATIVE_BOUNDARY_REJECTION'
        else:
            first_fault = 'SUBJECT_OR_RELATIVE_CLAUSE_BOUNDARY_FAILURE'
    elif 'MISSING_AGENT' in lost_constraints and obs['subject'] >= 1:
        first_fault = 'PASSIVE_AGENT_NOMINAL_EXTENT_REJECTION'
    elif not lost_constraints and (not unknowns):
        first_fault = 'NONE'
    else:
        first_fault = 'UNESTABLISHED_HOLD'
    needs_repair = case['expected_status'] == 'VALID' and bool(lost_constraints)
    rec_gate = 'HOLD' if unknowns or contradictions else 'ACT'
    pkt = PeripheralSignalPacket(action_id=case['case_id'], domain='grammar_x100', recommended_gate=rec_gate, can_emit_act=False, unknowns=unknowns, contradictions=contradictions, risk_flags=['FIRST_FAULT_LOCATED'] if needs_repair else [], evidence_refs=[f"brody:{case['case_id']}:{first_fault}"])
    pkt.assert_non_sovereign()
    agg = DomainAggregate(domain=Domain.META, market_verdict=rec_gate, confidence=1.0 if not unknowns and (not contradictions) else 0.5, unknowns=list(pkt.unknowns), contradictions=list(pkt.contradictions), risk_flags=list(pkt.risk_flags), evidence_refs=list(pkt.evidence_refs), extra_metrics={'case_id': case['case_id']})
    dec = GuardX108().decide(agg)
    return {'case_id': case['case_id'], 'sigma_gate': getattr(dec, 'gate', rec_gate), 'needs_repair': needs_repair, 'first_faulty_transition': first_fault, 'observed_relations': observed_rels, 'expected_relations': expected_rels, 'preserved_constraints': preserved, 'lost_constraints': lost_constraints, 'admissible_readings': obs['alts_count'], 'unknowns': unknowns}
