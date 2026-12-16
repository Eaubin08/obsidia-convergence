"""Bounded law extraction, IR recording, MLIR/LLVM/WASM reuse and validation.

This module drives native tools only on generated fixtures. It does not execute
the generated LLVM or WebAssembly program. The candidate IR grammar remains
isolated and non-canonical.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import tempfile
from typing import Any


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _record_sha(record: dict[str, Any]) -> str:
    return _sha(json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))


_ROUTE_OPERATIONS = {
    "add": {"mlir": "arith.addi", "llvm": "llvm.add", "wasm": "i32.add"},
    "sub": {"mlir": "arith.subi", "llvm": "llvm.sub", "wasm": "i32.sub"},
    "mul": {"mlir": "arith.muli", "llvm": "llvm.mul", "wasm": "i32.mul"},
    "bit_and": {"mlir": "arith.andi", "llvm": "llvm.and", "wasm": "i32.and"},
    "bit_or": {"mlir": "arith.ori", "llvm": "llvm.or", "wasm": "i32.or"},
    "bit_xor": {"mlir": "arith.xori", "llvm": "llvm.xor", "wasm": "i32.xor"},
}


def _strip_expr_metadata(expr: dict[str, Any]) -> dict[str, Any]:
    kind = expr.get("kind")
    if kind == "variable":
        name = expr.get("name")
        return {"kind": "variable", "name": "x" if name in {"x", "v0"} else name}
    if kind == "constant": return {"kind": "constant", "value": expr.get("value")}
    if kind == "binary": return {"kind": "binary", "operator": expr.get("operator"),
        "left": _strip_expr_metadata(expr["left"]), "right": _strip_expr_metadata(expr["right"])}
    raise ValueError("EXPRESSION_KIND_UNSUPPORTED_FOR_COMPARISON")


def _run_wsl(*args: str, timeout: int = 20) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["wsl.exe", "--exec", *args], capture_output=True, text=True,
                          timeout=timeout, check=False)


def _to_wsl(path: pathlib.Path) -> str:
    posix = path.as_posix()
    if len(posix) < 3 or posix[1:3] != ":/":
        raise ValueError("WINDOWS_DRIVE_PATH_REQUIRED")
    return f"/mnt/{posix[0].lower()}{posix[2:]}"


def _uop_expr(node: Any) -> dict[str, Any]:
    op = node.op.name
    if op in {"BUFFER", "DEFINE_VAR"}:
        return {"kind": "variable", "name": getattr(node.arg, "name", None) or "x"}
    if op == "CONST":
        if type(node.arg) is not int:
            raise ValueError("INTEGER_CONSTANT_REQUIRED")
        return {"kind": "constant", "value": node.arg}
    if op in {"ADD", "MUL", "AND", "OR", "XOR"} and len(node.src) == 2:
        return {"kind": "binary", "operator": {"ADD": "add", "MUL": "mul", "AND": "bit_and",
                "OR": "bit_or", "XOR": "bit_xor"}[op],
                "left": _uop_expr(node.src[0]), "right": _uop_expr(node.src[1])}
    raise ValueError("UOP_EXPRESSION_OUTSIDE_TRANSFER_GRAMMAR:" + op)


def _candidate_graph_expr(record: dict[str, Any], *, expected_sha256: str) -> dict[str, Any]:
    """Validate identity/integrity and admissibility before projecting a graph."""
    from .ir_grammar_model import Graph, GrammarError
    if type(record) is not dict or _record_sha(record) != expected_sha256:
        raise ValueError("CANDIDATE_GRAPH_IDENTITY_OR_INTEGRITY_MISMATCH")
    try:
        graph = Graph.from_record(record)
    except GrammarError as exc:
        raise ValueError("CANDIDATE_GRAPH_VALIDATION_FAILED:" + str(exc)) from exc
    graph.validate()
    if record.get("schema") != "OBSIDIA_IR_TYPED_GRAMMAR_CANDIDATE_V1":
        raise ValueError("CANDIDATE_GRAPH_SCHEMA_NOT_ADMISSIBLE")
    nodes = {row["identity"]: row for row in record["nodes"]}
    root_ids = record["roots"]
    if len(root_ids) != 1:
        raise ValueError("SINGLE_ROOT_CANDIDATE_GRAPH_REQUIRED")
    def visit(identity: str) -> dict[str, Any]:
        row = nodes[identity]
        op = row["opcode"]
        if op == "CONST":
            if row.get("primitive") != "VALUE" or row.get("opcode_status") != "INTRINSIC_QUALIFIED":
                raise ValueError("CANDIDATE_CONSTANT_CONTRACT_NOT_ADMISSIBLE")
            ty = row["result_type"]
            if (ty.get("family") != "int" or ty.get("bits") != 32 or ty.get("signed") is not True
                    or ty.get("shape") not in ([], ())):
                raise ValueError("CANDIDATE_INTEGER_REPRESENTATION_NOT_ADMISSIBLE")
            value = row["argument"]
            if type(value) is not int or not -(1 << 31) <= value < (1 << 31):
                raise ValueError("CANDIDATE_I32_CONSTANT_OUT_OF_RANGE")
            return {"kind": "constant", "value": value}
        if op == "BUFFER":
            if row.get("primitive") is not None or row.get("opcode_status") != "NATIVE_RECOGNIZED_UNQUALIFIED":
                raise ValueError("CANDIDATE_PARAMETER_CONTRACT_NOT_ADMISSIBLE")
            ty = row["result_type"]
            if (ty.get("family") != "int" or ty.get("bits") != 32 or ty.get("signed") is not True
                    or ty.get("shape") not in ([], ())):
                raise ValueError("CANDIDATE_PARAMETER_REPRESENTATION_NOT_ADMISSIBLE")
            arg = row["argument"]
            param = arg.get("$record", {}) if type(arg) is dict else {}
            fields = param.get("fields", {}) if param.get("type") == "ParamArg" else {}
            name = fields.get("name")
            if not isinstance(name, str) or not name: raise ValueError("CANDIDATE_VARIABLE_IDENTITY_MISSING")
            dtype = fields.get("dtype", {}).get("$dtype", {})
            if (dtype.get("name") != ty.get("name") or dtype.get("bitsize") != ty.get("bits")
                    or fields.get("addrspace", {}).get("$enum", {}).get("member") != "ALU"):
                raise ValueError("CANDIDATE_PARAMETER_NATIVE_CONTRACT_MISMATCH")
            return {"kind": "variable", "name": name}
        if op in {"ADD", "MUL", "AND", "OR", "XOR"} and len(row["operands"]) == 2:
            native_bitwise_candidate = op in {"AND", "OR", "XOR"} and row.get("opcode_status") == "NATIVE_RECOGNIZED_UNQUALIFIED"
            if (row.get("primitive") != "VALUE" or
                    (row.get("opcode_status") != "INTRINSIC_QUALIFIED" and not native_bitwise_candidate) or
                    (row.get("effect") != "PURE" and not native_bitwise_candidate)):
                raise ValueError("CANDIDATE_OPERATOR_CONTRACT_NOT_ADMISSIBLE")
            ty = row["result_type"]
            if (ty.get("family") != "int" or ty.get("bits") != 32 or ty.get("signed") is not True
                    or ty.get("shape") not in ([], ())):
                raise ValueError("CANDIDATE_OPERATOR_REPRESENTATION_NOT_ADMISSIBLE")
            return {"kind": "binary", "operator": {"ADD": "add", "MUL": "mul", "AND": "bit_and",
                    "OR": "bit_or", "XOR": "bit_xor"}[op],
                    "left": visit(row["operands"][0]), "right": visit(row["operands"][1])}
        if op == "STACK":
            if row.get("operands") or row.get("result_type", {}).get("family") != "unit":
                raise ValueError("CANDIDATE_STACK_CONTEXT_NOT_ADMISSIBLE")
            return {"kind": "context"}
        raise ValueError("CANDIDATE_IR_EXPRESSION_OUTSIDE_TRANSFER_GRAMMAR:" + op)
    root = visit(root_ids[0])
    if root.get("kind") == "context":
        raise ValueError("CANDIDATE_ROOT_IS_NOT_A_MATH_EXPRESSION")
    # Ensure no disconnected semantic node or hidden operator is silently ignored.
    allowed = {"STACK", "BUFFER", "CONST", "ADD", "MUL", "AND", "OR", "XOR"}
    if any(row.get("opcode") not in allowed for row in record["nodes"]):
        raise ValueError("CANDIDATE_GRAPH_HAS_NON_ADMISSIBLE_NODE")
    return root


def _expression_variable_names(expr: dict[str, Any]) -> list[str]:
    names: list[str] = []
    seen: set[str] = set()
    def walk(node: dict[str, Any]) -> None:
        if node.get("kind") == "variable":
            name = node.get("name")
            if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
                raise ValueError("VARIABLE_NAME_NOT_PROJECTABLE")
            if name not in seen:
                seen.add(name)
                names.append(name)
        elif node.get("kind") == "binary":
            walk(node["left"])
            walk(node["right"])
        elif node.get("kind") == "constant":
            if type(node.get("value")) is not int:
                raise ValueError("INTEGER_CONSTANT_REQUIRED")
        else:
            raise ValueError("EXPRESSION_KIND_UNSUPPORTED_FOR_VARIABLE_ENUMERATION")
    walk(expr)
    return names


def _emit_mlir_expr(expr: dict[str, Any], value_type: str, lines: list[str], counter: list[int],
                    variable_map: dict[str, str] | None = None) -> str:
    kind = expr.get("kind")
    if kind == "variable":
        name = expr.get("name")
        variables = variable_map or {"x": "%x"}
        if name not in variables:
            raise ValueError("VARIABLE_OUTSIDE_TRANSFER_PROFILE:" + str(name))
        return variables[name]
    if kind == "constant":
        value = expr.get("value")
        if type(value) is not int:
            raise ValueError("INTEGER_CONSTANT_REQUIRED")
        result = f"%v{counter[0]}"
        counter[0] += 1
        lines.append(f"    {result} = arith.constant {value} : {value_type}")
        return result
    if kind == "binary":
        left = _emit_mlir_expr(expr["left"], value_type, lines, counter, variable_map)
        right = _emit_mlir_expr(expr["right"], value_type, lines, counter, variable_map)
        op = expr.get("operator")
        native = {"add": "arith.addi", "sub": "arith.subi", "mul": "arith.muli", "bit_and": "arith.andi",
                  "bit_or": "arith.ori", "bit_xor": "arith.xori"}.get(op)
        if native is None:
            raise ValueError("MATH_OPERATOR_OUTSIDE_TRANSFER_PROFILE")
        result = f"%v{counter[0]}"
        counter[0] += 1
        lines.append(f"    {result} = {native} {left}, {right} : {value_type}")
        return result
    raise ValueError("EXPRESSION_KIND_UNSUPPORTED")


def _module_for(expr: dict[str, Any], func_name: str, value_type: str,
                variable_types: dict[str, str] | None = None) -> str:
    # Distinct native variable identities may share a display name. Preserve
    # them as separate SSA parameters instead of collapsing by that label.
    import copy
    expr = copy.deepcopy(expr)
    identities: dict[str, str] = {}
    base_owners: dict[str, str] = {}
    def assign(node: dict[str, Any]) -> None:
        if node.get("kind") == "variable":
            identity = node.get("variable_id")
            base = node.get("name")
            if isinstance(identity, str) and identity:
                if identity not in identities:
                    projected = base
                    owner = base_owners.get(base)
                    if owner is not None and owner != identity:
                        projected = base + "__" + hashlib.sha256(identity.encode()).hexdigest()[:8]
                    identities[identity] = projected
                    base_owners[projected] = identity
                node["name"] = identities[identity]
        elif node.get("kind") == "binary":
            assign(node["left"]); assign(node["right"])
        elif node.get("kind") in {"unary", "convert"}:
            assign(node["value"])
    assign(expr)
    variable_names = _expression_variable_names(expr)
    variable_map = {name: "%" + name for name in variable_names}
    types = variable_types or {}
    arguments = ", ".join(variable_map[name] + ": " + types.get(name, value_type)
                           for name in variable_names)
    body: list[str] = []
    returned = _emit_mlir_expr(expr, value_type, body, [0], variable_map)
    return "module {\n  func.func @" + func_name + "(" + arguments + ") -> " + value_type + " {\n" + \
        "\n".join(body) + "\n    return " + returned + " : " + value_type + "\n  }\n}\n"


def _read_uleb(data: bytes, offset: int) -> tuple[int, int]:
    value = shift = 0
    while True:
        if offset >= len(data) or shift > 63:
            raise ValueError("WASM_SECTION_LENGTH_INVALID")
        byte = data[offset]
        offset += 1
        value |= (byte & 0x7f) << shift
        if byte < 0x80:
            return value, offset
        shift += 7


def _wasm_sections(data: bytes) -> list[dict[str, Any]]:
    if data[:8] != b"\x00asm\x01\x00\x00\x00":
        raise ValueError("WASM_HEADER_OR_VERSION_INVALID")
    names = {0: "custom", 1: "type", 2: "import", 3: "function", 4: "table", 5: "memory",
             6: "global", 7: "export", 8: "start", 9: "element", 10: "code", 11: "data",
             12: "data_count", 13: "tag"}
    sections = []
    offset = 8
    while offset < len(data):
        section_id = data[offset]
        offset += 1
        size, payload_offset = _read_uleb(data, offset)
        end = payload_offset + size
        if end > len(data):
            raise ValueError("WASM_SECTION_TRUNCATED")
        payload = data[payload_offset:end]
        custom_name = None
        if section_id == 0 and payload:
            name_len, name_offset = _read_uleb(payload, 0)
            if name_offset + name_len <= len(payload):
                custom_name = payload[name_offset:name_offset + name_len].decode("utf-8", errors="replace")
        sections.append({"id": section_id, "name": names.get(section_id, f"unknown:{section_id}"),
                         "custom_name": custom_name, "payload_size": size,
                         "payload_sha256": _sha(payload), "encoded_section_sha256": _sha(data[offset - 1:end])})
        offset = end
    return sections


def _wat_tokens(wat: str) -> list[str]:
    """Tokenize WAT while removing line and nested block comments."""
    tokens: list[str] = []
    i = 0
    while i < len(wat):
        if wat.startswith(";;", i):
            newline = wat.find("\n", i + 2)
            i = len(wat) if newline < 0 else newline + 1
            continue
        if wat.startswith("(;", i):
            depth, i = 1, i + 2
            while i < len(wat) and depth:
                if wat.startswith("(;", i): depth, i = depth + 1, i + 2
                elif wat.startswith(";)", i): depth, i = depth - 1, i + 2
                else: i += 1
            if depth: raise ValueError("WASM_REVERSE_UNTERMINATED_BLOCK_COMMENT")
            continue
        char = wat[i]
        if char.isspace(): i += 1; continue
        if char in "()": tokens.append(char); i += 1; continue
        if char == '"':
            start, i, escaped = i, i + 1, False
            while i < len(wat):
                if escaped: escaped = False
                elif wat[i] == "\\": escaped = True
                elif wat[i] == '"': i += 1; break
                i += 1
            else: raise ValueError("WASM_REVERSE_UNTERMINATED_STRING")
            tokens.append(wat[start:i]); continue
        start = i
        while i < len(wat) and not wat[i].isspace() and wat[i] not in "()": i += 1
        tokens.append(wat[start:i])
    return tokens


def _wat_sexprs(wat: str) -> list[Any]:
    roots: list[Any] = []
    stack: list[list[Any]] = []
    for token in _wat_tokens(wat):
        if token == "(": stack.append([])
        elif token == ")":
            if not stack: raise ValueError("WASM_REVERSE_UNBALANCED_CLOSE_PAREN")
            form = stack.pop()
            if stack: stack[-1].append(form)
            else: roots.append(form)
        elif stack: stack[-1].append(token)
        else: raise ValueError("WASM_REVERSE_TOKEN_OUTSIDE_MODULE")
    if stack: raise ValueError("WASM_REVERSE_UNBALANCED_OPEN_PAREN")
    return roots


def _reverse_wat_expression(wat: str, function_name: str,
                           variable_names: list[str] | None = None) -> dict[str, Any]:
    """Reverse the fully tokenized flat instruction subset; reject any unhandled token."""
    from .ir_grammar_model import Graph, Node, Relation, TypeDesc
    modules = [form for form in _wat_sexprs(wat) if type(form) is list and form and form[0] == "module"]
    if len(modules) != 1: raise ValueError("WASM_REVERSE_SINGLE_MODULE_REQUIRED")
    funcs = [form for form in modules[0][1:] if type(form) is list and form and form[0] == "func"
             and any(token == "$" + function_name for token in form[1:3] if type(token) is str)]
    if len(funcs) != 1: raise ValueError("WASM_REVERSE_FUNCTION_NOT_UNIQUE_OR_NOT_FOUND")
    func = funcs[0]
    declaration_heads = {"type", "param", "result", "local", "export", "import"}
    function_items = list(func[1:])
    if function_items and function_items[0] == "$" + function_name: function_items = function_items[1:]
    declarations = [item for item in function_items if type(item) is list and item and item[0] in declaration_heads]
    body_items = [item for item in function_items if item not in declarations]
    if any(type(item) is list for item in body_items):
        raise ValueError("WASM_REVERSE_NESTED_CONTROL_OR_INSTRUCTION_FORM_UNSUPPORTED")
    params: list[str | None] = []
    results: list[str] = []
    local_names: dict[str, int] = {}
    for declaration in declarations:
        head, values = declaration[0], declaration[1:]
        if head == "param":
            name = None
            for value in values:
                if type(value) is str and value.startswith("$"): name = value
                elif type(value) is str:
                    params.append(value)
                    if name is not None: local_names[name] = len(params) - 1; name = None
        elif head == "result": results.extend(value for value in values if type(value) is str)
    variable_names = variable_names or ["x"]
    if params != ["i32"] * len(variable_names) or results != ["i32"]:
        raise ValueError("WASM_REVERSE_SIGNATURE_UNSUPPORTED")
    instructions: list[tuple[str, str | None]] = []
    index = 0
    while index < len(body_items):
        opcode = body_items[index]
        if type(opcode) is not str: raise ValueError("WASM_REVERSE_NON_ATOM_INSTRUCTION")
        index += 1
        if opcode in {"local.get", "i32.const"}:
            if index >= len(body_items) or type(body_items[index]) is not str:
                raise ValueError("WASM_REVERSE_IMMEDIATE_MISSING:" + opcode)
            immediate = body_items[index]; index += 1
        elif opcode in {"i32.add", "i32.sub", "i32.mul", "i32.and", "i32.or", "i32.xor",
                        "i32.eqz", "return", "end"}:
            immediate = None
        else:
            raise ValueError("WASM_REVERSE_OPCODE_UNSUPPORTED:" + opcode)
        instructions.append((opcode, immediate))
    if not instructions: raise ValueError("WASM_REVERSE_NO_INSTRUCTIONS")
    end_count = sum(op == "end" for op, _ in instructions)
    if end_count > 1:
        raise ValueError("WASM_REVERSE_MULTIPLE_FUNCTION_ENDS")
    if end_count == 1 and instructions[-1][0] != "end":
        raise ValueError("WASM_REVERSE_TRAILING_INSTRUCTIONS_AFTER_END")
    value_stack: list[tuple[str, dict[str, Any]]] = []
    nodes: list[Node] = []
    relations: list[Relation] = []
    int32 = TypeDesc("int", "i32", bits=32, signed=True, shape=())
    def add_node(opcode: str, argument: Any, operands: tuple[str, ...], identity: str) -> None:
        node = Node(identity=identity, scope="wasm:function:" + function_name, primitive=None,
                    opcode=opcode, result_type=int32, operands=operands, argument=argument,
                    effect="UNKNOWN", provenance="WABT wasm2wat reverse; native instruction retained unqualified",
                    opcode_status="NATIVE_RECOGNIZED_UNQUALIFIED")
        nodes.append(node)
        for index, operand in enumerate(operands):
            relations.append(Relation("DATA_DEPENDENCY", identity, operand,
                                      role="WASM_STACK_OPERAND", index=index))
    return_node: str | None = None
    ended = False
    terminated = False
    return_expression: dict[str, Any] | None = None
    instruction_trace: list[dict[str, Any]] = []
    unreachable_instructions: list[dict[str, Any]] = []
    for position, (opcode, immediate) in enumerate(instructions):
        if ended: raise ValueError("WASM_REVERSE_TRAILING_INSTRUCTIONS_AFTER_END")
        if terminated:
            unreachable_instructions.append({"position": position, "opcode": opcode,
                                             "immediate": immediate,
                                             "status": "UNREACHABLE_AFTER_UNCONDITIONAL_RETURN"})
            instruction_trace.append({"position": position, "opcode": opcode,
                                      "reachable": False, "stack_before": [], "stack_after": [],
                                      "transition_status": "UNREACHABLE_NOT_EVALUATED"})
            if opcode == "end": ended = True
            continue
        stack_before = ["i32"] * len(value_stack)
        if opcode == "local.get":
            local = local_names.get(immediate, int(immediate) if immediate and immediate.isdecimal() else -1)
            if not 0 <= local < len(variable_names):
                raise ValueError("WASM_REVERSE_LOCAL_INDEX_UNSUPPORTED")
            identity = f"wasm:{len(nodes)}"
            add_node("WASM_LOCAL_GET", local, (), identity)
            value_stack.append((identity, {"kind": "variable", "name": variable_names[local]}))
        elif opcode == "i32.const":
            try: value = int(immediate, 0) if immediate is not None else 0
            except ValueError as exc: raise ValueError("WASM_REVERSE_CONSTANT_IMMEDIATE_INVALID") from exc
            if not -(1 << 31) <= value < (1 << 32):
                raise ValueError("WASM_REVERSE_I32_CONSTANT_OUT_OF_ENCODING_RANGE")
            identity = f"wasm:{len(nodes)}"
            add_node("WASM_I32_CONST", value, (), identity)
            value_stack.append((identity, {"kind": "constant", "value": value}))
        elif opcode in {"i32.add", "i32.sub", "i32.mul", "i32.and", "i32.or", "i32.xor"}:
            if len(value_stack) < 2:
                raise ValueError("WASM_REVERSE_STACK_UNDERFLOW")
            right_id, right_expr = value_stack.pop()
            left_id, left_expr = value_stack.pop()
            identity = f"wasm:{len(nodes)}"
            op_name = opcode.split(".", 1)[1]
            add_node("WASM_I32_" + op_name.upper(), None, (left_id, right_id), identity)
            value_stack.append((identity, {"kind": "binary", "operator": op_name,
                                           "left": left_expr, "right": right_expr}))
        elif opcode == "i32.eqz":
            if not value_stack: raise ValueError("WASM_REVERSE_STACK_UNDERFLOW")
            operand_id, operand_expr = value_stack.pop()
            identity = f"wasm:{len(nodes)}"
            add_node("WASM_I32_EQZ", None, (operand_id,), identity)
            expression = {"kind": "unary", "operator": "eqz", "operand": operand_expr}
            value_stack.append((identity, expression))
        elif opcode == "return":
            if len(value_stack) != 1: raise ValueError("WASM_REVERSE_RETURN_STACK_ARITY_INVALID")
            value_id, return_expression = value_stack[-1]
            return_node = f"wasm:{len(nodes)}"
            add_node("WASM_RETURN", None, (value_id,), return_node)
            value_stack.clear()
            terminated = True
        elif opcode == "end":
            ended = True
        else:
            raise ValueError("WASM_REVERSE_OPCODE_UNSUPPORTED:" + opcode)
        stack_after = ["i32"] * len(value_stack)
        instruction_trace.append({"position": position, "opcode": opcode, "reachable": True,
                                  "stack_before": stack_before, "stack_after": stack_after,
                                  "transition_status": "TYPED_FRAGMENT_TRANSITION_CANDIDATE"})
    if return_node is not None:
        root_id, expression = return_node, return_expression
    else:
        if len(value_stack) != 1:
            raise ValueError("WASM_REVERSE_RESULT_STACK_NOT_SINGLETON:instructions="
                             + repr(instructions) + ":stack_depth=" + str(len(value_stack)))
        root_id, expression = value_stack[0]
    graph = Graph("OBSIDIA_IR_TYPED_GRAMMAR_CANDIDATE_V1", tuple(nodes), tuple(relations),
                  (root_id,), ())
    graph.validate()
    return {"expression": expression, "candidate_graph": graph.to_record(),
            "instruction_count": len(instructions), "instruction_stream_fully_consumed": True,
            "reachable_instruction_count": sum(1 for row in instruction_trace if row["reachable"]),
            "unreachable_instruction_count": len(unreachable_instructions),
            "unreachable_instructions": unreachable_instructions,
            "instruction_trace": instruction_trace,
            "control_flow": {"fragment": "single straight-line function body",
                "unconditional_return_terminates_path": True,
                "branch_graph_reconstructed": False,
                "unreachable_code_affects_expression": False},
            "result_type": "i32",
            "instruction_stream_source": "WABT wasm2wat tokenized module AST; comments removed lexically",
            "native_opcode_status": "RECOGNIZED_UNQUALIFIED",
            "primitive_mapping": "NONE_ASSIGNED", "behavioral_execution": False}


def _poly_normal_form(expr: dict[str, Any]) -> tuple[tuple[int, int, int], ...]:
    def add(a: dict[tuple[int, int], int], b: dict[tuple[int, int], int]) -> dict[tuple[int, int], int]:
        out = dict(a)
        for key, value in b.items(): out[key] = out.get(key, 0) + value
        return {key: value for key, value in out.items() if value}
    def mul(a: dict[tuple[int, int], int], b: dict[tuple[int, int], int]) -> dict[tuple[int, int], int]:
        out: dict[tuple[int, int], int] = {}
        for (ax, ay), av in a.items():
            for (bx, by), bv in b.items(): out[(ax + bx, ay + by)] = out.get((ax + bx, ay + by), 0) + av * bv
        return {key: value for key, value in out.items() if value}
    def go(node: dict[str, Any]) -> dict[tuple[int, int], int]:
        if node["kind"] == "variable":
            if node["name"] != "x": raise ValueError("POLYNOMIAL_PROFILE_SUPPORTS_ONLY_X")
            return {(1, 0): 1}
        if node["kind"] == "constant": return {(0, 0): node["value"]} if node["value"] else {}
        if node["kind"] == "binary":
            left, right = go(node["left"]), go(node["right"])
            if node["operator"] == "add": return add(left, right)
            if node["operator"] == "mul": return mul(left, right)
        raise ValueError("POLYNOMIAL_PROFILE_EXPRESSION_UNSUPPORTED")
    return tuple((x, y, coefficient) for (x, y), coefficient in sorted(go(expr).items()) if coefficient)


def _lean_expr(expr: dict[str, Any]) -> str:
    if expr["kind"] == "variable":
        if expr.get("name") != "x": raise ValueError("LEAN_PROOF_SUPPORTS_ONLY_X")
        return "(Expr.var)"
    if expr["kind"] == "constant": return f"(Expr.const ({int(expr['value'])} : Int))"
    if expr["kind"] == "binary":
        constructor = {"add": "Expr.add", "mul": "Expr.mul"}.get(expr.get("operator"))
        if constructor is None: raise ValueError("LEAN_PROOF_OPERATOR_UNSUPPORTED")
        return f"({constructor} {_lean_expr(expr['left'])} {_lean_expr(expr['right'])})"
    raise ValueError("LEAN_PROOF_EXPRESSION_UNSUPPORTED")


def qualify_laws_in_lean(laws: list[dict[str, Any]], output_path: pathlib.Path) -> dict[str, Any]:
    """Generate and compile Lean statements directly from the extracted law ASTs."""
    lean = pathlib.Path(r"C:\Users\User\.elan\toolchains\leanprover--lean4---v4.36.0\bin\lean.exe")
    if not lean.is_file(): return {"status": "LEAN_TOOLCHAIN_NOT_AVAILABLE", "theorem_count": 0}
    safe_names: list[tuple[str, str, str, dict[str, Any]]] = []
    unsupported_laws: list[str] = []
    for law in laws:
        name = re.sub(r"[^A-Za-z0-9_]", "_", law["identity"])
        try:
            safe_names.append((name, _lean_expr(law["source_expression"]), _lean_expr(law["result_expression"]), law))
        except ValueError:
            unsupported_laws.append(law["identity"])
    lines = ["inductive Expr where", "  | var", "  | const (value : Int)", "  | add (left right : Expr)", "  | mul (left right : Expr)",
             "", "def evalExpr : Expr -> Int -> Int", "  | .var, x => x", "  | .const n, _ => n",
             "  | .add a b, x => evalExpr a x + evalExpr b x", "  | .mul a b, x => evalExpr a x * evalExpr b x", ""]
    theorem_names = []
    for index, (_, source, target, law) in enumerate(safe_names):
        src_name, dst_name = f"source_{index}", f"result_{index}"
        theorem = f"equiv_{index}_{safe_names[index][0]}"
        proof_lines = ["  intro x"]
        expression, result = law["source_expression"], law["result_expression"]
        if (expression.get("kind") == "binary" and expression.get("left") == {"kind": "variable", "name": "x"}
                and result == {"kind": "variable", "name": "x"}
                and expression.get("operator") == "add" and expression.get("right") == {"kind": "constant", "value": 0}):
            proof_lines += ["  change x + 0 = x", "  exact Int.add_zero x"]
        elif (expression.get("kind") == "binary" and expression.get("left") == {"kind": "variable", "name": "x"}
              and result == {"kind": "variable", "name": "x"}
              and expression.get("operator") == "mul" and expression.get("right") == {"kind": "constant", "value": 1}):
            proof_lines += ["  change x * 1 = x", "  exact Int.mul_one x"]
        else:
            proof_lines += [f"  simp [{src_name}, {dst_name}, evalExpr]"]
        lines += [f"def {src_name} : Expr := {source}", f"def {dst_name} : Expr := {target}",
                  f"theorem {theorem} : forall x : Int, evalExpr {src_name} x = evalExpr {dst_name} x := by",
                  *proof_lines, f"#print axioms {theorem}", ""]
        theorem_names.append(theorem)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines), encoding="utf-8")
    completed = subprocess.run([str(lean), "-DwarningAsError=true", str(output_path)],
                               capture_output=True, text=True, timeout=120)
    no_sorry = completed.returncode == 0 and "sorryAx" not in completed.stdout and "sorryAx" not in completed.stderr
    axiom_dependencies = {}
    for theorem in theorem_names:
        match = re.search(r"'" + re.escape(theorem) + r"' depends on axioms: \[(.*?)\]", completed.stdout)
        axiom_dependencies[theorem] = [] if match is None else [x.strip() for x in match.group(1).split(",") if x.strip()]
    no_axioms = no_sorry and all(not dependencies for dependencies in axiom_dependencies.values())
    return {"status": "GENERATED_RUNTIME_AST_LEAN_PROOFS_PASS" if no_sorry else "LEAN_GENERATED_PROOF_FAILED_OR_SORRY_AXIOM_PRESENT",
            "toolchain": "Lean 4.36.0", "exit_code": completed.returncode,
            "theorem_names": theorem_names, "theorem_count": len(theorem_names),
            "unsupported_law_ids_not_formalized_in_int_fragment": unsupported_laws,
            "no_axiom_dependency": no_axioms, "axiom_dependencies": axiom_dependencies,
            "sorryAx_absent": no_sorry, "generated_source": output_path.name,
            "source_sha256": _sha(output_path.read_bytes()), "stdout": completed.stdout,
            "stderr": completed.stderr, "scope": "mathematical Int equality of closed expression ASTs generated from validated candidate IR; does not prove runtime/native engine semantics"}


def _native_law_observations() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    from tinygrad.dtype import dtypes
    from tinygrad.uop.ops import UOp
    from .uop_graph import export_uop_graph
    from .ir_grammar_model import tinygrad_to_candidate

    x = UOp.variable("x", -100, 100, dtype=dtypes.int)
    x_i32 = UOp.variable("x", -(1 << 31), (1 << 31) - 1, dtype=dtypes.int32)
    zero = UOp.const(0, dtype=dtypes.int)
    one = UOp.const(1, dtype=dtypes.int)
    fixtures = [("tinygrad_int_add_zero", x + zero),
                ("tinygrad_int_mul_one", x * one),
                ("tinygrad_int_mul_zero", x * zero),
                ("tinygrad_i32_and_zero", x & zero),
                ("tinygrad_i32_or_zero", x | zero),
                ("tinygrad_i32_xor_zero", x ^ zero),
                ("tinygrad_i32_or_idempotence", x_i32 | x_i32)]
    laws: list[dict[str, Any]] = []
    graph_pairs: list[dict[str, Any]] = []
    for law_id, source in fixtures:
        target = source.simplify()
        source_graph = export_uop_graph(source, source_ref=law_id + ":source", tinygrad_version="0.14.0",
                                        include_arguments=True)
        target_graph = export_uop_graph(target, source_ref=law_id + ":target", tinygrad_version="0.14.0",
                                        include_arguments=True)
        source_candidate = tinygrad_to_candidate(source_graph)
        target_candidate = tinygrad_to_candidate(target_graph)
        source_record, target_record = source_candidate.to_record(), target_candidate.to_record()
        source_candidate_sha = _record_sha(source_record)
        target_candidate_sha = _record_sha(target_record)
        source_expr = _candidate_graph_expr(source_record, expected_sha256=source_candidate_sha)
        target_expr = _candidate_graph_expr(target_record, expected_sha256=target_candidate_sha)
        if source_expr != _uop_expr(source) or target_expr != _uop_expr(target):
            raise ValueError("CANDIDATE_IR_MATH_PROJECTION_MISMATCH")
        expected_result = ("variable", "x") if law_id in {
            "tinygrad_int_add_zero", "tinygrad_int_mul_one", "tinygrad_i32_or_zero", "tinygrad_i32_xor_zero",
            "tinygrad_i32_or_idempotence"} else None
        if expected_result and not (target.op.name == "BUFFER" and getattr(target.arg, "name", None) == "x"):
            raise ValueError("TINYGRAD_NATIVE_REWRITE_NOT_OBSERVED:" + law_id)
        if expected_result is None and not (target.op.name == "CONST" and target.arg == 0):
            raise ValueError("TINYGRAD_NATIVE_REWRITE_NOT_OBSERVED:" + law_id)
        domain_kind = "bitvector" if law_id.startswith("tinygrad_i32_") else "integer"
        value_range = [-(1 << 31), (1 << 31) - 1] if law_id == "tinygrad_i32_or_idempotence" else [-100, 100]
        law = {"identity": law_id, "origin": "Tinygrad 0.14.0 UOp.simplify native rewrite",
               "source_expression": source_expr, "result_expression": target_expr,
               "domain": {"math": domain_kind, "tinygrad_dtype": "int", "width_bits": 32,
                          "variable_range": value_range},
               "codomain": {"math": domain_kind, "tinygrad_dtype": "int", "width_bits": 32},
               "equivalence_contract": "structural UOp simplification on the stated variable range and dtype",
               "input_uop_graph_sha256": source_graph["graph_sha256"],
               "output_uop_graph_sha256": target_graph["graph_sha256"],
               "input_candidate_ir_sha256": source_candidate_sha,
               "output_candidate_ir_sha256": target_candidate_sha,
               "candidate_ir_schema": source_record["schema"],
               "common_math_representation": "closed typed expression AST extracted from the validated candidate IR V2 graph; bitwise operators remain native-recognized unqualified mappings",
               "projection_source": "candidate IR V2 graph, not retained source UOp object",
               "candidate_ir_input_node_opcodes": [n["opcode"] for n in source_record["nodes"]],
               "candidate_ir_output_node_opcodes": [n["opcode"] for n in target_record["nodes"]],
               "candidate_ir_input_primitives": [n["primitive"] for n in source_record["nodes"]],
               "candidate_ir_output_primitives": [n["primitive"] for n in target_record["nodes"]],
               "status": "NATIVE_REWRITE_RECORDED_CANDIDATE_IR_VALIDATED",
               "behavioral_execution": False, "general_math_theorem": False}
        law["record_sha256"] = _sha(json.dumps(law, sort_keys=True, separators=(",", ":")).encode())
        laws.append(law)
        graph_pairs.append({"law": law_id, "input_graph": source_graph, "output_graph": target_graph,
                            "input_candidate_ir_sha256": source_candidate_sha,
                            "output_candidate_ir_sha256": target_candidate_sha,
                            "input_candidate_ir": source_record, "output_candidate_ir": target_record})
    return laws, graph_pairs


def _extract_mlir_structure(text: str) -> dict[str, Any]:
    ops = re.findall(r'"([A-Za-z_][A-Za-z0-9_.]*)"\s*\(', text)
    dialects = sorted({op.split(".", 1)[0] for op in ops if "." in op})
    types = sorted(set(re.findall(r"\b(?:i[1-9][0-9]*|f(?:16|32|64)|index)\b", text)))
    signatures = re.findall(r"function_type\s*=\s*(\([^\n]+?\))", text)
    attribute_clauses = re.findall(r"<\{([^}]*)\}>", text)
    return {"operation_names": ops, "operation_counts": {name: ops.count(name) for name in sorted(set(ops))},
            "dialects_observed": dialects, "types_observed": types,
            "block_label_count": len(re.findall(r"\^bb[0-9]+", text)),
            "function_type_attributes": signatures, "native_attribute_clauses": attribute_clauses,
            "regions_detected": len(re.findall(r"\(\{", text)),
            "generic_ir_sha256": _sha(text.encode("utf-8"))}


def _run_one_law(law: dict[str, Any], case_index: int, selection: dict[str, Any],
                 artifact_root: pathlib.Path, graph_pair: dict[str, Any]) -> dict[str, Any]:
    expected_ops = _ROUTE_OPERATIONS
    operator = law["source_expression"].get("operator")
    expression_ops = _expression_operators(law["source_expression"])
    target_map = selection.get("expression_target_operations", {})
    if (selection.get("law_identity") != law.get("identity")
            or selection.get("route") != "TINYGRAD_IR_MLIR_LLVM_WASM"
            or selection.get("target_operations") != expected_ops.get(operator)
            or any(target_map.get(op) != expected_ops.get(op) for op in expression_ops)):
        raise ValueError("EXECUTABLE_LAW_SELECTION_CONTRACT_MISMATCH")
    name = f"obsidia_law_{case_index}"
    mlir_source = _module_for(law["source_expression"], name, "i32")
    variable_names = _expression_variable_names(law["source_expression"])
    signature_args = r"\s*,\s*".join(["i32"] * len(variable_names))
    with tempfile.TemporaryDirectory(prefix="obsidia-law-") as temp_dir:
        root = pathlib.Path(temp_dir)
        input_path = root / (name + ".mlir")
        canonical_path = root / (name + ".canonical.mlir")
        lowered_path = root / (name + ".llvm-dialect.mlir")
        llvm_path = root / (name + ".ll")
        optimized_llvm_path = root / (name + ".optimized.ll")
        bitcode_path = root / (name + ".bc")
        optimized_bitcode_path = root / (name + ".optimized.bc")
        object_path = root / (name + ".o")
        wasm_path = root / (name + ".wasm")
        wat_path = root / (name + ".wat")
        roundtrip_wasm_path = root / (name + ".roundtrip.wasm")
        input_path.write_text(mlir_source, encoding="ascii")
        paths = {p: _to_wsl(p) for p in (input_path, canonical_path, lowered_path, llvm_path,
                                         optimized_llvm_path, bitcode_path, optimized_bitcode_path,
                                         object_path, wasm_path, wat_path, roundtrip_wasm_path)}
        mlir_opt = "/usr/lib/llvm-18/bin/mlir-opt"
        mlir_translate = "/usr/bin/mlir-translate-18"
        commands = []
        parsed = _run_wsl(mlir_opt, paths[input_path], "--mlir-print-op-generic", "--verify-each", "-o", "-", timeout=25)
        commands.append({"stage": "mlir_parse_and_verify", "exit": parsed.returncode})
        if parsed.returncode != 0: raise RuntimeError("MLIR_PARSE_VERIFY_FAILED:" + parsed.stderr[-800:])
        before_structure = _extract_mlir_structure(parsed.stdout)
        canonical = _run_wsl(mlir_opt, paths[input_path], "--canonicalize", "--verify-each", "-o", paths[canonical_path], timeout=25)
        commands.append({"stage": "mlir_canonicalize", "exit": canonical.returncode})
        if canonical.returncode != 0: raise RuntimeError("MLIR_CANONICALIZE_FAILED:" + canonical.stderr[-800:])
        canonical_generic = _run_wsl(mlir_opt, paths[canonical_path], "--mlir-print-op-generic", "--verify-each", "-o", "-", timeout=25)
        if canonical_generic.returncode != 0: raise RuntimeError("MLIR_CANONICAL_OUTPUT_INVALID:" + canonical_generic.stderr[-800:])
        after_structure = _extract_mlir_structure(canonical_generic.stdout)
        signature = re.search(r"function_type\s*=\s*\(" + signature_args + r"\)\s*->\s*i32", canonical_generic.stdout)
        from .native_pass_corpus import _extract_mlir_native_expression, _function_blocks
        function_blocks = _function_blocks(canonical_generic.stdout, "",
            r'"func\.func"\(\)\s*<\{[^}]*sym_name = "([^"]+)"[^}]*\}>')
        canonical_function = function_blocks.get(name, "")
        canonical_expression = _extract_mlir_native_expression(canonical_function,
            verification_evidence={"tool": mlir_opt, "exit_code": 0,
                "argv": [mlir_opt, paths[canonical_path], "--verify-each", "--mlir-print-op-generic", "-o", "-"],
                "output_slice_sha256": _sha(canonical_function.encode()), "native_verified": True})
        expected_result = _strip_expr_metadata(law["result_expression"])
        actual_result = (_strip_expr_metadata(canonical_expression["expression"])
                         if canonical_expression.get("expression") else None)
        all_mlir_ops_removed = all(target_map[op]["mlir"] not in after_structure["operation_counts"]
                                   for op in expression_ops)
        canonical_reduced = (canonical_expression.get("status") == "TYPED_NATIVE_EXPRESSION_EXTRACTED" and
            actual_result == expected_result and signature is not None and
            all_mlir_ops_removed)
        if not canonical_reduced: raise RuntimeError("MLIR_CANONICAL_RESULT_FIDELITY_FAILED:" + canonical_generic.stdout[-600:])
        lower = _run_wsl(mlir_opt, paths[canonical_path], "--convert-to-llvm", "--verify-each", "-o", paths[lowered_path], timeout=30)
        commands.append({"stage": "mlir_convert_to_llvm_dialect", "exit": lower.returncode})
        if lower.returncode != 0: raise RuntimeError("MLIR_TO_LLVM_DIALECT_FAILED:" + lower.stderr[-800:])
        lowered_mlir = _run_wsl(mlir_opt, paths[lowered_path], "--mlir-print-op-generic", "--verify-each", "-o", "-", timeout=25)
        if lowered_mlir.returncode != 0: raise RuntimeError("LOWERED_MLIR_INVALID:" + lowered_mlir.stderr[-800:])
        lower_structure = _extract_mlir_structure(lowered_mlir.stdout)
        if "llvm.func" not in lowered_mlir.stdout or "llvm.return" not in lowered_mlir.stdout:
            raise RuntimeError("LLVM_DIALECT_STRUCTURE_MISSING")
        translated = _run_wsl(mlir_translate, "--mlir-to-llvmir", paths[lowered_path], timeout=25)
        commands.append({"stage": "mlir_translate_to_llvm_ir", "exit": translated.returncode})
        if translated.returncode != 0: raise RuntimeError("MLIR_TRANSLATE_TO_LLVMIR_FAILED:" + translated.stderr[-800:])
        llvm_path.write_text(translated.stdout, encoding="ascii")
        llvm_as = _run_wsl("/usr/bin/llvm-as-18", paths[llvm_path], "-o", paths[bitcode_path], timeout=20)
        commands.append({"stage": "llvm_as", "exit": llvm_as.returncode})
        if llvm_as.returncode != 0: raise RuntimeError("LLVM_AS_FAILED:" + llvm_as.stderr[-800:])
        opt = _run_wsl("/usr/bin/opt-18", "-passes=instcombine", "-verify-each", "-S", paths[bitcode_path], "-o", "-", timeout=25)
        commands.append({"stage": "llvm_instcombine_and_verify", "exit": opt.returncode})
        if opt.returncode != 0: raise RuntimeError("LLVM_OPT_VERIFY_FAILED:" + opt.stderr[-800:])
        llvm_result = opt.stdout
        llvm_returns_argument = (re.search(r"ret\s+i32\s+%[^\s,]+", llvm_result) is not None
            if expected_result["kind"] == "variable" else
            re.search(r"ret\s+i32\s+" + re.escape(str(expected_result["value"])) + r"\b", llvm_result) is not None)
        remaining_llvm_ops = [target_map[op]["llvm"].split(".")[-1] for op in expression_ops
                              if re.search(r"\b" + re.escape(target_map[op]["llvm"].split(".")[-1]) + r"\s+i32\b", llvm_result)]
        llvm_operation_remains = bool(remaining_llvm_ops)
        llvm_parameter_pattern = r"\s*,\s*".join([r"i32\s+%[-A-Za-z0-9_.$]+"] * len(variable_names))
        llvm_signature = re.search(r"define\s+i32\s+@" + re.escape(name) + r"\s*\(" + llvm_parameter_pattern + r"\)", llvm_result) is not None
        if not llvm_returns_argument or llvm_operation_remains or not llvm_signature:
            raise RuntimeError("LLVM_FIDELITY_CHECK_FAILED")
        optimized_llvm_path.write_text(llvm_result, encoding="ascii")
        optimized_as = _run_wsl("/usr/bin/llvm-as-18", paths[optimized_llvm_path], "-o", paths[optimized_bitcode_path], timeout=20)
        commands.append({"stage": "reassemble_verified_optimized_llvm_ir", "exit": optimized_as.returncode})
        if optimized_as.returncode != 0: raise RuntimeError("OPTIMIZED_LLVM_REASSEMBLY_FAILED:" + optimized_as.stderr[-800:])
        llc = _run_wsl("/usr/bin/llc-18", "-mtriple=wasm32-unknown-unknown", "-filetype=obj",
                       paths[optimized_bitcode_path], "-o", paths[object_path], timeout=30)
        commands.append({"stage": "llvm_to_wasm_object", "exit": llc.returncode})
        if llc.returncode != 0: raise RuntimeError("LLVM_TO_WASM_OBJECT_FAILED:" + llc.stderr[-800:])
        link = _run_wsl("/usr/bin/wasm-ld", "--no-entry", "--export=" + name,
                        paths[object_path], "-o", paths[wasm_path], timeout=25)
        commands.append({"stage": "wasm_link", "exit": link.returncode})
        if link.returncode != 0: raise RuntimeError("WASM_LINK_FAILED:" + link.stderr[-800:])
        validate = _run_wsl("/usr/bin/wasm-validate", paths[wasm_path], timeout=25)
        commands.append({"stage": "wasm_validate", "exit": validate.returncode})
        if validate.returncode != 0: raise RuntimeError("WASM_VALIDATE_FAILED:" + validate.stderr[-800:])
        dis = _run_wsl("/usr/bin/wasm2wat", paths[wasm_path], "-o", paths[wat_path], timeout=25)
        if dis.returncode != 0: raise RuntimeError("WASM2WAT_FAILED:" + dis.stderr[-800:])
        wat = wat_path.read_text(encoding="utf-8")
        param_decl = re.search(r"\(param((?:\s+i32)+)\)", wat)
        wat_param_count = len(re.findall(r"i32", param_decl.group(1))) if param_decl else 0
        wat_valid = name in wat and wat_param_count == len(variable_names) and "(result i32)" in wat
        reverse = _reverse_wat_expression(wat, name, variable_names)
        if _strip_expr_metadata(reverse.get("expression", {})) != _strip_expr_metadata(law["result_expression"]):
            raise RuntimeError("WASM_OPERATIONAL_REVERSE_RESULT_MISMATCH")
        assemble = _run_wsl("/usr/bin/wat2wasm", paths[wat_path], "-o", paths[roundtrip_wasm_path], timeout=25)
        if assemble.returncode != 0: raise RuntimeError("WAT2WASM_FAILED:" + assemble.stderr[-800:])
        revalidate = _run_wsl("/usr/bin/wasm-validate", paths[roundtrip_wasm_path], timeout=25)
        if revalidate.returncode != 0 or not wat_valid: raise RuntimeError("WASM_WAT_STRUCTURAL_ROUNDTRIP_FAILED")
        original_bytes = wasm_path.read_bytes()
        rebuilt_bytes = roundtrip_wasm_path.read_bytes()
        source_sections = _wasm_sections(original_bytes)
        rebuilt_sections = _wasm_sections(rebuilt_bytes)
        section_differences = []
        for index in range(max(len(source_sections), len(rebuilt_sections))):
            left = source_sections[index] if index < len(source_sections) else None
            right = rebuilt_sections[index] if index < len(rebuilt_sections) else None
            if left != right:
                section_differences.append({"index": index, "source": left, "rebuilt": right})
        objdump = _run_wsl("/usr/bin/wasm-objdump", "-x", "-d", paths[wasm_path], timeout=25)
        if objdump.returncode != 0: raise RuntimeError("WASM_OBJDUMP_REVERSE_FAILED:" + objdump.stderr[-800:])
        commands.extend([{"stage": "wasm2wat_reverse", "exit": dis.returncode},
                         {"stage": "wasm_objdump_sections_and_instructions", "exit": objdump.returncode},
                         {"stage": "wat2wasm_roundtrip", "exit": assemble.returncode},
                         {"stage": "wasm_validate_roundtrip", "exit": revalidate.returncode}])
        reverse_matches_tinygrad_result = reverse["expression"] == law["result_expression"]
        if not reverse_matches_tinygrad_result:
            raise RuntimeError("WASM_REVERSE_EXPRESSION_DIFFERS_FROM_SELECTED_LAW_RESULT")
        # Preserve the artifacts needed for inspection and independent tool replay.
        target_artifact_dir = artifact_root / law["identity"]
        target_artifact_dir.mkdir(parents=True, exist_ok=True)
        artifact_sources = [input_path, canonical_path, lowered_path, llvm_path, optimized_llvm_path,
                            bitcode_path, optimized_bitcode_path, object_path, wasm_path, wat_path,
                            roundtrip_wasm_path]
        objdump_path = root / (name + ".wasm-objdump.txt")
        objdump_path.write_text(objdump.stdout, encoding="utf-8")
        artifact_sources.append(objdump_path)
        artifacts = []
        for source in artifact_sources:
            destination = target_artifact_dir / source.name
            shutil.copy2(source, destination)
            artifacts.append({"path": destination.relative_to(artifact_root.parent.parent).as_posix(),
                              "size_bytes": destination.stat().st_size, "sha256": _sha(destination.read_bytes())})
        (target_artifact_dir / "wasm_reverse_candidate.json").write_text(
            json.dumps(reverse, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
        reverse_artifact = target_artifact_dir / "wasm_reverse_candidate.json"
        artifacts.append({"path": reverse_artifact.relative_to(artifact_root.parent.parent).as_posix(),
                          "size_bytes": reverse_artifact.stat().st_size,
                          "sha256": _sha(reverse_artifact.read_bytes())})
        graph_artifact = target_artifact_dir / "source_result_graphs_and_expressions.json"
        graph_artifact.write_text(json.dumps({"law": law, "selection": selection,
            "native_uop_graph_source": graph_pair["input_graph"],
            "native_uop_graph_result": graph_pair["output_graph"],
            "candidate_ir_source": graph_pair["input_candidate_ir"],
            "candidate_ir_result": graph_pair["output_candidate_ir"]}, indent=2,
            ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
        artifacts.append({"path": graph_artifact.relative_to(artifact_root.parent.parent).as_posix(),
                          "size_bytes": graph_artifact.stat().st_size,
                          "sha256": _sha(graph_artifact.read_bytes())})
        command_log = target_artifact_dir / "commands.json"
        command_log.write_text(json.dumps(commands,
            indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        artifacts.append({"path": command_log.relative_to(artifact_root.parent.parent).as_posix(),
                          "size_bytes": command_log.stat().st_size, "sha256": _sha(command_log.read_bytes())})
        return {"status": "TINYGRAD_IR_MLIR_LLVM_WASM_PROFILE_QUALIFIED",
                "law": law["identity"], "selection_id": selection["selection_id"],
                "selection_consumed": True, "selected_route": selection["route"],
                "selected_operations": selection["target_operations"], "commands": commands,
                "tool_versions": {"tinygrad": "0.14.0", "mlir": "18.1.3", "llvm": "18.1.3", "wabt": "1.0.34"},
                "stages": ["Tinygrad UOp.simplify", "typed candidate IR V2", "MLIR arith parse/verify",
                           "MLIR canonicalize", "MLIR convert-to-llvm", "mlir-translate LLVM IR",
                           "llvm-as", "opt InstCombine and verify-each", "llc wasm32", "wasm-ld",
                           "wasm-validate", "wasm2wat", "wat2wasm", "wasm-validate rebuilt"],
                "mlir_source_sha256": _sha(mlir_source.encode("ascii")),
                "mlir_before": before_structure, "mlir_after_canonicalize": after_structure,
                "mlir_llvm_dialect": lower_structure,
                "canonical_result_is_argument": expected_result["kind"] == "variable" and canonical_reduced,
                "canonical_result_matches_law": canonical_reduced,
                "function_type_preserved": signature is not None and llvm_signature,
                "llvm_result_is_argument": expected_result["kind"] == "variable" and llvm_returns_argument,
                "llvm_result_matches_law": llvm_returns_argument and not llvm_operation_remains,
                "selected_llvm_operation_remains": llvm_operation_remains,
                "wasm_object_input": "reassembled InstCombine output, not original unoptimized bitcode",
                "artifacts": artifacts,
                "wasm_operational_reverse": reverse,
                "wasm_binary_sections": {"source": source_sections, "roundtrip": rebuilt_sections,
                                          "differences": section_differences,
                                          "binary_identical": original_bytes == rebuilt_bytes,
                                          "source_module_sha256": _sha(original_bytes),
                                          "roundtrip_module_sha256": _sha(rebuilt_bytes),
                                          "core_sections_identical": [x for x in source_sections if x["id"] != 0] ==
                                                                     [x for x in rebuilt_sections if x["id"] != 0],
                                          "custom_sections_removed": [x["custom_name"] for x in source_sections
                                                                      if x["id"] == 0 and not any(y["id"] == 0 and y["custom_name"] == x["custom_name"]
                                                                                                  for y in rebuilt_sections)],
                                          "same_section_sequence": [(x["id"], x["custom_name"]) for x in source_sections] ==
                                                                   [(x["id"], x["custom_name"]) for x in rebuilt_sections]},
                "wasm_wat_roundtrip": {"valid": wat_valid, "binary_bytes_identical": original_bytes == rebuilt_bytes,
                                        "source_wasm_sha256": _sha(original_bytes),
                                        "roundtrip_wasm_sha256": _sha(rebuilt_bytes),
                                        "fidelity": "WAT reparse and validation; byte identity reported separately"},
                "execution_performed": False, "gpu_execution_performed": False}


def qualify_active_or_idempotence_from_ast(law: dict[str, Any], output_root: pathlib.Path) -> dict[str, Any]:
    """Bind the observed native OR rewrite to a BitVec theorem and Tinygrad source contract."""
    from .native_math_contracts import qualify_tinygrad_or_bitvec_contract
    source = law.get("source_expression", {})
    result = law.get("result_expression", {})
    expected_source = {"kind": "binary", "operator": "bit_or",
        "left": {"kind": "variable", "name": "x"},
        "right": {"kind": "variable", "name": "x"}}
    expected_result = {"kind": "variable", "name": "x"}
    domain = law.get("domain", {})
    required_range = [-(1 << 31), (1 << 31) - 1]
    if (source != expected_source or result != expected_result or domain.get("math") != "bitvector"
            or domain.get("width_bits") != 32 or domain.get("variable_range") != required_range):
        return {"status": "REFUSED_EXTRACTED_AST_OR_DOMAIN_MISMATCH", "runtime_conformance": "NOT_PROVEN"}
    native_contract = qualify_tinygrad_or_bitvec_contract(32)
    if native_contract.get("native_binding_status") != "SOURCE_OPERATION_MAPPING_ESTABLISHED":
        return {"status": "REFUSED_NATIVE_OPERATION_MAPPING_UNRESOLVED", "native_contract": native_contract,
                "runtime_conformance": "NOT_PROVEN"}
    source_text = """import Std

