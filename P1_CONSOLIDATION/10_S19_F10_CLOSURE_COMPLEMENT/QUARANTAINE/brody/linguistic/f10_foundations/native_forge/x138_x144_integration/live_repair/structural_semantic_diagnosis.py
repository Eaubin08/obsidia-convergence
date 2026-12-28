
"""Reference-bound structural diagnosis.

Translate representable Python AST structures into
the existing Obsidure semantic IR.

Unsupported constructs remain HOLD.
No free-text synthesis or source execution.
"""

from copy import deepcopy
from pathlib import Path
import ast
import hashlib
import json
import math

from .generic_native_obsidure import (
    resolve_obsidure_organ,
    snapshot_target,
    build_native_semantic_request,
    construct_native_repair_candidate,
)


COMPILER_SHA256 = "88fe2092161ecacd7386758f070e00da4755b93074a8102c92b7add522237325"

MAX_AST_NODES = 20000
MAX_SOURCE_BYTES = 2 * 1024 * 1024
MAX_SYMBOLS = 64


class UnsupportedStructure(ValueError):
    pass


def _digest(value):

    return hashlib.sha256(
        json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()


def _sha(source):

    return hashlib.sha256(
        source.encode("utf-8")
    ).hexdigest()


def _hold(reason, **details):

    return {
        "status": "HOLD",
        "reason": reason,
        **details,
        "decision_authority": "KX108_ONLY",
        "execution_authorized": False,
        "canonical_write": False,
        "candidate_source_applied": False,
        "memory_write": False,
        "method_promotion": False,
    }


def _fingerprint(node):

    return ast.dump(
        node,
        annotate_fields=True,
        include_attributes=False,
    )


def _parse(source):

    if not isinstance(source, str):
        raise TypeError("SOURCE_TEXT_REQUIRED")

    if len(source.encode("utf-8")) > MAX_SOURCE_BYTES:
        raise ValueError("SOURCE_BUDGET_EXCEEDED")

    tree = ast.parse(
        source,
        type_comments=True,
    )

    if sum(1 for _ in ast.walk(tree)) > MAX_AST_NODES:
        raise ValueError("AST_NODE_BUDGET_EXCEEDED")

    return tree


def _compiler():

    module = resolve_obsidure_organ(
        "obsidure_native_semantic_compiler"
    )

    actual = hashlib.sha256(
        Path(module.__file__).read_bytes()
    ).hexdigest()

    if actual != COMPILER_SHA256:
        raise ValueError("NATIVE_COMPILER_SOURCE_CHANGED")

    return module


def _annotation(node):

    return ast.unparse(node) if node is not None else None


# ==================================================
# 3. EXPRESSION DECOMPOSITION
# ==================================================

COMPARE_OPERATORS = {
    ast.Eq: "EQ",
    ast.NotEq: "NE",
    ast.Lt: "LT",
    ast.LtE: "LTE",
    ast.Gt: "GT",
    ast.GtE: "GTE",
    ast.In: "IN",
    ast.NotIn: "NOT_IN",
    ast.Is: "IS",
    ast.IsNot: "IS_NOT",
}


BINARY_OPERATORS = {
    ast.Add: "ADD",
    ast.Sub: "SUB",
    ast.Mult: "MULT",
    ast.Div: "DIV",
    ast.FloorDiv: "FLOOR_DIV",
    ast.Mod: "MOD",
    ast.Pow: "POW",
}


def expression_to_semantic_ir(node):

    if isinstance(node, ast.Name):

        return {
            "kind": "NAME",
            "id": node.id,
        }

    if isinstance(node, ast.Constant):

        value = node.value

        if type(value) not in {
            str, int, float, bool, type(None),
        }:

            raise UnsupportedStructure(
                "CONSTANT_TYPE_UNSUPPORTED"
            )

        if type(value) is float and not math.isfinite(value):

            raise UnsupportedStructure(
                "NONFINITE_CONSTANT_UNSUPPORTED"
            )

        return {
            "kind": "CONSTANT",
            "value": value,
        }

    if isinstance(node, ast.Attribute):

        return {
            "kind": "ATTRIBUTE",
            "value": expression_to_semantic_ir(node.value),
            "attr": node.attr,
        }

    if isinstance(node, ast.Call):

        if any(
            isinstance(arg, ast.Starred)
            for arg in node.args
        ):

            raise UnsupportedStructure(
                "STARRED_ARGUMENT_UNSUPPORTED"
            )

        if any(
            keyword.arg is None
            for keyword in node.keywords
        ):

            raise UnsupportedStructure(
                "KEYWORD_EXPANSION_UNSUPPORTED"
            )

        return {

            "kind": "CALL",

            "func_expr":
                expression_to_semantic_ir(node.func),

            "args": [
                expression_to_semantic_ir(arg)
                for arg in node.args
            ],

            "keywords": {
                keyword.arg:
                    expression_to_semantic_ir(keyword.value)
                for keyword in node.keywords
            },
        }

    if isinstance(node, (ast.List, ast.Tuple)):

        return {

            "kind":
                "LIST" if isinstance(node, ast.List)
                else "TUPLE",

            "items": [
                expression_to_semantic_ir(item)
                for item in node.elts
            ],
        }

    if isinstance(node, ast.Dict):

        if any(key is None for key in node.keys):

            raise UnsupportedStructure(
                "DICT_EXPANSION_UNSUPPORTED"
            )

        return {

            "kind": "DICT",

            "items": [

                {
                    "key": expression_to_semantic_ir(key),
                    "value": expression_to_semantic_ir(value),
                }

                for key, value in zip(
                    node.keys,
                    node.values,
                )
            ],
        }

    if isinstance(node, ast.Compare):

        if len(node.ops) != 1:

            raise UnsupportedStructure(
                "CHAINED_COMPARISON_UNSUPPORTED"
            )

        operator = COMPARE_OPERATORS.get(
            type(node.ops[0])
        )

        if operator is None:

            raise UnsupportedStructure(
                "COMPARISON_OPERATOR_UNSUPPORTED"
            )

        return {

            "kind": "COMPARE",

            "left":
                expression_to_semantic_ir(node.left),

            "op": operator,

            "right":
                expression_to_semantic_ir(
                    node.comparators[0]
                ),
        }

    if isinstance(node, ast.BoolOp):

        if isinstance(node.op, ast.And):
            operator = "AND"

        elif isinstance(node.op, ast.Or):
            operator = "OR"

        else:
            raise UnsupportedStructure(
                "BOOLEAN_OPERATOR_UNSUPPORTED"
            )

        return {

            "kind": "BOOL_OP",

            "op": operator,

            "values": [

                expression_to_semantic_ir(value)

                for value in node.values
            ],
        }

    if (
        isinstance(node, ast.UnaryOp)
        and isinstance(node.op, ast.Not)
    ):

        return {

            "kind": "NOT",

            "operand":
                expression_to_semantic_ir(node.operand),
        }

    if isinstance(node, ast.BinOp):

        operator = BINARY_OPERATORS.get(
            type(node.op)
        )

        if operator is None:

            raise UnsupportedStructure(
                "BINARY_OPERATOR_UNSUPPORTED"
            )

        return {

            "kind": "BIN_OP",

            "op": operator,

            "left":
                expression_to_semantic_ir(node.left),

            "right":
                expression_to_semantic_ir(node.right),
        }

    raise UnsupportedStructure(
        "EXPRESSION_UNSUPPORTED:"
        + type(node).__name__
    )


# ==================================================
# 4. STATEMENT DECOMPOSITION
# ==================================================

def statement_to_semantic_ir(node):

    if isinstance(node, ast.Return):

        return {

            "kind": "RETURN",

            "expr": (

                expression_to_semantic_ir(node.value)

                if node.value is not None

                else None
            ),
        }

    if isinstance(node, ast.Assign):

        if (
            len(node.targets) != 1
            or not isinstance(node.targets[0], ast.Name)
            or node.type_comment is not None
        ):

            raise UnsupportedStructure(
                "ASSIGNMENT_TARGET_UNSUPPORTED"
            )

        return {

            "kind": "ASSIGN",

            "target": node.targets[0].id,

            "value":
                expression_to_semantic_ir(node.value),
        }

    if isinstance(node, ast.Expr):

        return {

            "kind": "EXPR",

            "expr":
                expression_to_semantic_ir(node.value),
        }

    if isinstance(node, ast.If):

        return {

            "kind": "IF",

            "test":
                expression_to_semantic_ir(node.test),

            "body": [

                statement_to_semantic_ir(statement)

                for statement in node.body
            ],

            "else": [

                statement_to_semantic_ir(statement)

                for statement in node.orelse
            ],
        }

    if isinstance(node, ast.Raise):

        if node.exc is None or node.cause is not None:

            raise UnsupportedStructure(
                "RAISE_VARIANT_UNSUPPORTED"
            )

        return {

            "kind": "RAISE",

            "expr":
                expression_to_semantic_ir(node.exc),
        }

    if isinstance(node, ast.Pass):

        return {"kind": "PASS"}

    raise UnsupportedStructure(

        "STATEMENT_UNSUPPORTED:"
        + type(node).__name__
    )


# ==================================================
# 5. FUNCTION AND METHOD DECOMPOSITION
# ==================================================

def function_to_semantic_payload(node):

    if not isinstance(node, ast.FunctionDef):

        raise UnsupportedStructure(
            "SYNCHRONOUS_FUNCTION_REQUIRED"
        )

    args = node.args

    if (

        args.posonlyargs

        or args.kwonlyargs

        or args.defaults

        or args.kw_defaults

        or args.vararg is not None

        or args.kwarg is not None

        or node.decorator_list

        or node.type_comment is not None

        or getattr(node, "type_params", [])
    ):

        raise UnsupportedStructure(
            "FUNCTION_SIGNATURE_NOT_REPRESENTABLE"
        )

    payload = {

        "name": node.name,

        "args": [

            {

                "name": arg.arg,

                "annotation":
                    _annotation(arg.annotation),
            }

            for arg in args.args
        ],

        "returns":
            _annotation(node.returns),

        "body": [

            statement_to_semantic_ir(statement)

            for statement in node.body
        ],
    }

    compiler = _compiler()

    reconstructed = ast.parse(
        compiler._render_function(payload)
    )

    if (
        len(reconstructed.body) != 1
        or _fingerprint(reconstructed.body[0])
        != _fingerprint(node)
    ):

        raise UnsupportedStructure(
            "FUNCTION_SEMANTIC_ROUNDTRIP_DIVERGENCE"
        )

    return payload


# ==================================================
# 6. FIELD AND CLASS DECOMPOSITION
# ==================================================

def field_to_semantic_payload(node):

    if (
        not isinstance(node, ast.AnnAssign)
        or not isinstance(node.target, ast.Name)
        or node.simple != 1
    ):

        raise UnsupportedStructure(
            "ANNOTATED_FIELD_REQUIRED"
        )

    payload = {

        "name": node.target.id,

        "annotation":
            _annotation(node.annotation),
    }

    if node.value is not None:

        payload["default_expr"] = (
            expression_to_semantic_ir(node.value)
        )

    compiler = _compiler()

    reconstructed = ast.parse(
        compiler._render_field(payload)
    )

    if (
        len(reconstructed.body) != 1
        or _fingerprint(reconstructed.body[0])
        != _fingerprint(node)
    ):

        raise UnsupportedStructure(
            "FIELD_SEMANTIC_ROUNDTRIP_DIVERGENCE"
        )

    return payload


def class_to_semantic_payload(node):

    if not isinstance(node, ast.ClassDef):

        raise UnsupportedStructure(
            "CLASS_DEFINITION_REQUIRED"
        )

    if (
        node.decorator_list
        or node.keywords
        or getattr(node, "type_params", [])
    ):

        raise UnsupportedStructure(
            "CLASS_DECLARATION_NOT_REPRESENTABLE"
        )

    if any(

        not isinstance(base, (ast.Name, ast.Attribute))

        for base in node.bases
    ):

        raise UnsupportedStructure(
            "CLASS_BASE_NOT_REPRESENTABLE"
        )

    payload = {

        "name": node.name,

        "bases": [
            ast.unparse(base)
            for base in node.bases
        ],
    }

    compiler = _compiler()

    reconstructed = ast.parse(
        compiler._render_class(payload)
    ).body[0]

    for field in (
        "name",
        "bases",
        "keywords",
        "decorator_list",
    ):

        left = getattr(node, field)
        right = getattr(reconstructed, field)

        if isinstance(left, list):

            left = [
                _fingerprint(item)
                for item in left
            ]

            right = [
                _fingerprint(item)
                for item in right
            ]

        if left != right:

            raise UnsupportedStructure(
                "CLASS_HEADER_ROUNDTRIP_DIVERGENCE"
            )

    return payload


# ==================================================
# 7. EXACT SYMBOL RESOLUTION
# ==================================================

def _named_symbol(node):

    if isinstance(
        node,
        (
            ast.FunctionDef,
            ast.AsyncFunctionDef,
            ast.ClassDef,
        ),
    ):

        return node.name

    if (
        isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
    ):

        return node.target.id

    return None


def resolve_structural_symbol(tree, qualified_name):

    if not isinstance(qualified_name, str):

        raise TypeError("QUALIFIED_SYMBOL_REQUIRED")

    parts = qualified_name.split(".")

    if (
        not 1 <= len(parts) <= 2
        or not all(part.isidentifier() for part in parts)
    ):

        raise UnsupportedStructure(
            "SYMBOL_SCOPE_NOT_REPRESENTABLE"
        )

    container = tree

    for index, name in enumerate(parts):

        matches = [

            node

            for node in container.body

            if _named_symbol(node) == name
        ]

        if len(matches) > 1:

            raise UnsupportedStructure(
                "AMBIGUOUS_SYMBOL_DEFINITION:"
                + qualified_name
            )

        if not matches:
            return None

        container = matches[0]

        if index < len(parts) - 1:

            if not isinstance(container, ast.ClassDef):

                raise UnsupportedStructure(
                    "PARENT_SYMBOL_IS_NOT_CLASS"
                )

    return container


# ==================================================
# 8. FIRST STRUCTURAL DIVERGENCE
# ==================================================

def first_ast_divergence(left, right, path=()):

    if type(left) is not type(right):

        return {

            "path": list(path),

            "kind": "NODE_TYPE_DIVERGENCE",

            "current_type": type(left).__name__,

            "reference_type": type(right).__name__,
        }

    if isinstance(left, ast.AST):

        for field in left._fields:

            difference = first_ast_divergence(

                getattr(left, field, None),

                getattr(right, field, None),

                path + (field,),
            )

            if difference is not None:
                return difference

        return None

    if isinstance(left, list):

        if len(left) != len(right):

            return {

                "path": list(path),

                "kind": "LIST_LENGTH_DIVERGENCE",

                "current_length": len(left),

                "reference_length": len(right),
            }

        for index, (a, b) in enumerate(zip(left, right)):

            difference = first_ast_divergence(

                a,

                b,

                path + (index,),
            )

            if difference is not None:
                return difference

        return None

    if left != right:

        return {

            "path": list(path),

            "kind": "VALUE_DIVERGENCE",

            "current": repr(left),

            "reference": repr(right),
        }

    return None


# ==================================================
# 9. STRUCTURAL DIFFERENCE -> NATIVE OPERATION
# ==================================================

def _operation(kind, target, payload, symbol):

    return {

        "kind": kind,

        "target_path": target,

        "payload": payload,

        "rationale":
            "Explicit reference-bound repair of " + symbol,
    }


def _symbol_operations(current, reference, target, symbol):

    parts = symbol.split(".")

    if reference is None:

        raise UnsupportedStructure(
            "REFERENCE_SYMBOL_MISSING"
        )

    if (
        current is not None
        and _fingerprint(current) == _fingerprint(reference)
    ):

        return []

    if (
        current is not None
        and type(current) is not type(reference)
    ):

        raise UnsupportedStructure(
            "SYMBOL_TYPE_REPLACEMENT_UNSUPPORTED"
        )

    if isinstance(reference, ast.FunctionDef):

        payload = function_to_semantic_payload(reference)

        if len(parts) == 1:

            kind = (
                "ADD_FUNCTION"
                if current is None
                else "MODIFY_FUNCTION"
            )

        else:

            payload["class_name"] = parts[0]

            kind = (
                "ADD_METHOD"
                if current is None
                else "MODIFY_METHOD"
            )

        return [
            _operation(kind, target, payload, symbol)
        ]

    if isinstance(reference, ast.AnnAssign):

        if len(parts) != 2:

            raise UnsupportedStructure(
                "MODULE_FIELD_OPERATION_UNAVAILABLE"
            )

        payload = field_to_semantic_payload(reference)

        payload["class_name"] = parts[0]

        kind = (
            "ADD_FIELD"
            if current is None
            else "MODIFY_FIELD"
        )

        return [
            _operation(kind, target, payload, symbol)
        ]

    if isinstance(reference, ast.ClassDef):

        if current is not None:

            raise UnsupportedStructure(
                "EXISTING_CLASS_REPLACEMENT_UNSUPPORTED"
            )

        if len(parts) != 1:

            raise UnsupportedStructure(
                "NESTED_CLASS_UNSUPPORTED"
            )

        operations = [

            _operation(

                "ADD_CLASS",

                target,

                class_to_semantic_payload(reference),

                symbol,
            )
        ]

        seen = set()

        for child in reference.body:

            if isinstance(child, ast.Pass):
                continue

            name = _named_symbol(child)

            if name is None or name in seen:

                raise UnsupportedStructure(
                    "CLASS_BODY_NOT_REPRESENTABLE"
                )

            seen.add(name)

            operations.extend(

                _symbol_operations(

                    None,

                    child,

                    target,

                    symbol + "." + name,
                )
            )

        return operations

    raise UnsupportedStructure(

        "SYMBOL_STRUCTURE_UNSUPPORTED:"
        + type(reference).__name__
    )


# ==================================================
# 10. REFERENCE-BOUND REPAIR DIAGNOSIS
# ==================================================

def diagnose_structural_repair(
    target_path,
    reference_source,
    reference_sha256,
    symbols,
    *,
    expected_target_sha256,
    reference_id,
):

    try:

        if not isinstance(reference_id, str) or not reference_id:
            return _hold("REFERENCE_IDENTIFIER_REQUIRED")

        if _sha(reference_source) != reference_sha256:
            return _hold("REFERENCE_SOURCE_HASH_DIVERGENCE")

        if (
            not isinstance(symbols, list)
            or not 1 <= len(symbols) <= MAX_SYMBOLS
        ):
            return _hold("REFERENCE_SYMBOL_BUDGET_INVALID")

        if any(
            not isinstance(symbol, str)
            for symbol in symbols
        ):
            return _hold("REFERENCE_SYMBOL_INVALID")

        if len(symbols) != len(set(symbols)):
            return _hold("DUPLICATE_REFERENCE_SYMBOL")

        for name in symbols:

            if "." in name and name.split(".")[0] in symbols:

                return _hold(
                    "OVERLAPPING_CLASS_AND_MEMBER_SCOPE"
                )

        snapshot = snapshot_target(target_path)

        if snapshot["sha256"] != expected_target_sha256:
            return _hold("CURRENT_TARGET_HASH_DIVERGENCE")

        reference = _parse(reference_source)

        current = _parse(
            snapshot["source"] or ""
        )

        operations = []
        findings = []
        unsupported = []

        if not snapshot["exists"]:

            operations.append(

                _operation(

                    "CREATE_MODULE",

                    target_path,

                    {
                        "docstring":
                            ast.get_docstring(reference) or ""
                    },

                    "<module>",
                )
            )

        for symbol in symbols:

            before = resolve_structural_symbol(
                current,
                symbol,
            )

            expected = resolve_structural_symbol(
                reference,
                symbol,
            )

            finding = {

                "symbol": symbol,

                "current_present":
                    before is not None,

                "reference_present":
                    expected is not None,

                "first_divergence":
                    first_ast_divergence(before, expected),

                "current_ast_sha256":

                    _digest(_fingerprint(before))

                    if before is not None

                    else None,

                "reference_ast_sha256":

                    _digest(_fingerprint(expected))

                    if expected is not None

                    else None,
            }

            findings.append(finding)

            try:

                if "." in symbol:

                    parent_name = symbol.split(".")[0]

                    parent = resolve_structural_symbol(
                        current,
                        parent_name,
                    )

                    if not isinstance(parent, ast.ClassDef):

                        raise UnsupportedStructure(
                            "CURRENT_PARENT_CLASS_REQUIRED"
                        )

                proposed = _symbol_operations(

                    before,

                    expected,

                    target_path,

                    symbol,
                )

                operations.extend(proposed)

            except UnsupportedStructure as exc:

                unsupported.append({

                    "symbol": symbol,

                    "reason": str(exc),
                })

        # Never construct a partial repair when a required
        # symbol could not be represented.

        if unsupported:

            return _hold(

                "REFERENCE_CONTRACT_NOT_FULLY_REPRESENTABLE",

                findings=findings,

                unsupported=unsupported,

                representable_operation_count=
                    len(operations),

                partial_repair_submitted=False,
            )

        if not operations:

            return {

                "status": "NO_STRUCTURAL_REPAIR_REQUIRED",

                "findings": findings,

                "semantic_operations": [],

                "decision_authority": "KX108_ONLY",

                "execution_authorized": False,

                "canonical_write": False,
            }

        if len(operations) > 64:

            return _hold("SEMANTIC_OPERATION_BUDGET")

        for index, operation in enumerate(operations, 1):

            operation["operation_id"] = (
                "DIAG-" + str(index)
            )

        # Let the original compiler validate every
        # semantic operation before exposing the request.

        compiler = _compiler()

        typed = [

            compiler.SemanticOperation(**row)

            for row in operations
        ]

        deltas = compiler.compile_semantic_operations(
            typed
        )

        if not deltas:
            return _hold("NATIVE_SEMANTIC_LOWERING_EMPTY")

        evidence = {

            "target_path": target_path,

            "target_sha256": snapshot["sha256"],

            "reference_id": reference_id,

            "reference_sha256": reference_sha256,

            "symbols": symbols,

            "findings": findings,

            "semantic_operations": operations,
        }

        return {

            "schema":
                "F10_STRUCTURAL_REPAIR_DIAGNOSIS_V1",

            "status":
                "REFERENCE_BOUND_SEMANTIC_IR_AVAILABLE",

            "diagnosis": evidence,

            "diagnosis_sha256": _digest(evidence),

            "semantic_operation_count":
                len(operations),

            "native_delta_count":
                len(deltas),

            "function_and_field_ast_roundtrip":
                "REQUIRED",

            "class_header_roundtrip":
                "REQUIRED",

            "native_compiler_lowering_performed":
                True,

            "reference_independence_certified":
                False,

            "behavioral_correctness_proven":
                False,

            "causal_diagnosis_proven":
                False,

            "candidate_source_applied":
                False,

            "decision_authority":
                "KX108_ONLY",

            "execution_authorized":
                False,

            "canonical_write":
                False,

            "memory_write":
                False,

            "method_promotion":
                False,
        }

    except Exception as exc:

        return _hold(

            type(exc).__name__,

            detail=str(exc)[:2048],
        )


# ==================================================
# 11. BUILD REQUEST FROM ACTUAL DIAGNOSIS
# ==================================================

def build_reference_bound_repair_request(
    target_path,
    reference_source,
    reference_sha256,
    symbols,
    *,
    expected_target_sha256,
    reference_id,
):

    diagnosis = diagnose_structural_repair(

        target_path,

        reference_source,

        reference_sha256,

        symbols,

        expected_target_sha256=expected_target_sha256,

        reference_id=reference_id,
    )

    if diagnosis.get("status") != (
        "REFERENCE_BOUND_SEMANTIC_IR_AVAILABLE"
    ):

        return diagnosis

    body = diagnosis["diagnosis"]

    request = build_native_semantic_request(

        objective=(
            "Restore explicitly requested AST contracts "
            "from reference " + reference_id
        ),

        semantic_operations=
            body["semantic_operations"],

        expected_source_hashes={

            target_path: expected_target_sha256,
        },

        acceptance_criteria=[

            "Exact AST equality for selected symbols",

            "Preserve untargeted definitions",

            "Independent behavioral verification required",
        ],
    )

    if request.get("status") != (
        "NATIVE_SEMANTIC_REQUEST_AVAILABLE"
    ):

        return _hold(

            "NATIVE_REQUEST_CONSTRUCTION_HELD",

            diagnosis=diagnosis,

            native_request=request,
        )

    return {

        "status":
            "REFERENCE_BOUND_REPAIR_REQUEST_AVAILABLE",

        "diagnosis":
            diagnosis,

        "native_request":
            request,

        "reference_source_sha256":
            reference_sha256,

        "independent_behavior_verified":
            False,

        "decision_authority":
            "KX108_ONLY",

        "execution_authorized":
            False,

        "canonical_write":
            False,

        "method_promotion":
            False,
    }


# ==================================================
# 12. CANDIDATE CONSTRUCTION AND STRUCTURAL RECHECK
# ==================================================

def construct_reference_bound_repair(
    target_path,
    reference_source,
    reference_sha256,
    symbols,
    *,
    expected_target_sha256,
    reference_id,
):

    request = build_reference_bound_repair_request(

        target_path,

        reference_source,

        reference_sha256,

        symbols,

        expected_target_sha256=expected_target_sha256,

        reference_id=reference_id,
    )

    if request.get("status") != (
        "REFERENCE_BOUND_REPAIR_REQUEST_AVAILABLE"
    ):

        return request

    construction = construct_native_repair_candidate(
        request["native_request"]
    )

    if construction.get("status") != (
        "NATIVE_REPAIR_CANDIDATE_AVAILABLE"
    ):

        return _hold(

            "NATIVE_CONSTRUCTION_HELD",

            diagnosis=request["diagnosis"],

            native_construction=construction,
        )

    candidates = construction["candidate_files"]

    if len(candidates) != 1:

        return _hold(
            "REFERENCE_BOUND_TARGET_COUNT_DIVERGENCE"
        )

    candidate = candidates[0]

    if candidate["path"] != target_path:

        return _hold("REFERENCE_BOUND_TARGET_DIVERGENCE")

    candidate_tree = _parse(candidate["full_content"])

    reference_tree = _parse(reference_source)

    snapshot = snapshot_target(target_path)

    if snapshot["sha256"] != expected_target_sha256:

        return _hold("CURRENT_SOURCE_CHANGED_DURING_RECHECK")

    before_tree = _parse(snapshot["source"] or "")

    checks = []

    for symbol in symbols:

        actual = resolve_structural_symbol(
            candidate_tree,
            symbol,
        )

        expected = resolve_structural_symbol(
            reference_tree,
            symbol,
        )

        equal = (

            actual is not None

            and expected is not None

            and _fingerprint(actual)
            == _fingerprint(expected)
        )

        checks.append({

            "symbol": symbol,

            "exact_ast_match": equal,

            "first_divergence":
                first_ast_divergence(actual, expected),
        })

    # Compare every untouched top-level statement,
    # including imports and module-level expressions.

    direct_targets = {
        name for name in symbols
        if "." not in name
    }

    member_targets = {}

    for name in symbols:

        if "." in name:

            parent, child = name.split(".")

            member_targets.setdefault(
                parent, set()
            ).add(child)

    def untouched_projection(tree):

        retained = []

        for node in tree.body:

            name = _named_symbol(node)

            if name in direct_targets:
                continue

            node = deepcopy(node)

            if (
                name in member_targets
                and isinstance(node, ast.ClassDef)
            ):

                node.body = [

                    child

                    for child in node.body

                    if _named_symbol(child)
                    not in member_targets[name]
                ]

            retained.append(_fingerprint(node))

        return retained

    untargeted_preserved = (

        untouched_projection(before_tree)

        == untouched_projection(candidate_tree)
    )

    # New modules have no previous source. Their
    # non-target scaffold is not covered by this check.

    if not snapshot["exists"]:
        untargeted_preserved = None

    all_match = all(
        check["exact_ast_match"]
        for check in checks
    )

    available = (
        all_match
        and untargeted_preserved is not False
    )

    return {

        "schema":
            "F10_REFERENCE_BOUND_REPAIR_CANDIDATE_V1",

        "status": (

            "STRUCTURALLY_CONFORMING_REPAIR_CANDIDATE"

            if available

            else "HOLD"
        ),

        "diagnosis":
            request["diagnosis"],

        "native_construction":
            construction,

        "symbol_checks":
            checks,

        "selected_symbols_exact_ast_match":
            all_match,

        "untargeted_source_ast_preserved":
            untargeted_preserved,

        "full_module_equivalence_verified":
            False,

        "reference_independence_certified":
            False,

        "behavioral_verification_required":
            True,

        "candidate_code_executed":
            False,

        "candidate_source_applied":
            False,

        "decision_authority":
            "KX108_ONLY",

        "execution_authorized":
            False,

        "canonical_write":
            False,

        "memory_write":
            False,

        "method_promotion":
            False,
    }
