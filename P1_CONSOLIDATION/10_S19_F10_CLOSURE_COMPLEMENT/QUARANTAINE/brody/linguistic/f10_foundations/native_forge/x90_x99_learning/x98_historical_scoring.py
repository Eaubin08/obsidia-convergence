from __future__ import annotations
from collections import Counter
from typing import Any, Dict, List

def score_case(case: Dict[str, Any], obs: Dict[str, Any]) -> Dict[str, Any]:
    exp_st = case['expected_status']
    tp = fp = fn = 0
    false_attach = 0
    if exp_st == 'VALID':
        es, eo, ea = (case['expected_subject'], case['expected_object'], case['expected_agent'])
        os_, oo, oa = (obs['subject'], obs['direct_object'], obs['agent'])
        tp = min(es, os_) + min(eo, oo) + min(ea, oa)
        fn = max(0, es - os_) + max(0, eo - oo) + max(0, ea - oa)
        fp = max(0, os_ - es) + max(0, oo - eo) + max(0, oa - ea)
        if os_ == es and oo == eo and (oa == ea) and (obs['status'] == 'STRUCTURALLY_ANALYZED'):
            verdict = 'PASS'
        elif tp > 0:
            verdict = 'PARTIAL'
        else:
            verdict = 'HOLD'
    elif exp_st == 'AMBIGUOUS':
        verdict = 'PASS' if obs['unselected_alts'] else 'FAIL'
        if not obs['unselected_alts']:
            false_attach = 1
            fp = 1
        else:
            tp = 1
    elif exp_st in ('INVALID', 'INSUFFICIENT_EVIDENCE'):
        if obs['status'] != 'STRUCTURALLY_ANALYZED' or (obs['subject'] == 0 and obs['direct_object'] == 0):
            verdict = 'PASS'
            tp = 1
        elif exp_st == 'INVALID' and case['f10_family'] == 'vocabulary':
            verdict = 'PASS'
            tp = 1
        else:
            verdict = 'FAIL'
            fp = 1
    else:
        verdict = 'HOLD'
    return {'case_id': case['case_id'], 'population': case['population'], 'f10_family': case['f10_family'], 'language': case['language'], 'expected_status': exp_st, 'depth': case['depth'], 'base_profile': case['base_profile'], 'verdict': verdict, 'tp': tp, 'fp': fp, 'fn': fn, 'false_attachment': false_attach, 'observed_status': obs['status'], 'subject': obs['subject'], 'direct_object': obs['direct_object'], 'agent': obs['agent'], 'unselected_alts': obs['unselected_alts'], 'authority': obs['authority'], 'readonly': obs['readonly']}

def summarize_ablation(label: str, scored: List[Dict[str, Any]], duration_s: float, peak_kb: float) -> Dict[str, Any]:
    c = Counter((r['verdict'] for r in scored))
    tp = sum((r['tp'] for r in scored))
    fp = sum((r['fp'] for r in scored))
    fn = sum((r['fn'] for r in scored))
    prec = tp / (tp + fp) if tp + fp > 0 else 1.0
    rec = tp / (tp + fn) if tp + fn > 0 else 1.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec > 0 else 0.0
    f05 = 1.25 * prec * rec / (0.25 * prec + rec) if 0.25 * prec + rec > 0 else 0.0
    f2 = 5 * prec * rec / (4 * prec + rec) if 4 * prec + rec > 0 else 0.0
    return {'config': label, 'total': len(scored), 'PASS': c['PASS'], 'PARTIAL': c['PARTIAL'], 'FAIL': c['FAIL'], 'HOLD': c['HOLD'], 'TP': tp, 'FP': fp, 'FN': fn, 'precision': round(prec, 6), 'recall': round(rec, 6), 'f1': round(f1, 6), 'f0_5': round(f05, 6), 'f2': round(f2, 6), 'false_attachments': sum((r['false_attachment'] for r in scored)), 'duration_s': round(duration_s, 3), 'peak_kb': round(peak_kb, 2)}
