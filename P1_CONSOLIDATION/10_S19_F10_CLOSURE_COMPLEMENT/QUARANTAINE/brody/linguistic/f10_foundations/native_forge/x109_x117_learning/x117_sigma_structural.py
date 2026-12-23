from __future__ import annotations
from typing import Any, Dict, List
import hashlib
import json


def build_f10_structural_signal(*, case: Dict[str, Any], obs: Dict[str, Any], method_id: str, method_version: str, provenance: str, relevant_experiences: List[str], contradictions: List[str], unknowns: List[str], truth_score: float | None, mismatch_score: float) -> Dict[str, Any]:
    """Build the 17-field F10 structural signal packet without mutating grammatical relations."""
    return {'case_id': case['case_id'], 'language': case['language'], 'family': case.get('category') or case.get('family', ''), 'surface': case['surface'], 'spans': obs.get('spans', []), 'ast_structure': {'status': obs.get('status'), 'group_kinds': obs.get('group_kinds', [])}, 'relations': {'subject': obs.get('subject', 0), 'direct_object': obs.get('direct_object', 0), 'agent': obs.get('agent', 0)}, 'admissible_alternatives': obs.get('unselected_alts', []), 'preserved_ambiguities': bool(obs.get('unselected_alts')), 'unknowns': list(unknowns), 'provenance': provenance, 'source_hashes': {'surface_sha256': hashlib.sha256(case['surface'].encode('utf-8')).hexdigest()[:16]}, 'applied_method': method_id, 'method_version': method_version, 'relevant_experiences': list(relevant_experiences), 'identified_contradictions': list(contradictions), 'evidence_reliability': {'truth_score': truth_score, 'mismatch_score': mismatch_score}}
