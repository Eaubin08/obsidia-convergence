# P1-R06B - Perimetre propose du checkpoint local

Aucun commit ni push. HEAD reste 064c3e87192b84cb9d7bea2770ac70c83f8f8882. Proposition: checkpoint atomique de l ensemble du WIP R01-R06, modifications anterieures et ajouts R06B. Ne pas selectionner seulement les fichiers R06B: plusieurs fichiers modifies sont des dependances natives du WIP.

Perimetre exact: etat git status --short --untracked-files=all capture apres creation de P1_R06B_EXECUTION_RECORD.md; ce document s inclut lui-meme. Total: 
77
 chemins. Relire le statut avant tout checkpoint car cet instantane peut evoluer.

```text
 M assembly/g1_g2_runtime_v1/scripts/obsidia_build.py
 M assembly/g1_g2_runtime_v1/scripts/obsidia_candidate_patch_v1.py
 M assembly/g1_g2_runtime_v1/scripts/obsidia_content_apply.py
 M assembly/g1_g2_runtime_v1/scripts/obsidia_governed_apply_v0.py
 M assembly/g1_g2_runtime_v1/scripts/obsidia_governed_rollback_v0.py
 M assembly/g1_g2_runtime_v1/scripts/obsidia_kx108_decision_store.py
 M assembly/g1_g2_runtime_v1/scripts/obsidia_kx108_pre_execution_evidence_adapter_v0.py
 M assembly/g1_g2_runtime_v1/sigma/contracts.py
 M assembly/g1_g2_runtime_v1/sigma/guard.py
 M assembly/g1_g2_runtime_v1/sigma/protocols.py
 M assembly/g1_g2_runtime_v1/tests/integration/test_sigma_guard_independent_attestation_v1.py
?? OBSIDIA_CONSTITUTION_AUTORITES_RECONCILIATION_P1.md
?? P1_CONSTITUTION_ARCHITECTURE_MAPPING.md
?? P1_R06B_EXECUTION_RECORD.md
?? P1_R06_HUMAN_INTERVENTION_SEQUENCE.md
?? P1_R06_TRANSACTION_CONVERGENCE.md
?? assembly/g1_g2_runtime_v1/_EPHEMERAL_CODE_SANDBOX_20261202T115503Z/periphery/agents/p1_native_recovery_probe.py
?? assembly/g1_g2_runtime_v1/_EPHEMERAL_CODE_SANDBOX_20261202T115714Z/periphery/agents/p1_native_recovery_probe_2.py
?? assembly/g1_g2_runtime_v1/_EPHEMERAL_CODE_SANDBOX_20261202T122747Z/periphery/agents/obsidure_candidate_927af8175cf736ee.py
?? assembly/g1_g2_runtime_v1/_EPHEMERAL_CODE_SANDBOX_20261202T123143Z/periphery/agents/obsidure_candidate_d8158ccc27ba5ca6.py
?? assembly/g1_g2_runtime_v1/_PATCH_PROPOSALS/5d754950-900f-4567-abb8-d18515e3cb43/RECEIPT.md
?? assembly/g1_g2_runtime_v1/_PATCH_PROPOSALS/5d754950-900f-4567-abb8-d18515e3cb43/proposal.json
?? assembly/g1_g2_runtime_v1/_PATCH_PROPOSALS/9aa631e0-1979-42dd-8b8a-85dfd317d593/RECEIPT.md
?? assembly/g1_g2_runtime_v1/_PATCH_PROPOSALS/9aa631e0-1979-42dd-8b8a-85dfd317d593/candidate.patch
?? assembly/g1_g2_runtime_v1/_PATCH_PROPOSALS/9aa631e0-1979-42dd-8b8a-85dfd317d593/proposal.json
?? assembly/g1_g2_runtime_v1/_PATCH_PROPOSALS/bae8f67b-b275-40cd-a542-bcb12e03639a/RECEIPT.md
?? assembly/g1_g2_runtime_v1/_PATCH_PROPOSALS/bae8f67b-b275-40cd-a542-bcb12e03639a/proposal.json
?? assembly/g1_g2_runtime_v1/_PATCH_PROPOSALS/cedab2f4-22ad-41e9-b8a2-5cf65f51ca8b/RECEIPT.md
?? assembly/g1_g2_runtime_v1/_PATCH_PROPOSALS/cedab2f4-22ad-41e9-b8a2-5cf65f51ca8b/candidate.patch
?? assembly/g1_g2_runtime_v1/_PATCH_PROPOSALS/cedab2f4-22ad-41e9-b8a2-5cf65f51ca8b/proposal.json
?? assembly/g1_g2_runtime_v1/apps/obsidia_api/brody_code_state.py
?? assembly/g1_g2_runtime_v1/apps/obsidia_api/brody_desired_state_planner.py
?? assembly/g1_g2_runtime_v1/candidate_artifacts/p1_r06b/g4p/fresh_challenge.json
?? assembly/g1_g2_runtime_v1/candidate_artifacts/p1_r06b/sigma_qualification/cand_tb_action_evidence_hold_v1.json
?? assembly/g1_g2_runtime_v1/candidate_artifacts/p1_r06b/sigma_qualification/cand_tb_action_forbidden_block_v1.json
?? assembly/g1_g2_runtime_v1/candidate_artifacts/p1_r06b/sigma_qualification/cand_tb_scope_drift_hold_v1.json
?? assembly/g1_g2_runtime_v1/candidate_artifacts/p1_r06b/sigma_qualification/cand_tb_scope_evidence_hold_v1.json
?? assembly/g1_g2_runtime_v1/candidate_artifacts/p1_r06b/sigma_qualification/cand_tb_scope_protected_path_block_v1.json
?? assembly/g1_g2_runtime_v1/candidate_artifacts/p1_r06b/sigma_qualification/cand_tb_session_contradiction_block_v1.json
?? assembly/g1_g2_runtime_v1/candidate_artifacts/p1_r06b/sigma_qualification/cand_tb_session_evidence_hold_v1.json
?? assembly/g1_g2_runtime_v1/candidate_artifacts/p1_r06b/sigma_qualification/cand_tb_test_or_gate_not_pass_hold_v1.json
?? assembly/g1_g2_runtime_v1/candidate_artifacts/p1_r06b/sigma_qualification/cand_tb_tests_and_gates_both_fail_block_v1.json
?? assembly/g1_g2_runtime_v1/candidate_artifacts/p1_r06b/writer_isolation_candidate.json
?? assembly/g1_g2_runtime_v1/periphery/agents/agent_obsidure.py
?? assembly/g1_g2_runtime_v1/periphery/agents/obsidure_native_decomposer.py
?? assembly/g1_g2_runtime_v1/periphery/agents/obsidure_native_executor.py
?? assembly/g1_g2_runtime_v1/periphery/agents/obsidure_native_plan.py
?? assembly/g1_g2_runtime_v1/periphery/agents/obsidure_native_program_executor.py
?? assembly/g1_g2_runtime_v1/periphery/agents/obsidure_native_repair_proposal.py
?? assembly/g1_g2_runtime_v1/periphery/agents/obsidure_native_semantic_compiler.py
?? assembly/g1_g2_runtime_v1/scripts/build_p1_constitution_mapping_candidate.py
?? assembly/g1_g2_runtime_v1/scripts/obsidia_build_pre_approval_cli_v1.py
?? assembly/g1_g2_runtime_v1/scripts/obsidia_caisson_vide_v1.py
?? assembly/g1_g2_runtime_v1/scripts/obsidia_cognitive_runtime_bridge_v1.py
?? assembly/g1_g2_runtime_v1/scripts/obsidia_doctrine_authority_boundary_v1.py
?? assembly/g1_g2_runtime_v1/scripts/obsidia_founder_genesis_candidate_v1.py
?? assembly/g1_g2_runtime_v1/scripts/obsidia_governed_build_convergence_v1.py
?? assembly/g1_g2_runtime_v1/scripts/obsidia_governed_write_capability_v1.py
?? assembly/g1_g2_runtime_v1/scripts/obsidia_governed_writer_v1.py
?? assembly/g1_g2_runtime_v1/scripts/obsidia_p1_admin_cli_v1.py
?? assembly/g1_g2_runtime_v1/scripts/obsidia_p1_authority_registry_extension_v1.py
?? assembly/g1_g2_runtime_v1/scripts/obsidia_p1_genesis_g4q_v1.py
?? assembly/g1_g2_runtime_v1/scripts/obsidia_p1_governed_interface_evidence_v1.py
?? assembly/g1_g2_runtime_v1/scripts/obsidia_sigma_rule_measurements_v1.py
?? assembly/g1_g2_runtime_v1/scripts/obsidia_tooling_build_rule_candidates_v1.py
?? assembly/g1_g2_runtime_v1/scripts/obsidia_windows_acl_scope_v1.py
?? assembly/g1_g2_runtime_v1/scripts/obsidure_cli.py
?? assembly/g1_g2_runtime_v1/tests/integration/test_founder_genesis_candidate_v1.py
?? assembly/g1_g2_runtime_v1/tests/integration/test_p1_admin_cli_v1.py
?? assembly/g1_g2_runtime_v1/tests/integration/test_p1_genesis_g4q_convergence_v1.py
?? assembly/g1_g2_runtime_v1/tests/integration/test_p1_governed_interface_evidence_v1.py
?? assembly/g1_g2_runtime_v1/tests/integration/test_p1_native_update_sigma_candidates_v1.py
?? assembly/g1_g2_runtime_v1/tests/integration/test_p1_r06_transaction_convergence_v1.py
?? assembly/g1_g2_runtime_v1/tests/integration/test_p1_r06b_candidate_wiring_v1.py
?? assembly/g1_g2_runtime_v1/tests/integration/test_sigma_rule_measurements_candidate_v1.py
?? assembly/g1_g2_runtime_v1/tests/integration/test_sigma_tooling_build_atomic_candidates_v1.py
?? P1_R06B_CHECKPOINT_SCOPE.md
```

Conserver les fichiers _EPHEMERAL_CODE_SANDBOX_* et _PATCH_PROPOSALS/* presents: ils font partie du WIP observe et ne doivent pas etre supprimes. Les artefacts publics et candidats R06B sont listes. Aucun secret prive n a ete genere. Toute inclusion ou exclusion ulterieure exige une revue explicite du diff/statut. Ce document n autorise pas un commit.
