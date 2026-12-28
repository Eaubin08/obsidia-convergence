# P1 — Référence des commandes CLI (22/12/2026)

> **SUPERSEDÉ le 24/12/2026 pour l'usage** par `P1_FUNCTION_REFERENCE_FR.md` / `P1_FUNCTION_REFERENCE_V1.json` (fonctions, paramètres, résultats, préconditions, erreurs, preuves, limites) et par `P1_CLI_GUIDE_FR.md`. Ce document est conservé comme historique du 22/12.

Point d'entrée unique : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py <zone> …` (alias `p1`). Il lance les CLI P1 EXISTANTES sans les copier ; il ne décide rien.

## Zones
| Zone | CLI d'origine | Rôle |
|---|---|---|
| `admin` | `scripts/obsidia_p1_admin_cli_v1.py` | fondateur, confiance, vérificateurs, Sigma, writer, build, PRE/POST, transaction, C132, règles contextuelles, constitution, create (14 zones, ~80 actions) |
| `organisation` | `obsidia_product_admin_cli_v1.py` | parcours d'administration produit en lecture seule (24 opérations) |
| `gouvernance` | `obsidia_governance_cli_v1.py` | status, sigma-domains, sigma-tooling, merkle, execute, os4-evaluate, os4-registry-evaluate, r8-inspect |
| `approbation-pre` | `scripts/obsidia_build_pre_approval_cli_v1.py` | confirmation humaine interactive d'une demande PRE (pas une signature cryptographique) |
| `produit` | `apps/p1_governance_console/cli/obsidia_p1.py` | CLI du produit ; serveur local requis |
| `qualification` | `apps/p1_governance_console/cli/p1_capacites.py` | fiches des 27 fonctions et rejeu de leurs tests |

Commandes spéciales : `zones`, `commandes [--fonction N]`, `demo [--pause]` (démonstration complète dans une copie jetable du dépôt).

## Les 15 fonctionnalités commerciales : commande, préconditions, limites, preuves

### 1. Product Intake, IR L2, adaptateurs structurels
- **Fonction native** : obsidia_product_translator_v1 (Product Intake, IR L2) + adaptateurs structurels
- **Commande** : `p1 gouvernance os4-evaluate … | p1 gouvernance os4-registry-evaluate …`
- **Paramètres** : voir `p1 gouvernance os4-evaluate --help`
- **Préconditions** : Entrée structurée ; adaptateurs allowlistés ; lecture seule
- **Résultat** : Observation IR→OS4 en lecture seule
- **Limites** : Matrice P1 (14/12) — accès client : CLI locale ; qualification : 63 tests sur 4 suites; PNG->JPEG demontre; DOCX/PDF/CSV/XLSX/Arrow vers IR; 22 adaptateurs de famille et 1176 paires image disponibles ; écart restant : Paires image autres que PNG->JPEG non qualifiees; pertes lexicales/layout declarees; formats IR par primitive non canoniques
- **Preuves** : Hash IR, traces candidates (C675)
- **Rejouée dans la démonstration du 22/12** : non

### 2. Traduction d'intentions/opérations en contrats canoniques
- **Fonction native** : obsidia_product_translator_v1 / OS4 readonly
- **Commande** : `p1 gouvernance os4-evaluate`
- **Paramètres** : contrat explicite JSON
- **Préconditions** : Contrat explicite fourni
- **Résultat** : Représentation canonique sans autorité
- **Limites** : Matrice P1 (14/12) — accès client : CLI locale ; qualification : Tests cibles; identite et references non authentifiees ; écart restant : Contrat, identite, juridiction, mandat
- **Preuves** : Empreintes de la requête et du résultat
- **Rejouée dans la démonstration du 22/12** : non

### 3. Traducteurs industriels et transformations natives
- **Fonction native** : Traducteurs industriels (moteurs introspectés)
- **Commande** : `non exposé en commande dédiée dans ce dépôt`
- **Paramètres** : —
- **Préconditions** : Moteurs locaux disponibles
- **Résultat** : —
- **Limites** : Matrice P1 (14/12) — accès client : Aucun acces client distant ; qualification : 63 tests cibles passent; rejeu handler OS3 depuis la fermeture de dependances exportee: 1 passe supplementaire ; écart restant : FFmpeg ne transforme pas en runtime; OS3 reste une consommation structurelle locale, sans inverse causale ni endpoint production
- **Preuves** : Rapports de campagne P1_TRANSLATOR (à indexer)
- **Rejouée dans la démonstration du 22/12** : non

