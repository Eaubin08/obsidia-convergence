"""Layer 3: Read-only Brody Corpus & AST Explorer (Priorité 5).

Reuses apps/obsidia_api/brody_code_state.py read-only when available.
Never relaunches PC2 campaign; never confuses syntactic equivalence with functional equivalence.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from ..config.console_config import ASSEMBLY_ROOT, is_path_allowed, load_config


def _ensure_apps_path() -> None:
    apps_dir = str(ASSEMBLY_ROOT / "apps")
    if apps_dir not in sys.path:
        sys.path.insert(0, apps_dir)


def inspect_python_ast_readonly(file_path: str) -> dict[str, Any]:
    """Inspect a Python file's AST symbols, functions, classes, and imports read-only."""
    cfg = load_config()
    p = Path(file_path).expanduser().resolve()
    if not p.exists() or not p.is_file():
        return {"ok": False, "qualification": "UNKNOWN", "error": f"FILE_NOT_FOUND: {file_path}"}
    if not is_path_allowed(p, cfg):
        return {"ok": False, "qualification": "HOLD", "error": f"PATH_NOT_IN_ALLOWED_DIRS: {p}"}
    if p.suffix.lower() != ".py":
        return {"ok": False, "qualification": "UNKNOWN", "error": "PYTHON_FILE_REQUIRED"}

    _ensure_apps_path()
    try:
        from obsidia_api.brody_code_state import inspect_python_source  # type: ignore
        src = p.read_text(encoding="utf-8-sig", errors="replace")
        state = inspect_python_source(str(p), src)
        return {
            "ok": True,
            "qualification": "READONLY_CONNECTED",
            "source_organ": "apps/obsidia_api/brody_code_state.py",
            "path": str(p),
            "parse_ok": getattr(state, "parse_ok", True),
            "imports": getattr(state, "imports", []),
            "functions": {k: {"args": v.args, "returns": v.returns, "fingerprint": v.structural_fingerprint} for k, v in getattr(state, "functions", {}).items()},
            "classes": {k: {"fields": v.fields, "methods": v.methods} for k, v in getattr(state, "classes", {}).items()},
            "syntactic_not_functional_notice": "Empreinte structurelle et AST ne prouvent pas l'équivalence fonctionnelle (R05).",
        }
    except Exception:
        # Fallback to stdlib ast read-only if brody_code_state signature differs
        import ast
        src = p.read_text(encoding="utf-8-sig", errors="replace")
        tree = ast.parse(src, filename=str(p))
        imports: list[str] = []
        functions: dict[str, Any] = {}
        classes: dict[str, Any] = {}
        for node in tree.body:
            if isinstance(node, ast.Import):
                imports.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                imports.append(node.module or "")
            elif isinstance(node, ast.FunctionDef):
                functions[node.name] = {"args": [a.arg for a in node.args.args], "lineno": node.lineno}
            elif isinstance(node, ast.ClassDef):
                methods = [n.name for n in node.body if isinstance(n, ast.FunctionDef)]
                classes[node.name] = {"methods": methods, "lineno": node.lineno}
        return {
            "ok": True,
            "qualification": "READONLY_CONNECTED",
            "source_organ": "stdlib:ast",
            "path": str(p),
            "parse_ok": True,
            "imports": imports,
            "functions": functions,
            "classes": classes,
            "syntactic_not_functional_notice": "Empreinte structurelle et AST ne prouvent pas l'équivalence fonctionnelle (R05).",
        }


def compare_python_versions_readonly(path_a: str, path_b: str) -> dict[str, Any]:
    """Compare two Python files by functions/classes/imports without assuming functional equivalence."""
    res_a = inspect_python_ast_readonly(path_a)
    res_b = inspect_python_ast_readonly(path_b)
    if not res_a.get("ok") or not res_b.get("ok"):
        return {"ok": False, "error": res_a.get("error") or res_b.get("error")}

    funcs_a = set(res_a["functions"].keys())
    funcs_b = set(res_b["functions"].keys())
    return {
        "ok": True,
        "qualification": "READONLY_CONNECTED",
        "path_a": res_a["path"],
        "path_b": res_b["path"],
        "common_functions": sorted(funcs_a & funcs_b),
        "only_in_a": sorted(funcs_a - funcs_b),
        "only_in_b": sorted(funcs_b - funcs_a),
        "common_imports": sorted(set(res_a["imports"]) & set(res_b["imports"])),
        "merge_authorized": False,
        "decision_authority": "KX108_ONLY",
        "notice": "Comparaison syntaxique uniquement — ne constitue pas une équivalence fonctionnelle (R03/R05).",
    }
