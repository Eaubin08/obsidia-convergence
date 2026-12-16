import unittest

from obsidia_codex2.ir_sufficiency import compare_distinctions, HISTORICAL_ALPHABET
from obsidia_codex2.ir_grammar_model import Graph, GrammarError, Relation, TypeDesc


class IRSufficiencyTests(unittest.TestCase):
    def test_historical_alphabet_is_unchanged(self):
        self.assertEqual(len(HISTORICAL_ALPHABET), 12)
        self.assertEqual(len(set(HISTORICAL_ALPHABET)), 12)

    def test_primitive_only_projection_collapses_add_and_sub(self):
        add = {"candidate_ir_primitive": "VALUE", "native_op": "ADD", "dtype": "int32"}
        sub = {"candidate_ir_primitive": "VALUE", "native_op": "SUB", "dtype": "int32"}
        result = compare_distinctions(add, sub)
        self.assertTrue(result["primitive_only_indistinguishable"])
        self.assertFalse(result["enriched_candidate_indistinguishable"])

    def test_type_and_shape_are_required_to_preserve_distinctions(self):
        signed = {"candidate_ir_primitive": "VALUE", "native_op": "CONST", "argument": 1, "dtype": "int32", "shape": []}
        unsigned = {**signed, "dtype": "uint32"}
        vector = {**signed, "shape": [4]}
        self.assertTrue(compare_distinctions(signed, unsigned)["primitive_only_indistinguishable"])
        self.assertTrue(compare_distinctions(signed, vector)["primitive_only_indistinguishable"])
        self.assertFalse(compare_distinctions(signed, unsigned)["enriched_candidate_indistinguishable"])
        self.assertFalse(compare_distinctions(signed, vector)["enriched_candidate_indistinguishable"])

    def test_relation_kind_and_effect_contract_must_not_be_erased(self):
        data_edge = {"candidate_ir_primitive": "FLOW", "relation_kinds": ["DATA_DEPENDENCY"], "effect_contract": "PURE"}
        control_edge = {"candidate_ir_primitive": "FLOW", "relation_kinds": ["CONTROL_SUCCESSOR"], "effect_contract": "PURE"}
        pure = {"candidate_ir_primitive": "VALUE", "native_op": "ADD", "effect_contract": "PURE"}
        effectful = {**pure, "effect_contract": "MEMORY_WRITE"}
        self.assertTrue(compare_distinctions(data_edge, control_edge)["primitive_only_indistinguishable"])
        self.assertFalse(compare_distinctions(data_edge, control_edge)["enriched_candidate_indistinguishable"])
        self.assertFalse(compare_distinctions(pure, effectful)["enriched_candidate_indistinguishable"])

    def test_no_claim_of_universal_sufficiency(self):
        self.assertEqual(compare_distinctions({}, {})["conclusion"], "BOUNDED_RECORD_COMPARISON_ONLY")

    def test_closed_grammar_rejects_nonhistorical_token_and_dangling_relation(self):
        graph = Graph("OBSIDIA_IR_TYPED_GRAMMAR_CANDIDATE_V1", (), (), ())
        with self.assertRaisesRegex(GrammarError, "ROOT_REFERENCE_INVALID"):
            graph.validate()

    def test_relations_remain_typed_and_nonconflated(self):
        from obsidia_codex2.ir_grammar_model import Node
        ty = TypeDesc("int", "int32", bits=32, signed=True)
        n1 = Node("a", "s", "VALUE", "CONST", ty, argument=1, effect="PURE")
        n2 = Node("b", "s", "VALUE", "ALIAS", ty, operands=("a",), argument=None,
                  effect="PURE", provenance="test:native-alias",
                  opcode_status="NATIVE_RECOGNIZED_UNQUALIFIED")
        data = Graph("OBSIDIA_IR_TYPED_GRAMMAR_CANDIDATE_V1", (n1, n2),
                     (Relation("DATA_DEPENDENCY", "b", "a", index=0),), ("b",))
        control_node = Node("b", "s", "VALUE", "ALIAS", ty, argument=None, effect="PURE",
                            provenance="test:native-alias",
                            opcode_status="NATIVE_RECOGNIZED_UNQUALIFIED")
        control = Graph("OBSIDIA_IR_TYPED_GRAMMAR_CANDIDATE_V1", (n1, control_node),
                        (Relation("CONTROL_SUCCESSOR", "b", "a", index=0),), ("b",))
        data.validate(); control.validate()
        self.assertNotEqual(data.to_record(), control.to_record())
        bad = data.to_record()
        bad["nodes"][1]["primitive"] = "FAKE"
        with self.assertRaisesRegex(GrammarError, "NON_HISTORICAL_PRIMITIVE"):
            Graph.from_record(bad)

    def test_closed_argument_algebra_rejects_untyped_payload_bag(self):
        from obsidia_codex2.ir_grammar_model import Node
        node = Node("a", "s", "VALUE", "CONST", TypeDesc("int", "int32", bits=32, signed=True),
                    argument={"anything": "goes"}, effect="PURE")
        graph = Graph("OBSIDIA_IR_TYPED_GRAMMAR_CANDIDATE_V1", (node,), (), ("a",))
        with self.assertRaisesRegex(GrammarError, "NATIVE_VALUE_NOT_IN_CLOSED_GRAMMAR"):
            graph.validate()

    def test_typed_binary_operator_checks_arity_and_operand_types(self):
        from obsidia_codex2.ir_grammar_model import Node
        i32 = TypeDesc("int", "int32", bits=32, signed=True)
        u32 = TypeDesc("int", "uint32", bits=32, signed=False)
        left = Node("a", "s", "VALUE", "CONST", i32, argument=1, effect="PURE")
        right = Node("b", "s", "VALUE", "CONST", u32, argument=1, effect="PURE")
        add = Node("c", "s", "VALUE", "ADD", i32, operands=("a", "b"), effect="PURE")
        graph = Graph("OBSIDIA_IR_TYPED_GRAMMAR_CANDIDATE_V1", (left, right, add),
                      (Relation("DATA_DEPENDENCY", "c", "a", index=0),
                       Relation("DATA_DEPENDENCY", "c", "b", index=1)), ("c",))
        with self.assertRaisesRegex(GrammarError, "BINARY_OPERAND_TYPE_MISMATCH"):
            graph.validate()

    def test_binary_operator_rejects_opaque_strings_and_wrong_result(self):
        from obsidia_codex2.ir_grammar_model import Node
        opaque = TypeDesc("opaque", "string")
        left = Node("a", "s", "VALUE", "PARAM", opaque, argument="x", effect="UNKNOWN",
                    provenance="fixture:native-param", opcode_status="NATIVE_RECOGNIZED_UNQUALIFIED")
        right = Node("b", "s", "VALUE", "PARAM", opaque, argument="y", effect="UNKNOWN",
                     provenance="fixture:native-param", opcode_status="NATIVE_RECOGNIZED_UNQUALIFIED")
        add = Node("c", "s", "VALUE", "ADD", TypeDesc("bool", "bool", bits=1),
                   operands=("a", "b"), effect="PURE")
        graph = Graph("OBSIDIA_IR_TYPED_GRAMMAR_CANDIDATE_V1", (left, right, add),
                      (Relation("DATA_DEPENDENCY", "c", "a", index=0),
                       Relation("DATA_DEPENDENCY", "c", "b", index=1)), ("c",))
        with self.assertRaisesRegex(GrammarError, "OPERATOR_OPERAND_TYPE_INCOMPATIBLE"):
            graph.validate()

    def test_historical_error_primitive_cannot_label_a_constant(self):
        from obsidia_codex2.ir_grammar_model import Node
        node = Node("x", "s", "ERROR", "CONST", TypeDesc("int", "int8", bits=8, signed=True),
                    argument=1, effect="PURE")
        graph = Graph("OBSIDIA_IR_TYPED_GRAMMAR_CANDIDATE_V1", (node,), (), ("x",))
        with self.assertRaisesRegex(GrammarError, "PRIMITIVE_OPCODE_COMPATIBILITY_MISMATCH"):
            graph.validate()

    def test_partial_primitive_map_stays_concordant_with_native_uop_adapter(self):
        from obsidia_codex2.ir_grammar_model import OPCODE_PRIMITIVES
        from obsidia_codex2.uop_graph import _CANDIDATE_PRIMITIVE
        self.assertEqual(OPCODE_PRIMITIVES, _CANDIDATE_PRIMITIVE)

    def test_cast_to_opaque_type_requires_an_authentic_supported_contract(self):
        from obsidia_codex2.ir_grammar_model import Node
        i32 = TypeDesc("int", "int32", bits=32, signed=True)
        opaque = TypeDesc("opaque", "string")
        source = Node("a", "s", "VALUE", "CONST", i32, argument=1, effect="PURE")
        cast = Node("b", "s", "VALUE", "CAST", opaque, operands=("a",), effect="PURE",
                    metadata={"$cast_contract": "NUMERIC_TO_TEXT"})
        graph = Graph("OBSIDIA_IR_TYPED_GRAMMAR_CANDIDATE_V1", (source, cast),
                      (Relation("DATA_DEPENDENCY", "b", "a", index=0),), ("b",))
        with self.assertRaisesRegex(GrammarError, "CAST_CONTRACT_FORM_INVALID"):
            graph.validate()

    def test_integer_cast_requires_contract_and_validates_width_direction(self):
        from obsidia_codex2.ir_grammar_model import Node
        i8 = TypeDesc("int", "int8", bits=8, signed=True)
        i32 = TypeDesc("int", "int32", bits=32, signed=True)
        source = Node("a", "s", "VALUE", "CONST", i8, argument=1, effect="PURE")
        cast = Node("b", "s", "VALUE", "CAST", i32, operands=("a",), effect="PURE",
                    metadata={"$cast_contract": "SIGN_EXTEND"})
        graph = Graph("OBSIDIA_IR_TYPED_GRAMMAR_CANDIDATE_V1", (source, cast),
                      (Relation("DATA_DEPENDENCY", "b", "a", index=0),), ("b",))
        graph.validate()
        bad = Node("b", "s", "VALUE", "CAST", i32, operands=("a",), effect="PURE",
                   metadata={"$cast_contract": "TRUNCATE"})
        malformed = Graph("OBSIDIA_IR_TYPED_GRAMMAR_CANDIDATE_V1", (source, bad),
                          (Relation("DATA_DEPENDENCY", "b", "a", index=0),), ("b",))
        with self.assertRaisesRegex(GrammarError, "CAST_TRUNCATE_CONTRACT_MISMATCH"):
            malformed.validate()

    def test_unknown_opcode_requires_explicit_unqualified_status(self):
        from obsidia_codex2.ir_grammar_model import Node
        node = Node("x", "s", "VALUE", "FAKE", TypeDesc("opaque", "opaque"),
                    provenance="fixture:native-op", opcode_status="UNKNOWN_OPAQUE")
        graph = Graph("OBSIDIA_IR_TYPED_GRAMMAR_CANDIDATE_V1", (node,), (), ("x",))
        graph.validate()
        unknown_without_status = Graph("OBSIDIA_IR_TYPED_GRAMMAR_CANDIDATE_V1",
            (Node("x", "s", "VALUE", "FAKE", TypeDesc("opaque", "opaque")),), (), ("x",))
        with self.assertRaisesRegex(GrammarError, "OPCODE_STATUS_REQUIRED"):
            unknown_without_status.validate()
        report = graph.qualification_report()
        self.assertEqual(report["status"], "STRUCTURE_AND_RULES_CHECKED_WITH_UNQUALIFIED_ELEMENTS")
        self.assertFalse(report["universal_semantics_claimed"])

    def test_operand_relation_must_match_and_data_cycle_is_rejected(self):
        from obsidia_codex2.ir_grammar_model import Node
        i32 = TypeDesc("int", "int32", bits=32, signed=True)
        a = Node("a", "s", "VALUE", "ADD", i32, operands=("b", "b"), effect="PURE")
        b = Node("b", "s", "VALUE", "ADD", i32, operands=("a", "a"), effect="PURE")
        edges = (Relation("DATA_DEPENDENCY", "a", "b", index=0),
                 Relation("DATA_DEPENDENCY", "a", "b", index=1),
                 Relation("DATA_DEPENDENCY", "b", "a", index=0),
                 Relation("DATA_DEPENDENCY", "b", "a", index=1))
        graph = Graph("OBSIDIA_IR_TYPED_GRAMMAR_CANDIDATE_V1", (a, b), edges, ("a",))
        with self.assertRaisesRegex(GrammarError, "DATA_DEPENDENCY_CYCLE"):
            graph.validate()
        missing_edge = Graph("OBSIDIA_IR_TYPED_GRAMMAR_CANDIDATE_V1", (a, b), edges[:-1], ("a",))
        with self.assertRaisesRegex(GrammarError, "OPERAND_RELATION_MISMATCH"):
            missing_edge.validate()

    def test_false_or_malformed_constraint_is_not_reported_satisfied(self):
        from obsidia_codex2.ir_grammar_model import Node
        i32 = TypeDesc("int", "int32", bits=32, signed=True)
        false_width = Node("x", "s", "VALUE", "CONST", i32, argument=1,
                           constraints=(("width_positive", False),), effect="PURE")
        graph = Graph("OBSIDIA_IR_TYPED_GRAMMAR_CANDIDATE_V1", (false_width,), (), ("x",))
        with self.assertRaisesRegex(GrammarError, "CONSTRAINT_VIOLATED"):
            graph.validate()
        checked = Node("x", "s", "VALUE", "CONST", i32, argument=1,
                       constraints=(("width_positive", True),), effect="PURE")
        valid = Graph("OBSIDIA_IR_TYPED_GRAMMAR_CANDIDATE_V1", (checked,), (), ("x",))
        valid.validate()
        self.assertEqual(valid.constraint_assessments()[0]["status"], "SATISFIED")

    def test_control_flow_cycle_is_not_mislabeled_as_data_cycle(self):
        from obsidia_codex2.ir_grammar_model import Node
        ty = TypeDesc("opaque", "basic_block")
        a = Node("a", "s", "FLOW", "BLOCK_A", ty, provenance="fixture:cfg-a",
                 opcode_status="UNKNOWN_OPAQUE")
        b = Node("b", "s", "FLOW", "BLOCK_B", ty, provenance="fixture:cfg-b",
                 opcode_status="UNKNOWN_OPAQUE")
        graph = Graph("OBSIDIA_IR_TYPED_GRAMMAR_CANDIDATE_V1", (a, b),
                      (Relation("CONTROL_SUCCESSOR", "a", "b"),
                       Relation("CONTROL_SUCCESSOR", "b", "a")), ("a",))
        graph.validate()

    def test_operand_type_constraint_compares_full_type_descriptor(self):
        from dataclasses import asdict
        from obsidia_codex2.ir_grammar_model import Node
        i32 = TypeDesc("int", "int32", bits=32, signed=True)
        u32 = TypeDesc("int", "uint32", bits=32, signed=False)
        source = Node("a", "s", "VALUE", "PARAM", i32, effect="UNKNOWN",
                      provenance="fixture:param", opcode_status="NATIVE_RECOGNIZED_UNQUALIFIED")
        use = Node("b", "s", "VALUE", "PARAM", i32, operands=("a",), effect="UNKNOWN",
                   constraints=(("operand_type_equals", {"index": 0,
                       "expected_type": {"$type_desc": {**asdict(i32), "shape": None}}}),),
                   provenance="fixture:param", opcode_status="NATIVE_RECOGNIZED_UNQUALIFIED")
        good = Graph("OBSIDIA_IR_TYPED_GRAMMAR_CANDIDATE_V1", (source, use),
                     (Relation("DATA_DEPENDENCY", "b", "a", index=0),), ("b",))
        good.validate()
        bad_use = Node("b", "s", "VALUE", "PARAM", i32, operands=("a",), effect="UNKNOWN",
                       constraints=(("operand_type_equals", {"index": 0,
                           "expected_type": {"$type_desc": {**asdict(u32), "shape": None}}}),),
                       provenance="fixture:param", opcode_status="NATIVE_RECOGNIZED_UNQUALIFIED")
        bad = Graph("OBSIDIA_IR_TYPED_GRAMMAR_CANDIDATE_V1", (source, bad_use),
                    (Relation("DATA_DEPENDENCY", "b", "a", index=0),), ("b",))
        with self.assertRaisesRegex(GrammarError, "CONSTRAINT_VIOLATED"):
            bad.validate()


if __name__ == "__main__":
    unittest.main()
