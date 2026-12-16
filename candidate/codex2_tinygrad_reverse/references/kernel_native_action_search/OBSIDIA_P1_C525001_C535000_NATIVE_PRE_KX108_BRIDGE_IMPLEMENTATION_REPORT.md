# Rapport d?impl?mentation C525001?C535000

## R?sultat

Le laboratoire est parti de C525000, v?rifi? par l?archive de r?f?rence SHA-256 `5e93b961ae602b3480803b08a34b1a2dddec55f1b58096aff175d4d2eecba0ba`. Les 182 fichiers du runtime list?s dans le manifeste C525 sont identiques. Le pont `lab/native_pre_kx108_bridge.py` raccorde le parcours C525 d?j? fonctionnel au v?rificateur PRE natif, puis au vrai point d?entr?e `run_and_persist_kx108_pre_execution_decision`.

Le run r?el a ex?cut? Obsidure natif, CandidatePatchSpec, BUILD P1 et les quatre agents Sigma. R?sultat Sigma consultatif : `BUILD_BLOCK`, 4 votes, inconnues `TEST_GATE_INCOMPLETE`, `INDEPENDENT_MEASURE_ATTESTATION_MISSING`, `KX108_PRE_NOT_SUBMITTED`, contradiction `HUMAN_APPROVAL_MISSING`. Le v?rificateur PRE a refus? avant le kernel car les identifiants et preuves authentiques manquent. L?entr?e native KX108 a ?t? appel?e avec binding vide et a refus? `PRE_BINDING_CONTEXT_FIELD_MISSING:batch_execution_id`; le compteur d?appels au kernel est 0. Ce code de raison provient du code natif ; `HOLD_PRE_EVIDENCE_INCOMPLETE` est le statut du pont candidat.

## Tests ex?cut?s

- Pont PRE : 6 PASS.
- Tests C525 Obsidure / provenance : 6 PASS.
- Refus d?application directe : 2 PASS, 28 deselected.
- Fronti?res Sigma : 9 PASS et 6 sous-tests PASS.
- Parcours bout en bout r?el dans la copie : exit 0, proposition cr??e, aucune application.

Les deux premi?res commandes de test ont d?abord ?t? lanc?es depuis le mauvais sous-r?pertoire et ont produit `file or directory not found` (exit 4). Les commandes corrig?es ont ?t? ex?cut?es et leurs sorties initiales sont conserv?es dans `lab/raw/`; elles ne sont pas compt?es comme des ?checs de code.

La campagne large C525 reste 23 FAIL, 41 PASS, 2 SKIP, 21 sous-tests PASS selon la baseline C525 recopi?e. Elle n?a pas ?t? relanc?e, car aucun runtime de cette baseline n?a chang? et le nouveau raccordement est isol? dans des fichiers additionnels. Ne pas interpr?ter cela comme un diff?rentiel large C535 nouvellement ex?cut?.

## Fronti?res

`writer_called=false`, `target_applied=false`, `canonical_mutation=false`. Aucun writer n?a ?t? activ?. Aucun ticket, HMAC, approval, PRE ou ALLOW n?a ?t? fabriqu?. Les d?tails des preuves et tests non ex?cutables figurent dans `PRE_EVIDENCE_AVAILABILITY.json` et `TEST_MATRIX.json`.

## Git

Racine, branche et HEAD attendus. Les cinq modifications suivies et six fichiers non suivis pr?existants sont conserv?s. Aucun commit/push. `git diff --check` signale uniquement les espaces en fin de ligne d?j? pr?sents dans `obsidia_governed_rollback_v0.py`.

`KX108_AUTHORITY=UNCHANGED`; `SIGMA_POLICY=UNCHANGED`; `REAL_ACT=False`; `RELEASE=HOLD`.
