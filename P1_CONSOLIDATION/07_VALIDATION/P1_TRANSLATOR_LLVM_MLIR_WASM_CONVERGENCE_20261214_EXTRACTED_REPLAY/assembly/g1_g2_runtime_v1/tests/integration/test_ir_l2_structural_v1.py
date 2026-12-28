from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import pytest
from obsidia_ir_l2_v1 import (
    IRStructureError,
    IR_TOKENS,
    decode_ir_to_value,
    evaluate_ir_domain_observation_readonly,
    encode_json_text_to_ir,
    encode_value_to_ir,
    encode_xml_text_to_ir,
)

PACK_ROOT = ROOT / "contracts" / "REVERSE_OS_INTERLANGUAGE_CANON_V1"


def test_historical_ir_pack_is_integrated_byte_for_byte_without_flag_change():
    manifest = json.loads((PACK_ROOT / "MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    assert manifest["pack"] == "REVERSE_OS_INTERLANGUAGE_CANON_V1"
    assert manifest["runtime_allowed_now"] is False
    assert manifest["decision_authority"] == "KX108_ONLY"
    for relative, expected in manifest["files"].items():
        path = PACK_ROOT / Path(relative)
        raw = path.read_bytes()
        assert len(raw) == expected["bytes"]
        assert hashlib.sha256(raw).hexdigest() == expected["sha256"]
    additional = {
        "MANIFEST_SHA256.json": "072aa38c2bb2775aaa15bb3c7f981635d9ef81001d46d146304a0f02a64ba8dd",
        "README.md": "e2c778d4170cabe0063120f9c47d02cc6374086556dd6efa44b2e19ceec5c0cc",
        "index/CANONICALIZATION_REPORT.md": "611d257e55e16057c9cb33285d394c52d07cfc9f4f99b6bd4ca6f8115ec83c07",
        "index/EVIDENCE_MAP.json": "b3203a5b42c61dcba5e9e37b1a14d9df434c2508a7180eb50ef8a919c6c353a6",
    }
    for relative, expected_hash in additional.items():
        assert hashlib.sha256((PACK_ROOT / Path(relative)).read_bytes()).hexdigest() == expected_hash
    assert len([path for path in PACK_ROOT.rglob("*") if path.is_file()]) == 13


def test_json_structure_roundtrips_with_units_sources_and_ordered_arrays():
    source = {
        "schema": "client.operation.v3",
        "object": {"state": "measured", "amount": 3.25, "unit": "kWh"},
        "evidence_refs": ["api:receipt:9", "api:source:2"],
        "unknowns": ["field:unmapped"],
        "contradictions": ["client-declared-conflict"],
    }
    ir = encode_value_to_ir(source, source_ref="api:request:9")
    assert decode_ir_to_value(ir) == source
    assert ir["source"]["source_value_sha256"]
    assert ir["unknowns"] == ["SEMANTIC_INTERPRETATION_NOT_PERFORMED"]
    assert ir["contradictions"] == []
    assert {node["primitive"] for node in ir["nodes"]} <= {"STATE", "FLOW", "VALUE"}
    assert {"VALUE", "STATE", "READ", "WRITE", "FLOW", "COND", "LOOP",
            "CALL", "RETURN", "EVENT", "TIME", "ERROR"} == set(IR_TOKENS)


def test_json_ir_is_deterministic_for_same_structure():
    source = {"b": [1, 2], "a": {"unit": "ms", "value": 10}}
    first = encode_value_to_ir(source)
    second = encode_value_to_ir(source)
    assert first["ir_sha256"] == second["ir_sha256"]
    assert first["nodes"] == second["nodes"]


def test_duplicate_json_keys_are_rejected_by_standard_parser_boundary():
    with pytest.raises(IRStructureError, match="IR_JSON_DUPLICATE_KEY"):
        encode_json_text_to_ir('{"x":1,"x":2}')


def test_ir_tampering_is_rejected_before_reverse_reconstruction():
    ir = encode_value_to_ir({"state": "before"})
    changed = copy.deepcopy(ir)
    changed["nodes"][-1]["value"] = "after"
    with pytest.raises(IRStructureError, match="IR_DIGEST_MISMATCH"):
        decode_ir_to_value(changed)


def test_xml_to_ir_json_projection_preserves_structure_and_reports_lexical_loss():
    xml = '<reading unit="kWh"><value>3.25</value><source>meter:7</source></reading>'
    ir = encode_xml_text_to_ir(xml, source_ref="client:xml:reading-7")
    value = decode_ir_to_value(ir)
    assert value["$xml_tag"] == "reading"
    assert value["$xml_attributes"] == {"unit": "kWh"}
    assert value["$xml_children"][0]["element"]["$xml_text"] == "3.25"
    assert ir["source"]["media_type"] == "application/xml"
    assert ir["information_loss"] == [
        "XML_PREFIX_CDATA_COMMENT_AND_DECLARATION_LEXICAL_FORMS_NOT_PRESERVED"
    ]


def test_xml_dtd_and_entity_inputs_are_rejected():
    with pytest.raises(IRStructureError, match="IR_XML_DTD_OR_ENTITY_FORBIDDEN"):
        encode_xml_text_to_ir('<!DOCTYPE a [<!ENTITY x "boom">]><a>&x;</a>')


def test_ir_keeps_client_claims_as_values_without_interpreting_them():
    source = {"authorization": "ALLOW", "unknown": "x", "contradiction": "y"}
    ir = encode_value_to_ir(source)
    assert decode_ir_to_value(ir) == source
    assert ir["authority"]["decision_authority"] == "KX108_ONLY"
    assert ir["authority"]["allowed_to_act"] is False


def test_native_provider_capture_claims_are_distinct_and_never_authenticity_proofs():
    value = {"control": {"role": "button", "name": "Increment"}}
    for provenance in ("WINDOWS_UIA_PROVIDER_CAPTURE_CLAIM",
                       "BROWSER_DOM_PROVIDER_CAPTURE_CLAIM"):
        ir = encode_value_to_ir(value, source_provenance=provenance)
        assert decode_ir_to_value(ir) == value
        assert ir["source"]["provenance"] == provenance
        assert all(node["provenance"] == provenance for node in ir["nodes"])
        assert "CAPTURE_SOURCE_AUTHENTICITY_NOT_ESTABLISHED" in ir["unknowns"]
    with pytest.raises(IRStructureError, match="IR_SOURCE_PROVENANCE_CLAIM_INVALID"):
        encode_value_to_ir(value, source_provenance="ARBITRARY_CLIENT_STRING")


def test_native_os4_consumer_accepts_verified_ir_and_remains_hold():
    observation = {
        "domain": "external_metering",
        "metric": "energy_total",
        "value": 4.0,
        "unit": "kWh",
        "evidence_ref": "client:evidence:meter-4",
    }
    result = evaluate_ir_domain_observation_readonly(
        encode_value_to_ir(observation, source_ref="test:os4-input")
    )
    assert result["input_ir_verified"] is True
    assert result["kx108_gate"] == "HOLD"
    assert result["decision_authority"] == "KX108_ONLY"
    assert result["execution_authorized"] is False


def test_native_os4_consumer_rejects_tampered_ir_without_forwarding():
    ir = encode_value_to_ir({
        "domain": "x", "metric": "m", "value": 1,
        "unit": "u", "evidence_ref": "ref:x",
    })
    ir["nodes"][-1]["value"] = 2
    result = evaluate_ir_domain_observation_readonly(ir)
    assert result["status"] == "HOLD"
    assert result["input_ir_verified"] is False
    assert result["reason"] == "IR_DIGEST_MISMATCH"
