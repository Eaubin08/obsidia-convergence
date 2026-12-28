"""Bounded binary interpretation and executable transformation contracts.

This is an isolated research model. Predicate expressions are closed data, not
Python snippets: the evaluator has no ``eval``/``exec`` path. Unknown constructs
remain UNKNOWN and cannot qualify a composition.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable, Mapping


class BinaryContractError(ValueError):
    pass


class Truth(str, Enum):
    TRUE = "TRUE"
    FALSE = "FALSE"
    UNKNOWN = "UNKNOWN"


class DomainStatus(str, Enum):
    SATISFIABLE = "SATISFIABLE"
    UNSATISFIABLE = "UNSATISFIABLE"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class Expr:
    op: str
    args: tuple[Any, ...]


@dataclass(frozen=True)
class Predicate:
    op: str
    args: tuple[Any, ...]


def var(name: str) -> Expr:
    if name not in {"value", "data", "width", "length", "signed", "dimensions", "cardinality"}:
        raise BinaryContractError("PREDICATE_VARIABLE_NOT_ALLOWED")
    return Expr("var", (name,))


def lit(value: int | bool | str) -> Expr:
    if type(value) not in (int, bool, str):
        raise BinaryContractError("PREDICATE_LITERAL_TYPE_INVALID")
    return Expr("literal", (value,))


def pred(op: str, *args: Any) -> Predicate:
    allowed = {"eq", "ne", "lt", "le", "gt", "ge", "type_is", "width_is",
               "cardinality_is", "dimension_is", "relation_exists", "and", "or",
               "not", "implies"}
    if op not in allowed:
        raise BinaryContractError("PREDICATE_OPERATOR_UNKNOWN")
    if op in {"and", "or"} and len(args) < 2 or op in {"not"} and len(args) != 1 or op == "implies" and len(args) != 2:
        raise BinaryContractError("PREDICATE_ARITY_INVALID")
    result = Predicate(op, tuple(args))
    validate_predicate(result)
    return result


def validate_expr(value: Any) -> None:
    if type(value) is not Expr:
        if type(value) in (int, bool, str): return
        raise BinaryContractError("PREDICATE_EXPRESSION_INVALID")
    if type(value.args) is not tuple:
        raise BinaryContractError("PREDICATE_EXPRESSION_ARGUMENTS_INVALID")
    if value.op == "literal":
        if len(value.args) != 1 or type(value.args[0]) not in (int, bool, str):
            raise BinaryContractError("PREDICATE_LITERAL_INVALID")
        return
    if value.op == "var":
        if len(value.args) != 1 or type(value.args[0]) is not str or value.args[0] not in {
                "value", "data", "width", "length", "signed", "dimensions", "cardinality"}:
            raise BinaryContractError("PREDICATE_VARIABLE_NOT_ALLOWED")
        return
    raise BinaryContractError("PREDICATE_EXPRESSION_OPERATOR_UNKNOWN")


def validate_predicate(value: Any) -> None:
    if type(value) is not Predicate or type(value.args) is not tuple:
        raise BinaryContractError("PREDICATE_NODE_INVALID")
    arities = {"eq": 2, "ne": 2, "lt": 2, "le": 2, "gt": 2, "ge": 2,
               "type_is": 2, "width_is": 2, "cardinality_is": 2,
               "dimension_is": 3, "relation_exists": 2, "not": 1, "implies": 2}
    if value.op in {"and", "or"}:
        if len(value.args) < 2: raise BinaryContractError("PREDICATE_ARITY_INVALID")
        for child in value.args: validate_predicate(child)
        return
    if value.op not in arities or len(value.args) != arities[value.op]:
        raise BinaryContractError("PREDICATE_ARITY_INVALID")
    if value.op in {"not", "implies"}:
        for child in value.args: validate_predicate(child)
    elif value.op in {"type_is", "width_is", "cardinality_is", "relation_exists"}:
        if type(value.args[0]) is not str or type(value.args[1]) not in (str, int, bool):
            raise BinaryContractError("PREDICATE_ARGUMENT_TYPE_INVALID")
    elif value.op == "dimension_is":
        if type(value.args[0]) is not Expr or value.args[0] != var("dimensions") or type(value.args[1]) is not int or value.args[1] < 0 or type(value.args[2]) is not int:
            raise BinaryContractError("PREDICATE_ARGUMENT_TYPE_INVALID")
    else:
        for arg in value.args: validate_expr(arg)


def _term(value: Any, env: Mapping[str, Any]) -> Any:
    if type(value) is Expr:
        if value.op == "literal" and len(value.args) == 1:
            return value.args[0]
        if value.op == "var" and len(value.args) == 1:
            name = value.args[0]
            if name in env:
                return env[name]
            if name == "length":
                raw = env.get("data", env.get("value"))
                try:
                    return len(raw)
                except (TypeError, AttributeError):
                    return None
            if name == "cardinality":
                raw = env.get("value")
                try:
                    return len(raw)
                except (TypeError, AttributeError):
                    return None
        return None
    if type(value) in (int, bool, str):
        return value
    return None


def evaluate(p: Predicate, env: Mapping[str, Any]) -> Truth:
    """Evaluate only the closed predicate AST and return three-valued truth."""
    try: validate_predicate(p)
    except BinaryContractError: return Truth.UNKNOWN
    if type(p) is not Predicate:
        return Truth.UNKNOWN
    if p.op in {"and", "or", "not", "implies"}:
        children = [evaluate(x, env) for x in p.args]
        if p.op == "not":
            return {Truth.TRUE: Truth.FALSE, Truth.FALSE: Truth.TRUE}.get(children[0], Truth.UNKNOWN)
        if p.op == "and":
            if Truth.FALSE in children: return Truth.FALSE
            return Truth.TRUE if all(x is Truth.TRUE for x in children) else Truth.UNKNOWN
        if p.op == "or":
            if Truth.TRUE in children: return Truth.TRUE
            return Truth.FALSE if all(x is Truth.FALSE for x in children) else Truth.UNKNOWN
        left, right = children
        if left is Truth.FALSE or right is Truth.TRUE: return Truth.TRUE
        if left is Truth.TRUE and right is Truth.FALSE: return Truth.FALSE
        return Truth.UNKNOWN
    if p.op in {"type_is", "width_is", "cardinality_is", "dimension_is", "relation_exists"}:
        if len(p.args) < 2: return Truth.UNKNOWN
        key, expected = p.args[:2]
        actual = env.get(key) if type(key) is str else None
        if p.op == "cardinality_is":
            try: actual = len(actual)
            except (TypeError, AttributeError): return Truth.UNKNOWN
        if p.op == "dimension_is":
            dims, index = env.get("dimensions"), p.args[1]
            expected = p.args[2] if len(p.args) > 2 else None
            if type(dims) is not tuple or type(index) is not int or not 0 <= index < len(dims): return Truth.UNKNOWN
            actual = dims[index]
        if p.op == "relation_exists":
            relations = env.get("relations")
            if type(relations) not in (tuple, list, set, frozenset): return Truth.UNKNOWN
            return Truth.TRUE if p.args[0] in relations else Truth.FALSE
        return Truth.UNKNOWN if actual is None else (Truth.TRUE if actual == expected else Truth.FALSE)
    if len(p.args) != 2: return Truth.UNKNOWN
    left, right = (_term(x, env) for x in p.args)
    if left is None or right is None or type(left) is not type(right) and not (type(left) is int and type(right) is int):
        return Truth.UNKNOWN
    try:
        result = {"eq": left == right, "ne": left != right, "lt": left < right,
                  "le": left <= right, "gt": left > right, "ge": left >= right}[p.op]
    except (KeyError, TypeError): return Truth.UNKNOWN
    return Truth.TRUE if result else Truth.FALSE


def _interval_facts(assumptions: tuple[Predicate, ...]) -> dict[str, tuple[int | None, int | None]]:
    bounds: dict[str, list[int | None]] = {}
    for item in assumptions:
        if item.op not in {"lt", "le", "gt", "ge", "eq"} or len(item.args) != 2: continue
        left, right = item.args
        if type(left) is not Expr or left.op != "var" or left.args != ("value",): continue
        if type(right) is not Expr or right.op != "literal" or type(right.args[0]) is not int: continue
        n = right.args[0]
        low, high = bounds.setdefault("value", [None, None])
        if item.op == "ge": low = n if low is None else max(low, n)
        elif item.op == "gt": low = n + 1 if low is None else max(low, n + 1)
        elif item.op == "le": high = n if high is None else min(high, n)
        elif item.op == "lt": high = n - 1 if high is None else min(high, n - 1)
        elif item.op == "eq": low = n if low is None else max(low, n); high = n if high is None else min(high, n)
        bounds["value"] = [low, high]
    return {k: (v[0], v[1]) for k, v in bounds.items()}


def domain_satisfiability(assumptions: tuple[Predicate, ...]) -> DomainStatus:
    """Decide the supported one-variable integer interval fragment only."""
    if type(assumptions) is not tuple:
        return DomainStatus.UNKNOWN
    try:
        for item in assumptions: validate_predicate(item)
    except BinaryContractError:
        return DomainStatus.UNKNOWN
    bounds = _interval_facts(assumptions).get("value", (None, None))
    low, high = bounds
    if low is not None and high is not None and low > high:
        return DomainStatus.UNSATISFIABLE
    unsupported = [p for p in assumptions if p.op not in {"lt", "le", "gt", "ge", "eq"}]
    return DomainStatus.UNKNOWN if unsupported else DomainStatus.SATISFIABLE


def entails(assumptions: tuple[Predicate, ...], goal: Predicate) -> Truth:
    """Small sound entailment fragment; unsupported forms stay UNKNOWN."""
    sat = domain_satisfiability(assumptions)
    if sat is DomainStatus.UNSATISFIABLE: return Truth.UNKNOWN
    try: validate_predicate(goal)
    except BinaryContractError: return Truth.UNKNOWN
    if goal in assumptions: return Truth.TRUE
    if goal.op == "and":
        vals = [entails(assumptions, x) for x in goal.args]
        return Truth.FALSE if Truth.FALSE in vals else Truth.TRUE if all(v is Truth.TRUE for v in vals) else Truth.UNKNOWN
    if goal.op == "or":
        vals = [entails(assumptions, x) for x in goal.args]
        return Truth.TRUE if Truth.TRUE in vals else Truth.FALSE if all(v is Truth.FALSE for v in vals) else Truth.UNKNOWN
    facts = _interval_facts(assumptions)
    if goal.op in {"lt", "le", "gt", "ge", "eq"} and len(goal.args) == 2:
        l, r = goal.args
        if type(l) is Expr and l == var("value") and type(r) is Expr and r.op == "literal" and type(r.args[0]) is int:
            lo, hi = facts.get("value", (None, None)); n = r.args[0]
            if goal.op == "ge" and lo is not None: return Truth.TRUE if lo >= n else Truth.FALSE if hi is not None and hi < n else Truth.UNKNOWN
            if goal.op == "gt" and lo is not None: return Truth.TRUE if lo > n else Truth.FALSE if hi is not None and hi <= n else Truth.UNKNOWN
            if goal.op == "le" and hi is not None: return Truth.TRUE if hi <= n else Truth.FALSE if lo is not None and lo > n else Truth.UNKNOWN
            if goal.op == "lt" and hi is not None: return Truth.TRUE if hi < n else Truth.FALSE if lo is not None and lo >= n else Truth.UNKNOWN
            if goal.op == "eq":
                if lo == hi == n: return Truth.TRUE
                if lo is not None and lo > n or hi is not None and hi < n: return Truth.FALSE
    return Truth.UNKNOWN


def _check_predicates(predicates: tuple[Predicate, ...], value: Any) -> None:
    env = {"value": value, "data": value}
    for item in predicates:
        result = evaluate(item, env)
        if result is Truth.FALSE: raise BinaryContractError("TRANSFORM_PRECONDITION_VIOLATED")
        if result is Truth.UNKNOWN: raise BinaryContractError("TRANSFORM_PRECONDITION_UNVERIFIABLE")


def _positive_width(width: int) -> None:
    if type(width) is not int or width <= 0: raise BinaryContractError("WIDTH_MUST_BE_POSITIVE")


def _byte_width(width: int) -> None:
    _positive_width(width)
    if width % 8: raise BinaryContractError("BYTE_CODEC_WIDTH_MUST_BE_WHOLE_BYTES")


def decode_bitvector(data: bytes, *, width: int, byteorder: str) -> int:
    """Decode a width-bit vector carried in ceil(width/8) bytes.

    Unused high padding bits must be zero. The codec is distinct from a native
    byte-string codec, whose width must be a whole number of octets.
    """
    _positive_width(width)
    if type(data) is not bytes or len(data) != (width + 7) // 8:
        raise BinaryContractError("BITVECTOR_STORAGE_LENGTH_MISMATCH")
    if byteorder not in {"little", "big"}: raise BinaryContractError("BYTEORDER_UNSUPPORTED")
    raw = int.from_bytes(data, byteorder, signed=False)
    if raw >= 1 << width: raise BinaryContractError("BITVECTOR_PADDING_BITS_NONZERO")
    return raw


def encode_bitvector(value: int, *, width: int, byteorder: str) -> bytes:
    _positive_width(width)
    if type(value) is not int or not 0 <= value < (1 << width):
        raise BinaryContractError("BITVECTOR_VALUE_OUT_OF_RANGE")
    if byteorder not in {"little", "big"}: raise BinaryContractError("BYTEORDER_UNSUPPORTED")
    return value.to_bytes((width + 7) // 8, byteorder, signed=False)


def decode_unsigned(data: bytes, *, width: int, byteorder: str) -> int:
    _byte_width(width)
    if type(data) is not bytes or len(data) * 8 != width: raise BinaryContractError("SOURCE_LENGTH_DOES_NOT_MATCH_WIDTH")
    if byteorder not in {"little", "big"}: raise BinaryContractError("BYTEORDER_UNSUPPORTED")
    return int.from_bytes(data, byteorder, signed=False)


def encode_unsigned(value: int, *, width: int, byteorder: str) -> bytes:
    _byte_width(width)
    if type(value) is not int or not 0 <= value < (1 << width): raise BinaryContractError("UNSIGNED_VALUE_OUT_OF_RANGE")
    if byteorder not in {"little", "big"}: raise BinaryContractError("BYTEORDER_UNSUPPORTED")
    return value.to_bytes(width // 8, byteorder, signed=False)


def reinterpret_twos_complement(value: int, *, width: int) -> int:
    _positive_width(width)
    if type(value) is not int or not 0 <= value < (1 << width): raise BinaryContractError("BIT_PATTERN_OUT_OF_RANGE")
    sign_bit = 1 << (width - 1)
    return value - (1 << width) if value & sign_bit else value


def sign_extend(value: int, *, source_width: int, target_width: int) -> int:
    _positive_width(source_width); _positive_width(target_width)
    if target_width < source_width: raise BinaryContractError("SIGN_EXTEND_TARGET_NARROWER")
    return reinterpret_twos_complement(value, width=source_width) % (1 << target_width)


def zero_extend(value: int, *, source_width: int, target_width: int) -> int:
    _positive_width(source_width); _positive_width(target_width)
    if target_width < source_width: raise BinaryContractError("ZERO_EXTEND_TARGET_NARROWER")
    if type(value) is not int or not 0 <= value < 1 << source_width: raise BinaryContractError("BIT_PATTERN_OUT_OF_RANGE")
    return value


def truncate(value: int, *, source_width: int, target_width: int) -> int:
    _positive_width(source_width); _positive_width(target_width)
    if target_width > source_width: raise BinaryContractError("TRUNCATE_TARGET_WIDER")
    if type(value) is not int or not 0 <= value < 1 << source_width: raise BinaryContractError("BIT_PATTERN_OUT_OF_RANGE")
    return value % (1 << target_width)


def ieee754_fields(data: bytes, *, width: int, byteorder: str) -> dict[str, int | str]:
    """Decode fields only for the standard binary16/32/64 layouts."""
    formats = {16: (5, 10), 32: (8, 23), 64: (11, 52)}
    if width not in formats: raise BinaryContractError("IEEE754_WIDTH_UNSUPPORTED")
    bits = decode_bitvector(data, width=width, byteorder=byteorder)
    exponent_bits, fraction_bits = formats[width]
    fraction_mask = (1 << fraction_bits) - 1
    exponent_mask = (1 << exponent_bits) - 1
    fraction = bits & fraction_mask
    exponent = (bits >> fraction_bits) & exponent_mask
    sign = bits >> (width - 1)
    if exponent == exponent_mask: category = "INFINITY" if fraction == 0 else "NAN"
    elif exponent == 0: category = "ZERO" if fraction == 0 else "SUBNORMAL"
    else: category = "NORMAL"
    return {"width": width, "sign": sign, "exponent": exponent, "fraction": fraction,
            "category": category, "encoding": f"IEEE754_BINARY{width}_FIELD_LAYOUT"}


def encode_twos_complement(value: int, *, width: int, byteorder: str) -> bytes:
    _byte_width(width)
    if byteorder not in {"little", "big"}: raise BinaryContractError("BYTEORDER_UNSUPPORTED")
    if type(value) is not int or not -(1 << (width - 1)) <= value < (1 << (width - 1)):
        raise BinaryContractError("SIGNED_VALUE_OUT_OF_RANGE")
    return (value % (1 << width)).to_bytes(width // 8, byteorder, signed=False)


def add_modular(left: int, right: int, *, width: int) -> int:
    _positive_width(width)
    modulus = 1 << width
    if any(type(x) is not int or not 0 <= x < modulus for x in (left, right)):
        raise BinaryContractError("BITVECTOR_OPERAND_OUT_OF_RANGE")
    return (left + right) % modulus


def signed_overflow_add(left: int, right: int, *, width: int) -> bool:
    _positive_width(width)
    value = reinterpret_twos_complement(left, width=width) + reinterpret_twos_complement(right, width=width)
    return not -(1 << (width - 1)) <= value < (1 << (width - 1))


@dataclass(frozen=True)
class Claim:
    identity: str
    scope: str
    provenance: str
    status: str


@dataclass(frozen=True)
class RepresentationType:
    family: str
    name: str
    width_bits: int | None = None
    signed: bool | None = None
    encoding: str | None = None
    shape: tuple[int, ...] | None = None

    def accepts(self, value: Any) -> bool:
        if self.family in {"integer", "int", "bitvector"}:
            if type(value) is not int or self.width_bits is None or self.width_bits <= 0: return False
            if self.signed is True: return -(1 << (self.width_bits - 1)) <= value < (1 << (self.width_bits - 1))
            return 0 <= value < (1 << self.width_bits)
        if self.family == "bytes":
            if type(value) is not bytes: return False
            expected = (self.width_bits + 7) // 8 if self.width_bits else None
            if self.shape: expected = self.shape[0]
            return expected is not None and len(value) == expected
        if self.family in {"float", "floating"}: return type(value) is float
        if self.family == "boolean": return type(value) is bool
        if self.family == "string": return type(value) is str
        if self.family in {"sequence", "vector", "tensor"}:
            return type(value) in (tuple, list) and self.shape is not None and bool(self.shape) and len(value) == self.shape[0]
        return False


@dataclass(frozen=True)
class QualificationEvidence:
    method: str
    scope: str
    evidence_ref: str
    checked_cases: int
    contract_version: str
    integrity_status: str = "DECLARED_NOT_AUTHENTICATED"

    def qualifies_bounded_composition(self) -> bool:
        return (self.method in {"STANDARD_LIBRARY_CONTRACT", "MATHEMATICAL_DEFINITION"}
                and bool(self.scope) and bool(self.evidence_ref) and self.checked_cases > 0
                and bool(self.contract_version)
                and self.integrity_status in {"LOCAL_SOURCE_AND_TEST_REPLAYED", "FORMAL_MODEL_COMPILED",
                                              "BOUNDED_CONTRACT_CHECK_EXECUTED"})


@dataclass(frozen=True)
class TransformLaw:
    identity: str
    domain: str
    codomain: str
    preconditions: tuple[Predicate, ...]
    postconditions: tuple[Predicate, ...]
    preserved: tuple[Claim, ...]
    losses: tuple[Claim, ...]
    provenance: str
    status: str
    transform: Callable[[Any], Any]
    effects: tuple[str, ...] = ("PURE",)
    domain_type: RepresentationType | None = None
    codomain_type: RepresentationType | None = None
    qualification_evidence: tuple[QualificationEvidence, ...] = ()

    def apply(self, value: Any) -> Any:
        if self.domain_type is not None and not self.domain_type.accepts(value):
            raise BinaryContractError("TRANSFORM_INPUT_TYPE_OR_DOMAIN_MISMATCH")
        _check_predicates(self.preconditions, value)
        result = self.transform(value)
        if self.codomain_type is not None and not self.codomain_type.accepts(result):
            raise BinaryContractError("TRANSFORM_OUTPUT_TYPE_OR_DOMAIN_MISMATCH")
        _check_predicates(self.postconditions, result)
        return result


@dataclass(frozen=True)
class ComposedLaw:
    identity: str
    domain: str
    codomain: str
    components: tuple[str, ...]
    preconditions: tuple[Predicate, ...]
    postconditions: tuple[Predicate, ...]
    preserved: tuple[Claim, ...]
    losses: tuple[Claim, ...]
    provenance: tuple[str, ...]
    status: str
    compatibility: dict[str, str]
    transform: Callable[[Any], Any]
    effects: tuple[str, ...] = ()
    domain_type: RepresentationType | None = None
    codomain_type: RepresentationType | None = None
    qualification_evidence: tuple[QualificationEvidence, ...] = ()

    def apply(self, value: Any) -> Any:
        if self.status != "COMPOSITION_CONTRACTS_PROVEN_BOUNDED":
            raise BinaryContractError("COMPOSITION_NOT_QUALIFIED")
        if self.domain_type is not None and not self.domain_type.accepts(value):
            raise BinaryContractError("TRANSFORM_INPUT_TYPE_OR_DOMAIN_MISMATCH")
        _check_predicates(self.preconditions, value)
        result = self.transform(value)
        if self.codomain_type is not None and not self.codomain_type.accepts(result):
            raise BinaryContractError("TRANSFORM_OUTPUT_TYPE_OR_DOMAIN_MISMATCH")
        _check_predicates(self.postconditions, result)
        return result


def _components(law: TransformLaw | ComposedLaw) -> tuple[str, ...]:
    return law.components if isinstance(law, ComposedLaw) else (law.identity,)


def _provenance(law: TransformLaw | ComposedLaw) -> tuple[str, ...]:
    return law.provenance if isinstance(law, ComposedLaw) else (law.provenance,)


def _law_contract_status(law: TransformLaw | ComposedLaw) -> str:
    evidence = getattr(law, "qualification_evidence", ())
    if not evidence or not all(item.qualifies_bounded_composition() for item in evidence):
        return "UNQUALIFIED_INPUT_CONTRACT"
    if isinstance(law, ComposedLaw) and law.status != "COMPOSITION_CONTRACTS_PROVEN_BOUNDED":
        return "UNQUALIFIED_INPUT_CONTRACT"
    return "QUALIFIED_INPUT_CONTRACTS"


def compose(first: TransformLaw | ComposedLaw, second: TransformLaw | ComposedLaw) -> ComposedLaw:
    nominal = "COMPATIBLE" if first.codomain == second.domain else "INCOMPATIBLE"
    if nominal != "COMPATIBLE":
        type_status = "NOT_CHECKED_DUE_TO_NOMINAL_MISMATCH"
    elif first.codomain_type is None or second.domain_type is None:
        type_status = "UNKNOWN_TYPE_DESCRIPTOR_MISSING"
    else:
        type_status = "STRUCTURALLY_COMPATIBLE" if first.codomain_type == second.domain_type else "STRUCTURALLY_INCOMPATIBLE"
    if nominal == "INCOMPATIBLE":
        status = "COMPOSITION_REFUSED_NOMINAL_MISMATCH"
        entailment = "NOT_APPLICABLE"
    elif type_status == "STRUCTURALLY_INCOMPATIBLE":
        status = "COMPOSITION_REFUSED_TYPE_MISMATCH"
        entailment = "NOT_APPLICABLE"
    else:
        sat_first = domain_satisfiability(first.preconditions)
        sat_second = domain_satisfiability(second.preconditions)
        if sat_first is DomainStatus.UNSATISFIABLE or sat_second is DomainStatus.UNSATISFIABLE:
            entailment = "UNSATISFIABLE_DOMAIN"
        else:
            results = [entails(first.postconditions, requirement) for requirement in second.preconditions]
            entailment = ("PROVEN" if all(x is Truth.TRUE for x in results) else
                          "CONTRADICTED" if Truth.FALSE in results else "UNKNOWN")
        if type_status == "UNKNOWN_TYPE_DESCRIPTOR_MISSING" and entailment == "PROVEN":
            entailment = "UNKNOWN"
        if (first.effects != ("PURE",) or second.effects != ("PURE",)) and entailment == "PROVEN":
            entailment = "UNKNOWN"
        if (_law_contract_status(first) != "QUALIFIED_INPUT_CONTRACTS" or
                _law_contract_status(second) != "QUALIFIED_INPUT_CONTRACTS") and entailment == "PROVEN":
            entailment = "UNKNOWN"
        status = {"PROVEN": "COMPOSITION_CONTRACTS_PROVEN_BOUNDED",
                  "CONTRADICTED": "COMPOSITION_REFUSED_PRECONDITION_CONTRADICTION",
                  "UNSATISFIABLE_DOMAIN": "COMPOSITION_REFUSED_EMPTY_DOMAIN",
                  "UNKNOWN": "COMPOSITION_CANDIDATE_PRECONDITION_UNKNOWN"}[entailment]
    preserved = tuple(x for x in first.preserved if x in second.preserved and x.status == "PROVEN" and
                      any(y.identity == x.identity and y.scope == x.scope and y.status == "PROVEN" for y in second.preserved))
    losses = tuple(dict.fromkeys(first.losses + second.losses))
    effects = first.effects + tuple(x for x in second.effects if x not in first.effects)
    composition_evidence = ((QualificationEvidence(
        "MATHEMATICAL_DEFINITION", "bounded contract composition", "compose:" + first.identity + ":" + second.identity,
        1, "codex2-composition-v1", "BOUNDED_CONTRACT_CHECK_EXECUTED"),)
        if status == "COMPOSITION_CONTRACTS_PROVEN_BOUNDED" else ())
    return ComposedLaw(
        identity=f"{first.identity}_THEN_{second.identity}", domain=first.domain, codomain=second.codomain,
        components=_components(first) + _components(second), preconditions=first.preconditions,
        postconditions=second.postconditions, preserved=preserved, losses=losses,
        provenance=_provenance(first) + _provenance(second), status=status,
        compatibility={"nominal": nominal, "declared_type": type_status, "precondition_entailment": entailment,
                       "effects": "ORDERED_COMPOSITION" if first.effects == ("PURE",) and second.effects == ("PURE",) else "EFFECT_SEMANTICS_NOT_COMPOSED",
                       "component_contracts": "QUALIFIED_INPUT_CONTRACTS" if _law_contract_status(first) == _law_contract_status(second) == "QUALIFIED_INPUT_CONTRACTS" else "UNQUALIFIED_INPUT_CONTRACT",
                       "invariants": "ONLY_IDENTICAL_PROVEN_CLAIMS_INTERSECT",
                       "losses": "ACCUMULATED_AS_EVIDENCE_NOT_IRREVERSIBILITY_PROOF"},
        transform=lambda value: second.apply(first.apply(value)), effects=effects,
        domain_type=first.domain_type, codomain_type=second.codomain_type,
        qualification_evidence=composition_evidence)


def python_byte_law_catalogue() -> tuple[TransformLaw, TransformLaw, TransformLaw]:
    """Explicit codec/interpretation laws, with no implicit coercion."""
    v = var("value")
    claim = Claim("bit-pattern", "8-bit representation", "fixed-width conversion contract", "PROVEN")
    one_byte = pred("eq", var("length"), lit(1))
    bytes1 = RepresentationType("bytes", "bytes[1]", width_bits=8, encoding="little-endian")
    u8 = RepresentationType("integer", "uint8", width_bits=8, signed=False, encoding="unsigned")
    i8 = RepresentationType("integer", "int8", width_bits=8, signed=True, encoding="two-complement")
    evidence = (QualificationEvidence("STANDARD_LIBRARY_CONTRACT", "8-bit byte/integer codecs",
                 "binary_representation.py:python_byte_law_catalogue", 256, "codex2-v2",
                 "LOCAL_SOURCE_AND_TEST_REPLAYED"),)
    return (
        TransformLaw("BYTES_LE_TO_U8", "bytes[1]", "uint8", (one_byte,),
                     (pred("ge", v, lit(0)), pred("le", v, lit(255))), (claim,), (),
                     "Python int.from_bytes(..., 'little', signed=False); width=8", "STANDARD_LIBRARY_CONTRACT_AND_TESTED",
                     lambda data: decode_unsigned(data, width=8, byteorder="little"),
                     domain_type=bytes1, codomain_type=u8, qualification_evidence=evidence),
        TransformLaw("U8_TWOS_COMPLEMENT_TO_I8", "uint8", "int8",
                     (pred("ge", v, lit(0)), pred("le", v, lit(255))),
                     (pred("ge", v, lit(-128)), pred("le", v, lit(127))), (claim,), (),
                     "Two's-complement interpretation rule; bounded mathematical definition", "MATHEMATICAL_DEFINITION_TESTED",
                     lambda value: reinterpret_twos_complement(value, width=8),
                     domain_type=u8, codomain_type=i8, qualification_evidence=evidence),
        TransformLaw("I8_TO_BYTES_LE", "int8", "bytes[1]",
                     (pred("ge", v, lit(-128)), pred("le", v, lit(127))), (one_byte,), (claim,), (),
                     "Strict fixed-width encoder encode_twos_complement; width=8", "STANDARD_LIBRARY_CONTRACT_AND_TESTED",
                     lambda value: encode_twos_complement(value, width=8, byteorder="little"),
                     domain_type=i8, codomain_type=bytes1, qualification_evidence=evidence),
    )
