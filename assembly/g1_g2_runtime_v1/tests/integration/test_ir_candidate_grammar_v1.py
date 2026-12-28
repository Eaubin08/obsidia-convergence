from __future__ import annotations

import sys
import shutil
from pathlib import Path

import pytest

RUNTIME = Path(__file__).resolve().parents[2]
if str(RUNTIME) not in sys.path:
    sys.path.insert(0, str(RUNTIME))

import obsidia_application_model_discovery_v1 as discovery
import obsidia_ir_candidate_grammar_v1 as grammar
import obsidia_binary_representation_v1 as binary
import obsidia_ir_relation_algebra_candidate_v1 as relations
from obsidia_representation_learning_v1 import run_learning_demonstrator
from obsidia_ir_model_comparison_v1 import run_model_comparison
from obsidia_native_formation_law_extraction_v1 import common_ordered_signature


INT = grammar.TypeExpr(grammar.TypeKind.SCALAR, "integer")


def _value(scope: str, local_id: str, type_expr=INT, atom: int = 0):
    return grammar.Term(grammar.Identity(scope, local_id), "VALUE", grammar.TermSort.VALUE,
                        grammar.Epistemic.DECLARED_NOT_EXECUTED, "fixture:typed-grammar", type_expr,
                        attributes=(grammar.Attribute("literal", grammar.Atom("INTEGER", atom)),))


def test_candidate_grammar_keeps_historical_alphabet_and_structurally_roundtrips_operator_terms():
    left = _value("module:f", "lhs", atom=2)
    right = _value("module:f", "rhs", atom=3)
    add = grammar.Term(grammar.Identity("module:f", "sum"), "VALUE", grammar.TermSort.OPERATION,
                       grammar.Epistemic.DECLARED_NOT_EXECUTED, "fixture:typed-grammar", None,
                       grammar.Operator(grammar.OperatorKind.ARITHMETIC_BINARY, "add", (
                           grammar.Argument(0, grammar.Identity("module:f", "lhs").qualified_id, grammar.ArgumentMode.IN),
                           grammar.Argument(1, grammar.Identity("module:f", "rhs").qualified_id, grammar.ArgumentMode.IN)), result_type=INT))
    graph = grammar.Graph((left, right, add), (
        grammar.Relation(grammar.Identity("module:f", "sum").qualified_id, grammar.Identity("module:f", "lhs").qualified_id, grammar.RelationKind.DATA_DEPENDENCY,
                         grammar.Epistemic.DECLARED_NOT_EXECUTED),
        grammar.Relation(grammar.Identity("module:f", "sum").qualified_id, grammar.Identity("module:f", "rhs").qualified_id, grammar.RelationKind.DATA_DEPENDENCY,
                         grammar.Epistemic.DECLARED_NOT_EXECUTED),
    ))
    result = grammar.canonical_roundtrip(graph)
    assert result["source_and_reconstructed_structure_equal"] is True
    assert result["byte_identity_claimed"] is False
    assert result["graph"].terms[2].operator.kind is grammar.OperatorKind.ARITHMETIC_BINARY
    assert set(grammar.graph_to_data(graph)["alphabet"]) == grammar.HISTORICAL_TOKENS
    assert len(grammar.HISTORICAL_TOKENS) == 12


def test_scoped_identity_allows_same_local_name_but_rejects_duplicate_within_scope():
    left = _value("interface:A", "Ping")
    right = _value("interface:B", "Ping")
    assert grammar.validate_graph(grammar.Graph((left, right)))["unique_scoped_identities"] == 2
    with pytest.raises(grammar.GrammarError, match="IDENTITY_DUPLICATE_IN_SCOPE"):
        grammar.validate_graph(grammar.Graph((left, left)))


