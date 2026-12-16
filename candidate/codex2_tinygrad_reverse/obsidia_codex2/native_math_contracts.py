"""Executable, bounded interpretation contracts for native integer operations.

These helpers define mathematical BitVec interpretations; source/runtime
conformance is reported separately from the model operations themselves.
"""
from __future__ import annotations

import hashlib
import importlib.metadata
import inspect
import operator
import itertools
from typing import Any, Iterable


def unsigned_bits(value: int, width: int) -> int:
    if type(value) is not int or type(width) is not int or width < 1:
        raise ValueError("BITVECTOR_VALUE_OR_WIDTH_INVALID")
    return value & ((1 << width) - 1)


def signed_value(bits: int, width: int) -> int:
    normalized = unsigned_bits(bits, width)
    sign = 1 << (width - 1)
    return normalized - (1 << width) if normalized & sign else normalized


def eval_bitvec(op: str, width: int, *values: int) -> int:
    if len(values) != 2:
        raise ValueError("BITVECTOR_BINARY_OPERATION_REQUIRES_TWO_OPERANDS")
    a, b = (unsigned_bits(value, width) for value in values)
    operations = {"ADD": lambda: a + b, "SUB": lambda: a - b,
                  "MUL": lambda: a * b, "AND": lambda: a & b,
                  "OR": lambda: a | b, "XOR": lambda: a ^ b}
    if op not in operations:
        raise ValueError("BITVECTOR_OPERATION_UNSUPPORTED:" + str(op))
    return unsigned_bits(operations[op](), width)


def convert_bitvec(value: int, source_width: int, target_width: int, kind: str) -> int:
    source_bits = unsigned_bits(value, source_width)
    if kind == "BITCAST":
        if source_width != target_width:
            raise ValueError("BITCAST_REQUIRES_EQUAL_WIDTHS")
        return source_bits
    if kind == "ZERO_EXTEND":
        if target_width <= source_width:
            raise ValueError("ZERO_EXTEND_REQUIRES_WIDER_TARGET")
        return unsigned_bits(source_bits, target_width)
    if kind == "SIGN_EXTEND":
        if target_width <= source_width:
            raise ValueError("SIGN_EXTEND_REQUIRES_WIDER_TARGET")
        return unsigned_bits(signed_value(source_bits, source_width), target_width)
    if kind == "TRUNCATE":
        if target_width >= source_width:
            raise ValueError("TRUNCATE_REQUIRES_NARROWER_TARGET")
        return unsigned_bits(source_bits, target_width)
    raise ValueError("BITVECTOR_CONVERSION_UNSUPPORTED:" + str(kind))


def qualify_tinygrad_or_bitvec_contract(width: int = 32) -> dict:
    from tinygrad.uop.ops import Ops, exec_alu, python_alu
    from tinygrad.dtype import dtypes

    source = inspect.getsource(exec_alu)
    mapping = python_alu.get(Ops.OR)
    structural_match = mapping is operator.or_
    widths = list(range(1, 9))
    exhaustive_cases = 0
    exhaustive_failures = []
    for current_width in widths:
        limit = 1 << current_width
        for value in range(limit):
            expected = eval_bitvec("OR", current_width, value, value)
            observed = unsigned_bits(value | value, current_width)
            exhaustive_cases += 1
            if expected != observed or observed != value:
                exhaustive_failures.append({"width": current_width, "bits": value,
                                            "expected": expected, "observed": observed})
    boundary_values = sorted({0, 1, (1 << (width - 1)) - 1, 1 << (width - 1),
                              (1 << width) - 2, (1 << width) - 1})
    boundary_cases = [{"bits": value, "signed_interpretation": signed_value(value, width),
                       "or_self_bits": eval_bitvec("OR", width, value, value),
                       "law_holds": eval_bitvec("OR", width, value, value) == value}
                      for value in boundary_values]
    return {
        "schema": "IR_TINYGRAD_OR_BITVEC_INTERPRETATION_CONTRACT_V1",
        "tinygrad_version": importlib.metadata.version("tinygrad"),
        "native_operation": "Ops.OR",
        "native_dtype": str(dtypes.int32),
        "width_bits": width,
        "python_alu_mapping_is_operator_or": structural_match,
        "exec_alu_source_sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(),
        "mathematical_model": "unsigned bitvector modulo 2^w; signed display uses two's-complement decoding",
        "exhaustive_small_widths": widths,
        "exhaustive_cases": exhaustive_cases,
        "exhaustive_failures": exhaustive_failures,
        "boundary_cases": boundary_cases,
        "model_status": "PASS" if not exhaustive_failures and all(x["law_holds"] for x in boundary_cases) else "FAIL",
        "native_binding_status": "SOURCE_OPERATION_MAPPING_ESTABLISHED" if structural_match else "NATIVE_MAPPING_UNRESOLVED",
        "runtime_conformance": "NOT_PROVEN_BY_PYTHON_ALU_MAPPING",
        "claim_boundary": "The executable evaluator qualifies the BitVec model and checks Tinygrad's published Ops.OR-to-operator.or_ mapping; it does not establish LLVM/WASM runtime equivalence.",
    }


