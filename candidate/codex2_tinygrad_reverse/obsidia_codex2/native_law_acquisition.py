"""Bounded extraction of Tinygrad simplification fixtures from native UOps.

Each row is an observed native input/output pair, not a universal rewrite law.
The probe builds UOps and calls simplify only; it does not realize a Tensor or
execute a backend kernel.
"""
from __future__ import annotations

from typing import Any


_UOP_MATH_OPERATORS = {
    "ADD": "add", "SUB": "sub", "MUL": "mul", "DIV": "div",
    "FDIV": "float_div", "FLOORDIV": "floor_div", "TRUNCDIV": "trunc_div",
    "MOD": "mod", "FLOORMOD": "floor_mod", "TRUNCMOD": "trunc_mod",
    "AND": "bit_and", "OR": "bit_or", "XOR": "bit_xor", "CMPLT": "less_than",
    "CMPNE": "not_equal", "CMPEQ": "equal", "MAX": "max", "NEG": "neg",
}


def extract_uop_math_expression(graph: dict[str, Any]) -> dict[str, Any]:
    """Project a supported exported UOp DAG to a typed math-expression candidate."""
    nodes = graph.get("nodes")
    relations = graph.get("relations")
    if not isinstance(nodes, list) or not isinstance(relations, list):
        return {"status": "GRAPH_RECORD_MALFORMED", "expression": None}
    by_id = {node.get("node_id"): node for node in nodes if isinstance(node, dict)}
    if len(by_id) != len(nodes): return {"status": "NODE_ID_MISSING_OR_DUPLICATED", "expression": None}
    data_edges = [r for r in relations if r.get("relation") == "UOP_SOURCE_DEPENDENCY"]
    producers = {r.get("from_node") for r in data_edges}
    terminals = [n for n in nodes if n.get("node_id") not in producers and n.get("native_op") != "STACK"]
    if len(terminals) != 1:
        return {"status": "ROOT_NOT_UNIQUELY_INFERRED", "expression": None,
                "terminal_nodes": [n.get("node_id") for n in terminals]}
    operands: dict[str, list[dict[str, Any]]] = {}
    for relation in data_edges:
        operands.setdefault(relation.get("to_node"), []).append(relation)
    for values in operands.values(): values.sort(key=lambda r: r.get("operand_index", -1))
    active: set[str] = set()

    def decode_arg(value: Any) -> Any:
        if isinstance(value, dict) and "$record" in value:
            record = value["$record"]
            fields = record.get("fields", {}) if isinstance(record, dict) else {}
            return {key: decode_arg(item) for key, item in fields.items()}
        if isinstance(value, dict) and "$tuple" in value:
            return [decode_arg(item) for item in value["$tuple"]]
        if isinstance(value, dict) and "$enum" in value:
            return value["$enum"].get("member")
        if isinstance(value, dict) and "$dtype" in value:
            return value["$dtype"]
        if isinstance(value, (str, int, float, bool)) or value is None: return value
        return {"status": "OPAQUE_ARGUMENT", "native_type": type(value).__name__}

    def visit(node_id: str) -> dict[str, Any]:
        if node_id in active: raise ValueError("UOP_EXPRESSION_CYCLE")
        if node_id not in by_id: raise ValueError("UOP_EXPRESSION_DANGLING_OPERAND")
        node = by_id[node_id]
        op = node.get("native_op")
        dtype = node.get("dtype_descriptor")
        shape = node.get("shape")
        if op == "STACK": return {"kind": "context", "identity": node_id, "native_type": dtype}
        if op == "CONST":
            value = decode_arg(node.get("arg"))
            if type(value) not in (int, float, bool):
                raise ValueError("UOP_CONSTANT_ARGUMENT_NOT_SCALAR")
            return {"kind": "constant", "value": value, "type": dtype, "shape": shape,
                    "native_operation": op, "identity": node_id}
        if op == "BUFFER":
            arg = decode_arg(node.get("arg"))
            if not isinstance(arg, dict) or not isinstance(arg.get("name"), str):
                raise ValueError("UOP_BUFFER_PARAMETER_IDENTITY_INCOMPLETE")
            return {"kind": "variable", "name": arg["name"], "identity": node_id,
                    "type": dtype, "shape": shape,
                    "parameter_contract": {key: arg.get(key) for key in
                        ("slot", "addrspace", "vmin_vmax", "multiple_of", "volatile", "axis", "device")}}
        edges = operands.get(node_id, [])
        if op not in _UOP_MATH_OPERATORS:
            raise ValueError("UOP_NATIVE_OPERATION_UNMAPPED:" + str(op))
        active.add(node_id)
        try: args = [visit(edge["from_node"]) for edge in edges]
        finally: active.remove(node_id)
        if op in {"NEG"} and len(args) != 1: raise ValueError("UOP_NATIVE_ARITY_MISMATCH:" + op)
        if op not in {"NEG"} and len(args) != 2: raise ValueError("UOP_NATIVE_ARITY_MISMATCH:" + op)
        if any(arg.get("kind") == "context" for arg in args):
            raise ValueError("UOP_CONTEXT_USED_AS_MATH_OPERAND")
        return {"kind": "application", "native_operation": op,
                "operator": _UOP_MATH_OPERATORS[op], "arguments": args,
                "type": dtype, "shape": shape, "identity": node_id,
                "semantic_status": "EXPLICIT_OPERATOR_NAME_TYPE_PRESERVED_SEMANTICS_NOT_QUALIFIED"}

    try:
        expression = visit(terminals[0]["node_id"])
    except ValueError as exc:
        return {"status": "EXPRESSION_PROJECTION_REFUSED", "reason": str(exc),
                "root_identity": terminals[0].get("node_id"), "expression": None}
    return {"status": "TYPED_MATH_EXPRESSION_CANDIDATE",
        "expression": expression, "root_identity": terminals[0]["node_id"],
        "root_inference": "unique terminal under exported UOp source-dependency edges; terminal contract is not an authenticated source-root record",
        "input_operation_relations": data_edges,
        "interpretation": "typed operation and value structure extracted; native semantics and historical IR mapping remain unqualified"}


