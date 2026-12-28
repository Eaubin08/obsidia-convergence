from __future__ import annotations
from typing import Any, Dict, List

def enrich_method_memory(gm_list):
    enriched: List[Dict[str, Any]] = []
    for gm in gm_list:
        enriched.append({'method_id': gm['method_id'], 'origin': gm['provenance'], 'initial_problem': gm['origin_problem'], 'target_goal': f"Resolve {gm['origin_problem']} without regressions", 'demonstrated_cause': gm['demonstrated_cause'], 'abstract_principle': gm['cognitive_principle'], 'preconditions': gm['preconditions'], 'invariants': gm['invariants_preserved'], 'admissible_operations': [gm['python_implementation']], 'counterexamples': gm['counterexamples'], 'red_green_results': gm['red_green_proof'], 'known_limits': gm['restrictions'], 'exact_provenance': gm['provenance'], 'compatible_methods': gm['composable_with'], 'prior_composition_failures': ['Overgeneralization of METH-X91 without GM-04 (X101-EX144-117)']})
    return enriched
