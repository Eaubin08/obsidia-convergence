from __future__ import annotations

import sys
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from obsidia_ir_l2_v1 import decode_ir_to_value
from obsidia_product_structural_router_v1 import translate_product_input


def _request():
    return {
        "schema": "OBSIDIA_PRODUCT_REQUEST_V1", "request_id": "router-01",
        "domain": "facility_ops", "intent": "record an asset reading",
        "operation": "inspect_asset", "actor_ref": "client:actor:7",
        "organization_ref": "client:org:3",
        "operation_payload": {"metric_name": "temperature", "value": 19.5,
                              "unit": "degC", "evidence": "client:evidence:1",
                              "reported_unit": "degC", "normalized_unit": "degC"},
        "evidence_refs": ["client:evidence:1"], "purpose": "review",
        "jurisdiction_ref": "client:site:3",
    }


def _contract():
    return {
        "schema": "OBSIDIA_UDIP_DOMAIN_CONTRACT_V1",
        "contract_ref": "client:contract:facility_ops:v1", "version": "1",
        "domain_id": "facility_ops", "operation": "inspect_asset",
        "bindings": {"metric": "operation_payload.metric_name",
                     "value": "operation_payload.value",
                     "unit": "operation_payload.unit",
                     "evidence_ref": "operation_payload.evidence"},
        "required_payload_fields": ["metric_name", "value", "unit", "evidence"],
        "consistency_groups": [["operation_payload.unit",
                                "operation_payload.reported_unit",
                                "operation_payload.normalized_unit"]],
    }


def _context():
    return {
        "actor_ref": "client:actor:7", "declared_identity_ref": "client:actor:7",
        "identity_state": "DECLARED_UNVERIFIED", "identity_evidence_refs": [],
        "function_ref": "maintenance_reviewer", "active_hat_ref": "client:hat:review",
        "jurisdiction_ref": "client:site:3", "domain_ref": "facility_ops",
        "requested_action_ref": "inspect_asset", "capability_ref": "client:capability:observe",
        "habilitation_ref": "client:mandate:pending", "provenance_ref": "client:source:1",
        "information_class": "WORK_PRODUCT", "purpose_ref": "review",
        "obligation_refs": ["obligation:record-source"], "limit_refs": ["limit:no-write"],
        "competent_authority_ref": "client:authority:declared",
        "evidence_refs": ["client:evidence:1"],
    }


def test_product_intake_selects_ir_and_existing_os4_consumer_when_contracts_supplied():
    result = translate_product_input(
        source_format="PRODUCT_REQUEST", source=_request(), source_ref="client:req:router",
        domain_contract=_contract(), organization_context=_context())
    assert result["status"] == "PRODUCT_TRANSLATION_CANDIDATE"
    assert result["capability"]["selection_basis"] == "EXACT_ALLOWLIST_MATCH"
    assert decode_ir_to_value(result["structural_ir"]) == _request()
    assert result["consumer_handoff"] == "OS4_SIGMA_READONLY_V1"
    assert result["product_translation"]["native_consumer_result"]["kx108_gate"] == "HOLD"
    assert result["execution_authorized"] is False
    assert result["action_ticket_issued"] is False
    assert result["target_mutated"] is False


def test_product_request_without_context_or_domain_contract_stays_structural_only():
    result = translate_product_input(source_format="PRODUCT_REQUEST", source=_request(),
                                     source_ref="client:req:router")
    assert result["status"] == "STRUCTURAL_TRANSLATION_CANDIDATE"
    assert result["consumer_handoff"] == "NOT_PERFORMED_DEPENDENCIES_MISSING"
    assert "DOMAIN_CONTRACT_REQUIRED" in result["unresolved"]
    assert result["structural_ir_verified"] is True


def test_observation_is_transmitted_to_existing_readonly_os4_consumer():
    observation = {"domain": "external_lab", "metric": "temperature", "value": 21,
                   "unit": "degC", "evidence_ref": "client:evidence:reading"}
    result = translate_product_input(source_format="DOMAIN_OBSERVATION",
                                     source=observation, source_ref="client:obs:1")
    assert result["consumer_handoff"] == "OS4_SIGMA_READONLY_V1"
    assert result["native_consumer_result"]["input_ir_verified"] is True
    assert result["native_consumer_result"]["kx108_gate"] == "HOLD"
    assert result["native_consumer_result"]["execution_authorized"] is False


def test_unknown_capability_and_bad_source_do_not_fall_through_to_other_adapter():
    unknown = translate_product_input(source_format="UNKNOWN_FILE", source={"x": 1},
                                      source_ref="client:file:1")
    malformed = translate_product_input(source_format="JSON_TEXT", source="{bad",
                                        source_ref="client:file:2")
    assert unknown["reason"] == "TRANSLATION_CAPABILITY_UNAVAILABLE"
    assert unknown["capability_selection"] == "REFUSED_UNKNOWN_FORMAT"
    assert malformed["status"] == "HOLD"
    assert malformed["reason"].startswith("STRUCTURAL_ADAPTER_REFUSED:")