def acquire_tinygrad_simplification_profiles() -> dict[str, Any]:
    from tinygrad.dtype import dtypes
    from tinygrad.uop.ops import Ops, UOp
    from .uop_graph import export_uop_graph

    x = UOp.variable("x", -100, 100, dtype=dtypes.int)
    y = UOp.variable("y", -100, 100, dtype=dtypes.int)
    zero = UOp.const(0, dtype=dtypes.int)
    one = UOp.const(1, dtype=dtypes.int)
    probes = [
        ("ADD_ZERO", Ops.ADD, (x, zero), dtypes.int),
        ("SUB_ZERO", Ops.SUB, (x, zero), dtypes.int),
        ("MUL_ZERO", Ops.MUL, (x, zero), dtypes.int),
        ("MUL_ONE", Ops.MUL, (x, one), dtypes.int),
        ("FLOORDIV_ONE", Ops.FLOORDIV, (x, one), dtypes.int),
        ("FLOORMOD_ONE", Ops.FLOORMOD, (x, one), dtypes.int),
        ("AND_ZERO", Ops.AND, (x, zero), dtypes.int),
        ("OR_ZERO", Ops.OR, (x, zero), dtypes.int),
        ("XOR_ZERO", Ops.XOR, (x, zero), dtypes.int),
        ("CMPLT_SELF", Ops.CMPLT, (x, x), dtypes.bool),
        ("CMPNE_SELF", Ops.CMPNE, (x, x), dtypes.bool),
        ("CMPEQ_SELF", Ops.CMPEQ, (x, x), dtypes.bool),
        ("MAX_SELF", Ops.MAX, (x, x), dtypes.int),
        ("ADD_TWO_VARIABLES", Ops.ADD, (x, y), dtypes.int),
        ("MUL_TWO_VARIABLES", Ops.MUL, (x, y), dtypes.int),
    ]
    rows = []
    for name, op, src, dtype in probes:
        before = UOp(op, dtype=dtype, src=src)
        after = before.simplify()
        source = export_uop_graph(before, source_ref=f"tinygrad-native-probe:{name}:source",
                                  tinygrad_version="0.14.0", include_arguments=True)
        target = export_uop_graph(after, source_ref=f"tinygrad-native-probe:{name}:result",
                                  tinygrad_version="0.14.0", include_arguments=True)
        # graph_sha256 includes source_ref provenance. Compare the native graph
        # structure and relations directly when classifying a rewrite.
        changed = (source["nodes"], source["relations"]) != (target["nodes"], target["relations"])
        rows.append({
            "identity": "tinygrad-0.14.0:simplify:" + name.lower(),
            "native_operation": op.name,
            "native_dtype": str(dtype),
            "input_graph_sha256": source["graph_sha256"],
            "result_graph_sha256": target["graph_sha256"],
            "structural_graph_changed": changed,
            "input_root_op": before.op.name,
            "result_root_op": after.op.name,
            "input_type": source["nodes"][-1].get("dtype_descriptor"),
            "result_type": target["nodes"][-1].get("dtype_descriptor"),
            "changed": changed,
            "qualification": "NATIVE_FIXTURE_TRANSFORMATION_OBSERVED" if changed else "NO_TRANSFORMATION_OBSERVED_IN_FIXTURE",
            "general_law_qualified": False,
            "conditions_known": {"tinygrad_version": "0.14.0", "dtype": str(dtype),
                                 "variable_range": [-100, 100], "constructed_operands": len(src)},
            "source_graph": source,
            "result_graph": target,
            "source_math_expression": extract_uop_math_expression(source),
            "result_math_expression": extract_uop_math_expression(target),
            "provenance": {"engine": "Tinygrad UOp.simplify", "version": "0.14.0",
                           "mechanism": "native UOp constructor and simplify; structural graph hashes recomputed"},
            "execution": False,
        })
    observed = [row for row in rows if row["changed"]]
    return {
        "schema": "OBSIDIA_TINYGRAD_NATIVE_SIMPLIFICATION_ACQUISITION_V1",
        "engine": "Tinygrad 0.14.0",
        "status": "FIXTURE_OBSERVATIONS_EXTRACTED_NOT_GENERAL_LAWS",
        "catalogued_probe_count": len(rows),
        "transformation_observed_count": len(observed),
        "no_transformation_observed_count": len(rows) - len(observed),
        "distinct_native_operations": len({row["native_operation"] for row in rows}),
        "profiles": rows,
        "scope": "controlled immutable UOp construction and simplify; no realization, backend codegen, or execution",
        "general_law_claimed": False,
    }
