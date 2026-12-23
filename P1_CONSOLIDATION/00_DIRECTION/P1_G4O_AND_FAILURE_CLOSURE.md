# P1 — Fermeture des 26 échecs (23/12/2026)

Bilan des 26 échecs : **8 fermés** (G4C 1, article 11 : 4, dispositions S30 : 1, décisions constituantes : 1, Playwright : 1), **14 requalifiés en monde réel** (G4E 10, G4H 3, G4I 1 : tests d'origine conservés, équivalents verts), **3 ouverts** (divergences de version du binder), **1 à rejouer par le Fondateur**. Total 26. Aucun test n'a été supprimé ni transformé en SKIP ; aucun moteur souverain modifié.

| Famille | Nombre | Cause établie | Traitement | État |
|---|---|---|---|---|
| G4C | 1 | La liaison POST exige que le contrat de test du PRE soit celui de l'enveloppe et de la liaison ; la fixture de novembre 2026 portait « synthetic ». | Fixture : le contrat de test du PRE est reporté dans l'enveloppe et la liaison. Assertions inchangées. | **Fermé** (9/9) |
| G4E / G4H / G4I | 14 | Les fixtures simulent PRE, ticket, WAL par des doubles ; la réservation C2 du 13/12 exige un PRE canonique authentique et un ticket émis par la fonction souveraine. Impossible sans fabriquer un ticket. | Tests d'origine **conservés tels quels** (toujours en échec dans le monde simulé). Les mêmes fautes sont rejouées au même endroit dans le monde réel S34 : `test_g4o_on_s34_world.py` (14 tests, 14 verts). | **Requalifié** (14/14 en monde réel) |
| Article 11 | 4 | `ARTICLE11_NATIVE_BRODY_CLAIM_ENGINE_MISSING` : le moteur de claims Brody du dossier `10_S19_F10_CLOSURE_COMPLEMENT/QUARANTAINE` n'était pas dans le candidat. | Dossier versé (755 fichiers, 11 Mo). Aucune disposition modifiée. | **Fermé** |
| Dispositions S30 | 1 | Même dépendance. | Même traitement. | **Fermé** |
| Décisions constituantes | 1 | Le test codait une expiration en dur au 20/12/2026 (`CONSTITUENT_POLICY_AUTHENTICATION_STALE` depuis cette date). | Expiration relative à l'horloge du test (+30 jours). Aucune règle de vérification changée. | **Fermé** (7/7) |
| Playwright | 1 | Chromium déjà installé ; l'isolation de `LOCALAPPDATA` le masquait. | Jonction vers le dossier des navigateurs dans `p1 qualification verifier`. | **Fermé** |
| Divergences de version du binder | 3 | Le replay durci exige un PRE authentifié (HMAC) cohérent avec son enveloppe canonique ; la fixture écrivait un PRE à la main, avec une enveloppe factice. | Fixture reconstruite : enveloppe RÉELLE du pipeline natif (`dataclasses.asdict(decision)`), identité de politique par la fonction native, authentifiant natif sous clé de laboratoire en mémoire. **1 fermé** (`test_simulated_binder_policy_drift_is_conflicting`) ; la reconstruction du binder passe maintenant (`RECONSTRUCTED_MATCH`, `VERIFIED`). | **1 fermé, 2 ouverts** : voir la limite ci-dessous |
| Précondition du Fondateur | 1 | Relit votre enregistrement PRE et votre clé K1. | Commande préparée (`P1_FOUNDER_REPLAY_COMMANDS.md`). | **À rejouer par le Fondateur** |

Écart reconnu (G4E/G4H/G4I) : dans le monde réel, une faute POST après mutation appelle bien le rollback (une fois), mais le rollback natif **refuse sans décision POST valide** (`ROLLBACK_REFUSED_POST_DECISION_INVALID`) ; l'issue est donc la quarantaine fermée, pas la restauration que supposait le double. Cette règle est affirmée par `test_c2_pilot.py` lui-même. Les tests portés vérifient ce que le natif garantit : un seul appel au rollback, jamais d'éligibilité à la revue de commit, autorité KX108_ONLY, quarantaine si non restauré, observation G4I sans aucune autorité.

## Rapprochement individuel des 14 tests G4E/G4H/G4I (original ↔ équivalent en monde réel)
Fichier des équivalents : `05_TRANSACTIONS/D6_D7_CONVERGENCE/CONSOLIDATED_QUALIFICATION_20261223/D7_CONSOLIDATED/test_g4o_on_s34_world.py`. Faute injectée et lieu d'injection identiques ; seul change le monde (PRE, ticket, WAL réels au lieu de doubles).

| Test d'origine | Équivalent réel | Assertions conservées | Assertion modifiée (justification) |
|---|---|---|---|
| G4E receipt_builder_exception | test_receipt_builder_exception_routes_rollback | raison `SEALED_APPLY_RECEIPT_SEAL_FAILED:EXCEPTION:RuntimeError`, 1 mutation, 1 appel rollback, non éligible, KX108_ONLY | issue : « restauré » → « restauré OU quarantaine refusée par le rollback natif » |
| G4E receipt_store_exception | …receipt_store_exception… | idem (`OSError`) | idem |
| G4E translation_exception | …translation_exception… | `POST_EVIDENCE_TRANSLATION_FAILED:RuntimeError` | idem |
| G4E translation_incomplete_result | …translation_incomplete_result… | `POST_EVIDENCE_TRANSLATION_FAILED` | idem |
| G4E post_kernel_exception | …post_kernel_exception… | `KX108_POST_STORE_OR_VERIFY_FAILED:RuntimeError` | idem |
| G4E post_missing_record_id | …post_missing_record_id… | `KX108_POST_STORE_OR_VERIFY_FAILED` | idem |
| G4E disposition_exception | …disposition_exception… | `KX108_POST_DISPOSITION_None`, trigger `POST_EVIDENCE_UNAVAILABLE`, pas de `kx108_post_decision_record_id` | idem |
| G4E disposition_malformed_return | …disposition_malformed_return… | trigger `POST_EVIDENCE_UNAVAILABLE` | idem |
| G4E rollback_exception_quarantines | …rollback_exception_quarantines… | **intégralement** (quarantaine, cible non vérifiée, non éligible, `ROLLBACK_EXCEPTION:RuntimeError`, KX108_ONLY) | aucune |
| G4E rollback_invalid_result | …rollback_invalid_result… | **intégralement** | aucune |
| G4H intent_stored_before_first_write | test_g4h_intent_is_stored_and_reloaded_before_first_write | intention rechargée `UNRESOLVED_INTENT`, `release_authorized` faux **avant** la première écriture, 1 intention | issue d'après-faute (même relâchement) |
| G4H replay_identical_intent_denied | test_g4h_replay_of_identical_intent_… | seconde invocation rejetée sans mutation, 1 mutation, 1 rollback | la raison exacte `G4H_WAL_PREWRITE_HOLD:STORE_NOT_NEW` n'est plus affirmée (le monde réel refuse plus tôt, la cible n'étant pas restaurée) |
| G4H without_opt_in_keeps_no_wal | test_g4h_without_opt_in_keeps_no_wal | aucun dossier WAL créé | issue d'après-faute |
| G4I g4h_synthetic_rollback_reported | test_g4i_outcome_reports_are_observation_only | HOLD et aucune autorité (7 drapeaux faux), rapport enregistré non attesté | le rapport ROLLBACK, incohérent avec les octets observés, est **refusé** (`G4I_REPORT_INCONSISTENT_WITH_OBSERVATION`) ; le rapport cohérent QUARANTINE est enregistré |

