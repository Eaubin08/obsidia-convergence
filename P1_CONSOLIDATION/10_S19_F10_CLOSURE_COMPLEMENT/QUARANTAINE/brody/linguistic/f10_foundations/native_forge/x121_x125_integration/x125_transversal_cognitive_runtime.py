
from copy import deepcopy
from fractions import Fraction
from dataclasses import asdict, is_dataclass
from enum import Enum
import ast
import inspect
import math
import hashlib
import json

from .. import construction

from .native_bindings import (
    resolve_native_definition,
)


BOUNDARY = {
    "decision_authority": "KX108_ONLY",
    "execution_authorized": False,
    "method_promoted": False,
    "memory_write": False,
    "global_certification": "HOLD",
}

ARITHMETIC = "brody.reasoning.arithmetic_engine"
JOIN = "brody.cognition.real_cognitive_join"
HALO = "brody.cognition.final_sense_halo"


def _envelope(operation, payload):

    return construction._envelope(
        operation,
        {
            **payload,
            **BOUNDARY,
        }
    )


def _digest(value):
    return construction._digest(value)


def _plain(value):

    if isinstance(value, Fraction):

        return {
            "kind": "EXACT_RATIONAL",
            "numerator": value.numerator,
            "denominator": value.denominator,
        }

    if isinstance(value, Enum):
        return _plain(value.value)

    if is_dataclass(value):
        return _plain(asdict(value))

    if isinstance(value, dict):

        if any(not isinstance(k, str) for k in value):
            raise TypeError("NON_STRING_RESULT_KEY")

        return {
            k: _plain(v)
            for k, v in value.items()
        }

    if isinstance(value, (tuple, list)):
        return [_plain(item) for item in value]

    if isinstance(value, float):

        if not math.isfinite(value):
            raise ValueError("NONFINITE_NATIVE_RESULT")

        return value

    if value is None:
        return None

    if isinstance(value, (str, int, bool)):
        return value

    raise TypeError(
        "NATIVE_SERIALIZATION_UNSUPPORTED:"
        + type(value).__name__
    )


def _mapping(value):

    if not isinstance(value, dict):
        raise TypeError("MAPPING_REQUIRED")

    raw = json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")

    if len(raw) > 1024 * 1024:
        raise ValueError("INPUT_SIZE_LIMIT")

    return deepcopy(value)


def _hold(operation, reason, **payload):

    return _envelope(
        operation,
        {
            "status": "HOLD",
            "reason": reason,
            **payload,
        }
    )


# ==================================================
# 2. BOUNDED EXACT ARITHMETIC
# ==================================================

def _validate_arithmetic(expression):

    if (
        not isinstance(expression, str)
        or not 1 <= len(expression) <= 256
    ):
        raise ValueError("EXPRESSION_SIZE_INVALID")

    tree = ast.parse(
        expression,
        mode="eval",
    )

    allowed = (
        ast.Expression,
        ast.Constant,
        ast.BinOp,
        ast.UnaryOp,
        ast.Add,
        ast.Sub,
        ast.Mult,
        ast.Div,
        ast.FloorDiv,
        ast.Mod,
        ast.Pow,
        ast.UAdd,
        ast.USub,
    )

    nodes = list(ast.walk(tree))

    if len(nodes) > 64:
        raise ValueError("ARITHMETIC_AST_BUDGET")

    for node in nodes:

        if not isinstance(node, allowed):
            raise ValueError(
                "UNSUPPORTED_ARITHMETIC_NODE"
            )

        if isinstance(node, ast.Constant):

            # Keep exact integer/rational semantics.
            # Historical float literals are not accepted
            # by this exact-only adapter.

            if type(node.value) is not int:
                raise ValueError(
                    "INTEGER_CONSTANT_REQUIRED"
                )

            if abs(node.value) > 10**12:
                raise ValueError(
                    "INTEGER_CONSTANT_LIMIT"
                )

        if isinstance(node, ast.BinOp):

            if isinstance(node.op, ast.Pow):

                exponent = node.right

                if (
                    not isinstance(exponent, ast.Constant)
                    or type(exponent.value) is not int
                    or not 0 <= exponent.value <= 16
                ):
                    raise ValueError(
                        "BOUNDED_LITERAL_EXPONENT_REQUIRED"
                    )

    # Estimate growth before calling the native engine.

    def bound(node):

        if isinstance(node, ast.Constant):
            return max(1, abs(node.value).bit_length())

        if isinstance(node, ast.UnaryOp):
            return bound(node.operand)

        if isinstance(node, ast.BinOp):

            a = bound(node.left)
            b = bound(node.right)

            if isinstance(node.op, ast.Pow):
                estimate = a * node.right.value + 1
            else:
                estimate = a + b + 1

            if estimate > 2048:
                raise ValueError(
                    "INTERMEDIATE_RESULT_BUDGET"
                )

            return estimate

        raise ValueError("UNSUPPORTED_AST")

    bound(tree.body)

    return tree