def test_candidate_grammar_rejects_operand_type_collision_and_bad_relation_domain():
    left = _value("f", "x", INT, 1)
    text_type = grammar.TypeExpr(grammar.TypeKind.SCALAR, "utf8")
    right = _value("f", "y", text_type, 1)
    add = grammar.Term(grammar.Identity("f", "z"), "VALUE", grammar.TermSort.OPERATION,
                       grammar.Epistemic.DECLARED_NOT_EXECUTED, "fixture:typed-grammar", None,
                       grammar.Operator(grammar.OperatorKind.ARITHMETIC_BINARY, "add", (
                           grammar.Argument(0, grammar.Identity("f", "x").qualified_id, grammar.ArgumentMode.IN),
                           grammar.Argument(1, grammar.Identity("f", "y").qualified_id, grammar.ArgumentMode.IN))))
    with pytest.raises(grammar.GrammarError, match="ARITHMETIC_OPERAND_TYPES_INCOMPATIBLE"):
        grammar.validate_graph(grammar.Graph((left, right, add)))
    with pytest.raises(grammar.GrammarError, match="RELATION_DOMAIN_RANGE_INVALID"):
        grammar.validate_graph(grammar.Graph((left, right), (
            grammar.Relation(grammar.Identity("f", "x").qualified_id, grammar.Identity("f", "y").qualified_id, grammar.RelationKind.INHERITS,
                             grammar.Epistemic.DECLARED_NOT_EXECUTED),)))


def test_declaration_and_invocation_are_distinct_epistemic_productions():
    instance = grammar.Term(grammar.Identity("scope:object", "o1"), "STATE", grammar.TermSort.ENTITY,
                            grammar.Epistemic.DECLARED_NOT_EXECUTED, "fixture:declared")
    declaration = grammar.Term(grammar.Identity("scope:iface", "Run"), "CALL", grammar.TermSort.OPERATION,
                               grammar.Epistemic.DECLARED_NOT_EXECUTED, "fixture:declared",
                               operator=grammar.Operator(grammar.OperatorKind.METHOD_DECLARATION, "Run", ()))
    invocation = grammar.Term(grammar.Identity("scope:trace", "call-1"), "CALL", grammar.TermSort.OPERATION,
                              grammar.Epistemic.INVOCATION_OBSERVED, "fixture:trace",
                              operator=grammar.Operator(grammar.OperatorKind.METHOD_INVOCATION, "Run", (),
                                                        target_id=grammar.Identity("scope:object", "o1").qualified_id))
    assert grammar.validate_graph(grammar.Graph((instance, declaration, invocation)))["operator_terms"] == 2
    forged = grammar.Term(invocation.identity, invocation.primitive, invocation.sort,
                          grammar.Epistemic.DECLARED_NOT_EXECUTED, invocation.source_ref,
                          operator=invocation.operator)
    with pytest.raises(grammar.GrammarError, match="INVOCATION_STATUS_CONTRADICTS_DECLARATION"):
        grammar.validate_graph(grammar.Graph((instance, declaration, forged)))


def test_relation_causality_and_equivalence_require_bounded_evidence():
    a = _value("f", "a")
    b = _value("f", "b")
    with pytest.raises(grammar.GrammarError, match="CAUSAL_RELATION_REQUIRES_DEMONSTRATED_EVIDENCE"):
        grammar.validate_graph(grammar.Graph((a, b), (
            grammar.Relation(grammar.Identity("f", "a").qualified_id, grammar.Identity("f", "b").qualified_id, grammar.RelationKind.CAUSES,
                             grammar.Epistemic.DECLARED_NOT_EXECUTED),)))
    with pytest.raises(grammar.GrammarError, match="EQUIVALENCE_REQUIRES_FIDELITY_SCOPE"):
        grammar.validate_graph(grammar.Graph((a, b), (
            grammar.Relation(grammar.Identity("f", "a").qualified_id, grammar.Identity("f", "b").qualified_id, grammar.RelationKind.EQUIVALENT_TO,
                             grammar.Epistemic.UNKNOWN),)))


def test_native_dbus_contract_roundtrips_through_grammar_then_native_reconstructor():
    xml = '''<node name="/org/example/Lab">
      <annotation name="org.example.root" value="lab"/>
      <interface name="org.example.Lab">
        <annotation name="org.example.iface" value="v1"/>
        <method name="Apply">
          <arg name="input" type="s" direction="in"/>
          <arg name="result" type="s" direction="out"/>
          <annotation name="org.freedesktop.DBus.Method.NoReply" value="false"/>
        </method>
        <signal name="Changed"><arg name="revision" type="u"/></signal>
        <property name="Mode" type="s" access="read"/>
      </interface>
      <node name="Child"><interface name="org.example.Child"/></node>
    </node>'''
    parsed = discovery.parse_dbus_introspection_xml(xml, source_ref="fixture:dbus-native")
    graph = grammar.graph_from_native_tree(parsed["contract"], scope="dbus-contract",
                                          source_ref="fixture:dbus-native")
    rebuilt_contract = grammar.native_tree_from_graph(graph)
    assert rebuilt_contract == parsed["contract"]
    rebuilt = discovery.reconstruct_dbus_introspection_xml(rebuilt_contract)
    assert rebuilt["structural_roundtrip"] is True
    assert rebuilt["method_invoked"] is False and rebuilt["object_created"] is False
    if shutil.which("wsl.exe"):
        native = discovery.validate_dbus_introspection_with_gio(rebuilt["xml"])
        assert native["status"] == "NATIVE_PARSE_ACCEPTED"


