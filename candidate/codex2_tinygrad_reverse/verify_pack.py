"""Verify the generated Codex 2 ZIP and its internal file manifest."""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys
import xml.etree.ElementTree as ET
import zipfile


ROOT = pathlib.Path(__file__).resolve().parent
REPO = ROOT.parents[1]
PACK_NAME = "P1_TRANSLATOR_CODEX2_GENERIC_MATHEMATICAL_LAW_ACQUISITION_AND_PERSISTENT_LEARNING_20261216.zip"
PACK = REPO / PACK_NAME
PREFIX = "codex2_tinygrad_reverse/"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


with zipfile.ZipFile(PACK, "r") as archive:
    bad_member = archive.testzip()
    if bad_member:
        raise SystemExit(f"ZIP_CRC_FAILURE:{bad_member}")
    names = set(archive.namelist())
    manifest = json.loads(archive.read(PREFIX + "MANIFEST_SHA256.json"))
    mismatches = []
    for relative, expected in manifest["files"].items():
        member = PREFIX + relative
        if member not in names or sha256(archive.read(member)) != expected:
            mismatches.append(relative)
    if mismatches:
        raise SystemExit("MANIFEST_MISMATCH:" + ",".join(mismatches))
    expected_members = {PREFIX + relative for relative in manifest["files"]}
    expected_members.add(PREFIX + "MANIFEST_SHA256.json")
    if names != expected_members:
        raise SystemExit("ZIP_CONTENT_SET_MISMATCH")
    junit = ET.fromstring(archive.read(PREFIX + "reports/codex2_tinygrad_reverse.junit.xml"))
    suite = junit.find("testsuite")
    if (suite is None or int(suite.get("tests", "0")) < 144
            or suite.get("failures") != "0" or suite.get("skipped") != "0"):
        raise SystemExit("JUNIT_REPORT_INVALID")
    if len(suite.findall("testcase")) != int(suite.get("tests", "0")):
        raise SystemExit("JUNIT_CASE_LEDGER_INCOMPLETE")
    if suite.get("errors") != "0":
        raise SystemExit("JUNIT_REPORT_HAS_ERRORS")
    if any("/.venv/" in name or "/bin/" in name or "/obj/" in name for name in names):
        raise SystemExit("LOCAL_BUILD_ARTIFACT_INCLUDED")
    source = json.loads(archive.read(PREFIX + "SOURCE_MANIFEST.json"))
    campaign = json.loads(archive.read(PREFIX + "IR_AUTOMATIC_LAW_REUSE_CAMPAIGN.json"))
    mlir_matrix = json.loads(archive.read(PREFIX + "IR_MLIR_NATIVE_STRUCTURES_AND_TRANSFORMS.json"))
    mlir_lean = json.loads(archive.read(PREFIX + "IR_MLIR_LEAN_INTEGER_LAW_QUALIFICATION.json"))
    generated_obligations = json.loads(archive.read(PREFIX + "IR_GENERATED_FORMAL_OBLIGATIONS.json"))
    generated_typed_obligations = json.loads(archive.read(PREFIX + "IR_GENERATED_TYPED_FORMAL_OBLIGATIONS.json"))
    native_expression_extraction = json.loads(archive.read(PREFIX + "IR_NATIVE_EXPRESSION_EXTRACTION_RESULTS.json"))
    wasm_strictness = json.loads(archive.read(PREFIX + "IR_WASM_REVERSE_STRICTNESS_RESULTS.json"))
    tinygrad_profiles = json.loads(archive.read(PREFIX + "IR_TINYGRAD_NATIVE_SIMPLIFICATION_PROFILES.json"))
    tinygrad_pattern_matrix = json.loads(archive.read(PREFIX + "IR_NATIVE_PATTERN_QUALIFICATION_MATRIX_V2.json"))
    matcher_active = json.loads(archive.read(PREFIX + "IR_NATIVE_MATCHER_ACTIVE_QUALIFICATION.json"))
    matcher_catalogue = json.loads(archive.read(PREFIX + "IR_NATIVE_RECURSIVE_PATTERN_EXTRACTION.json"))
    matcher_witnesses = json.loads(archive.read(PREFIX + "IR_NATIVE_PATTERN_WITNESS_GENERATION.json"))
    matcher_attribution = json.loads(archive.read(PREFIX + "IR_NATIVE_REWRITE_ATTRIBUTION_RESULTS.json"))
    witness_refinement = json.loads(archive.read(PREFIX + "IR_NATIVE_WITNESS_REFINEMENT_RESULTS.json"))
    failure_analysis = json.loads(archive.read(PREFIX + "IR_MATCHER_FAILURE_CONSTRAINT_ANALYSIS.json"))
    rewrite_extraction = json.loads(archive.read(PREFIX + "IR_ACTIVE_REWRITE_MATHEMATICAL_EXTRACTION.json"))
    rewrite_provenance = json.loads(archive.read(PREFIX + "IR_NATIVE_REWRITE_PROVENANCE_V2.json"))
    law_transfer_v5 = json.loads(archive.read(PREFIX + "IR_INDUSTRIAL_LAW_TRANSFER_MATRIX_V5.json"))
    codex1_formation = json.loads(archive.read(PREFIX + "IR_CROSS_CODEX_FORMATION_TRANSFORMATION_CONVERGENCE.json"))
    expression_interop = json.loads(archive.read(PREFIX + "IR_TYPED_EXPRESSION_INTEROPERABILITY.json"))
    law_consumption = json.loads(archive.read(PREFIX + "IR_NATIVE_LAW_REGISTRY_CONSUMPTION.json"))
    promotion = json.loads(archive.read(PREFIX + "IR_EXECUTABLE_LAW_PROMOTION_RESULTS.json"))
    mlir_strictness = json.loads(archive.read(PREFIX + "IR_MLIR_EXTRACTION_CONTRACT_RESULTS.json"))
    bitvec_formal = json.loads(archive.read(PREFIX + "IR_BITVECTOR_FORMAL_QUALIFICATION.json"))
    cross_codex_recursive = json.loads(archive.read(PREFIX + "IR_CROSS_CODEX_RECURSIVE_INTEROPERABILITY.json"))
    typed_projection = json.loads(archive.read(PREFIX + "IR_TYPED_ACTIVE_EXPRESSION_PROJECTION.json"))
    active_equivalence = json.loads(archive.read(PREFIX + "IR_ACTIVE_EXPRESSION_EQUIVALENCE_CLASSES.json"))
    active_promotion = json.loads(archive.read(PREFIX + "IR_ACTIVE_LAW_PROMOTION_RESULTS.json"))
    typed_obligations = json.loads(archive.read(PREFIX + "IR_GENERATED_TYPED_FORMAL_OBLIGATIONS.json"))
    cross_pregen = json.loads(archive.read(PREFIX + "IR_CROSS_CODEX_GENERATIVE_WITNESS_CONVERGENCE.json"))
    polynomial_fix = json.loads(archive.read(PREFIX + "IR_POLYNOMIAL_CANONICALIZATION_CORRECTION.json"))
    typed_reference_validation = json.loads(archive.read(PREFIX + "IR_TYPED_EQUIVALENCE_REFERENCE_VALIDATION.json"))
    active_domains = json.loads(archive.read(PREFIX + "IR_ACTIVE_MATHEMATICAL_DOMAIN_QUALIFICATION.json"))
    bounded_capitalization = json.loads(archive.read(PREFIX + "IR_ACTIVE_BOUNDED_LAW_CAPITALIZATION.json"))
    shared_formation = json.loads(archive.read(PREFIX + "IR_CROSS_CODEX_SHARED_FORMATION_ENGINE.json"))
    generative_consumption = json.loads(archive.read(PREFIX + "IR_CROSS_CODEX_GENERATIVE_CONSUMPTION_RESULTS.json"))
    generated_formal = json.loads(archive.read(PREFIX + "IR_GENERATED_FORMAL_OBLIGATIONS.json"))
    transfer_v7 = json.loads(archive.read(PREFIX + "IR_INDUSTRIAL_LAW_TRANSFER_MATRIX_V7.json"))
    witness_loop = json.loads(archive.read(PREFIX + "IR_CLOSED_WITNESS_REFINEMENT_LOOP.json"))
    native_args = json.loads(archive.read(PREFIX + "IR_UOP_NATIVE_ARGUMENT_RECONSTRUCTION.json"))
    wasm_reverse = json.loads(archive.read(PREFIX + "IR_WASM_OPERATIONAL_REVERSE_RESULTS.json"))
    lifting = json.loads(archive.read(PREFIX + "IR_BINARY_LIFTING_RESULTS.json"))
    dependency_inventory = json.loads(archive.read(PREFIX + "IR_DEPENDENCY_INVENTORY_20261215.json"))
    if campaign.get("status") != "MULTI_LAW_MULTISTAGE_NATIVE_REUSE_QUALIFIED" or campaign.get("law_count") != 7:
        raise SystemExit("AUTOMATIC_LAW_REUSE_CAMPAIGN_INVALID")
    if any(p.get("status") != "TINYGRAD_IR_MLIR_LLVM_WASM_PROFILE_QUALIFIED" for p in campaign.get("target_profiles", [])):
        raise SystemExit("INDUSTRIAL_PIPELINE_PROFILE_INVALID")
    if campaign.get("lean_proof", {}).get("status") != "GENERATED_RUNTIME_AST_LEAN_PROOFS_PASS":
        raise SystemExit("GENERATED_LEAN_PROOF_INVALID")
    if campaign.get("lean_proof", {}).get("sorryAx_absent") is not True:
        raise SystemExit("GENERATED_LEAN_PROOF_HAS_SORRY_AXIOM")
    if campaign.get("selection_count") != campaign.get("selection_profiles_consumed"):
        raise SystemExit("SELECTED_LAWS_NOT_CONSUMED_BY_EXECUTABLE_ROUTE")
    if campaign.get("selection_profiles_consumed") != 7:
        raise SystemExit("EXPECTED_SEVEN_BOUNDED_TRANSFERS_NOT_CONSUMED")
    if matcher_active.get("counts", {}).get("catalogued_patterns") != 189 or matcher_active.get("counts", {}).get("witnesses_generated_and_directly_matched", 0) != 189:
        raise SystemExit("ACTIVE_PATTERN_MATCHER_COVERAGE_INVALID")
    if matcher_active.get("counts", {}).get("witness_failures_within_budget") != 0:
        raise SystemExit("ACTIVE_PATTERN_WITNESS_FAILURES_REMAIN")
    if witness_refinement.get("counts") != matcher_active.get("counts") or len(failure_analysis.get("failures", [])) != matcher_active.get("counts", {}).get("matcher_refusals_or_callback_failures"):
        raise SystemExit("ACTIVE_WITNESS_OR_FAILURE_ANALYSIS_MISMATCH")
    if matcher_active.get("counts", {}).get("complete_matcher_callbacks_attributed", 0) <= 0 or matcher_active.get("counts", {}).get("graph_rewrites_applied", 0) <= 0:
        raise SystemExit("NATIVE_CALLBACK_ATTRIBUTION_MISSING")
    if matcher_attribution.get("instrumentation", {}).get("wheel_modified") is not False:
        raise SystemExit("TINYGRAD_WHEEL_MUST_REMAIN_UNMODIFIED")
    if matcher_witnesses.get("counts") != matcher_active.get("counts"):
        raise SystemExit("PATTERN_WITNESS_COUNTS_DISAGREE")
    if rewrite_extraction.get("changed_graph_count") != matcher_active.get("counts", {}).get("graph_rewrites_applied"):
        raise SystemExit("ACTIVE_REWRITE_EXTRACTION_COUNT_MISMATCH")
    if len(rewrite_provenance.get("profiles", [])) != 189:
        raise SystemExit("ACTIVE_REWRITE_PROVENANCE_INCOMPLETE")
    if any("capture_graphs" not in event for profile in rewrite_provenance.get("profiles", [])
           for event in profile.get("events", [])):
        raise SystemExit("ACTIVE_CALLBACK_CAPTURE_GRAPHS_MISSING")
    catalogue_rows = {f"{row['matcher']}:{row['pattern_index']}": row
                      for row in matcher_catalogue.get("catalogue", {}).get("patterns", [])}
    for pattern_id in ("symbolic_simple:37", "symbolic:37"):
        pattern = catalogue_rows.get(pattern_id, {}).get("recursive_pattern", {})
        if (pattern.get("operations") != ["CMPNE"]
                or not any(isinstance(child, dict) and child.get("pattern_ref")
                           for group in pattern.get("children", []) if isinstance(group, list) for child in group)):
            raise SystemExit("LINKED_CAPTURE_CMPNE_CONTRACT_MISSING")
    if law_transfer_v5.get("new_end_to_end_transfers_from_active_matcher") != 0 or law_transfer_v5.get("separate_registry_created") is not False:
        raise SystemExit("ACTIVE_REWRITE_OVERPROMOTION_OR_PARALLEL_REGISTRY")
    if (typed_projection.get("projected_pair_count") != 37
            or active_equivalence.get("syntax_distinct_pairs") != 25
            or active_equivalence.get("typed_distinct_pairs") < 25
            or active_promotion.get("new_general_laws_promoted") != 0
            or typed_obligations.get("runtime_conformance") == "PROVEN"):
        raise SystemExit("TYPED_ACTIVE_PAIR_QUALIFICATION_INVALID")
    if (cross_pregen.get("archive_verified") is not True
            or cross_pregen.get("compatible_constraints_consumed") != 0
            or cross_pregen.get("validation_before_witness_generation") is not True
            or cross_pregen.get("worktree_codex1_modified") is not False):
        raise SystemExit("CODEX1_PREGENERATION_CONSTRAINT_BOUNDARY_INVALID")
    if witness_loop.get("counts") != matcher_active.get("counts") or len(witness_loop.get("profiles", [])) != 189:
        raise SystemExit("CLOSED_WITNESS_REFINEMENT_LEDGER_INVALID")
    if native_args.get("unavailable_information_invented") is not False:
        raise SystemExit("UOP_ARGUMENT_RECONSTRUCTION_OVERCLAIM")
    if codex1_formation.get("codex1_recursive_reference", {}).get("archive_sha256") != "d832576a0563ac71633a697a222fbe8a988a8fd19f8c011481a7b753a6568fa2" or codex1_formation.get("worktree_codex1_modified") is not False:
        raise SystemExit("CODEX1_RECURSIVE_INTEROP_PROVENANCE_INVALID")
    if codex1_formation.get("codex1_formation_used_to_construct_native_witnesses") is not False:
        raise SystemExit("CODEX1_WITNESS_GENERATION_SCOPE_MISSTATED")
    for copied in codex1_formation.get("codex1_recursive_reference", {}).get("selected_source_copies", []):
        member = PREFIX + copied["local_copy"]
        if member not in names or sha256(archive.read(member)) != copied["sha256"] or copied.get("byte_identical") is not True:
            raise SystemExit("CODEX1_RECURSIVE_SELECTED_COPY_MISMATCH")
    if expression_interop.get("pairs_examined") != 26:
        raise SystemExit("TYPED_EXPRESSION_INTEROP_COUNT_INVALID")
    if law_consumption.get("selection_profiles_consumed") != 6 or promotion.get("general_laws_promoted") != 0:
        raise SystemExit("LAW_REGISTRY_CONSUMPTION_OR_PROMOTION_STATUS_INVALID")
    if mlir_strictness.get("countertests_passed") != 5:
        raise SystemExit("MLIR_EXTRACTION_COUNTERTESTS_INVALID")
    if bitvec_formal.get("status") != "LEAN_BITVECTOR_WIDTH_PARAMETRIC_LAWS_PASS" or bitvec_formal.get("sorryAx_absent") is not True:
        raise SystemExit("BITVECTOR_FORMAL_RESULT_INVALID")
    if cross_codex_recursive.get("codex1_reference", {}).get("archive_sha256") != "d0c7881c4d15b270c29e7217daf398ae46a848ea5a1a4ab21922224772f1f920" or cross_codex_recursive.get("codex1_reference", {}).get("manifest_status") != "PASS":
        raise SystemExit("CODEX1_REFERENCE_INTEGRITY_INVALID")
    if polynomial_fix.get("equal_candidate_z_observation_count") != 18 or not polynomial_fix.get("all_prior_zero_representation_differences_resolved"):
        raise SystemExit("POLYNOMIAL_ZERO_CANONICALIZATION_INVALID")
    if (not typed_reference_validation.get("all_references_resolve")
            or typed_reference_validation.get("resolved_typed_keys") != typed_reference_validation.get("referenced_typed_keys")):
        raise SystemExit("TYPED_EQUIVALENCE_REFERENCE_INVALID")
    if (active_domains.get("candidate_z_equal_observations") != 18
            or bounded_capitalization.get("candidate_z_equal_distinct_typed_pair_count") != 15
            or bounded_capitalization.get("general_laws_promoted") != 0):
        raise SystemExit("ACTIVE_BOUNDED_CAPITALIZATION_INVALID")
    if (shared_formation.get("codex1_pack", {}).get("sha256") != "9e115163dd1eadf4be6ef963d64441ff8396abd0687c05b6dc76bb7976964bd7"
            or shared_formation.get("profiles", {}).get("plans_schema_validated", 0) <= 0
            or shared_formation.get("application_specific_constraints_transferred") is not False
            or generative_consumption.get("codex1_generic_engine_consumed_before_constructor") is not True
            or generative_consumption.get("worktree_codex1_modified") is not False):
        raise SystemExit("CROSS_CODEX_SHARED_FORMATION_INVALID")
    if (generated_formal.get("Lean_qualification", {}).get("status") != "LEAN_ACTIVE_INT_EQUALITIES_PASS"
            or generated_formal.get("Lean_qualification", {}).get("theorem_count") != 15
            or generated_formal.get("Lean_qualification", {}).get("sorryAx_absent") is not True):
        raise SystemExit("ACTIVE_LEAN_OBLIGATIONS_INVALID")
    if transfer_v7.get("historical_transfers_preserved") != 6 or transfer_v7.get("new_end_to_end_native_transfers") != 0:
        raise SystemExit("TRANSFER_MATRIX_V7_INVALID")
    transfer_v9 = json.loads(archive.read(PREFIX + "IR_INDUSTRIAL_LAW_TRANSFER_MATRIX_V9.json"))
    native_law = json.loads(archive.read(PREFIX + "IR_NATIVE_LAW_EXECUTABLE_CAPITALIZATION.json"))
    law_selection_v1 = json.loads(archive.read(PREFIX + "IR_ACTIVE_LAW_SELECTION_RESULTS.json"))
    composition_v1 = json.loads(archive.read(PREFIX + "IR_NATIVE_MATHEMATICAL_COMPOSITION_RESULTS.json"))
    bitvec_active = json.loads(archive.read(PREFIX + "IR_ACTIVE_BITVEC_NATIVE_QUALIFICATION.json"))
    bool_active = json.loads(archive.read(PREFIX + "IR_ACTIVE_BOOL_NATIVE_QUALIFICATION.json"))
    formation_coverage = json.loads(archive.read(PREFIX + "IR_GENERATIVE_CARTESIAN_COVERAGE_RESULTS.json"))
    formation_constraints = json.loads(archive.read(PREFIX + "IR_LEARNED_FORMATION_CONSTRAINT_REUSE.json"))
    persistent_constraints = json.loads(archive.read(PREFIX + "IR_PERSISTENT_LEARNED_CONSTRAINT_REGISTRY.json"))
    cross_session_constraints = json.loads(archive.read(PREFIX + "IR_CROSS_SESSION_CONSTRAINT_REUSE_RESULTS.json"))
    plan_consumption = json.loads(archive.read(PREFIX + "IR_GENERATED_PLAN_NATIVE_CONSUMPTION.json"))
    shared_math = json.loads(archive.read(PREFIX + "IR_CROSS_CODEX_SHARED_MATHEMATICAL_FOUNDATION_V3.json"))
    extended_ops = json.loads(archive.read(PREFIX + "IR_EXTENDED_OPERATION_FRAGMENT_RESULTS.json"))
    git_provenance = json.loads(archive.read(PREFIX + "IR_GIT_PROVENANCE_REPORT.json"))
    if (transfer_v9.get("historical_transfers_preserved") != 6
            or transfer_v9.get("new_end_to_end_native_transfers") != 1
            or transfer_v9.get("total_selected_and_consumed_profiles") != 7
            or transfer_v9.get("new_transfer", {}).get("selection_consumed") is not True):
        raise SystemExit("ACTIVE_V9_NATIVE_TRANSFER_INVALID")
    if (native_law.get("separate_registry_created") is not False
            or native_law.get("newly_capitalized") != "tinygrad_i32_or_idempotence"
            or native_law.get("selected") is not True or native_law.get("consumed") is not True):
        raise SystemExit("NEW_NATIVE_LAW_NOT_CAPITALIZED_IN_EXISTING_REGISTRY")
    if (law_selection_v1.get("selected_law_count") != 7
            or law_selection_v1.get("consumed_profile_count") != 7
            or law_selection_v1.get("countertest", {}).get("counted_as_transfer") is not False
            or law_selection_v1.get("countertest", {}).get("status") != "REFUSED_TARGET_CONTRACT_INCOMPATIBLE"):
        raise SystemExit("ACTIVE_LAW_SELECTION_EVIDENCE_INVALID")
    if (composition_v1.get("composition_status") != "COMPOSITION_CONTRACTS_PROVEN_BOUNDED"
            or composition_v1.get("composition_count") != 1
            or not all(item.get("invariant_preserved") for item in composition_v1.get("boundary_replay", []))):
        raise SystemExit("ACTIVE_NATIVE_LAW_COMPOSITION_INVALID")
    if (bitvec_active.get("contract", {}).get("model_status") != "PASS"
            or bitvec_active.get("runtime_conformance") != "NOT_PROVEN"
            or bool_active.get("exhaustive_case_count") != 20):
        raise SystemExit("ACTIVE_BOOL_OR_BITVEC_QUALIFICATION_INVALID")
    if (formation_coverage.get("countertest", {}).get("distinct_combinations") != 4
            or formation_constraints.get("learned_constraint_count", 0) != len(persistent_constraints.get("constraints", []))
            or cross_session_constraints.get("run_status") != "TWO_DISTINCT_PYTHON_PROCESSES_COMPLETED"
            or cross_session_constraints.get("loaded_after_restart") != 0
            or cross_session_constraints.get("consumed_after_restart") != 0
            or plan_consumption.get("plans_with_field_level_consumption_record", 0) < 500
            or plan_consumption.get("plans_all_operation_dtype_arity_fields_consumed", 0) < 500):
        raise SystemExit("ACTIVE_FORMATION_COVERAGE_OR_CONSTRAINT_LEARNING_INVALID")
    codex1_latest = json.loads(archive.read(PREFIX + "IR_CROSS_CODEX_SHARED_MATHEMATICAL_FOUNDATION_V4.json"))
    if (codex1_latest.get("codex1_structural_law_archive_sha256") != "74ab61cf5de030d09647a997c76ef91144a5e2abdc6229cf462921cd6ddadb91"
            or codex1_latest.get("codex1_structural_law_manifest_entries_verified") != 77
            or codex1_latest.get("codex1_worktree_modified") is not False):
        raise SystemExit("LATEST_CODEX1_STRUCTURAL_REFERENCE_INVALID")
    if (extended_ops.get("new_probe_count") != 8
            or extended_ops.get("all_callback_probes_pass") is not True
            or extended_ops.get("transfer_fragment_expansion") is not False):
        raise SystemExit("EXTENDED_NATIVE_CALLBACK_PROBES_INVALID")
    if (generated_formal.get("new_active_obligation_count") != 1
            or generated_formal.get("new_active_obligations", [{}])[0].get("runtime_conformance") != "NOT_PROVEN"):
        raise SystemExit("NEW_GENERATED_FORMAL_OBLIGATION_INVALID")
    if (git_provenance.get("commit_push_reset_stash_performed") is not False
            or git_provenance.get("isolated_worktree", {}).get("head") != "064c3e87192b84cb9d7bea2770ac70c83f8f8882"
            or git_provenance.get("canonical_worktree", {}).get("head") != "d9fa012efffec9d18238e56ce48b17308780a72a"
            or git_provenance.get("historical_live_head_match") is not False):
        raise SystemExit("GIT_PROVENANCE_BOUNDARY_INVALID")
    if not all(p.get("selection_consumed") is True and p.get("wasm_operational_reverse", {}).get("candidate_graph", {}).get("schema") == "OBSIDIA_IR_TYPED_GRAMMAR_CANDIDATE_V1" for p in campaign.get("target_profiles", [])):
        raise SystemExit("WASM_OPERATIONAL_REVERSE_INVALID")
    artifact_manifest = json.loads(archive.read(PREFIX + "IR_INDUSTRIAL_ARTEFACT_MANIFEST.json"))
    if artifact_manifest.get("status") != "PERSISTED_AND_HASHED" or not artifact_manifest.get("all_exist") or not artifact_manifest.get("all_hashes_match"):
        raise SystemExit("INDUSTRIAL_ARTIFACT_MANIFEST_INVALID")
    for item in artifact_manifest.get("artifacts", []):
        member = PREFIX + item["path"]
        if member not in names or sha256(archive.read(member)) != item["sha256"]:
            raise SystemExit("PERSISTED_INDUSTRIAL_ARTIFACT_MISMATCH:" + item["path"])
    interop = json.loads(archive.read(PREFIX + "IR_CROSS_CODEX_EXECUTABLE_INTEROPERABILITY.json"))
    if interop.get("envelope_validation") != "PASS" or interop.get("semantic_cross_codex_composition") != "OPEN; representation/type variants and unknown predicates remain explicit":
        raise SystemExit("CROSS_CODEX_INTEROP_ENVELOPE_INVALID")
    if any(record.get("byte_identical") is not True for record in interop.get("codex1_reference", {}).get("selected_source_copies", [])):
        raise SystemExit("CODEX1_REFERENCE_COPY_PROVENANCE_INVALID")
    if mlir_matrix.get("tool", {}).get("status") != "AVAILABLE_AND_FUNCTIONALLY_EXERCISED":
        raise SystemExit("MLIR_NATIVE_QUALIFICATION_INVALID")
    if dependency_inventory.get("human_intervention") != "COMPLETE_FOR_MLIR; no repeat install requested; no missing dependency installed in this pass":
        raise SystemExit("DEPENDENCY_INTERVENTION_STATUS_INVALID")
    lean_log = archive.read(PREFIX + "reports/lean_ir_formal_qualification_20261215.txt").decode("utf-8")
    if ("Lean (version 4.36.0" not in lean_log or lean_log.count("LEAN_EXIT_CODE=0") != 6
            or "LEAN_THEOREM_COUNT=6" not in lean_log or "LEAN_THEOREM_COUNT=4" not in lean_log):
        raise SystemExit("LEAN_QUALIFICATION_EVIDENCE_INVALID")
    if "depends on axioms: [sorryAx]" in lean_log or "LEAN_EXIT_CODE=1" in lean_log:
        raise SystemExit("LEAN_PROOF_QUALIFICATION_FAILED")
    if (mlir_lean.get("status") != "LEAN_NATIVE_EXPRESSION_OBLIGATIONS_PASS"
            or mlir_lean.get("theorem_count") != 4
            or len(mlir_lean.get("generated_obligations", [])) != 11
            or any("sorryAx" in row.get("axioms", []) for row in mlir_lean.get("theorems", []))):
        raise SystemExit("MLIR_LEAN_LAW_QUALIFICATION_INVALID")
    if (generated_typed_obligations.get("obligation_generation", "").find("no complete equation is hand-authored per pair") < 0
            or len(generated_typed_obligations.get("obligations", [])) != generated_typed_obligations.get("count")
            or native_expression_extraction.get("source_expression_count", 0) < 26
            or native_expression_extraction.get("result_expression_count", 0) < 26):
        raise SystemExit("GENERIC_NATIVE_EXPRESSION_EXTRACTION_INVALID")
    if tinygrad_profiles.get("catalogued_probe_count") != 15 or tinygrad_profiles.get("transformation_observed_count") != 11:
        raise SystemExit("TINYGRAD_NATIVE_PROBE_MATRIX_INVALID")
    if (tinygrad_pattern_matrix.get("catalogued_pattern_count") != 189
            or tinygrad_pattern_matrix.get("recursive_structure_extracted_count") != 189
            or tinygrad_pattern_matrix.get("matcher_profiles_constructed") != matcher_active.get("counts", {}).get("witnesses_generated_and_directly_matched")
            or tinygrad_pattern_matrix.get("matcher_transformations_observed") != matcher_active.get("counts", {}).get("target_callbacks_returned_non_none")
            or tinygrad_pattern_matrix.get("general_laws_generated") != 0
            or len(tinygrad_pattern_matrix.get("qualification_rows", [])) != 189):
        raise SystemExit("TINYGRAD_RECURSIVE_PATTERN_QUALIFICATION_MATRIX_INVALID")
    if (wasm_reverse.get("parser_contract", {}).get("unknown_opcode") != "explicit refusal"
            or wasm_reverse.get("parser_contract", {}).get("every_body_atom_consumed") is not True):
        raise SystemExit("STRICT_WASM_REVERSE_CONTRACT_INVALID")
    wasm_counterexamples = wasm_strictness.get("counterexamples", [])
    if (len(wasm_counterexamples) < 4
            or not any("unreachable" in item.get("outcome", "") for item in wasm_counterexamples)
            or not any(item.get("expected_refusal") == "WASM_REVERSE_RESULT_STACK_NOT_SINGLETON" for item in wasm_counterexamples)
            or wasm_strictness.get("complete_instruction_stream_consumption") is not True):
        raise SystemExit("WASM_RETURN_OR_STACK_REFUSAL_REGRESSION_MISSING")
    if lifting.get("controlled_elf_profile", {}).get("status") != "ELF_OBJECT_DISASSEMBLY_AND_METADATA_EXTRACTED_NO_SEMANTIC_LIFT":
        raise SystemExit("ELF_STRUCTURAL_EXTRACTION_INVALID")
    kernel = json.loads(archive.read(PREFIX + "reports/kernel_language_discovery_20261215.json"))
    for historical in kernel.get("sources", []):
        member = PREFIX + historical["pack_reference_path"]
        if (member not in names
                or sha256(archive.read(member)) != historical["sha256"]
                or historical.get("byte_identical_in_pack") is not True):
            raise SystemExit("HISTORICAL_KERNEL_SOURCE_PROVENANCE_MISMATCH")
    canonical_observation = source["canonical_observation"]
    continuation_checkpoint = json.loads(archive.read(PREFIX + "reports/CONTINUATION_STATUS_IR_SUFFICIENCY_20261215.json"))
    if (canonical_observation.get("read_only") is not True
            or canonical_observation.get("branch_expected") != "repair/p1-governed-build-convergence"
            or continuation_checkpoint.get("current_campaign", {}).get("head") != "064c3e87192b84cb9d7bea2770ac70c83f8f8882"):
        raise SystemExit("CANONICAL_READ_ONLY_OR_HISTORICAL_CHECKPOINT_INVALID")
    if source["reference_archives"][0]["sha256"] != "036bd8f7ceaa750cd4e6d9017d9c78db2ba3cda4f56848fc98c8956b1fcc120a":
        raise SystemExit("NATIVE_REFERENCE_HASH_MISMATCH")
    if source["reference_archives"][1]["sha256"] != "8108207dfa3da5a36575a7eb9fdd3b42117a44e281f05676f7204db7feab2d2d":
        raise SystemExit("FINAL_CODEX1_REFERENCE_HASH_MISMATCH")
    reference_hashes = {item["sha256"] for item in source["reference_archives"]}
    expected_codex2_references = {
        "583b7adee47c4f1fe6e208e2afdd5814137d9da9ccc15de3823d77e9d7a8cb9c",
        "49f38624982e78125b8e6dcfbc13691f85d79f1f2c0d3d5e945dbb83c5d23715",
        "fe5d94949b766f14f728622bc8f17fc7c2af9164ec13da8c1ae8e150efa9e1a3",
        "8f7a9a0cb5c827b21a5f112bffc9dd940f97db3376b5aa0fea5cb11b6fcd74a0",
        "ed79d512a49224fb6b462b7ec4e28d47d03bf3b44bb7951a7c239864f118c696",
    }
    if not expected_codex2_references.issubset(reference_hashes):
        raise SystemExit("CODEX2_REFERENCE_CHAIN_INCOMPLETE")
    if source["reference_archives"][6]["sha256"] != "ed79d512a49224fb6b462b7ec4e28d47d03bf3b44bb7951a7c239864f118c696":
        raise SystemExit("PREVIOUS_CONTINUATION_REFERENCE_HASH_MISMATCH")
    if source["reference_archives"][9]["sha256"] != "dc4ea03fba3c9c6da96c0b211fb4fd8fee79dd3b0c45761e4d28da4e8fe480b8":
        raise SystemExit("CODEX1_USER_PATHWAYS_REFERENCE_HASH_MISMATCH")
    if source["reference_archives"][10]["sha256"] != "b0dde24cb36276e8da7519d606e3cc5c53daa17cefc68465a35887560497c34f":
        raise SystemExit("CODEX1_MATHEMATICAL_REFERENCE_HASH_MISMATCH")
    latest = source.get("latest_audited_codex2_pack", {})
    if latest.get("sha256") != "c6ff18f33603589af86ad939edb7b81eebb55e581e53451a90df24c0b8bea457":
        raise SystemExit("LATEST_CODEX2_BASE_REFERENCE_MISMATCH")
    if source.get("historical_codex2_pack_chain_anchor", {}).get("sha256") != "c6ff18f33603589af86ad939edb7b81eebb55e581e53451a90df24c0b8bea457":
        raise SystemExit("HISTORICAL_CODEX2_CHAIN_ANCHOR_MISMATCH")
    codex1_structural = source.get("latest_codex1_structural_learning_reference", {})
    if codex1_structural.get("sha256") != "4d470bbe39c2ccadf67edcc0a6ae460b98081e1be5572376cb3cd4615db3456d":
        raise SystemExit("LATEST_CODEX1_STRUCTURAL_REFERENCE_MISMATCH")
    codex1_structural_law = source.get("latest_codex1_structural_law_reference", {})
    structural_member = PREFIX + codex1_structural_law.get("packed_copy", "")
    if (codex1_structural_law.get("sha256") != "74ab61cf5de030d09647a997c76ef91144a5e2abdc6229cf462921cd6ddadb91"
            or codex1_structural_law.get("manifest_entries_verified") != 77
            or codex1_structural_law.get("read_only") is not True
            or structural_member not in names
            or sha256(archive.read(structural_member)) != codex1_structural_law.get("sha256")):
        raise SystemExit("LATEST_CODEX1_STRUCTURAL_LAW_REFERENCE_INVALID")
    codex1_constraints = source.get("latest_codex1_mathematical_constraint_reference", {})
    if (codex1_constraints.get("sha256") != "d0c7881c4d15b270c29e7217daf398ae46a848ea5a1a4ab21922224772f1f920"
            or source["reference_archives"][15].get("sha256") != codex1_constraints.get("sha256")):
        raise SystemExit("LATEST_CODEX1_CONSTRAINT_REFERENCE_MISMATCH")
    if not any(row.get("sha256") == "6a463e66ce7392b6ccef98b17759cfcde4922b6c767d00ebeab3f80aa906af1c" for row in source["reference_archives"]):
        raise SystemExit("LATEST_CODEX2_PACK_REFERENCE_MISMATCH")
    if source.get("latest_codex1_recursive_representation_reference", {}).get("sha256") != "d832576a0563ac71633a697a222fbe8a988a8fd19f8c011481a7b753a6568fa2":
        raise SystemExit("LATEST_CODEX1_RECURSIVE_REFERENCE_MISMATCH")
    if source.get("latest_codex1_active_grammar_reference", {}).get("sha256") != "49cfa1dfa3b88998e9acda2feac212b4cd89a0eef62710a3ec6d84c6ab95d549":
        raise SystemExit("LATEST_CODEX1_ACTIVE_GRAMMAR_REFERENCE_MISMATCH")
    cross = json.loads(archive.read(PREFIX + "IR_CROSS_CODEX_MATHEMATICAL_INTEROPERABILITY.json"))
    if (cross.get("codex1_reference", {}).get("archive_sha256") != codex1_structural.get("sha256")
            or cross.get("codex1_reference", {}).get("package_manifest_entries_verified") != 68
            or cross.get("codex1_worktree_modified") is not False):
        raise SystemExit("CODEX1_STRUCTURAL_INTEROP_PROVENANCE_INVALID")
    for copied in cross.get("codex1_reference", {}).get("selected_source_copies", []):
        member = PREFIX + copied["local_copy"]
        if member not in names or sha256(archive.read(member)) != copied["sha256"] or copied.get("byte_identical") is not True:
            raise SystemExit("CODEX1_STRUCTURAL_SOURCE_COPY_MISMATCH")
    expected_kernel_archives = [
        "5e93b961ae602b3480803b08a34b1a2dddec55f1b58096aff175d4d2eecba0ba",
        "4f90fb907402413027517ffddba3b9264c8379029a7215ca16a5058ce760ef1b",
        "0c06baa50e5efaf6687b69426145756098c4f18d5a550edcb2f73397966361f1",
    ]
    if [a["sha256"] for a in source["reference_archives"][11:14]] != expected_kernel_archives:
        raise SystemExit("KX108_NATIVE_SEARCH_ARCHIVE_HASH_MISMATCH")
    native_index = json.loads(archive.read(PREFIX + "matrices/kernel_native_contracts_20261215.json"))
    for key, expected_archive in zip(("c515_abi", "c525_pre", "p0_binding"), expected_kernel_archives):
        item = native_index["archives"][key]
        if item["sha256"] != expected_archive:
            raise SystemExit("KX108_SEARCH_INDEX_ARCHIVE_HASH_MISMATCH")
        for selected in item["selected_members"]:
            local = PREFIX + selected["copy"]
            if local not in names or sha256(archive.read(local)) != selected["sha256"]:
                raise SystemExit("KX108_SEARCH_MEMBER_PROVENANCE_MISMATCH")
    copied_sources = interop["codex1_reference"]["selected_source_copies"]
    for copied in copied_sources:
        member = PREFIX + copied["local_copy"]
        if member not in names or sha256(archive.read(member)) != copied["sha256"] or copied.get("byte_identical") is not True:
            raise SystemExit("CODEX1_MATH_REFERENCE_COPY_MISMATCH")
    if any(member.get("byte_identical") is not True for member in source.get("codex1_final_reference_members", [])):
        raise SystemExit("CODEX1_EXTRACTED_SOURCE_MISMATCH")
    pathway_source = PREFIX + "references/codex1_user_pathways/assembly/g1_g2_runtime_v1/obsidia_ir_trace_v1.py"
    if sha256(archive.read(pathway_source)) != "745596b280707f8d488380429cd96651fb7d967a0ddde84f63781a0dc2f1abbf":
        raise SystemExit("CODEX1_USER_PATHWAYS_SOURCE_MISMATCH")
    expected_count = len(manifest["files"])
    for entry in source["reference_snapshots"]:
        if "byte_identical_to_current_canonical_source" in entry:
            asserted = entry["byte_identical_to_current_canonical_source"]
        elif "byte_identical_to_archive_member" in entry:
            asserted = entry["byte_identical_to_archive_member"]
        else:
            raise SystemExit("REFERENCE_SNAPSHOT_PROVENANCE_MISSING")
        if type(asserted) is not bool or asserted != (entry.get("origin_sha256") == entry.get("sha256")):
            raise SystemExit("REFERENCE_SNAPSHOT_PROVENANCE_MISMATCH")
    generic_laws = json.loads(archive.read(PREFIX + "IR_GENERIC_ACTIVE_LAW_ACQUISITION_RESULTS.json"))
    generic_lean = json.loads(archive.read(PREFIX + "IR_GENERIC_FORMAL_OBLIGATION_GENERATION.json"))
    generic_mlir = json.loads(archive.read(PREFIX + "IR_MULTIVARIABLE_INDUSTRIAL_PROJECTION_RESULTS.json"))
    cross_session = json.loads(archive.read(PREFIX + "IR_CROSS_SESSION_CONSTRAINT_REUSE_RESULTS.json"))
    transfer_v10 = json.loads(archive.read(PREFIX + "IR_INDUSTRIAL_LAW_TRANSFER_MATRIX_V10.json"))
    if (generic_laws.get("input_observations") != 37
            or generic_laws.get("distinct_expression_pair_classes", 0) < 1
            or generic_lean.get("generated_obligation_count") != 23
            or generic_lean.get("compiled_count") != 23
            or generic_mlir.get("unique_pairs_attempted") != 22
            or generic_mlir.get("verified_pairs") != 22
            or len(cross_session.get("sessions", [])) != 2
            or cross_session.get("run_status") != "TWO_DISTINCT_PYTHON_PROCESSES_COMPLETED"
            or transfer_v10.get("new_end_to_end_transfers") != 0):
        raise SystemExit("GENERIC_ACQUISITION_EVIDENCE_INVALID")

sidecar = (REPO / f"{PACK_NAME}.sha256").read_text(encoding="ascii").split()[0]
pack_hash = sha256(PACK.read_bytes())
if sidecar != pack_hash:
    raise SystemExit("PACK_SIDECAR_HASH_MISMATCH")
print(json.dumps({
    "status": "CODEX2_PACK_VERIFIED",
    "sha256": pack_hash,
    "entry_count": len(names),
    "manifest_file_count": expected_count,
    "manifest_mismatches": [],
    "junit_tests": int(suite.get("tests", "0")),
    "junit_failures": 0,
    "reference_snapshot_count": len(source["reference_snapshots"]),
    "historical_kernel_source_count": len(kernel.get("sources", [])),
    "native_pack_comparison": source["native_pack_comparison"],
}, indent=2, ensure_ascii=False))
