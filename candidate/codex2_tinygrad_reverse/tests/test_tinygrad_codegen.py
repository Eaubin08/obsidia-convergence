from __future__ import annotations

import importlib.util
import unittest

from obsidia_codex2.tinygrad_codegen import _stable_graph_stage, render_tinygrad_sink


@unittest.skipUnless(importlib.util.find_spec("tinygrad"), "pinned Tinygrad wheel is not installed")
class TinygradRendererTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from tinygrad.dtype import dtypes
        from tinygrad.helpers import Target
        from tinygrad.renderer.cstyle import ClangRenderer, OpenCLRenderer
        from tinygrad.renderer.ptx import PTXRenderer
        from tinygrad.renderer.wgsl import WGSLRenderer
        cls.renderers = {
            "C": (ClangRenderer, Target("CLANG", "CLANG", "x86_64,znver2")),
            "OpenCL": (OpenCLRenderer, Target("OPENCL", "OPENCL", "generic")),
            "PTX": (PTXRenderer, Target("CUDA", "PTX", "sm_80")),
            "WGSL": (WGSLRenderer, Target("WEBGPU", "WGSL", "generic")),
        }
        cls.dtype = dtypes

    def _corpus(self):
        from tinygrad import Tensor
        dtypes = self.dtype
        x = Tensor([1, 2], dtype=dtypes.int, device="PYTHON")
        shared = x * 2
        return {
            "arithmetic_buffers": shared + 3,
            "comparison_condition": (x > 0).where(x, 0),
            "type_conversion": x.cast(dtypes.float) + 1.5,
            "vector_movement_reduction": x.reshape(2, 1).expand(2, 2).sum(axis=1),
            "shared_dependencies": shared + shared,
        }

    def test_native_lowering_and_four_renderer_families(self):
        from tinygrad.uop.ops import Ops
        corpus = self._corpus()
        markers = {"C": "void E_", "OpenCL": "__kernel", "PTX": ".visible .entry", "WGSL": "@group(0)"}
        for case_name, tensor in corpus.items():
            scheduled = tensor.schedule_linear()
            sinks = [node for node in scheduled.toposort() if node.op is Ops.SINK]
            self.assertTrue(sinks, case_name)
            for renderer_name, (renderer_class, target) in self.renderers.items():
                with self.subTest(case=case_name, renderer=renderer_name):
                    result = render_tinygrad_sink(sinks[-1], renderer_class(target))
                    self.assertEqual(result["status"], "RENDERED_SOURCE_CANDIDATE")
                    self.assertTrue(result["lowering_performed"])
                    self.assertTrue(result["renderer_invoked"])
                    self.assertFalse(result["compiler_invoked"])
                    self.assertFalse(result["device_selected"])
                    self.assertFalse(result["tensor_realized"])
                    self.assertFalse(result["program_executed"])
                    self.assertGreater(result["input_sink"]["relation_count"], 0)
                    self.assertGreater(result["lowered_sink"]["relation_count"], 0)
                    self.assertGreater(result["linearized_graph"]["node_count"], 1)
                    self.assertIn("nodes", result["input_sink"])
                    self.assertIn("relations", result["lowered_sink"])
                    self.assertIn("rewrite_trace", result)
                    self.assertEqual(result["rewrite_trace"]["status"], "NOT_EXPOSED_BY_RETURN_VALUE_API")
                    self.assertIsNone(result["input_sink"]["native_representation_sha256"])
                    self.assertEqual(result["input_sink"]["native_representation_identity"],
                                     "INCOMPLETE_OR_REDACTED")
                    self.assertIn(markers[renderer_name], result["source"])

    def test_sink_contract_refuses_non_sink(self):
        from tinygrad.uop.ops import Ops, UOp
        from tinygrad.helpers import Target
        from tinygrad.renderer.cstyle import ClangRenderer
        with self.assertRaisesRegex(ValueError, "SINK_REQUIRED"):
            render_tinygrad_sink(UOp(Ops.CONST, dtype=self.dtype.int, arg=1),
                                 ClangRenderer(Target("CLANG", "CLANG", "x86_64,znver2")))

    def test_scoped_fingerprints_preserve_argument_discrimination_and_redaction(self):
        from tinygrad.uop.ops import Ops, UOp
        first = UOp(Ops.CONST, dtype=self.dtype.int, arg=1)
        second = UOp(Ops.CONST, dtype=self.dtype.int, arg=2)
        redacted_first = _stable_graph_stage(first)
        redacted_second = _stable_graph_stage(second)
        self.assertEqual(redacted_first["abstract_structure_sha256"],
                         redacted_second["abstract_structure_sha256"])
        self.assertNotEqual(redacted_first["operational_graph_sha256"],
                            redacted_second["operational_graph_sha256"])
        self.assertEqual(redacted_first["native_representation_identity"],
                         "INCOMPLETE_OR_REDACTED")
        self.assertIsNone(redacted_first["native_representation_sha256"])
        self.assertTrue(redacted_first["nodes"][0]["arg"]["redacted"])
        self.assertFalse(redacted_first["nodes"][0]["arg_reversible"])

        disclosed_first = _stable_graph_stage(first, include_arguments=True)
        disclosed_second = _stable_graph_stage(second, include_arguments=True)
        self.assertEqual(disclosed_first["native_representation_identity"], "COMPLETE")
        self.assertNotEqual(disclosed_first["native_representation_sha256"],
                            disclosed_second["native_representation_sha256"])
        self.assertEqual(disclosed_first["nodes"][0]["arg"], 1)

    def test_provenance_fingerprint_is_separate_from_graph_identity(self):
        from tinygrad.uop.ops import Ops, UOp
        root = UOp(Ops.CONST, dtype=self.dtype.int, arg=11)
        one = _stable_graph_stage(root, include_arguments=True, source_ref="fixture:a")
        two = _stable_graph_stage(root, include_arguments=True, source_ref="fixture:b")
        self.assertEqual(one["operational_graph_sha256"], two["operational_graph_sha256"])
        self.assertEqual(one["native_representation_sha256"], two["native_representation_sha256"])
        self.assertNotEqual(one["provenance_sha256"], two["provenance_sha256"])


if __name__ == "__main__":
    unittest.main()
