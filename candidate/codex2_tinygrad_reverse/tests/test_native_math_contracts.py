import unittest

from obsidia_codex2.native_math_contracts import (
    convert_bitvec, eval_bitvec, qualify_tinygrad_or_bitvec_contract,
    signed_value, unsigned_bits,
)


class NativeMathContractTests(unittest.TestCase):
    def test_tinygrad_or_maps_to_bitvec_model_and_idempotence_exhaustively(self):
        result = qualify_tinygrad_or_bitvec_contract(32)
        self.assertTrue(result["python_alu_mapping_is_operator_or"])
        self.assertEqual(result["model_status"], "PASS")
        self.assertEqual(result["exhaustive_cases"], 510)
        self.assertEqual(result["exhaustive_failures"], [])
        self.assertEqual(result["native_binding_status"], "SOURCE_OPERATION_MAPPING_ESTABLISHED")
        self.assertEqual(result["runtime_conformance"], "NOT_PROVEN_BY_PYTHON_ALU_MAPPING")

    def test_bitvec_signed_interpretation_and_wraparound_boundaries(self):
        self.assertEqual(signed_value(0x80, 8), -128)
        self.assertEqual(signed_value(0x7f, 8), 127)
        self.assertEqual(eval_bitvec("ADD", 8, 0xff, 1), 0)
        self.assertEqual(eval_bitvec("XOR", 8, 0x55, 0x55), 0)
        self.assertEqual(eval_bitvec("OR", 8, 0x55, 0x55), 0x55)

    def test_conversion_contracts_separate_bits_values_and_width_loss(self):
        self.assertEqual(convert_bitvec(0xff, 8, 8, "BITCAST"), 0xff)
        self.assertEqual(convert_bitvec(0xff, 8, 16, "ZERO_EXTEND"), 0x00ff)
        self.assertEqual(convert_bitvec(0xff, 8, 16, "SIGN_EXTEND"), 0xffff)
        self.assertEqual(convert_bitvec(0x1ff, 16, 8, "TRUNCATE"), 0xff)
        with self.assertRaisesRegex(ValueError, "BITCAST_REQUIRES_EQUAL_WIDTHS"):
            convert_bitvec(1, 8, 16, "BITCAST")


if __name__ == "__main__":
    unittest.main()
