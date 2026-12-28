"""LLVM C API based, read-only structural projection for P1.

This consumes LLVM's own module parser and iterators.  It does not interpret
the LLVM text with regular expressions and never executes a module.  Its
primitive mapping is explicitly a P1 candidate binding, not a historical IR
graph contract.
"""
from __future__ import annotations

import ctypes
import ctypes.util
import hashlib
import json
from typing import Any

from obsidia_ir_l2_v1 import IR_SOURCE_SPEC_SHA256, IR_TOKENS


class LLVMNativeBindingError(ValueError):
    pass


def native_diagnostic_to_ir_error(diagnostic: str, *, source_ref: str, producer: str) -> dict[str, Any]:
    """Project a captured tool diagnostic as a candidate ERROR record."""
    if type(diagnostic) is not str or not diagnostic.strip() or len(diagnostic) > 4096:
        raise LLVMNativeBindingError("NATIVE_DIAGNOSTIC_INVALID")
    if type(source_ref) is not str or not source_ref.strip() or type(producer) is not str or not producer.strip():
        raise LLVMNativeBindingError("NATIVE_DIAGNOSTIC_PROVENANCE_INVALID")
    body = {"schema":"P1_NATIVE_DIAGNOSTIC_ERROR_CANDIDATE_V1",
        "source_ir_spec_sha256":IR_SOURCE_SPEC_SHA256,"ir_alphabet":sorted(IR_TOKENS),
        "node":{"node_id":"irn_error_0","primitive":"ERROR","payload":{
            "producer":producer,"diagnostic_text":diagnostic,"diagnostic_sha256":hashlib.sha256(diagnostic.encode()).hexdigest()},
            "source_ref":source_ref,"epistemic_status":"NATIVE_TOOL_DIAGNOSTIC_CAPTURED",
            "execution_performed":False},
        "contract_status":"CANDIDATE_DIAGNOSTIC_BINDING_NOT_CANONICAL_VERDICT",
        "authority":{"decision_authority":"KX108_ONLY","allowed_to_decide":False,
            "allowed_to_act":False,"execution_authorized":False,"readonly":True},
        "unknowns":["DIAGNOSTIC_DOES_NOT_ESTABLISH_CAUSALITY_OR_KX108_VERDICT",
            "LOCAL_TOOL_OUTPUT_IS_NOT_AN_INDEPENDENT_ATTESTATION"]}
    body["projection_sha256"] = hashlib.sha256(json.dumps(body,sort_keys=True,
        separators=(",",":"),ensure_ascii=False).encode()).hexdigest()
    return body


def find_llvm_c_api_library() -> str | None:
    for name in ("LLVM-21", "LLVM-20", "LLVM-19", "LLVM-18", "LLVM-17", "LLVM-16", "LLVM"):
        candidate = ctypes.util.find_library(name)
        if candidate:
            return candidate
    return None


def _bind(lib: Any, name: str, restype: Any, argtypes: list[Any]) -> Any:
    fn = getattr(lib, name)
    fn.restype = restype
    fn.argtypes = argtypes
    return fn


