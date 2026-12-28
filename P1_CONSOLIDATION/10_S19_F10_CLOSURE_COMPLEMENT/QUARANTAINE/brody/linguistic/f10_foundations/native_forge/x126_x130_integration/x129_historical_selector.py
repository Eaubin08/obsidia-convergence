from __future__ import annotations
from typing import Dict, Any, List, Optional, Tuple
from ..x90_x99_learning.x95_experience_schema import GenericExperience, check_ast_preconditions

def select_x95_native_experience(request: Dict[str, Any], experiences: List[Dict[str, Any]], target_source: Optional[str]=None) -> Tuple[Optional[Dict[str, Any]], str, str]:
    """Sélecteur natif X95 : sélectionne sans oracle ni ID forcé."""
    is_code_problem = request.get('is_code_problem', False)
    repo_targets = request.get('repo_targets', [])
    utterance = request.get('utterance', '')
    if not is_code_problem or not repo_targets:
        return (None, 'REJECT_SURFACE_CONVERSATIONAL_NOT_CODE', 'Surface conversational input cannot be mapped to AST mutation.')
    if not target_source:
        return (None, 'HOLD_MISSING_TARGET_SOURCE', 'No Python AST target source supplied.')
    symptom_tokens = set(request.get('symptom_tokens', []))
    for exp_dict in experiences:
        exp = GenericExperience(mechanism_id=exp_dict['mechanism_id'], observed_symptom=exp_dict['observed_symptom'], first_demonstrated_cause=exp_dict['first_demonstrated_cause'], preconditions=exp_dict['preconditions'], ast_constraints=exp_dict['ast_constraints'], algorithmic_transformation=exp_dict['algorithmic_transformation'], invariants=exp_dict.get('invariants', []), refusal_conditions=exp_dict.get('refusal_conditions', []), historical_red_green_evidence=exp_dict.get('historical_red_green_evidence', ''), provenance=exp_dict.get('provenance', 'OBSIDURE_NATIVE'))
        exp_symptom_tokens = set(exp.preconditions.get('symptom_tokens', []))
        if symptom_tokens & exp_symptom_tokens:
            ok, reason = check_ast_preconditions(exp, target_source)
            if ok:
                return (exp_dict, 'NATIVE_SELECTED_PASS', f'Matched on AST preconditions: {reason}')
    return (None, 'HOLD_NO_MATCHING_PRECONDITIONS', 'No generic experience satisfied AST preconditions.')