def test_native_tree_roundtrip_preserves_types_relations_and_container_shape_without_source_copy():
    source = {"name": "Thing", "types": ["i32", "utf8"], "optional": None,
              "flags": {"read": True, "write": False}, "ratio": 1.25}
    graph = grammar.graph_from_native_tree(source, scope="contract:one", source_ref="fixture:native-tree")
    rebuilt = grammar.native_tree_from_graph(grammar.graph_from_data(grammar.graph_to_data(graph)))
    assert rebuilt == source
    assert len(graph.relations) == len(graph.terms) - 1
    assert all(term.source_ref == "fixture:native-tree" for term in graph.terms)


def test_native_tree_reverse_rejects_member_name_that_disagrees_with_scoped_identity():
    graph = grammar.graph_from_native_tree({"a": 1}, scope="contract", source_ref="fixture:path-consistency")
    terms = list(graph.terms)
    child = terms[1]
    attributes = tuple(grammar.Attribute("member_name", grammar.Atom("STRING", "forged"))
                       if attribute.name == "member_name" else attribute for attribute in child.attributes)
    terms[1] = grammar.Term(child.identity, child.primitive, child.sort, child.epistemic,
                            child.source_ref, child.type_expr, child.operator, attributes)
    tampered = grammar.Graph(tuple(terms), graph.relations)
    with pytest.raises(grammar.GrammarError, match="NATIVE_TREE_MEMBER_IDENTITY_MISMATCH"):
        grammar.native_tree_from_graph(tampered)


def test_scoped_path_identity_escapes_native_keys_to_prevent_collisions():
    source = {"a/k:b": 1, "a": {"b": 2}, "scope::x": 3}
    graph = grammar.graph_from_native_tree(source, scope="scope:with::delimiter", source_ref="fixture:escaped-keys")
    assert grammar.native_tree_from_graph(graph) == source
    keys = [term.identity.qualified_id for term in graph.terms]
    assert len(keys) == len(set(keys))


def test_native_tree_refuses_cycles_and_unrepresented_python_values():
    cycle = []
    cycle.append(cycle)
    # Cyclic Python inputs are not JSON-compatible and are rejected by the finite tree walker.
    with pytest.raises(grammar.GrammarError, match="NATIVE_TREE_CYCLE"):
        grammar.graph_from_native_tree(cycle, scope="x", source_ref="fixture:cycle")
    with pytest.raises(grammar.GrammarError, match="NATIVE_TREE_VALUE_UNSUPPORTED"):
        grammar.graph_from_native_tree({"x": object()}, scope="x", source_ref="fixture:object")


def test_serialized_candidate_grammar_rejects_unmodeled_fields():
    value = _value("f", "v")
    data = grammar.graph_to_data(grammar.Graph((value,)))
    data["terms"][0]["unmodeled_semantics"] = "opaque"
    with pytest.raises(grammar.GrammarError, match="SERIALIZED_TERM_FIELDS_INVALID"):
        grammar.graph_from_data(data)


