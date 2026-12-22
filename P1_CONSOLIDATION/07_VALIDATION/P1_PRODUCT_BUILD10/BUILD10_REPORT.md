# BUILD10 — Convergence constitutionnelle P1

## État

Le travail produit un raccordement natif de liaison de preuves explicitement déclarées et un démonstrateur synthétique. Il ne constitue pas une interprétation juridique, un moteur d'applicabilité constitutionnelle, une ratification ou une autorisation d'exécution.

- HEAD : `c572773506a53589791c8ddadc4f284c5e50bac2`; branche : `repair/p1-governed-build-convergence`.
- Corpus canonique recensé : 99 articles + 6 dispositions = 105 entrées; extraction DOCX : 105, identifiants uniques : 105.
- Décisions : 12 identifiants D1–D12 recensés; D1–D8, D9 et D10–D12 gardent les statuts historiques propres à leurs dossiers. Aucun nouvel acte.
- Registre constitutionnel statique : 3 lois structurelles, 3 règles natives, 5 invariants mathématiques; candidats de mesure C132 séparés et non promus.
- Couches OS documentées : 5; organes dans la carte existante : 16.
- Références sources vérifiées/présentes : 74/74; références manquantes : 0.
- Statuts historiques article par article préservés; nouvelles promotions : 0; preuves formelles ajoutées : 0.

## Raccordements et limites

- BUILD10 a construit `obsidia_product_constitutional_convergence_v1.py`: vérification de forme/provenance et liaison sur références explicites. L'applicabilité reste `NOT_EVALUATED`; le module n'appelle ni PRE, ni KX108, ni POST, ni Binder.
- BUILD08 structural analysis, BUILD07 mission controls et BUILD09 engineering qualification sont réellement invoqués dans le démonstrateur en mémoire synthétique. Aucun fichier candidat n'est appliqué.
- PRE/KX108 autorisant non invoqués dans le démonstrateur intégré: C132 indépendant absent et EAH exacte absente. La matrice BUILD09 rapporte PRE `HOLD/RULELESS_VOTE_CANNOT_AUTHORIZE`; le garde POST négatif absent-binding a rejeté avant le kernel; Binder non atteint.
- Les 22 SKIP BUILD07–09 sont conservés comme historique. Aucun test positif d'autorité fabriqué.
- D1–D8 sont reportés comme principes enregistrés; D9 comme absence d'acte séparé requis par les sources S22 examinées. Le reçu D10–D12 indique une signature de paquet cryptographiquement valide, mais l'autorité reste non qualifiée/non activée; BUILD10 n'a signé ni produit d'acte.
- Obsidure a été invoqué en BUILD09 sur candidat synthétique en mémoire; le traducteur universel n'a pas été invoqué. Les interfaces Codex 1/2 restent dépendances externes sans contrat consommable qualifié identifié.
- Le registre statique des lois/règles/invariants trouvé sous `apps/p1_governance_console/docs` est lu seulement; la console n'a pas été modifiée. Les lois Codex1 restent externes.
- Sources nommées absentes par correspondance exacte: `PRODUCT_1_GOVERNANCE_DEFINITION.md`; `PRODUCT_1_PERIMETRE_FONCTIONNEL_COMMERCIAL_2026-12-09.md`. Les fichiers R07A–R08 du checkpoint sont présents à la racine.

## Tests

{"schema": "P1_BUILD10_TEST_REPORT_V1", "new_tests": {"suite": "new_BUILD10", "status": "PASS", "passed": 15, "failed": 0, "skipped": 0, "errors": 0, "xfailed": 0, "xpassed": 0, "subtests_passed": 0, "duration_seconds": 1.53, "transcript": "BUILD10_NEW_TEST_TRANSCRIPT.txt", "transcript_sha256": "143b965f236302158093edc8ec514866e671bef6733aacbed8b90d0f0b77a232"}, "regression_tests": {"suite": "targeted_BUILD07_09_and_constitutional_regressions", "status": "PASS", "passed": 267, "failed": 0, "skipped": 22, "errors": 0, "xfailed": 0, "xpassed": 0, "subtests_passed": 50, "duration_seconds": 30.5, "transcript": "BUILD07_09_REGRESSION_TRANSCRIPT.txt", "transcript_sha256": "9cb32fc70e27fe4a0841d683dd3cd3b1f6b470e5612ca960c46e83316ab8eb69"}, "historical_build07_skip_count": 22, "historical_build07_skips_recounted_as_BUILD10": false, "test_kind_counts_are_scenarios_or_functions": false, "new_scenario_assertion_count_note": "pytest reports collected test functions; this is not a count of individual assertions."}

## Invariants et intégration

KX108_ONLY=true; autorité KX108 inchangée; Sigma consultatif; Brody/Obsidure/Frontend sans souveraineté; Constitution non modifiée; aucun effet client; FREEZE/RELEASE/VOIE_B=HOLD; autorisation `NOT_GRANTED`; intégration `NOT_APPLIED`.

## Livrables

Tous les contrats, matrices, preuves, rapports, scripts, archive et empreintes se trouvent dans `P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD10/`. Rejeu: `REPLAY_BUILD10.ps1`.