namespace ObsidiaCodex2GeneratedActiveLaws

theorem tinygrad_i32_or_idempotence_model (x : BitVec 32) : x ||| x = x := by
  exact BitVec.or_self

#print axioms tinygrad_i32_or_idempotence_model

end ObsidiaCodex2GeneratedActiveLaws
"""
    proof_path = output_root / "references" / "formal" / "IR_ACTIVE_OR_IDEMPOTENCE_FROM_NATIVE_AST.lean"
    proof_path.parent.mkdir(parents=True, exist_ok=True)
    proof_path.write_text(source_text, encoding="utf-8")
    lean = pathlib.Path(r"C:\Users\User\.elan\toolchains\leanprover--lean4---v4.36.0\bin\lean.exe")
    source_hash = hashlib.sha256(source_text.encode("utf-8")).hexdigest()
    try:
        completed = subprocess.run([str(lean), "-DwarningAsError=true", str(proof_path)],
                                   capture_output=True, text=True, timeout=60)
        timed_out = False
    except subprocess.TimeoutExpired as exc:
        completed = None
        timed_out = True
        stdout = exc.stdout.decode(errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr = exc.stderr.decode(errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
    if completed is not None:
        stdout, stderr = completed.stdout, completed.stderr
    theorem_match = re.search(r"tinygrad_i32_or_idempotence_model' depends on axioms: \[(.*?)\]", stdout)
    axioms = [] if not theorem_match or not theorem_match.group(1) else [x.strip() for x in theorem_match.group(1).split(",")]
    proof_pass = completed is not None and completed.returncode == 0 and "sorryAx" not in stdout + stderr
    return {"status": "BITVEC_MODEL_PROOF_AND_TINYGRAD_MAPPING_PASS" if proof_pass else
            "BITVEC_MODEL_PROOF_TIMEOUT" if timed_out else "BITVEC_MODEL_PROOF_FAILED",
        "source_ast_sha256": _sha(json.dumps(source, sort_keys=True, separators=(",", ":")).encode()),
        "proof_source": proof_path.relative_to(output_root).as_posix(),
        "proof_source_sha256": source_hash, "lean_version": "4.36.0",
        "lean_exit_code": completed.returncode if completed is not None else None,
        "theorem": "ObsidiaCodex2GeneratedActiveLaws.tinygrad_i32_or_idempotence_model",
        "axioms": axioms, "sorryAx_absent": completed is not None and "sorryAx" not in stdout + stderr,
        "native_contract": native_contract,
        "qualification_levels": ["Tinygrad Ops.OR maps to operator.or_ in pinned exec_alu source",
            "32-bit BitVec theorem proved", "UOp.simplify observed the rewrite", "MLIR/LLVM/WASM route separately validated"],
        "runtime_conformance": "NOT_PROVEN_BY_MATHEMATICAL_MODEL_OR_PYTHON_MAPPING"}


def _expression_operators(expression: dict[str, Any]) -> list[str]:
    operators: list[str] = []
    def walk(node: dict[str, Any]) -> None:
        kind = node.get("kind")
        if kind == "binary":
            operator = node.get("operator")
            if operator not in _ROUTE_OPERATIONS:
                raise ValueError("EXPRESSION_OPERATION_OUTSIDE_ROUTE:" + str(operator))
            if operator not in operators: operators.append(operator)
            walk(node["left"])
            walk(node["right"])
        elif kind == "variable":
            if not isinstance(node.get("name"), str): raise ValueError("EXPRESSION_VARIABLE_NAME_MISSING")
        elif kind == "constant":
            if type(node.get("value")) is not int: raise ValueError("EXPRESSION_CONSTANT_NOT_I32_INTEGER")
        else:
            raise ValueError("EXPRESSION_KIND_OUTSIDE_ROUTE:" + str(kind))
    walk(expression)
    return operators


def select_law_for_route(law: dict[str, Any], capability: dict[str, Any]) -> dict[str, Any]:
    """Select only when the exact registered domain and every stage support the law."""
    if law.get("status") != "NATIVE_REWRITE_RECORDED_CANDIDATE_IR_VALIDATED":
        return {"status": "REFUSED_LAW_NOT_VALIDATED_IN_CANDIDATE_IR", "law_identity": law.get("identity")}
    requirements = law.get("qualification_requirements", {})
    if requirements.get("mathematical_qualification") and law.get("mathematical_qualification", {}).get("status") != requirements["mathematical_qualification"]:
        return {"status": "REFUSED_MATHEMATICAL_QUALIFICATION_MISSING", "law_identity": law.get("identity")}
    domain = law.get("domain", {})
    try:
        expression_ops = _expression_operators(law.get("source_expression", {}))
    except ValueError as exc:
        return {"status": "REFUSED_RECURSIVE_EXPRESSION_CONTRACT", "law_identity": law.get("identity"),
                "reason": str(exc)}
    operator = law.get("source_expression", {}).get("operator")
    expected_ops = _ROUTE_OPERATIONS
    target_ops = capability.get("target_operations")
    target_map = capability.get("target_operation_map", expected_ops)
    expected_domain = ("bitvector" if any(op in {"bit_and", "bit_or", "bit_xor"}
                                           for op in expression_ops) else "integer")
    domain_range = domain.get("variable_range")
    accepted_range = capability.get("accepted_variable_range")
    range_contained = (type(domain_range) is list and type(accepted_range) is list and
        len(domain_range) == 2 and len(accepted_range) == 2 and
        accepted_range[0] <= domain_range[0] <= domain_range[1] <= accepted_range[1])
    unsupported = [op for op in expression_ops if target_map.get(op) != expected_ops.get(op)]
    if (domain.get("math") != expected_domain or domain.get("width_bits") != capability.get("width_bits")
            or not range_contained or operator not in expected_ops or target_ops != expected_ops.get(operator)
            or unsupported):
        return {"status": "REFUSED_TARGET_CONTRACT_INCOMPATIBLE", "law_identity": law.get("identity"),
                "operator": operator, "target_operations": target_ops,
                "unsupported_recursive_operations": unsupported}
    low, high = domain["variable_range"]
    width = domain["width_bits"]
    if not (-(1 << (width - 1)) <= low <= high <= (1 << (width - 1)) - 1):
        return {"status": "REFUSED_VALUE_DOMAIN_OUT_OF_RANGE", "law_identity": law.get("identity")}
    return {"status": "SELECTED_FOR_EXECUTABLE_ROUTE", "law_identity": law["identity"],
            "route": capability["route"], "target_operations": target_ops,
            "expression_target_operations": {op: expected_ops[op] for op in expression_ops},
            "variables": _expression_variable_names(law["source_expression"]),
            "source_candidate_ir_sha256": law["input_candidate_ir_sha256"],
            "result_candidate_ir_sha256": law["output_candidate_ir_sha256"],
            "selection_rule": "validated candidate graph; exact integer width/range; every stage operation supported"}


def build_automatic_law_reuse_campaign() -> dict[str, Any]:
    """Extract two native Tinygrad laws and reuse each through MLIR/LLVM/WASM."""
    import importlib.metadata
    tinygrad_version = importlib.metadata.version("tinygrad")
    if tinygrad_version != "0.14.0":
        return {"status": "TINYGRAD_VERSION_NOT_QUALIFIED", "observed_version": tinygrad_version}
    laws, graphs = _native_law_observations()
    formal_dir = pathlib.Path(__file__).resolve().parents[1] / "references" / "formal"
    lean_proof = qualify_laws_in_lean(laws, formal_dir / "IR_AUTOMATIC_LAW_REUSE_GENERATED_V1.lean")
    registry = {law["identity"]: law for law in laws}
    target_capability = {"route": "TINYGRAD_IR_MLIR_LLVM_WASM", "width_bits": 32,
                         "accepted_variable_range": [-(1 << 31), (1 << 31) - 1],
                         "target_operations": {"mlir": "arith.addi", "llvm": "llvm.add", "wasm": "i32.add"},
                         "versions": {"mlir": "18.1.3", "llvm": "18.1.3", "wabt": "1.0.34"}}
    capabilities = {operator: {**target_capability, "target_operations": operations}
                    for operator, operations in _ROUTE_OPERATIONS.items()}
    active_or = next((law for law in laws if law.get("identity") == "tinygrad_i32_or_idempotence"), None)
    if active_or is not None:
        active_or["mathematical_qualification"] = qualify_active_or_idempotence_from_ast(
            active_or, pathlib.Path(__file__).resolve().parents[1])
        active_or["qualification_requirements"] = {
            "mathematical_qualification": "BITVEC_MODEL_PROOF_AND_TINYGRAD_MAPPING_PASS"}
    selected = []
    selection_attempts = []
    for law in registry.values():
        operator = law["source_expression"].get("operator")
        result = select_law_for_route(law, capabilities.get(operator, target_capability))
        selection_attempts.append(result)
        if result.get("status") == "SELECTED_FOR_EXECUTABLE_ROUTE":
            result["selection_id"] = "selection:" + law["identity"] + ":wasm32"
            selected.append(result)
    if len(selected) != len(registry):
        raise RuntimeError("REGISTERED_LAW_NOT_SELECTED_FOR_PIPELINE")
    profiles = []
    graph_pairs_by_law = {pair["law"]: pair for pair in graphs}
    for index, selection in enumerate(selected):
        law = registry[selection["law_identity"]]
        profile = _run_one_law(law, index, selection,
                               pathlib.Path(__file__).resolve().parents[1] / "artifacts" / "industrial_law_reuse",
                               graph_pairs_by_law[law["identity"]])
        profile["selection_id"] = selection["selection_id"]
        profile["selected_route"] = selection["route"]
        profiles.append(profile)
    classes: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
    for law in laws:
        for role, expr in (("source", law["source_expression"]), ("result", law["result_expression"])):
            try: key = (law["domain"]["math"], "POLYNOMIAL", _poly_normal_form(expr))
            except ValueError: key = (law["domain"]["math"], "STRUCTURAL", json.dumps(_strip_expr_metadata(expr), sort_keys=True))
            classes.setdefault(key, []).append({"law": law["identity"], "role": role, "expression": expr})
    equivalence_classes = [{"domain": "Z[x]", "normal_form": [list(term) for term in key], "members": members,
                            "proof_status": "LEAN_THEOREM_GENERATED_FROM_CANDIDATE_IR" if lean_proof["status"] == "GENERATED_RUNTIME_AST_LEAN_PROOFS_PASS" else "NORMAL_FORM_COMPUTED_NOT_FORMALLY_QUALIFIED"}
                           for key, members in sorted(classes.items())]
    return {"schema": "OBSIDIA_AUTOMATIC_LAW_REUSE_CAMPAIGN_V1",
            "status": "MULTI_LAW_MULTISTAGE_NATIVE_REUSE_QUALIFIED" if lean_proof["status"] == "GENERATED_RUNTIME_AST_LEAN_PROOFS_PASS" else "NATIVE_REUSE_QUALIFIED_LEAN_PROOF_UNAVAILABLE",
            "tinygrad_version": tinygrad_version,
            "law_registry": list(registry.values()), "native_graph_and_candidate_ir_pairs": graphs,
            "target_capabilities": capabilities,
            "selection_attempts": selection_attempts,
            "automatic_selection": selected, "target_profiles": profiles,
            "equivalence_classes": equivalence_classes, "lean_proof": lean_proof,
            "law_count": len(laws), "profile_count": len(profiles),
            "selection_count": len(selected), "selection_profiles_consumed": sum(bool(p.get("selection_consumed")) for p in profiles),
            "transformations": {"TINYGRAD_TO_IR": "CANDIDATE_TYPED_GRAPH_VALIDATED",
                                "IR_TO_MLIR": "COMMON_TYPED_EXPRESSION_EMITTER_FOR_ADD_MUL_AND_OR_XOR_CONST_VAR",
                                "MLIR_TO_LLVM": "NATIVE_DIALECT_CONVERSION_AND_TRANSLATION",
                                "LLVM_TO_WASM": "NATIVE_LLC_LINK_AND_WABT_VALIDATION"},
            "limits": ["six bounded laws observed in Tinygrad 0.14.0, width 32, variable range [-100,100]",
                       "candidate IR mapping leaves BUFFER and STACK native operations unqualified",
                       "no arbitrary UOp program lowering; only the declared closed expression fragment",
                       "no behavior execution; structural and verifier contracts only",
                       "no universal Tinygrad/MLIR/LLVM/WASM semantic equivalence claimed"],
            "authority": {"execution_authorized": False, "canonical_adoption": False}}