def project_llvm_ir_text(text: str, *, source_ref: str) -> dict[str, Any]:
    if type(text) is not str or len(text.encode("utf-8")) > 2_000_000 or "\0" in text:
        raise LLVMNativeBindingError("LLVM_C_API_INPUT_LIMIT")
    if type(source_ref) is not str or not source_ref.strip() or len(source_ref) > 1024:
        raise LLVMNativeBindingError("LLVM_C_API_SOURCE_REF_INVALID")
    library = find_llvm_c_api_library()
    if not library:
        raise LLVMNativeBindingError("LLVM_C_API_LIBRARY_UNAVAILABLE")

    p = ctypes.c_void_p
    z = ctypes.c_size_t
    lib = ctypes.CDLL(library)
    context_create = _bind(lib, "LLVMContextCreate", p, [])
    context_dispose = _bind(lib, "LLVMContextDispose", None, [p])
    buffer_create = _bind(lib, "LLVMCreateMemoryBufferWithMemoryRangeCopy", p,
                          [ctypes.c_char_p, z, ctypes.c_char_p])
    parse = _bind(lib, "LLVMParseIRInContext", ctypes.c_int,
                  [p, p, ctypes.POINTER(p), ctypes.POINTER(p)])
    verify_module = _bind(lib, "LLVMVerifyModule", ctypes.c_int,
                  [p, ctypes.c_int, ctypes.POINTER(p)])
    dispose_module = _bind(lib, "LLVMDisposeModule", None, [p])
    dispose_message = _bind(lib, "LLVMDisposeMessage", None, [p])
    first_fn = _bind(lib, "LLVMGetFirstFunction", p, [p])
    next_fn = _bind(lib, "LLVMGetNextFunction", p, [p])
    first_arg = _bind(lib, "LLVMGetFirstParam", p, [p])
    next_arg = _bind(lib, "LLVMGetNextParam", p, [p])
    first_block = _bind(lib, "LLVMGetFirstBasicBlock", p, [p])
    next_block = _bind(lib, "LLVMGetNextBasicBlock", p, [p])
    first_inst = _bind(lib, "LLVMGetFirstInstruction", p, [p])
    next_inst = _bind(lib, "LLVMGetNextInstruction", p, [p])
    num_operands = _bind(lib, "LLVMGetNumOperands", ctypes.c_int, [p])
    get_operand = _bind(lib, "LLVMGetOperand", p, [p, ctypes.c_uint])
    type_of = _bind(lib, "LLVMTypeOf", p, [p])
    type_kind = _bind(lib, "LLVMGetTypeKind", ctypes.c_int, [p])
    print_type = _bind(lib, "LLVMPrintTypeToString", p, [p])
    print_value = _bind(lib, "LLVMPrintValueToString", p, [p])
    get_opcode = _bind(lib, "LLVMGetInstructionOpcode", ctypes.c_int, [p])
    value_kind = _bind(lib, "LLVMGetValueKind", ctypes.c_int, [p])
    get_name = _bind(lib, "LLVMGetValueName2", p, [p, ctypes.POINTER(z)])
    block_name = _bind(lib, "LLVMGetBasicBlockName", ctypes.c_char_p, [p])
    successor_count = _bind(lib, "LLVMGetNumSuccessors", ctypes.c_uint, [p])
    successor = _bind(lib, "LLVMGetSuccessor", p, [p, ctypes.c_uint])
    first_global = _bind(lib, "LLVMGetFirstGlobal", p, [p])
    next_global = _bind(lib, "LLVMGetNextGlobal", p, [p])
    initializer = _bind(lib, "LLVMGetInitializer", p, [p])

    predicate_names = (
        "CallInst", "InvokeInst", "CallBrInst", "ReturnInst", "BranchInst",
        "SwitchInst", "IndirectBrInst", "LoadInst", "StoreInst", "Argument",
        "ConstantInt", "ConstantFP", "Function", "GlobalVariable",
        "CatchSwitchInst", "CatchReturnInst", "CleanupReturnInst",
    )
    predicates = {}
    for name in predicate_names:
        try:
            predicates[name] = _bind(lib, "LLVMIsA" + name, p, [p])
        except AttributeError:
            continue

    def key(value: Any) -> int:
        return int(value or 0)

    def text_from_cstring(value: Any) -> str:
        return ctypes.string_at(value).decode("utf-8", "replace") if value else ""

    def name_of(value: Any) -> str:
        length = z(0)
        ptr = get_name(value, ctypes.byref(length))
        return ctypes.string_at(ptr, length.value).decode("utf-8", "replace") if ptr and length.value else ""

    def render(fn: Any, value: Any) -> str:
        ptr = fn(value)
        if not ptr:
            return ""
        try:
            return ctypes.string_at(ptr).decode("utf-8", "replace")
        finally:
            dispose_message(ptr)

    def type_name(value: Any) -> str | None:
        try:
            return render(print_type, type_of(value))
        except Exception:
            return None

    context = context_create()
    module = p()
    message = p()
    raw = text.encode("utf-8")
    try:
        memory = buffer_create(raw, len(raw), b"p1-lab-llvm-ir")
        parse_status = parse(context, memory, ctypes.byref(module), ctypes.byref(message))
        if parse_status:
            diagnostic = text_from_cstring(message)[:1200]
            if message:
                dispose_message(message)
            raise LLVMNativeBindingError("LLVM_NATIVE_PARSE_REFUSED:" + diagnostic)
        verify_message=p()
        # LLVMReturnStatusAction=2: request the native verifier diagnostic and
        # return; never select the aborting verifier mode in this runtime.
        verify_status=verify_module(module,2,ctypes.byref(verify_message))
        if verify_status:
            diagnostic=text_from_cstring(verify_message)[:1200]
            if verify_message: dispose_message(verify_message)
            raise LLVMNativeBindingError("LLVM_NATIVE_VERIFY_REFUSED:"+diagnostic)
        if verify_message: dispose_message(verify_message)

        functions: list[dict[str, Any]] = []
        blocks: list[dict[str, Any]] = []
        instructions: list[dict[str, Any]] = []
        values: list[dict[str, Any]] = []
        globals_: list[dict[str, Any]] = []
        relations: list[dict[str, Any]] = []
        ir_nodes: list[dict[str, Any]] = []
        fn_ids: dict[int, str] = {}
        block_ids: dict[int, str] = {}
        value_ids: dict[int, str] = {}

        def add_primitive(token: str, payload: dict[str, Any], source_suffix: str) -> str:
            if token not in IR_TOKENS:
                raise LLVMNativeBindingError("IR_HISTORICAL_TOKEN_MISMATCH")
            if len(ir_nodes) >= 16000:
                raise LLVMNativeBindingError("LLVM_C_API_NODE_LIMIT")
            node_id = f"irn_{len(ir_nodes)}"
            ir_nodes.append({"node_id": node_id, "sequence": len(ir_nodes), "primitive": token,
                "payload": payload, "source_ref": source_ref + "#" + source_suffix,
                "epistemic_status": "NATIVE_LLVM_STRUCTURE_PARSED_STATICALLY",
                "execution_performed": False})
            return node_id

        # Pre-register every native identity before emitting any edge. LLVM
        # blocks commonly branch forward and SSA operands can refer to values
        # defined later (for example PHI nodes and loop back-edges).
        function_ptrs: list[Any] = []
        function = first_fn(module)
        while function:
            function_ptrs.append(function)
            function = next_fn(function)
        for function_index, function in enumerate(function_ptrs):
            fname = name_of(function) or "<anonymous>"
            fn_ids[key(function)] = f"fn:{function_index}:{fname}"
            argument = first_arg(function)
            arg_index = 0
            while argument:
                value_ids[key(argument)] = f"{fn_ids[key(function)]}:arg:{arg_index}"
                arg_index += 1
                argument = next_arg(argument)
            block = first_block(function)
            block_index = 0
            while block:
                bid = f"{fn_ids[key(function)]}:bb:{block_index}"
                block_ids[key(block)] = bid
                instruction = first_inst(block)
                instruction_index = 0
                while instruction:
                    iid = f"{bid}:inst:{instruction_index}"
                    if type_name(instruction) != "void":
                        value_ids[key(instruction)] = iid
                    instruction_index += 1
                    instruction = next_inst(instruction)
                block_index += 1
                block = next_block(block)

        function = first_fn(module)
        while function:
            fname = name_of(function) or "<anonymous>"
            fid = fn_ids[key(function)]
            blocks_for_function = bool(first_block(function))
            functions.append({"native_id": fid, "native_name": fname,
                "native_value_kind": int(value_kind(function)), "native_type": type_name(function),
                "declaration": not blocks_for_function})
            argument = first_arg(function)
            arg_index = 0
            while argument:
                aid = f"{fid}:arg:{arg_index}"
                value_ids[key(argument)] = aid
                atype = type_name(argument)
                values.append({"native_id": aid, "native_class": "ARGUMENT", "native_name": name_of(argument),
                    "native_value_kind": int(value_kind(argument)), "native_type": atype,
                    "function_id": fid, "argument_index": arg_index})
                add_primitive("VALUE", {"native_value_id": aid, "value_class": "FUNCTION_ARGUMENT",
                    "native_type": atype, "native_name": name_of(argument)}, aid)
                arg_index += 1
                argument = next_arg(argument)

            block = first_block(function)
            block_index = 0
            while block:
                bid = f"{fid}:bb:{block_index}"
                block_ids[key(block)] = bid
                bname = text_from_cstring(block_name(block))
                blocks.append({"native_id": bid, "native_name": bname, "native_index": block_index,
                    "function_id": fid, "label_is_numeric_or_unnamed": not bool(bname)})
                add_primitive("FLOW", {"native_block_id": bid, "function_id": fid,
                    "native_name": bname, "block_index": block_index, "executed": False}, bid)
                instruction = first_inst(block)
                instruction_index = 0
                while instruction:
                    iid = f"{bid}:inst:{instruction_index}"
                    opcode = int(get_opcode(instruction))
                    printed = render(print_value, instruction).strip()
                    itype = type_name(instruction)
                    row = {"native_id": iid, "native_opcode_enum": opcode,
                        "native_text": printed[:8192], "native_type": itype, "block_id": bid,
                        "function_id": fid, "operand_ids": [], "successor_block_ids": []}
                    if itype != "void":
                        value_ids[key(instruction)] = iid
                        values.append({"native_id": iid, "native_class": "INSTRUCTION_RESULT",
                            "native_name": name_of(instruction), "native_value_kind": int(value_kind(instruction)),
                            "native_type": itype, "instruction_id": iid})
                        row["ir_value_node_id"] = add_primitive("VALUE", {
                            "native_value_id": iid, "value_class": "INSTRUCTION_RESULT",
                            "native_type": itype, "native_name": name_of(instruction)}, iid)
                    for operand_index in range(max(0, int(num_operands(instruction)))):
                        operand = get_operand(instruction, operand_index)
                        operand_key = key(operand)
                        if operand_key in block_ids:
                            operand_class, native_id = "BASIC_BLOCK", block_ids[operand_key]
                        elif operand_key in value_ids:
                            operand_class, native_id = "SSA_VALUE", value_ids[operand_key]
                        elif predicates.get("Argument") and predicates["Argument"](operand):
                            operand_class, native_id = "ARGUMENT", value_ids.get(operand_key)
                        elif predicates.get("ConstantInt") and predicates["ConstantInt"](operand):
                            operand_class, native_id = "CONSTANT_INTEGER", None
                        elif predicates.get("ConstantFP") and predicates["ConstantFP"](operand):
                            operand_class, native_id = "CONSTANT_FLOAT", None
                        elif predicates.get("Function") and predicates["Function"](operand):
                            operand_class, native_id = "FUNCTION", fn_ids.get(operand_key)
                        elif predicates.get("GlobalVariable") and predicates["GlobalVariable"](operand):
                            operand_class, native_id = "GLOBAL_VARIABLE", None
                        else:
                            operand_class, native_id = "OTHER_NATIVE_VALUE", None
                        operand_row = {"index": operand_index, "native_class": operand_class,
                            "native_id": native_id, "native_value_kind": int(value_kind(operand)),
                            "native_type": None if operand_class == "BASIC_BLOCK" else type_name(operand)}
                        if operand_class in {"CONSTANT_INTEGER", "CONSTANT_FLOAT", "OTHER_NATIVE_VALUE", "GLOBAL_VARIABLE"}:
                            operand_row["native_text"] = render(print_value, operand)[:2048]
                        row["operand_ids"].append(operand_row)
                        if native_id and operand_class in {"SSA_VALUE", "ARGUMENT"}:
                            relations.append({"from_native_id": iid, "to_native_id": native_id,
                                "relation": "LLVM_OPERAND_USES_VALUE", "canonical": False, "causal": False})

                    mapped = None
                    for predicate in ("CallInst", "InvokeInst", "CallBrInst"):
                        if predicates.get(predicate) and predicates[predicate](instruction):
                            mapped = "CALL"
                            break
                    if mapped is None and predicates["ReturnInst"](instruction): mapped = "RETURN"
                    if mapped is None and predicates["LoadInst"](instruction): mapped = "READ"
                    if mapped is None and predicates["StoreInst"](instruction): mapped = "WRITE"
                    is_branch = bool(predicates["BranchInst"](instruction))
                    is_switch = bool(predicates["SwitchInst"](instruction))
                    is_indirect = bool(predicates["IndirectBrInst"](instruction))
                    successor_predicates=("InvokeInst","CallBrInst","CatchSwitchInst",
                        "CatchReturnInst","CleanupReturnInst")
                    exceptional_successor=any(predicates.get(name) and predicates[name](instruction)
                        for name in successor_predicates)
                    successors = []
                    if is_branch or is_switch or is_indirect or exceptional_successor:
                        for succ_index in range(int(successor_count(instruction))):
                            succ = block_ids.get(key(successor(instruction, succ_index)))
                            successors.append(succ)
                            relations.append({"from_native_id": bid, "to_native_id": succ,
                                "via_instruction": iid, "relation": "LLVM_CFG_SUCCESSOR",
                                "canonical": False, "causal": False,
                                "native_terminator_class":"EXCEPTION_OR_INDIRECT_CONTROL" if exceptional_successor else "DIRECT_CONTROL",
                                "successor_index":succ_index})
                            row.setdefault("ir_flow_node_ids", []).append(add_primitive("FLOW", {
                                "from_block_id": bid, "to_block_id": succ, "instruction_id": iid,
                                "successor_index": succ_index, "executed": False}, f"{iid}:succ:{succ_index}"))
                    row["successor_block_ids"] = successors
                    if mapped is None and (is_switch or (is_branch and len(successors) > 1)):
                        mapped = "COND"
                    elif mapped is None and (is_branch or is_indirect or successors):
                        mapped = "FLOW"
                    if mapped:
                        payload = {"native_instruction_id": iid, "native_opcode_enum": opcode,
                            "native_instruction_text": printed[:8192], "native_type": itype,
                            "function_id": fid, "block_id": bid, "successors": successors,
                            "executed": False, "mutation_executed": False if mapped == "WRITE" else None}
                        row["ir_operation_node_id"] = add_primitive(mapped, payload, iid)
                    else:
                        row["ir_mapping_status"] = "NATIVE_OPERATION_RETAINED_NOT_MAPPED_TO_IR_TOKEN"
                    relations.append({"from_native_id": bid, "to_native_id": iid,
                        "relation": "LLVM_BLOCK_CONTAINS_INSTRUCTION", "canonical": False, "causal": False})
                    instructions.append(row)
                    instruction_index += 1
                    instruction = next_inst(instruction)
                block_index += 1
                block = next_block(block)
            function = next_fn(function)

        global_value = first_global(module)
        global_index = 0
        while global_value:
            gid = f"global:{global_index}:{name_of(global_value) or '<anonymous>'}"
            init = initializer(global_value)
            globals_.append({"native_id": gid, "native_name": name_of(global_value),
                "native_type": type_name(global_value),
                "initializer_native_text": render(print_value, init)[:2048] if init else None,
                "runtime_state_observed": False})
            add_primitive("STATE", {"native_global_id": gid, "native_type": type_name(global_value),
                "initializer_declared": bool(init), "runtime_state_observed": False}, gid)
            global_index += 1
            global_value = next_global(global_value)

        adjacency = {row["native_id"]: [] for row in blocks}
        for relation in relations:
            if relation["relation"] == "LLVM_CFG_SUCCESSOR" and relation["to_native_id"] in adjacency:
                adjacency[relation["from_native_id"]].append(relation["to_native_id"])
        index = 0
        stack: list[str] = []
        on_stack: set[str] = set()
        indices: dict[str, int] = {}
        lowlinks: dict[str, int] = {}
        cycles: list[list[str]] = []
        def visit(node: str) -> None:
            nonlocal index
            indices[node] = lowlinks[node] = index
            index += 1
            stack.append(node)
            on_stack.add(node)
            for dest in adjacency.get(node, []):
                if dest not in indices:
                    visit(dest)
                    lowlinks[node] = min(lowlinks[node], lowlinks[dest])
                elif dest in on_stack:
                    lowlinks[node] = min(lowlinks[node], indices[dest])
            if lowlinks[node] == indices[node]:
                component = []
                while True:
                    dest = stack.pop()
                    on_stack.remove(dest)
                    component.append(dest)
                    if dest == node: break
                if len(component) > 1 or node in adjacency.get(node, []):
                    cycles.append(sorted(component))
        for block_id in adjacency:
            if block_id not in indices: visit(block_id)
        for cycle_index, component in enumerate(cycles):
            add_primitive("LOOP", {"structure": "LLVM_CFG_STRONGLY_CONNECTED_COMPONENT",
                "block_ids": component, "dynamic_iterations_observed": False}, f"loop-scc:{cycle_index}")

        tokens = ("VALUE", "STATE", "READ", "WRITE", "FLOW", "COND", "LOOP",
                  "CALL", "RETURN", "EVENT", "TIME", "ERROR")
        counts = {token: sum(node["primitive"] == token for node in ir_nodes) for token in tokens}
        body = {"schema": "P1_IR_OPERATION_PROJECTION_CANDIDATE_V2",
            "contract_status": "CANDIDATE_BINDING_NOT_HISTORICAL_GRAPH_CANON",
            "source_ir_spec_sha256": IR_SOURCE_SPEC_SHA256, "ir_alphabet": sorted(IR_TOKENS),
            "source_representation": "LLVM_IR_TEXT", "source_ref": source_ref,
            "source_sha256": hashlib.sha256(raw).hexdigest(), "source_text_preserved": text,
            "parser": {"api": "LLVM_C_API", "library": library, "parse_status": "LLVM_MODULE_PARSED"},
            "native_module": {"functions": functions, "globals": globals_, "basic_blocks": blocks,
                "instructions": instructions, "values": values, "relationships": relations},
            "nodes": ir_nodes, "primitive_counts": counts,
            "unrepresented_primitives": [token for token, count in counts.items() if not count],
            "unmapped_instruction_count": sum("ir_mapping_status" in row for row in instructions),
            "unknowns": ["NO_PROGRAM_EXECUTION_OBSERVED", "STATIC_CFG_CYCLE_DOES_NOT_MEAN_DYNAMIC_LOOP_EXECUTED",
                "IR_RELATIONS_REMAIN_CANDIDATE_BINDINGS", "NO_CAUSALITY_CLAIM",
                "GLOBAL_STATE_IS_DECLARATION_NOT_RUNTIME_SNAPSHOT"],
            "information_loss": ["LLVM_METADATA_AND_DEBUG_INFORMATION_NOT_MAPPED_TO_HISTORICAL_PRIMITIVES",
                "UNSUPPORTED_OPCODE_MEANINGS_REMAIN_IN_NATIVE_MODULE_AND_INSTRUCTION_RECORDS"],
            "authority": {"decision_authority": "KX108_ONLY", "allowed_to_decide": False,
                "allowed_to_act": False, "execution_authorized": False, "readonly": True},
            "source_executed": False}
        body["projection_sha256"] = hashlib.sha256(json.dumps(body, sort_keys=True,
            separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()
        return body
    finally:
        if module: dispose_module(module)
        context_dispose(context)
