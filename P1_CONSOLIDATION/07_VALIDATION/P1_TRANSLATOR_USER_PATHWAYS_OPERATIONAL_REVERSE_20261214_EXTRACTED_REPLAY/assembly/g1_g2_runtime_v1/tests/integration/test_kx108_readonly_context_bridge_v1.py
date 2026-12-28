from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from obsidia_ir_l2_v1 import encode_value_to_ir
from obsidia_kx108_readonly_context_bridge_v1 import (
    KX108ReadonlyBridgeError,
    bind_ir_to_readonly_context_v2,
)


HISTORICAL = ROOT / "tests" / "fixtures" / "p1_kx108_historical"


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, HISTORICAL / filename)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _native_functions():
    packet_builder = _load("p1_historical_context_packet_v2",
                           "context_packet_builder_v2.py")
    boundary = _load("p1_historical_x108_boundary", "x108_context_boundary.py")
    return packet_builder.build_context_packet_v2, boundary.check_x108_context_boundary


def test_verified_ir_is_carried_by_historical_packet_and_passes_native_readonly_boundary():
    builder, checker = _native_functions()
    ir = encode_value_to_ir({"dom": {"tag": "button", "role": "button"}},
                            source_ref="lab:dom:snapshot",
                            source_provenance="BROWSER_DOM_PROVIDER_CAPTURE_CLAIM")
    result = bind_ir_to_readonly_context_v2(
        ir, packet_builder=builder, native_boundary_checker=checker)
    packet = result["context_packet_v2"]
    context_item = json.loads(packet["context_items"][0])
    assert result["status"] == "READONLY_CONTEXT_BOUNDARY_CHECK_PASS"
    assert result["ir_sha256"] == ir["ir_sha256"]
    assert context_item["ir_sha256"] == ir["ir_sha256"]
    assert packet["readonly"] is True
    assert packet["context_signal_only"] is True
    assert packet["decision_authority"] == "KX108_ONLY"
    assert packet["allowed_to_decide"] is False
    assert packet["allowed_to_act"] is False
    assert packet["kernel_mutation"] is False
    assert packet["memory_write"] is False
    assert result["native_boundary_result"]["passed"] is True
    assert result["conformance"]["lean_model_compilation"] == "SEPARATE_EVIDENCE_ONLY"
    assert result["conformance"]["full_readonlyboundary_binding"] == "NOT_PROVEN"
    assert result["kernel_language_binding"] == "NOT_ESTABLISHED"
    assert result["runtime_invoked"] is False
    assert result["execution_authorized"] is False


def test_native_boundary_mismatch_holds_before_any_kernel_or_runtime_use():
    builder, checker = _native_functions()

    class AlteredPacket:
        def __init__(self, value):
            self.value = value

        def to_dict(self):
            result = self.value.to_dict()
            result["allowed_to_act"] = True
            return result

    def bad_builder(**kwargs):
        return AlteredPacket(builder(**kwargs))

    ir = encode_value_to_ir({"value": 1})
    with pytest.raises(KX108ReadonlyBridgeError,
                       match="CONTEXT_PACKET_BINDING_INVALID:allowed_to_act"):
        bind_ir_to_readonly_context_v2(
            ir, packet_builder=bad_builder, native_boundary_checker=checker)


@pytest.mark.parametrize("mutation", ["context_items", "boolean_integer", "extra_boundary"])
def test_packet_mutation_after_construction_is_rejected(mutation):
    builder, checker = _native_functions()

    class AlteredPacket:
        def __init__(self, value):
            self.value = value

        def to_dict(self):
            result = self.value.to_dict()
            if mutation == "context_items":
                result["context_items"] = ["altered"]
            elif mutation == "boolean_integer":
                result["allowed_to_act"] = 0
            else:
                result["emits_allow_hold_block"] = True
            return result

    def altered_builder(**kwargs):
        return AlteredPacket(builder(**kwargs))

    ir = encode_value_to_ir({"value": 1})
    with pytest.raises(KX108ReadonlyBridgeError, match="CONTEXT_PACKET_BINDING_INVALID"):
        bind_ir_to_readonly_context_v2(
            ir, packet_builder=altered_builder, native_boundary_checker=checker)


def test_explicit_non_authority_extensions_are_reported_as_unvalidated():
    builder, checker = _native_functions()

    class ExtendedPacket:
        def __init__(self, value):
            self.value = value

        def to_dict(self):
            result = self.value.to_dict()
            result["extensions"] = {"producer_note": "opaque diagnostic"}
            return result

    def extended_builder(**kwargs):
        return ExtendedPacket(builder(**kwargs))

    result = bind_ir_to_readonly_context_v2(
        encode_value_to_ir({"value": 1}), packet_builder=extended_builder,
        native_boundary_checker=checker)
    assert result["status"] == "READONLY_CONTEXT_BOUNDARY_CHECK_PASS"
    assert result["conformance"]["extension_fields"] == \
        "PRESENT_NOT_VALIDATED_BY_NATIVE_BOUNDARY"
