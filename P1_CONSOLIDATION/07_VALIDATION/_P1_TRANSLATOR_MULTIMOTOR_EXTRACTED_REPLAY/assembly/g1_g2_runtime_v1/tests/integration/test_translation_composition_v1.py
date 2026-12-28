from __future__ import annotations

import sys
import hashlib
import json
from io import BytesIO
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from obsidia_translation_composition_v1 import (
    TranslationCompositionError, compose_translation,
    discover_industrial_capabilities, discover_transformation_edges,
    describe_transformation_catalogue, python_static_transformation_graph,
    select_transformation_path,
    verify_translation_composition,
    qualify_industrial_profiles, qualify_pillow_family_profiles,
    qualify_ffmpeg_image_roundtrip_profile, resolve_translation_with_alternatives,
    build_reconstruction_bundle, restore_preserved_source,
    _ffmpeg_discovery_catalog,
)
from obsidia_ir_l2_v1 import decode_ir_to_value


def test_python_source_uses_cpython_ast_and_bytecode_without_execution(tmp_path):
    marker = tmp_path / "must_not_exist.txt"
    code = f"open({str(marker)!r}, 'w').write('executed')\n"
    result = compose_translation(source_format="PYTHON_SOURCE",
        target_format="PYTHON_BYTECODE", source=code, source_ref="lab:static-python")
    assert result["status"] == "TRANSLATION_PATH_COMPOSED_CANDIDATE"
    assert result["path"][0]["engine"] == "CPYTHON_COMPILE_DIS"
    assert result["result"]["runtime_executed"] is False
    assert not marker.exists()
    assert "BYTECODE_DEPENDS_ON_PYTHON_VERSION_AND_BUILD" in result["information_loss"]


def test_python_static_graph_exposes_candidate_ast_calls_and_lexical_name_flow():
    graph = python_static_transformation_graph(
        "value = load_item()\nresult = value + 1\n", source_ref="lab:python-relations")
    labels = {edge["relation"] for edge in graph["relations"]}
    assert "CALL_TARGET_DECLARED_IN_AST" in labels
    assert "AST_CHILD_OF_CANDIDATE" in labels
    assert "SOURCE_LINE_BYTECODE_CORRESPONDENCE_CANDIDATE" in labels
    flow = [edge for edge in graph["relations"]
            if edge["relation"] == "POTENTIAL_NAME_FLOW_CANDIDATE"]
    assert flow
    assert all(edge["semantic_binding_verified"] is False
               and edge["scope_resolution"] == "NOT_PERFORMED"
               and edge["causal"] is False for edge in flow)
    assert graph["execution_performed"] is False


def test_html_lxml_dom_composes_into_historical_ir_and_marks_candidate_relation():
    result = compose_translation(source_format="HTML_TEXT", target_format="IR_VALUE",
        source="<button id='go'>Go</button>", source_ref="lab:html")
    assert [step["engine"] for step in result["path"]] == [
        "LXML_HTML_PARSER", "HISTORICAL_IR_L2_VALUE_ENCODER"]
    assert result["result"]["schema"] == "OBSIDIA_IR_L2_STRUCTURAL_V1"
    assert result["transformation_graph"]["canonical_relation_claim"] is False
    assert result["transformation_graph"]["relations"][0]["relation"] == "COMPOSES_WITH_CANDIDATE"
    assert result["transformation_graph"]["relations"][0]["causal"] is False
    assert "HTML_LEXICAL_FORM_NOT_PRESERVED" in result["information_loss"]
    assert verify_translation_composition(result)["semantic_equivalence_verified"] is False


