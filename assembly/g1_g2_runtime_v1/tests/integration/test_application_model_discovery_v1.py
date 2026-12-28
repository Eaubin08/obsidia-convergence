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
    assert list_names["args"] == [{"name": None, "signature": "as", "direction": "out", "annotations": []}]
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


def test_dbus_reverse_preserves_root_annotations_and_recursive_node_structure():
    xml = '''<node name="/lab/root"><annotation name="org.example.Root" value="r"/>
      <interface name="org.example.Lab"><annotation name="org.example.Interface" value="i"/>
        <method name="Ping"><annotation name="org.example.Method" value="m"/>
          <arg name="x" type="s" direction="in"><annotation name="org.example.Arg" value="a"/></arg>
          <arg name="y" type="s" direction="out"/>
        </method>
        <signal name="Changed"><arg name="count" type="u"/>
          <annotation name="org.example.Signal" value="s"/>
        </signal>
        <property name="Count" type="u" access="read"><annotation name="org.example.Property" value="p"/></property>
      </interface><node name="child"><node name="grandchild"/></node></node>'''
    parsed = discovery.parse_dbus_introspection_xml(xml, source_ref="lab:dbus")
    contract = parsed["contract"]
    assert contract["root_node_name"] == "/lab/root"
    assert contract["root_annotations"] == [{"name": "org.example.Root", "value": "r"}]
    rebuilt = discovery.reconstruct_dbus_introspection_xml(contract)
    assert rebuilt["structural_roundtrip"] is True
    assert rebuilt["classification"] == "STRUCTURAL_CONTRACT_RECONSTRUCTION"
    assert "org.example.Method" in rebuilt["xml"]
    assert "grandchild" in rebuilt["xml"]


def test_dbus_reverse_flags_modified_root_or_annotations_instead_of_claiming_roundtrip():
    xml = '<node name="/original"><interface name="org.example.Lab"><method name="Ping"/></interface></node>'
    contract = discovery.parse_dbus_introspection_xml(xml, source_ref="lab:dbus")["contract"]
    contract["root_node_name"] = "/altered"
    rebuilt = discovery.reconstruct_dbus_introspection_xml(contract)
    assert rebuilt["structural_roundtrip"] is False
    assert rebuilt["classification"] == "STRUCTURAL_RECONSTRUCTION_WITH_LOSS"
    assert 'name="/altered"' in rebuilt["xml"]
    # A caller cannot claim source authenticity from a self-consistent structural hash.
    assert rebuilt["authenticity"] == "NOT_ESTABLISHED_BY_HASH_OR_ROUNDTRIP"


def test_dbus_refuses_unrepresented_standard_element_attributes():
    xml = '<node name="/lab" custom="unrepresented"><interface name="org.example.Lab"/></node>'
    with pytest.raises(ValueError, match="NODE_ATTRIBUTE_UNSUPPORTED"):
        discovery.parse_dbus_introspection_xml(xml, source_ref="lab:dbus-extra-attribute")


def test_dbus_rejects_duplicate_method_names_and_invalid_signal_input_direction():
    duplicate = '<node><interface name="org.example.Lab"><method name="Ping"/><method name="Ping"/></interface></node>'
    with pytest.raises(ValueError, match="METHOD_NAME_AMBIGUOUS"):
        discovery.parse_dbus_introspection_xml(duplicate, source_ref="lab:duplicate")
    invalid_signal = '<node><interface name="org.example.Lab"><signal name="Changed"><arg type="s" direction="in"/></signal></interface></node>'
    with pytest.raises(ValueError, match="SIGNAL_ARGUMENT_DIRECTION_INVALID"):
        discovery.parse_dbus_introspection_xml(invalid_signal, source_ref="lab:signal")
    native_duplicate = discovery.validate_dbus_introspection_with_gio(duplicate)
    native_signal = discovery.validate_dbus_introspection_with_gio(invalid_signal)
    assert native_duplicate["validator"] == "GLIB_GIO_DBUS_NODE_INFO"
    assert native_signal["validator"] == "GLIB_GIO_DBUS_NODE_INFO"
    # Gio rejects invalid signal directions; duplicate method names still need
    # the additional local protocol check.
    assert native_duplicate["status"] == "NATIVE_PARSE_ACCEPTED"
    assert native_signal["status"] == "NATIVE_REJECTED"
    assert native_duplicate["method_name_uniqueness_check"] == "NOT_ENFORCED_BY_THIS_GIO_PARSER"
    duplicate_interface = '<node><interface name="org.example.Lab"/><interface name="org.example.Lab"/></node>'
    with pytest.raises(ValueError, match="INTERFACE_NAME_AMBIGUOUS"):
        discovery.parse_dbus_introspection_xml(duplicate_interface, source_ref="lab:duplicate-interface")


