from __future__ import annotations

import json
import unittest

from obsidia_codex2.clang_ast import ClangAnalysisError, analyze_c_source


class ClangAstTests(unittest.TestCase):
    SOURCE = "int SecretAdd(int left, int right) { int secret_sum = left + right; if (secret_sum > 0) return secret_sum; return 73; }"

    def test_wsl_clang_json_ast_and_native_declaration_links(self):
        try:
            result = analyze_c_source(self.SOURCE, source_ref="fixture:clang-c")
        except ClangAnalysisError as exc:
            if "FRONTEND_UNAVAILABLE" in str(exc): self.skipTest(str(exc))
            raise
        self.assertEqual(result["status"], "SYNTAX_ONLY_PASS")
        self.assertIn("Clang", result["frontend"])
        self.assertIn("IfStmt", {node["native_kind"] for node in result["nodes"]})
        self.assertTrue(any(edge["relation"] == "CLANG_DECLARATION_REFERENCE"
                            for edge in result["relations"]))
        self.assertTrue(all(node["name"] is None for node in result["nodes"]))
        self.assertFalse(result["source_executed"])
        self.assertFalse(result["object_emitted"])

    def test_clang_identifier_and_literal_redaction(self):
        result = analyze_c_source(self.SOURCE, source_ref="fixture:clang-private")
        encoded = json.dumps(result)
        for secret in ("SecretAdd", "secret_sum"):
            self.assertNotIn(secret, encoded)
        self.assertTrue(all(node["literal"] is None for node in result["nodes"]))
        self.assertTrue(any(node["literal_sha256"] is not None for node in result["nodes"]))

    def test_clang_syntax_error_is_not_reported_as_parsed(self):
        result = analyze_c_source("int F( { return missing; }", source_ref="fixture:clang-invalid")
        self.assertEqual(result["status"], "SYNTAX_ONLY_ERRORS")
        self.assertGreater(result["diagnostics"]["errors"], 0)
        self.assertFalse(result["source_executed"])

    def test_clang_effect_candidates_use_native_expression_context(self):
        source = "int step(int p) { int local = p; if (local > 0) { local = step(local - 1); } return local; }"
        result = analyze_c_source(source, source_ref="fixture:clang-roles", include_identifiers=True)
        nodes = result["nodes"]
        self.assertTrue(any(node["native_kind"] == "ParmVarDecl" and node["candidate_ir_primitive"] is None
                            for node in nodes))
        self.assertTrue(any(node["native_kind"] == "VarDecl" and node["candidate_ir_primitive"] is None
                            for node in nodes))
        reads = [node for node in nodes if node["native_kind"] == "DeclRefExpr"
                 and node["candidate_ir_primitive"] == "READ"]
        writes = [node for node in nodes if node["native_kind"] == "DeclRefExpr"
                  and node["candidate_ir_primitive"] == "WRITE"]
        self.assertTrue(reads)
        self.assertTrue(writes)


if __name__ == "__main__":
    unittest.main()
