from __future__ import annotations

import unittest

from obsidia_codex2.industrial_law_reuse import _reverse_wat_expression


class WasmReverseStrictnessTests(unittest.TestCase):
    def test_i32_eqz_is_preserved_instead_of_dropped(self):
        wat = "(module (func $f (param i32) (result i32) local.get 0 i32.eqz end))"
        result = _reverse_wat_expression(wat, "f")
        self.assertEqual(result["expression"], {
            "kind": "unary", "operator": "eqz", "operand": {"kind": "variable", "name": "x"}})
        self.assertIn("WASM_I32_EQZ", [row["opcode"] for row in result["candidate_graph"]["nodes"]])
        self.assertTrue(result["instruction_stream_fully_consumed"])

    def test_line_comment_text_is_not_interpreted_as_instructions(self):
        wat = "(module (func $f (param i32) (result i32) local.get 0 ;; i32.const 1 i32.add\n end))"
        result = _reverse_wat_expression(wat, "f")
        self.assertEqual(result["expression"], {"kind": "variable", "name": "x"})
        self.assertEqual(result["instruction_count"], 2)

    def test_nested_block_comment_text_is_not_interpreted(self):
        wat = "(module (func $f (param i32) (result i32) local.get 0 (; fake (; i32.const 1 ;) i32.add ;) end))"
        result = _reverse_wat_expression(wat, "f")
        self.assertEqual(result["expression"], {"kind": "variable", "name": "x"})
        self.assertEqual(result["instruction_count"], 2)

    def test_unimplemented_instruction_and_trailing_stream_are_refused(self):
        with self.assertRaisesRegex(ValueError, "OPCODE_UNSUPPORTED:i32.clz"):
            _reverse_wat_expression("(module (func $f (param i32) (result i32) local.get 0 i32.clz end))", "f")
        with self.assertRaisesRegex(ValueError, "TRAILING_INSTRUCTIONS_AFTER_END"):
            _reverse_wat_expression("(module (func $f (param i32) (result i32) local.get 0 end i32.eqz))", "f")

    def test_unreachable_instructions_after_return_do_not_change_reconstructed_result(self):
        wat = "(module (func $f (param i32) (result i32) local.get 0 return i32.const 1 i32.add))"
        result = _reverse_wat_expression(wat, "f")
        self.assertEqual(result["expression"], {"kind": "variable", "name": "x"})
        self.assertEqual(result["unreachable_instruction_count"], 2)
        self.assertTrue(all(not row["reachable"] for row in result["instruction_trace"][-2:]))
        self.assertEqual(result["candidate_graph"]["roots"], ["wasm:1"])

    def test_invalid_result_stack_refuses_without_secondary_name_error(self):
        wat = "(module (func $f (param i32) (result i32) local.get 0 i32.const 1))"
        with self.assertRaisesRegex(ValueError, "RESULT_STACK_NOT_SINGLETON.*stack_depth=2"):
            _reverse_wat_expression(wat, "f")


if __name__ == "__main__":
    unittest.main()
