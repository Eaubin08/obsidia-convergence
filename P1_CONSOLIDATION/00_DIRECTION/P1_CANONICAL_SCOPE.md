# P1 — Périmètre canonique (22/12/2026, à valider par le Fondateur)

Sources lues : livre blanc P1 V0.2 (extrait), PRODUCT_1_PERIMETRE_FONCTIONNEL_COMMERCIAL_2026-12-09, PRODUCT_1_CAPABILITY_MATRIX (état du 14/12), CAPABILITY_MATURITY_MATRIX.csv (27 fonctions, état du 17/12), CONSTITUTION_IMPLEMENTATION_MATRIX, PLAN_DIRECTEUR_P1, constitution V0.3 (105 dispositions, empreinte vérifiée), reçus BUILD01–11, doctrines KX108 et fondatrice. **DOCUMENT_MAITRE P1 : introuvable** dans le dépôt, les téléchargements et les sauvegardes locales consultés ; `PRODUCT_1_GOVERNANCE_DEFINITION.md` n'est que sur `origin/main` (intégré au candidat).

## Finalité (livre blanc)
Gouverner une organisation, ses acteurs, ses ressources, ses missions, ses droits, ses responsabilités et ses actions : intention → compréhension → capacités → évaluation (Sigma, consultatif) → décision (KX108, seul décideur) → exécution ou suspension (HOLD) → preuve. Trois niveaux : (1) gouvernance universelle des infrastructures existantes — prioritaire à terminer ; (2) intelligence organisationnelle et optimisation — inclus dès le premier produit, minimal ; (3) autonomie infrastructurelle — construction initiale bornée. Cinq piliers : traducteur universel, Sigma, KX108, Obsidure, preuves et replay.

## Les 15 fonctionnalités commerciales : réconciliation du « 14 contre 15 »
La liste canonique de 15 est dans PRODUCT_1_CAPABILITY_MATRIX (intake/IR, traduction en contrats canoniques, traducteurs industriels, administration des organisations, utilisateurs/permissions, délégation et missions, workflows gouvernés, évaluation Sigma, construction/réparation Obsidure, sélection des capacités et exécuteurs, binder et permissions d'exécution, CLI et API client, attentes/refus/reprise, restitution, audit/preuves/replay). Le tableau « socle fonctionnel » du périmètre du 09/12 (§2.6) ne contient que 14 lignes parce qu'il découpe autrement (par exemple « Décision » et « Exécution » séparées, « Pilotage » en plus, pas de « traducteurs industriels » ni de « sélection des capacités »). **Aucune fonctionnalité n'est donc perdue : ce sont deux découpages ; le découpage à 15 prévaut** (la matrice le dit : « complète et prévaut »). Compteurs officiels : définitions 15/15 ; accès client effectif 1/15 ; parcours client de bout en bout 0/15.

## Classification du périmètre
| Catégorie | Éléments |
|---|---|
| P1_NATIVE | constitution et matrices ; noyau KX108 et ses rails ; Sigma consultatif ; Obsidure borné (propositions, réparation candidate) ; Company Model et BUILD01–11 ; preuves, Merkle, replay, R8 ; gouvernance fondatrice G4P/G4Q ; CLI P1 |
| P1_GOVERNANCE_DEPENDENCY | writer gouverné, réservation C2 partagée, journal d'intention WAL (G4H), mesures C132, tickets souverains |
| P1_CONNECTOR | GitHub, Gmail (lecture), Ollama, MCP/OpenAPI de la console |
| SHARED_NATIVE | traducteur universel / IR L2 (pilier P1, travaux Codex en cours), UDIP |
| OBSIDIA_GLOBAL | Brody natif, JarJar/Jarvis, World Graph, Studio, Monde, Brody World, Convergence/Atelier/chat (commits du 19–21/12), corpus |
| UNRESOLVED | branches `codex1/…` et `codex2/…` ; `apps/obsidia_api/brody_*` ; modules IR/D-Bus/LLVM du Traducteur non repris ; mémoire fractale (C16 « envisagée ») |

## Ce qui reste volontairement hors de cette consolidation
Réunification globale de Brody, Obsidure général, JarJar, World Graph ; reconstruction de l'interface ; réparation de KX108, Sigma ou Obsidure (aucun défaut intrinsèque démontré).
