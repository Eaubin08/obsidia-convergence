from __future__ import annotations

import sys
from pathlib import Path

import pytest

RUNTIME = Path(__file__).resolve().parents[2]
if str(RUNTIME) not in sys.path:
    sys.path.insert(0, str(RUNTIME))

import obsidia_application_model_discovery_v1 as discovery
from obsidia_ir_l2_v1 import decode_ir_to_value


def test_dbus_native_introspection_contract_roundtrips_and_only_allowlisted_read_method_runs():
    contract_result = discovery.discover_wsl_dbus_introspection("org.freedesktop.DBus", "/org/freedesktop/DBus")
    contract = contract_result["contract"]
    assert contract["epistemic_status"] == "NATIVE_INTROSPECTION_DECLARED"
    assert contract["invocation_authorized"] is False
    assert contract["methods_invoked"] is False
    assert len(contract["interfaces"]) >= 3
    dbus = next(i for i in contract["interfaces"] if i["name"] == "org.freedesktop.DBus")
    list_names = next(m for m in dbus["methods"] if m["name"] == "ListNames")
    assert list_names["args"] == [{"name": None, "signature": "as", "direction": "out"}]
    assert decode_ir_to_value(contract_result["ir"]) == contract
    rebuilt = discovery.reconstruct_dbus_introspection_xml(contract)
    assert rebuilt["structural_roundtrip"] is True
    assert rebuilt["object_created"] is False and rebuilt["method_invoked"] is False

    receipt = discovery.call_wsl_dbus_readonly_lab_method("ListNames")
    assert receipt["epistemic_status"] == "NATIVE_METHOD_RETURN_OBSERVED"
    assert "org.freedesktop.DBus" in receipt["stdout"]
    assert receipt["other_methods_invoked"] is False
    result_ir = discovery.application_model_to_ir(receipt, source_ref="wsl:dbus:ListNames:return")
    assert decode_ir_to_value(result_ir["ir"]) == receipt
    with pytest.raises(ValueError, match="NOT_ALLOWLISTED"):
        discovery.call_wsl_dbus_readonly_lab_method("RequestName")


def test_dbus_discovery_rejects_bad_addresses_and_external_entity_xml():
    with pytest.raises(ValueError, match="DESTINATION_INVALID"):
        discovery.discover_wsl_dbus_introspection(";touch /tmp/not-allowed", "/")
    with pytest.raises(ValueError, match="OBJECT_PATH_INVALID"):
        discovery.discover_wsl_dbus_introspection("org.freedesktop.DBus", "/../etc")
    hostile = '<!DOCTYPE node [<!ENTITY x SYSTEM "file:///etc/passwd">]><node>&x;</node>'
    with pytest.raises(ValueError, match="EXTERNAL_ENTITY"):
        discovery.parse_dbus_introspection_xml(hostile, source_ref="test")


def test_windows_com_typelib_discovery_and_i_typeinfo_read_without_server_activation():
    pytest.importorskip("comtypes")
    registry = discovery.discover_registered_com_typelibs(max_entries=64)
    assert registry["registered_libids_seen"] <= registry["registry_libid_total"]
    assert registry["servers_instantiated"] is False
    path = Path(r"C:\Windows\System32\stdole32.tlb")
    if not path.exists():
        pytest.skip("Windows OLE Automation TypeLib fixture unavailable")
    result = discovery.introspect_com_typelib_file(str(path), max_types=64)
    assert result["library_name"] == "stdole"
    assert result["type_count"] > 0 and result["types_returned"]
    assert any(t["methods"] for t in result["types_returned"])
    assert result["server_instantiated"] is False
    assert result["members_invoked"] is False
    assert all("parameters" in m for t in result["types_returned"] for m in t["methods"])


def test_uia_patterns_remain_declared_capabilities_and_encode_to_historical_ir():
    capture = {
        "provider": "WINDOWS_UI_AUTOMATION",
        "snapshot": {
            "window": {"process_id": 77, "native_window_handle": 44},
            "controls": [{"automation_id": "save", "control_type": "Button", "name": "Save",
                          "process_id": 77, "uia_runtime_id": [1, 2, 3], "enabled": True,
                          "visible": True, "available_action_patterns": ["Invoke"]}],
        },
    }
    result = discovery.describe_windows_uia_control_model(capture, source_ref="lab:uai:snapshot")
    model = result["model"]
    assert model["controls"][0]["pattern_status"] == "AVAILABLE_NOT_INVOKED"
    assert model["invocation_authorized"] is False
    decoded = decode_ir_to_value(result["ir"])
    assert decoded == model
    assert model["controls"][0]["advertised_patterns"] == ["Invoke"]


def test_wsl_gobject_typelib_introspection_reads_gio_metadata_without_invocation():
    import shutil
    if not shutil.which("wsl.exe"):
        pytest.skip("WSL unavailable")
    result = discovery.discover_wsl_gobject_namespace("Gio")
    assert result["schema"] == "P1_GOBJECT_INTROSPECTION_CANDIDATE_V1"
    assert result["status"] == "GI_TYPELIB_METADATA_READ"
    assert result["types"]
    assert result["constructors_called"] is False
    assert result["members_invoked"] is False
    encoded = discovery.application_model_to_ir(result, source_ref="wsl:gi:Gio")
    assert decode_ir_to_value(encoded["ir"]) == result
    with pytest.raises(ValueError, match="NOT_ALLOWLISTED"):
        discovery.discover_wsl_gobject_namespace("Gtk")


def test_windows_winrt_metadata_reader_projects_metadata_without_activating_classes():
    import shutil
    if not shutil.which("dotnet"):
        pytest.skip(".NET metadata reader unavailable")
    path = Path(r"C:\Windows\System32\WinMetadata\Windows.Foundation.winmd")
    if not path.exists():
        pytest.skip("Windows WinMD fixture unavailable")
    result = discovery.discover_windows_winmd_metadata(str(path))
    assert result["schema"] == "P1_WINRT_WINMD_METADATA_CANDIDATE_V1"
    assert result["assembly"] == "Windows.Foundation"
    assert result["types"]
    assert result["classInstantiated"] is False
    assert result["methodInvoked"] is False
    bounded_model = {"schema": "P1_WINRT_METADATA_SAMPLE_V1", "types": result["types"][:16],
                     "epistemic_status": result["epistemicStatus"], "class_instantiated": False}
    encoded = discovery.application_model_to_ir(bounded_model, source_ref="windows:winmd:Windows.Foundation")
    assert decode_ir_to_value(encoded["ir"]) == bounded_model

