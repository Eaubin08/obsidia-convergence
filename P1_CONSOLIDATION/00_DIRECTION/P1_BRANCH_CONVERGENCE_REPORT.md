# P1 — Rapport de convergence des branches (22/12/2026)

Dépôt canonique : `obsidia-convergence`. Constats établis avec Git sur les références locales (aucune action sur GitHub). Sauvegarde préalable : `C:\Users\User\ObsidiaP1Backups\consolidation_20261222\` (fichier Git de toutes les références, patchs et fichiers non suivis des 3 worktrees modifiés, empreintes SHA-256).

## 1. Références observées au démarrage
- `main` local `74cc2a4` ; `origin/main` `8215e4d` : **3 commits de documents absents de la branche produit** (définition de la gouvernance du Produit 1, frontière canonique de traduction vers KX108, périmètre fonctionnel et commercial du 09/12). `origin/main` ne contient que 8 fichiers de documents ; `main` local est 3 commits derrière.
- `p1-product-engineering` `1da4fd2` (contient build10, build11, console-v1 ; 42 commits de réunification globale, Atelier, chat, Convergence, corpus : hors périmètre P1, **conservés dans leur référence**).
- Worktrees avec modifications non commitées : `obsidia-convergence` (11), `obsidia-convergence-p1-build-repair` (532 : 43 suivis modifiés, 489 non suivis), `obsidia-ir-tinygrad-reverse` (20). Rien n'a été touché ; tout est sauvegardé.

## 2. Topologie
build10 ⊂ build11 ⊂ product-engineering ; console-v1 ⊂ product-engineering ; console-v1 et build11 divergent (17 / 8 commits propres). La chaîne `origin/build/g1-g2…g4o` (29 commits du 19/11, 86 fichiers absents de la référence produit : journal d'intention C2, fermeture KX108 PRE/POST, POST signé, identités machine RSA, amorçage administrateur fondateur) et les branches `origin/docs/*doctrine*` (2 × 4 commits) **n'étaient sur aucune branche produit**.

## 3. Candidat de consolidation (tag `p1-consolidation-candidate-20261222`, aucune branche, `main` non modifié)
Construit dans un worktree détaché temporaire : `origin/main` → fusion de la livraison P1 `44d073c` (sans conflit) → sélection de 8 commits P1 postérieurs (approbations du Fondateur au terminal, aide de page, lecture des mails auto-envoyés, lecture GitHub, remplacement du jeton, CLI `p1_capacites`) → fusion G1-G2 à G4O → fusion des deux branches de doctrine. Résultat : 178 commits d'avance, 0 de retard sur `main` local, donc **avance rapide possible**.

### Résolution des conflits G4O (fondée sur l'historique, sans modifier KX108, Sigma ni Obsidure)
| Fichier | Résolution | Preuve |
|---|---|---|
| CLI de gouvernance, rejeu des reçus, rejeu des décisions, réconciliation, 2 tests | version P1 (réparée les 24-25/11) | commits `c21203a`, `9380033`, `5be091d` ; la CLI P1 a 3 commandes de plus (`os4-evaluate`, `os4-registry-evaluate`, `r8-inspect`) |
| `sigma/protocols.py` | version P1 | les deux côtés font la même importation différée ; seule la fin de ligne diffère |
| `obsidia_governance_runtime_v1.py` | union (méthodes et imports des deux côtés, 2 doublons identiques retirés) | G4O apporte 11 façades `inspect_*` de lecture seule, P1 apporte `inspect_r8_receipt` et la jonction R9/R12 |
| `governed_apply`, `decision_store`, `post_execution_disposition` | union puis **rétablissement de P1 pour `decision_store` et `post_execution_disposition`** | le garde `test_all_existing_k1_function_bodies_unchanged_except_phase_dispatch` échoue avec l'union (docstring) et passe (20/20) avec la version P1 : KX108 reste strictement inchangé |

## 4. Résultats des tests du noyau (copie isolée, clé du fondateur isolée)
| | réussis | échecs+erreurs |
|---|---|---|
| livraison `44d073c` | 578 | 130 |
| candidat | 880 | 133 |
Le candidat apporte **+302 tests réussis** ; 3 nouveaux échecs, tous classés DIVERGENCE_DE_VERSION (tests G4O du 19/11 écrits avant le durcissement des consommateurs de rejeu du 25/11 ; 2 sur 3 repassent avec les scripts d'origine). Détail : `P1_REGRESSION_CLOSURE_MATRIX.json`. Aucun échec n'a été converti en SKIP.

## 5. Découverte majeure : réparations NON COMMITÉES (13/12)
Les 130 échecs de base se concentrent sur les familles K1 (`k1_governed_singlewrite`, `kx108_post_pre_binding`, `governed_content_apply`, `ticket_decision_binding`, `pre_action_binding_positive`) et sur `sigma_rule_measurements_candidate` (méthode `GuardX108.validate_candidate_rule_measurements`). La méthode n'existe dans aucune référence Git : **elle n'est que dans le worktree `obsidia-convergence-p1-build-repair`, modifiée le 13/12/2026, jamais commitée**.
Essai de superposition (copie jetable) des fichiers non commités de ce worktree sur le candidat : `sigma_rule_measurements_candidate` 5/5 réussis ; `kx108_post_pre_binding` 11 réussis ; `governed_content_apply` 8 réussis ; `ticket_decision_binding` 7 réussis ; les tests qui ne passaient pas se **SAUTENT avec une raison explicite écrite dans leurs sources** (« la fiche PRE authentique est HOLD / RULELESS_VOTE_CANNOT_AUTHORIZE et n'a pas de mesures C132 indépendantes ») : mesure indépendante absente et refus légitime, pas un défaut de moteur.
Application en 3 voies du correctif de ce worktree sur le candidat : propre pour 29 fichiers, **conflit sur 2 fichiers** (`scripts/obsidia_governed_apply_v0.py`, `proofs/audit_merkle_readonly_4a1.py`) car ils recoupent le travail WAL de G4O. Cette étape n'est PAS appliquée au candidat : elle exige une revue du Fondateur (elle touche des fichiers KX108).

## 6. Branches non reprises
`codex1/persistent-structural-learning-20261216` (1 commit) et `codex2/generic-law-acquisition-persistent-learning-20261216` (2 commits) : apprentissage / acquisition de lois génériques, appartenance non établie par les sources (UNRESOLVED). Rien n'est jeté : leurs références restent.

## 7. CLI existante à réunifier (pas de troisième CLI)
`scripts/obsidia_p1_admin_cli_v1.py` (CLI administrative P1 de build11), `obsidia_governance_cli_v1.py` (CLI native), `apps/p1_governance_console/cli/obsidia_p1.py` (via serveur) et `cli/p1_capacites.py` (qualification, 1da4fd2) : à réunir derrière un point d'entrée unique avant toute nouvelle CLI.

## 8. Étape 2 — réparations du 13/12 intégrées (candidat C, commit 1110940)
Inventaire : `P1_BUILD_REPAIR_WORKTREE_INVENTORY.json`. Sur les 533 entrées du worktree, 774 chemins développés hors preuves/temporaires : 106 identiques au candidat, **31 différents (corrections historiques)**, 635 absents (dont 233 pièces de clôture S19/F10, 80 transactions, 52+13 outils du modèle d'application, 51 tests, 28 clôture technique S22…).
Récupérés : les 31 corrections ; les 5 modules de fermeture exigés par ces fichiers (`governed_write_capability_v1`, `governed_writer_v1`, `ecom_attestation`, `product_translator_v1`, `ir_l2_v1`) ; 12 tests de gouvernance et 8 fixtures. Exclu et documenté : un test qui importe un module Brody.
**Conflits restants — résolus sans réécrire le moteur :**
- `proofs/audit_merkle_readonly_4a1.py` : la fonction de preuve d'inclusion existait déjà dans build11 ; seule la docstring différait → version du candidat.
- `scripts/obsidia_governed_apply_v0.py` : les deux hunks en conflit étaient des versions plus anciennes de code que le candidat a durci le 25/11 (capture d'exception, classification de rollback D2) → version du candidat conservée ; **les ajouts du 13/12 (`_reserve_c2_shared_pre`) et le WAL G4H sont tous les deux présents, aux deux sites d'écriture, dans l'ordre WAL puis réservation C2.**
**Comparaison (copies isolées, clé fondatrice isolée) :** A candidat cb1769b : 881 réussis / 58 échecs / 75 erreurs. B version du 13/12 : 1178 réussis / 54 échecs / 135 SKIP. C : **979 réussis / 22 échecs / 0 erreur / 124 SKIP** (les SKIP viennent des sources originales). C supprime 129 échecs ou erreurs de A.
**Conséquence documentée du conflit de garanties :** 19 échecs propres à C. Le chemin d'écriture du 13/12 consomme un ticket souverain issu d'une fiche PRE authentique ; les tests G4O (G4E exceptions post-mutation, G4H prewrite WAL, G4I, G4C) exercent ce chemin avec des fiches PRE synthétiques et sont refusés (`C2_SHARED_RESERVATION_REFUSED`). Une clé de test jetable ne change rien. Les garanties WAL de G4O restent dans le code ; ce sont leurs tests synthétiques qui ne peuvent plus s'exécuter sur ce chemin. Le worktree du 13/12 saute précisément ces exercices (raison écrite dans ses sources). Rien n'a été converti en SKIP ici ; une mise à jour de ces tests relève d'une décision du Fondateur.