def test_candidate_grammar_has_a_forming_production_for_each_historical_token():
    coverage = grammar.historical_token_grammar_coverage()
    assert coverage["covered_count"] == 12
    assert coverage["uncovered"] == []
    assert coverage["canonical_alphabet_changed"] is False
    examples = {
        "VALUE": (grammar.TermSort.VALUE, grammar.Epistemic.DECLARED_NOT_EXECUTED),
        "STATE": (grammar.TermSort.STATE, grammar.Epistemic.STATE_OBSERVED),
        "READ": (grammar.TermSort.OPERATION, grammar.Epistemic.DECLARED_NOT_EXECUTED),
        "WRITE": (grammar.TermSort.OPERATION, grammar.Epistemic.DECLARED_NOT_EXECUTED),
        "FLOW": (grammar.TermSort.OPERATION, grammar.Epistemic.DECLARED_NOT_EXECUTED),
        "COND": (grammar.TermSort.EXPRESSION, grammar.Epistemic.DECLARED_NOT_EXECUTED),
        "LOOP": (grammar.TermSort.OPERATION, grammar.Epistemic.DECLARED_NOT_EXECUTED),
        "CALL": (grammar.TermSort.OPERATION, grammar.Epistemic.DECLARED_NOT_EXECUTED),
        "RETURN": (grammar.TermSort.OPERATION, grammar.Epistemic.DECLARED_NOT_EXECUTED),
        "EVENT": (grammar.TermSort.EVENT, grammar.Epistemic.EVENT_DECLARED),
        "TIME": (grammar.TermSort.EVENT, grammar.Epistemic.DECLARED_NOT_EXECUTED),
        "ERROR": (grammar.TermSort.EVENT, grammar.Epistemic.ERROR_OBSERVED),
    }
    terms = tuple(grammar.Term(grammar.Identity("token-coverage", token), token, sort, status,
                               "fixture:token-coverage") for token, (sort, status) in examples.items())
    assert grammar.validate_graph(grammar.Graph(terms))["terms"] == 12


def test_binary_native_value_type_mismatch_is_rejected_before_reverse():
    graph = grammar.graph_from_native_tree({"a": 1}, scope="typed", source_ref="fixture:typed-value")
    terms = list(graph.terms)
    scalar = terms[-1]
    terms[-1] = grammar.Term(scalar.identity, scalar.primitive, scalar.sort, scalar.epistemic,
                             scalar.source_ref, grammar.TypeExpr(grammar.TypeKind.SCALAR, "boolean"),
                             scalar.operator, scalar.attributes)
    with pytest.raises(grammar.GrammarError, match="NATIVE_VALUE_TYPE_MISMATCH"):
        grammar.validate_graph(grammar.Graph(tuple(terms), graph.relations))
    decimal_graph = grammar.graph_from_native_tree({"x": 1.25}, scope="decimal", source_ref="fixture:decimal")
    decimal_terms = list(decimal_graph.terms)
    leaf = decimal_terms[-1]
    decimal_terms[-1] = grammar.Term(leaf.identity, leaf.primitive, leaf.sort, leaf.epistemic,
                                    leaf.source_ref, leaf.type_expr, leaf.operator,
                                    (grammar.Attribute("native_value", grammar.Atom("DECIMAL", "not-a-number")),
                                     *leaf.attributes[1:]))
    with pytest.raises(grammar.GrammarError, match="NATIVE_VALUE_TYPE_MISMATCH"):
        grammar.validate_graph(grammar.Graph(tuple(decimal_terms), decimal_graph.relations))


