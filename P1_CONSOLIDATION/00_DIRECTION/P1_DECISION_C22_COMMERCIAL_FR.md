# Décision C22 — Offres commerciales (dossier de décision)

**But** : vous donner ce que le livre blanc définit déjà, et isoler exactement ce qu'il ne définit pas. **Aucun prix, aucun segment, aucune condition ni date n'est inventé.** Ce dossier ne décide rien à votre place.

**Source** : Livre blanc P1 V0.2 (extrait), annexe E.2 « Matrice métier des trois niveaux » (table 54), E.3 « Métriques » (table 55), parties VII et X ; fichier de travail : `assembly/g1_g2_runtime_v1/apps/p1_governance_console/reference/P1_COMMERCIAL_SCOPE_V1.json`.

## 1. Les trois niveaux commerciaux définis par le livre blanc

| Niveau | Nom | Fonctionnalités P1 concernées | Capacité technique | État réel (24/12) |
|---|---|---|---|---|
| 1 | gouverner | 4, 5, 6, 11, 13, 15 | gouvernance : organisation, acteurs, délégations, missions, binder, reprise, audit | construit et qualifié en laboratoire ; aucun effet réel client (NO_CLIENT_REAL_EFFECT = TRUE) |
| 2 | comprendre et optimiser (borné) | 8, 14 | C19 : fonctions diagnostic ; `fonctions optimisation` (BUILD08) | construit, qualification partielle ; gain chez un client non démontré |
| 3 | construire, réparer, maintenir (borné) | 1, 2, 3, 9, 10 | C20 : fonctions construire / projet ; Obsidure natif ; tests en confinement | construit, qualification partielle ; confinement WSL NON complet ; aucune application réelle |

**Priorité commerciale envisagée par le livre blanc** : niveau 1 réellement exploitable, premiers diagnostics et optimisations du niveau 2, construction bornée du niveau 3.

## 2. Matrice métier du livre blanc (annexe E.2)

Les solutions du niveau 3 sont des **cibles de construction possibles** : aucune ligne ne signifie qu'un CRM, un ERP ou un système industriel est déjà constructible, raccordé et commercialisable.

| Domaine | Niveau 1 : gouverner | Niveau 2 : optimiser | Niveau 3 : construire |
|---|---|---|---|
| CRM | Accès et opérations | Suivi commercial | CRM adapté |
| ERP | Ressources et processus | Utilisation des ressources | ERP adapté |
| Site internet | Modifications | Performances et maintenance | Site natif |
| E-commerce | Transactions et flux | Coûts, ventes et qualité | Plateforme |
| Marketing | Campagnes et missions | Résultats et dépenses | Outils marketing |
| Comptabilité | Opérations et justificatifs | Incohérences et reprises | Outils adaptés |
| RH | Fonctions et droits | Organisation et tâches | Applications RH |
| Agents IA | Missions et restrictions | Coordination et sélection | Agents adaptés |
| Automatisation | Workflows | Étapes et processus | Workflows natifs |
| Développement | Modifications autorisées | Dépendances et qualité | Logiciels |
| Maintenance | Interventions | Diagnostic | Réparation native |
| Données | Accès et usages | Qualité et circulation | Structures et pipelines |
| Logistique | Opérations et flux | Stocks et ressources | Outils métier |
| Production | Opérations | Processus | Systèmes adaptés |
| API / MCP | Capacités et accès | Interactions | Connecteurs |
| Recherche | Expérimentations | Méthodes | Moteurs expérimentaux |

## 3. Métriques de valeur du livre blanc (annexe E.3)

| Dimension | Mesure | Vigilance |
|---|---|---|
| Temps | Durée médiane d'un traitement ; distribution des délais | Comparer des tâches équivalentes |
| Économie | Coût total du processus ; dépenses évitées documentées | Inclure intégration et maintenance |
| Qualité | Erreurs, reprises, dossiers incomplets | Ne pas masquer les cas difficiles |
| Ressources | Utilisation des outils, machines et capacités | Identifier les dépendances |
| Travail humain | Temps consacré aux tâches répétitives | Ne pas réduire les personnes à un score |
| Résilience | Incidents, reprises, temps de récupération | Conserver les échecs et exclusions |
| Énergie | Consommation par opération mesurable | Préciser périmètre et méthode |
| Environnement | Gaspillages, flux ou effets mesurables pertinents | Éviter les équivalences non justifiées |
| Gouvernance | Refus attendus, actions conformes, preuves disponibles | Distinguer refus correct et erreur |
| Causalité | Relations documentées entre changement et résultat | Corrélation distincte de causalité |

**Gains** : Non chiffrés dans les sources : à établir sur des parcours clients et des mesures comparables.

## 4. États de maturité du livre blanc

`P1_TECHNICAL_COMPLETION`, `P1_LAB_VALIDATION`, `P1_ACTIVATION_READINESS`, `P1_SOVEREIGN_ACTIVATION`. Aujourd'hui P1 est au niveau laboratoire : ni activation, ni production.

## 5. Ce que le livre blanc NE définit PAS (décisions à prendre par vous)

| # | Décision | Ce qui existe | Ce qui manque |
|---|---|---|---|
| 1 | Segments visés (B2B, B2C, B2G) | libellés seulement | choix, ordre, périmètre par segment |
| 2 | Prix | rien | tout : aucune grille, aucune unité de facturation dans les sources |
| 3 | Conditions (contrat, durée, support, engagement de niveau de service) | rien | tout |
| 4 | Dates de commercialisation | rien | tout |
| 5 | Niveau proposé en premier | priorité envisagée (niveau 1) | votre confirmation |
| 6 | Allégations de gain | gains non chiffrés | parcours clients et mesures comparables réels (voir 3) |
| 7 | Conditions réglementaires, juridiques et d'assurance | rien | conseil qualifié ; ne dépend pas de P1 seule |

## 6. Préalables techniques et humains à ne pas oublier

- Toute promesse d'effet réel chez un client exige KX108 (décision par opération), les preuves C132 indépendantes et la levée de FREEZE/RELEASE : **aucun n'est levé**.
- La ratification constitutionnelle et l'identité (dossiers distincts) conditionnent une activation, pas une démonstration de laboratoire.
- Le confinement des candidats n'est pas complet : la construction du niveau 3 reste bornée au laboratoire.

## 7. Comment répondre

Une réponse suffit sous la forme : « C22 : segments = …, premier niveau = …, prix et conditions = à définir par …, dates = … ». Rien n'est construit avant. KX108_ONLY ; FREEZE, RELEASE, VOIE_B = HOLD.
