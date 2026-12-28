"""Read-only adapter to the hash-verified Codex2 predicate evaluator.

This module contains no predicate algebra or evaluator. It imports the archived
Codex2 engine into a temporary directory after verifying the archive digest,
then adapts the serialized AST and common-knowledge envelope contract.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import tempfile
import zipfile
from pathlib import Path
from typing import Any


CODEX2_SHA256 = "58d32bde50207d5d10893fc4bec2d62b084366b1ac5b9a02c90739fce3fbd2ae"
BINARY_MODULE = "codex2_tinygrad_reverse/obsidia_codex2/binary_representation.py"
INTEROP_MODULE = "codex2_tinygrad_reverse/obsidia_codex2/common_knowledge_interop.py"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError("CODEX2_MODULE_IMPORT_SPEC_UNAVAILABLE")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ReadOnlyCodex2Consumer:
    def __init__(self, archive_path: Path):
        self.archive_path = archive_path
        data = archive_path.read_bytes()
        if sha256(data) != CODEX2_SHA256:
            raise ValueError("CODEX2_ARCHIVE_SHA256_MISMATCH")
        self.archive_sha256 = CODEX2_SHA256
        self._temporary = tempfile.TemporaryDirectory(prefix="obsidia_codex2_readonly_")
        root = Path(self._temporary.name)
        with zipfile.ZipFile(archive_path) as archive:
            bad = archive.testzip()
            if bad is not None:
                raise ValueError(f"CODEX2_ARCHIVE_CRC_FAILURE:{bad}")
            binary_bytes = archive.read(BINARY_MODULE)
            interop_bytes = archive.read(INTEROP_MODULE)
            (root / "binary_representation.py").write_bytes(binary_bytes)
            (root / "common_knowledge_interop.py").write_bytes(interop_bytes)
        self.binary_source_sha256 = sha256(binary_bytes)
        self.interop_source_sha256 = sha256(interop_bytes)
        self.binary = _load_module(root / "binary_representation.py", "obsidia_codex2_binary_readonly")
        self.interop = _load_module(root / "common_knowledge_interop.py", "obsidia_codex2_interop_readonly")

    def close(self) -> None:
        self._temporary.cleanup()

    def ast_to_native(self, node: Any) -> Any:
        if type(node) is not dict or type(node.get("op")) is not str or type(node.get("args")) is not list:
            raise ValueError("CODEX2_PREDICATE_AST_INVALID")
        op, args = node["op"], node["args"]
        if op == "var":
            if len(args) != 1:
                raise ValueError("CODEX2_VARIABLE_ARITY_INVALID")
            return self.binary.Expr("var", (args[0],))
        if op == "literal":
            if len(args) != 1:
                raise ValueError("CODEX2_LITERAL_ARITY_INVALID")
            return self.binary.Expr("literal", (args[0],))
        predicate_args = []
        for arg in args:
            if type(arg) is dict and arg.get("op") in {"var", "literal"}:
                predicate_args.append(self.ast_to_native(arg))
            elif type(arg) is dict and isinstance(arg.get("args"), list):
                predicate_args.append(self.ast_to_native(arg))
            else:
                predicate_args.append(arg)
        return self.binary.Predicate(op, tuple(predicate_args))

    def evaluate(self, ast: dict[str, Any], environment: dict[str, Any]) -> str:
        try:
            result = self.binary.evaluate(self.ast_to_native(ast), environment)
            return result.value
        except Exception as exc:
            # The native evaluator is fail-closed to UNKNOWN. Adapter failures
            # are reported distinctly and never converted to acceptance.
            return f"ADAPTER_REFUSED:{type(exc).__name__}:{str(exc)[:160]}"

    def domain_satisfiability(self, assumptions: list[dict[str, Any]]) -> str:
        try:
            native = tuple(self.ast_to_native(item) for item in assumptions)
            return self.binary.domain_satisfiability(native).value
        except Exception as exc:
            return f"ADAPTER_REFUSED:{type(exc).__name__}:{str(exc)[:160]}"

    def validate_common_envelope(self, envelope: dict[str, Any]) -> bool:
        self.interop.validate_common_envelope(envelope)
        return True

    def envelope_from_law(self, law: dict[str, Any], *, seam: str = "OPEN") -> dict[str, Any]:
        identity = law.get("identity") or law.get("law_id")
        source_type = law.get("domain_type", {})
        target_type = law.get("codomain_type", {})
        return {
            "schema": self.interop.SCHEMA, "canonical": False,
            "identity": {"source_system": "Codex2", "source_specific_id": identity,
                         "record_sha256": sha256(json.dumps(law, sort_keys=True, separators=(",", ":")).encode()),
                         "source_artifact_sha256": self.archive_sha256},
            "source_representation": {"native_id": str(law.get("domain", "unknown")),
                "family": "Codex2 transformation domain", "type_descriptor": source_type,
                "scope": str(law.get("provenance", "archive contract"))},
            "target_representation": {"native_id": str(law.get("codomain", "unknown")),
                "family": "Codex2 transformation codomain", "type_descriptor": target_type,
                "scope": "declared law target; behavior not inferred"},
            "preconditions": [{"variant": "codex2_predicate_ast", "value": p} for p in law.get("preconditions", [])],
            "postconditions": [{"variant": "codex2_predicate_ast", "value": p} for p in law.get("postconditions", [])],
            "invariants": list(law.get("preserved", [])), "losses": list(law.get("losses", [])),
            "provenance": {"origin": law.get("provenance", "unknown"), "source_status": law.get("status"),
                           "archive_sha256": self.archive_sha256, "source_worktree_modified": False},
            "qualification": {"state": "UNKNOWN", "evidence_digest_is_authenticity": False,
                              "source_declared_status": law.get("status")},
            "composition": {"seam": seam, "consumer_policy": "Codex2 evaluator used only through archived closed AST; unknown stays unknown"},
        }
