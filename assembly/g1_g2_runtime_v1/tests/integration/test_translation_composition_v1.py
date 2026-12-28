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
    discover_wsl_linux_environment,
    _wsl_wasm_edges, _wsl_pandoc_edges, _wsl_llvm_edges, _wsl_pandoc_transform,
    qualify_wsl_installed_transform_families, qualify_wsl_llvm_pass_catalogue,
    qualify_wsl_mlir_dialect_corpus, qualify_wsl_pandoc_format_matrix,
    qualify_wsl_wabt_binaryen_family,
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


def test_composition_verifier_binds_declared_target_to_last_edge():
    result = compose_translation(source_format="HTML_TEXT", target_format="IR_VALUE",
        source="<b>bound target</b>", source_ref="lab:target-binding")
    result["target_format"] = "FAKE"
    with pytest.raises(TranslationCompositionError, match="COMPOSITION_TARGET_EDGE_MISMATCH"):
        verify_translation_composition(result)


def test_composition_verifier_reconciles_cumulative_losses_and_path_cost():
    result = compose_translation(source_format="HTML_TEXT", target_format="IR_VALUE",
        source="<b>loss and cost</b>", source_ref="lab:path-cost")
    result["information_loss"] = []
    with pytest.raises(TranslationCompositionError, match="COMPOSITION_CUMULATIVE_LOSS_MISMATCH"):
        verify_translation_composition(result)
    result = compose_translation(source_format="HTML_TEXT", target_format="IR_VALUE",
        source="<b>loss and cost</b>", source_ref="lab:path-cost-2")
    result["path_selection_score"]["edge_count"] += 1
    with pytest.raises(TranslationCompositionError, match="COMPOSITION_PATH_COST_MISMATCH"):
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
    tested = result["counts"]["native_tool_family_profiles_tested"]
    qualified = result["counts"]["native_tool_family_profiles_qualified"]
    refused = result["counts"]["native_tool_family_profiles_refused_or_unavailable"]
    expected_status = "PROFILE_QUALIFICATION_COMPLETED" if tested == qualified else "PARTIAL_PROFILE_QUALIFICATION"
    assert result["status"] == expected_status
    assert refused == tested - qualified
    assert result["counts"]["installed_industrial_profiles_qualified"] == 31
    assert result["counts"]["llvm_pass_profiles_tested"] == 64
    assert result["counts"]["wsl_gdb_strace_lab_qualified"] == 1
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


def test_alternative_search_excludes_failed_edge_not_its_other_engine_transformations():
    def fail(_value, _context):
        raise TranslationCompositionError("ENGINE_REFUSED_PROFILE")

    def step(tag):
        return lambda value, _context: {"stage": tag, "value": value}

    def edge(source, target, engine, fn, schema_in, schema_out):
        return {"source": source, "target": target, "engine": engine, "fn": fn,
            "loss": [], "inverse": "EXACT_INVERSE_FOR_TEST_PROFILE",
            "profile_id": f"{source}-to-{target}-profile",
            "input_contract": {"representation": source, "python_type": "dict", "schema_id": schema_in},
            "output_contract": {"representation": target, "python_type": "dict", "schema_id": schema_out}}

    edges = [edge("A", "C", "M", fail, "a", "c"),
             edge("A", "B", "M", step("M_A_B"), "a", "b"),
             edge("B", "C", "N", step("N_B_C"), "b", "c")]
    result = resolve_translation_with_alternatives(source_format="A", target_format="C",
        source={"sample": 1}, source_ref="lab:edge-granularity", edges=edges)
    assert result["status"] == "TRANSLATION_RESOLVED"
    assert result["route_classification"] == "ALTERNATIVE_ENGINE_ROUTE"
    assert result["attempts"][0]["engine"] == "M"
    assert result["attempts"][0]["edge_identity"]
    assert result["attempts"][0]["failure_context_id"]
    assert result["attempts"][-1]["engines"] == ["M", "N"]
    assert result["composition"]["result"]["stage"] == "N_B_C"
    assert result["excluded_failed_engines"] == []
    assert result["attempts"][0]["edge_identity"] in result["excluded_failed_transformations"]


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


def test_wsl2_environment_ir_and_cross_platform_json_paths():
    profile = discover_wsl_linux_environment()
    if profile.get("status") != "PROFILE_CAPTURED":
        pytest.skip("Ubuntu WSL2 profile unavailable")
    assert profile["platform_claim"] == "WSL2_GUEST_NOT_NATIVE_LINUX_QUALIFICATION"
    assert profile["distribution"]["VERSION_ID"] == "24.04"
    assert profile["machine"] == "x86_64"
    assert profile["tools"]["gcc"]["status"] == "AVAILABLE"
    assert profile["tools"]["python3"]["status"] == "AVAILABLE"
    windows_ir = compose_translation(source_format="WINDOWS_ENVIRONMENT_QUERY", target_format="IR_VALUE",
        source="WINDOWS_LOCAL_READONLY", source_ref="lab:windows-platform-ir")
    linux_ir = compose_translation(source_format="LINUX_ENVIRONMENT_QUERY", target_format="IR_VALUE",
        source="WSL_USER_DISTRO_READONLY", source_ref="lab:wsl-platform-ir")
    verify_translation_composition(windows_ir)
    verify_translation_composition(linux_ir)
    win_to_linux = compose_translation(source_format="WINDOWS_ENVIRONMENT_QUERY", target_format="LINUX_JSON_TEXT",
        source="WINDOWS_LOCAL_READONLY", source_ref="lab:windows-ir-linux")
    linux_to_win = compose_translation(source_format="LINUX_ENVIRONMENT_QUERY", target_format="WINDOWS_JSON_TEXT",
        source="WSL_USER_DISTRO_READONLY", source_ref="lab:linux-ir-windows")
    verify_translation_composition(win_to_linux)
    verify_translation_composition(linux_to_win)
    assert [edge["target_format"] for edge in win_to_linux["path"]] == [
        "WINDOWS_ENVIRONMENT_REPORT", "IR_VALUE", "LINUX_JSON_TEXT"]
    assert [edge["target_format"] for edge in linux_to_win["path"]] == [
        "LINUX_ENVIRONMENT_REPORT", "IR_VALUE", "WINDOWS_JSON_TEXT"]
    assert win_to_linux["path"][-1]["platform_profile_id"] == profile["platform_profile_id"]


def test_wsl_python_ast_parses_without_executing_fixture(tmp_path):
    profile = discover_wsl_linux_environment()
    if profile.get("status") != "PROFILE_CAPTURED" or profile.get("tools", {}).get("python3", {}).get("status") != "AVAILABLE":
        pytest.skip("WSL Python unavailable")
    marker = tmp_path / "wsl_ast_probe_must_not_exist.txt"
    source = f"open({str(marker)!r}, 'w').write('executed')\n"
    result = compose_translation(source_format="PYTHON_SOURCE", target_format="IR_VALUE", source=source,
        source_ref="lab:wsl-ast-parse", context={"engine_allowlist": [
            "WSL2_CPYTHON_AST", "HISTORICAL_IR_L2_VALUE_ENCODER"]})
    verify_translation_composition(result)
    assert [edge["engine"] for edge in result["path"]] == [
        "WSL2_CPYTHON_AST", "HISTORICAL_IR_L2_VALUE_ENCODER"]
    assert result["path"][0]["platform_profile_id"] == profile["platform_profile_id"]
    assert not marker.exists()