def test_html_ir_reverse_projection_is_structural_not_browser_rendering():
    forward = compose_translation(source_format="HTML_TEXT", target_format="IR_VALUE",
        source="<p class='x'>hello &amp; goodbye</p>", source_ref="lab:html-reverse")
    reverse = compose_translation(source_format="IR_VALUE", target_format="HTML_TEXT",
        source=forward["result"], source_ref="lab:html-reverse-projection")
    assert reverse["result"].lower().find("<p class=\"x\">hello &amp; goodbye</p>") >= 0
    assert "HTML_DOM_SERIALIZATION_NOT_BROWSER_RENDERING" in reverse["information_loss"]
    assert reverse["unknowns"]
    reprojected = compose_translation(source_format="HTML_TEXT", target_format="IR_VALUE",
        source=reverse["result"], source_ref="lab:html-reproject")
    assert decode_ir_to_value(reprojected["result"])["tree"] == \
        decode_ir_to_value(forward["result"])["tree"]
    assert "SOURCE_BYTES_HASH_NOT_PRESERVED" in reverse["information_loss"]


def test_json_ir_roundtrip_preserves_structure_but_not_lexical_text():
    source = '{ "b": 2, "a": [true, null] }'
    forward = compose_translation(source_format="JSON_TEXT", target_format="IR_VALUE",
        source=source, source_ref="lab:json")
    reverse = compose_translation(source_format="IR_VALUE", target_format="JSON_TEXT",
        source=forward["result"], source_ref="lab:json-reverse")
    assert reverse["result"] == '{"a":[true,null],"b":2}'
    assert "JSON_LEXICAL_FORM_NOT_PRESERVED" in reverse["information_loss"]


def test_composition_verifier_rejects_tampered_result():
    result = compose_translation(source_format="HTML_TEXT", target_format="IR_VALUE",
        source="<b>safe</b>", source_ref="lab:tamper")
    result["result"]["tampered"] = True
    with pytest.raises(TranslationCompositionError, match="COMPOSITION_RESULT_DIGEST_MISMATCH"):
        verify_translation_composition(result)


def _digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def test_composition_verifier_rejects_authority_injection():
    result = compose_translation(source_format="HTML_TEXT", target_format="IR_VALUE",
        source="<b>safe</b>", source_ref="lab:authority")
    result["allowed_to_act"] = True
    with pytest.raises(TranslationCompositionError, match="COMPOSITION_AUTHORITY_INVARIANT_VIOLATION"):
        verify_translation_composition(result)


def test_composition_verifier_links_result_to_last_edge_even_when_result_hash_is_resealed():
    result = compose_translation(source_format="HTML_TEXT", target_format="IR_VALUE",
        source="<b>safe</b>", source_ref="lab:last-edge")
    result["result"] = {"substituted": True}
    result["result_sha256"] = _digest(result["result"])
    with pytest.raises(TranslationCompositionError, match="COMPOSITION_RESULT_NOT_LAST_EDGE_OUTPUT"):
        verify_translation_composition(result)


def test_composition_verifier_rejects_resealed_intermediate_hash_discontinuity():
    result = compose_translation(source_format="HTML_TEXT", target_format="IR_VALUE",
        source="<b>safe</b>", source_ref="lab:continuity")
    result["path"][1]["input_sha256"] = "0" * 64
    result["composition_sha256"] = _digest(result["path"])
    result["transformation_graph"]["nodes"][1]["input_sha256"] = "0" * 64
    result["transformation_graph"]["nodes"][1]["edge_report_sha256"] = \
        _digest(result["path"][1])
    graph = result["transformation_graph"]
    graph["graph_sha256"] = _digest({"nodes": graph["nodes"], "relations": graph["relations"]})
    with pytest.raises(TranslationCompositionError, match="COMPOSITION_DIGEST_CONTINUITY_BROKEN"):
        verify_translation_composition(result)


def test_discovery_reads_local_image_engine_registry_without_qualifying_all_pairs():
    catalogue = discover_industrial_capabilities(include_catalogues=False)
    pillow = catalogue["python_engines"]["Pillow"]
    assert pillow["status"] == "AVAILABLE"
    assert catalogue["engine_catalogues"]["pillow"]["pairs_qualified"] == 0
    edges = discover_transformation_edges()
    assert any(edge["source"] == "IMAGE_BYTES:PNG"
               and edge["target"] == "IMAGE_BYTES:JPEG" for edge in edges)


