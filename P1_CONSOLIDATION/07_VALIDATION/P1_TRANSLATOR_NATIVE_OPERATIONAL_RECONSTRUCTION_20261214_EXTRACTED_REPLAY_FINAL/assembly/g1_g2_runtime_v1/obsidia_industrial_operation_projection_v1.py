"""Bounded candidate bindings over native MLIR and WABT textual projections.

The source is first parsed/verified and printed by the vendor tool. These
extractors consume only the resulting generic MLIR printer / WABT disassembly;
they do not parse source languages or execute modules. Mappings are candidates.
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from obsidia_ir_l2_v1 import IR_SOURCE_SPEC_SHA256, IR_TOKENS


class NativeProjectionError(ValueError):
    pass


_MLIR_OP = re.compile(r'^\s*(?P<results>(?:%[-\w.$#]+(?:\s*,\s*%[-\w.$#]+)*\s*=\s*)?)"(?P<name>[\w.]+)"')
_SSA = re.compile(r'%[-\w.$#]+')
_MLIR_TOKEN = {
    "arith.constant": "VALUE", "func.call": "CALL", "func.call_indirect": "CALL",
    "func.return": "RETURN", "llvm.call": "CALL", "llvm.return": "RETURN",
    "cf.br": "FLOW", "cf.cond_br": "COND", "cf.switch": "COND",
    "scf.for": "LOOP", "scf.while": "LOOP", "scf.parallel": "LOOP",
    "memref.load": "READ", "memref.store": "WRITE",
    "llvm.load": "READ", "llvm.store": "WRITE",
}


def _seal(body: dict[str, Any]) -> dict[str, Any]:
    body["projection_sha256"] = hashlib.sha256(json.dumps(body, sort_keys=True,
        separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()
    return body


def project_mlir_generic_operation_text(text: str, *, source_ref: str) -> dict[str, Any]:
    if type(text) is not str or len(text.encode("utf-8")) > 2_000_000 or "\0" in text:
        raise NativeProjectionError("MLIR_NATIVE_PRINT_LIMIT")
    if type(source_ref) is not str or not source_ref.strip():
        raise NativeProjectionError("MLIR_SOURCE_REF_INVALID")
    operations: list[dict[str, Any]] = []
    nodes: list[dict[str, Any]] = []
    relations: list[dict[str, Any]] = []
    definitions: dict[str, str] = {}
    for line_no, line in enumerate(text.splitlines(), 1):
        match = _MLIR_OP.match(line)
        if not match:
            continue
        names = _SSA.findall(match.group("results"))
        op_id = f"mlir-op:{len(operations)}"
        op_name = match.group("name")
        # Operands are read only from the first generic operand list. Attributes
        # and type signatures are retained verbatim and never mistaken for uses.
        tail = line[match.end():]
        operand_text = ""
        if tail.startswith("("):
            depth = 0
            for index, char in enumerate(tail):
                if char == "(": depth += 1
                elif char == ")":
                    depth -= 1
                    if depth == 0:
                        operand_text = tail[1:index]
                        break
        operands = _SSA.findall(operand_text)
        row = {"native_id": op_id, "native_operation": op_name,
            "native_line": line[:8192], "printer_line": line_no,
            "native_results": names, "native_operands": operands,
            "mapping_status": "CANDIDATE_TOKEN_MAPPING" if op_name in _MLIR_TOKEN else "NATIVE_ONLY_UNMAPPED"}
        operations.append(row)
        for result in names:
            definitions[result] = op_id
            nodes.append({"node_id": f"irn_{len(nodes)}", "primitive": "VALUE",
                "payload": {"native_value": result, "defining_operation": op_id,
                    "native_operation": op_name}, "source_ref": f"{source_ref}#line:{line_no}",
                "epistemic_status": "NATIVE_MLIR_PRINTER_STRUCTURE_STATIC",
                "execution_performed": False})
        token = _MLIR_TOKEN.get(op_name)
        if token:
            nodes.append({"node_id": f"irn_{len(nodes)}", "primitive": token,
                "payload": {"native_operation_id": op_id, "native_operation": op_name,
                    "native_line": line[:8192], "executed": False,
                    "mutation_executed": False if token == "WRITE" else None},
                "source_ref": f"{source_ref}#line:{line_no}",
                "epistemic_status": "CANDIDATE_BINDING_FROM_NATIVE_MLIR_OPERATION",
                "execution_performed": False})
        for operand in operands:
            if operand in definitions:
                relations.append({"from_native_id": op_id, "to_native_id": definitions[operand],
                    "relation": "MLIR_NATIVE_RESULT_OPERAND_REFERENCE", "canonical": False,
                    "causal": False, "operand": operand})
    if not operations:
        raise NativeProjectionError("MLIR_GENERIC_OPERATION_STRUCTURE_NOT_FOUND")
    counts = {token: sum(node["primitive"] == token for node in nodes) for token in IR_TOKENS}
    return _seal({"schema": "P1_MLIR_OPERATION_PROJECTION_CANDIDATE_V1",
        "contract_status": "CANDIDATE_BINDING_NOT_HISTORICAL_GRAPH_CANON",
        "source_ir_spec_sha256": IR_SOURCE_SPEC_SHA256, "ir_alphabet": sorted(IR_TOKENS),
        "source_representation": "MLIR_GENERIC_OPERATION_TEXT", "source_ref": source_ref,
        "source_sha256": hashlib.sha256(text.encode()).hexdigest(),
        "native_operation_count": len(operations), "native_operations": operations,
        "relationships": relations, "nodes": nodes, "primitive_counts": counts,
        "unrepresented_primitives": [token for token, count in counts.items() if not count],
        "native_printer_text_preserved": text, "source_executed": False,
        "authority": {"decision_authority": "KX108_ONLY", "allowed_to_decide": False,
            "allowed_to_act": False, "execution_authorized": False, "readonly": True},
        "unknowns": ["NATIVE_PRINTER_LINES_ARE_NOT_RUNTIME_OBSERVATIONS",
            "UNMAPPED_DIALECT_OPERATIONS_RETAINED_WITHOUT_TOKEN_MAPPING",
            "CANDIDATE_MAPPINGS_REQUIRE_CONTRACT_QUALIFICATION", "NO_CAUSALITY_CLAIM"]})


_WASM_FUNCTION = re.compile(r"^\s*[0-9a-fA-F]+\s+func\[(\d+)\](?:\s+<([^>]+)>)?:\s*$")
_WASM_INSTRUCTION = re.compile(
    r"^\s*[0-9a-fA-F]+:\s+((?:[0-9a-fA-F]{2}\s+)+)\|\s*([a-z][a-z0-9_.]*)\s*(.*?)\s*$")
_WASM_TOKEN = {"call": "CALL", "call_indirect": "CALL", "return": "RETURN",
    "br": "FLOW", "br_table": "FLOW", "br_if": "COND", "if": "COND",
    "loop": "LOOP", "i32.load": "READ", "i64.load": "READ", "f32.load": "READ",
    "f64.load": "READ", "i32.store": "WRITE", "i64.store": "WRITE",
    "f32.store": "WRITE", "f64.store": "WRITE"}


def project_wabt_disassembly(text: str, *, source_ref: str) -> dict[str, Any]:
    if type(text) is not str or len(text.encode("utf-8")) > 2_000_000 or "\0" in text:
        raise NativeProjectionError("WASM_NATIVE_DISASSEMBLY_LIMIT")
    functions: list[dict[str, Any]] = []
    instructions: list[dict[str, Any]] = []
    nodes: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for line_no, line in enumerate(text.splitlines(), 1):
        function_match = _WASM_FUNCTION.match(line)
        if function_match:
            current = {"native_id": f"wasm-func:{function_match.group(1)}",
                "index": int(function_match.group(1)), "native_name": function_match.group(2)}
            functions.append(current)
            continue
        match = _WASM_INSTRUCTION.match(line)
        if not match or current is None:
            continue
        machine_bytes = match.group(1).split()
        mnemonic, immediate = match.group(2), match.group(3)
        native_id = f"{current['native_id']}:inst:{len(instructions)}"
        row = {"native_id": native_id, "function_id": current["native_id"],
            "machine_bytes": machine_bytes, "native_opcode": mnemonic,
            "native_immediate": immediate, "disassembly_line": line[:4096],
            "printer_line": line_no, "executed": False}
        instructions.append(row)
        token = _WASM_TOKEN.get(mnemonic)
        if token:
            nodes.append({"node_id": f"irn_{len(nodes)}", "primitive": token,
                "payload": {"native_instruction_id": native_id, "function_id": current["native_id"],
                    "opcode": mnemonic, "immediate": immediate, "executed": False,
                    "mutation_executed": False if token == "WRITE" else None},
                "source_ref": f"{source_ref}#line:{line_no}",
                "epistemic_status": "CANDIDATE_BINDING_FROM_WABT_DISASSEMBLY",
                "execution_performed": False})
        if mnemonic.endswith(".const") or mnemonic.startswith(("local.", "global.")):
            nodes.append({"node_id": f"irn_{len(nodes)}", "primitive": "VALUE",
                "payload": {"native_instruction_id": native_id, "opcode": mnemonic,
                    "immediate": immediate}, "source_ref": f"{source_ref}#line:{line_no}",
                "epistemic_status": "NATIVE_WASM_INSTRUCTION_STATIC",
                "execution_performed": False})
    if not functions or not instructions:
        raise NativeProjectionError("WASM_FUNCTION_DISASSEMBLY_STRUCTURE_NOT_FOUND")
    counts = {token: sum(node["primitive"] == token for node in nodes) for token in IR_TOKENS}
    return _seal({"schema": "P1_WASM_OPERATION_PROJECTION_CANDIDATE_V1",
        "contract_status": "CANDIDATE_BINDING_NOT_HISTORICAL_GRAPH_CANON",
        "source_ir_spec_sha256": IR_SOURCE_SPEC_SHA256, "ir_alphabet": sorted(IR_TOKENS),
        "source_representation": "WASM_NATIVE_DISASSEMBLY", "source_ref": source_ref,
        "source_sha256": hashlib.sha256(text.encode()).hexdigest(), "functions": functions,
        "instructions": instructions, "nodes": nodes, "primitive_counts": counts,
        "unrepresented_primitives": [token for token, count in counts.items() if not count],
        "native_disassembly_preserved": text, "module_instantiated": False, "code_executed": False,
        "authority": {"decision_authority": "KX108_ONLY", "allowed_to_decide": False,
            "allowed_to_act": False, "execution_authorized": False, "readonly": True},
        "unknowns": ["STATIC_DISASSEMBLY_DOES_NOT_ESTABLISH_DYNAMIC_EXECUTION",
            "WABT_TEXT_IS_A_NATIVE_PROJECTION_NOT_A_CAUSAL_TRACE",
            "CANDIDATE_OPCODE_BINDINGS_REQUIRE_CONTRACT_QUALIFICATION", "NO_CAUSALITY_CLAIM"]})