### 4. Administration des organisations
- **Fonction native** : obsidia_product_admin_journey_v1 (BUILD01–05)
- **Commande** : `p1 organisation overview|completeness|structure|units --input <enveloppe JSON C1+BUILD02-04> --at <date ISO avec fuseau>`
- **Paramètres** : --input --at [--unit --organization]
- **Préconditions** : Enveloppe JSON versionnée (C1 + BUILD02–04) ; date avec fuseau
- **Résultat** : Vue consolidée de l'organisation, complétude, structure
- **Limites** : Matrice P1 (14/12) — accès client : CLI administrative locale ; qualification : 63 tests cibles passent, dont Company Model et consommateur constitutionnel ; écart restant : Identite/affectation authentifiees; aucun enregistrement souverain
- **Preuves** : Hash du snapshot C1, identifiant de demande
- **Rejouée dans la démonstration du 22/12** : oui

### 5. Utilisateurs, fonctions, responsabilités, permissions
- **Fonction native** : obsidia_product_admin_journey_v1 + contextual review
- **Commande** : `p1 organisation actors|actor|roles|assignments|responsibilities|eligibility --input <enveloppe JSON C1+BUILD02-04> --at <date ISO avec fuseau>`
- **Paramètres** : --actor --unit --mission --assignment
- **Préconditions** : Enveloppe + références d'acteur
- **Résultat** : Acteurs, fonctions, affectations, éligibilité déclarée (MISSING_INFORMATION si preuves absentes)
- **Limites** : Matrice P1 (14/12) — accès client : CLI locale ; qualification : Tests de mandats, expiration/revocation et refus conserves ; écart restant : Preuves d identite, mandat parent reconnu et cycle natif qualifie
- **Preuves** : Références de preuve exigées ; aucune autorité accordée
- **Rejouée dans la démonstration du 22/12** : oui

### 6. Délégation de tâches et missions
- **Fonction native** : obsidia_product_admin_journey_v1 + mission_delegation_review
- **Commande** : `p1 organisation delegations|missions|mission|tasks|dependencies|review --input <enveloppe JSON C1+BUILD02-04> --at <date ISO avec fuseau>`
- **Paramètres** : --mission --actor --assignment
- **Préconditions** : Enveloppe ; délégation explicite requise
- **Résultat** : Dossier de mission, tâches, dépendances, revue gouvernée
- **Limites** : Matrice P1 (14/12) — accès client : CLI administrative locale ; qualification : Expiration/revocation/limites testees dans les suites natives ciblees ; écart restant : Consommateur produit authentifie et resolution C875 avant usage
- **Preuves** : Revue sans soumission ; hash de demande
- **Rejouée dans la démonstration du 22/12** : oui

### 7. Automatisation gouvernée des workflows
- **Fonction native** : Workflows gouvernés du produit (serveur P1)
- **Commande** : `p1 produit processus liste|lancer "…"`
- **Paramètres** : nom du processus
- **Préconditions** : Serveur local P1 démarré ; lecture seule
- **Résultat** : Résultats par étape
- **Limites** : Matrice P1 (14/12) — accès client : Aucun workflow client ; qualification : Pas de workflow client requalifie ; écart restant : Orchestration produit et contrat d action
- **Preuves** : Historique du produit (nécessite le serveur)
- **Rejouée dans la démonstration du 22/12** : non

### 8. Évaluation des propositions par Sigma
- **Fonction native** : sigma (GuardX108) + sigma_rule_measurements_v1 + OS4/Sigma
- **Commande** : `p1 admin sigma review|prepare|qualification-dossiers|validate|collect ; p1 gouvernance sigma-domains|sigma-tooling`
- **Paramètres** : --help de chaque sous-commande
- **Préconditions** : Dossiers C132/mesures indépendantes pour toute qualification
- **Résultat** : Avis et dossiers consultatifs
- **Limites** : Matrice P1 (14/12) — accès client : CLI technique locale ; qualification : Tests OS4 et traduction IR cibles conserves ; écart restant : Aucun lien du signal readonly vers contrat d action etabli
- **Preuves** : Hash des dossiers de mesures
- **Rejouée dans la démonstration du 22/12** : oui

### 9. Construction/réparation via Obsidure
- **Fonction native** : periphery.agents.obsidure_native_* + obsidia_candidate_patch_v1 (BUILD09)
- **Commande** : `script historique RUN_BUILD09_DEMOS.py (p1 demo) ; p1 admin build review --request … --execution-dir …`
- **Paramètres** : --request --execution-dir
- **Préconditions** : Candidat uniquement ; intégration par les rails gouvernés
- **Résultat** : Proposition de construction/réparation en mémoire
- **Limites** : Matrice P1 (14/12) — accès client : CLI developpeur ; qualification : Qualification historique de propositions ; écart restant : Liaison intake->audit/proposition
- **Preuves** : CandidatePatchSpec, rapports BUILD09
- **Rejouée dans la démonstration du 22/12** : oui

