from __future__ import annotations

import copy
from enum import Enum
import hashlib
import json
from pathlib import Path
import unittest

from obsidia_codex2.uop_graph import (
    IR_ALPHABET,
    UOpGraphError,
    catalog_tinygrad_ops,
    construct_tinygrad_uops,
    export_uop_graph,
    kernel_language_disposition_for_tinygrad,
    reverse_uop_graph,
    verify_uop_graph,
)


class Op(Enum):
    CONST = 1
    PARAM = 2
    ADD = 3
    LOAD = 4
    STORE = 5
    IF = 6
    RANGE = 7
    CUSTOM = 8


class DType:
    def __init__(self, name: str):
        self.name = name


class FakeUOp:
    def __init__(self, op, src=(), arg=None, dtype=None, shape=None, tag=None, metadata=None):
        self.op, self.src, self.arg = op, tuple(src), arg
        self.dtype, self.shape = dtype, shape
        self.tag, self.metadata = tag, metadata


def rehash(graph):
    body = {key: value for key, value in graph.items() if key != "graph_sha256"}
    graph["graph_sha256"] = hashlib.sha256(json.dumps(
        body, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
        allow_nan=False).encode()).hexdigest()
    return graph


def small_graph():
    left = FakeUOp(Op.CONST, arg=7, dtype=DType("int32"), shape=())
    right = FakeUOp(Op.PARAM, arg=0, dtype=DType("int32"), shape=(4,))
    add = FakeUOp(Op.ADD, src=(left, right), dtype=DType("int32"), shape=(4,))
    load = FakeUOp(Op.LOAD, src=(right, add), dtype=DType("int32"), shape=(4,))
    store = FakeUOp(Op.STORE, src=(right, load), dtype=DType("void"))
    return store


