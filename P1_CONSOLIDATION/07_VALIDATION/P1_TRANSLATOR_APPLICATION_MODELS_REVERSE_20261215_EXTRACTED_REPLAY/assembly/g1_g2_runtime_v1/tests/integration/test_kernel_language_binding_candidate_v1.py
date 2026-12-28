from __future__ import annotations

import sys
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from obsidia_ir_l2_v1 import encode_value_to_ir
from obsidia_kernel_language_binding_candidate_v1 import (
    KernelLanguageBindingError,
    project_verified_ir_to_kernel_language_candidate,
)


def test_python_candidate_signal_matches_lean_constructor_field_values():
    ir = encode_value_to_ir({"state": {"counter": 3}}, source_ref="lab:state")
    result = project_verified_ir_to_kernel_language_candidate(
        ir, source_family="CONTEXT_RUNTIME_HOOK_PACKET")
    signal = result["signal"]
    assert result["binding_status"] == "CANDIDATE_NOT_CANONICAL"
    assert result["ir_primitive_alphabet"] == sorted([
        "VALUE", "STATE", "READ", "WRITE", "FLOW", "COND", "LOOP",
        "CALL", "RETURN", "EVENT", "TIME", "ERROR"])
    assert len(result["kernel_language_atom_alphabet"]) == 14
    assert result["one_to_one_primitive_mapping"] is False
    assert signal == {
        "source_family": "CONTEXT_RUNTIME_HOOK_PACKET",
        "status": "ACCEPTED_READONLY_CONTEXT_SIGNAL",
        "atoms": ["SOURCE", "CONTEXT", "READONLY_SIGNAL", "NON_DECISION",
                  "ADVISORY_SIGNAL", "HASH", "PROOF_REQUIRED"],
        "readonly": True, "advisory_only": True,
        "allowed_to_inform_kx108": True, "allowed_to_decide": False,
        "emits_allow_hold_block": False, "modules_execution": False,
        "gates_execution": False, "gates_decision": False,
        "kernel_mutation": False, "x108_mutation": False,
        "memory_decision": False, "documentation_decision": False,
        "decision_authority": "KX108_ONLY",
    }
    assert result["python_lean_correspondence"] == \
        "FORMAL_LEAN_SERIALIZATION_VECTOR_TESTED"
    assert result["runtime_conformance"] == "NOT_ESTABLISHED"


def test_unknown_family_is_a_readonly_refusal_not_a_fabricated_mapping():
    ir = encode_value_to_ir({"event": "click"})
    result = project_verified_ir_to_kernel_language_candidate(
        ir, source_family="UNRECOGNIZED_PACKET")
    assert result["signal"]["source_family"] == "UNKNOWN_INPUT_FAMILY"
    assert result["signal"]["status"] == "REFUSE_TRANSLATION"
    assert result["signal"]["atoms"][0] == "REFUSE"
    assert result["signal"]["allowed_to_inform_kx108"] is False
    assert result["signal"]["allowed_to_decide"] is False


def test_tampered_ir_digest_is_refused_before_candidate_binding():
    ir = encode_value_to_ir({"event": "click"})
    ir["nodes"][-1]["value"] = "forged"
    with pytest.raises(KernelLanguageBindingError, match="IR_VERIFICATION_FAILED"):
        project_verified_ir_to_kernel_language_candidate(
            ir, source_family="CONTEXT_RUNTIME_HOOK_PACKET")


def test_python_binding_matches_executed_vectors_from_historical_lean_binding():
    repo = ROOT.parents[1]
    build_log = (repo / "P1_CONSOLIDATION" / "07_VALIDATION" /
                 "P1_IR_KERNEL_LANGUAGE_FORMAL_BUILD_20261214.log")
    lines = build_log.read_text(encoding="utf-8").splitlines()
    vectors = json.loads(lines[0])
    assert len(vectors) == 3
    for vector in vectors[:2]:
        source_family = vector["source_family_input"]
        ir = encode_value_to_ir({"binding_fixture": source_family},
                                source_ref="lab:lean-binding-vector")
        result = project_verified_ir_to_kernel_language_candidate(
            ir, source_family=source_family)
        assert result["signal"] == vector["signal"]
    assert "does not depend on any axioms" in "\n".join(lines)
    assert "unverified_ir_is_refused' does not depend on any axioms" in \
        "\n".join(lines)
