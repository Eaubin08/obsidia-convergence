"""Optional integration test against the pinned, isolated Tinygrad release."""
from __future__ import annotations

import importlib.util
import importlib
import sys
import unittest
from pathlib import Path

from obsidia_codex2.uop_graph import (
    catalog_tinygrad_dtypes, catalog_tinygrad_ops, construct_tinygrad_uops,
    export_uop_graph, verify_uop_graph,
)
from obsidia_codex2.kernel_composition import tinygrad_graph_to_readonly_context
from obsidia_codex2.ir_grammar_model import (
    Graph as CandidateGraph, tinygrad_to_candidate, candidate_to_tinygrad_export,
)


def _fold_const_add(x, y):
    from tinygrad.uop.ops import UOp
    return UOp.const(x.arg + y.arg, dtype=x.dtype)


def _historical_readonly_functions():
    base = (Path(__file__).resolve().parents[1] / "references" / "codex1_final"
            / "assembly" / "g1_g2_runtime_v1")
    sys.path.insert(0, str(base))
    ir_l2 = importlib.import_module("obsidia_ir_l2_v1")
    bridge = importlib.import_module("obsidia_kx108_readonly_context_bridge_v1")
    fixtures = base / "tests" / "fixtures" / "p1_kx108_historical"
    def load(name, file):
        spec = importlib.util.spec_from_file_location(name, fixtures / file)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        return module
    builder = load("codex1_context_packet_v2", "context_packet_builder_v2.py")
    checker = load("codex1_x108_context_boundary", "x108_context_boundary.py")
    return ir_l2.encode_value_to_ir, bridge.bind_ir_to_readonly_context_v2, \
        builder.build_context_packet_v2, checker.check_x108_context_boundary


@unittest.skipUnless(importlib.util.find_spec("tinygrad"),
                     "optional tinygrad 0.14.0 wheel is not installed")
