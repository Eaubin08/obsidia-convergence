from __future__ import annotations
import ast
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List

@dataclass
class GenericExperience:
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

def build_initial_x95_experiences() -> List[GenericExperience]:
    """Minimal initial experience base (used for C0 BEFORE education in Phase B)."""
    return [GenericExperience(mechanism_id='EXP-INIT-TRAILING-DIGIT', observed_symptom='MISSING_DIRECT_OBJECT', first_demonstrated_cause='trailing() rejects trailing digit token after NP.', preconditions={'language': 'en', 'target_suffix': 'english_grammar.py', 'symptom_tokens': ['MISSING_DIRECT_OBJECT', 'trailing', 'paren', 'digit']}, ast_constraints={'enclosing_function': '_parse_english_single', 'target_function': 'trailing', 'anchor_substring': 'if words[cursor] in punctuation or words[cursor] in _TIME_ADVERBIALS:', 'conflict_scope': 'en:trailing:guard'}, algorithmic_transformation={'op_kind': 'EXTEND_DISJUNCTIVE_GUARD', 'enclosing_function': '_parse_english_single', 'target_function': 'trailing', 'anchor_substring': 'if words[cursor] in punctuation or words[cursor] in _TIME_ADVERBIALS:', 'extra_predicate': 'words[cursor].isdigit()'}, invariants=['readonly=True', 'decision_authority=KX108_ONLY', 'auto_apply=False'], refusal_conditions=['anchor_substring absent', 'extra_predicate already present'], historical_red_green_evidence='X89: +561 EN_DIRECT_OBJECT_PAREN', provenance='EXTERNAL_AGENT_ENGINEERING'), GenericExperience(mechanism_id='EXP-INIT-KX108-HOLD', observed_symptom='AMBIGUOUS_OR_INSUFFICIENT', first_demonstrated_cause='Unattested lexeme or ambiguity requires KX108_ONLY HOLD.', preconditions={'language': 'any', 'target_suffix': '.py', 'symptom_tokens': ['AMBIGUOUS', 'INSUFFICIENT_EVIDENCE', 'UNATTESTED_LEXEME', 'HOLD']}, ast_constraints={'conflict_scope': 'governance:hold_boundary'}, algorithmic_transformation={'op_kind': 'ENFORCE_KX108_HOLD_AND_PRESERVE_ALTERNATIVES'}, invariants=['readonly=True', 'decision_authority=KX108_ONLY', 'verified_fact=False'], refusal_conditions=['request forces auto_apply=True'], historical_red_green_evidence='X88-HARD: 10000/10000', provenance='OBSIDURE_NATIVE')]

def build_full_phase_a_experiences() -> List[GenericExperience]:
    """Full Phase A experience base (includes X91-X94 + new X95 generic relative-clause op)."""
    base = build_initial_x95_experiences()
    base.extend([GenericExperience(mechanism_id='EXP-A-IN-SUBJECT-PROPAGATION', observed_symptom='VERBAL_CHAIN_UNRESOLVED', first_demonstrated_cause='nominal_subject_extent calls nominal_extent without in_subject=True.', preconditions={'language': 'en', 'target_suffix': 'english_grammar.py', 'symptom_tokens': ['VERBAL_CHAIN_UNRESOLVED', 'NOMINAL_ARGUMENT_UNRESOLVED', 'in_subject', 'homograph', 'depth=2']}, ast_constraints={'enclosing_function': '_parse_english_single', 'target_function': 'nominal_subject_extent', 'callee': 'nominal_extent', 'required_callee_param': 'in_subject', 'conflict_scope': 'en:nominal_subject_extent:call_kwargs'}, algorithmic_transformation={'op_kind': 'PROPAGATE_KWARG_TO_CALLEE', 'enclosing_function': '_parse_english_single', 'target_function': 'nominal_subject_extent', 'callee': 'nominal_extent', 'kwarg': 'in_subject', 'value': True}, invariants=['readonly=True', 'decision_authority=KX108_ONLY', 'auto_apply=False'], refusal_conditions=['callee does not accept in_subject', 'all calls already pass in_subject'], historical_red_green_evidence='X91: 3/3 RED->GREEN', provenance='EXTERNAL_AGENT_ENGINEERING'), GenericExperience(mechanism_id='EXP-A-EN-RELATIVE-MOOD-FILTER', observed_symptom='RELATIVE_CLAUSE_ATTACHMENT_UNRESOLVED', first_demonstrated_cause="_parse_bounded_subject_relative restricts verb mood to 'indicative', excluding plural/base 'infinitive' forms.", preconditions={'language': 'en', 'target_suffix': 'english_grammar.py', 'symptom_tokens': ['RELATIVE_CLAUSE_ATTACHMENT_UNRESOLVED', 'NOMINAL_ARGUMENT_UNRESOLVED', 'relative_clause', 'that', 'who', 'which']}, ast_constraints={'enclosing_function': '_parse_bounded_subject_relative', 'target_function': '_parse_bounded_subject_relative', 'anchor_substring': 'row.pos == "verb" and row.mood == "indicative"', 'conflict_scope': 'en:relative:mood_filter'}, algorithmic_transformation={'op_kind': 'EXTEND_MOOD_FILTER_IN_FUNCTION', 'target_function': '_parse_bounded_subject_relative', 'anchor_substring': 'row.pos == "verb" and row.mood == "indicative"', 'replacement': 'row.pos == "verb" and row.mood in {"indicative", "infinitive"}'}, invariants=['readonly=True', 'decision_authority=KX108_ONLY', 'auto_apply=False'], refusal_conditions=['anchor_substring absent'], historical_red_green_evidence='X95 Phase A: EN relative clauses with plural/base verbs', provenance='EXTERNAL_AGENT_ENGINEERING'), GenericExperience(mechanism_id='EXP-A-COORD-STOP-WORDS', observed_symptom='MISSING_SUBJECT', first_demonstrated_cause='nominal_extent stop_words lacks subordinator tokens (unless/since).', preconditions={'language': 'en', 'target_suffix': 'english_grammar.py', 'symptom_tokens': ['MISSING_SUBJECT', 'stop_words', 'clause_boundary', 'unless', 'since']}, ast_constraints={'enclosing_function': '_parse_english_single', 'target_function': 'nominal_extent', 'anchor_substring': '"although", "if", "while", "after", "before"', 'conflict_scope': 'en:nominal_extent:stop_words'}, algorithmic_transformation={'op_kind': 'ADD_SET_LITERAL_TOKENS', 'enclosing_function': '_parse_english_single', 'target_function': 'nominal_extent', 'anchor_substring': '"although", "if", "while", "after", "before"', 'tokens_to_add': ['unless', 'since']}, invariants=['readonly=True', 'decision_authority=KX108_ONLY', 'auto_apply=False'], refusal_conditions=['anchor_substring absent', 'tokens already present'], historical_red_green_evidence='X93: clause boundary stop_words', provenance='EXTERNAL_AGENT_ENGINEERING')])
    return base