### 10. Sélection des capacités et exécuteurs
- **Fonction native** : obsidia_capability_graph_v0 (branches JarJar g3–g7, hors périmètre P1 actuel)
- **Commande** : `à qualifier`
- **Paramètres** : —
- **Préconditions** : —
- **Résultat** : —
- **Limites** : Matrice P1 (14/12) — accès client : Interne, pas d API client ; qualification : Route/refus et graphe verifies ; écart restant : Pas de resolution operationnelle par capacite ou sante
- **Preuves** : —
- **Rejouée dans la démonstration du 22/12** : non

### 11. Binder et permissions d'exécution
- **Fonction native** : obsidia_p1_admin_cli_v1 pre|post|transaction|writer|c132
- **Commande** : `p1 admin pre status|submit ; post … ; transaction spine ; writer preflight|…`
- **Paramètres** : --help de chaque sous-commande
- **Préconditions** : Demande PRE persistée ; clés/attestations selon la commande
- **Résultat** : États PRE/POST, plans writer en lecture seule
- **Limites** : Matrice P1 (14/12) — accès client : CLI technique ; qualification : Compilation Lean stricte; vecteurs formels compares au Python ; écart restant : Correspondance runtime et contrat natif d action non etablis
- **Preuves** : Fiches de décision K1 (HMAC)
- **Rejouée dans la démonstration du 22/12** : non

### 12. CLI et API client
- **Fonction native** : obsidia_p1_cli_v1 (ce point d'entrée) + CLI du produit
- **Commande** : `p1 zones | p1 commandes | p1 produit …`
- **Paramètres** : —
- **Préconditions** : Serveur local pour la zone « produit »
- **Résultat** : Accès terminal aux fonctions P1
- **Limites** : Matrice P1 (14/12) — accès client : CLI locale; API authentifiee absente ; qualification : CLI historique, pas de deploiement client ; écart restant : API versionnee, quotas, isolation
- **Preuves** : —
- **Rejouée dans la démonstration du 22/12** : non

### 13. Attentes, refus et reprise
- **Fonction native** : obsidia_governance_cli_v1 (HOLD/refus) + replay
- **Commande** : `p1 gouvernance execute --operation WORLD_ACTION|CREATE_TARGET_FROM_SOURCE|UPDATE_TARGET_FROM_SOURCE ; p1 organisation project-change|impacts|compare`
- **Paramètres** : --operation
- **Préconditions** : Aucune
- **Résultat** : HOLD avec raison (G1_G2_EXECUTION_NOT_RELEASED)
- **Limites** : Matrice P1 (14/12) — accès client : CLI locale ; qualification : Refus cibles, reprise non qualifiee ; écart restant : Suivi d etat et reprise idempotente
- **Preuves** : Hash de la réponse
- **Rejouée dans la démonstration du 22/12** : oui

### 14. Restitution des résultats
- **Fonction native** : obsidia_product_admin_journey_v1 (export, explain, evidence)
- **Commande** : `p1 organisation export|explain|evidence --input <enveloppe JSON C1+BUILD02-04> --at <date ISO avec fuseau> [--output <nouveau fichier>]`
- **Paramètres** : --output (jamais d'écrasement)
- **Préconditions** : Fichier de sortie inexistant
- **Résultat** : Rapport lisible (json, texte, markdown)
- **Limites** : Matrice P1 (14/12) — accès client : Outils locaux seulement ; qualification : Demo locale, restitution client non qualifiee ; écart restant : Schema client et politique confidentialite
- **Preuves** : Hash du rapport
- **Rejouée dans la démonstration du 22/12** : non

### 15. Audit, preuves et replay
- **Fonction native** : obsidia_governance_cli_v1 merkle|r8-inspect ; organisation replay|evidence
- **Commande** : `p1 gouvernance merkle --sha256 … ; p1 gouvernance r8-inspect … ; p1 organisation replay --target-operation overview`
- **Paramètres** : --sha256 (≥2) ; --target-operation
- **Préconditions** : Empreintes SHA-256 valides
- **Résultat** : Racine Merkle ; inspection de reçu R8 ; rejeu documentaire
- **Limites** : Matrice P1 (14/12) — accès client : CLI technique ; qualification : Integrite structurelle; anti-rollback externe non requalifie ; écart restant : Journal intake->PRE->POST->replay, temoin externe
- **Preuves** : Racine Merkle, reçus R8
- **Rejouée dans la démonstration du 22/12** : oui

## Lecture
Lecture : « rejouee_dans_la_demonstration_du_22_12 = true » signifie que cette commande a été exécutée pour de vrai le 22/12 (p1 demo) ; false = point d'entrée identifié mais non rejoué ; « à qualifier » ou « serveur local requis » = non disponible tel quel. Compteurs officiels de la matrice P1 : définitions 15/15, accès client 1/15, parcours client de bout en bout 0/15 : cette CLI n'élève pas ces compteurs à elle seule. Aucune autorité supplémentaire : KX108_ONLY, HOLD inchangé.