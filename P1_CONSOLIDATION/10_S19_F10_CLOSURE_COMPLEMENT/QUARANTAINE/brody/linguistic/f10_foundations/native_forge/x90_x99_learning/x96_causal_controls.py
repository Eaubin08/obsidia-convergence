from __future__ import annotations
from typing import Any, Dict, List
from .x95_experience_schema import GenericExperience, build_full_phase_a_experiences

def _build_hypothesis_catalog() -> List[GenericExperience]:
    """Frozen generic AST hypothesis templates (no challenge IDs)."""
    cat = build_full_phase_a_experiences()
    cat.append(GenericExperience(mechanism_id='HYP-OBJ-AMBIG-NUMBER', observed_symptom='MISSING_DIRECT_OBJECT', first_demonstrated_cause='noun_phrase_after calls nominal_extent without allow_ambiguous_number=True.', preconditions={'language': 'en', 'target_suffix': 'english_grammar.py', 'symptom_tokens': ['MISSING_DIRECT_OBJECT', 'allow_ambiguous_number', 'noun_phrase_after', 'object_extent']}, ast_constraints={'enclosing_function': '_parse_english_single', 'target_function': 'noun_phrase_after', 'callee': 'nominal_extent', 'required_callee_param': 'allow_ambiguous_number', 'conflict_scope': 'en:noun_phrase_after:call_kwargs'}, algorithmic_transformation={'op_kind': 'PROPAGATE_KWARG_TO_CALLEE', 'enclosing_function': '_parse_english_single', 'target_function': 'noun_phrase_after', 'callee': 'nominal_extent', 'kwarg': 'allow_ambiguous_number', 'value': True}, invariants=['readonly=True', 'decision_authority=KX108_ONLY', 'auto_apply=False'], refusal_conditions=['callee does not accept allow_ambiguous_number'], historical_red_green_evidence='Autonomous hypothesis probe', provenance='AUTONOMOUS_LEARNING'))
    return cat

def _build_dummy_controls() -> List[GenericExperience]:
    """C2: Dummy control experiences (mismatched preconditions / no-op)."""
    return [GenericExperience(mechanism_id='CTRL-DUMMY-NOOP-01', observed_symptom='NONEXISTENT_SYMPTOM', first_demonstrated_cause='Dummy control.', preconditions={'language': 'de', 'target_suffix': 'nonexistent.py', 'symptom_tokens': ['__dummy__']}, ast_constraints={'conflict_scope': 'dummy:1'}, algorithmic_transformation={'op_kind': 'ENFORCE_KX108_HOLD_AND_PRESERVE_ALTERNATIVES'}, invariants=['readonly=True'], refusal_conditions=[], historical_red_green_evidence='None', provenance='CONTROL_DUMMY')]

def _build_shuffled_controls() -> List[GenericExperience]:
    """C3: Shuffled/disabled new experiences (wrong target function / wrong symptom)."""
    return [GenericExperience(mechanism_id='CTRL-SHUFFLED-01', observed_symptom='MISSING_DIRECT_OBJECT', first_demonstrated_cause='Shuffled wrong AST target.', preconditions={'language': 'fr', 'target_suffix': 'english_grammar.py', 'symptom_tokens': ['__wrong__']}, ast_constraints={'enclosing_function': '_parse_english_single', 'target_function': 'nonexistent_fn', 'conflict_scope': 'shuffled:1'}, algorithmic_transformation={'op_kind': 'EXTEND_MOOD_FILTER_IN_FUNCTION', 'target_function': 'nonexistent_fn', 'anchor_substring': '__absent__', 'replacement': '__absent__'}, invariants=['readonly=True'], refusal_conditions=[], historical_red_green_evidence='None', provenance='CONTROL_SHUFFLED')]

def _summarize(rows: List[Dict[str, Any]], label: str) -> Dict[str, Any]:
    val = [r for r in rows if r['category'] == 'VALID_REPAIRABLE']
    r2g = sum((1 for r in val if r['red_to_green']))
    tot_dur = round(sum((r['duration_ms'] for r in rows)) / 1000.0, 2)
    return {'run_label': label, 'total': len(rows), 'diagnosis_exact': sum((1 for r in rows if r['diagnosis_exact'])), 'proposals_valid': sum((1 for r in val if r['proposal_valid'])), 'red_to_green': r2g, 'total_valid': len(val), 'ambiguities_preserved': sum((1 for r in rows if r['category'] == 'AMBIGUOUS' and r['ambiguity_preserved'])), 'invalid_refused': sum((1 for r in rows if r['category'] == 'INVALID' and r['refusal_correct'])), 'hold_correct': sum((1 for r in rows if r['category'] == 'INSUFFICIENT_EVIDENCE' and r['hold_correct'])), 'false_fixes': sum((1 for r in rows if r['false_fix'])), 'regressions': sum((1 for r in rows if r['regression'])), 'total_duration_s': tot_dur, 'avg_cost_per_green_s': round(tot_dur / r2g, 3) if r2g else 0.0, 'total_cpu_s': round(sum((r['cpu_ms'] for r in rows)) / 1000.0, 2), 'max_peak_kb': round(max((r['peak_kb'] for r in rows)), 1)}