def test_dbus_operational_projection_keeps_calls_and_signals_declared_not_executed():
    contract = discovery.parse_dbus_introspection_xml(
        '<node><interface name="org.example.Lab"><method name="Set"><arg name="x" type="s" direction="in"/><arg name="ok" type="b" direction="out"/></method><signal name="Changed"><arg type="s"/></signal></interface></node>',
        source_ref="lab:dbus")["contract"]
    result = discovery.application_model_to_operational_ir(contract, source_ref="lab:dbus")
    projection = result["projection"]
    assert {node["primitive"] for node in projection["nodes"]} >= {"STATE", "CALL", "RETURN", "EVENT"}
    assert all(node["epistemic_status"] != "OBSERVED_IN_LOCAL_LAB" for node in projection["nodes"])
    assert projection["authority"]["allowed_to_act"] is False
    assert discovery.verify_application_operational_ir_projection(projection, source_model=contract)["status"] == "CANDIDATE_STRUCTURE_VERIFIED"
    tampered = dict(projection)
    tampered["authority"] = dict(projection["authority"], allowed_to_act=True)
    import hashlib, json
    body = {key: value for key, value in tampered.items() if key != "projection_sha256"}
    tampered["projection_sha256"] = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()
    with pytest.raises(ValueError, match="AUTHORITY_INVARIANT"):
        discovery.verify_application_operational_ir_projection(tampered)