@pytest.mark.parametrize("source_format,target,source", [
    ("PYTHON_SOURCE", "PYGMENTS_PYTHON_TOKENS", "value = 3  # structural token probe\n"),
    ("JAVASCRIPT_SOURCE", "PYGMENTS_JAVASCRIPT_TOKENS", "const value = 3;\n"),
    ("C_SOURCE", "PYGMENTS_C_TOKENS", "int value(void) { return 3; }\n"),
    ("MARKDOWN_TEXT", "MARKDOWN_IT_STRUCTURE", "# Heading\n\nA **small** paragraph.\n"),
    ("YAML_TEXT", "PYYAML_NODE_GRAPH", "base: &base\n  item: 3\ncopy: *base\n"),
])
def test_wsl_installed_lexers_and_structural_parsers_compose_to_ir(source_format,target,source):
    profile = discover_wsl_linux_environment()
    if profile.get("status") != "PROFILE_CAPTURED":
        pytest.skip("Ubuntu WSL2 unavailable")
    result = compose_translation(source_format=source_format, target_format="IR_VALUE", source=source,
        source_ref="lab:wsl-parser:" + target, context={"text_structure_target": target,
            "engine_allowlist": ["WSL2_" + target.replace("PYGMENTS_", "PYGMENTS_").replace("MARKDOWN_IT_STRUCTURE", "MARKDOWN_IT_COMMONMARK").replace("PYYAML_NODE_GRAPH", "PYYAML_SAFE_COMPOSE").replace("PYGMENTS_PYTHON_TOKENS", "PYGMENTS_PYTHON_LEXER").replace("PYGMENTS_JAVASCRIPT_TOKENS", "PYGMENTS_JAVASCRIPT_LEXER").replace("PYGMENTS_C_TOKENS", "PYGMENTS_C_LEXER"), "HISTORICAL_IR_L2_VALUE_ENCODER"]})
    verify_translation_composition(result)
    assert result["path"][0]["target_format"] == target
    native = result["path"][0]
    assert native["platform_profile_id"] == profile["platform_profile_id"]
    decoded = decode_ir_to_value(result["result"])
    if target.startswith("PYGMENTS_"):
        assert decoded["lossless_lexical_roundtrip"] is True
    if target == "MARKDOWN_IT_STRUCTURE":
        assert any(token["type"] == "heading_open" for token in decoded["tokens"])
    if target == "PYYAML_NODE_GRAPH":
        assert decoded["aliases_preserved_as_shared_node_references"] is True
        assert decoded["construction_performed"] is False


def test_wsl_node_syntax_check_does_not_execute_javascript(tmp_path):
    profile = discover_wsl_linux_environment()
    if profile.get("status") != "PROFILE_CAPTURED" or profile.get("tools", {}).get("node", {}).get("status") != "AVAILABLE":
        pytest.skip("WSL Node.js unavailable")
    marker = tmp_path / "node_check_must_not_exist.txt"
    source = f"require('fs').writeFileSync({json.dumps(str(marker))}, 'executed');\n"
    result = compose_translation(source_format="JAVASCRIPT_SOURCE", target_format="NODE_SYNTAX_CHECK",
        source=source, source_ref="lab:wsl-node-check")
    verify_translation_composition(result)
    assert result["result"]["status"] == "SYNTAX_VALID"
    assert result["result"]["source_executed"] is False
    assert result["result"]["ast_or_ir_exposed"] is False
    assert not marker.exists()


def test_platform_catalogue_separates_windows_wsl_and_unavailable_targets():
    catalogue = discover_industrial_capabilities(include_catalogues=False)
    platforms = catalogue["platform_environments"]
    assert platforms["windows_host"]["status"] == "PROFILE_CAPTURED"
    assert platforms["linux_wsl"]["status"] == "PROFILE_CAPTURED"
    assert platforms["linux_wsl"]["platform_claim"] == "WSL2_GUEST_NOT_NATIVE_LINUX_QUALIFICATION"
    assert platforms["macos"]["status"] == "NOT_DETECTED_OR_QUALIFIED"
    assert platforms["android"]["status"] == "NOT_DETECTED_OR_QUALIFIED"
    assert platforms["ios"]["status"] == "NOT_DETECTED_OR_QUALIFIED"
    assert "gcc" in catalogue["platform_comparison"]["windows_host_tools_available"]
    assert "gcc" in catalogue["platform_comparison"]["wsl_linux_tools_available"]


@pytest.mark.parametrize("target", [
    "LINUX_GCC_PREPROCESSED", "LINUX_GCC_GIMPLE", "LINUX_GCC_RTL", "LINUX_GCC_ASSEMBLY",
    "LINUX_ELF_OBJECT", "LINUX_ELF_HEADER", "LINUX_ELF_SYMBOLS", "LINUX_ELF_SECTIONS",
    "LINUX_ELF_RELOCATIONS", "LINUX_ELF_DISASSEMBLY", "LINUX_ELF_STRINGS",
    "LINUX_GCC_DEPENDENCIES", "LINUX_FILE_TYPE",
])
def test_wsl_gcc_binutils_family_profiles_are_bounded_and_do_not_execute(target):
    profile = discover_wsl_linux_environment()
    if profile.get("status") != "PROFILE_CAPTURED" or profile.get("tools", {}).get("gcc", {}).get("status") != "AVAILABLE":
        pytest.skip("WSL GCC unavailable")
    source = "int add(int a, int b) { return a + b; }\n"
    result = compose_translation(source_format="C_SOURCE", target_format=target, source=source,
        source_ref="lab:wsl-gcc-" + target,
        context={"execution_scope": "LABORATORY", "gcc_target": target,
                 "allow_losses": ["C_SOURCE_LEXICAL_FORM_AND_HIGH_LEVEL_INTENT_NOT_PRESERVED"]})
    verified = verify_translation_composition(result)
    native = result["result"]
    assert verified["status"] == "COMPOSITION_ENVELOPE_VERIFIED"
    assert native["representation"] == target
    assert native["source_executed"] is False
    assert native["linked"] is False
    assert native["temporary_files_removed"] is True
    assert result["path"][0]["platform_profile_id"] == profile["platform_profile_id"]
    if target == "LINUX_ELF_OBJECT":
        assert native["native_output"]["elf_magic"] == "7f454c46"