class Tinygrad014IntegrationTests(unittest.TestCase):
    def test_preserved_native_rewrite_trace_is_a_single_fixture_not_a_general_law(self):
        import json
        trace = json.loads((Path(__file__).resolve().parents[1] / "reports" /
                            "tinygrad_native_rewrite_trace_20261215.json").read_text("utf-8"))
        before = trace["input_graph"]
        after = trace["output_graph"]
        before_values = [node["arg"] for node in before["nodes"] if node["native_op"] == "CONST"]
        after_values = [node["arg"] for node in after["nodes"] if node["native_op"] == "CONST"]
        self.assertEqual(trace["status"], "NATIVE_PATTERN_MATCH_TRACE_RECORDED")
        self.assertEqual(before_values, [2, 3])
        self.assertEqual(after_values, [5])
        self.assertEqual(before["operation_counts"], {"ADD": 1, "CONST": 2})
        self.assertEqual(after["operation_counts"], {"CONST": 1})

    def test_native_fold_rule_is_induced_in_bounded_class_and_heldout(self):
        from obsidia_codex2.rule_induction import (
            induce_from_native_observations, tinygrad_fold_observation, validate_on_native_holdout,
        )
        training = [tinygrad_fold_observation("ADD", a, b) for a, b in ((2, 3), (7, 4), (1, 9))]
        candidate = induce_from_native_observations(training)
        self.assertEqual(candidate["status"], "INDUCED_IN_BOUNDED_HYPOTHESIS_CLASS")
        self.assertEqual(candidate["selected"], "ADD")
        heldout = [tinygrad_fold_observation("ADD", a, b) for a, b in ((8, 11), (-2, 3))]
        result = validate_on_native_holdout(candidate, heldout, training)
        self.assertEqual(result["status"], "EMPIRICALLY_MATCHED_ON_NATIVE_HOLDOUT")
        self.assertEqual(result["holdout_record_count"], 2)
        self.assertEqual(result["distinct_holdout_case_count"], 2)
        self.assertFalse(any(row["execution_performed"] for row in training + heldout))
        self.assertTrue(all(item["native_target_operation"] == "ADD" for item in candidate["counterexamples"]))

    def test_duplicate_holdout_records_do_not_count_as_distinct_cases(self):
        from obsidia_codex2.rule_induction import induce_from_native_observations, tinygrad_fold_observation, validate_on_native_holdout
        training = [tinygrad_fold_observation("ADD", 2, 3), tinygrad_fold_observation("ADD", 7, 4)]
        rule = induce_from_native_observations(training)
        one = tinygrad_fold_observation("ADD", 8, 11)
        result = validate_on_native_holdout(rule, [one, dict(one)], training)
        self.assertEqual(result["status"], "INSUFFICIENT_DISTINCT_HOLDOUT")
        self.assertEqual(result["holdout_record_count"], 2)
        self.assertEqual(result["distinct_holdout_case_count"], 1)

    def test_holdout_from_other_native_operation_is_not_implicit_validation(self):
        from obsidia_codex2.rule_induction import induce_from_native_observations, tinygrad_fold_observation, validate_on_native_holdout
        training = [tinygrad_fold_observation("ADD", 2, 3), tinygrad_fold_observation("ADD", 7, 4)]
        rule = induce_from_native_observations(training)
        holdout = [tinygrad_fold_observation("MUL", 2, 2), tinygrad_fold_observation("SUB", 3, 0)]
        result = validate_on_native_holdout(rule, holdout, training)
        self.assertEqual(result["status"], "HOLDOUT_CONTRACT_MISMATCH")

    def test_synthesis_budget_counts_atoms_and_expressions(self):
        from obsidia_codex2.rule_induction import synthesize_integer_expression, tinygrad_fold_observation
        rows = [tinygrad_fold_observation("ADD", 2, 3)]
        result = synthesize_integer_expression(rows, max_candidates=1)
        self.assertEqual(result["status"], "SEARCH_INCOMPLETE_BUDGET")
        self.assertLessEqual(result["candidate_count"], 1)
        self.assertLessEqual(result["evaluated_count"], 1)
        self.assertFalse(result["search_complete_within_declared_space"])

    def test_mixed_operation_synthesis_requires_explicit_common_law_problem(self):
        from obsidia_codex2.rule_induction import synthesize_integer_expression, tinygrad_fold_observation
        rows = [tinygrad_fold_observation("ADD", 2, 2), tinygrad_fold_observation("MUL", 2, 2)]
        implicit = synthesize_integer_expression(rows)
        self.assertEqual(implicit["status"], "MIXED_NATIVE_TARGETS_REQUIRE_EXPLICIT_TRANSFER_PROBLEM")
        explicit = synthesize_integer_expression(rows, problem={"mode": "common_operation_relation",
                                                                 "relation": "candidate_common_integer_result"})
        self.assertEqual(explicit["problem"]["operations"], ["ADD", "MUL"])
        self.assertEqual(explicit["problem"]["mode"], "common_operation_relation")

    def test_native_symbolic_pattern_catalogue_has_pinned_provenance(self):
        from obsidia_codex2.rule_induction import extract_tinygrad_pattern_catalogue
        catalogue = extract_tinygrad_pattern_catalogue()
        self.assertEqual(catalogue["matcher_counts"], {"symbolic_simple": 71, "symbolic": 118})
        self.assertEqual(catalogue["pattern_count"], 189)
        self.assertTrue(all(row["native_operations"] and row["callback_name"]
                            for row in catalogue["patterns"]))
        self.assertEqual(catalogue["status"], "RECURSIVE_PATTERN_STRUCTURE_EXTRACTED_NOT_SEMANTICALLY_QUALIFIED")

    def test_empty_holdout_is_not_positive_validation(self):
        from obsidia_codex2.rule_induction import induce_from_native_observations, tinygrad_fold_observation, validate_on_native_holdout
        training = [tinygrad_fold_observation("ADD", a, b) for a, b in ((2, 3), (7, 4), (1, 9))]
        rule = induce_from_native_observations(training)
        result = validate_on_native_holdout(rule, [])
        self.assertEqual(result["status"], "NO_HELDOUT_DATA")
        self.assertFalse(result["empirical_validation"])

    def test_nonempty_holdout_requires_separate_replayed_training_set(self):
        from obsidia_codex2.rule_induction import induce_from_native_observations, tinygrad_fold_observation, validate_on_native_holdout
        training = [tinygrad_fold_observation("ADD", 2, 3), tinygrad_fold_observation("ADD", 7, 4)]
        rule = induce_from_native_observations(training)
        heldout = [tinygrad_fold_observation("ADD", 9, 6)]
        self.assertEqual(validate_on_native_holdout(rule, heldout)["status"], "TRAINING_SET_REQUIRED")
        self.assertEqual(validate_on_native_holdout(rule, training, training)["status"], "TRAINING_HOLDOUT_OVERLAP")
        self.assertEqual(validate_on_native_holdout(rule, heldout, training)["status"], "INSUFFICIENT_DISTINCT_HOLDOUT")

    def test_forged_hash_or_observation_fields_do_not_establish_native_provenance(self):
        from obsidia_codex2.rule_induction import induce_from_native_observations, tinygrad_fold_observation
        row = tinygrad_fold_observation("ADD", 2, 3)
        row["source_sha256"] = "FAKE"
        rejected = induce_from_native_observations([row])
        self.assertEqual(rejected["status"], "OBSERVATIONS_UNAUTHENTICATED_OR_REPLAY_MISMATCH")
        row2 = tinygrad_fold_observation("ADD", 2, 3)
        row2["output"] = 999
        from obsidia_codex2.rule_induction import _canonical_hash
        row2["observation_sha256"] = _canonical_hash({k:v for k,v in row2.items() if k != "observation_sha256"})
        self.assertEqual(induce_from_native_observations([row2])["status"], "OBSERVATIONS_UNAUTHENTICATED_OR_REPLAY_MISMATCH")
        row3 = tinygrad_fold_observation("ADD", 2, 3)
        row3["source_sha256"] = "FAKE"
        row3["observation_sha256"] = _canonical_hash({k:v for k,v in row3.items() if k != "observation_sha256"})
        self.assertEqual(induce_from_native_observations([row3])["status"], "OBSERVATIONS_UNAUTHENTICATED_OR_REPLAY_MISMATCH")

    def test_observation_identity_differs_from_mechanism_fingerprint(self):
        from obsidia_codex2.rule_induction import tinygrad_fold_observation
        a = tinygrad_fold_observation("ADD", 2, 3)
        b = tinygrad_fold_observation("ADD", 4, 5)
        self.assertEqual(a["mechanism_source_sha256"], b["mechanism_source_sha256"])
        self.assertNotEqual(a["observation_sha256"], b["observation_sha256"])

    def test_recursive_patterns_and_operation_families_are_catalogued(self):
        from obsidia_codex2.rule_induction import catalog_native_fold_profiles, extract_tinygrad_pattern_catalogue
        catalogue = extract_tinygrad_pattern_catalogue()
        self.assertGreater(catalogue["unique_recursive_motif_count"], 0)
        self.assertTrue(all("recursive_pattern" in row for row in catalogue["patterns"]))
        profiles = catalog_native_fold_profiles()
        self.assertEqual(profiles["operation_count"], 27)
        self.assertGreaterEqual(profiles["profile_count"], 27)
        self.assertIn("float32_safe_domain_probe", profiles["profile_families"])
        self.assertTrue(all(row["status"] in {"NATIVE_CONSTANT_FOLD_OBSERVED", "SAMPLE_REFUSED_OR_UNSUPPORTED"}
                            for row in profiles["profiles"]))
        self.assertTrue(all("input_dtype_names" in row and "result_dtype_name" in row
                            for row in profiles["profiles"]))

    def test_additive_identity_law_is_observed_independently_by_tinygrad_and_llvm(self):
        from obsidia_codex2.cross_engine_laws import qualify_additive_identity_transfer
        result = qualify_additive_identity_transfer()
        self.assertEqual(result["status"], "CROSS_ENGINE_LAW_TRANSFER_BOUNDED", result)
        self.assertEqual(result["tinygrad"]["status"], "NATIVE_SIMPLIFICATION_OBSERVED")
        self.assertEqual(result["llvm"]["status"], "NATIVE_INSTCOMBINE_OBSERVED")
        self.assertEqual(result["mlir_opt"], "AVAILABLE_VERSIONED_PATH")
        self.assertIn("18.1.3", result["mlir_version"])
        self.assertFalse(result["llvm"].get("execution_performed", False))

    def test_tinygrad_laws_are_reused_through_ir_mlir_llvm_and_wasm(self):
        from obsidia_codex2.industrial_law_reuse import build_automatic_law_reuse_campaign
        result = build_automatic_law_reuse_campaign()
        self.assertEqual(result["status"], "MULTI_LAW_MULTISTAGE_NATIVE_REUSE_QUALIFIED", result)
        self.assertEqual(result["law_count"], 7)
        self.assertEqual(result["profile_count"], 7)
        self.assertEqual(result["lean_proof"]["status"], "GENERATED_RUNTIME_AST_LEAN_PROOFS_PASS")
        self.assertEqual(result["lean_proof"]["axiom_dependencies"]["equiv_0_tinygrad_int_add_zero"], [])
        self.assertIn("propext", result["lean_proof"]["axiom_dependencies"]["equiv_1_tinygrad_int_mul_one"])
        self.assertEqual({row["status"] for row in result["target_profiles"]},
                         {"TINYGRAD_IR_MLIR_LLVM_WASM_PROFILE_QUALIFIED"})
        self.assertTrue(all(row["canonical_result_matches_law"] and row["llvm_result_matches_law"]
                            and row["function_type_preserved"] and row["wasm_wat_roundtrip"]["valid"]
                            and not row["execution_performed"] for row in result["target_profiles"]))
        self.assertEqual({row["law"] for row in result["target_profiles"]},
            {"tinygrad_int_add_zero", "tinygrad_int_mul_one", "tinygrad_int_mul_zero",
             "tinygrad_i32_and_zero", "tinygrad_i32_or_zero", "tinygrad_i32_xor_zero",
             "tinygrad_i32_or_idempotence"})
        active = next(row for row in result["law_registry"] if row["identity"] == "tinygrad_i32_or_idempotence")
        self.assertEqual(active["mathematical_qualification"]["status"],
                         "BITVEC_MODEL_PROOF_AND_TINYGRAD_MAPPING_PASS")
        self.assertFalse(active["mathematical_qualification"]["runtime_conformance"].startswith("PROVEN"))
        self.assertTrue(all("arith" in row["mlir_before"]["dialects_observed"]
                            and "llvm" in row["mlir_llvm_dialect"]["dialects_observed"]
                            for row in result["target_profiles"]))
        self.assertEqual(result["selection_count"], result["selection_profiles_consumed"])
        self.assertTrue(all(row["wasm_operational_reverse"]["native_opcode_status"] == "RECOGNIZED_UNQUALIFIED"
                            and row["wasm_operational_reverse"]["candidate_graph"]["schema"] ==
                            "OBSIDIA_IR_TYPED_GRAMMAR_CANDIDATE_V1" for row in result["target_profiles"]))
        from obsidia_codex2.ir_grammar_model import Graph
        for row in result["target_profiles"]:
            reverse_graph = Graph.from_record(row["wasm_operational_reverse"]["candidate_graph"])
            reverse_graph.validate()
        self.assertTrue(all(row["artifacts"] for row in result["target_profiles"]))

    def test_codex2_law_serializes_through_common_codex1_candidate_envelope(self):
        import json
        from obsidia_codex2.common_knowledge_interop import codex2_law_to_common_envelope, validate_common_envelope
        from obsidia_codex2.industrial_law_reuse import build_automatic_law_reuse_campaign
        campaign = build_automatic_law_reuse_campaign()
        law = campaign["law_registry"][0]
        profile = next(p for p in campaign["target_profiles"] if p["law"] == law["identity"])
        envelope = codex2_law_to_common_envelope(law, profile)
        validate_common_envelope(json.loads(json.dumps(envelope)))
        self.assertFalse(envelope["canonical"])
        self.assertEqual(envelope["qualification"]["state"], "PROFILE_TESTED")
        self.assertFalse(envelope["qualification"]["evidence_digest_is_authenticity"])
        self.assertEqual(envelope["composition"]["seam"], "RESOLVED")

    def test_candidate_projection_detects_changed_graph_before_and_after_hash_recompute(self):
        import copy
        from obsidia_codex2.industrial_law_reuse import _candidate_graph_expr, _record_sha, build_automatic_law_reuse_campaign
        from obsidia_codex2.ir_grammar_model import GrammarError
        campaign = build_automatic_law_reuse_campaign()
        pair = campaign["native_graph_and_candidate_ir_pairs"][0]
        record = copy.deepcopy(pair["input_candidate_ir"])
        add = next(node for node in record["nodes"] if node["opcode"] == "ADD")
        add["primitive"] = "ERROR"
        with self.assertRaisesRegex(ValueError, "IDENTITY_OR_INTEGRITY_MISMATCH"):
            _candidate_graph_expr(record, expected_sha256=pair["input_candidate_ir_sha256"])
        with self.assertRaisesRegex(ValueError, "VALIDATION_FAILED"):
            _candidate_graph_expr(record, expected_sha256=_record_sha(record))

    def test_candidate_projection_rejects_i32_constant_outside_declared_range(self):
        import copy
        from obsidia_codex2.industrial_law_reuse import _candidate_graph_expr, _record_sha, build_automatic_law_reuse_campaign
        campaign = build_automatic_law_reuse_campaign()
        pair = campaign["native_graph_and_candidate_ir_pairs"][0]
        record = copy.deepcopy(pair["input_candidate_ir"])
        constant = next(node for node in record["nodes"] if node["opcode"] == "CONST")
        constant["argument"] = 1 << 40
        with self.assertRaisesRegex(ValueError, "VALIDATION_FAILED"):
            _candidate_graph_expr(record, expected_sha256=_record_sha(record))

    def test_pipeline_selector_refuses_operation_missing_from_any_stage(self):
        from obsidia_codex2.industrial_law_reuse import _native_law_observations, select_law_for_route
        laws, _ = _native_law_observations()
        add_law = next(law for law in laws if law["identity"] == "tinygrad_int_add_zero")
        capability = {"route": "TINYGRAD_IR_MLIR_LLVM_WASM", "width_bits": 32,
                      "accepted_variable_range": [-100, 100],
                      "target_operations": {"mlir": "arith.subi", "llvm": "llvm.sub", "wasm": "i32.sub"}}
        self.assertEqual(select_law_for_route(add_law, capability)["status"],
                         "REFUSED_TARGET_CONTRACT_INCOMPATIBLE")

    def test_native_uop_roundtrip_through_typed_candidate_grammar(self):
        from tinygrad.dtype import dtypes
        from tinygrad.uop.ops import Ops, UOp
        left = UOp(Ops.CONST, dtype=dtypes.int32, arg=17)
        right = UOp(Ops.CONST, dtype=dtypes.int32, arg=4)
        root = UOp(Ops.SUB, dtype=dtypes.int32, src=(left, right))
        original = export_uop_graph(root, source_ref="fixture:typed-grammar", tinygrad_version="0.14.0",
                                    include_arguments=True)
        candidate = tinygrad_to_candidate(original)
        restored = CandidateGraph.from_record(candidate.to_record())
        native_record = candidate_to_tinygrad_export(restored)
        self.assertEqual(verify_uop_graph(native_record, ops_catalogue=Ops)["status"],
                         "UOP_GRAPH_CANDIDATE_VERIFIED")
        self.assertEqual(original["graph_sha256"], native_record["graph_sha256"])
        rebuilt = construct_tinygrad_uops(native_record, ops=Ops, uop_type=UOp,
                                          dtype_catalogue=dtypes)
        rebuilt_export = export_uop_graph(rebuilt[-1], source_ref=original["source_ref"],
                                          tinygrad_version="0.14.0", include_arguments=True)
        self.assertEqual(original["graph_sha256"], rebuilt_export["graph_sha256"])
        self.assertEqual(restored.nodes[-1].opcode, "SUB")
        self.assertEqual(restored.nodes[-1].result_type.native_bitsize, 32)

    def test_candidate_grammar_preserves_native_signed_unsigned_dtype_identity(self):
        from tinygrad.dtype import dtypes
        from tinygrad.uop.ops import Ops, UOp
        signed = UOp(Ops.CONST, dtype=dtypes.int, arg=7)
        unsigned = UOp(Ops.CONST, dtype=dtypes.uint, arg=7)
        signed_graph = tinygrad_to_candidate(export_uop_graph(
            signed, source_ref="fixture:signed", tinygrad_version="0.14.0", include_arguments=True))
        unsigned_graph = tinygrad_to_candidate(export_uop_graph(
            unsigned, source_ref="fixture:unsigned", tinygrad_version="0.14.0", include_arguments=True))
        self.assertNotEqual(signed_graph.nodes[0].result_type, unsigned_graph.nodes[0].result_type)
        signed_roundtrip = candidate_to_tinygrad_export(CandidateGraph.from_record(signed_graph.to_record()))
        unsigned_roundtrip = candidate_to_tinygrad_export(CandidateGraph.from_record(unsigned_graph.to_record()))
        self.assertEqual(signed_roundtrip["nodes"][0]["dtype_descriptor"]["name"], "int")
        self.assertEqual(unsigned_roundtrip["nodes"][0]["dtype_descriptor"]["name"], "unsigned int")

    def test_native_uop_graph_and_simplify_without_backend_execution(self):
        from tinygrad.dtype import AddrSpace, dtypes
        from tinygrad.uop.ops import GroupOp, Ops, UOp

        left = UOp.const(2, dtype=dtypes.int32)
        right = UOp.const(3, dtype=dtypes.int32)
        expression = left + right
        before = export_uop_graph(expression, source_ref="fixture:tinygrad-0.14.0-add",
                                  tinygrad_version="0.14.0", include_arguments=True)
        self.assertIn("ADD", {node["native_op"] for node in before["nodes"]})
        self.assertEqual(verify_uop_graph(before, ops_catalogue=Ops)["status"], "UOP_GRAPH_CANDIDATE_VERIFIED")

        rebuilt = construct_tinygrad_uops(
            before, ops=Ops, uop_type=UOp, dtype_catalogue=dtypes,
            enum_types={"AddrSpace": AddrSpace})
        after_roundtrip = export_uop_graph(rebuilt[-1], source_ref=before["source_ref"],
                                           tinygrad_version="0.14.0", include_arguments=True)
        self.assertEqual(verify_uop_graph(after_roundtrip, ops_catalogue=Ops)["status"],
                         "UOP_GRAPH_CANDIDATE_VERIFIED")
        self.assertEqual(before["graph_sha256"], after_roundtrip["graph_sha256"])
        self.assertEqual(rebuilt[-1].dtype, dtypes.int)

        simplified = expression.simplify()
        after = export_uop_graph(simplified, source_ref="fixture:tinygrad-0.14.0-simplified",
                                 tinygrad_version="0.14.0")
        self.assertIs(simplified.op, Ops.CONST)
        self.assertEqual(verify_uop_graph(after, ops_catalogue=Ops)["status"], "UOP_GRAPH_CANDIDATE_VERIFIED")
        self.assertFalse(before["authority"]["execution_authorized"])
        self.assertFalse(after["authority"]["execution_authorized"])

    def test_native_ops_catalogue_and_group_families(self):
        from tinygrad.uop.ops import GroupOp, Ops
        catalogue = catalog_tinygrad_ops(Ops, tinygrad_version="0.14.0", group_op=GroupOp)
        self.assertEqual(catalogue["operation_count"], 79)
        self.assertFalse(catalogue["execution_performed"])
        self.assertTrue(any("Binary" in item["native_families"] for item in catalogue["operations"]))
        self.assertTrue(any("Movement" in item["native_families"] for item in catalogue["operations"]))

    def test_scalar_and_vector_shape_type_roundtrip(self):
        from tinygrad.dtype import dtypes
        from tinygrad.uop.ops import Ops, UOp
        a = UOp(Ops.CONST, dtype=dtypes.int, arg=4)
        b = UOp(Ops.CONST, dtype=dtypes.int, arg=5)
        vector = UOp(Ops.STACK, dtype=dtypes.int, src=(a, b))
        graph = export_uop_graph(vector, source_ref="fixture:vector-shape", tinygrad_version="0.14.0",
                                 include_arguments=True)
        rebuilt = construct_tinygrad_uops(graph, ops=Ops, uop_type=UOp, dtype_catalogue=dtypes)
        self.assertEqual(rebuilt[-1].shape, (2,))
        self.assertEqual(rebuilt[-1].dtype, dtypes.int)
        self.assertEqual(export_uop_graph(rebuilt[-1], source_ref="fixture:vector-shape",
                                         tinygrad_version="0.14.0", include_arguments=True)["graph_sha256"],
                         graph["graph_sha256"])

    def test_native_scalar_dtype_families_roundtrip(self):
        from tinygrad.dtype import DType, dtypes
        from tinygrad.uop.ops import Ops, UOp
        catalogue = catalog_tinygrad_dtypes(dtypes, tinygrad_version="0.14.0")
        self.assertGreaterEqual(catalogue["type_count"], 20)
        self.assertFalse(catalogue["vector_dtype_class_available"])
        self.assertFalse(catalogue["pointer_dtype_class_available"])
        native_types = []
        seen = set()
        for value in vars(type(dtypes)).values():
            if isinstance(value, DType) and value.name != "void" and id(value) not in seen:
                seen.add(id(value))
                native_types.append(value)
        for index, dtype in enumerate(native_types):
            value = 1.25 if dtype.name in {"float", "double", "half", "__bf16"} else 1
            native = UOp(Ops.CONST, dtype=dtype, arg=value)
            source_ref = f"fixture:dtype:{index}:{dtype.name}"
            graph = export_uop_graph(native, source_ref=source_ref, tinygrad_version="0.14.0",
                                     include_arguments=True)
            self.assertTrue(graph["structural_reverse_available"], dtype.name)
            rebuilt = construct_tinygrad_uops(graph, ops=Ops, uop_type=UOp, dtype_catalogue=dtypes)
            self.assertEqual(rebuilt[-1].dtype, dtype)
            roundtrip = export_uop_graph(rebuilt[-1], source_ref=source_ref,
                                         tinygrad_version="0.14.0", include_arguments=True)
            self.assertEqual(graph["graph_sha256"], roundtrip["graph_sha256"], dtype.name)

    def test_shared_node_identity_is_rebuilt_from_edges(self):
        from tinygrad.dtype import dtypes
        from tinygrad.uop.ops import Ops, UOp
        shared = UOp(Ops.CONST, dtype=dtypes.int, arg=9)
        root = UOp(Ops.ADD, dtype=dtypes.int, src=(shared, shared))
        graph = export_uop_graph(root, source_ref="fixture:shared-node", tinygrad_version="0.14.0",
                                 include_arguments=True)
        rebuilt = construct_tinygrad_uops(graph, ops=Ops, uop_type=UOp, dtype_catalogue=dtypes)
        self.assertIs(rebuilt[-1].src[0], rebuilt[-1].src[1])
        self.assertEqual(graph["graph_sha256"], export_uop_graph(
            rebuilt[-1], source_ref="fixture:shared-node", tinygrad_version="0.14.0",
            include_arguments=True)["graph_sha256"])

    def test_paramarg_address_space_roundtrip_without_pointer_dtype_claim(self):
        from tinygrad.dtype import AddrSpace, dtypes
        from tinygrad.uop.ops import Ops, ParamArg, UOp
        for address_space in (AddrSpace.GLOBAL, AddrSpace.LOCAL, AddrSpace.REG, AddrSpace.ALU):
            param = UOp.param(0, dtypes.int, (4,), device="PYTHON", addrspace=address_space)
            graph = export_uop_graph(param, source_ref=f"fixture:paramarg:{address_space.name}",
                                     tinygrad_version="0.14.0", include_arguments=True)
            self.assertTrue(graph["structural_reverse_available"])
            rebuilt = construct_tinygrad_uops(
                graph, ops=Ops, uop_type=UOp, dtype_catalogue=dtypes,
                enum_types={"AddrSpace": AddrSpace}, native_types={"ParamArg": ParamArg})
            self.assertEqual(rebuilt[-1].arg.addrspace, address_space)
            roundtrip = export_uop_graph(rebuilt[-1],
                source_ref=f"fixture:paramarg:{address_space.name}",
                tinygrad_version="0.14.0", include_arguments=True)
            self.assertEqual(graph["graph_sha256"], roundtrip["graph_sha256"])

    def test_native_operation_families_roundtrip_without_execution(self):
        from tinygrad.dtype import AddrSpace, dtypes
        from tinygrad.uop.ops import Ops, ParamArg, UOp

        c0 = UOp.const(3, dtype=dtypes.int)
        c1 = UOp.const(4, dtype=dtypes.int)
        vector = UOp(Ops.STACK, dtype=dtypes.int, src=(c0, c1))
        param = UOp.param(0, dtypes.int, (2,), device="PYTHON", addrspace=AddrSpace.GLOBAL)
        ptr = UOp(Ops.GETADDR, dtype=dtypes.int, src=(param, c0))
        fixtures = {
            "unary": UOp(Ops.NEG, dtype=dtypes.int, src=(c0,)),
            "binary": UOp(Ops.ADD, dtype=dtypes.int, src=(c0, c1)),
            "ternary": UOp(Ops.WHERE, dtype=dtypes.int,
                            src=(UOp.const(True, dtype=dtypes.bool), c0, c1)),
            "cast": UOp(Ops.CAST, dtype=dtypes.float, src=(c0,)),
            "movement": UOp(Ops.EXPAND, dtype=dtypes.int, src=(vector,), arg=(4,)),
            "index": UOp(Ops.INDEX, dtype=dtypes.int, src=(param, c0)),
            "memory_load": UOp(Ops.LOAD, dtype=dtypes.int, src=(ptr,)),
            "memory_store": UOp(Ops.STORE, dtype=dtypes.void, src=(ptr, c1)),
            "control_sink": UOp(Ops.SINK, src=(UOp(Ops.SPECIAL, dtype=dtypes.int,
                                                   arg=("g0", 4)),)),
        }
        for family, native in fixtures.items():
            source_ref = f"fixture:family:{family}"
            with self.subTest(family=family):
                graph = export_uop_graph(native, source_ref=source_ref,
                                         tinygrad_version="0.14.0", include_arguments=True)
                self.assertTrue(graph["structural_reverse_available"])
                rebuilt = construct_tinygrad_uops(
                    graph, ops=Ops, uop_type=UOp, dtype_catalogue=dtypes,
                    enum_types={"AddrSpace": AddrSpace}, native_types={"ParamArg": ParamArg})
                result = export_uop_graph(rebuilt[-1], source_ref=source_ref,
                                          tinygrad_version="0.14.0", include_arguments=True)
                self.assertEqual(graph["graph_sha256"], result["graph_sha256"])
                self.assertEqual(graph["relations"], result["relations"])
                self.assertIn(native.op.name, {node["native_op"] for node in graph["nodes"]})
        self.assertFalse(graph["authority"]["execution_authorized"])

    def test_native_patternmatcher_and_graph_rewrite_profile(self):
        from tinygrad.dtype import dtypes
        from tinygrad.uop.ops import Ops, PatternMatcher, UPat, UOp, graph_rewrite
        a, b = UOp(Ops.CONST, dtype=dtypes.int, arg=2), UOp(Ops.CONST, dtype=dtypes.int, arg=3)
        expression = UOp(Ops.ADD, dtype=dtypes.int, src=(a, b))
        matcher = PatternMatcher([(UPat(Ops.ADD, src=(UPat(Ops.CONST, name="x"),
                                                     UPat(Ops.CONST, name="y"))),
                                   _fold_const_add)])
        rewritten = graph_rewrite(expression, matcher)
        self.assertIs(rewritten.op, Ops.CONST)
        self.assertEqual(rewritten.arg, 5)

    def test_native_rewrite_trace_records_rule_and_uop_identity(self):
        from tinygrad.dtype import dtypes
        from tinygrad.uop.ops import Ops, PatternMatcher, UPat, UOp
        from obsidia_codex2.tinygrad_codegen import trace_tinygrad_pattern_rewrite
        a, b = UOp(Ops.CONST, dtype=dtypes.int, arg=2), UOp(Ops.CONST, dtype=dtypes.int, arg=3)
        expression = UOp(Ops.ADD, dtype=dtypes.int, src=(a, b))
        matcher = PatternMatcher([(UPat(Ops.ADD, src=(UPat(Ops.CONST, name="x"),
                                                     UPat(Ops.CONST, name="y"))), _fold_const_add)])
        trace = trace_tinygrad_pattern_rewrite(expression, matcher, name="controlled-add-fold",
                                               source_ref="fixture:native-rewrite-trace")
        self.assertEqual(trace["status"], "NATIVE_PATTERN_MATCH_TRACE_RECORDED")
        self.assertEqual(len(trace["firings"]), 1)
        firing = trace["firings"][0]
        self.assertEqual((firing["before_native_op"], firing["after_native_op"]), ("ADD", "CONST"))
        self.assertTrue(firing["rule_location"]["file"].endswith("test_tinygrad_014_integration.py"))
        self.assertIsNotNone(firing["before_node_id"])
        self.assertIsNotNone(firing["after_node_id"])
        self.assertFalse(trace["program_executed"])

    def test_schedule_linear_is_structural_and_does_not_realize(self):
        from tinygrad import Tensor
        from tinygrad.dtype import dtypes
        from tinygrad.uop.ops import Ops
        tensor = Tensor([1, 2], dtype=dtypes.int, device="PYTHON")
        scheduled = (tensor + 3).schedule_linear()
        graph = export_uop_graph(scheduled, source_ref="fixture:tinygrad-schedule-linear",
                                 tinygrad_version="0.14.0")
        self.assertIn("LINEAR", {node["native_op"] for node in graph["nodes"]})
        self.assertEqual(verify_uop_graph(graph, ops_catalogue=Ops)["status"],
                         "UOP_GRAPH_CANDIDATE_VERIFIED")
        self.assertFalse(graph["structural_reverse_available"])
        self.assertFalse(graph["authority"]["execution_authorized"])

    def test_tinygrad_to_ir_to_historical_readonly_context_composition(self):
        from tinygrad.dtype import dtypes
        from tinygrad.uop.ops import Ops, UOp
        left, right = UOp(Ops.CONST, dtype=dtypes.int, arg=7), UOp(Ops.CONST, dtype=dtypes.int, arg=8)
        graph = export_uop_graph(UOp(Ops.ADD, dtype=dtypes.int, src=(left, right)),
                                 source_ref="fixture:tinygrad-context", tinygrad_version="0.14.0")
        encoder, binder, builder, checker = _historical_readonly_functions()
        result = tinygrad_graph_to_readonly_context(
            graph, encode_value_to_ir=encoder,
            bind_ir_to_readonly_context_v2=binder, packet_builder=builder,
            native_boundary_checker=checker, ops_catalogue=Ops)
        self.assertEqual(result["status"], "READONLY_CONTEXT_BOUNDARY_CHECK_PASS")
        self.assertEqual(result["kernel_language_atom_mapping"], "NOT_ESTABLISHED")
        self.assertEqual(result["source_family_claim"], "NONE")
        self.assertFalse(result["runtime_invoked"])
        self.assertFalse(result["execution_authorized"])
        self.assertTrue(result["native_boundary_result"]["passed"])
        self.assertIn("KERNEL_LANGUAGE_ATOM_MAPPING_NOT_ESTABLISHED",
                      result["context_packet_v2"]["unknowns"])


if __name__ == "__main__":
    unittest.main()