_GENERIC_BINARY_OPERATIONS = {
    "add": "ADD", "sub": "SUB", "mul": "MUL",
    "bit_and": "AND", "bit_or": "OR", "bit_xor": "XOR",
}


def expression_variable_ids(expression: dict[str, Any]) -> tuple[str, ...]:
    """Return stable variable identities in first occurrence order."""
    names: list[str] = []
    seen: set[str] = set()
    def walk(node: dict[str, Any]) -> None:
        if type(node) is not dict:
            raise ValueError("TYPED_EXPRESSION_NODE_MUST_BE_OBJECT")
        kind = node.get("kind")
        if kind == "variable":
            identity = node.get("variable_id") or node.get("name")
            if not isinstance(identity, str) or not identity:
                raise ValueError("TYPED_EXPRESSION_VARIABLE_IDENTITY_MISSING")
            if identity not in seen:
                seen.add(identity)
                names.append(identity)
        elif kind == "constant":
            if type(node.get("value")) not in (int, bool):
                raise ValueError("TYPED_EXPRESSION_CONSTANT_TYPE_UNSUPPORTED")
        elif kind == "binary":
            if node.get("operator") not in _GENERIC_BINARY_OPERATIONS:
                raise ValueError("TYPED_EXPRESSION_OPERATOR_UNSUPPORTED")
            walk(node.get("left"))
            walk(node.get("right"))
        elif kind == "unary":
            if node.get("operator") not in {"not", "neg"}:
                raise ValueError("TYPED_EXPRESSION_OPERATOR_UNSUPPORTED")
            walk(node.get("value"))
        elif kind == "convert":
            if node.get("conversion") not in {"BITCAST", "ZERO_EXTEND", "SIGN_EXTEND", "TRUNCATE"}:
                raise ValueError("TYPED_EXPRESSION_CONVERSION_UNSUPPORTED")
            walk(node.get("value"))
        else:
            raise ValueError("TYPED_EXPRESSION_KIND_UNSUPPORTED:" + str(kind))
    walk(expression)
    return tuple(names)


