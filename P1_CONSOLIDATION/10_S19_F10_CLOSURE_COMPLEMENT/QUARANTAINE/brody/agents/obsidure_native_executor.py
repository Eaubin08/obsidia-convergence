"""brody/agents/obsidure_native_executor.py — Obsidure Native Executor V1.

Source: periphery/agents/obsidure_native_executor.py
Executes bounded NativePlan primitives against source text.

Properties:
- no repository write
- no external model
- no autonomous decision
- every generated Python source is reparsed before acceptance

Governance: advisory_only=True, KX108_ONLY.
"""
from __future__ import annotations

import ast
from dataclasses import asdict, dataclass, field
from typing import Any

from brody.agents.obsidure_plan import NativePlanStep

EXECUTOR_ID = "OBSIDURE_NATIVE_EXECUTOR_V1"


class NativeExecutionError(RuntimeError):
    pass


@dataclass
class NativeExecutionResult:
    status: str
    step_id: str
    primitive: str
    target_path: str
    generated_source: str = ""
    errors: list = field(default_factory=list)
    decision_authority: str = "KX108_ONLY"
    emits_act: bool = False
    kernel_mutation: bool = False
    memory_write: bool = False
    canonical_write: bool = False
    world_action: bool = False
    external_engine_called: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _parse_python(source: str, label: str) -> ast.Module:
    try:
        return ast.parse(source, filename=label)
    except SyntaxError as exc:
        raise NativeExecutionError(
            f"GENERATED_SOURCE_SYNTAX_ERROR:{exc.lineno}:{exc.msg}"
        ) from exc


def _validate_fragment(source: str, allowed: tuple, label: str) -> ast.AST:
    try:
        tree = ast.parse(source, filename=label)
    except SyntaxError as exc:
        raise NativeExecutionError(f"FRAGMENT_SYNTAX_ERROR:{exc.lineno}:{exc.msg}") from exc
    if len(tree.body) != 1:
        raise NativeExecutionError("FRAGMENT_MUST_CONTAIN_ONE_TOP_LEVEL_NODE")
    node = tree.body[0]
    if not isinstance(node, allowed):
        raise NativeExecutionError(f"FRAGMENT_NODE_TYPE_UNSUPPORTED:{type(node).__name__}")
    return node


def _finalize(source: str, target: str) -> str:
    _parse_python(source, target)
    return source


def _insert_after_imports(current_source: str, statement: str, target: str) -> str:
    tree = _parse_python(current_source, target)
    lines = current_source.splitlines(keepends=True)
    anchor = 0
    for node in tree.body:
        if (
            isinstance(node, ast.Expr)
            and isinstance(node.value, ast.Constant)
            and isinstance(node.value.value, str)
            and anchor == 0
        ):
            anchor = int(getattr(node, "end_lineno", node.lineno) or node.lineno)
            continue
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            anchor = max(anchor, int(getattr(node, "end_lineno", node.lineno) or node.lineno))
    normalized = statement.rstrip() + "\n"
    if normalized.strip() in {line.strip() for line in lines}:
        raise NativeExecutionError("IMPORT_ALREADY_PRESENT")
    generated = "".join(lines[:anchor] + [normalized] + lines[anchor:])
    return _finalize(generated, target)


def _append_top_level_fragment(
    current_source: str, fragment: str, target: str, allowed: tuple
) -> str:
    _parse_python(current_source, target)
    _validate_fragment(fragment, allowed, target)
    prefix = current_source.rstrip()
    generated = prefix + ("\n\n" if prefix else "") + fragment.strip() + "\n"
    return _finalize(generated, target)


