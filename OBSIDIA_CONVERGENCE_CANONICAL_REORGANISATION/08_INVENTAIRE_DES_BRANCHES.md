# 08 — Inventaire des branches

**Toutes les branches et étiquettes, du poste comme de GitHub, sont contenues dans la branche de réunion.** Envoyer cette seule branche suffit donc à sauvegarder tous leurs commits. Les noms de branches et les étiquettes restent des repères à envoyer en plus.

## Lignées

| Lignée | Origine | Dernier commit | Sur GitHub |
|---|---|---|---|
| Rails G1 à G4O | Runtime du 18/11 | `e247621` | Oui |
| Doctrine et `origin/main` | Dépôt public | `8215e4d` | Oui |
| BUILD natifs 10 et 11 | `repair/p1-governed-build-convergence` | `36cec33` | Oui |
| Codex 1, Codex 2 | Campagnes du 16/12 | `be9a9ba`, `ad9df68` | Oui |
| Ingénierie produit | `p1-product-engineering` | `1da4fd2` | Partiellement, jusqu'à `8a2ca09` |
| Socle consolidé P1 | Étiquettes du 22 au 24/12 | `9c102f2` | **Non** |
| Interface UI-R02 à UI-R08 | `p1-product-engineering` | `8b6c358` | **Non** |
| Réunion | R08 et socle | Voir 12 | **Non** |

## Divergence résolue

Le socle et l'interface partaient d'un tronc commun et avançaient séparément. Leur réunion a produit 13 conflits. Règle suivie : version R08 pour l'interface, version du socle pour la ligne de commande et ses référentiels. Aucune responsabilité contradictoire n'a été fusionnée.

La branche locale `main` est passée de `1347b0d` à `9c102f2` le 28/12 à 02 h 42, hors de cette mission. Elle n'a pas été touchée ici.

## Modifications non enregistrées ailleurs

| Espace de travail | Constat | Suite |
|---|---|---|
| `obsidia-convergence-p1-build-repair` | 662 fichiers absents de Git | 634 repris, 28 motivés |
| `obsidia-ir-tinygrad-reverse` | 20 fichiers `.sha256` | Laissés : simples empreintes |
| `obsidia-ui-r03-rust` | 1 outil de mesure modifié (`bench/outils.py`) | Laissé, voir 13 |
| `OBSIDIA_CONSOLIDATION_P1_TMP` | 11 fichiers de travail | Laissés |
| `obsidia-convergence` | 11 fichiers déjà présents dans Git | Rien à faire |

## Liste complète

Régénérable avec `outils/inventorier_branches.py`.