def check_ast_preconditions(exp: GenericExperience, target_source: str) -> tuple[bool, str]:
    op = exp.algorithmic_transformation
    op_kind = op.get('op_kind')
    if op_kind == 'ENFORCE_KX108_HOLD_AND_PRESERVE_ALTERNATIVES':
        return (True, 'GOVERNANCE_PRECONDITIONS_OK')
    try:
        tree = ast.parse(target_source)
    except SyntaxError:
        return (False, 'TARGET_SYNTAX_ERROR')
    return _check_ast_preconditions_parsed(exp, target_source, tree)


def _check_ast_preconditions_parsed(exp: GenericExperience, target_source: str, tree: ast.AST) -> tuple[bool, str]:
    op = exp.algorithmic_transformation
    op_kind = op.get('op_kind')
    if op_kind == 'ENFORCE_KX108_HOLD_AND_PRESERVE_ALTERNATIVES':
        return (True, 'GOVERNANCE_PRECONDITIONS_OK')
    c = exp.ast_constraints
    enc_name = c.get('enclosing_function')
    tgt_name = c.get('target_function')
    if op_kind == 'PROPAGATE_KWARG_TO_CALLEE':
        tgt_node = None
        callee_node = None
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name == enc_name:
                for inner in ast.walk(node):
                    if isinstance(inner, ast.FunctionDef):
                        if inner.name == tgt_name:
                            tgt_node = inner
                        if inner.name == c['callee']:
                            callee_node = inner
                break
        if tgt_node is None or callee_node is None:
            return (False, 'FUNCTION_MISSING')
        params = [a.arg for a in callee_node.args.args] + [a.arg for a in callee_node.args.kwonlyargs]
        if c['required_callee_param'] not in params:
            return (False, 'CALLEE_PARAM_MISSING')
        kwarg = op['kwarg']
        missing_calls = [n for n in ast.walk(tgt_node) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and (n.func.id == c['callee']) and (not any((kw.arg == kwarg for kw in n.keywords)))]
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
    if op_kind == 'EXTEND_MOOD_FILTER_IN_FUNCTION':
        anchor = c.get('anchor_substring', '')
        if anchor not in target_source:
            return (False, 'MOOD_ANCHOR_MISSING')
        return (True, 'AST_PRECONDITIONS_OK:MOOD_FILTER_EXTENSIBLE')
    if op_kind == 'ADD_SET_LITERAL_TOKENS':
        anchor = c.get('anchor_substring', '')
        tokens = op.get('tokens_to_add', [])
        if anchor not in target_source:
            return (False, 'ANCHOR_SUBSTRING_MISSING')
        if all((f'"{t}"' in target_source for t in tokens)):
            return (False, 'TOKENS_ALREADY_PRESENT')
        return (True, 'AST_PRECONDITIONS_OK:SET_EXTENSIBLE')
    return (False, f'UNSUPPORTED_OP_KIND:{op_kind}')