def evaluate_typed_expression(expression: dict[str, Any], environment: dict[str, Any],
                              domain: dict[str, Any]) -> Any:
    """Evaluate the closed recursive expression subset under an explicit model."""
    math_domain = domain.get("math")
    width = domain.get("width_bits")
    def go(node: dict[str, Any]) -> Any:
        kind = node.get("kind")
        if kind == "variable":
            identity = node.get("variable_id") or node.get("name")
            if identity not in environment:
                raise ValueError("TYPED_EXPRESSION_VARIABLE_UNBOUND:" + str(identity))
            value = environment[identity]
            if math_domain == "bitvector":
                return unsigned_bits(value, width)
            if math_domain in {"bool", "tinygrad_bool_callback"}:
                if type(value) is not bool:
                    raise ValueError("BOOL_DOMAIN_REQUIRES_BOOL_VARIABLE")
                return value
            if math_domain == "int" and type(value) is not int:
                raise ValueError("INT_DOMAIN_REQUIRES_INT_VARIABLE")
            return value
        if kind == "constant":
            value = node.get("value")
            if math_domain == "bitvector":
                return unsigned_bits(value, width)
            if math_domain in {"bool", "tinygrad_bool_callback"} and type(value) is not bool:
                if type(value) is int and value in (0, 1): return bool(value)
                raise ValueError("BOOL_DOMAIN_CONSTANT_OUT_OF_RANGE")
            if math_domain == "int" and type(value) is not int:
                raise ValueError("INT_DOMAIN_CONSTANT_TYPE_INVALID")
            return value
        if kind == "convert":
            if math_domain != "bitvector":
                raise ValueError("CONVERSION_REQUIRES_EXPLICIT_BITVECTOR_DOMAIN")
            return convert_bitvec(go(node["value"]), node["source_width"],
                                  node["target_width"], node["conversion"])
        if kind == "unary":
            value = go(node["value"])
            op = node["operator"]
            if op == "not":
                if math_domain not in {"bool", "tinygrad_bool_callback"}:
                    raise ValueError("LOGICAL_NOT_REQUIRES_BOOL_DOMAIN")
                return not value
            if op == "neg":
                result = -value
                return unsigned_bits(result, width) if math_domain == "bitvector" else result
        if kind == "binary":
            op = node["operator"]
            left, right = go(node["left"]), go(node["right"])
            if math_domain == "tinygrad_bool_callback":
                table = {"add": lambda a, b: a or b, "mul": lambda a, b: a and b,
                         "bit_and": lambda a, b: a and b, "bit_or": lambda a, b: a or b,
                         "bit_xor": lambda a, b: a != b}
                if op not in table: raise ValueError("BOOL_CALLBACK_OPERATOR_UNQUALIFIED")
                return table[op](left, right)
            if math_domain == "bool":
                table = {"and": lambda a, b: a and b, "or": lambda a, b: a or b,
                         "xor": lambda a, b: a != b}
                if op not in table: raise ValueError("BOOL_OPERATOR_UNQUALIFIED")
                return table[op](left, right)
            native_op = _GENERIC_BINARY_OPERATIONS.get(op)
            if native_op is None: raise ValueError("BINARY_OPERATOR_UNSUPPORTED")
            if math_domain == "bitvector":
                return eval_bitvec(native_op, width, left, right)
            if math_domain == "int":
                return {"ADD": lambda: left + right, "SUB": lambda: left - right,
                        "MUL": lambda: left * right}[native_op]()
        raise ValueError("EXPRESSION_DOMAIN_OR_KIND_UNSUPPORTED")
    return go(expression)


def polynomial_normal_form(expression: dict[str, Any]) -> tuple[tuple[tuple[tuple[str, int], ...], int], ...]:
    """Exact multivariate polynomial form over Z for add/sub/mul ASTs."""
    Polynomial = dict[tuple[tuple[str, int], ...], int]
    def clean(value: Polynomial) -> Polynomial:
        return {key: coefficient for key, coefficient in value.items() if coefficient}
    def go(node: dict[str, Any]) -> Polynomial:
        kind = node.get("kind")
        if kind == "variable":
            identity = str(node.get("variable_id") or node.get("name"))
            return {((identity, 1),): 1}
        if kind == "constant":
            if type(node.get("value")) is not int: raise ValueError("POLYNOMIAL_INTEGER_CONSTANT_REQUIRED")
            return {(): node["value"]} if node["value"] else {}
        if kind != "binary": raise ValueError("POLYNOMIAL_EXPRESSION_KIND_UNSUPPORTED")
        left, right = go(node["left"]), go(node["right"])
        op = node.get("operator")
        if op in {"add", "sub"}:
            output = dict(left)
            sign = 1 if op == "add" else -1
            for monomial, coefficient in right.items():
                output[monomial] = output.get(monomial, 0) + sign * coefficient
            return clean(output)
        if op == "mul":
            output: Polynomial = {}
            for a, ca in left.items():
                for b, cb in right.items():
                    powers: dict[str, int] = {}
                    for var, exponent in a + b: powers[var] = powers.get(var, 0) + exponent
                    monomial = tuple(sorted(powers.items()))
                    output[monomial] = output.get(monomial, 0) + ca * cb
            return clean(output)
        raise ValueError("POLYNOMIAL_OPERATOR_UNSUPPORTED:" + str(op))
    terms = go(expression)
    return tuple(sorted((monomial, coefficient) for monomial, coefficient in terms.items()))


