from __future__ import annotations
from typing import Any, Dict, List
from collections import Counter
from ..x90_x99_learning.x95_historical_engine import apply_generic_op

def apply_x102_op(source: str, op: Dict[str, Any]) -> str:
    op_kind = op.get('op_kind')
    if op_kind == 'GUARD_INCOMPATIBLE_SUBJECT_VERB_AGREEMENT':
        anchor = op['anchor_substring']
        guard = op['guard_code']
        if anchor not in source or guard in source:
            return source
        return source.replace(anchor, anchor + '\n' + guard, 1)
    return apply_generic_op(source, op)

def summarize(label: str, scored: List[Dict[str, Any]], wall_s: float, cpu_s: float, peak_kb: float) -> Dict[str, Any]:
    c = Counter((r['verdict'] for r in scored))
    tp = sum((r['tp'] for r in scored))
    fp = sum((r['fp'] for r in scored))
    fn = sum((r['fn'] for r in scored))
    prec = tp / (tp + fp) if tp + fp > 0 else 1.0
    rec = tp / (tp + fn) if tp + fn > 0 else 1.0

    def fb(b: float) -> float:
        b2 = b * b
        return (1 + b2) * prec * rec / (b2 * prec + rec) if b2 * prec + rec > 0 else 0.0
    return {'config': label, 'total': len(scored), 'PASS': c['PASS'], 'PARTIAL': c['PARTIAL'], 'FAIL': c['FAIL'], 'HOLD': c['HOLD'], 'TP': tp, 'FP': fp, 'FN': fn, 'precision': round(prec, 6), 'recall': round(rec, 6), 'f0_5': round(fb(0.5), 6), 'f1': round(fb(1.0), 6), 'f2': round(fb(2.0), 6), 'f3': round(fb(3.0), 6), 'false_attachments': sum((r['false_attachment'] for r in scored)), 'wall_s': round(wall_s, 3), 'cpu_s': round(cpu_s, 3), 'peak_kb': round(peak_kb, 2)}
