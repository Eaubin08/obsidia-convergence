"""Method contract registry: reconcile historical method contracts with the CURRENT runtime.

A historical method is reported operational ONLY if all of these hold *now*:
  1. its ``callable_path`` resolves in this runtime;
  2. the current source hash equals the contract's declared ``source_sha256``
     (otherwise the code evolved: status RESOLVES_SOURCE_DRIFT, never executed as the
     historical method and never overwritten by an older version);
  3. governance allows it (INVENT and anything that declares a write stay on HOLD).

Contracts are provenance-bearing data (recovered from the V36 master archive). A CSV row,
a registry name or a ``validation_status`` string never makes a method operational by itself.
Readonly and consultative: KX108 keeps the decision authority.
"""
from __future__ import annotations

import hashlib
import importlib
import json
import os
from pathlib import Path
from typing import Any, Optional

DECISION_AUTHORITY = "KX108_ONLY"

STATUS_VERIFIED = "EXECUTABLE_VERIFIED"
STATUS_DRIFT = "RESOLVES_SOURCE_DRIFT"
STATUS_MISSING = "MISSING_CALLABLE"
STATUS_HOLD = "HOLD_GOVERNANCE"
STATUS_DECLARED = "DECLARED_ONLY"
STATUS_UNKNOWN = "NOT_IN_CONTRACT_REGISTRY"
STATUS_EXEC_ERROR = "EXECUTION_ERROR"

_HOLD_OPERATIONS = frozenset({"INVENT"})


def _default_dir() -> Path:
    env = os.environ.get("OBSIDIA_METHOD_REGISTRY_DIR")
    return Path(env) if env else Path(__file__).resolve().parents[1] / "adapters" / "method_registries"


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class MethodContractRegistry:
    def __init__(self, registry_dir: Optional[os.PathLike] = None) -> None:
        self.registry_dir = Path(registry_dir) if registry_dir else _default_dir()
        self.contracts: dict[str, dict[str, Any]] = {}
        self.load_errors: list[str] = []
        self._load()

    def _load(self) -> None:
        if not self.registry_dir.is_dir():
            self.load_errors.append(f"REGISTRY_DIR_MISSING:{self.registry_dir}")
            return
        for p in sorted(self.registry_dir.glob("*.jsonl")):
            for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
                if not line.strip():
                    continue
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    self.load_errors.append(f"BAD_JSON:{p.name}:{n}")
                    continue
                mid = rec.get("method_id") if isinstance(rec, dict) else None
                if not mid:
                    self.load_errors.append(f"NO_METHOD_ID:{p.name}:{n}")
                    continue
                rec = dict(rec)
                rec["_registry_file"] = p.name
                self.contracts[str(mid)] = rec

    # ------------------------------------------------------------------ verify
    def verify(self, method_id: str) -> dict[str, Any]:
        rec = self.contracts.get(method_id)
        base: dict[str, Any] = {"method_id": method_id, "decision_authority": DECISION_AUTHORITY}
        if rec is None:
            return {**base, "status": STATUS_UNKNOWN}
        base["registry_file"] = rec.get("_registry_file")
        base["declared_validation_status"] = rec.get("validation_status")

        op = str(rec.get("operation") or rec.get("method_category") or "").upper()
        effects = [str(e).lower() for e in (rec.get("effects") or [])]
        writes = [e for e in effects if "write" in e and not e.endswith("=false")]
        if op in _HOLD_OPERATIONS or writes:
            return {**base, "status": STATUS_HOLD,
                    "reason": f"operation={op or 'n/a'} writes={writes}"}

        path = rec.get("callable_path")
        if not path:
            return {**base, "status": STATUS_DECLARED,
                    "reason": "no callable_path: declared, not executable"}

        mod_name, _, fn_name = str(path).rpartition(".")
        try:
            mod = importlib.import_module(mod_name)
            fn = getattr(mod, fn_name)
        except (ImportError, AttributeError) as exc:
            return {**base, "status": STATUS_MISSING, "callable_path": path,
                    "reason": f"{type(exc).__name__}: {exc}"}

        src_file = getattr(mod, "__file__", None)
        declared = rec.get("source_sha256")
        if not src_file or not declared:
            return {**base, "status": STATUS_DRIFT, "callable_path": path,
                    "reason": "no source file or declared hash to compare"}
        raw = Path(src_file).read_bytes()
        mode = "raw" if _sha(raw) == declared else (
            "lf_normalized" if _sha(raw.replace(b"\r\n", b"\n")) == declared else None)
        out = {**base, "callable_path": path, "current_sha256": _sha(raw),
               "declared_sha256": declared, "callable": fn}
        if mode is None:
            return {**out, "status": STATUS_DRIFT, "hash_match": False,
                    "reason": "current source differs from the contract hash"}
        return {**out, "status": STATUS_VERIFIED, "hash_match": True, "hash_match_mode": mode}

    def verify_public(self, method_id: str) -> dict[str, Any]:
        """JSON-safe view (no callable object)."""
        v = self.verify(method_id)
        v.pop("callable", None)
        return v

    def verify_all(self) -> dict[str, dict[str, Any]]:
        return {m: self.verify_public(m) for m in sorted(self.contracts)}

    def summary(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for v in self.verify_all().values():
            counts[v["status"]] = counts.get(v["status"], 0) + 1
        return counts

    # ----------------------------------------------------------------- execute
    def execute(self, method_id: str, *args: Any, **kwargs: Any) -> dict[str, Any]:
        """Run a method only if it is currently EXECUTABLE_VERIFIED. Never promotes anything."""
        v = self.verify(method_id)
        fn = v.pop("callable", None)
        if v["status"] != STATUS_VERIFIED or fn is None:
            return {**v, "executed": False, "result": None}
        try:
            return {**v, "executed": True, "result": fn(*args, **kwargs)}
        except Exception as exc:  # explicit, never silent
            return {**v, "executed": False, "status": STATUS_EXEC_ERROR,
                    "reason": f"{type(exc).__name__}: {exc}", "result": None}


_REGISTRY: Optional[MethodContractRegistry] = None


def get_registry() -> MethodContractRegistry:
    global _REGISTRY
    if _REGISTRY is None:
        _REGISTRY = MethodContractRegistry()
    return _REGISTRY
