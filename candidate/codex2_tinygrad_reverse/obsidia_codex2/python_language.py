"""Read-only Python source stages using CPython's parser and symtable.

This adapter parses and compiles source to a code object for disassembly only;
it never evaluates the code object. Names and literals are hashed by default.
"""
from __future__ import annotations

import ast
import base64
import dis
import hashlib
import json
import symtable
import types
from typing import Any

from obsidia_codex2.uop_graph import IR_ALPHABET

SCHEMA = "OBSIDIA_PYTHON_PROGRAM_STAGES_CANDIDATE_V1"
MAX_SOURCE_CHARS = 1_000_000
MAX_NODES = 100_000
_IDENTIFIER_FIELDS = {"id", "name", "arg", "attr", "asname", "module"}


class PythonAnalysisError(ValueError):
    pass


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="surrogatepass")).hexdigest()


def _candidate_primitive(node: ast.AST) -> str | None:
    if isinstance(node, ast.Constant): return "VALUE"
    if isinstance(node, ast.Name):
        if isinstance(node.ctx, ast.Load): return "READ"
        if isinstance(node.ctx, (ast.Store, ast.Del)): return "WRITE"
    if isinstance(node, (ast.If, ast.IfExp, ast.Match, ast.Assert)): return "COND"
    if isinstance(node, (ast.For, ast.AsyncFor, ast.While, ast.comprehension)): return "LOOP"
    if isinstance(node, ast.Call): return "CALL"
    if isinstance(node, (ast.Return, ast.Yield, ast.YieldFrom)): return "RETURN"
    if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.NamedExpr)): return "WRITE"
    return None


def _symbol_table(table: Any, path: str = "scope:0") -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    scopes: list[dict[str, Any]] = []
    symbols: list[dict[str, str]] = []
    scope_id = f"scope:{len(path)}:{_digest(path)[:16]}"
    scopes.append({"scope_id": scope_id, "scope_type": table.get_type(),
                   "name_sha256": _digest(table.get_name()), "line": table.get_lineno(),
                   "symbol_count": len(table.get_symbols())})
    flags = ("referenced", "parameter", "global", "declared_global", "local", "free",
             "imported", "assigned", "namespace")
    for symbol in sorted(table.get_symbols(), key=lambda item: item.get_name()):
        item = {"symbol_id": f"{scope_id}:symbol:{_digest(symbol.get_name())[:16]}",
                "scope_id": scope_id, "name_sha256": _digest(symbol.get_name())}
        for flag in flags:
            method = getattr(symbol, f"is_{flag}", None)
            item[flag] = bool(method()) if callable(method) else False
        symbols.append(item)
    for index, child in enumerate(table.get_children()):
        child_scopes, child_symbols = _symbol_table(child, f"{path}/{index}:{child.get_name()}:{child.get_lineno()}")
        scopes.extend(child_scopes)
        symbols.extend(child_symbols)
    return scopes, symbols


def _encoded_scalar(value: Any, *, identifiers: bool, literals: bool,
                    owner: ast.AST, field_name: str) -> tuple[Any, bool]:
    if isinstance(owner, ast.Constant) and field_name == "value":
        if literals:
            if value is None or type(value) in (str, bool, int):
                return {"$literal": {"type": type(value).__name__, "value": value}}, True
            if type(value) is float:
                return {"$literal": {"type": "float", "value": value.hex()}}, True
            if type(value) is bytes:
                return {"$literal": {"type": "bytes", "value_b64": base64.b64encode(value).decode("ascii")}}, True
            if type(value) is complex:
                return {"$literal": {"type": "complex", "real": value.real.hex(), "imag": value.imag.hex()}}, True
            if value is Ellipsis:
                return {"$literal": {"type": "ellipsis"}}, True
        return {"$redacted_literal_sha256": _digest(repr(value))}, False
    if isinstance(value, str):
        if field_name in _IDENTIFIER_FIELDS and not identifiers:
            return {"$redacted_identifier_sha256": _digest(value)}, False
        if not identifiers:
            return {"$redacted_text_sha256": _digest(value)}, False
        return {"$scalar": value}, True
    if value is None or type(value) in (bool, int, float):
        if type(value) is float:
            return {"$scalar_float": value.hex()}, True
        return {"$scalar": value}, True
    return {"$unsupported_type": type(value).__name__}, False


