"""Run a controlled MLIR/LLVM canonicalization corpus without executing output."""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import subprocess
from typing import Any


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _wsl(*args: str, timeout: int = 30) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["wsl.exe", "--exec", *args], capture_output=True, text=True,
                          timeout=timeout, check=False)


def _wsl_path(path: pathlib.Path) -> str:
    posix = path.as_posix()
    if len(posix) < 3 or posix[1:3] != ":/": raise ValueError("WINDOWS_DRIVE_PATH_REQUIRED")
    return f"/mnt/{posix[0].lower()}{posix[2:]}"


def _function_blocks(text: str, function_prefix: str, pattern: str) -> dict[str, str]:
    matches = list(re.finditer(pattern, text, re.MULTILINE))
    result = {}
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        result[match.group(1)] = text[match.start():end]
    return result


_GENERIC_MLIR_OP = re.compile(
    r'^\s*(?:(?P<result>%[\w.$-]+)\s*=\s*)?"(?P<op>[\w.]+)"'
    r'\((?P<operands>[^)]*)\)(?:\s*<\{(?P<attrs>[^}]*)\}>)?\s*:'
    r'\s*\((?P<input_types>[^)]*)\)\s*->\s*(?P<output_type>.+?)\s*$')
_NATIVE_TO_MATH = {
    "arith.addi": {"operator": "add", "domain": "integer-like bitvector", "lean_int": "+"},
    "arith.subi": {"operator": "sub", "domain": "integer-like bitvector", "lean_int": "-"},
    "arith.muli": {"operator": "mul", "domain": "integer-like bitvector", "lean_int": "*"},
    "arith.divsi": {"operator": "signed_div", "domain": "signed integer bitvector", "lean_int": None},
    "arith.remsi": {"operator": "signed_rem", "domain": "signed integer bitvector", "lean_int": None},
    "arith.andi": {"operator": "bit_and", "domain": "bitvector", "lean_int": None},
    "arith.ori": {"operator": "bit_or", "domain": "bitvector", "lean_int": None},
    "arith.xori": {"operator": "bit_xor", "domain": "bitvector", "lean_int": None},
    "arith.cmpi": {"operator": "integer_compare", "domain": "predicate-dependent bitvector", "lean_int": None},
}


def _split_mlir_types(value: str) -> list[str]:
    return [part.strip() for part in value.split(",") if part.strip() and part.strip() != "()"]