def _replace_named_definition(
    current_source: str, name: str, fragment: str, target: str, allowed: tuple
) -> str:
    tree = _parse_python(current_source, target)
    replacement = _validate_fragment(fragment, allowed, target)
    replacement_name = getattr(replacement, "name", "")
    if replacement_name != name:
        raise NativeExecutionError(f"REPLACEMENT_NAME_MISMATCH:{replacement_name}:{name}")
    matches = [n for n in tree.body if isinstance(n, allowed) and getattr(n, "name", "") == name]
    if len(matches) != 1:
        raise NativeExecutionError(f"TARGET_DEFINITION_COUNT:{name}:{len(matches)}")
    node = matches[0]
    start = int(node.lineno) - 1
    end = int(getattr(node, "end_lineno", node.lineno))
    lines = current_source.splitlines(keepends=True)
    generated = "".join(lines[:start] + [fragment.strip() + "\n"] + lines[end:])
    return _finalize(generated, target)


def execute_native_step(
    step: NativePlanStep,
    current_source: str,
) -> NativeExecutionResult:
    """Execute one NativePlanStep against current_source. Returns NativeExecutionResult."""
    primitive = step.primitive
    params = dict(step.parameters or {})
    target = step.target_path

    try:
        if primitive == "CREATE_FILE":
            if current_source.strip():
                raise NativeExecutionError("CREATE_FILE_TARGET_ALREADY_EXISTS")
            source = str(params.get("source", "") or "")
            if not source.strip():
                raise NativeExecutionError("CREATE_FILE_SOURCE_REQUIRED")
            generated = _finalize(source.rstrip() + "\n", target)

        elif primitive == "ADD_IMPORT":
            statement = str(params.get("statement", "") or "").strip()
            if not statement.startswith(("import ", "from ")):
                raise NativeExecutionError("ADD_IMPORT_STATEMENT_REQUIRED")
            generated = _insert_after_imports(current_source, statement, target)

        elif primitive in ("ADD_FUNCTION", "ADD_TEST"):
            fragment = str(params.get("source", "") or "")
            generated = _append_top_level_fragment(
                current_source, fragment, target,
                (ast.FunctionDef, ast.AsyncFunctionDef),
            )

        elif primitive == "ADD_CLASS":
            fragment = str(params.get("source", "") or "")
            generated = _append_top_level_fragment(
                current_source, fragment, target, (ast.ClassDef,)
            )

        elif primitive == "MODIFY_FUNCTION":
            name = str(params.get("name", "") or "")
            fragment = str(params.get("source", "") or "")
            if not name:
                raise NativeExecutionError("MODIFY_FUNCTION_NAME_REQUIRED")
            generated = _replace_named_definition(
                current_source, name, fragment, target,
                (ast.FunctionDef, ast.AsyncFunctionDef),
            )

        elif primitive == "MODIFY_CLASS":
            name = str(params.get("name", "") or "")
            fragment = str(params.get("source", "") or "")
            if not name:
                raise NativeExecutionError("MODIFY_CLASS_NAME_REQUIRED")
            generated = _replace_named_definition(
                current_source, name, fragment, target, (ast.ClassDef,)
            )

        elif primitive == "VERIFY_TESTS":
            # Advisory only — no source mutation
            generated = current_source

        else:
            raise NativeExecutionError(f"NATIVE_EXECUTOR_UNSUPPORTED:{primitive}")

        return NativeExecutionResult(
            status="PASS",
            step_id=step.step_id,
            primitive=primitive,
            target_path=target,
            generated_source=generated,
        )

    except NativeExecutionError as exc:
        return NativeExecutionResult(
            status="BLOCKED",
            step_id=step.step_id,
            primitive=primitive,
            target_path=target,
            errors=[str(exc)],
        )


def executor_self_check() -> dict[str, Any]:
    return {
        "executor_id": EXECUTOR_ID,
        "supported": [
            "CREATE_FILE", "ADD_IMPORT", "ADD_FUNCTION", "ADD_TEST",
            "ADD_CLASS", "MODIFY_FUNCTION", "MODIFY_CLASS", "VERIFY_TESTS",
        ],
        "decision_authority": "KX108_ONLY",
        "emits_act": False,
        "kernel_mutation": False,
        "memory_write": False,
        "canonical_write": False,
        "world_action": False,
        "external_engine_called": False,
    }
