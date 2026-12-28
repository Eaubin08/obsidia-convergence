# Blocages r?siduels de r?unification

## Qualification de laboratoire S35-A sur runtime unifi?

R?sultat: 187/223 PASS; 29 ?checs et 7 erreurs. Aucun SKIP ajout? et aucun historique SKIP lev?.

| Campagne | Nodeid | Statut |
|---|---|---|
| POST_RECONCILIATION | `test_post_qualification::test_j_positive_post` | FAILURE |
| POST_RECONCILIATION | `test_post_qualification::test_22_disposition` | FAILURE |
| POST_RECONCILIATION | `test_post_qualification::test_post_refusals[replay]` | FAILURE |
| K1_TICKET | `test_k1_evidence::test_original_ticket_loses_signed_measurement_binding` | FAILURE |
| C2_D4_PILOT | `test_c2_pilot::test_c2_physical_transaction` | FAILURE |
| C2_D4_PILOT | `test_c2_pilot::test_c2_failed_contract_rollback` | FAILURE |
| C2_D4_PILOT | `test_c2_pilot::test_c2_repeat_refuses_changed_preimage` | FAILURE |
| C2_D4_PILOT | `test_c2_pilot::test_c2_bare_failure_signal_cannot_restore_after_allow` | FAILURE |
| C2_D4_PILOT | `test_c2_pilot::test_c2_receipt_seal_failure_holds_without_fabricated_post` | FAILURE |
| C2_D4_PILOT | `test_c2_pilot::test_c2_injection_actual_physical_seam[before_replace]` | FAILURE |
| C2_D4_PILOT | `test_c2_pilot::test_c2_injection_actual_physical_seam[after_replace]` | FAILURE |
| C2_D4_PILOT | `test_c2_pilot::test_c2_injection_actual_physical_seam[foreign_bytes]` | FAILURE |
| C2_D4_PILOT | `test_c2_pilot::test_c2_seal_tamper_after_translation_quarantines` | FAILURE |
| C2_D4_PILOT | `test_c2_pilot::test_git_head_and_index_unchanged` | FAILURE |
| C2_D5_RECONCILIATION | `test_c2_reconciliation::test_source_independence_on_authentic_negative_post[deleted]` | FAILURE |
| C2_D5_RECONCILIATION | `test_c2_reconciliation::test_source_independence_on_authentic_negative_post[changed]` | FAILURE |
| C2_D5_RECONCILIATION | `test_c2_reconciliation::test_bare_signal_after_positive_post_never_authorizes_restore[deleted]` | FAILURE |
| C2_D5_RECONCILIATION | `test_c2_reconciliation::test_bare_signal_after_positive_post_never_authorizes_restore[changed]` | FAILURE |
| C2_D5_RECONCILIATION | `test_c2_reconciliation::test_real_c2_failure_seam[before_replace]` | FAILURE |
| C2_D5_RECONCILIATION | `test_c2_reconciliation::test_real_c2_failure_seam[after_replace]` | FAILURE |
| C2_D5_RECONCILIATION | `test_c2_reconciliation::test_real_c2_failure_seam[foreign_bytes]` | FAILURE |
| C2_D5_RECONCILIATION | `test_c2_reconciliation::test_real_c2_failure_seam[raise_on_write]` | FAILURE |
| C2_D5_RECONCILIATION | `test_c2_reconciliation::test_seal_failure_keeps_recovery_evidence_but_no_authority` | FAILURE |
| C2_D7_WAL | `test_c2_recovery::test_windows_positive_finality` | FAILURE |
| C2_D7_WAL | `test_c2_negative_terminal::test_negative_review_native_post_and_result` | ERROR |
| C2_D7_WAL | `test_c2_negative_terminal::test_negative_review_rejects_substituted_link[sealed_apply_receipt_hash]` | ERROR |
| C2_D7_WAL | `test_c2_negative_terminal::test_negative_review_rejects_substituted_link[sealed_rollback_evidence_hash]` | ERROR |
| C2_D7_WAL | `test_c2_negative_terminal::test_negative_review_rejects_substituted_link[kx108_input_translation_hash]` | ERROR |
| C2_D7_WAL | `test_c2_negative_terminal::test_negative_review_rejects_substituted_link[test_contract_result_id]` | ERROR |
| C2_D7_WAL | `test_c2_negative_terminal::test_negative_review_rejects_allow` | FAILURE |
| C2_D7_WAL | `test_c2_negative_terminal::test_negative_review_rejects_ambiguous_store` | ERROR |
| C2_D7_WAL | `test_c2_negative_terminal::test_terminal_authentication_only` | ERROR |
| C2_CONSOLIDATED_ORIGINAL_BODIES | `test_s35_c2_consolidated::test_01_e2e_allow_keeps_and_binds_sealed_evidence` | FAILURE |
| C2_CONSOLIDATED_ORIGINAL_BODIES | `test_s35_c2_consolidated::test_02_allow_source_bound_to_exact_eah` | FAILURE |
| C2_CONSOLIDATED_ORIGINAL_BODIES | `test_s35_c2_consolidated::test_23_post_record_cannot_silently_describe_different_sealed_artifacts` | FAILURE |
| C2_CONSOLIDATED_ORIGINAL_BODIES | `test_s35_c2_consolidated::test_24_translation_hash_changes_with_sealed_ids` | FAILURE |

## Rejouabilit? des qualifications de composant B2H sur le runtime actuel

- B2H2A + late-flush: {'PASS': 34, 'FAILURE': 6}. Les six ?checs sont dans les assertions C2 shared-ledger historiques qui demandent un chemin temporaire remplac? par la validation stricte actuelle (`SHARED_LEDGER_BINDING_INVALID`). La suite a ?t? ex?cut?e avec assertions intactes.
- B2H1-Q: {'FAILURE': 6, 'PASS': 16}. Les six m?mes assertions de fixtures temporaires ?chouent avec `SHARED_LEDGER_BINDING_INVALID`; les autres contr?les passent. Le re?u historique 22/22 ne prouve pas une qualification native de production.

Ces d?saccords n?cessitent une adaptation explicite des fixtures de qualification vers un store ?ph?m?re l?gitime reconnu par le runtime actuel, ou une d?cision de remplacement avec justification. Aucun rel?chement du contr?le de store, aucune autorisation exp?rimentale de cl? et aucune modification des assertions n?ont ?t? appliqu?s. La qualification exp?rimentale reste distincte de la preuve op?rationnelle.

## ?tat natif

- R?gression globale: 732 PASS, 124 SKIP, 146 sous-tests, 0 ?chec. Les 124 SKIP demeurent et ne sont pas reconstruits dans ce chantier.
- S33-D2 + pont D6/D7 cibl?s: 20 PASS, 0 ?chec.
- B2F Windows 160/160 est un re?u historique de candidat; il ne d?montre ni Writer recovery, ni confinement OS complet, ni anti-rollback global.
- S35-A failures comprennent POST binding/replay, K1 ticket binding, C2 D4/D5/D7 et 4 assertions historiques C2; consulter `FINAL_VALIDATION_RESULTS.json` pour les nodeids exacts.
