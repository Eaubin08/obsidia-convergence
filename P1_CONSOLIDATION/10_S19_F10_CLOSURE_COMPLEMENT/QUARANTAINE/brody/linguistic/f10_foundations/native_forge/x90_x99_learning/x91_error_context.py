from __future__ import annotations
from typing import Any, Dict, List
from brody.agents.obsidure_repair_contract import ErrorContextRecord

F10_TARGET_PATH = "brody/linguistic/english_grammar.py"

def f10_case_to_error_context(case_report: Dict[str, Any], *, attempt: int=1, target_path: str=F10_TARGET_PATH) -> ErrorContextRecord:
    """Convert an observed F10 reproduction record into an ErrorContextRecord.

    Does NOT embed any supposed code patch or solution.
    """
    missing = list(case_report.get('missing') or [])
    error_type = str(missing[0]) if missing else 'VERBAL_CHAIN_UNRESOLVED'
    obs = case_report.get('observed_relations', {})
    toks = [f"{t['id']}:{t['raw']}({','.join(t.get('nature_candidates', []))})" for t in case_report.get('tokens') or []]
    raw_details = f"case_id={case_report.get('case_id')} | surface={case_report.get('surface')!r} | status={case_report.get('status')} | expected={case_report.get('expected_relations')} | observed_SUBJECT={obs.get('SUBJECT', 0)} | observed_DIRECT_OBJECT={obs.get('DIRECT_OBJECT', 0)} | tokens={' '.join(toks)}"
    return ErrorContextRecord(attempt=attempt, error_type=error_type, raw_details=raw_details[:2000], target_path=target_path, build_stderr='', first_error_line=f"{error_type} on {case_report.get('case_id')}", violated_keywords=['SUBJECT', 'DIRECT_OBJECT', error_type], mutation_directive='', recommended_strategy='')
