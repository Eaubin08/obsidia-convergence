from __future__ import annotations
from typing import Any, Dict, List
import ast

def _find_nested_function(tree: ast.AST, enclosing_name: str, nested_name: str) -> ast.FunctionDef | None:
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == enclosing_name:
            for inner in ast.walk(node):
                if isinstance(inner, ast.FunctionDef) and inner.name == nested_name:
                    return inner
    return None

def _function_accepts_kwarg(tree: ast.AST, enclosing_name: str, func_name: str, kwarg: str) -> bool:
    fn = _find_nested_function(tree, enclosing_name, func_name)
    if fn is None:
        return False
    all_args = [a.arg for a in fn.args.args] + [a.arg for a in fn.args.kwonlyargs]
    return kwarg in all_args
