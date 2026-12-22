"""Closed, typed research grammar over the unchanged historical IR alphabet.

This is an isolated candidate data model, not an adopted canonical grammar.
It deliberately carries native identity and typed relations alongside the
historical primitive so that fidelity claims can be tested explicitly.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any

HISTORICAL = frozenset({"VALUE", "STATE", "READ", "WRITE", "FLOW", "COND",
                        "LOOP", "CALL", "RETURN", "EVENT", "TIME", "ERROR"})
RELATIONS = frozenset({"DATA_DEPENDENCY", "CONTROL_SUCCESSOR", "CONTAINS",
                       "REFERENCES", "ALIASES", "ORDERED_AFTER", "SYNCHRONIZES",
                       "TRANSFORMS_VERSION", "EQUIVALENT_TO"})
EFFECTS = frozenset({"PURE", "READ", "WRITE", "ATOMIC", "SYNCHRONIZE",
                     "ALLOCATE", "DESTROY", "UNKNOWN"})
OPCODE_STATUSES = frozenset({"INTRINSIC_QUALIFIED", "NATIVE_RECOGNIZED_UNQUALIFIED",
                             "CANDIDATE_EXTENSION", "UNKNOWN_OPAQUE"})
OPCODE_CONTRACTS = {
    "CONST": (0, 0, "constant"), "ADD": (2, 2, "numeric_binary"),
    "SUB": (2, 2, "numeric_binary"), "MUL": (2, 2, "numeric_binary"),
    "CMPLT": (2, 2, "comparison"), "CMPNE": (2, 2, "comparison"),
    "CMPEQ": (2, 2, "comparison"), "NEG": (1, 1, "numeric_unary"),
    "CAST": (1, 1, "cast"), "WHERE": (3, 3, "select"),
}
# Deliberately partial: only the mappings exercised in the native graph
# adapter have a candidate role. Other opcodes remain explicitly unmapped.
OPCODE_PRIMITIVES = {
    "CONST": "VALUE", "PARAM": "VALUE", "ADD": "VALUE", "SUB": "VALUE",
    "MUL": "VALUE", "DIV": "VALUE", "FDIV": "VALUE", "TRUNCDIV": "VALUE",
    "MOD": "VALUE", "TRUNCMOD": "VALUE", "POW": "VALUE", "MAX": "VALUE",
    "CMPLT": "VALUE", "CMPNE": "VALUE", "CMPEQ": "VALUE", "AND": "VALUE",
    "OR": "VALUE", "XOR": "VALUE",
    "LOAD": "READ", "STORE": "WRITE", "IF": "COND", "RANGE": "LOOP",
    "BACKEDGE": "LOOP", "CALL": "CALL",
}
CAST_KINDS = frozenset({"BIT_REINTERPRET", "SIGN_EXTEND", "ZERO_EXTEND", "TRUNCATE"})


class GrammarError(ValueError):
    pass


def _effective_opcode_status(node: "Node") -> str:
    status = node.opcode_status
    if status is not None:
        if status not in OPCODE_STATUSES:
            raise GrammarError("OPCODE_STATUS_INVALID")
        return status
    if node.opcode == "CAST" and node.metadata is None:
        return "NATIVE_RECOGNIZED_UNQUALIFIED"
    if node.opcode in OPCODE_CONTRACTS:
        return "INTRINSIC_QUALIFIED"
    if node.opcode.startswith(("PYAST:", "TYPESCRIPT:")):
        return "NATIVE_RECOGNIZED_UNQUALIFIED"
    raise GrammarError("OPCODE_STATUS_REQUIRED")


def _is_numeric_type(ty: "TypeDesc") -> bool:
    if ty.family in {"int", "float"}:
        return True
    if ty.family == "vector" and ty.element:
        return ty.element.lower().startswith(("int", "uint", "float", "half", "double", "bfloat"))
    return False


def _validate_operator_contract(node: "Node", contract: str, nodes: dict[str, "Node"]) -> None:
    operands = [nodes[item] for item in node.operands]
    if node.effect != "PURE":
        raise GrammarError("QUALIFIED_OPERATOR_EFFECT_MUST_BE_PURE")
    if contract == "constant":
        if node.argument is None:
            raise GrammarError("CONSTANT_VALUE_MISSING")
        ty, value = node.result_type, node.argument
        if ty.family == "int":
            if type(value) is not int:
                raise GrammarError("CONSTANT_VALUE_TYPE_MISMATCH")
            low = -(1 << (ty.bits - 1)) if ty.signed else 0
            high = (1 << (ty.bits - 1)) - 1 if ty.signed else (1 << ty.bits) - 1
            if not low <= value <= high:
                raise GrammarError("CONSTANT_VALUE_OUT_OF_RANGE")
        elif ty.family == "float":
            if type(value) not in (int, float):
                raise GrammarError("CONSTANT_VALUE_TYPE_MISMATCH")
        elif ty.family == "bool":
            if type(value) is not bool:
                raise GrammarError("CONSTANT_VALUE_TYPE_MISMATCH")
        else:
            raise GrammarError("CONSTANT_TYPE_UNSUPPORTED_BY_CANDIDATE_CONTRACT")
        return
    if contract in {"numeric_binary", "comparison"}:
        left, right = operands
        if left.result_type != right.result_type:
            raise GrammarError("BINARY_OPERAND_TYPE_MISMATCH")
        if not _is_numeric_type(left.result_type):
            raise GrammarError("OPERATOR_OPERAND_TYPE_INCOMPATIBLE")
        expected = left.result_type
        if contract == "numeric_binary":
            if node.result_type != expected:
                raise GrammarError("OPERATOR_RESULT_TYPE_INCOMPATIBLE")
        else:
            if node.result_type.family != "bool" or node.result_type.shape != expected.shape:
                raise GrammarError("COMPARISON_RESULT_TYPE_INCOMPATIBLE")
        return
    if contract == "numeric_unary":
        if not _is_numeric_type(operands[0].result_type) or node.result_type != operands[0].result_type:
            raise GrammarError("UNARY_OPERATOR_TYPE_INCOMPATIBLE")
        return
    if contract == "select":
        condition, when_true, when_false = operands
        if condition.result_type.family != "bool":
            raise GrammarError("SELECT_CONDITION_NOT_BOOLEAN")
        if when_true.result_type != when_false.result_type or node.result_type != when_true.result_type:
            raise GrammarError("SELECT_BRANCH_TYPE_INCOMPATIBLE")
        return
    if contract == "cast":
        metadata = node.metadata
        required = {"$cast_contract"}
        if type(metadata) is not dict or set(metadata) != required or type(metadata["$cast_contract"]) is not str:
            raise GrammarError("CAST_CONTRACT_REQUIRED")
        kind = metadata["$cast_contract"]
        if kind not in CAST_KINDS:
            raise GrammarError("CAST_CONTRACT_UNSUPPORTED")
        source, target = operands[0].result_type, node.result_type
        if source.family != "int" or target.family != "int":
            raise GrammarError("CAST_INTEGER_FAMILY_REQUIRED")
        if kind == "BIT_REINTERPRET" and source.bits != target.bits:
            raise GrammarError("CAST_BIT_REINTERPRET_WIDTH_MISMATCH")
        if kind == "SIGN_EXTEND" and (source.bits >= target.bits or source.signed is not True):
            raise GrammarError("CAST_SIGN_EXTEND_CONTRACT_MISMATCH")
        if kind == "ZERO_EXTEND" and (source.bits >= target.bits or source.signed is not False):
            raise GrammarError("CAST_ZERO_EXTEND_CONTRACT_MISMATCH")
        if kind == "TRUNCATE" and source.bits <= target.bits:
            raise GrammarError("CAST_TRUNCATE_CONTRACT_MISMATCH")


def _assess_constraint(node: "Node", constraint: Any, nodes: dict[str, "Node"]) -> str:
    if type(constraint) is not tuple or len(constraint) != 2 or type(constraint[0]) is not str:
        raise GrammarError("CONSTRAINT_FORM_INVALID")
    name, value = constraint
    allowed = {"width_positive", "shape_equals", "alignment_at_least",
               "address_space_equals", "target_feature", "operand_type_equals"}
    if name not in allowed or not _is_closed_native_value(value):
        raise GrammarError("CONSTRAINT_FORM_INVALID")
    if name == "width_positive":
        if type(value) is not bool:
            raise GrammarError("CONSTRAINT_VALUE_INVALID")
        if not value:
            raise GrammarError("CONSTRAINT_VIOLATED")
        if node.result_type.bits is None:
            return "UNVERIFIABLE"
        if node.result_type.bits <= 0:
            raise GrammarError("CONSTRAINT_VIOLATED")
        return "SATISFIED"
    if name == "shape_equals":
        if type(value) is not list or any(type(x) is not int or x < 0 for x in value):
            raise GrammarError("CONSTRAINT_VALUE_INVALID")
        if node.result_type.shape is None:
            return "UNVERIFIABLE"
        if tuple(value) != node.result_type.shape:
            raise GrammarError("CONSTRAINT_VIOLATED")
        return "SATISFIED"
    if name == "address_space_equals":
        if type(value) is not str:
            raise GrammarError("CONSTRAINT_VALUE_INVALID")
        if node.result_type.family != "pointer" or node.result_type.address_space is None:
            return "UNVERIFIABLE"
        if value != node.result_type.address_space:
            raise GrammarError("CONSTRAINT_VIOLATED")
        return "SATISFIED"
    if name == "alignment_at_least":
        if type(value) is not int or value <= 0:
            raise GrammarError("CONSTRAINT_VALUE_INVALID")
        return "UNVERIFIABLE"
    if name == "target_feature":
        if type(value) is not str or not value:
            raise GrammarError("CONSTRAINT_VALUE_INVALID")
        return "UNVERIFIABLE"
    if name == "operand_type_equals":
        if type(value) is not dict or set(value) != {"index", "expected_type"}:
            raise GrammarError("CONSTRAINT_VALUE_INVALID")
        index = value["index"]
        type_record = value["expected_type"]
        if (type(index) is not int or not 0 <= index < len(node.operands)
                or type(type_record) is not dict or set(type_record) != {"$type_desc"}
                or type(type_record["$type_desc"]) is not dict):
            raise GrammarError("CONSTRAINT_VALUE_INVALID")
        try:
            raw_type = dict(type_record["$type_desc"])
            raw_type["shape"] = None if raw_type["shape"] is None else tuple(raw_type["shape"])
            expected_type = TypeDesc(**raw_type)
            expected_type.validate()
        except (KeyError, TypeError, GrammarError) as exc:
            raise GrammarError("CONSTRAINT_VALUE_INVALID") from exc
        operand = nodes[node.operands[index]]
        if operand.result_type != expected_type:
            raise GrammarError("CONSTRAINT_VIOLATED")
        return "SATISFIED"
    return "UNVERIFIABLE"


@dataclass(frozen=True)
class TypeDesc:
    family: str
    name: str
    bits: int | None = None
    signed: bool | None = None
    lanes: int | None = None
    shape: tuple[int, ...] | None = None
    address_space: str | None = None
    element: str | None = None
    native_bitsize: int | None = None
    native_priority: int | None = None
    native_format: str | None = None

    def validate(self) -> None:
        if self.family not in {"unit", "bool", "int", "float", "vector", "tensor",
                               "pointer", "tuple", "function", "opaque", "unknown"}:
            raise GrammarError("TYPE_FAMILY_UNSUPPORTED")
        if not self.name or (self.bits is not None and (type(self.bits) is not int or self.bits <= 0)):
            raise GrammarError("TYPE_DESCRIPTOR_INVALID")
        if self.shape is not None and any(type(x) is not int or x < 0 for x in self.shape):
            raise GrammarError("TYPE_SHAPE_INVALID")
        if self.lanes is not None and (type(self.lanes) is not int or self.lanes <= 0):
            raise GrammarError("TYPE_LANES_INVALID")
        if self.family == "int" and (self.bits is None or type(self.signed) is not bool):
            raise GrammarError("INTEGER_TYPE_WIDTH_OR_SIGN_MISSING")
        if self.family == "float" and self.bits is None:
            raise GrammarError("FLOAT_TYPE_WIDTH_MISSING")
        if self.family == "bool" and self.signed is not None:
            raise GrammarError("BOOLEAN_TYPE_SIGN_INVALID")
        if self.family in {"vector", "tensor"} and (not self.element or self.shape is None):
            raise GrammarError("TYPE_ELEMENT_OR_SHAPE_MISSING")
        if self.family == "vector" and self.lanes is not None and self.shape:
            if len(self.shape) == 1 and self.lanes != self.shape[0]:
                raise GrammarError("TYPE_LANES_SHAPE_MISMATCH")
        if self.family == "pointer" and (self.address_space is None or self.element is None):
            raise GrammarError("TYPE_ADDRESS_SPACE_OR_ELEMENT_MISSING")


@dataclass(frozen=True)
class Node:
    identity: str
    scope: str
    primitive: str | None
    opcode: str
    result_type: TypeDesc
    operands: tuple[str, ...] = ()
    argument: Any = None
    tag: Any = None
    metadata: Any = None
    effect: str = "UNKNOWN"
    constraints: tuple[tuple[str, Any], ...] = ()
    provenance: str = ""
    opcode_status: str | None = None
    operand_relation_kind: str = "DATA_DEPENDENCY"


@dataclass(frozen=True)
class Relation:
    kind: str
    source: str
    target: str
    role: str = ""
    index: int | None = None


@dataclass(frozen=True)
class Graph:
    schema: str
    nodes: tuple[Node, ...]
    relations: tuple[Relation, ...]
    roots: tuple[str, ...]
    native_context: tuple[tuple[str, Any], ...] = ()

    def constraint_assessments(self) -> tuple[dict[str, Any], ...]:
        node_map = {node.identity: node for node in self.nodes}
        return tuple({"node": node.identity, "name": name,
                      "status": _assess_constraint(node, constraint, node_map)}
                     for node in self.nodes for constraint in node.constraints
                     for name in (constraint[0] if type(constraint) is tuple and constraint else "",))

    def qualification_report(self) -> dict[str, Any]:
        self.validate()
        operations = [{"identity": node.identity, "opcode": node.opcode,
                       "status": _effective_opcode_status(node)} for node in self.nodes]
        unqualified = [row for row in operations if row["status"] != "INTRINSIC_QUALIFIED"]
        constraints = list(self.constraint_assessments())
        incomplete = bool(unqualified) or any(row["status"] == "UNVERIFIABLE" for row in constraints)
        return {"status": "STRUCTURE_AND_RULES_CHECKED_WITH_UNQUALIFIED_ELEMENTS" if incomplete
                else "CANDIDATE_CONTRACTS_CHECKED",
                "structural_validation": "PASS",
                "operation_semantics": operations,
                "unqualified_operations": unqualified,
                "constraint_assessments": constraints,
                "universal_semantics_claimed": False,
                "behavioral_equivalence_claimed": False}

    def validate(self) -> None:
        if self.schema != "OBSIDIA_IR_TYPED_GRAMMAR_CANDIDATE_V1":
            raise GrammarError("SCHEMA_INVALID")
        ids = [n.identity for n in self.nodes]
        if len(set(ids)) != len(ids) or any(not x for x in ids):
            raise GrammarError("NODE_IDENTITY_INVALID")
        known = set(ids)
        if not self.roots or any(x not in known for x in self.roots):
            raise GrammarError("ROOT_REFERENCE_INVALID")
        node_map = {node.identity: node for node in self.nodes}
        for node in self.nodes:
            if node.primitive is not None and node.primitive not in HISTORICAL:
                raise GrammarError("NON_HISTORICAL_PRIMITIVE")
            if node.effect not in EFFECTS:
                raise GrammarError("EFFECT_INVALID")
            node.result_type.validate()
            opcode_status = _effective_opcode_status(node)
            if opcode_status == "INTRINSIC_QUALIFIED" and node.opcode not in OPCODE_CONTRACTS:
                raise GrammarError("OPCODE_NOT_IN_QUALIFIED_CONTRACT_REGISTRY")
            if opcode_status in {"UNKNOWN_OPAQUE", "CANDIDATE_EXTENSION"} and node.opcode in OPCODE_CONTRACTS:
                raise GrammarError("KNOWN_OPCODE_STATUS_CONFLICT")
            if node.operand_relation_kind not in {"DATA_DEPENDENCY", "CONTAINS"}:
                raise GrammarError("OPERAND_RELATION_KIND_INVALID")
            if opcode_status != "INTRINSIC_QUALIFIED" and not node.provenance:
                raise GrammarError("UNQUALIFIED_OPCODE_PROVENANCE_REQUIRED")
            expected_primitive = OPCODE_PRIMITIVES.get(node.opcode)
            if expected_primitive is not None and node.primitive != expected_primitive:
                raise GrammarError("PRIMITIVE_OPCODE_COMPATIBILITY_MISMATCH")
            for value in (node.argument, node.tag):
                _validate_native_value(value)
            if node.opcode == "CAST" and node.metadata is not None:
                if (type(node.metadata) is not dict or set(node.metadata) != {"$cast_contract"}
                        or node.metadata["$cast_contract"] not in CAST_KINDS):
                    raise GrammarError("CAST_CONTRACT_FORM_INVALID")
            else:
                _validate_native_value(node.metadata)
            if node.scope == "" or any(x not in known for x in node.operands):
                raise GrammarError("NODE_SCOPE_OR_OPERAND_INVALID")
            if opcode_status == "INTRINSIC_QUALIFIED":
                low, high, contract = OPCODE_CONTRACTS[node.opcode]
                if not low <= len(node.operands) <= high:
                    raise GrammarError("OPCODE_ARITY_CONTRACT_VIOLATION")
                _validate_operator_contract(node, contract, node_map)
            if node.opcode.startswith("PYAST:") and node.result_type.name != node.opcode.split(":", 1)[1]:
                raise GrammarError("SYNTAX_NODE_TYPE_MISMATCH")
            for constraint in node.constraints:
                _assess_constraint(node, constraint, node_map)
            if node.identity in node.operands:
                raise GrammarError("SELF_OPERAND_CYCLE")
        for edge in self.relations:
            if edge.kind not in RELATIONS or edge.source not in known or edge.target not in known:
                raise GrammarError("RELATION_INVALID")
            if edge.index is not None and (type(edge.index) is not int or edge.index < 0):
                raise GrammarError("RELATION_INDEX_INVALID")
        # Operands and typed dependency/containment edges are two views of the
        # same graph; disagreement is an invalid representation.
        data_edges = [e for e in self.relations if e.kind == "DATA_DEPENDENCY"]
        declared_data = {(e.source, e.index, e.target) for e in data_edges}
        if len(declared_data) != len(data_edges):
            raise GrammarError("OPERAND_RELATION_DUPLICATE")
        expected_data = {(node.identity, index, operand) for node in self.nodes
                         if node.operand_relation_kind == "DATA_DEPENDENCY"
                         for index, operand in enumerate(node.operands)}
        if declared_data != expected_data:
            raise GrammarError("OPERAND_RELATION_MISMATCH")
        contains_edges = [e for e in self.relations if e.kind == "CONTAINS"]
        expected_contains = {(node.identity, child) for node in self.nodes
                             if node.operand_relation_kind == "CONTAINS" for child in node.operands}
        declared_contains = {(edge.source, edge.target) for edge in contains_edges}
        if declared_contains != expected_contains or len(declared_contains) != len(contains_edges):
            raise GrammarError("OPERAND_RELATION_MISMATCH")
        # A data-dependency cycle is invalid; control-flow cycles are allowed.
        adjacency = {x: [] for x in known}
        for edge in self.relations:
            if edge.kind == "DATA_DEPENDENCY":
                adjacency[edge.source].append(edge.target)
        active: set[str] = set()
        done: set[str] = set()
        def visit(item: str) -> None:
            if item in active:
                raise GrammarError("DATA_DEPENDENCY_CYCLE")
            if item in done:
                return
            active.add(item)
            for child in adjacency[item]:
                visit(child)
            active.remove(item)
            done.add(item)
        for item in known:
            visit(item)
        context = dict(self.native_context)
        if context and (set(context) != {"contract_status", "representation", "source_ref",
                "tinygrad_version", "source_object_kind", "native_ops_catalogue", "ir_alphabet",
                "unknowns", "information_loss", "graph_cyclic", "structural_reverse_available", "authority"}
                or context["contract_status"] != "CANDIDATE_NOT_HISTORICAL_CANON"
                or context["representation"] != "TINYGRAD_UOP_OPERATION_GRAPH"
                or type(context["source_ref"]) is not str or type(context["tinygrad_version"]) is not str
                or type(context["native_ops_catalogue"]) is not list
                or type(context["ir_alphabet"]) is not list or type(context["unknowns"]) is not list
                or type(context["information_loss"]) is not list
                or type(context["graph_cyclic"]) is not bool
                or type(context["structural_reverse_available"]) is not bool
                or context["authority"] != {"decision_authority": "KX108_ONLY", "allowed_to_decide": False,
                                              "allowed_to_act": False, "execution_authorized": False,
                                              "readonly": True}):
            raise GrammarError("NATIVE_CONTEXT_CONTRACT_INVALID")

    def to_record(self) -> dict[str, Any]:
        self.validate()
        return {"schema": self.schema,
                "nodes": [{**asdict(n), "result_type": asdict(n.result_type)} for n in self.nodes],
                "relations": [asdict(r) for r in self.relations], "roots": list(self.roots),
                "native_context": dict(self.native_context)}

    @classmethod
    def from_record(cls, record: Any) -> "Graph":
        if type(record) is not dict or set(record) != {"schema", "nodes", "relations", "roots", "native_context"}:
            raise GrammarError("GRAPH_RECORD_FIELDS_INVALID")
        try:
            type_record = lambda value: TypeDesc(**{**value,
                "shape": None if value["shape"] is None else tuple(value["shape"])})
            nodes = tuple(Node(**{**n, "result_type": type_record(n["result_type"]),
                                  "operands": tuple(n["operands"]),
                                  "constraints": tuple(tuple(x) for x in n["constraints"])})
                         for n in record["nodes"])
            result = cls(record["schema"], nodes,
                         tuple(Relation(**r) for r in record["relations"]),
                         tuple(record["roots"]), tuple(sorted(record["native_context"].items())))
        except (TypeError, KeyError) as exc:
            raise GrammarError("GRAPH_RECORD_SHAPE_INVALID") from exc
        result.validate()
        return result


def tinygrad_to_candidate(exported: dict[str, Any]) -> Graph:
    """Map a verified Tinygrad export into the closed candidate grammar."""
    from .uop_graph import verify_uop_graph
    checked = verify_uop_graph(exported)
    if checked.get("status") != "UOP_GRAPH_CANDIDATE_VERIFIED":
        raise GrammarError("TINYGRAD_EXPORT_NOT_VERIFIED")
    if not exported.get("structural_reverse_available"):
        raise GrammarError("TINYGRAD_REVERSE_NOT_AVAILABLE")
    nodes: list[Node] = []
    native_catalogue = set(exported.get("native_ops_catalogue", []))
    for row in exported["nodes"]:
        desc = row["dtype_descriptor"]
        if desc is None:
            ty = TypeDesc("unit", "void")
        elif desc.get("reconstructible") is True:
            nm = desc["name"]
            if nm == "void" or desc.get("bitsize") == 0:
                shape = None if row["shape"] is None else tuple(row["shape"])
                ty = TypeDesc("unit", nm, shape=shape,
                              native_bitsize=desc["bitsize"], native_priority=desc["priority"],
                              native_format=desc["fmt"])
                family = None
            elif nm == "bool": family = "bool"
            elif desc["fmt"] in {"e", "f", "d"} or nm in {"half", "float", "double", "__bf16"}: family = "float"
            else: family = "int"
            if family is not None:
                signed = (nm.startswith(("int", "long", "short", "signed")) if family == "int" else None)
                shape = None if row["shape"] is None else tuple(row["shape"])
                if shape:
                    family = "vector"
                ty = TypeDesc(family, nm, desc["bitsize"], signed,
                              lanes=shape[0] if family == "vector" and len(shape) == 1 else None,
                              shape=shape, element=nm if family == "vector" else None,
                              native_bitsize=desc["bitsize"], native_priority=desc["priority"],
                              native_format=desc["fmt"])
        else:
            raise GrammarError("TINYGRAD_TYPE_NOT_RECONSTRUCTIBLE")
        primitive = row["candidate_ir_primitive"]
        arg = row["arg"]
        if row["arg_reversible"] is not True:
            raise GrammarError("TINYGRAD_ARGUMENT_REDACTED")
        if not _is_closed_native_value(arg) or not _is_closed_native_value(row["tag"]) or not _is_closed_native_value(row["metadata"]):
            raise GrammarError("TINYGRAD_NATIVE_VALUE_OUTSIDE_CLOSED_GRAMMAR")
        op = row["native_op"]
        status = ("NATIVE_RECOGNIZED_UNQUALIFIED" if op == "CAST" and row["metadata"] is None else
                  "INTRINSIC_QUALIFIED" if op in OPCODE_CONTRACTS else
                  "NATIVE_RECOGNIZED_UNQUALIFIED" if op in native_catalogue else "UNKNOWN_OPAQUE")
        effect = "PURE" if status == "INTRINSIC_QUALIFIED" else "UNKNOWN"
        nodes.append(Node(row["node_id"], "tinygrad:graph", primitive, op, ty,
                          tuple(), arg, row["tag"], row["metadata"], effect, (), exported["source_ref"],
                          status, "DATA_DEPENDENCY"))
    # Native UOp dependency indices are retained exactly and typed as data edges.
    by_id = {n.identity: n for n in nodes}
    operand_map: dict[str, list[tuple[int, str]]] = {n.identity: [] for n in nodes}
    relations: list[Relation] = []
    for edge in exported["relations"]:
        src, dst = edge["from_node"], edge["to_node"]
        idx = edge["operand_index"]
        operand_map[dst].append((idx, src))
        relations.append(Relation("DATA_DEPENDENCY", dst, src, "UOP_SOURCE_DEPENDENCY", idx))
    nodes = [Node(n.identity, n.scope, n.primitive, n.opcode, n.result_type,
                  tuple(src for _, src in sorted(operand_map[n.identity])), n.argument,
                  n.tag, n.metadata, n.effect, n.constraints, n.provenance,
                  n.opcode_status, "DATA_DEPENDENCY") for n in nodes]
    result = Graph("OBSIDIA_IR_TYPED_GRAMMAR_CANDIDATE_V1", tuple(nodes), tuple(relations),
                   (exported["nodes"][-1]["node_id"],),
                   tuple(sorted({key: exported[key] for key in (
                       "contract_status", "representation", "source_ref", "tinygrad_version",
                       "source_object_kind", "native_ops_catalogue", "ir_alphabet", "unknowns",
                       "information_loss", "graph_cyclic", "structural_reverse_available", "authority"
                   )}.items())))
    result.validate()
    return result


def python_ast_to_candidate(analysis: dict[str, Any]) -> Graph:
    """Represent exported Python AST constructor fields in the closed grammar."""
    from .python_language import SCHEMA as PYTHON_SCHEMA
    import ast
    if type(analysis) is not dict or analysis.get("schema") != PYTHON_SCHEMA:
        raise GrammarError("PYTHON_ANALYSIS_SCHEMA_INVALID")
    nodes = []
    for row in analysis.get("nodes", []):
        kind, fields = row.get("syntax_kind"), row.get("constructor_fields")
        cls = getattr(ast, kind, None) if type(kind) is str else None
        if not isinstance(cls, type) or not issubclass(cls, ast.AST) or type(fields) is not dict:
            raise GrammarError("PYTHON_AST_KIND_OR_FIELDS_INVALID")
        if set(fields) != set(cls._fields) or row.get("construction_complete") is not True:
            raise GrammarError("PYTHON_AST_FIELDS_INCOMPLETE")
        if not _is_closed_native_value({"$python_fields": fields}):
            raise GrammarError("PYTHON_AST_FIELDS_OUTSIDE_CLOSED_GRAMMAR")
        nodes.append(Node(row["node_id"], analysis["source_ref"], row["candidate_ir_primitive"],
                          "PYAST:" + kind, TypeDesc("opaque", kind), (),
                          {"$python_fields": fields}, None, None, "UNKNOWN", (), analysis["source_ref"]))
    relations = tuple(Relation("CONTAINS", e["from_node"], e["to_node"], e["field"], e["field_index"])
                      for e in analysis.get("relations", []))
    child_map: dict[str, list[tuple[int, str]]] = {node.identity: [] for node in nodes}
    for edge in relations:
        if edge.kind == "CONTAINS":
            child_map[edge.source].append((edge.index if edge.index is not None else 0, edge.target))
    nodes = [Node(n.identity, n.scope, n.primitive, n.opcode, n.result_type,
                  tuple(target for _, target in sorted(child_map[n.identity])), n.argument,
                  n.tag, n.metadata, n.effect, n.constraints, n.provenance,
                  "NATIVE_RECOGNIZED_UNQUALIFIED", "CONTAINS") for n in nodes]
    roots = tuple(n.identity for n in nodes if n.opcode == "PYAST:Module")
    result = Graph("OBSIDIA_IR_TYPED_GRAMMAR_CANDIDATE_V1", tuple(nodes), relations, roots)
    result.validate()
    return result


def candidate_to_python_records(graph: Graph, *, source_ref: str) -> dict[str, Any]:
    """Recreate constructor records from the candidate graph, without source text."""
    graph.validate()
    if len(graph.roots) != 1 or graph.nodes[0].identity != graph.roots[0] or graph.nodes[0].opcode != "PYAST:Module":
        raise GrammarError("PYTHON_AST_ROOT_INVALID")
    records = []
    for index, node in enumerate(graph.nodes):
        if not node.opcode.startswith("PYAST:") or type(node.argument) is not dict or set(node.argument) != {"$python_fields"}:
            raise GrammarError("PYTHON_AST_NODE_INVALID")
        records.append({"node_id": node.identity, "sequence": index,
                        "syntax_kind": node.opcode.split(":", 1)[1],
                        "candidate_ir_primitive": node.primitive,
                        "mapping_status": "CANDIDATE_AST_ROLE_ONLY" if node.primitive else "UNMAPPED_SYNTAX_NODE",
                        "constructor_fields": node.argument["$python_fields"],
                        "construction_complete": True})
    edges = [{"from_node": e.source, "to_node": e.target, "relation": "PYTHON_AST_CHILD",
              "field": e.role, "field_index": e.index, "causal": False}
             for e in graph.relations if e.kind == "CONTAINS"]
    from .python_language import SCHEMA as PYTHON_SCHEMA
    return {"schema": PYTHON_SCHEMA, "source_ref": source_ref,
            "nodes": records, "relations": edges}


def typescript_to_candidate(analysis: dict[str, Any]) -> Graph:
    """Project native TypeScript Compiler API records into the typed grammar."""
    nodes = []
    for row in analysis.get("nodes", []):
        fields = {key: row.get(key) for key in (
            "identifier", "identifier_sha256", "literal_text", "type_text", "type_sha256",
            "symbol_target", "symbol_name", "symbol_name_sha256", "has_parse_diagnostics")}
        if not _is_closed_native_value({"$typescript_fields": fields}):
            raise GrammarError("TYPESCRIPT_FIELDS_OUTSIDE_CLOSED_GRAMMAR")
        nodes.append(Node(row["node_id"], analysis.get("source_ref", "typescript:candidate"), None,
                          "TYPESCRIPT:" + row["syntax_kind"], TypeDesc("opaque", row["syntax_kind"]),
                          tuple(), {"$typescript_fields": fields}, None, None, "UNKNOWN", (),
                          analysis.get("typescript_version", ""), "NATIVE_RECOGNIZED_UNQUALIFIED", "CONTAINS"))
    relations = []
    for edge in analysis.get("relations", []):
        if edge["relation"] == "TYPESCRIPT_AST_CHILD":
            relations.append(Relation("CONTAINS", edge["from_node"], edge["to_node"],
                                      "TYPESCRIPT_AST_CHILD", edge["child_index"]))
        elif edge["relation"] == "TYPESCRIPT_SYMBOL_REFERENCE":
            relations.append(Relation("REFERENCES", edge["from_node"], edge["to_node"],
                                      "TYPESCRIPT_SYMBOL_REFERENCE", None))
    by_id = {node.identity: node for node in nodes}
    child_map: dict[str, list[tuple[int, str]]] = {node.identity: [] for node in nodes}
    for edge in relations:
        if edge.kind == "CONTAINS": child_map[edge.source].append((edge.index or 0, edge.target))
    nodes = [Node(n.identity, n.scope, n.primitive, n.opcode, n.result_type,
                  tuple(target for _, target in sorted(child_map[n.identity])), n.argument,
                  n.tag, n.metadata, n.effect, n.constraints, n.provenance,
                  n.opcode_status, "CONTAINS") for n in nodes]
    roots = tuple(node.identity for node in nodes if node.opcode.endswith(":SourceFile"))
    graph = Graph("OBSIDIA_IR_TYPED_GRAMMAR_CANDIDATE_V1", tuple(nodes), tuple(relations), roots)
    graph.validate()
    return graph


def candidate_to_typescript_records(graph: Graph, *, root_node_id: str | None = None) -> tuple[dict[str, Any], str]:
    """Rebuild the bounded record input consumed by the native TS factory."""
    graph.validate()
    child_edges: dict[str, list[Relation]] = {node.identity: [] for node in graph.nodes}
    for edge in graph.relations:
        if edge.kind == "CONTAINS": child_edges[edge.source].append(edge)
    records = []
    for index, node in enumerate(graph.nodes):
        if not node.opcode.startswith("TYPESCRIPT:") or type(node.argument) is not dict:
            raise GrammarError("TYPESCRIPT_CANDIDATE_NODE_INVALID")
        fields = node.argument.get("$typescript_fields")
        if type(fields) is not dict:
            raise GrammarError("TYPESCRIPT_CANDIDATE_FIELDS_MISSING")
        records.append({"node_id": node.identity, "sequence": index,
                        "syntax_kind": node.opcode.split(":", 1)[1],
                        "identifier": fields["identifier"], "literal_text": fields["literal_text"],
                        "child_node_ids": list(node.operands)})
    relations = [{"from_node": edge.source, "to_node": edge.target,
                  "relation": "TYPESCRIPT_AST_CHILD", "child_index": edge.index,
                  "causal": False}
                 for edge in graph.relations if edge.kind == "CONTAINS"]
    root = root_node_id or next((node.identity for node in graph.nodes if node.identity in graph.roots), None)
    if root not in {node.identity for node in graph.nodes}:
        root = None
    if root is None:
        raise GrammarError("TYPESCRIPT_ROOT_MISSING")
    return {"nodes": records, "relations": relations}, root


__all__ = ["GrammarError", "TypeDesc", "Node", "Relation", "Graph", "tinygrad_to_candidate",
           "candidate_to_tinygrad_export", "python_ast_to_candidate", "candidate_to_python_records",
           "typescript_to_candidate", "candidate_to_typescript_records"]


def _is_closed_native_value(value: Any) -> bool:
    if value is None or type(value) in (str, bool, int, float):
        return type(value) is not float or __import__("math").isfinite(value)
    if type(value) is list:
        return all(_is_closed_native_value(x) for x in value)
    if type(value) is dict:
        if set(value) == {"index", "expected_type"}:
            return (type(value["index"]) is int and value["index"] >= 0
                    and _is_closed_native_value(value["expected_type"]))
        if set(value) == {"$type_desc"}:
            item = value["$type_desc"]
            required = {"family", "name", "bits", "signed", "lanes", "shape", "address_space",
                        "element", "native_bitsize", "native_priority", "native_format"}
            return (type(item) is dict and set(item) == required
                    and type(item["family"]) is str and type(item["name"]) is str
                    and (item["shape"] is None or type(item["shape"]) is list
                         and all(type(x) is int for x in item["shape"]))
                    and all(_is_closed_native_value(v) for k, v in item.items() if k != "shape"))
        if set(value) == {"$dtype"}:
            item = value["$dtype"]
            return (type(item) is dict and set(item) == {"native_type", "name", "bitsize", "priority", "fmt", "reconstructible"}
                    and item["native_type"] == "DType" and type(item["name"]) is str
                    and type(item["bitsize"]) is int and type(item["priority"]) is int
                    and (item["fmt"] is None or type(item["fmt"]) is str)
                    and item["reconstructible"] is True)
        if set(value) in ({"$tuple"}, {"$list"}):
            key = next(iter(value))
            return type(value[key]) is list and all(_is_closed_native_value(x) for x in value[key])
        if set(value) == {"$enum"}:
            item = value["$enum"]
            return type(item) is dict and set(item) == {"type", "member"} and all(type(x) is str for x in item.values())
        if set(value) == {"$record"}:
            item = value["$record"]
            return (type(item) is dict and set(item) == {"type", "fields"}
                    and item["type"] == "ParamArg" and type(item["fields"]) is dict
                    and set(item["fields"]) == {"slot", "dtype", "vmin_vmax", "multiple_of", "name", "addrspace", "axis", "device", "volatile"}
                    and all(type(k) is str and _is_closed_native_value(v) for k, v in item["fields"].items()))
        if set(value) == {"$python_fields"}:
            fields = value["$python_fields"]
            return type(fields) is dict and all(type(k) is str and _is_python_field_value(v) for k, v in fields.items())
        if set(value) == {"$typescript_fields"}:
            fields = value["$typescript_fields"]
            required = {"identifier", "identifier_sha256", "literal_text", "type_text", "type_sha256",
                        "symbol_target", "symbol_name", "symbol_name_sha256", "has_parse_diagnostics"}
            return (type(fields) is dict and set(fields) == required
                    and all(fields[key] is None or type(fields[key]) is str for key in required - {"has_parse_diagnostics"})
                    and type(fields["has_parse_diagnostics"]) is bool)
    return False


def _is_python_field_value(value: Any) -> bool:
    if type(value) is not dict or len(value) != 1:
        return False
    key, item = next(iter(value.items()))
    if key == "$node_ref": return type(item) is str
    if key == "$list": return type(item) is list and all(_is_python_field_value(x) for x in item)
    if key == "$scalar": return item is None or type(item) in (str, bool, int, float)
    if key == "$scalar_float": return type(item) in (str, float)
    if key == "$literal": return type(item) is dict and type(item.get("type")) is str
    return False


def _validate_native_value(value: Any) -> None:
    if not _is_closed_native_value(value):
        raise GrammarError("NATIVE_VALUE_NOT_IN_CLOSED_GRAMMAR")


def candidate_to_tinygrad_export(graph: Graph) -> dict[str, Any]:
    """Rebuild the UOp constructor record exclusively from the candidate graph."""
    from .uop_graph import AUTHORITY, IR_ALPHABET, SCHEMA, _mapping_note, _sha
    graph.validate()
    context = dict(graph.native_context)
    required = {"contract_status", "representation", "source_ref", "tinygrad_version",
                "source_object_kind", "native_ops_catalogue", "ir_alphabet", "unknowns",
                "information_loss", "graph_cyclic", "structural_reverse_available", "authority"}
    if set(context) != required or context["ir_alphabet"] != list(IR_ALPHABET):
        raise GrammarError("TINYGRAD_NATIVE_CONTEXT_INCOMPLETE")
    outgoing: dict[str, list[Relation]] = {node.identity: [] for node in graph.nodes}
    for relation in graph.relations:
        if relation.kind == "DATA_DEPENDENCY":
            outgoing[relation.source].append(relation)
    native_nodes = []
    for index, node in enumerate(graph.nodes):
        dtype = node.result_type
        if dtype.family == "unit": descriptor = None
        else:
            descriptor = {"native_type": "DType", "name": dtype.name,
                          "bitsize": dtype.native_bitsize, "priority": dtype.native_priority,
                          "fmt": dtype.native_format, "reconstructible": True}
        primitive = node.primitive
        native_nodes.append({
            "node_id": node.identity, "sequence": index, "native_op": node.opcode,
            "source_count": len(node.operands), "candidate_ir_primitive": primitive,
            "mapping_status": "CANDIDATE_NAME_AND_ROLE_MATCH" if primitive else "UNMAPPED_NATIVE_OPERATION",
            "mapping_note": _mapping_note(node.opcode, primitive),
            "dtype": None if descriptor is None else descriptor["name"],
            "dtype_descriptor": descriptor, "dtype_reversible": True,
            "shape": list(dtype.shape) if dtype.shape is not None else None,
            "arg": node.argument, "arg_reversible": True, "tag": node.tag,
            "tag_reversible": True, "metadata": node.metadata, "metadata_reversible": True,
        })
    relations = []
    for node in graph.nodes:
        edges = sorted(outgoing[node.identity], key=lambda edge: edge.index if edge.index is not None else -1)
        if [edge.index for edge in edges] != list(range(len(edges))):
            raise GrammarError("TINYGRAD_OPERAND_INDICES_INVALID")
        if len(edges) != len(node.operands) or tuple(edge.target for edge in edges) != node.operands:
            raise GrammarError("TINYGRAD_OPERAND_RELATION_MISMATCH")
        for edge in edges:
            relations.append({"from_node": edge.target, "to_node": node.identity,
                              "relation": "UOP_SOURCE_DEPENDENCY", "operand_index": edge.index,
                              "causal": False})
    body = {"schema": SCHEMA, **context, "nodes": native_nodes, "relations": relations}
    body["graph_sha256"] = _sha({k: v for k, v in body.items() if k != "graph_sha256"})
    return body
