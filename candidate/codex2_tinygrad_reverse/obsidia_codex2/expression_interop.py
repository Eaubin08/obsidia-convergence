"""Loss-aware conversions among the campaign's existing expression records.

This is a serialization adapter for the existing mathematical expression
fragments, not an IR alphabet, evaluator, or composition engine.
"""
from __future__ import annotations

from typing import Any


_STRUCTURAL_KEYS = {"kind", "operator", "arguments", "left", "right", "value", "name", "expression"}


def _normalize_node(node: Any) -> dict[str, Any]:
    if not isinstance(node, dict):
        raise ValueError("MATH_EXPRESSION_NODE_MUST_BE_OBJECT")
    kind = node.get("kind")
    annotations = {key: value for key, value in node.items() if key not in _STRUCTURAL_KEYS}
    if kind == "variable":
        name = node.get("name")
        if not isinstance(name, str) or not name:
            raise ValueError("MATH_EXPRESSION_VARIABLE_NAME_REQUIRED")
        return {"kind": "variable", "name": name, "annotations": annotations}
    if kind == "constant":
        value = node.get("value")
        if type(value) not in (int, float, bool, str):
            raise ValueError("MATH_EXPRESSION_CONSTANT_TYPE_UNSUPPORTED")
        return {"kind": "constant", "value": value, "annotations": annotations}
    if kind == "binary":
        operator = node.get("operator")
        left, right = node.get("left"), node.get("right")
        if not isinstance(operator, str) or left is None or right is None:
            raise ValueError("BINARY_EXPRESSION_SHAPE_INVALID")
        return {"kind": "application", "operator": operator,
                "arguments": [_normalize_node(left), _normalize_node(right)],
                "annotations": annotations, "source_shape": "binary_left_right"}
    if kind == "application":
        operator = node.get("operator")
        arguments = node.get("arguments")
        if not isinstance(operator, str) or not isinstance(arguments, list):
            raise ValueError("APPLICATION_EXPRESSION_SHAPE_INVALID")
        return {"kind": "application", "operator": operator,
                "arguments": [_normalize_node(item) for item in arguments],
                "annotations": annotations, "source_shape": "application_arguments"}
    raise ValueError("MATH_EXPRESSION_KIND_UNKNOWN:" + str(kind))


def normalize_expression(record: dict[str, Any], *, source_format: str) -> dict[str, Any]:
    """Normalize an expression or {status, expression} wrapper and retain metadata."""
    if not isinstance(record, dict) or not isinstance(source_format, str):
        raise ValueError("EXPRESSION_INTEROP_INPUT_INVALID")
    wrapped = "expression" in record
    wrapper_metadata = ({key: value for key, value in record.items() if key != "expression"}
                        if wrapped else {})
    expression = record.get("expression") if wrapped else record
    result = {"schema": "OBSIDIA_MATH_EXPR_INTEROP_CANDIDATE_V1",
              "canonical": False, "source_format": source_format,
              "tree": _normalize_node(expression),
              "wrapper_metadata": wrapper_metadata,
              "losses": [],
              "claim_boundary": "shape normalization only; no semantic equivalence or type compatibility is inferred"}
    return result


def denormalize_expression(record: dict[str, Any], *, target_shape: str) -> dict[str, Any]:
    if record.get("schema") != "OBSIDIA_MATH_EXPR_INTEROP_CANDIDATE_V1":
        raise ValueError("EXPRESSION_INTEROP_SCHEMA_INVALID")

    def go(node: dict[str, Any]) -> dict[str, Any]:
        kind = node.get("kind")
        metadata = dict(node.get("annotations", {}))
        if kind == "variable": return {**metadata, "kind": "variable", "name": node["name"]}
        if kind == "constant": return {**metadata, "kind": "constant", "value": node["value"]}
        if kind == "application":
            args = [go(arg) for arg in node["arguments"]]
            shape = node.get("source_shape") if target_shape == "preserve" else target_shape
            if shape == "binary_left_right" and len(args) == 2:
                return {**metadata, "kind": "binary", "operator": node["operator"],
                        "left": args[0], "right": args[1]}
            if shape == "application_arguments":
                return {**metadata, "kind": "application", "operator": node["operator"],
                        "arguments": args}
            raise ValueError("EXPRESSION_INTEROP_TARGET_SHAPE_UNSUPPORTED")
        raise ValueError("EXPRESSION_INTEROP_CANONICAL_NODE_INVALID")

    body = go(record["tree"])
    wrapper = record.get("wrapper_metadata", {})
    if wrapper:
        return {**wrapper, "expression": body}
    return body
