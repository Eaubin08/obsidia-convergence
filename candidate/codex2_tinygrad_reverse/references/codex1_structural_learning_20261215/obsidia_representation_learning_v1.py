"""Bounded, auditable learning-by-profile demo for representation laws.

The module records explicit rules extracted from standard-library interfaces,
then tests and composes them. It does not infer a universal law from examples.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from obsidia_binary_representation_v1 import (
    BinaryRepresentationError, TransformationLaw, TransformationLawRegistry,
    decode_integer, decode_text, encode_integer, encode_text,
)


@dataclass(frozen=True)
class RuleEvidence:
    evidence_id: str
    origin: str
    reference: str
    profile: str
    examples_checked: int
    counterexamples_checked: int
    result: str
    limits: tuple[str, ...]


def build_profile_registry() -> TransformationLawRegistry:
    registry = TransformationLawRegistry()
    registry.register(TransformationLaw(
        "python-i32le-encode", "VALUE:SIGNED_I32", "BINARY:OCTETS_4_LE",
        ("input is an exact int", "-2^31 <= value < 2^31"),
        ("bytes.length==4", "byteorder==little", "signed==true"), ("integer value",), (), "python-i32le-decode",
        "NATIVE_CONTRACT", "contract:python:int.to_bytes(signed=True,byteorder=little)", "PROFILE_QUALIFIED"))
    registry.register(TransformationLaw(
        "python-i32le-decode", "BINARY:OCTETS_4_LE", "VALUE:SIGNED_I32",
        ("bytes.length==4", "byteorder==little", "signed==true"), ("value in signed 32-bit domain",), ("all input octets",), (),
        "python-i32le-encode", "NATIVE_CONTRACT", "contract:python:int.from_bytes(signed=True,byteorder=little)", "PROFILE_QUALIFIED"))
    registry.register(TransformationLaw(
        "python-utf8-encode-strict", "VALUE:UNICODE_SCALAR_SEQUENCE", "BINARY:UTF8_OCTETS",
        ("input is a Python str", "contains no unpaired surrogate"), ("bytes.valid_utf8==true",),
        ("Unicode scalar sequence",), (), "python-utf8-decode-strict", "NATIVE_CONTRACT",
        "contract:python:str.encode(utf-8,errors=strict)", "PROFILE_QUALIFIED"))
    registry.register(TransformationLaw(
        "python-utf8-decode-strict", "BINARY:UTF8_OCTETS", "VALUE:UNICODE_SCALAR_SEQUENCE",
        ("bytes.valid_utf8==true",), ("strictly decoded Unicode scalar sequence",), ("UTF-8 octets",), (),
        "python-utf8-encode-strict", "NATIVE_CONTRACT", "contract:python:bytes.decode(utf-8,errors=strict)",
        "PROFILE_QUALIFIED"))
    return registry


def run_learning_demonstrator() -> dict[str, Any]:
    registry = build_profile_registry()
    integer_vectors = (-2147483648, -1, 0, 1, 2147483647)
    integer_ok = []
    for value in integer_vectors:
        encoded = encode_integer(value, 32, signed=True, byteorder="little")
        raw = bytes.fromhex(encoded.encoded_hex or "")
        decoded = decode_integer(raw, 32, signed=True, byteorder="little")
        integer_ok.append(decoded.value == value and len(raw) == 4)
    text_vectors = ("", "Obsidia", "é", "🙂", "A\0B")
    text_ok = []
    for value in text_vectors:
        encoded = encode_text(value)
        decoded = decode_text(bytes.fromhex(encoded.encoded_hex or ""))
        text_ok.append(decoded.value == value)
    counterexamples = []
    for invalid in (-(1 << 31) - 1, 1 << 31):
        try:
            encode_integer(invalid, 32, signed=True, byteorder="little")
        except BinaryRepresentationError as exc:
            counterexamples.append({"input": invalid, "rejected_as": str(exc)})
    try:
        encode_text("\ud800")
    except BinaryRepresentationError as exc:
        counterexamples.append({"input": "unpaired-surrogate", "rejected_as": str(exc)})
    integer_manifest = {"profile": "signed-i32-little-endian", "values": list(integer_vectors), "byteorder": "little"}
    text_manifest = {"profile": "strict-utf8", "values": list(text_vectors), "errors": "strict"}

    def integer_encode_checks() -> bool:
        return all(bytes.fromhex(encode_integer(value, 32, signed=True, byteorder="little").encoded_hex or "")
                   == value.to_bytes(4, "little", signed=True) for value in integer_vectors)

    def integer_decode_checks() -> bool:
        return all(decode_integer(value.to_bytes(4, "little", signed=True), 32, signed=True,
                                  byteorder="little").value == value for value in integer_vectors)

    def text_encode_checks() -> bool:
        return all(bytes.fromhex(encode_text(value).encoded_hex or "") == value.encode("utf-8", "strict")
                   for value in text_vectors)

    def text_decode_checks() -> bool:
        return all(decode_text(value.encode("utf-8", "strict")).value == value for value in text_vectors)

    for law_id, profile_id, manifest, check in (
            ("python-i32le-encode", "signed-i32-little-endian", integer_manifest, integer_encode_checks),
            ("python-i32le-decode", "signed-i32-little-endian", integer_manifest, integer_decode_checks),
            ("python-utf8-encode-strict", "strict-utf8", text_manifest, text_encode_checks),
            ("python-utf8-decode-strict", "strict-utf8", text_manifest, text_decode_checks)):
        registry.qualify_profile(law_id, profile_id=profile_id, case_manifest=manifest, verifier=check)
    integer_path = registry.compose(("python-i32le-encode", "python-i32le-decode"))
    utf8_path = registry.compose(("python-utf8-encode-strict", "python-utf8-decode-strict"))
    evidence = [
        RuleEvidence("RLEARN-I32LE-001", "NATIVE_CONTRACT", "Python int.to_bytes/from_bytes", "signed-i32-le",
                     len(integer_vectors), 2, "EXAMPLES_AND_BOUNDARIES_PASS", ("finite tested vector set",)),
        RuleEvidence("RLEARN-UTF8-001", "NATIVE_CONTRACT", "Python str/bytes strict UTF-8 codecs", "utf8-strict",
                     len(text_vectors), 1, "EXAMPLES_AND_INVALID_SURROGATE_PASS", ("Unicode normalization is not performed",)),
    ]
    return {
        "schema": "P1_IR_STRUCTURAL_LEARNING_DEMONSTRATOR_V1",
        "status": "BOUNDED_RULE_REUSE_DEMONSTRATED" if all(integer_ok + text_ok) and len(counterexamples) == 3 else "FAILED",
        "learning_mode": "CONTRACT_EXTRACTED_AND_PROFILE_TESTED_NOT_AUTONOMOUS_INFERENCE",
        "rules": [asdict(item) for item in evidence],
        "qualified_profiles": ["signed-i32-little-endian", "strict-utf8"],
        "reused_compositions": [asdict(integer_path), asdict(utf8_path)],
        "positive_example_counts": {"signed_i32": len(integer_vectors), "utf8": len(text_vectors)},
        "counterexamples": counterexamples,
        "all_positive_examples_passed": all(integer_ok + text_ok),
        "all_counterexamples_rejected": len(counterexamples) == 3,
        "universal_law_claimed": False,
        "runtime_behavior_claimed": False,
        "evidence_authenticity_independently_attested": False,
    }


__all__ = ["RuleEvidence", "build_profile_registry", "run_learning_demonstrator"]
