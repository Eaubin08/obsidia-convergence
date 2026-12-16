"""Stable identities, causal refusal classes, and a persistent constraint ledger."""
from __future__ import annotations

import hashlib
import json
import pathlib
from typing import Any


def _stable_value(value: Any) -> Any:
    if value is None or type(value) in (str, int, float, bool):
        return value
    if isinstance(value, (tuple, list)):
        return [_stable_value(item) for item in value]
    if isinstance(value, (set, frozenset)):
        return sorted((_stable_value(item) for item in value), key=lambda x: json.dumps(x, sort_keys=True))
    if hasattr(value, "name") and type(getattr(value, "name")) is str:
        return {"enum_type": type(value).__name__, "member": value.name}
    if hasattr(value, "__name__"):
        return {"callable": value.__module__ + "." + value.__name__}
    return {"native_type": type(value).__module__ + "." + type(value).__qualname__}


def stable_pattern_descriptor(pattern: Any, *, callback_id: str = "", tinygrad_version: str = "") -> dict[str, Any]:
    """Serialize UPat structure, capture relations and callback provenance without object addresses."""
    memo: dict[int, str] = {}
    def encode(item: Any) -> Any:
        if isinstance(item, (tuple, list)):
            return [encode(child) for child in item]
        if not hasattr(item, "op") or not hasattr(item, "src"):
            return _stable_value(item)
        key = id(item)
        if key in memo:
            return {"pattern_ref": memo[key]}
        identity = f"p{len(memo)}"
        memo[key] = identity
        return {"identity": identity,
                "operations": [getattr(op, "name", str(op)) for op in tuple(item.op or ())],
                "match_dtypes": [str(dtype) for dtype in tuple(item.match_dtype or ())],
                "argument": _stable_value(item.arg), "capture": item.name,
                "strict_length": bool(getattr(item, "strict_length", False)),
                "required_len": getattr(item, "required_len", None),
                "early_reject": sorted(getattr(op, "name", str(op))
                                        for op in (getattr(item, "early_reject", ()) or ())),
                "children": encode(item.src or ())}
    return {"schema": "OBSIDIA_NATIVE_PATTERN_IDENTITY_V1", "tinygrad_version": tinygrad_version,
            "callback_id": callback_id, "pattern": encode(pattern)}


def stable_pattern_identity(pattern: Any, *, callback_id: str = "", tinygrad_version: str = "") -> str:
    descriptor = stable_pattern_descriptor(pattern, callback_id=callback_id, tinygrad_version=tinygrad_version)
    raw = json.dumps(descriptor, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def classify_refusal(reason: str, *, stage: str = "") -> dict[str, str]:
    text = str(reason)
    if stage == "UPAT_MATCH" and "NO_MATCH" in text:
        category = "NATIVE_REPRESENTATION_INCOMPATIBILITY"
        learnable = "YES_WITH_SCOPED_EVIDENCE"
    elif "CODEX1_SCHEMA_GENERATED_PLAN_INVALID" in text:
        category, learnable = "SCHEMA_INCOMPATIBLE", "NO_NATIVE_NEGATIVE_INFERENCE"
    elif "EXPECTED_DTYPE_PLAN_MISMATCH" in text or "PLAN_FIELD_NOT_CONSUMED" in text:
        category, learnable = "PARAMETER_NON_CONSUMED", "NO_REPRESENTATION_NEGATIVE_INFERENCE"
    elif "OPERAND_TYPE_RELATION_REFUSED" in text or "DEFAULT_DTYPE_PLAN_MISMATCH" in text:
        category, learnable = "GENERATOR_OR_CONSTRUCTOR_TYPE_PROPAGATION_DEFECT", "NO_NATIVE_NEGATIVE_INFERENCE"
    elif "CALLBACK" in text or "PREDICATE" in text:
        category, learnable = "PRECONDITION_OR_CALLBACK_REFUSAL", "NO_NATIVE_NEGATIVE_INFERENCE"
    elif any(token in text for token in ("TIMEOUT", "NOT_FOUND", "WORKER_TERMINATED", "TOOL_UNAVAILABLE")):
        category, learnable = "ENVIRONMENTAL_ERROR", "NO_NATIVE_NEGATIVE_INFERENCE"
    else:
        category, learnable = "INFORMATION_INSUFFICIENT", "NO_NATIVE_NEGATIVE_INFERENCE"
    return {"category": category, "constraint_learning": learnable}


class PersistentConstraintRegistry:
    """Append-only scoped constraints. Only observed native UPat no-matches learn exclusions."""
    SCHEMA = "OBSIDIA_PERSISTENT_NATIVE_CONSTRAINT_REGISTRY_V1"

    def __init__(self, path: pathlib.Path, *, load_existing: bool = True):
        self.path = pathlib.Path(path)
        if load_existing and self.path.is_file():
            value = json.loads(self.path.read_text(encoding="utf-8"))
            if value.get("schema") != self.SCHEMA:
                raise ValueError("PERSISTENT_CONSTRAINT_REGISTRY_SCHEMA_MISMATCH")
            self.data = value
        else:
            self.data = {"schema": self.SCHEMA, "version": 1,
                         "constraints": [], "refusal_observations": [],
                         "authority": {"decides": False, "execution_authorized": False}}

    def constraints_for(self, pattern_identity: str) -> list[dict[str, Any]]:
        return [row for row in self.data["constraints"]
                if row.get("pattern_identity") == pattern_identity
                and row.get("status") == "ACTIVE_SCOPED_CONSTRAINT"]

    def record_refusal(self, *, pattern_identity: str, descriptor: dict[str, Any],
                       reason: str, stage: str, plan: dict[str, Any] | None = None,
                       native_observation: bool = False) -> dict[str, Any]:
        classification = classify_refusal(reason, stage=stage)
        observation = {"pattern_identity": pattern_identity, "refusal_reason": str(reason)[:500],
                       "stage": stage, **classification}
        self.data["refusal_observations"].append(observation)
        if not native_observation or classification["constraint_learning"] != "YES_WITH_SCOPED_EVIDENCE":
            return {**observation, "learned": False}
        if type(plan) is not dict or not plan.get("native_operation") or not plan.get("native_dtype"):
            return {**observation, "learned": False, "reason": "PLAN_PAIR_MISSING"}
        row = {"constraint_id": hashlib.sha256(json.dumps(
                    [pattern_identity, plan["native_operation"], plan["native_dtype"]],
                    sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
               "pattern_identity": pattern_identity, "pattern_descriptor": descriptor,
               "relation": "NOT(native_operation=op AND native_dtype=dtype)",
               "rejected_pair": {"native_operation": str(plan["native_operation"]),
                                 "native_dtype": str(plan["native_dtype"])},
               "evidence": {"stage": "UPAT_MATCH", "result": "NO_MATCH",
                            "reason": str(reason)[:500]}, "status": "ACTIVE_SCOPED_CONSTRAINT"}
        existing = {item["constraint_id"] for item in self.data["constraints"]}
        if row["constraint_id"] not in existing:
            self.data["constraints"].append(row)
        return {**observation, "learned": True, "constraint_id": row["constraint_id"]}

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        content = json.dumps(self.data, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_text(content, encoding="utf-8")
        temporary.replace(self.path)

