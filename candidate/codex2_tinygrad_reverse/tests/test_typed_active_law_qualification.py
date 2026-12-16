import unittest
import tempfile
from pathlib import Path
from types import SimpleNamespace

from obsidia_codex2.active_rewrite_learning import _typed_uop_expression
from obsidia_codex2.typed_active_law_qualification import (
    _canonical_poly, _poly, _typed_pair_key, qualify_active_pairs,
)


class _DType:
    def __init__(self, name, itemsize=4):
        self.name, self.itemsize, self.count = name, itemsize, 1
    def __str__(self):
        return self.name
    def __repr__(self):
        return f"DType({self.name})"


class _Op:
    def __init__(self, name):
        self.name = name


class _UOp:
    def __init__(self, op, dtype, arg=None, src=(), shape=()):
        self.op, self.dtype, self.arg, self.src, self.shape = _Op(op), dtype, arg, src, shape


class TypedActiveLawQualificationTests(unittest.TestCase):
    def test_codex1_schema_engine_is_consumed_before_tinygrad_construction(self):
        from obsidia_codex2.codex1_shared_formation import load_codex1_formation_factory
        from obsidia_codex2.matcher_acquisition import _build_uop
        from tinygrad.uop.symbolic import symbolic_simple
        archive = Path(r"C:\Users\User\Downloads\P1_TRANSLATOR_CODEX1_NATIVE_GRAMMAR_CAPITALIZATION_AND_INTRINSIC_REVERSE_20261215.zip")
        expected = "9e115163dd1eadf4be6ef963d64441ff8396abd0687c05b6dc76bb7976964bd7"
        with tempfile.TemporaryDirectory() as temp:
            factory, stats = load_codex1_formation_factory(archive, expected, Path(temp))
            pattern, _callback = symbolic_simple.patterns[3]
            plan = factory(pattern, 0, None)
            witness = _build_uop(pattern, 0, formation_plan_factory=factory,
                                 planned_formation=plan)
            try:
                self.assertTrue(pattern.match(witness, {}))
                self.assertEqual(plan["native_operation"], "ADD")
                self.assertEqual(plan["source_arity"], 2)
                self.assertGreaterEqual(stats["plans_schema_validated"], 3)
                self.assertTrue(stats["source_copied_byte_identically"])
            finally:
                factory.close()

    def test_codex1_open_operation_domain_selects_distinct_native_witnesses(self):
        from obsidia_codex2.codex1_shared_formation import load_codex1_formation_factory
        from obsidia_codex2.matcher_acquisition import _build_uop
        from tinygrad.dtype import dtypes
        from tinygrad.uop.ops import Ops, UPat
        archive = Path(r"C:\Users\User\Downloads\P1_TRANSLATOR_CODEX1_NATIVE_GRAMMAR_CAPITALIZATION_AND_INTRINSIC_REVERSE_20261215.zip")
        expected = "9e115163dd1eadf4be6ef963d64441ff8396abd0687c05b6dc76bb7976964bd7"
        pattern = UPat((Ops.ADD, Ops.SUB), dtype=dtypes.int,
                       src=(UPat(Ops.CONST, dtype=dtypes.int, arg=2),
                            UPat(Ops.CONST, dtype=dtypes.int, arg=3)))
        with tempfile.TemporaryDirectory() as temp:
            factory, stats = load_codex1_formation_factory(archive, expected, Path(temp))
            try:
                plans = [factory(pattern, index) for index in range(2)]
                witnesses = [_build_uop(pattern, index, planned_formation=plans[index])
                             for index in range(2)]
                self.assertEqual(plans[0]["admissible_operations"], ["ADD", "SUB"])
                self.assertEqual(plans[0]["generation_domain_cardinality"], 2)
                self.assertEqual({w.op for w in witnesses}, {Ops.ADD, Ops.SUB})
                self.assertTrue(all(pattern.match(witness, {}) for witness in witnesses))
                self.assertEqual(stats["distinct_witnesses"], 2)
            finally:
                factory.close()

    def test_codex1_mixed_radix_enumerates_full_operation_dtype_product(self):
        from obsidia_codex2.codex1_shared_formation import load_codex1_formation_factory
        from obsidia_codex2.matcher_acquisition import _build_uop
        from tinygrad.dtype import dtypes
        from tinygrad.uop.ops import Ops, UPat
        archive = Path(r"C:\Users\User\Downloads\P1_TRANSLATOR_CODEX1_NATIVE_GRAMMAR_CAPITALIZATION_AND_INTRINSIC_REVERSE_20261215.zip")
        expected = "9e115163dd1eadf4be6ef963d64441ff8396abd0687c05b6dc76bb7976964bd7"
        pattern = UPat((Ops.ADD, Ops.SUB), dtype=(dtypes.int, dtypes.uint),
                       src=(UPat(Ops.CONST, dtype=(dtypes.int, dtypes.uint), arg=2),
                            UPat(Ops.CONST, dtype=(dtypes.int, dtypes.uint), arg=3)))
        with tempfile.TemporaryDirectory() as temp:
            factory, stats = load_codex1_formation_factory(archive, expected, Path(temp))
            try:
                plans = [factory(pattern, index) for index in range(4)]
                combinations = [(plan["native_operation"], plan["native_dtype"]) for plan in plans]
                self.assertEqual(len(set(combinations)), 4)
                witnesses = [_build_uop(pattern, index, planned_formation=plans[index])
                             for index in range(4)]
                self.assertEqual({(w.op.name, str(w.dtype)) for w in witnesses}, set(combinations))
                self.assertTrue(all(pattern.match(witness, {}) for witness in witnesses))
            finally:
                factory.close()
            root_profile = next(row for row in stats["domain_combination_coverage"]
                                if row["enum_radices"] == [2, 2]
                                and row["raw_product_cardinality"] == 4)
            self.assertEqual(root_profile["raw_product_cardinality"], 4)
            self.assertEqual(root_profile["combinations_explored"], 4)
            self.assertEqual(root_profile["refusal_attempts"], 0)

    def test_codex1_native_operation_dtype_relation_rejects_cross_pairs(self):
        from obsidia_codex2.codex1_shared_formation import load_codex1_formation_factory
        from obsidia_codex2.matcher_acquisition import _build_uop
        from tinygrad.uop.ops import Ops, UPat
        archive = Path(r"C:\Users\User\Downloads\P1_TRANSLATOR_CODEX1_NATIVE_GRAMMAR_CAPITALIZATION_AND_INTRINSIC_REVERSE_20261215.zip")
        expected = "9e115163dd1eadf4be6ef963d64441ff8396abd0687c05b6dc76bb7976964bd7"
        pattern = UPat((Ops.ADD, Ops.CMPLT),
                       src=(UPat(Ops.CONST, arg=2), UPat(Ops.CONST, arg=3)))
        with tempfile.TemporaryDirectory() as temp:
            factory, stats = load_codex1_formation_factory(archive, expected, Path(temp))
            try:
                combinations = []
                refused = []
                for index in range(4):
                    try:
                        plan = factory(pattern, index)
                        witness = _build_uop(pattern, index, planned_formation=plan)
                        self.assertTrue(pattern.match(witness, {}))
                        combinations.append((witness.op.name, str(witness.dtype)))
                    except ValueError as exc:
                        self.assertIn("CODEX1_SCHEMA_GENERATED_PLAN_INVALID", str(exc))
                        refused.append(index)
                self.assertEqual(set(combinations), {("ADD", "dtypes.int"), ("CMPLT", "dtypes.bool")})
                self.assertEqual(len(refused), 2)
                self.assertEqual(stats["plans_schema_validated"], 2)
                self.assertEqual(stats["plans_refused"], 2)
            finally:
                factory.close()

    def test_native_operation_type_refusal_constrains_next_schema_generation(self):
        from obsidia_codex2.codex1_shared_formation import load_codex1_formation_factory
        from tinygrad.dtype import dtypes
        from tinygrad.uop.ops import Ops, UPat
        archive = Path(r"C:\Users\User\Downloads\P1_TRANSLATOR_CODEX1_NATIVE_GRAMMAR_CAPITALIZATION_AND_INTRINSIC_REVERSE_20261215.zip")
        expected = "9e115163dd1eadf4be6ef963d64441ff8396abd0687c05b6dc76bb7976964bd7"
        pattern = UPat((Ops.ADD, Ops.SUB), dtype=(dtypes.int, dtypes.uint), src=())
        with tempfile.TemporaryDirectory() as temp:
            factory, stats = load_codex1_formation_factory(archive, expected, Path(temp))
            try:
                refused = factory(pattern, 0)
                factory.record_native_refusal(pattern, refused, "NATIVE_OP_TYPE_PAIR_REFUSED_TEST_CASE")
                with self.assertRaisesRegex(ValueError, "CODEX1_SCHEMA_GENERATED_PLAN_INVALID"):
                    factory(pattern, 0)
                accepted = factory(pattern, 1)
                self.assertEqual((accepted["native_operation"], accepted["native_dtype"]),
                                 ("SUB", str(dtypes.int)))
                self.assertEqual(accepted["learned_constraints_applied"], 1)
            finally:
                factory.close()
            self.assertEqual(len(stats["learned_native_constraints"]), 1)
            self.assertGreaterEqual(stats["learned_constraints_consumed"], 1)

    def test_sparse_polynomial_zero_has_one_canonical_form(self):
        zero = {(): 0}
        self.assertEqual(_canonical_poly(zero), {})
        x = {("x",): 1}
        self.assertEqual(_poly({"kind": "binary", "native_operation": "MUL",
                                "left": {"kind": "variable", "variable_id": "x"},
                                "right": {"kind": "constant", "value": 0}}, {}), {})
        self.assertEqual(_poly({"kind": "binary", "native_operation": "ADD",
                                "left": {"kind": "constant", "value": 0},
                                "right": {"kind": "constant", "value": 0}}, {}), {})
        self.assertEqual(_canonical_poly(_canonical_poly({(): 0, ("x",): 0})), {})
        self.assertEqual(_canonical_poly(x), x)

    def test_recursive_projection_retains_node_types_and_shape(self):
        left = _UOp("BUFFER", _DType("int32"), {"name": "x", "slot": 0}, shape=(4,))
        right = _UOp("CONST", _DType("int32"), 0)
        root = _UOp("ADD", _DType("int32"), src=(left, right), shape=(4,))
        projected = _typed_uop_expression(root)
        self.assertEqual(projected["native_type"]["native_shape"], [4])
        self.assertEqual(projected["left"]["native_type"]["native_dtype"], "int32")
        self.assertEqual(projected["right"]["native_type"]["native_dtype"], "int32")
        self.assertEqual(projected["relations"][1]["operand_index"], 1)

    def test_same_fallback_name_does_not_merge_distinct_native_arguments(self):
        first = _typed_uop_expression(_UOp("BUFFER", _DType("int32"), SimpleNamespace(name=None, slot=0)))
        second = _typed_uop_expression(_UOp("BUFFER", _DType("int32"), SimpleNamespace(name=None, slot=1)))
        self.assertEqual(first["name"], second["name"])
        self.assertNotEqual(first["variable_id"], second["variable_id"])

    def test_active_pair_dedup_keeps_provenance_and_bool_domain_separate(self):
        var = {"kind": "variable", "name": "x", "variable_id": "v1",
               "native_operation": "BUFFER", "native_type": {"native_dtype": "int32", "native_width_bits": 32, "native_shape": []}}
        zero = {"kind": "constant", "value": 0, "native_operation": "CONST",
                "native_type": {"native_dtype": "int32", "native_width_bits": 32, "native_shape": []}}
        source = {"kind": "binary", "operator": "add", "native_operation": "ADD",
                  "native_type": {"native_dtype": "int32", "native_width_bits": 32, "native_shape": []},
                  "left": var, "right": zero}
        extraction = {"pairs": [
            {"identity": "a", "callback_id": "cb1", "typed_source_expression": source,
             "typed_result_expression": var, "source_expression": {"kind": "binary", "operator": "add", "left": {"kind": "variable", "name": "x"}, "right": {"kind": "constant", "value": 0}},
             "result_expression": {"kind": "variable", "name": "x"}},
            {"identity": "b", "callback_id": "cb2", "typed_source_expression": source,
             "typed_result_expression": var, "source_expression": {"kind": "binary", "operator": "add", "left": {"kind": "variable", "name": "x"}, "right": {"kind": "constant", "value": 0}},
             "result_expression": {"kind": "variable", "name": "x"}}]}
        result = qualify_active_pairs(extraction)
        self.assertEqual(result["syntax_distinct_pairs"], 1)
        self.assertEqual(result["typed_distinct_pairs"], 1)
        self.assertEqual(result["syntax_groups"][0]["provenance_count"], 2)
        self.assertEqual(result["counts"]["candidate_integer_polynomial_equalities"], 2)
        self.assertEqual(result["counts"]["general_laws_promoted"], 0)
        typed_keys = {row["typed_pair_key"] for row in result["profiles"] if row.get("typed_pair_key")}
        for group in result["syntax_groups"]:
            self.assertTrue(set(group["typed_pair_keys"]).issubset(typed_keys))
        self.assertTrue(result["typed_reference_integrity"]["syntax_group_keys_resolve"])

    def test_typed_pair_identity_includes_native_domain_and_is_stable(self):
        source = {"kind": "constant", "value": 1,
                  "native_type": {"native_dtype": "int32", "native_width_bits": 32, "native_shape": []}}
        result = {"kind": "constant", "value": 1,
                  "native_type": {"native_dtype": "int32", "native_width_bits": 32, "native_shape": []}}
        other_domain = {"kind": "constant", "value": 1,
                        "native_type": {"native_dtype": "int64", "native_width_bits": 64, "native_shape": []}}
        self.assertEqual(_typed_pair_key(source, result), _typed_pair_key(source, result))
        self.assertNotEqual(_typed_pair_key(source, result), _typed_pair_key(other_domain, other_domain))

    def test_boolean_bitwise_pair_is_not_normalized_as_integer_polynomial(self):
        x = {"kind": "variable", "name": "x", "variable_id": "v1", "native_operation": "BUFFER",
             "native_type": {"native_dtype": "bool", "native_width_bits": 8, "native_shape": []}}
        source = {"kind": "binary", "operator": "bit_and", "native_operation": "AND",
                  "native_type": {"native_dtype": "bool", "native_width_bits": 8, "native_shape": []},
                  "left": x, "right": x}
        result = {"kind": "constant", "value": False, "native_operation": "CONST",
                  "native_type": {"native_dtype": "bool", "native_width_bits": 8, "native_shape": []}}
        out = qualify_active_pairs({"pairs": [{"identity": "b", "typed_source_expression": source,
            "typed_result_expression": result, "source_expression": source, "result_expression": result}]})
        self.assertEqual(out["profiles"][0]["candidate_relation"], "BOOL_OR_BITWISE_DOMAIN_REQUIRES_NATIVE_OPERATION_CONTRACT")


if __name__ == "__main__":
    unittest.main()