def test_discovery_uses_fixed_readonly_tool_probes_and_retains_unconnected_status():
    catalogue = discover_industrial_capabilities(include_catalogues=True)
    assert catalogue["authority"]["execution_authorized"] is False
    assert catalogue["detected_does_not_imply"] == [
        "safe_to_execute", "qualified", "authorized"]
    ffmpeg = catalogue["engine_catalogues"].get("ffmpeg")
    if ffmpeg is not None:
        assert ffmpeg["status"] == "CONNECTED_FIXED_PROFILE_UNQUALIFIED_UNTIL_REPLAY"
        assert ffmpeg["conversion_edges_connected"] == 3
        assert ffmpeg["formats"]["record_count"] > 100
        assert ffmpeg["filters"]["record_count"] > 0
        assert "-formats" in ffmpeg["formats"]["command_args"]


def test_pillow_converts_image_bytes_in_memory_through_discovered_format_edge():
    from PIL import Image

    source = BytesIO()
    Image.new("RGB", (3, 2), (220, 10, 30)).save(source, format="PNG")
    result = compose_translation(source_format="IMAGE_BYTES:PNG",
        target_format="IMAGE_BYTES:JPEG", source=source.getvalue(), source_ref="lab:image")
    converted = Image.open(BytesIO(result["result"]))
    assert converted.format == "JPEG"
    assert converted.size == (3, 2)
    assert result["path"][0]["engine"] == "PILLOW_IMAGE_OPEN_SAVE"
    assert verify_translation_composition(result)["integrity_internal"] == "VERIFIED"


def test_pandas_reads_csv_and_openpyxl_workbook_to_tabular_ir():
    import pandas as pd

    csv_result = compose_translation(source_format="CSV_BYTES", target_format="IR_VALUE",
        source=b"name,count\nalpha,2\nbeta,3\n", source_ref="lab:csv")
    assert [edge["engine"] for edge in csv_result["path"]] == [
        "PANDAS_READ_CSV", "HISTORICAL_IR_L2_VALUE_ENCODER"]

    workbook = BytesIO()
    pd.DataFrame([{"name": "alpha", "count": 2}]).to_excel(
        workbook, index=False, engine="openpyxl")
    xlsx_result = compose_translation(source_format="XLSX_BYTES", target_format="IR_VALUE",
        source=workbook.getvalue(), source_ref="lab:xlsx")
    assert [edge["engine"] for edge in xlsx_result["path"]] == [
        "PANDAS_OPENPYXL_READER", "HISTORICAL_IR_L2_VALUE_ENCODER"]


def test_pandas_to_pyarrow_composition_converts_csv_to_arrow_and_then_ir():
    import pyarrow.ipc as ipc

    arrow_result = compose_translation(source_format="CSV_BYTES",
        target_format="ARROW_IPC_BYTES", source=b"label,n\na,1\nb,2\n",
        source_ref="lab:csv-arrow")
    assert [edge["engine"] for edge in arrow_result["path"]] == [
        "PANDAS_READ_CSV", "PYARROW_IPC_WRITER"]
    table = ipc.open_stream(BytesIO(arrow_result["result"])).read_all()
    assert table.to_pylist() == [{"label": "a", "n": 1}, {"label": "b", "n": 2}]
    ir_result = compose_translation(source_format="ARROW_IPC_BYTES", target_format="IR_VALUE",
        source=arrow_result["result"], source_ref="lab:arrow-ir")
    assert [edge["engine"] for edge in ir_result["path"]] == [
        "PYARROW_IPC_READER", "HISTORICAL_IR_L2_VALUE_ENCODER"]
    assert verify_translation_composition(ir_result)["integrity_internal"] == "VERIFIED"


