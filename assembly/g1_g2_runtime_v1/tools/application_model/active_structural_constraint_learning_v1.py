"""Shared, bounded structural feature induction and persistence primitives."""
from __future__ import annotations

import hashlib
import itertools
import json
import sqlite3
from collections import defaultdict
from pathlib import Path
from typing import Any


def canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def extract_matrix_features(row: dict[str, Any]) -> dict[str, Any]:
    """Keep structural observations and discard names, ids, hashes, diagnostics and prose."""
    path = row.get("parent_path")
    path = path if type(path) is list else []
    proposed = row.get("proposed_parent_signature_after")
    arrays = [item for item in row.get("ancestor_container_constraints", [])
              if item.get("kind") == "array" and type(item.get("child_signatures")) is list]
    divergent: bool | None = None
    array_cardinality: int | None = None
    for array in sorted(arrays, key=lambda item: len(item.get("path", [])), reverse=True):
        array_path = array.get("path", [])
        relative = path[len(array_path):] if path[:len(array_path)] == array_path else None
        members = list(array.get("child_signatures", []))
        # A local edit at the direct member node can predict whether the outer
        # homogeneous collection remains well formed without consulting refusal text.
        if type(relative) is list and len(relative) == 1 and type(relative[0]) is int and 0 <= relative[0] < len(members) and type(proposed) is str:
            members[relative[0]] = proposed
            divergent = len(set(members)) > 1
            array_cardinality = len(members)
            break
    sig = row.get("source_signature") or ""
    parent_signature = row.get("parent_signature_before") or ""
    parent_after = row.get("parent_cardinality_after")
    if type(parent_after) is not int:
        children = row.get("proposed_child_signatures_after")
        parent_after = len(children) if type(children) is list else None
    operation = row.get("operation")
    root = path == []
    return {
        "operation": operation,
        "source_signature_root_kind": sig[0] if sig else None,
        "parent_signature_root_kind": parent_signature[0] if parent_signature else None,
        "parent_kind": row.get("parent_kind"),
        "depth": row.get("depth") if type(row.get("depth")) is int else None,
        "position_class": ("first" if row.get("position") == 0 else
                           "last" if row.get("position") == max(0, row.get("parent_cardinality_before", 0) - 1) else "interior"),
        "parent_cardinality_before": row.get("parent_cardinality_before"),
        "parent_cardinality_after": parent_after,
        "root_edit": root,
        "explicit_empty_root_tuple_candidate": root and row.get("parent_kind") == "structure" and proposed == "()",
        "array_member_signature_divergence_after_local_edit": divergent,
        "array_cardinality": array_cardinality,
        "ancestor_container_kinds": [x.get("kind") for x in row.get("ancestor_container_constraints", [])],
    }


def outcome_class(row: dict[str, Any]) -> str:
    refusal = row.get("refusal_category") or ""
    if refusal.startswith("TRANSFORM_CONSTRAINT:"):
        return "TRANSFORM_REFUSAL"
    if refusal.startswith("NATIVE_GIO_DBUS_REFUSED") or row.get("gio_dbus_validation") == "REFUSED":
        return "GIO_REFUSAL"
    if row.get("glib_variant_validation") == "REFUSED":
        return "GLIB_REFUSAL"
    return "ACCEPTED"