def _extract_mlir_native_expression(block: str, *, verification_evidence: dict[str, Any] | None = None) -> dict[str, Any]:
    """Extract a deliberately small fragment from *verified* generic MLIR printer output.

    This is not an MLIR parser or verifier. The native mlir-opt verifier must have
    accepted the exact block slice, and every executable operation in the slice
    must be accounted for by this bounded extractor.
    """
    from .ir_grammar_model import Graph, Node, Relation, TypeDesc

    def refused(status: str, reason: str, **extra: Any) -> dict[str, Any]:
        return {"status": status, "expression": None, "reason": reason,
                "consumption": {"complete": False, "operation_lines_seen": 0,
                                "operation_lines_consumed": 0}, **extra}

    block_sha = _sha(block.encode("utf-8"))
    if not isinstance(verification_evidence, dict) or verification_evidence.get("exit_code") != 0 \
            or "--verify-each" not in verification_evidence.get("argv", []) \
            or verification_evidence.get("output_slice_sha256") != block_sha:
        return refused("NATIVE_VERIFICATION_EVIDENCE_REQUIRED",
                       "Exact generic-printer slice must be tied to a successful native --verify-each invocation.",
                       block_sha256=block_sha)

    def candidate_type(type_name: str) -> TypeDesc:
        # MLIR iN is signless. The candidate must not invent signedness.
        bits = re.fullmatch(r"i(\d+)", type_name)
        return TypeDesc("opaque", f"mlir_{type_name}", bits=int(bits.group(1)) if bits else None)

    signature = re.search(r'function_type\s*=\s*\(([^)]*)\)\s*->\s*([\w.]+)', block)
    if not signature:
        return refused("FUNCTION_SIGNATURE_NOT_EXTRACTED", "Function type is outside the supported scalar signature fragment.")
    arg_types = _split_mlir_types(signature.group(1))
    result_type = signature.group(2)
    values: dict[str, dict[str, Any]] = {}
    nodes: list[dict[str, Any]] = []
    relations: list[dict[str, Any]] = []
    candidate_nodes: list[Node] = []
    candidate_relations: list[Relation] = []
    value_node_ids: dict[str, str] = {}
    block_args = re.search(r"\^bb\d+\(([^)]*)\):", block)
    if not block_args:
        return refused("FUNCTION_BLOCK_ARGUMENTS_NOT_EXTRACTED", "Expected one explicit entry block.")
    actual_args = re.findall(r"(%[\w.$-]+)\s*:\s*([\w.]+)", block_args.group(1))
    if len(actual_args) != len(arg_types):
        return refused("FUNCTION_ARGUMENT_ARITY_MISMATCH", "Entry block arguments do not match function signature.",
                       declared_count=len(arg_types), actual_count=len(actual_args))
    if [ty for _, ty in actual_args] != arg_types:
        return refused("FUNCTION_ARGUMENT_TYPE_MISMATCH", "Entry block argument types differ from function signature.",
                       declared=arg_types, actual=[ty for _, ty in actual_args])
    for index, (ssa, ty) in enumerate(actual_args):
        values[ssa] = {"kind": "variable", "name": f"v{index}", "native_ssa": ssa,
                       "type": ty, "argument_index": index}
        identity = f"MLIR_ARG_{index}"
        value_node_ids[ssa] = identity
        candidate_nodes.append(Node(identity, "mlir:function", "VALUE", "MLIR:ARG",
            candidate_type(ty), argument=index,
            effect="UNKNOWN", provenance="MLIR generic SSA argument; native opcode retained unqualified",
            opcode_status="NATIVE_RECOGNIZED_UNQUALIFIED"))

    returned: dict[str, Any] | None = None
    operations: list[dict[str, Any]] = []
    operation_lines_seen = 0
    operation_lines_consumed = 0
    terminated = False
    definitions = {ssa for ssa, _ in actual_args}
    for line_number, line in enumerate(block.splitlines(), start=1):
        stripped = line.strip()
        # Generic printer operation syntax is explicit. Never silently skip an
        # executable operation merely because the bounded decoder lacks it.
        if not stripped or stripped.startswith(("//", "#")) or stripped in {"{", "}", "})"}:
            continue
        match = _GENERIC_MLIR_OP.match(line)
        if not match:
            if stripped.startswith('"func.func"'):
                # The verified generic printer emits the enclosing function op
                # and its body here; the bounded extractor handles the body.
                continue
            if re.match(r"(?:%[\w.$-]+\s*=\s*)?\"[\w.]+\"", stripped) or stripped.startswith("\"func.return\""):
                operation_lines_seen += 1
                return refused("UNRECOGNIZED_OR_UNSUPPORTED_OPERATION_LINE",
                    "Executable generic operation line was not consumed by the bounded decoder.",
                    line_number=line_number, line=stripped,
                    consumption={"complete": False, "operation_lines_seen": operation_lines_seen,
                                 "operation_lines_consumed": operation_lines_consumed})
            continue
        operation_lines_seen += 1
        if terminated:
            return refused("OPERATION_AFTER_TERMINATOR", "Operation follows the block terminator and is unreachable.",
                           line_number=line_number, line=stripped,
                           consumption={"complete": False, "operation_lines_seen": operation_lines_seen,
                                        "operation_lines_consumed": operation_lines_consumed})
        native_op = match.group("op")
        raw_operands = [item.strip() for item in match.group("operands").split(",") if item.strip()]
        attrs = match.group("attrs") or ""
        in_types = _split_mlir_types(match.group("input_types"))
        out_type = match.group("output_type").strip()
        output_ssa = match.group("result")
        if native_op == "func.return":
            operation_lines_consumed += 1
            if len(raw_operands) != 1 or raw_operands[0] not in values:
                return refused("RETURN_OPERAND_NOT_RESOLVED", "Return must have one resolved value.",
                    line_number=line_number, consumption={"complete": False, "operation_lines_seen": operation_lines_seen,
                    "operation_lines_consumed": operation_lines_consumed})
            if in_types != [values[raw_operands[0]]["type"]] or out_type != "()":
                return refused("RETURN_SIGNATURE_MISMATCH", "Return operation types do not match its resolved operand.",
                    line_number=line_number, declared_inputs=in_types, operand_type=values[raw_operands[0]]["type"],
                    declared_output=out_type)
            if result_type != values[raw_operands[0]]["type"]:
                return refused("FUNCTION_RESULT_TYPE_MISMATCH", "Returned expression type differs from function result type.",
                    line_number=line_number, function_result=result_type, returned_type=values[raw_operands[0]]["type"])
            if returned is not None:
                return refused("MULTIPLE_TERMINATORS", "More than one return terminator is present.", line_number=line_number)
            returned = values[raw_operands[0]]
            terminated = True
            return_id = "MLIR_RETURN"
            candidate_nodes.append(Node(return_id, "mlir:function", "RETURN", "MLIR:FUNC_RETURN",
                TypeDesc("unit", "void"), operands=(value_node_ids[raw_operands[0]],),
                effect="UNKNOWN", provenance="MLIR func.return; native terminator retained unqualified",
                opcode_status="NATIVE_RECOGNIZED_UNQUALIFIED"))
            candidate_relations.append(Relation("DATA_DEPENDENCY", return_id,
                value_node_ids[raw_operands[0]], "MLIR_RETURN_VALUE", 0))
            operations.append({"native_operation": native_op, "operands": raw_operands,
                               "input_types": in_types, "output_type": out_type,
                               "effect": "CONTROL_TERMINATOR", "line": line_number})
            continue
        # The operation contract below is intentionally closed. A parsed but
        # unmapped operation (for example func.call) is a refusal, not success.
        supported_ops = {"arith.constant", *_NATIVE_TO_MATH.keys()}
        if native_op not in supported_ops:
            return refused("UNSUPPORTED_NATIVE_OPERATION", "Operation is parsed but outside the qualified extraction fragment.",
                native_operation=native_op, line_number=line_number,
                consumption={"complete": False, "operation_lines_seen": operation_lines_seen,
                             "operation_lines_consumed": operation_lines_consumed})
        if not output_ssa:
            return refused("OPERATION_RESULT_MISSING", "Supported scalar operation requires one SSA result.",
                           native_operation=native_op, line_number=line_number)
        if output_ssa in definitions:
            return refused("SSA_RESULT_REDEFINED", "SSA result identity is duplicated.", output=output_ssa, line_number=line_number)
        if native_op == "arith.constant":
            const_match = re.search(r"value\s*=\s*(-?\d+|true|false)(?:\s*:\s*([\w.]+))?", attrs)
            if not const_match or not output_ssa:
                return refused("CONSTANT_ATTRIBUTE_NOT_EXTRACTED", "Integer or boolean scalar constant attribute required.", line_number=line_number)
            raw_value = const_match.group(1)
            value = raw_value == "true" if raw_value in {"true", "false"} else int(raw_value)
            native_type = const_match.group(2) or out_type
            if in_types or raw_operands or native_type != out_type:
                return refused("CONSTANT_TYPE_OR_ARITY_MISMATCH", "Constant attribute, result type, operands, and operation signature disagree.",
                               line_number=line_number, attribute_type=native_type, output_type=out_type,
                               input_types=in_types, operands=raw_operands)
            if not re.fullmatch(r"i\d+", native_type):
                return refused("UNSUPPORTED_CONSTANT_TYPE", "Only signless integer constants are in this fragment.", native_type=native_type)
            expression = {"kind": "constant", "value": value, "type": native_type,
                          "native_operation": native_op, "native_ssa": output_ssa}
            operations.append({"native_operation": native_op, "result": output_ssa,
                "constant": value, "result_type": native_type, "attributes": {"value": value},
                "operands": [], "effect": "PURE_BY_ARITH_DIALECT_CONTRACT", "line": line_number})
            candidate_id = f"MLIR_NODE_{len(candidate_nodes)}"
            candidate_nodes.append(Node(candidate_id, "mlir:function", "VALUE", "MLIR:CONSTANT",
                candidate_type(native_type), argument=value,
                metadata=json.dumps({"native_operation": native_op, "native_type": native_type}, sort_keys=True),
                effect="UNKNOWN",
                provenance="MLIR arith.constant extracted from generic printer; semantics unqualified",
                opcode_status="NATIVE_RECOGNIZED_UNQUALIFIED"))
            value_node_ids[output_ssa] = candidate_id
            definitions.add(output_ssa)
        else:
            if any(operand not in values for operand in raw_operands):
                return refused("SSA_OPERAND_NOT_RESOLVED", "Operation uses an undefined or out-of-scope SSA value.",
                    unresolved_operands=[operand for operand in raw_operands if operand not in values], line_number=line_number)
            if output_ssa in values:
                return refused("SSA_RESULT_REDEFINED", "SSA result identity is duplicated.", output=output_ssa, line_number=line_number)
            if len(raw_operands) != 2 or len(in_types) != 2:
                return refused("OPERATION_ARITY_MISMATCH", "Supported arithmetic operations require exactly two operands and input types.",
                               native_operation=native_op, line_number=line_number)
            operand_types = [values[operand]["type"] for operand in raw_operands]
            if operand_types != in_types or operand_types[0] != operand_types[1]:
                return refused("OPERAND_TYPE_MISMATCH", "Declared input types do not match SSA operand types.",
                               line_number=line_number, declared=in_types, actual=operand_types)
            if not all(re.fullmatch(r"i\d+", ty) for ty in operand_types):
                return refused("UNSUPPORTED_OPERAND_TYPE", "Only scalar signless integer operations are supported.",
                               line_number=line_number, operand_types=operand_types)
            if native_op == "arith.cmpi":
                if out_type != "i1" or "predicate" not in attrs:
                    return refused("INTEGER_COMPARE_SIGNATURE_MISMATCH", "Integer compare requires i1 result and explicit predicate attribute.",
                                   line_number=line_number, output_type=out_type, attributes=attrs)
            elif out_type != operand_types[0]:
                return refused("OPERATION_RESULT_TYPE_MISMATCH", "Arithmetic result type must equal operand type in this fragment.",
                               line_number=line_number, output_type=out_type, operand_type=operand_types[0])
            operands = [values[operand] for operand in raw_operands]
            mapping = _NATIVE_TO_MATH.get(native_op)
            expression = {"kind": "application", "native_operation": native_op,
                "operator": mapping["operator"] if mapping else None,
                "domain": mapping["domain"] if mapping else "unknown",
                "arguments": operands, "type": out_type,
                "native_attributes": attrs or None,
                "qualification": "EXPLICIT_TYPED_NATIVE_TO_MATH_CANDIDATE" if mapping else "NATIVE_OP_UNMAPPED"}
            operations.append({"native_operation": native_op, "result": output_ssa,
                "result_type": out_type, "input_types": in_types, "operands": raw_operands,
                "attributes_text": attrs or None,
                "math_mapping": mapping, "effect": "PURE_BY_ARITH_DIALECT_CONTRACT"
                    if native_op.startswith("arith.") else "UNKNOWN", "line": line_number})
            for index, operand in enumerate(raw_operands):
                relations.append({"kind": "SSA_DATAFLOW_CANDIDATE", "source": operand,
                                  "target": output_ssa, "operand_index": index})
            candidate_id = f"MLIR_NODE_{len(candidate_nodes)}"
            candidate_nodes.append(Node(candidate_id, "mlir:function", "VALUE",
                "MLIR:" + native_op, candidate_type(out_type),
                operands=tuple(value_node_ids[operand] for operand in raw_operands),
                argument=json.dumps({"native_operation": native_op, "attributes": attrs or None,
                          "input_types": in_types}, sort_keys=True), effect="UNKNOWN",
                provenance="MLIR generic native operation; explicit native identity preserved, semantics unqualified",
                opcode_status="NATIVE_RECOGNIZED_UNQUALIFIED"))
            value_node_ids[output_ssa] = candidate_id
            for index, operand in enumerate(raw_operands):
                candidate_relations.append(Relation("DATA_DEPENDENCY", candidate_id,
                    value_node_ids[operand], "MLIR_SSA_OPERAND", index))
            definitions.add(output_ssa)
        operation_lines_consumed += 1
        if output_ssa:
            values[output_ssa] = expression
            nodes.append({"identity": output_ssa, "native_operation": native_op,
                          "native_type": out_type if native_op != "arith.constant" else native_type,
                          "candidate_primitive": "VALUE" if native_op.startswith("arith.") else None,
                          "primitive_status": "CANDIDATE_ROLE_ONLY" if native_op.startswith("arith.") else "UNMAPPED",
                          "expression": expression})
    if returned is None or not terminated:
        return refused("RETURN_NOT_FOUND", "A supported block must end with exactly one return terminator.",
                       consumption={"complete": False, "operation_lines_seen": operation_lines_seen,
                                    "operation_lines_consumed": operation_lines_consumed})
    if operation_lines_seen != operation_lines_consumed:
        return refused("PARTIAL_NATIVE_EXPRESSION_EXTRACTION_REFUSED", "Not every executable operation was consumed.",
                       consumption={"complete": False, "operation_lines_seen": operation_lines_seen,
                                    "operation_lines_consumed": operation_lines_consumed})
    try:
        candidate_graph = Graph("OBSIDIA_IR_TYPED_GRAMMAR_CANDIDATE_V1",
            tuple(candidate_nodes), tuple(candidate_relations), ("MLIR_RETURN",), ()).to_record()
    except (ValueError, KeyError) as exc:
        return {"status": "CANDIDATE_IR_GRAPH_VALIDATION_REFUSED", "expression": returned,
                "reason": str(exc)}
    signature_result = {"arguments": arg_types, "result": result_type}
    return {"status": "TYPED_NATIVE_EXPRESSION_EXTRACTED", "expression": returned,
        "function_signature": signature_result, "operations": operations,
        "candidate_operation_graph": {"schema": "OBSIDIA_MLIR_NATIVE_OPERATION_GRAPH_CANDIDATE_V1",
            "historical_ir_graph": False, "nodes": nodes, "relations": relations,
            "root_expression": returned},
        "candidate_ir_v2_graph": candidate_graph,
        "candidate_ir_qualification": "GRAPH_STRUCTURE_VALIDATED; native MLIR operations, signless integer types, and effects remain explicitly unqualified",
        "variables": [values[ssa] for ssa, _ in actual_args],
        "constants": [op["constant"] for op in operations if "constant" in op],
        "constraints": [{"kind": "type_equality_from_native_signature", "types": arg_types + [result_type]},
                        {"kind": "native_attributes", "values": [op["attributes_text"] for op in operations if op.get("attributes_text")]}],
        "effects": sorted({op["effect"] for op in operations}),
        "return_type": result_type,
        "verification_evidence": verification_evidence,
        "consumption": {"complete": True, "operation_lines_seen": operation_lines_seen,
                        "operation_lines_consumed": operation_lines_consumed},
        "extraction_scope": "Postprocessing of exact MLIR 18.1.3 generic-printer slices accepted by native mlir-opt --verify-each; straight-line signless scalar integers and explicitly handled forms only"}