def test_discovered_catalogue_records_contracts_version_loss_and_qualification_separately():
    catalogue = describe_transformation_catalogue()
    assert catalogue["refresh"] == "CALL_TIME"
    assert catalogue["counts"]["transformation_records_available"] > catalogue["counts"]["connected_family_adapters"]
    assert catalogue["counts"]["unique_engines_available"] > 0
    assert catalogue["counts"]["qualified_by_discovery"] == 0
    pillow_pair = next(record for record in catalogue["records"]
        if record["source"] == "IMAGE_BYTES:PNG" and record["target"] == "IMAGE_BYTES:JPEG")
    assert pillow_pair["engine"] == "PILLOW_IMAGE_OPEN_SAVE"
    assert pillow_pair["engine_version"]
    assert pillow_pair["input_contract"]["format"] == "PNG"
    assert pillow_pair["output_contract"]["format"] == "JPEG"
    assert pillow_pair["qualification"] == "FORMAT_PAIR_AVAILABLE_NOT_EACH_PAIR_QUALIFIED"


def test_path_selection_prefers_lower_declared_loss_over_fewer_edges():
    def edge(source, target, loss):
        return {"source": source, "target": target, "engine": source + "_TO_" + target,
                "fn": lambda value, context: value, "loss": loss,
                "inverse": "STRUCTURAL", "input_contract": {"representation": source,
                    "python_type": "object", "schema_id": "candidate"},
                "output_contract": {"representation": target, "python_type": "object",
                    "schema_id": "candidate"}}
    direct = edge("SOURCE_A", "TARGET_C", ["LOSS_1", "LOSS_2"])
    first = edge("SOURCE_A", "MID_B", [])
    second = edge("MID_B", "TARGET_C", [])
    path = select_transformation_path("SOURCE_A", "TARGET_C", [direct, first, second])
    assert [item["engine"] for item in path] == ["SOURCE_A_TO_MID_B", "MID_B_TO_TARGET_C"]


def test_path_search_keeps_alternate_contract_states_at_same_representation():
    def edge(source, target, engine, in_schema, out_schema, loss=()):
        return {"source": source, "target": target, "engine": engine,
                "fn": lambda value, context: value, "loss": list(loss),
                "inverse": "STRUCTURAL", "input_contract": {"representation": source,
                    "python_type": "object", "schema_id": in_schema},
                "output_contract": {"representation": target, "python_type": "object",
                    "schema_id": out_schema}}
    candidates = [
        edge("A", "B", "A_TO_B1_CHEAP", "A_SCHEMA", "B_SCHEMA_1"),
        edge("A", "B", "A_TO_B2_VALID", "A_SCHEMA", "B_SCHEMA_2", ["ONE_DECLARED_LOSS"]),
        edge("B", "C", "B2_TO_C", "B_SCHEMA_2", "C_SCHEMA"),
    ]
    path = select_transformation_path("A", "C", candidates)
    assert [item["engine"] for item in path] == ["A_TO_B2_VALID", "B2_TO_C"]


def test_png_rgba_to_jpeg_requires_explicit_alpha_loss_policy_and_composites():
    from PIL import Image
    source = BytesIO()
    Image.new("RGBA", (2, 1), (255, 0, 0, 128)).save(source, format="PNG")
    with pytest.raises(TranslationCompositionError, match="TRANSLATION_PATH_UNAVAILABLE"):
        compose_translation(source_format="IMAGE_BYTES:PNG", target_format="IMAGE_BYTES:JPEG",
            source=source.getvalue(), source_ref="lab:rgba-no-policy")
    result = compose_translation(source_format="IMAGE_BYTES:PNG", target_format="IMAGE_BYTES:JPEG",
        source=source.getvalue(), source_ref="lab:rgba-explicit-policy",
        context={"image_alpha_policy": "COMPOSITE", "image_background_rgb": [255, 255, 255],
                 "allow_losses": ["IMAGE_ALPHA_COMPOSITED_TO_BACKGROUND"]})
    assert [step["engine"] for step in result["path"]] == [
        "PILLOW_IMAGE_DECODER", "PILLOW_ALPHA_COMPOSITOR", "PILLOW_IMAGE_ENCODER"]
    assert "IMAGE_ALPHA_COMPOSITED_TO_BACKGROUND" in result["information_loss"]
    assert verify_translation_composition(result)["integrity_internal"] == "VERIFIED"