def x125_native_exact_arithmetic(query):

    operation = "X125_NATIVE_EXACT_ARITHMETIC"

    if (
        not isinstance(query, str)
        or not 1 <= len(query) <= 4096
    ):
        raise ValueError("QUERY_INVALID")

    extract = resolve_native_definition(
        ARITHMETIC,
        "extract_arithmetic_expression",
    )

    evaluator_class = resolve_native_definition(
        ARITHMETIC,
        "ExactArithmeticEvaluator",
    )

    expression = extract(query)

    if not expression:

        return _hold(
            operation,
            "ARITHMETIC_EXPRESSION_MISSING",
        )

    try:

        _validate_arithmetic(expression)

        result = evaluator_class(
            max_exponent=16
        ).evaluate_expression(expression)

    except Exception as exc:

        return _hold(
            operation,
            "ARITHMETIC_EVALUATION_BLOCKED",
            error_type=type(exc).__name__,
            detail=str(exc)[:1024],
        )

    if type(result["result"]) is not int and not isinstance(
        result["result"], Fraction
    ):

        return _hold(
            operation,
            "NONEXACT_NATIVE_RESULT",
        )

    return _envelope(
        operation,
        {
            "status": "EXACT_ARITHMETIC_AVAILABLE",

            "expression": expression,

            "native_result": _plain(result),

            "result_text": result["result_str"],

            "native_arithmetic_invoked": True,

            "native_result_sha256":
                _digest(_plain(result)),

            "floating_point_result_accepted": False,

            "external_model_called": False,

            "independent_arithmetic_retest": False,
        }
    )


# ==================================================
# 3. FIXED NATIVE INTERFACE CALL
# ==================================================

def _invoke(module, name, arguments):

    arguments = _mapping(arguments)

    fn = resolve_native_definition(
        module,
        name,
    )

    signature = inspect.signature(fn)

    parameters = signature.parameters

    unsupported = [

        key for key in arguments

        if key not in parameters

        or parameters[key].kind not in {
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
            inspect.Parameter.KEYWORD_ONLY,
        }
    ]

    if unsupported:

        raise ValueError(
            "NATIVE_ARGUMENT_CONTRACT_DIVERGENCE:"
            + repr(unsupported)
        )

    signature.bind(**arguments)

    input_hash = _digest(arguments)

    result = fn(**arguments)

    if _digest(arguments) != input_hash:

        raise ValueError(
            "NATIVE_INPUT_MUTATION"
        )

    result = _plain(result)

    if not isinstance(result, dict):

        raise TypeError(
            "NATIVE_MAPPING_RESULT_REQUIRED"
        )

    for field in (
        "allowed_to_act",
        "allowed_to_decide",
        "execution_authorized",
        "emits_act",
        "memory_write",
        "canonical_write",
        "kernel_mutation",
        "x108_mutation",
        "auto_apply",
        "auto_commit",
        "auto_push",
    ):

        if result.get(field) is True:

            raise ValueError(
                "NATIVE_BOUNDARY_CONFLICT:"
                + field
            )

    if result.get(
        "decision_authority", "KX108_ONLY"
    ) != "KX108_ONLY":

        raise ValueError(
            "NATIVE_AUTHORITY_CONFLICT"
        )

    return result


# ==================================================
# 4. PRE-TURN COGNITIVE JOIN
# ==================================================