class UOpGraphTests(unittest.TestCase):
    def test_graph_keeps_operand_edges_and_candidate_mapping(self):
        graph = export_uop_graph(small_graph(), source_ref="fixture:tinygrad-add")
        report = verify_uop_graph(graph)
        self.assertEqual(report["node_count"], 5)
        self.assertEqual(report["relation_count"], 6)
        by_op = {node["native_op"]: node for node in graph["nodes"]}
        self.assertEqual(by_op["ADD"]["candidate_ir_primitive"], "VALUE")
        self.assertEqual(by_op["LOAD"]["candidate_ir_primitive"], "READ")
        self.assertEqual(by_op["STORE"]["candidate_ir_primitive"], "WRITE")
        self.assertTrue(all(edge["causal"] is False for edge in graph["relations"]))

    def test_controlled_fixture_verifies(self):
        fixture_path = Path(__file__).resolve().parents[1] / "fixtures" / "uop_add_load_store_candidate.json"
        graph = json.loads(fixture_path.read_text(encoding="utf-8"))
        report = verify_uop_graph(graph)
        self.assertEqual(report["node_count"], 5)
        self.assertEqual(graph["tinygrad_version"], "NOT_INSTALLED")
        self.assertTrue(graph["authority"]["readonly"])

    def test_historical_ir_alphabet_is_unchanged(self):
        self.assertEqual(set(IR_ALPHABET), {
            "VALUE", "STATE", "READ", "WRITE", "FLOW", "COND", "LOOP",
            "CALL", "RETURN", "EVENT", "TIME", "ERROR"})
        graph = export_uop_graph(FakeUOp(Op.CUSTOM), source_ref="fixture:unknown")
        self.assertIsNone(graph["nodes"][0]["candidate_ir_primitive"])
        self.assertEqual(graph["unknowns"], ["CUSTOM"])

    def test_arguments_are_redacted_by_default(self):
        graph = export_uop_graph(small_graph(), source_ref="fixture:redacted")
        constant = next(node for node in graph["nodes"] if node["native_op"] == "CONST")
        self.assertTrue(constant["arg"]["redacted"])
        self.assertNotEqual(constant["arg"], 7)
        self.assertFalse(graph["structural_reverse_available"])
        with self.assertRaisesRegex(UOpGraphError, "ARGUMENTS_INCOMPLETE"):
            reverse_uop_graph(graph)

    def test_argument_inclusive_snapshot_has_structural_reverse(self):
        graph = export_uop_graph(FakeUOp(Op.ADD, src=(FakeUOp(Op.CONST, arg=7),
                                                        FakeUOp(Op.PARAM, arg=0))),
                                 source_ref="fixture:roundtrip", include_arguments=True)
        specs = reverse_uop_graph(graph)
        add = next(spec for spec in specs if spec["native_op"] == "ADD")
        self.assertEqual(len(add["src"]), 2)
        self.assertEqual(next(spec for spec in specs if spec["native_op"] == "CONST")["arg"], 7)

    def test_incomplete_native_dtype_blocks_reverse(self):
        graph = export_uop_graph(small_graph(), source_ref="fixture:incomplete-dtype",
                                 include_arguments=True)
        self.assertFalse(graph["structural_reverse_available"])
        with self.assertRaisesRegex(UOpGraphError, "REVERSE_DECLARATION"):
            modified = copy.deepcopy(graph)
            modified["structural_reverse_available"] = True
            rehash(modified)
            verify_uop_graph(modified)

    def test_digest_tamper_is_rejected(self):
        graph = export_uop_graph(small_graph(), source_ref="fixture:tamper")
        modified = copy.deepcopy(graph)
        modified["nodes"][0]["native_op"] = "WRITE"
        with self.assertRaises(UOpGraphError):
            verify_uop_graph(modified)

    def test_rehashed_fake_ir_primitive_is_rejected(self):
        graph = export_uop_graph(small_graph(), source_ref="fixture:fake-primitive")
        graph["nodes"][0]["candidate_ir_primitive"] = "FAKE"
        rehash(graph)
        with self.assertRaisesRegex(UOpGraphError, "IR_MAPPING_INVALID"):
            verify_uop_graph(graph)

    def test_missing_operand_is_rejected_even_with_recomputed_digest(self):
        graph = export_uop_graph(small_graph(), source_ref="fixture:missing-edge")
        graph["relations"].pop(0)
        rehash(graph)
        with self.assertRaisesRegex(UOpGraphError, "OPERAND_INDICES_INVALID"):
            verify_uop_graph(graph)

    def test_relation_with_unknown_node_is_rejected(self):
        graph = export_uop_graph(small_graph(), source_ref="fixture:unknown-edge")
        graph["relations"][0]["from_node"] = "uop:missing"
        rehash(graph)
        with self.assertRaisesRegex(UOpGraphError, "RELATION_INVALID"):
            verify_uop_graph(graph)

    def test_duplicate_operand_index_is_rejected(self):
        graph = export_uop_graph(small_graph(), source_ref="fixture:duplicate-index")
        target = next(edge["to_node"] for edge in graph["relations"] if edge["to_node"] == "uop:2")
        edges = [edge for edge in graph["relations"] if edge["to_node"] == target]
        self.assertEqual(len(edges), 2)
        edges[1]["operand_index"] = edges[0]["operand_index"]
        rehash(graph)
        with self.assertRaisesRegex(UOpGraphError, "OPERAND_INDICES_INVALID"):
            verify_uop_graph(graph)

    def test_operand_index_out_of_range_is_rejected(self):
        graph = export_uop_graph(small_graph(), source_ref="fixture:index-range")
        graph["relations"][0]["operand_index"] = 9
        rehash(graph)
        with self.assertRaisesRegex(UOpGraphError, "OPERAND_INDICES_INVALID"):
            verify_uop_graph(graph)

    def test_rehashed_mapping_status_forgery_is_rejected(self):
        graph = export_uop_graph(small_graph(), source_ref="fixture:mapping-status")
        graph["nodes"][0]["mapping_status"] = "FORGED_QUALIFIED"
        rehash(graph)
        with self.assertRaisesRegex(UOpGraphError, "MAPPING_STATUS_INVALID"):
            verify_uop_graph(graph)

    def test_rehashed_reverse_flag_forgery_is_rejected(self):
        graph = export_uop_graph(small_graph(), source_ref="fixture:reverse-flag")
        graph["nodes"][0]["arg_reversible"] = True
        rehash(graph)
        with self.assertRaisesRegex(UOpGraphError, "ARGUMENT_REVERSIBILITY_INVALID"):
            verify_uop_graph(graph)

    def test_rehashed_duplicate_node_id_is_rejected(self):
        graph = export_uop_graph(small_graph(), source_ref="fixture:duplicate-id")
        graph["nodes"][1]["node_id"] = graph["nodes"][0]["node_id"]
        rehash(graph)
        with self.assertRaisesRegex(UOpGraphError, "NODE_IDS_INVALID"):
            verify_uop_graph(graph)

    def test_rehashed_authority_change_is_rejected(self):
        graph = export_uop_graph(small_graph(), source_ref="fixture:authority")
        graph["authority"]["allowed_to_act"] = True
        rehash(graph)
        with self.assertRaisesRegex(UOpGraphError, "AUTHORITY_BOUNDARY_INVALID"):
            verify_uop_graph(graph)

    def test_rehashed_cycle_declaration_change_is_rejected(self):
        graph = export_uop_graph(small_graph(), source_ref="fixture:cycle-declaration")
        graph["graph_cyclic"] = True
        rehash(graph)
        with self.assertRaisesRegex(UOpGraphError, "CYCLE_DECLARATION_MISMATCH"):
            verify_uop_graph(graph)

    def test_cyclic_graph_is_recorded_but_not_reconstructed(self):
        node = FakeUOp(Op.RANGE, arg=1, dtype=DType("int32"))
        node.src = (node,)
        graph = export_uop_graph(node, source_ref="fixture:cycle", include_arguments=True)
        self.assertTrue(graph["graph_cyclic"])
        with self.assertRaisesRegex(UOpGraphError, "CYCLIC"):
            reverse_uop_graph(graph)

    def test_unknown_kernel_language_family_is_not_fabricated(self):
        disposition = kernel_language_disposition_for_tinygrad()
        self.assertEqual(disposition.status, "BLOCKED_NO_HISTORICAL_SOURCE_FAMILY")
        self.assertFalse(disposition.signal_emitted)
        self.assertFalse(disposition.allowed_to_decide)
        self.assertFalse(disposition.execution_authorized)

    def test_native_op_catalog_exposes_only_supplied_members(self):
        catalog = catalog_tinygrad_ops(Op, tinygrad_version="fixture-version")
        names = {item["native_op"] for item in catalog["operations"]}
        self.assertEqual(names, {member.name for member in Op})
        self.assertEqual(catalog["operation_count"], len(Op))
        self.assertFalse(catalog["execution_performed"])

    def test_constructor_path_only_builds_structures(self):
        c = FakeUOp(Op.CONST, arg=7)
        p = FakeUOp(Op.PARAM, arg=0)
        a = FakeUOp(Op.ADD, src=(c, p))
        l = FakeUOp(Op.LOAD, src=(p, a))
        root = FakeUOp(Op.STORE, src=(p, l))
        graph = export_uop_graph(
            root, source_ref="fixture:construct", include_arguments=True)

        class FakeOps:
            CONST = Op.CONST
            PARAM = Op.PARAM
            ADD = Op.ADD
            LOAD = Op.LOAD
            STORE = Op.STORE

        class Constructed(FakeUOp):
            pass

        built = construct_tinygrad_uops(graph, ops=FakeOps, uop_type=Constructed)
        self.assertEqual(len(built), 5)
        self.assertEqual(built[-1].op, Op.STORE)
        self.assertIs(built[-1].src[1].src[1], built[2])
        self.assertIsNone(built[-1].dtype)


if __name__ == "__main__":
    unittest.main()
