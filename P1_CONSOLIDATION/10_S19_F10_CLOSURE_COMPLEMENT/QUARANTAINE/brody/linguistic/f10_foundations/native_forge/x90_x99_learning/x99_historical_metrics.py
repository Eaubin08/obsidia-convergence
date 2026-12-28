from __future__ import annotations
from collections import Counter
from typing import Any, Dict, List

def compute_metrics(label: str, scored: List[Dict[str, Any]], wall_s: float, cpu_s: float, peak_kb: float) -> Dict[str, Any]:
    c = Counter((r['verdict'] for r in scored))
    tp = sum((r['tp'] for r in scored))
    fp = sum((r['fp'] for r in scored))
    fn = sum((r['fn'] for r in scored))
    prec = tp / (tp + fp) if tp + fp > 0 else 1.0
    rec = tp / (tp + fn) if tp + fn > 0 else 1.0

    def fbeta(b: float) -> float:
        b2 = b * b
        return (1 + b2) * prec * rec / (b2 * prec + rec) if b2 * prec + rec > 0 else 0.0
    return {'config': label, 'total': len(scored), 'PASS': c['PASS'], 'PARTIAL': c['PARTIAL'], 'FAIL': c['FAIL'], 'HOLD': c['HOLD'], 'TP': tp, 'FP': fp, 'FN': fn, 'precision': round(prec, 6), 'recall': round(rec, 6), 'f0_5': round(fbeta(0.5), 6), 'f1': round(fbeta(1.0), 6), 'f2': round(fbeta(2.0), 6), 'f3': round(fbeta(3.0), 6), 'false_attachments': sum((r['false_attachment'] for r in scored)), 'wall_s': round(wall_s, 3), 'cpu_s': round(cpu_s, 3), 'peak_kb': round(peak_kb, 2), 'throughput_cases_per_s': round(len(scored) / wall_s, 2) if wall_s > 0 else 0.0}
