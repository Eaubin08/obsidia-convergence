from __future__ import annotations

import unittest
import json
import shutil
import subprocess
from pathlib import Path

from obsidia_codex2.python_language import (
    PythonAnalysisError, analyze_python_source, reconstruct_python_syntax_candidate,
    reconstruct_python_from_ast_records,
)
from obsidia_codex2.ir_grammar_model import (
    GrammarError, Graph, candidate_to_python_records, python_ast_to_candidate,
)


class PythonLanguageTests(unittest.TestCase):
    SOURCE = """# comment intentionally not restored\nvalue: int = 3\ndef f(x: int) -> int:\n    for i in range(x):\n        if i > 0:\n            value = i\n    return value\n"""

    def test_ast_symtable_bytecode_extraction_without_execution(self):
        result = analyze_python_source(self.SOURCE, source_ref="fixture:python", include_identifiers=False)
        self.assertEqual(result["stages"], ["AST", "SYMTABLE", "BYTECODE_DISASSEMBLY"])
        self.assertIn("FunctionDef", {node["syntax_kind"] for node in result["nodes"]})
        self.assertIn("LOOP", {node["candidate_ir_primitive"] for node in result["nodes"]})
        self.assertTrue(result["scopes"])
        self.assertTrue(result["symbols"])
        self.assertTrue(result["instructions"])
        self.assertTrue(all(node["identifier"] is None for node in result["nodes"]))
        self.assertFalse(result["authority"]["execution_authorized"])

    def test_native_ast_printer_reconstructs_structure_not_formatting(self):
        result = reconstruct_python_syntax_candidate(self.SOURCE, source_ref="fixture:python")
        self.assertEqual(result["status"], "STRUCTURAL_SYNTAX_RECONSTRUCTION")
        self.assertTrue(result["ast_structure_equal"])
        self.assertFalse(result["comments_and_formatting_preserved"])
        self.assertFalse(result["execution_performed"])

    def test_ast_records_reconstruct_without_source_text(self):
        analysis = analyze_python_source(self.SOURCE, source_ref="fixture:python-records",
                                        include_identifiers=True, include_literals=True)
        rebuilt = reconstruct_python_from_ast_records(analysis)
        self.assertEqual(rebuilt["status"], "EXPORTED_AST_RECORD_ROUNDTRIP_PASS")
        self.assertTrue(rebuilt["ast_structure_equal"])
        self.assertFalse(rebuilt["reused_source_text"])
        self.assertIn("def f(x: int)", rebuilt["rendered_source"])
        self.assertTrue(all("symbol_id" in symbol for symbol in analysis["symbols"]))

    def test_ast_records_roundtrip_through_typed_candidate_graph(self):
        analysis = analyze_python_source(self.SOURCE, source_ref="fixture:python-typed-ir",
                                         include_identifiers=True, include_literals=True)
        candidate = python_ast_to_candidate(analysis)
        serialized = candidate.to_record()
        decoded = Graph.from_record(serialized)
        rebuilt_records = candidate_to_python_records(decoded, source_ref="fixture:python-typed-ir")
        rebuilt = reconstruct_python_from_ast_records(rebuilt_records)
        self.assertEqual(len(candidate.nodes), len(analysis["nodes"]))
        self.assertEqual(len(candidate.relations), len(analysis["relations"]))
        self.assertEqual(rebuilt["status"], "EXPORTED_AST_RECORD_ROUNDTRIP_PASS")
        self.assertFalse(rebuilt["reused_source_text"])

    def test_candidate_ast_refuses_redacted_fields(self):
        analysis = analyze_python_source("x = 1", source_ref="fixture:redacted")
        with self.assertRaisesRegex(GrammarError, "PYTHON_AST_FIELDS_INCOMPLETE"):
            python_ast_to_candidate(analysis)

    def test_ast_record_reverse_refuses_redacted_identifiers_or_literals(self):
        analysis = analyze_python_source(self.SOURCE, source_ref="fixture:python-redacted")
        self.assertTrue(any(not node["construction_complete"] for node in analysis["nodes"]))
        with self.assertRaisesRegex(PythonAnalysisError, "INFORMATION_MISSING"):
            reconstruct_python_from_ast_records(analysis)

    def test_ast_record_relations_must_match_constructor_fields(self):
        analysis = analyze_python_source(self.SOURCE, source_ref="fixture:python-edges",
                                        include_identifiers=True, include_literals=True)
        analysis["relations"].pop()
        with self.assertRaisesRegex(PythonAnalysisError, "RELATION_CONSTRUCTOR_MISMATCH"):
            reconstruct_python_from_ast_records(analysis)

    def test_symtable_name_matches_remain_candidates(self):
        analysis = analyze_python_source(self.SOURCE, source_ref="fixture:python-symbols",
                                        include_identifiers=False)
        self.assertTrue(all(edge["resolution_status"] ==
                            "CANDIDATE_UNIQUE_HASH_MATCH_NOT_DEF_USE_PROOF"
                            for edge in analysis["scope_symbol_relations"]))

    def test_bad_source_refused(self):
        with self.assertRaisesRegex(PythonAnalysisError, "PARSE_REJECTED"):
            analyze_python_source("def :", source_ref="fixture:syntax-error")

    def test_compile_for_disassembly_does_not_run_program(self):
        result = analyze_python_source("raise RuntimeError('no execution')", source_ref="fixture:no-run")
        self.assertEqual(result["bytecode_status"], "COMPILED_FOR_DISASSEMBLY_ONLY")
        self.assertIn("RAISE_VARARGS", {instruction["opcode"] for instruction in result["instructions"]})

    def test_installed_roslyn_semantic_model_profile(self):
        root = Path(__file__).resolve().parents[1]
        dll = root / "languages" / "csharp_roslyn" / "bin" / "Debug" / "net9.0" / "Obsidia.RoslynCandidate.dll"
        if shutil.which("dotnet") is None or not dll.is_file():
            self.skipTest("build the bundled Roslyn helper with the installed .NET SDK to run this profile")
        source = "class C { int Add(int x, int y) { if (x > 0) return x + y; return 0; } }"
        payload = json.dumps({"source": source, "sourceRef": "fixture:csharp", "includeIdentifiers": False})
        completed = subprocess.run(["dotnet", str(dll)], input=payload + "\n", text=True,
                                   capture_output=True, check=True, timeout=30)
        result = json.loads(completed.stdout)
        self.assertEqual(result["schema"], "OBSIDIA_CSHARP_ROSLYN_STAGES_CANDIDATE_V1")
        self.assertEqual(result["status"], "SYNTAX_AND_SEMANTIC_DIAGNOSTICS_FREE")
        self.assertIn("IOperation" if "IOperation" in result["stages"] else "OPERATIONS", result["stages"])
        self.assertTrue(result["symbols"])
        self.assertTrue(any(edge["relationKind"] == "CSHARP_SYMBOL_REFERENCE"
                            for edge in result["relations"]))
        self.assertFalse(result["source_executed"])
        self.assertFalse(result["compilation_emitted"])
        self.assertTrue(result["operations"])
        self.assertTrue(result["control_flow_graphs"])
        self.assertTrue(result["basic_blocks"])
        self.assertTrue(result["control_flow_branches"])
        self.assertTrue(result["data_flow"])

    def test_roslyn_privacy_redacts_symbols_types_and_literals(self):
        root = Path(__file__).resolve().parents[1]
        dll = root / "languages" / "csharp_roslyn" / "bin" / "Debug" / "net9.0" / "Obsidia.RoslynCandidate.dll"
        if shutil.which("dotnet") is None or not dll.is_file():
            self.skipTest("build the bundled Roslyn helper with the installed .NET SDK to run this profile")
        source = "class SensitiveType { string SecretMethod(int PrivateParameter) => \"secret_literal_4821\" + PrivateParameter; }"
        payload = json.dumps({"source": source, "sourceRef": "fixture:privacy", "includeIdentifiers": False,
                              "includeLiterals": False})
        result = json.loads(subprocess.run(["dotnet", str(dll)], input=payload + "\n", text=True,
                                           capture_output=True, check=True, timeout=30).stdout)
        serialized = json.dumps(result)
        for secret in ("SensitiveType", "SecretMethod", "PrivateParameter", "secret_literal_4821", "4821"):
            self.assertNotIn(secret, serialized)
        self.assertTrue(all(symbol["symbolDisplay"] is None for symbol in result["symbols"]))
        self.assertTrue(all(symbol["declaredType"] is None for symbol in result["symbols"]))
        self.assertTrue(any(token["isIdentifier"] and token["text"] is None for token in result["tokens"]))
        self.assertTrue(any(token["isLiteral"] and token["text"] is None for token in result["tokens"]))
        self.assertFalse(result["tokens_reconstruction_ready"])

    def test_roslyn_assignment_targets_are_not_mislabeled_as_reads(self):
        root = Path(__file__).resolve().parents[1]
        dll = root / "languages" / "csharp_roslyn" / "bin" / "Debug" / "net9.0" / "Obsidia.RoslynCandidate.dll"
        if shutil.which("dotnet") is None or not dll.is_file():
            self.skipTest("build the bundled Roslyn helper with the installed .NET SDK to run this profile")
        source = "class C { int F(int x) { x = x + 1; return x; } }"
        result = json.loads(subprocess.run(["dotnet", str(dll)], input=json.dumps({
            "source": source, "sourceRef": "fixture:roslyn-lvalue", "includeIdentifiers": True,
        }) + "\n", text=True, capture_output=True, check=True, timeout=30).stdout)
        operations = {op["operationId"]: op for op in result["operations"]}
        assignments = [op for op in result["operations"] if op["operationKind"] == "SimpleAssignment"]
        self.assertTrue(assignments)
        self.assertEqual(assignments[0]["candidateIrPrimitive"], "WRITE")
        targets = [edge["toOperation"] for edge in result["operation_relations"]
                   if edge["fromOperation"] == assignments[0]["operationId"]]
        self.assertTrue(targets)
        self.assertIsNone(operations[targets[0]]["candidateIrPrimitive"])
        self.assertTrue(any(op["operationKind"] == "ParameterReference" and op["candidateIrPrimitive"] == "READ"
                            for op in result["operations"]))

    def test_roslyn_reconstructs_from_exported_tokens_and_refuses_redacted(self):
        root = Path(__file__).resolve().parents[1]
        dll = root / "languages" / "csharp_roslyn" / "bin" / "Debug" / "net9.0" / "Obsidia.RoslynCandidate.dll"
        if shutil.which("dotnet") is None or not dll.is_file():
            self.skipTest("build the bundled Roslyn helper with the installed .NET SDK to run this profile")
        source = "class C { int F(int x) { return x + 7; } }"
        analyze = json.loads(subprocess.run(["dotnet", str(dll)], input=json.dumps({
            "source": source, "sourceRef": "fixture:token-reverse", "includeIdentifiers": True,
            "includeLiterals": True}) + "\n", text=True, capture_output=True, check=True, timeout=30).stdout)
        replay = json.loads(subprocess.run(["dotnet", str(dll)], input=json.dumps({
            "action": "reconstructTokens", "tokens": analyze["tokens"]}) + "\n",
            text=True, capture_output=True, check=True, timeout=30).stdout)
        self.assertEqual(replay["status"], "EXPORTED_TOKEN_SYNTAX_RECONSTRUCTION_PASS")
        self.assertTrue(replay["token_kinds_match"])
        self.assertFalse(replay["source_reused"])
        redacted_source = json.loads(subprocess.run(["dotnet", str(dll)], input=json.dumps({
            "source": source, "sourceRef": "fixture:token-reverse-redacted", "includeIdentifiers": False,
            "includeLiterals": False}) + "\n", text=True, capture_output=True, check=True, timeout=30).stdout)
        redacted = json.loads(subprocess.run(["dotnet", str(dll)], input=json.dumps({
            "action": "reconstructTokens", "tokens": redacted_source["tokens"]}) + "\n",
            text=True, capture_output=True, check=True, timeout=30).stdout)
        self.assertEqual(redacted["status"], "REFUSE_INFORMATION_REDACTED")

    def test_roslyn_separates_syntax_parse_from_semantic_errors(self):
        root = Path(__file__).resolve().parents[1]
        dll = root / "languages" / "csharp_roslyn" / "bin" / "Debug" / "net9.0" / "Obsidia.RoslynCandidate.dll"
        if shutil.which("dotnet") is None or not dll.is_file():
            self.skipTest("build the bundled Roslyn helper with the installed .NET SDK to run this profile")
        source = "class C { int F() { return MissingName; } }"
        result = json.loads(subprocess.run(["dotnet", str(dll)], input=json.dumps({
            "source": source, "sourceRef": "fixture:semantic-error"}) + "\n", text=True,
            capture_output=True, check=True, timeout=30).stdout)
        self.assertEqual(result["status"], "SYNTAX_PARSED_WITH_SEMANTIC_ERRORS")
        self.assertIn("CS0103", result["error_diagnostic_codes"])
        self.assertFalse(result["compilation_emitted"])


if __name__ == "__main__":
    unittest.main()