def test_existing_elf_object_projects_directly_without_requiring_source():
    profile = discover_wsl_linux_environment()
    if profile.get("status") != "PROFILE_CAPTURED" or profile.get("tools", {}).get("gcc", {}).get("status") != "AVAILABLE":
        pytest.skip("WSL GCC unavailable")
    source = "int add(int a, int b) { return a + b; }\n"
    loss = ["C_SOURCE_LEXICAL_FORM_AND_HIGH_LEVEL_INTENT_NOT_PRESERVED"]
    obj = compose_translation(source_format="C_SOURCE", target_format="LINUX_ELF_OBJECT",
        source=source, source_ref="lab:elf-object-projection-source",
        context={"execution_scope": "LABORATORY", "gcc_target": "LINUX_ELF_OBJECT",
                 "allow_losses": loss})["result"]
    projected = compose_translation(source_format="LINUX_ELF_OBJECT", target_format="LINUX_ELF_SYMBOLS",
        source=obj, source_ref="lab:existing-elf-object-symbols",
        context={"execution_scope": "LABORATORY", "elf_object_target": "LINUX_ELF_SYMBOLS"})
    assert projected["path"][0]["source_format"] == "LINUX_ELF_OBJECT"
    assert projected["path"][0]["engine"] == "WSL2_GNU_BINUTILS_OBJECT_PROJECTION"
    assert " add" in projected["result"]["native_output"]
    assert projected["result"]["input_object_sha256"] == obj["native_output"]["sha256"]
    assert projected["result"]["source_executed"] is False
    assert "OS_SANDBOX_NOT_ESTABLISHED" in projected["result"]["process_isolation"]


def test_existing_coff_object_projects_directly_without_requiring_source():
    import platform
    import shutil
    if platform.system() != "Windows" or not shutil.which("gcc"):
        pytest.skip("Windows MinGW GCC unavailable")
    source = "int add(int a, int b) { return a + b; }\n"
    loss = ["C_SOURCE_LEXICAL_FORM_AND_HIGH_LEVEL_INTENT_NOT_PRESERVED"]
    obj = compose_translation(source_format="C_SOURCE", target_format="WINDOWS_COFF_OBJECT",
        source=source, source_ref="lab:coff-object-projection-source",
        context={"execution_scope": "LABORATORY", "gcc_target": "WINDOWS_COFF_OBJECT",
                 "allow_losses": loss})["result"]
    projected = compose_translation(source_format="WINDOWS_COFF_OBJECT", target_format="WINDOWS_COFF_SYMBOLS",
        source=obj, source_ref="lab:existing-coff-object-symbols",
        context={"execution_scope": "LABORATORY", "coff_object_target": "WINDOWS_COFF_SYMBOLS"})
    assert projected["path"][0]["source_format"] == "WINDOWS_COFF_OBJECT"
    assert projected["path"][0]["engine"] == "WINDOWS_GNU_OBJDUMP_OBJECT_PROJECTION"
    assert "add" in projected["result"]["native_output"]
    assert projected["result"]["input_object_sha256"] == obj["native_output"]["sha256"]
    assert projected["result"]["source_executed"] is False
    assert "OS_SANDBOX_NOT_ESTABLISHED" in projected["result"]["process_isolation"]


@pytest.mark.parametrize("source,target,context_key,context_value,engine", [
    ("int add(void) { __asm__(\".include /etc/passwd\"); return 0; }\n",
     "LINUX_ELF_OBJECT", "gcc_target", "LINUX_ELF_OBJECT", "WSL2_GCC_BINUTILS_FIXED_PROFILE"),
    ("int add(void) { __asm__(\".include C:/Users/User/secret\"); return 0; }\n",
     "WINDOWS_COFF_OBJECT", "gcc_target", "WINDOWS_COFF_OBJECT", "WINDOWS_MINGW_GCC_BINUTILS_FIXED_PROFILE"),
])
def test_gcc_lab_profiles_refuse_inline_assembler_file_access(source, target, context_key, context_value, engine):
    import platform
    import shutil
    if engine.startswith("WSL") and discover_wsl_linux_environment().get("status") != "PROFILE_CAPTURED":
        pytest.skip("Ubuntu WSL2 unavailable")
    if engine.startswith("WINDOWS") and (platform.system() != "Windows" or not shutil.which("gcc")):
        pytest.skip("Windows MinGW GCC unavailable")
    with pytest.raises(TranslationCompositionError, match="INLINE_ASSEMBLER_DIRECTIVE_REFUSED"):
        compose_translation(source_format="C_SOURCE", target_format=target,
            source=source, source_ref="lab:inline-assembler-refusal",
            context={"execution_scope": "LABORATORY", context_key: context_value,
                "allow_losses": ["C_SOURCE_LEXICAL_FORM_AND_HIGH_LEVEL_INTENT_NOT_PRESERVED"],
                "engine_allowlist": [engine]})


@pytest.mark.parametrize("target", [
    "WINDOWS_GCC_PREPROCESSED", "WINDOWS_GCC_GIMPLE", "WINDOWS_GCC_RTL",
    "WINDOWS_GCC_ASSEMBLY", "WINDOWS_COFF_OBJECT", "WINDOWS_COFF_HEADER",
    "WINDOWS_COFF_SYMBOLS", "WINDOWS_COFF_SECTIONS", "WINDOWS_COFF_RELOCATIONS",
    "WINDOWS_COFF_DISASSEMBLY", "WINDOWS_GCC_DEPENDENCIES", "WINDOWS_COFF_FILE_TYPE",
])
def test_windows_mingw_gcc_binutils_family_profiles_are_bounded(target):
    import platform
    import shutil
    if platform.system() != "Windows" or not shutil.which("gcc"):
        pytest.skip("Windows MinGW GCC unavailable")
    source = "int add(int a, int b) { return a + b; }\n"
    result = compose_translation(source_format="C_SOURCE", target_format=target, source=source,
        source_ref="lab:windows-gcc-" + target,
        context={"execution_scope": "LABORATORY", "gcc_target": target,
                 "allow_losses": ["C_SOURCE_LEXICAL_FORM_AND_HIGH_LEVEL_INTENT_NOT_PRESERVED"]})
    verify_translation_composition(result)
    native = result["result"]
    assert native["representation"] == target
    assert native["source_executed"] is False
    assert native["linked"] is False
    assert native["temporary_files_removed"] is True
    assert native["target_triple"] == "x86_64-w64-mingw32"
    if target == "WINDOWS_COFF_OBJECT":
        assert native["native_output"]["format"] == "WINDOWS_MINGW_COFF_OBJECT_BYTES_BASE64"
        assert native["native_output"]["elf_magic_match"] is False


