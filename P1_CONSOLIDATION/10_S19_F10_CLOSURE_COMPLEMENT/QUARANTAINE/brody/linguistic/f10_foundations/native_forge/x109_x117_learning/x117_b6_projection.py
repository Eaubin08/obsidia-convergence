from __future__ import annotations
from typing import Any, Dict, List


def adapt_method_to_b6_doc(m: Dict[str, Any]) -> Dict[str, Any]:
    """Adapt a procedural method to the canonical B6 Native Memory document schema."""
    return {'id': m['method_id'], 'title': f"Procedural Method: {m['method_id']}", 'source_ref': f"f10://procedural/method/{m['method_id']}", 'path': f"f10/methods/{m['method_id']}.json", 'excerpt': f"{m['cognitive_principle']} (Origin: {m['origin_problem']})", 'score': 1000, 'tags': ['procedural', 'method', m.get('provenance', 'HISTORICAL'), 'f10'], 'readonly': True, 'decision_authority': 'KX108_ONLY', 'emits_act': False, 'memory_write': False, 'method_payload': {'origin_problem': m.get('origin_problem'), 'demonstrated_cause': m.get('demonstrated_cause'), 'cognitive_principle': m.get('cognitive_principle'), 'python_implementation': m.get('python_implementation'), 'preconditions': m.get('preconditions', []), 'invariants_preserved': m.get('invariants_preserved', []), 'restrictions': m.get('restrictions', []), 'provenance': m.get('provenance'), 'composable_with': m.get('composable_with', [])}}