def _encode_ast_field(value: Any, *, owner: ast.AST, field_name: str,
                      path: tuple[Any, ...], node_ids: dict[tuple[Any, ...], str],
                      identifiers: bool, literals: bool) -> tuple[Any, bool]:
    if isinstance(value, ast.AST):
        node_path = (path if len(path) >= 2 and path[-2] == field_name
                     and type(path[-1]) is int else path + (field_name, None))
        return {"$node_ref": node_ids[node_path]}, True
    if type(value) is list:
        result, complete = [], True
        for item_index, item in enumerate(value):
            encoded, item_complete = _encode_ast_field(
                item, owner=owner, field_name=field_name,
                path=path + (field_name, item_index), node_ids=node_ids,
                identifiers=identifiers, literals=literals)
            result.append(encoded)
            complete = complete and item_complete
        return {"$list": result}, complete
    return _encoded_scalar(value, identifiers=identifiers, literals=literals,
                           owner=owner, field_name=field_name)


def _decode_ast_field(value: Any, built: dict[str, ast.AST], node_id: str,
                      field_name: str) -> Any:
    if type(value) is not dict:
        raise PythonAnalysisError("PYTHON_AST_RECORD_FIELD_INVALID")
    if "$node_ref" in value:
        ref = value["$node_ref"]
        if ref not in built:
            raise PythonAnalysisError(f"PYTHON_AST_RECONSTRUCTION_REFERENCE_INVALID:{node_id}:{field_name}")
        return built[ref]
    if "$list" in value:
        if type(value["$list"]) is not list:
            raise PythonAnalysisError("PYTHON_AST_RECORD_LIST_INVALID")
        return [_decode_ast_field(item, built, node_id, field_name) for item in value["$list"]]
    if "$scalar" in value:
        return value["$scalar"]
    if "$scalar_float" in value:
        return float.fromhex(value["$scalar_float"])
    if "$literal" in value:
        item = value["$literal"]
        kind = item.get("type")
        if kind in {"NoneType", "str", "bool", "int"}:
            return item.get("value")
        if kind == "float": return float.fromhex(item["value"])
        if kind == "bytes": return base64.b64decode(item["value_b64"], validate=True)
        if kind == "complex": return complex(float.fromhex(item["real"]), float.fromhex(item["imag"]))
        if kind == "ellipsis": return Ellipsis
        raise PythonAnalysisError(f"PYTHON_AST_LITERAL_TYPE_UNSUPPORTED:{kind}")
    if any(key.startswith("$redacted") for key in value):
        raise PythonAnalysisError(f"PYTHON_RECONSTRUCTION_INFORMATION_MISSING:{node_id}:{field_name}")
    raise PythonAnalysisError("PYTHON_AST_RECORD_VALUE_INVALID")


def _code_instructions(code: types.CodeType, path: str = "code:0") -> list[dict[str, Any]]:
    result = []
    for index, instruction in enumerate(dis.get_instructions(code)):
        arg_text = "" if instruction.argval is None else str(instruction.argval)
        result.append({
            "instruction_id": f"{path}:{index}", "code_name_sha256": _digest(code.co_name),
            "offset": instruction.offset, "opcode": instruction.opname,
            "argument_present": instruction.arg is not None,
            "argument_sha256": _digest(arg_text) if instruction.arg is not None else None,
            "starts_line": instruction.starts_line,
            "jump_target": instruction.is_jump_target,
        })
    for nested_index, constant in enumerate(code.co_consts):
        if isinstance(constant, types.CodeType):
            result.extend(_code_instructions(constant, f"{path}/{nested_index}"))
    return result