def test_cross_platform_gcc_to_ir_routes_preserve_pe_elf_distinction():
    import platform
    import shutil
    if platform.system() != "Windows" or not shutil.which("gcc"):
        pytest.skip("Windows MinGW GCC unavailable")
    if discover_wsl_linux_environment().get("status") != "PROFILE_CAPTURED":
        pytest.skip("Ubuntu WSL2 unavailable")
    source = "int add(int a, int b) { return a + b; }\n"
    loss = ["C_SOURCE_LEXICAL_FORM_AND_HIGH_LEVEL_INTENT_NOT_PRESERVED"]
    windows_to_linux = compose_translation(source_format="C_SOURCE", target_format="LINUX_JSON_TEXT",
        source=source, source_ref="lab:windows-coff-ir-linux-json",
        context={"execution_scope": "LABORATORY", "gcc_target": "WINDOWS_COFF_OBJECT",
            "allow_losses": loss, "engine_allowlist": ["WINDOWS_MINGW_GCC_BINUTILS_FIXED_PROFILE",
                "HISTORICAL_IR_L2_VALUE_ENCODER", "WSL2_PYTHON_JSON_STANDARD_LIBRARY"]})
    linux_to_windows = compose_translation(source_format="C_SOURCE", target_format="WINDOWS_JSON_TEXT",
        source=source, source_ref="lab:linux-elf-ir-windows-json",
        context={"execution_scope": "LABORATORY", "gcc_target": "LINUX_ELF_OBJECT",
            "allow_losses": loss, "engine_allowlist": ["WSL2_GCC_BINUTILS_FIXED_PROFILE",
                "HISTORICAL_IR_L2_VALUE_ENCODER", "WINDOWS_PYTHON_JSON_STANDARD_LIBRARY"]})
    verify_translation_composition(windows_to_linux)
    verify_translation_composition(linux_to_windows)
    assert [edge["target_format"] for edge in windows_to_linux["path"]] == [
        "WINDOWS_COFF_OBJECT", "IR_VALUE", "LINUX_JSON_TEXT"]
    assert [edge["target_format"] for edge in linux_to_windows["path"]] == [
        "LINUX_ELF_OBJECT", "IR_VALUE", "WINDOWS_JSON_TEXT"]
    win_value = json.loads(windows_to_linux["result"])
    linux_value = json.loads(linux_to_windows["result"])
    # Cross-platform serialization must preserve the shared IR payload exactly.
    windows_ir = compose_translation(
        source_format="C_SOURCE", target_format="IR_VALUE", source=source,
        source_ref="lab:windows-ir-reference", context={"execution_scope": "LABORATORY",
            "gcc_target": "WINDOWS_COFF_OBJECT", "allow_losses": loss,
            "engine_allowlist": ["WINDOWS_MINGW_GCC_BINUTILS_FIXED_PROFILE",
                "HISTORICAL_IR_L2_VALUE_ENCODER"]})
    linux_ir = compose_translation(
        source_format="C_SOURCE", target_format="IR_VALUE", source=source,
        source_ref="lab:linux-ir-reference", context={"execution_scope": "LABORATORY",
            "gcc_target": "LINUX_ELF_OBJECT", "allow_losses": loss,
            "engine_allowlist": ["WSL2_GCC_BINUTILS_FIXED_PROFILE",
                "HISTORICAL_IR_L2_VALUE_ENCODER"]})
    windows_reference = decode_ir_to_value(windows_ir["result"])
    linux_reference = decode_ir_to_value(linux_ir["result"])
    # Compiler argv includes unique temporary-directory paths. Compare all
    # structural output fields and normalize only those ephemeral path tokens.
    def normalized_compiler_value(value):
        value = dict(value)
        args = value.get("tool_args")
        if isinstance(args, list):
            value["tool_args"] = [Path(arg).name if isinstance(arg, str) and
                ("p1-" in arg.lower() or "\\temp\\" in arg.lower() or "/tmp/" in arg)
                else arg for arg in args]
        return value
    assert normalized_compiler_value(win_value) == normalized_compiler_value(windows_reference)
    assert normalized_compiler_value(linux_value) == normalized_compiler_value(linux_reference)
    assert win_value["native_output"]["format"] == "WINDOWS_MINGW_COFF_OBJECT_BYTES_BASE64"
    assert win_value["native_output"]["elf_magic_match"] is False
    assert linux_value["native_output"]["format"] == "ELF_OBJECT_BYTES_BASE64"
    assert linux_value["native_output"]["elf_magic"] == "7f454c46"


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


def test_wabt_edge_discovery_is_independent_of_document_adapter_context():
    tools = {name: {"status": "AVAILABLE", "version_line": "fixture-version"}
             for name in ("wat2wasm", "wasm2wat", "wasm-validate", "wasm-objdump", "wasm-opt")}
    edges = _wsl_wasm_edges({"tools": tools, "platform_profile_id": "fixture-wsl"})
    assert len(edges) == 14
    assert any(edge["target"]=="IR_OPERATIONAL_STRUCTURE" and
        edge["engine"]=="WABT_NATIVE_DISASSEMBLY_CANDIDATE_BINDING" for edge in edges)
    assert all(edge["required_context"] == {"execution_scope": "LABORATORY"}
               for edge in edges if edge["engine"] == "WSL2_WABT_BINARYEN_FIXED_FAMILY_ADAPTER")


def test_pandoc_edge_discovery_preserves_fixed_reader_and_writer_context():
    edges = _wsl_pandoc_edges({"tools": {"pandoc": {
        "status": "AVAILABLE", "version_line": "fixture-pandoc"}},
        "platform_profile_id": "fixture-wsl"})
    readers = [edge for edge in edges if edge["source"] == "PANDOC_DOCUMENT_TEXT"]
    writers = [edge for edge in edges if edge["source"] == "PANDOC_AST"]
    assert len(readers) == 4
    assert len(writers) == 4  # one IR edge plus the three native writers
    assert {edge["required_context"]["pandoc_reader"] for edge in readers} == {
        "markdown", "commonmark", "html", "latex"}
    assert all(edge["required_context"]["execution_scope"] == "LABORATORY"
               for edge in readers)
    selected = {}
    for reader in ("markdown", "commonmark", "html", "latex"):
        path = select_transformation_path("PANDOC_DOCUMENT_TEXT", "PANDOC_AST", edges=edges,
            context={"execution_scope": "LABORATORY", "pandoc_reader": reader})
        selected[reader] = path[0]["profile_id"]
    assert selected == {reader: "PANDOC_FIXED_READER_" + reader for reader in selected}
    native_writers = [edge for edge in writers if edge["engine"] == "WSL2_PANDOC_AST_WRITER_FAMILY_ADAPTER"]
    assert {edge["required_context"]["pandoc_writer"] for edge in native_writers} == {
        "html", "markdown", "latex"}


def test_pandoc_fixed_reader_refuses_context_mismatch_before_transport():
    with pytest.raises(TranslationCompositionError, match="PANDOC_READER_CONTEXT_EDGE_MISMATCH"):
        _wsl_pandoc_transform("# hi", {"execution_scope": "LABORATORY", "pandoc_reader": "html"},
            source_format="PANDOC_DOCUMENT_TEXT", reader="markdown", target="json")


def test_pandoc_discriminating_reader_matrix_qualifies_actual_ast_markers():
    result = qualify_wsl_pandoc_format_matrix()
    if result["status"] == "UNAVAILABLE":
        pytest.skip("Ubuntu WSL Pandoc is not installed")
    assert result["profiles_tested"] == result["profiles_qualified"] == 12
    assert all(row["reader_selection_verified"] for row in result["reader_writer_profiles"])
    assert {row["reader_receipt"] for row in result["reader_writer_profiles"]} == {
        "markdown", "commonmark", "html", "latex"}


def test_installed_wsl_family_qualification_is_explicit_about_availability():
    result = qualify_wsl_installed_transform_families()
    assert result["platform_claim"] == "WSL2_GUEST_NOT_NATIVE_LINUX_QUALIFICATION"
    assert result["profiles_tested"] == len(result["profiles"])
    assert result["profiles_qualified"] + result["profiles_refused_or_unavailable"] == result["profiles_tested"]
    assert result["programs_or_modules_executed"] is False


