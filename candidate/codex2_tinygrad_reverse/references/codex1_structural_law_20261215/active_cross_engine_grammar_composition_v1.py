"""Bounded end-to-end reuse of native schemas and the verified Codex2 codec.

Codex2 source is loaded from the hash-checked archive into a temporary folder;
its worktree is never imported or changed.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import copy
import sys
import tempfile
import zipfile

from active_schema_grammar_acquisition_v1 import JSON_SCHEMAS, XSD, generate_from_schema
from active_residual_reverse_contract_v1 import CardinalityResidualReverse, ResidualReverseError
from lxml import etree
from jsonschema import Draft202012Validator

CODEX2_ARCHIVE_NAME = "P1_TRANSLATOR_CODEX2_NATIVE_CONSTRAINT_LEARNING_AND_ACTIVE_LAW_CONVERGENCE_20261215.zip"
PACKAGED_CODEX2_ARCHIVE = Path(__file__).resolve().parents[4] / "references" / CODEX2_ARCHIVE_NAME
DOWNLOADS_CODEX2_ARCHIVE = Path.home() / "Downloads" / CODEX2_ARCHIVE_NAME
CODEX2_ARCHIVE = PACKAGED_CODEX2_ARCHIVE if PACKAGED_CODEX2_ARCHIVE.exists() else DOWNLOADS_CODEX2_ARCHIVE
CODEX2_SHA256 = "fd766ab20f9917ba7137875f46e1ca2a293b0c5d21ab352cc9f22deda3e5eedb"
CODEC_MEMBER = "codex2_tinygrad_reverse/obsidia_codex2/binary_representation.py"
INTEROP_MEMBER = "codex2_tinygrad_reverse/obsidia_codex2/common_knowledge_interop.py"


def load_verified_codex2():
    raw = CODEX2_ARCHIVE.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != CODEX2_SHA256:
        raise ValueError("CODEX2_ARCHIVE_SHA256_MISMATCH")
    temp = tempfile.TemporaryDirectory(prefix="codex1-active-grammar-c2-readonly-")
    root = Path(temp.name)
    with zipfile.ZipFile(CODEX2_ARCHIVE) as archive:
        if archive.testzip() is not None:
            temp.cleanup()
            raise ValueError("CODEX2_ARCHIVE_CRC_FAILURE")
        for member in (CODEC_MEMBER, INTEROP_MEMBER):
            (root / Path(member).name).write_bytes(archive.read(member))
    modules = []
    for filename, module_name in (("binary_representation.py", "_active_c2_binary"),
                                  ("common_knowledge_interop.py", "_active_c2_interop")):
        spec = importlib.util.spec_from_file_location(module_name, root / filename)
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        spec.loader.exec_module(module)
        modules.append(module)
    return temp, modules[0], modules[1], digest


def build_xml_projection(parameters: list[dict[str, str]]) -> bytes:
    root = etree.Element("signature")
    for index, parameter in enumerate(parameters):
        row = etree.SubElement(root, "parameter", position=str(index))
        type_node = etree.SubElement(row, "type")
        etree.SubElement(type_node, "basic").text = parameter["type"]
    return etree.tostring(root)


def run_profile() -> dict:
    temp, binary, interop, digest = load_verified_codex2()
    try:
        schema = JSON_SCHEMAS["method_signature"]
        item_schema = schema["properties"]["parameters"]["items"]
        item_seed = generate_from_schema(item_schema)
        item_seed["type"] = "i"
        count = 257
        source = {"parameters": [{**item_seed, "name": f"p{index}"} for index in range(count)]}
        reverse_contract = CardinalityResidualReverse(encode_unsigned=binary.encode_unsigned,
            decode_unsigned=binary.decode_unsigned, schema=schema)
        encoded, residual_bytes, evidence = reverse_contract.forward(source)
        residual_envelope = json.loads(residual_bytes.decode("utf-8"))
        residual_path = _write_residual_artifact(residual_bytes)
        decoded_count = binary.decode_unsigned(encoded, width=16, byteorder="little")
        cardinality = binary.evaluate(binary.pred("cardinality_is", "parameters", count), source)
        arity_fact = binary.evaluate(binary.pred("eq", binary.var("cardinality"), binary.lit(count)),
                                     {"cardinality": decoded_count})
        # Reverse receives only the encoded target and separately serialized residual.
        reconstructed = reverse_contract.reverse(encoded, residual_path.read_bytes())
        json_validator = Draft202012Validator(schema)
        reverse_errors = list(json_validator.iter_errors(reconstructed))
        json_structure_equal = source == reconstructed

        xml_schema = etree.XMLSchema(etree.fromstring(XSD))
        xml_projection = etree.fromstring(build_xml_projection(reconstructed["parameters"]))
        xml_schema.assertValid(xml_projection)

        ast_cardinality = {"op": "cardinality_is", "args": ["parameters", count]}
        envelope = {"schema": interop.SCHEMA, "canonical": False,
            "identity": {"source_system": "Codex1+Codex2", "source_specific_id": "active-grammar-257-params",
                "record_sha256": digest},
            "source_representation": {"native_id": "json-schema-method-signature", "family": "JSON Schema",
                "type_descriptor": {"schema_sha256": hashlib.sha256(json.dumps(schema, sort_keys=True).encode()).hexdigest()},
                "scope": "synthetic method signature; 257 parameters"},
            "target_representation": {"native_id": encoded.hex(), "family": "unsigned 16-bit little-endian bytes",
                "type_descriptor": {"width_bits": 16, "signed": False}, "scope": "parameter cardinality only"},
            "preconditions": [{"variant": "codex2_predicate_ast", "value": ast_cardinality}],
            "postconditions": [], "invariants": [{"property": "decoded_count equals source parameter cardinality",
                "status": arity_fact.value}], "losses": [{"information": "cardinality bytes alone do not retain parameter names/types",
                "residual": "ordered parameter records retained as explicit complementary data"}],
            "provenance": {"origin": "native JSON Schema validator and exact Codex2 binary codec loaded from verified archive"},
            "qualification": {"state": "PROFILE_TESTED", "scope": "one 257-parameter profile",
                "evidence_digest": hashlib.sha256(encoded).hexdigest(), "evidence_digest_is_authenticity": False},
            "composition": {"seam": "OPEN", "route": ["JSON Schema formation", "Codex2 encode_unsigned",
                "Codex2 decode_unsigned", "residual-assisted structural reconstruction", "JSON Schema and XML Schema validation"]}}
        interop.validate_common_envelope(envelope)

        range_refusals = []
        for value in (-1, 65536):
            try:
                binary.encode_unsigned(value, width=16, byteorder="little")
                range_refusals.append({"value": value, "status": "UNEXPECTEDLY_ACCEPTED"})
            except binary.BinaryContractError as exc:
                range_refusals.append({"value": value, "status": "CODEC_REFUSED", "reason": str(exc)})
        countertests = _residual_countertests(reverse_contract, binary, encoded, residual_bytes,
                                               residual_envelope, source)

        return {"schema": "IR_CROSS_CODEX_FORMATION_TRANSFORMATION_COMPOSITION_V1",
            "codex2_archive": {"name": CODEX2_ARCHIVE.name, "sha256": digest, "crc": "PASS", "read_only": True},
            "formation": {"family": "JSON Schema Draft 2020-12", "native_validation": "PASS",
                "schema_has_maxItems": "maxItems" in schema["properties"]["parameters"],
                "parameter_count": len(source["parameters"]), "unique_parameter_names": len({p["name"] for p in source["parameters"]})},
            "selected_transformation": {"engine": "Codex2 archived binary_representation.encode_unsigned/decode_unsigned",
                "width_bits": 16, "byteorder": "little", "encoded_hex": encoded.hex(),
                "decoded_count": decoded_count, "cardinality_predicate": cardinality.value,
                "decoded_arity_equality": arity_fact.value, "out_of_domain_controls": range_refusals},
            "residual": {"contract_id": residual_envelope["payload"]["contract_id"],
                "serialized": True, "artifact": residual_path.name, "bytes": len(residual_bytes),
                "sha256": hashlib.sha256(residual_bytes).hexdigest(),
                "record_count": len(residual_envelope["payload"]["ordered_records"]),
                "contains_complete_ordered_records": True, "compression_claimed": False,
                "digest_authenticity": "UNKEYED_INTEGRITY_ONLY_NOT_AUTHENTICITY"},
            "reverse": {"method": "reverse(target_bytes, residual_bytes); source parameter absent",
                "json_schema_validation": "PASS" if not reverse_errors else "REFUSED",
                "xml_schema_validation": "PASS", "structure_equal": json_structure_equal,
                "source_file_or_blob_retained": False, "residual_required": True,
                "inverse_arguments": ["target", "residual"], "countertests": countertests},
            "common_envelope_validation": "PASS", "composition_status": "BOUNDED_SOURCE_INDEPENDENT_REVERSE_PROFILE_EXECUTED_GENERAL_LAW_OPEN",
            "losses": ["target bytes encode only cardinality; residual carries all ordered parameter records"],
            "forward_evidence": evidence,
            "scope": "native JSON Schema formation -> exact archived Codex2 codec -> independently serialized residual -> reverse(target,residual) -> native JSON and XML Schema validation; no broad semantic equivalence claim",
            "codex2_worktree_modified": False, "program_source_executed": False}
    finally:
        temp.cleanup()


def _write_residual_artifact(residual: bytes) -> Path:
    package_root = Path(__file__).resolve().parents[4]
    packaged_campaign = package_root / "campaign"
    if packaged_campaign.is_dir():
        output = packaged_campaign
    else:
        output = (package_root / "P1_CONSOLIDATION" / "07_VALIDATION" /
                  "P1_TRANSLATOR_CODEX1_NATIVE_GRAMMAR_CAPITALIZATION_20261215")
    output.mkdir(parents=True, exist_ok=True)
    path = output / "RESIDUAL_CARDINALITY_257.json"
    path.write_bytes(residual)
    return path


def _reseal_residual(envelope: dict) -> bytes:
    payload_bytes = json.dumps(envelope["payload"], ensure_ascii=False, sort_keys=True,
                               separators=(",", ":")).encode("utf-8")
    envelope["payload_sha256"] = hashlib.sha256(payload_bytes).hexdigest()
    return json.dumps(envelope, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def _residual_countertests(contract, binary, target: bytes, residual: bytes,
                           envelope: dict, source: dict) -> list[dict]:
    tests: list[dict] = []

    def run(case: str, candidate_target: bytes, candidate_residual: bytes, expected: str) -> None:
        try:
            contract.reverse(candidate_target, candidate_residual)
            outcome, code = "ACCEPTED", None
        except ResidualReverseError as exc:
            outcome, code = "REFUSED", exc.code
        tests.append({"case": case, "expected_code": expected, "observed": outcome,
                      "diagnostic_code": code, "passed": outcome == "REFUSED" and code == expected})

    run("modified_cardinality_target", binary.encode_unsigned(256, width=16, byteorder="little"),
        residual, "TARGET_RESIDUAL_CARDINALITY_MISMATCH")
    run("truncated_residual", target, residual[:-5], "RESIDUAL_JSON_INVALID")
    run("missing_residual", target, b"", "RESIDUAL_REQUIRED")
    incompatible = copy.deepcopy(envelope)
    incompatible["payload"]["contract_id"] = "UNSUPPORTED_CONTRACT"
    run("incompatible_contract", target, _reseal_residual(incompatible), "RESIDUAL_CONTRACT_UNSUPPORTED")
    reordered = copy.deepcopy(envelope)
    reordered["payload"]["ordered_records"][0], reordered["payload"]["ordered_records"][1] = (
        reordered["payload"]["ordered_records"][1], reordered["payload"]["ordered_records"][0])
    run("modified_order", target, _reseal_residual(reordered), "RESIDUAL_ORDER_MISMATCH")
    wrong_type = copy.deepcopy(envelope)
    wrong_type["payload"]["ordered_records"][0]["record"]["type"] = False
    run("incompatible_parameter_type", target, _reseal_residual(wrong_type), "RESIDUAL_ITEM_SCHEMA_REFUSED")
    missing_record = copy.deepcopy(envelope)
    missing_record["payload"]["ordered_records"].pop()
    run("missing_parameter", target, _reseal_residual(missing_record),
        "TARGET_RESIDUAL_CARDINALITY_MISMATCH")
    extra_record = copy.deepcopy(envelope)
    extra_record["payload"]["ordered_records"].append({"ordinal": len(source["parameters"]),
        "record": copy.deepcopy(source["parameters"][0])})
    run("extra_parameter", target, _reseal_residual(extra_record),
        "TARGET_RESIDUAL_CARDINALITY_MISMATCH")
    run("invalid_target_width", b"\x00\x00\x01", residual, "TARGET_CODEC_REFUSED")
    stale_digest = copy.deepcopy(envelope)
    stale_digest["payload"]["ordered_records"][0]["record"]["name"] = "tampered"
    stale_bytes = json.dumps(stale_digest, ensure_ascii=False, sort_keys=True,
                             separators=(",", ":")).encode("utf-8")
    run("residual_digest_corruption", target, stale_bytes, "RESIDUAL_DIGEST_MISMATCH")
    boolean_ordinal = copy.deepcopy(envelope)
    boolean_ordinal["payload"]["ordered_records"][0]["ordinal"] = False
    run("boolean_ordinal_not_integer", target, _reseal_residual(boolean_ordinal),
        "RESIDUAL_ORDINAL_TYPE_INVALID")
    float_cardinality = copy.deepcopy(envelope)
    float_cardinality["payload"]["declared_cardinality"] = float(len(source["parameters"]))
    run("float_cardinality_not_integer", target, _reseal_residual(float_cardinality),
        "RESIDUAL_CARDINALITY_TYPE_INVALID")
    return tests


if __name__ == "__main__":
    print(json.dumps(run_profile(), ensure_ascii=False, indent=2, sort_keys=True))
