from __future__ import annotations

import importlib.util
import unittest

from obsidia_codex2.native_law_acquisition import acquire_tinygrad_simplification_profiles
from obsidia_codex2.native_pass_corpus import (
    build_mlir_llvm_canonicalization_corpus,
    qualify_integer_laws_from_observed_profiles,
    qualify_mlir_extraction_countertests,
)
from obsidia_codex2.binary_lifting_profile import build_controlled_elf_profile
from obsidia_codex2.native_pass_corpus import _extract_mlir_native_expression, _sha
from pathlib import Path


@unittest.skipUnless(importlib.util.find_spec("tinygrad"), "pinned Tinygrad wheel unavailable")
class NativeLawAcquisitionTests(unittest.TestCase):
    def test_mlir_extractor_requires_exact_native_verification_and_complete_consumption(self):
        cases = {
            "unknown_operation": ('''"func.func"() <{function_type = (i32) -> i32, sym_name = "f"}> ({
 ^bb0(%arg0: i32):
 %0 = "arith.custom"(%arg0) : (i32) -> i32
 "func.return"(%0) : (i32) -> ()
}) : () -> ()''', "UNSUPPORTED_NATIVE_OPERATION"),
            "func_call": ('''"func.func"() <{function_type = (i32) -> i32, sym_name = "f"}> ({
 ^bb0(%arg0: i32):
 %0 = "func.call"(%arg0) <{callee = @callee}> : (i32) -> i32
 "func.return"(%0) : (i32) -> ()
}) : () -> ()''', "UNSUPPORTED_NATIVE_OPERATION"),
            "argument_type_mismatch": ('''"func.func"() <{function_type = (i32) -> i32, sym_name = "f"}> ({
 ^bb0(%arg0: i64):
 "func.return"(%arg0) : (i64) -> ()
}) : () -> ()''', "FUNCTION_ARGUMENT_TYPE_MISMATCH"),
            "return_type_mismatch": ('''"func.func"() <{function_type = (i32) -> i64, sym_name = "f"}> ({
 ^bb0(%arg0: i32):
 "func.return"(%arg0) : (i32) -> ()
}) : () -> ()''', "FUNCTION_RESULT_TYPE_MISMATCH"),
        }
        for name, (block, expected) in cases.items():
            with self.subTest(name=name):
                evidence = {"tool": "mlir-opt-18", "exit_code": 0,
                            "argv": ["mlir-opt-18", "--verify-each"],
                            "output_slice_sha256": _sha(block.encode()), "native_verified": True}
                result = _extract_mlir_native_expression(block, verification_evidence=evidence)
                self.assertEqual(result["status"], expected)
                self.assertIsNone(result["expression"])
        valid = cases["argument_type_mismatch"][0].replace("function_type = (i32) -> i32", "function_type = (i64) -> i64")
        missing_evidence = _extract_mlir_native_expression(valid)
        self.assertEqual(missing_evidence["status"], "NATIVE_VERIFICATION_EVIDENCE_REQUIRED")
        countertests = qualify_mlir_extraction_countertests()
        self.assertEqual(countertests["status"], "FAIL_CLOSED_COUNTERTESTS_PASS")
        self.assertEqual(countertests["countertests_passed"], 5)

    def test_native_profiles_are_structural_observations_not_general_laws(self):
        result = acquire_tinygrad_simplification_profiles()
        self.assertEqual(result["catalogued_probe_count"], 15)
        self.assertEqual(result["transformation_observed_count"], 11)
        self.assertEqual(result["no_transformation_observed_count"], 4)
        self.assertFalse(result["general_law_claimed"])
        profiles = {row["identity"].rsplit(":", 1)[-1]: row for row in result["profiles"]}
        self.assertTrue(profiles["add_zero"]["changed"])
        self.assertEqual(profiles["add_zero"]["result_root_op"], "BUFFER")
        self.assertFalse(profiles["sub_zero"]["changed"])
        self.assertEqual(profiles["sub_zero"]["result_root_op"], "SUB")
        self.assertEqual(profiles["cmplt_self"]["result_type"]["name"], "bool")
        self.assertNotEqual(profiles["add_two_variables"]["input_graph_sha256"],
                            profiles["add_two_variables"]["result_graph_sha256"])
        self.assertFalse(profiles["add_two_variables"]["changed"])
        self.assertTrue(all(row["source_math_expression"]["status"] == "TYPED_MATH_EXPRESSION_CANDIDATE"
                            for row in result["profiles"]))
        self.assertTrue(all(row["result_math_expression"]["status"] == "TYPED_MATH_EXPRESSION_CANDIDATE"
                            for row in result["profiles"]))
        self.assertEqual(profiles["add_two_variables"]["source_math_expression"]["expression"]["operator"], "add")

    def test_mlir_and_llvm_canonicalization_corpus_is_verified_without_execution(self):
        result = build_mlir_llvm_canonicalization_corpus(Path(__file__).resolve().parents[1])
        self.assertEqual(len(result["profiles"]), 11)
        self.assertEqual(result["status"], "NATIVE_PARSE_CANONICALIZE_LOWER_VERIFY_PROFILE_PASS")
        by_name = {row["identity"].split(":", 1)[1]: row for row in result["profiles"]}
        for name in ("add_zero", "sub_zero", "mul_zero", "mul_one", "div_one", "rem_one", "and_zero",
                     "or_zero", "xor_zero", "signed_less_self"):
            self.assertEqual(by_name[name]["classification"], "STRUCTURAL_CANONICALIZATION_OBSERVED")
        self.assertEqual(by_name["add_two_variables"]["classification"],
                         "OPERATION_RETAINED_OR_NOT_CANONICALIZED_IN_THIS_PROFILE")
        self.assertEqual(by_name["add_zero"]["source_native_representation"]["status"],
                         "TYPED_NATIVE_EXPRESSION_EXTRACTED")
        self.assertEqual(by_name["add_zero"]["source_native_representation"]["expression"]["native_operation"],
                         "arith.addi")
        self.assertEqual(by_name["add_zero"]["result_native_representation"]["expression"]["kind"], "variable")
        self.assertTrue(by_name["add_zero"]["candidate_transformation_relation"]["structurally_changed"])
        self.assertEqual(by_name["signed_less_self"]["result_native_representation"]["status"],
                         "TYPED_NATIVE_EXPRESSION_EXTRACTED")
        from obsidia_codex2.ir_grammar_model import Graph
        for profile in result["profiles"]:
            for side in ("source_native_representation", "result_native_representation"):
                graph_record = profile[side].get("candidate_ir_v2_graph")
                self.assertIsNotNone(graph_record)
                self.assertEqual(Graph.from_record(graph_record).qualification_report()["structural_validation"], "PASS")
        self.assertFalse(result["programs_executed"])

    def test_elf_profile_extracts_structure_without_lifting_semantics_or_execution(self):
        result = build_controlled_elf_profile(Path(__file__).resolve().parents[1])
        self.assertEqual(result["status"], "ELF_OBJECT_DISASSEMBLY_AND_METADATA_EXTRACTED_NO_SEMANTIC_LIFT")
        self.assertEqual([row["function"] for row in result["functions"]], ["add_i32", "sub_i32", "mul_i32"])
        self.assertTrue(all(row["instruction_count"] > 0 and not row["source_to_machine_equivalence_proved"]
                            for row in result["functions"]))
        self.assertFalse(result["binary_executed"])

    def test_lean_integer_laws_are_generated_from_observed_mlir_profiles(self):
        root = Path(__file__).resolve().parents[1]
        corpus = build_mlir_llvm_canonicalization_corpus(root)
        result = qualify_integer_laws_from_observed_profiles(root, corpus)
        self.assertEqual(result["status"], "LEAN_NATIVE_EXPRESSION_OBLIGATIONS_PASS")
        self.assertEqual(result["theorem_count"], 4)
        self.assertEqual(result["obligation_count"], 11)
        self.assertEqual(result["exit_code"], 0)
        self.assertNotIn("sorryAx", result["stdout"])
        self.assertTrue(all("sorryAx" not in row["axioms"] for row in result["theorems"]))
        self.assertTrue(all(row["native_source_expression"] and row["native_result_expression"]
                            for row in result["theorems"]))
        self.assertIn("not BitVec", result["scope"])

    def test_width_parametric_bitvector_laws_compile_without_sorry(self):
        import subprocess
        lean = Path(r"C:\Users\User\.elan\toolchains\leanprover--lean4---v4.36.0\bin\lean.exe")
        source = Path(__file__).resolve().parents[1] / "references" / "formal" / "IR_BITVECTOR_LAWS_V1.lean"
        self.assertTrue(lean.is_file())
        result = subprocess.run([str(lean), "-DwarningAsError=true", str(source)],
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("sorryAx", result.stdout + result.stderr)
        for theorem in ("and_zero", "or_zero", "xor_zero", "mul_zero"):
            self.assertIn("ObsidiaCodex2BitVecLaws." + theorem, result.stdout)
        self.assertIn("Quot.sound", result.stdout)


if __name__ == "__main__":
    unittest.main()