def test_llvm_catalogue_selected_native_pass_pipeline_composes_and_records_parameters():
    profile=discover_wsl_linux_environment()
    if profile.get("tools",{}).get("opt",{}).get("status")!="AVAILABLE":
        pytest.skip("Ubuntu WSL LLVM opt is not installed")
    result=compose_translation(source_format="C_SOURCE",target_format="LLVM_OPTIMIZED_IR_TEXT",
        source="int add(int a, int b) { return a + b; }\n",source_ref="lab:llvm-native-pass-pipeline",
        context={"execution_scope":"LABORATORY","llvm_passes":["mem2reg","instcombine"]})
    verify_translation_composition(result)
    assert result["result"]["representation"]=="LLVM_OPTIMIZED_IR_TEXT"
    assert result["result"]["tool_args"][1]=="-passes=mem2reg,instcombine"
    assert result["result"]["source_executed"] is False
    assert result["result"]["linked"] is False


def test_llvm_adapter_rejects_pass_names_absent_from_native_catalogue():
    profile=discover_wsl_linux_environment()
    if profile.get("tools",{}).get("opt",{}).get("status")!="AVAILABLE":
        pytest.skip("Ubuntu WSL LLVM opt is not installed")
    with pytest.raises(TranslationCompositionError,match="LLVM_PASS_NOT_IN_NATIVE_CATALOGUE"):
        compose_translation(source_format="C_SOURCE",target_format="LLVM_OPTIMIZED_IR_TEXT",
            source="int value(void) { return 1; }\n",source_ref="lab:llvm-unknown-pass",
            context={"execution_scope":"LABORATORY","llvm_passes":["p1-not-a-real-pass"]})


def test_llvm_native_multistage_roundtrips_and_existing_object_projections():
    profile=discover_wsl_linux_environment()
    tools=profile.get("tools",{})
    if tools.get("opt",{}).get("status")!="AVAILABLE" or tools.get("llvm-mc",{}).get("status")!="AVAILABLE":
        pytest.skip("Ubuntu WSL LLVM transformation tools are not installed")
    source="define i32 @sum(i32 %a, i32 %b) { entry: %v = add i32 %a, %b\n ret i32 %v }\n"
    ctx={"execution_scope":"LABORATORY"}
    bitcode=compose_translation(source_format="LLVM_IR_TEXT",target_format="LLVM_BITCODE",
        source=source,source_ref="lab:llvm-ir-bitcode",context=ctx)
    verify_translation_composition(bitcode)
    back=compose_translation(source_format="LLVM_BITCODE",target_format="LLVM_IR_TEXT",
        source=bitcode["result"],source_ref="lab:llvm-bitcode-ir",context=ctx)
    verify_translation_composition(back)
    optimized_ir=compose_translation(source_format="LLVM_IR_TEXT",target_format="LLVM_OPTIMIZED_IR_TEXT",
        source=source,source_ref="lab:llvm-optimize-ir",context=ctx)
    optimized=compose_translation(source_format="LLVM_OPTIMIZED_IR_TEXT",target_format="LLVM_BITCODE",
        source=optimized_ir["result"],source_ref="lab:llvm-optimized-ir-bitcode",context=ctx)
    verify_translation_composition(optimized)
    assembly=compose_translation(source_format="LLVM_IR_TEXT",target_format="LLVM_ASSEMBLY",
        source=source,source_ref="lab:llvm-ir-assembly",context=ctx)
    obj=compose_translation(source_format="LLVM_ASSEMBLY",target_format="LLVM_ELF_OBJECT",
        source=assembly["result"],source_ref="lab:llvm-assembly-object",context=ctx)
    symbols=compose_translation(source_format="LLVM_ELF_OBJECT",target_format="LLVM_OBJECT_SYMBOLS",
        source=obj["result"],source_ref="lab:llvm-object-symbols",context=ctx)
    verify_translation_composition(symbols)
    assert back["result"]["representation"]=="LLVM_IR_TEXT"
    assert optimized["result"]["representation"]=="LLVM_BITCODE"
    assert obj["result"]["representation"]=="LLVM_ELF_OBJECT"
    assert "sum" in symbols["result"]["native_output"]
    assert all(step["engine"].startswith(("WSL2_LLVM", "LLVM_NATIVE")) for step in obj["path"])
    assert all(step["source_executed"] is False and step["linked"] is False
        for result in (bitcode,back,optimized_ir,optimized,assembly,obj,symbols) for step in [result["result"]]
        if type(step) is dict and "source_executed" in step)
    optimized_bc=compose_translation(source_format="LLVM_BITCODE",target_format="LLVM_OPTIMIZED_BITCODE",
        source=bitcode["result"],source_ref="lab:llvm-bitcode-opt",context=ctx)
    optimized_back=compose_translation(source_format="LLVM_OPTIMIZED_BITCODE",target_format="LLVM_OPTIMIZED_IR_TEXT",
        source=optimized_bc["result"],source_ref="lab:llvm-opt-bitcode-ir",context=ctx)
    verify_translation_composition(optimized_back)
    assert optimized_back["result"]["representation"]=="LLVM_OPTIMIZED_IR_TEXT"


def test_mlir_lowering_composes_to_native_llvm_bitcode():
    profile=discover_wsl_linux_environment()
    if profile.get("tools",{}).get("mlir-translate-18",{}).get("status")!="AVAILABLE":
        pytest.skip("Ubuntu WSL MLIR translation tools are not installed")
    source="module { llvm.func @add(%a: i32, %b: i32) -> i32 { %sum = llvm.add %a, %b : i32 llvm.return %sum : i32 } }\n"
    result=compose_translation(source_format="MLIR_TEXT",target_format="LLVM_BITCODE",
        source=source,source_ref="lab:mlir-lowering-llvm-bitcode",context={"execution_scope":"LABORATORY"})
    verify_translation_composition(result)
    assert [edge["target_format"] for edge in result["path"]]==["LLVM_IR_TEXT","LLVM_BITCODE"]
    payload=result["result"]["native_output"]
    assert payload["format"]=="LLVM_BITCODE_BYTES_BASE64"
    assert result["result"]["source_executed"] is False


def test_llvm_wasm_backend_composes_with_wabt_object_projection_without_linking():
    profile=discover_wsl_linux_environment()
    targets=profile.get("tools",{}).get("clang-target-catalogue",{}).get("output","")
    if "wasm32" not in targets or profile.get("tools",{}).get("wasm-objdump",{}).get("status")!="AVAILABLE":
        pytest.skip("LLVM wasm32 backend or WABT inspector is not installed")
    source="define i32 @sum(i32 %a, i32 %b) { %v = add i32 %a, %b ret i32 %v }\n"
    result=compose_translation(source_format="LLVM_IR_TEXT",target_format="WASM_OBJECT_DISASSEMBLY",
        source=source,source_ref="lab:llvm-wasm-object-wabt",context={"execution_scope":"LABORATORY"})
    verify_translation_composition(result)
    assert [edge["target_format"] for edge in result["path"]]==[
        "WASM_RELOCATABLE_OBJECT","WASM_OBJECT_DISASSEMBLY"]
    assert "format wasm" in result["result"]["native_output"]
    assert "linking" in result["result"]["native_output"]
    assert profile["tools"].get("wasm-ld",{}).get("status")=="AVAILABLE"
    assert all("NOT_FINAL_MODULE" in loss for loss in result["information_loss"]
        if "TARGET_SPECIFIC_OBJECT" in loss)