def test_json_text_roundtrip_is_structural_and_reports_lexical_change():
    source = '{ "z" : 1, "a": [true, null] }'
    result = translate_product_input(source_format="JSON_TEXT", source=source,
                                     source_ref="client:json:text")
    assert result["status"] == "STRUCTURAL_TRANSLATION_CANDIDATE"
    assert result["roundtrip"]["structural_equal"] is True
    assert result["roundtrip"]["source_text_exact"] is False
    assert "JSON_WHITESPACE_KEY_ORDER_OR_ESCAPE_FORM_NOT_PRESERVED" in \
        result["roundtrip"]["lexical_losses"]


def test_xml_text_roundtrip_preserves_supported_structure_and_declares_lexical_loss():
    source = '<?xml version="1.0"?><r b="2" a="1"><!--comment--><x>v</x> tail</r>'
    result = translate_product_input(source_format="XML_TEXT", source=source,
                                     source_ref="client:xml:text")
    assert result["status"] == "STRUCTURAL_TRANSLATION_CANDIDATE"
    assert result["roundtrip"]["structural_equal"] is True
    assert result["roundtrip"]["source_text_exact"] is False
    assert "XML_PREFIX_CDATA_COMMENT_AND_DECLARATION_LEXICAL_FORMS_NOT_PRESERVED" in \
        result["roundtrip"]["lexical_losses"]


def test_router_composes_industrial_python_ast_into_historical_ir_without_running_source(tmp_path):
    marker = tmp_path / "not-run"
    result = translate_product_input(
        source_format="PYTHON_SOURCE",
        source=f"open({str(marker)!r}, 'w').write('x')", source_ref="lab:python-router")
    assert result["status"] == "STRUCTURAL_TRANSLATION_CANDIDATE"
    assert result["industrial_translation"]["target_format"] == "IR_VALUE"
    assert [edge["engine"] for edge in result["industrial_translation"]["path"]] == [
        "CPYTHON_AST", "HISTORICAL_IR_L2_VALUE_ENCODER"]
    assert not marker.exists()
    assert result["execution_authorized"] is False


def test_router_composes_html_dom_and_openapi_declarations_to_ir():
    html_result = translate_product_input(source_format="HTML_TEXT",
        source="<button>lab</button>", source_ref="lab:html-router")
    api_result = translate_product_input(source_format="OPENAPI_DOCUMENT",
        source={"openapi": "3.0.0", "paths": {"/health": {
            "get": {"responses": {"200": {"description": "ok"}}}}}},
        source_ref="lab:openapi-router")
    assert html_result["structural_ir"]["schema"] == "OBSIDIA_IR_L2_STRUCTURAL_V1"
    assert api_result["structural_ir"]["schema"] == "OBSIDIA_IR_L2_STRUCTURAL_V1"
    assert html_result["industrial_translation"]["transformation_graph"][
        "canonical_relation_claim"] is False
    assert api_result["industrial_translation"]["execution_authorized"] is False


def test_router_sql_readonly_plan_requires_explicit_synthetic_schema():
    result = translate_product_input(source_format="SQL_SELECT",
        source="SELECT id FROM items", source_ref="lab:sql-router",
        translation_context={"schema": ["CREATE TABLE items (id INTEGER)"]})
    assert result["status"] == "STRUCTURAL_TRANSLATION_CANDIDATE"
    held = translate_product_input(source_format="SQL_SELECT",
        source="DELETE FROM items", source_ref="lab:sql-router-invalid")
    assert held["status"] == "HOLD"
    assert held["execution_authorized"] is False


def test_router_discovers_image_formats_and_converts_only_to_registered_target():
    from io import BytesIO
    from PIL import Image

    source = BytesIO()
    Image.new("RGB", (2, 2), (10, 20, 30)).save(source, format="PNG")
    result = translate_product_input(source_format="IMAGE_BYTES:PNG",
        target_format="IMAGE_BYTES:JPEG", source=source.getvalue(),
        source_ref="lab:image-router")
    assert result["status"] == "STRUCTURAL_TRANSLATION_CANDIDATE"
    assert result["target_format"] == "IMAGE_BYTES:JPEG"
    assert result["structural_ir_verified"] is False
    assert Image.open(BytesIO(result["transformed_representation"])).format == "JPEG"
    refused = translate_product_input(source_format="IMAGE_BYTES:PNG",
        target_format="IMAGE_BYTES:UNKNOWN", source=source.getvalue(),
        source_ref="lab:image-router-invalid")
    assert refused["status"] == "HOLD"
    assert refused["execution_authorized"] is False