| Branche ou étiquette | Commit | Date | Où | Sur GitHub | Contenue dans la réunion | Objet |
|---|---|---|---|---|---|---|
| `p1-achevement-fonctionnel-20261224` | `3fc0a88` |  | étiquette | NON | oui | Achèvement fonctionnel P1 : raccordements C19/C20/C16/F6, inventaire API, référence des zo |
| `p1-canonical-final-20261223` | `2fe5fb0` |  | étiquette | NON | oui | Base P1 canonique consolidée (clôture définitive) : missions et reprise natives, résolveur |
| `p1-cloture-socle-natif-20261224` | `f686779` |  | étiquette | NON | oui | Clôture du socle natif et transmission produit. Non promu. |
| `p1-coherence-canonique-20261224` | `3fb3dcc` |  | étiquette | NON | oui | Cohérence canonique : demo --pause corrigé, étapes EXÉCUTÉ/CONSULTÉ, matrices synchronisée |
| `p1-consolidation-candidate-20261222` | `41dca21` |  | étiquette | NON | oui | Candidat de consolidation P1 (22/12/2026) : origin/main + livraison P1 44d073c + acquis P1 |
| `p1-consolidation-candidate-20261222-final` | `a0fd270` |  | étiquette | NON | oui | Candidat final de consolidation P1 (reçu + manifeste). Non publié, main non modifié. |
| `p1-consolidation-candidate-20261222-final2` | `b3347dd` |  | étiquette | NON | oui | Candidat final 2 : codex1/codex2 intégrés, tests P1 récupérés, rejeu S34, démonstration 34 |
| `p1-consolidation-candidate-20261222-final3` | `37f5d4c` |  | étiquette | NON | oui | Candidat final 3 : fermeture des qualifications historiques S32/S34 (rejeu, matrices, inde |
| `p1-consolidation-candidate-20261222b` | `cb1769b` |  | étiquette | NON | oui | Candidat de consolidation P1 + rapport de convergence (22/12/2026). Non publié, main non m |
| `p1-consolidation-candidate-20261222c` | `be445db` |  | étiquette | NON | oui | Candidat C : candidat + réparations historiques du 13/12 récupérées (979 réussis, 22 échec |
| `p1-consolidation-candidate-20261222d` | `3c28bca` |  | étiquette | NON | oui | Candidat D : C + point d'entrée CLI unique + démonstration P1 + registre. Non publié, main |
| `p1-consolidation-candidate-20261223` | `9e603e3` |  | étiquette | NON | oui | Candidat P1 du 23/12 : requalification S34 sur runtime consolidé, 1538 réussis/20 échecs/1 |
| `p1-consolidation-final-20261223` | `56d175e` |  | étiquette | NON | oui | Candidat final P1 : requalification S34 sur runtime consolidé, zone fonctions (F3/F7/F10,  |
| `p1-f9-final-20261223` | `eec1f40` |  | étiquette | NON | oui | Dernière passe fonctionnelle : F9 projets de construction (contrat BUILD09 + Obsidure nati |
| `p1-functional-completion-20261223` | `50dd948` |  | étiquette | NON | oui | Achèvement fonctionnel post-promotion (F6 versionnement, C26 vérificateur, K1 fondateur, p |
| `p1-operationnel-01-20261224` | `9c102f2` |  | étiquette | NON | oui | P1-OPERATIONAL-01. Non promu. |
| `p1-skips-closed-20261224` | `163c82d` |  | étiquette | NON | oui | 124 SKIP clos par qualification de remplacement en laboratoire (matrice V3, pack S35 conso |
| `p1-transmission-exploitation-20261224` | `1347b0d` |  | étiquette | NON | oui | Passage à l'exploitation : transmission interface, décisions, qualification finale préparé |
| `backup/obsidure-fixe-sources-20261124` | `bbf2074` | 2026-11-14 | GitHub | oui | oui | Initialize public Obsidia convergence workspace |
| `build/g1-g2-contract-merge-v0` | `fc61839` | 2026-11-18 | GitHub + poste | oui | oui | Import portable K1 V5 governance runtime sources (G1+G2) |
| `build/g1-g2-obsidure-boundary-v1` | `25a9682` | 2026-11-18 | GitHub + poste | oui | oui | Add read-only Obsidure C2 PRE admission to unified governance runtime |
| `build/g1-g2-runtime-v1` | `0ad19f3` | 2026-11-18 | poste | oui | oui | Inspect canonical Obsidure effects read-only and freeze CREATE UPDATE gap |
| `build/g1-g2-runtime-v1` | `46b4a31` | 2026-11-18 | GitHub | oui | oui | Document verified Obsidure effects and fix Windows PowerShell export |
| `integration/g1-g2` | `823c9d4` | 2026-11-18 | poste | oui | oui | Import PC fixe G1+G2 governance variants and related tests |
| `integration/g1-g2` | `6336b40` | 2026-11-18 | GitHub | oui | oui | docs: publier plan directeur Obsidia V3 avec schémas et tableaux |
| `backup/obsidure-portable-20261124` | `6e3cca0` | 2026-11-19 | GitHub + poste | oui | oui | Integrate Obsidure F7 R10 repair candidate intake as read-only governance rail |
| `build/g1-g2-c278-live-producer-source-intake-v1` | `1029593` | 2026-11-19 | GitHub | oui | oui | Profile live portable C278 producer AST before any signed test provenance claim |
| `build/g1-g2-c278-r9-r12-sandbox-observation-v1` | `85cd5cf` | 2026-11-19 | GitHub | oui | oui | Recheck canonical C278 and observed Obsidure sandbox bytes before R9/R12; keep provenance  |
| `build/g1-g2-c278-signed-receipt-contract-v1` | `9b5b7cb` | 2026-11-19 | GitHub | oui | oui | Add bounded C278 detached receipt verifier; keep Obsidure origin and G1/G2 release on HOLD |
| `build/g1-g2-obsidure-per-machine-identity-v1` | `47cba57` | 2026-11-19 | GitHub | oui | oui | Clarify portable validation and isolated development provenance |
| `build/g1-g2-obsidure-per-machine-rsa-verify-v1` | `339ccbe` | 2026-11-19 | GitHub | oui | oui | Add read-only per-machine RSA C278 receipt verification without release authority |
| `build/g1-g2-obsidure-r10-intake-v1` | `6e3cca0` | 2026-11-19 | GitHub + poste | oui | oui | Integrate Obsidure F7 R10 repair candidate intake as read-only governance rail |
| `build/g1-g2-obsidure-r12-r8-readonly-v1` | `4848347` | 2026-11-19 | GitHub | oui | oui | Assemble canonical R8 historical replay into Obsidure R12 read-only governance rail |
| `build/g1-g2-obsidure-windows-python-rsa-interop-v1` | `a95beb8` | 2026-11-19 | GitHub | oui | oui | Verify existing Windows Obsidure RSA key interoperability with Python without C278 provena |
| `build/g1-g2-portable-one-pass-v1` | `d0579f7` | 2026-11-19 | GitHub | oui | oui | Make portable one-pass cryptography preflight robust on Windows PowerShell 5.1 |
| `build/g1-g2-r12-r8-apply-patch-binder-v1` | `a3c5ac3` | 2026-11-19 | GitHub | oui | oui | Prove R8 V2_APPLY_PATCH Binder replay with bounded R12 evidence-only gate |
| `build/g1-g2-r12-r8-binder-limits-v1` | `903c1ff` | 2026-11-19 | GitHub | oui | oui | Prove R8 Binder limits with canonical synthetic receipts; keep R12 on HOLD |
| `build/g1-g2-r9-r12-prepare-provenance-v1` | `2fb8c35` | 2026-11-19 | GitHub | oui | oui | Validate R9 canonical PREPARE provenance without authority escalation into R12 |
| `build/g3-governance-operator-readonly-v1` | `efca7cb` | 2026-11-19 | GitHub | oui | oui | G3: add one-runtime readonly governance operator adapter and Sigma static registry boundar |
| `build/g4-kx108-pre-post-c2-readonly-v1` | `3265f9b` | 2026-11-19 | GitHub | oui | oui | G4: inspect canonical K1 PRE HMAC, POST binding and C2 links without write authority |
| `build/g4b-c2-actual-receipts-readonly-v1` | `470ceff` | 2026-11-19 | GitHub | oui | oui | G4B: verify canonical C2 receipt bytes and exact PRE/POST links without release authority |
| `build/g4c-k1-hmac-consumer-closure-v1` | `cf20d83` | 2026-11-19 | GitHub | oui | oui | G4C: require K1 HMAC at PRE/POST C2 consumers; sign canonical POST and preserve read-only  |
| `build/g4d-c2-signed-post-readonly-v1` | `05a55fb` | 2026-11-19 | GitHub | oui | oui | G4D: join canonical K1 signed POST with C2 sealed receipts in the unified read-only runtim |
| `build/g4e-c2-post-mutation-exception-closure-v1` | `30e9bb2` | 2026-11-19 | GitHub | oui | oui | G4E: route post-mutation C2 exceptions through D2 and quarantine unknown rollback |
| `build/g4f-c2-crash-window-readonly-v1` | `3b5de9c` | 2026-11-19 | GitHub | oui | oui | G4F: inspect C2 crash window read-only from K1 signed PRE and sealed preimage |
| `build/g4g-c2-write-intent-wal-contract-v1` | `7a5ca40` | 2026-11-19 | GitHub | oui | oui | G4G: prototype append-only C2 intent WAL with process-exit persistence tests; keep writer  |
| `build/g4h-c2-prewrite-intent-optin-v1` | `a20a6e2` | 2026-11-19 | GitHub | oui | oui | G4H: fail-closed opt-in C2 WAL prewrite boundary with synthetic regression; release HOLD |
| `build/g4i-c2-wal-outcome-observation-v1` | `264cd34` | 2026-11-19 | GitHub | oui | oui | G4I: observe and report immutable C2 WAL outcomes without producer attestation or release  |
| `build/g4j-c2-wal-per-machine-rsa-v1` | `b478fbc` | 2026-11-19 | GitHub | oui | oui | G4J: verify per-machine RSA signatures over immutable C2 WAL observations; no producer att |
| `build/g4k-c2-synthetic-runner-trace-v1` | `8ce6804` | 2026-11-19 | GitHub | oui | oui | G4K: bind isolated synthetic subprocess trace to signed C2 WAL; retain producer provenance |
| `build/g4l-c2-local-nonce-ledger-v1` | `62a70cc` | 2026-11-19 | GitHub | oui | oui | G4L: reserve synthetic signed C2 nonce exclusively across processes; keep local ledger unt |
| `build/g4m-obsidure-machine-role-proposal-v1` | `1d7a9d3` | 2026-11-19 | GitHub | oui | oui | G4M: bind per-machine Obsidure role proposals to signed synthetic WAL, without approval or |
| `build/g4n-founder-team-admin-bootstrap-v1` | `bff7d7b` | 2026-11-19 | GitHub | oui | oui | G4N: prepare founder-only Obsidure enrollment administration and founder-signed team propo |
| `build/g4o-founder-admin-enroll-prep-v1` | `e247621` | 2026-11-19 | GitHub | oui | oui | G4O: prepare explicit separate founder RSA enrollment and compare public-key material, no  |
| `backup/obsidure-portable-sources-20261124` | `52d80e5` | 2026-11-24 | GitHub + poste | oui | oui | backup(obsidure): preserve C278 machine identity and receipt sources |
| `backup/os4-portable-sources-20261124` | `b54b766` | 2026-11-24 | GitHub + poste | oui | oui | backup(os4): preserve portable registry adapters sigma bridge and tests |
| `backup/p1-governance-assembly-20261124` | `e78e7dd` | 2026-11-24 | GitHub + poste | oui | oui | fix(p1): clean canonical receipt replay whitespace |
| `backup/sigma-portable-sources-20261124` | `5fc7194` | 2026-11-24 | GitHub + poste | oui | oui | backup(sigma): preserve portable contracts guards packets and tests |
| `backup/p1-hma-revocation-20261124` | `064c3e8` | 2026-11-25 | GitHub + poste | oui | oui | fix(p1): align HMA portability and fail-closed Stage 7 with isolated Sigma imports |
| `repair/p1-kx108-builder-quarantine` | `064c3e8` | 2026-11-25 | poste | oui | oui | fix(p1): align HMA portability and fail-closed Stage 7 with isolated Sigma imports |
| `repair/p1-pre-update-20261202` | `064c3e8` | 2026-11-25 | poste | oui | oui | fix(p1): align HMA portability and fail-closed Stage 7 with isolated Sigma imports |
| `docs/kx108-foundational-governance-doctrine` | `eb8894e` | 2026-11-26 | GitHub | oui | oui | docs(governance): surface KX108 doctrine on project entrypoint |
| `docs/obsidia-governance-founder-doctrine-v1` | `77fbbca` | 2026-11-28 | GitHub | oui | oui | docs: publier doctrine de cybersécurité structurelle V3 et schémas Mermaid |
| `main` | `8215e4d` | 2026-12-09 | GitHub | oui | oui | docs(P1): preserve detailed functional and commercial scope with diagrams |
| `codex1/persistent-structural-learning-20261216` | `be9a9ba` | 2026-12-16 | GitHub + poste | oui | oui | Codex1: persist structural learning and industrial convergence |
| `codex2/generic-law-acquisition-persistent-learning-20261216` | `ad9df68` | 2026-12-16 | GitHub + poste | oui | oui | Codex2: include session artifacts via LFS |
| `p1-governance-console-v1` | `d9fa012` | 2026-12-16 | GitHub | oui | oui | feat(p1): deliver V15 Real Connectivity (real MCP client, real HTTP/OpenAPI client, 55 SVG |
| `p1-native-build10` | `f224592` | 2026-12-16 | GitHub + poste | oui | oui | feat(p1): publish native BUILD10 constitutional convergence |
| `p1-native-build11` | `36cec33` | 2026-12-16 | GitHub + poste | oui | oui | docs(p1): record BUILD11 publication verification |
| `p1-product-engineering` | `8a2ca09` | 2026-12-16 | GitHub | oui | oui | fix(p1): repair Gmail OAuth configuration save flow |
| `repair/p1-governed-build-convergence` | `d9fa012` | 2026-12-16 | poste | oui | oui | feat(p1): deliver V15 Real Connectivity (real MCP client, real HTTP/OpenAPI client, 55 SVG |
| `p1-product-engineering` | `1da4fd2` | 2026-12-22 | poste | NON | oui | P1 : activation en terminal des 27 fonctions (liste, fiche, verifier) sans serveur ; tests |
| `ui-r02-extended` | `a95f84e` | 2026-12-22 | poste | NON | oui | UI-R02 : compteurs de sessions cohérents, historique allégé, raccourcis Alt+flèches |
| `main` | `9c102f2` | 2026-12-23 | poste | NON | oui | P1-OPERATIONAL-01 : campagne longitudinale rejouable (78 étapes fictives, 3 niveaux), délé |
| `ui-r03-rust-workstation` | `ff846e1` | 2026-12-23 | poste | NON | oui | UI-R03 : calcul commun CPU/GPU, lancement sans héritage de canal, mise à jour tolérante au |
| `ui-r04-refoundation` | `37a4f3a` | 2026-12-23 | poste | NON | oui | UI-R04 : chantier visible depuis un fichier, anciens noms retrouvés par la recherche, édit |
| `ui-r05-guidage` | `2692c90` | 2026-12-23 | poste | NON | oui | UI-R05 : les états gardent leur couleur dans toutes les listes |
| `ui-r06-raccordement-p1` | `5ae3cd6` | 2026-12-23 | poste | NON | oui | UI-R06 : sauvegarde des données au nom de cette version |
| `ui-r08-build01-workspace-foundation` | `36f8462` | 2026-12-24 | poste | NON | oui | UI-R08 BUILD 01 : un terminal s'ouvre dans le dossier de son espace dès sa création |
| `ui-r08-build02-home-work-control` | `87f14fb` | 2026-12-24 | poste | NON | oui | UI-R08 BUILD 02 : accueil et pilotage des travaux |
| `ui-r08-build03-multiproject-workspace` | `4d01420` | 2026-12-24 | poste | NON | oui | UI-R08 BUILD 03 : la branche déjà lue reste affichée pendant une relecture |
| `ui-r08-build04-agents-assistants-control` | `3551b2d` | 2026-12-24 | poste | NON | oui | UI-R08 BUILD 04 : date de relevé non répétée, icône propre aux assistants |
| `ui-r08-build05-project-organisation` | `7609c6e` | 2026-12-24 | poste | NON | oui | UI-R08 BUILD 05 : un dossier inchangé n'est plus relu |
| `ui-r08-build06-bis-stabilisation` | `2f9e466` | 2026-12-24 | poste | NON | oui | UI-R08 BUILD 06 BIS : l'installateur vérifie aussi quelle instance tient le port |
| `ui-r08-build06-native-organs` | `bd3f7b3` | 2026-12-24 | poste | NON | oui | UI-R08 BUILD 06 : longs titres repliés dans les panneaux étroits |
| `ui-r08-build07-assisted-governance` | `2e30245` | 2026-12-24 | poste | NON | oui | UI-R08 BUILD 07 : raisons des reçus, proposition guidée, essai d'empreinte |
| `ui-r08-build07-bis-stabilisation` | `3cd990b` | 2026-12-26 | poste | NON | oui | UI-R08 BUILD 07 BIS : menu rendu à la base validée, Assistants rangés sous Au travail |
| `ui-r08-build08-global-convergence` | `2b22d77` | 2026-12-26 | poste | NON | oui | UI-R08 BUILD 08 : convergence native, vision et bibliothèque |
| `ui-r08-final-stabilisation` | `8b6c358` | 2026-12-26 | poste | NON | oui | UI-R08 FINAL : 502 passager corrigé, installateur sûr |
