import os
import pathlib
import unittest

from obsidia_codex2.treesitter_language import analyze_tree_sitter

ROOT = pathlib.Path(__file__).resolve().parents[1]
CACHE = pathlib.Path(os.environ.get("TEMP", ".")) / "obsidia-codex2-tree-sitter-cache"


class TreeSitterLanguageTests(unittest.TestCase):
    def test_multiple_native_grammars_export_cst_without_semantic_claim(self):
        profiles = {
            "python": "def f(x):\n    return x + 1\n",
            "rust": "fn f(x: i32) -> i32 { x + 1 }\n",
            "typescript": "function f(x: number): number { return x + 1; }\n",
            "go": "package p\nfunc f(x int) int { return x + 1 }\n",
            "c": "int f(int x) { return x + 1; }\n",
            "cpp": "int f(int x) { return x + 1; }\n",
            "csharp": "class C { int F(int x) => x + 1; }\n",
            "java": "class C { int f(int x) { return x + 1; } }\n",
        }
        for language, source in profiles.items():
            with self.subTest(language=language):
                result = analyze_tree_sitter(source, language, source_ref=f"fixture:{language}", cache_dir=str(CACHE))
                self.assertGreater(result["node_count"], 1)
                self.assertEqual(result["relation_count"], result["node_count"] - 1)
                self.assertEqual(result["semantic_analysis"], "NOT_PERFORMED")
                self.assertFalse(result["causal_claims"])
                self.assertTrue(all(node["text"] is None for node in result["nodes"]))

    def test_error_nodes_reported(self):
        result = analyze_tree_sitter("def broken(:\n", "python", source_ref="fixture:bad", cache_dir=str(CACHE))
        self.assertTrue(result["parse_has_error"])
        self.assertTrue(any(node["is_error"] or node["is_missing"] for node in result["nodes"]))


if __name__ == "__main__":
    unittest.main()
