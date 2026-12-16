import pathlib
import unittest

from obsidia_codex2.typescript_language import analyze_typescript_source, reconstruct_typescript_records
from obsidia_codex2.ir_grammar_model import (
    Graph as CandidateGraph, typescript_to_candidate, candidate_to_typescript_records,
)
from obsidia_codex2.ir_grammar_model import (
    Graph as CandidateGraph, typescript_to_candidate, candidate_to_typescript_records,
)

TS_HOME = pathlib.Path(__import__("os").environ["TEMP"]) / "obsidia-codex2-typescript-6.0.2"


class TypeScriptLanguageTests(unittest.TestCase):
    def test_ast_symbols_types_and_separate_diagnostics(self):
        source = "function add(x: number, y: number): number { return x + y; }\nconst z = add(1, 2);"
        result = analyze_typescript_source(source, typescript_home=TS_HOME, source_ref="fixture:add")
        self.assertEqual(result["typescript_version"], "6.0.2")
        self.assertGreater(result["node_count"], 10)
        self.assertFalse(result["syntactic_diagnostics"])
        self.assertFalse(result["semantic_diagnostics"])
        self.assertTrue(any(node["type_sha256"] for node in result["nodes"]))
        self.assertTrue(any(edge["relation"] == "TYPESCRIPT_SYMBOL_REFERENCE"
                            for edge in result["relations"]))
        self.assertTrue(any(symbol["declaration_node_ids"] for symbol in result["symbols"]))
        self.assertIsNone(result["printer_output"])
        self.assertFalse(result["identifiers_included"])

    def test_semantic_error_is_not_reported_as_parse_error_and_redacts(self):
        result = analyze_typescript_source("const secretName: number = 'private';", typescript_home=TS_HOME)
        self.assertTrue(result["syntax_valid"])
        self.assertGreater(len(result["semantic_diagnostics"]), 0)
        self.assertTrue(all(node["identifier"] is None for node in result["nodes"]))
        self.assertIsNone(result["printer_output"])

    def test_printer_does_not_bypass_literal_redaction(self):
        result = analyze_typescript_source("const privateName = 'secret_literal_8931';",
                                          typescript_home=TS_HOME, include_identifiers=True,
                                          include_literals=False)
        serialized = __import__("json").dumps(result)
        self.assertNotIn("secret_literal_8931", serialized)
        self.assertIsNone(result["printer_output"])

    def test_native_factory_reconstructs_from_records_and_refuses_redaction(self):
        source = "left + 7"
        graph = analyze_typescript_source(source, typescript_home=TS_HOME,
                                          include_identifiers=True, include_literals=True)
        binary = next(node for node in graph["nodes"] if node["syntax_kind"] == "BinaryExpression")
        rebuilt = reconstruct_typescript_records(graph, binary["node_id"], typescript_home=TS_HOME)
        self.assertEqual(rebuilt["status"], "EXPORTED_RECORD_AST_RECONSTRUCTION_CANDIDATE")
        self.assertEqual(rebuilt["output"], "left + 7;\n")
        self.assertEqual(rebuilt["reparsed_syntax_diagnostics"], 0)
        self.assertFalse(rebuilt["source_reused"])
        redacted = analyze_typescript_source(source, typescript_home=TS_HOME)
        binary_redacted = next(node for node in redacted["nodes"] if node["syntax_kind"] == "BinaryExpression")
        refused = reconstruct_typescript_records(redacted, binary_redacted["node_id"], typescript_home=TS_HOME)
        self.assertEqual(refused["status"], "REFUSE_RECONSTRUCTION")
        self.assertIn("IDENTIFIER_REDACTED", refused["reason"])

    def test_native_typescript_roundtrip_through_typed_candidate_graph(self):
        analysis = analyze_typescript_source("left + 7", typescript_home=TS_HOME,
                                             source_ref="fixture:ts-typed-ir",
                                             include_identifiers=True, include_literals=True,
                                             include_type_text=True)
        binary = next(node for node in analysis["nodes"] if node["syntax_kind"] == "BinaryExpression")
        candidate = CandidateGraph.from_record(typescript_to_candidate(analysis).to_record())
        records, _ = candidate_to_typescript_records(candidate, root_node_id=binary["node_id"])
        rebuilt = reconstruct_typescript_records(records, binary["node_id"], typescript_home=TS_HOME)
        self.assertEqual(rebuilt["status"], "EXPORTED_RECORD_AST_RECONSTRUCTION_CANDIDATE")
        self.assertEqual(rebuilt["output"], "left + 7;\n")
        self.assertEqual(rebuilt["reparsed_syntax_diagnostics"], 0)
        self.assertFalse(rebuilt["source_reused"])

    def test_native_typescript_roundtrip_through_typed_candidate_graph(self):
        analysis = analyze_typescript_source("left + 7", typescript_home=TS_HOME,
                                             source_ref="fixture:ts-typed-ir",
                                             include_identifiers=True, include_literals=True,
                                             include_type_text=True)
        binary = next(node for node in analysis["nodes"] if node["syntax_kind"] == "BinaryExpression")
        candidate = CandidateGraph.from_record(typescript_to_candidate(analysis).to_record())
        records, _ = candidate_to_typescript_records(candidate, root_node_id=binary["node_id"])
        rebuilt = reconstruct_typescript_records(records, binary["node_id"], typescript_home=TS_HOME)
        self.assertEqual(rebuilt["status"], "EXPORTED_RECORD_AST_RECONSTRUCTION_CANDIDATE")
        self.assertEqual(rebuilt["output"], "left + 7;\n")
        self.assertEqual(rebuilt["reparsed_syntax_diagnostics"], 0)
        self.assertFalse(rebuilt["source_reused"])


if __name__ == "__main__":
    unittest.main()
