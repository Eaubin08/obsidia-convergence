"""Read-only multi-language CST export using native Tree-sitter grammars.

This adapter reports syntax nodes and ranges only. It makes no type, symbol,
control-flow, or behavioral claims. Source text is omitted unless requested.
"""
from __future__ import annotations

import hashlib
from typing import Any

SCHEMA = "OBSIDIA_TREE_SITTER_CST_CANDIDATE_V1"
MAX_SOURCE_BYTES = 2_000_000
MAX_NODES = 200_000


class TreeSitterAnalysisError(ValueError):
    pass


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def analyze_tree_sitter(source: str, language: str, *, source_ref: str,
                        include_source_slices: bool = False,
                        cache_dir: str | None = None) -> dict[str, Any]:
    if type(source) is not str or type(language) is not str or not language:
        raise TreeSitterAnalysisError("TREE_SITTER_INPUT_INVALID")
    encoded = source.encode("utf-8")
    if len(encoded) > MAX_SOURCE_BYTES:
        raise TreeSitterAnalysisError("TREE_SITTER_SOURCE_LIMIT")
    if type(source_ref) is not str or not source_ref.strip():
        raise TreeSitterAnalysisError("TREE_SITTER_SOURCE_REF_REQUIRED")
    try:
        from tree_sitter_language_pack import PackConfig, pack_with_config
        pack = pack_with_config(PackConfig(cache_dir=cache_dir, languages=[]))
        parser = pack.parser(language)
    except Exception as exc:
        raise TreeSitterAnalysisError(f"TREE_SITTER_LANGUAGE_UNAVAILABLE:{language}:{type(exc).__name__}") from exc

    tree = parser.parse(encoded)
    root = tree.root_node
    records: list[dict[str, Any]] = []
    relations: list[dict[str, Any]] = []
    stack: list[tuple[Any, str | None, int | None, str | None]] = [(root, None, None, None)]
    while stack:
        node, parent_id, child_index, field_name = stack.pop()
        if len(records) >= MAX_NODES:
            raise TreeSitterAnalysisError("TREE_SITTER_NODE_LIMIT")
        node_id = f"ts:{len(records)}"
        raw = encoded[node.start_byte:node.end_byte]
        rec = {
            "node_id": node_id,
            "sequence": len(records),
            "kind": node.type,
            "named": bool(node.is_named),
            "start_byte": node.start_byte,
            "end_byte": node.end_byte,
            "start_point": [node.start_point.row, node.start_point.column],
            "end_point": [node.end_point.row, node.end_point.column],
            "child_count": node.child_count,
            "has_error": bool(node.has_error),
            "is_error": bool(node.is_error),
            "is_missing": bool(node.is_missing),
            "text_sha256": _sha(raw),
            "text": raw.decode("utf-8", errors="replace") if include_source_slices else None,
        }
        records.append(rec)
        if parent_id is not None:
            relations.append({"from_node": parent_id, "to_node": node_id,
                              "relation": "TREE_SITTER_CHILD", "child_index": child_index,
                              "field": field_name, "causal": False})
        children = [node.child(i) for i in range(node.child_count)]
        # A reverse stack preserves native preorder and allows field names to
        # be captured without inferring roles from node names.
        for i in range(len(children) - 1, -1, -1):
            child = children[i]
            if child is None:
                continue
            try:
                field_name = node.field_name_for_child(i)
            except Exception:
                field_name = None
            stack.append((child, node_id, i, field_name))
    # Validate that the export graph is a complete tree traversal.
    if len(records) != len(relations) + 1:
        raise TreeSitterAnalysisError("TREE_SITTER_EXPORT_RELATION_COUNT_MISMATCH")
    kinds = sorted({n["kind"] for n in records})
    return {
        "schema": SCHEMA,
        "status": "CST_EXPORTED",
        "language": language,
        "source_ref": source_ref,
        "source_sha256": _sha(encoded),
        "node_count": len(records),
        "relation_count": len(relations),
        "node_kinds": kinds,
        "parse_has_error": bool(root.has_error),
        "nodes": records,
        "relations": relations,
        "semantic_analysis": "NOT_PERFORMED",
        "causal_claims": False,
        "source_slices_included": include_source_slices,
        "decision_authority": "KX108_ONLY",
        "allowed_to_decide": False,
        "allowed_to_act": False,
    }


__all__ = ["TreeSitterAnalysisError", "analyze_tree_sitter"]
