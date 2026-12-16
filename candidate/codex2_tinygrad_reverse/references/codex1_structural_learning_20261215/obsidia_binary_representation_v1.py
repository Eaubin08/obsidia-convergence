"""Bounded binary representation profiles for mathematical IR research.

This module exposes explicit codecs and composition evidence.  It is not a
universal binary interpreter: interpretation always names a type/profile.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import math
import re
import struct
from typing import Any, Callable


class BinaryRepresentationError(ValueError):
    pass


@dataclass(frozen=True)
class RepresentationProfile:
    profile_id: str
    family: str
    representation: str
    parameters: tuple[tuple[str, str], ...]
    source: str


@dataclass(frozen=True)
class CodecResult:
    profile_id: str
    direction: str
    value: Any
    encoded_hex: str | None
    source_sha256: str
    result_sha256: str
    status: str
    fidelity: str
    losses: tuple[str, ...]
    constraints: tuple[str, ...]


_INT_FORMATS = {
    (8, False): "B", (8, True): "b", (16, False): "H", (16, True): "h",
    (32, False): "I", (32, True): "i", (64, False): "Q", (64, True): "q",
}
_FLOAT_FORMATS = {32: "f", 64: "d"}


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def encode_unsigned_bits(value: int, width: int) -> tuple[bool, ...]:
    """Return low-to-high bits for a bounded unsigned integer profile."""
    if type(value) is not int or type(width) is not int or width <= 0 or not 0 <= value < (1 << width):
        raise BinaryRepresentationError("UNSIGNED_BIT_PROFILE_RANGE_INVALID")
    return tuple(bool((value >> index) & 1) for index in range(width))


def decode_unsigned_bits(bits: tuple[bool, ...]) -> int:
    if type(bits) is not tuple or not bits or any(type(bit) is not bool for bit in bits):
        raise BinaryRepresentationError("UNSIGNED_BIT_SEQUENCE_INVALID")
    return sum((1 << index) for index, bit in enumerate(bits) if bit)


def pack_lsb_bits_to_octets(bits: tuple[bool, ...]) -> bytes:
    if type(bits) is not tuple or not bits or len(bits) % 8 or any(type(bit) is not bool for bit in bits):
        raise BinaryRepresentationError("OCTET_PACKING_REQUIRES_MULTIPLE_OF_EIGHT_BITS")
    return bytes(sum((1 << offset) for offset, bit in enumerate(bits[start:start + 8]) if bit)
                 for start in range(0, len(bits), 8))


def integer_profile(width: int, *, signed: bool, byteorder: str) -> RepresentationProfile:
    if (width, signed) not in _INT_FORMATS or byteorder not in {"little", "big"}:
        raise BinaryRepresentationError("INTEGER_PROFILE_UNSUPPORTED")
    return RepresentationProfile(f"integer-{('i' if signed else 'u')}{width}-{byteorder}", "INTEGER",
                                 "OCTETS", (("width_bits", str(width)), ("signed", str(signed).lower()),
                                            ("byteorder", byteorder)), "python.struct/documented-profile")


def encode_integer(value: int, width: int, *, signed: bool, byteorder: str) -> CodecResult:
    profile = integer_profile(width, signed=signed, byteorder=byteorder)
    if type(value) is not int:
        raise BinaryRepresentationError("INTEGER_INPUT_TYPE_INVALID")
    minimum = -(1 << (width - 1)) if signed else 0
    maximum = (1 << (width - (1 if signed else 0))) - 1
    if not minimum <= value <= maximum:
        raise BinaryRepresentationError("INTEGER_OUT_OF_PROFILE_RANGE")
    raw = value.to_bytes(width // 8, byteorder, signed=signed)
    decoded = int.from_bytes(raw, byteorder, signed=signed)
    if decoded != value:
        raise BinaryRepresentationError("INTEGER_ROUNDTRIP_INVARIANT_FAILED")
    return CodecResult(profile.profile_id, "VALUE_TO_BINARY", value, raw.hex(), _digest(str(value).encode()),
                       _digest(raw), "PROFILE_QUALIFIED", "BINARY_EXACT_AND_VALUE_EXACT", (),
                       (f"width={width}", f"signed={signed}", f"byteorder={byteorder}"))


def decode_integer(raw: bytes, width: int, *, signed: bool, byteorder: str) -> CodecResult:
    profile = integer_profile(width, signed=signed, byteorder=byteorder)
    if type(raw) is not bytes or len(raw) != width // 8:
        raise BinaryRepresentationError("INTEGER_BINARY_WIDTH_MISMATCH")
    value = int.from_bytes(raw, byteorder, signed=signed)
    canonical = value.to_bytes(width // 8, byteorder, signed=signed)
    if canonical != raw:
        raise BinaryRepresentationError("INTEGER_NONCANONICAL_BINARY")
    return CodecResult(profile.profile_id, "BINARY_TO_VALUE", value, raw.hex(), _digest(raw),
                       _digest(str(value).encode()), "PROFILE_QUALIFIED", "BINARY_EXACT_AND_VALUE_EXACT", (),
                       (f"width={width}", f"signed={signed}", f"byteorder={byteorder}"))


def encode_float(value: float, width: int, *, byteorder: str) -> CodecResult:
    if type(value) not in {float, int} or byteorder not in {"little", "big"} or width not in _FLOAT_FORMATS:
        raise BinaryRepresentationError("FLOAT_PROFILE_OR_INPUT_INVALID")
    # Hash and classify the caller's value before any potentially lossy cast.
    # Python float is binary64; int -> float may already round before struct.pack.
    source_kind = "INTEGER" if type(value) is int else "PYTHON_BINARY64"
    if type(value) is int:
        magnitude = abs(value)
        magnitude_bytes = magnitude.to_bytes(max(1, (magnitude.bit_length() + 7) // 8), "big")
        source_descriptor = {"kind": source_kind, "sign": -1 if value < 0 else 1,
                             "magnitude_hex": magnitude_bytes.hex()}
    else:
        source_descriptor = {"kind": source_kind, "value_hex": value.hex()}
    source_digest = _digest(json.dumps(source_descriptor, sort_keys=True,
                                       separators=(",", ":")).encode("ascii"))
    losses: list[str] = []
    try:
        numeric = float(value)
    except OverflowError as exc:
        raise BinaryRepresentationError("FLOAT_SOURCE_TO_BINARY64_OVERFLOW") from exc
    if not math.isfinite(numeric):
        raise BinaryRepresentationError("FLOAT_SOURCE_TO_BINARY64_NONFINITE")
    if type(value) is int and int(numeric) != value:
        losses.append("INTEGER_ROUNDED_DURING_SOURCE_TO_BINARY64_CONVERSION")
    prefix = "<" if byteorder == "little" else ">"
    try:
        raw = struct.pack(prefix + _FLOAT_FORMATS[width], numeric)
        decoded = struct.unpack(prefix + _FLOAT_FORMATS[width], raw)[0]
    except (OverflowError, struct.error) as exc:
        raise BinaryRepresentationError("FLOAT_OUT_OF_PROFILE_RANGE") from exc
    exact_value = decoded == numeric and (numeric != 0.0 or math.copysign(1.0, decoded) == math.copysign(1.0, numeric))
    if not exact_value:
        losses.append("SOURCE_VALUE_ROUNDED_TO_TARGET_IEEE_WIDTH")
    profile = f"ieee754-binary{width}-{byteorder}"
    fidelity = "BINARY_ENCODING_EXACT" if not losses else "ROUNDED_VALUE"
    return CodecResult(profile, "VALUE_TO_BINARY", decoded, raw.hex(), source_digest,
                       _digest(raw), "PROFILE_QUALIFIED", fidelity, tuple(losses),
                       ("finite-values-only", f"width={width}", f"byteorder={byteorder}",
                        f"source_kind={source_kind}", "source_digest=typed-preconversion-value",
                        f"intermediate_binary64={'exact' if not any('SOURCE_TO_BINARY64' in x for x in losses) else 'rounded'}"))


def decode_float(raw: bytes, width: int, *, byteorder: str) -> CodecResult:
    if type(raw) is not bytes or byteorder not in {"little", "big"} or width not in _FLOAT_FORMATS or len(raw) != width // 8:
        raise BinaryRepresentationError("FLOAT_BINARY_PROFILE_INVALID")
    prefix = "<" if byteorder == "little" else ">"
    value = struct.unpack(prefix + _FLOAT_FORMATS[width], raw)[0]
    if not math.isfinite(value):
        raise BinaryRepresentationError("FLOAT_NONFINITE_OUTSIDE_QUALIFIED_PROFILE")
    canonical = struct.pack(prefix + _FLOAT_FORMATS[width], value)
    if canonical != raw:
        raise BinaryRepresentationError("FLOAT_BINARY_NOT_CANONICALLY_REENCODABLE")
    return CodecResult(f"ieee754-binary{width}-{byteorder}", "BINARY_TO_VALUE", value, raw.hex(), _digest(raw),
                       _digest(repr(value).encode()), "PROFILE_QUALIFIED", "BINARY_EXACT", (),
                       ("finite-values-only", f"width={width}", f"byteorder={byteorder}"))


def encode_text(value: str, *, encoding: str = "utf-8") -> CodecResult:
    if type(value) is not str:
        raise BinaryRepresentationError("TEXT_INPUT_TYPE_INVALID")
    try:
        raw = value.encode(encoding, errors="strict")
        decoded = raw.decode(encoding, errors="strict")
    except (UnicodeError, LookupError) as exc:
        raise BinaryRepresentationError("TEXT_ENCODING_REJECTED") from exc
    if decoded != value:
        raise BinaryRepresentationError("TEXT_ROUNDTRIP_INVARIANT_FAILED")
    profile = f"text-{encoding}-strict"
    return CodecResult(profile, "VALUE_TO_BINARY", decoded, raw.hex(), _digest(value.encode("utf-8")),
                       _digest(raw), "PROFILE_QUALIFIED", "TEXT_AND_BINARY_EXACT", (),
                       (f"encoding={encoding}", "error_policy=strict", "normalization=none"))


def decode_text(raw: bytes, *, encoding: str = "utf-8") -> CodecResult:
    if type(raw) is not bytes:
        raise BinaryRepresentationError("TEXT_BINARY_INPUT_INVALID")
    try:
        value = raw.decode(encoding, errors="strict")
        rebuilt = value.encode(encoding, errors="strict")
    except (UnicodeError, LookupError) as exc:
        raise BinaryRepresentationError("TEXT_DECODING_REJECTED") from exc
    if rebuilt != raw:
        raise BinaryRepresentationError("TEXT_BINARY_NOT_CANONICALLY_REENCODABLE")
    return CodecResult(f"text-{encoding}-strict", "BINARY_TO_VALUE", value, raw.hex(), _digest(raw),
                       _digest(value.encode("utf-8")), "PROFILE_QUALIFIED", "TEXT_AND_BINARY_EXACT", (),
                       (f"encoding={encoding}", "error_policy=strict", "normalization=none"))


@dataclass(frozen=True)
class TransformationLaw:
    law_id: str
    source_space: str
    target_space: str
    preconditions: tuple[str, ...]
    postconditions: tuple[str, ...]
    invariants: tuple[str, ...]
    losses: tuple[str, ...]
    inverse_law_id: str | None
    evidence_origin: str
    evidence_ref: str
    qualification: str


@dataclass(frozen=True)
class ComposedLaw:
    source_space: str
    target_space: str
    steps: tuple[str, ...]
    preconditions: tuple[str, ...]
    postconditions: tuple[str, ...]
    invariants: tuple[str, ...]
    losses: tuple[str, ...]
    evidence_refs: tuple[str, ...]
    status: str
    seam_obligations: tuple[str, ...] = ()
    contradictions: tuple[str, ...] = ()
    profile_evidence_digests: tuple[str, ...] = ()
    declared_qualifications: tuple[str, ...] = ()


class TransformationLawRegistry:
    """Small candidate catalog; knowledge is explicit and provenance-bearing."""
    def __init__(self) -> None:
        self._laws: dict[str, TransformationLaw] = {}
        self._profile_checks: dict[str, tuple[str, str]] = {}

    def register(self, law: TransformationLaw) -> None:
        if not law.law_id.strip() or law.law_id in self._laws:
            raise BinaryRepresentationError("LAW_ID_EMPTY_OR_DUPLICATE")
        if not law.source_space.strip() or not law.target_space.strip() or not law.evidence_ref.strip():
            raise BinaryRepresentationError("LAW_CONTRACT_OR_EVIDENCE_MISSING")
        if not law.evidence_ref.partition(":")[0] in {
                "contract", "source", "fixture", "sha256", "hypothesis"} or ":" not in law.evidence_ref:
            raise BinaryRepresentationError("LAW_EVIDENCE_REFERENCE_KIND_UNDECLARED")
        if law.evidence_origin not in {"NATIVE_CONTRACT", "SOURCE_CODE", "EMPIRICAL_PROFILE", "DERIVED_COMPOSITION", "HYPOTHESIS"}:
            raise BinaryRepresentationError("LAW_EVIDENCE_ORIGIN_INVALID")
        if law.qualification not in {"DETECTED", "AVAILABLE", "TESTED", "PROFILE_QUALIFIED", "CANDIDATE", "REFUSED"}:
            raise BinaryRepresentationError("LAW_QUALIFICATION_INVALID")
        self._laws[law.law_id] = law

    def get(self, law_id: str) -> TransformationLaw:
        try:
            return self._laws[law_id]
        except KeyError as exc:
            raise BinaryRepresentationError("LAW_NOT_REGISTERED") from exc

    def qualify_profile(self, law_id: str, *, profile_id: str, case_manifest: Any,
                        verifier: Callable[[], bool]) -> str:
        """Run a bounded profile verifier and retain a content-addressed receipt.

        A law's `qualification` field is only a declaration. It cannot qualify
        a profile without this execution record. The digest binds the declared
        case manifest, not an external attestation or universal correctness.
        """
        law = self.get(law_id)
        if (type(profile_id) is not str or not profile_id.strip()
                or not callable(verifier)):
            raise BinaryRepresentationError("PROFILE_QUALIFICATION_REQUEST_INVALID")
        manifest_sha = canonical_json_sha256(case_manifest)
        try:
            passed = verifier()
        except Exception as exc:
            raise BinaryRepresentationError("PROFILE_CHECK_EXECUTION_FAILED") from exc
        if passed is not True:
            raise BinaryRepresentationError("PROFILE_CHECK_NOT_PASSED")
        receipt = canonical_json_sha256({"law_id": law_id, "profile_id": profile_id,
                                         "case_manifest_sha256": manifest_sha,
                                         "declared_evidence_ref": law.evidence_ref,
                                         "run": "LOCAL_VERIFIER_RETURNED_TRUE"})
        self._profile_checks[law_id] = (profile_id, receipt)
        return receipt

    def compose(self, law_ids: tuple[str, ...]) -> ComposedLaw:
        if not law_ids:
            raise BinaryRepresentationError("EMPTY_COMPOSITION")
        laws = [self.get(law_id) for law_id in law_ids]
        seams: list[str] = []
        contradictions: list[str] = []
        for left, right in zip(laws, laws[1:]):
            if left.target_space != right.source_space:
                raise BinaryRepresentationError("TRANSFORMATION_CONTRACT_DISCONTINUITY")
            for requirement in right.preconditions:
                outcome = _seam_predicate_outcome(left.postconditions, requirement)
                if outcome == "ENTAILED_BY_EXACT_CONTRACT_ATOM":
                    continue
                if outcome.startswith("CONTRADICTED:"):
                    contradictions.append(f"{right.law_id}:{requirement}:{outcome.partition(':')[2]}")
                else:
                    seams.append(f"OPEN:{right.law_id}:{requirement}")
        # Conditions without explicit predicate semantics remain open. A matching
        # representation-space label alone is only nominal compatibility.
        preconditions = tuple(dict.fromkeys(laws[0].preconditions + tuple(seams)))
        invariants = tuple(sorted(set.intersection(*(set(law.invariants) for law in laws)))) if laws else ()
        losses = tuple(dict.fromkeys(loss for law in laws for loss in law.losses))
        checked = all(law.law_id in self._profile_checks for law in laws)
        receipts = tuple(self._profile_checks[law.law_id][1] for law in laws if law.law_id in self._profile_checks)
        if contradictions:
            status = "COMPOSITION_REFUSED_PRECONDITION_CONTRADICTION"
        elif seams:
            status = "COMPOSITION_CANDIDATE_PRECONDITION_UNKNOWN"
        elif checked:
            status = "COMPOSITION_PROFILE_TESTED"
        else:
            status = "COMPOSITION_CANDIDATE_NOT_REPLAYED"
        return ComposedLaw(laws[0].source_space, laws[-1].target_space, tuple(law.law_id for law in laws),
                           tuple(laws[0].preconditions) + tuple(seams), laws[-1].postconditions, invariants, losses,
                           tuple(law.evidence_ref for law in laws),
                           status, tuple(seams), tuple(contradictions), receipts,
                           tuple(law.qualification for law in laws))


_PREDICATE_EQUALITY = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_.]*)\s*==?\s*(.*?)\s*$")


def _seam_predicate_outcome(postconditions: tuple[str, ...], requirement: str) -> str:
    target = _PREDICATE_EQUALITY.fullmatch(requirement)
    if target is None:
        return "OPEN_PREDICATE_LANGUAGE_UNSUPPORTED"
    # Textual equality is usable only inside the recognized literal-equality
    # fragment. Identical opaque predicate strings are not parsed semantics.
    if requirement in postconditions:
        return "ENTAILED_BY_EXACT_CONTRACT_ATOM"
    target_name, target_value = target.groups()
    for postcondition in postconditions:
        source = _PREDICATE_EQUALITY.fullmatch(postcondition)
        if source is not None and source.group(1) == target_name:
            if source.group(2) != target_value:
                return "CONTRADICTED:" + postcondition
    return "OPEN_NO_POSTCONDITION_ENTAILMENT"


def canonical_json_sha256(value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
    return hashlib.sha256(encoded).hexdigest()


__all__ = ["BinaryRepresentationError", "CodecResult", "ComposedLaw", "RepresentationProfile",
           "TransformationLaw", "TransformationLawRegistry", "canonical_json_sha256", "decode_float",
           "decode_integer", "decode_text", "decode_unsigned_bits", "encode_float", "encode_integer",
           "encode_text", "encode_unsigned_bits", "integer_profile", "pack_lsb_bits_to_octets"]