def qualify_mlir_extraction_countertests() -> dict[str, Any]:
    """Replay the four reported silent-acceptance counterexamples fail-closed."""
    cases = {
        "unknown_operation": ('''"func.func"() <{function_type = (i32) -> i32, sym_name = "f"}> ({
 ^bb0(%arg0: i32):
 %0 = "arith.custom"(%arg0) : (i32) -> i32
 "func.return"(%0) : (i32) -> ()
}) : () -> ()''', "UNSUPPORTED_NATIVE_OPERATION"),
        "func_call": ('''"func.func"() <{function_type = (i32) -> i32, sym_name = "f"}> ({
 ^bb0(%arg0: i32):
 %0 = "func.call"(%arg0) <{callee = @callee}> : (i32) -> i32
 "func.return"(%0) : (i32) -> ()
}) : () -> ()''', "UNSUPPORTED_NATIVE_OPERATION"),
        "argument_type_mismatch": ('''"func.func"() <{function_type = (i32) -> i32, sym_name = "f"}> ({
 ^bb0(%arg0: i64):
 "func.return"(%arg0) : (i64) -> ()
}) : () -> ()''', "FUNCTION_ARGUMENT_TYPE_MISMATCH"),
        "return_type_mismatch": ('''"func.func"() <{function_type = (i32) -> i64, sym_name = "f"}> ({
 ^bb0(%arg0: i32):
 "func.return"(%arg0) : (i32) -> ()
}) : () -> ()''', "FUNCTION_RESULT_TYPE_MISMATCH"),
    }
    rows = []
    for identity, (block, expected) in cases.items():
        evidence = {"tool": "mlir-opt-18", "exit_code": 0, "argv": ["mlir-opt-18", "--verify-each"],
                    "output_slice_sha256": _sha(block.encode()), "native_verified": True}
        observed = _extract_mlir_native_expression(block, verification_evidence=evidence)["status"]
        rows.append({"identity": identity, "expected_refusal": expected, "observed": observed,
                     "countertest_passed": observed == expected})
    malformed = '''"func.func"() <{function_type = (i32) -> i32, sym_name = "f"}> ({
 ^bb0(%arg0: i32):
 %0 = "arith.addi" (%arg0) malformed
 "func.return"(%arg0) : (i32) -> ()
}) : () -> ()'''
    evidence = {"tool": "mlir-opt-18", "exit_code": 0, "argv": ["mlir-opt-18", "--verify-each"],
                "output_slice_sha256": _sha(malformed.encode()), "native_verified": True}
    malformed_result = _extract_mlir_native_expression(malformed, verification_evidence=evidence)["status"]
    rows.append({"identity": "malformed_unconsumed_operation", "expected_refusal": "UNRECOGNIZED_OR_UNSUPPORTED_OPERATION_LINE",
                 "observed": malformed_result, "countertest_passed": malformed_result == "UNRECOGNIZED_OR_UNSUPPORTED_OPERATION_LINE"})
    return {"schema": "OBSIDIA_MLIR_EXTRACTION_CONTRACT_RESULTS_V1", "cases": rows,
        "countertests_passed": sum(row["countertest_passed"] for row in rows),
        "countertests_total": len(rows), "status": "FAIL_CLOSED_COUNTERTESTS_PASS" if all(row["countertest_passed"] for row in rows) else "COUNTERTEST_FAILURE",
        "native_verifier_remains_authoritative": True,
        "limitation": "countertest evidence exercises the postprocessor refusal contract; it does not claim each synthetic string is accepted by mlir-opt"}