def test_arithmetic_operator_arity_result_and_semantics_are_strict():
    a, b, c = (_value("arith", name, INT, i) for i, name in enumerate(("a", "b", "c")))
    def operation(name, args, result=INT):
        return grammar.Term(grammar.Identity("arith", "op"), "VALUE", grammar.TermSort.OPERATION,
                            grammar.Epistemic.DECLARED_NOT_EXECUTED, "fixture:arith",
                            operator=grammar.Operator(grammar.OperatorKind.ARITHMETIC_BINARY, name,
                                                      tuple(grammar.Argument(i, term.identity.qualified_id,
                                                                             grammar.ArgumentMode.IN)
                                                            for i, term in enumerate(args)), result_type=result))
    with pytest.raises(grammar.GrammarError, match="OPERATOR_ARITY_INVALID"):
        grammar.validate_graph(grammar.Graph((a, b, c, operation("add", (a, b, c)))))
    with pytest.raises(grammar.GrammarError, match="ARITHMETIC_RESULT_TYPE_INCOMPATIBLE"):
        grammar.validate_graph(grammar.Graph((a, b, operation("sub", (a, b),
                                                              grammar.TypeExpr(grammar.TypeKind.SCALAR, "i64")))))
    string_a, string_b = _value("str", "a", grammar.TypeExpr(grammar.TypeKind.SCALAR, "string")), \
                         _value("str", "b", grammar.TypeExpr(grammar.TypeKind.SCALAR, "string"))
    string_add = grammar.Term(grammar.Identity("str", "op"), "VALUE", grammar.TermSort.OPERATION,
                              grammar.Epistemic.DECLARED_NOT_EXECUTED, "fixture:string-add",
                              operator=grammar.Operator(grammar.OperatorKind.ARITHMETIC_BINARY, "add", (
                                  grammar.Argument(0, string_a.identity.qualified_id, grammar.ArgumentMode.IN),
                                  grammar.Argument(1, string_b.identity.qualified_id, grammar.ArgumentMode.IN)),
                                  result_type=grammar.TypeExpr(grammar.TypeKind.SCALAR, "string")))
    with pytest.raises(grammar.GrammarError, match="ARITHMETIC_OPERAND_TYPES_INCOMPATIBLE"):
        grammar.validate_graph(grammar.Graph((string_a, string_b, string_add)))
    i32 = grammar.TypeExpr(grammar.TypeKind.SCALAR, "i32")
    bounded_left, bounded_right = _value("bounded", "a", i32), _value("bounded", "b", i32)
    bounded_add = grammar.Term(grammar.Identity("bounded", "add"), "VALUE", grammar.TermSort.OPERATION,
                               grammar.Epistemic.DECLARED_NOT_EXECUTED, "fixture:bounded-add",
                               operator=grammar.Operator(grammar.OperatorKind.ARITHMETIC_BINARY, "add", (
                                   grammar.Argument(0, bounded_left.identity.qualified_id, grammar.ArgumentMode.IN),
                                   grammar.Argument(1, bounded_right.identity.qualified_id, grammar.ArgumentMode.IN)),
                                   result_type=i32))
    with pytest.raises(grammar.GrammarError, match="ARITHMETIC_TYPE_SEMANTICS_UNQUALIFIED"):
        grammar.validate_graph(grammar.Graph((bounded_left, bounded_right, bounded_add)))


def test_binary_encoders_qualify_integer_text_and_float_profiles_separately():
    encoded_i = binary.encode_integer(-1234567, 32, signed=True, byteorder="little")
    assert binary.decode_integer(bytes.fromhex(encoded_i.encoded_hex), 32, signed=True,
                                 byteorder="little").value == -1234567
    text = "format λ🙂"
    encoded_text = binary.encode_text(text)
    assert binary.decode_text(bytes.fromhex(encoded_text.encoded_hex)).value == text
    rounded = binary.encode_float(1.0 / 10.0, 32, byteorder="big")
    assert rounded.fidelity == "ROUNDED_VALUE"
    assert rounded.losses == ("SOURCE_VALUE_ROUNDED_TO_TARGET_IEEE_WIDTH",)
    source_integer = 2**53 + 1
    rounded_integer = binary.encode_float(source_integer, 64, byteorder="little")
    assert rounded_integer.value == float(2**53)
    assert rounded_integer.fidelity == "ROUNDED_VALUE"
    assert rounded_integer.losses == ("INTEGER_ROUNDED_DURING_SOURCE_TO_BINARY64_CONVERSION",)
    expected_source_digest = binary.canonical_json_sha256({"kind": "INTEGER", "sign": 1,
                                                            "magnitude_hex": source_integer.to_bytes(7, "big").hex()})
    assert rounded_integer.source_sha256 == expected_source_digest
    assert rounded_integer.constraints[-2:] == ("source_digest=typed-preconversion-value",
                                                 "intermediate_binary64=rounded")
    target_rounded_integer = binary.encode_float(2**24 + 1, 32, byteorder="little")
    assert target_rounded_integer.losses == ("SOURCE_VALUE_ROUNDED_TO_TARGET_IEEE_WIDTH",)
    assert target_rounded_integer.constraints[-1] == "intermediate_binary64=exact"
    with pytest.raises(binary.BinaryRepresentationError, match="FLOAT_SOURCE_TO_BINARY64_OVERFLOW"):
        binary.encode_float(2**20000, 64, byteorder="little")
    with pytest.raises(binary.BinaryRepresentationError, match="FLOAT_OUT_OF_PROFILE_RANGE"):
        binary.encode_float(1e300, 32, byteorder="little")
    with pytest.raises(binary.BinaryRepresentationError, match="INTEGER_OUT_OF_PROFILE_RANGE"):
        binary.encode_integer(256, 8, signed=False, byteorder="big")
    with pytest.raises(binary.BinaryRepresentationError, match="TEXT_DECODING_REJECTED"):
        binary.decode_text(b"\xff", encoding="utf-8")


