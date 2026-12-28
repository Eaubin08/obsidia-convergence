"""Python entry point for the pinned TypeScript Compiler API helper."""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
from typing import Any

_HELPER = pathlib.Path(__file__).with_name("typescript_language.js")
_DEFAULT_TSC_HOME = pathlib.Path(os.environ.get("OBSIDIA_TYPESCRIPT_HOME", ""))


class TypeScriptAnalysisError(ValueError):
    pass


def analyze_typescript_source(source: str, *, node_executable: str = "node",
                              typescript_home: str | os.PathLike[str] | None = None,
                              source_ref: str = "typescript:unspecified",
                              include_identifiers: bool = False,
                              include_type_text: bool = False,
                              include_literals: bool = False) -> dict[str, Any]:
    if type(source) is not str or len(source.encode("utf-8")) > 2_000_000:
        raise TypeScriptAnalysisError("TYPESCRIPT_SOURCE_INVALID_OR_TOO_LARGE")
    home = pathlib.Path(typescript_home) if typescript_home is not None else _DEFAULT_TSC_HOME
    request = {"source": source, "source_ref": source_ref,
               "include_identifiers": include_identifiers,
               "include_type_text": include_type_text,
               "include_literals": include_literals}
    return _run_helper(request, node_executable=node_executable, typescript_home=home)


def _run_helper(request: dict[str, Any], *, node_executable: str,
                typescript_home: pathlib.Path) -> dict[str, Any]:
    module_dir = typescript_home / "node_modules"
    env = os.environ.copy()
    env["NODE_PATH"] = str(module_dir) + (os.pathsep + env["NODE_PATH"] if env.get("NODE_PATH") else "")
    try:
        proc = subprocess.run([node_executable, str(_HELPER)], input=json.dumps(request),
                              text=True, capture_output=True, timeout=30, env=env,
                              cwd=str(_HELPER.parent))
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise TypeScriptAnalysisError(f"TYPESCRIPT_HELPER_UNAVAILABLE:{type(exc).__name__}") from exc
    try:
        result = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise TypeScriptAnalysisError("TYPESCRIPT_HELPER_OUTPUT_INVALID") from exc
    if proc.returncode != 0 or "error" in result:
        raise TypeScriptAnalysisError(str(result.get("error", "TYPESCRIPT_HELPER_FAILED")))
    return result


def reconstruct_typescript_records(graph: dict[str, Any], root_node_id: str, *,
                                   node_executable: str = "node",
                                   typescript_home: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    """Use native factory/printer on a deliberately bounded exported AST subset."""
    home = pathlib.Path(typescript_home) if typescript_home is not None else _DEFAULT_TSC_HOME
    if type(graph) is not dict or type(graph.get("nodes")) is not list or type(graph.get("relations")) is not list:
        raise TypeScriptAnalysisError("TYPESCRIPT_GRAPH_INVALID")
    return _run_helper({"action": "reconstructRecords", "nodes": graph["nodes"],
                        "relations": graph["relations"], "root_node_id": root_node_id},
                       node_executable=node_executable, typescript_home=home)


__all__ = ["TypeScriptAnalysisError", "analyze_typescript_source",
           "reconstruct_typescript_records"]