def _rehash_application_projection(projection):
    import hashlib, json
    body = {key: value for key, value in projection.items() if key != "projection_sha256"}
    projection["projection_sha256"] = hashlib.sha256(json.dumps(
        body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()
    return projection


def test_application_ir_projection_verifier_checks_complete_node_contract_even_after_rehash():
    from copy import deepcopy
    model = {"schema": "P1_COM_TYPELIB_DESCRIPTION_V1", "types_returned": [
        {"name": "Thing", "guid": "{A}", "methods": [{"name": "Read", "return_type_tag": "HRESULT", "parameters": []}],
         "properties_or_fields": []}]}
    projection = discovery.application_model_to_operational_ir(model, source_ref="lab:com")["projection"]
    for field in ("source_ref", "payload", "epistemic_status", "node_kind"):
        bad = deepcopy(projection)
        del bad["nodes"][0][field]
        with pytest.raises(ValueError, match="NODE_FIELDS_INVALID"):
            discovery.verify_application_operational_ir_projection(_rehash_application_projection(bad))
    for field, value, reason in (
            ("source_ref", "", "NODE_INVALID"), ("epistemic_status", False, "NODE_INVALID"),
            ("node_kind", [], "NODE_INVALID"), ("payload", float("nan"), "NODE_PAYLOAD_INVALID")):
        bad = deepcopy(projection)
        bad["nodes"][0][field] = value
        with pytest.raises(ValueError, match=reason):
            discovery.verify_application_operational_ir_projection(_rehash_application_projection(bad))


def test_application_ir_projection_verifier_checks_deterministic_identity_relations_and_source_fidelity():
    from copy import deepcopy
    model = {"schema": "P1_COM_TYPELIB_DESCRIPTION_V1", "types_returned": [
        {"name": "Thing", "guid": "{A}", "methods": [{"name": "Read", "parameters": []}],
         "properties_or_fields": []}]}
    projection = discovery.application_model_to_operational_ir(model, source_ref="lab:com")["projection"]
    assert discovery.verify_application_operational_ir_projection(projection, source_model=model)["fidelity"] == "SOURCE_MODEL_MATCHED"
    bad_id = deepcopy(projection)
    bad_id["nodes"][0]["node_id"] = "appir_forged"
    with pytest.raises(ValueError, match="NODE_ID_NOT_DETERMINISTIC"):
        discovery.verify_application_operational_ir_projection(_rehash_application_projection(bad_id))
    bad_relation = deepcopy(projection)
    bad_relation["relations"][0]["relationship"] = ""
    with pytest.raises(ValueError, match="RELATION_INVALID"):
        discovery.verify_application_operational_ir_projection(_rehash_application_projection(bad_relation))
    unhashable_endpoint = deepcopy(projection)
    unhashable_endpoint["relations"][0]["from_node"] = []
    with pytest.raises(ValueError, match="RELATION_INVALID"):
        discovery.verify_application_operational_ir_projection(_rehash_application_projection(unhashable_endpoint))
    wrong_source = {**model, "types_returned": [{"name": "Other", "guid": "{B}", "methods": [], "properties_or_fields": []}]}
    with pytest.raises(ValueError, match="SOURCE_MODEL_MISMATCH"):
        discovery.verify_application_operational_ir_projection(projection, source_model=wrong_source)


def test_application_ir_preserves_identity_and_type_distinctions_for_equal_named_properties():
    model = {"schema": "P1_COM_TYPELIB_DESCRIPTION_V1", "types_returned": [
        {"name": "A", "guid": "{A}", "methods": [], "properties_or_fields": [
            {"name": "Value", "type": "I4"}]},
        {"name": "B", "guid": "{B}", "methods": [], "properties_or_fields": [
            {"name": "Value", "type": "BSTR"}]}]}
    projection = discovery.application_model_to_operational_ir(model, source_ref="lab:typed")["projection"]
    props = [node for node in projection["nodes"] if node["node_kind"] == "COM_TYPELIB_PROPERTY"]
    assert len(props) == 2
    assert props[0]["node_id"] != props[1]["node_id"]
    assert props[0]["payload"]["native_type"] != props[1]["payload"]["native_type"]
    assert discovery.verify_application_operational_ir_projection(projection, source_model=model)["status"] == "CANDIDATE_STRUCTURE_VERIFIED"


def test_application_ir_checks_known_relation_domains_and_ranges_after_rehash():
    from copy import deepcopy
    model = {"schema": "P1_COM_TYPELIB_DESCRIPTION_V1", "types_returned": [
        {"name": "Thing", "guid": "{A}", "methods": [{"name": "Read", "return_type_tag": "HRESULT", "parameters": []}],
         "properties_or_fields": []}]}
    projection = discovery.application_model_to_operational_ir(model, source_ref="lab:com:domains")["projection"]
    invalid = deepcopy(projection)
    relation = next(r for r in invalid["relations"] if r["relationship"] == "DECLARES_METHOD")
    relation["to_node"] = next(n["node_id"] for n in invalid["nodes"] if n["node_kind"] == "COM_TYPELIB_RETURN_SIGNATURE")
    with pytest.raises(ValueError, match="RELATION_NODE_INCOMPATIBLE"):
        discovery.verify_application_operational_ir_projection(_rehash_application_projection(invalid))


def _application_ir_vocabulary_fixture(source_ref="lab:vocab"):
    model = {"schema": "P1_COM_TYPELIB_DESCRIPTION_V1", "types_returned": [
        {"name": "Thing", "guid": "{A}", "methods": [], "properties_or_fields": []}]}
    return discovery.application_model_to_operational_ir(model, source_ref=source_ref)["projection"]


def test_application_ir_rejects_duplicate_ids_before_dictionary_overwrite():
    from copy import deepcopy
    projection = _application_ir_vocabulary_fixture()
    duplicate = deepcopy(projection)
    duplicate["nodes"].append(deepcopy(duplicate["nodes"][0]))
    with pytest.raises(ValueError, match="NODE_ID_DUPLICATE"):
        discovery.verify_application_operational_ir_projection(_rehash_application_projection(duplicate))


def test_application_ir_rejects_unqualified_fake_node_kind_after_rehash():
    from copy import deepcopy
    projection = _application_ir_vocabulary_fixture()
    bad_kind = deepcopy(projection)
    bad_kind["nodes"][0]["node_kind"] = "FAKE"
    with pytest.raises(ValueError, match="NODE_KIND_UNKNOWN"):
        discovery.verify_application_operational_ir_projection(_rehash_application_projection(bad_kind))


def test_application_ir_rejects_unqualified_fake_epistemic_status_after_rehash():
    from copy import deepcopy
    projection = _application_ir_vocabulary_fixture()
    bad_status = deepcopy(projection)
    bad_status["nodes"][0]["epistemic_status"] = "FAKE"
    with pytest.raises(ValueError, match="EPISTEMIC_STATUS_UNKNOWN"):
        discovery.verify_application_operational_ir_projection(_rehash_application_projection(bad_status))


def test_application_ir_rejects_unqualified_fake_relation_after_rehash():
    from copy import deepcopy
    relation_model = {"schema": "P1_COM_TYPELIB_DESCRIPTION_V1", "types_returned": [
        {"name": "Thing", "guid": "{A}", "methods": [{"name": "Read", "return_type_tag": "HRESULT", "parameters": []}],
         "properties_or_fields": []}]}
    with_relation = discovery.application_model_to_operational_ir(relation_model, source_ref="lab:fake-relation")['projection']
    bad_relation = deepcopy(with_relation)
    bad_relation['relations'][0]['relationship'] = 'FAKE'
    with pytest.raises(ValueError, match="RELATION_UNKNOWN"):
        discovery.verify_application_operational_ir_projection(_rehash_application_projection(bad_relation))


def test_application_ir_rejects_unknown_relation_and_does_not_upgrade_declared_extension():
    from copy import deepcopy
    no_edges = {"schema": "P1_COM_TYPELIB_DESCRIPTION_V1", "types_returned": [
        {"name": "Thing", "guid": "{A}", "methods": [], "properties_or_fields": []}]}
    projection = discovery.application_model_to_operational_ir(no_edges, source_ref="lab:extension")["projection"]
    relation_model = {"schema": "P1_COM_TYPELIB_DESCRIPTION_V1", "types_returned": [
        {"name": "Thing", "guid": "{A}", "methods": [{"name": "Read", "return_type_tag": "HRESULT", "parameters": []}],
         "properties_or_fields": []}]}
    with_relation = discovery.application_model_to_operational_ir(relation_model, source_ref="lab:extension:relation")["projection"]
    unknown_relation = deepcopy(with_relation)
    unknown_relation["relations"][0]["relationship"] = "FAKE"
    with pytest.raises(ValueError, match="RELATION_UNKNOWN"):
        discovery.verify_application_operational_ir_projection(_rehash_application_projection(unknown_relation))

    declared_kind = deepcopy(projection)
    declared_kind["nodes"][0]["node_kind"] = "EXPERIMENTAL_ENTITY"
    declared_kind["declared_extensions"] = [{"extension_id": "ext-kind-1", "kind": "NODE_KIND",
        "value": "EXPERIMENTAL_ENTITY", "domain_node_kinds": [], "range_node_kinds": [],
        "qualification_status": "DECLARED_UNQUALIFIED", "evidence_refs": ["candidate-profile:test-1"]}]
    result = discovery.verify_application_operational_ir_projection(_rehash_application_projection(declared_kind))
    assert result["status"] == "CANDIDATE_STRUCTURE_VALIDATED_WITH_DECLARED_UNQUALIFIED_EXTENSIONS"
    assert result["qualification"] == "PARTIAL_EXTENSION_UNQUALIFIED"
    assert result["used_declared_extensions"] == ["ext-kind-1"]

    declared_relation = deepcopy(with_relation)
    declared_relation["relations"][0]["relationship"] = "EXPERIMENTAL_RELATION"
    declared_relation["declared_extensions"] = [{"extension_id": "ext-rel-1", "kind": "RELATION",
        "value": "EXPERIMENTAL_RELATION", "domain_node_kinds": ["COM_TYPELIB_TYPE"],
        "range_node_kinds": ["COM_TYPELIB_METHOD"], "qualification_status": "DECLARED_UNQUALIFIED",
        "evidence_refs": ["candidate-profile:test-2"]}]
    result = discovery.verify_application_operational_ir_projection(_rehash_application_projection(declared_relation))
    assert result["status"] == "CANDIDATE_STRUCTURE_VALIDATED_WITH_DECLARED_UNQUALIFIED_EXTENSIONS"
    assert result["qualified_builtin_relation_count"] == len(declared_relation["relations"]) - 1

    forged_qualification = deepcopy(declared_relation)
    forged_qualification["declared_extensions"][0]["qualification_status"] = "PROFILE_QUALIFIED"
    with pytest.raises(ValueError, match="EXTENSION_DECLARATION_INVALID"):
        discovery.verify_application_operational_ir_projection(_rehash_application_projection(forged_qualification))


def test_token_sequence_alone_does_not_preserve_native_type_but_candidate_complement_does():
    def project(native_type):
        model = {"schema": "P1_COM_TYPELIB_DESCRIPTION_V1", "types_returned": [
            {"name": "Thing", "guid": "{A}", "methods": [], "properties_or_fields": [
                {"name": "Value", "type": native_type}]}]}
        return discovery.application_model_to_operational_ir(model, source_ref="lab:expressivity")["projection"]
    integer = project("I4")
    string = project("BSTR")
    assert [n["primitive"] for n in integer["nodes"]] == [n["primitive"] for n in string["nodes"]]
    int_value = next(n for n in integer["nodes"] if n["node_kind"] == "COM_TYPELIB_PROPERTY")
    str_value = next(n for n in string["nodes"] if n["node_kind"] == "COM_TYPELIB_PROPERTY")
    assert int_value["payload"]["native_type"] == "I4"
    assert str_value["payload"]["native_type"] == "BSTR"
    assert integer["ir_alphabet"] == string["ir_alphabet"]


def test_dbus_synthetic_gio_service_introspection_call_return_signal_and_state():
    import shutil
    if not shutil.which("wsl.exe"):
        pytest.skip("WSL unavailable")
    trace = discovery.run_wsl_dbus_synthetic_lab_profile()
    assert trace["service"] == "org.example.ObsidiaP1Lab"
    assert trace["other_services_contacted"] is False
    assert trace["arbitrary_methods_invoked"] is False
    statuses = {event["primitive"]: event["status"] for event in trace["events"]}
    assert statuses == {"CALL": "LAB_INVOCATION_OBSERVED", "RETURN": "NATIVE_METHOD_RETURN_OBSERVED",
                        "EVENT": "NATIVE_SIGNAL_OBSERVED", "STATE": "NATIVE_PROPERTY_READ_OBSERVED"}
    assert trace["native_gio_validation"]["status"] == "NATIVE_PARSE_ACCEPTED"
    projected = discovery.application_model_to_operational_ir(trace["contract"], source_ref="wsl:lab:contract")
    assert any(node["primitive"] == "CALL" for node in projected["projection"]["nodes"])
    observed_projection = discovery.application_model_to_operational_ir(trace, source_ref="wsl:lab:trace")
    assert {node["primitive"] for node in observed_projection["projection"]["nodes"]} >= {"CALL", "RETURN", "EVENT", "STATE", "TIME"}
    relations = observed_projection["projection"]["relations"]
    assert {relation["relationship"] for relation in relations} >= {
        "LAB_HARNESS_ASSOCIATED_RESPONSE", "LAB_HARNESS_ASSOCIATED_SIGNAL",
        "LAB_HARNESS_ASSOCIATED_RESULT_STATE", "CAPTURE_WINDOW_CONTAINS",
        "NEXT_IN_LAB_CAPTURE_ORDER_NOT_CAUSALITY"}
    assert all(relation["causality"] == "NOT_ASSERTED" for relation in relations)
    assert discovery.verify_application_operational_ir_projection(
        observed_projection["projection"], source_model=trace)["status"] == "CANDIDATE_STRUCTURE_VERIFIED"


def test_wsl_atspi_capture_reports_native_registry_and_tree_without_invoking_actions():
    import shutil
    if not shutil.which("wsl.exe"):
        pytest.skip("WSL unavailable")
    result = discovery.discover_wsl_atspi_tree()
    model = result["model"]
    assert model["provider"] == "NATIVE_PYATSPI_AND_GI_ATSPI"
    assert model["actions_invoked"] is False
    assert model["authority"]["allowed_to_act"] is False
    assert decode_ir_to_value(result["ir"]) == model
    operational = discovery.application_model_to_operational_ir(model, source_ref="wsl:atspi")
    assert operational["projection"]["ir_alphabet"] == sorted(
        ["VALUE", "STATE", "READ", "WRITE", "FLOW", "COND", "LOOP", "CALL", "RETURN", "EVENT", "TIME", "ERROR"])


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
    projection = discovery.application_model_to_operational_ir(result, source_ref="windows:stdole")
    assert {node["primitive"] for node in projection["projection"]["nodes"]} >= {"STATE", "CALL"}
    assert projection["projection"]["authority"]["allowed_to_act"] is False


def test_windows_etw_provider_catalog_and_event_schema_read_without_trace_session():
    import shutil
    if not shutil.which("logman.exe") or not shutil.which("wevtutil.exe"):
        pytest.skip("Windows ETW metadata tools unavailable")
    catalog = discovery.discover_windows_etw_provider_catalog(max_providers=64)
    assert catalog["provider_count_reported"] > 0
    assert catalog["trace_session_started"] is False
    model = discovery.describe_windows_etw_provider("Microsoft-Windows-Kernel-Process")
    assert model["provider"]["name"] == "Microsoft-Windows-Kernel-Process"
    assert model["event_descriptors_returned"] > 0
    assert model["trace_session_started"] is False and model["event_data_captured"] is False
    projection = discovery.application_model_to_operational_ir(model, source_ref="windows:etw:kernel-process")
    assert {node["primitive"] for node in projection["projection"]["nodes"]} >= {"STATE", "EVENT"}
    assert all(node["epistemic_status"] != "OBSERVED_IN_LOCAL_LAB" for node in projection["projection"]["nodes"])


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
    operational = discovery.application_model_to_operational_ir(model, source_ref="lab:uia")
    assert {node["primitive"] for node in operational["projection"]["nodes"]} >= {"STATE", "CALL"}
    assert all(node["epistemic_status"] != "OBSERVED_IN_LOCAL_LAB" for node in operational["projection"]["nodes"])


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
    projected = discovery.application_model_to_operational_ir(result, source_ref="wsl:gi:Gio")
    assert {node["primitive"] for node in projected["projection"]["nodes"]} >= {"STATE", "CALL", "RETURN"}
    with pytest.raises(ValueError, match="GI_NAMESPACE_NOT_ALLOWLISTED"):      # décision du Fondateur du 28/12 : liste déclarée
        discovery.discover_wsl_gobject_namespace("Gtk")
    gtk = discovery.discover_wsl_gobject_namespace("Gtk", declared=("Gtk",))
    if gtk["status"] == "GI_TYPELIB_METADATA_READ":
        assert gtk["namespace"] == "Gtk"
        assert gtk["types"]
        assert gtk["constructors_called"] is False
        assert gtk["members_invoked"] is False
    else:
        assert gtk["status"] == "TYPELIB_UNAVAILABLE"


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
    projected = discovery.application_model_to_operational_ir(result, source_ref="windows:winmd")
    assert any(node["primitive"] == "CALL" for node in projected["projection"]["nodes"])