def test_unsigned_binary_bit_law_matches_octet_codec_exhaustively_for_u8():
    for value in range(256):
        bits = binary.encode_unsigned_bits(value, 8)
        assert binary.decode_unsigned_bits(bits) == value
        packed = binary.pack_lsb_bits_to_octets(bits)
        assert packed == value.to_bytes(1, "little", signed=False)
    for value in (0, 1, 0x12345678, 0xFFFFFFFF):
        bits = binary.encode_unsigned_bits(value, 32)
        assert binary.decode_unsigned_bits(bits) == value
        assert binary.pack_lsb_bits_to_octets(bits) == value.to_bytes(4, "little", signed=False)


def test_transformation_law_composition_checks_contract_seams_and_propagates_losses():
    registry = binary.TransformationLawRegistry()
    registry.register(binary.TransformationLaw("a-b", "A", "B", ("pA",), ("qB",), ("type-preserved",),
                                               ("loss-x",), None, "EMPIRICAL_PROFILE", "fixture:a-b", "PROFILE_QUALIFIED"))
    registry.register(binary.TransformationLaw("b-c", "B", "C", ("pB",), ("qC",), ("type-preserved",),
                                               ("loss-y",), None, "EMPIRICAL_PROFILE", "fixture:b-c", "PROFILE_QUALIFIED"))
    result = registry.compose(("a-b", "b-c"))
    assert result.status == "COMPOSITION_CANDIDATE_PRECONDITION_UNKNOWN"
    assert result.seam_obligations == ("OPEN:b-c:pB",)
    assert result.declared_qualifications == ("PROFILE_QUALIFIED", "PROFILE_QUALIFIED")
    assert result.invariants == ("type-preserved",)
    assert result.losses == ("loss-x", "loss-y")
    assert result.preconditions == ("pA", "OPEN:b-c:pB")
    opaque = binary._seam_predicate_outcome(("value>0",), "value>0")
    assert opaque == "OPEN_PREDICATE_LANGUAGE_UNSUPPORTED"
    registry.register(binary.TransformationLaw("x-z", "X", "Z", (), (), (), (), None,
                                               "HYPOTHESIS", "hypothesis:x-z", "CANDIDATE"))
    with pytest.raises(binary.BinaryRepresentationError, match="TRANSFORMATION_CONTRACT_DISCONTINUITY"):
        registry.compose(("a-b", "x-z"))


def test_transformation_law_composition_rejects_contradictory_preconditions_and_unverified_claims():
    registry = binary.TransformationLawRegistry()
    registry.register(binary.TransformationLaw("A-to-X", "A", "X", (), ("value==1",), (), (), None,
                                               "EMPIRICAL_PROFILE", "fixture:source-a", "PROFILE_QUALIFIED"))
    registry.register(binary.TransformationLaw("X-to-B", "X", "B", ("value==2",), ("result==true",), (), (), None,
                                               "EMPIRICAL_PROFILE", "fixture:source-b", "PROFILE_QUALIFIED"))
    contradictory = registry.compose(("A-to-X", "X-to-B"))
    assert contradictory.status == "COMPOSITION_REFUSED_PRECONDITION_CONTRADICTION"
    assert contradictory.contradictions == ("X-to-B:value==2:value==1",)
    assert contradictory.profile_evidence_digests == ()

    registry.register(binary.TransformationLaw("X-to-C", "X", "C", ("value==1",), ("result==1",), (), (), None,
                                               "EMPIRICAL_PROFILE", "fixture:source-c", "PROFILE_QUALIFIED"))
    matching = registry.compose(("A-to-X", "X-to-C"))
    assert matching.status == "COMPOSITION_CANDIDATE_NOT_REPLAYED"
    assert matching.seam_obligations == ()
    assert matching.profile_evidence_digests == ()
    assert matching.declared_qualifications == ("PROFILE_QUALIFIED", "PROFILE_QUALIFIED")
    registry.qualify_profile("A-to-X", profile_id="one-value", case_manifest={"value": 1}, verifier=lambda: True)
    registry.qualify_profile("X-to-C", profile_id="one-value", case_manifest={"value": 1}, verifier=lambda: True)
    tested = registry.compose(("A-to-X", "X-to-C"))
    assert tested.status == "COMPOSITION_PROFILE_TESTED"
    assert len(tested.profile_evidence_digests) == 2
    with pytest.raises(binary.BinaryRepresentationError, match="LAW_EVIDENCE_REFERENCE_KIND_UNDECLARED"):
        registry.register(binary.TransformationLaw("fake-ref", "X", "Y", (), (), (), (), None,
                                                   "EMPIRICAL_PROFILE", "FAKE", "PROFILE_QUALIFIED"))