**Aucune garantie de sécurité affaiblie** : le relâchement porte uniquement sur la présence de la restauration. Le natif est plus strict que le double (le rollback refuse sans décision POST valide ; la cible reste en quarantaine, jamais éligible à la revue de commit). Deux assertions ne sont plus affirmées à l'identique (raison STORE_NOT_NEW ; scénario G4I de rapport ROLLBACK) : elles restent couvertes par les tests d'origine, conservés tels quels.

## Profils d'environnement reproductibles
| Profil | Environnement | Commande | Résultat du 23/12 |
|---|---|---|---|
| A — suite principale | `LOCALAPPDATA`/`APPDATA` vides, clé K1 absente, dépôt Git de laboratoire | `python -m pytest tests -p no:cacheprovider` (depuis `assembly/g1_g2_runtime_v1`) | 1538 réussis, 20 échecs, 124 SKIP |
| B — navigateur | profil A + jonction `LOCALAPPDATA\ms-playwright` vers le Chromium installé | `qualification verifier` (jonction créée pour ce seul test) | `test_windows_ui_dom_adapter_v1` 1/1 |
| C — WSL | profil A, test isolé (sans charge) | `pytest tests/integration/test_ir_native_formation_laws_v1.py -k wsl_gtk4_atspi` | 1/1 |
| D — S34 consolidé | dossier jetable, `audit/` vierge, packs consolidés | `obsidia_p1_cli_v1.py rejeu-consolide` | D7 30, D5 63, D6 16, G4O réel 14 |
Couverture cumulée dédupliquée (1682 identifiants) : réussis A 1538 + B 1 + C 1 = **1540** ; SKIP officiels **124** ; échecs restants **18** = 14 G4E/G4H/G4I d'origine (requalifiés en D) + 3 binder + 1 précondition Fondateur. Les 11 SKIP « profil non préparé » sont résolus.