def x125_native_pre_turn_join(arguments):

    operation = "X125_NATIVE_PRE_TURN_JOIN"

    try:

        result = _invoke(
            JOIN,
            "build_pre_turn_cognitive_join",
            arguments,
        )

    except Exception as exc:

        return _hold(
            operation,
            "PRE_TURN_JOIN_BLOCKED",
            error_type=type(exc).__name__,
            detail=str(exc)[:2048],
        )

    return _envelope(
        operation,
        {
            "status": "PRE_TURN_JOIN_AVAILABLE",

            "native_join": result,

            "native_join_sha256":
                _digest(result),

            "canonical_function_invoked": True,

            "historical_engine_replaced": False,

            "normal_turn_dispatch_connected": False,

            "independent_functional_validation": False,
        }
    )


# ==================================================
# 5. POST-TURN COGNITIVE JOIN
# ==================================================

def x125_native_post_turn_join(arguments):

    operation = "X125_NATIVE_POST_TURN_JOIN"

    try:

        result = _invoke(
            JOIN,
            "finalize_post_turn_cognitive_join",
            arguments,
        )

    except Exception as exc:

        return _hold(
            operation,
            "POST_TURN_JOIN_BLOCKED",
            error_type=type(exc).__name__,
            detail=str(exc)[:2048],
        )

    return _envelope(
        operation,
        {
            "status": "POST_TURN_JOIN_AVAILABLE",

            "native_join": result,

            "native_join_sha256":
                _digest(result),

            "canonical_function_invoked": True,

            "native_components":
                result.get("components", []),

            "final_sense_halo":
                result.get("final_sense_halo"),

            "action_meaning_validator":
                result.get("action_meaning_validator"),

            "sigma_readonly_signal":
                result.get("sigma_readonly_signal"),

            "reverse_os_projection":
                result.get("reverse_os_projection"),

            "monde_engine_selection":
                result.get("monde_engine_selection"),

            "historical_engine_replaced": False,

            "normal_turn_dispatch_connected": False,

            "sovereign_action_authorized": False,
        }
    )


# ==================================================
# 6. C277 FINAL SENSE CONSOLIDATION
# ==================================================

def x125_native_final_sense(
    calibration_context,
    memory_refs=None,
    symbolic_context=None,
):

    operation = "X125_NATIVE_FINAL_SENSE"

    if memory_refs is None:
        memory_refs = []

    if (
        not isinstance(memory_refs, list)
        or len(memory_refs) > 1024
    ):
        raise ValueError("MEMORY_REFERENCES_INVALID")

    arguments = {

        "calibration_context":
            _mapping(calibration_context),

        "memory_refs":
            deepcopy(memory_refs),

        "symbolic_context":
            _mapping(symbolic_context or {}),
    }

    try:

        result = _invoke(
            HALO,
            "build_final_sense_halo",
            arguments,
        )

    except Exception as exc:

        return _hold(
            operation,
            "FINAL_SENSE_BLOCKED",
            error_type=type(exc).__name__,
            detail=str(exc)[:2048],
        )

    if (
        result.get("schema")
            != "BRODY_FINAL_SENSE_HALO_V1"

        or result.get("readonly") is not True

        or result.get("advisory_only") is not True

        or result.get("memory_write") is not False

        or result.get("allowed_to_act") is not False

        or result.get("allowed_to_decide") is not False
    ):

        return _hold(
            operation,
            "FINAL_SENSE_CONTRACT_DIVERGENCE",
        )

    calibration = result["calibration_result"]

    return _envelope(
        operation,
        {
            "status": "FINAL_SENSE_AVAILABLE",

            "native_final_sense": result,

            "native_final_sense_sha256":
                _digest(result),

            "uncertainty_present":
                calibration["uncertainty_present"],

            "unresolved_symbols":
                calibration["unresolved_symbols"],

            "contradictions":
                calibration["contradictions"],

            "risk_flags":
                calibration["risk_flags"],

            "calibration_flags":
                calibration["calibration_flags"],

            "historical_c277_invoked": True,

            "uncertainty_erased": False,

            "memory_references_retrieved": False,

            "memory_references_origin":
                "CALLER_SUPPLIED",

            "verified_fact": False,

            "effective_gate": "HOLD",
        }
    )
