import json
from pathlib import Path

repo = Path(__file__).resolve().parents[4]
campaign = repo / "P1_CONSOLIDATION/07_VALIDATION/P1_TRANSLATOR_CODEX1_STRUCTURAL_TRANSFORMATION_ALGEBRA_AND_SHARED_COMPOSITION_20261216"
p = campaign / "CAMPAIGN_CHECKPOINT.json"
d = json.loads(p.read_text(encoding="utf-8-sig"))
d["status"] = "CONSTRUCTION_IN_PROGRESS"
d["current_block"] = "attempt_level_matrix_constraint_feedback_industrial_consumption_path_selection_and_pack"
d["verification"]["final_targeted"] = {"passed":45,"tests":45,"failures":0,"errors":0,"skips":0,"junit":"FINAL_TARGETED_REPLAY_JUNIT.xml","command":"python -m pytest tests/integration/test_ir_native_formation_laws_v1.py tests/integration/test_active_grammar_acquisition_v1.py -q --junitxml=<campaign>/FINAL_TARGETED_REPLAY_JUNIT.xml","scope":"current files; includes prior campaign selectors"}
d["verification"]["consolidated_selected_junit"] = {"passed":52,"tests":52,"failures":0,"errors":0,"skips":0,"artifact":"CONSOLIDATED_CAMPAIGN_JUNIT.xml","components":{"current_targeted":45,"historical_seven_selector_replay":7}}
d["verification"]["mass_matrix"] = {"attempts":6128,"distinct_transformations":6128,"artifact":"IR_512_STRUCTURAL_LAW_FINAL_MATRIX_20261216.json","source_artifact":"IR_512_DERIVATION_STRUCTURAL_LAW_CAMPAIGN.json","latest_runner_source":True,"byte_order_trials_separate_from_transform_counts":True,"little_endian_trials":4990,"big_endian_trials":4990}
d["verification"]["codex2_archive_verification"] = {"name":"P1_TRANSLATOR_CODEX2_EXECUTABLE_MATHEMATICAL_KNOWLEDGE_AND_SHARED_FORMATION_20261215.zip","sha256":"51d32723bba403e03a49049b553d3899dc09f06b9c85e89e6fcd7a47fde6cba4","entries":655,"manifest_file_hashes":654,"manifest_verified":654,"crc":"PASS","read_only":True,"worktree_modified":False,"compatibility":"formation adapter compatible in principle; no non-unit/cross-field/multi-candidate generation demonstrated","artifact":"IR_STRUCTURAL_CONSTRAINT_REFINEMENT_AND_REFERENCE_STATUS_20261216.json"}
d["verification"]["codex2_current_20261216_archive"] = {"name":"P1_TRANSLATOR_CODEX2_NATIVE_MATHEMATICAL_INTERPRETATION_AND_GENERATIVE_LAW_TRANSFER_20261216.zip","sha256":"5fd83795b24e8ac86ef910350fa0255cd4cf15b7bfcbe95f2d00533dd8377ee0","entries":671,"manifest_file_hashes":670,"manifest_verified":670,"crc":"PASS","archived_junit":{"tests":147,"failures":0,"errors":0,"skips":0},"read_only":True,"worktree_modified":False,"native_upat_execution_artifact":"IR_CODEX2_SHARED_UPAT_FORMATION_EXECUTION_20261216.json","native_upat_patterns":189,"witnesses_directly_matched":189,"schema_witnesses_generated":949,"formation_schema_validated":949,"rewrites_applied":146,"instrumentation_disagreements":0,"qualification":"bounded archived Tinygrad 0.14 UPat/matcher execution; not a universal rewrite proof","artifact":"IR_CROSS_CODEX_LEARNED_CONSTRAINT_REUSE_20261216.json"}
d["verification"]["codex2_latest_20261216_archive"] = {"name":"P1_TRANSLATOR_CODEX2_ACTIVE_NATIVE_LAW_CAPITALIZATION_AND_MASSIVE_INDUSTRIAL_TRANSFER_20261216.zip","sha256":"c6ff18f33603589af86ad939edb7b81eebb55e581e53451a90df24c0b8bea457","entries":713,"manifest_file_hashes":712,"manifest_verified":712,"crc":"PASS","read_only":True,"worktree_modified":False,"artifact":"IR_CROSS_CODEX_PERSISTENT_KNOWLEDGE_CONVERGENCE.json"}
d["verification"]["generic_persistent_induction"] = {"artifact":"IR_GENERIC_STRUCTURAL_CONSTRAINT_INDUCTION.json","registry":"IR_PERSISTENT_STRUCTURAL_KNOWLEDGE_REGISTRY.json","cross_session":"IR_CROSS_SESSION_STRUCTURAL_CONSTRAINT_REUSE.json","candidate_hypotheses":46,"minimal_active_induced_rules":2,"fresh_process_reload":True,"holdout_attempts":1492,"native_revalidation_after_gate":True,"qualification":"bounded D-Bus structural derivation domain; not universal"}
d["verification"]["industrial_projection_fidelity"] = {"artifact":"IR_NATIVE_DECLARATION_PROJECTION_FIDELITY.json","normalized_jsonl":"IR_NORMALIZED_INDUSTRIAL_DECLARATIONS_20261216.jsonl","normalized_declarations":154945,"historical_difference":24,"distinct_shapes":{"COM":1890,"WinRT":7244,"GI":178,"ETW":3},"selected_contracts":186,"projection_transform_attempts":744,"projection_transform_pass":744,"native_invocations":False}
d["verification"]["etw_field_schema_acquisition"] = {"artifact":"IR_ETW_AUTHENTIC_FIELD_SCHEMA_ACQUISITION.json","providers":6,"declared_events":3137,"typed_events":1356,"typed_fields":4446,"source":"local ProviderMetadata manifests","live_sessions":False,"event_capture":False}
d["verification"]["cross_codex_latest_readonly"] = {"artifact":"IR_CROSS_CODEX_PERSISTENT_KNOWLEDGE_CONVERGENCE.json","schema_compatibility":"PASS","active_rules_checked":2,"codex2_runtime_consumption":False,"read_only":True}
d["verification"]["constraint_refinement"] = {"heterogeneity_observations":1138,"gio_refusals":512,"precondition_candidates_extracted":2,"learned_constraint_driven_generation_demonstrated":True,"holdout_attempts":1492,"holdout_signatures_unseen_in_training":119,"holdout_true_refusal_predictions":393,"holdout_false_refusal_predictions":0,"holdout_true_accept_predictions":1099,"holdout_false_accept_predictions":0,"artifact":"IR_STRUCTURAL_CONSTRAINT_REFINEMENT_AND_REFERENCE_STATUS_20261216.json","consumption_artifact":"IR_LEARNED_STRUCTURAL_CONSTRAINT_CONSUMPTION_20261216.json","validation_artifact":"IR_STRUCTURAL_CONSTRAINT_HOLDOUT_VALIDATION_20261216.json"}
d["verification"]["competing_path_selection"] = {"artifact":"IR_COMPETING_PATH_SELECTION_EXPERIMENT_20261216.json","existing_engine_used":True,"eligible_routes":3,"selected_route":["clean-a","clean-b"],"precondition_filtered":True,"static_intermediate_contract_rejected":True,"runtime_intermediate_value_validation":"NOT_PROVIDED_BY_SELECTOR","composed":True,"qualification":"BOUNDED_SYNTHETIC_STATIC_ROUTE_EXPERIMENT"}
d["verification"]["dynamic_composition"] = {"artifact":"IR_DYNAMIC_COMPOSITION_EXECUTION_RESULTS_20261216.json","initial_path_selected_by_engine":True,"dynamic_invalid_intermediate_refused":True,"fallback_reselected_by_same_engine":True,"fallback_path":["typed-remove","typed-permute"],"intermediates_validated":True,"gio_target":"PASS","reverse_independent":True,"source_identity_external":True}
d["verification"]["dynamic_exclusion_scope"] = {"current_behavior":"exact failing edge identity excluded on retry","value_context_hash_recorded":True,"exclusion_is_fully_value_scoped":False,"qualification":"bounded transition fallback; broader contextual exclusion remains open"}
d["verification"]["composition_equivalence"] = {"artifact":"IR_STRUCTURAL_COMPOSITION_EQUIVALENCE_RESULTS_20261216.json","ordered_pairs":16,"equal_targets":6,"noncommuting_targets":10,"native_and_reverse_checked":True}
d["verification"]["endian_campaign"] = {"artifact":"IR_STRUCTURAL_BINARY_ENDIAN_QUALIFICATION_20261216.json","attempts_not_multiplied":6128,"distinct_transformations_not_multiplied":6128,"reversible_transformations":4990,"native_endian_trials":9980,"little_trials":4990,"big_trials":4990,"outcomes":{"PASS":8956,"REFUSED":1024}}
d["verification"]["cross_family_industrial_consumption"] = {"artifact":"IR_CROSS_FAMILY_MATHEMATICAL_FORMATION_RESULTS_20261216.json","contracts_schema_formed":154945,"schema_refused":0,"four_families":["COM","WinRT","GI","ETW"],"projection_transforms":192,"projection_reverse_pass":192,"native_declaration_invocations":0,"etl_sessions":0,"event_payload_field_types":"not present in the ETW profile"}
d["verification"]["shared_non_singleton_generation"] = {"artifact":"IR_SHARED_NON_SINGLETON_GENERATION_RESULTS_20261216.json","two_by_two_full_combinations":4,"archived_diagonal_rotation_combinations":2,"structural_candidates_enumerated":12,"admitted":10,"relationally_refused":2,"native_gio_consumed":10}
d["verification"]["industrial_historical_sources"] = {"etw_profile":"P1_ETW_PROVIDER_FAMILY_PROFILE_20261215.json","gi_profile":"P1_GOBJECT_FAMILY_PROFILE_20261215.json","com_profile":"P1_APPLICATION_MODEL_FAMILY_PROFILE_20261215.json","winrt_profile":"P1_WINMD_FAMILY_PROFILE_20261215.json","active_contract_report":"IR_COM_WINRT_GI_ETW_ACTIVE_CONTRACT_CONSUMPTION_20261216.json","cross_family_report":"IR_CROSS_FAMILY_MATHEMATICAL_FORMATION_RESULTS_20261216.json","historical_contracts_schema_formed":154945,"all_four_families_transformed_and_reversed":"192 common projections passed; not native declaration mutations"}
d["boundaries"]["campaign_complete"] = False
d["boundaries"].setdefault("final_zip_created", False)
d["source_files"] = list(dict.fromkeys(d.get("source_files",[]) + [
 "assembly/g1_g2_runtime_v1/tools/application_model/aggregate_mass_structural_campaign_wsl.py",
 "assembly/g1_g2_runtime_v1/tools/application_model/build_campaign_refinement_status_wsl.py",
 "assembly/g1_g2_runtime_v1/tools/application_model/run_competing_structural_path_selection_wsl.py",
 "assembly/g1_g2_runtime_v1/tools/application_model/update_campaign_checkpoint_20261216.py",
 "assembly/g1_g2_runtime_v1/tools/application_model/run_learned_constraint_holdout_wsl.py",
 "assembly/g1_g2_runtime_v1/tools/application_model/run_dynamic_composition_execution_wsl.py",
 "assembly/g1_g2_runtime_v1/tools/application_model/run_shared_non_singleton_generation_wsl.py",
 "assembly/g1_g2_runtime_v1/tools/application_model/build_cross_codex_learned_constraint_handoff.py",
 "assembly/g1_g2_runtime_v1/tools/application_model/consume_historical_industrial_contracts.py",
 "assembly/g1_g2_runtime_v1/tools/application_model/transform_industrial_contract_projections_wsl.py",
 "assembly/g1_g2_runtime_v1/tools/application_model/build_cross_family_formation_report.py",
 "assembly/g1_g2_runtime_v1/tools/application_model/run_composition_equivalence_profiles_wsl.py",
 "assembly/g1_g2_runtime_v1/tools/application_model/build_campaign_source_scope_20261216.py",
 "assembly/g1_g2_runtime_v1/tools/application_model/export_new_source_additions_patch.py",
 "assembly/g1_g2_runtime_v1/tools/application_model/run_mass_structural_law_campaign_wsl.py",
 "assembly/g1_g2_runtime_v1/tools/application_model/run_archived_codex2_shared_upat_formation.py",
 "assembly/g1_g2_runtime_v1/tools/application_model/package_structural_transformation_campaign_20261216.py",
 "assembly/g1_g2_runtime_v1/tools/application_model/run_archived_codex2_shared_upat_formation.py",
 "assembly/g1_g2_runtime_v1/tools/application_model/active_schema_grammar_acquisition_v1.py",
 "assembly/g1_g2_runtime_v1/tools/application_model/active_structural_constraint_learning_v1.py",
 "assembly/g1_g2_runtime_v1/tools/application_model/run_persistent_structural_induction_wsl.py",
 "assembly/g1_g2_runtime_v1/tools/application_model/build_industrial_fidelity_convergence_20261216.py",
 "assembly/g1_g2_runtime_v1/tools/application_model/acquire_etw_manifest_field_schemas_20261216.ps1",
 "assembly/g1_g2_runtime_v1/tools/application_model/verify_codex2_readonly_interop_20261216.py",
 "P1_CONSOLIDATION/07_VALIDATION/P1_TRANSLATOR_CODEX1_STRUCTURAL_TRANSFORMATION_ALGEBRA_AND_SHARED_COMPOSITION_20261216/LEAN_COMBINATORIAL_FORMATION_OBLIGATIONS_20261216.lean"
]))
d["next"] = [
 "Extend runtime composition and path search to richer native contracts and fully value-scoped failure exclusions; this fallback excludes one exact edge identity and is bounded synthetic typed IR.",
 "Expand the bounded archived Tinygrad 0.14 UPat shared-formation experiment to domain-complete multi-candidate exploration and stronger cross-family candidate consumption.",
 "Extend native declaration projection beyond the bounded samples; current 192 transformations are loss-bounded common projections, not edits to registered declarations.",
 "Extend ETW field acquisition beyond six local ProviderMetadata providers and establish payload-schema coverage without collecting live events.",
 "Complete final report reconciliation, source scope, final regression after all changes, package manifest/CRC/SHA256 and identical validation/Downloads exports."
]
p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print("checkpoint updated; campaign remains incomplete")
