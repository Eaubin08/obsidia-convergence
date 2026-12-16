import unittest

from obsidia_codex2.expression_interop import denormalize_expression, normalize_expression


class ExpressionInteropTests(unittest.TestCase):
    def test_binary_and_application_shapes_roundtrip_with_typed_metadata(self):
        binary = {"kind": "binary", "operator": "add",
                  "left": {"kind": "variable", "name": "x", "identity": "v:x", "type": {"bits": 32}},
                  "right": {"kind": "constant", "value": 0, "type": {"bits": 32}},
                  "domain": "Int32 bounded"}
        application = {"status": "TYPED", "expression": {"kind": "application", "operator": "add",
            "arguments": [{"kind": "variable", "name": "x", "identity": "uop:1"},
                          {"kind": "constant", "value": 0, "identity": "uop:2"}],
            "type": {"bitsize": 32}, "constraints": ["bounded"]}}
        for source, shape in ((binary, "binary_left_right"), (application, "application_arguments")):
            with self.subTest(shape=shape):
                normalized = normalize_expression(source, source_format=shape)
                self.assertEqual(denormalize_expression(normalized, target_shape="preserve"), source)

    def test_bitvector_domain_and_native_effect_annotations_are_preserved(self):
        source = {"kind": "application", "operator": "bit_and", "arguments": [
            {"kind": "variable", "name": "x", "width": 32, "signedness": "bitvector"},
            {"kind": "constant", "value": 0, "width": 32}],
            "domain": "BitVec 32", "effect": "PURE_BY_MLIR_ARITH_CONTRACT"}
        normalized = normalize_expression(source, source_format="mlir-bitvector")
        self.assertEqual(denormalize_expression(normalized, target_shape="preserve"), source)
        self.assertEqual(normalized["tree"]["annotations"]["domain"], "BitVec 32")

    def test_unknown_expression_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "KIND_UNKNOWN"):
            normalize_expression({"kind": "opaque_magic"}, source_format="unknown")


if __name__ == "__main__":
    unittest.main()
