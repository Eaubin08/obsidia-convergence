# Reunification integrale P1 - audit des constructions et qualifications (13 decembre)

Runtime canonique: `assembly/g1_g2_runtime_v1`
HEAD Git observe: `064c3e87192b84cb9d7bea2770ac70c83f8f8882`

42 archives source et recus sont conserves avec SHA-256. Les 2 617 fichiers des assemblages temporaires sont compares au runtime; les fichiers canonique absents de chaque assemblage temporaire sont egalement enumeres. 1 358 artefacts de ZIP et packs sont inventories; 86 deltas sont compares par hash.
Deduplication exacte: 53 corps de test uniques pour 270 references; exemplaires octet-identiques dans `DEDUPLICATED_QUALIFICATION_TESTS/`, sources et assertions integrees dans `QUALIFICATION_TEST_DEDUP_INDEX.json`.

| Jalon | ZIP source (elements / tests) | Assemblage temporaire (identique/evolue/absent) | Deltas hashes | Classement | Qualification runtime courant |
|---|---:|---|---|---|---|
| S35-B1 | 15 / 2 tests nommes | pas d assembly separe | voir inventaire artefacts | QUALIFICATION NON REPRISE | recu historique conserve |
| S35-B2A | 35 / 3 tests nommes | IDENTIQUE: 223; INTÉGRÉ ET ÉVOLUÉ: 12; runtime-only absent: 270 | IDENTIQUE: 2; INTÉGRÉ ET ÉVOLUÉ: 1 | INTÉGRÉ ET ÉVOLUÉ | recu historique conserve |
| S35-B2B | 63 / 14 tests nommes | IDENTIQUE: 224; INTÉGRÉ ET ÉVOLUÉ: 11; runtime-only absent: 270 | INTÉGRÉ ET ÉVOLUÉ: 3; IDENTIQUE: 3 | INTÉGRÉ ET ÉVOLUÉ | recu historique conserve |
| S35-B2C | 77 / 16 tests nommes | IDENTIQUE: 225; INTÉGRÉ ET ÉVOLUÉ: 10; runtime-only absent: 270 | INTÉGRÉ ET ÉVOLUÉ: 5; IDENTIQUE: 4 | INTÉGRÉ ET ÉVOLUÉ | recu historique conserve |
| S35-B2D | 92 / 19 tests nommes | IDENTIQUE: 226; INTÉGRÉ ET ÉVOLUÉ: 10; runtime-only absent: 269 | INTÉGRÉ ET ÉVOLUÉ: 7; IDENTIQUE: 5 | INTÉGRÉ ET ÉVOLUÉ | recu historique conserve |
| S35-B2E | 112 / 22 tests nommes | IDENTIQUE: 231; INTÉGRÉ ET ÉVOLUÉ: 6; runtime-only absent: 268 | INTÉGRÉ ET ÉVOLUÉ: 7; IDENTIQUE: 10 | INTÉGRÉ ET ÉVOLUÉ | recu historique conserve |
| S35-B2F | 127 / 24 tests nommes | IDENTIQUE: 232; INTÉGRÉ ET ÉVOLUÉ: 5; runtime-only absent: 268 | INTÉGRÉ ET ÉVOLUÉ: 8; IDENTIQUE: 11 | INTÉGRÉ ET ÉVOLUÉ | recu historique conserve |
| S35-B2G | 139 / 26 tests nommes | IDENTIQUE: 233; INTÉGRÉ ET ÉVOLUÉ: 4; runtime-only absent: 268 | INTÉGRÉ ET ÉVOLUÉ: 8; IDENTIQUE: 12 | INTÉGRÉ ET ÉVOLUÉ | recu historique conserve |
| S35-B2H1 | 4 / 0 tests nommes | IDENTIQUE: 236; INTÉGRÉ ET ÉVOLUÉ: 10; runtime-only absent: 259 | voir inventaire artefacts | PARTIELLEMENT INTÉGRÉ | recu historique conserve |
| S35-B2H1-R1 | 4 / 0 tests nommes | IDENTIQUE: 236; INTÉGRÉ ET ÉVOLUÉ: 9; runtime-only absent: 260 | voir inventaire artefacts | PARTIELLEMENT INTÉGRÉ | recu historique conserve |
| S35-B2H1-Q | 3 / 1 tests nommes | pas d assembly separe | voir inventaire artefacts | PARTIELLEMENT INTÉGRÉ | {'FAILURE': 6, 'PASS': 16} |
| S35-B2H2A | 7 / 3 tests nommes | IDENTIQUE: 234; INTÉGRÉ ET ÉVOLUÉ: 3; runtime-only absent: 268 | voir inventaire artefacts | PARTIELLEMENT INTÉGRÉ | {'PASS': 34, 'FAIL': 6} |
| S33-D2 | 5 / 1 tests nommes | pas d assembly separe | voir inventaire artefacts | INTÉGRÉ ET ÉVOLUÉ | {'native_s33_d2_plus_d6_d7_targeted': {'PASS': 20, 'FAIL': 0}, 'historical_external_intake': {'PASS': 15, 'FAIL': 0}, 'classification': 'INTÉGRÉ ET ÉVOLUÉ'} |
| D6-D7 | 8 / 0 tests nommes | pas d assembly separe | voir inventaire artefacts | INTÉGRÉ ET ÉVOLUÉ | {'native_s33_d2_plus_d6_d7_targeted': {'PASS': 20, 'FAIL': 0}, 'test_file': 'tests/integration/test_p1_c2_k1_wal_bridge_v1.py', 'classification': 'INTÉGRÉ ET ÉVOLUÉ'} |
| S35-A (12 Dec) | 55 / 18 tests nommes | pas d assembly separe | voir inventaire artefacts | PARTIELLEMENT INTÉGRÉ | {'expected': 223, 'pass': 187, 'fail': 29, 'error': 7, 'non_pass': 36, 'skip': 0, 'classification': 'PARTIELLEMENT INT?GR?'} |

## Resultats de qualification

- Regression native globale Windows: 732 PASS, 124 SKIP, 146 sous-tests, 0 echec.
- S33-D2 + pont D6/D7 cible: 20 PASS, 0 echec.
- S35-A labo sur runtime unifie: 187/223 PASS, 29 FAIL, 7 ERROR, 0 SKIP. Nodeids dans S35_A_FAILURES.json; aucun SKIP supprime ou leve.
- B2H2A + late-flush: 34/40 PASS, 6 FAIL. B2H1-Q: 16/22 PASS, 6 FAIL. Les fixtures de registre temporaires sont refusees par SHARED_LEDGER_BINDING_INVALID; assertions intactes.
- Re?us B2B-B2G restent des qualifications de candidats. B2F rapporte 160/160 Windows; confinement OS, recovery Writer et anti-rollback global non demontres.
- B2H2A reste partiel: authenticated_store=false, anti_rollback=false.
- S33-D2 garde son recu historique 15/15, sans inferrer autorite de production.
- D6/D7: anciens diffs candidats non appliques. Pont C2/K1 et test natif presents.
- KX108_ONLY; FREEZE=HOLD; RELEASE=HOLD. Aucun ACT reel, commit, push, reset ou stash.

Voir MILESTONE_RECONCILIATION.json, les CSV, FINAL_VALIDATION_RESULTS.json et BLOCKERS_REMAINING.md pour les comparaisons par fichier.