def test_router_accepts_bureautic_csv_and_docx_family_inputs():
    from io import BytesIO
    from docx import Document

    csv_result = translate_product_input(source_format="CSV_BYTES", source=b"x,y\n1,2\n",
        source_ref="lab:csv-router")
    doc = Document()
    doc.add_paragraph("sample")
    payload = BytesIO()
    doc.save(payload)
    docx_result = translate_product_input(source_format="DOCX_BYTES",
        source=payload.getvalue(), source_ref="lab:docx-router")
    assert csv_result["status"] == "STRUCTURAL_TRANSLATION_CANDIDATE"
    assert docx_result["status"] == "STRUCTURAL_TRANSLATION_CANDIDATE"
    assert csv_result["structural_ir"]["schema"] == "OBSIDIA_IR_L2_STRUCTURAL_V1"
    assert docx_result["industrial_translation"]["path"][0]["engine"] == "PYTHON_DOCX_READER"


def test_verified_industrial_ir_can_be_handed_to_historical_readonly_packet_and_checker():
    fixture = ROOT / "tests" / "fixtures" / "p1_kx108_historical"

    def load(name, file):
        spec = importlib.util.spec_from_file_location(name, fixture / file)
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        return module

    packet = load("router_context_packet_v2", "context_packet_builder_v2.py")
    boundary = load("router_x108_context_boundary", "x108_context_boundary.py")
    from obsidia_ir_l2_v1 import encode_value_to_ir

    ir = encode_value_to_ir({"dom": {"tag": "button", "role": "button"}},
                            source_ref="lab:dom:snapshot",
                            source_provenance="BROWSER_DOM_PROVIDER_CAPTURE_CLAIM")
    result = translate_product_input(
        source_format="VERIFIED_IR_VALUE", source=ir, source_ref="lab:dom:snapshot",
        packet_builder=packet.build_context_packet_v2,
        native_boundary_checker=boundary.check_x108_context_boundary)
    assert result["consumer_handoff"] == "KX108_NATIVE_READONLY_SUBSET_CHECK"
    assert result["native_consumer_identity"] == "INJECTED_NOT_AUTHENTICATED_BY_ROUTER"
    assert result["native_consumer_result"]["status"] == \
        "READONLY_CONTEXT_BOUNDARY_CHECK_PASS"
    assert result["native_consumer_result"]["conformance"][
        "full_readonlyboundary_binding"] == "NOT_PROVEN"
    assert result["execution_authorized"] is False


def test_verified_industrial_event_trace_uses_same_readonly_consumer_without_execution():
    fixture = ROOT / "tests" / "fixtures" / "p1_kx108_historical"

    def load(name, file):
        spec = importlib.util.spec_from_file_location(name, fixture / file)
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        return module

    packet = load("router_trace_context_packet_v2", "context_packet_builder_v2.py")
    boundary = load("router_trace_x108_context_boundary", "x108_context_boundary.py")
    from obsidia_ir_trace_v1 import encode_trace_events

    trace = encode_trace_events(
        [{"primitive": "CALL", "source_ref": "lab:http:call",
          "payload": {"method": "GET", "url": "http://127.0.0.1/items",
                      "path_template": "/items", "parameters": {},
                      "request_body_sha256": "0" * 64,
                      "request_body_media_type": "none"},
          "capture": "HTTPX_REQUEST_EVENT_HOOK", "observed_monotonic_ns": 100,
          "phase": "DURING_EXECUTION"}],
        source_ref="lab:http:sequence", capture_window=(99, 101),
        profile="HTTPX_OPENAPI_LOCAL_CAPTURE_V1")
    result = translate_product_input(
        source_format="VERIFIED_IR_TRACE", source=trace,
        source_ref="lab:http:sequence",
        packet_builder=packet.build_context_packet_v2,
        native_boundary_checker=boundary.check_x108_context_boundary)
    assert result["capability"]["adapter"] == "IR_TRACE_VERIFIER_V1"
    assert result["native_consumer_result"]["status"] == \
        "READONLY_CONTEXT_BOUNDARY_CHECK_PASS"
    assert result["native_consumer_result"]["runtime_invoked"] is False
    assert result["execution_authorized"] is False
    assert result["operation_graph_projection"]["schema"] == \
        "OBSIDIA_IR_OPERATION_GRAPH_CANDIDATE_V1"
    assert result["operation_graph_verification"]["status"] == \
        "IR_OPERATION_GRAPH_ROUNDTRIP_VERIFIED"
    assert result["operation_graph_verification"]["execution_performed"] is False