def test_llvm_lld_wabt_complete_link_validation_wat_and_reencoding_chain():
    profile=discover_wsl_linux_environment()
    tools=profile.get("tools",{})
    if tools.get("wasm-ld",{}).get("status")!="AVAILABLE" or tools.get("wasm-validate",{}).get("status")!="AVAILABLE":
        pytest.skip("LLD and WABT are required for the native WebAssembly linking chain")
    source="define i32 @sum(i32 %a, i32 %b) { %v = add i32 %a, %b ret i32 %v }\n"
    linked=compose_translation(source_format="LLVM_IR_TEXT",target_format="WASM_BINARY",
        source=source,source_ref="lab:llvm-lld-final-module",context={"execution_scope":"LABORATORY"})
    verify_translation_composition(linked)
    assert [edge["target_format"] for edge in linked["path"]]==["WASM_RELOCATABLE_OBJECT","WASM_BINARY"]
    assert linked["result"]["linked"] is True
    assert linked["result"]["module_instantiated"] is False
    validation=compose_translation(source_format="WASM_BINARY",target_format="WASM_VALIDATION_REPORT",
        source=linked["result"],source_ref="lab:linked-wasm-validation",context={"execution_scope":"LABORATORY"})
    assert validation["result"]["native_output"]["valid"] is True
    wat=compose_translation(source_format="WASM_BINARY",target_format="WAT_TEXT",
        source=linked["result"],source_ref="lab:linked-wasm-wat",context={"execution_scope":"LABORATORY"})
    assert "(module" in wat["result"]["native_output"]
    reencoded=compose_translation(source_format="WAT_TEXT",target_format="WASM_BINARY",
        source=wat["result"]["native_output"],source_ref="lab:wasm-wat-roundtrip",context={"execution_scope":"LABORATORY"})
    check=compose_translation(source_format="WASM_BINARY",target_format="WASM_VALIDATION_REPORT",
        source=reencoded["result"],source_ref="lab:wasm-reencoded-validation",context={"execution_scope":"LABORATORY"})
    assert check["result"]["native_output"]["valid"] is True
    assert reencoded["result"]["module_instantiated"] is False


def test_llvm_native_operations_project_to_historical_ir_primitives_without_execution():
    source=("@global_state = global i32 0\n"
        "define i32 @read_then_call(i32* %ptr, i32 %arg) {\n"
        "entry:\n  %sum = add i32 %arg, 1 ; load call\n"
        "  %v = load i32, i32* %ptr\n"
        "  %r = call i32 @callee(i32 %arg)\n"
        "  %cond = icmp eq i32 %v, %r\n"
        "  br i1 true, label %0, label %no\n"
        "0:\n  store i32 %r, i32* %ptr\n  ret i32 %r\n"
        "no:\n  ret i32 %v\n}\n"
        "declare i32 @callee(i32)\n"
        "define void @spin() {\nentry: br label %loop\nloop: br label %loop\n}\n")
    result=compose_translation(source_format="LLVM_IR_TEXT",target_format="IR_OPERATIONAL_STRUCTURE",
        source=source,source_ref="lab:llvm-ir-operation-binding",context={"execution_scope":"LABORATORY"})
    projection=result["result"]["native_output"]
    assert projection["contract_status"]=="CANDIDATE_BINDING_NOT_HISTORICAL_GRAPH_CANON"
    assert projection["source_ir_spec_sha256"]=="5df672eeb8c354747dcece451c118e9654622a334d7cf9487929df24d657bded"
    assert {node["primitive"] for node in projection["nodes"]}>={"VALUE","FLOW","READ","WRITE","CALL","RETURN","COND"}
    assert projection["primitive_counts"]["READ"]==1
    assert projection["primitive_counts"]["CALL"]==1
    assert projection["primitive_counts"]["STATE"]==1
    assert projection["primitive_counts"]["LOOP"]==1
    assert any(block["label_is_numeric_or_unnamed"] for block in projection["native_module"]["basic_blocks"])
    assert all(value["native_class"]!="BASIC_BLOCK" for value in projection["native_module"]["values"])
    native_blocks={block["native_id"] for block in projection["native_module"]["basic_blocks"]}
    assert all(successor in native_blocks for instruction in projection["native_module"]["instructions"]
        for successor in instruction["successor_block_ids"])
    assert any(operand["native_class"]=="BASIC_BLOCK" and operand["native_id"] in native_blocks
        for instruction in projection["native_module"]["instructions"] for operand in instruction["operand_ids"])
    assert any(relation["relation"]=="LLVM_OPERAND_USES_VALUE"
        for relation in projection["native_module"]["relationships"])
    assert projection["source_text_preserved"]==source
    assert all(relation.get("causal") is False and relation.get("canonical") is False
        for relation in projection["native_module"]["relationships"])
    assert projection["authority"]=={"decision_authority":"KX108_ONLY","allowed_to_decide":False,
        "allowed_to_act":False,"execution_authorized":False,"readonly":True}
    assert result["result"]["source_executed"] is False


def test_llvm_c_api_rejects_invalid_ir_even_if_operation_words_appear():
    invalid="define i32 @bad() { entry: %x = add i32, call\n ret i32 0 }\n"
    with pytest.raises(TranslationCompositionError,match="LLVM_NATIVE_PARSE_REFUSED"):
        compose_translation(source_format="LLVM_IR_TEXT",target_format="IR_OPERATIONAL_STRUCTURE",
            source=invalid,source_ref="lab:llvm-invalid-ir-refusal",context={"execution_scope":"LABORATORY"})


def test_llvm_c_api_verifier_rejects_non_dominating_use_and_projects_native_error():
    invalid=("define i32 @bad(i1 %cond) {\nentry:\n  br i1 %cond, label %left, label %merge\n"
        "left:\n  %x = add i32 1, 2\n  br label %merge\nmerge:\n  ret i32 %x\n}\n")
    with pytest.raises(TranslationCompositionError,match="LLVM_NATIVE_VERIFY_REFUSED") as caught:
        compose_translation(source_format="LLVM_IR_TEXT",target_format="IR_OPERATIONAL_STRUCTURE",
            source=invalid,source_ref="lab:llvm-dominance-verifier",context={"execution_scope":"LABORATORY"})
    candidate=caught.value.native_error_ir_candidate
    assert candidate["node"]["primitive"]=="ERROR"
    assert candidate["node"]["epistemic_status"]=="NATIVE_TOOL_DIAGNOSTIC_CAPTURED"
    assert "does not dominate all uses" in candidate["node"]["payload"]["diagnostic_text"].lower()
    assert candidate["authority"]["allowed_to_act"] is False


def test_llvm_invoke_successors_are_preserved_as_static_exception_edges():
    source=("declare i32 @may_throw()\ndeclare i32 @__gxx_personality_v0(...)\n"
        "define i32 @invoke_probe() personality ptr @__gxx_personality_v0 {\nentry:\n"
        "  %v = invoke i32 @may_throw() to label %ok unwind label %lpad\n"
        "ok:\n  ret i32 %v\nlpad:\n  %lp = landingpad { ptr, i32 } cleanup\n  ret i32 0\n}\n")
    result=compose_translation(source_format="LLVM_IR_TEXT",target_format="IR_OPERATIONAL_STRUCTURE",
        source=source,source_ref="lab:llvm-invoke-successors",context={"execution_scope":"LABORATORY"})
    projection=result["result"]["native_output"]
    invoke=next(row for row in projection["native_module"]["instructions"]
        if "invoke" in row["native_text"])
    assert len(invoke["successor_block_ids"])==2
    assert all(successor in {block["native_id"] for block in projection["native_module"]["basic_blocks"]}
        for successor in invoke["successor_block_ids"])