def test_profile_qualification_executes_verifier_and_binds_case_manifest_digest():
    registry = binary.TransformationLawRegistry()
    registry.register(binary.TransformationLaw("law", "A", "B", (), (), (), (), None,
                                               "NATIVE_CONTRACT", "contract:fixture-law", "PROFILE_QUALIFIED"))
    calls = []
    with pytest.raises(binary.BinaryRepresentationError, match="PROFILE_CHECK_NOT_PASSED"):
        registry.qualify_profile("law", profile_id="p", case_manifest={"x": 1}, verifier=lambda: False)
    registry.qualify_profile("law", profile_id="p", case_manifest={"x": 1},
                             verifier=lambda: calls.append("executed") is None)
    assert calls == ["executed"]


def test_common_ordered_signature_reuses_structure_without_equating_native_types():
    record = common_ordered_signature("COM", "{guid}:method", [
        {"native_type": {"system": "COM_VARTYPE", "name": "VT_I4"}, "direction": "IN",
         "direction_source": "ITypeInfo PARAMFLAG bits", "optional": False},
        {"native_type": {"system": "COM_VARTYPE", "name": "VT_BSTR"}, "direction": "OUT",
         "direction_source": "ITypeInfo PARAMFLAG bits", "optional": False},
    ], {"system": "COM_VARTYPE", "name": "VT_HRESULT"})
    assert record["formation_status"] == "WELL_FORMED_NATIVE_TYPES_OPAQUE"
    assert [item["position"] for item in record["parameters"]] == [0, 1]
    assert record["parameters"][0]["direction"] == "IN"
    assert record["type_equivalence_across_families"] == "NOT_ASSERTED"


def test_bounded_structural_learning_extracts_profiles_rejects_counterexamples_and_reuses_composition():
    result = run_learning_demonstrator()
    assert result["status"] == "BOUNDED_RULE_REUSE_DEMONSTRATED"
    assert result["all_positive_examples_passed"] is True
    assert result["all_counterexamples_rejected"] is True
    assert len(result["reused_compositions"]) == 2
    assert result["universal_law_claimed"] is False
    assert {rule["origin"] for rule in result["rules"]} == {"NATIVE_CONTRACT"}


