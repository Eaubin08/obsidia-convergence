import unittest
from obsidia_codex2.java_language import analyze_java_source
class JavaLanguageTests(unittest.TestCase):
 def test_javac_tree_api_exports_symbols_types_and_operation_candidates_without_execution(self):
  src="class Candidate { static int plus(int a, int b) { int c = a + b; if (c > 0) return c; return 0; } }"
  result=analyze_java_source(src)
  self.assertEqual(result["schema"],"OBSIDIA_JAVAC_TREE_API_CANDIDATE_V1")
  self.assertFalse(result["identifier_text_included"])
  self.assertTrue(any(n["kind"]=="RETURN" for n in result["nodes"]))
  self.assertTrue(any(n["kind"]=="IF" for n in result["nodes"]))
  self.assertTrue(any(n["symbol_id"] for n in result["nodes"]))
  self.assertTrue(all(n["start"] >= 0 and n["end"] >= n["start"] for n in result["nodes"]))
  self.assertFalse(any(n["operation_candidate"] == "CALL" for n in result["nodes"]))
  self.assertTrue(any(e["relation"]=="JAVA_SYMBOL_REFERENCE" for e in result["relations"]))
  self.assertEqual(result["error_count"],0)
  self.assertFalse(result["target_code_generated"]);self.assertFalse(result["target_code_executed"])
 def test_javac_reports_semantic_errors_separately_from_tree_export(self):
  result=analyze_java_source("class Candidate { Missing f; }")
  self.assertGreater(result["error_count"],0)
  self.assertTrue(result["nodes"])
  self.assertFalse(result["target_code_executed"])
 def test_identifiers_are_redacted_by_default(self):
  result=analyze_java_source("class Candidate { int secretName=1; }")
  self.assertFalse(any(n["identifier"] for n in result["nodes"]))