def analyze_python_source(source: str, *, source_ref: str,
                          include_identifiers: bool = False,
                          include_literals: bool = False) -> dict[str, Any]:
    if type(source) is not str or len(source) > MAX_SOURCE_CHARS:
        raise PythonAnalysisError("PYTHON_SOURCE_INVALID_OR_TOO_LARGE")
    if type(source_ref) is not str or not source_ref.strip():
        raise PythonAnalysisError("PYTHON_SOURCE_REF_REQUIRED")
    try:
        tree = ast.parse(source, filename=source_ref, mode="exec", type_comments=True)
    except (SyntaxError, ValueError, TypeError) as exc:
        raise PythonAnalysisError(f"PYTHON_PARSE_REJECTED:{type(exc).__name__}") from exc

    nodes: list[dict[str, Any]] = []
    relations: list[dict[str, Any]] = []
    node_ids: dict[tuple[Any, ...], str] = {}
    def assign_ids(node: ast.AST, path: tuple[Any, ...] = ()) -> None:
        node_ids[path] = f"pyast:{len(node_ids)}"
        for field_name, value in ast.iter_fields(node):
            if isinstance(value, ast.AST): assign_ids(value, path + (field_name, None))
            elif type(value) is list:
                for child_index, child in enumerate(value):
                    if isinstance(child, ast.AST): assign_ids(child, path + (field_name, child_index))
    assign_ids(tree)
    def visit(node: ast.AST, path: tuple[Any, ...] = (), parent_id: str | None = None,
              field: str | None = None, index: int | None = None) -> None:
        if len(nodes) >= MAX_NODES:
            raise PythonAnalysisError("PYTHON_AST_NODE_LIMIT")
        node_id = node_ids[path]
        fields = {name: value for name, value in ast.iter_fields(node)}
        name = getattr(node, "id", None) or getattr(node, "name", None)
        identifier = name if type(name) is str else None
        literal = getattr(node, "value", None) if isinstance(node, ast.Constant) else None
        record = {
            "node_id": node_id, "sequence": len(nodes), "syntax_kind": type(node).__name__,
            "candidate_ir_primitive": _candidate_primitive(node),
            "mapping_status": "CANDIDATE_AST_ROLE_ONLY" if _candidate_primitive(node) else "UNMAPPED_SYNTAX_NODE",
            "identifier": identifier if include_identifiers else None,
            "identifier_sha256": _digest(identifier) if identifier is not None else None,
            "literal": literal if include_literals and (literal is None or type(literal) in (str, bool, int, float)) else None,
            "literal_sha256": _digest(repr(literal)) if isinstance(node, ast.Constant) and not include_literals else None,
            "lineno": getattr(node, "lineno", None), "col_offset": getattr(node, "col_offset", None),
            "end_lineno": getattr(node, "end_lineno", None), "end_col_offset": getattr(node, "end_col_offset", None),
            "child_count": sum(len(v) if type(v) is list else int(isinstance(v, ast.AST)) for v in fields.values()),
            "constructor_fields": {}, "construction_complete": True,
        }
        constructor_fields = {}
        for field_name, value in fields.items():
            encoded, complete = _encode_ast_field(
                value, owner=node, field_name=field_name, path=path, node_ids=node_ids,
                identifiers=include_identifiers, literals=include_literals)
            constructor_fields[field_name] = encoded
            record["construction_complete"] = record["construction_complete"] and complete
        record["constructor_fields"] = constructor_fields
        nodes.append(record)
        if parent_id is not None:
            relations.append({"from_node": parent_id, "to_node": node_id,
                              "relation": "PYTHON_AST_CHILD", "field": field,
                              "field_index": index, "causal": False})
        for field_name, value in fields.items():
            if isinstance(value, ast.AST):
                visit(value, path + (field_name, None), node_id, field_name, None)
            elif type(value) is list:
                for child_index, child in enumerate(value):
                    if isinstance(child, ast.AST):
                        visit(child, path + (field_name, child_index), node_id, field_name, child_index)
    visit(tree)
    try:
        table = symtable.symtable(source, source_ref, "exec")
        scopes, symbols = _symbol_table(table)
    except (SyntaxError, ValueError) as exc:
        raise PythonAnalysisError(f"PYTHON_SYMTABLE_REJECTED:{type(exc).__name__}") from exc
    node_kind_by_id = {node["node_id"]: node["syntax_kind"] for node in nodes}
    symbols_by_hash: dict[str, list[dict[str, str]]] = {}
    for symbol in symbols:
        symbols_by_hash.setdefault(symbol["name_sha256"], []).append(symbol)
    scope_symbol_relations = []
    for node in nodes:
        if node["syntax_kind"] != "Name":
            continue
        context_ref = node["constructor_fields"].get("ctx", {}).get("$node_ref")
        context_kind = node_kind_by_id.get(context_ref)
        matches = symbols_by_hash.get(node["identifier_sha256"], [])
        if len(matches) == 1:
            scope_symbol_relations.append({
                "from_node": node["node_id"], "to_symbol": matches[0]["symbol_id"],
                "relation": "PYTHON_NAME_TO_SYMBOL_TABLE_ENTRY_CANDIDATE",
                "identifier_role": context_kind,
                "resolution_status": "CANDIDATE_UNIQUE_HASH_MATCH_NOT_DEF_USE_PROOF",
                "scope_id": matches[0]["scope_id"],
            })
    try:
        code = compile(tree, source_ref, "exec", dont_inherit=True, optimize=0)
        instructions = _code_instructions(code)
        bytecode_status = "COMPILED_FOR_DISASSEMBLY_ONLY"
    except (SyntaxError, ValueError, TypeError) as exc:
        instructions = []
        bytecode_status = f"UNAVAILABLE:{type(exc).__name__}"

    return {
        "schema": SCHEMA, "status": "CANDIDATE_STRUCTURAL_ANALYSIS",
        "source_ref": source_ref, "source_sha256": _digest(source),
        "python_version": f"{__import__('sys').version_info.major}.{__import__('sys').version_info.minor}.{__import__('sys').version_info.micro}",
        "stages": ["AST", "SYMTABLE", "BYTECODE_DISASSEMBLY"],
        "ir_alphabet": list(IR_ALPHABET), "nodes": nodes, "relations": relations,
        "scopes": scopes, "symbols": symbols, "scope_symbol_relations": scope_symbol_relations,
        "bytecode_status": bytecode_status,
        "instructions": instructions,
        "information_loss": ["Comments, formatting and raw source are not retained.",
                              "Identifier names and literals are redacted unless explicitly included; exact AST reconstruction then refuses.",
                              "Python types are annotations/symbol-table facts only; no type checker or runtime semantics are inferred.",
                              "Scope-symbol links are unique-name-hash candidates, not proven def-use resolution.",
                              "Bytecode compilation did not execute the program."],
        "authority": {"decision_authority": "KX108_ONLY", "allowed_to_decide": False,
                      "allowed_to_act": False, "execution_authorized": False},
    }


