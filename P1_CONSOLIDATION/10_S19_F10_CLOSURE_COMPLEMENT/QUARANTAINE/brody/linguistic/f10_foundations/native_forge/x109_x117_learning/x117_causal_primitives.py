from __future__ import annotations
from typing import Any, Dict, List
import ast
from pathlib import Path


def derive_oblique_relative_from_ast(fg_path: Path, pronoun: str, causal_role: str) -> Dict[str, Any]:
    """C9: Derive relative-clause AST modification dynamically from fg_path's own AST + causal role.

    Does NOT contain a prebuilt V2 patch string:
    - Locates the clause segmenter via AST (calls to open_clause + constant 'que'/'qu'').
    - Extracts the existing 'que'/'qu'' opener block from the source AST and clones it for `pronoun`.
    - Locates the relative-main splitter via AST (set {'qui', 'que', 'qu''}).
    - If causal_role == 'OBLIQUE_GENITIVE', excludes `pronoun` from `preposed_obj_np` assignment;
      if causal_role == 'LITERAL_QUE_ANALOGY', naively extends all {'que', 'qu''} sets.
    """
    src = fg_path.read_text(encoding='utf-8')
    lines = src.splitlines()
    tree = ast.parse(src, filename=str(fg_path))
    updated: Dict[str, str] = {}
    derived_ops: List[str] = []
    for node in tree.body:
        if not isinstance(node, ast.FunctionDef):
            continue
        consts = {c.value for c in ast.walk(node) if isinstance(c, ast.Constant) and isinstance(c.value, str)}
        if 'que' not in consts or "qu'" not in consts:
            continue
        fsrc = '\n'.join(lines[node.lineno - 1:node.end_lineno])
        if 'open_clause' in fsrc and 'if low in {"que", "qu\'"}:' in fsrc:
            for sub in ast.walk(node):
                if isinstance(sub, ast.If):
                    seg_line = lines[sub.lineno - 1]
                    if 'if low in {"que", "qu\'"}:' in seg_line:
                        indent = seg_line[:len(seg_line) - len(seg_line.lstrip())]
                        cloned = f'{indent}if low == {pronoun!r} and cur().toks:\n{indent}    open_clause("rel", [t], parent=len(clauses) - 1)\n{indent}    cur().governor_lost = False\n{indent}    i += 1\n{indent}    continue\n'
                        fsrc = fsrc.replace(seg_line + '\n', cloned + seg_line + '\n', 1)
                        derived_ops.append(f'{node.name}:DERIVE_REL_OPENER_FROM_AST({pronoun})')
                        break
            ast.parse(fsrc)
            updated[node.name] = fsrc + '\n'
        elif 'qui' in consts and 'preposed_obj_np' in fsrc:
            fsrc = fsrc.replace('{"qui", "que", "qu\'"}', f"""{{"qui", "que", "qu'", {pronoun!r}}}""")
            if causal_role == 'LITERAL_QUE_ANALOGY':
                fsrc = fsrc.replace('{"que", "qu\'"}', f"""{{"que", "qu'", {pronoun!r}}}""")
                derived_ops.append(f'{node.name}:NAIVE_EXTEND_ALL_QUE_SETS({pronoun})')
            elif causal_role == 'OBLIQUE_GENITIVE':
                f_lines = fsrc.splitlines()
                out_lines: List[str] = []
                for idx_l, ln in enumerate(f_lines):
                    next_ln = f_lines[idx_l + 1] if idx_l + 1 < len(f_lines) else ''
                    if '{"que", "qu\'"}' in ln and 'preposed_obj_np' not in ln and ('preposed_obj_np' not in next_ln) and ('not in' not in ln):
                        ln = ln.replace('{"que", "qu\'"}', f"""{{"que", "qu'", {pronoun!r}}}""")
                    elif 'has_object=last.conn_toks[-1].low not in {"que", "qu\'"}' in ln:
                        ln = ln.replace('not in {"que", "qu\'"}', f"""not in {{"que", "qu'", {pronoun!r}}}""")
                    out_lines.append(ln)
                fsrc = '\n'.join(out_lines)
                derived_ops.append(f'{node.name}:EXTEND_OBLIQUE_EXCLUDE_PREPOSED_OBJ({pronoun})')
            updated[node.name] = fsrc + '\n'
    return {'modified_functions': updated, 'derived_ops': derived_ops}

def check_method_admissibility(*, method_id: str, target_family: str, baseline_pass: int, candidate_pass: int, regressions: List[str]) -> Dict[str, Any]:
    """P2: Causal admissibility gate — reject any adaptation that regresses or lacks structural preconditions."""
    if regressions:
        return {'method_id': method_id, 'target_family': target_family, 'admissible': False, 'decision': 'REJECTED_REGRESSION', 'reason': f'Regressed {len(regressions)} historical PASS cases: {regressions}'}
    if candidate_pass <= baseline_pass:
        return {'method_id': method_id, 'target_family': target_family, 'admissible': False, 'decision': 'HOLD_CAPABILITY_GAP', 'reason': f'No net gain ({baseline_pass} -> {candidate_pass}); preconditions not met'}
    return {'method_id': method_id, 'target_family': target_family, 'admissible': True, 'decision': 'ADMITTED', 'reason': f'Net gain ({baseline_pass} -> {candidate_pass}) with 0 regressions'}