def test_relation_composition_is_typed_partial_and_does_not_upgrade_order_to_causality():
    a = grammar.Term(grammar.Identity("r", "a"), "STATE", grammar.TermSort.ENTITY,
                     grammar.Epistemic.DECLARED_NOT_EXECUTED, "fixture:rel")
    b = grammar.Term(grammar.Identity("r", "b"), "STATE", grammar.TermSort.STRUCTURE,
                     grammar.Epistemic.DECLARED_NOT_EXECUTED, "fixture:rel")
    c = grammar.Term(grammar.Identity("r", "c"), "VALUE", grammar.TermSort.VALUE,
                     grammar.Epistemic.DECLARED_NOT_EXECUTED, "fixture:rel")
    terms = {term.identity.qualified_id: term for term in (a, b, c)}
    first = grammar.Relation(a.identity.qualified_id, b.identity.qualified_id,
                             grammar.RelationKind.CONTAINS, grammar.Epistemic.DECLARED_NOT_EXECUTED,
                             ("fixture:parent-child",))
    second = grammar.Relation(b.identity.qualified_id, c.identity.qualified_id,
                              grammar.RelationKind.CONTAINS, grammar.Epistemic.DECLARED_NOT_EXECUTED,
                              ("fixture:child-member",))
    composed = relations.compose_relations(first, second, terms)
    assert composed.result_kind is grammar.RelationKind.CONTAINS
    assert composed.derived_kind == "CONTAINS"
    assert composed.status == "DERIVED_RELATION_CANDIDATE_NOT_OBSERVED"
    assert composed.causal_claim is False
    assert len(relations.candidate_rules()) >= 5
    op1 = grammar.Term(grammar.Identity("r", "op1"), "FLOW", grammar.TermSort.OPERATION,
                       grammar.Epistemic.OPERATION_OBSERVED, "fixture:rel",
                       operator=grammar.Operator(grammar.OperatorKind.CUSTOM_NATIVE, "observed-step", ()))
    op2 = grammar.Term(grammar.Identity("r", "op2"), "FLOW", grammar.TermSort.OPERATION,
                       grammar.Epistemic.OPERATION_OBSERVED, "fixture:rel",
                       operator=grammar.Operator(grammar.OperatorKind.CUSTOM_NATIVE, "observed-step", ()))
    op3 = grammar.Term(grammar.Identity("r", "op3"), "FLOW", grammar.TermSort.OPERATION,
                       grammar.Epistemic.OPERATION_OBSERVED, "fixture:rel",
                       operator=grammar.Operator(grammar.OperatorKind.CUSTOM_NATIVE, "observed-step", ()))
    terms.update({term.identity.qualified_id: term for term in (op1, op2, op3)})
    order1 = grammar.Relation(op1.identity.qualified_id, op2.identity.qualified_id,
                              grammar.RelationKind.ORDERED_AFTER, grammar.Epistemic.OPERATION_OBSERVED,
                              ("trace:1",))
    order2 = grammar.Relation(op2.identity.qualified_id, op3.identity.qualified_id,
                              grammar.RelationKind.ORDERED_AFTER, grammar.Epistemic.OPERATION_OBSERVED,
                              ("trace:2",))
    order_composed = relations.compose_relations(order1, order2, terms)
    assert order_composed.result_kind is grammar.RelationKind.ORDERED_AFTER
    assert order_composed.causal_claim is False
    with pytest.raises(relations.RelationCompositionError, match="RELATION_COMPOSITION_UNDEFINED"):
        relations.compose_relations(
            grammar.Relation(a.identity.qualified_id, b.identity.qualified_id,
                             grammar.RelationKind.REFERENCES, grammar.Epistemic.UNKNOWN),
            grammar.Relation(b.identity.qualified_id, c.identity.qualified_id,
                             grammar.RelationKind.REFERENCES, grammar.Epistemic.UNKNOWN), terms)


def test_control_successor_path_derives_reachability_not_an_immediate_observed_edge():
    a = grammar.Term(grammar.Identity("r", "bb1"), "FLOW", grammar.TermSort.OPERATION,
                     grammar.Epistemic.DECLARED_NOT_EXECUTED, "fixture:rel")
    b = grammar.Term(grammar.Identity("r", "bb2"), "FLOW", grammar.TermSort.OPERATION,
                     grammar.Epistemic.DECLARED_NOT_EXECUTED, "fixture:rel")
    c = grammar.Term(grammar.Identity("r", "bb3"), "FLOW", grammar.TermSort.OPERATION,
                     grammar.Epistemic.DECLARED_NOT_EXECUTED, "fixture:rel")
    terms = {term.identity.qualified_id: term for term in (a, b, c)}
    first = grammar.Relation(a.identity.qualified_id, b.identity.qualified_id,
                             grammar.RelationKind.CONTROL_SUCCESSOR,
                             grammar.Epistemic.DECLARED_NOT_EXECUTED, ("fixture:cfg",))
    second = grammar.Relation(b.identity.qualified_id, c.identity.qualified_id,
                              grammar.RelationKind.CONTROL_SUCCESSOR,
                              grammar.Epistemic.DECLARED_NOT_EXECUTED, ("fixture:cfg",))
    derived = relations.compose_relations(first, second, terms)
    assert derived.result_kind is None
    assert derived.derived_kind == "CONTROL_REACHABILITY_CANDIDATE"
    assert derived.status == "DERIVED_RELATION_CANDIDATE_NOT_OBSERVED"
    assert derived.causal_claim is False


def test_model_a_b_c_comparison_uses_real_apis_and_does_not_score_unimplemented_c():
    result = run_model_comparison()
    assert result["model_A_historical"]["executed"] is True
    assert result["model_A_historical"]["same_value_digest"] is True
    assert result["model_B_12_tokens_plus_candidate_grammar"]["add_sub_distinct_after_projection"] is True
    assert result["model_C_extended_alphabet_candidate"]["executed"] is False
    assert result["canonical_alphabet_changed"] is False