def test_llvm_operation_route_uses_local_native_api_without_wsl_profile():
    profile=discover_wsl_linux_environment()
    if profile.get("status")!="PROFILE_CAPTURED": pytest.skip("Ubuntu WSL is required to exercise the Linux-native subprocess")
    root_windows=str(ROOT.resolve()).replace("\\", "/")
    drive, root_relative = root_windows.split(":/", 1)
    root_wsl=f"/mnt/{drive.lower()}/{root_relative}"
    script=("import sys,json;sys.path.insert(0,sys.argv[1]);import obsidia_translation_composition_v1 as m;"
        "m.discover_wsl_linux_environment=lambda:{'status':'UNAVAILABLE'};"
        "s='define i32 @f(i32 %x) { entry: %a = add i32 %x, 1 ; load call\\n ret i32 %a }\\n';"
        "r=m.compose_translation(source_format='LLVM_IR_TEXT',target_format='IR_OPERATIONAL_STRUCTURE',"
        "source=s,source_ref='lab:llvm-public-native-route',context={'execution_scope':'LABORATORY'});"
        "print(json.dumps({'engines':[x['engine'] for x in r['path']],"
        "'counts':r['result']['native_output']['primitive_counts'],"
        "'parser':r['result']['native_output']['parser_platform']}))")
    run=__import__('obsidia_translation_composition_v1')._wsl_fixed_command(
        ["--distribution",profile["distribution_entry"]["name"],"--exec","python3","-c",script,root_wsl],timeout=35)
    assert run.returncode==0,run.stderr.decode(errors="replace")[-600:]
    result=json.loads(run.stdout.decode("utf-8"))
    assert result["engines"]==["LOCAL_NATIVE_LLVM_C_API_OPERATION_PROJECTION"]
    assert result["parser"]=="LOCAL_NATIVE_LLVM_LIBRARY"


def test_mlir_native_operation_projection_uses_generic_printer_and_candidate_bindings():
    profile=discover_wsl_linux_environment()
    if profile.get("tools",{}).get("mlir-opt-18",{}).get("status")!="AVAILABLE":
        pytest.skip("Ubuntu WSL MLIR tools are required")
    source=("module {\n  func.func @add(%arg0: i32) -> i32 {\n"
        "    %c1 = arith.constant 1 : i32\n    %0 = arith.addi %arg0, %c1 : i32\n"
        "    func.return %0 : i32\n  }\n"
        "  func.func @identity(%0: i32) -> i32 {\n    func.return %0 : i32\n  }\n}\n")
    result=compose_translation(source_format="MLIR_TEXT",target_format="IR_OPERATIONAL_STRUCTURE",
        source=source,source_ref="lab:mlir-native-op-projection",context={"execution_scope":"LABORATORY"})
    projection=result["result"]["native_output"]
    assert projection["contract_status"]=="CANDIDATE_BINDING_NOT_HISTORICAL_GRAPH_CANON"
    assert projection["native_verification_performed"] is True
    assert projection["primitive_counts"]["RETURN"]==2
    assert projection["primitive_counts"]["VALUE"]>=2
    assert "arith.addi" in projection["native_printer_text_preserved"]
    function_rows=[row for row in projection["native_operations"] if row["native_operation"]=="func.func"]
    assert len(function_rows)==2
    identity_region=next(region["native_id"] for region in projection["regions"]
        if region["owner_operation_id"]==function_rows[1]["native_id"])
    identity_block=next(block for block in projection["blocks"] if block["region_id"]==identity_region)
    identity_return=next(row for row in projection["native_operations"]
        if row["native_operation"]=="func.return" and row["region_id"]==identity_region)
    identity_target=next(relation["to_native_id"] for relation in projection["relationships"]
        if relation["from_native_id"]==identity_return["native_id"] and
        relation["relation"]=="MLIR_NATIVE_RESULT_OPERAND_REFERENCE")
    assert identity_target in {arg["native_id"] for arg in identity_block["arguments"]}
    assert result["result"]["source_executed"] is False
    assert result["result"]["allowed_to_act"] is False


def test_wabt_native_operation_projection_preserves_static_wasm_instructions():
    profile=discover_wsl_linux_environment()
    if profile.get("tools",{}).get("wasm-objdump",{}).get("status")!="AVAILABLE":
        pytest.skip("Ubuntu WSL WABT tools are required")
    source='(module (func $f (param i32) (result i32) local.get 0 i32.const 1 i32.add) (export "f" (func $f)))'
    result=compose_translation(source_format="WAT_TEXT",target_format="IR_OPERATIONAL_STRUCTURE",
        source=source,source_ref="lab:wabt-native-op-projection",context={"execution_scope":"LABORATORY"})
    projection=result["result"]["native_output"]
    assert projection["contract_status"]=="CANDIDATE_BINDING_NOT_HISTORICAL_GRAPH_CANON"
    assert projection["functions"] and projection["instructions"]
    assert projection["types"] and projection["exports"]
    assert any(row["native_opcode"]=="i32.add" for row in projection["instructions"])
    assert projection["module_instantiated"] is False and projection["code_executed"] is False
    assert result["result"]["allowed_to_act"] is False
    rebuilt=compose_translation(source_format="IR_OPERATIONAL_STRUCTURE",target_format="WAT_TEXT",
        source=result["result"],source_ref="lab:wabt-ir-record-reconstruction",context={"execution_scope":"LABORATORY"})
    assert rebuilt["result"]["reconstruction_class"]=="STRUCTURAL_RECONSTRUCTION"
    assert rebuilt["result"]["source_original_used"] is False
    compiled=compose_translation(source_format="WAT_TEXT",target_format="WASM_BINARY",
        source=rebuilt["result"]["native_output"],source_ref="lab:wabt-reconstructed-wat",context={"execution_scope":"LABORATORY"})
    validated=compose_translation(source_format="WASM_BINARY",target_format="WASM_VALIDATION_REPORT",
        source=compiled["result"],source_ref="lab:wabt-reconstructed-wasm-validation",context={"execution_scope":"LABORATORY"})
    assert validated["result"]["native_output"]["valid"] is True
    assert compiled["result"]["module_instantiated"] is False


