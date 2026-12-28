import importlib.util
import unittest

from obsidia_codex2.matcher_acquisition import acquire_active_pattern_profiles


@unittest.skipUnless(importlib.util.find_spec("tinygrad"), "pinned Tinygrad wheel unavailable")
class NativeMatcherAcquisitionTests(unittest.TestCase):
    def test_patterns_are_submitted_to_authentic_matcher_with_attribution(self):
        result = acquire_active_pattern_profiles(max_variants_per_pattern=16)
        counts = result["counts"]
        self.assertEqual(counts["catalogued_patterns"], 189)
        self.assertEqual(counts["witnesses_generated_and_directly_matched"], 189)
        self.assertEqual(counts["witness_failures_within_budget"], 0)
        self.assertGreater(counts["complete_matcher_callbacks_attributed"], 0)
        self.assertGreater(counts["graph_rewrites_applied"], 0)
        self.assertEqual(counts["instrumentation_disagreements"], 0)
        for identity in ("symbolic_simple:37", "symbolic:37"):
            profile = next(row for row in result["profiles"] if row["identity"] == identity)
            self.assertTrue(profile["direct_pattern_match"])
            self.assertEqual(profile["input_graph"]["nodes"][-1]["native_op"], "CMPNE")
            repeated_capture_edges = [edge for edge in profile["input_graph"]["relations"]
                if edge["to_node"] == profile["input_graph"]["nodes"][-1]["node_id"]]
            self.assertEqual(len(repeated_capture_edges), 2)
            self.assertEqual(repeated_capture_edges[0]["from_node"], repeated_capture_edges[1]["from_node"])
        self.assertFalse(result["instrumentation"]["wheel_modified"])
        self.assertFalse(result["instrumentation"]["gpu_execution"])
        self.assertTrue(all("callback_returned_replacement" not in row for row in result["profiles"]))
        self.assertTrue(any(row["matcher_status"] == "NATIVE_MATCHER_REFUSED_OR_CALLBACK_FAILED"
                            for row in result["profiles"]))


if __name__ == "__main__":
    unittest.main()