def mine_rules(records: list[dict[str, Any]], *, minimum_support: int = 12) -> list[dict[str, Any]]:
    """Mine one/two-property equality predicates that discriminate a refusal class."""
    rows = [(extract_matrix_features(item), outcome_class(item)) for item in records]
    if not rows:
        return []
    keys = [key for key in rows[0][0] if key != "array_cardinality"]
    domains: dict[str, list[Any]] = {}
    for key in keys:
        vals = {canonical(features.get(key)): features.get(key) for features, _ in rows}
        if 1 < len(vals) <= 16:
            domains[key] = [vals[k] for k in sorted(vals)]
    tests = []
    for key, values in domains.items():
        tests.extend(({key: value},) for value in values)
    for left, right in itertools.combinations(sorted(domains), 2):
        for lv in domains[left]:
            for rv in domains[right]:
                tests.append(({left: lv, right: rv},))
    rules = []
    for (condition,) in tests:
        selected = [(features, label) for features, label in rows
                    if all(features.get(key) == value for key, value in condition.items())]
        if len(selected) < minimum_support:
            continue
        counts: dict[str, int] = defaultdict(int)
        for _, label in selected:
            counts[label] += 1
        for target in ("TRANSFORM_REFUSAL", "GIO_REFUSAL", "GLIB_REFUSAL"):
            true_positive = counts[target]
            precision = true_positive / len(selected)
            if precision < 0.98 or true_positive < minimum_support:
                continue
            ast = {"op": "all", "terms": [{"op": "eq", "path": f"features.{k}", "value": v}
                                                for k, v in sorted(condition.items())]}
            candidate = {"predicate": ast, "target_outcome": target, "training_support": len(selected),
                         "training_target_count": true_positive, "training_precision": precision,
                         "condition": condition, "status": "INDUCED_CANDIDATE_FROM_STRUCTURAL_FEATURES"}
            candidate["constraint_id"] = "SC-" + digest({"predicate": ast, "target": target})[:20]
            rules.append(candidate)
    # Keep the least complex form for each semantically identical rule.
    best: dict[tuple[str, str], dict[str, Any]] = {}
    for rule in rules:
        key = (rule["target_outcome"], canonical(rule["condition"]))
        best[key] = rule
    return sorted(best.values(), key=lambda rule: (-rule["training_precision"], -rule["training_support"],
                                                    len(rule["condition"]), rule["constraint_id"]))


def evaluate_predicate(predicate: dict[str, Any], features: dict[str, Any]) -> bool:
    if predicate.get("op") == "all":
        return all(evaluate_predicate(term, features) for term in predicate.get("terms", []))
    if predicate.get("op") == "eq":
        path = predicate.get("path", "")
        if not path.startswith("features."):
            return False
        return features.get(path.removeprefix("features.")) == predicate.get("value")
    return False


def open_registry(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("""CREATE TABLE IF NOT EXISTS structural_constraints (
        constraint_id TEXT PRIMARY KEY, predicate_json TEXT NOT NULL, predicate_sha256 TEXT NOT NULL,
        origin TEXT NOT NULL, domain_json TEXT NOT NULL, preconditions_json TEXT NOT NULL,
        version INTEGER NOT NULL, qualification_json TEXT NOT NULL, counterexamples_json TEXT NOT NULL,
        scope_json TEXT NOT NULL, consumers_json TEXT NOT NULL, invalidation_json TEXT NOT NULL,
        training_source_sha256 TEXT NOT NULL, created_utc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    db.execute("""CREATE TABLE IF NOT EXISTS constraint_consumption_events (
        event_id INTEGER PRIMARY KEY AUTOINCREMENT, constraint_id TEXT NOT NULL,
        process_session TEXT NOT NULL, consumer TEXT NOT NULL, candidate_count INTEGER NOT NULL,
        affected_count INTEGER NOT NULL, native_result_json TEXT NOT NULL,
        consumed_utc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(constraint_id) REFERENCES structural_constraints(constraint_id))""")
    db.commit()
    return db


def load_verified_constraints(db: sqlite3.Connection) -> list[dict[str, Any]]:
    constraints = []
    for row in db.execute("SELECT * FROM structural_constraints ORDER BY constraint_id"):
        predicate = json.loads(row["predicate_json"])
        if digest(predicate) != row["predicate_sha256"]:
            raise ValueError("PERSISTED_CONSTRAINT_PREDICATE_HASH_MISMATCH:" + row["constraint_id"])
        constraints.append({**dict(row), "predicate": predicate,
                            "qualification": json.loads(row["qualification_json"]),
                            "scope": json.loads(row["scope_json"])})
    return constraints