def reconstruct_python_syntax_candidate(source: str, *, source_ref: str) -> dict[str, Any]:
    """Normalize source-origin syntax; this does not reconstruct exported records."""
    try:
        original = ast.parse(source, filename=source_ref, mode="exec", type_comments=True)
        rendered = ast.unparse(original)
        rebuilt = ast.parse(rendered, filename=source_ref, mode="exec", type_comments=True)
    except (SyntaxError, ValueError, TypeError) as exc:
        raise PythonAnalysisError(f"PYTHON_AST_PRINT_REJECTED:{type(exc).__name__}") from exc
    exact = ast.dump(original, include_attributes=False) == ast.dump(rebuilt, include_attributes=False)
    return {"status": "STRUCTURAL_SYNTAX_RECONSTRUCTION" if exact else "HOLD",
            "source_ref": source_ref, "rendered_source": rendered,
            "ast_structure_equal": exact, "comments_and_formatting_preserved": False,
            "execution_performed": False, "authority": "KX108_ONLY"}


def reconstruct_python_from_ast_records(analysis: Any) -> dict[str, Any]:
    """Rebuild an AST from exported constructor records, never source text."""
    if type(analysis) is not dict or analysis.get("schema") != SCHEMA:
        raise PythonAnalysisError("PYTHON_AST_RECORD_ENVELOPE_INVALID")
    records = analysis.get("nodes")
    if type(records) is not list or not records:
        raise PythonAnalysisError("PYTHON_AST_RECORDS_MISSING")
    if any(type(record) is not dict or record.get("construction_complete") is not True
           for record in records):
        raise PythonAnalysisError("PYTHON_RECONSTRUCTION_INFORMATION_MISSING")
    ids = [record.get("node_id") for record in records]
    if (len(set(ids)) != len(ids) or not all(type(node_id) is str for node_id in ids)
            or ids != [f"pyast:{index}" for index in range(len(ids))]):
        raise PythonAnalysisError("PYTHON_AST_NODE_IDS_INVALID")

    def field_refs(value: Any, parent_id: str, field_name: str, index: int | None = None):
        if type(value) is not dict:
            return []
        if "$node_ref" in value:
            return [(parent_id, value["$node_ref"], field_name, index)]
        if "$list" in value and type(value["$list"]) is list:
            result = []
            for item_index, item in enumerate(value["$list"]):
                result.extend(field_refs(item, parent_id, field_name, item_index))
            return result
        return []

    expected_edges = set()
    for record in records:
        fields = record.get("constructor_fields")
        if type(fields) is not dict:
            raise PythonAnalysisError("PYTHON_AST_CONSTRUCTOR_FIELDS_MISSING")
        for field_name, value in fields.items():
            expected_edges.update(field_refs(value, record["node_id"], field_name))
    actual_edges = set()
    for edge in analysis.get("relations", []):
        if (type(edge) is not dict or edge.get("relation") != "PYTHON_AST_CHILD"
                or edge.get("causal") is not False):
            raise PythonAnalysisError("PYTHON_AST_RELATION_INVALID")
        actual_edges.add((edge.get("from_node"), edge.get("to_node"),
                           edge.get("field"), edge.get("field_index")))
    if actual_edges != expected_edges:
        raise PythonAnalysisError("PYTHON_AST_RELATION_CONSTRUCTOR_MISMATCH")

    built: dict[str, ast.AST] = {}
    try:
        for record in reversed(records):
            kind = record.get("syntax_kind")
            cls = getattr(ast, kind, None)
            if not isinstance(cls, type) or not issubclass(cls, ast.AST):
                raise PythonAnalysisError(f"PYTHON_AST_NODE_KIND_UNSUPPORTED:{kind}")
            fields = record["constructor_fields"]
            decoded = {field: _decode_ast_field(value, built, record["node_id"], field)
                       for field, value in fields.items()}
            built[record["node_id"]] = cls(**decoded)
        root = built[ids[0]]
        if not isinstance(root, ast.Module):
            raise PythonAnalysisError("PYTHON_AST_ROOT_NOT_MODULE")
        ast.fix_missing_locations(root)
        rendered = ast.unparse(root)
        reparsed = ast.parse(rendered, filename=analysis.get("source_ref", "<candidate>"),
                             mode="exec", type_comments=True)
        exact = ast.dump(root, include_attributes=False) == ast.dump(reparsed, include_attributes=False)
    except PythonAnalysisError:
        raise
    except (SyntaxError, ValueError, TypeError, KeyError) as exc:
        raise PythonAnalysisError(f"PYTHON_AST_RECORD_RECONSTRUCTION_FAILED:{type(exc).__name__}") from exc
    if not exact:
        raise PythonAnalysisError("PYTHON_AST_ROUNDTRIP_STRUCTURE_MISMATCH")
    return {"status": "EXPORTED_AST_RECORD_ROUNDTRIP_PASS", "rendered_source": rendered,
            "node_count": len(records), "ast_structure_equal": True,
            "reused_source_text": False, "execution_performed": False,
            "authority": "KX108_ONLY"}


__all__ = ["PythonAnalysisError", "analyze_python_source",
           "reconstruct_python_syntax_candidate", "reconstruct_python_from_ast_records"]
