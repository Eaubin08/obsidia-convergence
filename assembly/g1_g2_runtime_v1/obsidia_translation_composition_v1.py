"""Composable, read-only adapters over installed industrial translators.

Candidate routing metadata is local to this module because no native
translation-path registry was found in the current P1 runtime. The adapters
reuse Python's AST/bytecode, lxml, SQLite EXPLAIN, and the historical IR L2
encoders. They never execute supplied Python or SQL operations.
"""
from __future__ import annotations

import ast
import hashlib
import base64
import importlib.metadata
import importlib.util
import json
import re
import sqlite3
import dis
import shutil
import subprocess
import warnings
import heapq
import zipfile
import tempfile
import os
import wave
import platform
import sys
from io import BytesIO
from functools import partial, lru_cache
from pathlib import Path
from typing import Any, Callable

from obsidia_ir_l2_v1 import (
    IR_SOURCE_SPEC_SHA256, IR_TOKENS, decode_ir_to_value, encode_json_text_to_ir, encode_value_to_ir,
)


CONTRACT_STATUS = "P1_TRANSLATION_EDGE_CANDIDATE_NOT_HISTORICAL_CANON"
_MAX_TEXT = 256_000


class TranslationCompositionError(ValueError):
    pass


def _sha(value: Any) -> str:
    def normalize(item: Any) -> Any:
        if type(item) is bytes:
            return {"$bytes_sha256": hashlib.sha256(item).hexdigest(), "length": len(item)}
        if type(item) is dict:
            return {str(key): normalize(child) for key, child in item.items()}
        if type(item) in (list, tuple):
            return [normalize(child) for child in item]
        return item
    if type(value) is bytes:
        return hashlib.sha256(value).hexdigest()
    raw = json.dumps(normalize(value), ensure_ascii=False, sort_keys=True,
                     separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _text(value: Any, label: str) -> str:
    if type(value) is not str or len(value.encode("utf-8")) > _MAX_TEXT:
        raise TranslationCompositionError(f"{label}_INVALID_OR_LIMIT")
    return value


def _python_ast(value: Any, context: dict[str, Any]) -> dict[str, Any]:
    source = _text(value, "PYTHON_SOURCE")
    tree = ast.parse(source, filename=str(context.get("source_ref", "<input>")))
    dump = ast.dump(tree, annotate_fields=True, include_attributes=True)
    return {"ast_dump": dump, "node_types": [type(node).__name__ for node in ast.walk(tree)],
            "source_sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(),
            "locations": [{"type": type(node).__name__, "lineno": getattr(node, "lineno", None),
                           "col_offset": getattr(node, "col_offset", None)}
                          for node in ast.walk(tree) if hasattr(node, "lineno")],
            "runtime_executed": False}


def _python_bytecode(value: Any, context: dict[str, Any]) -> dict[str, Any]:
    source = _text(value, "PYTHON_SOURCE")
    code = compile(source, str(context.get("source_ref", "<input>")), "exec",
                   dont_inherit=True, optimize=0)
    return {"python_implementation": __import__("platform").python_implementation(),
            "python_version": __import__("platform").python_version(),
            "instructions": [{"opname": item.opname, "argrepr": item.argrepr,
                              "offset": item.offset, "starts_line": item.starts_line}
                             for item in dis.get_instructions(code)],
            "bytecode_version_bound": True, "runtime_executed": False}


def _python_ast_to_ir(value: Any, context: dict[str, Any]) -> dict[str, Any]:
    return encode_value_to_ir(value, source_ref=str(context.get("source_ref", "local:python-ast")))


def python_static_transformation_graph(source: Any, *, source_ref: str) -> dict[str, Any]:
    """Expose static source/AST/bytecode correspondences without claiming effects."""
    text = _text(source, "PYTHON_SOURCE")
    tree = ast.parse(text, filename=source_ref)
    ast_nodes = list(ast.walk(tree))
    ids = {id(node): f"ast:{index}" for index, node in enumerate(ast_nodes)}
    nodes: list[dict[str, Any]] = [{
        "id": "source:0", "representation": "PYTHON_SOURCE",
        "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
    }]
    relations: list[dict[str, Any]] = []
    for index, node in enumerate(ast_nodes):
        node_id = ids[id(node)]
        span = {key: getattr(node, key, None) for key in
                ("lineno", "col_offset", "end_lineno", "end_col_offset")}
        nodes.append({"id": node_id, "representation": "PYTHON_AST_NODE",
                      "node_type": type(node).__name__, "span": span,
                      "static_only": True})
        if span["lineno"] is not None:
            relations.append({"from": "source:0", "to": node_id,
                              "relation": "PARSED_FROM_SOURCE_SPAN_CANDIDATE",
                              "basis": "PYTHON_AST_SOURCE_LOCATION", "causal": False})
    for parent in ast_nodes:
        for child in ast.iter_child_nodes(parent):
            relations.append({"from": ids[id(child)], "to": ids[id(parent)],
                              "relation": "AST_CHILD_OF_CANDIDATE",
                              "basis": "CPYTHON_AST_PARENT_CHILD", "causal": False})
    for node in ast_nodes:
        if isinstance(node, ast.Call):
            relations.append({"from": ids[id(node)], "to": ids[id(node.func)],
                              "relation": "CALL_TARGET_DECLARED_IN_AST",
                              "basis": "CALL_SYNTAX_ONLY_NOT_INVOKED", "causal": False})
    stores: dict[str, list[str]] = {}
    loads: dict[str, list[str]] = {}
    for node in ast_nodes:
        if isinstance(node, ast.Name):
            if isinstance(node.ctx, ast.Store):
                stores.setdefault(node.id, []).append(ids[id(node)])
            elif isinstance(node.ctx, ast.Load):
                loads.setdefault(node.id, []).append(ids[id(node)])
    for identifier, writers in stores.items():
        for writer in writers:
            for reader in loads.get(identifier, []):
                relations.append({"from": writer, "to": reader,
                                  "relation": "POTENTIAL_NAME_FLOW_CANDIDATE",
                                  "basis": "IDENTIFIER_TEXT_MATCH_ONLY",
                                  "semantic_binding_verified": False,
                                  "scope_resolution": "NOT_PERFORMED", "causal": False})
    code = compile(tree, source_ref, "exec", dont_inherit=True, optimize=0)
    instructions = list(dis.get_instructions(code))
    for index, instruction in enumerate(instructions):
        ins_id = f"bytecode:{index}"
        nodes.append({"id": ins_id, "representation": "CPYTHON_BYTECODE_INSTRUCTION",
                      "opname": instruction.opname, "offset": instruction.offset,
                      "line": instruction.starts_line,
                      "python_version_bound": True, "runtime_executed": False})
        if instruction.starts_line is not None:
            for node in ast_nodes:
                if getattr(node, "lineno", None) == instruction.starts_line:
                    relations.append({"from": ids[id(node)], "to": ins_id,
                                      "relation": "SOURCE_LINE_BYTECODE_CORRESPONDENCE_CANDIDATE",
                                      "basis": "CPYTHON_DIS_STARTS_LINE", "causal": False})
    body = {"schema": "P1_PYTHON_SOURCE_AST_BYTECODE_RELATIONS_CANDIDATE_V1",
            "contract_status": CONTRACT_STATUS, "source_ref": source_ref,
            "nodes": nodes, "relations": relations,
            "unknowns": ["NAME_BINDING_AND_SCOPE_NOT_RESOLVED",
                         "STATIC_ASSIGNMENT_IS_NOT_OBSERVED_STATE_CHANGE",
                         "BYTECODE_IS_PYTHON_VERSION_SPECIFIC"],
            "causal_relations_claimed": False, "execution_performed": False}
    body["graph_sha256"] = _sha(body)
    return body


def _html_dom(value: Any, context: dict[str, Any]) -> dict[str, Any]:
    source = _text(value, "HTML_TEXT")
    try:
        from lxml import html
    except ImportError as exc:
        raise TranslationCompositionError("LXML_NOT_INSTALLED") from exc
    root = html.fragment_fromstring(source, create_parent="div")
    def node(element: Any) -> dict[str, Any]:
        return {"tag": str(element.tag), "attributes": dict(sorted(element.attrib.items())),
                "text": element.text, "tail": element.tail,
                "children": [node(child) for child in list(element)]}
    tree = node(root)
    return {"tree": tree, "source_sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(),
            "parser": "lxml.html.fragment_fromstring", "fragment_container": True,
            "structure_only": True}


def _html_dom_to_ir(value: Any, context: dict[str, Any]) -> dict[str, Any]:
    return encode_value_to_ir(value, source_ref=str(context.get("source_ref", "local:html-dom")))


def _json_value_to_ir(value: Any, context: dict[str, Any]) -> dict[str, Any]:
    return encode_value_to_ir(value, source_ref=str(context.get("source_ref", "local:json")))


def _openapi_operations(value: Any, context: dict[str, Any]) -> dict[str, Any]:
    doc = value
    if type(doc) is str:
        doc = json.loads(_text(doc, "OPENAPI_DOCUMENT"))
    if type(doc) is not dict or type(doc.get("paths")) is not dict:
        raise TranslationCompositionError("OPENAPI_DOCUMENT_INVALID")
    operations = []
    for path, path_item in sorted(doc["paths"].items()):
        if type(path_item) is not dict:
            continue
        for method, operation in sorted(path_item.items()):
            if method.lower() in {"get", "put", "post", "delete", "options", "head", "patch", "trace"} and type(operation) is dict:
                operations.append({"path": path, "method": method.upper(),
                                   "operationId": operation.get("operationId"),
                                   "parameters": operation.get("parameters", path_item.get("parameters", [])),
                                   "requestBody": operation.get("requestBody"),
                                   "responses": operation.get("responses", {})})
    if not operations:
        raise TranslationCompositionError("OPENAPI_NO_OPERATIONS")
    return {"openapi_version": doc.get("openapi"), "operations": operations,
            "contract_status": "DECLARED_NOT_OBSERVED"}


def _sql_plan(value: Any, context: dict[str, Any]) -> dict[str, Any]:
    query = _text(value, "SQL_QUERY").strip()
    if not re.match(r"(?is)^(select|with)\b", query):
        raise TranslationCompositionError("SQL_READONLY_SELECT_REQUIRED")
    schema = context.get("schema", [])
    if type(schema) is not list or any(type(item) is not str or
            not re.match(r"(?is)^\s*create\s+table\b", item) for item in schema):
        raise TranslationCompositionError("SQL_LAB_SCHEMA_MUST_BE_CREATE_TABLE_ONLY")
    db = sqlite3.connect(":memory:")
    try:
        for ddl in schema:
            db.execute(ddl)
        db.set_authorizer(lambda action, arg1, arg2, dbname, trigger:
            sqlite3.SQLITE_OK if action in {
                sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION,
                getattr(sqlite3, "SQLITE_RECURSIVE", -999)} else sqlite3.SQLITE_DENY)
        plan = db.execute("EXPLAIN QUERY PLAN " + query).fetchall()
        return {"sqlite_version": sqlite3.sqlite_version,
                "plan_rows": [list(row) for row in plan],
                "database": "IN_MEMORY_LAB", "query_executed": False,
                "schema_declared": list(schema)}
    except sqlite3.Error as exc:
        raise TranslationCompositionError("SQL_EXPLAIN_REFUSED:" + str(exc)) from exc
    finally:
        db.close()


def _value_to_ir(value: Any, context: dict[str, Any]) -> dict[str, Any]:
    return encode_value_to_ir(value, source_ref=str(context.get("source_ref", "local:translation")))


def _csv_table(value: Any, context: dict[str, Any]) -> dict[str, Any]:
    if type(value) is bytes and len(value) > 16_000_000:
        raise TranslationCompositionError("CSV_BYTES_LIMIT")
    if type(value) is bytes:
        stream: Any = BytesIO(value)
    elif type(value) is str:
        stream = BytesIO(_text(value, "CSV_TEXT").encode("utf-8-sig"))
    else:
        raise TranslationCompositionError("CSV_INPUT_INVALID")
    try:
        import pandas as pd
        frame = pd.read_csv(stream, nrows=100_000)
        records = json.loads(frame.to_json(orient="records", date_format="iso"))
    except Exception as exc:
        raise TranslationCompositionError("CSV_PARSE_REFUSED:" + type(exc).__name__) from exc
    return {"columns": [str(name) for name in frame.columns], "rows": records,
            "row_count": len(records), "parser": "PANDAS_READ_CSV",
            "declared_schema": "INFERRED_BY_PANDAS_NOT_AUTHENTICATED"}


def _xlsx_table(value: Any, context: dict[str, Any]) -> dict[str, Any]:
    if type(value) is not bytes or len(value) > 16_000_000:
        raise TranslationCompositionError("XLSX_BYTES_REQUIRED_OR_LIMIT")
    try:
        _check_office_package(value, max_uncompressed=128_000_000, max_members=512)
        import pandas as pd
        sheets = pd.read_excel(BytesIO(value), sheet_name=None, engine="openpyxl",
                               nrows=100_000)
        result = {}
        for name, frame in sheets.items():
            records = json.loads(frame.to_json(orient="records", date_format="iso"))
            result[str(name)] = {"columns": [str(column) for column in frame.columns],
                                 "rows": records, "row_count": len(records)}
    except Exception as exc:
        raise TranslationCompositionError("XLSX_PARSE_REFUSED:" + type(exc).__name__) from exc
    return {"sheets": result, "parser": "PANDAS_READ_EXCEL_OPENPYXL",
            "declared_schema": "INFERRED_BY_PANDAS_NOT_AUTHENTICATED"}


def _docx_structure(value: Any, context: dict[str, Any]) -> dict[str, Any]:
    if type(value) is not bytes or len(value) > 16_000_000:
        raise TranslationCompositionError("DOCX_BYTES_REQUIRED_OR_LIMIT")
    try:
        _check_office_package(value, max_uncompressed=64_000_000, max_members=512)
        from docx import Document
        document = Document(BytesIO(value))
    except Exception as exc:
        raise TranslationCompositionError("DOCX_PARSE_REFUSED:" + type(exc).__name__) from exc
    blocks = []
    for paragraph in document.paragraphs:
        blocks.append({"type": "paragraph", "style": paragraph.style.name,
                       "text": paragraph.text})
    for table_index, table in enumerate(document.tables):
        blocks.append({"type": "table", "table_index": table_index,
                       "rows": [[cell.text for cell in row.cells] for row in table.rows]})
    return {"blocks": blocks, "parser": "PYTHON_DOCX_DOCUMENT",
            "structure_only": True, "macros_executed": False}


def _pdf_structure(value: Any, context: dict[str, Any]) -> dict[str, Any]:
    if type(value) is not bytes or len(value) > 32_000_000:
        raise TranslationCompositionError("PDF_BYTES_REQUIRED_OR_LIMIT")
    try:
        from pypdf import PdfReader
        reader = PdfReader(BytesIO(value), strict=True)
        if reader.is_encrypted:
            raise TranslationCompositionError("ENCRYPTED_PDF_REFUSED")
        if len(reader.pages) > 500:
            raise TranslationCompositionError("PDF_PAGE_LIMIT")
        pages = [page.extract_text() for page in reader.pages]
    except TranslationCompositionError:
        raise
    except Exception as exc:
        raise TranslationCompositionError("PDF_PARSE_REFUSED:" + type(exc).__name__) from exc
    return {"pages": pages, "page_count": len(pages), "parser": "PYPDF_PDFREADER",
            "layout_and_graphics": "NOT_RECONSTRUCTED"}


def _arrow_json_safe(value: Any, losses: list[str], path: str = "$") -> Any:
    import datetime
    from decimal import Decimal
    if value is None or type(value) in (str, bool, int):
        return value
    if type(value) is float:
        if not math.isfinite(value):
            losses.append("NONFINITE_FLOAT_CONVERTED_TO_NULL:" + path)
            return None
        return value
    if type(value) is bytes:
        losses.append("BINARY_VALUE_WRAPPED_AS_BASE64:" + path)
        return {"$p1_type": "bytes", "base64": base64.b64encode(value).decode("ascii")}
    if isinstance(value, (datetime.date, datetime.datetime, datetime.time)):
        losses.append("TEMPORAL_VALUE_CONVERTED_TO_ISO_TEXT:" + path)
        return {"$p1_type": type(value).__name__, "iso": value.isoformat()}
    if isinstance(value, Decimal):
        losses.append("DECIMAL_CONVERTED_TO_TEXT:" + path)
        return {"$p1_type": "decimal", "text": str(value)}
    if type(value) is list:
        return [_arrow_json_safe(item, losses, f"{path}[{index}]")
                for index, item in enumerate(value)]
    if type(value) is dict:
        return {str(key): _arrow_json_safe(item, losses, f"{path}.{key}")
                for key, item in value.items()}
    raise TranslationCompositionError("ARROW_VALUE_TYPE_UNSUPPORTED:" + type(value).__name__)


def _arrow_table(value: Any, context: dict[str, Any]) -> dict[str, Any]:
    if type(value) is not bytes or not value or len(value) > 32_000_000:
        raise TranslationCompositionError("ARROW_IPC_BYTES_REQUIRED_OR_LIMIT")
    try:
        import pyarrow as pa
        import pyarrow.ipc as ipc
        stream = BytesIO(value)
        try:
            table = ipc.open_stream(stream).read_all()
        except pa.ArrowInvalid:
            table = ipc.open_file(BytesIO(value)).read_all()
        losses: list[str] = []
        rows = _arrow_json_safe(table.to_pylist(), losses)
        return {"columns": table.column_names, "rows": rows,
                "row_count": table.num_rows, "arrow_schema": str(table.schema),
                "parser": "PYARROW_IPC_READER",
                "information_loss": sorted(set(losses))}
    except TranslationCompositionError:
        raise
    except Exception as exc:
        raise TranslationCompositionError("ARROW_IPC_PARSE_REFUSED:" + type(exc).__name__) from exc


def _tabular_to_arrow(value: Any, context: dict[str, Any]) -> bytes:
    if type(value) is not dict or type(value.get("rows")) is not list:
        raise TranslationCompositionError("TABULAR_DATA_ROWS_REQUIRED")
    try:
        import pyarrow as pa
        import pyarrow.ipc as ipc
        table = pa.Table.from_pylist(value["rows"])
        output = BytesIO()
        with ipc.new_stream(output, table.schema) as writer:
            writer.write_table(table)
        return output.getvalue()
    except Exception as exc:
        raise TranslationCompositionError("ARROW_IPC_SERIALIZATION_REFUSED:" + type(exc).__name__) from exc


def _check_office_package(value: bytes, *, max_uncompressed: int,
                          max_members: int) -> None:
    try:
        with zipfile.ZipFile(BytesIO(value)) as archive:
            infos = archive.infolist()
            if len(infos) > max_members or sum(item.file_size for item in infos) > max_uncompressed:
                raise TranslationCompositionError("OFFICE_PACKAGE_EXPANSION_LIMIT")
            if any(item.flag_bits & 0x1 for item in infos):
                raise TranslationCompositionError("ENCRYPTED_OFFICE_PACKAGE_REFUSED")
    except TranslationCompositionError:
        raise
    except Exception as exc:
        raise TranslationCompositionError("OFFICE_PACKAGE_INVALID:" + type(exc).__name__) from exc


def _image_formats() -> tuple[set[str], set[str], str]:
    try:
        from PIL import Image
        Image.init()
        return set(Image.OPEN), set(Image.SAVE), importlib.metadata.version("pillow")
    except Exception:
        return set(), set(), "UNAVAILABLE"


def _convert_image_bytes(value: Any, context: dict[str, Any], *,
                         source_format: str, target_format: str) -> bytes:
    if type(value) is not bytes or not value or len(value) > 32_000_000:
        raise TranslationCompositionError("IMAGE_BYTES_REQUIRED_OR_LIMIT")
    try:
        from PIL import Image, UnidentifiedImageError
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            image = Image.open(BytesIO(value))
            if image.format != source_format:
                raise TranslationCompositionError("IMAGE_SOURCE_FORMAT_MISMATCH")
            if image.width * image.height > 16_000_000:
                raise TranslationCompositionError("IMAGE_PIXEL_LIMIT")
            image.load()
            output = BytesIO()
            if target_format.upper() in {"JPEG", "JPG"} and image.mode not in {"RGB", "L", "CMYK", "YCbCr"}:
                raise TranslationCompositionError("IMAGE_MODE_REQUIRES_EXPLICIT_CONVERSION_STEP")
            image.save(output, format=target_format)
            return output.getvalue()
    except TranslationCompositionError:
        raise
    except Exception as exc:
        raise TranslationCompositionError("IMAGE_CONVERSION_REFUSED:" + type(exc).__name__) from exc


def _image_dynamic_edges() -> list[dict[str, Any]]:
    opened, saved, version = _image_formats()
    edges = []
    for source_format in sorted(opened):
        for target_format in sorted(saved):
            source = "IMAGE_BYTES:" + source_format
            target = "IMAGE_BYTES:" + target_format
            edges.append({
                "source": source, "target": target,
                "engine": "PILLOW_IMAGE_OPEN_SAVE", "engine_version": version,
                "producer": "Pillow", "fn": partial(
                    _convert_image_bytes, source_format=source_format,
                    target_format=target_format),
                "loss": ["IMAGE_METADATA_AND_FORMAT_SPECIFIC_FEATURES_MAY_BE_LOST"],
                "inverse": "PIXEL_EQUIVALENCE_NOT_GUARANTEED",
                "input_contract": {"representation": source, "python_type": "bytes",
                                    "format": source_format, "max_bytes": 32_000_000,
                                    "max_pixels": 16_000_000,
                                    "schema_id": "PILLOW_IMAGE_BYTES_CANDIDATE_V1"},
                "output_contract": {"representation": target, "python_type": "bytes",
                                    "format": target_format, "max_bytes": 32_000_000,
                                    "schema_id": "PILLOW_IMAGE_BYTES_CANDIDATE_V1"},
                "preconditions": ["Pillow reports source format openable and target saveable",
                                  "Target mode constraints must be satisfied"],
                "requires_properties": (["jpeg_compatible"]
                    if target_format.upper() in {"JPEG", "JPG"} else []),
                "effects": "IN_MEMORY_OUTPUT_ONLY",
                "qualification": "FORMAT_PAIR_AVAILABLE_NOT_EACH_PAIR_QUALIFIED",
            })
    return edges


def _image_decode_raster(value: Any, context: dict[str, Any], *, source_format: str) -> dict[str, Any]:
    if type(value) is not bytes or not value or len(value) > 32_000_000:
        raise TranslationCompositionError("IMAGE_BYTES_REQUIRED_OR_LIMIT")
    try:
        from PIL import Image, UnidentifiedImageError
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(value)) as image:
                if image.format != source_format:
                    raise TranslationCompositionError("IMAGE_SOURCE_FORMAT_MISMATCH")
                if image.width * image.height > 16_000_000:
                    raise TranslationCompositionError("IMAGE_PIXEL_LIMIT")
                image.load()
                return {"schema": "P1_IMAGE_RASTER_INTERMEDIATE_CANDIDATE_V1",
                        "pixels": image.tobytes(), "mode": image.mode,
                        "size": [image.width, image.height],
                        "source_format": image.format,
                        "source_bytes_sha256": hashlib.sha256(value).hexdigest(),
                        "source_metadata_keys": sorted(str(k) for k in image.info.keys()),
                        "source_metadata_preserved": False,
                        "alpha_present": image.mode in {"RGBA", "LA", "PA"} or "transparency" in image.info,
                        "profile": "DECODED_PIXELS_AND_MODE"}
    except TranslationCompositionError:
        raise
    except Exception as exc:
        raise TranslationCompositionError("IMAGE_DECODE_REFUSED:" + type(exc).__name__) from exc


def _open_raster(value: Any) -> Any:
    from PIL import Image
    if (type(value) is not dict or value.get("schema") != "P1_IMAGE_RASTER_INTERMEDIATE_CANDIDATE_V1"
            or type(value.get("pixels")) is not bytes or type(value.get("mode")) is not str
            or type(value.get("size")) is not list or len(value["size"]) != 2
            or any(type(n) is not int or n < 1 for n in value["size"])):
        raise TranslationCompositionError("IMAGE_RASTER_INTERMEDIATE_INVALID")
    width, height = value["size"]
    if width * height > 16_000_000:
        raise TranslationCompositionError("IMAGE_PIXEL_LIMIT")
    try:
        return Image.frombytes(value["mode"], (width, height), value["pixels"])
    except Exception as exc:
        raise TranslationCompositionError("IMAGE_RASTER_PIXELS_INVALID") from exc


def _image_composite_alpha(value: Any, context: dict[str, Any]) -> dict[str, Any]:
    if context.get("image_alpha_policy") != "COMPOSITE":
        raise TranslationCompositionError("IMAGE_ALPHA_POLICY_REQUIRED")
    if "IMAGE_ALPHA_COMPOSITED_TO_BACKGROUND" not in context.get("allow_losses", []):
        raise TranslationCompositionError("IMAGE_ALPHA_LOSS_NOT_APPROVED")
    color = context.get("image_background_rgb")
    if type(color) is not list or len(color) != 3 or any(type(v) is not int or v < 0 or v > 255 for v in color):
        raise TranslationCompositionError("IMAGE_BACKGROUND_RGB_REQUIRED")
    image = _open_raster(value)
    if not (value.get("alpha_present") or image.mode in {"RGBA", "LA", "PA"}):
        raise TranslationCompositionError("IMAGE_ALPHA_CHANNEL_NOT_PRESENT")
    rgba = image.convert("RGBA")
    background = __import__("PIL.Image", fromlist=["Image"]).new("RGBA", rgba.size, tuple(color) + (255,))
    output = __import__("PIL.Image", fromlist=["Image"]).alpha_composite(background, rgba).convert("RGB")
    buf = BytesIO()
    output.save(buf, format="PNG")
    return {"schema": value["schema"], "pixels": output.tobytes(), "mode": "RGB",
            "size": list(output.size), "source_format": value.get("source_format"),
            "source_bytes_sha256": value.get("source_bytes_sha256"),
            "source_metadata_keys": value.get("source_metadata_keys", []),
            "source_metadata_preserved": False, "alpha_present": False,
            "profile": "ALPHA_COMPOSITED_TO_EXPLICIT_BACKGROUND",
            "policy_background_rgb": list(color)}


def _image_convert_to_rgb(value: Any, context: dict[str, Any]) -> dict[str, Any]:
    if "IMAGE_MODE_CONVERTED_TO_RGB" not in context.get("allow_losses", []):
        raise TranslationCompositionError("IMAGE_MODE_CONVERSION_LOSS_NOT_APPROVED")
    image = _open_raster(value)
    if value.get("alpha_present") or image.mode in {"RGBA", "LA", "PA"}:
        raise TranslationCompositionError("IMAGE_ALPHA_REQUIRES_EXPLICIT_COMPOSITE_POLICY")
    rgb = image.convert("RGB")
    return {**value, "pixels": rgb.tobytes(), "mode": "RGB", "alpha_present": False,
            "profile": "MODE_CONVERTED_TO_RGB"}


def _image_encode_raster(value: Any, context: dict[str, Any], *, target_format: str) -> bytes:
    image = _open_raster(value)
    if target_format.upper() in {"JPEG", "JPG"} and image.mode not in {"RGB", "L", "CMYK", "YCbCr"}:
        raise TranslationCompositionError("IMAGE_TARGET_MODE_PRECONDITION_UNMET")
    output = BytesIO()
    kwargs = {"quality": 85, "optimize": False, "progressive": False} if target_format.upper() in {"JPEG", "JPG"} else {}
    try:
        image.save(output, format=target_format, **kwargs)
        raw = output.getvalue()
        if len(raw) > 32_000_000:
            raise TranslationCompositionError("IMAGE_OUTPUT_BYTES_LIMIT")
        with __import__("PIL.Image", fromlist=["Image"]).open(BytesIO(raw)) as check:
            if check.format != target_format.upper() and not (target_format.upper() == "JPG" and check.format == "JPEG"):
                raise TranslationCompositionError("IMAGE_OUTPUT_FORMAT_MISMATCH")
            if check.size != image.size:
                raise TranslationCompositionError("IMAGE_OUTPUT_DIMENSIONS_MISMATCH")
        return raw
    except TranslationCompositionError:
        raise
    except Exception as exc:
        raise TranslationCompositionError("IMAGE_CONVERSION_REFUSED:" + type(exc).__name__) from exc


def _image_intermediate_edges() -> list[dict[str, Any]]:
    opened, saved, version = _image_formats()
    result: list[dict[str, Any]] = []
    for source_format in sorted(opened):
        result.append({"source": "IMAGE_BYTES:" + source_format, "target": "IMAGE_RASTER",
            "engine": "PILLOW_IMAGE_DECODER", "producer": "Pillow", "engine_version": version,
            "fn": partial(_image_decode_raster, source_format=source_format),
            "loss": ["SOURCE_IMAGE_METADATA_NOT_PRESERVED"], "inverse": "PIXEL_DATA_CANDIDATE_ONLY",
            "input_contract": {"representation": "IMAGE_BYTES:" + source_format, "python_type": "bytes",
                               "format": source_format, "schema_id": "PILLOW_IMAGE_BYTES_CANDIDATE_V1"},
            "output_contract": {"representation": "IMAGE_RASTER", "python_type": "object",
                                "schema_id": "P1_IMAGE_RASTER_INTERMEDIATE_CANDIDATE_V1"},
            "preconditions": ["Pillow decoder accepts source and resource caps pass"],
            "effects": "IN_MEMORY_PIXEL_DECODE", "qualification": "ENGINE_PROFILE_REQUIRES_TEST"})
    for target_format in sorted(saved):
        required = ["jpeg_compatible"] if target_format.upper() in {"JPEG", "JPG"} else []
        result.append({"source": "IMAGE_RASTER", "target": "IMAGE_BYTES:" + target_format,
            "engine": "PILLOW_IMAGE_ENCODER", "producer": "Pillow", "engine_version": version,
            "fn": partial(_image_encode_raster, target_format=target_format),
            "loss": ["IMAGE_METADATA_AND_FORMAT_SPECIFIC_FEATURES_MAY_BE_LOST"],
            "inverse": "PIXEL_EQUIVALENCE_NOT_GUARANTEED",
            "input_contract": {"representation": "IMAGE_RASTER", "python_type": "object",
                               "schema_id": "P1_IMAGE_RASTER_INTERMEDIATE_CANDIDATE_V1",
                               "requires_properties": required},
            "requires_properties": required,
            "output_contract": {"representation": "IMAGE_BYTES:" + target_format, "python_type": "bytes",
                                "format": target_format, "schema_id": "PILLOW_IMAGE_BYTES_CANDIDATE_V1"},
            "preconditions": ["Target encoder accepts the explicit intermediate pixel mode"],
            "effects": "IN_MEMORY_OUTPUT_ONLY", "qualification": "ENGINE_PROFILE_REQUIRES_TEST"})
    result.extend([
        {"source": "IMAGE_RASTER", "target": "IMAGE_RASTER", "engine": "PILLOW_ALPHA_COMPOSITOR",
         "producer": "Pillow", "engine_version": version, "fn": _image_composite_alpha,
         "loss": ["IMAGE_ALPHA_COMPOSITED_TO_BACKGROUND"], "inverse": "NOT_INVERTIBLE_TO_ORIGINAL_ALPHA",
         "requires_properties": ["image_has_alpha"], "adds_properties": ["jpeg_compatible", "opaque_rgb"],
         "removes_properties": ["image_has_alpha"],
         "required_context": {"image_alpha_policy": "COMPOSITE"},
         "requires_approved_losses": ["IMAGE_ALPHA_COMPOSITED_TO_BACKGROUND"],
         "input_contract": {"representation": "IMAGE_RASTER", "python_type": "object",
                            "schema_id": "P1_IMAGE_RASTER_INTERMEDIATE_CANDIDATE_V1"},
         "output_contract": {"representation": "IMAGE_RASTER", "python_type": "object",
                             "schema_id": "P1_IMAGE_RASTER_INTERMEDIATE_CANDIDATE_V1"},
         "preconditions": ["Explicit background and alpha-loss policy required"],
         "effects": "IN_MEMORY_PIXEL_COMPOSITE", "qualification": "PROFILE_QUALIFICATION_REQUIRED"},
        {"source": "IMAGE_RASTER", "target": "IMAGE_RASTER", "engine": "PILLOW_RGB_MODE_CONVERTER",
         "producer": "Pillow", "engine_version": version, "fn": _image_convert_to_rgb,
         "loss": ["IMAGE_MODE_CONVERTED_TO_RGB"], "inverse": "NOT_INVERTIBLE_TO_SOURCE_MODE",
         "requires_properties": ["image_opaque"], "adds_properties": ["jpeg_compatible", "opaque_rgb"],
         "requires_approved_losses": ["IMAGE_MODE_CONVERTED_TO_RGB"],
         "input_contract": {"representation": "IMAGE_RASTER", "python_type": "object",
                            "schema_id": "P1_IMAGE_RASTER_INTERMEDIATE_CANDIDATE_V1"},
         "output_contract": {"representation": "IMAGE_RASTER", "python_type": "object",
                             "schema_id": "P1_IMAGE_RASTER_INTERMEDIATE_CANDIDATE_V1"},
         "preconditions": ["Source has no alpha and explicit mode-conversion loss approval"],
         "effects": "IN_MEMORY_PIXEL_MODE_CONVERSION", "qualification": "PROFILE_QUALIFICATION_REQUIRED"},
    ])
    return result


def _ir_to_json_value(value: Any, context: dict[str, Any]) -> Any:
    return decode_ir_to_value(value)


def _json_to_text(value: Any, context: dict[str, Any]) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False)


def _ir_html_to_text(value: Any, context: dict[str, Any]) -> str:
    from lxml import html
    structure = decode_ir_to_value(value)
    if (type(structure) is not dict or type(structure.get("tree")) is not dict
            or type(structure["tree"].get("tag")) is not str):
        raise TranslationCompositionError("IR_DOES_NOT_CONTAIN_HTML_DOM_STRUCTURE")
    def build(spec: Any) -> Any:
        if (type(spec) is not dict or type(spec.get("tag")) is not str
                or not re.fullmatch(r"[A-Za-z][A-Za-z0-9:_-]{0,127}", spec["tag"])
                or type(spec.get("attributes")) is not dict
                or type(spec.get("children")) is not list):
            raise TranslationCompositionError("HTML_DOM_NODE_INVALID")
        element = html.Element(spec["tag"])
        for name, val in spec["attributes"].items():
            if type(name) is not str or type(val) is not str:
                raise TranslationCompositionError("HTML_DOM_ATTRIBUTE_INVALID")
            element.set(name, val)
        if spec.get("text") is not None and type(spec.get("text")) is not str:
            raise TranslationCompositionError("HTML_DOM_TEXT_INVALID")
        element.text = spec.get("text")
        for child_spec in spec["children"]:
            child = build(child_spec)
            child.tail = child_spec.get("tail")
            element.append(child)
        return element
    root = build(structure["tree"])
    if structure.get("fragment_container") is True:
        parts = [root.text or ""]
        parts.extend(html.tostring(child, encoding="unicode", method="html")
                     for child in list(root))
        return "".join(parts)
    return html.tostring(root, encoding="unicode", method="html")


# A candidate path catalogue, not a second runtime capability registry. Every
# edge names the existing engine and states its inverse/loss boundaries.
EDGES: tuple[dict[str, Any], ...] = (
    {"source": "PYTHON_SOURCE", "target": "PYTHON_AST", "engine": "CPYTHON_AST", "fn": _python_ast, "loss": [], "inverse": "SOURCE_SPANS_ONLY"},
    {"source": "PYTHON_AST", "target": "IR_VALUE", "engine": "HISTORICAL_IR_L2_VALUE_ENCODER", "fn": _python_ast_to_ir, "loss": [], "inverse": "IR_VALUE_DECODE_WHEN_VALID"},
    {"source": "PYTHON_SOURCE", "target": "PYTHON_BYTECODE", "engine": "CPYTHON_COMPILE_DIS", "fn": _python_bytecode, "loss": ["BYTECODE_DEPENDS_ON_PYTHON_VERSION_AND_BUILD"], "inverse": "NOT_GENERALLY_INVERTIBLE"},
    {"source": "HTML_TEXT", "target": "HTML_DOM", "engine": "LXML_HTML_PARSER", "fn": _html_dom, "loss": ["HTML_LEXICAL_FORM_NOT_PRESERVED"], "inverse": "STRUCTURAL_SERIALIZATION_ONLY"},
    {"source": "HTML_DOM", "target": "IR_VALUE", "engine": "HISTORICAL_IR_L2_VALUE_ENCODER", "fn": _html_dom_to_ir, "loss": [], "inverse": "IR_VALUE_DECODE_WHEN_VALID"},
    {"source": "IR_VALUE", "target": "HTML_TEXT", "engine": "LXML_HTML_STRUCTURAL_SERIALIZER", "fn": _ir_html_to_text, "loss": ["HTML_LEXICAL_FORM_NOT_PRESERVED", "HTML_DOM_SERIALIZATION_NOT_BROWSER_RENDERING", "SOURCE_BYTES_HASH_NOT_PRESERVED"], "inverse": "STRUCTURAL_MATCH_ONLY"},
    {"source": "JSON_TEXT", "target": "IR_VALUE", "engine": "HISTORICAL_IR_L2_JSON_ENCODER", "fn": lambda v, c: encode_json_text_to_ir(_text(v, "JSON_TEXT"), source_ref=str(c.get("source_ref", "local:json"))), "loss": ["JSON_WHITESPACE_KEY_ORDER_OR_ESCAPE_FORM_NOT_PRESERVED"], "inverse": "STRUCTURAL_JSON_PROJECTION"},
    {"source": "IR_VALUE", "target": "JSON_VALUE", "engine": "HISTORICAL_IR_L2_VALUE_DECODER", "fn": _ir_to_json_value, "loss": [], "inverse": "STRUCTURAL_VALUE_ROUNDTRIP"},
    {"source": "JSON_VALUE", "target": "JSON_TEXT", "engine": "PYTHON_JSON_STANDARD_LIBRARY", "fn": _json_to_text, "loss": ["JSON_LEXICAL_FORM_NOT_PRESERVED"], "inverse": "STRUCTURAL_VALUE_ROUNDTRIP"},
    {"source": "OPENAPI_DOCUMENT", "target": "OPENAPI_OPERATIONS", "engine": "OPENAPI_DOCUMENT_STRUCTURE", "fn": _openapi_operations, "loss": ["UNRESOLVED_REFERENCES_REMAIN_DECLARED"], "inverse": "DECLARED_OPERATIONS_RECONSTRUCTION"},
    {"source": "OPENAPI_OPERATIONS", "target": "IR_VALUE", "engine": "HISTORICAL_IR_L2_VALUE_ENCODER", "fn": _value_to_ir, "loss": [], "inverse": "IR_VALUE_DECODE_WHEN_VALID"},
    {"source": "SQL_SELECT", "target": "SQLITE_QUERY_PLAN", "engine": "SQLITE_EXPLAIN_QUERY_PLAN", "fn": _sql_plan, "loss": ["PLAN_IS_SQLITE_VERSION_AND_SCHEMA_SPECIFIC"], "inverse": "NOT_INVERTIBLE_TO_QUERY_INTENT"},
    {"source": "SQLITE_QUERY_PLAN", "target": "IR_VALUE", "engine": "HISTORICAL_IR_L2_VALUE_ENCODER", "fn": _value_to_ir, "loss": [], "inverse": "IR_VALUE_DECODE_WHEN_VALID"},
    {"source": "CSV_BYTES", "target": "TABULAR_DATA", "engine": "PANDAS_READ_CSV", "fn": _csv_table, "loss": ["FORMATTING_AND_CELL_LEXICAL_DETAILS_NOT_PRESERVED"], "inverse": "STRUCTURE_ONLY"},
    {"source": "XLSX_BYTES", "target": "TABULAR_DATA", "engine": "PANDAS_OPENPYXL_READER", "fn": _xlsx_table, "loss": ["FORMULAS_STYLES_MACROS_AND_WORKBOOK_LAYOUT_NOT_PRESERVED"], "inverse": "STRUCTURE_ONLY"},
    {"source": "TABULAR_DATA", "target": "IR_VALUE", "engine": "HISTORICAL_IR_L2_VALUE_ENCODER", "fn": _value_to_ir, "loss": [], "inverse": "IR_VALUE_DECODE_WHEN_VALID"},
    {"source": "ARROW_IPC_BYTES", "target": "TABULAR_DATA", "engine": "PYARROW_IPC_READER", "fn": _arrow_table, "loss": ["ARROW_NON_JSON_TYPES_EXPLICITLY_WRAPPED"], "inverse": "ARROW_IPC_SERIALIZATION_WHEN_TYPES_SUPPORTED"},
    {"source": "TABULAR_DATA", "target": "ARROW_IPC_BYTES", "engine": "PYARROW_IPC_WRITER", "fn": _tabular_to_arrow, "loss": [], "inverse": "STRUCTURAL_TABLE_ROUNDTRIP"},
    {"source": "DOCX_BYTES", "target": "DOCX_STRUCTURE", "engine": "PYTHON_DOCX_READER", "fn": _docx_structure, "loss": ["LAYOUT_DRAWINGS_COMMENTS_AND_NONPARAGRAPH_PARTS_NOT_PRESERVED"], "inverse": "NOT_INVERTIBLE"},
    {"source": "DOCX_STRUCTURE", "target": "IR_VALUE", "engine": "HISTORICAL_IR_L2_VALUE_ENCODER", "fn": _value_to_ir, "loss": [], "inverse": "IR_VALUE_DECODE_WHEN_VALID"},
    {"source": "PDF_BYTES", "target": "PDF_TEXT_STRUCTURE", "engine": "PYPDF_TEXT_EXTRACTION", "fn": _pdf_structure, "loss": ["VISUAL_LAYOUT_AND_GRAPHICS_NOT_RECONSTRUCTED"], "inverse": "NOT_INVERTIBLE"},
    {"source": "PDF_TEXT_STRUCTURE", "target": "IR_VALUE", "engine": "HISTORICAL_IR_L2_VALUE_ENCODER", "fn": _value_to_ir, "loss": [], "inverse": "IR_VALUE_DECODE_WHEN_VALID"},
)


_PYTHON_MODULES = {
    "Pillow": ("PIL", "image"), "pandas": ("pandas", "tabular"),
    "pyarrow": ("pyarrow", "columnar"), "python-docx": ("docx", "document"),
    "pypdf": ("pypdf", "pdf"), "openpyxl": ("openpyxl", "spreadsheet"),
    "lxml": ("lxml", "html_xml"), "PyYAML": ("yaml", "yaml"),
    "protobuf": ("google.protobuf", "serialization"), "playwright": ("playwright", "browser_dom"),
    "pywinauto": ("pywinauto", "windows_uia"), "httpx": ("httpx", "http_api"),
}
_SAFE_TOOL_PROBES = {
    "ffmpeg": ("-hide_banner", "-version"),
    "gcc": ("--version",),
    "node": ("--version",),
    "dotnet": ("--list-sdks",),
    "ffprobe": ("-hide_banner", "-version"),
    "clang": ("--version",), "clang++": ("--version",), "llvm-config": ("--version",),
    "llvm-as": ("--version",), "llvm-dis": ("--version",), "opt": ("--version",),
    "llvm-mc": ("--version",),
    "llc": ("--version",), "llvm-objdump": ("--version",), "llvm-nm": ("--version",),
    "llvm-readobj": ("--version",), "mlir-opt-18": ("--version",),
    "mlir-translate-18": ("--version",), "wasm2wat": ("--version",),
    "wat2wasm": ("--version",), "wasm-validate": ("--version",),
    "wasm-objdump": ("--version",), "wasm-opt": ("--version",),
    "gdb": ("--version",), "strace": ("--version",), "pandoc": ("--version",),
}
_DISCOVERABLE_TOOLS = (
    "ffmpeg", "ffprobe", "pandoc", "soffice", "libreoffice", "magick", "convert",
    "sqlite3", "clang", "opt", "gcc", "dotnet", "node", "npm", "protoc",
    "wasm-tools", "wasm2wat", "wat2wasm", "wasm-validate", "wasm-objdump", "wasm-opt",
    "llvm-config", "llvm-as", "llvm-dis", "llvm-mc", "llc", "llvm-objdump", "llvm-nm", "llvm-readobj",
    "mlir-opt-18", "mlir-translate-18", "gdb", "strace", "duckdb", "powershell", "pwsh", "tree-sitter",
)
_TOOL_FAMILIES = {
    "ffmpeg": "MEDIA_FORMAT_CODEC_FILTER_ENGINE", "ffprobe": "MEDIA_PROBE_ENGINE",
    "pandoc": "DOCUMENT_CONVERSION_ENGINE",
    "soffice": "OFFICE_DOCUMENT_ENGINE", "libreoffice": "OFFICE_DOCUMENT_ENGINE",
    "magick": "IMAGEMAGICK_IMAGE_ENGINE", "convert": "WINDOWS_CONVERT_COMMAND_AMBIGUOUS",
    "sqlite3": "SQLITE_CLI", "clang": "LLVM_CLANG", "opt": "LLVM_OPT_PASSES",
    "gcc": "GNU_COMPILER", "dotnet": "DOTNET_HOST_NOT_ROSLYN_PROOF",
    "node": "JAVASCRIPT_RUNTIME", "npm": "JAVASCRIPT_PACKAGE_MANAGER",
    "protoc": "PROTOBUF_COMPILER", "wasm-tools": "WEBASSEMBLY_TOOLCHAIN",
    "wasm-opt": "BINARYEN_OPTIMIZER", "wasm2wat": "WABT_WASM_TO_WAT",
    "wat2wasm": "WABT_WAT_TO_WASM", "wasm-validate": "WABT_VALIDATOR",
    "wasm-objdump": "WABT_MODULE_INSPECTOR", "llvm-as": "LLVM_IR_TO_BITCODE",
    "llvm-dis": "LLVM_BITCODE_TO_IR", "llc": "LLVM_IR_TO_TARGET_CODE",
    "llvm-objdump": "LLVM_OBJECT_INSPECTOR", "llvm-nm": "LLVM_SYMBOL_INSPECTOR",
    "llvm-readobj": "LLVM_OBJECT_METADATA", "llvm-mc": "LLVM_ASSEMBLY_TO_OBJECT", "mlir-opt-18": "MLIR_DIALECT_AND_PASS_ENGINE",
    "mlir-translate-18": "MLIR_TRANSLATION_ENGINE", "gdb": "GDB_DEBUGGER",
    "strace": "LINUX_SYSCALL_TRACER", "duckdb": "DUCKDB_CLI",
    "powershell": "WINDOWS_POWERSHELL", "pwsh": "POWERSHELL_CORE",
    "tree-sitter": "TREE_SITTER_CLI",
}


def _read_only_tool_probe(path: str, args: tuple[str, ...]) -> dict[str, Any]:
    try:
        completed = subprocess.run([path, *args], stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, shell=False,
            timeout=5, check=False, text=True, errors="replace")
        output = completed.stdout[:16_000]
        return {"status": "PROBED_READ_ONLY", "exit_code": completed.returncode,
                "summary": output.splitlines()[0][:300] if output.splitlines() else "",
                "output_sha256": hashlib.sha256(output.encode("utf-8")).hexdigest(),
                "command_args": list(args)}
    except Exception as exc:
        return {"status": "DETECTED_PROBE_FAILED", "reason": type(exc).__name__,
                "command_args": list(args)}


_WSL_LINUX_PROFILE_PROBE = r'''import importlib.metadata,importlib.util,json,os,platform,shutil,subprocess,sys
modules={"PyGObject":"gi","PyYAML":"yaml","jsonschema":"jsonschema","Pygments":"pygments","markdown-it-py":"markdown_it","numpy":"numpy","Pillow":"PIL","pandas":"pandas","pyarrow":"pyarrow","lxml":"lxml","httpx":"httpx","python-docx":"docx","pypdf":"pypdf"}
tools={"gcc":["--version"],"g++":["--version"],"python3":["--version"],"node":["--version"],"npm":["--version"],"objdump":["--version"],"readelf":["--version"],"nm":["--version"],"strings":["--version"],"file":["--version"],"make":["--version"],"git":["--version"],"bash":["--version"],"clang":["--version"],"clang++":["--version"],"llvm-config":["--version"],"llvm-as":["--version"],"llvm-dis":["--version"],"llvm-mc":["--version"],"opt":["--version"],"llc":["--version"],"llvm-objdump":["--version"],"llvm-nm":["--version"],"llvm-readobj":["--version"],"mlir-opt-18":["--version"],"mlir-translate-18":["--version"],"wasm2wat":["--version"],"wat2wasm":["--version"],"wasm-validate":["--version"],"wasm-objdump":["--version"],"wasm-opt":["--version"],"wasm-ld":["--version"],"ld.lld":["--version"],"lld":["--version"],"gdb":["--version"],"strace":["--version"],"ltrace":["--version"],"ffmpeg":["-version"],"ffprobe":["-version"],"pandoc":["--version"],"soffice":["--version"],"magick":["--version"],"protoc":["--version"],"wasm-tools":["--version"],"dbus-monitor":["--version"],"cmake":["--version"],"x86_64-linux-gnu-as":["--version"]}
mods={}
for dist,mod in modules.items():
 try:
  available=importlib.util.find_spec(mod) is not None
  try: version=importlib.metadata.version(dist) if available else None
  except importlib.metadata.PackageNotFoundError: version="AVAILABLE_VERSION_UNKNOWN" if available else None
  mods[dist]={"module":mod,"status":"AVAILABLE" if available else "NOT_INSTALLED","version":version}
 except (ImportError,ValueError) as e: mods[dist]={"module":mod,"status":"PROBE_FAILED","reason":type(e).__name__}
found={}
for name,args in tools.items():
 p=shutil.which(name)
 if not p: found[name]={"status":"NOT_INSTALLED"}; continue
 row={"status":"AVAILABLE","path":p}
 try:
  x=subprocess.run([p,*args],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,shell=False,timeout=4,check=False,text=True,errors="replace")
  row["version_line"]=(x.stdout.splitlines()[0][:240] if x.stdout else "")
  row["version_probe_exit_code"]=x.returncode
 except Exception as e: row["version_probe"]="FAILED:"+type(e).__name__
 found[name]=row
clang_targets={"status":"UNAVAILABLE"}
clang_path=shutil.which("clang")
if clang_path:
 try:
  p=subprocess.run([clang_path,"--print-targets"],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,shell=False,timeout=6,check=False,text=True,errors="replace")
  clang_targets={"status":"CAPTURED" if p.returncode==0 else "PROBE_FAILED","output":p.stdout[:100000],"sha256":__import__("hashlib").sha256(p.stdout.encode()).hexdigest()}
 except Exception as e: clang_targets={"status":"PROBE_FAILED","reason":type(e).__name__}
found["clang-target-catalogue"]=clang_targets
release={}
try:
 for line in open("/etc/os-release",encoding="utf-8"):
  if "=" in line:
   k,v=line.rstrip().split("=",1); release[k]=v.strip('"')
except OSError: pass
mem={}
try:
 for line in open("/proc/meminfo",encoding="ascii"):
  if line.startswith(("MemTotal:","MemAvailable:")): mem[line.split(":",1)[0]]=line.split(":",1)[1].strip()
except OSError: pass
proc={}
try:
 for line in open("/proc/self/status",encoding="ascii"):
  if line.startswith(("Name:","State:","VmRSS:","Threads:")): proc[line.split(":",1)[0]]=line.split(":",1)[1].strip()
 proc["open_fd_count"]=len(os.listdir("/proc/self/fd"))
except OSError: pass
fs={}
for name,path in (("root","/"),("windows_mount","/mnt/c")):
 try:
  s=os.statvfs(path); fs[name]={"path":path,"readable":os.access(path,os.R_OK),"total_bytes":s.f_blocks*s.f_frsize,"available_bytes":s.f_bavail*s.f_frsize}
 except OSError as e: fs[name]={"path":path,"status":"UNAVAILABLE","reason":type(e).__name__}
print(json.dumps({"distribution":release,"kernel":platform.release(),"platform":platform.platform(),"machine":platform.machine(),"python":platform.python_version(),"processor_count":os.cpu_count(),"memory":mem,"filesystem":fs,"self_process_readonly_snapshot":proc,"python_modules":mods,"tools":found,"dbus_system_socket_available":os.path.exists("/run/dbus/system_bus_socket"),"qualification":"DISCOVERY_ONLY_NOT_NATIVE_LINUX_QUALIFICATION"},sort_keys=True,separators=(",",":")))'''


def _decode_wsl_text(value: bytes) -> str:
    if b"\x00" in value[:128]:
        return value.decode("utf-16-le", errors="replace").replace("\x00", "")
    return value.decode("utf-8", errors="replace")


def _wsl_fixed_command(args: list[str], *, stdin: bytes | None = None,
                       timeout: float = 10.0) -> subprocess.CompletedProcess:
    wsl = shutil.which("wsl.exe")
    if not wsl:
        raise TranslationCompositionError("WSL_EXECUTABLE_UNAVAILABLE")
    return subprocess.run([wsl, *args], input=stdin, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, stdin=subprocess.DEVNULL if stdin is None else None,
        shell=False, timeout=timeout, check=False)


@lru_cache(maxsize=1)
def discover_wsl_linux_environment() -> dict[str, Any]:
    """Probe one installed user distro through fixed read-only WSL operations."""
    if not shutil.which("wsl.exe"):
        return {"status": "NOT_AVAILABLE", "reason": "WSL_EXECUTABLE_UNAVAILABLE",
                "platform_claim": "NO_LINUX_ENVIRONMENT_QUALIFIED"}
    try:
        version_result = _wsl_fixed_command(["--version"], timeout=5)
        version_text = _decode_wsl_text(version_result.stdout + version_result.stderr)
        list_result = _wsl_fixed_command(["--list", "--verbose"], timeout=5)
        list_text = _decode_wsl_text(list_result.stdout + list_result.stderr)
        distro_rows = []
        for line in list_text.splitlines():
            match = re.match(r"^\s*\*?\s*([^\s]+)\s+(Running|Stopped)\s+(\d+)\s*$", line, re.I)
            if match:
                distro_rows.append({"name": match.group(1), "state": match.group(2).upper(),
                                    "wsl_generation": int(match.group(3))})
        distro = next((row for row in distro_rows
                       if row["name"].lower() not in {"docker-desktop", "docker-desktop-data"}), None)
        if not distro:
            return {"status": "NO_USER_DISTRO_AVAILABLE", "wsl_version_output": version_text[:2000],
                    "distributions": distro_rows, "platform_claim": "NO_LINUX_ENVIRONMENT_QUALIFIED"}
        probe = _wsl_fixed_command(["--distribution", distro["name"], "--exec", "python3", "-c",
                                    _WSL_LINUX_PROFILE_PROBE], timeout=20)
        if probe.returncode != 0:
            return {"status": "PROBE_FAILED", "distribution": distro,
                    "reason": _decode_wsl_text(probe.stderr)[:2000],
                    "platform_claim": "WSL_DISTRO_DETECTED_NOT_PROFILED"}
        data = json.loads(probe.stdout.decode("utf-8"))
        version_match = re.search(r"Version\s+WSL\s*:\s*([^\r\n]+)", version_text, re.I)
        kernel_match = re.search(r"Version\s+du\s+noyau\s*:\s*([^\r\n]+)|Kernel version\s*:\s*([^\r\n]+)", version_text, re.I)
        data.update({"status": "PROFILE_CAPTURED", "distribution_entry": distro,
            "distributions": distro_rows, "wsl_host_version": version_match.group(1).strip() if version_match else "VERSION_PRESENT_UNPARSED",
            "wsl_kernel_version": next((x.strip() for x in kernel_match.groups() if x), data.get("kernel")),
            "wsl_version_output": version_text[:2000],
            "platform_claim": "WSL2_GUEST_NOT_NATIVE_LINUX_QUALIFICATION",
            "read_only_probe": True, "network_used": False,
            "packages_installed": all(data.get("tools",{}).get(name,{}).get("status")=="AVAILABLE"
                for name in ("clang","opt","mlir-opt-18","gdb","strace","pandoc","wat2wasm","wasm-opt")),
            "package_installation_performed_by_probe": False,
            "requested_toolchain_presence": {name:data.get("tools",{}).get(name,{}).get("status")
                for name in ("clang","opt","mlir-opt-18","gdb","strace","pandoc","wat2wasm","wasm-opt")}})
        data["platform_profile_id"] = _sha({key: data.get(key) for key in (
            "distribution_entry", "distribution", "kernel", "machine", "python",
            "python_modules", "tools", "wsl_host_version", "wsl_kernel_version")})
        return data
    except Exception as exc:
        return {"status": "PROBE_FAILED", "reason": type(exc).__name__ + ":" + str(exc)[:1000],
                "platform_claim": "WSL_DETECTED_LINUX_PROFILE_NOT_QUALIFIED"}


def refresh_wsl_linux_environment() -> dict[str, Any]:
    discover_wsl_linux_environment.cache_clear()
    return discover_wsl_linux_environment()


def discover_wsl_industrial_tool_catalogues() -> dict[str, Any]:
    """Capture fixed, read-only catalogs from installed LLVM/MLIR/WABT/Pandoc tools."""
    profile = discover_wsl_linux_environment()
    if profile.get("status") != "PROFILE_CAPTURED":
        return {"status": "UNAVAILABLE", "reason": profile.get("status"), "catalogues": {}}
    distro = profile["distribution_entry"]["name"]
    recipes = {
        "llvm_passes": ("opt", ("--print-passes",)),
        "llvm_targets": ("clang", ("--print-targets",)),
        "llvm_config_targets": ("llvm-config", ("--targets-built",)),
        "mlir_dialects": ("mlir-opt-18", ("--show-dialects",)),
        "mlir_passes": ("mlir-opt-18", ("--help",)),
        "pandoc_readers": ("pandoc", ("--list-input-formats",)),
        "pandoc_writers": ("pandoc", ("--list-output-formats",)),
        "pandoc_extensions": ("pandoc", ("--list-extensions",)),
        "wabt_wasm_to_wat": ("wasm2wat", ("--help",)),
        "wabt_wat_to_wasm": ("wat2wasm", ("--help",)),
        "binaryen_optimizer": ("wasm-opt", ("--help",)),
        "gdb_features": ("gdb", ("--configuration",)),
        "strace_features": ("strace", ("--help",)),
    }
    catalogues = {}
    for catalogue, (tool, args) in recipes.items():
        row = profile.get("tools", {}).get(tool, {})
        if row.get("status") != "AVAILABLE":
            catalogues[catalogue] = {"status": "UNAVAILABLE", "tool": tool}
            continue
        try:
            result = _wsl_fixed_command(["--distribution", distro, "--exec", tool, *args], timeout=12)
            output = _decode_wsl_text(result.stdout + (result.stderr if result.returncode else b""))
            catalogues[catalogue] = {"status": "CAPTURED" if result.returncode == 0 else "TOOL_RETURNED_NONZERO",
                "tool": tool, "version": row.get("version_line"), "arguments": list(args),
                "exit_code": result.returncode, "output": output[:500_000],
                "output_truncated": len(output) > 500_000,
                "output_sha256": hashlib.sha256(output.encode("utf-8")).hexdigest(),
                "execution_claim": "CATALOGUE_QUERY_ONLY; NO_SOURCE_OR_MODULE_EXECUTED"}
        except Exception as exc:
            catalogues[catalogue] = {"status": "PROBE_FAILED", "tool": tool,
                "reason": type(exc).__name__ + ":" + str(exc)[:300]}
    available = sum(value.get("status") == "CAPTURED" for value in catalogues.values())
    return {"status": "CATALOGUES_CAPTURED" if available else "NO_CATALOGUES_AVAILABLE",
        "platform_profile_id": profile.get("platform_profile_id"),
        "platform_claim": profile.get("platform_claim"), "catalogue_count": available,
        "catalogues": catalogues}


def _windows_environment_report(value: Any, context: dict[str, Any]) -> dict[str, Any]:
    if value != "WINDOWS_LOCAL_READONLY":
        raise TranslationCompositionError("WINDOWS_ENVIRONMENT_QUERY_TOKEN_INVALID")
    module_rows = {}
    for distribution, (module, family) in _PYTHON_MODULES.items():
        available = importlib.util.find_spec(module) is not None
        try:
            version = importlib.metadata.version(distribution) if available else None
        except importlib.metadata.PackageNotFoundError:
            version = "AVAILABLE_VERSION_UNKNOWN" if available else None
        module_rows[distribution] = {"module": module,
            "status": "AVAILABLE" if available else "NOT_INSTALLED", "version": version,
            "family": family}
    tools = {name: {"status": "AVAILABLE" if shutil.which(name) else "NOT_INSTALLED",
                    "path": shutil.which(name)} for name in _DISCOVERABLE_TOOLS}
    try:
        disk = shutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\")
        resources = {"cpu_count": os.cpu_count(), "root_total_bytes": disk.total,
                     "root_free_bytes": disk.free}
    except OSError:
        resources = {"cpu_count": os.cpu_count()}
    return {"platform": "WINDOWS_HOST", "system": platform.system(),
        "release": platform.release(), "version": platform.version(),
        "machine": platform.machine(), "python": platform.python_version(),
        "resources": resources, "python_modules": module_rows, "tools": tools,
        "capture_basis": "LIVE_READ_ONLY_LOCAL_RUNTIME_PROBES",
        "authentication": "NOT_ESTABLISHED", "decision_authority": "KX108_ONLY",
        "allowed_to_act": False, "execution_authorized": False}


def _linux_environment_report(value: Any, context: dict[str, Any]) -> dict[str, Any]:
    if value != "WSL_USER_DISTRO_READONLY":
        raise TranslationCompositionError("LINUX_ENVIRONMENT_QUERY_TOKEN_INVALID")
    report = discover_wsl_linux_environment()
    if report.get("status") != "PROFILE_CAPTURED":
        raise TranslationCompositionError("WSL_ENVIRONMENT_PROBE_UNAVAILABLE:" + str(report.get("status")))
    return report


_WSL_PYTHON_AST_SCRIPT = "import ast,hashlib,json,sys; s=sys.stdin.read(); t=ast.parse(s,filename='<stdin>',mode='exec'); print(json.dumps({'ast_dump':ast.dump(t,annotate_fields=True,include_attributes=True),'node_types':[type(n).__name__ for n in ast.walk(t)],'source_sha256':hashlib.sha256(s.encode()).hexdigest(),'python_version':sys.version.split()[0]},sort_keys=True,separators=(',',':')))"


def _wsl_python_ast(value: Any, context: dict[str, Any]) -> dict[str, Any]:
    if type(value) is not str or len(value.encode("utf-8")) > 256_000:
        raise TranslationCompositionError("LINUX_PYTHON_SOURCE_LIMIT")
    profile = discover_wsl_linux_environment()
    if profile.get("status") != "PROFILE_CAPTURED" or profile.get("tools", {}).get("python3", {}).get("status") != "AVAILABLE":
        raise TranslationCompositionError("WSL_PYTHON_UNAVAILABLE")
    completed = _wsl_fixed_command(["--distribution", profile["distribution_entry"]["name"],
        "--exec", "python3", "-c", _WSL_PYTHON_AST_SCRIPT],
        stdin=value.encode("utf-8"), timeout=12)
    if completed.returncode != 0:
        raise TranslationCompositionError("WSL_PYTHON_AST_PARSE_REFUSED:" + _decode_wsl_text(completed.stderr)[:500])
    result = json.loads(completed.stdout.decode("utf-8"))
    result["platform"] = "WSL2_UBUNTU_GUEST"
    result["platform_profile_id"] = profile["platform_profile_id"]
    result["epistemic_status"] = "STRUCTURE_PARSED_BY_LINUX_PYTHON_AST"
    return result


def _wsl_gcc_c_to_assembly(value: Any, context: dict[str, Any]) -> str:
    if type(value) is not str or len(value.encode("utf-8")) > 256_000:
        raise TranslationCompositionError("LINUX_C_SOURCE_LIMIT")
    if "\x00" in value or re.search(r"(?m)^\s*#", value):
        raise TranslationCompositionError("LINUX_C_SOURCE_PREPROCESSOR_DIRECTIVE_REFUSED")
    profile = discover_wsl_linux_environment()
    gcc = profile.get("tools", {}).get("gcc", {})
    if profile.get("status") != "PROFILE_CAPTURED" or gcc.get("status") != "AVAILABLE":
        raise TranslationCompositionError("WSL_GCC_UNAVAILABLE")
    distro = profile["distribution_entry"]["name"]
    # Fixed args only: compile stdin to assembly on stdout; never link or execute.
    completed = _wsl_fixed_command(["--distribution", distro, "--exec", "gcc", "-x", "c",
        "-std=c11", "-O0", "-fno-ident", "-fno-builtin", "-nostdinc", "-S", "-o", "-", "-"],
        stdin=value.encode("utf-8"), timeout=20)
    if completed.returncode != 0:
        raise TranslationCompositionError("WSL_GCC_COMPILE_REFUSED:" + _decode_wsl_text(completed.stderr)[:700])
    if len(completed.stdout) > 2_000_000:
        raise TranslationCompositionError("WSL_GCC_ASSEMBLY_OUTPUT_LIMIT")
    return _decode_wsl_text(completed.stdout)


_WSL_GCC_REPRESENTATION_SCRIPT = r'''import base64,hashlib,json,os,pathlib,re,shutil,subprocess,sys,tempfile
request=json.load(sys.stdin); source=request.get("source"); target=request.get("target")
targets={"LINUX_GCC_PREPROCESSED":"preprocess","LINUX_GCC_GIMPLE":"gimple","LINUX_GCC_RTL":"rtl","LINUX_GCC_ASSEMBLY":"assembly","LINUX_ELF_OBJECT":"object","LINUX_ELF_HEADER":"elf_header","LINUX_ELF_SYMBOLS":"symbols","LINUX_ELF_SECTIONS":"sections","LINUX_ELF_RELOCATIONS":"relocations","LINUX_ELF_DISASSEMBLY":"disassembly","LINUX_ELF_STRINGS":"strings","LINUX_GCC_DEPENDENCIES":"dependencies","LINUX_FILE_TYPE":"file_type"}
if target not in targets: raise SystemExit("UNSUPPORTED_FIXED_TARGET")
if not isinstance(source,str) or len(source.encode())>256000 or "\0" in source or re.search(r"(?m)^\s*#",source) or re.search(r"\b(?:asm|__asm__|__asm)\b",source,re.I): raise SystemExit("C_SOURCE_PROFILE_REFUSED")
gcc=shutil.which("gcc")
if not gcc: raise SystemExit("GCC_UNAVAILABLE")
kind=targets[target]; data=None; argv=[]
safe_env={"PATH":"/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin","HOME":"/tmp","TMPDIR":"/tmp","LC_ALL":"C","LANG":"C"}
def run(args,stdin=None):
 p=subprocess.run(args,input=stdin,stdin=subprocess.DEVNULL if stdin is None else None,stdout=subprocess.PIPE,stderr=subprocess.PIPE,shell=False,timeout=12,check=False,env=safe_env)
 if p.returncode: raise RuntimeError("NATIVE_TOOL_REFUSED:"+p.stderr.decode(errors="replace")[-700:])
 if len(p.stdout)>2000000: raise RuntimeError("NATIVE_OUTPUT_LIMIT")
 return p.stdout
if kind=="preprocess":
 argv=[gcc,"-E","-P","-nostdinc","-x","c","-"]; data=run(argv,source.encode()).decode(errors="replace")
elif kind=="dependencies":
 argv=[gcc,"-M","-nostdinc","-x","c","-"]; data=run(argv,source.encode()).decode(errors="replace")
elif kind=="assembly":
 argv=[gcc,"-x","c","-std=c11","-O0","-fno-ident","-fno-builtin","-nostdinc","-S","-o","-","-"]; data=run(argv,source.encode()).decode(errors="replace")
else:
 with tempfile.TemporaryDirectory(prefix="p1-gcc-lab-") as temp:
  base=pathlib.Path(temp); src=base/"fixture.c"; obj=base/"fixture.o"; src.write_text(source,encoding="utf-8")
  compile_args=[gcc,"-x","c","-std=c11","-O0","-fno-ident","-fno-builtin","-nostdinc"]
  if kind=="gimple": compile_args += ["-fdump-tree-gimple"]
  if kind=="rtl": compile_args += ["-fdump-rtl-expand"]
  compile_args += ["-c",str(src),"-o",str(obj)]; argv=compile_args; run(compile_args)
  if kind in ("gimple","rtl"):
   candidates=list(base.glob("*gimple*" if kind=="gimple" else "*expand*"))
   if not candidates: raise RuntimeError("GCC_DUMP_NOT_EMITTED:"+kind)
   data=candidates[0].read_text(encoding="utf-8",errors="replace")
  elif kind=="object":
   raw=obj.read_bytes(); data={"format":"ELF_OBJECT_BYTES_BASE64","length":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"elf_magic":raw[:4].hex(),"bytes_base64":base64.b64encode(raw).decode()}
  else:
   tools={"elf_header":["readelf","-h",str(obj)],"symbols":["readelf","-s",str(obj)],"sections":["readelf","-S",str(obj)],"relocations":["readelf","-r",str(obj)],"disassembly":["objdump","-d","-w",str(obj)],"strings":["strings","-a",str(obj)],"file_type":["file","-b",str(obj)]}
   args=tools[kind]; exe=shutil.which(args[0])
   if not exe: raise RuntimeError("DEPENDENCY_MISSING:"+args[0])
   argv=[exe,*args[1:]]; raw=run(argv); text=raw.decode(errors="replace").replace(str(base),"<LAB_TEMP>")
   data=text
result={"representation":target,"native_output":data,"producer":"GNU GCC/BINUTILS","tool_args":argv,"input_sha256":hashlib.sha256(source.encode()).hexdigest(),"epistemic_status":"NATIVE_TOOL_OUTPUT_CAPTURED","source_executed":False,"linked":False,"temporary_files_removed":True,"process_isolation":"FIXED_HEADERLESS_INPUT_BOUNDS_TIMEOUT_OUTPUT_LIMITS; OS_SANDBOX_NOT_ESTABLISHED"}
print(json.dumps(result,sort_keys=True,separators=(",",":")))'''


_LINUX_GCC_REPRESENTATIONS = ("LINUX_GCC_PREPROCESSED", "LINUX_GCC_GIMPLE", "LINUX_GCC_RTL",
    "LINUX_GCC_ASSEMBLY", "LINUX_ELF_OBJECT", "LINUX_ELF_HEADER", "LINUX_ELF_SYMBOLS",
    "LINUX_ELF_SECTIONS", "LINUX_ELF_RELOCATIONS", "LINUX_ELF_DISASSEMBLY",
    "LINUX_ELF_STRINGS", "LINUX_GCC_DEPENDENCIES", "LINUX_FILE_TYPE")

_LINUX_ELF_OBJECT_PROJECTIONS = {
    "LINUX_ELF_HEADER": ("readelf", "-h"), "LINUX_ELF_SYMBOLS": ("readelf", "-s"),
    "LINUX_ELF_SECTIONS": ("readelf", "-S"), "LINUX_ELF_RELOCATIONS": ("readelf", "-r"),
    "LINUX_ELF_DISASSEMBLY": ("objdump", "-d", "-w"),
    "LINUX_ELF_STRINGS": ("strings", "-a"), "LINUX_FILE_TYPE": ("file", "-b"),
}


def _object_bytes_from_compiler_receipt(value: Any, *, expected_representation: str,
                                        expected_format: str, expected_magic: bytes,
                                        max_bytes: int = 8_000_000,
                                        expected_linked: bool | None = False) -> tuple[bytes, str]:
    if type(value) is not dict or value.get("representation") != expected_representation:
        raise TranslationCompositionError("TYPED_COMPILER_OBJECT_RECEIPT_REQUIRED")
    native = value.get("native_output")
    if (type(native) is not dict or native.get("format") != expected_format
            or value.get("source_executed") is not False
            or (expected_linked is not None and value.get("linked") is not expected_linked)
            or (expected_representation=="WASM_BINARY" and value.get("module_instantiated") is not False)):
        raise TranslationCompositionError("COMPILER_OBJECT_RECEIPT_PROFILE_MISMATCH")
    encoded = native.get("bytes_base64")
    if type(encoded) is not str or len(encoded) > ((max_bytes + 2) // 3) * 4 + 8:
        raise TranslationCompositionError("COMPILER_OBJECT_BYTES_LIMIT")
    try:
        raw = base64.b64decode(encoded, validate=True)
    except Exception as exc:
        raise TranslationCompositionError("COMPILER_OBJECT_BASE64_INVALID") from exc
    digest = hashlib.sha256(raw).hexdigest()
    if (not raw or len(raw) > max_bytes or len(raw) != native.get("length")
            or digest != native.get("sha256") or not raw.startswith(expected_magic)):
        raise TranslationCompositionError("COMPILER_OBJECT_INTEGRITY_OR_FORMAT_MISMATCH")
    return raw, digest


def _windows_coff_object_projection(value: Any, context: dict[str, Any]) -> dict[str, Any]:
    if context.get("execution_scope") != "LABORATORY":
        raise TranslationCompositionError("LABORATORY_SCOPE_REQUIRED")
    target = context.get("coff_object_target")
    flags = {"WINDOWS_COFF_HEADER": ["-f"], "WINDOWS_COFF_SYMBOLS": ["-t"],
        "WINDOWS_COFF_SECTIONS": ["-h"], "WINDOWS_COFF_RELOCATIONS": ["-r"],
        "WINDOWS_COFF_DISASSEMBLY": ["-d", "-w"], "WINDOWS_COFF_FILE_TYPE": ["-f"]}
    if target not in flags:
        raise TranslationCompositionError("COFF_OBJECT_PROJECTION_TARGET_REQUIRED")
    raw, digest = _object_bytes_from_compiler_receipt(value,
        expected_representation="WINDOWS_COFF_OBJECT",
        expected_format="WINDOWS_MINGW_COFF_OBJECT_BYTES_BASE64", expected_magic=b"\x64\x86")
    tool = shutil.which("objdump")
    if not tool:
        raise TranslationCompositionError("WINDOWS_BINUTILS_OBJDUMP_UNAVAILABLE")
    with tempfile.TemporaryDirectory(prefix="p1-coff-inspect-lab-") as temp_dir:
        obj = Path(temp_dir) / "fixture.o"
        obj.write_bytes(raw)
        try:
            run = subprocess.run([tool, *flags[target], str(obj)], cwd=temp_dir,
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                shell=False, timeout=12, check=False)
        except Exception as exc:
            raise TranslationCompositionError("COFF_OBJECT_TOOL_FAILURE:" + type(exc).__name__) from exc
        if run.returncode != 0:
            raise TranslationCompositionError("COFF_OBJECT_PROJECTION_REFUSED:" +
                _decode_wsl_text(run.stderr)[-500:])
        if len(run.stdout) > 2_000_000:
            raise TranslationCompositionError("COFF_OBJECT_PROJECTION_OUTPUT_LIMIT")
        output = _decode_wsl_text(run.stdout).replace(str(temp_dir), "<LAB_TEMP>")
    return {"representation": target, "native_output": output, "producer": "GNU_OBJDUMP",
        "input_object_sha256": digest, "input_object_bytes": len(raw),
        "source_executed": False, "linked": False, "temporary_files_removed": True,
        "process_isolation": "BOUNDED_FIXED_TOOL_TEMPORARY_FILE; OS_SANDBOX_NOT_ESTABLISHED",
        "epistemic_status": "NATIVE_TOOL_OUTPUT_CAPTURED"}


_WSL_ELF_OBJECT_PROJECTION_SCRIPT = r'''import base64,hashlib,json,pathlib,shutil,subprocess,sys,tempfile
r=json.load(sys.stdin); raw=base64.b64decode(r["bytes"],validate=True); target=r["target"]
tools={"LINUX_ELF_HEADER":["readelf","-h"],"LINUX_ELF_SYMBOLS":["readelf","-s"],"LINUX_ELF_SECTIONS":["readelf","-S"],"LINUX_ELF_RELOCATIONS":["readelf","-r"],"LINUX_ELF_DISASSEMBLY":["objdump","-d","-w"],"LINUX_ELF_STRINGS":["strings","-a"],"LINUX_FILE_TYPE":["file","-b"]}
if target not in tools or len(raw)>8000000 or not raw.startswith(b"\x7fELF") or len(raw)<20 or raw[4]!=2 or raw[5]!=1 or raw[18:20]!=b"\x3e\x00": raise SystemExit("ELF_PROFILE_INVALID")
with tempfile.TemporaryDirectory(prefix="p1-elf-inspect-") as td:
 p=pathlib.Path(td)/"fixture.o"; p.write_bytes(raw); exe=shutil.which(tools[target][0])
 if not exe: raise SystemExit("DEPENDENCY_MISSING:"+tools[target][0])
 args=[exe,*tools[target][1:],str(p)]; env={"PATH":"/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin","HOME":td,"TMPDIR":td,"LC_ALL":"C","LANG":"C"}
 proc=subprocess.run(args,cwd=td,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,shell=False,timeout=12,check=False)
 if proc.returncode: raise SystemExit("ELF_TOOL_REFUSED:"+proc.stderr.decode(errors="replace")[-500:])
 if len(proc.stdout)>2000000: raise SystemExit("ELF_OUTPUT_LIMIT")
 text=proc.stdout.decode(errors="replace").replace(td,"<LAB_TEMP>")
 print(json.dumps({"representation":target,"native_output":text,"producer":"GNU_BINUTILS","input_object_sha256":hashlib.sha256(raw).hexdigest(),"input_object_bytes":len(raw),"source_executed":False,"linked":False,"temporary_files_removed":True,"process_isolation":"BOUNDED_FIXED_TOOL_TEMPORARY_FILE; OS_SANDBOX_NOT_ESTABLISHED","epistemic_status":"NATIVE_TOOL_OUTPUT_CAPTURED"},sort_keys=True,separators=(",",":")))'''


def _wsl_elf_object_projection(value: Any, context: dict[str, Any]) -> dict[str, Any]:
    if context.get("execution_scope") != "LABORATORY":
        raise TranslationCompositionError("LABORATORY_SCOPE_REQUIRED")
    target = context.get("elf_object_target")
    if target not in _LINUX_ELF_OBJECT_PROJECTIONS:
        raise TranslationCompositionError("ELF_OBJECT_PROJECTION_TARGET_REQUIRED")
    raw, digest = _object_bytes_from_compiler_receipt(value,
        expected_representation="LINUX_ELF_OBJECT", expected_format="ELF_OBJECT_BYTES_BASE64",
        expected_magic=b"\x7fELF")
    if len(raw) < 20 or raw[4] != 2 or raw[5] != 1 or raw[18:20] != b"\x3e\x00":
        raise TranslationCompositionError("ELF_OBJECT_ARCHITECTURE_PROFILE_MISMATCH")
    profile = discover_wsl_linux_environment()
    if profile.get("status") != "PROFILE_CAPTURED":
        raise TranslationCompositionError("WSL_ENVIRONMENT_UNAVAILABLE")
    request = json.dumps({"bytes": base64.b64encode(raw).decode("ascii"), "target": target},
                         separators=(",", ":")).encode("utf-8")
    result = _wsl_fixed_command(["--distribution", profile["distribution_entry"]["name"],
        "--exec", "python3", "-c", _WSL_ELF_OBJECT_PROJECTION_SCRIPT], stdin=request, timeout=20)
    if result.returncode:
        raise TranslationCompositionError("WSL_ELF_OBJECT_PROJECTION_REFUSED:"+
            _decode_wsl_text(result.stderr or result.stdout)[-700:])
    output = json.loads(result.stdout.decode("utf-8"))
    if output.get("input_object_sha256") != digest or output.get("representation") != target:
        raise TranslationCompositionError("WSL_ELF_OBJECT_PROJECTION_RECEIPT_MISMATCH")
    output.update({"platform": "WSL2_UBUNTU_GUEST",
        "platform_profile_id": profile["platform_profile_id"],
        "engine_version": profile.get("tools", {}).get("objdump", {}).get("version_line")})
    return output


_WSL_LLVM_TRANSFORM_SCRIPT = r'''import base64,hashlib,json,os,pathlib,re,shutil,subprocess,sys,tempfile
r=json.load(sys.stdin); source_format=r["source_format"]; target=r["target"]
text=r.get("text"); raw=base64.b64decode(r["bytes"],validate=True) if r.get("bytes") is not None else None
def refuse(message): raise SystemExit(message)
requested_passes=r.get("llvm_passes")
if requested_passes is not None:
 if not isinstance(requested_passes,list) or not requested_passes or len(requested_passes)>8 or any(not isinstance(x,str) or not re.fullmatch(r"[a-z][a-z0-9-]{0,80}",x) for x in requested_passes): refuse("LLVM_PASS_PIPELINE_INVALID")
 listing=subprocess.run(["opt","--print-passes"],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,shell=False,timeout=8,check=False)
 available=set(re.findall(r"^  ([a-z][a-z0-9-]{0,80})(?:<[^>\r\n]*>)?$",listing.stdout.decode(errors="replace"),re.M))
 if listing.returncode or any(x not in available for x in requested_passes): refuse("LLVM_PASS_NOT_IN_NATIVE_CATALOGUE")
if target=="LLVM_CLANG_AST_JSON" and source_format=="C_SOURCE": args=["clang","-target","x86_64-pc-linux-gnu","-x","c","-std=c11","-nostdinc","-fsyntax-only","-Xclang","-ast-dump=json","-"]; data=text.encode()
elif target=="LLVM_IR_TEXT" and source_format=="C_SOURCE": args=["clang","-target","x86_64-pc-linux-gnu","-x","c","-std=c11","-O0","-fno-ident","-fno-builtin","-nostdinc","-S","-emit-llvm","-o","-","-"]; data=text.encode()
elif target=="LLVM_BITCODE" and source_format=="C_SOURCE": args=["clang","-target","x86_64-pc-linux-gnu","-x","c","-std=c11","-O0","-fno-ident","-fno-builtin","-nostdinc","-c","-emit-llvm","-o","-","-"]; data=text.encode()
elif target=="LLVM_BITCODE" and source_format=="LLVM_IR_TEXT": args=["llvm-as","-o","-","-"]; data=text.encode()
elif target=="LLVM_BITCODE" and source_format=="LLVM_OPTIMIZED_IR_TEXT": args=["llvm-as","-o","-","-"]; data=text.encode()
elif target=="LLVM_OPTIMIZED_IR_TEXT" and source_format=="LLVM_IR_TEXT": args=["opt","-S","-passes="+(",".join(requested_passes) if requested_passes else "instcombine,simplifycfg"),"-o","-","-"]; data=text.encode()
elif target=="LLVM_OPTIMIZED_IR_TEXT" and source_format=="LLVM_BITCODE": args=["opt","-S","-passes="+(",".join(requested_passes) if requested_passes else "instcombine,simplifycfg"),"-o","-","-"]; data=raw
elif target=="LLVM_OPTIMIZED_IR_TEXT" and source_format=="LLVM_OPTIMIZED_BITCODE": args=["llvm-dis","-o","-","-"]; data=raw
elif target=="LLVM_OPTIMIZED_BITCODE" and source_format in ("LLVM_IR_TEXT","LLVM_OPTIMIZED_IR_TEXT"): args=["llvm-as","-o","-","-"]; data=text.encode()
elif target=="LLVM_OPTIMIZED_BITCODE" and source_format=="LLVM_OPTIMIZED_BITCODE": args=["llvm-as","-o","-","-"]; data=raw
elif target=="LLVM_ASSEMBLY" and source_format=="LLVM_IR_TEXT": args=["llc","-mtriple=x86_64-pc-linux-gnu","-filetype=asm","-o","-","-"]; data=text.encode()
elif target=="LLVM_ASSEMBLY" and source_format=="LLVM_OPTIMIZED_IR_TEXT": args=["llc","-mtriple=x86_64-pc-linux-gnu","-filetype=asm","-o","-","-"]; data=text.encode()
elif target=="LLVM_ELF_OBJECT" and source_format=="LLVM_IR_TEXT": args=["llc","-mtriple=x86_64-pc-linux-gnu","-filetype=obj","-o","-","-"]; data=text.encode()
elif target=="LLVM_ELF_OBJECT" and source_format=="LLVM_OPTIMIZED_IR_TEXT": args=["llc","-mtriple=x86_64-pc-linux-gnu","-filetype=obj","-o","-","-"]; data=text.encode()
elif target=="LLVM_ELF_OBJECT" and source_format=="LLVM_ASSEMBLY": args=["llvm-mc","-triple=x86_64-pc-linux-gnu","-filetype=obj","-o","-","-"]; data=text.encode()
elif target=="WASM_RELOCATABLE_OBJECT" and source_format in ("LLVM_IR_TEXT","LLVM_OPTIMIZED_IR_TEXT"): args=["llc","-mtriple=wasm32-unknown-unknown","-filetype=obj","-o","-","-"]; data=text.encode()
elif target=="LLVM_IR_TEXT" and source_format=="LLVM_BITCODE": args=["llvm-dis","-o","-","-"]; data=raw
elif target=="LLVM_IR_TEXT" and source_format=="LLVM_OPTIMIZED_BITCODE": args=["llvm-dis","-o","-","-"]; data=raw
elif target=="LLVM_OPTIMIZED_BITCODE" and source_format=="LLVM_BITCODE": args=["opt","-passes="+(",".join(requested_passes) if requested_passes else "instcombine,simplifycfg"),"-o","-","-"]; data=raw
elif target in ("LLVM_OBJECT_SYMBOLS","LLVM_OBJECT_DISASSEMBLY","LLVM_OBJECT_METADATA") and source_format=="LLVM_ELF_OBJECT":
 if raw is None or len(raw)>8000000 or not raw.startswith(b"\x7fELF"): refuse("LLVM_OBJECT_PROFILE_INVALID")
 tool={"LLVM_OBJECT_SYMBOLS":["llvm-nm","--format=posix"],"LLVM_OBJECT_DISASSEMBLY":["llvm-objdump","-d"],"LLVM_OBJECT_METADATA":["llvm-readobj","--file-headers","--sections","--symbols"]}[target]
 with tempfile.TemporaryDirectory(prefix="p1-llvm-object-") as td:
  obj=pathlib.Path(td)/"fixture.o"; obj.write_bytes(raw); args=[*tool,str(obj)]; env={"PATH":"/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin","HOME":td,"TMPDIR":td,"LC_ALL":"C","LANG":"C"}
  p=subprocess.run(args,cwd=td,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,shell=False,timeout=12,check=False)
  if p.returncode: refuse("LLVM_OBJECT_INSPECTION_REFUSED:"+p.stderr.decode(errors="replace")[-500:])
  if len(p.stdout)>2000000: refuse("LLVM_OBJECT_OUTPUT_LIMIT")
  out=p.stdout
  print(json.dumps({"representation":target,"native_output":out.decode(errors="replace").replace(td,"<LAB_TEMP>"),"producer":"LLVM_NATIVE_OBJECT_TOOL","input_object_sha256":hashlib.sha256(raw).hexdigest(),"source_executed":False,"linked":False,"temporary_files_removed":True,"epistemic_status":"NATIVE_TOOL_OUTPUT_CAPTURED","process_isolation":"FIXED_TOOL_TEMPORARY_FILE_BOUNDS; OS_SANDBOX_NOT_ESTABLISHED"},sort_keys=True,separators=(",",":"))); raise SystemExit(0)
elif target=="WASM_BINARY" and source_format=="WASM_RELOCATABLE_OBJECT":
 if raw is None or len(raw)>8000000 or not raw.startswith(b"\x00asm\x01\x00\x00\x00"): refuse("LLVM_WASM_RELOCATABLE_OBJECT_INVALID")
 tool=shutil.which("wasm-ld")
 if not tool: refuse("WASM_LD_UNAVAILABLE")
 with tempfile.TemporaryDirectory(prefix="p1-wasm-link-lab-") as td:
  obj=pathlib.Path(td)/"fixture.o"; out=pathlib.Path(td)/"module.wasm"; obj.write_bytes(raw)
  args=[tool,"--no-entry","--export-all","--no-gc-sections","-o",str(out),str(obj)]
  env={"PATH":"/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin","HOME":td,"TMPDIR":td,"LC_ALL":"C","LANG":"C"}
  p=subprocess.run(args,cwd=td,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,shell=False,timeout=15,check=False)
  if p.returncode: refuse("WASM_LD_LINK_REFUSED:"+p.stderr.decode(errors="replace")[-700:])
  if not out.is_file() or out.stat().st_size>8000000: refuse("WASM_LD_OUTPUT_LIMIT_OR_MISSING")
  linked=out.read_bytes()
  if not linked.startswith(b"\x00asm\x01\x00\x00\x00"): refuse("WASM_LD_FINAL_MODULE_MAGIC_INVALID")
  version=subprocess.run([tool,"--version"],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,shell=False,timeout=5,check=False).stdout.decode(errors="replace").splitlines()[0]
  print(json.dumps({"representation":"WASM_BINARY","native_output":{"format":"WASM_BINARY_BYTES_BASE64","length":len(linked),"sha256":hashlib.sha256(linked).hexdigest(),"bytes_base64":base64.b64encode(linked).decode("ascii")},"producer":"LLVM_LLD_WASM_NATIVE_LINKER","tool":"wasm-ld","tool_version":version,"tool_args":args[1:-1],"source_sha256":hashlib.sha256(raw).hexdigest(),"output_sha256":hashlib.sha256(linked).hexdigest(),"source_executed":False,"linked":True,"module_instantiated":False,"temporary_files_removed":True,"epistemic_status":"NATIVE_LINKER_OUTPUT_CAPTURED","process_isolation":"FIXED_TOOL_ARGUMENTS_BOUNDED_TEMPORARY_OBJECT; OS_SANDBOX_NOT_ESTABLISHED"},sort_keys=True,separators=(",",":"))); raise SystemExit(0)
else: refuse("LLVM_FIXED_SOURCE_TARGET_PAIR_UNSUPPORTED")
tool=shutil.which(args[0])
if not tool: refuse("LLVM_TOOL_UNAVAILABLE:"+args[0])
args[0]=tool; env={"PATH":"/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin","HOME":"/tmp","TMPDIR":"/tmp","LC_ALL":"C","LANG":"C"}
p=subprocess.run(args,input=data,stdin=subprocess.DEVNULL if data is None else None,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,shell=False,timeout=15,check=False)
if p.returncode: refuse("LLVM_TRANSFORMATION_REFUSED:"+p.stderr.decode(errors="replace")[-700:])
if len(p.stdout)>8000000: refuse("LLVM_TRANSFORMATION_OUTPUT_LIMIT")
binary=target in ("LLVM_BITCODE","LLVM_OPTIMIZED_BITCODE","LLVM_ELF_OBJECT","WASM_RELOCATABLE_OBJECT")
native={"format":target+"_BYTES_BASE64","length":len(p.stdout),"sha256":hashlib.sha256(p.stdout).hexdigest(),"bytes_base64":base64.b64encode(p.stdout).decode("ascii")} if binary else p.stdout.decode(errors="replace")
print(json.dumps({"representation":target,"native_output":native,"producer":"LLVM_CLANG_LLVM","tool":pathlib.Path(tool).name,"tool_args":args[1:],"source_sha256":hashlib.sha256((data or b"")).hexdigest(),"output_sha256":hashlib.sha256(p.stdout).hexdigest(),"source_executed":False,"linked":False,"temporary_files_removed":True,"epistemic_status":"NATIVE_TOOL_OUTPUT_CAPTURED","process_isolation":"FIXED_ARGS_BOUNDED_INPUT_TIMEOUT_OUTPUT; OS_SANDBOX_NOT_ESTABLISHED"},sort_keys=True,separators=(",",":")))'''


def _wsl_llvm_transform(value: Any, context: dict[str, Any], *,
                        source_format: str | None = None, target: str | None = None) -> dict[str, Any]:
    if context.get("execution_scope") != "LABORATORY":
        raise TranslationCompositionError("LABORATORY_SCOPE_REQUIRED")
    target = target or context.get("llvm_target")
    source_format = source_format or context.get("llvm_source_format")
    source_receipt = value
    text = None; raw = None; input_digest = None
    if source_format == "C_SOURCE":
        if type(value) is not str or len(value.encode("utf-8")) > 256_000 or "\0" in value:
            raise TranslationCompositionError("LLVM_C_SOURCE_LIMIT")
        if re.search(r"(?m)^\s*#", value):
            raise TranslationCompositionError("LLVM_C_PREPROCESSOR_DIRECTIVE_REFUSED")
        if re.search(r"\b(?:asm|__asm__|__asm)\b", value, re.I):
            raise TranslationCompositionError("LLVM_C_INLINE_ASSEMBLER_DIRECTIVE_REFUSED")
        text = value; input_digest = _sha(value)
    elif source_format in {"LLVM_IR_TEXT", "LLVM_OPTIMIZED_IR_TEXT", "LLVM_ASSEMBLY"}:
        if type(value) is dict and value.get("representation") == source_format:
            value = value.get("native_output")
        if type(value) is not str or len(value.encode("utf-8")) > 2_000_000:
            raise TranslationCompositionError("LLVM_IR_TEXT_LIMIT")
        text = value; input_digest = _sha(value)
    elif source_format in {"LLVM_BITCODE", "LLVM_OPTIMIZED_BITCODE", "LLVM_ELF_OBJECT", "WASM_RELOCATABLE_OBJECT"}:
        expected = source_format
        native = value.get("native_output") if type(value) is dict else None
        if type(native) is not dict or value.get("representation") != expected:
            raise TranslationCompositionError("LLVM_TYPED_BINARY_RECEIPT_REQUIRED")
        encoded = native.get("bytes_base64")
        if type(encoded) is not str or len(encoded) > 11_000_000:
            raise TranslationCompositionError("LLVM_BINARY_INPUT_LIMIT")
        try: raw = base64.b64decode(encoded, validate=True)
        except Exception as exc: raise TranslationCompositionError("LLVM_BINARY_BASE64_INVALID") from exc
        input_digest = _sha(raw)
        if len(raw) != native.get("length") or input_digest != native.get("sha256"):
            raise TranslationCompositionError("LLVM_BINARY_RECEIPT_INTEGRITY_MISMATCH")
        if source_format == "LLVM_ELF_OBJECT" and not raw.startswith(b"\x7fELF"):
            raise TranslationCompositionError("LLVM_OBJECT_FORMAT_MISMATCH")
        if source_format == "WASM_RELOCATABLE_OBJECT" and not raw.startswith(b"\x00asm\x01\x00\x00\x00"):
            raise TranslationCompositionError("LLVM_WASM_OBJECT_FORMAT_MISMATCH")
        if source_format in {"LLVM_BITCODE", "LLVM_OPTIMIZED_BITCODE"} and not raw.startswith(b"BC\xc0\xde"):
            raise TranslationCompositionError("LLVM_BITCODE_MAGIC_MISMATCH")
    else:
        raise TranslationCompositionError("LLVM_SOURCE_REPRESENTATION_UNSUPPORTED")
    requested_passes = context.get("llvm_passes")
    if requested_passes is not None and (type(requested_passes) is not list or not requested_passes
            or len(requested_passes) > 8 or any(type(name) is not str
                or not re.fullmatch(r"[a-z][a-z0-9-]{0,80}", name) for name in requested_passes)):
        raise TranslationCompositionError("LLVM_PASS_PIPELINE_INVALID")
    profile = discover_wsl_linux_environment()
    if profile.get("status") != "PROFILE_CAPTURED":
        raise TranslationCompositionError("WSL_ENVIRONMENT_UNAVAILABLE")
    request = json.dumps({"source_format": source_format, "target": target, "text": text,
        "bytes": base64.b64encode(raw).decode("ascii") if raw is not None else None,
        "llvm_passes": requested_passes},
        separators=(",", ":")).encode("utf-8")
    result = _wsl_fixed_command(["--distribution", profile["distribution_entry"]["name"],
        "--exec", "python3", "-c", _WSL_LLVM_TRANSFORM_SCRIPT], stdin=request, timeout=25)
    if result.returncode:
        raise TranslationCompositionError("WSL_LLVM_TRANSFORMATION_REFUSED:"+
            _decode_wsl_text(result.stderr or result.stdout)[-800:])
    output = json.loads(result.stdout.decode("utf-8"))
    native_input = text.encode("utf-8") if text is not None else (raw or b"")
    expected_native_sha256 = hashlib.sha256(native_input).hexdigest()
    if output.get("representation") != target or output.get("source_sha256") not in (None, expected_native_sha256):
        raise TranslationCompositionError("LLVM_TRANSFORMATION_RECEIPT_MISMATCH")
    output.update({"platform": "WSL2_UBUNTU_GUEST", "platform_profile_id": profile["platform_profile_id"],
        "llvm_profile_versions": {name: profile.get("tools", {}).get(name, {}).get("version_line")
            for name in ("clang", "llvm-as", "llvm-dis", "opt", "llc")}})
    return output


def _llvm_ir_to_operation_projection(value: Any, context: dict[str, Any]) -> dict[str, Any]:
    """Use LLVM's parser and C API iterators; prefer local native LLVM over WSL."""
    if context.get("execution_scope") != "LABORATORY":
        raise TranslationCompositionError("LABORATORY_SCOPE_REQUIRED")
    receipt=value if type(value) is dict else None
    text=receipt.get("native_output") if receipt and receipt.get("representation")=="LLVM_IR_TEXT" else value
    if type(text) is not str or len(text.encode("utf-8"))>2_000_000:
        raise TranslationCompositionError("LLVM_OPERATION_PROJECTION_INPUT_INVALID")
    from obsidia_llvm_native_binding_v1 import (LLVMNativeBindingError, find_llvm_c_api_library,
        native_diagnostic_to_ir_error, project_llvm_ir_text)
    local_library=find_llvm_c_api_library()
    if local_library:
        try: body=project_llvm_ir_text(text,source_ref=context.get("source_ref","input:llvm-ir"))
        except LLVMNativeBindingError as exc:
            error=TranslationCompositionError(str(exc))
            if str(exc).startswith(("LLVM_NATIVE_PARSE_REFUSED:","LLVM_NATIVE_VERIFY_REFUSED:")):
                error.native_error_ir_candidate=native_diagnostic_to_ir_error(str(exc),
                    source_ref=context.get("source_ref","input:llvm-ir"),producer="LLVM_C_API_PARSE_OR_VERIFY")
            raise error from exc
        body["parser_platform"]="LOCAL_NATIVE_LLVM_LIBRARY"
    else:
        profile=discover_wsl_linux_environment()
        if profile.get("status")!="PROFILE_CAPTURED" or profile.get("tools",{}).get("llvm-as",{}).get("status")!="AVAILABLE":
            raise TranslationCompositionError("LLVM_C_API_LIBRARY_UNAVAILABLE_NO_WSL_FALLBACK")
        runtime_path=Path(__file__).resolve()
        runtime_dir=runtime_path.parent
        if not runtime_dir.drive:
            raise TranslationCompositionError("WSL_RUNTIME_PATH_MAPPING_UNAVAILABLE")
        wsl_path=f"/mnt/{runtime_dir.drive[0].lower()}/"+"/".join(runtime_dir.parts[1:])
        script=("import sys,json\n"
            "sys.path.insert(0,"+repr(wsl_path)+")\n"
            "from obsidia_llvm_native_binding_v1 import project_llvm_ir_text,LLVMNativeBindingError\n"
            "r=json.load(sys.stdin)\n"
            "try:\n"
            " p=project_llvm_ir_text(r['text'],source_ref=r['source_ref'])\n"
            " print(json.dumps({'status':'NATIVE_PARSE_AND_PROJECTION_PASS','projection':p},ensure_ascii=False,separators=(',',':')))\n"
            "except LLVMNativeBindingError as e:\n"
            " print(json.dumps({'status':'NATIVE_PARSE_REFUSED','diagnostic':str(e)}))\n")
        request=json.dumps({"text":text,"source_ref":context.get("source_ref","input:llvm-ir")},
            ensure_ascii=False,separators=(",",":" )).encode("utf-8")
        result=_wsl_fixed_command(["--distribution",profile["distribution_entry"]["name"],
            "--exec","python3","-c",script],stdin=request,timeout=30)
        if result.returncode:
            raise TranslationCompositionError("LLVM_C_API_PROJECTION_FAILED:"+
                _decode_wsl_text(result.stderr or result.stdout)[-800:])
        try: output=json.loads(result.stdout.decode("utf-8"))
        except Exception as exc: raise TranslationCompositionError("LLVM_C_API_PROJECTION_RECEIPT_INVALID") from exc
        if output.get("status")!="NATIVE_PARSE_AND_PROJECTION_PASS":
            diagnostic=str(output.get("diagnostic","LLVM_NATIVE_PARSE_REFUSED"))[:1200]
            error=TranslationCompositionError(diagnostic)
            if diagnostic.startswith(("LLVM_NATIVE_PARSE_REFUSED:","LLVM_NATIVE_VERIFY_REFUSED:")):
                error.native_error_ir_candidate=native_diagnostic_to_ir_error(diagnostic,
                    source_ref=context.get("source_ref","input:llvm-ir"),producer="LLVM_C_API_PARSE_OR_VERIFY")
            raise error
        body=output["projection"]
        body["parser_platform"]="WSL2_GUEST_NATIVE_LLVM_LIBRARY"
        body["parser"]["llvm_profile_version"]=profile.get("tools",{}).get("llvm-as",{}).get("version_line")
    if (type(body) is not dict or body.get("source_ir_spec_sha256")!=IR_SOURCE_SPEC_SHA256
            or body.get("ir_alphabet")!=sorted(IR_TOKENS)
            or body.get("source_sha256")!=hashlib.sha256(text.encode("utf-8")).hexdigest()
            or body.get("source_text_preserved")!=text):
        raise TranslationCompositionError("LLVM_C_API_PROJECTION_CONTRACT_MISMATCH")
    body["source_epistemic_status"]=(receipt.get("epistemic_status") if receipt else "INPUT_TEXT_DECLARED_OR_PROVIDED")
    body["projection_sha256"]=_sha({k:v for k,v in body.items() if k!="projection_sha256"})
    return {"representation":"IR_OPERATIONAL_STRUCTURE","native_output":body,
        "source_sha256":body["source_sha256"],"producer":"LLVM_NATIVE_C_API_TO_HISTORICAL_TOKEN_CANDIDATE_BINDING",
        "source_executed":False,"execution_authorized":False,"allowed_to_act":False}


def _local_llvm_c_api_library() -> str | None:
    from obsidia_llvm_native_binding_v1 import find_llvm_c_api_library
    return find_llvm_c_api_library()


def _local_llvm_operation_projection_edges() -> tuple[dict[str, Any], ...]:
    library=_local_llvm_c_api_library()
    if not library: return ()
    return ({"source":"LLVM_IR_TEXT","target":"IR_OPERATIONAL_STRUCTURE",
        "engine":"LOCAL_NATIVE_LLVM_C_API_OPERATION_PROJECTION","fn":_llvm_ir_to_operation_projection,
        "loss":["ONLY_NATIVE_C_API_STRUCTURES_MAPPED_TO_CANDIDATE_IR_TOKENS","UNMAPPED_LLVM_OPERATIONS_RETAINED_AS_NATIVE_STRUCTURE"],
        "inverse":"EXACT_LLVM_IR_SOURCE_PRESERVED_IN_PROJECTION; NOT_INVERSION_OF_COMPILATION",
        "engine_version":library,"platform_profile_id":"LOCAL_LLVM_C_API_PROFILE_V1",
        "profile_id":"LLVM_C_API_OPERATION_BINDING_V2",
        "required_context":{"execution_scope":"LABORATORY"},
        "input_contract":{"representation":"LLVM_IR_TEXT","python_type":"dict","schema_id":"P1_LLVM_IR_TEXT_CANDIDATE_V1","max_bytes":2_000_000},
        "output_contract":{"representation":"IR_OPERATIONAL_STRUCTURE","python_type":"dict","schema_id":"P1_IR_OPERATION_PROJECTION_CANDIDATE_V2"},
        "constraints":["LLVM C API parser and native module iteration","No source execution","Candidate historical-token binding","No causal or semantic authority"],
        "preconditions":["Locally loadable LLVM shared library","LABORATORY scope"]},)


def _verified_ir_trace_to_operation_projection(value: Any, context: dict[str, Any]) -> dict[str, Any]:
    if context.get("execution_scope")!="LABORATORY":
        raise TranslationCompositionError("LABORATORY_SCOPE_REQUIRED")
    from obsidia_industrial_operation_projection_v1 import NativeProjectionError, project_verified_trace_to_ir_operation_structure
    try:
        body=project_verified_trace_to_ir_operation_structure(value)
    except NativeProjectionError as exc:
        raise TranslationCompositionError(str(exc)) from exc
    return {"representation":"IR_OPERATIONAL_STRUCTURE","native_output":body,
        "producer":"HISTORICAL_IR_TRACE_AND_OPERATION_GRAPH_PRODUCERS",
        "source_sha256":body["source_ir_sha256"],"source_executed_by_projection":False,
        "execution_authorized":False,"allowed_to_act":False}


def _verified_ir_trace_projection_edges() -> tuple[dict[str,Any],...]:
    return tuple({"source":source,"target":"IR_OPERATIONAL_STRUCTURE",
        "engine":"HISTORICAL_IR_TRACE_OPERATION_GRAPH_VERIFIED_BINDING",
        "fn":_verified_ir_trace_to_operation_projection,
        "loss":[],"inverse":"IR_OPERATIONAL_STRUCTURE_TO_EVENT_OPERATION_GRAPH_AND_TRACE_ROUNDTRIP_VERIFIED_BY_NATIVE_ORGANS",
        "platform_profile_id":"IR_L2_SHARED_HISTORICAL_ALPHABET_V1",
        "profile_id":"VERIFIED_IR_TRACE_TO_OPERATIONAL_STRUCTURE_V1",
        "required_context":{"execution_scope":"LABORATORY"},
        "input_contract":{"representation":source,"python_type":"dict",
            "schema_id":"OBSIDIA_IR_L2_STRUCTURAL_V1" if source=="IR_TRACE" else "OBSIDIA_IR_OPERATION_GRAPH_CANDIDATE_V1"},
        "output_contract":{"representation":"IR_OPERATIONAL_STRUCTURE","python_type":"dict",
            "schema_id":"P1_VERIFIED_TRACE_OPERATION_PROJECTION_CANDIDATE_V1"},
        "constraints":["Calls existing trace and graph verifiers","No evidence relabeling",
            "Capture order is not causality","No execution during projection"],
        "preconditions":["Source trace/graph cryptographically self-consistent under existing verifier","LABORATORY scope"]}
        for source in ("IR_TRACE","EVENT_OPERATION_GRAPH"))


def _wsl_llvm_edges(profile: dict[str, Any]) -> tuple[dict[str, Any], ...]:
    tools = profile.get("tools", {})
    requirements = [
        ("C_SOURCE", "LLVM_CLANG_AST_JSON", ("clang",)),
        ("C_SOURCE", "LLVM_IR_TEXT", ("clang",)),
        ("C_SOURCE", "LLVM_BITCODE", ("clang",)),
        ("LLVM_IR_TEXT", "LLVM_BITCODE", ("llvm-as",)),
        ("LLVM_OPTIMIZED_IR_TEXT", "LLVM_BITCODE", ("llvm-as",)),
        ("LLVM_BITCODE", "LLVM_IR_TEXT", ("llvm-dis",)),
        ("LLVM_OPTIMIZED_BITCODE", "LLVM_IR_TEXT", ("llvm-dis",)),
        ("LLVM_IR_TEXT", "LLVM_OPTIMIZED_IR_TEXT", ("opt",)),
        ("LLVM_BITCODE", "LLVM_OPTIMIZED_IR_TEXT", ("opt",)),
        ("LLVM_OPTIMIZED_IR_TEXT", "LLVM_OPTIMIZED_BITCODE", ("llvm-as",)),
        ("LLVM_OPTIMIZED_BITCODE", "LLVM_OPTIMIZED_IR_TEXT", ("llvm-dis",)),
        ("LLVM_BITCODE", "LLVM_OPTIMIZED_BITCODE", ("opt",)),
        ("LLVM_IR_TEXT", "LLVM_ASSEMBLY", ("llc",)),
        ("LLVM_OPTIMIZED_IR_TEXT", "LLVM_ASSEMBLY", ("llc",)),
        ("LLVM_IR_TEXT", "LLVM_ELF_OBJECT", ("llc",)),
        ("LLVM_OPTIMIZED_IR_TEXT", "LLVM_ELF_OBJECT", ("llc",)),
        ("LLVM_ASSEMBLY", "LLVM_ELF_OBJECT", ("llvm-mc",)),
        ("LLVM_IR_TEXT", "WASM_RELOCATABLE_OBJECT", ("llc",)),
        ("LLVM_OPTIMIZED_IR_TEXT", "WASM_RELOCATABLE_OBJECT", ("llc",)),
        ("WASM_RELOCATABLE_OBJECT", "WASM_BINARY", ("wasm-ld",)),
        ("LLVM_ELF_OBJECT", "LLVM_OBJECT_SYMBOLS", ("llvm-nm",)),
        ("LLVM_ELF_OBJECT", "LLVM_OBJECT_DISASSEMBLY", ("llvm-objdump",)),
        ("LLVM_ELF_OBJECT", "LLVM_OBJECT_METADATA", ("llvm-readobj",)),
    ]
    edges = []
    for source, target, needed_tools in requirements:
        if not all(tools.get(name, {}).get("status") == "AVAILABLE" for name in needed_tools):
            continue
        schema = "P1_" + target + "_CANDIDATE_V1"
        linking=source=="WASM_RELOCATABLE_OBJECT" and target=="WASM_BINARY"
        edges.append({"source": source, "target": target,
            "engine": "WSL2_LLVM_CLANG_FIXED_FAMILY_ADAPTER",
            "fn": partial(_wsl_llvm_transform, source_format=source, target=target),
            "loss": ["SOURCE_LEVEL_NAMES_TRIVIA_AND_TARGET_SPECIFICS_MAY_NOT_SURVIVE"],
            "inverse": "DIRECTIONAL_TOOL_CONTRACT_ONLY; ROUNDTRIP_MUST_BE_TESTED",
            "engine_version": tools.get(needed_tools[0], {}).get("version_line"),
            "platform_profile_id": profile.get("platform_profile_id"),
            "profile_id": "FIXED_LLVM_18_LAB_PROFILE_" + source + "_TO_" + target,
            "required_context": {"execution_scope": "LABORATORY"},
            "input_contract": {"representation": source, "python_type":
                "str" if source == "C_SOURCE" else "dict",
                "schema_id": "P1_" + source + "_CANDIDATE_V1",
                "max_bytes": 2_000_000 if source in {"LLVM_IR_TEXT", "LLVM_OPTIMIZED_IR_TEXT", "LLVM_ASSEMBLY"} else 256_000 if source == "C_SOURCE" else 8_000_000},
            "output_contract": {"representation": target, "python_type": "dict", "schema_id": schema,
                "transformation_parameters": ["llvm_passes"] if target in {"LLVM_OPTIMIZED_IR_TEXT", "LLVM_OPTIMIZED_BITCODE"} else []},
            "constraints": (["Fixed wasm-ld arguments: --no-entry --export-all --no-gc-sections",
                "No shell or source execution", "15 second timeout", "8 MB object and module caps",
                "Temporary object and module only", "OS sandbox not established for linker invocation"]
                if linking else ["Fixed LLVM tools and arguments", "No shell", "No source execution or linking",
                "No include or inline-assembler directives", "15 second timeout", "8 MB output cap",
                "Temporary object file only", "OS sandbox not established for compiler invocation"]),
            "preconditions": ["LABORATORY scope", "Versioned WSL2 toolchain profile",
                "Output validation or downstream parser is required"]})
        edges.append({"source": target, "target": "IR_VALUE",
            "engine": "HISTORICAL_IR_L2_VALUE_ENCODER", "fn": _value_to_ir,
            "loss": ["INDUSTRIAL_IR_PAYLOAD_ENCODING_ONLY; NOT SEMANTIC_BINDING"],
            "inverse": "IR_VALUE_DECODE_WHEN_VALID",
            "platform_profile_id": "IR_L2_SHARED_HISTORICAL_ALPHABET_V1",
            "input_contract": {"representation": target, "python_type": "dict", "schema_id": schema},
            "output_contract": {"representation": "IR_VALUE", "python_type": "dict",
                "schema_id": "OBSIDIA_IR_L2_STRUCTURAL_V1"}})
    if not _local_llvm_c_api_library(): edges.append({"source":"LLVM_IR_TEXT","target":"IR_OPERATIONAL_STRUCTURE",
        "engine":"P1_CANDIDATE_LLVM_IR_TO_HISTORICAL_TOKEN_BINDING",
        "fn":_llvm_ir_to_operation_projection,
        "loss":["ONLY_NATIVE_LLVM_C_API_STRUCTURES_MAPPED_TO_CANDIDATE_IR_TOKENS",
            "UNMAPPED_LLVM_OPERATIONS_RETAINED_AS_NATIVE_STRUCTURE"],
        "inverse":"EXACT_LLVM_IR_SOURCE_PRESERVED_IN_PROJECTION; NOT_INVERSION_OF_COMPILATION",
        "platform_profile_id":"IR_L2_SHARED_HISTORICAL_ALPHABET_V1",
        "profile_id":"WSL_LLVM_C_API_OPERATION_BINDING_V2",
        "required_context":{"execution_scope":"LABORATORY"},
        "input_contract":{"representation":"LLVM_IR_TEXT","python_type":"dict",
            "schema_id":"P1_LLVM_IR_TEXT_CANDIDATE_V1","max_bytes":2_000_000},
        "output_contract":{"representation":"IR_OPERATIONAL_STRUCTURE","python_type":"dict",
            "schema_id":"P1_IR_OPERATION_PROJECTION_CANDIDATE_V2"},
        "constraints":["Native LLVM C API parser and module iteration","No code execution","Candidate mappings only",
            "No action or authority semantics"],
        "preconditions":["Versioned Ubuntu WSL2 LLVM C API library","LABORATORY scope"]})
    target_catalogue=tools.get("clang-target-catalogue",{})
    if target_catalogue.get("status")=="CAPTURED" and re.search(r"(?m)^\s*wasm32\s+",target_catalogue.get("output","")):
        for source in ("LLVM_IR_TEXT","LLVM_OPTIMIZED_IR_TEXT"):
            target="WASM_RELOCATABLE_OBJECT"; schema="P1_WASM_RELOCATABLE_OBJECT_CANDIDATE_V1"
            edges.append({"source":source,"target":target,"engine":"WSL2_LLVM_WEBASSEMBLY_BACKEND",
                "fn":partial(_wsl_llvm_transform,source_format=source,target=target),
                "loss":["TARGET_SPECIFIC_OBJECT; LLVM_WASM_LINKING_METADATA_PRESENT; NOT_FINAL_MODULE"],
                "inverse":"OBJECT_DISASSEMBLY_AVAILABLE; NOT_SOURCE_OR_MODULE_INVERSE",
                "engine_version":tools.get("llc",{}).get("version_line"),"platform_profile_id":profile.get("platform_profile_id"),
                "profile_id":"LLVM_WASM32_FIXED_BACKEND_"+source,
                "required_context":{"execution_scope":"LABORATORY"},
                "input_contract":{"representation":source,"python_type":"str","schema_id":"P1_"+source+"_CANDIDATE_V1","max_bytes":2_000_000},
                "output_contract":{"representation":target,"python_type":"dict","schema_id":schema},
                "constraints":["Fixed wasm32-unknown-unknown target","Object output only","No wasm-ld available; no final module linked","No program execution"],
                "preconditions":["LLVM wasm32 backend listed by clang","LABORATORY scope"]})
    return tuple(edges)


_WSL_MLIR_TRANSFORM_SCRIPT = r'''import hashlib,json,os,shutil,subprocess,sys,tempfile
r=json.load(sys.stdin); source=r.get("source"); source_format=r.get("source_format"); target=r.get("target")
if not isinstance(source,str) or len(source.encode())>2000000 or "\0" in source: raise SystemExit("MLIR_TEXT_INPUT_INVALID")
if source_format=="MLIR_TEXT" and target=="MLIR_CANONICALIZED_TEXT": args=["mlir-opt-18","--verify-each","--mlir-print-op-generic","--canonicalize","--cse","-o","-","-"]
elif source_format=="MLIR_TEXT" and target=="LLVM_IR_TEXT": args=["mlir-translate-18","--mlir-to-llvmir","-"]
elif source_format=="LLVM_IR_TEXT" and target=="MLIR_LLVM_DIALECT_TEXT": args=["mlir-translate-18","--import-llvm","-"]
else: raise SystemExit("MLIR_FIXED_SOURCE_TARGET_PAIR_UNSUPPORTED")
exe=shutil.which(args[0])
if not exe: raise SystemExit("MLIR_TOOL_UNAVAILABLE:"+args[0])
args[0]=exe; env={"PATH":"/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin","HOME":"/tmp","TMPDIR":"/tmp","LC_ALL":"C","LANG":"C"}
p=subprocess.run(args,input=source.encode(),env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,shell=False,timeout=15,check=False)
if p.returncode: raise SystemExit("MLIR_TRANSFORMATION_REFUSED:"+p.stderr.decode(errors="replace")[-700:])
if len(p.stdout)>2000000: raise SystemExit("MLIR_OUTPUT_LIMIT")
out=p.stdout.decode(errors="replace")
print(json.dumps({"representation":target,"native_output":out,"producer":"MLIR_NATIVE_TOOLS","tool":args[0].split("/")[-1],"tool_args":args[1:],"source_sha256":hashlib.sha256(source.encode()).hexdigest(),"output_sha256":hashlib.sha256(p.stdout).hexdigest(),"source_executed":False,"linked":False,"epistemic_status":"NATIVE_TOOL_TRANSFORMATION_CAPTURED","process_isolation":"FIXED_PASSES_BOUNDED_TEXT_TIMEOUT; OS_SANDBOX_NOT_ESTABLISHED"},sort_keys=True,separators=(",",":")))'''


def _wsl_mlir_transform(value: Any, context: dict[str, Any], *,
                        source_format: str | None = None, target: str | None = None) -> dict[str, Any]:
    if context.get("execution_scope") != "LABORATORY":
        raise TranslationCompositionError("LABORATORY_SCOPE_REQUIRED")
    source_format = source_format or context.get("mlir_source_format")
    if type(value) is dict:
        if value.get("representation") != source_format or type(value.get("native_output")) is not str:
            raise TranslationCompositionError("MLIR_TYPED_TEXT_RECEIPT_REQUIRED")
        value = value["native_output"]
    if type(value) is not str or len(value.encode("utf-8")) > 2_000_000:
        raise TranslationCompositionError("MLIR_TEXT_INPUT_LIMIT")
    target = target or context.get("mlir_target")
    profile = discover_wsl_linux_environment()
    if profile.get("status") != "PROFILE_CAPTURED":
        raise TranslationCompositionError("WSL_ENVIRONMENT_UNAVAILABLE")
    request = json.dumps({"source": value, "source_format": source_format, "target": target},
                         separators=(",", ":")).encode("utf-8")
    result = _wsl_fixed_command(["--distribution", profile["distribution_entry"]["name"],
        "--exec", "python3", "-c", _WSL_MLIR_TRANSFORM_SCRIPT], stdin=request, timeout=25)
    if result.returncode:
        raise TranslationCompositionError("WSL_MLIR_TRANSFORMATION_REFUSED:"+
            _decode_wsl_text(result.stderr or result.stdout)[-800:])
    output = json.loads(result.stdout.decode("utf-8"))
    if output.get("representation") != target or output.get("source_sha256") != hashlib.sha256(value.encode("utf-8")).hexdigest():
        raise TranslationCompositionError("MLIR_TRANSFORMATION_RECEIPT_MISMATCH")
    output.update({"platform": "WSL2_UBUNTU_GUEST", "platform_profile_id": profile["platform_profile_id"],
        "engine_version": profile.get("tools", {}).get("mlir-opt-18", {}).get("version_line")})
    return output


def _wsl_mlir_edges(profile: dict[str, Any]) -> tuple[dict[str, Any], ...]:
    tools = profile.get("tools", {})
    specs = [("MLIR_TEXT", "MLIR_CANONICALIZED_TEXT", "mlir-opt-18"),
        ("MLIR_TEXT", "LLVM_IR_TEXT", "mlir-translate-18"),
        ("LLVM_IR_TEXT", "MLIR_LLVM_DIALECT_TEXT", "mlir-translate-18")]
    edges = []
    for source, target, tool in specs:
        if tools.get(tool, {}).get("status") != "AVAILABLE":
            continue
        schema = "P1_" + target + "_CANDIDATE_V1"
        edges.append({"source": source, "target": target,
            "engine": "WSL2_MLIR_FIXED_FAMILY_ADAPTER",
            "fn": partial(_wsl_mlir_transform, source_format=source, target=target),
            "loss": ["MLIR_CANONICALIZATION_OR_DIALECT_CONVERSION_MAY_CHANGE_TEXT_AND_OP_ORDER"],
            "inverse": "DIRECTIONAL_DIALECT_CONVERSION; ROUNDTRIP_NOT_ASSUMED",
            "engine_version": tools[tool].get("version_line"),
            "platform_profile_id": profile.get("platform_profile_id"),
            "profile_id": "MLIR_18_FIXED_PROFILE_" + source + "_TO_" + target,
            "required_context": {"execution_scope": "LABORATORY"},
            "input_contract": {"representation": source, "python_type": "dict" if source == "LLVM_IR_TEXT" else "str",
                "schema_id": "P1_" + source + "_CANDIDATE_V1", "max_bytes": 2_000_000},
            "output_contract": {"representation": target, "python_type": "dict", "schema_id": schema},
            "constraints": ["Fixed native translator/pass flags", "No plugins, filters, shell or file input",
                "15 second timeout", "2 MB output cap", "No source execution"],
            "preconditions": ["Versioned Ubuntu WSL2 MLIR tool profile", "LABORATORY scope"]})
        edges.append({"source": target, "target": "IR_VALUE", "engine": "HISTORICAL_IR_L2_VALUE_ENCODER",
            "fn": _value_to_ir, "loss": ["NATIVE_MLIR_TEXT_STORED_AS_DATA; NOT_MAPPED_TO_IR_OPERATIONS"],
            "inverse": "IR_VALUE_DECODE_WHEN_VALID", "platform_profile_id": "IR_L2_SHARED_HISTORICAL_ALPHABET_V1",
            "input_contract": {"representation": target, "python_type": "dict", "schema_id": schema},
            "output_contract": {"representation": "IR_VALUE", "python_type": "dict",
                "schema_id": "OBSIDIA_IR_L2_STRUCTURAL_V1"}})
    if tools.get("mlir-opt-18", {}).get("status") == "AVAILABLE":
        edges.append({"source":"MLIR_TEXT","target":"IR_OPERATIONAL_STRUCTURE",
            "engine":"MLIR_NATIVE_GENERIC_PRINTER_CANDIDATE_BINDING","fn":_mlir_ir_to_operation_projection,
            "loss":["DIALECT_OPERATIONS_WITHOUT_EXPLICIT_TOKEN_BINDING_REMAIN_NATIVE_ONLY"],
            "inverse":"NATIVE_GENERIC_OPERATION_TEXT_PRESERVED; NOT_CAUSAL_OR_RUNTIME_INVERSE",
            "engine_version":tools["mlir-opt-18"].get("version_line"),
            "platform_profile_id":profile.get("platform_profile_id"),
            "profile_id":"MLIR_NATIVE_OPERATION_STRUCTURE_CANDIDATE_V1",
            "required_context":{"execution_scope":"LABORATORY"},
            "input_contract":{"representation":"MLIR_TEXT","python_type":"str",
                "schema_id":"P1_MLIR_TEXT_CANDIDATE_V1","max_bytes":2_000_000},
            "output_contract":{"representation":"IR_OPERATIONAL_STRUCTURE","python_type":"dict",
                "schema_id":"P1_MLIR_OPERATION_PROJECTION_CANDIDATE_V1"},
            "constraints":["MLIR native verifier and generic printer", "No source execution",
                "Candidate operation mappings only", "No causal or authority semantics"],
            "preconditions":["Versioned MLIR native tools", "LABORATORY scope"]})
    return tuple(edges)


def _mlir_ir_to_operation_projection(value: Any, context: dict[str, Any]) -> dict[str, Any]:
    if context.get("execution_scope") != "LABORATORY":
        raise TranslationCompositionError("LABORATORY_SCOPE_REQUIRED")
    receipt=value if type(value) is dict else None
    source=receipt.get("native_output") if receipt and receipt.get("representation")=="MLIR_TEXT" else value
    if type(source) is not str:
        raise TranslationCompositionError("MLIR_NATIVE_TEXT_REQUIRED")
    canonical=_wsl_mlir_transform(source,context,source_format="MLIR_TEXT",target="MLIR_CANONICALIZED_TEXT")
    from obsidia_industrial_operation_projection_v1 import NativeProjectionError, project_mlir_generic_operation_text
    try:
        projection=project_mlir_generic_operation_text(canonical["native_output"],
            source_ref=context.get("source_ref","input:mlir-native"))
    except NativeProjectionError as exc:
        raise TranslationCompositionError(str(exc)) from exc
    projection.update({"input_source_sha256":canonical.get("source_sha256"),
        "native_canonical_output_sha256":canonical.get("output_sha256"),
        "native_tool":canonical.get("tool"),"native_tool_version":canonical.get("engine_version"),
        "native_verification_performed":True,"canonicalization_performed":True,
        "parser_platform":canonical.get("platform_profile_id")})
    projection["projection_sha256"]=_sha({k:v for k,v in projection.items() if k!="projection_sha256"})
    return {"representation":"IR_OPERATIONAL_STRUCTURE","native_output":projection,
        "source_sha256":canonical.get("source_sha256"),"producer":"MLIR_NATIVE_GENERIC_PRINTER_CANDIDATE_BINDING",
        "source_executed":False,"execution_authorized":False,"allowed_to_act":False}


_WSL_WASM_TRANSFORM_SCRIPT = r'''import base64,hashlib,json,pathlib,shutil,subprocess,sys,tempfile
r=json.load(sys.stdin); source_format=r["source_format"]; target=r["target"]
text=r.get("text"); raw=base64.b64decode(r["bytes"],validate=True) if r.get("bytes") is not None else None
tools={"WAT_TEXT->WASM_BINARY":"wat2wasm","WASM_BINARY->WAT_TEXT":"wasm2wat","WASM_BINARY->WASM_VALIDATION_REPORT":"wasm-validate","WASM_BINARY->WASM_MODULE_DISASSEMBLY":"wasm-objdump","WASM_RELOCATABLE_OBJECT->WASM_OBJECT_DISASSEMBLY":"wasm-objdump","WASM_BINARY->WASM_OPTIMIZED_BINARY":"wasm-opt"}
key=source_format+"->"+target
if key not in tools: raise SystemExit("WASM_FIXED_SOURCE_TARGET_PAIR_UNSUPPORTED")
tool=shutil.which(tools[key])
if not tool: raise SystemExit("WASM_TOOL_UNAVAILABLE:"+tools[key])
env={"PATH":"/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin","HOME":"/tmp","TMPDIR":"/tmp","LC_ALL":"C","LANG":"C"}
with tempfile.TemporaryDirectory(prefix="p1-wasm-lab-") as td:
 base=pathlib.Path(td); src=base/("fixture.wat" if source_format=="WAT_TEXT" else "fixture.wasm"); src.write_text(text,encoding="utf-8") if text is not None else src.write_bytes(raw or b"")
 out=base/("result.wasm" if target in ("WASM_BINARY","WASM_OPTIMIZED_BINARY") else "result.wat")
 if target=="WASM_BINARY": args=[tool,str(src),"-o",str(out)]
 elif target=="WAT_TEXT": args=[tool,str(src),"-o",str(out)]
 elif target=="WASM_VALIDATION_REPORT": args=[tool,str(src)]
 elif target in ("WASM_MODULE_DISASSEMBLY","WASM_OBJECT_DISASSEMBLY"): args=[tool,"-x","-d",str(src)]
 else: args=[tool,str(src),"-O2","-o",str(out)]
 p=subprocess.run(args,cwd=td,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,shell=False,timeout=12,check=False)
 if p.returncode: raise SystemExit("WASM_TOOL_REFUSED:"+p.stderr.decode(errors="replace")[-600:])
 if target=="WASM_VALIDATION_REPORT": data={"valid":True,"validator":"WABT","exit_code":0,"module_instantiated":False}
 elif target in ("WASM_MODULE_DISASSEMBLY","WASM_OBJECT_DISASSEMBLY"): data=p.stdout.decode(errors="replace")
 else:
  if not out.is_file() or out.stat().st_size>8000000: raise SystemExit("WASM_OUTPUT_LIMIT_OR_MISSING")
  b=out.read_bytes()
  if target in ("WASM_BINARY","WASM_OPTIMIZED_BINARY") and not b.startswith(b"\0asm"): raise SystemExit("WASM_MAGIC_INVALID")
  if target=="WAT_TEXT": data=b.decode(errors="replace")
  else: data={"format":target+"_BYTES_BASE64","length":len(b),"sha256":hashlib.sha256(b).hexdigest(),"bytes_base64":base64.b64encode(b).decode("ascii")}
 source_hash=hashlib.sha256((text.encode() if text is not None else raw or b"")).hexdigest()
 print(json.dumps({"representation":target,"native_output":data,"producer":"WABT_OR_BINARYEN_NATIVE_TOOLS","tool":tools[key],"tool_args":args[1:],"source_sha256":source_hash,"source_executed":False,"linked":False,"module_instantiated":False,"temporary_files_removed":True,"epistemic_status":"NATIVE_TOOL_TRANSFORMATION_CAPTURED","process_isolation":"FIXED_TOOL_BOUNDED_TEMPORARY_FILES; OS_SANDBOX_NOT_ESTABLISHED"},sort_keys=True,separators=(",",":")))'''


def _wsl_wasm_transform(value: Any, context: dict[str, Any], *,
                        source_format: str | None = None, target: str | None = None) -> dict[str, Any]:
    if context.get("execution_scope") != "LABORATORY":
        raise TranslationCompositionError("LABORATORY_SCOPE_REQUIRED")
    source_format = source_format or context.get("wasm_source_format")
    target = target or context.get("wasm_target")
    text = None; raw = None
    if source_format == "WAT_TEXT":
        if type(value) is not str or len(value.encode("utf-8")) > 2_000_000:
            raise TranslationCompositionError("WAT_TEXT_INPUT_LIMIT")
        text = value
    elif source_format in {"WASM_BINARY", "WASM_RELOCATABLE_OBJECT"}:
        raw, _ = _object_bytes_from_compiler_receipt(value, expected_representation=source_format,
            expected_format=source_format+"_BYTES_BASE64", expected_magic=b"\0asm", max_bytes=8_000_000,
            expected_linked=None if source_format=="WASM_BINARY" else False)
    else:
        raise TranslationCompositionError("WASM_SOURCE_FORMAT_UNSUPPORTED")
    profile = discover_wsl_linux_environment()
    if profile.get("status") != "PROFILE_CAPTURED":
        raise TranslationCompositionError("WSL_ENVIRONMENT_UNAVAILABLE")
    request = json.dumps({"source_format": source_format, "target": target, "text": text,
        "bytes": base64.b64encode(raw).decode("ascii") if raw is not None else None},
        separators=(",", ":")).encode("utf-8")
    result = _wsl_fixed_command(["--distribution", profile["distribution_entry"]["name"],
        "--exec", "python3", "-c", _WSL_WASM_TRANSFORM_SCRIPT], stdin=request, timeout=25)
    if result.returncode:
        raise TranslationCompositionError("WSL_WASM_TRANSFORMATION_REFUSED:"+
            _decode_wsl_text(result.stderr or result.stdout)[-800:])
    output = json.loads(result.stdout.decode("utf-8"))
    if output.get("representation") != target:
        raise TranslationCompositionError("WASM_TRANSFORMATION_RECEIPT_MISMATCH")
    output.update({"platform": "WSL2_UBUNTU_GUEST", "platform_profile_id": profile["platform_profile_id"],
        "tool_version": profile.get("tools", {}).get("wasm2wat", {}).get("version_line")})
    return output


def _wsl_wasm_edges(profile: dict[str, Any]) -> tuple[dict[str, Any], ...]:
    tools = profile.get("tools", {}); specs = [
        ("WAT_TEXT", "WASM_BINARY", "wat2wasm"), ("WASM_BINARY", "WAT_TEXT", "wasm2wat"),
        ("WASM_BINARY", "WASM_VALIDATION_REPORT", "wasm-validate"),
        ("WASM_BINARY", "WASM_MODULE_DISASSEMBLY", "wasm-objdump"),
        ("WASM_RELOCATABLE_OBJECT", "WASM_OBJECT_DISASSEMBLY", "wasm-objdump"),
        ("WASM_BINARY", "WASM_OPTIMIZED_BINARY", "wasm-opt")]
    edges = []
    for source, target, tool in specs:
        if tools.get(tool, {}).get("status") != "AVAILABLE": continue
        schema="P1_"+target+"_CANDIDATE_V1"
        edges.append({"source":source,"target":target,"engine":"WSL2_WABT_BINARYEN_FIXED_FAMILY_ADAPTER",
            "fn":partial(_wsl_wasm_transform,source_format=source,target=target),"loss":["WASM_SECTION_ORDER_OR_CUSTOM_METADATA_MAY_CHANGE"],
            "inverse":"WAT_WASM_STRUCTURAL_ROUNDTRIP_PROFILE_ONLY","engine_version":tools[tool].get("version_line"),
            "platform_profile_id":profile.get("platform_profile_id"),
            "required_context":{"execution_scope":"LABORATORY"},
            "input_contract":{"representation":source,"python_type":"str" if source=="WAT_TEXT" else "dict",
                "schema_id":"P1_"+source+"_CANDIDATE_V1","max_bytes":2_000_000 if source=="WAT_TEXT" else 8_000_000},
            "output_contract":{"representation":target,"python_type":"dict","schema_id":schema},
            "constraints":["Fixed WABT/Binaryen tool and arguments","12 second timeout","8 MB output cap",
                "No module instantiation or execution","Temporary files only"],
            "preconditions":["Versioned Ubuntu WSL2 tool profile","LABORATORY scope"]})
        edges.append({"source":target,"target":"IR_VALUE","engine":"HISTORICAL_IR_L2_VALUE_ENCODER",
            "fn":_value_to_ir,"loss":["PORTABLE_MODULE_STRUCTURE_STORED_AS_DATA; NOT_EXECUTABLE_IR"],
            "inverse":"IR_VALUE_DECODE_WHEN_VALID","platform_profile_id":"IR_L2_SHARED_HISTORICAL_ALPHABET_V1",
            "input_contract":{"representation":target,"python_type":"dict","schema_id":schema},
            "output_contract":{"representation":"IR_VALUE","python_type":"dict","schema_id":"OBSIDIA_IR_L2_STRUCTURAL_V1"}})
    if tools.get("wasm-objdump", {}).get("status") == "AVAILABLE":
        edges.append({"source":"WASM_BINARY","target":"IR_OPERATIONAL_STRUCTURE",
            "engine":"WABT_NATIVE_DISASSEMBLY_CANDIDATE_BINDING","fn":_wsl_wasm_to_operation_projection,
            "loss":["UNMAPPED_WASM_OPCODE_AND_MODULE_METADATA_RETAINED_IN_NATIVE_DISASSEMBLY"],
            "inverse":"NATIVE_DISASSEMBLY_PRESERVED; NOT_MODULE_RECONSTRUCTION",
            "engine_version":tools["wasm-objdump"].get("version_line"),
            "platform_profile_id":profile.get("platform_profile_id"),
            "profile_id":"WABT_NATIVE_OPERATION_STRUCTURE_CANDIDATE_V1",
            "required_context":{"execution_scope":"LABORATORY"},
            "input_contract":{"representation":"WASM_BINARY","python_type":"dict",
                "schema_id":"P1_WASM_BINARY_CANDIDATE_V1","max_bytes":8_000_000},
            "output_contract":{"representation":"IR_OPERATIONAL_STRUCTURE","python_type":"dict",
                "schema_id":"P1_WASM_OPERATION_PROJECTION_CANDIDATE_V1"},
            "constraints":["WABT validator and native disassembler", "No module instantiation or execution",
                "Candidate opcode mappings only", "No causal or authority semantics"],
            "preconditions":["Versioned WABT tools", "LABORATORY scope"]})
        edges.append({"source":"IR_OPERATIONAL_STRUCTURE","target":"WAT_TEXT",
            "engine":"P1_STRUCTURAL_WASM_WAT_RECONSTRUCTOR_FROM_IR_RECORDS","fn":_wasm_ir_to_wat_text,
            "loss":["BINARY_ENCODING_AND_ORIGINAL_SECTION_LAYOUT_NOT_RECONSTRUCTED"],
            "inverse":"BOUNDED_STRUCTURAL_RECONSTRUCTION; NOT_SOURCE_RESTORATION_OR_CAUSAL_INVERSION",
            "platform_profile_id":"IR_L2_SHARED_HISTORICAL_ALPHABET_V1",
            "profile_id":"WABT_IR_RECORDS_TO_WAT_STRUCTURAL_RECONSTRUCTION_V1",
            "required_context":{"execution_scope":"LABORATORY"},
            "input_contract":{"representation":"IR_OPERATIONAL_STRUCTURE","python_type":"dict",
                "schema_id":"P1_WASM_OPERATION_PROJECTION_CANDIDATE_V1"},
            "output_contract":{"representation":"WAT_TEXT","python_type":"dict",
                "schema_id":"P1_WAT_STRUCTURAL_RECONSTRUCTION_CANDIDATE_V1"},
            "constraints":["Uses projected function/type/opcode/immediate/export records only",
                "No original source bytes or module bytes consumed", "Unsupported sections/opcodes refused",
                "Native WABT validation required", "No module instantiation or execution"],
            "preconditions":["Compatible verified WABT operation projection", "LABORATORY scope"]})
    return tuple(edges)


def _wasm_ir_to_wat_text(value: Any, context: dict[str, Any]) -> dict[str, Any]:
    if context.get("execution_scope")!="LABORATORY":
        raise TranslationCompositionError("LABORATORY_SCOPE_REQUIRED")
    from obsidia_industrial_operation_projection_v1 import NativeProjectionError, reconstruct_wat_from_operation_projection
    try:
        reconstructed=reconstruct_wat_from_operation_projection(value)
    except NativeProjectionError as exc:
        raise TranslationCompositionError(str(exc)) from exc
    return {**reconstructed,"source_sha256":_sha(value),
        "epistemic_status":"STRUCTURAL_RECONSTRUCTION_FROM_PROJECTED_NATIVE_RECORDS",
        "decision_authority":"KX108_ONLY"}


def _wsl_wasm_to_operation_projection(value: Any, context: dict[str, Any]) -> dict[str, Any]:
    if context.get("execution_scope") != "LABORATORY":
        raise TranslationCompositionError("LABORATORY_SCOPE_REQUIRED")
    receipt=value if type(value) is dict else None
    source=receipt.get("native_output") if receipt and receipt.get("representation")=="WASM_BINARY" else value
    if type(source) is not dict:
        raise TranslationCompositionError("WASM_TYPED_BINARY_REQUIRED")
    typed_source=receipt if receipt else source
    validation=_wsl_wasm_transform(typed_source,context,source_format="WASM_BINARY",target="WASM_VALIDATION_REPORT")
    disassembly=_wsl_wasm_transform(typed_source,context,source_format="WASM_BINARY",target="WASM_MODULE_DISASSEMBLY")
    from obsidia_industrial_operation_projection_v1 import NativeProjectionError, project_wabt_disassembly
    try:
        projection=project_wabt_disassembly(disassembly["native_output"],
            source_ref=context.get("source_ref","input:wasm-native"))
    except NativeProjectionError as exc:
        raise TranslationCompositionError(str(exc)) from exc
    projection.update({"input_binary_sha256":disassembly.get("source_sha256"),
        "native_disassembly_sha256":disassembly.get("output_sha256"),
        "native_tool":"wasm-objdump","native_tool_version":disassembly.get("tool_version"),
        "validation_precondition":validation.get("native_output"), "parser_platform":disassembly.get("platform_profile_id")})
    projection["projection_sha256"]=_sha({k:v for k,v in projection.items() if k!="projection_sha256"})
    return {"representation":"IR_OPERATIONAL_STRUCTURE","native_output":projection,
        "source_sha256":disassembly.get("source_sha256"),"producer":"WABT_NATIVE_DISASSEMBLY_CANDIDATE_BINDING",
        "source_executed":False,"module_instantiated":False,"execution_authorized":False,"allowed_to_act":False}


_WINDOWS_NODE_WASM_VALIDATE = r'''let s="";process.stdin.setEncoding("utf8");process.stdin.on("data",x=>s+=x);process.stdin.on("end",async()=>{try{const b=Buffer.from(s.trim(),"base64");const m=await WebAssembly.compile(b);process.stdout.write(JSON.stringify({valid:true,imports:WebAssembly.Module.imports(m),exports:WebAssembly.Module.exports(m),module_instantiated:false,code_executed:false}))}catch(e){process.stderr.write(String(e).slice(0,500));process.exitCode=2}});'''


def _windows_node_wasm_validate(value: Any, context: dict[str, Any]) -> dict[str, Any]:
    if platform.system() != "Windows" or context.get("execution_scope") != "LABORATORY":
        raise TranslationCompositionError("WINDOWS_LABORATORY_SCOPE_REQUIRED")
    node=shutil.which("node")
    if not node: raise TranslationCompositionError("WINDOWS_NODE_UNAVAILABLE")
    raw,digest=_object_bytes_from_compiler_receipt(value,expected_representation="WASM_BINARY",
        expected_format="WASM_BINARY_BYTES_BASE64",expected_magic=b"\0asm",max_bytes=8_000_000)
    completed=subprocess.run([node,"-e",_WINDOWS_NODE_WASM_VALIDATE],input=base64.b64encode(raw),
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,shell=False,timeout=12,check=False,
        env={key:os.environ[key] for key in ("SystemRoot","WINDIR","PATH") if key in os.environ})
    if completed.returncode: raise TranslationCompositionError("WINDOWS_NODE_WASM_VALIDATION_REFUSED:"+
        _decode_wsl_text(completed.stderr)[-500:])
    output=json.loads(completed.stdout.decode("utf-8"))
    if output.get("valid") is not True or output.get("module_instantiated") is not False:
        raise TranslationCompositionError("WINDOWS_NODE_WASM_VALIDATION_RECEIPT_INVALID")
    return {"representation":"WINDOWS_NODE_WASM_VALIDATION","native_output":output,
        "input_wasm_sha256":digest,"producer":"WINDOWS_NODE_NATIVE_WEBASSEMBLY_COMPILER",
        "engine_version":_read_only_tool_probe(node,("--version",))["summary"],
        "source_executed":False,"module_instantiated":False,
        "epistemic_status":"NATIVE_MODULE_VALIDATION_CAPTURED"}


def _windows_wasm_edges() -> tuple[dict[str, Any], ...]:
    node=shutil.which("node") if platform.system()=="Windows" else None
    if not node: return ()
    return ({"source":"WASM_BINARY","target":"WINDOWS_NODE_WASM_VALIDATION",
        "engine":"WINDOWS_NODE_NATIVE_WEBASSEMBLY_VALIDATOR","fn":_windows_node_wasm_validate,
        "loss":[],"inverse":"VALIDATION_ONLY; NO_MODULE_EXECUTION",
        "engine_version":_read_only_tool_probe(node,("--version",))["summary"],
        "platform_profile_id":"WINDOWS_NODE_WASM_PROFILE_V1",
        "required_context":{"execution_scope":"LABORATORY"},
        "input_contract":{"representation":"WASM_BINARY","python_type":"dict",
            "schema_id":"P1_WASM_BINARY_CANDIDATE_V1","max_bytes":8_000_000},
        "output_contract":{"representation":"WINDOWS_NODE_WASM_VALIDATION","python_type":"dict",
            "schema_id":"P1_WINDOWS_NODE_WASM_VALIDATION_V1"},
        "constraints":["Fixed Node.js WebAssembly.compile only","No instantiate, imports or exports invoked",
            "12 second timeout","8 MB binary cap"],"preconditions":["LABORATORY scope"]},)


_WSL_PANDOC_TRANSFORM_SCRIPT = r'''import hashlib,json,subprocess,sys
r=json.load(sys.stdin); source_format=r["source_format"]; target=r["target"]; source=r["source"]
allowed={"markdown","commonmark","html","latex","json"}
if source_format=="PANDOC_DOCUMENT_TEXT": reader=r.get("reader"); text=source
elif source_format=="PANDOC_AST": reader="json"; text=json.dumps(source,ensure_ascii=False,separators=(",",":"))
else: raise SystemExit("PANDOC_SOURCE_FORMAT_UNSUPPORTED")
if reader not in allowed or target not in allowed: raise SystemExit("PANDOC_FORMAT_NOT_ALLOWLISTED")
if not isinstance(text,str) or len(text.encode())>256000: raise SystemExit("PANDOC_INPUT_LIMIT")
args=["pandoc","--sandbox","--from="+reader,"--to="+target,"--wrap=none","-"]
env={"PATH":"/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin","HOME":"/tmp","TMPDIR":"/tmp","LC_ALL":"C","LANG":"C"}
p=subprocess.run(args,input=text.encode(),env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,shell=False,timeout=15,check=False)
if p.returncode: raise SystemExit("PANDOC_TRANSFORM_REFUSED:"+p.stderr.decode(errors="replace")[-600:])
if len(p.stdout)>2000000: raise SystemExit("PANDOC_OUTPUT_LIMIT")
out=p.stdout.decode(errors="replace")
if target=="json":
 try: data=json.loads(out)
 except Exception as e: raise SystemExit("PANDOC_JSON_AST_INVALID:"+type(e).__name__)
 representation="PANDOC_AST"
else:
 representation={"html":"HTML_TEXT","markdown":"MARKDOWN_TEXT","commonmark":"MARKDOWN_TEXT","latex":"LATEX_TEXT"}[target]
 data=out
version=subprocess.run(["pandoc","--version"],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,shell=False,timeout=5).stdout.decode(errors="replace").splitlines()[0]
print(json.dumps({"representation":representation,"native_output":data,"reader":reader,"writer":target,"producer":"PANDOC_NATIVE_READER_WRITER","engine_version":version,"source_sha256":hashlib.sha256(text.encode()).hexdigest(),"output_sha256":hashlib.sha256(p.stdout).hexdigest(),"source_executed":False,"filters_loaded":False,"filesystem_sandbox_requested":True,"epistemic_status":"NATIVE_DOCUMENT_TRANSFORMATION_CAPTURED"},sort_keys=True,separators=(",",":")))'''


def _wsl_pandoc_transform(value: Any, context: dict[str, Any], *,
                          source_format: str | None = None, reader: str | None = None,
                          target: str | None = None) -> dict[str, Any]:
    if context.get("execution_scope") != "LABORATORY":
        raise TranslationCompositionError("LABORATORY_SCOPE_REQUIRED")
    source_format=source_format or context.get("pandoc_source_format")
    requested_reader=context.get("pandoc_reader")
    requested_writer=context.get("pandoc_writer")
    if source_format == "PANDOC_DOCUMENT_TEXT" and reader is not None and requested_reader is not None and reader != requested_reader:
        raise TranslationCompositionError("PANDOC_READER_CONTEXT_EDGE_MISMATCH")
    if source_format == "PANDOC_AST" and target is not None and requested_writer is not None and target != requested_writer:
        raise TranslationCompositionError("PANDOC_WRITER_CONTEXT_EDGE_MISMATCH")
    reader=reader or requested_reader
    target=target or requested_writer
    source=value
    if source_format=="PANDOC_AST":
        if type(value) is not dict or value.get("representation")!="PANDOC_AST" or type(value.get("native_output")) is not dict:
            raise TranslationCompositionError("PANDOC_TYPED_AST_RECEIPT_REQUIRED")
        source=value["native_output"]
    elif type(value) is not str:
        raise TranslationCompositionError("PANDOC_TEXT_INPUT_REQUIRED")
    profile=discover_wsl_linux_environment()
    if profile.get("status")!="PROFILE_CAPTURED" or profile.get("tools",{}).get("pandoc",{}).get("status")!="AVAILABLE":
        raise TranslationCompositionError("PANDOC_UNAVAILABLE")
    request=json.dumps({"source_format":source_format,"reader":reader,"target":target,"source":source},ensure_ascii=False,separators=(",",":" )).encode("utf-8")
    result=_wsl_fixed_command(["--distribution",profile["distribution_entry"]["name"],"--exec","python3","-c",_WSL_PANDOC_TRANSFORM_SCRIPT],stdin=request,timeout=25)
    if result.returncode: raise TranslationCompositionError("WSL_PANDOC_TRANSFORMATION_REFUSED:"+_decode_wsl_text(result.stderr or result.stdout)[-800:])
    output=json.loads(result.stdout.decode("utf-8"))
    expected="PANDOC_AST" if target=="json" else {"html":"HTML_TEXT","markdown":"MARKDOWN_TEXT","commonmark":"MARKDOWN_TEXT","latex":"LATEX_TEXT"}.get(target)
    native_source_text=json.dumps(source,ensure_ascii=False,separators=(",",":")) if source_format=="PANDOC_AST" else source
    native_source_hash=hashlib.sha256(native_source_text.encode("utf-8")).hexdigest()
    if (output.get("representation")!=expected or output.get("reader")!=reader
            or output.get("writer")!=target or output.get("source_sha256")!=native_source_hash):
        raise TranslationCompositionError("PANDOC_TRANSFORMATION_RECEIPT_MISMATCH")
    if target!="json":
        if type(output.get("native_output")) is not str: raise TranslationCompositionError("PANDOC_WRITER_OUTPUT_INVALID")
        return output["native_output"]
    output.update({"platform":"WSL2_UBUNTU_GUEST","platform_profile_id":profile["platform_profile_id"]})
    return output


def _wsl_pandoc_edges(profile: dict[str, Any]) -> tuple[dict[str, Any], ...]:
    tool=profile.get("tools",{}).get("pandoc",{})
    if tool.get("status")!="AVAILABLE": return ()
    edges=[]; readers=("markdown","commonmark","html","latex"); writers=("html","markdown","latex")
    ast_schema="P1_PANDOC_AST_CANDIDATE_V1"
    for reader in readers:
        edges.append({"source":"PANDOC_DOCUMENT_TEXT","target":"PANDOC_AST",
            "engine":"WSL2_PANDOC_READER_WRITER_FAMILY_ADAPTER",
            "fn":partial(_wsl_pandoc_transform,source_format="PANDOC_DOCUMENT_TEXT",reader=reader,target="json"),
            "loss":["DOCUMENT_LAYOUT_STYLES_AND_SOURCE_TRIVIA_NOT_PRESERVED"],
            "inverse":"PANDOC_AST_TO_TARGET_PROJECTION; NOT_BYTE_OR_LAYOUT_INVERSE",
            "engine_version":tool.get("version_line"),"platform_profile_id":profile.get("platform_profile_id"),
            "profile_id":"PANDOC_FIXED_READER_"+reader,
            "required_context":{"execution_scope":"LABORATORY","pandoc_reader":reader},
            "input_contract":{"representation":"PANDOC_DOCUMENT_TEXT","python_type":"str","schema_id":"P1_PANDOC_DOCUMENT_TEXT_V1","max_bytes":256000},
            "output_contract":{"representation":"PANDOC_AST","python_type":"dict","schema_id":ast_schema},
            "constraints":["Fixed built-in reader; --sandbox; no filters; stdin/stdout only","15 second timeout","2 MB output cap"],
            "preconditions":["Reader and version explicitly recorded","LABORATORY scope"]})
    edges.append({"source":"PANDOC_AST","target":"IR_VALUE","engine":"HISTORICAL_IR_L2_VALUE_ENCODER",
        "fn":_value_to_ir,"loss":["PANDOC_AST_STORED_AS_DATA; NO SEMANTIC BINDING"],"inverse":"IR_VALUE_DECODE_WHEN_VALID",
        "platform_profile_id":"IR_L2_SHARED_HISTORICAL_ALPHABET_V1",
        "input_contract":{"representation":"PANDOC_AST","python_type":"dict","schema_id":ast_schema},
        "output_contract":{"representation":"IR_VALUE","python_type":"dict","schema_id":"OBSIDIA_IR_L2_STRUCTURAL_V1"}})
    for writer in writers:
        outfmt={"html":"HTML_TEXT","markdown":"MARKDOWN_TEXT","latex":"LATEX_TEXT"}[writer]
        edges.append({"source":"PANDOC_AST","target":outfmt,
            "engine":"WSL2_PANDOC_AST_WRITER_FAMILY_ADAPTER",
            "fn":partial(_wsl_pandoc_transform,source_format="PANDOC_AST",reader="json",target=writer),
            "loss":["TARGET_FORMAT_LAYOUT_AND_UNREPRESENTED_DOCUMENT_FEATURES_MAY_BE_LOST"],
            "inverse":"DIRECTIONAL_DOCUMENT_SERIALIZATION_ONLY","engine_version":tool.get("version_line"),
            "platform_profile_id":profile.get("platform_profile_id"),"required_context":{"execution_scope":"LABORATORY","pandoc_writer":writer},
            "input_contract":{"representation":"PANDOC_AST","python_type":"dict","schema_id":ast_schema},
            "output_contract":{"representation":outfmt,"python_type":"str","schema_id":outfmt+"_CONTRACT_CANDIDATE_V1"},
            "constraints":["Fixed built-in writer; --sandbox; no filters; no target path","15 second timeout","2 MB output cap"],
            "preconditions":["LABORATORY scope","AST came from typed Pandoc JSON structure"]})
    return tuple(edges)


def _wsl_gcc_representation(value: Any, context: dict[str, Any]) -> dict[str, Any]:
    if type(value) is not str or len(value.encode("utf-8")) > 256_000 or "\x00" in value:
        raise TranslationCompositionError("LINUX_C_SOURCE_LIMIT")
    if re.search(r"(?m)^\s*#", value):
        raise TranslationCompositionError("LINUX_C_SOURCE_PREPROCESSOR_DIRECTIVE_REFUSED")
    if re.search(r"\b(?:asm|__asm__|__asm)\b", value, re.I):
        raise TranslationCompositionError("LINUX_C_INLINE_ASSEMBLER_DIRECTIVE_REFUSED")
    target = context.get("gcc_target")
    if target not in _LINUX_GCC_REPRESENTATIONS:
        raise TranslationCompositionError("LINUX_GCC_FIXED_TARGET_REQUIRED")
    profile = discover_wsl_linux_environment()
    if profile.get("status") != "PROFILE_CAPTURED" or profile.get("tools", {}).get("gcc", {}).get("status") != "AVAILABLE":
        raise TranslationCompositionError("WSL_GCC_UNAVAILABLE")
    request = json.dumps({"source": value, "target": target}, ensure_ascii=False,
                         separators=(",", ":")).encode("utf-8")
    completed = _wsl_fixed_command(["--distribution", profile["distribution_entry"]["name"],
        "--exec", "python3", "-c", _WSL_GCC_REPRESENTATION_SCRIPT], stdin=request, timeout=30)
    if completed.returncode != 0:
        reason = _decode_wsl_text(completed.stderr or completed.stdout)[:800]
        exc = TranslationCompositionError("WSL_GCC_PROFILE_REFUSED:" + reason)
        exc.engine_wide_refusal = reason.startswith("GCC_UNAVAILABLE")
        exc.engine = "WSL2_GCC_BINUTILS"
        raise exc
    result = json.loads(completed.stdout.decode("utf-8"))
    result.update({"platform": "WSL2_UBUNTU_GUEST", "platform_profile_id": profile["platform_profile_id"],
        "engine_version": profile.get("tools", {}).get("gcc", {}).get("version_line"),
        "wsl_version": profile.get("wsl_host_version"), "kernel": profile.get("kernel"),
        "machine": profile.get("machine")})
    return result


_WSL_TEXT_STRUCTURE_SCRIPT = r'''import hashlib,json,sys
request=json.load(sys.stdin); source=request.get("source"); target=request.get("target")
if not isinstance(source,str) or len(source.encode())>256000: raise SystemExit("SOURCE_LIMIT")
result={"representation":target,"source_sha256":hashlib.sha256(source.encode()).hexdigest(),"producer":"UBUNTU_WSL2_NATIVE_PARSER","source_executed":False}
if target=="PYGMENTS_PYTHON_TOKENS":
 from pygments.lexers import PythonLexer
 from pygments import lex
 tokens=list(lex(source,PythonLexer())); result["tokens"]=[[str(t),v] for t,v in tokens]; joined="".join(v for _,v in tokens); result["roundtrip_text_sha256"]=hashlib.sha256(joined.encode()).hexdigest(); result["lossless_lexical_roundtrip"]=joined==source; result["lexer_version"]="pygments"
elif target=="PYGMENTS_JAVASCRIPT_TOKENS":
 from pygments.lexers import JavascriptLexer
 from pygments import lex
 tokens=list(lex(source,JavascriptLexer())); result["tokens"]=[[str(t),v] for t,v in tokens]; joined="".join(v for _,v in tokens); result["roundtrip_text_sha256"]=hashlib.sha256(joined.encode()).hexdigest(); result["lossless_lexical_roundtrip"]=joined==source
elif target=="PYGMENTS_C_TOKENS":
 from pygments.lexers import CLexer
 from pygments import lex
 tokens=list(lex(source,CLexer())); result["tokens"]=[[str(t),v] for t,v in tokens]; joined="".join(v for _,v in tokens); result["roundtrip_text_sha256"]=hashlib.sha256(joined.encode()).hexdigest(); result["lossless_lexical_roundtrip"]=joined==source
elif target=="MARKDOWN_IT_STRUCTURE":
 from markdown_it import MarkdownIt
 parser=MarkdownIt("commonmark",{"html":False,"linkify":False,"typographer":False}); tokens=parser.parse(source)
 result["tokens"]=[{"type":t.type,"tag":t.tag,"nesting":t.nesting,"level":t.level,"attrs":t.attrs,"map":t.map,"content":t.content,"children":[{"type":c.type,"tag":c.tag,"nesting":c.nesting,"level":c.level,"content":c.content,"markup":c.markup} for c in (t.children or [])],"markup":t.markup,"block":t.block} for t in tokens]; result["parser"]="commonmark; raw HTML disabled"
elif target=="PYYAML_NODE_GRAPH":
 import yaml
 from yaml.nodes import ScalarNode,SequenceNode,MappingNode
 root=yaml.compose(source,Loader=yaml.SafeLoader); nodes=[]; ids={}
 def add(node,depth=0):
  if depth>128: raise ValueError("YAML_GRAPH_DEPTH_LIMIT")
  if node is None:return None
  ident=id(node)
  if ident in ids:return ids[ident]
  if len(nodes)>=10000:raise ValueError("YAML_GRAPH_NODE_LIMIT")
  ref=len(nodes); ids[ident]=ref; nodes.append(None)
  base={"id":ref,"tag":node.tag,"start_mark":{"line":node.start_mark.line,"column":node.start_mark.column,"index":node.start_mark.index},"end_mark":{"line":node.end_mark.line,"column":node.end_mark.column,"index":node.end_mark.index}}
  if isinstance(node,ScalarNode):base.update({"kind":"SCALAR","value":node.value})
  elif isinstance(node,SequenceNode):base.update({"kind":"SEQUENCE","children":[add(c,depth+1) for c in node.value]})
  elif isinstance(node,MappingNode):base.update({"kind":"MAPPING","pairs":[[add(k,depth+1),add(v,depth+1)] for k,v in node.value]})
  else:raise TypeError("YAML_NODE_TYPE_UNSUPPORTED")
  nodes[ref]=base; return ref
 root_id=add(root); result.update({"nodes":nodes,"root":root_id,"yaml_version":yaml.__version__,"construction_performed":False,"aliases_preserved_as_shared_node_references":True})
else: raise SystemExit("UNSUPPORTED_FIXED_TARGET")
print(json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=False))'''


_WSL_TEXT_STRUCTURE_TARGETS = {
    "PYGMENTS_PYTHON_TOKENS": ("PYTHON_SOURCE", "PYGMENTS_PYTHON_LEXER"),
    "PYGMENTS_JAVASCRIPT_TOKENS": ("JAVASCRIPT_SOURCE", "PYGMENTS_JAVASCRIPT_LEXER"),
    "PYGMENTS_C_TOKENS": ("C_SOURCE", "PYGMENTS_C_LEXER"),
    "MARKDOWN_IT_STRUCTURE": ("MARKDOWN_TEXT", "MARKDOWN_IT_COMMONMARK"),
    "PYYAML_NODE_GRAPH": ("YAML_TEXT", "PYYAML_SAFE_COMPOSE"),
}


def _wsl_text_structure(value: Any, context: dict[str, Any]) -> dict[str, Any]:
    if type(value) is not str or len(value.encode("utf-8")) > 256_000:
        raise TranslationCompositionError("WSL_TEXT_SOURCE_LIMIT")
    target = context.get("text_structure_target")
    if target not in _WSL_TEXT_STRUCTURE_TARGETS:
        raise TranslationCompositionError("WSL_TEXT_STRUCTURE_FIXED_TARGET_REQUIRED")
    profile = discover_wsl_linux_environment()
    module = {"PYGMENTS_PYTHON_TOKENS": "Pygments", "PYGMENTS_JAVASCRIPT_TOKENS": "Pygments",
        "PYGMENTS_C_TOKENS": "Pygments", "MARKDOWN_IT_STRUCTURE": "markdown-it-py",
        "PYYAML_NODE_GRAPH": "PyYAML"}[target]
    if profile.get("python_modules", {}).get(module, {}).get("status") != "AVAILABLE":
        exc = TranslationCompositionError("WSL_TEXT_PARSER_DEPENDENCY_MISSING:" + module)
        exc.engine_wide_refusal = True
        raise exc
    request = json.dumps({"source": value, "target": target}, ensure_ascii=False,
                         separators=(",", ":")).encode("utf-8")
    result = _wsl_fixed_command(["--distribution", profile["distribution_entry"]["name"],
        "--exec", "python3", "-c", _WSL_TEXT_STRUCTURE_SCRIPT], stdin=request, timeout=15)
    if result.returncode != 0:
        raise TranslationCompositionError("WSL_TEXT_PARSER_REFUSED:" + _decode_wsl_text(result.stderr or result.stdout)[:800])
    data = json.loads(result.stdout.decode("utf-8"))
    data["platform_profile_id"] = profile["platform_profile_id"]
    data["module_version"] = profile["python_modules"][module].get("version")
    data["parser_contract_status"] = "INDUSTRIAL_LIBRARY_PROFILE_CANDIDATE"
    if target.startswith("PYGMENTS_") and data.get("lossless_lexical_roundtrip") is not True:
        raise TranslationCompositionError("PYGMENTS_LEXICAL_ROUNDTRIP_MISMATCH")
    return data


def _wsl_node_syntax_check(value: Any, context: dict[str, Any]) -> dict[str, Any]:
    if type(value) is not str or len(value.encode("utf-8")) > 256_000:
        raise TranslationCompositionError("NODE_SOURCE_LIMIT")
    profile = discover_wsl_linux_environment()
    if profile.get("tools", {}).get("node", {}).get("status") != "AVAILABLE":
        exc = TranslationCompositionError("WSL_NODE_UNAVAILABLE")
        exc.engine_wide_refusal = True
        raise exc
    completed = _wsl_fixed_command(["--distribution", profile["distribution_entry"]["name"],
        "--exec", "node", "--check", "-"], stdin=value.encode("utf-8"), timeout=12)
    return {"representation": "NODE_SYNTAX_CHECK", "status": "SYNTAX_VALID" if completed.returncode == 0 else "SYNTAX_INVALID",
        "exit_code": completed.returncode, "diagnostic": _decode_wsl_text(completed.stderr)[:2000],
        "source_sha256": hashlib.sha256(value.encode("utf-8")).hexdigest(),
        "node_version": profile["tools"]["node"].get("version_line"),
        "platform_profile_id": profile["platform_profile_id"],
        "source_executed": False, "ast_or_ir_exposed": False,
        "epistemic_status": "NATIVE_NODE_SYNTAX_CHECK_ONLY"}


def _wsl_ir_value_to_json_text(value: Any, context: dict[str, Any]) -> str:
    decoded = decode_ir_to_value(value)
    canonical = _json_to_text(decoded, context)
    profile = discover_wsl_linux_environment()
    if profile.get("status") != "PROFILE_CAPTURED":
        raise TranslationCompositionError("WSL_ENVIRONMENT_PROBE_UNAVAILABLE")
    script = "import json,sys; v=json.load(sys.stdin); print(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False))"
    completed = _wsl_fixed_command(["--distribution", profile["distribution_entry"]["name"],
        "--exec", "python3", "-c", script], stdin=canonical.encode("utf-8"), timeout=12)
    if completed.returncode != 0:
        raise TranslationCompositionError("WSL_JSON_SERIALIZATION_REFUSED:" + _decode_wsl_text(completed.stderr)[:500])
    output = completed.stdout.decode("utf-8").strip()
    if output != canonical:
        raise TranslationCompositionError("WSL_STRUCTURAL_SERIALIZATION_MISMATCH")
    return output


def _linux_platform_edges() -> tuple[dict[str, Any], ...]:
    profile = discover_wsl_linux_environment()
    if profile.get("status") != "PROFILE_CAPTURED":
        return ()
    profile_id = profile["platform_profile_id"]
    edges = [
        {"source": "WINDOWS_ENVIRONMENT_QUERY", "target": "WINDOWS_ENVIRONMENT_REPORT",
         "engine": "WINDOWS_READONLY_RUNTIME_PROBE", "fn": _windows_environment_report,
         "loss": ["UNOBSERVABLE_WINDOWS_INTERNALS_NOT_INCLUDED"], "inverse": "NOT_INVERTIBLE",
         "platform_profile_id": "WINDOWS_HOST_PROCESS_PROFILE_V1",
         "input_contract": {"representation": "WINDOWS_ENVIRONMENT_QUERY", "python_type": "str",
             "schema_id": "P1_WINDOWS_ENVIRONMENT_QUERY_V1"},
         "output_contract": {"representation": "WINDOWS_ENVIRONMENT_REPORT", "python_type": "dict",
             "schema_id": "P1_PLATFORM_ENVIRONMENT_REPORT_V1"},
         "preconditions": ["FIXED_LOCAL_READ_ONLY_QUERY_TOKEN"]},
        {"source": "WINDOWS_ENVIRONMENT_REPORT", "target": "IR_VALUE",
         "engine": "HISTORICAL_IR_L2_VALUE_ENCODER", "fn": _value_to_ir,
         "loss": [], "inverse": "IR_VALUE_DECODE_WHEN_VALID",
         "platform_profile_id": "IR_L2_SHARED_HISTORICAL_ALPHABET_V1",
         "input_contract": {"representation": "WINDOWS_ENVIRONMENT_REPORT", "python_type": "dict",
             "schema_id": "P1_PLATFORM_ENVIRONMENT_REPORT_V1"},
         "output_contract": {"representation": "IR_VALUE", "python_type": "dict",
             "schema_id": "OBSIDIA_IR_L2_STRUCTURAL_V1"}},
        {"source": "LINUX_ENVIRONMENT_QUERY", "target": "LINUX_ENVIRONMENT_REPORT",
         "engine": "WSL2_LINUX_READONLY_SYSTEM_PROBE", "fn": _linux_environment_report,
         "loss": ["UNOBSERVABLE_LINUX_INTERNALS_NOT_INCLUDED"], "inverse": "NOT_INVERTIBLE",
         "engine_version": profile.get("wsl_host_version"), "platform_profile_id": profile_id,
         "input_contract": {"representation": "LINUX_ENVIRONMENT_QUERY", "python_type": "str",
             "schema_id": "P1_WSL_LINUX_QUERY_V1"},
         "output_contract": {"representation": "LINUX_ENVIRONMENT_REPORT", "python_type": "dict",
             "schema_id": "P1_PLATFORM_ENVIRONMENT_REPORT_V1"},
         "preconditions": ["WSL2_USER_DISTRO_AVAILABLE", "FIXED_READ_ONLY_PROBE"]},
        {"source": "LINUX_ENVIRONMENT_REPORT", "target": "IR_VALUE",
         "engine": "HISTORICAL_IR_L2_VALUE_ENCODER", "fn": _value_to_ir,
         "loss": [], "inverse": "IR_VALUE_DECODE_WHEN_VALID",
         "platform_profile_id": "IR_L2_SHARED_HISTORICAL_ALPHABET_V1",
         "input_contract": {"representation": "LINUX_ENVIRONMENT_REPORT", "python_type": "dict",
             "schema_id": "P1_PLATFORM_ENVIRONMENT_REPORT_V1"},
         "output_contract": {"representation": "IR_VALUE", "python_type": "dict",
             "schema_id": "OBSIDIA_IR_L2_STRUCTURAL_V1"}},
        {"source": "IR_VALUE", "target": "WINDOWS_JSON_TEXT",
         "engine": "WINDOWS_PYTHON_JSON_STANDARD_LIBRARY", "fn": lambda v, c: _json_to_text(decode_ir_to_value(v), c),
         "loss": ["JSON_LEXICAL_FORM_NOT_PRESERVED"], "inverse": "STRUCTURAL_JSON_ROUNDTRIP",
         "platform_profile_id": "WINDOWS_HOST_PROCESS_PROFILE_V1",
         "input_contract": {"representation": "IR_VALUE", "python_type": "dict",
             "schema_id": "OBSIDIA_IR_L2_STRUCTURAL_V1"},
         "output_contract": {"representation": "WINDOWS_JSON_TEXT", "python_type": "str",
             "schema_id": "P1_CANONICAL_JSON_TEXT_V1"}},
        {"source": "IR_VALUE", "target": "LINUX_JSON_TEXT",
         "engine": "WSL2_PYTHON_JSON_STANDARD_LIBRARY", "fn": _wsl_ir_value_to_json_text,
         "loss": ["JSON_LEXICAL_FORM_NOT_PRESERVED"], "inverse": "STRUCTURAL_JSON_ROUNDTRIP",
         "engine_version": profile.get("python"), "platform_profile_id": profile_id,
         "input_contract": {"representation": "IR_VALUE", "python_type": "dict",
             "schema_id": "OBSIDIA_IR_L2_STRUCTURAL_V1"},
         "output_contract": {"representation": "LINUX_JSON_TEXT", "python_type": "str",
             "schema_id": "P1_CANONICAL_JSON_TEXT_V1"}},
        {"source": "PYTHON_SOURCE", "target": "LINUX_PYTHON_AST",
         "engine": "WSL2_CPYTHON_AST", "fn": _wsl_python_ast,
         "loss": ["PYTHON_COMMENTS_AND_TRIVIA_NOT_PRESERVED"], "inverse": "SOURCE_SPANS_ONLY",
         "engine_version": profile.get("python"), "platform_profile_id": profile_id,
         "input_contract": {"representation": "PYTHON_SOURCE", "python_type": "str",
             "schema_id": "PYTHON_SOURCE_TEXT_V1"},
         "output_contract": {"representation": "LINUX_PYTHON_AST", "python_type": "dict",
             "schema_id": "CPYTHON_AST_STRUCTURAL_DUMP_V1"},
         "preconditions": ["PYTHON_AST_PARSE_ONLY; SOURCE_NOT_EXECUTED"]},
        {"source": "LINUX_PYTHON_AST", "target": "IR_VALUE",
         "engine": "HISTORICAL_IR_L2_VALUE_ENCODER", "fn": _value_to_ir,
         "loss": [], "inverse": "IR_VALUE_DECODE_WHEN_VALID",
         "platform_profile_id": "IR_L2_SHARED_HISTORICAL_ALPHABET_V1",
         "input_contract": {"representation": "LINUX_PYTHON_AST", "python_type": "dict",
             "schema_id": "CPYTHON_AST_STRUCTURAL_DUMP_V1"},
         "output_contract": {"representation": "IR_VALUE", "python_type": "dict",
             "schema_id": "OBSIDIA_IR_L2_STRUCTURAL_V1"}},
        {"source": "JAVASCRIPT_SOURCE", "target": "NODE_SYNTAX_CHECK",
         "engine": "WSL2_NODE_SYNTAX_CHECK", "fn": _wsl_node_syntax_check,
         "loss": ["NODE_CHECK_DOES_NOT_EXPOSE_AST_OR_RUNTIME_BEHAVIOR"],
         "inverse": "SOURCE_HASH_ONLY", "engine_version": profile.get("tools", {}).get("node", {}).get("version_line"),
         "platform_profile_id": profile_id,
         "input_contract": {"representation": "JAVASCRIPT_SOURCE", "python_type": "str",
             "schema_id": "JAVASCRIPT_SOURCE_TEXT_V1"},
         "output_contract": {"representation": "NODE_SYNTAX_CHECK", "python_type": "dict",
             "schema_id": "NODE_SYNTAX_CHECK_RESULT_V1"},
         "preconditions": ["node --check only; no source execution"]},
    ]
    for target in _LINUX_GCC_REPRESENTATIONS:
        schema = "P1_GCC_" + target + "_PROFILE_V1"
        edges.append({"source": "C_SOURCE", "target": target,
            "engine": "WSL2_GCC_BINUTILS_FIXED_PROFILE", "fn": _wsl_gcc_representation,
            "loss": ["C_SOURCE_LEXICAL_FORM_AND_HIGH_LEVEL_INTENT_NOT_PRESERVED"],
            "requires_approved_losses": ["C_SOURCE_LEXICAL_FORM_AND_HIGH_LEVEL_INTENT_NOT_PRESERVED"],
            "inverse": "NOT_GENERALLY_INVERTIBLE", "profile_id": "GCC_C11_O0_" + target,
            "engine_version": profile.get("tools", {}).get("gcc", {}).get("version_line"),
            "platform_profile_id": profile_id,
            "required_context": {"execution_scope": "LABORATORY", "gcc_target": target},
            "input_contract": {"representation": "C_SOURCE", "python_type": "str",
                "schema_id": "C_SOURCE_TEXT_V1", "max_bytes": 256000},
            "output_contract": {"representation": target, "python_type": "dict", "schema_id": schema},
            "constraints": ["Fixed native tool args", "no shell", "temporary directory only",
                "no linking or execution", "no include directives", "bounded timeout and output"],
            "preconditions": ["Headerless C11 lab fixture", "Explicit source and lexical loss approval"]})
        edges.append({"source": target, "target": "IR_VALUE",
            "engine": "HISTORICAL_IR_L2_VALUE_ENCODER", "fn": _value_to_ir,
            "loss": [], "inverse": "IR_VALUE_DECODE_WHEN_VALID",
            "platform_profile_id": "IR_L2_SHARED_HISTORICAL_ALPHABET_V1",
            "input_contract": {"representation": target, "python_type": "dict", "schema_id": schema},
            "output_contract": {"representation": "IR_VALUE", "python_type": "dict",
                "schema_id": "OBSIDIA_IR_L2_STRUCTURAL_V1"}})
        if target == "LINUX_ELF_OBJECT":
            object_schema = "P1_GCC_LINUX_ELF_OBJECT_PROFILE_V1"
            for projection_target in _LINUX_ELF_OBJECT_PROJECTIONS:
                projection_schema = "P1_GCC_" + projection_target + "_PROFILE_V1"
                edges.append({"source": "LINUX_ELF_OBJECT", "target": projection_target,
                    "engine": "WSL2_GNU_BINUTILS_OBJECT_PROJECTION", "fn": _wsl_elf_object_projection,
                    "loss": ["SOURCE_AND_BUILD_CONFIGURATION_NOT_RECOVERABLE_FROM_OBJECT"],
                    "inverse": "STRUCTURAL_PROJECTION_ONLY; SOURCE_RECONSTRUCTION_NOT_CLAIMED",
                    "engine_version": profile.get("tools", {}).get("objdump", {}).get("version_line"),
                    "platform_profile_id": profile_id,
                    "required_context": {"execution_scope": "LABORATORY", "elf_object_target": projection_target},
                    "input_contract": {"representation": "LINUX_ELF_OBJECT", "python_type": "dict",
                        "schema_id": object_schema, "max_bytes": 8_000_000},
                    "output_contract": {"representation": projection_target, "python_type": "dict",
                        "schema_id": projection_schema},
                    "constraints": ["Typed ELF64 x86_64 little-endian fixture receipt",
                        "Temporary object file only", "Fixed binutils executable and arguments",
                        "12 second timeout", "2 MB output cap", "No program execution"],
                    "preconditions": ["Compilation profile receipt hashes and COFF/ELF architecture are checked",
                        "LABORATORY scope required; OS sandbox is not established"]})
    if profile.get("tools", {}).get("node", {}).get("status") != "AVAILABLE":
        edges = [edge for edge in edges if edge.get("target") != "NODE_SYNTAX_CHECK"]
    for target, (source_format, engine) in _WSL_TEXT_STRUCTURE_TARGETS.items():
        module_name = ("Pygments" if target.startswith("PYGMENTS_") else
                       "markdown-it-py" if target == "MARKDOWN_IT_STRUCTURE" else "PyYAML")
        if profile.get("python_modules", {}).get(module_name, {}).get("status") != "AVAILABLE":
            continue
        schema = "P1_" + target + "_CANDIDATE_V1"
        edges.append({"source": source_format, "target": target,
            "engine": "WSL2_" + engine, "fn": _wsl_text_structure,
            "loss": (["MARKDOWN_SOURCE_LEXICAL_LAYOUT_NOT_PRESERVED"] if target == "MARKDOWN_IT_STRUCTURE"
                     else ["YAML_COMMENTS_AND_LEXICAL_LAYOUT_NOT_PRESERVED"] if target == "PYYAML_NODE_GRAPH" else []),
            "inverse": "LEXICAL_TOKEN_REJOIN" if target.startswith("PYGMENTS_") else "STRUCTURE_ONLY",
            "profile_id": target + "_LOCAL_LIBRARY_PROFILE",
            "engine_version": profile.get("python_modules", {}).get(module_name, {}).get("version"),
            "platform_profile_id": profile_id,
            "required_context": {"text_structure_target": target},
            "input_contract": {"representation": source_format, "python_type": "str",
                "schema_id": source_format + "_TEXT_V1", "max_bytes": 256000},
            "output_contract": {"representation": target, "python_type": "dict", "schema_id": schema},
            "constraints": ["Bounded source size", "fixed installed parser class", "no source execution"],
            "preconditions": ["Installed parser module version is recorded"]})
        edges.append({"source": target, "target": "IR_VALUE",
            "engine": "HISTORICAL_IR_L2_VALUE_ENCODER", "fn": _value_to_ir,
            "loss": [], "inverse": "IR_VALUE_DECODE_WHEN_VALID",
            "platform_profile_id": "IR_L2_SHARED_HISTORICAL_ALPHABET_V1",
            "input_contract": {"representation": target, "python_type": "dict", "schema_id": schema},
            "output_contract": {"representation": "IR_VALUE", "python_type": "dict",
                "schema_id": "OBSIDIA_IR_L2_STRUCTURAL_V1"}})
    edges.extend(_wsl_llvm_edges(profile))
    edges.extend(_wsl_mlir_edges(profile))
    edges.extend(_wsl_wasm_edges(profile))
    edges.extend(_wsl_pandoc_edges(profile))
    return tuple(edges)


_WINDOWS_GCC_REPRESENTATIONS = ("WINDOWS_GCC_PREPROCESSED", "WINDOWS_GCC_GIMPLE",
    "WINDOWS_GCC_RTL", "WINDOWS_GCC_ASSEMBLY", "WINDOWS_COFF_OBJECT",
    "WINDOWS_COFF_HEADER", "WINDOWS_COFF_SYMBOLS", "WINDOWS_COFF_SECTIONS",
    "WINDOWS_COFF_RELOCATIONS", "WINDOWS_COFF_DISASSEMBLY", "WINDOWS_GCC_DEPENDENCIES",
    "WINDOWS_COFF_FILE_TYPE")


def _windows_gcc_representation(value: Any, context: dict[str, Any]) -> dict[str, Any]:
    if platform.system() != "Windows":
        raise TranslationCompositionError("WINDOWS_MINGW_TRANSFORM_REQUIRES_WINDOWS_HOST")
    if type(value) is not str or len(value.encode("utf-8")) > 256_000 or "\x00" in value:
        raise TranslationCompositionError("WINDOWS_C_SOURCE_LIMIT")
    if re.search(r"(?m)^\s*#", value):
        raise TranslationCompositionError("WINDOWS_C_SOURCE_PREPROCESSOR_DIRECTIVE_REFUSED")
    if re.search(r"\b(?:asm|__asm__|__asm)\b", value, re.I):
        raise TranslationCompositionError("WINDOWS_C_INLINE_ASSEMBLER_DIRECTIVE_REFUSED")
    target = context.get("gcc_target")
    if target not in _WINDOWS_GCC_REPRESENTATIONS:
        raise TranslationCompositionError("WINDOWS_GCC_FIXED_TARGET_REQUIRED")
    gcc = shutil.which("gcc")
    if not gcc:
        exc = TranslationCompositionError("WINDOWS_MINGW_GCC_UNAVAILABLE")
        exc.engine_wide_refusal = True
        raise exc
    safe_path = [str(Path(gcc).parent)]
    objdump_path = shutil.which("objdump")
    if objdump_path:
        safe_path.append(str(Path(objdump_path).parent))
    system_root = os.environ.get("SystemRoot", r"C:\Windows")
    safe_env = {key: os.environ[key] for key in ("SystemRoot", "WINDIR", "SYSTEMDRIVE", "COMSPEC", "PATHEXT")
                if key in os.environ}
    safe_env.update({"PATH": os.pathsep.join([*safe_path, str(Path(system_root) / "System32")]),
                     "HOME": tempfile.gettempdir(), "TEMP": tempfile.gettempdir(),
                     "TMP": tempfile.gettempdir(), "LC_ALL": "C", "LANG": "C"})
    def run(args: list[str], stdin: bytes | None = None) -> bytes:
        completed = subprocess.run(args, input=stdin,
            stdin=subprocess.DEVNULL if stdin is None else None,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=False,
            timeout=15, check=False, env=safe_env)
        if completed.returncode != 0:
            raise TranslationCompositionError("WINDOWS_MINGW_TOOL_REFUSED:" +
                _decode_wsl_text(completed.stderr)[-700:])
        if len(completed.stdout) > 2_000_000:
            raise TranslationCompositionError("WINDOWS_MINGW_OUTPUT_LIMIT")
        return completed.stdout
    version = _decode_wsl_text(run([gcc, "--version"])).splitlines()[0][:240]
    triple = _decode_wsl_text(run([gcc, "-dumpmachine"])).strip()[:200]
    profile_id = _sha({"platform": platform.platform(), "python": platform.python_version(),
                       "gcc": version, "target_triple": triple})
    kind_map = {
        "WINDOWS_GCC_PREPROCESSED": "preprocess", "WINDOWS_GCC_GIMPLE": "gimple",
        "WINDOWS_GCC_RTL": "rtl", "WINDOWS_GCC_ASSEMBLY": "assembly",
        "WINDOWS_COFF_OBJECT": "object", "WINDOWS_COFF_HEADER": "header",
        "WINDOWS_COFF_SYMBOLS": "symbols", "WINDOWS_COFF_SECTIONS": "sections",
        "WINDOWS_COFF_RELOCATIONS": "relocations", "WINDOWS_COFF_DISASSEMBLY": "disassembly",
        "WINDOWS_GCC_DEPENDENCIES": "dependencies", "WINDOWS_COFF_FILE_TYPE": "file_type"}
    kind = kind_map[target]
    if kind in {"preprocess", "dependencies", "assembly"}:
        args = [gcc, "-nostdinc", "-x", "c"]
        if kind == "preprocess": args += ["-E", "-P", "-"]
        elif kind == "dependencies": args += ["-M", "-"]
        else: args += ["-std=c11", "-O0", "-fno-ident", "-fno-builtin", "-S", "-o", "-", "-"]
        data: Any = _decode_wsl_text(run(args, value.encode("utf-8")))
        args_for_receipt = args
    else:
        with tempfile.TemporaryDirectory(prefix="p1-gcc-windows-lab-") as temp_dir:
            base = Path(temp_dir); source_path = base / "fixture.c"; object_path = base / "fixture.o"
            source_path.write_text(value, encoding="utf-8")
            args = [gcc, "-x", "c", "-std=c11", "-O0", "-fno-ident", "-fno-builtin", "-nostdinc"]
            if kind == "gimple": args += ["-fdump-tree-gimple"]
            if kind == "rtl": args += ["-fdump-rtl-expand"]
            args += ["-c", str(source_path), "-o", str(object_path)]
            run(args); args_for_receipt = args
            if kind in {"gimple", "rtl"}:
                dumps = list(base.glob("*gimple*" if kind == "gimple" else "*expand*"))
                if not dumps: raise TranslationCompositionError("WINDOWS_GCC_DUMP_NOT_EMITTED:" + kind)
                data = dumps[0].read_text(encoding="utf-8", errors="replace")
            elif kind == "object":
                raw = object_path.read_bytes()
                data = {"format": "WINDOWS_MINGW_COFF_OBJECT_BYTES_BASE64", "length": len(raw),
                    "sha256": hashlib.sha256(raw).hexdigest(), "leading_bytes_hex": raw[:8].hex(),
                    "elf_magic_match": raw[:4] == b"\x7fELF", "target_triple": triple,
                    "bytes_base64": base64.b64encode(raw).decode("ascii")}
            else:
                tool = shutil.which("objdump")
                if not tool: raise TranslationCompositionError("WINDOWS_BINUTILS_OBJDUMP_UNAVAILABLE")
                flags = {"header": ["-f"], "symbols": ["-t"], "sections": ["-h"],
                    "relocations": ["-r"], "disassembly": ["-d", "-w"], "file_type": ["-f"]}[kind]
                args = [tool, *flags, str(object_path)]
                data = _decode_wsl_text(run(args)).replace(str(base), "<LAB_TEMP>")
                args_for_receipt = args
    return {"representation": target, "native_output": data, "producer": "MinGW GCC/GNU Binutils",
        "tool_args": [Path(item).name if index == 0 else item for index,item in enumerate(args_for_receipt)],
        "input_sha256": hashlib.sha256(value.encode("utf-8")).hexdigest(),
        "engine_version": version, "target_triple": triple, "platform": "WINDOWS_HOST",
        "platform_profile_id": profile_id, "epistemic_status": "NATIVE_TOOL_OUTPUT_CAPTURED",
        "process_isolation": "FIXED_HEADERLESS_INPUT_BOUNDS_TIMEOUT_OUTPUT_LIMITS; OS_SANDBOX_NOT_ESTABLISHED",
        "source_executed": False, "linked": False, "temporary_files_removed": True}


def _windows_compiler_edges() -> tuple[dict[str, Any], ...]:
    gcc = shutil.which("gcc") if platform.system() == "Windows" else None
    if not gcc:
        return ()
    try:
        version = _read_only_tool_probe(gcc, ("--version",))["summary"]
        triple_probe = subprocess.run([gcc, "-dumpmachine"], stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=False, timeout=5, check=False, text=True)
        triple = triple_probe.stdout.strip() if triple_probe.returncode == 0 else "TARGET_TRIPLE_UNAVAILABLE"
    except Exception:
        return ()
    profile_id = _sha({"platform": platform.platform(), "python": platform.python_version(),
                        "gcc": version, "target_triple": triple})
    result=[]
    for target in _WINDOWS_GCC_REPRESENTATIONS:
        schema="P1_GCC_"+target+"_PROFILE_V1"
        result.append({"source":"C_SOURCE","target":target,
            "engine":"WINDOWS_MINGW_GCC_BINUTILS_FIXED_PROFILE","fn":_windows_gcc_representation,
            "loss":["C_SOURCE_LEXICAL_FORM_AND_HIGH_LEVEL_INTENT_NOT_PRESERVED"],
            "requires_approved_losses":["C_SOURCE_LEXICAL_FORM_AND_HIGH_LEVEL_INTENT_NOT_PRESERVED"],
            "inverse":"NOT_GENERALLY_INVERTIBLE","profile_id":"MINGW_C11_O0_"+target,
            "engine_version":version,"platform_profile_id":profile_id,
            "required_context":{"execution_scope":"LABORATORY","gcc_target":target},
            "input_contract":{"representation":"C_SOURCE","python_type":"str","schema_id":"C_SOURCE_TEXT_V1","max_bytes":256000},
            "output_contract":{"representation":target,"python_type":"dict","schema_id":schema},
            "constraints":["Fixed GCC/binutils args","no shell","temporary directory only","no linking or execution","no include directives","bounded timeout/output"],
            "preconditions":["Headerless C11 lab fixture","Explicit source and lexical loss approval"]})
        result.append({"source":target,"target":"IR_VALUE","engine":"HISTORICAL_IR_L2_VALUE_ENCODER","fn":_value_to_ir,
            "loss":[],"inverse":"IR_VALUE_DECODE_WHEN_VALID","platform_profile_id":"IR_L2_SHARED_HISTORICAL_ALPHABET_V1",
            "input_contract":{"representation":target,"python_type":"dict","schema_id":schema},
            "output_contract":{"representation":"IR_VALUE","python_type":"dict","schema_id":"OBSIDIA_IR_L2_STRUCTURAL_V1"}})
        if target == "WINDOWS_COFF_OBJECT":
            object_schema = "P1_GCC_WINDOWS_COFF_OBJECT_PROFILE_V1"
            for projection_target in ("WINDOWS_COFF_HEADER", "WINDOWS_COFF_SYMBOLS",
                    "WINDOWS_COFF_SECTIONS", "WINDOWS_COFF_RELOCATIONS",
                    "WINDOWS_COFF_DISASSEMBLY", "WINDOWS_COFF_FILE_TYPE"):
                result.append({"source": "WINDOWS_COFF_OBJECT", "target": projection_target,
                    "engine": "WINDOWS_GNU_OBJDUMP_OBJECT_PROJECTION", "fn": _windows_coff_object_projection,
                    "loss": ["SOURCE_AND_BUILD_CONFIGURATION_NOT_RECOVERABLE_FROM_OBJECT"],
                    "inverse": "STRUCTURAL_PROJECTION_ONLY; SOURCE_RECONSTRUCTION_NOT_CLAIMED",
                    "engine_version": version, "platform_profile_id": profile_id,
                    "required_context": {"execution_scope": "LABORATORY", "coff_object_target": projection_target},
                    "input_contract": {"representation": "WINDOWS_COFF_OBJECT", "python_type": "dict",
                        "schema_id": object_schema, "max_bytes": 8_000_000},
                    "output_contract": {"representation": projection_target, "python_type": "dict",
                        "schema_id": "P1_GCC_" + projection_target + "_PROFILE_V1"},
                    "constraints": ["Typed x86_64 COFF fixture receipt", "Temporary object file only",
                        "Fixed objdump executable and arguments", "12 second timeout",
                        "2 MB output cap", "No program execution"],
                    "preconditions": ["COFF receipt hash and machine type are checked",
                        "LABORATORY scope required; OS sandbox is not established"]})
    return tuple(result)


def _ffmpeg_discovery_catalog(path: str, kind: str) -> dict[str, Any]:
    flag = {"formats": "-formats", "filters": "-filters", "codecs": "-codecs",
            "encoders": "-encoders", "decoders": "-decoders",
            "muxers": "-muxers", "demuxers": "-demuxers"}[kind]
    args = ("-hide_banner", flag)
    try:
        completed = subprocess.run([path, *args], stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, shell=False,
            timeout=8, check=False, text=True, errors="replace")
        output = completed.stdout[:1_000_000]
        records = []
        if completed.returncode == 0:
            for line in output.splitlines():
                if kind == "formats":
                    match = re.match(r"^([DEd.]{1,3})\s+(\S+)\s*(.*)$", line.lstrip())
                    if match and match.group(2) != "=":
                        flags = match.group(1)
                        records.append({"name": match.group(2),
                                        "demux_supported": "D" in flags,
                                        "mux_supported": "E" in flags,
                                        "is_device": "d" in flags,
                                        "description": match.group(3)[:240]})
                elif kind == "filters":
                    # FFmpeg releases have printed two or three capability flags.
                    match = re.match(r"^\s*([T.][S.][C.]?)\s+(\S+)\s+(\S+)->(\S+)\s+(.*)$", line)
                    if match:
                        flags = match.group(1).ljust(3, ".")
                        records.append({"name": match.group(2), "input_media": match.group(3),
                                        "output_media": match.group(4),
                                        "timeline": flags[0] == "T", "slice_threading": flags[1] == "S",
                                        "command_support": flags[2] == "C",
                                        "flags": flags, "description": match.group(5)[:240]})
                else:
                    match = re.match(r"^\s*([A-Z.]{1,7})\s+(\S+)\s*(.*)$", line)
                    if match and match.group(1).count(".") != len(match.group(1)):
                        records.append({"flags": match.group(1), "name": match.group(2),
                                        "description": match.group(3)[:240]})
        return {"status": "DISCOVERED_READ_ONLY", "exit_code": completed.returncode,
                "command_args": list(args), "records": records,
                "record_count": len(records),
                "catalogue_sha256": hashlib.sha256(output.encode("utf-8")).hexdigest()}
    except Exception as exc:
        return {"status": "DISCOVERY_FAILED", "reason": type(exc).__name__,
                "command_args": list(args), "records": [], "record_count": 0}


def _validate_lab_pcm_wav(value: Any) -> dict[str, Any]:
    if type(value) is not bytes or not value or len(value) > 8_000_000:
        raise TranslationCompositionError("FFMPEG_WAV_INPUT_LIMIT")
    try:
        with wave.open(BytesIO(value), "rb") as source:
            params = source.getparams()
            if params.comptype != "NONE" or params.nchannels not in {1, 2}:
                raise TranslationCompositionError("FFMPEG_WAV_PCM_MONO_STEREO_REQUIRED")
            if params.sampwidth not in {1, 2, 3, 4} or not 8_000 <= params.framerate <= 96_000:
                raise TranslationCompositionError("FFMPEG_WAV_SAMPLE_PROFILE_UNSUPPORTED")
            if params.nframes < 1 or params.nframes > params.framerate * 15:
                raise TranslationCompositionError("FFMPEG_WAV_DURATION_LIMIT")
            frames = source.readframes(params.nframes)
            if len(frames) != params.nframes * params.nchannels * params.sampwidth:
                raise TranslationCompositionError("FFMPEG_WAV_FRAME_LENGTH_MISMATCH")
            return {"channels": params.nchannels, "sample_width": params.sampwidth,
                    "sample_rate": params.framerate, "frames": params.nframes,
                    "duration_seconds": params.nframes / params.framerate}
    except TranslationCompositionError:
        raise
    except Exception as exc:
        raise TranslationCompositionError("FFMPEG_WAV_PARSE_REFUSED:" + type(exc).__name__) from exc


def _ffmpeg_wav_to_ogg_vorbis(value: Any, context: dict[str, Any]) -> bytes:
    profile = _validate_lab_pcm_wav(value)
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise TranslationCompositionError("FFMPEG_NOT_AVAILABLE")
    ffprobe = shutil.which("ffprobe")
    with tempfile.TemporaryDirectory(prefix="p1-ffmpeg-lab-") as temp_dir:
        source = os.path.join(temp_dir, "input.wav")
        target = os.path.join(temp_dir, "output.ogg")
        with open(source, "xb") as stream:
            stream.write(value)
        args = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error",
                "-protocol_whitelist", "file", "-f", "wav", "-i", source,
                "-map", "0:a:0", "-vn", "-sn", "-dn", "-threads", "1",
                "-c:a", "libvorbis", "-q:a", "3", "-f", "ogg", target]
        try:
            completed = subprocess.run(args, cwd=temp_dir, stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, shell=False,
                timeout=20, check=False)
        except Exception as exc:
            raise TranslationCompositionError("FFMPEG_LAB_CONVERSION_FAILED:" + type(exc).__name__) from exc
        if completed.returncode != 0 or not os.path.isfile(target):
            message = completed.stderr[-2000:].decode("utf-8", errors="replace")
            raise TranslationCompositionError("FFMPEG_LAB_CONVERSION_REFUSED:" + message[:500])
        size = os.path.getsize(target)
        if not 1 <= size <= 16_000_000:
            raise TranslationCompositionError("FFMPEG_OUTPUT_SIZE_LIMIT")
        if ffprobe:
            probe_args = [ffprobe, "-v", "error", "-show_entries",
                          "stream=codec_type,codec_name,sample_rate,channels:format=format_name,duration",
                          "-of", "json", target]
            try:
                probe = subprocess.run(probe_args, cwd=temp_dir, stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=False,
                    timeout=8, check=False)
                data = json.loads(probe.stdout.decode("utf-8")) if probe.returncode == 0 else {}
            except Exception as exc:
                raise TranslationCompositionError("FFPROBE_OUTPUT_VALIDATION_FAILED:" + type(exc).__name__) from exc
            streams = data.get("streams", [])
            if not any(item.get("codec_type") == "audio" and item.get("codec_name") == "vorbis"
                       for item in streams):
                raise TranslationCompositionError("FFPROBE_EXPECTED_VORBIS_STREAM_NOT_FOUND")
        with open(target, "rb") as stream:
            output = stream.read(16_000_001)
        if len(output) > 16_000_000:
            raise TranslationCompositionError("FFMPEG_OUTPUT_SIZE_LIMIT")
        return output


def _ffmpeg_wav_ogg_edge() -> dict[str, Any]:
    version = "FFMPEG_VERSION_PROBE_REQUIRED"
    path = shutil.which("ffmpeg")
    if path:
        try:
            version = _read_only_tool_probe(path, ("-hide_banner", "-version"))["summary"]
        except Exception:
            pass
    return {"source": "WAV_BYTES", "target": "OGG_BYTES",
            "engine": "FFMPEG_FIXED_PCM_TO_VORBIS_LAB_PROFILE", "producer": "FFmpeg",
            "engine_version": version, "fn": _ffmpeg_wav_to_ogg_vorbis,
            "loss": ["LOSSY_VORBIS_ENCODING", "WAV_METADATA_NOT_PRESERVED"],
            "inverse": "NOT_INVERTIBLE_TO_SOURCE_PCM_BYTES",
            "input_contract": {"representation": "WAV_BYTES", "python_type": "bytes",
                "schema_id": "RIFF_PCM_WAV_MONO_STEREO_8K_96K_15S_CANDIDATE_V1",
                "max_bytes": 8_000_000},
            "output_contract": {"representation": "OGG_BYTES", "python_type": "bytes",
                "schema_id": "OGG_VORBIS_AUDIO_STREAM_CANDIDATE_V1", "max_bytes": 16_000_000},
            "preconditions": ["Bounded PCM WAV profile validates", "fixed libvorbis recipe only",
                              "local temporary files only", "FFprobe validates output when available"],
            "required_context": {"execution_scope": "LABORATORY"},
            "requires_approved_losses": ["LOSSY_VORBIS_ENCODING", "WAV_METADATA_NOT_PRESERVED"],
            "constraints": ["15 seconds maximum", "single audio stream", "no network protocols",
                            "20 second process timeout", "temporary directory deleted after capture"],
            "effects": "TEMPORARY_LAB_FILES_ONLY", "qualification": "PROFILE_QUALIFICATION_REQUIRED"}


def _ffmpeg_lossless_image_convert(value: Any, context: dict[str, Any], *,
                                   source_format: str, target_format: str,
                                   codec: str) -> bytes:
    if type(value) is not bytes or not value or len(value) > 32_000_000:
        raise TranslationCompositionError("IMAGE_BYTES_REQUIRED_OR_LIMIT")
    if context.get("execution_scope") != "LABORATORY":
        raise TranslationCompositionError("LABORATORY_SCOPE_REQUIRED")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise TranslationCompositionError("FFMPEG_NOT_AVAILABLE")
    suffixes = {"PNG": ".png", "WEBP": ".webp"}
    source_probe = _ffprobe_image_bytes(value, suffix=suffixes[source_format])
    if not source_probe:
        raise TranslationCompositionError("INVALID_TEST_INPUT:FFPROBE_SOURCE_IMAGE_REJECTED")
    if source_probe["width"] * source_probe["height"] > 16_000_000:
        raise TranslationCompositionError("IMAGE_PIXEL_LIMIT")
    with tempfile.TemporaryDirectory(prefix="p1-ffmpeg-image-lab-") as temp_dir:
        source = os.path.join(temp_dir, "input" + suffixes[source_format])
        target = os.path.join(temp_dir, "output" + suffixes[target_format])
        with open(source, "xb") as stream:
            stream.write(value)
        args = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error",
                "-protocol_whitelist", "file", "-f", "image2", "-i", source,
                "-map", "0:v:0", "-frames:v", "1", "-an", "-sn", "-dn",
                "-threads", "1", "-c:v", codec]
        if target_format == "WEBP":
            args.extend(["-lossless", "1", "-compression_level", "4"])
        args.extend(["-f", "image2", target])
        try:
            completed = subprocess.run(args, cwd=temp_dir, stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, shell=False,
                timeout=20, check=False)
        except Exception as exc:
            raise TranslationCompositionError("FFMPEG_IMAGE_TRANSFORM_FAILED:" + type(exc).__name__) from exc
        if completed.returncode != 0 or not os.path.isfile(target):
            detail = completed.stderr[-1200:].decode("utf-8", errors="replace")
            raise TranslationCompositionError("FFMPEG_IMAGE_TRANSFORM_REFUSED:" + detail[:600])
        output_size = os.path.getsize(target)
        if not 1 <= output_size <= 32_000_000:
            raise TranslationCompositionError("IMAGE_OUTPUT_BYTES_LIMIT")
        raw = Path(target).read_bytes()
    target_probe = _ffprobe_image_bytes(raw, suffix=suffixes[target_format])
    if (not target_probe or target_probe["width"] != source_probe["width"]
            or target_probe["height"] != source_probe["height"]):
        raise TranslationCompositionError("OUTPUT_VALIDATION_MISMATCH:FFPROBE_FORMAT_OR_DIMENSIONS")
    return raw


def _ffmpeg_image_edges() -> tuple[dict[str, Any], ...]:
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        return ()
    version = _read_only_tool_probe(shutil.which("ffmpeg"), ("-hide_banner", "-version"))["summary"]
    shared = {"engine": "FFMPEG_FIXED_LOSSLESS_IMAGE_PROFILE", "producer": "FFmpeg",
        "engine_version": version, "loss": ["SOURCE_IMAGE_METADATA_NOT_PRESERVED"],
        "required_context": {"execution_scope": "LABORATORY"},
        "requires_approved_losses": ["SOURCE_IMAGE_METADATA_NOT_PRESERVED"],
        "constraints": ["PNG and WEBP still images only", "16 million pixel limit",
                         "20 second timeout", "temporary directory only", "local file protocol"],
        "effects": "TEMPORARY_LAB_FILES_ONLY", "qualification": "PROFILE_QUALIFICATION_REQUIRED"}
    return (
        {**shared, "source": "IMAGE_BYTES:PNG", "target": "IMAGE_BYTES:WEBP",
         "fn": partial(_ffmpeg_lossless_image_convert, source_format="PNG",
                       target_format="WEBP", codec="libwebp"),
         "inverse": "STRUCTURAL_INVERSE_FOR_LOSSLESS_WEBP_PIXELS",
         "input_contract": {"representation": "IMAGE_BYTES:PNG", "python_type": "bytes",
             "format": "PNG", "schema_id": "PILLOW_IMAGE_BYTES_CANDIDATE_V1", "max_bytes": 32_000_000},
         "output_contract": {"representation": "IMAGE_BYTES:WEBP", "python_type": "bytes",
             "format": "WEBP", "schema_id": "PILLOW_IMAGE_BYTES_CANDIDATE_V1", "max_bytes": 32_000_000}},
        {**shared, "source": "IMAGE_BYTES:WEBP", "target": "IMAGE_BYTES:PNG",
         "fn": partial(_ffmpeg_lossless_image_convert, source_format="WEBP",
                       target_format="PNG", codec="png"),
         "inverse": "STRUCTURAL_INVERSE_FOR_LOSSLESS_WEBP_PIXELS",
         "input_contract": {"representation": "IMAGE_BYTES:WEBP", "python_type": "bytes",
             "format": "WEBP", "schema_id": "PILLOW_IMAGE_BYTES_CANDIDATE_V1", "max_bytes": 32_000_000},
         "output_contract": {"representation": "IMAGE_BYTES:PNG", "python_type": "bytes",
             "format": "PNG", "schema_id": "PILLOW_IMAGE_BYTES_CANDIDATE_V1", "max_bytes": 32_000_000}},
    )


def qualify_ffmpeg_wav_ogg_profile() -> dict[str, Any]:
    """Run one fixed synthetic PCM WAV -> OGG Vorbis profile in a temp directory."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return {"status": "UNSUPPORTED", "reason": "FFMPEG_NOT_INSTALLED"}
    sample_rate = 16_000
    output = BytesIO()
    with wave.open(output, "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(sample_rate)
        writer.writeframes(b"\x00\x00" * sample_rate)
    source = output.getvalue()
    try:
        composed = compose_translation(source_format="WAV_BYTES", target_format="OGG_BYTES",
            source=source, source_ref="lab:fixed-ffmpeg-profile",
            context={"execution_scope": "LABORATORY",
                     "allow_losses": ["LOSSY_VORBIS_ENCODING", "WAV_METADATA_NOT_PRESERVED"]})
        verify_translation_composition(composed)
        converted = composed["result"]
        edge = _ffmpeg_wav_ogg_edge()
        report = _edge_report(edge, source, converted)
        environment_profile = {"platform": platform.platform(), "system": platform.system(),
            "machine": platform.machine(), "python": platform.python_version(),
            "ffmpeg": edge["engine_version"],
            "ffprobe": (_read_only_tool_probe(shutil.which("ffprobe"), ("-version",))["summary"]
                        if shutil.which("ffprobe") else None)}
        return {"status": "PROFILE_QUALIFIED", "profile": "PCM_S16LE_MONO_16KHZ_1S_TO_OGG_VORBIS",
                "input_sha256": _sha(source), "output_sha256": _sha(converted),
                "input_bytes": len(source), "output_bytes": len(converted),
                "engine": edge["engine"], "engine_version": edge["engine_version"],
                "environment_profile_id": _sha(environment_profile),
                "environment_profile": environment_profile,
                "ffprobe_used": bool(shutil.which("ffprobe")),
                "composition_verified": True,
                "losses": report["information_loss"],
                "execution_scope": "SYNTHETIC_LAB_BYTES_TEMP_DIRECTORY_ONLY",
                "user_files_modified": False, "network_used": False}
    except TranslationCompositionError as exc:
        return {"status": "REFUSED", "reason": str(exc),
                "execution_scope": "SYNTHETIC_LAB_BYTES_TEMP_DIRECTORY_ONLY"}


def qualify_ffmpeg_image_roundtrip_profile() -> dict[str, Any]:
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        return {"status": "UNSUPPORTED", "reason": "FFMPEG_OR_FFPROBE_NOT_INSTALLED"}
    try:
        encoders = {item["name"] for item in
                    _ffmpeg_discovery_catalog(shutil.which("ffmpeg"), "encoders")["records"]}
        if "libwebp" not in encoders or "png" not in encoders:
            return {"status": "UNSUPPORTED", "reason": "REQUIRED_ENCODER_NOT_IN_NATIVE_CATALOGUE"}
        from PIL import Image
        fixture = BytesIO()
        Image.new("RGBA", (16, 16), (40, 100, 180, 90)).save(fixture, format="PNG")
        source = fixture.getvalue()
        lab_context = {"execution_scope": "LABORATORY",
            "allow_losses": ["SOURCE_IMAGE_METADATA_NOT_PRESERVED"],
            "engine_allowlist": ["FFMPEG_FIXED_LOSSLESS_IMAGE_PROFILE"]}
        forward = compose_translation(source_format="IMAGE_BYTES:PNG", target_format="IMAGE_BYTES:WEBP",
            source=source, source_ref="lab:ffmpeg-png-webp-profile", context=lab_context)
        backward = compose_translation(source_format="IMAGE_BYTES:WEBP", target_format="IMAGE_BYTES:PNG",
            source=forward["result"], source_ref="lab:ffmpeg-webp-png-profile", context=lab_context)
        verify_translation_composition(forward)
        verify_translation_composition(backward)
        with Image.open(BytesIO(source)) as left, Image.open(BytesIO(backward["result"])) as right:
            left_rgba, right_rgba = left.convert("RGBA"), right.convert("RGBA")
            pixel_equal = left_rgba.size == right_rgba.size and left_rgba.tobytes() == right_rgba.tobytes()
        environment_profile = {"platform": platform.platform(), "system": platform.system(),
            "machine": platform.machine(), "python": platform.python_version(),
            "pillow": importlib.metadata.version("pillow"),
            "ffmpeg": _read_only_tool_probe(shutil.which("ffmpeg"), ("-version",))["summary"],
            "ffprobe": _read_only_tool_probe(shutil.which("ffprobe"), ("-version",))["summary"]}
        return {"status": "PROFILE_QUALIFIED" if pixel_equal else "OUTPUT_VALIDATION_MISMATCH",
            "profile": "PNG_RGBA_16X16_TO_LOSSLESS_WEBP_AND_BACK",
            "forward_engines": [edge["engine"] for edge in forward["path"]],
            "reverse_engines": [edge["engine"] for edge in backward["path"]],
            "forward_sha256": forward["result_sha256"], "reverse_sha256": backward["result_sha256"],
            "source_sha256": _sha(source), "source_bytes_equal_after_roundtrip": source == backward["result"],
            "environment_profile_id": _sha(environment_profile),
            "environment_profile": environment_profile,
            "decoded_rgba_pixels_equal": pixel_equal,
            "reconstruction_class": "STRUCTURAL_INVERSE" if pixel_equal else "PARTIAL_PROJECTION",
            "identity_of_source_bytes": "NOT_PRESERVED; CONTAINER/ENCODING/METADATA DIFFER",
            "losses": ["SOURCE_IMAGE_METADATA_NOT_PRESERVED"],
            "ffprobe_output_validation": True, "composition_envelope_verified": True,
            "execution_scope": "SYNTHETIC_LAB_BYTES_TEMP_DIRECTORY_ONLY", "network_used": False}
    except TranslationCompositionError as exc:
        return {"status": classify_transformation_failure(exc)["category"],
                "reason": str(exc), "execution_scope": "SYNTHETIC_LAB_BYTES_TEMP_DIRECTORY_ONLY"}


def qualify_pillow_alpha_composition_profile() -> dict[str, Any]:
    try:
        from PIL import Image
        fixture = BytesIO()
        Image.new("RGBA", (16, 16), (240, 40, 20, 96)).save(fixture, format="PNG")
        result = compose_translation(source_format="IMAGE_BYTES:PNG", target_format="IMAGE_BYTES:JPEG",
            source=fixture.getvalue(), source_ref="lab:pillow-rgba-jpeg-profile",
            context={"image_alpha_policy": "COMPOSITE", "image_background_rgb": [255, 255, 255],
                     "allow_losses": ["IMAGE_ALPHA_COMPOSITED_TO_BACKGROUND"]})
        verification = verify_translation_composition(result)
        with Image.open(BytesIO(result["result"])) as output:
            valid = output.format == "JPEG" and output.size == (16, 16) and output.mode == "RGB"
        return {"status": "PROFILE_QUALIFIED" if valid else "OUTPUT_VALIDATION_MISMATCH",
            "profile": "PNG_RGBA_16X16_TO_JPEG_EXPLICIT_WHITE_COMPOSITE",
            "engines": [step["engine"] for step in result["path"]],
            "losses": result["information_loss"], "native_envelope_verified": verification["status"],
            "alpha_loss_policy_explicit": True, "source_mutated": False}
    except TranslationCompositionError as exc:
        return {"status": classify_transformation_failure(exc)["category"], "reason": str(exc)}


_IMAGE_PROFILE_RULES = {
    # Candidate profiles derived from Pillow's format plugin behavior and local probes.
    # They do not claim to be canonical format specifications.
    "ICO": [{"mode": "RGB", "size": (2, 2), "expect": (2, 2), "purpose": "small-baseline"},
            {"mode": "RGBA", "size": (32, 32), "expect": (32, 32), "purpose": "adapted-icon-size"}],
    "BLP": [{"mode": "RGB", "size": (16, 16), "expect": (16, 16), "purpose": "small-baseline"},
            {"mode": "P", "size": (16, 16), "expect": (16, 16), "purpose": "palette-profile"}],
    "XBM": [{"mode": "RGB", "size": (16, 16), "expect": (16, 16), "purpose": "small-baseline"},
            {"mode": "1", "size": (16, 16), "expect": (16, 16), "purpose": "monochrome-profile"}],
    "ICNS": [{"mode": "RGBA", "size": (2, 2), "expect": (2, 2), "purpose": "small-baseline"},
             {"mode": "RGBA", "size": (512, 512), "expect": (1024, 1024), "purpose": "iconset-native-profile"}],
    "MSP": [{"mode": "1", "size": (16, 16), "expect": (16, 16), "purpose": "monochrome-profile"}],
    "PALM": [{"mode": "L", "size": (16, 16), "expect": (16, 16),
              "save_options": {"bpp": 4}, "purpose": "grayscale-four-bit-profile"}],
    "BLP2": [{"mode": "P", "size": (16, 16), "expect": (16, 16), "purpose": "palette-profile"}],
    "GIF": [{"mode": "P", "size": (16, 16), "expect": (16, 16), "purpose": "palette-profile"}],
    "JPEG": [{"mode": "RGB", "size": (16, 16), "expect": (16, 16), "purpose": "rgb-profile"}],
    "PNG": [{"mode": "RGBA", "size": (16, 16), "expect": (16, 16), "purpose": "rgba-profile"}],
    "WEBP": [{"mode": "RGBA", "size": (16, 16), "expect": (16, 16), "purpose": "rgba-profile"}],
}
_FFMPEG_IMAGE_FIXTURE_RECIPES = {
    "BMP": ("bmp", ".bmp", "rgb24"), "GIF": ("gif", ".gif", "rgb24"),
    "JPEG": ("mjpeg", ".jpg", "yuvj444p"), "PNG": ("png", ".png", "rgb24"),
    "TIFF": ("tiff", ".tiff", "rgb24"), "WEBP": ("libwebp", ".webp", "rgb24"),
    "PPM": ("ppm", ".ppm", "rgb24"), "QOI": ("qoi", ".qoi", "rgb24"),
    "SGI": ("sgi", ".sgi", "rgb24"), "TGA": ("targa", ".tga", "rgb24"),
    "XBM": ("xbm", ".xbm", "monob"),
}
_IMAGE_EXTENSIONS = {"ICO": {".ico"}, "CUR": {".cur"}, "ICNS": {".icns"},
    "BLP": {".blp"}, "XBM": {".xbm"}, "JPEG": {".jpg", ".jpeg"},
    "JPEG2000": {".jp2", ".j2k", ".jpx"}, "TIFF": {".tif", ".tiff"},
    "PNG": {".png"}, "GIF": {".gif"}, "BMP": {".bmp"}, "WEBP": {".webp"},
    "PPM": {".ppm"}, "PCX": {".pcx"}, "TGA": {".tga"}, "QOI": {".qoi"}}


class _NamedBytesIO(BytesIO):
    def __init__(self, name: str):
        super().__init__()
        self.name = name


def _new_profile_image(mode: str, size: tuple[int, int]) -> Any:
    from PIL import Image
    colors: dict[str, Any] = {"RGB": (40, 100, 180), "RGBA": (40, 100, 180, 90),
        "L": 80, "1": 1, "P": 1, "CMYK": (0, 80, 120, 0), "I;16": 1024}
    image = Image.new(mode, size, colors.get(mode, (40, 100, 180)))
    if mode == "P":
        palette = [0, 0, 0] * 256
        palette[3:6] = [40, 100, 180]
        image.putpalette(palette)
    return image


def _profile_candidates(fmt: str) -> list[dict[str, Any]]:
    if fmt in _IMAGE_PROFILE_RULES:
        return [dict(item) for item in _IMAGE_PROFILE_RULES[fmt]]
    return [{"mode": "RGB", "size": (16, 16), "expect": (16, 16), "purpose": "generic-rgb-profile"}]


def _minimal_ppm(width: int = 16, height: int = 16) -> bytes:
    pixels = bytearray()
    for y in range(height):
        for x in range(width):
            pixels.extend(((x * 17) % 256, (y * 17) % 256, ((x + y) * 11) % 256))
    return f"P6\n{width} {height}\n255\n".encode("ascii") + bytes(pixels)


def _ffprobe_image_bytes(value: bytes, *, suffix: str) -> dict[str, Any] | None:
    probe = shutil.which("ffprobe")
    if not probe or type(value) is not bytes or len(value) > 32_000_000:
        return None
    with tempfile.TemporaryDirectory(prefix="p1-image-probe-") as temp_dir:
        path = os.path.join(temp_dir, "fixture" + suffix)
        with open(path, "xb") as stream:
            stream.write(value)
        args = [probe, "-v", "error", "-protocol_whitelist", "file", "-show_entries",
                "stream=codec_name,width,height,pix_fmt:format=format_name", "-of", "json", path]
        try:
            completed = subprocess.run(args, cwd=temp_dir, stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=False, timeout=8, check=False)
            if completed.returncode != 0:
                return None
            data = json.loads(completed.stdout.decode("utf-8"))
            stream = next((item for item in data.get("streams", []) if "width" in item), None)
            if not stream:
                return None
            return {"format_names": data.get("format", {}).get("format_name", ""),
                    "codec_name": stream.get("codec_name"), "width": stream.get("width"),
                    "height": stream.get("height"), "pixel_format": stream.get("pix_fmt"),
                    "producer": "FFPROBE_LOCAL_FILE"}
        except Exception:
            return None


def _ffmpeg_image_fixture(fmt: str) -> dict[str, Any] | None:
    recipe = _FFMPEG_IMAGE_FIXTURE_RECIPES.get(fmt)
    ffmpeg = shutil.which("ffmpeg")
    if not recipe or not ffmpeg:
        return None
    encoder, suffix, pixel_format = recipe
    catalog = _ffmpeg_discovery_catalog(ffmpeg, "encoders")
    if encoder not in {record["name"] for record in catalog["records"]}:
        return {"status": "UNSUPPORTED", "reason": "ENCODER_NOT_IN_FFMPEG_CATALOGUE",
                "engine": "FFmpeg", "encoder": encoder}
    with tempfile.TemporaryDirectory(prefix="p1-image-fixture-") as temp_dir:
        source = os.path.join(temp_dir, "input.ppm")
        target = os.path.join(temp_dir, "output" + suffix)
        with open(source, "xb") as stream:
            stream.write(_minimal_ppm())
        args = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error",
                "-protocol_whitelist", "file", "-f", "image2", "-i", source,
                "-frames:v", "1", "-threads", "1", "-c:v", encoder,
                "-pix_fmt", pixel_format, "-f", "image2", target]
        try:
            completed = subprocess.run(args, cwd=temp_dir, stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, shell=False, timeout=12, check=False)
            if completed.returncode != 0 or not os.path.isfile(target):
                return {"status": "REFUSED", "reason": completed.stderr[-1200:].decode("utf-8", errors="replace"),
                        "engine": "FFmpeg", "encoder": encoder}
            size = os.path.getsize(target)
            if size < 1 or size > 16_000_000:
                return {"status": "REFUSED", "reason": "FIXTURE_SIZE_LIMIT", "engine": "FFmpeg"}
            raw = Path(target).read_bytes()
        except Exception as exc:
            return {"status": "REFUSED", "reason": type(exc).__name__, "engine": "FFmpeg"}
    probe = _ffprobe_image_bytes(raw, suffix=suffix)
    if not probe or probe["width"] != 16 or probe["height"] != 16:
        return {"status": "OUTPUT_VALIDATION_MISMATCH", "reason": "FFPROBE_FIXTURE_VALIDATION_FAILED",
                "engine": "FFmpeg", "encoder": encoder}
    return {"status": "FIXTURE_READY", "bytes": raw, "engine": "FFmpeg",
            "engine_version": _read_only_tool_probe(ffmpeg, ("-hide_banner", "-version"))["summary"],
            "codec": encoder, "sha256": hashlib.sha256(raw).hexdigest(),
            "dimensions": [probe["width"], probe["height"]], "ffprobe": probe,
            "provenance": "GENERATED_FROM_SYNTHETIC_PPM_WITH_FIXED_ALLOWLISTED_FFMPEG_RECIPE"}


def _find_repo_image_fixture(fmt: str) -> dict[str, Any] | None:
    extensions = _IMAGE_EXTENSIONS.get(fmt, set())
    fixture_root = Path(__file__).resolve().parent / "tests" / "fixtures"
    if not fixture_root.is_dir() or not extensions:
        return None
    candidates = []
    for path in fixture_root.rglob("*"):
        if path.is_file() and path.suffix.lower() in extensions:
            try:
                size = path.stat().st_size
                if 0 < size <= 32_000_000:
                    candidates.append((path, size))
            except OSError:
                pass
        if len(candidates) >= 16:
            break
    if not candidates:
        return None
    path, _ = sorted(candidates, key=lambda item: (item[0].suffix.lower(), item[0].as_posix()))[0]
    raw = path.read_bytes()
    return {"status": "FIXTURE_CANDIDATE", "bytes": raw, "engine": "PACKAGED_REPOSITORY_FIXTURE",
            "source_ref": path.relative_to(fixture_root).as_posix(),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "provenance": "LOCAL_TEST_FIXTURE_NOT_EXTERNAL_ATTESTATION",
            "ffprobe": _ffprobe_image_bytes(raw, suffix=path.suffix.lower())}


def _generate_pillow_fixture(fmt: str) -> dict[str, Any]:
    from PIL import Image
    attempts = []
    for profile in _profile_candidates(fmt):
        mode, size = profile["mode"], profile["size"]
        try:
            image = _new_profile_image(mode, size)
            output = _NamedBytesIO("p1_profile_fixture." + fmt.lower())
            image.save(output, format=fmt, **profile.get("save_options", {}))
            raw = output.getvalue()
            if not raw or len(raw) > 16_000_000:
                attempts.append({"profile": profile, "status": "SIZE_CONSTRAINT", "detail": "FIXTURE_SIZE_LIMIT"})
                continue
            expected = profile["expect"]
            if fmt in Image.OPEN:
                try:
                    with Image.open(BytesIO(raw)) as decoded:
                        decoded.load()
                        actual_format, actual_size = decoded.format, decoded.size
                except Exception as exc:
                    attempts.append({"profile": profile, "status": "OUTPUT_VALIDATION_MISMATCH",
                                     "detail": type(exc).__name__ + ":" + str(exc)[:300]})
                    continue
                if actual_format != fmt or actual_size != expected:
                    attempts.append({"profile": profile, "status": "SIZE_CONSTRAINT" if actual_size != expected else "OUTPUT_VALIDATION_MISMATCH",
                        "detail": {"format": actual_format, "size": list(actual_size), "expected_size": list(expected)}})
                    continue
            else:
                # Encoder-only formats are not rejected for lacking a Pillow decoder.
                # PALM's documented fixed header exposes dimensions and bit depth;
                # this remains a header-level profile check, not an independent decode.
                if fmt == "PALM":
                    width, height = int.from_bytes(raw[0:2], "big"), int.from_bytes(raw[2:4], "big")
                    if (len(raw) < 16 or [width, height] != list(expected)
                            or raw[8] not in {1, 2, 4, 8}):
                        attempts.append({"profile": profile, "status": "OUTPUT_VALIDATION_MISMATCH",
                                         "detail": "PALM_HEADER_PROFILE_MISMATCH"})
                        continue
                else:
                    attempts.append({"profile": profile, "status": "ENCODER_AVAILABLE_DECODER_UNAVAILABLE",
                                     "detail": "ENCODER_OUTPUT_HAS_NO_REGISTERED_PILLOW_DECODER"})
                    continue
            probe = _ffprobe_image_bytes(raw, suffix="." + fmt.lower())
            return {"status": "FIXTURE_READY", "bytes": raw, "engine": "PILLOW_ENCODER_FIXTURE_PROVIDER",
                    "format": fmt, "mode": mode, "input_size": list(size),
                    "decoded_size": list(profile["expect"]), "sha256": hashlib.sha256(raw).hexdigest(),
                    "ffprobe": probe, "independent_fixture_validation": probe is not None,
                    "provenance": "GENERATED_BY_PILLOW_ENCODER; DECODER_QUALIFIED_IN_SEPARATE_CALL",
                    "output_validation": ("PILLOW_READBACK" if fmt in Image.OPEN else "FORMAT_HEADER_PROFILE_ONLY"),
                    "generation_attempts": attempts}
        except Exception as exc:
            classified = classify_transformation_failure(exc, phase="ENCODER_FIXTURE_GENERATION")
            attempts.append({"profile": profile, "status": classified["category"],
                             "detail": classified["detail"]})
    return {"status": "FIXTURE_UNAVAILABLE", "engine": "PILLOW_ENCODER_FIXTURE_PROVIDER",
            "generation_attempts": attempts, "provenance": "NO_VALID_FIXTURE_PRODUCED"}


def _decoder_fixture(fmt: str) -> dict[str, Any]:
    candidates = _decoder_fixture_candidates(fmt)
    return next((candidate for candidate in candidates
                 if candidate.get("status") in {"FIXTURE_READY", "FIXTURE_CANDIDATE"}),
                candidates[-1] if candidates else {"status": "FIXTURE_UNAVAILABLE", "format": fmt})


def _decoder_fixture_candidates(fmt: str) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    repository_fixture = _find_repo_image_fixture(fmt)
    if repository_fixture and repository_fixture.get("ffprobe"):
        candidates.append(repository_fixture)
    ffmpeg_fixture = _ffmpeg_image_fixture(fmt)
    if ffmpeg_fixture and ffmpeg_fixture.get("status") == "FIXTURE_READY":
        candidates.append(ffmpeg_fixture)
    pillow_fixture = _generate_pillow_fixture(fmt)
    if pillow_fixture.get("status") == "FIXTURE_READY":
        candidates.append(pillow_fixture)
    if repository_fixture:
        candidates.append(repository_fixture)
    if not candidates:
        candidates.append({"status": "FIXTURE_UNAVAILABLE", "format": fmt,
            "classification": "FIXTURE_UNAVAILABLE",
            "attempted_producers": [{key: value for key, value in candidate.items() if key != "bytes"}
                                    for candidate in (repository_fixture, ffmpeg_fixture, pillow_fixture)
                                    if candidate]})
    return candidates


def _test_one_pillow_decoder(fmt: str, fixture: dict[str, Any]) -> dict[str, Any]:
    if fixture.get("status") not in {"FIXTURE_READY", "FIXTURE_CANDIDATE"}:
        return {"family": "PILLOW_DECODER", "format": fmt, "status": "FIXTURE_UNAVAILABLE",
                "classification": "FIXTURE_UNAVAILABLE", "fixture_generation": fixture}
    try:
        from PIL import Image
        raw = fixture["bytes"]
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(raw)) as decoded:
                decoded.load()
                actual_format, actual_size, mode = decoded.format, decoded.size, decoded.mode
        if actual_format != fmt:
            return {"family": "PILLOW_DECODER", "format": fmt, "status": "INVALID_TEST_INPUT",
                    "classification": "INVALID_TEST_INPUT", "detail": f"PILLOW_IDENTIFIED_{actual_format}",
                    "fixture_producer": fixture.get("engine"), "fixture_sha256": fixture.get("sha256")}
        expected_size = fixture.get("decoded_size", fixture.get("dimensions"))
        if expected_size and list(actual_size) != list(expected_size):
            return {"family": "PILLOW_DECODER", "format": fmt, "status": "OUTPUT_VALIDATION_MISMATCH",
                    "classification": "OUTPUT_VALIDATION_MISMATCH",
                    "detail": {"actual_size": list(actual_size), "expected_size": expected_size},
                    "fixture_producer": fixture.get("engine"), "fixture_sha256": fixture.get("sha256")}
        return {"family": "PILLOW_DECODER", "format": fmt, "status": "PROFILE_QUALIFIED",
                "classification": "PROFILE_QUALIFIED", "test_status": "TESTED",
                "mode_profile": mode, "dimensions": list(actual_size),
                "fixture_producer": fixture.get("engine"),
                "fixture_provenance": fixture.get("provenance"),
                "fixture_sha256": fixture.get("sha256", hashlib.sha256(raw).hexdigest()),
                "fixture_independent_validation": fixture.get("independent_fixture_validation",
                    fixture.get("ffprobe") is not None),
                "encoder_registered_in_pillow": fmt in Image.SAVE,
                "losses": ["DECODER_PROFILE_DOES_NOT_QUALIFY_METADATA_OR_ALL_MODES"]}
    except Exception as exc:
        plugin = getattr(Image, "OPEN", {}).get(fmt, (None,))[0]
        plugin_name = getattr(plugin, "__name__", "")
        if "StubImageFile" in plugin_name:
            status = "DEPENDENCY_MISSING"
        elif fixture.get("engine") == "PILLOW_ENCODER_FIXTURE_PROVIDER" and not fixture.get("independent_fixture_validation"):
            status = "INVALID_TEST_INPUT"
        else:
            status = "STRUCTURALLY_UNSUPPORTED"
        return {"family": "PILLOW_DECODER", "format": fmt, "status": status,
                "classification": status, "test_status": "TESTED",
                "detail": type(exc).__name__ + ":" + str(exc)[:500],
                "fixture_producer": fixture.get("engine"),
                "fixture_sha256": fixture.get("sha256")}


def qualify_pillow_family_profiles() -> dict[str, Any]:
    """Separate fixture provenance, Pillow decoder profiles, and encoder profiles."""
    try:
        from PIL import Image
        Image.init()
    except Exception as exc:
        return {"status": "UNSUPPORTED", "reason": "PILLOW_UNAVAILABLE:" + type(exc).__name__,
                "decoder_profiles": [], "encoder_profiles": []}
    environment_profile = {
        "platform": platform.platform(), "system": platform.system(),
        "machine": platform.machine(), "python": platform.python_version(),
        "pillow": importlib.metadata.version("pillow"),
        "registered_decoder_formats": sorted(Image.OPEN),
        "registered_encoder_formats": sorted(Image.SAVE),
    }
    environment_profile_id = _sha(environment_profile)
    fixtures = {fmt: _decoder_fixture_candidates(fmt) for fmt in sorted(Image.OPEN)}
    decoder_profiles = []
    for fmt in sorted(Image.OPEN):
        attempts = []
        qualified = None
        last_test = None
        for fixture in fixtures[fmt]:
            last_test = _test_one_pillow_decoder(fmt, fixture)
            attempts.append({"fixture_producer": fixture.get("engine"),
                "fixture_sha256": fixture.get("sha256"), "status": last_test.get("status"),
                "detail": last_test.get("detail")})
            if last_test.get("status") == "PROFILE_QUALIFIED":
                qualified = last_test
                break
        final_profile = qualified or last_test or {"family": "PILLOW_DECODER", "format": fmt,
            "status": "FIXTURE_UNAVAILABLE", "classification": "FIXTURE_UNAVAILABLE"}
        final_profile["fixture_producer_attempts"] = attempts
        final_profile["environment_profile_id"] = environment_profile_id
        final_profile["environment_profile"] = environment_profile
        if final_profile.get("status") == "PROFILE_QUALIFIED" and fmt not in Image.SAVE:
            final_profile["directional_classification"] = "DECODER_AVAILABLE_ENCODER_UNAVAILABLE"
        decoder_profiles.append(final_profile)
    encoder_profiles: list[dict[str, Any]] = []
    for target_format in sorted(Image.SAVE):
        generated = _generate_pillow_fixture(target_format)
        attempts = generated.get("generation_attempts", [])
        if generated.get("status") == "FIXTURE_READY":
            profile = {key: generated[key] for key in ("mode", "input_size", "decoded_size") if key in generated}
            encoder_profiles.append({"family": "PILLOW_ENCODER", "format": target_format,
                "status": "PROFILE_QUALIFIED", "classification": "PROFILE_QUALIFIED",
                "test_status": "TESTED", "profile": profile,
                "output_sha256": generated["sha256"],
                "output_validation": generated.get("output_validation",
                    "FFPROBE_AND_PILLOW" if generated.get("ffprobe") else "PILLOW_READBACK"),
                "fixture_generation_attempts": attempts,
                "directional_classification": ("ENCODER_AVAILABLE_DECODER_UNAVAILABLE"
                    if target_format not in Image.OPEN else "BOTH_DIRECTIONS_HAVE_REGISTERED_PROFILES"),
                "information_not_qualified": ["ALL_MODES", "ALL_DIMENSIONS", "METADATA", "ALL_ENCODER_OPTIONS"],
                "environment_profile_id": environment_profile_id,
                "environment_profile": environment_profile})
        elif generated.get("status") == "ENCODER_AVAILABLE_DECODER_UNAVAILABLE":
            encoder_profiles.append({"family": "PILLOW_ENCODER", "format": target_format,
                "status": "ENCODER_AVAILABLE_DECODER_UNAVAILABLE",
                "classification": "ENCODER_AVAILABLE_DECODER_UNAVAILABLE", "test_status": "TESTED",
                "fixture_generation_attempts": attempts, "profile_qualified": False,
                "encoder_execution_observed": True, "decoder_profile_available": False,
                "environment_profile_id": environment_profile_id,
                "environment_profile": environment_profile})
        else:
            attempted_statuses = [item.get("status") for item in attempts]
            category = next((status for status in reversed(attempted_statuses)
                             if status in {"MODE_CONVERSION_REQUIRED", "SIZE_CONSTRAINT", "DEPENDENCY_MISSING",
                                           "OUTPUT_VALIDATION_MISMATCH", "INVALID_TEST_INPUT"}),
                            "FIXTURE_UNAVAILABLE")
            encoder_profiles.append({"family": "PILLOW_ENCODER", "format": target_format,
                "status": category, "classification": category, "test_status": "TESTED",
                "fixture_generation_attempts": attempts,
                "profile_qualified": False,
                "structurally_unsupported_demonstrated": False,
                "environment_profile_id": environment_profile_id,
                "environment_profile": environment_profile})
    all_profiles = decoder_profiles + encoder_profiles
    by_status = {}
    for profile in all_profiles:
        by_status[profile["status"]] = by_status.get(profile["status"], 0) + 1
    fixture_provenance = {fmt: [{key: value for key, value in item.items() if key != "bytes"}
                                for item in candidates]
                          for fmt, candidates in fixtures.items()}
    return {"status": "PROFILE_QUALIFICATION_COMPLETED",
            "decoder_profiles": decoder_profiles, "encoder_profiles": encoder_profiles,
            "fixture_generation": fixture_provenance,
            "counts": {"decoder_profiles_discovered": len(Image.OPEN),
                "decoder_profiles_tested": sum(item.get("test_status") == "TESTED" for item in decoder_profiles),
                "decoder_profiles_qualified": sum(item["status"] == "PROFILE_QUALIFIED" for item in decoder_profiles),
                "encoder_profiles_discovered": len(Image.SAVE),
                "encoder_profiles_tested": len(encoder_profiles),
                "encoder_profiles_qualified": sum(item["status"] == "PROFILE_QUALIFIED" for item in encoder_profiles),
                "fixture_unavailable": sum(item["status"] == "FIXTURE_UNAVAILABLE" for item in decoder_profiles),
                "status_counts": by_status},
            "scope": "FORMAT_AWARE_CANDIDATE_PROFILES; FIXTURE_PRODUCTION_SEPARATE_FROM_DECODER_CALL; NO_SOURCE_TARGET_CARTESIAN_PRODUCT",
            "environment_profile_id": environment_profile_id,
            "environment_profile": environment_profile,
            "engine_versions": {"pillow": importlib.metadata.version("pillow"),
                "ffmpeg": (_read_only_tool_probe(shutil.which("ffmpeg"), ("-hide_banner", "-version"))["summary"]
                           if shutil.which("ffmpeg") else None)},
            "pair_qualification_claimed": False}


def qualify_multiplatform_industrial_profiles() -> dict[str, Any]:
    """Qualify installed Windows/WSL compiler and shared-IR routes on fixed fixtures."""
    wsl = discover_wsl_linux_environment()
    if wsl.get("status") != "PROFILE_CAPTURED":
        return {"status": "UNAVAILABLE", "reason": wsl.get("status"),
                "platform_claim": "NO_WSL_QUALIFICATION"}
    source = "int add(int a, int b) { return a + b; }\n"
    approved_loss = ["C_SOURCE_LEXICAL_FORM_AND_HIGH_LEVEL_INTENT_NOT_PRESERVED"]
    evidence: list[dict[str, Any]] = []

    def run(label: str, source_format: str, target_format: str, value: Any,
            context: dict[str, Any] | None = None) -> None:
        try:
            result = compose_translation(source_format=source_format, target_format=target_format,
                source=value, source_ref="lab:p1-multiplatform:" + label, context=context or {})
            verification = verify_translation_composition(result)
            evidence.append({"profile": label, "status": "PROFILE_QUALIFIED",
                "source_format": source_format, "target_format": target_format,
                "engines": [edge["engine"] for edge in result["path"]],
                "platform_profile_ids": list(dict.fromkeys(edge.get("platform_profile_id")
                    for edge in result["path"] if edge.get("platform_profile_id"))),
                "engine_versions": list(dict.fromkeys(edge.get("engine_version")
                    for edge in result["path"] if edge.get("engine_version"))),
                "source_sha256": result["source_sha256"], "result_sha256": result["result_sha256"],
                "losses": result["information_loss"],
                "edge_identities": [edge["edge_identity"] for edge in result["path"]],
                "verification": verification["status"],
                "execution_replayed_by_verifier": verification["execution_replayed"],
                "source_executed": False, "linked": False})
        except Exception as exc:
            failure = classify_transformation_failure(exc, phase="MULTIPLATFORM_PROFILE_QUALIFICATION")
            evidence.append({"profile": label, "status": "REFUSED_OR_UNAVAILABLE", **failure})

    windows_targets = _WINDOWS_GCC_REPRESENTATIONS if shutil.which("gcc") else ()
    linux_targets = (_LINUX_GCC_REPRESENTATIONS
        if wsl.get("tools", {}).get("gcc", {}).get("status") == "AVAILABLE" else ())
    for target in windows_targets:
        run("WINDOWS:" + target, "C_SOURCE", target, source,
            {"execution_scope": "LABORATORY", "gcc_target": target, "allow_losses": approved_loss})
    for target in linux_targets:
        run("WSL2:" + target, "C_SOURCE", target, source,
            {"execution_scope": "LABORATORY", "gcc_target": target, "allow_losses": approved_loss})
    if windows_targets:
        run("WINDOWS_ENVIRONMENT_TO_IR", "WINDOWS_ENVIRONMENT_QUERY", "IR_VALUE",
            "WINDOWS_LOCAL_READONLY")
    run("WSL2_ENVIRONMENT_TO_IR", "LINUX_ENVIRONMENT_QUERY", "IR_VALUE", "WSL_USER_DISTRO_READONLY")
    python_source = "def add(a, b):\n    return a + b\n"
    run("WSL2_PYTHON_AST_TO_IR", "PYTHON_SOURCE", "IR_VALUE", python_source,
        {"engine_allowlist": ["WSL2_CPYTHON_AST", "HISTORICAL_IR_L2_VALUE_ENCODER"]})
    for source_format, target, fixture in (
        ("PYTHON_SOURCE", "PYGMENTS_PYTHON_TOKENS", "value = 3  # token profile\n"),
        ("JAVASCRIPT_SOURCE", "PYGMENTS_JAVASCRIPT_TOKENS", "const value = 3;\n"),
        ("C_SOURCE", "PYGMENTS_C_TOKENS", source),
        ("MARKDOWN_TEXT", "MARKDOWN_IT_STRUCTURE", "# Lab heading\n\nStructural parser fixture.\n"),
        ("YAML_TEXT", "PYYAML_NODE_GRAPH", "base: &base\n  item: 3\ncopy: *base\n"),
    ):
        run("WSL2:" + target + "_TO_IR", source_format, "IR_VALUE", fixture,
            {"text_structure_target": target, "engine_allowlist": [
                "WSL2_" + _WSL_TEXT_STRUCTURE_TARGETS[target][1], "HISTORICAL_IR_L2_VALUE_ENCODER"]})
    run("WSL2_NODE_SYNTAX_CHECK", "JAVASCRIPT_SOURCE", "NODE_SYNTAX_CHECK",
        "const value = 3;\n")
    if windows_targets and linux_targets:
        run("WINDOWS_COFF_TO_IR_TO_LINUX_JSON", "C_SOURCE", "LINUX_JSON_TEXT", source,
            {"execution_scope": "LABORATORY", "gcc_target": "WINDOWS_COFF_OBJECT",
             "allow_losses": approved_loss, "engine_allowlist": [
                "WINDOWS_MINGW_GCC_BINUTILS_FIXED_PROFILE", "HISTORICAL_IR_L2_VALUE_ENCODER",
                "WSL2_PYTHON_JSON_STANDARD_LIBRARY"]})
        run("LINUX_ELF_TO_IR_TO_WINDOWS_JSON", "C_SOURCE", "WINDOWS_JSON_TEXT", source,
            {"execution_scope": "LABORATORY", "gcc_target": "LINUX_ELF_OBJECT",
             "allow_losses": approved_loss, "engine_allowlist": [
                "WSL2_GCC_BINUTILS_FIXED_PROFILE", "HISTORICAL_IR_L2_VALUE_ENCODER",
                "WINDOWS_PYTHON_JSON_STANDARD_LIBRARY"]})
    qualified = [item for item in evidence if item["status"] == "PROFILE_QUALIFIED"]
    refused = [item for item in evidence if item["status"] != "PROFILE_QUALIFIED"]
    windows_qualified = sum(item["status"] == "PROFILE_QUALIFIED"
        and item["profile"].startswith("WINDOWS:")
        and item.get("target_format") in _WINDOWS_GCC_REPRESENTATIONS for item in evidence)
    linux_qualified = sum(item["status"] == "PROFILE_QUALIFIED"
        and item["profile"].startswith("WSL2:")
        and item.get("target_format") in _LINUX_GCC_REPRESENTATIONS for item in evidence)
    return {"status": "PROFILE_QUALIFICATION_COMPLETED" if not refused else "PARTIAL_PROFILE_QUALIFICATION",
        "platform_scope": "WINDOWS_HOST_AND_UBUNTU_WSL2_GUEST; NOT_NATIVE_LINUX_QUALIFICATION",
        "fixture": {"kind": "FIXED_HEADERLESS_C11_AND_FIXED_READ_ONLY_ENVIRONMENT_PROBES",
            "source_sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(),
            "program_executed": False, "linked": False, "user_files_modified": False, "network_used": False},
        "environment_profiles": {"windows": {"platform": platform.platform(),
            "python": platform.python_version(),
            "gcc_edge_profile_id": next((edge.get("platform_profile_id")
                for edge in _windows_compiler_edges()), None)}, "linux_wsl": wsl},
        "counts": {"windows_compiler_profiles_qualified": windows_qualified,
            "linux_compiler_profiles_qualified": linux_qualified,
            "compiler_profiles_qualified_total": windows_qualified + linux_qualified,
            "cross_platform_compositions_qualified": sum(item["status"] == "PROFILE_QUALIFIED"
                and "TO_IR_TO_" in item["profile"] for item in evidence),
            "environment_to_ir_profiles_qualified": sum(item["status"] == "PROFILE_QUALIFIED"
                and "ENVIRONMENT_TO_IR" in item["profile"] for item in evidence),
            "python_ast_profiles_qualified": int(any(item["status"] == "PROFILE_QUALIFIED"
                and item["profile"] == "WSL2_PYTHON_AST_TO_IR" for item in evidence)),
            "profiles_tested": len(evidence), "profiles_qualified": len(qualified),
            "profiles_refused_or_unavailable": len(refused)},
        "profiles": evidence,
        "format_boundary": {"windows_object": "COFF/PE-targeted MinGW object; not ELF",
            "linux_object": "ELF relocatable object; not PE/COFF",
            "binary_interchangeability_claimed": False},
        "future_platforms": {"macOS": "NOT_DETECTED_OR_QUALIFIED",
            "Android": "NOT_DETECTED_OR_QUALIFIED", "iOS": "NOT_DETECTED_OR_QUALIFIED"}}


_WSL_GDB_STRACE_LAB_SCRIPT = r'''import hashlib,json,os,pathlib,re,shutil,subprocess,tempfile
tools={n:shutil.which(n) for n in ("gcc","gdb","strace","unshare","prlimit","chroot")}
missing=[n for n,p in tools.items() if not p]
if missing: print(json.dumps({"status":"UNAVAILABLE","missing_tools":missing})); raise SystemExit(0)
source='long open(const char *, int, ...); long write(int, const void *, unsigned long); long read(int, void *, unsigned long); int close(int);\nint main(void) { const char p[] = "/tmp/p1-file-transition"; const char s[] = "P1_SYSTEM_FILE_LAB"; char b[32] = {0}; int fd = (int)open(p, 577, 0600); if (fd < 0) return 2; if (write(fd, s, sizeof(s)-1) != sizeof(s)-1) return 3; if (close(fd) != 0) return 4; fd = (int)open(p, 0); if (fd < 0) return 5; long n = read(fd, b, sizeof(b)); if (close(fd) != 0) return 6; if (n != sizeof(s)-1) return 7; if (write(1, b, n) != n) return 8; return 0; }\n'
env={"PATH":"/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin","HOME":"/tmp","TMPDIR":"/tmp","LC_ALL":"C","LANG":"C"}
with tempfile.TemporaryDirectory(prefix="p1-system-trace-lab-") as td:
 base=pathlib.Path(td); exe=base/"fixture"; root=base/"root"; root.mkdir(); (root/"tmp").mkdir(); (root/"tmp").chmod(0o777); trace=base/"strace.log"
 build=subprocess.run([tools["gcc"],"-x","c","-std=c11","-O0","-g","-fno-ident","-fno-builtin","-fno-pie","-no-pie","-nostdinc","-static","-o",str(exe),"-"],input=source.encode(),env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,shell=False,timeout=20,check=False)
 if build.returncode: print(json.dumps({"status":"REFUSED","stage":"STATIC_LAB_BUILD","reason":build.stderr.decode(errors="replace")[-600:]})); raise SystemExit(0)
 labbin=root/"fixture"; shutil.copyfile(exe,labbin); labbin.chmod(0o555); root.chmod(0o555)
 gdb_args=[tools["gdb"],"--batch","--nx","--nh","--quiet","-ex","file "+str(exe),"-ex","info functions","-ex","disassemble main"]
 gdb=subprocess.run(gdb_args,cwd=base,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,shell=False,timeout=12,check=False)
 if gdb.returncode: print(json.dumps({"status":"REFUSED","stage":"GDB_STATIC_INSPECTION","reason":gdb.stderr.decode(errors="replace")[-600:]})); raise SystemExit(0)
 data_file=root/"tmp"/"p1-file-transition"
 file_existed_before=data_file.exists()
 command=[tools["unshare"],"--user","--map-root-user","--mount","--pid","--net","--fork",tools["prlimit"],"--cpu=2","--as=536870912","--fsize=1048576","--nofile=32","--",tools["strace"],"-f","-qq","-ttt","-T","-e","trace=%process,%file,%desc","-o",str(trace),tools["chroot"],str(root),"/fixture"]
 run=subprocess.run(command,cwd=base,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,shell=False,timeout=10,check=False)
 trace_bytes=trace.read_bytes() if trace.is_file() else b""
 trace_text=trace_bytes.decode(errors="replace")[:500000]
 calls=sorted(set(re.findall(r"\b([a-zA-Z_][a-zA-Z0-9_]*)\(",trace_text)))
 file_fd=None; active_file_fd=None; file_lines=[]
 for line in trace_text.splitlines():
  if '"/tmp/p1-file-transition"' in line and "openat(" in line:
   opened=re.search(r'openat\([^\n]*"/tmp/p1-file-transition"[^\n]*\)\s+=\s+(\d+)',line)
   if opened:
    active_file_fd=int(opened.group(1)); file_fd=active_file_fd; file_lines.append(line[:1200]); continue
  if active_file_fd is not None:
   operation=re.search(rf'\b(read|write|close)\({active_file_fd}(?:,|\))',line)
   if operation:
    file_lines.append(line[:1200])
    if operation.group(1)=="close": active_file_fd=None
 file_after=data_file.read_bytes() if data_file.is_file() else b""
 print(json.dumps({"status":"PROFILE_QUALIFIED" if run.returncode==0 and run.stdout==b"P1_SYSTEM_FILE_LAB" and bool(trace_bytes) and file_after==b"P1_SYSTEM_FILE_LAB" and not file_existed_before and file_fd is not None else "OUTPUT_VALIDATION_MISMATCH","platform":"Ubuntu_WSL2_guest","gcc_version":subprocess.run([tools["gcc"],"--version"],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,shell=False,timeout=5).stdout.decode(errors="replace").splitlines()[0],"gdb_version":subprocess.run([tools["gdb"],"--version"],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,shell=False,timeout=5).stdout.decode(errors="replace").splitlines()[0],"strace_version":subprocess.run([tools["strace"],"--version"],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,shell=False,timeout=5).stdout.decode(errors="replace").splitlines()[0],"fixture_source_sha256":hashlib.sha256(source.encode()).hexdigest(),"fixture_binary_sha256":hashlib.sha256(exe.read_bytes()).hexdigest(),"fixture_output":run.stdout.decode(errors="replace"),"fixture_exit_code":run.returncode,"observed_syscalls":calls,"filesystem_transition":{"path":"/tmp/p1-file-transition (inside disposable chroot)","existed_before":file_existed_before,"exists_after":data_file.is_file(),"contents_sha256":hashlib.sha256(file_after).hexdigest(),"expected_contents_sha256":hashlib.sha256(b"P1_SYSTEM_FILE_LAB").hexdigest(),"contents_match":file_after==b"P1_SYSTEM_FILE_LAB","opened_fd":file_fd,"strace_lines":file_lines,"time_source":"strace -ttt realtime epoch timestamp and -T syscall duration","state_provenance":"FIXTURE_FILESYSTEM_STATE_READ_BY_HOST_AFTER_SANDBOX_EXIT"},"trace_sha256":hashlib.sha256(trace_bytes).hexdigest(),"trace_bytes":len(trace_bytes),"gdb_static_inspection":{"status":"PASS","target_executed":False,"output_sha256":hashlib.sha256(gdb.stdout).hexdigest(),"output_prefix":gdb.stdout.decode(errors="replace")[:12000]},"strace_execution":{"status":"PASS" if run.returncode==0 else "FAIL","target_executed":True,"scope":"CONTROLLED_STATIC_FILE_FIXTURE_ONLY"},"isolation":{"user_namespace":True,"mount_namespace":True,"pid_namespace":True,"network_namespace":True,"chroot_contains_only_fixture_and_temporary_data_directory":True,"fixture_is_static":True,"resource_limits":{"cpu_seconds":2,"address_space_bytes":536870912,"file_size_bytes":1048576,"open_files":32},"user_files_mounted":False,"windows_mount_visible_to_fixture":False,"os_sandbox":"USER_AND_PROCESS_NAMESPACES_PLUS_CHROOT; FIXTURE_ONLY"},"user_files_modified":False,"network_available_to_fixture":False},sort_keys=True,separators=(",",":")))'''


def qualify_wsl_gdb_strace_lab_profile() -> dict[str, Any]:
    profile=discover_wsl_linux_environment()
    if profile.get("status")!="PROFILE_CAPTURED": return {"status":"UNAVAILABLE","reason":"WSL_PROFILE_UNAVAILABLE"}
    required=("gcc","gdb","strace")
    if any(profile.get("tools",{}).get(name,{}).get("status")!="AVAILABLE" for name in required):
        return {"status":"UNAVAILABLE","reason":"GCC_GDB_OR_STRACE_MISSING",
            "available_tools":{name:profile.get("tools",{}).get(name,{}).get("status") for name in required}}
    result=_wsl_fixed_command(["--distribution",profile["distribution_entry"]["name"],
        "--exec","python3","-c",_WSL_GDB_STRACE_LAB_SCRIPT],timeout=45)
    if result.returncode: return {"status":"REFUSED","reason":_decode_wsl_text(result.stderr or result.stdout)[-1000:]}
    report=json.loads(result.stdout.decode("utf-8"))
    report.update({"platform_profile_id":profile.get("platform_profile_id"),
        "platform_claim":"WSL2_GUEST_NOT_NATIVE_LINUX_QUALIFICATION"})
    return report


_WSL_LLVM_PASS_QUALIFICATION_SCRIPT = r'''import hashlib,json,re,shutil,subprocess,sys
opt=shutil.which("opt")
if not opt: print(json.dumps({"status":"UNAVAILABLE","reason":"LLVM_OPT_MISSING"})); raise SystemExit(0)
env={"PATH":"/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin","HOME":"/tmp","TMPDIR":"/tmp","LC_ALL":"C","LANG":"C"}
listing=subprocess.run([opt,"--print-passes"],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,shell=False,timeout=8,check=False)
if listing.returncode: print(json.dumps({"status":"REFUSED","reason":listing.stderr.decode(errors="replace")[-500:]})); raise SystemExit(0)
names=list(dict.fromkeys(re.findall(r"^  ([a-z][a-z0-9-]{0,80})(?:<[^>\r\n]*>)?$",listing.stdout.decode(errors="replace"),re.M)))
excluded=re.compile(r"(?:crash|verifier-error|^print|^view|instrument|profile|coverage|^asan|^tsan|^msan|^dfsan|memprof|debugify|^emit|^write|^dump)")
candidates=[n for n in names if not excluded.search(n)][:64]
fixture="""define i32 @add(i32 %a, i32 %b) {\nentry:\n %sum = add i32 %a, %b\n ret i32 %sum\n}\ndefine i32 @count(i32 %n) {\nentry:\n br label %loop\nloop:\n %i = phi i32 [ 0, %entry ], [ %next, %loop ]\n %next = add i32 %i, 1\n %more = icmp slt i32 %next, %n\n br i1 %more, label %loop, label %done\ndone:\n ret i32 %next\n}\n"""
rows=[]
for name in candidates:
 try:
  p=subprocess.run([opt,"-passes="+name,"-S","-o","-","-"],input=fixture.encode(),stdin=None,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,shell=False,timeout=2,check=False)
  if p.returncode==0 and len(p.stdout)<=1000000 and re.search(rb"(?m)^\s*define\b",p.stdout):
   v=subprocess.run([opt,"-passes=verify","-disable-output","-"],input=p.stdout,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,shell=False,timeout=2,check=False)
   status="PROFILE_QUALIFIED_FOR_FIXED_IR_FIXTURE" if v.returncode==0 else "OUTPUT_VALIDATION_MISMATCH"
  else: status="REFUSED_OR_FIXTURE_NOT_APPLICABLE"
  rows.append({"pass":name,"status":status,"exit_code":p.returncode,"stderr_tail":p.stderr.decode(errors="replace")[-350:],"input_sha256":hashlib.sha256(fixture.encode()).hexdigest(),"output_sha256":hashlib.sha256(p.stdout).hexdigest() if p.stdout else None,"output_bytes":len(p.stdout),"verified_by_opt_verify":bool(p.returncode==0 and 'v' in locals() and v.returncode==0)})
 except subprocess.TimeoutExpired: rows.append({"pass":name,"status":"REFUSED_TIMEOUT"})
print(json.dumps({"status":"PROFILE_QUALIFICATION_COMPLETED","platform":"Ubuntu_WSL2_guest","platform_claim":"WSL2_GUEST_NOT_NATIVE_LINUX_QUALIFICATION","opt_version":subprocess.run([opt,"--version"],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env,shell=False,timeout=4).stdout.decode(errors="replace").splitlines()[0],"catalogue_pass_names_detected":len(names),"pass_profiles_tested":len(rows),"pass_profiles_qualified":sum(x["status"]=="PROFILE_QUALIFIED_FOR_FIXED_IR_FIXTURE" for x in rows),"excluded_for_side_effect_or_diagnostic_semantics":len(names)-len(candidates),"fixture_sha256":hashlib.sha256(fixture.encode()).hexdigest(),"fixture_program_executed":False,"linking_performed":False,"pass_results":rows},sort_keys=True,separators=(",",":")))'''


def qualify_wsl_llvm_pass_catalogue(*, max_passes: int = 64) -> dict[str, Any]:
    """Qualify a bounded sample of discovered LLVM pass names on one fixed IR fixture."""
    if type(max_passes) is not int or not 1 <= max_passes <= 64:
        raise TranslationCompositionError("LLVM_PASS_QUALIFICATION_LIMIT_INVALID")
    profile=discover_wsl_linux_environment()
    if profile.get("status")!="PROFILE_CAPTURED" or profile.get("tools",{}).get("opt",{}).get("status")!="AVAILABLE":
        return {"status":"UNAVAILABLE","reason":"WSL_LLVM_OPT_UNAVAILABLE"}
    script=_WSL_LLVM_PASS_QUALIFICATION_SCRIPT.replace('][:64]', f'][:{max_passes}]')
    result=_wsl_fixed_command(["--distribution",profile["distribution_entry"]["name"],
        "--exec","python3","-c",script],timeout=150)
    if result.returncode:
        return {"status":"REFUSED","reason":_decode_wsl_text(result.stderr or result.stdout)[-1200:]}
    report=json.loads(result.stdout.decode("utf-8"))
    report.update({"platform_profile_id":profile.get("platform_profile_id"),
        "engine":"LLVM_NATIVE_PASS_MANAGER","profile_scope":"FIXTURE_QUALIFIED_PASSES_ONLY"})
    return report


def qualify_wsl_pandoc_format_matrix() -> dict[str, Any]:
    """Exercise the compatible subset of native Pandoc readers and writers as a matrix."""
    profile=discover_wsl_linux_environment()
    if profile.get("status")!="PROFILE_CAPTURED" or profile.get("tools",{}).get("pandoc",{}).get("status")!="AVAILABLE":
        return {"status":"UNAVAILABLE","reason":"PANDOC_NOT_AVAILABLE"}
    fixtures={"markdown":"# Markdown Head {.markdown_only}\n",
        "commonmark":"# Commonmark Head {.commonmark_literal}\n",
        "html":"<h1 id=\"html_only\">HTML Head</h1>",
        "latex":r"\section{LaTeX Head}"}
    def marker_seen(ast: Any, reader: str) -> bool:
        blocks=ast.get("native_output",{}).get("blocks",[]) if type(ast) is dict else []
        if not blocks or type(blocks[0]) is not dict or blocks[0].get("t")!="Header": return False
        content=blocks[0].get("c")
        if type(content) is not list or len(content)!=3: return False
        attr=content[1]; inlines=content[2]
        inline_text="".join(x.get("c","") if x.get("t")=="Str" else " " if x.get("t")=="Space" else "" for x in inlines if type(x) is dict)
        if reader=="markdown": return type(attr) is list and "markdown_only" in attr[1]
        if reader=="commonmark": return type(attr) is list and not attr[1] and "{.commonmark_literal}" in inline_text
        if reader=="html": return type(attr) is list and attr[0]=="html_only"
        return inline_text.replace(" ","")=="LaTeXHead"
    rows=[]
    for reader,source in fixtures.items():
        context={"execution_scope":"LABORATORY","pandoc_reader":reader}
        try:
            reader_edge=_path("PANDOC_DOCUMENT_TEXT","PANDOC_AST",context=context)
            ast=reader_edge[0]["fn"](source,context)
            if ast.get("reader")!=reader or not marker_seen(ast,reader):
                raise TranslationCompositionError("PANDOC_READER_DISCRIMINATING_FIXTURE_MISMATCH")
        except Exception as exc:
            rows.extend({"reader":reader,"writer":writer,"status":"REFUSED_OR_UNAVAILABLE",
                **classify_transformation_failure(exc,phase="PANDOC_READER_DISCRIMINATING_FIXTURE")} for writer in ("html","markdown","latex"))
            continue
        for writer,target in (("html","HTML_TEXT"),("markdown","MARKDOWN_TEXT"),("latex","LATEX_TEXT")):
            try:
                result=compose_translation(source_format="PANDOC_DOCUMENT_TEXT",target_format=target,
                    source=source,source_ref="lab:pandoc-matrix:"+reader+":"+writer,
                    context={"execution_scope":"LABORATORY","pandoc_reader":reader,"pandoc_writer":writer})
                checked=verify_translation_composition(result)
                rows.append({"reader":reader,"writer":writer,"status":"PROFILE_QUALIFIED",
                    "engines":[x["engine"] for x in result["path"]],"source_sha256":result["source_sha256"],
                    "result_sha256":result["result_sha256"],"losses":result["information_loss"],
                    "envelope_status":checked["status"],"source_executed":False,
                    "reader_selection_verified":True,"reader_structural_marker":"DISCRIMINATING_FIXTURE_MATCHED",
                    "reader_receipt":ast.get("reader"),"writer_receipt":writer})
            except Exception as exc:
                rows.append({"reader":reader,"writer":writer,"status":"REFUSED_OR_UNAVAILABLE",
                    **classify_transformation_failure(exc,phase="PANDOC_READER_WRITER_MATRIX")})
    qualified=sum(row["status"]=="PROFILE_QUALIFIED" for row in rows)
    return {"status":"PROFILE_QUALIFICATION_COMPLETED" if qualified==len(rows) else "PARTIAL_PROFILE_QUALIFICATION",
        "platform":"Ubuntu_WSL2_guest","platform_profile_id":profile.get("platform_profile_id"),
        "readers_tested":sorted(fixtures),"writers_tested":["html","markdown","latex"],
        "profiles_tested":len(rows),"profiles_qualified":qualified,"profiles_refused_or_unavailable":len(rows)-qualified,
        "reader_writer_profiles":rows,"bytes_identity_claimed":False,"layout_identity_claimed":False}


def qualify_wsl_wabt_binaryen_family() -> dict[str, Any]:
    """Qualify representative WebAssembly structure classes through WABT and Binaryen."""
    profile=discover_wsl_linux_environment(); tools=profile.get("tools",{})
    needed=("wat2wasm","wasm2wat","wasm-validate","wasm-objdump","wasm-opt")
    if profile.get("status")!="PROFILE_CAPTURED" or any(tools.get(name,{}).get("status")!="AVAILABLE" for name in needed):
        return {"status":"UNAVAILABLE","reason":"WABT_OR_BINARYEN_TOOL_UNAVAILABLE"}
    fixtures={
        "arithmetic":'(module (func (export "add") (param i32 i32) (result i32) local.get 0 local.get 1 i32.add))\n',
        "control_if":'(module (func (export "select") (param i32) (result i32) local.get 0 if (result i32) i32.const 1 else i32.const 0 end))\n',
        "linear_memory":'(module (memory (export "memory") 1) (func (export "store") (param i32 i32) local.get 0 local.get 1 i32.store))\n',
        "mutable_global":'(module (global $g (mut i32) (i32.const 0)) (func (export "read") (result i32) global.get $g))\n',
    }
    rows=[]
    for label,wat in fixtures.items():
        for target in ("WASM_BINARY","WAT_TEXT","WASM_VALIDATION_REPORT","WASM_MODULE_DISASSEMBLY","WASM_OPTIMIZED_BINARY"):
            try:
                source_format="WAT_TEXT" if target=="WASM_BINARY" else "WASM_BINARY"
                source=wat if target=="WASM_BINARY" else None
                if source is None:
                    base=compose_translation(source_format="WAT_TEXT",target_format="WASM_BINARY",source=wat,
                        source_ref="lab:wasm-family-seed:"+label,context={"execution_scope":"LABORATORY"})
                    source=base["result"]
                result=compose_translation(source_format=source_format,target_format=target,source=source,
                    source_ref="lab:wasm-family:"+label+":"+target,context={"execution_scope":"LABORATORY"})
                checked=verify_translation_composition(result)
                rows.append({"module_class":label,"target":target,"status":"PROFILE_QUALIFIED",
                    "engines":[x["engine"] for x in result["path"]],"source_sha256":result["source_sha256"],
                    "result_sha256":result["result_sha256"],"losses":result["information_loss"],
                    "envelope_status":checked["status"],"module_instantiated":False,"code_executed":False})
            except Exception as exc:
                rows.append({"module_class":label,"target":target,"status":"REFUSED_OR_UNAVAILABLE",
                    **classify_transformation_failure(exc,phase="WABT_BINARYEN_PROFILE_MATRIX")})
        if platform.system()=="Windows" and shutil.which("node"):
            try:
                cross=compose_translation(source_format="WAT_TEXT",target_format="WINDOWS_NODE_WASM_VALIDATION",source=wat,
                    source_ref="lab:wasm-cross-platform:"+label,context={"execution_scope":"LABORATORY"})
                rows.append({"module_class":label,"target":"WINDOWS_NODE_WASM_VALIDATION","status":"PROFILE_QUALIFIED",
                    "engines":[x["engine"] for x in cross["path"]],"source_sha256":cross["source_sha256"],
                    "result_sha256":cross["result_sha256"],"module_instantiated":False,"code_executed":False})
            except Exception as exc:
                rows.append({"module_class":label,"target":"WINDOWS_NODE_WASM_VALIDATION","status":"REFUSED_OR_UNAVAILABLE",
                    **classify_transformation_failure(exc,phase="WASM_CROSS_PLATFORM_VALIDATION")})
    qualified=sum(row["status"]=="PROFILE_QUALIFIED" for row in rows)
    return {"status":"PROFILE_QUALIFICATION_COMPLETED" if qualified==len(rows) else "PARTIAL_PROFILE_QUALIFICATION",
        "platform":"Ubuntu_WSL2_guest_and_Windows_Node_when_available","platform_profile_id":profile.get("platform_profile_id"),
        "module_classes_tested":list(fixtures),"profiles_tested":len(rows),"profiles_qualified":qualified,
        "profiles_refused_or_unavailable":len(rows)-qualified,"profiles":rows,
        "module_instantiation_or_code_execution":False,"binary_byte_identity_claimed":False}


def qualify_wsl_mlir_dialect_corpus() -> dict[str, Any]:
    """Run native MLIR verification/canonicalization over a bounded cross-dialect corpus."""
    profile=discover_wsl_linux_environment(); tools=profile.get("tools",{})
    if profile.get("status")!="PROFILE_CAPTURED" or tools.get("mlir-opt-18",{}).get("status")!="AVAILABLE":
        return {"status":"UNAVAILABLE","reason":"MLIR_OPT_UNAVAILABLE"}
    dialect_output=discover_wsl_industrial_tool_catalogues().get("catalogues",{}).get("mlir_dialects",{}).get("output","")
    supported=set(re.findall(r"[a-z][a-z0-9_]*",dialect_output.split(":",1)[-1].splitlines()[0]))
    corpus={
        "arith_func":"module { func.func @add(%a: i32, %b: i32) -> i32 { %s = arith.addi %a, %b : i32 return %s : i32 } }",
        "scf_func":"module { func.func @branch(%c: i1) -> i32 { %r = scf.if %c -> (i32) { %a = arith.constant 1 : i32 scf.yield %a : i32 } else { %b = arith.constant 2 : i32 scf.yield %b : i32 } return %r : i32 } }",
        "memref_func":"module { func.func @load(%m: memref<4xi32>, %i: index) -> i32 { %v = memref.load %m[%i] : memref<4xi32> return %v : i32 } }",
        "tensor_func":"module { func.func @id(%t: tensor<4xi32>) -> tensor<4xi32> { return %t : tensor<4xi32> } }",
        "vector_func":"module { func.func @id(%v: vector<4xi32>) -> vector<4xi32> { return %v : vector<4xi32> } }",
        "llvm_dialect":"module { llvm.func @add(%a: i32, %b: i32) -> i32 { %s = llvm.add %a, %b : i32 llvm.return %s : i32 } }",
        "cf_func":"module { func.func @f(%x: i1) { cf.cond_br %x, ^bb1, ^bb2 ^bb1: func.return ^bb2: func.return } }",
        "math_func":"module { func.func @f(%x: f32) -> f32 { %v = math.sqrt %x : f32 return %v : f32 } }",
        "complex_func":"module { func.func @f(%a: f32, %b: f32) -> complex<f32> { %v = complex.create %a, %b : complex<f32> return %v : complex<f32> } }",
        "index_func":"module { func.func @f() -> index { %a = index.constant 2 %b = index.add %a, %a return %b : index } }",
        "affine_memref_func":"module { func.func @f(%m: memref<4xi32>) { affine.for %i = 0 to 4 { %v = affine.load %m[%i] : memref<4xi32> affine.store %v, %m[%i] : memref<4xi32> } func.return } }",
    }
    rows=[]
    for name,source in corpus.items():
        dialects=["arith","func"] if name=="arith_func" else ["scf","arith","func"] if name=="scf_func" else ["memref","func"] if name=="memref_func" else ["tensor","func"] if name=="tensor_func" else ["vector","func"] if name=="vector_func" else ["llvm"] if name=="llvm_dialect" else ["cf","func"] if name=="cf_func" else ["math","func"] if name=="math_func" else ["complex","func"] if name=="complex_func" else ["index","func"] if name=="index_func" else ["affine","memref","func"]
        if not set(dialects).issubset(supported):
            rows.append({"corpus":name,"dialects":dialects,"status":"UNAVAILABLE_DIALECT"});continue
        try:
            result=compose_translation(source_format="MLIR_TEXT",target_format="MLIR_CANONICALIZED_TEXT",source=source,
                source_ref="lab:mlir-dialect-corpus:"+name,context={"execution_scope":"LABORATORY"})
            verify_translation_composition(result)
            rows.append({"corpus":name,"dialects":dialects,"status":"PROFILE_QUALIFIED",
                "engine":result["path"][0]["engine"],"source_sha256":result["source_sha256"],
                "result_sha256":result["result_sha256"],"native_output_bytes":len(result["result"]["native_output"].encode())})
        except Exception as exc:
            rows.append({"corpus":name,"dialects":dialects,"status":"REFUSED_OR_UNAVAILABLE",
                **classify_transformation_failure(exc,phase="MLIR_DIALECT_CORPUS")})
    qualified=sum(row["status"]=="PROFILE_QUALIFIED" for row in rows)
    return {"status":"PROFILE_QUALIFICATION_COMPLETED" if qualified==len(rows) else "PARTIAL_PROFILE_QUALIFICATION",
        "platform":"Ubuntu_WSL2_guest","platform_profile_id":profile.get("platform_profile_id"),
        "dialects_discovered":len(supported),"dialects_qualified_in_corpus":sorted({d for row in rows if row["status"]=="PROFILE_QUALIFIED" for d in row["dialects"]}),
        "profiles_tested":len(rows),"profiles_qualified":qualified,"profiles_refused_or_unavailable":len(rows)-qualified,
        "profiles":rows,"dialect_names_not_semantic_equivalence":True}


def qualify_wsl_installed_transform_families() -> dict[str, Any]:
    """Qualify bounded, fixed industrial transformations actually installed in the WSL guest."""
    profile=discover_wsl_linux_environment()
    if profile.get("status")!="PROFILE_CAPTURED": return {"status":"UNAVAILABLE","reason":"WSL_PROFILE_UNAVAILABLE"}
    source="int add(int a, int b) { return a + b; }\n"
    wat='(module (func (export "add") (param i32 i32) (result i32) local.get 0 local.get 1 i32.add))\n'
    mlir='module { func.func @add(%a: i32, %b: i32) -> i32 { %zero = arith.constant 0 : i32 %sum = arith.addi %a, %zero : i32 return %sum : i32 } }\n'
    mlir_llvm='module { llvm.func @add(%a: i32, %b: i32) -> i32 { %0 = llvm.add %a, %b : i32 llvm.return %0 : i32 } }\n'
    evidence=[]
    def run(label,source_format,target_format,value,context=None):
        try:
            result=compose_translation(source_format=source_format,target_format=target_format,
                source=value,source_ref="lab:industrial-family:"+label,context=context or {})
            verified=verify_translation_composition(result)
            evidence.append({"profile":label,"status":"PROFILE_QUALIFIED",
                "source_format":source_format,"target_format":target_format,
                "engines":[edge["engine"] for edge in result["path"]],
                "source_sha256":result["source_sha256"],"result_sha256":result["result_sha256"],
                "losses":result["information_loss"],"verification":verified["status"],
                "execution_replayed_by_verifier":verified["execution_replayed"],
                "program_or_module_executed":False,"linked":False})
            return result
        except Exception as exc:
            evidence.append({"profile":label,"status":"REFUSED_OR_UNAVAILABLE",
                **classify_transformation_failure(exc,phase="INSTALLED_INDUSTRIAL_FAMILY_QUALIFICATION")})
            return None
    ctx={"execution_scope":"LABORATORY"}
    llvm=profile.get("tools",{})
    if llvm.get("clang",{}).get("status")=="AVAILABLE":
        run("LLVM_C_TO_AST","C_SOURCE","LLVM_CLANG_AST_JSON",source,ctx)
        ir=run("LLVM_C_TO_IR", "C_SOURCE","LLVM_IR_TEXT",source,ctx)
        bc=run("LLVM_C_TO_BITCODE","C_SOURCE","LLVM_BITCODE",source,ctx)
        optimized_ir=run("LLVM_C_TO_OPTIMIZED_IR_COMPOSED","C_SOURCE","LLVM_OPTIMIZED_IR_TEXT",source,ctx)
        run("LLVM_C_TO_ASSEMBLY","C_SOURCE","LLVM_ASSEMBLY",source,ctx)
        if ir:
            run("LLVM_TEXTUAL_OPERATIONS_TO_IR_TOKENS","LLVM_IR_TEXT","IR_OPERATIONAL_STRUCTURE",ir["result"],ctx)
            run("LLVM_IR_TO_BITCODE","LLVM_IR_TEXT","LLVM_BITCODE",ir["result"],ctx)
            run("LLVM_IR_TO_OPTIMIZED_IR_TO_BITCODE","LLVM_IR_TEXT","LLVM_BITCODE",ir["result"],ctx)
            run("LLVM_IR_TO_ASSEMBLY_TO_OBJECT","LLVM_IR_TEXT","LLVM_ELF_OBJECT",ir["result"],ctx)
            run("LLVM_WASM_OBJECT_TO_WABT_STRUCTURE","LLVM_IR_TEXT","WASM_OBJECT_DISASSEMBLY",ir["result"],ctx)
        if optimized_ir:
            run("LLVM_OPTIMIZED_IR_TO_BITCODE","LLVM_OPTIMIZED_IR_TEXT","LLVM_BITCODE",optimized_ir["result"],ctx)
            run("LLVM_OPTIMIZED_IR_TO_OBJECT","LLVM_OPTIMIZED_IR_TEXT","LLVM_ELF_OBJECT",optimized_ir["result"],ctx)
        if bc:
            optimized_bc=run("LLVM_BITCODE_TO_OPTIMIZED_BITCODE","LLVM_BITCODE","LLVM_OPTIMIZED_BITCODE",bc["result"],ctx)
            run("LLVM_BITCODE_TO_OPTIMIZED_IR","LLVM_BITCODE","LLVM_OPTIMIZED_IR_TEXT",bc["result"],ctx)
        obj=run("LLVM_C_TO_OBJECT","C_SOURCE","LLVM_ELF_OBJECT",source,ctx)
        if obj:
            run("LLVM_OBJECT_TO_SYMBOLS","LLVM_ELF_OBJECT","LLVM_OBJECT_SYMBOLS",obj["result"],ctx)
            run("LLVM_OBJECT_TO_DISASSEMBLY","LLVM_ELF_OBJECT","LLVM_OBJECT_DISASSEMBLY",obj["result"],ctx)
            run("LLVM_OBJECT_TO_METADATA","LLVM_ELF_OBJECT","LLVM_OBJECT_METADATA",obj["result"],ctx)
        if ir:
            assembly=run("LLVM_IR_TO_ASSEMBLY","LLVM_IR_TEXT","LLVM_ASSEMBLY",ir["result"],ctx)
            if assembly:
                asmobj=run("LLVM_ASSEMBLY_TO_OBJECT","LLVM_ASSEMBLY","LLVM_ELF_OBJECT",assembly["result"],ctx)
                if asmobj: run("LLVM_ASSEMBLY_OBJECT_TO_SYMBOLS","LLVM_ELF_OBJECT","LLVM_OBJECT_SYMBOLS",asmobj["result"],ctx)
    if llvm.get("mlir-opt-18",{}).get("status")=="AVAILABLE":
        run("MLIR_CANONICALIZE_ARITH_FUNC","MLIR_TEXT","MLIR_CANONICALIZED_TEXT",mlir,ctx)
        if llvm.get("mlir-translate-18",{}).get("status")=="AVAILABLE":
            run("MLIR_TO_LLVM_IR_TO_OPT_PIPELINE","MLIR_TEXT","LLVM_OPTIMIZED_IR_TEXT",mlir_llvm,ctx)
            run("MLIR_LOWERING_TO_LLVM_IR_TO_BITCODE","MLIR_TEXT","LLVM_BITCODE",mlir_llvm,ctx)
    if llvm.get("wasm2wat",{}).get("status")=="AVAILABLE":
        wasm=run("WAT_TO_WASM","WAT_TEXT","WASM_BINARY",wat,ctx)
        if wasm:
            run("WASM_TO_WAT_ROUNDTRIP","WASM_BINARY","WAT_TEXT",wasm["result"],ctx)
            run("WASM_TO_VALIDATION_REPORT","WASM_BINARY","WASM_VALIDATION_REPORT",wasm["result"],ctx)
            run("WASM_TO_BINARYEN_OPTIMIZED","WASM_BINARY","WASM_OPTIMIZED_BINARY",wasm["result"],ctx)
            if platform.system()=="Windows" and shutil.which("node"):
                run("WSL_WABT_TO_WINDOWS_NODE_VALIDATION","WAT_TEXT","WINDOWS_NODE_WASM_VALIDATION",wat,ctx)
    if llvm.get("pandoc",{}).get("status")=="AVAILABLE":
        markdown="# Translation fixture\n\nA paragraph.\n"
        run("PANDOC_MARKDOWN_TO_IR","PANDOC_DOCUMENT_TEXT","IR_VALUE",markdown,
            {"execution_scope":"LABORATORY","pandoc_reader":"markdown"})
        run("PANDOC_MARKDOWN_TO_HTML_DOM_IR","PANDOC_DOCUMENT_TEXT","HTML_DOM",markdown,
            {"execution_scope":"LABORATORY","pandoc_reader":"markdown","pandoc_writer":"html"})
    qualified=[x for x in evidence if x["status"]=="PROFILE_QUALIFIED"]
    expanded={
        "llvm_pass_catalogue":qualify_wsl_llvm_pass_catalogue(max_passes=64),
        "mlir_dialect_corpus":qualify_wsl_mlir_dialect_corpus(),
        "pandoc_reader_writer_matrix":qualify_wsl_pandoc_format_matrix(),
        "wabt_binaryen_module_corpus":qualify_wsl_wabt_binaryen_family(),
    }
    expanded_tested=sum(item.get("pass_profiles_tested",item.get("profiles_tested",0)) for item in expanded.values())
    expanded_qualified=sum(item.get("pass_profiles_qualified",item.get("profiles_qualified",0)) for item in expanded.values())
    expanded_complete=all(item.get("status")=="PROFILE_QUALIFICATION_COMPLETED"
        and item.get("profiles_tested",item.get("pass_profiles_tested",0))
        == item.get("profiles_qualified",item.get("pass_profiles_qualified",0)) for item in expanded.values())
    return {"status":"PROFILE_QUALIFICATION_COMPLETED" if evidence and len(qualified)==len(evidence) and expanded_complete
        else "PARTIAL_PROFILE_QUALIFICATION" if evidence else "NO_NEW_TOOL_FAMILIES_AVAILABLE",
        "platform_profile_id":profile.get("platform_profile_id"),
        "platform_claim":"WSL2_GUEST_NOT_NATIVE_LINUX_QUALIFICATION",
        "profiles_tested":len(evidence),"profiles_qualified":len(qualified),
        "profiles_refused_or_unavailable":len(evidence)-len(qualified),"profiles":evidence,
        "expanded_native_catalogue_qualification":expanded,
        "expanded_profiles_tested":expanded_tested,"expanded_profiles_qualified":expanded_qualified,
        "expanded_profiles_refused_or_unavailable":expanded_tested-expanded_qualified,
        "tool_catalogues":discover_wsl_industrial_tool_catalogues(),
        "programs_or_modules_executed":False,"linking_performed":False,
        "limitations":["Transformation-envelope verification does not replay the native tool",
            "LLVM/MLIR outputs are native structures stored as data; no semantic mapping into historical IR is claimed",
            "WASM modules are validated/transformed but never instantiated or executed",
            "WSL2 guest profiles do not qualify native Linux"]}


def qualify_industrial_profiles() -> dict[str, Any]:
    """Run bounded family-profile qualification; no arbitrary commands or user files."""
    refresh_wsl_linux_environment()
    pillow = qualify_pillow_family_profiles()
    ffmpeg_audio = qualify_ffmpeg_wav_ogg_profile()
    ffmpeg_image = qualify_ffmpeg_image_roundtrip_profile()
    pillow_alpha = qualify_pillow_alpha_composition_profile()
    multiplatform = qualify_multiplatform_industrial_profiles()
    native_catalogues = discover_wsl_industrial_tool_catalogues()
    system_trace = qualify_wsl_gdb_strace_lab_profile()
    installed_families = qualify_wsl_installed_transform_families()
    decoder_qualified = pillow.get("counts", {}).get("decoder_profiles_qualified", 0)
    encoder_qualified = pillow.get("counts", {}).get("encoder_profiles_qualified", 0)
    decoder_tested = pillow.get("counts", {}).get("decoder_profiles_tested", 0)
    encoder_tested = pillow.get("counts", {}).get("encoder_profiles_tested", 0)
    families = [{"family": "PILLOW", **pillow}, {"family": "FFMPEG_AUDIO", **ffmpeg_audio},
                {"family": "FFMPEG_IMAGE", **ffmpeg_image},
                {"family": "PILLOW_ALPHA_COMPOSITION", **pillow_alpha},
                {"family": "WINDOWS_UBUNTU_WSL2_GCC_BINUTILS_IR", **multiplatform},
                {"family": "WSL_LLVM_MLIR_WABT_PANDOC", **installed_families},
                {"family": "WSL_GDB_STRACE_FIXED_LAB_SANDBOX", **system_trace}]
    multiplatform_counts = multiplatform.get("counts", {})
    native_new_profile_count=(installed_families.get("profiles_tested",0)
        + installed_families.get("expanded_profiles_tested",0))
    native_new_qualified_count=(installed_families.get("profiles_qualified",0)
        + installed_families.get("expanded_profiles_qualified",0))
    campaign_complete=(multiplatform.get("status")=="PROFILE_QUALIFICATION_COMPLETED"
        and native_new_profile_count==native_new_qualified_count
        and system_trace.get("status")=="PROFILE_QUALIFIED")
    return {"schema": "P1_INDUSTRIAL_FAMILY_PROFILE_QUALIFICATION_CANDIDATE_V1",
            "status": "PROFILE_QUALIFICATION_COMPLETED" if campaign_complete else "PARTIAL_PROFILE_QUALIFICATION",
            "families": families,
            "native_tool_catalogues": native_catalogues,
            "wsl_gdb_strace_lab_profile": system_trace,
            "counts": {"decoder_profiles_tested": decoder_tested,
                       "decoder_profiles_qualified": decoder_qualified,
                       "encoder_profiles_tested": encoder_tested,
                       "encoder_profiles_qualified": encoder_qualified,
                       "pillow_profiles_tested": decoder_tested + encoder_tested,
                       "pillow_profiles_qualified": decoder_qualified + encoder_qualified,
                       "pillow_fixture_unavailable": pillow.get("counts", {}).get("fixture_unavailable", 0),
                       "ffmpeg_audio_profile_qualified": int(ffmpeg_audio.get("status") == "PROFILE_QUALIFIED"),
                       "ffmpeg_image_roundtrip_profile_qualified": int(ffmpeg_image.get("status") == "PROFILE_QUALIFIED"),
                       "pillow_alpha_composition_profile_qualified": int(pillow_alpha.get("status") == "PROFILE_QUALIFIED"),
                       "windows_compiler_profiles_qualified": multiplatform_counts.get("windows_compiler_profiles_qualified", 0),
                       "linux_wsl_compiler_profiles_qualified": multiplatform_counts.get("linux_compiler_profiles_qualified", 0),
                       "cross_platform_compositions_qualified": multiplatform_counts.get("cross_platform_compositions_qualified", 0),
                       "multiplatform_profiles_tested": multiplatform_counts.get("profiles_tested", 0),
                       "multiplatform_profiles_qualified": multiplatform_counts.get("profiles_qualified", 0),
                       "installed_industrial_profiles_tested": installed_families.get("profiles_tested",0),
                       "installed_industrial_profiles_qualified": installed_families.get("profiles_qualified",0),
                       "native_tool_family_profiles_tested": native_new_profile_count,
                       "native_tool_family_profiles_qualified": native_new_qualified_count,
                       "native_tool_family_profiles_refused_or_unavailable": native_new_profile_count-native_new_qualified_count,
                       "llvm_pass_profiles_tested": installed_families.get("expanded_native_catalogue_qualification",{}).get("llvm_pass_catalogue",{}).get("pass_profiles_tested",0),
                       "llvm_pass_profiles_qualified": installed_families.get("expanded_native_catalogue_qualification",{}).get("llvm_pass_catalogue",{}).get("pass_profiles_qualified",0),
                       "mlir_dialect_corpus_profiles_qualified": installed_families.get("expanded_native_catalogue_qualification",{}).get("mlir_dialect_corpus",{}).get("profiles_qualified",0),
                       "pandoc_matrix_profiles_qualified": installed_families.get("expanded_native_catalogue_qualification",{}).get("pandoc_reader_writer_matrix",{}).get("profiles_qualified",0),
                       "wabt_binaryen_profiles_qualified": installed_families.get("expanded_native_catalogue_qualification",{}).get("wabt_binaryen_module_corpus",{}).get("profiles_qualified",0),
                       "wsl_gdb_strace_lab_qualified": int(system_trace.get("status")=="PROFILE_QUALIFIED")},
            "authority": {"decision_authority": "KX108_ONLY", "allowed_to_act": False,
                          "execution_authorized": False},
            "native_tool_catalogues": native_catalogues,
            "wsl_gdb_strace_lab_profile": system_trace,
            "installed_transform_families": installed_families,
            "external_files_modified": False, "network_used": False,
            "limitations": ["Pillow source/target Cartesian pairs are not all qualified",
                            "Only fixed FFmpeg WAV-to-OGG and PNG/WEBP profiles are exercised",
                            "Ubuntu WSL2 results do not qualify native Linux; macOS/Android/iOS are not detected or qualified",
                            "Profile qualification does not establish safety for arbitrary content"]}


def discover_industrial_capabilities(*, include_catalogues: bool = True,
                                    include_platforms: bool = True) -> dict[str, Any]:
    """Refresh local engine discovery; presence never implies authorization or qualification."""
    modules = {}
    for distribution, (module, family) in _PYTHON_MODULES.items():
        available = importlib.util.find_spec(module) is not None
        try:
            version = importlib.metadata.version(distribution) if available else None
        except importlib.metadata.PackageNotFoundError:
            version = "AVAILABLE_VERSION_UNKNOWN" if available else None
        modules[distribution] = {
            "module": module, "family": family,
            "status": "AVAILABLE" if available else "NOT_INSTALLED",
            "version": version,
            "connected": distribution in {"Pillow", "pandas", "pyarrow", "python-docx", "pypdf", "lxml"},
            "qualification": "MUST_BE_TESTED_PER_TRANSFORMATION",
        }
    tools = {}
    for name in _DISCOVERABLE_TOOLS:
        executable = shutil.which(name)
        tools[name] = {"status": "DETECTED" if executable else "NOT_INSTALLED",
                       "path": executable, "family": _TOOL_FAMILIES.get(name),
                       "connected": False,
                       "qualification": "NOT_QUALIFIED_BY_DISCOVERY"}
        args = _SAFE_TOOL_PROBES.get(name)
        if executable and args:
            tools[name]["read_only_probe"] = _read_only_tool_probe(executable, args)
    image_open, image_save, image_version = _image_formats()
    catalogues = {"pillow": {"version": image_version,
                              "open_formats": sorted(image_open),
                              "save_formats": sorted(image_save),
                              "dynamic_pair_routes_available": len(image_open) * len(image_save),
                              "pairs_qualified": 0}}
    ffmpeg = tools.get("ffmpeg", {})
    if include_catalogues and ffmpeg.get("path"):
        # Fixed introspection flags only; no command is synthesized from catalog output.
        media = {kind: _ffmpeg_discovery_catalog(ffmpeg["path"], kind)
                 for kind in ("formats", "muxers", "demuxers", "codecs", "encoders", "decoders", "filters")}
        catalogues["ffmpeg"] = {**media,
                                 "conversion_edges_connected": 1 + len(_ffmpeg_image_edges()),
                                 "conversion_profiles": ["WAV_PCM_TO_OGG_VORBIS_FIXED_LAB_RECIPE",
                                     "PNG_TO_LOSSLESS_WEBP_AND_REVERSE_FIXED_LAB_RECIPES"],
                                 "status": "CONNECTED_FIXED_PROFILE_UNQUALIFIED_UNTIL_REPLAY"}
    wsl_profile = discover_wsl_linux_environment() if include_platforms else {
        "status": "NOT_QUERIED", "platform_claim": "NOT_QUALIFIED"}
    if include_catalogues and wsl_profile.get("status") == "PROFILE_CAPTURED":
        catalogues["wsl_industrial_toolchains"] = discover_wsl_industrial_tool_catalogues()
    platform_environments = {
        "windows_host": {"status": "PROFILE_CAPTURED" if platform.system() == "Windows" else "NOT_CURRENT_HOST",
            "system": platform.system(), "release": platform.release(), "machine": platform.machine(),
            "python": platform.python_version(), "profile_id": _sha({"system": platform.system(),
                "release": platform.release(), "machine": platform.machine(),
                "python": platform.python_version(), "modules": modules, "tools": tools})},
        "linux_wsl": wsl_profile,
        "macos": {"status": "NOT_DETECTED_OR_QUALIFIED", "claim": "FUTURE_EXTENSION_ONLY"},
        "android": {"status": "NOT_DETECTED_OR_QUALIFIED", "claim": "FUTURE_EXTENSION_ONLY"},
        "ios": {"status": "NOT_DETECTED_OR_QUALIFIED", "claim": "FUTURE_EXTENSION_ONLY"},
    }
    edges = discover_transformation_edges()
    windows_available = sorted(name for name, row in tools.items() if row.get("status") == "DETECTED")
    linux_tools = wsl_profile.get("tools", {}) if wsl_profile.get("status") == "PROFILE_CAPTURED" else {}
    linux_available = sorted(name for name, row in linux_tools.items() if row.get("status") == "AVAILABLE")
    windows_names, linux_names = set(windows_available), set(linux_available)
    edge_platform_counts = {
        "WSL2_LINUX_PROFILED": sum(str(edge.get("platform_profile_id", "")).startswith("P1_")
            and edge.get("engine", "").startswith(("WSL2_",)) for edge in edges),
        "SHARED_IR_OR_HOST_LOCAL": sum(edge.get("engine", "").startswith(("HISTORICAL_IR_", "WINDOWS_"))
            or edge.get("engine", "").startswith("CPYTHON_") for edge in edges),
    }
    platform_comparison = {
        "windows_host_tools_available": windows_available,
        "wsl_linux_tools_available": linux_available,
        "tool_names_available_in_both": sorted(windows_names & linux_names),
        "windows_only_tool_names": sorted(windows_names - linux_names),
        "wsl_only_tool_names": sorted(linux_names - windows_names),
        "transformation_edges_by_platform": edge_platform_counts,
        "cross_platform_routes": [
            {"route": "WINDOWS_ENVIRONMENT_QUERY -> IR_VALUE -> LINUX_JSON_TEXT",
             "status": "DECLARED_NOT_YET_REPLAYED"},
            {"route": "LINUX_ENVIRONMENT_QUERY -> IR_VALUE -> WINDOWS_JSON_TEXT",
             "status": "DECLARED_NOT_YET_REPLAYED"},
            {"route": "WINDOWS_SOURCE_TEXT -> WSL2_GCC_OR_PYTHON_AST -> IR_VALUE",
             "status": "DECLARED_NOT_YET_REPLAYED"},
        ],
        "native_linux_claim": "NOT_CLAIMED; UBUNTU_WSL2_GUEST_ONLY",
        "future_platforms": {name: "NOT_DETECTED_OR_QUALIFIED"
            for name in ("macOS", "Android", "iOS")},
    }
    return {"schema": "P1_INDUSTRIAL_TRANSFORMATION_DISCOVERY_CANDIDATE_V1",
            "discovery_time_basis": "CALL_TIME_REFRESH",
            "python_engines": modules, "system_engines": tools,
            "engine_catalogues": catalogues, "platform_environments": platform_environments,
            "platform_comparison": platform_comparison,
            "transformation_catalogue":{"static_family_adapters": len(EDGES),
                                        "discovered_dynamic_edges": len(edges)-len(EDGES),
                                        "available_edges_not_qualified_by_presence": True},
            "status_vocabulary": ["DETECTED", "AVAILABLE", "CONNECTED",
                                  "DEMONSTRATED", "QUALIFIED"],
            "detected_does_not_imply": ["safe_to_execute", "qualified", "authorized"],
            "command_execution_policy": "ONLY_FIXED_READ_ONLY_VERSION_OR_CATALOGUE_PROBES",
            "authority": {"decision_authority": "KX108_ONLY", "allowed_to_act": False,
                          "execution_authorized": False}}


def discover_transformation_edges() -> tuple[dict[str, Any], ...]:
    """Combine static adapters, Pillow family routes and one fixed FFmpeg lab recipe."""
    edges = tuple(EDGES) + tuple(_image_dynamic_edges()) + tuple(_image_intermediate_edges())
    if shutil.which("ffmpeg"):
        edges += (_ffmpeg_wav_ogg_edge(),) + _ffmpeg_image_edges()
    edges += _linux_platform_edges()
    edges += _local_llvm_operation_projection_edges()
    edges += _verified_ir_trace_projection_edges()
    edges += _windows_compiler_edges()
    edges += _windows_wasm_edges()
    return edges


def describe_transformation_catalogue() -> dict[str, Any]:
    """Return current discovered family routes and their contracts/provenance."""
    descriptors = []
    for edge in discover_transformation_edges():
        version = edge.get("engine_version")
        if version is None:
            engine = edge["engine"]
            dist = {"PANDAS_READ_CSV": "pandas", "PANDAS_OPENPYXL_READER": "pandas",
                    "PYTHON_DOCX_READER": "python-docx", "PYPDF_TEXT_EXTRACTION": "pypdf",
                    "PYARROW_IPC_READER": "pyarrow", "PYARROW_IPC_WRITER": "pyarrow",
                    "LXML_HTML_PARSER": "lxml", "LXML_HTML_STRUCTURAL_SERIALIZER": "lxml"}.get(engine)
            try:
                version = importlib.metadata.version(dist) if dist else "STDLIB_OR_CONTRACT_VERSIONED"
            except importlib.metadata.PackageNotFoundError:
                version = "UNKNOWN"
        package_by_engine = {"PANDAS_READ_CSV": "pandas", "PANDAS_OPENPYXL_READER": "pandas",
            "PYTHON_DOCX_READER": "python-docx", "PYPDF_TEXT_EXTRACTION": "pypdf",
            "PYARROW_IPC_READER": "pyarrow", "PYARROW_IPC_WRITER": "pyarrow",
            "LXML_HTML_PARSER": "lxml", "LXML_HTML_STRUCTURAL_SERIALIZER": "lxml",
            "PILLOW_IMAGE_OPEN_SAVE": "Pillow", "PILLOW_IMAGE_DECODER": "Pillow",
            "PILLOW_IMAGE_ENCODER": "Pillow", "PILLOW_ALPHA_COMPOSITOR": "Pillow",
            "PILLOW_RGB_MODE_CONVERTER": "Pillow", "FFMPEG_FIXED_PCM_TO_VORBIS_LAB_PROFILE": "ffmpeg"}
        package = package_by_engine.get(edge["engine"])
        available = True
        if package in _PYTHON_MODULES:
            module = _PYTHON_MODULES[package][0]
            available = importlib.util.find_spec(module) is not None
        elif package == "ffmpeg":
            available = shutil.which("ffmpeg") is not None
        qualification_status = edge.get("qualification", "NOT_QUALIFIED_PER_PROFILE")
        record = {
            "producer": edge.get("producer", edge["engine"]),
            "engine": edge["engine"], "engine_version": version,
            "source": edge["source"], "target": edge["target"],
            "input_contract": _edge_contract(edge, "input"),
            "output_contract": _edge_contract(edge, "output"),
            "preconditions": edge.get("preconditions", ["ADAPTER_INPUT_VALIDATION_REQUIRED"]),
            "constraints": edge.get("constraints", ["RUNTIME_LIMITS_APPLY"]),
            "potential_effects": edge.get("effects", "IN_MEMORY_TRANSFORMATION"),
            "reversibility": edge.get("inverse", "NOT_ASSESSED"),
            "losses": list(edge.get("loss", [])),
            "provenance": edge.get("provenance", "P1_CANDIDATE_ADAPTER_DECLARATION"),
            "qualification": qualification_status,
            "discovery_status": "DETECTED" if package and available else "DECLARED_LOCAL_ADAPTER",
            "declared": True,
            "availability_status": "AVAILABLE" if available else "UNSUPPORTED",
            "connection_status": ("NOT_CONNECTED_DEPENDENCY_UNAVAILABLE" if not available else
                "CONNECTED_FIXED_PROFILE" if edge["engine"].startswith("FFMPEG_") else "CONNECTED_ADAPTER"),
            "test_status": "NOT_DERIVED_FROM_DISCOVERY",
            "demonstration_status": "NOT_DERIVED_FROM_DISCOVERY",
        }
        record["identity"] = _sha(record)
        descriptors.append(record)
    unique_engines = sorted({item["engine"] for item in descriptors})
    detected_engines = sorted({item["engine"] for item in descriptors
                               if item["discovery_status"] == "DETECTED"})
    available_engines = sorted({item["engine"] for item in descriptors
                                if item["availability_status"] == "AVAILABLE"})
    connected_engines = sorted({item["engine"] for item in descriptors
                                if item["connection_status"].startswith("CONNECTED")})
    return {"schema": "P1_TRANSFORMATION_CATALOGUE_SNAPSHOT_CANDIDATE_V1",
            "refresh": "CALL_TIME", "records": descriptors,
            "engine_summary": {"engines_detected": detected_engines,
                               "engines_available": available_engines,
                               "engines_connected": connected_engines},
            "counts": {"unique_engines_declared": len(unique_engines),
                       "unique_engines_detected": len(detected_engines),
                       "unique_engines_available": len(available_engines),
                       "unique_engines_connected": len(connected_engines),
                       "transformation_records_available": sum(item["availability_status"] == "AVAILABLE" for item in descriptors),
                       "connected_family_adapters": len(EDGES),
                       "discovered_image_format_pairs": sum(item["engine"] == "PILLOW_IMAGE_OPEN_SAVE" for item in descriptors),
                       "image_intermediate_edges": sum(item["engine"] in {"PILLOW_IMAGE_DECODER", "PILLOW_IMAGE_ENCODER",
                                                                            "PILLOW_ALPHA_COMPOSITOR", "PILLOW_RGB_MODE_CONVERTER"}
                                                        for item in descriptors),
                       "ffmpeg_fixed_profiles": sum(item["engine"].startswith("FFMPEG_FIXED_")
                                                    for item in descriptors),
                       "tested_in_snapshot": 0, "profile_qualified_in_snapshot": 0,
                       "qualified_by_discovery": 0},
            "authenticity": "LOCAL_REGISTRY_INTROSPECTION_NOT_INDEPENDENTLY_ATTESTED",
            "execution_authorized": False}


_PYTHON_TYPES = {
    "PYTHON_SOURCE": "str", "PYTHON_AST": "object", "PYTHON_BYTECODE": "object",
    "HTML_TEXT": "str", "HTML_DOM": "object", "JSON_TEXT": "str",
    "JSON_VALUE": "json-value", "IR_VALUE": "object", "OPENAPI_DOCUMENT": "object-or-str",
    "OPENAPI_OPERATIONS": "object", "SQL_SELECT": "str", "SQLITE_QUERY_PLAN": "object",
    "CSV_BYTES": "bytes-or-str", "XLSX_BYTES": "bytes", "TABULAR_DATA": "object",
    "ARROW_IPC_BYTES": "bytes",
    "DOCX_BYTES": "bytes", "DOCX_STRUCTURE": "object", "PDF_BYTES": "bytes",
    "PDF_TEXT_STRUCTURE": "object",
}
_REPRESENTATION_SCHEMAS = {
    "PYTHON_AST": "CPYTHON_AST_DUMP_AND_SOURCE_SPANS_CANDIDATE_V1",
    "PYTHON_BYTECODE": "CPYTHON_DISASSEMBLED_INSTRUCTIONS_CANDIDATE_V1",
    "HTML_DOM": "P1_HTML_DOM_STRUCTURE_CANDIDATE_V1",
    "IR_VALUE": "OBSIDIA_IR_L2_STRUCTURAL_V1",
    "OPENAPI_OPERATIONS": "P1_OPENAPI_DECLARED_OPERATIONS_CANDIDATE_V1",
    "SQLITE_QUERY_PLAN": "SQLITE_EXPLAIN_QUERY_PLAN_OUTPUT_V1",
    "TABULAR_DATA": "P1_TABULAR_DATA_CANDIDATE_V1",
    "DOCX_STRUCTURE": "P1_DOCX_BLOCK_STRUCTURE_CANDIDATE_V1",
    "PDF_TEXT_STRUCTURE": "P1_PDF_EXTRACTED_TEXT_CANDIDATE_V1",
    "ARROW_IPC_BYTES": "ARROW_IPC_STREAM_OR_FILE_CANDIDATE_V1",
}


def _edge_contract(edge: dict[str, Any], side: str) -> dict[str, Any]:
    supplied = edge.get(side + "_contract")
    if type(supplied) is dict:
        return supplied
    fmt = edge["source"] if side == "input" else edge["target"]
    if fmt.startswith("IMAGE_BYTES:"):
        return {"representation": fmt, "python_type": "bytes", "format": fmt.split(":", 1)[1],
                "contract_status": "PILLOW_FORMAT_REGISTRY_CANDIDATE"}
    return {"representation": fmt, "python_type": _PYTHON_TYPES.get(fmt, "object"),
            "schema_id": _REPRESENTATION_SCHEMAS.get(fmt, fmt + "_CONTRACT_CANDIDATE_V1"),
            "contract_status": "LOCAL_ADAPTER_CANDIDATE"}


def _contracts_compatible(output_contract: dict[str, Any],
                          input_contract: dict[str, Any],
                          known_properties: set[str] | frozenset[str] | None = None) -> bool:
    keys = ("representation", "python_type", "format", "schema_id")
    if any(output_contract.get(key) != input_contract.get(key) for key in keys
           if key in output_contract or key in input_contract):
        return False
    output_limit = output_contract.get("max_bytes")
    input_limit = input_contract.get("max_bytes")
    if type(output_limit) is int and type(input_limit) is int and output_limit > input_limit:
        return False
    output_properties = output_contract.get("properties", [])
    required_properties = input_contract.get("requires_properties", [])
    output_constraints = output_contract.get("satisfies_constraints", [])
    required_constraints = input_contract.get("requires_constraints", [])
    if any(type(items) is not list or any(type(item) is not str for item in items)
           for items in (output_properties, required_properties, output_constraints, required_constraints)):
        return False
    available_properties = set(output_properties) | set(known_properties or ())
    if not set(required_properties).issubset(available_properties):
        return False
    if not set(required_constraints).issubset(set(output_constraints)):
        return False
    return True


def _image_initial_properties(source_format: str, source: Any) -> set[str]:
    if not source_format.startswith("IMAGE_BYTES:") or type(source) is not bytes:
        return set()
    try:
        from PIL import Image
        with Image.open(BytesIO(source)) as image:
            alpha = image.mode in {"RGBA", "LA", "PA"} or "transparency" in image.info
            properties = {"image_decoded_profile_available"}
            if alpha:
                properties.add("image_has_alpha")
            else:
                properties.add("image_opaque")
            if image.mode in {"RGB", "L", "CMYK", "YCbCr"} and not alpha:
                properties.add("jpeg_compatible")
            return properties
    except Exception:
        return set()


def _engine_version(engine: str, declared_version: Any = None) -> str:
    if declared_version is not None:
        return str(declared_version)
    distributions = {"PANDAS_READ_CSV": "pandas", "PANDAS_OPENPYXL_READER": "pandas",
                     "PYTHON_DOCX_READER": "python-docx", "PYPDF_TEXT_EXTRACTION": "pypdf",
                     "PYARROW_IPC_READER": "pyarrow", "PYARROW_IPC_WRITER": "pyarrow",
                     "LXML_HTML_PARSER": "lxml", "LXML_HTML_STRUCTURAL_SERIALIZER": "lxml",
                     "CPYTHON_AST": "Python", "CPYTHON_COMPILE_DIS": "Python",
                     "SQLITE_EXPLAIN_QUERY_PLAN": "SQLite"}
    distribution = distributions.get(engine)
    if distribution == "Python":
        return platform.python_version()
    if distribution == "SQLite":
        return sqlite3.sqlite_version
    if distribution:
        try:
            return importlib.metadata.version(distribution)
        except importlib.metadata.PackageNotFoundError:
            return "UNKNOWN"
    return "CONTRACT_DEFINED_OR_STDLIB"


def _transformation_identity(edge: dict[str, Any], context: dict[str, Any] | None = None) -> str:
    context = context or {}
    source = edge.get("source", edge.get("source_format"))
    target = edge.get("target", edge.get("target_format"))
    identity_fields = {
        "source": source, "target": target,
        "producer": edge.get("producer", edge.get("engine")),
        "engine": edge.get("engine"),
        "engine_version": _engine_version(edge.get("engine", "UNKNOWN"), edge.get("engine_version")),
        "platform_profile_id": edge.get("platform_profile_id", "CURRENT_PROCESS_PLATFORM"),
        "input_contract": _edge_contract(edge, "input"),
        "output_contract": _edge_contract(edge, "output"),
        "profile_id": edge.get("profile_id"), "profile": edge.get("profile", edge.get("data_profile")),
        "constraints": edge.get("constraints", ["LOCAL_READ_ONLY_OR_IN_MEMORY_BOUNDARY"]),
        "preconditions": edge.get("preconditions", ["INPUT_CONTRACT_ACCEPTED_BY_ADAPTER"]),
        "requires_properties": edge.get("requires_properties", edge.get("required_profile_properties", [])),
        "adds_properties": edge.get("adds_properties", edge.get("adds_profile_properties", [])),
        "removes_properties": edge.get("removes_properties", edge.get("removes_profile_properties", [])),
        "required_context": edge.get("required_context", {}),
        "loss": edge.get("loss", edge.get("information_loss", [])),
        "requires_approved_losses": edge.get("requires_approved_losses", []),
        "profile_context": {key: context[key] for key in (
            "data_profile", "profile_id", "image_alpha_policy", "image_background_rgb",
            "execution_scope", "allow_losses", "llvm_passes") if key in context},
    }
    return _sha(identity_fields)


def _edge_context_matches(edge: dict[str, Any], context: dict[str, Any],
                          profile_properties: set[str] | frozenset[str] | None = None) -> bool:
    allowlist = context.get("engine_allowlist")
    if allowlist is not None and (type(allowlist) is not list or any(type(x) is not str for x in allowlist)
                                  or edge.get("engine") not in allowlist):
        return False
    excluded = context.get("exclude_engines", [])
    if type(excluded) is not list or any(type(x) is not str for x in excluded):
        return False
    if edge.get("engine") in excluded:
        return False
    excluded_edges = context.get("exclude_edge_identities", [])
    if (type(excluded_edges) is not list
            or any(type(identity) is not str for identity in excluded_edges)):
        return False
    if _transformation_identity(edge, context) in excluded_edges:
        return False
    requirements = edge.get("required_context", {})
    if any(context.get(key) != value for key, value in requirements.items()):
        return False
    approved = context.get("allow_losses", [])
    if type(approved) is not list or any(type(loss) is not str for loss in approved):
        return False
    return all(loss in approved for loss in edge.get("requires_approved_losses", []))


def _edge_report(edge: dict[str, Any], value: Any, output: Any,
                 context: dict[str, Any] | None = None) -> dict[str, Any]:
    engine = edge["engine"]
    version = edge.get("engine_version")
    version = _engine_version(engine, version)
    report = {
        "source_format": edge["source"], "target_format": edge["target"],
        "producer": edge.get("producer", engine), "engine": engine,
        "engine_version": version,
        "platform_profile_id": edge.get("platform_profile_id", "CURRENT_PROCESS_PLATFORM"),
        "profile_id": edge.get("profile_id"), "data_profile": edge.get("profile"),
        "profile_context": {key: (context or {})[key] for key in (
            "data_profile", "profile_id", "image_alpha_policy", "image_background_rgb",
            "execution_scope", "allow_losses") if key in (context or {})},
        "constraints": edge.get("constraints", []),
        "required_context": dict(edge.get("required_context", {})),
        "required_profile_properties": list(edge.get("requires_properties", [])),
        "adds_profile_properties": list(edge.get("adds_properties", [])),
        "removes_profile_properties": list(edge.get("removes_properties", [])),
        "requires_approved_losses": list(edge.get("requires_approved_losses", [])),
        "input_contract": _edge_contract(edge, "input"),
        "output_contract": _edge_contract(edge, "output"),
        "input_sha256": _sha(value), "output_sha256": _sha(output),
        "preconditions": edge.get("preconditions", ["INPUT_CONTRACT_ACCEPTED_BY_ADAPTER"]),
        "constraints": edge.get("constraints", ["LOCAL_READ_ONLY_OR_IN_MEMORY_BOUNDARY"]),
        "potential_effects": edge.get("effects", "IN_MEMORY_REPRESENTATION_TRANSFORM"),
        "reversibility": edge.get("inverse", "NOT_ASSESSED"),
        "information_loss": list(edge.get("loss", [])),
        "provenance": edge.get("provenance", "LOCAL_ADAPTER_DECLARATION"),
        "qualification": edge.get("qualification", "NOT_QUALIFIED_BY_DISCOVERY"),
        "discovery": "DETECTED_FROM_LOCAL_ENGINE_REGISTRY",
        "declared": True,
        "availability": "AVAILABLE_IN_CURRENT_PROCESS",
        "connected": True, "demonstration": "NOT_DERIVED_FROM_DISCOVERY",
    }
    report["identity"] = _sha({key: value for key, value in report.items()
                               if key not in {"input_sha256", "output_sha256"}})
    report["edge_identity"] = _transformation_identity(report, report["profile_context"])
    return report


def select_transformation_path(source: str, target: str,
                               edges: tuple[dict[str, Any], ...] | list[dict[str, Any]] | None = None,
                               *, context: dict[str, Any] | None = None,
                               initial_properties: set[str] | frozenset[str] | None = None
                               ) -> list[dict[str, Any]]:
    if source == target:
        raise TranslationCompositionError("NO_OP_IS_NOT_A_TRANSLATION")
    edges = discover_transformation_edges() if edges is None else tuple(edges)
    ctx = context or {}
    initial = frozenset(initial_properties or ())
    frontier: list[tuple[tuple[int, int, int], int, str, dict[str, Any] | None,
                         frozenset[str], list[dict[str, Any]]]] = []
    heapq.heappush(frontier, ((0, 0, 0), 0, source, None, initial, []))
    best: dict[tuple[str, str, frozenset[str]], tuple[int, int, int]] = {
        (source, "<source-contract>", initial): (0, 0, 0)}
    serial = 1
    while frontier:
        cost, _, fmt, current_contract, properties, path = heapq.heappop(frontier)
        state = (fmt, _sha(current_contract) if current_contract is not None else "<source-contract>", properties)
        if cost != best.get(state):
            continue
        if fmt == target:
            return path
        for edge in edges:
            if edge["source"] != fmt:
                continue
            if not _edge_context_matches(edge, ctx, properties):
                continue
            if not set(edge.get("requires_properties", [])).issubset(properties):
                continue
            input_contract = _edge_contract(edge, "input")
            if current_contract is not None and not _contracts_compatible(current_contract, input_contract,
                                                                            properties):
                continue
            next_properties = frozenset((set(properties) - set(edge.get("removes_properties", [])))
                                        | set(edge.get("adds_properties", [])))
            output_contract = _edge_contract(edge, "output")
            loss_cost = cost[0] + len(edge.get("loss", []))
            inverse = str(edge.get("inverse", "NOT_ASSESSED"))
            reversible_cost = cost[1] + int(any(word in inverse for word in
                ("NOT_INVERTIBLE", "NOT_GENERALLY_INVERTIBLE")))
            next_cost = (loss_cost, reversible_cost, cost[2] + 1)
            next_state = (edge["target"], _sha(output_contract), next_properties)
            if next_cost < best.get(next_state, (10**9, 10**9, 10**9)):
                best[next_state] = next_cost
                heapq.heappush(frontier, (next_cost, serial, edge["target"], output_contract,
                                          next_properties, path + [edge]))
                serial += 1
    raise TranslationCompositionError(f"TRANSLATION_PATH_UNAVAILABLE:{source}->{target}")


def _path(source: str, target: str, *, edges: tuple[dict[str, Any], ...] | list[dict[str, Any]] | None = None,
          context: dict[str, Any] | None = None,
          initial_properties: set[str] | None = None) -> list[dict[str, Any]]:
    return select_transformation_path(source, target, edges=edges, context=context,
                                      initial_properties=initial_properties)


def compose_translation(*, source_format: str, target_format: str, source: Any,
                        source_ref: str, context: dict[str, Any] | None = None,
                        edges: tuple[dict[str, Any], ...] | list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Run an allowlisted composable path; preserve per-edge evidence and losses."""
    if (type(source_format) is not str or not source_format
            or type(target_format) is not str or not target_format):
        raise TranslationCompositionError("TRANSLATION_FORMAT_ID_INVALID")
    if type(source_ref) is not str or not source_ref.strip() or len(source_ref) > 1024:
        raise TranslationCompositionError("SOURCE_REFERENCE_INVALID")
    if context is not None and type(context) is not dict:
        raise TranslationCompositionError("TRANSLATION_CONTEXT_INVALID")
    ctx = dict(context or {})
    ctx["source_ref"] = source_ref
    initial_properties = _image_initial_properties(source_format, source)
    path = _path(source_format, target_format, edges=edges, context=ctx,
                 initial_properties=initial_properties)
    value = source
    reports = []
    losses: list[str] = []
    profile_properties = set(initial_properties)
    for edge in path:
        before_value = value
        before_properties = sorted(profile_properties)
        if not _edge_context_matches(edge, ctx, profile_properties) or not set(edge.get("requires_properties", [])).issubset(profile_properties):
            raise TranslationCompositionError("TRANSLATION_EDGE_PRECONDITION_UNSATISFIED")
        try:
            value = edge["fn"](value, ctx)
        except Exception as exc:
            try:
                setattr(exc, "edge_engine", edge.get("engine", "UNKNOWN_ENGINE"))
                setattr(exc, "edge_source", edge.get("source"))
                setattr(exc, "edge_target", edge.get("target"))
                setattr(exc, "edge_identity", _transformation_identity(edge, ctx))
                setattr(exc, "edge_input_sha256", _sha(before_value))
                setattr(exc, "edge_profile_properties", sorted(profile_properties))
            except Exception:
                pass
            if isinstance(exc, TranslationCompositionError):
                raise
            wrapped = TranslationCompositionError("EDGE_TRANSFORMATION_FAILURE:" + type(exc).__name__)
            wrapped.edge_engine = edge.get("engine", "UNKNOWN_ENGINE")
            wrapped.edge_source = edge.get("source")
            wrapped.edge_target = edge.get("target")
            wrapped.edge_identity = _transformation_identity(edge, ctx)
            wrapped.edge_input_sha256 = _sha(before_value)
            wrapped.edge_profile_properties = sorted(profile_properties)
            raise wrapped from exc
        report = _edge_report(edge, before_value, value, ctx)
        report["required_profile_properties"] = list(edge.get("requires_properties", []))
        report["profile_properties_before"] = before_properties
        profile_properties = ((profile_properties - set(edge.get("removes_properties", [])))
                              | set(edge.get("adds_properties", [])))
        report["profile_properties_after"] = sorted(profile_properties)
        report["adds_profile_properties"] = list(edge.get("adds_properties", []))
        report["removes_profile_properties"] = list(edge.get("removes_properties", []))
        report["required_context"] = dict(edge.get("required_context", {}))
        report["requires_approved_losses"] = list(edge.get("requires_approved_losses", []))
        losses.extend(edge["loss"])
        reports.append(report)
    static_source_graph = (python_static_transformation_graph(source, source_ref=source_ref)
                           if source_format == "PYTHON_SOURCE" else None)
    path_cost = {"declared_losses": sum(len(edge.get("loss", [])) for edge in path),
                 "nonreversible_edges": sum(int(any(token in str(edge.get("inverse", ""))
                     for token in ("NOT_INVERTIBLE", "NOT_GENERALLY_INVERTIBLE")))
                     for edge in path), "edge_count": len(path)}
    candidate_nodes = [{"index": i, "source_format": report["source_format"],
                        "target_format": report["target_format"],
                        "engine": report["engine"],
                        "edge_identity": report["edge_identity"],
                        "input_sha256": report["input_sha256"],
                        "output_sha256": report["output_sha256"],
                        "input_contract_sha256": _sha(report["input_contract"]),
                        "output_contract_sha256": _sha(report["output_contract"]),
                        "edge_report_sha256": _sha(report)}
                       for i, report in enumerate(reports)]
    candidate_relations = []
    for left, right in zip(candidate_nodes, candidate_nodes[1:]):
        left_edge, right_edge = path[left["index"]], path[right["index"]]
        left_contract = _edge_contract(left_edge, "output")
        right_contract = _edge_contract(right_edge, "input")
        if not _contracts_compatible(left_contract, right_contract,
                                     set(reports[left["index"]]["profile_properties_after"])):
            raise TranslationCompositionError("COMPOSITION_CONTRACT_MISMATCH")
        candidate_relations.append({
            "from_transform": left["index"], "to_transform": right["index"],
            "relation": "COMPOSES_WITH_CANDIDATE",
            "basis": "EXACT_DECLARED_OUTPUT_INPUT_CONTRACT_MATCH",
            "contract_sha256": _sha({"output": left_contract, "input": right_contract}),
            "structural_compatibility": "REPRESENTATION_TYPE_FORMAT_COMPATIBLE; DOWNSTREAM_PRECONDITIONS_RECHECKED",
            "causal": False,
        })
    transformation_graph = {
        "schema": "P1_TRANSLATION_COMPOSITION_GRAPH_CANDIDATE_V1",
        "contract_status": CONTRACT_STATUS,
        "nodes": candidate_nodes,
        "relations": candidate_relations,
        "canonical_relation_claim": False,
        "causal_relations_claimed": False,
        "graph_sha256": _sha({"nodes": candidate_nodes,
                               "relations": candidate_relations}),
    }
    policy_keys = {"allow_losses", "image_alpha_policy", "image_background_rgb", "execution_scope"}
    policy_keys.update(key for edge in path for key in edge.get("required_context", {}))
    return {"status": "TRANSLATION_PATH_COMPOSED_CANDIDATE",
            "contract_status": CONTRACT_STATUS,
            "source_format": source_format, "target_format": target_format,
            "source_ref": source_ref, "source_authenticity": "NOT_AUTHENTICATED",
            "source_sha256": _sha(source),
            "epistemic_status": "STRUCTURALLY_PARSED_OR_COMPUTED_PER_EDGE",
            "path": reports, "transformation_graph": transformation_graph,
            "static_source_relation_graph": static_source_graph,
    "path_selection_basis": "CONTRACT_STATE_PROFILE_PRECONDITIONS_THEN_MINIMUM_DECLARED_LOSS_INVERSE_LIMITS_AND_EDGE_COUNT",
            "path_selection_score": path_cost,
            "result": value, "result_sha256": _sha(value),
            "information_loss": sorted(set(losses)),
            "unknowns": ["SEMANTIC_INTENT_NOT_INFERRED", "CAUSALITY_NOT_INFERRED"],
            "initial_profile_properties": sorted(initial_properties),
            "precondition_policy": {key: ctx[key] for key in sorted(policy_keys) if key in ctx},
            "decision_authority": "KX108_ONLY", "allowed_to_decide": False,
            "allowed_to_act": False, "execution_authorized": False,
            "target_mutated": False, "composition_sha256": _sha(reports)}


def verify_translation_composition(result: Any) -> dict[str, Any]:
    """Check candidate path-envelope integrity and format adjacency only."""
    if type(result) is not dict or result.get("status") != "TRANSLATION_PATH_COMPOSED_CANDIDATE":
        raise TranslationCompositionError("COMPOSITION_ENVELOPE_INVALID")
    path = result.get("path")
    graph = result.get("transformation_graph")
    if type(path) is not list or not path or type(graph) is not dict:
        raise TranslationCompositionError("COMPOSITION_PATH_INVALID")
    if _sha(path) != result.get("composition_sha256"):
        raise TranslationCompositionError("COMPOSITION_PATH_DIGEST_MISMATCH")
    if (result.get("contract_status") != CONTRACT_STATUS
            or result.get("decision_authority") != "KX108_ONLY"
            or result.get("allowed_to_act") is not False
            or result.get("allowed_to_decide") is not False
            or result.get("execution_authorized") is not False
            or result.get("target_mutated") is not False
            or result.get("source_authenticity") != "NOT_AUTHENTICATED"
            or result.get("epistemic_status") != "STRUCTURALLY_PARSED_OR_COMPUTED_PER_EDGE"):
        raise TranslationCompositionError("COMPOSITION_AUTHORITY_INVARIANT_VIOLATION")
    if _sha(result.get("result")) != result.get("result_sha256"):
        raise TranslationCompositionError("COMPOSITION_RESULT_DIGEST_MISMATCH")
    nodes = graph.get("nodes")
    relations = graph.get("relations")
    body = {"nodes": nodes, "relations": relations}
    if (graph.get("schema") != "P1_TRANSLATION_COMPOSITION_GRAPH_CANDIDATE_V1"
            or graph.get("contract_status") != CONTRACT_STATUS
            or graph.get("canonical_relation_claim") is not False
            or graph.get("causal_relations_claimed") is not False
            or _sha(body) != graph.get("graph_sha256")
            or type(nodes) is not list or len(nodes) != len(path)
            or type(relations) is not list or len(relations) != len(path) - 1):
        raise TranslationCompositionError("COMPOSITION_GRAPH_INVALID")
    if (type(result.get("source_format")) is not str
            or result.get("source_format") != path[0].get("source_format")):
        raise TranslationCompositionError("COMPOSITION_SOURCE_EDGE_MISMATCH")
    if (type(result.get("target_format")) is not str
            or result.get("target_format") != path[-1].get("target_format")):
        raise TranslationCompositionError("COMPOSITION_TARGET_EDGE_MISMATCH")
    if path[0].get("input_sha256") != result.get("source_sha256"):
        raise TranslationCompositionError("COMPOSITION_SOURCE_DIGEST_LINK_MISMATCH")
    if path[-1].get("output_sha256") != result.get("result_sha256"):
        raise TranslationCompositionError("COMPOSITION_RESULT_NOT_LAST_EDGE_OUTPUT")
    for index, (node, edge) in enumerate(zip(nodes, path)):
        if (node.get("index") != index or node.get("source_format") != edge.get("source_format")
                or node.get("target_format") != edge.get("target_format")
                or node.get("engine") != edge.get("engine")
                or node.get("edge_identity") != edge.get("edge_identity")
                or edge.get("edge_identity") != _transformation_identity(edge, edge.get("profile_context", {}))
                or node.get("input_sha256") != edge.get("input_sha256")
                or node.get("output_sha256") != edge.get("output_sha256")
                or node.get("input_contract_sha256") != _sha(edge["input_contract"])
                or node.get("output_contract_sha256") != _sha(edge["output_contract"])
                or node.get("edge_report_sha256") != _sha(edge)):
            raise TranslationCompositionError("COMPOSITION_GRAPH_NODE_MISMATCH")
        input_representation = edge.get("input_contract", {}).get("representation")
        output_representation = edge.get("output_contract", {}).get("representation")
        if (input_representation is not None and input_representation != edge.get("source_format")
                or output_representation is not None and output_representation != edge.get("target_format")):
            raise TranslationCompositionError("COMPOSITION_EDGE_CONTRACT_FORMAT_MISMATCH")
        if (type(edge.get("information_loss")) is not list
                or any(type(loss) is not str for loss in edge.get("information_loss", []))):
            raise TranslationCompositionError("COMPOSITION_EDGE_LOSS_DECLARATION_INVALID")
        if index and path[index - 1].get("output_sha256") != edge.get("input_sha256"):
            raise TranslationCompositionError("COMPOSITION_DIGEST_CONTINUITY_BROKEN")
        expected_before = result.get("initial_profile_properties", []) if index == 0 else path[index - 1].get("profile_properties_after")
        if (edge.get("profile_properties_before") != expected_before
                or not set(edge.get("required_profile_properties", [])).issubset(edge.get("profile_properties_before", []))
                or not set(edge.get("requires_approved_losses", [])).issubset(
                    result.get("precondition_policy", {}).get("allow_losses", []))
                or any(result.get("precondition_policy", {}).get(key) != value
                       for key, value in edge.get("required_context", {}).items())):
            raise TranslationCompositionError("COMPOSITION_PROFILE_PRECONDITION_MISMATCH")
        transitioned = ((set(edge.get("profile_properties_before", []))
                         - set(edge.get("removes_profile_properties", [])))
                        | set(edge.get("adds_profile_properties", [])))
        if edge.get("profile_properties_after") != sorted(transitioned):
            raise TranslationCompositionError("COMPOSITION_PROFILE_TRANSITION_MISMATCH")
    for index, relation in enumerate(relations):
        if (relation != {"from_transform": index, "to_transform": index + 1,
                         "relation": "COMPOSES_WITH_CANDIDATE",
                         "basis": "EXACT_DECLARED_OUTPUT_INPUT_CONTRACT_MATCH",
                         "contract_sha256": _sha({"output": path[index]["output_contract"],
                                                  "input": path[index + 1]["input_contract"]}),
                         "structural_compatibility": "REPRESENTATION_TYPE_FORMAT_COMPATIBLE; DOWNSTREAM_PRECONDITIONS_RECHECKED",
                         "causal": False}
                or path[index].get("target_format") != path[index + 1].get("source_format")):
            raise TranslationCompositionError("COMPOSITION_RELATION_INVALID")
        if not _contracts_compatible(path[index].get("output_contract", {}),
                                     path[index + 1].get("input_contract", {}),
                                     set(path[index].get("profile_properties_after", []))):
            raise TranslationCompositionError("COMPOSITION_CONTRACT_CONTINUITY_BROKEN")
    declared_losses = sorted({loss for edge in path for loss in edge.get("information_loss", [])})
    declared_score = {
        "declared_losses": sum(len(edge.get("information_loss", [])) for edge in path),
        "nonreversible_edges": sum(int(any(token in str(edge.get("reversibility", ""))
            for token in ("NOT_INVERTIBLE", "NOT_GENERALLY_INVERTIBLE"))) for edge in path),
        "edge_count": len(path),
    }
    if result.get("information_loss") != declared_losses:
        raise TranslationCompositionError("COMPOSITION_CUMULATIVE_LOSS_MISMATCH")
    if result.get("path_selection_score") != declared_score:
        raise TranslationCompositionError("COMPOSITION_PATH_COST_MISMATCH")
    return {"status": "COMPOSITION_ENVELOPE_VERIFIED",
            "path_edges": len(path), "candidate_relations": len(relations),
            "integrity_internal": "VERIFIED",
            "authenticity": "NOT_ESTABLISHED", "execution_replayed": False,
            "causality_verified": False,
            "semantic_equivalence_verified": False}


def classify_transformation_failure(exc: BaseException, *, phase: str = "TRANSFORM") -> dict[str, Any]:
    """Classify a concrete refusal without converting it into a structural impossibility claim."""
    detail = str(exc)
    token = detail.lower()
    if "not installed" in token or "dependency" in token or "not available" in token:
        category = "DEPENDENCY_MISSING"
        action = "DISCOVER_OR_SELECT_ANOTHER_INSTALLED_ENGINE"
    elif "alpha_policy_required" in token or "loss_not_approved" in token or "policy_required" in token:
        category = "LOSS_POLICY_REQUIRED"
        action = "REQUEST_AN_EXPLICIT_COMPATIBLE_LOSS_POLICY"
    elif "pixel_limit" in token or "bytes_limit" in token or "duration_limit" in token or "size" in token:
        category = "SIZE_CONSTRAINT"
        action = "ADAPT_THE_PROFILE_WITHIN_DECLARED_RESOURCE_LIMITS"
    elif any(marker in token for marker in ("cannot write mode", "mode conversion", "mode_profile",
                                             "palette", "channel count", "unsupported channel")):
        category = "MODE_CONVERSION_REQUIRED"
        action = "SEARCH_FOR_AN_EXPLICIT_MODE_OR_PALETTE_TRANSFORM"
    elif "fixture" in token or "invalid_test_input" in token or "parse_refused" in token:
        category = "INVALID_TEST_INPUT"
        action = "VALIDATE_OR_REPLACE_THE_FIXTURE; DO_NOT_COUNT_AS_DECODER_FAILURE"
    elif "no compatible" in token or "path_unavailable" in token:
        category = "ALTERNATIVE_ENGINE_REQUIRED"
        action = "SEARCH_OTHER_AVAILABLE_ENGINE_AND_INTERMEDIATE_REPRESENTATIONS"
    elif "output_format_mismatch" in token or "output_validation" in token:
        category = "OUTPUT_VALIDATION_MISMATCH"
        action = "REJECT_OUTPUT_AND_RETAIN_TRANSFORM_PROOF"
    else:
        category = "UNRESOLVED_TRANSFORMATION_REFUSAL"
        action = "RETAIN_TRACE_AND_DO_NOT_CLAIM_STRUCTURAL_UNSUPPORTED"
    return {"category": category, "phase": phase, "detail": detail[:1000],
            "engine": getattr(exc, "edge_engine", None), "next_action": action,
            "engine_wide_refusal": getattr(exc, "engine_wide_refusal", False) is True,
            "structural_impossibility_demonstrated": False}


def resolve_translation_with_alternatives(*, source_format: str, target_format: str,
        source: Any, source_ref: str, context: dict[str, Any] | None = None,
        max_attempts: int = 4,
        edges: tuple[dict[str, Any], ...] | list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Retry composed routes after a concrete engine refusal, excluding only that engine."""
    if type(max_attempts) is not int or not 1 <= max_attempts <= 8:
        raise TranslationCompositionError("ALTERNATIVE_ATTEMPT_LIMIT_INVALID")
    ctx = dict(context or {})
    excluded = list(ctx.get("exclude_engines", []))
    if type(excluded) is not list or any(type(name) is not str for name in excluded):
        raise TranslationCompositionError("EXCLUDED_ENGINE_LIST_INVALID")
    excluded_edges = list(ctx.get("exclude_edge_identities", []))
    if type(excluded_edges) is not list or any(type(identity) is not str for identity in excluded_edges):
        raise TranslationCompositionError("EXCLUDED_EDGE_IDENTITY_LIST_INVALID")
    attempts: list[dict[str, Any]] = []
    for index in range(max_attempts):
        attempt_context = {**ctx, "exclude_engines": list(excluded),
                           "exclude_edge_identities": list(excluded_edges)}
        try:
            result = compose_translation(source_format=source_format, target_format=target_format,
                source=source, source_ref=source_ref, context=attempt_context, edges=edges)
            verify_translation_composition(result)
            return {"status": "TRANSLATION_RESOLVED",
                    "route_classification": "PRIMARY_ROUTE" if index == 0 else "ALTERNATIVE_ENGINE_ROUTE",
                    "attempts": attempts + [{"attempt": index + 1, "status": "COMPOSED_AND_VERIFIED",
                        "engines": [edge["engine"] for edge in result["path"]]}],
                    "excluded_failed_engines": excluded,
                    "excluded_failed_transformations": excluded_edges,
                    "composition": result,
                    "authority": {"decision_authority": "KX108_ONLY", "allowed_to_act": False,
                                  "execution_authorized": False}}
        except TranslationCompositionError as exc:
            failure = classify_transformation_failure(exc)
            engine = getattr(exc, "edge_engine", None)
            edge_identity = getattr(exc, "edge_identity", None)
            failure_context = {
                "edge_identity": edge_identity,
                "input_sha256": getattr(exc, "edge_input_sha256", None),
                "profile_properties": getattr(exc, "edge_profile_properties", None),
                "data_profile": ctx.get("data_profile", ctx.get("profile_id")),
                "loss_policy": ctx.get("allow_losses", []),
                "failure_reason": failure["category"],
            }
            attempts.append({"attempt": index + 1, "status": "REFUSED", **failure,
                             "edge_identity": edge_identity,
                             "failure_context_id": _sha(failure_context),
                             "input_sha256": failure_context["input_sha256"],
                             "profile_properties": failure_context["profile_properties"]})
            if failure["engine_wide_refusal"] and engine and engine not in excluded:
                excluded.append(engine)
                continue
            if edge_identity and edge_identity not in excluded_edges:
                excluded_edges.append(edge_identity)
                continue
            if not edge_identity or edge_identity in excluded_edges:
                break
    return {"status": "NO_COMPATIBLE_ROUTE_FOUND",
            "classification": "UNRESOLVED_AFTER_AVAILABLE_CANDIDATE_ROUTES",
            "attempts": attempts,
            "structural_impossibility_demonstrated": False,
            "excluded_failed_engines": excluded,
            "excluded_failed_transformations": excluded_edges,
            "authority": {"decision_authority": "KX108_ONLY", "allowed_to_act": False,
                          "execution_authorized": False}}


def build_reconstruction_bundle(composition: Any, source: Any, *,
                                source_retention_authorized: bool) -> dict[str, Any]:
    """Create an in-memory RESTORE_FROM_PRESERVED_SOURCE bundle after explicit caller consent."""
    if source_retention_authorized is not True:
        raise TranslationCompositionError("SOURCE_RETENTION_CONSENT_REQUIRED")
    verify_translation_composition(composition)
    if _sha(source) != composition.get("source_sha256"):
        raise TranslationCompositionError("RECONSTRUCTION_SOURCE_NOT_COMPOSITION_INPUT")
    return {"schema": "P1_TRANSLATION_RECONSTRUCTION_BUNDLE_CANDIDATE_V1",
        "reconstruction_class": "RESTORE_FROM_PRESERVED_SOURCE",
        "source_representation": composition.get("source_format"),
        "target_representation": composition.get("target_format"),
        "source_sha256": composition.get("source_sha256"),
        "target_sha256": composition.get("result_sha256"),
        "source_payload": source,
        "source_retention": "EXPLICIT_CALLER_AUTHORIZATION; IN_MEMORY_BUNDLE",
        "integrity": "UNKEYED_HASH_CONSISTENCY_ONLY",
        "intrinsic_inverse_claimed": False,
        "information_loss_restored_by_transform_inverse": False}


def restore_preserved_source(bundle: Any, transformed_target: Any) -> dict[str, Any]:
    if (type(bundle) is not dict or bundle.get("schema") != "P1_TRANSLATION_RECONSTRUCTION_BUNDLE_CANDIDATE_V1"
            or bundle.get("reconstruction_class") != "RESTORE_FROM_PRESERVED_SOURCE"):
        raise TranslationCompositionError("RECONSTRUCTION_BUNDLE_INVALID")
    if _sha(transformed_target) != bundle.get("target_sha256"):
        raise TranslationCompositionError("RECONSTRUCTION_TARGET_BINDING_MISMATCH")
    source = bundle.get("source_payload")
    if _sha(source) != bundle.get("source_sha256"):
        raise TranslationCompositionError("RECONSTRUCTION_SOURCE_DIGEST_MISMATCH")
    return {"status": "SOURCE_RESTORED_FROM_PRESERVED_COPY",
            "reconstruction_class": "RESTORE_FROM_PRESERVED_SOURCE",
            "source": source, "source_sha256": bundle["source_sha256"],
            "exact_source_bytes_or_value_restored": True,
            "intrinsic_inverse": False, "authenticity": "NOT_ESTABLISHED"}


__all__ = ["CONTRACT_STATUS", "EDGES", "TranslationCompositionError",
           "compose_translation", "python_static_transformation_graph",
           "describe_transformation_catalogue", "discover_industrial_capabilities",
           "discover_transformation_edges", "select_transformation_path",
           "verify_translation_composition", "qualify_industrial_profiles",
           "qualify_pillow_family_profiles", "qualify_ffmpeg_wav_ogg_profile",
           "classify_transformation_failure", "resolve_translation_with_alternatives",
           "build_reconstruction_bundle", "restore_preserved_source"]
