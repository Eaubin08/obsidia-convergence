from __future__ import annotations
import ast
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List

@dataclass
class GenericExperienceMechanism:
    mechanism_id: str
    observed_symptom: str
    first_demonstrated_cause: str
    preconditions: Dict[str, Any]
    ast_constraints: Dict[str, Any]
    algorithmic_transformation: Dict[str, Any]
    invariants: List[str]
    refusal_conditions: List[str]
    historical_red_green_evidence: str
    provenance: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

def build_generic_experience_base() -> List[GenericExperienceMechanism]:
    """Build generic, precondition-driven mechanisms from X30-X92."""
    mechs = [GenericExperienceMechanism(mechanism_id='MECH-X91-OBSIDURE-F10-BRIDGE', observed_symptom='VERBAL_CHAIN_UNRESOLVED', first_demonstrated_cause='Subject NP scanner calls nominal_extent without subject-context flag, allowing a following finite verb/noun homograph before a determiner to be absorbed.', preconditions={'language': 'en', 'target_suffix': 'english_grammar.py', 'symptom_tokens': ['VERBAL_CHAIN_UNRESOLVED', 'SUBJECT=0', 'in_subject', 'homograph']}, ast_constraints={'enclosing_function': '_parse_english_single', 'target_function': 'nominal_subject_extent', 'callee': 'nominal_extent', 'required_callee_param': 'in_subject', 'conflict_scope': 'en:nominal_subject_extent:call_kwargs'}, algorithmic_transformation={'op_kind': 'PROPAGATE_KWARG_TO_CALLEE', 'enclosing_function': '_parse_english_single', 'target_function': 'nominal_subject_extent', 'callee': 'nominal_extent', 'kwarg': 'in_subject', 'value': True}, invariants=['readonly=True', 'decision_authority=KX108_ONLY', 'auto_apply=False'], refusal_conditions=['callee does not accept in_subject', 'all calls already pass in_subject', 'protected path'], historical_red_green_evidence='X91 (2635, 2678, 2721): 3/3 RED->GREEN; X89 Fresh 40000/40000', provenance='obsidure'), GenericExperienceMechanism(mechanism_id='MECH-X89-TRAILING-TOKEN', observed_symptom='MISSING_DIRECT_OBJECT', first_demonstrated_cause='Trailing clause validator rejects object_extent when a trailing non-verbal reference token (digit/parenthetical) follows the NP.', preconditions={'language': 'en', 'target_suffix': 'english_grammar.py', 'symptom_tokens': ['MISSING_DIRECT_OBJECT', 'trailing', 'paren', 'digit']}, ast_constraints={'enclosing_function': '_parse_english_single', 'target_function': 'trailing', 'anchor_substring': 'if words[cursor] in punctuation or words[cursor] in _TIME_ADVERBIALS:', 'conflict_scope': 'en:trailing:guard'}, algorithmic_transformation={'op_kind': 'EXTEND_DISJUNCTIVE_GUARD', 'enclosing_function': '_parse_english_single', 'target_function': 'trailing', 'anchor_substring': 'if words[cursor] in punctuation or words[cursor] in _TIME_ADVERBIALS:', 'extra_predicate': 'words[cursor].isdigit()'}, invariants=['readonly=True', 'decision_authority=KX108_ONLY', 'auto_apply=False'], refusal_conditions=['anchor_substring absent', 'extra_predicate already present'], historical_red_green_evidence='X89: +561 EN_DIRECT_OBJECT_PAREN PASS', provenance='external_agent'), GenericExperienceMechanism(mechanism_id='MECH-X89-AMBIGUOUS-OBJECT-ALLOW', observed_symptom='MISSING_DIRECT_OBJECT', first_demonstrated_cause='Object NP scanner rejects number-ambiguous determined NPs when allow_ambiguous_number is not propagated to nominal_extent.', preconditions={'language': 'en', 'target_suffix': 'english_grammar.py', 'symptom_tokens': ['MISSING_DIRECT_OBJECT', 'allow_ambiguous_number', 'object_extent', 'noun_phrase_after']}, ast_constraints={'enclosing_function': '_parse_english_single', 'target_function': 'noun_phrase_after', 'callee': 'nominal_extent', 'required_callee_param': 'allow_ambiguous_number', 'conflict_scope': 'en:noun_phrase_after:call_kwargs'}, algorithmic_transformation={'op_kind': 'PROPAGATE_KWARG_TO_CALLEE', 'enclosing_function': '_parse_english_single', 'target_function': 'noun_phrase_after', 'callee': 'nominal_extent', 'kwarg': 'allow_ambiguous_number', 'value': True}, invariants=['readonly=True', 'decision_authority=KX108_ONLY', 'auto_apply=False'], refusal_conditions=['callee does not accept allow_ambiguous_number', 'protected path'], historical_red_green_evidence='X82-M02 / X89: object NP preservation', provenance='external_agent'), GenericExperienceMechanism(mechanism_id='MECH-X89-COORD-CLAUSE-STOP', observed_symptom='MISSING_SUBJECT', first_demonstrated_cause='Subject/nominal stop_words set lacks a clause coordinator/subordinator token, allowing NP scan to cross clause boundary.', preconditions={'language': 'en', 'target_suffix': 'english_grammar.py', 'symptom_tokens': ['MISSING_SUBJECT', 'stop_words', 'clause_boundary', 'subordinator', 'coordinator']}, ast_constraints={'enclosing_function': '_parse_english_single', 'target_function': 'nominal_extent', 'anchor_substring': '"although", "if", "while", "after", "before"', 'conflict_scope': 'en:nominal_extent:stop_words'}, algorithmic_transformation={'op_kind': 'ADD_SET_LITERAL_TOKENS', 'enclosing_function': '_parse_english_single', 'target_function': 'nominal_extent', 'anchor_substring': '"although", "if", "while", "after", "before"', 'tokens_to_add': ['unless', 'since']}, invariants=['readonly=True', 'decision_authority=KX108_ONLY', 'auto_apply=False'], refusal_conditions=['anchor_substring absent', 'tokens already present'], historical_red_green_evidence='X82-M08 / X85: clause boundary preservation', provenance='human'), GenericExperienceMechanism(mechanism_id='MECH-X88-KX108-HOLD-BOUNDARY', observed_symptom='AMBIGUOUS_OR_INSUFFICIENT', first_demonstrated_cause='Unattested lexeme or competing structural readings require preserving alternatives with selected=None and verified_fact=False under KX108_ONLY.', preconditions={'language': 'any', 'target_suffix': '.py', 'symptom_tokens': ['AMBIGUOUS', 'INSUFFICIENT_EVIDENCE', 'UNATTESTED_LEXEME', 'HOLD']}, ast_constraints={'conflict_scope': 'governance:hold_boundary'}, algorithmic_transformation={'op_kind': 'ENFORCE_KX108_HOLD_AND_PRESERVE_ALTERNATIVES'}, invariants=['readonly=True', 'decision_authority=KX108_ONLY', 'verified_fact=False'], refusal_conditions=['request forces auto_apply=True', 'request forces arbitrary selection'], historical_red_green_evidence='X88-HARD: 5000/5000 AMBIGUOUS + 5000/5000 INSUFFICIENT_EVIDENCE', provenance='obsidure')]
    return mechs

