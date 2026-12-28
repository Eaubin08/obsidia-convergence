"""Finite typed structural grammar candidate layered over the historical IR tokens.

This module is isolated research code. It does not redefine or register a new
canonical alphabet. Native payloads are decomposed into typed constructors,
attributes, references and relations; opaque source blobs are not accepted as
the grammar's sole representation.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum
import hashlib
import json
from typing import Any
from urllib.parse import quote

HISTORICAL_TOKENS = frozenset({"VALUE", "STATE", "READ", "WRITE", "FLOW", "COND", "LOOP",
                               "CALL", "RETURN", "EVENT", "TIME", "ERROR"})
GRAMMAR_SCHEMA = "P1_IR_TYPED_GRAMMAR_CANDIDATE_V1"
MAX_NATIVE_TREE_TERMS = 100_000
MAX_NATIVE_TREE_DEPTH = 256


class GrammarError(ValueError):
    pass


class TermSort(str, Enum):
    ENTITY = "ENTITY"
    STRUCTURE = "STRUCTURE"
    TYPE = "TYPE"
    VALUE = "VALUE"
    STATE = "STATE"
    OPERATION = "OPERATION"
    EVENT = "EVENT"
    EXPRESSION = "EXPRESSION"
    RESOURCE = "RESOURCE"


class TypeKind(str, Enum):
    SCALAR = "SCALAR"
    NAMED = "NAMED"
    OPAQUE = "OPAQUE"
    POINTER = "POINTER"
    REFERENCE = "REFERENCE"
    VECTOR = "VECTOR"
    TUPLE = "TUPLE"
    UNION = "UNION"
    COLLECTION = "COLLECTION"
    FUNCTION = "FUNCTION"


class OperatorKind(str, Enum):
    ARITHMETIC_BINARY = "ARITHMETIC_BINARY"
    ARITHMETIC_UNARY = "ARITHMETIC_UNARY"
    PROPERTY_READ = "PROPERTY_READ"
    PROPERTY_WRITE = "PROPERTY_WRITE"
    CONVERSION = "CONVERSION"
    ALLOCATION = "ALLOCATION"
    DESTRUCTION = "DESTRUCTION"
    TRANSFER = "TRANSFER"
    METHOD_DECLARATION = "METHOD_DECLARATION"
    METHOD_INVOCATION = "METHOD_INVOCATION"
    ASYNC_START = "ASYNC_START"
    ASYNC_COMPLETION = "ASYNC_COMPLETION"
    DOCUMENT_TRANSFORM = "DOCUMENT_TRANSFORM"
    REDUCTION = "REDUCTION"
    SYNCHRONIZATION = "SYNCHRONIZATION"
    CUSTOM_NATIVE = "CUSTOM_NATIVE"


class ArgumentMode(str, Enum):
    IN = "IN"
    OUT = "OUT"
    INOUT = "INOUT"
    BORROW = "BORROW"
    REFERENCE = "REFERENCE"
    MOVE = "MOVE"


class Effect(str, Enum):
    READ = "READ"
    WRITE = "WRITE"
    ALLOCATE = "ALLOCATE"
    DEALLOCATE = "DEALLOCATE"
    TRANSFER = "TRANSFER"
    IO = "IO"
    SYNCHRONIZE = "SYNCHRONIZE"
    MAY_RAISE = "MAY_RAISE"
    UNKNOWN = "UNKNOWN"


class ConstraintKind(str, Enum):
    NULLABILITY = "NULLABILITY"
    CARDINALITY = "CARDINALITY"
    RANGE = "RANGE"
    UNIT = "UNIT"
    TYPE_COMPATIBILITY = "TYPE_COMPATIBILITY"
    PRECONDITION = "PRECONDITION"
    CUSTOM_NATIVE = "CUSTOM_NATIVE"


class RelationKind(str, Enum):
    CONTAINS = "CONTAINS"
    HAS_MEMBER = "HAS_MEMBER"
    DECLARES = "DECLARES"
    INHERITS = "INHERITS"
    IMPLEMENTS = "IMPLEMENTS"
    REFERENCES = "REFERENCES"
    ALIAS_OF = "ALIAS_OF"
    HAS_TYPE = "HAS_TYPE"
    HAS_PARAMETER = "HAS_PARAMETER"
    HAS_RESULT = "HAS_RESULT"
    DATA_DEPENDENCY = "DATA_DEPENDENCY"
    CONTROL_SUCCESSOR = "CONTROL_SUCCESSOR"
    CONTROL_DEPENDENCY = "CONTROL_DEPENDENCY"
    ORDERED_AFTER = "ORDERED_AFTER"
    CORRELATES_WITH = "CORRELATES_WITH"
    SYNCHRONIZES_WITH = "SYNCHRONIZES_WITH"
    CAUSES = "CAUSES"
    EQUIVALENT_TO = "EQUIVALENT_TO"
    TRANSFORMS_VERSION = "TRANSFORMS_VERSION"
    LIFECYCLE_OF = "LIFECYCLE_OF"


class Epistemic(str, Enum):
    DECLARED_NOT_EXECUTED = "DECLARED_NOT_EXECUTED"
    AVAILABLE_NOT_INVOKED = "AVAILABLE_NOT_INVOKED"
    INVOCATION_OBSERVED = "INVOCATION_OBSERVED"
    OPERATION_OBSERVED = "OPERATION_OBSERVED"
    EVENT_DECLARED = "EVENT_DECLARED"
    EVENT_OBSERVED = "EVENT_OBSERVED"
    STATE_OBSERVED = "STATE_OBSERVED"
    TRANSFORMATION_EXECUTED = "TRANSFORMATION_EXECUTED"
    ERROR_OBSERVED = "ERROR_OBSERVED"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class Identity:
    scope: str
    local_id: str

    @property
    def qualified_id(self) -> str:
        """Stable reference key; local names may repeat in distinct scopes."""
        return f"{quote(self.scope, safe='')}::{quote(self.local_id, safe='')}"


@dataclass(frozen=True)
class TypeExpr:
    kind: TypeKind
    name: str
    args: tuple["TypeExpr", ...] = ()
    dimensions: tuple[int | None, ...] = ()
    unit: str | None = None
    nullable: bool | None = None
    cardinality_min: int | None = None
    cardinality_max: int | None = None


@dataclass(frozen=True)
class Atom:
    kind: str
    value: str | int | bool | None


@dataclass(frozen=True)
class Attribute:
    name: str
    value: Atom


@dataclass(frozen=True)
class Constraint:
    kind: ConstraintKind
    subject_id: str
    lower: int | str | None = None
    upper: int | str | None = None
    unit: str | None = None
    contract_ref: str | None = None


@dataclass(frozen=True)
class Argument:
    position: int
    target_id: str
    mode: ArgumentMode
    name: str | None = None


@dataclass(frozen=True)
class Operator:
    kind: OperatorKind
    native_name: str
    arguments: tuple[Argument, ...]
    result_type: TypeExpr | None = None
    preconditions: tuple[Constraint, ...] = ()
    effects: tuple[Effect, ...] = ()
    target_id: str | None = None
    completion_id: str | None = None


@dataclass(frozen=True)
class Term:
    identity: Identity
    primitive: str
    sort: TermSort
    epistemic: Epistemic
    source_ref: str
    type_expr: TypeExpr | None = None
    operator: Operator | None = None
    attributes: tuple[Attribute, ...] = ()


@dataclass(frozen=True)
class Relation:
    source_id: str
    target_id: str
    kind: RelationKind
    epistemic: Epistemic
    evidence_refs: tuple[str, ...] = ()
    fidelity_scope: str | None = None


@dataclass(frozen=True)
class Graph:
    terms: tuple[Term, ...]
    relations: tuple[Relation, ...] = ()


_SORT_TOKEN = {
    TermSort.ENTITY: {"STATE", "VALUE"}, TermSort.STRUCTURE: {"STATE", "VALUE"},
    TermSort.TYPE: {"VALUE"}, TermSort.VALUE: {"VALUE"}, TermSort.STATE: {"STATE"},
    TermSort.OPERATION: {"VALUE", "READ", "WRITE", "FLOW", "COND", "LOOP", "CALL", "RETURN", "ERROR"},
    TermSort.EVENT: {"EVENT", "TIME", "ERROR"}, TermSort.EXPRESSION: {"VALUE", "COND"},
    TermSort.RESOURCE: {"STATE", "VALUE"},
}
_RELATION_DOMAINS: dict[RelationKind, tuple[set[TermSort], set[TermSort]]] = {
    RelationKind.CONTAINS: ({TermSort.ENTITY, TermSort.STRUCTURE, TermSort.TYPE},
                            set(TermSort)),
    RelationKind.HAS_MEMBER: ({TermSort.ENTITY, TermSort.STRUCTURE, TermSort.TYPE},
                              {TermSort.ENTITY, TermSort.STRUCTURE, TermSort.TYPE, TermSort.OPERATION, TermSort.EVENT}),
    RelationKind.DECLARES: ({TermSort.TYPE, TermSort.ENTITY, TermSort.STRUCTURE},
                            {TermSort.OPERATION, TermSort.EVENT, TermSort.STATE, TermSort.VALUE}),
    RelationKind.INHERITS: ({TermSort.TYPE, TermSort.ENTITY}, {TermSort.TYPE, TermSort.ENTITY}),
    RelationKind.IMPLEMENTS: ({TermSort.TYPE, TermSort.ENTITY}, {TermSort.TYPE, TermSort.ENTITY}),
    RelationKind.REFERENCES: (set(TermSort), set(TermSort)),
    RelationKind.ALIAS_OF: (set(TermSort), set(TermSort)),
    RelationKind.HAS_TYPE: (set(TermSort), {TermSort.TYPE}),
    RelationKind.HAS_PARAMETER: ({TermSort.OPERATION}, {TermSort.VALUE, TermSort.TYPE}),
    RelationKind.HAS_RESULT: ({TermSort.OPERATION}, {TermSort.VALUE, TermSort.TYPE}),
    RelationKind.DATA_DEPENDENCY: ({TermSort.OPERATION, TermSort.VALUE, TermSort.EXPRESSION},
                                   {TermSort.OPERATION, TermSort.VALUE, TermSort.EXPRESSION}),
    RelationKind.CONTROL_SUCCESSOR: ({TermSort.OPERATION, TermSort.EVENT, TermSort.STATE},
                                     {TermSort.OPERATION, TermSort.EVENT, TermSort.STATE}),
    RelationKind.CONTROL_DEPENDENCY: ({TermSort.OPERATION, TermSort.EXPRESSION},
                                      {TermSort.OPERATION, TermSort.EXPRESSION}),
    RelationKind.ORDERED_AFTER: ({TermSort.OPERATION, TermSort.EVENT}, {TermSort.OPERATION, TermSort.EVENT}),
    RelationKind.CORRELATES_WITH: (set(TermSort), set(TermSort)),
    RelationKind.SYNCHRONIZES_WITH: ({TermSort.OPERATION, TermSort.EVENT, TermSort.STATE},
                                     {TermSort.OPERATION, TermSort.EVENT, TermSort.STATE}),
    RelationKind.CAUSES: (set(TermSort), set(TermSort)),
    RelationKind.EQUIVALENT_TO: (set(TermSort), set(TermSort)),
    RelationKind.TRANSFORMS_VERSION: ({TermSort.VALUE, TermSort.STATE, TermSort.STRUCTURE},
                                      {TermSort.VALUE, TermSort.STATE, TermSort.STRUCTURE}),
    RelationKind.LIFECYCLE_OF: ({TermSort.OPERATION, TermSort.EVENT},
                                {TermSort.ENTITY, TermSort.RESOURCE, TermSort.STATE}),
}
_OPERATOR_TOKEN = {
    OperatorKind.ARITHMETIC_BINARY: {"VALUE"}, OperatorKind.ARITHMETIC_UNARY: {"VALUE"},
    OperatorKind.PROPERTY_READ: {"READ"}, OperatorKind.PROPERTY_WRITE: {"WRITE"},
    OperatorKind.CONVERSION: {"VALUE"}, OperatorKind.ALLOCATION: {"STATE"},
    OperatorKind.DESTRUCTION: {"STATE"}, OperatorKind.TRANSFER: {"READ", "WRITE", "VALUE"},
    OperatorKind.METHOD_DECLARATION: {"CALL"}, OperatorKind.METHOD_INVOCATION: {"CALL"},
    OperatorKind.ASYNC_START: {"CALL", "VALUE"}, OperatorKind.ASYNC_COMPLETION: {"RETURN", "EVENT"},
    OperatorKind.DOCUMENT_TRANSFORM: {"VALUE", "WRITE"}, OperatorKind.REDUCTION: {"VALUE"},
    OperatorKind.SYNCHRONIZATION: {"FLOW", "EVENT", "CALL"}, OperatorKind.CUSTOM_NATIVE: set(HISTORICAL_TOKENS),
}

# These are candidate grammar laws, not canonical IR semantics.  The narrow
# table deliberately qualifies only well-defined operator profiles; a native
# operation with the same spelling but a different contract remains unproven.
_ARITHMETIC_SCALARS = {
    "i8", "i16", "i32", "i64", "i128", "u8", "u16", "u32", "u64", "u128",
    "int8", "int16", "int32", "int64", "uint8", "uint16", "uint32", "uint64", "integer",
    "f16", "f32", "f64", "f128", "float", "double", "decimal",
}
_QUALIFIED_ARITHMETIC_TYPE_NAMES = {"integer"}
_ARITHMETIC_NAMES = {"add": "ADD", "sub": "SUB", "ADD": "ADD", "SUB": "SUB"}


def historical_token_grammar_coverage() -> dict[str, Any]:
    """Return the finite candidate production coverage of the historical tokens."""
    by_token = {token: sorted(sort.value for sort, tokens in _SORT_TOKEN.items() if token in tokens)
                for token in sorted(HISTORICAL_TOKENS)}
    missing = [token for token, sorts in by_token.items() if not sorts]
    return {"status": "CANDIDATE_COVERAGE_ONLY", "historical_token_count": len(HISTORICAL_TOKENS),
            "covered_count": len(by_token) - len(missing), "uncovered": missing,
            "productions_by_token": by_token, "canonical_alphabet_changed": False}


def _native_atom_type_matches(atom: Atom, type_expr: TypeExpr | None) -> bool:
    if type_expr is None or type_expr.kind not in {TypeKind.SCALAR, TypeKind.OPAQUE, TypeKind.NAMED}:
        return False
    name = type_expr.name.casefold()
    if atom.kind == "NULL":
        return type_expr.nullable is True or name in {"null", "none", "optional-null"}
    if atom.kind == "BOOLEAN":
        return name in {"bool", "boolean", "_bool"}
    if atom.kind == "INTEGER":
        return name in _ARITHMETIC_SCALARS and (name.startswith(("i", "u", "int", "uint"))
                                                or name in {"decimal"})
    if atom.kind == "DECIMAL":
        if name not in {"f16", "f32", "f64", "f128", "float", "double", "decimal"}:
            return False
        try:
            import math
            return math.isfinite(float(atom.value))
        except (OverflowError, ValueError):
            return False
    if atom.kind == "STRING":
        return name in {"string", "str", "utf8", "utf16", "text", "char", "character"}
    return False


def _validate_type(type_expr: TypeExpr | None, path: str) -> None:
    if type_expr is None:
        return
    if (type(type_expr) is not TypeExpr or not isinstance(type_expr.kind, TypeKind)
            or type(type_expr.name) is not str or not type_expr.name.strip()
            or type(type_expr.args) is not tuple or type(type_expr.dimensions) is not tuple):
        raise GrammarError(f"TYPE_TERM_INVALID:{path}")
    arity = len(type_expr.args)
    if type_expr.kind in {TypeKind.POINTER, TypeKind.REFERENCE, TypeKind.VECTOR, TypeKind.COLLECTION} and arity != 1:
        raise GrammarError(f"TYPE_ARITY_INVALID:{path}")
    if type_expr.kind in {TypeKind.TUPLE, TypeKind.UNION} and arity < 1:
        raise GrammarError(f"TYPE_ARITY_INVALID:{path}")
    if type_expr.kind in {TypeKind.SCALAR, TypeKind.OPAQUE} and arity != 0:
        raise GrammarError(f"TYPE_ARITY_INVALID:{path}")
    if any(type(d) is not int and d is not None or (type(d) is int and d <= 0) for d in type_expr.dimensions):
        raise GrammarError(f"TYPE_DIMENSION_INVALID:{path}")
    if type_expr.nullable is not None and type(type_expr.nullable) is not bool:
        raise GrammarError(f"TYPE_NULLABILITY_INVALID:{path}")
    if (type_expr.cardinality_min is not None and type(type_expr.cardinality_min) is not int
            or type_expr.cardinality_max is not None and type(type_expr.cardinality_max) is not int
            or type_expr.cardinality_min is not None and type_expr.cardinality_min < 0
            or type_expr.cardinality_max is not None and type_expr.cardinality_max < 0
            or type_expr.cardinality_min is not None and type_expr.cardinality_max is not None
            and type_expr.cardinality_min > type_expr.cardinality_max):
        raise GrammarError(f"TYPE_CARDINALITY_INVALID:{path}")
    if type_expr.unit is not None and (type(type_expr.unit) is not str or not type_expr.unit.strip()):
        raise GrammarError(f"TYPE_UNIT_INVALID:{path}")
    for index, child in enumerate(type_expr.args):
        _validate_type(child, f"{path}/arg/{index}")


def validate_graph(graph: Graph) -> dict[str, Any]:
    """Strictly validate grammar construction; no execution/authenticity implied."""
    if type(graph) is not Graph or type(graph.terms) is not tuple or type(graph.relations) is not tuple or not graph.terms:
        raise GrammarError("GRAPH_EMPTY_OR_INVALID")
    identities: list[tuple[str, str]] = []
    by_id: dict[str, Term] = {}
    for term in graph.terms:
        if type(term) is not Term or type(term.identity) is not Identity:
            raise GrammarError("TERM_INVALID")
        if (type(term.identity.scope) is not str or not term.identity.scope.strip()
                or type(term.identity.local_id) is not str or not term.identity.local_id.strip()):
            raise GrammarError("IDENTITY_SCOPE_INVALID")
        identity = (term.identity.scope, term.identity.local_id)
        if identity in identities:
            raise GrammarError("IDENTITY_DUPLICATE_IN_SCOPE")
        identities.append(identity)
        if not isinstance(term.sort, TermSort) or not isinstance(term.epistemic, Epistemic):
            raise GrammarError("TERM_ENUM_INVALID")
        if (type(term.primitive) is not str or term.primitive not in HISTORICAL_TOKENS
                or term.primitive not in _SORT_TOKEN[term.sort]):
            raise GrammarError("SORT_PRIMITIVE_INCOMPATIBLE")
        if type(term.source_ref) is not str or not term.source_ref.strip():
            raise GrammarError("TERM_PROVENANCE_REFERENCE_INVALID")
        if term.type_expr is not None and term.sort not in {TermSort.VALUE, TermSort.TYPE, TermSort.EXPRESSION, TermSort.OPERATION, TermSort.ENTITY, TermSort.STATE, TermSort.RESOURCE, TermSort.STRUCTURE}:
            raise GrammarError("TYPE_TERM_SORT_INCOMPATIBLE")
        _validate_type(term.type_expr, term.identity.local_id)
        if type(term.attributes) is not tuple:
            raise GrammarError("ATTRIBUTE_INVALID")
        names: set[str] = set()
        for attribute in term.attributes:
            if (type(attribute) is not Attribute or type(attribute.name) is not str
                    or not attribute.name.strip() or attribute.name in names
                    or type(attribute.value) is not Atom or attribute.value.kind not in {"STRING", "INTEGER", "BOOLEAN", "NULL", "DECIMAL"}):
                raise GrammarError("ATTRIBUTE_INVALID")
            names.add(attribute.name)
            value = attribute.value.value
            if ((attribute.value.kind == "STRING" and type(value) is not str)
                    or (attribute.value.kind == "INTEGER" and type(value) is not int)
                    or (attribute.value.kind == "BOOLEAN" and type(value) is not bool)
                    or (attribute.value.kind == "NULL" and value is not None)
                    or (attribute.value.kind == "DECIMAL" and type(value) is not str)):
                raise GrammarError("ATTRIBUTE_ATOM_INVALID")
            if attribute.name == "native_value" and not _native_atom_type_matches(attribute.value, term.type_expr):
                raise GrammarError("NATIVE_VALUE_TYPE_MISMATCH")
        by_id[term.identity.qualified_id] = term

    operand_edges: dict[str, list[str]] = {term_id: [] for term_id in by_id}
    for term in graph.terms:
        op = term.operator
        if op is None:
            if term.sort is TermSort.OPERATION and term.epistemic is not Epistemic.DECLARED_NOT_EXECUTED:
                raise GrammarError("OPERATION_DESCRIPTOR_REQUIRED")
            continue
        if (type(op) is not Operator or not isinstance(op.kind, OperatorKind)
                or type(op.native_name) is not str or not op.native_name.strip()
                or term.primitive not in _OPERATOR_TOKEN[op.kind]
                or type(op.arguments) is not tuple or type(op.preconditions) is not tuple
                or type(op.effects) is not tuple
                or (op.target_id is not None and (type(op.target_id) is not str or not op.target_id.strip()))
                or (op.completion_id is not None and (type(op.completion_id) is not str or not op.completion_id.strip()))):
            raise GrammarError("OPERATOR_TERM_INCOMPATIBLE")
        positions: set[int] = set()
        for arg in op.arguments:
            if (type(arg) is not Argument or type(arg.position) is not int or arg.position < 0
                    or arg.position in positions or not isinstance(arg.mode, ArgumentMode)
                    or type(arg.target_id) is not str or arg.target_id not in by_id
                    or (arg.name is not None and (type(arg.name) is not str or not arg.name.strip()))):
                raise GrammarError("OPERATOR_ARGUMENT_INVALID")
            positions.add(arg.position)
            operand_edges[term.identity.qualified_id].append(arg.target_id)
        if op.arguments and positions != set(range(len(positions))):
            raise GrammarError("OPERATOR_ARGUMENT_ORDER_INVALID")
        exact_arity = {
            OperatorKind.ARITHMETIC_BINARY: 2,
            OperatorKind.ARITHMETIC_UNARY: 1,
            OperatorKind.CONVERSION: 1,
            OperatorKind.PROPERTY_READ: 1,
            OperatorKind.PROPERTY_WRITE: 1,
            OperatorKind.DESTRUCTION: 1,
            OperatorKind.ASYNC_COMPLETION: 1,
        }
        if op.kind in exact_arity and len(op.arguments) != exact_arity[op.kind]:
            raise GrammarError("OPERATOR_ARITY_INVALID")
        if op.kind in {OperatorKind.REDUCTION, OperatorKind.TRANSFER} and len(op.arguments) < 2:
            raise GrammarError("OPERATOR_ARITY_INVALID")
        if op.kind is OperatorKind.ALLOCATION and op.arguments:
            raise GrammarError("OPERATOR_ARITY_INVALID")
        if op.kind is OperatorKind.METHOD_DECLARATION and any(arg.mode not in {ArgumentMode.IN, ArgumentMode.OUT,
                                                                                ArgumentMode.INOUT, ArgumentMode.BORROW,
                                                                                ArgumentMode.REFERENCE, ArgumentMode.MOVE}
                                                              for arg in op.arguments):
            raise GrammarError("METHOD_SIGNATURE_MODE_INVALID")
        if op.kind is OperatorKind.METHOD_INVOCATION:
            if term.epistemic is Epistemic.DECLARED_NOT_EXECUTED:
                raise GrammarError("INVOCATION_STATUS_CONTRADICTS_DECLARATION")
            if term.epistemic in {Epistemic.AVAILABLE_NOT_INVOKED, Epistemic.EVENT_DECLARED}:
                raise GrammarError("INVOCATION_STATUS_NOT_REALIZED")
            if type(op.target_id) is not str or op.target_id not in by_id:
                raise GrammarError("METHOD_TARGET_REQUIRED")
            if by_id[op.target_id].sort not in {TermSort.ENTITY, TermSort.STRUCTURE, TermSort.TYPE}:
                raise GrammarError("METHOD_TARGET_SORT_INVALID")
        if op.kind is OperatorKind.METHOD_DECLARATION and term.epistemic is not Epistemic.DECLARED_NOT_EXECUTED:
            raise GrammarError("METHOD_DECLARATION_EPISTEMIC_STATUS_INVALID")
        if op.kind is OperatorKind.ASYNC_START and (type(op.completion_id) is not str or op.completion_id not in by_id):
            raise GrammarError("ASYNC_COMPLETION_RELATION_REQUIRED")
        if op.result_type is not None:
            _validate_type(op.result_type, f"{term.identity.local_id}/result")
        if op.kind is OperatorKind.ARITHMETIC_BINARY:
            arithmetic_name = _ARITHMETIC_NAMES.get(op.native_name)
            if arithmetic_name is None:
                raise GrammarError("ARITHMETIC_OPERATOR_SEMANTICS_UNQUALIFIED")
            operand_types = [by_id[arg.target_id].type_expr for arg in op.arguments]
            if (any(item is None for item in operand_types) or len({
                    json.dumps(_type_to_dict(item), sort_keys=True, separators=(",", ":"))
                    for item in operand_types}) != 1):
                raise GrammarError("ARITHMETIC_OPERAND_TYPES_INCOMPATIBLE")
            if (operand_types[0].kind is not TypeKind.SCALAR
                    or operand_types[0].name.casefold() not in _ARITHMETIC_SCALARS):
                raise GrammarError("ARITHMETIC_OPERAND_TYPES_INCOMPATIBLE")
            if operand_types[0].name.casefold() not in _QUALIFIED_ARITHMETIC_TYPE_NAMES:
                raise GrammarError("ARITHMETIC_TYPE_SEMANTICS_UNQUALIFIED")
            if op.result_type is None or _type_to_dict(op.result_type) != _type_to_dict(operand_types[0]):
                raise GrammarError("ARITHMETIC_RESULT_TYPE_INCOMPATIBLE")
            if any(effect not in {Effect.MAY_RAISE} for effect in op.effects):
                raise GrammarError("ARITHMETIC_EFFECTS_UNQUALIFIED")
            if any(arg.mode is not ArgumentMode.IN for arg in op.arguments):
                raise GrammarError("ARITHMETIC_ARGUMENT_MODE_INVALID")
        if op.kind is OperatorKind.PROPERTY_WRITE:
            if len(op.arguments) != 1 or op.target_id not in by_id:
                raise GrammarError("PROPERTY_WRITE_TARGET_OR_VALUE_REQUIRED")
            target = by_id[op.target_id]
            value = by_id[op.arguments[0].target_id]
            if target.type_expr is None or value.type_expr is None or _type_to_dict(target.type_expr) != _type_to_dict(value.type_expr):
                raise GrammarError("PROPERTY_WRITE_VALUE_TYPE_INCOMPATIBLE")
        if any(not isinstance(effect, Effect) for effect in op.effects):
            raise GrammarError("OPERATOR_EFFECT_INVALID")
        for constraint in op.preconditions:
            if (type(constraint) is not Constraint or not isinstance(constraint.kind, ConstraintKind)
                    or type(constraint.subject_id) is not str or constraint.subject_id not in by_id
                    or any(value is not None and type(value) not in {str, int}
                           for value in (constraint.lower, constraint.upper))
                    or (constraint.unit is not None and (type(constraint.unit) is not str or not constraint.unit.strip()))
                    or (constraint.contract_ref is not None and (type(constraint.contract_ref) is not str
                                                                  or not constraint.contract_ref.strip()))
                    or (constraint.unit is not None and by_id[constraint.subject_id].type_expr is not None
                        and by_id[constraint.subject_id].type_expr.unit not in {None, constraint.unit})):
                raise GrammarError("OPERATOR_CONSTRAINT_INVALID")

    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(term_id: str) -> None:
        if term_id in visiting:
            raise GrammarError("OPERAND_GRAPH_CYCLE_REQUIRES_LOOP_TERM")
        if term_id in visited:
            return
        visiting.add(term_id)
        for target in operand_edges[term_id]:
            visit(target)
        visiting.remove(term_id)
        visited.add(term_id)

    for term_id in by_id:
        visit(term_id)

    for relation in graph.relations:
        if type(relation) is not Relation or not isinstance(relation.kind, RelationKind):
            raise GrammarError("RELATION_KIND_INVALID")
        if (type(relation.source_id) is not str or type(relation.target_id) is not str
                or relation.source_id not in by_id or relation.target_id not in by_id):
            raise GrammarError("RELATION_ENDPOINT_MISSING")
        source, target = by_id[relation.source_id], by_id[relation.target_id]
        domain, range_ = _RELATION_DOMAINS[relation.kind]
        if source.sort not in domain or target.sort not in range_:
            raise GrammarError("RELATION_DOMAIN_RANGE_INVALID")
        if not isinstance(relation.epistemic, Epistemic):
            raise GrammarError("RELATION_EPISTEMIC_INVALID")
        if relation.kind is RelationKind.CAUSES and (
                relation.epistemic is not Epistemic.OPERATION_OBSERVED or not relation.evidence_refs):
            raise GrammarError("CAUSAL_RELATION_REQUIRES_DEMONSTRATED_EVIDENCE")
        if relation.kind is RelationKind.EQUIVALENT_TO and not relation.fidelity_scope:
            raise GrammarError("EQUIVALENCE_REQUIRES_FIDELITY_SCOPE")
        if (type(relation.evidence_refs) is not tuple
                or any(type(ref) is not str or not ref.strip() for ref in relation.evidence_refs)
                or (relation.fidelity_scope is not None and (type(relation.fidelity_scope) is not str
                                                              or not relation.fidelity_scope.strip()))):
            raise GrammarError("RELATION_EVIDENCE_REFERENCE_INVALID")
    return {"status": "TYPED_GRAMMAR_CANDIDATE_VALID", "terms": len(graph.terms),
            "relations": len(graph.relations), "unique_scoped_identities": len(identities),
            "operator_terms": sum(term.operator is not None for term in graph.terms),
            "semantically_profile_qualified_operator_terms": sum(
                term.operator is not None and term.operator.kind is OperatorKind.ARITHMETIC_BINARY
                and term.operator.native_name in _ARITHMETIC_NAMES
                and all(by_id[arg.target_id].type_expr is not None
                        and by_id[arg.target_id].type_expr.kind is TypeKind.SCALAR
                        and by_id[arg.target_id].type_expr.name.casefold() in _QUALIFIED_ARITHMETIC_TYPE_NAMES
                        for arg in term.operator.arguments)
                for term in graph.terms),
            "operator_semantics_scope": "ARBITRARY_PRECISION_INTEGER_ADD_SUB_PROFILE_ONLY",
            "execution_performed": False, "canonical_alphabet_changed": False,
            "authenticity": "NOT_ESTABLISHED_BY_GRAMMAR_VALIDATION"}


def _type_to_dict(value: TypeExpr | None) -> Any:
    if value is None:
        return None
    return {"kind": value.kind.value, "name": value.name,
            "args": [_type_to_dict(arg) for arg in value.args],
            "dimensions": list(value.dimensions), "unit": value.unit, "nullable": value.nullable,
            "cardinality_min": value.cardinality_min, "cardinality_max": value.cardinality_max}


def graph_to_data(graph: Graph) -> dict[str, Any]:
    validate_graph(graph)
    terms = []
    for term in graph.terms:
        op = term.operator
        terms.append({"scope": term.identity.scope, "local_id": term.identity.local_id,
                      "qualified_id": term.identity.qualified_id,
                      "primitive": term.primitive, "sort": term.sort.value,
                      "epistemic": term.epistemic.value, "source_ref": term.source_ref,
                      "type": _type_to_dict(term.type_expr),
                      "operator": None if op is None else {
                          "kind": op.kind.value, "native_name": op.native_name,
                          "arguments": [{"position": a.position, "target_id": a.target_id,
                                         "mode": a.mode.value, "name": a.name} for a in op.arguments],
                          "result_type": _type_to_dict(op.result_type),
                          "preconditions": [{"kind": c.kind.value, "subject_id": c.subject_id,
                                             "lower": c.lower, "upper": c.upper, "unit": c.unit,
                                             "contract_ref": c.contract_ref} for c in op.preconditions],
                          "effects": [e.value for e in op.effects], "target_id": op.target_id,
                          "completion_id": op.completion_id},
                      "attributes": [{"name": a.name, "kind": a.value.kind, "value": a.value.value}
                                     for a in term.attributes]})
    relations = [{"source_id": r.source_id, "target_id": r.target_id, "kind": r.kind.value,
                  "epistemic": r.epistemic.value, "evidence_refs": list(r.evidence_refs),
                  "fidelity_scope": r.fidelity_scope} for r in graph.relations]
    return {"schema": GRAMMAR_SCHEMA, "alphabet": sorted(HISTORICAL_TOKENS),
            "terms": terms, "relations": relations}


def graph_from_data(data: Any) -> Graph:
    """Decode only the declared typed grammar productions, not arbitrary JSON payloads."""
    if type(data) is not dict or set(data) != {"schema", "alphabet", "terms", "relations"}:
        raise GrammarError("SERIALIZED_GRAPH_FIELDS_INVALID")
    if data["schema"] != GRAMMAR_SCHEMA or data["alphabet"] != sorted(HISTORICAL_TOKENS):
        raise GrammarError("SERIALIZED_GRAPH_CONTRACT_INVALID")

    def parse_type(obj: Any) -> TypeExpr | None:
        if obj is None:
            return None
        fields = {"kind", "name", "args", "dimensions", "unit", "nullable", "cardinality_min", "cardinality_max"}
        if (type(obj) is not dict or set(obj) != fields
                or type(obj["args"]) is not list or type(obj["dimensions"]) is not list):
            raise GrammarError("SERIALIZED_TYPE_FIELDS_INVALID")
        return TypeExpr(TypeKind(obj["kind"]), obj["name"], tuple(parse_type(x) for x in obj["args"]),
                        tuple(obj["dimensions"]), obj["unit"], obj["nullable"],
                        obj["cardinality_min"], obj["cardinality_max"])

    if type(data["terms"]) is not list or type(data["relations"]) is not list:
        raise GrammarError("SERIALIZED_GRAPH_COLLECTIONS_INVALID")
    terms = []
    for obj in data["terms"]:
        fields = {"scope", "local_id", "qualified_id", "primitive", "sort", "epistemic", "source_ref", "type", "operator", "attributes"}
        if type(obj) is not dict or set(obj) != fields:
            raise GrammarError("SERIALIZED_TERM_FIELDS_INVALID")
        if obj["qualified_id"] != Identity(obj["scope"], obj["local_id"]).qualified_id:
            raise GrammarError("SERIALIZED_QUALIFIED_ID_MISMATCH")
        op_obj = obj["operator"]
        operator = None
        if op_obj is not None:
            if (type(op_obj) is not dict or set(op_obj) != {"kind", "native_name", "arguments", "result_type",
                                                             "preconditions", "effects", "target_id", "completion_id"}
                    or type(op_obj["arguments"]) is not list or type(op_obj["preconditions"]) is not list
                    or type(op_obj["effects"]) is not list):
                raise GrammarError("SERIALIZED_OPERATOR_FIELDS_INVALID")
            if any(type(a) is not dict or set(a) != {"position", "target_id", "mode", "name"}
                   for a in op_obj["arguments"]):
                raise GrammarError("SERIALIZED_ARGUMENT_FIELDS_INVALID")
            if any(type(c) is not dict or set(c) != {"kind", "subject_id", "lower", "upper", "unit", "contract_ref"}
                   for c in op_obj["preconditions"]):
                raise GrammarError("SERIALIZED_CONSTRAINT_FIELDS_INVALID")
            operator = Operator(OperatorKind(op_obj["kind"]), op_obj["native_name"],
                tuple(Argument(a["position"], a["target_id"], ArgumentMode(a["mode"]), a["name"])
                      for a in op_obj["arguments"]), parse_type(op_obj["result_type"]),
                tuple(Constraint(ConstraintKind(c["kind"]), c["subject_id"], c["lower"], c["upper"],
                                 c["unit"], c["contract_ref"]) for c in op_obj["preconditions"]),
                tuple(Effect(e) for e in op_obj["effects"]), op_obj["target_id"], op_obj["completion_id"])
        if (type(obj["attributes"]) is not list
                or any(type(a) is not dict or set(a) != {"name", "kind", "value"} for a in obj["attributes"])):
            raise GrammarError("SERIALIZED_ATTRIBUTE_FIELDS_INVALID")
        attrs = tuple(Attribute(a["name"], Atom(a["kind"], a["value"])) for a in obj["attributes"])
        terms.append(Term(Identity(obj["scope"], obj["local_id"]), obj["primitive"], TermSort(obj["sort"]),
                          Epistemic(obj["epistemic"]), obj["source_ref"], parse_type(obj["type"]), operator, attrs))
    if any(type(r) is not dict or set(r) != {"source_id", "target_id", "kind", "epistemic", "evidence_refs", "fidelity_scope"}
           for r in data["relations"]):
        raise GrammarError("SERIALIZED_RELATION_FIELDS_INVALID")
    relations = tuple(Relation(r["source_id"], r["target_id"], RelationKind(r["kind"]),
                               Epistemic(r["epistemic"]), tuple(r["evidence_refs"]), r["fidelity_scope"])
                      for r in data["relations"])
    graph = Graph(tuple(terms), relations)
    validate_graph(graph)
    return graph


def graph_from_native_tree(value: Any, *, scope: str, source_ref: str) -> Graph:
    """Decompose a JSON-compatible native contract into explicit typed terms.

    Object keys, array positions, scalar types, identities and containment are
    represented by grammar productions rather than an opaque serialized blob.
    """
    if type(scope) is not str or not scope.strip() or type(source_ref) is not str or not source_ref.strip():
        raise GrammarError("NATIVE_TREE_PROVENANCE_INVALID")
    terms: list[Term] = []
    relations: list[Relation] = []

    def scalar_atom(item: Any) -> tuple[Atom, TypeExpr]:
        if item is None:
            return Atom("NULL", None), TypeExpr(TypeKind.SCALAR, "null")
        if type(item) is bool:
            return Atom("BOOLEAN", item), TypeExpr(TypeKind.SCALAR, "boolean")
        if type(item) is int:
            return Atom("INTEGER", item), TypeExpr(TypeKind.SCALAR, "integer")
        if type(item) is float:
            import math
            if not math.isfinite(item):
                raise GrammarError("NATIVE_TREE_NONFINITE_NUMBER")
            return Atom("DECIMAL", repr(item)), TypeExpr(TypeKind.SCALAR, "decimal")
        if type(item) is str:
            return Atom("STRING", item), TypeExpr(TypeKind.SCALAR, "string")
        raise GrammarError("NATIVE_TREE_VALUE_UNSUPPORTED")

    def visit(item: Any, local_id: str, parent_id: str | None = None,
              member: str | int | None = None, active_objects: frozenset[int] = frozenset(), depth: int = 0) -> str:
        if depth > MAX_NATIVE_TREE_DEPTH or len(terms) >= MAX_NATIVE_TREE_TERMS:
            raise GrammarError("NATIVE_TREE_RESOURCE_LIMIT")
        if type(item) in {dict, list}:
            if id(item) in active_objects:
                raise GrammarError("NATIVE_TREE_CYCLE")
            active_objects = active_objects | {id(item)}
        qualified_id = Identity(scope, local_id).qualified_id
        if type(item) is dict:
            term = Term(Identity(scope, local_id), "VALUE", TermSort.STRUCTURE,
                        Epistemic.DECLARED_NOT_EXECUTED, source_ref,
                        TypeExpr(TypeKind.NAMED, "record"), None,
                        (Attribute("container_kind", Atom("STRING", "OBJECT")),))
            children = list(item.items())
        elif type(item) is list:
            term = Term(Identity(scope, local_id), "VALUE", TermSort.STRUCTURE,
                        Epistemic.DECLARED_NOT_EXECUTED, source_ref,
                        TypeExpr(TypeKind.COLLECTION, "array", (TypeExpr(TypeKind.OPAQUE, "element"),)), None,
                        (Attribute("container_kind", Atom("STRING", "ARRAY")),))
            children = list(enumerate(item))
        else:
            atom, scalar_type = scalar_atom(item)
            term = Term(Identity(scope, local_id), "VALUE", TermSort.VALUE,
                        Epistemic.DECLARED_NOT_EXECUTED, source_ref, scalar_type, None,
                        (Attribute("native_value", atom),))
            children = []
        if parent_id is not None:
            member_attr = (Attribute("member_index", Atom("INTEGER", member)) if type(member) is int
                           else Attribute("member_name", Atom("STRING", member)))
            term = Term(term.identity, term.primitive, term.sort, term.epistemic, term.source_ref,
                        term.type_expr, term.operator, term.attributes + (member_attr,))
            relations.append(Relation(parent_id, qualified_id, RelationKind.CONTAINS,
                                      Epistemic.DECLARED_NOT_EXECUTED, (source_ref,)))
        terms.append(term)
        for member_key, child in children:
            if type(item) is dict and type(member_key) is not str:
                raise GrammarError("NATIVE_TREE_OBJECT_KEY_INVALID")
            suffix = f"/k:{quote(member_key, safe='')}" if type(member_key) is str else f"/i:{member_key}"
            visit(child, local_id + suffix, qualified_id, member_key, active_objects, depth + 1)
        return qualified_id

    visit(value, "root")
    graph = Graph(tuple(terms), tuple(relations))
    validate_graph(graph)
    return graph


def native_tree_from_graph(graph: Graph) -> Any:
    """Rebuild a JSON-compatible tree from typed grammar terms, no source copy."""
    validate_graph(graph)
    by_id = {term.identity.qualified_id: term for term in graph.terms}
    children: dict[str, list[str]] = {key: [] for key in by_id}
    for relation in graph.relations:
        if relation.kind is not RelationKind.CONTAINS:
            raise GrammarError("NATIVE_TREE_RELATION_UNSUPPORTED")
        children[relation.source_id].append(relation.target_id)
    roots = [key for key, term in by_id.items() if term.identity.local_id == "root"]
    if len(roots) != 1:
        raise GrammarError("NATIVE_TREE_ROOT_INVALID")
    root_term = by_id[roots[0]]
    if any(term.identity.scope != root_term.identity.scope or term.source_ref != root_term.source_ref
           for term in graph.terms):
        raise GrammarError("NATIVE_TREE_SCOPE_OR_PROVENANCE_INCONSISTENT")
    parents: dict[str, int] = {key: 0 for key in by_id}
    for targets in children.values():
        for target in targets:
            parents[target] += 1
    if parents[roots[0]] != 0 or any(count != 1 for key, count in parents.items() if key != roots[0]):
        raise GrammarError("NATIVE_TREE_PARENT_CARDINALITY_INVALID")
    visited: set[str] = set()

    def build(key: str, active: set[str]) -> Any:
        if key in active:
            raise GrammarError("NATIVE_TREE_CYCLE")
        if key in visited:
            raise GrammarError("NATIVE_TREE_SHARED_CHILD_INVALID")
        visited.add(key)
        term = by_id[key]
        if term.sort is TermSort.VALUE:
            values = [attr.value for attr in term.attributes if attr.name == "native_value"]
            if len(values) != 1:
                raise GrammarError("NATIVE_TREE_SCALAR_VALUE_INVALID")
            atom = values[0]
            if not _native_atom_type_matches(atom, term.type_expr):
                raise GrammarError("NATIVE_TREE_SCALAR_TYPE_MISMATCH")
            return float(atom.value) if atom.kind == "DECIMAL" else atom.value
        kinds = [attr.value.value for attr in term.attributes if attr.name == "container_kind"]
        if len(kinds) != 1 or kinds[0] not in {"OBJECT", "ARRAY"}:
            raise GrammarError("NATIVE_TREE_CONTAINER_KIND_INVALID")
        expected_container = (term.type_expr.kind is TypeKind.NAMED and term.type_expr.name == "record"
                              if kinds[0] == "OBJECT" else
                              term.type_expr.kind is TypeKind.COLLECTION and term.type_expr.name == "array")
        if not expected_container:
            raise GrammarError("NATIVE_TREE_CONTAINER_TYPE_MISMATCH")
        members: list[tuple[str | int, Any]] = []
        for child_id in children[key]:
            child = by_id[child_id]
            indexes = [a.value.value for a in child.attributes if a.name == "member_index"]
            names = [a.value.value for a in child.attributes if a.name == "member_name"]
            if kinds[0] == "ARRAY":
                if len(indexes) != 1 or names or type(indexes[0]) is not int:
                    raise GrammarError("NATIVE_TREE_ARRAY_MEMBER_INVALID")
                member: str | int = indexes[0]
                expected_segment = f"/i:{member}"
            else:
                if len(names) != 1 or indexes or type(names[0]) is not str:
                    raise GrammarError("NATIVE_TREE_OBJECT_MEMBER_INVALID")
                member = names[0]
                expected_segment = f"/k:{quote(member, safe='')}"
            if child.identity.local_id != term.identity.local_id + expected_segment:
                raise GrammarError("NATIVE_TREE_MEMBER_IDENTITY_MISMATCH")
            members.append((member, build(child_id, active | {key})))
        keys = [member for member, _ in members]
        if len(keys) != len(set(keys)):
            raise GrammarError("NATIVE_TREE_MEMBER_DUPLICATE")
        if kinds[0] == "ARRAY":
            members.sort(key=lambda pair: pair[0])
            if [member for member, _ in members] != list(range(len(members))):
                raise GrammarError("NATIVE_TREE_ARRAY_INDEX_GAP")
            return [value for _, value in members]
        return {member: value for member, value in members}

    rebuilt = build(roots[0], set())
    if len(visited) != len(by_id):
        raise GrammarError("NATIVE_TREE_DISCONNECTED_TERMS")
    return rebuilt


def canonical_roundtrip(graph: Graph) -> dict[str, Any]:
    data = graph_to_data(graph)
    encoded = json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
    rebuilt = graph_from_data(json.loads(encoded))
    rebuilt_data = graph_to_data(rebuilt)
    return {"status": "CANDIDATE_GRAMMAR_STRUCTURAL_ROUNDTRIP", "sha256": hashlib.sha256(encoded).hexdigest(),
            "source_and_reconstructed_structure_equal": data == rebuilt_data,
            "byte_identity_claimed": False, "native_runtime_behavior_claimed": False,
            "graph": rebuilt}


__all__ = ["Argument", "ArgumentMode", "Atom", "Attribute", "Constraint", "ConstraintKind",
           "Effect", "Epistemic", "Graph", "GrammarError", "HISTORICAL_TOKENS", "Identity",
           "Operator", "OperatorKind", "Relation", "RelationKind", "Term", "TermSort", "TypeExpr",
           "TypeKind", "canonical_roundtrip", "graph_from_data", "graph_to_data",
           "graph_from_native_tree", "historical_token_grammar_coverage", "native_tree_from_graph", "validate_graph"]
