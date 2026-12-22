from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_IR_SUFFICIENCY_20261215"
ALPHABET = {"VALUE", "STATE", "READ", "WRITE", "FLOW", "COND", "LOOP",
            "CALL", "RETURN", "EVENT", "TIME", "ERROR"}


def read(name):
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def test_industrial_corpus_counts_are_exact_and_not_counted_as_capabilities():
    index = read("IR_CORPUS_INDEX.json")
    assert index["raw_descriptor_total"] == 137804
    assert index["unique_capability_count"] is None
    assert index["counts_are_capabilities"] is False
    assert index["metrics"]["COM"]["native_refusals"] == 6
    assert index["metrics"]["COM"]["libraries_inspected"] == 391
    assert index["metrics"]["WinMD"]["files_inspected"] == 20
    assert index["metrics"]["GObject_GI"]["namespaces_profiled"] == 21
    assert index["metrics"]["ETW"]["trace_sessions_started"] is False


def test_research_candidates_do_not_expand_historical_alphabet_or_claim_universality():
    matrix = read("IR_EXPRESSIVITY_MATRIX.json")
    assert set(matrix["alphabet"]) == ALPHABET and len(matrix["alphabet"]) == 12
    assert matrix["status"] == "FINITE_CORPUS_RESEARCH_NOT_UNIVERSAL_PROOF"
    minimal = read("IR_MINIMAL_PRIMITIVES_CANDIDATES.json")
    assert minimal["historical_alphabet_unchanged"] is True
    assert all(c["irreducibility_status"] == "NOT_ESTABLISHED" for c in minimal["candidate_concepts"])


def test_reverse_counterexamples_keep_fidelity_levels_distinct_and_report_open_obligations():
    cases = read("IR_REVERSE_COUNTEREXAMPLES.json")["cases"]
    assert len(cases) >= 18
    assert any("type" in c["distinction"] for c in cases)
    assert any("causality" in c["distinction"] for c in cases)
    assert read("IR_REVERSE_COUNTEREXAMPLES.json")["restoration_of_preserved_source_is_intrinsic_inverse"] is False
    obligations = read("IR_SUFFICIENCY_FORMAL_OBLIGATIONS.json")
    assert obligations["historical_theorems_rebuilt"] is False
    assert obligations["kernel_language_or_kx108_in_scope"] is False
    assert any(o["status"] == "OPEN" for o in obligations["obligations"])


def test_relation_model_does_not_reduce_all_relations_to_flow():
    research = read("IR_RELATION_MODEL_RESEARCH.json")
    assert len(research["candidate_relations"]) >= 8
    assert all(item["can_be_collapsed_to_FLOW_now"] is False for item in research["candidate_relations"])