## Binder : décision du Fondateur du 23/12/2026 — contrat natif ACTUEL conservé
Les deux tests historiques (`test_real_binder_reconstructs_but_policy_coverage_stays_limited`, `test_real_r8_complete_fixture_with_binder_limits_stays_on_hold`) sont **conservés inchangés** ; ils échouent toujours, et cet échec reste distingué des qualifications complémentaires. Aucune condition d'autorisation PRE, aucun moteur n'a été modifié.

Différence de contrat (preuve originale préservée) : à l'époque G4O, un reçu de succès pouvait s'appuyer sur un PRE reconstructible. Sous le contrat actuel, **reconstructible ⇒ PRE sans mesures C132 ⇒ HOLD/RULELESS_VOTE_CANNOT_AUTHORIZE** ; un **PRE ALLOW exige des mesures C132 indépendantes**, et le replay déclare alors `INLINE_STATUS_ONLY` (jamais de reconstruction prétendue).

Qualifications complémentaires (elles ne retournent pas un test positif en négatif : elles qualifient le même reçu synthétique et la liaison selon chacune des deux préconditions) :
| Précondition actuelle | Test complémentaire | Ce qui est établi |
|---|---|---|
| PRE reconstructible, sans mesures C132 suffisantes | `tests/integration/test_p1_binder_current_contract_v1.py::test_reconstructible_pre_without_c132_measurements_is_hold_and_receipt_is_pre_dispatch_failure` | PRE authentique `HOLD/RULELESS` ; binder `RECONSTRUCTED_MATCH`, replay `VERIFIED`, politique `MATCH` ; le reçu « succès » est classé `PRE_DISPATCH_FAILURE`, non autorisant |
| PRE portant des mesures C132 | `…::test_pre_with_c132_measurements_declares_binder_reconstruction_not_available` | le replay ne revendique pas de reconstruction (`≠ RECONSTRUCTED_MATCH`, `≠ VERIFIED`) |
| PRE authentique de laboratoire AVEC mesures C132 indépendantes (monde S34) | `test_g4o_on_s34_world.py::test_authentic_pre_with_c132_measurements_binds_receipt_and_makes_binder_reconstruction_unavailable` | PRE `ALLOW` authentique, mesures présentes, reçu scellé et preuve de rollback liés au hash EXACT du PRE, reconstruction du binder non disponible par contrat |

## Distinction des garanties (B)
- **Restauration effective** : démontrée par `test_effective_restoration_is_distinct_from_quarantine` (contrat de test en échec ⇒ décision POST valide ⇒ rollback accepté ⇒ octets d'origine rétablis, statut ROLLED_BACK) et par les tests D6/D7 de reprise WAL (`K1_WAL_RECOVERED`).
- **Quarantaine** : issue fermée quand le rollback natif refuse (sans décision POST valide) ; ne prouve jamais une restauration ; jamais éligible à la revue de commit.
- **Refus de commit** : `commit_review_eligible = false` vérifié dans chaque scénario de faute.
- **ROLLBACK (rapport G4I)** : un rapport « ROLLBACK » incohérent avec les octets observés est refusé ; seul le rapport cohérent (QUARANTINE) est enregistré, toujours HOLD.
- **STORE_NOT_NEW** : démontré au niveau de la publication exclusive par `test_store_not_new_is_denied_before_a_second_write` (une intention publiée ne se republie pas) ; la raison exacte dans le chemin complet d'application reste couverte par le test d'origine, qui est conservé.