def test_wabt_projection_preserves_native_module_sections_and_control_relations():
    profile=discover_wsl_linux_environment()
    if profile.get("tools",{}).get("wasm-objdump",{}).get("status")!="AVAILABLE":
        pytest.skip("Ubuntu WSL WABT tools are required")
    source='''(module
      (type $host_type (func (result i32)))
      (import "env" "host" (func $host (type $host_type)))
      (table 1 1 funcref)
      (memory 1 2)
      (global $g (mut i32) (i32.const 0))
      (func $f (export "f") (param i32) (result i32)
        (block
          (local.get 0)
          (br_if 0))
        (if (result i32) (local.get 0)
          (then (call $host))
          (else (i32.const 7))))
      (export "mem" (memory 0)))'''
    result=compose_translation(source_format="WAT_TEXT",target_format="IR_OPERATIONAL_STRUCTURE",
        source=source,source_ref="lab:wabt-module-structure",context={"execution_scope":"LABORATORY"})
    projection=result["result"]["native_output"]
    sections={row["name"] for row in projection["sections"]}
    assert {"import","table","memory","global","export","code"} <= sections
    native_entries=projection["section_entries"]
    assert any(row["section"]=="import" and "env.host" in row["native_line"] for row in native_entries)
    assert any(row["section"]=="memory" and "initial=1" in row["native_line"] for row in native_entries)
    assert any(row["section"]=="table" and "funcref" in row["native_line"] for row in native_entries)
    relations=projection["operation_relations"]
    assert any(row["relation"]=="WASM_NATIVE_CONTROL_REGION_OPEN" and row.get("region_kind")=="WASM_CONTROL_IF" for row in relations)
    assert any(row["relation"]=="WASM_NATIVE_ELSE_FOR_IF" for row in relations)
    assert any(row["relation"]=="WASM_NATIVE_BRANCH_DEPTH_TARGET" and row["depth"]==0 for row in relations)
    assert any(row["relation"]=="WASM_NATIVE_DIRECT_CALL_TARGET" for row in relations)
    assert projection["module_instantiated"] is False and projection["code_executed"] is False
    assert result["result"]["allowed_to_act"] is False


def test_verified_ir_trace_events_time_and_errors_compose_without_epistemic_relabeling():
    from obsidia_ir_trace_v1 import LabProbe,capture_python_transition
    probe=LabProbe()
    def lab_action():
        probe.emit("EVENT",source_ref="lab:probe:event",payload={"event":"state-change"})
        return "ok"
    _,trace=capture_python_transition(lab_action,source_ref="lab:trace:event-time",probe=probe)
    projected=compose_translation(source_format="IR_TRACE",target_format="IR_OPERATIONAL_STRUCTURE",
        source=trace,source_ref="lab:verified-trace-projection",context={"execution_scope":"LABORATORY"})
    body=projected["result"]["native_output"]
    assert body["primitive_counts"]["EVENT"]==1
    assert body["primitive_counts"]["TIME"]==1
    event=next(item for item in body["events"] if item["primitive"]=="EVENT")
    assert event["epistemic_status"]=="APPLICATION_PROBE_CAPTURED_NOT_AUTHENTICATED"
    assert body["time_sources"][0]["unit"]=="nanoseconds"
    assert body["relations_semantic"]=="NEXT_IN_CAPTURE_ORDER_NOT_CAUSALITY"

    def lab_failure():
        raise ValueError("controlled lab failure")
    _,error_trace=capture_python_transition(lab_failure,source_ref="lab:trace:error")
    error_projection=compose_translation(source_format="IR_TRACE",target_format="IR_OPERATIONAL_STRUCTURE",
        source=error_trace,source_ref="lab:verified-error-trace",context={"execution_scope":"LABORATORY"})
    error_body=error_projection["result"]["native_output"]
    assert error_body["primitive_counts"]["ERROR"]==1
    assert next(item for item in error_body["events"] if item["primitive"]=="ERROR")["epistemic_status"]=="OBSERVED_IN_LOCAL_LAB"


def test_native_catalogue_qualification_runs_bounded_cross_family_profiles():
    profile=discover_wsl_linux_environment()
    if profile.get("tools",{}).get("opt",{}).get("status")!="AVAILABLE":
        pytest.skip("Ubuntu WSL LLVM opt is not installed")
    llvm=qualify_wsl_llvm_pass_catalogue(max_passes=64)
    mlir=qualify_wsl_mlir_dialect_corpus()
    pandoc=qualify_wsl_pandoc_format_matrix()
    wasm=qualify_wsl_wabt_binaryen_family()
    assert llvm["catalogue_pass_names_detected"] >= 200
    assert llvm["pass_profiles_tested"] == 64
    assert llvm["pass_profiles_qualified"] >= 50
    assert mlir["dialects_discovered"] >= 40 and mlir["profiles_tested"] == mlir["profiles_qualified"] == 11
    assert pandoc["profiles_tested"] == pandoc["profiles_qualified"] == 12
    assert wasm["profiles_tested"] == wasm["profiles_qualified"] == 24
    assert all(row.get("module_instantiated") is False and row.get("code_executed") is False
               for row in wasm["profiles"] if row["status"] == "PROFILE_QUALIFIED")


def test_wsl_static_file_transition_is_observed_by_strace_and_state_hash():
    from obsidia_translation_composition_v1 import qualify_wsl_gdb_strace_lab_profile
    from obsidia_linux_system_trace_adapter_v1 import project_wsl_strace_file_receipt
    result=qualify_wsl_gdb_strace_lab_profile()
    if result.get("status")=="UNAVAILABLE":
        pytest.skip(result.get("reason","WSL_GDB_STRACE_UNAVAILABLE"))
    assert result["status"]=="PROFILE_QUALIFIED"
    transition=result["filesystem_transition"]
    assert transition["existed_before"] is False
    assert transition["exists_after"] is True
    assert transition["contents_match"] is True
    assert transition["contents_sha256"]==transition["expected_contents_sha256"]
    assert transition["state_provenance"]=="FIXTURE_FILESYSTEM_STATE_READ_BY_HOST_AFTER_SANDBOX_EXIT"
    lines=transition["strace_lines"]
    assert sum('openat(' in line and '"/tmp/p1-file-transition"' in line for line in lines)==2
    assert sum('write(3, "P1_SYSTEM_FILE_LAB"' in line for line in lines)==1
    assert sum('read(3, "P1_SYSTEM_FILE_LAB"' in line for line in lines)==1
    assert all(" <" in line and " = " in line for line in lines)
    assert transition["time_source"]=="strace -ttt realtime epoch timestamp and -T syscall duration"
    assert result["isolation"]["windows_mount_visible_to_fixture"] is False
    assert result["user_files_modified"] is False
    assert result["network_available_to_fixture"] is False
    projected=project_wsl_strace_file_receipt(result,source_ref="lab:wsl-strace-file-transition")
    assert set(projected["verification"]["primitives"]) >= {"STATE","CALL","RETURN","TIME"}
    assert projected["native_calls"]==projected["native_returns"]==6
    operational=compose_translation(source_format="IR_TRACE",target_format="IR_OPERATIONAL_STRUCTURE",
        source=projected["ir"],source_ref="lab:wsl-file-operational-projection",
        context={"execution_scope":"LABORATORY"})
    counts=operational["result"]["native_output"]["primitive_counts"]
    assert counts["CALL"]==6 and counts["RETURN"]==6 and counts["TIME"]==6
    assert counts["STATE"]==2 and counts["EVENT"]==0
    assert operational["result"]["native_output"]["relations_semantic"]=="NEXT_IN_CAPTURE_ORDER_NOT_CAUSALITY"
    assert operational["result"]["allowed_to_act"] is False
    import copy
    malicious=copy.deepcopy(result)
    malicious["filesystem_transition"]["path"]="/mnt/c/Users/User/private.txt"
    with pytest.raises(ValueError,match="STRACE_FILE_STATE_RECEIPT_INVALID"):
        project_wsl_strace_file_receipt(malicious,source_ref="lab:wsl-strace-path-tamper")