def qualify_expression_pair(source: dict[str, Any], target: dict[str, Any],
                            domain: dict[str, Any], *, max_exhaustive_cases: int = 200_000) -> dict[str, Any]:
    """Choose an exact polynomial, finite exhaustive, or bounded model check."""
    source_vars = expression_variable_ids(source)
    target_vars = expression_variable_ids(target)
    # A simplification may eliminate a source variable (x OR x -> x). Evaluate
    # both terms over the union; a target-only variable is also well-defined.
    all_vars = tuple(dict.fromkeys((*source_vars, *target_vars)))
    model = domain.get("math")
    if model == "int":
        try:
            left, right = polynomial_normal_form(source), polynomial_normal_form(target)
        except ValueError as exc:
            return {"status": "REFUSED_INT_POLYNOMIAL_FRAGMENT", "reason": str(exc)}
        return {"status": "EXACT_INT_POLYNOMIAL_EQUALITY" if left == right else "INT_POLYNOMIAL_COUNTEREXAMPLE",
                "method": "MULTIVARIATE_EXACT_COEFFICIENT_NORMAL_FORM", "variables": list(source_vars),
                "source_normal_form": left, "target_normal_form": right,
                "model_scope": "unbounded mathematical Int expression model; native machine overflow not inferred"}
    if model in {"bitvector", "bool", "tinygrad_bool_callback"}:
        if model == "bitvector":
            width = domain.get("width_bits")
            if type(width) is not int or width < 1:
                return {"status": "REFUSED_BITVECTOR_WIDTH_MISSING"}
            cardinality = (1 << width) ** len(all_vars)
            exhaustive = cardinality <= max_exhaustive_cases
            if exhaustive:
                values = range(1 << width)
                envs = (dict(zip(all_vars, row)) for row in itertools.product(values, repeat=len(all_vars)))
                method = "EXHAUSTIVE_BITVECTOR_MODEL"
            else:
                boundary = sorted({0, 1, (1 << (width - 1)) - 1, 1 << (width - 1),
                                   (1 << width) - 2, (1 << width) - 1})
                envs = (dict(zip(all_vars, row)) for row in itertools.product(boundary, repeat=len(all_vars)))
                method = "BITVECTOR_BOUNDARY_COVERAGE_NOT_UNIVERSAL"
        else:
            cardinality = 2 ** len(all_vars)
            envs = (dict(zip(all_vars, row)) for row in itertools.product((False, True), repeat=len(all_vars)))
            exhaustive = True
            method = "EXHAUSTIVE_BOOL_CALLBACK_TRUTH_TABLE"
        checked = 0
        for environment in envs:
            left = evaluate_typed_expression(source, environment, domain)
            right = evaluate_typed_expression(target, environment, domain)
            checked += 1
            if left != right:
                return {"status": "MODEL_COUNTEREXAMPLE", "method": method,
                        "checked_cases_before_counterexample": checked, "environment": environment,
                        "source_value": left, "target_value": right, "domain": domain}
        return {"status": "EXHAUSTIVE_MODEL_EQUALITY" if exhaustive else "BOUNDED_MODEL_EQUALITY_ONLY",
                "method": method, "checked_cases": checked, "theoretical_domain_cardinality": cardinality,
                "variables": list(all_vars), "domain": domain,
                "universal_claim": exhaustive,
                "native_runtime_conformance": "NOT_ESTABLISHED_BY_MODEL_EVALUATION"}
    return {"status": "REFUSED_UNINTERPRETED_DOMAIN", "domain": domain,
            "source_variables": list(source_vars)}
