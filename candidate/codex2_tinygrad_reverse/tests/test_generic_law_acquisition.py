import json
import pathlib
import tempfile
import unittest

from obsidia_codex2.native_math_contracts import qualify_expression_pair
from obsidia_codex2.native_constraint_learning import PersistentConstraintRegistry, stable_pattern_identity
from obsidia_codex2.industrial_law_reuse import _module_for


class GenericLawAcquisitionTests(unittest.TestCase):
    def test_multivariate_polynomial_law_is_acquired_exactly(self):
        x = {"kind": "variable", "name": "x", "variable_id": "x#1"}
        y = {"kind": "variable", "name": "y", "variable_id": "y#1"}
        add = lambda a, b: {"kind": "binary", "operator": "add", "left": a, "right": b}
        mul = lambda a, b: {"kind": "binary", "operator": "mul", "left": a, "right": b}
        left = add(add(y, x), x)
        right = add(y, mul({"kind": "constant", "value": 2}, x))
        result = qualify_expression_pair(left, right, {"math": "int"})
        self.assertEqual(result["status"], "EXACT_INT_POLYNOMIAL_EQUALITY")
        self.assertEqual(result["variables"], ["y#1", "x#1"])

    def test_source_variable_can_be_eliminated_by_law(self):
        x = {"kind": "variable", "name": "x"}
        y = {"kind": "variable", "name": "y"}
        left = {"kind": "binary", "operator": "bit_or", "left": x, "right": y}
        right = {"kind": "binary", "operator": "bit_or", "left": x, "right": y}
        result = qualify_expression_pair(left, right, {"math": "bitvector", "width_bits": 2})
        self.assertEqual(result["status"], "EXHAUSTIVE_MODEL_EQUALITY")
        self.assertEqual(result["checked_cases"], 16)

    def test_persistent_identity_and_scoped_native_refusal(self):
        # Stable descriptors here deliberately use a serializable pattern shape;
        # native UPat descriptors are exercised by the formation campaign.
        pattern_a = {"op": ["ADD"], "dtype": ["int32"], "children": ["CONST", "CONST"]}
        pattern_b = json.loads(json.dumps(pattern_a))
        key_a = stable_pattern_identity(pattern_a, callback_id="cb:v1", tinygrad_version="0.14.0")
        key_b = stable_pattern_identity(pattern_b, callback_id="cb:v1", tinygrad_version="0.14.0")
        self.assertEqual(key_a, key_b)
        with tempfile.TemporaryDirectory() as temp:
            path = pathlib.Path(temp) / "constraints.json"
            first = PersistentConstraintRegistry(path)
            learned = first.record_refusal(pattern_identity=key_a, descriptor=pattern_a,
                reason="TINYGRAD_UPAT_MATCH_RETURNED_NO_MATCH", stage="UPAT_MATCH",
                plan={"native_operation": "SUB", "native_dtype": "int32"}, native_observation=True)
            self.assertTrue(learned["learned"])
            first.save()
            second = PersistentConstraintRegistry(path)
            self.assertEqual(len(second.constraints_for(key_b)), 1)
            rejected = second.record_refusal(pattern_identity=key_b, descriptor=pattern_b,
                reason="EXPECTED_DTYPE_PLAN_MISMATCH", stage="CONSTRUCTOR",
                plan={"native_operation": "MUL", "native_dtype": "int32"}, native_observation=True)
            self.assertFalse(rejected["learned"])
            self.assertEqual(len(second.constraints_for(key_b)), 1)

    def test_projection_preserves_distinct_ids_with_same_display_name(self):
        left={"kind":"variable","name":"x","variable_id":"physical-a"}
        right={"kind":"variable","name":"x","variable_id":"physical-b"}
        expr={"kind":"binary","operator":"sub","left":left,"right":right}
        module=_module_for(expr,"identity_test","i32")
        signature=module.split("func.func @identity_test(",1)[1].split(")",1)[0]
        self.assertEqual(signature.count(": i32"),2)
        self.assertIn("arith.subi",module)


if __name__ == "__main__":
    unittest.main()
