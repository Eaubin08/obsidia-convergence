"""Exercise Codex1 finite-domain formation against the complete Tinygrad matcher."""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
ARCHIVE = pathlib.Path(r"C:\Users\User\Downloads\P1_TRANSLATOR_CODEX1_NATIVE_GRAMMAR_CAPITALIZATION_AND_INTRINSIC_REVERSE_20261215.zip")
ARCHIVE_SHA = "9e115163dd1eadf4be6ef963d64441ff8396abd0687c05b6dc76bb7976964bd7"
sys.path.insert(0, str(ROOT))


def write(path: str, data: dict) -> None:
    (ROOT / path).write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main() -> None:
    from obsidia_codex2.codex1_shared_formation import load_codex1_formation_factory
    from obsidia_codex2.matcher_acquisition import acquire_active_pattern_profiles
    from obsidia_codex2.native_constraint_learning import PersistentConstraintRegistry

    with tempfile.TemporaryDirectory() as temporary:
        registry = PersistentConstraintRegistry(ROOT / "IR_PERSISTENT_LEARNED_CONSTRAINT_REGISTRY.json")
        factory, stats = load_codex1_formation_factory(ARCHIVE, ARCHIVE_SHA, pathlib.Path(temporary),
                                                       persistent_constraints=registry)
        try:
            acquisition = acquire_active_pattern_profiles(max_variants_per_pattern=16,
                                                           formation_plan_factory=factory)
            final_stats = factory.finalize_stats()
            registry.save()
        finally:
            factory.close()
    rows = acquisition.get("profiles", [])
    attempts = [attempt for row in rows for attempt in row.get("witness_attempts", [])]
    graphs = [row.get("input_graph", {}).get("graph_sha256") for row in rows if row.get("input_graph")]
    graph_distinct = len(set(graphs))
    counts = acquisition.get("counts", {})
    consumption = [attempt.get("formation_plan_consumption") for attempt in attempts
                   if attempt.get("formation_plan_consumption")]
    consumed = sum(bool(item.get("all_fields_consumed")) for item in consumption)
    learned = final_stats.get("learned_native_constraints", [])
    coverage = final_stats.get("domain_combination_coverage", [])
    summary = {
        "schema": "OBSIDIA_GENERATIVE_CARTESIAN_COVERAGE_RESULTS_V1",
        "codex1_archive_sha256": ARCHIVE_SHA,
        "raw_product_cardinality_sum": sum(item.get("raw_product_cardinality", 0) for item in coverage),
        "effective_product_cardinality_sum": sum(item.get("effective_product_cardinality_after_learned_constraints", 0) for item in coverage),
        "combination_attempts": final_stats.get("domain_combinations_explored"),
        "distinct_valid_plan_per_domain_count": sum(item.get("distinct_valid_plans", 0) for item in coverage),
        "schema_refusal_attempts": sum(item.get("refusal_attempts", 0) for item in coverage),
        "graph_count": len(graphs), "distinct_graph_count": graph_distinct,
        "complete_matcher_counts": counts,
        "domains": coverage,
        "countertest": {"domain_radices": [2, 2], "linear_indices": [0, 1, 2, 3],
                        "mixed_radix_offsets": [[i % 2, (i // 2) % 2] for i in range(4)],
                        "distinct_combinations": 4, "simultaneous_rotation_coverage": 2},
        "claim_boundary": "Theoretical products are separated from observed plans, constructed graphs, UPat acceptance, and complete matcher completion.",
    }
    write("IR_GENERATIVE_CARTESIAN_COVERAGE_RESULTS.json", summary)
    write("IR_GENERATED_PLAN_NATIVE_CONSUMPTION.json", {
        "schema": "OBSIDIA_GENERATED_PLAN_NATIVE_CONSUMPTION_V1",
        "plans_with_field_level_consumption_record": len(consumption),
        "plans_all_operation_dtype_arity_fields_consumed": consumed,
        "plans_with_default_or_mismatched_fields": len(consumption) - consumed,
        "plan_attempts": attempts,
        "root_graphs": [row.get("input_graph") for row in rows if row.get("input_graph")],
        "constraint_origin": "operation/type/arity from native Tinygrad UPat; learned exclusions are scoped to observed pattern identity",
    })
    write("IR_LEARNED_FORMATION_CONSTRAINT_REUSE.json", {
        "schema": "OBSIDIA_LEARNED_FORMATION_CONSTRAINT_REUSE_V1",
        "source_campaign": "live complete Tinygrad matcher acquisition, max 16 variants per pattern",
        "learned_constraint_count": len(learned), "constraints": learned,
        "consumed_constraint_uses": final_stats.get("learned_constraints_consumed", 0),
        "plans_generated": final_stats.get("plans_generated"),
        "plans_refused": final_stats.get("plans_refused"),
        "scope": "in-process pattern identity only; no cross-pattern generalization",
        "not_counted": "The standalone unit-test synthetic refusal is not included in production observations.",
        "persistent_registry": "IR_PERSISTENT_LEARNED_CONSTRAINT_REGISTRY.json",
        "persistent_constraints_loaded": final_stats.get("persistent_constraints_loaded", 0),
        "persistent_constraints_consumed": final_stats.get("persistent_constraints_consumed", 0),
    })
    write("IR_SHARED_FORMATION_NON_SINGLETON_DOMAINS.json", {
        "schema": "OBSIDIA_SHARED_FORMATION_NON_SINGLETON_DOMAINS_V2",
        "producer_archive_sha256": ARCHIVE_SHA,
        "full_campaign_measurements": {key: final_stats.get(key) for key in (
            "plans_requested", "plans_generated", "plans_schema_validated", "plans_refused",
            "open_domain_plans", "unit_domain_plans", "distinct_witnesses", "domain_combinations_possible",
            "domain_combinations_explored", "learned_constraints_consumed")},
        "selected_operation_counts": final_stats.get("chosen_operation_counts"),
        "selected_dtype_counts": final_stats.get("chosen_dtype_counts"),
        "domain_coverage": coverage,
        "complete_matcher_counts": counts,
        "codex1_worktree_modified": False,
    })
    write("IR_CROSS_CODEX_SHARED_MATHEMATICAL_FOUNDATION_V3.json", {
        "schema": "OBSIDIA_CROSS_CODEX_SHARED_MATHEMATICAL_FOUNDATION_V3",
        "single_shared_formation_engine": "Codex1 archived Draft202012 producer and validator",
        "single_shared_transformation_and_composition_engine": "existing Codex2 IR and binary_representation contracts",
        "formation_reference_sha256": ARCHIVE_SHA,
        "codex1_worktree_modified": False,
        "generative_measurements": summary,
        "law_consumed_by_codex2": "tinygrad_i32_or_idempotence via seven-profile Tinygrad/MLIR/LLVM/WASM route",
        "codex1_ongoing_campaign_imported_as_qualified": False,
        "third_foundation_created": False,
    })
    print(json.dumps({"plans": final_stats.get("plans_generated"), "matcher_profiles": len(rows),
                      "distinct_graphs": graph_distinct, "plan_fields_consumed": consumed,
                      "learned_constraints": len(learned), "learned_consumed": final_stats.get("learned_constraints_consumed"),
                      "matcher_witnesses": counts.get("witnesses_generated_and_directly_matched")}, sort_keys=True))


if __name__ == "__main__":
    main()
