from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from obsidia_ir_l2_v1 import (
    IRStructureError,
    decode_ir_to_value,
    encode_value_to_ir,
    encode_json_text_to_ir,
    encode_xml_text_to_ir,
    project_ir_to_compatible_structure,
)


def test_json_ir_roundtrip_preserves_native_structure_and_source_claim():
    source = '{"outer":{"items":[{"id":"a"},{"id":"b"}]}}'
    ir = encode_json_text_to_ir(source, source_ref="lab:json:source")
    projected = project_ir_to_compatible_structure(ir, "application/json")
    assert projected["status"] == "STRUCTURAL_PROJECTION_BUILT"
    assert json.loads(projected["target_text"]) == json.loads(source)
    assert projected["target_structure"] == decode_ir_to_value(ir)
    assert projected["relationships_preserved"] is True
    assert projected["provenance"]["source_ref"] == "lab:json:source"
    assert projected["provenance"]["authenticity"] == "NOT_AUTHENTICATED"
    assert projected["semantic_inverse"] == "NOT_CLAIMED"
    assert projected["causal_inverse"] == "NOT_CLAIMED"


def test_xml_ir_projects_back_to_equivalent_elementtree_structure_and_reports_lexical_loss():
    source = '<?xml version="1.0"?><root a="1">before<child k="v">x</child>after</root>'
    ir = encode_xml_text_to_ir(source, source_ref="lab:xml:source")
    projected = project_ir_to_compatible_structure(ir, "application/xml")
    reparsed = encode_xml_text_to_ir(projected["target_text"],
                                     source_ref="lab:xml:source")
    assert projected["target_structure"] == decode_ir_to_value(reparsed)
    assert projected["relationships_preserved"] is True
    assert projected["information_loss"] == [
        "XML_PREFIX_CDATA_COMMENT_AND_DECLARATION_LEXICAL_FORMS_NOT_PRESERVED"]
    assert "<?xml" not in projected["target_text"]


def test_undefined_target_and_malformed_xml_structure_are_refused():
    ir = encode_json_text_to_ir('{"x":1}')
    with pytest.raises(IRStructureError, match="IR_REVERSE_PROJECTION_UNDEFINED"):
        project_ir_to_compatible_structure(ir, "text/html")
    malformed_xml_structure = {
        "$xml_tag": "root", "$xml_attributes": {}, "$xml_text": "",
        "$xml_children": [{"element": {"unexpected": True}, "tail": ""}],
        "$xml_tail": "",
    }
    malformed = encode_value_to_ir(
        malformed_xml_structure, media_type="application/xml")
    with pytest.raises(IRStructureError, match="IR_XML_REVERSE_STRUCTURE_UNSUPPORTED"):
        project_ir_to_compatible_structure(malformed, "application/xml")
