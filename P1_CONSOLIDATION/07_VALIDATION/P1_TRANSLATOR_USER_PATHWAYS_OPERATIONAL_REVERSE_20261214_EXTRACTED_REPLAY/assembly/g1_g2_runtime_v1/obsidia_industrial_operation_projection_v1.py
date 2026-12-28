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
_MLIR_BLOCK = re.compile(r'^\s*\^(?P<label>[-\w.$#]+)(?:\((?P<args>.*)\))?:\s*$')
_MLIR_SUCCESSOR = re.compile(r'\^[-\w.$#]+')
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
    regions: list[dict[str, Any]] = []
    blocks: list[dict[str, Any]] = []
    frames: list[dict[str, Any]] = [{"scope_id":"mlir-region:root", "parent":None, "definitions":{}}]
    blocks_by_scope: dict[tuple[str,str],str] = {}
    pending_successors: list[tuple[str,str,str,str,int]] = []

    def resolve_visible(scope_id: str, name: str) -> str | None:
        frame=next((item for item in reversed(frames) if item["scope_id"]==scope_id),None)
        while frame:
            found=frame["definitions"].get(name)
            if found: return found
            parent=frame["parent"]
            frame=next((item for item in reversed(frames) if item["scope_id"]==parent),None)
        return None

    for line_no, line in enumerate(text.splitlines(), 1):
        stripped=line.lstrip()
        if stripped.startswith("})") and len(frames)>1:
            frames.pop()
        scope_id=frames[-1]["scope_id"]
        block_match=_MLIR_BLOCK.match(line)
        if block_match:
            label=block_match.group("label")
            block_id=f"{scope_id}:block:{label}"
            blocks_by_scope[(scope_id,label)]=block_id
            arg_text=block_match.group("args") or ""
            arg_names=_SSA.findall(arg_text)
            args=[]
            for arg_index,arg_name in enumerate(arg_names):
                value_id=f"{block_id}:arg:{arg_index}:{arg_name}"
                frames[-1]["definitions"][arg_name]=value_id
                args.append({"native_id":value_id,"native_name":arg_name,"argument_index":arg_index,
                    "native_type_text":arg_text})
                nodes.append({"node_id":f"irn_{len(nodes)}","primitive":"VALUE",
                    "payload":{"native_value_id":value_id,"native_value":arg_name,
                        "value_class":"MLIR_BLOCK_ARGUMENT","block_id":block_id,
                        "native_type_text":arg_text},
                    "source_ref":f"{source_ref}#line:{line_no}",
                    "epistemic_status":"NATIVE_MLIR_REGION_ARGUMENT_STATIC",
                    "execution_performed":False})
            blocks.append({"native_id":block_id,"native_label":label,"region_id":scope_id,
                "arguments":args,"printer_line":line_no})
            continue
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
        successors=[label[1:] for label in _MLIR_SUCCESSOR.findall(operand_text)]
        row = {"native_id": op_id, "region_id":scope_id,"native_operation": op_name,
            "native_line": line[:8192], "printer_line": line_no,
            "native_results": names, "native_operands": operands,
            "native_successors":successors,
            "native_type_and_attribute_text":tail[:4096],
            "mapping_status": "CANDIDATE_TOKEN_MAPPING" if op_name in _MLIR_TOKEN else "NATIVE_ONLY_UNMAPPED"}
        operations.append(row)
        for result in names:
            value_id=f"{scope_id}:value:{op_id}:{result}"
            frames[-1]["definitions"][result]=value_id
            nodes.append({"node_id": f"irn_{len(nodes)}", "primitive": "VALUE",
                "payload": {"native_value_id":value_id,"native_value": result, "defining_operation": op_id,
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
            definition=resolve_visible(scope_id,operand)
            if definition:
                relations.append({"from_native_id": op_id, "to_native_id": definition,
                    "relation": "MLIR_NATIVE_RESULT_OPERAND_REFERENCE", "canonical": False,
                    "causal": False, "operand": operand})
        for successor_index,label in enumerate(successors):
            if blocks_by_scope.get((scope_id,label)):
                relations.append({"from_native_id":op_id,"to_native_id":blocks_by_scope[(scope_id,label)],
                    "relation":"MLIR_NATIVE_BLOCK_SUCCESSOR","canonical":False,"causal":False,
                    "successor_index":successor_index})
            else:
                pending_successors.append((op_id,scope_id,label,op_name,successor_index))
        region_count=line.count("({")
        for region_index in range(region_count):
            region_id=f"mlir-region:{op_id}:{region_index}"
            regions.append({"native_id":region_id,"owner_operation_id":op_id,
                "region_index":region_index,"scope_resolution":"CANDIDATE_FROM_NATIVE_GENERIC_PRINTER"})
            if region_count==1:
                frames.append({"scope_id":region_id,"parent":scope_id,"definitions":{}})
            else:
                # The generic printer may emit multiple sibling regions on one
                # header. Without native C bindings, do not guess their lexical
                # scope/order; retain them and mark relations unknown.
                regions[-1]["scope_resolution"]="MULTIPLE_REGIONS_SCOPE_UNKNOWN"
                frames.append({"scope_id":region_id,"parent":None,"definitions":{}})
    for op_id,scope_id,label,op_name,successor_index in pending_successors:
        target=blocks_by_scope.get((scope_id,label))
        if target:
            relations.append({"from_native_id":op_id,"to_native_id":target,
                "relation":"MLIR_NATIVE_BLOCK_SUCCESSOR","canonical":False,"causal":False,
                "successor_index":successor_index})
    if not operations:
        raise NativeProjectionError("MLIR_GENERIC_OPERATION_STRUCTURE_NOT_FOUND")
    counts = {token: sum(node["primitive"] == token for node in nodes) for token in IR_TOKENS}
    return _seal({"schema": "P1_MLIR_OPERATION_PROJECTION_CANDIDATE_V1",
        "contract_status": "CANDIDATE_BINDING_NOT_HISTORICAL_GRAPH_CANON",
        "source_ir_spec_sha256": IR_SOURCE_SPEC_SHA256, "ir_alphabet": sorted(IR_TOKENS),
        "source_representation": "MLIR_GENERIC_OPERATION_TEXT", "source_ref": source_ref,
        "source_sha256": hashlib.sha256(text.encode()).hexdigest(),
        "native_operation_count": len(operations), "native_operations": operations,
        "regions":regions,"blocks":blocks,"relationships": relations, "nodes": nodes, "primitive_counts": counts,
        "unrepresented_primitives": [token for token, count in counts.items() if not count],
        "native_printer_text_preserved": text, "source_executed": False,
        "authority": {"decision_authority": "KX108_ONLY", "allowed_to_decide": False,
            "allowed_to_act": False, "execution_authorized": False, "readonly": True},
        "unknowns": ["NATIVE_PRINTER_LINES_ARE_NOT_RUNTIME_OBSERVATIONS",
            "UNMAPPED_DIALECT_OPERATIONS_RETAINED_WITHOUT_TOKEN_MAPPING",
            "CANDIDATE_MAPPINGS_REQUIRE_CONTRACT_QUALIFICATION", "NO_CAUSALITY_CLAIM",
            "MULTIPLE_SIBLING_REGION_SCOPES_REMAIN_UNKNOWN_WITHOUT_MLIR_C_BINDINGS"]})


_WASM_FUNCTION = re.compile(r"^\s*[0-9a-fA-F]+\s+func\[(\d+)\](?:\s+<([^>]+)>)?:\s*$")
_WASM_INSTRUCTION = re.compile(
    r"^\s*[0-9a-fA-F]+:\s+((?:[0-9a-fA-F]{2}\s+)+)\|\s*([a-z][a-z0-9_.]*)\s*(.*?)\s*$")
_WASM_SECTION = re.compile(r"^\s*(Type|Import|Function|Table|Memory|Global|Export|Start|Element|Code|Data|Custom)\[(\d+)\]:\s*$")
_WASM_TYPE = re.compile(r"^\s*-\s*type\[(\d+)\]\s*\((.*?)\)\s*->\s*(.+?)\s*$")
_WASM_FUNCTION_RECORD = re.compile(r"^\s*-\s*func\[(\d+)\]\s+sig=(\d+)(?:\s+<([^>]+)>)?")
_WASM_EXPORT = re.compile(r'^\s*-\s*(func|global|table|memory)\[(\d+)\].*?->\s*"([^"]+)"')
_WASM_TOKEN = {"call": "CALL", "call_indirect": "CALL", "return": "RETURN",
    "br": "FLOW", "br_table": "FLOW", "br_if": "COND", "if": "COND",
    "loop": "LOOP", "i32.load": "READ", "i64.load": "READ", "f32.load": "READ",
    "f64.load": "READ", "i32.store": "WRITE", "i64.store": "WRITE",
    "f32.store": "WRITE", "f64.store": "WRITE"}
_WASM_OPCODE_BYTE = {"call":"10","call_indirect":"11","return":"0f","br":"0c",
    "br_if":"0d","br_table":"0e","block":"02","loop":"03","if":"04",
    "else":"05","end":"0b","local.get":"20","local.set":"21","local.tee":"22",
    "global.get":"23","global.set":"24","i32.const":"41","i64.const":"42",
    "f32.const":"43","f64.const":"44","i32.add":"6a","i32.sub":"6b",
    "i32.mul":"6c","i64.add":"7c","i64.sub":"7d","i64.mul":"7e",
    "i32.load":"28","i64.load":"29","f32.load":"2a","f64.load":"2b",
    "i32.store":"36","i64.store":"37","f32.store":"38","f64.store":"39"}


def project_wabt_disassembly(text: str, *, source_ref: str) -> dict[str, Any]:
    if type(text) is not str or len(text.encode("utf-8")) > 2_000_000 or "\0" in text:
        raise NativeProjectionError("WASM_NATIVE_DISASSEMBLY_LIMIT")
    functions: list[dict[str, Any]] = []
    instructions: list[dict[str, Any]] = []
    nodes: list[dict[str, Any]] = []
    sections: list[dict[str, Any]] = []
    section_entries: list[dict[str, Any]] = []
    operation_relations: list[dict[str, Any]] = []
    types: list[dict[str, Any]] = []
    exports: list[dict[str, Any]] = []
    function_signatures: list[dict[str, Any]] = []
    current_section: str | None = None
    current: dict[str, Any] | None = None
    for line_no, line in enumerate(text.splitlines(), 1):
        section_match=_WASM_SECTION.match(line)
        if section_match:
            current_section=section_match.group(1).lower()
            sections.append({"name":current_section,"entry_count":int(section_match.group(2)),"printer_line":line_no})
            continue
        # Preserve WABT's native section rows instead of reducing a module to
        # type/function/export counts. Parsed indices remain references into
        # the module; names alone are never used as identities.
        if current_section and line.lstrip().startswith("-"):
            native_line=line.strip()
            entry_match=re.match(r"^-\s*(?:(func|global|table|memory|type|param|result|local)\[(\d+)\])?\s*(.*)$",native_line)
            section_entries.append({"section":current_section,
                "ordinal":sum(1 for entry in section_entries if entry["section"]==current_section),
                "native_kind":entry_match.group(1) if entry_match else None,
                "native_index":int(entry_match.group(2)) if entry_match and entry_match.group(2) else None,
                "native_line":native_line,"printer_line":line_no,
                "references":re.findall(r"\b(?:sig|type|func|global|table|memory|offset|initial|max)=([^\s,]+)",native_line)})
        if current_section=="type":
            type_match=_WASM_TYPE.match(line)
            if type_match:
                params=[part.strip() for part in type_match.group(2).split(",") if part.strip()]
                result=type_match.group(3).strip()
                types.append({"index":int(type_match.group(1)),"params":params,
                    "results":[] if result in {"", "void"} else [result],"native_type_text":line.strip()})
        if current_section=="function":
            function_record=_WASM_FUNCTION_RECORD.match(line)
            if function_record:
                function_signatures.append({"index":int(function_record.group(1)),
                    "type_index":int(function_record.group(2)),"native_name":function_record.group(3)})
        if current_section=="export":
            export_match=_WASM_EXPORT.match(line)
            if export_match:
                exports.append({"kind":export_match.group(1),"index":int(export_match.group(2)),
                    "name":export_match.group(3),"native_line":line.strip()})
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
        first_opcode=machine_bytes[0].lower() if machine_bytes else None
        expected_opcode=_WASM_OPCODE_BYTE.get(mnemonic)
        mapping_status=("OPCODE_BYTE_AND_NATIVE_MNEMONIC_MATCH" if expected_opcode==first_opcode else
            "NATIVE_ONLY_UNMAPPED" if expected_opcode is None else "OPCODE_BYTE_MNEMONIC_MISMATCH")
        native_id = f"{current['native_id']}:inst:{len(instructions)}"
        row = {"native_id": native_id, "function_id": current["native_id"],
            "machine_bytes": machine_bytes, "native_opcode": mnemonic,
            "native_immediate": immediate, "disassembly_line": line[:4096],
            "opcode_byte":first_opcode,"opcode_mapping_status":mapping_status,
            "printer_line": line_no, "executed": False}
        instructions.append(row)
        if expected_opcode and expected_opcode!=first_opcode:
            raise NativeProjectionError("WASM_OPCODE_BYTE_MNEMONIC_MISMATCH")
        token = _WASM_TOKEN.get(mnemonic) if mapping_status=="OPCODE_BYTE_AND_NATIVE_MNEMONIC_MATCH" else None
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
    function_by_index={item["index"]:item for item in functions}
    for signature in function_signatures:
        if signature["index"] in function_by_index:
            function_by_index[signature["index"]].update({"type_index":signature["type_index"],
                "function_section_name":signature.get("native_name")})
    # Derive only relations exposed by WABT's decoded opcode stream. This is
    # structural control information, not runtime execution or causality.
    controls_by_function: dict[str,list[dict[str,Any]]] = {}
    for row in instructions:
        function_id=row["function_id"]
        stack=controls_by_function.setdefault(function_id,[])
        opcode=row["native_opcode"]
        immediate=row["native_immediate"].strip()
        if opcode in {"block","loop","if"}:
            primitive={"block":"WASM_CONTROL_BLOCK","loop":"WASM_CONTROL_LOOP","if":"WASM_CONTROL_IF"}[opcode]
            node={"native_id":row["native_id"],"kind":primitive,"closed_by":None}
            operation_relations.append({"from_native_id":row["native_id"],"to_native_id":row["native_id"],
                "relation":"WASM_NATIVE_CONTROL_REGION_OPEN","region_kind":primitive})
            stack.append(node)
        elif opcode=="else":
            if stack and stack[-1]["kind"]=="WASM_CONTROL_IF":
                operation_relations.append({"from_native_id":row["native_id"],"to_native_id":stack[-1]["native_id"],
                    "relation":"WASM_NATIVE_ELSE_FOR_IF"})
            else:
                operation_relations.append({"from_native_id":row["native_id"],"to_native_id":None,
                    "relation":"WASM_NATIVE_CONTROL_RELATION_UNKNOWN","reason":"ELSE_WITHOUT_OPEN_IF"})
        elif opcode=="end":
            if stack:
                opened=stack.pop(); opened["closed_by"]=row["native_id"]
                operation_relations.append({"from_native_id":row["native_id"],"to_native_id":opened["native_id"],
                    "relation":"WASM_NATIVE_CONTROL_REGION_CLOSE"})
        elif opcode in {"br","br_if","br_table"}:
            depths=[int(value) for value in re.findall(r"(?<![A-Za-z_])\d+",immediate)]
            if depths and all(depth < len(stack) for depth in depths):
                for depth in depths:
                    operation_relations.append({"from_native_id":row["native_id"],
                        "to_native_id":stack[-1-depth]["native_id"],"relation":"WASM_NATIVE_BRANCH_DEPTH_TARGET",
                        "depth":depth,"conditional":opcode!="br"})
            else:
                operation_relations.append({"from_native_id":row["native_id"],"to_native_id":None,
                    "relation":"WASM_NATIVE_CONTROL_RELATION_UNKNOWN","reason":"BRANCH_DEPTH_UNRESOLVED"})
        elif opcode in {"call","call_indirect"}:
            target=re.match(r"(\d+)",immediate)
            operation_relations.append({"from_native_id":row["native_id"],
                "to_native_id":f"wasm-func:{target.group(1)}" if target and opcode=="call" else None,
                "relation":"WASM_NATIVE_DIRECT_CALL_TARGET" if target and opcode=="call" else "WASM_NATIVE_INDIRECT_CALL_TARGET_UNKNOWN"})
    counts = {token: sum(node["primitive"] == token for node in nodes) for token in IR_TOKENS}
    return _seal({"schema": "P1_WASM_OPERATION_PROJECTION_CANDIDATE_V1",
        "contract_status": "CANDIDATE_BINDING_NOT_HISTORICAL_GRAPH_CANON",
        "source_ir_spec_sha256": IR_SOURCE_SPEC_SHA256, "ir_alphabet": sorted(IR_TOKENS),
        "source_representation": "WASM_NATIVE_DISASSEMBLY", "source_ref": source_ref,
        "source_sha256": hashlib.sha256(text.encode()).hexdigest(), "sections":sections,
        "section_entries":section_entries,"operation_relations":operation_relations,
        "types":types,"exports":exports,"functions": functions,
        "instructions": instructions, "nodes": nodes, "primitive_counts": counts,
        "unrepresented_primitives": [token for token, count in counts.items() if not count],
        "native_disassembly_preserved": text, "module_instantiated": False, "code_executed": False,
        "authority": {"decision_authority": "KX108_ONLY", "allowed_to_decide": False,
            "allowed_to_act": False, "execution_authorized": False, "readonly": True},
        "unknowns": ["STATIC_DISASSEMBLY_DOES_NOT_ESTABLISH_DYNAMIC_EXECUTION",
            "WABT_TEXT_IS_A_NATIVE_PROJECTION_NOT_A_CAUSAL_TRACE",
            "CANDIDATE_OPCODE_BINDINGS_REQUIRE_CONTRACT_QUALIFICATION", "NO_CAUSALITY_CLAIM"]})


_WAT_ALLOWED_OPCODE_TYPES={"local.get","local.set","local.tee","global.get","global.set",
    "i32.const","i64.const","f32.const","f64.const","i32.add","i32.sub","i32.mul",
    "i64.add","i64.sub","i64.mul","call","return","br","br_if","block","loop","if","else","end",
    "i32.load","i64.load","f32.load","f64.load","i32.store","i64.store","f32.store","f64.store"}


def reconstruct_wat_from_operation_projection(projection: Any) -> dict[str, Any]:
    """Rebuild a bounded WAT subset from the projected native records alone."""
    if type(projection) is dict and projection.get("representation")=="IR_OPERATIONAL_STRUCTURE":
        projection=projection.get("native_output")
    if type(projection) is not dict or projection.get("schema")!="P1_WASM_OPERATION_PROJECTION_CANDIDATE_V1":
        raise NativeProjectionError("WASM_OPERATION_PROJECTION_REQUIRED")
    supplied=projection.get("projection_sha256")
    body={key:value for key,value in projection.items() if key!="projection_sha256"}
    expected=hashlib.sha256(json.dumps(body,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()
    if supplied!=expected or projection.get("source_representation")!="WASM_NATIVE_DISASSEMBLY":
        raise NativeProjectionError("WASM_OPERATION_PROJECTION_DIGEST_OR_SOURCE_INVALID")
    forbidden={"import","memory","table","global","start","element","data"}
    if any(section.get("name") in forbidden for section in projection.get("sections",[])):
        raise NativeProjectionError("WASM_STRUCTURAL_RECONSTRUCTION_UNSUPPORTED_SECTION")
    types=projection.get("types"); functions=projection.get("functions")
    instructions=projection.get("instructions"); exports=projection.get("exports")
    if type(types) is not list or type(functions) is not list or type(instructions) is not list:
        raise NativeProjectionError("WASM_STRUCTURAL_RECONSTRUCTION_RECORDS_MISSING")
    type_by_index={item.get("index"):item for item in types}
    rows_by_function: dict[int,list[dict[str,Any]]]={}
    for row in instructions:
        try: func_index=int(row["function_id"].split(":",1)[1])
        except Exception as exc: raise NativeProjectionError("WASM_FUNCTION_REFERENCE_INVALID") from exc
        rows_by_function.setdefault(func_index,[]).append(row)
    if [fn.get("index") for fn in functions]!=sorted(fn.get("index") for fn in functions):
        raise NativeProjectionError("WASM_FUNCTION_ORDER_UNSUPPORTED")
    aliases={fn["index"]:f"$p1_func_{fn['index']}" for fn in functions}
    lines=["(module"]
    for type_row in types:
        params=type_row.get("params",[]); results=type_row.get("results",[])
        if any(value not in {"i32","i64","f32","f64"} for value in params+results):
            raise NativeProjectionError("WASM_STRUCTURAL_RECONSTRUCTION_TYPE_UNSUPPORTED")
        rendered="(type $p1_type_{} (func".format(type_row["index"])
        if params: rendered+=" (param "+" ".join(params)+")"
        if results: rendered+=" (result "+" ".join(results)+")"
        lines.append("  "+rendered+"))")
    for fn in functions:
        index=fn.get("index"); type_index=fn.get("type_index"); signature=type_by_index.get(type_index)
        if type(signature) is not dict or index not in rows_by_function:
            raise NativeProjectionError("WASM_FUNCTION_TYPE_OR_BODY_UNAVAILABLE")
        lines.append(f"  (func {aliases[index]} (type $p1_type_{type_index})")
        body_rows=rows_by_function[index]
        if body_rows and body_rows[-1].get("native_opcode")=="end": body_rows=body_rows[:-1]
        for row in body_rows:
            opcode=row.get("native_opcode"); immediate=row.get("native_immediate","").strip()
            machine_bytes=row.get("machine_bytes",[]); expected_opcode=_WASM_OPCODE_BYTE.get(opcode)
            if opcode not in _WAT_ALLOWED_OPCODE_TYPES or not machine_bytes or machine_bytes[0].lower()!=expected_opcode:
                raise NativeProjectionError("WASM_STRUCTURAL_RECONSTRUCTION_OPCODE_UNSUPPORTED")
            if opcode in {"call","br","br_if","local.get","local.set","local.tee","global.get","global.set"}:
                if not re.fullmatch(r"\d+",immediate):
                    raise NativeProjectionError("WASM_STRUCTURAL_RECONSTRUCTION_IMMEDIATE_UNSUPPORTED")
            elif opcode.endswith(".const"):
                if not re.fullmatch(r"-?\d+(?:\.\d+)?",immediate):
                    raise NativeProjectionError("WASM_STRUCTURAL_RECONSTRUCTION_CONSTANT_UNSUPPORTED")
            elif opcode in {"i32.load","i64.load","f32.load","f64.load","i32.store","i64.store","f32.store","f64.store"}:
                if immediate and not re.fullmatch(r"(?:offset=\d+\s+)?align=\d+",immediate):
                    raise NativeProjectionError("WASM_STRUCTURAL_RECONSTRUCTION_MEMORY_ARGUMENT_UNSUPPORTED")
            elif immediate:
                raise NativeProjectionError("WASM_STRUCTURAL_RECONSTRUCTION_UNEXPECTED_IMMEDIATE")
            lines.append("    "+opcode+(" "+immediate if immediate else ""))
        lines.append("  )")
    for export in exports or []:
        if export.get("kind")!="func" or export.get("index") not in aliases:
            raise NativeProjectionError("WASM_STRUCTURAL_RECONSTRUCTION_EXPORT_UNSUPPORTED")
        name=json.dumps(export["name"],ensure_ascii=True)
        lines.append(f"  (export {name} (func {aliases[export['index']]}))")
    lines.append(")")
    wat="\n".join(lines)+"\n"
    return {"representation":"WAT_TEXT","native_output":wat,
        "producer":"P1_STRUCTURAL_WASM_WAT_RECONSTRUCTOR_FROM_IR_RECORDS",
        "reconstruction_class":"STRUCTURAL_RECONSTRUCTION","source_original_used":False,
        "source_bytes_used":False,"module_instantiated":False,"code_executed":False,
        "execution_authorized":False,"allowed_to_act":False,
        "information_loss":["CUSTOM_SECTIONS_OR_UNSUPPORTED_SECTIONS_REFUSED_OR_NOT_RECONSTRUCTED",
            "BINARY_ENCODING_AND_ORIGINAL_SECTION_LAYOUT_NOT_RECONSTRUCTED"],
        "validation_required":"WABT_NATIVE_VALIDATION"}


def project_verified_trace_to_ir_operation_structure(value: Any) -> dict[str, Any]:
    """Reuse verified native/lab trace producers without relabeling evidence."""
    from obsidia_ir_operation_graph_v1 import (IROperationGraphError, operation_graph_to_trace,
        trace_to_operation_graph, verify_ir_operation_graph)
    from obsidia_ir_trace_v1 import IRTraceError, verify_trace_ir
    try:
        if type(value) is dict and value.get("representation")=="EVENT_OPERATION_GRAPH":
            verify_ir_operation_graph(value)
            trace=operation_graph_to_trace(value)
        else:
            trace=value
            verify_trace_ir(trace)
            value=trace_to_operation_graph(trace)
            verify_ir_operation_graph(value)
    except (IRTraceError,IROperationGraphError,TypeError) as exc:
        raise NativeProjectionError("VERIFIED_IR_TRACE_OR_EVENT_GRAPH_REQUIRED:"+str(exc)) from exc
    events=trace["events"]
    nodes=[{"node_id":f"irn_{index}","primitive":event["primitive"],
        "payload":event["payload"],"source_ref":event["source_ref"],
        "capture":event["capture"],"phase":event["phase"],
        "epistemic_status":event["epistemic_status"],
        "observed_monotonic_ns":event.get("observed_monotonic_ns")} for index,event in enumerate(events)]
    counts={token:sum(event["primitive"]==token for event in events) for token in IR_TOKENS}
    clock_sources=[]
    for event in events:
        if event["primitive"]=="TIME":
            payload=event.get("payload")
            clock_sources.append({"capture":event["capture"],"observed_monotonic_ns":event.get("observed_monotonic_ns"),
                "started_ns":payload.get("started_ns") if type(payload) is dict else None,
                "ended_ns":payload.get("ended_ns") if type(payload) is dict else None,
                "clock_domain":payload.get("clock_domain") if type(payload) is dict else None,
                "unit":(payload.get("unit") if type(payload) is dict and type(payload.get("unit")) is str
                    else "nanoseconds" if event["capture"]=="LOCAL_MONOTONIC_CLOCK" else "producer-defined")})
    return _seal({"schema":"P1_VERIFIED_TRACE_OPERATION_PROJECTION_CANDIDATE_V1",
        "contract_status":"REUSED_VERIFIED_TRACE_WITH_CANDIDATE_GRAPH_RELATIONS",
        "source_ir_spec_sha256":IR_SOURCE_SPEC_SHA256,"ir_alphabet":sorted(IR_TOKENS),
        "source_representation":"OBSIDIA_IR_L2_STRUCTURAL_V1","source_ir_sha256":trace["ir_sha256"],
        "source_authenticity":trace["source"].get("authenticity"),
        "source_provenance_status":trace["source"].get("provenance"),
        "events":nodes,"relations":value["relations"],"primitive_counts":counts,
        "primitives_exercised":sorted(token for token,count in counts.items() if count),
        "time_sources":clock_sources,"capture_window":trace.get("capture_window"),
        "relations_semantic":"NEXT_IN_CAPTURE_ORDER_NOT_CAUSALITY",
        "unknowns":["SOURCE_AUTHENTICITY_IS_NOT_INFERRED","CAPTURE_ORDER_IS_NOT_CAUSALITY",
            "PROBE_DECLARATIONS_RETAIN_THEIR_ORIGINAL_EPISTEMIC_STATUS"],
        "execution_performed_by_projection":False,"authority":trace["authority"]})
