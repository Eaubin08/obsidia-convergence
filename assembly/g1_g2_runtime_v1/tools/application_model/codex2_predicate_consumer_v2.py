"""Read-only adapter that executes predicate ASTs through the audited Codex2 engine."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import zipfile
from typing import Any

ARCHIVE = Path(os.environ.get("CODEX2_MATHEMATICAL_PACK",
    str(Path.home() / "Downloads" / "P1_TRANSLATOR_CODEX2_MASSIVE_INDUSTRIAL_LAW_ACQUISITION_20261215.zip")))
EXPECTED_SHA256 = "f3f75bc69b3fd72ba28b5967b4f9f88d438ff007a07759891677e27f290f19af"
ENGINE_MEMBER = "codex2_tinygrad_reverse/obsidia_codex2/binary_representation.py"
ENVELOPE_MEMBER = "codex2_tinygrad_reverse/obsidia_codex2/common_knowledge_interop.py"


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError("CODEX2_MODULE_LOAD_FAILED:" + name)
    module = importlib.util.module_from_spec(spec)
    # dataclasses resolves annotations through sys.modules during decoration.
    import sys
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def load_verified_engines(archive: Path = ARCHIVE):
    data = archive.read_bytes()
    digest = _sha(data)
    if digest != EXPECTED_SHA256:
        raise RuntimeError("CODEX2_ARCHIVE_SHA256_MISMATCH")
    temp = tempfile.TemporaryDirectory(prefix="obsidia-codex2-readonly-")
    root = Path(temp.name)
    with zipfile.ZipFile(archive, "r") as zipped:
        if zipped.testzip() is not None:
            temp.cleanup()
            raise RuntimeError("CODEX2_ARCHIVE_CRC_FAILURE")
        for member in (ENGINE_MEMBER, ENVELOPE_MEMBER):
            output = root / Path(member).name
            output.write_bytes(zipped.read(member))
    binary = _load_module(root / "binary_representation.py", "_obsidia_codex2_binary_verified")
    interop = _load_module(root / "common_knowledge_interop.py", "_obsidia_codex2_interop_verified")
    return temp, binary, interop, digest


def predicate_from_ast(binary: Any, node: Any):
    """Deserialize only the archived engine's explicit, closed AST envelope."""
    predicate_ops = {"eq", "ne", "lt", "le", "gt", "ge", "type_is", "width_is",
                     "cardinality_is", "dimension_is", "relation_exists", "and", "or", "not", "implies"}
    expr_ops = {"var", "literal"}
    if type(node) is not dict or set(node) != {"op", "args"} or type(node["op"]) is not str or type(node["args"]) is not list:
        raise ValueError("CLOSED_AST_NODE_INVALID")
    op = node["op"]
    args = []
    for arg in node["args"]:
        if type(arg) is dict:
            args.append(predicate_from_ast(binary, arg))
        elif type(arg) in (str, int, bool):
            args.append(arg)
        else:
            raise ValueError("CLOSED_AST_ARGUMENT_INVALID")
    if op in expr_ops:
        return binary.Expr(op, tuple(args))
    if op in predicate_ops:
        return binary.Predicate(op, tuple(args))
    raise ValueError("CLOSED_AST_OPERATOR_UNSUPPORTED")


def run_profile() -> dict[str, Any]:
    temp, binary, interop, digest = load_verified_engines()
    try:
        ast_eq_length = {"op": "eq", "args": [
            {"op": "var", "args": ["length"]}, {"op": "literal", "args": [1]}]}
        predicate = predicate_from_ast(binary, ast_eq_length)
        one = binary.evaluate(predicate, {"data": b"\x05"})
        two = binary.evaluate(predicate, {"data": b"\x05\x06"})

        interval = (
            binary.pred("ge", binary.var("value"), binary.lit(2)),
            binary.pred("le", binary.var("value"), binary.lit(1)),
        )
        interval_status = binary.domain_satisfiability(interval)
        cardinality = binary.evaluate(binary.pred("cardinality_is", "value", 2), {"value": ["x", "y"]})
        relation_known = binary.evaluate(binary.pred("relation_exists", "parent_of", "confirmed"),
                                          {"relations": ["parent_of"]})
        unsupported_satisfiability = binary.domain_satisfiability((binary.pred("cardinality_is", "value", 2),))
        unknown_variable_result = binary.evaluate(
            binary.Predicate("eq", (binary.Expr("var", ("not_allowed",)), binary.Expr("literal", (1,)))),
            {"not_allowed": 1})

        envelope = {
            "schema": interop.SCHEMA, "canonical": False,
            "identity": {"source_system": "Codex2", "source_specific_id": "bounded-predicate-profile",
                         "record_sha256": digest},
            "source_representation": {"native_id": "dbus-body-u8", "family": "D-Bus", "type_descriptor": {"type": "ay"}, "scope": "lab bytes"},
            "target_representation": {"native_id": "ir-candidate", "family": "IR", "type_descriptor": {"primitive": "VALUE"}, "scope": "candidate only"},
            "preconditions": [{"variant": "codex2_predicate_ast", "value": ast_eq_length}],
            "postconditions": [], "invariants": [], "losses": [],
            "provenance": {"origin": "verified Codex2 archive; AST supplied to archived evaluator"},
            "qualification": {"state": "UNKNOWN", "evidence_digest": digest,
                              "evidence_digest_is_authenticity": False},
            "composition": {"seam": "OPEN", "route": "predicate-only; no transformation authorization"},
        }
        interop.validate_common_envelope(envelope)
        results = {
            "archive_sha256": digest, "archive_crc": "PASS", "source_loaded_from_verified_archive": True,
            "codex2_engine_reused_without_reimplementation": True,
            "length_equals_one": {"one_byte": one.value, "two_bytes": two.value},
            "integer_interval_ge_2_and_le_1": interval_status.value,
            "cardinality_is_two": cardinality.value,
            "relation_exists_in_observed_set": relation_known.value,
            "satisfiability_outside_interval_fragment": unsupported_satisfiability.value,
            "invalid_or_unsupported_variable": unknown_variable_result.value,
            "common_envelope_validation": "PASS",
            "envelope_qualification_preserved": envelope["qualification"]["state"],
            "envelope_composition_preserved": envelope["composition"]["seam"],
            "safety": {"eval_exec_used": False, "bus_messages_sent": False,
                       "native_application_methods_invoked": False, "worktree_modified": False},
            "scope": "bounded reuse of exact archived Codex2 predicate evaluator and envelope validator; UNKNOWN remains UNKNOWN",
        }
        if (one.value != "TRUE" or two.value != "FALSE" or interval_status.value != "UNSATISFIABLE"
                or cardinality.value != "TRUE" or relation_known.value != "TRUE"
                or unsupported_satisfiability.value != "UNKNOWN" or unknown_variable_result.value != "UNKNOWN"):
            raise RuntimeError("CODEX2_PREDICATE_INTEROP_PROFILE_MISMATCH")
        return results
    finally:
        temp.cleanup()


if __name__ == "__main__":
    print(json.dumps(run_profile(), ensure_ascii=False, indent=2, sort_keys=True))