def test_composition_verifier_rejects_modified_profile_preconditions():
    from PIL import Image
    source = BytesIO()
    Image.new("RGBA", (2, 1), (255, 0, 0, 128)).save(source, format="PNG")
    result = compose_translation(source_format="IMAGE_BYTES:PNG", target_format="IMAGE_BYTES:JPEG",
        source=source.getvalue(), source_ref="lab:profile-tamper",
        context={"image_alpha_policy": "COMPOSITE", "image_background_rgb": [255, 255, 255],
                 "allow_losses": ["IMAGE_ALPHA_COMPOSITED_TO_BACKGROUND"]})
    result["path"][1]["profile_properties_after"] = []
    result["composition_sha256"] = _digest(result["path"])
    graph = result["transformation_graph"]
    graph["nodes"][1]["edge_report_sha256"] = _digest(result["path"][1])
    graph["graph_sha256"] = _digest({"nodes": graph["nodes"], "relations": graph["relations"]})
    with pytest.raises(TranslationCompositionError, match="COMPOSITION_PROFILE_TRANSITION_MISMATCH"):
        verify_translation_composition(result)


def test_ffmpeg_filter_catalog_parser_accepts_two_and_three_flag_versions():
    import obsidia_translation_composition_v1 as composition
    import subprocess

    class Completed:
        returncode = 0
        stdout = "Filters:\n TS oldfilter A->A old\n TSC newfilter AA->A new\n ..C commandfilter V->V command\n"

    original = composition.subprocess.run
    try:
        composition.subprocess.run = lambda *args, **kwargs: Completed()
        parsed = _ffmpeg_discovery_catalog("ffmpeg", "filters")
    finally:
        composition.subprocess.run = original
    assert parsed["record_count"] == 3
    assert next(item for item in parsed["records"] if item["name"] == "newfilter")["command_support"] is True
    assert next(item for item in parsed["records"] if item["name"] == "commandfilter")["command_support"] is True


def test_automated_profile_qualification_is_bounded_and_not_cartesian():
    result = qualify_industrial_profiles()
    assert result["status"] == "PROFILE_QUALIFICATION_COMPLETED"
    assert result["counts"]["pillow_profiles_tested"] > 0
    assert result["limitations"][0] == "Pillow source/target Cartesian pairs are not all qualified"
    import shutil
    if shutil.which("ffmpeg"):
        import wave
        fixture = BytesIO()
        with wave.open(fixture, "wb") as writer:
            writer.setnchannels(1)
            writer.setsampwidth(2)
            writer.setframerate(16000)
            writer.writeframes(b"\x00\x00" * 160)
        with pytest.raises(TranslationCompositionError, match="TRANSLATION_PATH_UNAVAILABLE"):
            compose_translation(source_format="WAV_BYTES", target_format="OGG_BYTES",
                source=fixture.getvalue(), source_ref="lab:ffmpeg-no-scope")
        assert result["counts"]["ffmpeg_audio_profile_qualified"] == 1
        ffmpeg = next(item for item in result["families"] if item.get("family") == "FFMPEG_AUDIO")
        assert ffmpeg["composition_verified"] is True
        assert ffmpeg["execution_scope"] == "SYNTHETIC_LAB_BYTES_TEMP_DIRECTORY_ONLY"
        image = next(item for item in result["families"] if item.get("family") == "FFMPEG_IMAGE")
        assert image["status"] == "PROFILE_QUALIFIED"
        assert image["decoded_rgba_pixels_equal"] is True


def test_ffmpeg_discovery_collects_native_codec_and_directional_format_catalogues():
    catalogue = discover_industrial_capabilities(include_catalogues=True)
    ffmpeg = catalogue["engine_catalogues"].get("ffmpeg")
    if ffmpeg is None:
        pytest.skip("FFmpeg is not installed")
    for kind in ("codecs", "encoders", "decoders", "muxers", "demuxers", "filters"):
        assert ffmpeg[kind]["record_count"] > 0
    assert "WAV_PCM_TO_OGG_VORBIS_FIXED_LAB_RECIPE" in ffmpeg["conversion_profiles"]
    assert "PNG_TO_LOSSLESS_WEBP_AND_REVERSE_FIXED_LAB_RECIPES" in ffmpeg["conversion_profiles"]


