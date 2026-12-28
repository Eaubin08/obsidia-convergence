from __future__ import annotations
import ast
from typing import Any, Dict, List
from .x95_experience_schema import GenericExperience, check_ast_preconditions

def apply_generic_op(source: str, op: Dict[str, Any]) -> str:
    op_kind = op['op_kind']
    if op_kind == 'PROPAGATE_KWARG_TO_CALLEE':
        tree = ast.parse(source)
        enc_name = op['enclosing_function']
        tgt_name = op['target_function']
        callee = op['callee']
        kwarg = op['kwarg']
        val_repr = repr(op['value'])
        tgt_node = None
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name == enc_name:
                for inner in ast.walk(node):
                    if isinstance(inner, ast.FunctionDef) and inner.name == tgt_name:
                        tgt_node = inner
                        break
                break
        if tgt_node is None:
            return source
        calls = [n for n in ast.walk(tgt_node) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and (n.func.id == callee) and (not any((kw.arg == kwarg for kw in n.keywords)))]
        calls.sort(key=lambda n: (n.end_lineno or 0, n.end_col_offset or 0), reverse=True)
        lines = source.splitlines(keepends=True)
        for call in calls:
            li = (call.end_lineno or 1) - 1
            col = (call.end_col_offset or 1) - 1
            lines[li] = lines[li][:col] + f', {kwarg}={val_repr}' + lines[li][col:]
        updated = ''.join(lines)
        ast.parse(updated)
        return updated
    if op_kind == 'EXTEND_DISJUNCTIVE_GUARD':
        anchor = op['anchor_substring']
        extra = op['extra_predicate']
        if anchor not in source or extra in source:
            return source
        updated = source.replace(anchor, anchor[:-1] + f' or {extra}:', 1)
        ast.parse(updated)
        return updated
    if op_kind == 'EXTEND_MOOD_FILTER_IN_FUNCTION':
        anchor = op['anchor_substring']
        repl = op['replacement']
        if anchor not in source:
            return source
        updated = source.replace(anchor, repl)
        ast.parse(updated)
        return updated
    if op_kind == 'ADD_SET_LITERAL_TOKENS':
        anchor = op['anchor_substring']
        tokens = op['tokens_to_add']
        if anchor not in source:
            return source
        add_str = ', '.join((f'"{t}"' for t in tokens if f'"{t}"' not in source))
        if not add_str:
            return source
        updated = source.replace(anchor, f'{anchor}, {add_str}', 1)
        ast.parse(updated)
        return updated
    return source

def _select_from_experiences(experiences: List[GenericExperience], sigma_diag: Dict[str, Any], request: RepairRequest, target_source: str) -> List[GenericExperience]:
    symptom = sigma_diag['symptom']
    blob = ' '.join([symptom.lower(), request.objective.lower(), request.summary.lower(), *(ec.raw_details.lower() for ec in request.error_contexts), *(k.lower() for ec in request.error_contexts for k in ec.violated_keywords)])
    scored: List[tuple[int, GenericExperience]] = []
    for exp in experiences:
        lang = request.error_contexts[0].violated_keywords[0] if request.error_contexts[0].violated_keywords else 'en'
        if exp.preconditions.get('language') not in ('any', lang):
            continue
        if not request.repo_targets[0].endswith(exp.preconditions.get('target_suffix', '')):
            continue
        ok, _ = check_ast_preconditions(exp, target_source)
        if not ok:
            continue
        score = 3 if exp.observed_symptom == symptom else 0
        score += sum((1 for tok in exp.preconditions.get('symptom_tokens', []) if tok.lower() in blob))
        if score > 0:
            scored.append((score, exp))
    scored.sort(key=lambda x: x[0], reverse=True)
    selected: List[GenericExperience] = []
    used_scopes: set[str] = set()
    for _, exp in scored:
        scope = exp.ast_constraints.get('conflict_scope', exp.mechanism_id)
        if scope in used_scopes:
            continue
        selected.append(exp)
        used_scopes.add(scope)
        if len(selected) >= 3:
            break
    return selected
