"""Source-independent bounded Reverse using target bytes plus a serialized residual.

The digest detects accidental or stale edits; it is deliberately not described
as an authenticator. The residual contains the complete ordered parameter
records and therefore is not a compression of the source structure.
"""
from __future__ import annotations

import copy
import hashlib
import json
from typing import Any, Callable

from jsonschema import Draft202012Validator


CONTRACT_ID = "OBSIDIA_ORDERED_SIGNATURE_CARDINALITY_RESIDUAL_V1"
RESIDUAL_SCHEMA = "IR_EXPLICIT_RESIDUAL_CONTRACT_V1"


class ResidualReverseError(ValueError):
    def __init__(self, code: str, message: str = "") -> None:
        super().__init__(message or code)
        self.code = code


def canonical_json(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


class CardinalityResidualReverse:
    """One reusable encoder/decoder seam; no source is retained by this object."""

    def __init__(self, *, encode_unsigned: Callable[..., bytes], decode_unsigned: Callable[..., int],
                 schema: dict[str, Any]) -> None:
        self._encode_unsigned = encode_unsigned
        self._decode_unsigned = decode_unsigned
        self._schema = copy.deepcopy(schema)
        self._schema_digest = hashlib.sha256(canonical_json(schema)).hexdigest()
        self._validator = Draft202012Validator(self._schema)

    def forward(self, source: dict[str, Any]) -> tuple[bytes, bytes, dict[str, Any]]:
        errors = list(self._validator.iter_errors(source))
        if errors:
            raise ResidualReverseError("SOURCE_SCHEMA_REFUSED", str(errors[0].message))
        parameters = source.get("parameters")
        if not isinstance(parameters, list):
            raise ResidualReverseError("SOURCE_PARAMETERS_NOT_A_LIST")

        target = self._encode_unsigned(len(parameters), width=16, byteorder="little")
        payload = {
            "schema": RESIDUAL_SCHEMA,
            "contract_id": CONTRACT_ID,
            "source_schema_sha256": self._schema_digest,
            "declared_cardinality": len(parameters),
            "ordered_records": [
                {"ordinal": index, "record": copy.deepcopy(record)}
                for index, record in enumerate(parameters)
            ],
        }
        envelope = {"payload": payload,
                    "payload_sha256": hashlib.sha256(canonical_json(payload)).hexdigest(),
                    "digest_role": "UNKEYED_INTEGRITY_ONLY_NOT_AUTHENTICITY"}
        residual = canonical_json(envelope)
        evidence = {
            "source_sha256": hashlib.sha256(canonical_json(source)).hexdigest(),
            "target_sha256": hashlib.sha256(target).hexdigest(),
            "residual_sha256": hashlib.sha256(residual).hexdigest(),
            "source_copy_retained": False,
            "residual_contains_complete_ordered_records": True,
            "residual_is_compression": False,
        }
        return target, residual, evidence

    def reverse(self, target: bytes, residual: bytes) -> dict[str, Any]:
        """Reconstruct using only encoded target bytes and residual bytes."""
        if not isinstance(target, bytes) or not target:
            raise ResidualReverseError("TARGET_BYTES_REQUIRED")
        if not isinstance(residual, bytes) or not residual:
            raise ResidualReverseError("RESIDUAL_REQUIRED")
        try:
            decoded_cardinality = self._decode_unsigned(target, width=16, byteorder="little")
        except Exception as exc:
            raise ResidualReverseError("TARGET_CODEC_REFUSED", str(exc)) from exc
        try:
            envelope = json.loads(residual.decode("utf-8"))
        except Exception as exc:
            raise ResidualReverseError("RESIDUAL_JSON_INVALID", str(exc)) from exc
        if not isinstance(envelope, dict) or set(envelope) != {"payload", "payload_sha256", "digest_role"}:
            raise ResidualReverseError("RESIDUAL_ENVELOPE_INVALID")
        if envelope["digest_role"] != "UNKEYED_INTEGRITY_ONLY_NOT_AUTHENTICITY":
            raise ResidualReverseError("RESIDUAL_DIGEST_ROLE_UNSUPPORTED")
        payload = envelope["payload"]
        if not isinstance(payload, dict):
            raise ResidualReverseError("RESIDUAL_PAYLOAD_INVALID")
        actual = hashlib.sha256(canonical_json(payload)).hexdigest()
        if envelope["payload_sha256"] != actual:
            raise ResidualReverseError("RESIDUAL_DIGEST_MISMATCH")
        if payload.get("schema") != RESIDUAL_SCHEMA or payload.get("contract_id") != CONTRACT_ID:
            raise ResidualReverseError("RESIDUAL_CONTRACT_UNSUPPORTED")
        if payload.get("source_schema_sha256") != self._schema_digest:
            raise ResidualReverseError("RESIDUAL_SCHEMA_INCOMPATIBLE")
        records = payload.get("ordered_records")
        if not isinstance(records, list):
            raise ResidualReverseError("RESIDUAL_RECORDS_INVALID")
        declared_cardinality = payload.get("declared_cardinality")
        if type(declared_cardinality) is not int:
            raise ResidualReverseError("RESIDUAL_CARDINALITY_TYPE_INVALID")
        if type(decoded_cardinality) is not int:
            raise ResidualReverseError("TARGET_CARDINALITY_TYPE_INVALID")
        if declared_cardinality != decoded_cardinality or len(records) != decoded_cardinality:
            raise ResidualReverseError("TARGET_RESIDUAL_CARDINALITY_MISMATCH")

        parameters = []
        for expected_ordinal, entry in enumerate(records):
            if not isinstance(entry, dict) or set(entry) != {"ordinal", "record"}:
                raise ResidualReverseError("RESIDUAL_RECORD_ENTRY_INVALID")
            if type(entry["ordinal"]) is not int:
                raise ResidualReverseError("RESIDUAL_ORDINAL_TYPE_INVALID")
            if entry["ordinal"] != expected_ordinal:
                raise ResidualReverseError("RESIDUAL_ORDER_MISMATCH")
            parameters.append(copy.deepcopy(entry["record"]))
        reconstructed = {"parameters": parameters}
        errors = list(self._validator.iter_errors(reconstructed))
        if errors:
            raise ResidualReverseError("RESIDUAL_ITEM_SCHEMA_REFUSED", str(errors[0].message))
        return reconstructed