def test_format_aware_pillow_profiles_adapt_ico_blp_xbm_and_icns():
    result = qualify_pillow_family_profiles()
    decoders = {item["format"]: item for item in result["decoder_profiles"]}
    assert decoders["ICO"]["status"] == "PROFILE_QUALIFIED"
    assert decoders["BLP"]["status"] == "PROFILE_QUALIFIED"
    assert decoders["XBM"]["status"] == "PROFILE_QUALIFIED"
    assert decoders["ICNS"]["status"] == "PROFILE_QUALIFIED"
    assert decoders["ICO"]["dimensions"] == [32, 32]
    assert decoders["BLP"]["mode_profile"] in {"P", "RGB", "RGBA"}
    assert decoders["XBM"]["mode_profile"] == "1"
    assert decoders["ICNS"]["dimensions"] == [1024, 1024]
    assert decoders["MSP"]["mode_profile"] == "1"
    encoders = {item["format"]: item for item in result["encoder_profiles"]}
    assert encoders["MSP"]["status"] == "PROFILE_QUALIFIED"
    assert encoders["PALM"]["status"] == "PROFILE_QUALIFIED"
    assert encoders["PALM"]["output_validation"] == "FORMAT_HEADER_PROFILE_ONLY"
    assert encoders["PALM"]["directional_classification"] == "ENCODER_AVAILABLE_DECODER_UNAVAILABLE"
    assert result["pair_qualification_claimed"] is False
    assert result["counts"]["fixture_unavailable"] > 0
    assert all(item.get("structurally_unsupported_demonstrated") is False
               for item in result["encoder_profiles"] if item["status"] != "PROFILE_QUALIFIED")


def test_alternative_engine_retry_keeps_first_refusal_and_uses_second_engine():
    def fail(_value, _context):
        raise TranslationCompositionError("ENGINE_REFUSED_MODE_PROFILE")

    def succeed(value, _context):
        return {"converted": value}

    def edge(engine, fn):
        return {"source": "LAB_A", "target": "LAB_B", "engine": engine, "fn": fn,
            "loss": [], "inverse": "EXACT_INVERSE_FOR_TEST_PROFILE",
            "input_contract": {"representation": "LAB_A", "python_type": "dict",
                               "schema_id": "same-input"},
            "output_contract": {"representation": "LAB_B", "python_type": "dict",
                                "schema_id": "same-output"}}

    result = resolve_translation_with_alternatives(source_format="LAB_A", target_format="LAB_B",
        source={"x": 1}, source_ref="lab:alternative-engine",
        edges=[edge("ENGINE_A", fail), edge("ENGINE_B", succeed)])
    assert result["status"] == "TRANSLATION_RESOLVED"
    assert result["route_classification"] == "ALTERNATIVE_ENGINE_ROUTE"
    assert result["attempts"][0]["engine"] == "ENGINE_A"
    assert result["attempts"][-1]["engines"] == ["ENGINE_B"]
    assert result["composition"]["result"] == {"converted": {"x": 1}}
    assert result["authority"]["allowed_to_act"] is False


def test_preserved_source_reconstruction_is_explicit_not_an_intrinsic_inverse():
    source = b"synthetic-source-bytes"
    composed = compose_translation(source_format="BYTES_A", target_format="BYTES_B",
        source=source, source_ref="lab:preserved-source",
        edges=[{"source": "BYTES_A", "target": "BYTES_B", "engine": "TEST_COPY",
                "fn": lambda value, _context: value + b"-target", "loss": ["test-loss"],
                "inverse": "NOT_GENERALLY_INVERTIBLE",
                "input_contract": {"representation": "BYTES_A", "python_type": "bytes"},
                "output_contract": {"representation": "BYTES_B", "python_type": "bytes"}}])
    with pytest.raises(TranslationCompositionError, match="SOURCE_RETENTION_CONSENT_REQUIRED"):
        build_reconstruction_bundle(composed, source, source_retention_authorized=False)
    bundle = build_reconstruction_bundle(composed, source, source_retention_authorized=True)
    restored = restore_preserved_source(bundle, composed["result"])
    assert restored["source"] == source
    assert restored["reconstruction_class"] == "RESTORE_FROM_PRESERVED_SOURCE"
    assert restored["intrinsic_inverse"] is False