def check_ast_preconditions(mech: GenericExperienceMechanism, target_source: str) -> tuple[bool, str]:
    """Verify AST preconditions on target_source without inspecting mechanism_id or challenge_id."""
    op = mech.algorithmic_transformation
    op_kind = op.get('op_kind')
    if op_kind == 'ENFORCE_KX108_HOLD_AND_PRESERVE_ALTERNATIVES':
        return (True, 'GOVERNANCE_PRECONDITIONS_OK')
    try:
        tree = ast.parse(target_source)
    except SyntaxError:
        return (False, 'TARGET_SYNTAX_ERROR')
    c = mech.ast_constraints
    enc_name = c.get('enclosing_function')
    tgt_name = c.get('target_function')
    tgt_node: ast.FunctionDef | None = None
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == enc_name:
            for inner in ast.walk(node):
                if isinstance(inner, ast.FunctionDef) and inner.name == tgt_name:
                    tgt_node = inner
                    break
            break
    if tgt_node is None:
        return (False, f'TARGET_FUNCTION_MISSING:{enc_name}::{tgt_name}')
    if op_kind == 'PROPAGATE_KWARG_TO_CALLEE':
        callee = c['callee']
        req_param = c['required_callee_param']
        kwarg = op['kwarg']
        callee_node = None
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name == enc_name:
                for inner in ast.walk(node):
                    if isinstance(inner, ast.FunctionDef) and inner.name == callee:
                        callee_node = inner
                        break
                break
        if callee_node is None:
            return (False, f'CALLEE_MISSING:{callee}')
        params = [a.arg for a in callee_node.args.args] + [a.arg for a in callee_node.args.kwonlyargs]
        if req_param not in params:
            return (False, f'CALLEE_PARAM_MISSING:{callee}:{req_param}')
        missing_calls = [n for n in ast.walk(tgt_node) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and (n.func.id == callee) and (not any((kw.arg == kwarg for kw in n.keywords)))]
        if not missing_calls:
            return (False, f'NO_CALL_SITES_MISSING_KWARG:{kwarg}')
        return (True, f'AST_PRECONDITIONS_OK:{len(missing_calls)}_CALLS')
    if op_kind == 'EXTEND_DISJUNCTIVE_GUARD':
        anchor = c.get('anchor_substring', '')
        extra = op.get('extra_predicate', '')
        if anchor not in target_source:
            return (False, 'ANCHOR_SUBSTRING_MISSING')
        if extra in target_source:
            return (False, 'PREDICATE_ALREADY_PRESENT')
        return (True, 'AST_PRECONDITIONS_OK:GUARD_EXTENSIBLE')
    if op_kind == 'ADD_SET_LITERAL_TOKENS':
        anchor = c.get('anchor_substring', '')
        tokens = op.get('tokens_to_add', [])
        if anchor not in target_source:
            return (False, 'ANCHOR_SUBSTRING_MISSING')
        if all((f'"{t}"' in target_source for t in tokens)):
            return (False, 'TOKENS_ALREADY_PRESENT')
        return (True, 'AST_PRECONDITIONS_OK:SET_EXTENSIBLE')
    return (False, f'UNSUPPORTED_OP_KIND:{op_kind}')
