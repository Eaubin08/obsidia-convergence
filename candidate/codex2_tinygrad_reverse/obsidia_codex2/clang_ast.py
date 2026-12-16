"""Read-only Clang JSON AST adapter with WSL-aware executable discovery."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from typing import Any

from obsidia_codex2.uop_graph import IR_ALPHABET

SCHEMA = "OBSIDIA_CLANG_JSON_AST_CANDIDATE_V1"
MAX_SOURCE_CHARS = 1_000_000


class ClangAnalysisError(ValueError):
    pass


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="surrogatepass")).hexdigest()


def _command() -> list[str] | None:
    if os.name == "nt" and shutil.which("wsl.exe"):
        return ["wsl.exe", "-d", "Ubuntu", "--", "clang", "-x", "c", "-std=c11",
                "-fsyntax-only", "-Xclang", "-ast-dump=json", "-"]
    clang = shutil.which("clang")
    return ([clang, "-x", "c", "-std=c11", "-fsyntax-only", "-Xclang", "-ast-dump=json", "-"]
            if clang else None)


def _primitive(kind: str, parent_kind: str | None, opcode: str | None,
               child_index: int | None = None, parent_node: dict[str, Any] | None = None) -> str | None:
    if kind in {"IntegerLiteral", "FloatingLiteral", "CharacterLiteral", "StringLiteral", "CXXBoolLiteralExpr"}:
        return "VALUE"
    if kind == "CallExpr": return "CALL"
    if kind == "ReturnStmt": return "RETURN"
    if kind in {"IfStmt", "SwitchStmt", "ConditionalOperator", "BinaryConditionalOperator"}: return "COND"
    if kind in {"ForStmt", "WhileStmt", "DoStmt", "CXXForRangeStmt"}: return "LOOP"
    if kind == "BinaryOperator" and opcode in {"=", "+=", "-=", "*=", "/=", "%=", "<<=", ">>=", "&=", "|=", "^="}:
        return "WRITE"
    if kind == "UnaryOperator" and opcode in {"++", "--"}: return "WRITE"
    if kind == "DeclRefExpr":
        # A declaration reference is only a candidate read when Clang has
        # inserted the native lvalue-to-rvalue conversion. A reference on the
        # LHS of an assignment is a candidate write; declarations themselves
        # do not imply runtime memory effects.
        if parent_kind == "ImplicitCastExpr" and parent_node and parent_node.get("castKind") == "LValueToRValue":
            return "READ"
        if parent_kind == "BinaryOperator" and child_index == 0 and parent_node:
            if parent_node.get("opcode") in {"=", "+=", "-=", "*=", "/=", "%=", "<<=", ">>=", "&=", "|=", "^="}:
                return "WRITE"
        if parent_kind == "UnaryOperator" and parent_node and parent_node.get("opcode") in {"++", "--"}:
            return "WRITE"
    return None


def analyze_c_source(source: str, *, source_ref: str, include_identifiers: bool = False,
                     include_literals: bool = False, timeout_seconds: int = 30) -> dict[str, Any]:
    if type(source) is not str or len(source) > MAX_SOURCE_CHARS:
        raise ClangAnalysisError("CLANG_SOURCE_INVALID_OR_TOO_LARGE")
    if type(source_ref) is not str or not source_ref.strip():
        raise ClangAnalysisError("CLANG_SOURCE_REF_REQUIRED")
    command = _command()
    if command is None:
        raise ClangAnalysisError("CLANG_FRONTEND_UNAVAILABLE")
    try:
        completed = subprocess.run(command, input=source, text=True, capture_output=True,
                                   check=False, timeout=timeout_seconds)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ClangAnalysisError(f"CLANG_FRONTEND_UNAVAILABLE:{type(exc).__name__}") from exc
    try:
        root = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise ClangAnalysisError("CLANG_AST_JSON_INVALID") from exc

    raw_nodes: list[tuple[dict[str, Any], str | None, int | None, str | None]] = []
    def walk(node: dict[str, Any], parent_id: str | None = None, child_index: int | None = None,
             parent_kind: str | None = None) -> None:
        if type(node) is not dict:
            return
        node_id = f"clang:{len(raw_nodes)}"
        raw_nodes.append((node, parent_id, child_index, parent_kind))
        for index, child in enumerate(node.get("inner", [])):
            if type(child) is dict:
                walk(child, node_id, index, node.get("kind"))
    walk(root)
    decl_id_to_node: dict[str, str] = {}
    for index, (node, _, _, _) in enumerate(raw_nodes):
        if type(node.get("id")) is str and node.get("kind", "").endswith("Decl"):
            decl_id_to_node[node["id"]] = f"clang:{index}"

    nodes, relations = [], []
    for index, (node, parent_id, child_index, parent_kind) in enumerate(raw_nodes):
        parent_node = (raw_nodes[int(parent_id.split(":", 1)[1])][0]
                       if parent_id is not None else None)
        kind = str(node.get("kind", "Unknown"))
        name = node.get("name")
        type_obj = node.get("type") if type(node.get("type")) is dict else {}
        qualified_type = type_obj.get("qualType")
        opcode = node.get("opcode") if type(node.get("opcode")) is str else None
        literal = node.get("value") if kind.endswith("Literal") or kind in {"StringLiteral", "CharacterLiteral"} else None
        node_id = f"clang:{index}"
        nodes.append({
            "node_id": node_id, "sequence": index, "native_kind": kind,
            "native_id": node.get("id"), "candidate_ir_primitive": _primitive(kind, parent_kind, opcode, child_index, parent_node),
            "mapping_status": "CANDIDATE_NATIVE_AST_ROLE" if _primitive(kind, parent_kind, opcode, child_index, parent_node)
                              else "UNMAPPED_NATIVE_AST_NODE",
            "name_sha256": _digest(name) if type(name) is str else None,
            "name": name if include_identifiers and type(name) is str else None,
            "type_sha256": _digest(qualified_type) if type(qualified_type) is str else None,
            "type": qualified_type if include_identifiers and type(qualified_type) is str else None,
            "opcode": opcode,
            "literal_sha256": _digest(str(literal)) if literal is not None else None,
            "literal": literal if include_literals and type(literal) in (str, bool, int, float) else None,
            "source_range": node.get("range"),
            "referenced_declaration_native_id": (node.get("referencedDecl", {}).get("id")
                if type(node.get("referencedDecl")) is dict else None),
        })
        if parent_id is not None:
            relations.append({"from_node": parent_id, "to_node": node_id,
                              "relation": "CLANG_AST_CHILD", "child_index": child_index,
                              "causal": False})
        referenced = node.get("referencedDecl")
        if type(referenced) is dict and referenced.get("id") in decl_id_to_node:
            relations.append({"from_node": decl_id_to_node[referenced["id"]], "to_node": node_id,
                              "relation": "CLANG_DECLARATION_REFERENCE", "causal": False,
                              "native_reference_kind": referenced.get("kind")})

    errors = [line for line in completed.stderr.splitlines() if " error: " in line]
    warnings = [line for line in completed.stderr.splitlines() if " warning: " in line]
    syntax_status = "SYNTAX_ONLY_PASS" if completed.returncode == 0 and not errors else "SYNTAX_ONLY_ERRORS"
    return {
        "schema": SCHEMA, "status": syntax_status,
        "source_ref": source_ref, "source_sha256": _digest(source),
        "frontend": "Clang JSON AST", "clang_version": _version(command),
        "stages": ["CLANG_AST_JSON", "DECLARATION_REFERENCE_LINKS"],
        "nodes": nodes, "relations": relations, "ir_alphabet": list(IR_ALPHABET),
        "diagnostics": {"errors": len(errors), "warnings": len(warnings),
                        "error_lines_sha256": [_digest(line) for line in errors],
                        "warning_lines_sha256": [_digest(line) for line in warnings]},
        "syntax_only": True, "object_emitted": False, "source_executed": False,
        "information_loss": ["Clang dump IDs are process-local.",
                              "Identifier/type names and literal lexemes are redacted according to request flags.",
                              "AST-kind primitive mappings are candidates and do not establish runtime effects."],
        "authority": {"decision_authority": "KX108_ONLY", "allowed_to_decide": False,
                      "allowed_to_act": False, "execution_authorized": False},
    }


def _version(command: list[str]) -> str | None:
    try:
        if command[0].lower().endswith("wsl.exe"):
            call = command[:command.index("-x")] + ["--version"]
        else:
            call = [command[0], "--version"]
        result = subprocess.run(call, capture_output=True, text=True, check=False, timeout=10)
        return result.stdout.splitlines()[0] if result.stdout else None
    except (OSError, subprocess.TimeoutExpired):
        return None


__all__ = ["ClangAnalysisError", "analyze_c_source"]