def test_python_docx_and_pypdf_extract_structures_without_external_conversion():
    from docx import Document
    from pypdf import PdfWriter

    document = Document()
    document.add_paragraph("lab paragraph")
    table = document.add_table(rows=1, cols=1)
    table.cell(0, 0).text = "lab cell"
    docx = BytesIO()
    document.save(docx)
    docx_result = compose_translation(source_format="DOCX_BYTES", target_format="IR_VALUE",
        source=docx.getvalue(), source_ref="lab:docx")
    assert [edge["engine"] for edge in docx_result["path"]] == [
        "PYTHON_DOCX_READER", "HISTORICAL_IR_L2_VALUE_ENCODER"]

    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    pdf = BytesIO()
    writer.write(pdf)
    pdf_result = compose_translation(source_format="PDF_BYTES", target_format="IR_VALUE",
        source=pdf.getvalue(), source_ref="lab:pdf")
    assert [edge["engine"] for edge in pdf_result["path"]] == [
        "PYPDF_TEXT_EXTRACTION", "HISTORICAL_IR_L2_VALUE_ENCODER"]
    assert verify_translation_composition(docx_result)["semantic_equivalence_verified"] is False


def test_openapi_declaration_composes_to_ir_without_claiming_observed_exchange():
    spec = {"openapi": "3.0.0", "paths": {"/items": {
        "get": {"operationId": "listItems", "responses": {"200": {"description": "ok"}}}}}}
    result = compose_translation(source_format="OPENAPI_DOCUMENT", target_format="IR_VALUE",
        source=spec, source_ref="lab:openapi")
    assert [step["target_format"] for step in result["path"]] == ["OPENAPI_OPERATIONS", "IR_VALUE"]
    assert result["epistemic_status"] == "STRUCTURALLY_PARSED_OR_COMPUTED_PER_EDGE"
    assert result["result"]["schema"] == "OBSIDIA_IR_L2_STRUCTURAL_V1"
    assert result["unknowns"] == ["SEMANTIC_INTENT_NOT_INFERRED", "CAUSALITY_NOT_INFERRED"]


def test_sqlite_plan_is_read_only_in_memory_and_composes_to_ir():
    result = compose_translation(source_format="SQL_SELECT", target_format="IR_VALUE",
        source="SELECT id FROM items WHERE id = 1",
        source_ref="lab:sql", context={"schema": ["CREATE TABLE items (id INTEGER)"]})
    assert [step["engine"] for step in result["path"]] == [
        "SQLITE_EXPLAIN_QUERY_PLAN", "HISTORICAL_IR_L2_VALUE_ENCODER"]
    assert result["result"]["schema"] == "OBSIDIA_IR_L2_STRUCTURAL_V1"


@pytest.mark.parametrize("query", ["DELETE FROM items", "INSERT INTO items VALUES (1)"])
def test_sql_mutating_statements_are_refused(query):
    with pytest.raises(TranslationCompositionError, match="SQL_READONLY_SELECT_REQUIRED"):
        compose_translation(source_format="SQL_SELECT", target_format="SQLITE_QUERY_PLAN",
            source=query, source_ref="lab:sql")


def test_unknown_or_incompatible_translation_route_fails_closed():
    with pytest.raises(TranslationCompositionError, match="TRANSLATION_PATH_UNAVAILABLE"):
        compose_translation(source_format="UNKNOWN", target_format="IR_VALUE",
            source={}, source_ref="lab:unknown")