def build_mlir_llvm_canonicalization_corpus(root: pathlib.Path) -> dict[str, Any]:
    fixture = root / "fixtures" / "mlir_arithmetic_law_corpus.mlir"
    artifact_dir = root / "artifacts" / "native_pass_corpus" / "mlir_llvm_arithmetic"
    artifact_dir.mkdir(parents=True, exist_ok=True)
    input_local = artifact_dir / "input.mlir"
    input_local.write_bytes(fixture.read_bytes())
    canonical = artifact_dir / "canonical.mlir"
    llvm_dialect = artifact_dir / "llvm_dialect.mlir"
    llvm_ir = artifact_dir / "translated.ll"
    bitcode = artifact_dir / "translated.bc"
    optimized_ll = artifact_dir / "instcombine.ll"
    optimized_bc = artifact_dir / "instcombine.bc"
    paths = {path: _wsl_path(path) for path in
             (input_local, canonical, llvm_dialect, llvm_ir, bitcode, optimized_ll, optimized_bc)}
    opt_tool = "/usr/lib/llvm-18/bin/mlir-opt"
    commands: list[dict[str, Any]] = []

    def run(stage: str, *args: str, timeout: int = 30) -> subprocess.CompletedProcess[str]:
        result = _wsl(*args, timeout=timeout)
        commands.append({"stage": stage, "argv": list(args), "exit_code": result.returncode,
                         "stdout_sha256": _sha(result.stdout.encode()),
                         "stderr": result.stderr[-1000:]})
        if result.returncode != 0: raise RuntimeError(f"NATIVE_PASS_CORPUS_{stage.upper()}_FAILED:{result.stderr[-600:]}")
        return result

    source_generic = run("parse_verify", opt_tool, paths[input_local], "--verify-each",
                         "--mlir-print-op-generic", "-o", "-").stdout
    run("canonicalize", opt_tool, paths[input_local], "--canonicalize", "--verify-each", "-o", paths[canonical])
    canonical_generic = run("canonical_generic_verify", opt_tool, paths[canonical], "--verify-each",
                            "--mlir-print-op-generic", "-o", "-").stdout
    run("lower_to_llvm_dialect", opt_tool, paths[canonical], "--convert-to-llvm", "--verify-each", "-o", paths[llvm_dialect])
    translated = run("translate_to_llvm_ir", "/usr/bin/mlir-translate-18", "--mlir-to-llvmir", paths[llvm_dialect])
    llvm_ir.write_text(translated.stdout, encoding="utf-8")
    run("llvm_assemble", "/usr/bin/llvm-as-18", paths[llvm_ir], "-o", paths[bitcode])
    optimized = run("instcombine_verify", "/usr/bin/opt-18", "-passes=instcombine", "-verify-each", "-S",
                    paths[bitcode], "-o", "-")
    optimized_ll.write_text(optimized.stdout, encoding="utf-8")
    run("reassemble_optimized", "/usr/bin/llvm-as-18", paths[optimized_ll], "-o", paths[optimized_bc])

    generic_pattern = r'"func\.func"\(\)\s*<\{[^}]*sym_name = "([^"]+)"[^}]*\}>'
    source_funcs = _function_blocks(source_generic, "", generic_pattern)
    canonical_funcs = _function_blocks(canonical_generic, "", generic_pattern)
    llvm_pattern = r"define\s+[^@\n]+@([A-Za-z0-9_.$]+)\s*\([^\n]*\)[^{]*\{"
    llvm_funcs = _function_blocks(translated.stdout, "", llvm_pattern)
    instcombine_funcs = _function_blocks(optimized.stdout, "", llvm_pattern)
    expected_source_ops = {"add_zero": "arith.addi", "sub_zero": "arith.subi", "mul_zero": "arith.muli",
        "mul_one": "arith.muli", "div_one": "arith.divsi", "rem_one": "arith.remsi",
        "and_zero": "arith.andi", "or_zero": "arith.ori", "xor_zero": "arith.xori",
        "signed_less_self": "arith.cmpi", "add_two_variables": "arith.addi"}
    profiles = []
    for name, operation in expected_source_ops.items():
        before, after = source_funcs.get(name, ""), canonical_funcs.get(name, "")
        lower, optimized_body = llvm_funcs.get(name, ""), instcombine_funcs.get(name, "")
        if not before or not after or not lower or not optimized_body:
            raise RuntimeError("NATIVE_PASS_CORPUS_FUNCTION_MISSING:" + name)
        source_present = operation in before
        canonical_present = operation in after
        returned = re.search(r'"func\.return"\((%arg[0-9]+|%[0-9]+)\)', after)
        source_native = _extract_mlir_native_expression(before, verification_evidence={
            "tool": opt_tool, "exit_code": 0,
            "argv": [opt_tool, paths[input_local], "--verify-each", "--mlir-print-op-generic", "-o", "-"],
            "output_slice_sha256": _sha(before.encode()), "native_verified": True})
        result_native = _extract_mlir_native_expression(after, verification_evidence={
            "tool": opt_tool, "exit_code": 0,
            "argv": [opt_tool, paths[canonical], "--verify-each", "--mlir-print-op-generic", "-o", "-"],
            "output_slice_sha256": _sha(after.encode()), "native_verified": True})
        source_expr = source_native.get("expression")
        result_expr = result_native.get("expression")
        expression_relation = {
            "relation": "RETURNED_EXPRESSION_TRANSFORMED_TO",
            "source": source_expr, "result": result_expr,
            "same_typed_signature": source_native.get("function_signature") == result_native.get("function_signature"),
            "structurally_changed": source_expr != result_expr,
            "status": "NATIVE_STRUCTURE_PAIR_EXTRACTED_CANDIDATE_RELATION"
                if source_native.get("status") == result_native.get("status") == "TYPED_NATIVE_EXPRESSION_EXTRACTED"
                else "EXPRESSION_EXTRACTION_INCOMPLETE",
        }
        profiles.append({"identity": "mlir18:" + name, "source_operation": operation,
            "source_operation_present": source_present, "canonical_operation_present": canonical_present,
            "canonical_return_operand": returned.group(1) if returned else None,
            "mlir_verifiers": "PASS", "llvm_verifier": "PASS",
            "instcombine_operation_present": bool(re.search(r"\b(add|sub|mul|sdiv|srem|and|or|xor|icmp)\b", optimized_body)),
            "classification": "STRUCTURAL_CANONICALIZATION_OBSERVED" if source_present and not canonical_present
                else "OPERATION_RETAINED_OR_NOT_CANONICALIZED_IN_THIS_PROFILE",
            "semantic_equivalence_theorem": False, "behavioral_execution": False,
            "source_native_representation": source_native,
            "result_native_representation": result_native,
            "candidate_transformation_relation": expression_relation,
            "source_slice_sha256": _sha(before.encode()), "canonical_slice_sha256": _sha(after.encode()),
            "llvm_slice_sha256": _sha(lower.encode()), "instcombine_slice_sha256": _sha(optimized_body.encode())})

    artifact_rows = []
    for path in (input_local, canonical, llvm_dialect, llvm_ir, bitcode, optimized_ll, optimized_bc):
        artifact_rows.append({"path": path.relative_to(root).as_posix(), "size_bytes": path.stat().st_size,
                              "sha256": _sha(path.read_bytes())})
    commands_path = artifact_dir / "commands.json"
    commands_path.write_text(json.dumps(commands, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    artifact_rows.append({"path": commands_path.relative_to(root).as_posix(), "size_bytes": commands_path.stat().st_size,
                          "sha256": _sha(commands_path.read_bytes())})
    return {"schema": "OBSIDIA_MLIR_LLVM_CANONICALIZATION_CORPUS_V1",
        "status": "NATIVE_PARSE_CANONICALIZE_LOWER_VERIFY_PROFILE_PASS",
        "mlir_version": "18.1.3", "llvm_version": "18.1.3", "profiles": profiles,
        "artifacts": artifact_rows, "commands": commands,
        "programs_executed": False, "semantic_equivalence_proved": False,
        "coverage": "11 controlled functions spanning add, sub, mul, signed div/rem, bitwise operations, comparison and two-variable addition; not exhaustive over MLIR/LLVM operations",
        "native_expression_extraction": "generic MLIR SSA operands, types, constants, attributes, return expressions and dataflow relations extracted for explicitly supported straight-line forms; unmapped operators stay native/unknown"}


def qualify_integer_laws_from_observed_profiles(root: pathlib.Path, corpus: dict[str, Any]) -> dict[str, Any]:
    """Generate Lean obligations from extracted source/result SSA expressions.

    The native-op-to-Int table is typed, explicit, and partial. No theorem text
    or per-profile equation is selected from a hard-coded list.
    """
    lean = pathlib.Path(r"C:\Users\User\.elan\toolchains\leanprover--lean4---v4.36.0\bin\lean.exe")
    if not lean.is_file(): return {"status": "LEAN_TOOLCHAIN_NOT_AVAILABLE", "theorem_count": 0}
    def render(expr: dict[str, Any], variable_names: dict[str, str]) -> str | None:
        if not isinstance(expr, dict): return None
        if expr.get("kind") == "constant" and type(expr.get("value")) is int:
            return f"({expr['value']} : Int)"
        if expr.get("kind") == "variable":
            return variable_names.get(expr.get("name"))
        if expr.get("kind") != "application": return None
        mapping = _NATIVE_TO_MATH.get(expr.get("native_operation"))
        symbol = mapping.get("lean_int") if mapping else None
        arguments = expr.get("arguments")
        if symbol not in {"+", "-", "*"} or not isinstance(arguments, list) or len(arguments) != 2:
            return None
        left, right = render(arguments[0], variable_names), render(arguments[1], variable_names)
        if left is None or right is None: return None
        return f"({left} {symbol} {right})"

    lines: list[str] = []
    selected: list[dict[str, Any]] = []
    obligations: list[dict[str, Any]] = []
    for profile in corpus.get("profiles", []):
        native_source = profile.get("source_native_representation", {})
        native_result = profile.get("result_native_representation", {})
        source_expr, result_expr = native_source.get("expression"), native_result.get("expression")
        signature = native_source.get("function_signature") or {}
        args = signature.get("arguments", [])
        var_names = {f"v{i}": f"x{i}" for i in range(len(args))}
        lhs, rhs = render(source_expr, var_names), render(result_expr, var_names)
        source_type = signature.get("result")
        changed = profile.get("candidate_transformation_relation", {}).get("structurally_changed") is True
        compatible = (changed and native_source.get("status") == native_result.get("status") == "TYPED_NATIVE_EXPRESSION_EXTRACTED"
                      and signature == native_result.get("function_signature") and source_type == "i32"
                      and lhs is not None and rhs is not None)
        obligation = {"profile": profile.get("identity"),
            "source_expression": source_expr, "result_expression": result_expr,
            "relation": "source_result_equality", "variables": list(var_names.values()),
            "source_result_type": source_type,
            "operator_mapping_contract": "explicit partial map for addi/subi/muli to Lean Int",
            "status": "GENERATED_CANDIDATE_OBLIGATION" if compatible else "NOT_GENERATED_MAPPING_OR_TYPE_GAP",
            "reason": None if compatible else "requires extracted i32 expressions over mapped add/sub/mul only"}
        obligations.append(obligation)
        if not compatible: continue
        theorem = "eq_" + re.sub(r"[^A-Za-z0-9_]", "_", profile.get("identity", "profile"))
        binders = " ".join(f"({name} : Int)" for name in var_names.values())
        lines += [f"theorem {theorem} {binders} : {lhs} = {rhs} := by", "  simp",
                  f"#print axioms {theorem}", ""]
        selected.append({"profile": profile["identity"], "name": theorem,
                         "statement": f"{lhs} = {rhs}", "native_source_expression": source_expr,
                         "native_result_expression": result_expr,
                         "variables": list(var_names.values())})
    output = root / "references" / "formal" / "IR_MLIR_INTEGER_CANONICALIZATION_LAWS_V1.lean"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines), encoding="utf-8")
    completed = subprocess.run([str(lean), "-DwarningAsError=true", str(output)],
                               capture_output=True, text=True, timeout=30)
    axiom_rows = {}
    for theorem in selected:
        name = theorem["name"]
        match = re.search(r"'" + re.escape(name) + r"' depends on axioms: \[(.*?)\]", completed.stdout)
        axiom_rows[name] = [] if match is None else [x.strip() for x in match.group(1).split(",") if x.strip()]
        theorem["axioms"] = axiom_rows[name]
    status = ("LEAN_NATIVE_EXPRESSION_OBLIGATIONS_PASS" if completed.returncode == 0
              and len(selected) > 0 else "LEAN_NATIVE_EXPRESSION_OBLIGATIONS_FAILED_OR_EMPTY")
    return {"schema": "OBSIDIA_IR_MLIR_LEAN_INTEGER_LAW_QUALIFICATION_V1",
        "status": status,
        "toolchain": "Lean 4.36.0", "exit_code": completed.returncode,
        "theorem_count": len(selected), "theorems": selected,
        "generated_obligations": obligations,
        "obligation_count": len(obligations),
        "generated_source": output.relative_to(root).as_posix(), "source_sha256": _sha(output.read_bytes()),
        "stdout": completed.stdout, "stderr": completed.stderr,
        "interpretation_mapping": "explicit partial typed map for MLIR arith.addi/subi/muli; comparisons, division, remainder and bitwise operators remain unmapped in this Lean fragment",
        "equation_generation": "native source/result expression ASTs are rendered generically; no per-profile theorem equation is hard-coded",
        "scope": "Lean Int identities generated from extracted i32 fixture expressions; not BitVec, LLVM, MLIR runtime equivalence or industrial translation validation"}
