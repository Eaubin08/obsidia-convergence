# P1 — Dossier canonique de raccordement de l'interface

Dossier canonique de raccordement du futur chantier interface : tout ce que P1 expose, avec son niveau de preuve. L'interface réutilise P1 sans en reconstruire la logique métier.

## À lire d'abord
- Inventaire STATIQUE (présent dans les sources) ≠ enregistrement dans l'application ≠ sondage opérationnel ≠ qualification par test : chaque niveau est séparé ci-dessous.
- FRONTEND_AUTHORITY = NONE : une interface transmet, affiche et ne décide rien ; HOLD et refus (code 2) s'affichent tels quels.
- Aucune interface n'est développée ici ; aucune nouvelle CLI ; OBSIDIA_UNIFIED non touché.

## Niveaux de preuve (à ne jamais confondre)
- **N0_present_dans_les_sources** : route, adaptateur ou commande trouvé dans le code
- **N1_enregistre_dans_l_application** : route listée par l'application FastAPI en marche (openapi.json, plus 7 pages cachées sondées directement)
- **N2_sondage_operationnel** : route GET sans paramètre réellement appelée le 24/12 sur un serveur local (127.0.0.1:8499) lancé puis arrêté par l'assistant : statut HTTP observé
- **N3_cite_par_un_test** : le chemin littéral apparaît dans un fichier de test de la console (mention textuelle, ne prouve pas que le test réussisse)
- **N4_qualification** : tests exécutés et verts (voir reçu canonique) : jamais déduit des niveaux précédents

## A. 15 fonctionnalités commerciales

| n | Fonctionnalité | Commande | Limites |
|---|---|---|---|
| 1 | Product Intake, IR L2, adaptateurs structurels | `p1 gouvernance os4-evaluate … | p1 gouvernance os4-registry-evaluate …` | Matrice P1 (14/12) — accès client : CLI locale ; qualification : 63 tests sur 4 suites; PNG->JPEG demontre; DOCX/PDF/CSV/XLSX/Arrow vers IR; |
| 2 | Traduction d'intentions/opérations en contrats canoniques | `p1 gouvernance os4-evaluate` | Matrice P1 (14/12) — accès client : CLI locale ; qualification : Tests cibles; identite et references non authentifiees ; écart restant : Co |
| 3 | Traducteurs industriels et transformations natives | `fonctions traducteurs catalogue | fonctions traducteurs traduire --format F (--texte T | --fichier P) [--cible` | Matrice P1 (14/12) — accès client : Aucun acces client distant ; qualification : 63 tests cibles passent; rejeu handler OS3 depuis la fermet |
| 4 | Administration des organisations | `p1 organisation overview|completeness|structure|units --input <enveloppe JSON C1+BUILD02-04> --at <date ISO av` | Matrice P1 (14/12) — accès client : CLI administrative locale ; qualification : 63 tests cibles passent, dont Company Model et consommateur  |
| 5 | Utilisateurs, fonctions, responsabilités, permissions | `p1 organisation actors|actor|roles|assignments|responsibilities|eligibility --input <enveloppe JSON C1+BUILD02` | Matrice P1 (14/12) — accès client : CLI locale ; qualification : Tests de mandats, expiration/revocation et refus conserves ; écart restant  |
| 6 | Délégation de tâches et missions | `p1 organisation delegations|missions|mission|tasks|dependencies|review --input <enveloppe JSON C1+BUILD02-04> ` | Matrice P1 (14/12) — accès client : CLI administrative locale ; qualification : Expiration/revocation/limites testees dans les suites native |
| 7 | Automatisation gouvernée des workflows | `fonctions workflow creer|modifier|valider|lister|voir|executer (graphe candidat, sans serveur ni interface)` | Matrice P1 (14/12) — accès client : Aucun workflow client ; qualification : Pas de workflow client requalifie ; écart restant : Orchestratio |
| 8 | Évaluation des propositions par Sigma | `p1 admin sigma review|prepare|qualification-dossiers|validate|collect ; p1 gouvernance sigma-domains|sigma-too` | Matrice P1 (14/12) — accès client : CLI technique locale ; qualification : Tests OS4 et traduction IR cibles conserves ; écart restant : Auc |
| 9 | Construction/réparation via Obsidure | `fonctions projet creer|voir|modifier|comparer|affecter|verifier|preparer|resultats (contrat BUILD09 versionné ` | Matrice P1 (14/12) — accès client : CLI developpeur ; qualification : Qualification historique de propositions ; écart restant : Liaison int |
| 10 | Sélection des capacités et exécuteurs | `fonctions capacites liste | fonctions capacites resoudre --format F --mandat M.json [--domaine D] [--journal J` | Matrice P1 (14/12) — accès client : Interne, pas d API client ; qualification : Route/refus et graphe verifies ; écart restant : Pas de reso |
| 11 | Binder et permissions d'exécution | `p1 admin pre status|submit ; post … ; transaction spine ; writer preflight|…` | Matrice P1 (14/12) — accès client : CLI technique ; qualification : Compilation Lean stricte; vecteurs formels compares au Python ; écart re |
| 12 | CLI et API client | `p1 zones | p1 commandes | p1 produit …` | Matrice P1 (14/12) — accès client : CLI locale; API authentifiee absente ; qualification : CLI historique, pas de deploiement client ; écart |
| 13 | Attentes, refus et reprise | `fonctions mission suspendre|decision|reprendre|verifier-reprise NOM (reprise effective après redémarrage, chec` | Matrice P1 (14/12) — accès client : CLI locale ; qualification : Refus cibles, reprise non qualifiee ; écart restant : Suivi d etat et repri |
| 14 | Restitution des résultats | `p1 organisation export|explain|evidence --input <enveloppe JSON C1+BUILD02-04> --at <date ISO avec fuseau> [--` | Matrice P1 (14/12) — accès client : Outils locaux seulement ; qualification : Demo locale, restitution client non qualifiee ; écart restant  |
| 15 | Audit, preuves et replay | `p1 gouvernance merkle --sha256 … ; p1 gouvernance r8-inspect … ; p1 organisation replay --target-operation ove` | Matrice P1 (14/12) — accès client : CLI technique ; qualification : Integrite structurelle; anti-rollback externe non requalifie ; écart res |

## B. 27 fonctions techniques

| id | Capacité | Statut P1 | Accès client |
|---|---|---|---|
| C01 | Constitution : 105 dispositions inventoriées | Construite et qualifiée (sandbox) | Sans objet |
| C02 | Séparation des pouvoirs (article 33) | Construite et qualifiée (sandbox) | Sans objet |
| C03 | Universalité des relations d'autorité (article 53) : classification de | Construite, qualification partielle | Sans objet |
| C04 | KX108 : décision PRE (ALLOW, HOLD, BLOCK) | Construite et qualifiée (sandbox) | Aucun |
| C05 | Séparation PRE / ACT / POST / récupération | Construite et qualifiée (sandbox) | Aucun |
| C06 | Sigma : mesures et avis consultatifs | Construite et qualifiée (sandbox) | CLI locale |
| C07 | Attestation indépendante opérationnelle (C132) | Non établie | Aucun |
| C08 | Identités, fonctions, casquettes et mandats (candidats) | Construite, qualification partielle | CLI administrative locale |
| C09 | Délégations bornées et révocation | Construite, qualification partielle | CLI administrative locale |
| C10 | Juridictions et qualification contextuelle | Construite, qualification partielle | Aucun |
| C11 | Administration d'organisations (modèle d'organisation, intake administ | Construite, qualification partielle | CLI locale |
| C12 | Utilisateurs, fonctions, responsabilités, permissions | Construite, qualification partielle | CLI locale |
| C13 | Gouvernance multi-agents (agents non souverains) | Construite, qualification partielle | Aucun workflow client |
| C14 | Obsidure : propositions de construction et de réparation | Construite et qualifiée (sandbox) | CLI développeur |
| C15 | Brody : revue sémantique de neutralité (article 11) | Construite et qualifiée (sandbox) | Aucun |
| C16 | Raccordement de la mémoire fractale persistante à P1 | Construite, qualification partielle | CLI (fonctions memoire creer [--persister] | voir | lister | |
| C17 | Couches OS0 à OS4 | Construite, qualification partielle | CLI technique |
| C18 | Niveau 1 : gouvernance universelle des infrastructures, logiciels, age | Construite, qualification partielle | 1/15 fonctionnalités avec accès client |
| C19 | Niveau 2 : intelligence organisationnelle et optimisation métier | Construite, qualification partielle | CLI (fonctions diagnostic ; fonctions optimisation analyser  |
| C20 | Niveau 3 : autonomie infrastructurelle progressive | Construite, qualification partielle | CLI (fonctions construire, fonctions projet) |
| C21 | Traitement des remontées externes B2B et B2C (articles 55 quater et qu | Construite et qualifiée (sandbox) | Sans objet |
| C22 | Offres commerciales B2B, B2C et B2G | Non établie | CLI (fonctions offres) : structure vide |
| C23 | Gouvernance de projets complexes et réunification massive | Construite, qualification partielle | Aucun |
| C24 | Modèle formel candidat d'une frontière de langage | Construite, qualification partielle | Aucun |
| C25 | Traducteur et adaptateurs structurels (composant produit) | Construite, qualification partielle | CLI locale |
| C26 | Anti-retour-arrière indépendant (anti-rollback) | Non établie | CLI (fonctions ancrage) |
| C27 | Ratification constitutionnelle, validation juridique, autorisation de  | Non établie | Aucun |

## C. 105 dispositions constitutionnelles

Constitution V0.3 CANDIDATE, non ratifiée. « Fonctionnellement démontrée » = comportement candidat explicitement défini, démontré en laboratoire : ni preuve formelle (0), ni ratification, ni activation, ni qualification externe.

**État courant (S31, 12/12)** : 105/105 fonctionnellement démontrées en laboratoire · preuve formelle 0 · constitution non ratifiée · aucune activation · qualification externe non déduite.

Les statuts de la matrice R08 (25 démontrées) sont **historiques** et ne doivent pas être lus comme l'état courant : DOCUMENTED_ONLY 10 · CONNECTED_NOT_DEMONSTRATED 36 · FUNCTIONALLY_DEMONSTRATED 25 · CONTRACT_DEFINED 1 · IMPLEMENTED_NOT_CONNECTED 2 · CONSTITUENT_DECISION_REQUIRED 22 · EXTERNAL_DEPENDENCY 9.

Détail : P1_R08_CONSTITUTION_IMPLEMENTATION_MATRIX.md (formulations et résiduels) ; limites de preuve par disposition : s28/s29/s30/s31_evidence_limits du fichier S31.

| Disposition | Démontrée (labo) | Preuve formelle | Ratifiée | Activée | Statut historique R08 |
|---|---|---|---|---|---|
| 1 | oui | NOT_PROVEN | non | non | DOCUMENTED_ONLY |
| 2 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 3 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 4 | oui | NOT_PROVEN | non | non | DOCUMENTED_ONLY |
| 5 | oui | NOT_PROVEN | non | non | CONSTITUENT_DECISION_REQUIRED |
| 6 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 7 | oui | NOT_PROVEN | non | non | FUNCTIONALLY_DEMONSTRATED |
| 8 | oui | NOT_PROVEN | non | non | DOCUMENTED_ONLY |
| 9 | oui | NOT_PROVEN | non | non | CONSTITUENT_DECISION_REQUIRED |
| 10 | oui | NOT_PROVEN | non | non | DOCUMENTED_ONLY |
| 11 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 12 | oui | NOT_PROVEN | non | non | CONTRACT_DEFINED |
| 13 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 14 | oui | NOT_PROVEN | non | non | DOCUMENTED_ONLY |
| 15 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 16 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 17 | oui | NOT_PROVEN | non | non | EXTERNAL_DEPENDENCY |
| 18 | oui | NOT_PROVEN | non | non | EXTERNAL_DEPENDENCY |
| 19 | oui | NOT_PROVEN | non | non | CONSTITUENT_DECISION_REQUIRED |
| 20 | oui | NOT_PROVEN | non | non | FUNCTIONALLY_DEMONSTRATED |
| 21 | oui | NOT_PROVEN | non | non | CONSTITUENT_DECISION_REQUIRED |
| 22 | oui | NOT_PROVEN | non | non | CONSTITUENT_DECISION_REQUIRED |
| 23 | oui | NOT_PROVEN | non | non | FUNCTIONALLY_DEMONSTRATED |
| 24 | oui | NOT_PROVEN | non | non | FUNCTIONALLY_DEMONSTRATED |
| 25 | oui | NOT_PROVEN | non | non | EXTERNAL_DEPENDENCY |
| 26 | oui | NOT_PROVEN | non | non | EXTERNAL_DEPENDENCY |
| 27 | oui | NOT_PROVEN | non | non | EXTERNAL_DEPENDENCY |
| 28 | oui | NOT_PROVEN | non | non | FUNCTIONALLY_DEMONSTRATED |
| 29 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 30 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 31 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 32 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 33 | oui | NOT_PROVEN | non | non | CONSTITUENT_DECISION_REQUIRED |
| 34 | oui | NOT_PROVEN | non | non | FUNCTIONALLY_DEMONSTRATED |
| 35 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 36 | oui | NOT_PROVEN | non | non | FUNCTIONALLY_DEMONSTRATED |
| 37 | oui | NOT_PROVEN | non | non | CONSTITUENT_DECISION_REQUIRED |
| 38 | oui | NOT_PROVEN | non | non | CONSTITUENT_DECISION_REQUIRED |
| 39 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 40 | oui | NOT_PROVEN | non | non | FUNCTIONALLY_DEMONSTRATED |
| 41 | oui | NOT_PROVEN | non | non | CONSTITUENT_DECISION_REQUIRED |
| 42 | oui | NOT_PROVEN | non | non | EXTERNAL_DEPENDENCY |
| 43 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 44 | oui | NOT_PROVEN | non | non | CONSTITUENT_DECISION_REQUIRED |
| 45 | oui | NOT_PROVEN | non | non | CONSTITUENT_DECISION_REQUIRED |
| 46 | oui | NOT_PROVEN | non | non | DOCUMENTED_ONLY |
| 47 | oui | NOT_PROVEN | non | non | DOCUMENTED_ONLY |
| 48 | oui | NOT_PROVEN | non | non | FUNCTIONALLY_DEMONSTRATED |
| 49 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 50 | oui | NOT_PROVEN | non | non | CONSTITUENT_DECISION_REQUIRED |
| 51 | oui | NOT_PROVEN | non | non | CONSTITUENT_DECISION_REQUIRED |
| 52 | oui | NOT_PROVEN | non | non | CONSTITUENT_DECISION_REQUIRED |
| 53 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 54 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 55 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 55-BIS | oui | NOT_PROVEN | non | non | None |
| 55-TER | oui | NOT_PROVEN | non | non | None |
| 55-QUATER | oui | NOT_PROVEN | non | non | None |
| 55-QUINQUIES | oui | NOT_PROVEN | non | non | None |
| 55-SEXIES | oui | NOT_PROVEN | non | non | None |
| 55-SEPTIES | oui | NOT_PROVEN | non | non | None |
| 56 | oui | NOT_PROVEN | non | non | FUNCTIONALLY_DEMONSTRATED |
| 57 | oui | NOT_PROVEN | non | non | CONSTITUENT_DECISION_REQUIRED |
| 58 | oui | NOT_PROVEN | non | non | CONSTITUENT_DECISION_REQUIRED |
| 59 | oui | NOT_PROVEN | non | non | FUNCTIONALLY_DEMONSTRATED |
| 60 | oui | NOT_PROVEN | non | non | CONSTITUENT_DECISION_REQUIRED |
| 61 | oui | NOT_PROVEN | non | non | FUNCTIONALLY_DEMONSTRATED |
| 62 | oui | NOT_PROVEN | non | non | FUNCTIONALLY_DEMONSTRATED |
| 63 | oui | NOT_PROVEN | non | non | FUNCTIONALLY_DEMONSTRATED |
| 64 | oui | NOT_PROVEN | non | non | FUNCTIONALLY_DEMONSTRATED |
| 65 | oui | NOT_PROVEN | non | non | IMPLEMENTED_NOT_CONNECTED |
| 66 | oui | NOT_PROVEN | non | non | EXTERNAL_DEPENDENCY |
| 67 | oui | NOT_PROVEN | non | non | FUNCTIONALLY_DEMONSTRATED |
| 68 | oui | NOT_PROVEN | non | non | FUNCTIONALLY_DEMONSTRATED |
| 69 | oui | NOT_PROVEN | non | non | FUNCTIONALLY_DEMONSTRATED |
| 70 | oui | NOT_PROVEN | non | non | EXTERNAL_DEPENDENCY |
| 71 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 72 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 73 | oui | NOT_PROVEN | non | non | IMPLEMENTED_NOT_CONNECTED |
| 74 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 75 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 76 | oui | NOT_PROVEN | non | non | EXTERNAL_DEPENDENCY |
| 77 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 78 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 79 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 80 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 81 | oui | NOT_PROVEN | non | non | FUNCTIONALLY_DEMONSTRATED |
| 82 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 83 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 84 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 85 | oui | NOT_PROVEN | non | non | FUNCTIONALLY_DEMONSTRATED |
| 86 | oui | NOT_PROVEN | non | non | CONSTITUENT_DECISION_REQUIRED |
| 87 | oui | NOT_PROVEN | non | non | FUNCTIONALLY_DEMONSTRATED |
| 88 | oui | NOT_PROVEN | non | non | FUNCTIONALLY_DEMONSTRATED |
| 89 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 90 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 91 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 92 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 93 | oui | NOT_PROVEN | non | non | CONSTITUENT_DECISION_REQUIRED |
| 94 | oui | NOT_PROVEN | non | non | DOCUMENTED_ONLY |
| 95 | oui | NOT_PROVEN | non | non | CONSTITUENT_DECISION_REQUIRED |
| 96 | oui | NOT_PROVEN | non | non | DOCUMENTED_ONLY |
| 97 | oui | NOT_PROVEN | non | non | CONNECTED_NOT_DEMONSTRATED |
| 98 | oui | NOT_PROVEN | non | non | FUNCTIONALLY_DEMONSTRATED |
| 99 | oui | NOT_PROVEN | non | non | DOCUMENTED_ONLY |

## D. Commandes
- Zone `fonctions` : 131 commandes (contrat : P1_FUNCTION_REFERENCE_FR.md).
- Zones natives : admin 80, organisation 1, gouvernance 11, approbation-pre 1, produit 13, qualification 3, rejeu-consolide 1, rejeu-s34 1.

## E. 222 routes du serveur local

Sondage du 24/12 : NON_SONDEE_ECRITURE 109 · ACCESSIBLE 80 · NON_SONDEE_PARAMETRE 16 · NON_SONDEE_EXTERNE_OU_ACTION 12 · REPOND_ERREUR_CLIENT 5

Légende : **ACCESSIBLE** = GET sans paramètre appelée : réponse 2xx observée ; **REPOND_ERREUR_CLIENT** = appelée : 4xx observé (paramètre de requête manquant ou page absente) ; **NON_SONDEE_ECRITURE** = POST/PUT/DELETE/PATCH : jamais appelées par l'assistant (effets possibles) : présentes et enregistrées, NON qualifiées opérationnellement ici ; **NON_SONDEE_PARAMETRE** = chemin à paramètre : non appelée faute d'identifiant valide ; **NON_SONDEE_EXTERNE_OU_ACTION** = connecteur externe, secret ou action possible : volontairement non appelée

215 opérations listées par openapi.json + 7 pages cachées (/, /favicon.ico, /product, /product/, /product/{product_path:path}, /v12, /v12/) = 222 ; /product et /product/ répondent 404 dans cet état du dépôt (interface produit non servie).

| Méthode | Chemin | Sondage | HTTP | Cité par un test |
|---|---|---|---|---|
| DELETE | `/api/v15/api-client/services/{service_id}` | NON_SONDEE_ECRITURE |  | oui |
| DELETE | `/api/v15/mcp/servers/{server_id}` | NON_SONDEE_ECRITURE |  | oui |
| DELETE | `/api/v16/build/records/{kind}/{ref}` | NON_SONDEE_ECRITURE |  | oui |
| DELETE | `/api/v16/composition/relations/{relation_id}` | NON_SONDEE_ECRITURE |  | oui |
| DELETE | `/api/v16/github/connection` | NON_SONDEE_ECRITURE |  | oui |
| DELETE | `/api/v16/gmail/connection` | NON_SONDEE_ECRITURE |  | oui |
| GET | `/` | ACCESSIBLE | 200 | non |
| GET | `/api/admin/overview` | ACCESSIBLE | 200 | oui |
| GET | `/api/agents` | ACCESSIBLE | 200 | oui |
| GET | `/api/audit` | ACCESSIBLE | 200 | oui |
| GET | `/api/audit/replay/{op_id}` | NON_SONDEE_PARAMETRE |  | oui |
| GET | `/api/brody` | ACCESSIBLE | 200 | oui |
| GET | `/api/brody/real-receipts` | ACCESSIBLE | 200 | oui |
| GET | `/api/build07/authority-chain` | ACCESSIBLE | 200 | oui |
| GET | `/api/build07/status` | ACCESSIBLE | 200 | oui |
| GET | `/api/build08/slots` | ACCESSIBLE | 200 | oui |
| GET | `/api/build08/status` | ACCESSIBLE | 200 | oui |
| GET | `/api/campaigns` | ACCESSIBLE | 200 | oui |
| GET | `/api/capabilities` | ACCESSIBLE | 200 | oui |
| GET | `/api/codex3/build07` | ACCESSIBLE | 200 | oui |
| GET | `/api/codex3/registry` | ACCESSIBLE | 200 | oui |
| GET | `/api/commands` | ACCESSIBLE | 200 | oui |
| GET | `/api/config` | ACCESSIBLE | 200 | non |
| GET | `/api/constitutional` | ACCESSIBLE | 200 | oui |
| GET | `/api/dashboard` | ACCESSIBLE | 200 | oui |
| GET | `/api/dependencies/closure` | ACCESSIBLE | 200 | oui |
| GET | `/api/diagnostic/local` | ACCESSIBLE | 200 | oui |
| GET | `/api/exceptions` | ACCESSIBLE | 200 | oui |
| GET | `/api/executions` | ACCESSIBLE | 200 | oui |
| GET | `/api/export` | ACCESSIBLE | 200 | non |
| GET | `/api/gateway/handoffs` | ACCESSIBLE | 200 | non |
| GET | `/api/health` | ACCESSIBLE | 200 | oui |
| GET | `/api/heritage` | ACCESSIBLE | 200 | oui |
| GET | `/api/heritage/benchmark-150k` | ACCESSIBLE | 200 | oui |
| GET | `/api/heritage/benchmark-150k-detailed` | ACCESSIBLE | 200 | oui |
| GET | `/api/lab/smoke-matrix` | ACCESSIBLE | 200 | oui |
| GET | `/api/missions` | ACCESSIBLE | 200 | oui |
| GET | `/api/missions/{mission_id}` | NON_SONDEE_PARAMETRE |  | oui |
| GET | `/api/missions/{mission_id}/checkpoints` | NON_SONDEE_PARAMETRE |  | non |
| GET | `/api/missions/{mission_id}/contract-diff` | NON_SONDEE_PARAMETRE |  | non |
| GET | `/api/missions/{mission_id}/contracts` | NON_SONDEE_PARAMETRE |  | non |
| GET | `/api/orchestrator/interfaces` | NON_SONDEE_EXTERNE_OU_ACTION |  | oui |
| GET | `/api/organs` | ACCESSIBLE | 200 | non |
| GET | `/api/portability/level` | ACCESSIBLE | 200 | oui |
| GET | `/api/portable/export` | ACCESSIBLE | 200 | oui |
| GET | `/api/projects` | ACCESSIBLE | 200 | oui |
| GET | `/api/projects/{project_id}` | NON_SONDEE_PARAMETRE |  | oui |
| GET | `/api/resources/local` | ACCESSIBLE | 200 | oui |
| GET | `/api/reunification/sample-corpus` | ACCESSIBLE | 200 | non |
| GET | `/api/search` | ACCESSIBLE | 200 | oui |
| GET | `/api/telemetry` | ACCESSIBLE | 200 | oui |
| GET | `/api/translator/capabilities` | ACCESSIBLE | 200 | oui |
| GET | `/api/v10/backup/export` | ACCESSIBLE | 200 | oui |
| GET | `/api/v10/constitution/applicability` | REPOND_ERREUR_CLIENT | 422 | oui |
| GET | `/api/v10/constitution/reconciliation` | ACCESSIBLE | 200 | oui |
| GET | `/api/v10/preferences` | ACCESSIBLE | 200 | oui |
| GET | `/api/v10/security/boundary` | ACCESSIBLE | 200 | oui |
| GET | `/api/v11/build11/status` | ACCESSIBLE | 200 | oui |
| GET | `/api/v11/client/connectors` | NON_SONDEE_EXTERNE_OU_ACTION |  | oui |
| GET | `/api/v11/client/onboarding` | ACCESSIBLE | 200 | oui |
| GET | `/api/v11/demonstrators` | ACCESSIBLE | 200 | oui |
| GET | `/api/v11/environment` | ACCESSIBLE | 200 | oui |
| GET | `/api/v11/founder/ecosystem` | ACCESSIBLE | 200 | oui |
| GET | `/api/v11/white-paper/mapping` | ACCESSIBLE | 200 | oui |
| GET | `/api/v12/traceability` | ACCESSIBLE | 200 | oui |
| GET | `/api/v13/connectors/catalog` | NON_SONDEE_EXTERNE_OU_ACTION |  | oui |
| GET | `/api/v13/founder/populated` | ACCESSIBLE | 200 | oui |
| GET | `/api/v13/nova` | ACCESSIBLE | 200 | oui |
| GET | `/api/v14/apps/{app_id}/governance` | NON_SONDEE_PARAMETRE |  | non |
| GET | `/api/v15/api-client/services` | NON_SONDEE_EXTERNE_OU_ACTION |  | oui |
| GET | `/api/v15/mcp/servers` | NON_SONDEE_EXTERNE_OU_ACTION |  | oui |
| GET | `/api/v15/ollama/probe` | ACCESSIBLE | 200 | non |
| GET | `/api/v16/approvals` | ACCESSIBLE | 200 | oui |
| GET | `/api/v16/approvals/{approval_id}/challenge` | NON_SONDEE_PARAMETRE |  | non |
| GET | `/api/v16/backup/export` | ACCESSIBLE | 200 | oui |
| GET | `/api/v16/build/records` | ACCESSIBLE | 200 | oui |
| GET | `/api/v16/build09/preconditions` | ACCESSIBLE | 200 | oui |
| GET | `/api/v16/build10/dispositions` | ACCESSIBLE | 200 | oui |
| GET | `/api/v16/capability-matrix` | ACCESSIBLE | 200 | oui |
| GET | `/api/v16/composition` | ACCESSIBLE | 200 | oui |
| GET | `/api/v16/github/connection` | NON_SONDEE_EXTERNE_OU_ACTION |  | oui |
| GET | `/api/v16/github/project-links` | NON_SONDEE_EXTERNE_OU_ACTION |  | non |
| GET | `/api/v16/github/repositories` | NON_SONDEE_EXTERNE_OU_ACTION |  | oui |
| GET | `/api/v16/github/repositories/{owner}/{repo}/branches` | NON_SONDEE_PARAMETRE |  | non |
| GET | `/api/v16/github/repositories/{owner}/{repo}/contents` | NON_SONDEE_PARAMETRE |  | non |
| GET | `/api/v16/github/repositories/{owner}/{repo}/tree` | NON_SONDEE_PARAMETRE |  | non |
| GET | `/api/v16/gmail/capabilities` | NON_SONDEE_EXTERNE_OU_ACTION |  | oui |
| GET | `/api/v16/gmail/connection` | NON_SONDEE_EXTERNE_OU_ACTION |  | oui |
| GET | `/api/v16/gmail/messages` | NON_SONDEE_EXTERNE_OU_ACTION |  | oui |
| GET | `/api/v16/gmail/messages/{message_id}/text` | NON_SONDEE_PARAMETRE |  | non |
| GET | `/api/v16/kx108/status` | ACCESSIBLE | 200 | oui |
| GET | `/api/v16/organization/assignments` | ACCESSIBLE | 200 | oui |
| GET | `/api/v16/organization/completeness` | ACCESSIBLE | 200 | oui |
| GET | `/api/v16/projects` | ACCESSIBLE | 200 | oui |
| GET | `/api/v16/resources` | ACCESSIBLE | 200 | non |
| GET | `/api/v16/workflows/{workflow_id}/runs` | NON_SONDEE_PARAMETRE |  | non |
| GET | `/api/v8/blockers` | ACCESSIBLE | 200 | oui |
| GET | `/api/v8/build09/status` | ACCESSIBLE | 200 | oui |
| GET | `/api/v8/constitution/entries` | ACCESSIBLE | 200 | oui |
| GET | `/api/v8/constitution/entries/{entry_id}` | NON_SONDEE_PARAMETRE |  | oui |
| GET | `/api/v8/constitution/map` | ACCESSIBLE | 200 | oui |
| GET | `/api/v8/constitution/overview` | ACCESSIBLE | 200 | oui |
| GET | `/api/v8/executors` | ACCESSIBLE | 200 | oui |
| GET | `/api/v8/mcp/discover` | NON_SONDEE_EXTERNE_OU_ACTION |  | non |
| GET | `/api/v9/build10/status` | ACCESSIBLE | 200 | oui |
| GET | `/api/v9/constitution/applicability` | REPOND_ERREUR_CLIENT | 422 | oui |
| GET | `/api/v9/constitution/corpus-closure` | ACCESSIBLE | 200 | oui |
| GET | `/api/v9/qualification/center` | ACCESSIBLE | 200 | oui |
| GET | `/api/validations` | ACCESSIBLE | 200 | oui |
| GET | `/api/validations/compare` | REPOND_ERREUR_CLIENT | 422 | oui |
| GET | `/api/workflows` | ACCESSIBLE | 200 | oui |
| GET | `/api/workflows/{workflow_id}/export` | NON_SONDEE_PARAMETRE |  | non |
| GET | `/api/workspace/resume-summary` | ACCESSIBLE | 200 | oui |
| GET | `/favicon.ico` | ACCESSIBLE | 204 | non |
| GET | `/product` | REPOND_ERREUR_CLIENT | 404 | oui |
| GET | `/product/` | REPOND_ERREUR_CLIENT | 404 | oui |
| GET | `/product/{product_path:path}` | NON_SONDEE_PARAMETRE |  | oui |
| GET | `/v12` | ACCESSIBLE | 200 | oui |
| GET | `/v12/` | ACCESSIBLE | 200 | oui |
| POST | `/api/agents/prepare-handoff` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/audit/merkle` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/brody/ast-inspect` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/brody/compare` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/brody/decision` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/brody/import` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/brody/real-receipts/import` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/build07/checkpoint` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/build07/evaluate-operation` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/build07/invoke-native` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/build07/substitute` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/build07/validate-contract` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/build08/analyze` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/build08/compare` | NON_SONDEE_ECRITURE |  | non |
| POST | `/api/build08/to-mission` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/campaigns` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/campaigns/import-report` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/commands/prepare` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/config` | NON_SONDEE_ECRITURE |  | non |
| POST | `/api/diagnostic/import` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/executions/event` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/executions/verify-return` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/gateway/prepare` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/gateway/{handoff_id}/declare-transmission` | NON_SONDEE_ECRITURE |  | non |
| POST | `/api/gateway/{handoff_id}/export` | NON_SONDEE_ECRITURE |  | non |
| POST | `/api/gateway/{handoff_id}/import-return` | NON_SONDEE_ECRITURE |  | non |
| POST | `/api/governed/execute-attempt` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/heritage/inspect` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/missions/create` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/missions/import` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/missions/{mission_id}/checkpoint` | NON_SONDEE_ECRITURE |  | non |
| POST | `/api/missions/{mission_id}/propose-method` | NON_SONDEE_ECRITURE |  | non |
| POST | `/api/missions/{mission_id}/resume` | NON_SONDEE_ECRITURE |  | non |
| POST | `/api/missions/{mission_id}/tasks/{task_id}/contract` | NON_SONDEE_ECRITURE |  | non |
| POST | `/api/orchestrator/execute-isolated` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/portable/import` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/projects` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/reunification/run` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/translator/ir-inspect` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v10/backup/restore` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v10/preferences` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v10/security/guard-check` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v11/client/autonomy/prepare` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v11/client/connectors/configure` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v11/client/goal-intake` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v11/client/intelligence/analyze` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v11/client/onboarding` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v11/demonstrators/run` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v11/environment` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v11/founder/ecosystem/add` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v12/compare-strategies` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v13/build10/link-operation` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v13/connectors/custom` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v13/connectors/test-lab` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v13/nova` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v13/nova/agents` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v13/nova/agents/{agent_id}` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v13/nova/collaborators` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v13/nova/collaborators/{col_id}` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v13/nova/organizations` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v13/nova/organizations/{organization_id}/select` | NON_SONDEE_ECRITURE |  | non |
| POST | `/api/v13/nova/reset` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v13/nova/workflows` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v13/nova/workflows/{workflow_id}` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v14/apps/{app_id}/governance` | NON_SONDEE_ECRITURE |  | non |
| POST | `/api/v15/api-client/parse-openapi` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v15/api-client/request` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v15/api-client/save` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v15/mcp/call-tool` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v15/mcp/connect` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v15/mcp/servers/{server_id}/selection` | NON_SONDEE_ECRITURE |  | non |
| POST | `/api/v16/approvals` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v16/approvals/{approval_id}/confirm` | NON_SONDEE_ECRITURE |  | non |
| POST | `/api/v16/backup/restore` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v16/build/delegations` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v16/build/journey` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v16/build/missions` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v16/build/transitions` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v16/build06/lab-demo` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v16/build09/contract` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v16/build09/contract/revise` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v16/build10/link` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v16/build11/resource-admission` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v16/composition/relations` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v16/github/associate` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v16/github/connect` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v16/gmail/authorize` | NON_SONDEE_ECRITURE |  | non |
| POST | `/api/v16/gmail/config` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v16/gmail/oauth/callback` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v16/gmail/verify` | NON_SONDEE_ECRITURE |  | non |
| POST | `/api/v16/projects` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v16/resources` | NON_SONDEE_ECRITURE |  | non |
| POST | `/api/v16/sigma/tooling-advisory` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v16/workflows/{workflow_id}/analysis` | NON_SONDEE_ECRITURE |  | non |
| POST | `/api/v16/workflows/{workflow_id}/run` | NON_SONDEE_ECRITURE |  | non |
| POST | `/api/v8/commands/governed-classify` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v8/executors/route-candidate` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v9/build09/engineering-run` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/v9/product-loop/run` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/validations/import` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/workflows/save` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/workflows/validate` | NON_SONDEE_ECRITURE |  | oui |
| POST | `/api/workspace/select-project` | NON_SONDEE_ECRITURE |  | oui |

## F. 52 adaptateurs
- `apps/p1_governance_console/adapters/admin_universe_adapter.py` — Layer 3: Read-Only Administrative Universe Adapter (BUILD01-BUILD06, V7 Section 3).
- `apps/p1_governance_console/adapters/agent_adapters.py` — Layer 3: Multi-provider, provider-agnostic Agent Orchestration & Qualification (Priorité 3).
- `apps/p1_governance_console/adapters/api_client_v15.py` — Layer 3: Real Universal HTTP / OpenAPI Client Adapter V15 (Sections 9 & 10).
- `apps/p1_governance_console/adapters/blockers_v8.py` — Layer 3: Corrected 7-Category Blockers Matrix from BUILD08 (V8 Section 3).
- `apps/p1_governance_console/adapters/brody_explorer.py` — Layer 3: Read-only Brody Corpus & AST Explorer (Priorité 5).
- `apps/p1_governance_console/adapters/brody_importer.py` — Layer 3: Read-only importer for Brody PC2 manifests (JSON, JSONL, CSV, SQLite, logs/checkpoints).
- `apps/p1_governance_console/adapters/brody_real_receipts.py` — Layer 3: Read-only Adapter for Real Brody Receipts & Inventories (V4 Section 10).
- `apps/p1_governance_console/adapters/build07_adapter.py` — Layer 3: Real Read-Only Adapter to Codex 3 BUILD07 (V6 Sections 4, 5, 6).
- `apps/p1_governance_console/adapters/build08_adapter.py` — Layer 3: Real Read-Only Adapter to Codex 3 BUILD08 (V7 Section 5).
- `apps/p1_governance_console/adapters/build08_placeholder.py` — Layer 3: Extensible Placeholder for Future Codex 3 BUILD08 (V6 Section 14).
- `apps/p1_governance_console/adapters/build09_obsidure_adapter.py` — Layer 3: Obsidure Engineering & BUILD09 Workshop Adapter (V9 Section 7).
- `apps/p1_governance_console/adapters/build10_adapter.py` — Layer 3: Codex 3 BUILD10 Convergence Probe (V9 Section 5).
- `apps/p1_governance_console/adapters/build11_adapter.py` — Read and verify the published BUILD11 receipt without granting authority.
- `apps/p1_governance_console/adapters/build_journey_v16.py` — BUILD03/04/05 : dossier administratif et parcours en lecture seule, bâtis sur ce que l'utilisateur déclare.
- `apps/p1_governance_console/adapters/build_misc_v16.py` — BUILD06 (démonstration de laboratoire), BUILD09 (contrat d'ingénierie) et BUILD10 (liaison constitutionnelle).
- `apps/p1_governance_console/adapters/build_profiles_v16.py` — Projections BUILD02/03 en lecture seule sur l'instantané Company Model C1 de l'organisation active.
- `apps/p1_governance_console/adapters/campaign_reports.py` — Layer 3: Real Campaign Report Importer & Extractor (V6 Section 7).
- `apps/p1_governance_console/adapters/codex3_convergence.py` — Layer 3: Codex 3 Interoperability & Native Capability Registry (V4 Section 12).
- `apps/p1_governance_console/adapters/command_center_v7.py` — Layer 3: Cross-Cutting Search, Command Center & Validation Tracker (V7 Sections 7, 8, 10).
- `apps/p1_governance_console/adapters/command_center_v8.py` — Layer 3: Governed Command Center V8 (Section 11).
- `apps/p1_governance_console/adapters/constitutional_adapter.py` — Layer 3: Read-only adapter to Constitutional & Organizational native mechanisms.
- `apps/p1_governance_console/adapters/constitutional_closure_v9.py` — Layer 3: Full Constitutional Corpus Closure & Cross-Universe Applicability (V9 Sections 3, 4, 6, 9, 10).
- `apps/p1_governance_console/adapters/constitutional_reconciliation_v10.py` — Layer 3: Constitutional Reconciliation & Cross-Universe Applicability V10 (Sections 4 & 5).
- `apps/p1_governance_console/adapters/constitutional_universe_v8.py` — Layer 3: Comprehensive Constitutional Universe Adapter (V8 Complement).
- `apps/p1_governance_console/adapters/dependency_closure.py` — Layer 3: Dependency closure & uncommitted native module inspector (V3).
- `apps/p1_governance_console/adapters/executors_v8.py` — Layer 3: Operational Executor Registry, MCP Discovery & Candidate Task Routing (V8 Sections 4-10).
- `apps/p1_governance_console/adapters/founder_workspace_v13.py` — Layer 3: Founder Workspace Populator from Real Local Sources (V13 Sections 14–16).
- `apps/p1_governance_console/adapters/github_connector_v16.py` — Read-only GitHub connector backed by the official GitHub REST API.
- `apps/p1_governance_console/adapters/gmail_connector_v16.py` — Google OAuth and Gmail read-only connector primitives for P1.
- `apps/p1_governance_console/adapters/heritage_explorer.py` — Layer 3: Heritage Explorer & 150k Synthetic Inventory Benchmark (V5 Section 4).
- `apps/p1_governance_console/adapters/local_orchestrator.py` — Layer 3: Effective Local Orchestrator V3 (Section 2).
- `apps/p1_governance_console/adapters/local_resources_v5.py` — Layer 3: Local Resource Connection Registry (V5 Section 8).
- `apps/p1_governance_console/adapters/mcp_client_v15.py` — Layer 3: Real MCP Client Adapter V15 (Sections 7 & 8).
- `apps/p1_governance_console/adapters/native_organs_probe.py` — Layer 3: Live read-only probe of all native Obsidia P1 organs (Section 3).
- `apps/p1_governance_console/adapters/native_runtime_adapter.py` — Layer 3: Read-only adapter to native Obsidia G1/G2 Governance Runtime.
- `apps/p1_governance_console/adapters/nova_commerce_v13.py` — Layer 3: NOVA Commerce Synthetic Demo Enterprise Adapter (V13 Sections 3–8).
- `apps/p1_governance_console/adapters/nova_composition_v16.py` — Candidate relation composition projected through the native Company Model C1.
- `apps/p1_governance_console/adapters/pc2_diagnostic.py` — Layer 3: Non-Destructive Bounded Machine Diagnostic & Receipt Importer (V6 Section 11).
- `apps/p1_governance_console/adapters/product_realignment_v11.py` — Layer 3: V11 Product Realignment Adapter (White Paper First, Client & Founder Workspaces).
- `apps/p1_governance_console/adapters/provider_auth_v15.py` — Layer 3: Official Provider Auth Readiness & Authentic Scopes V15 (Sections 11 & 12).
- `apps/p1_governance_console/adapters/qualification_center_v10.py` — Receipt-driven, non-authorizing view of native P1 build evidence.
- `apps/p1_governance_console/adapters/qualification_center_v9.py` — Layer 3: Product Qualification Center & Full Integrated Product Loop (V9 Sections 8 & 13).
- `apps/p1_governance_console/adapters/return_verifier.py` — Layer 3: Structured Agent Return Verifier (V4 Section 11).
- `apps/p1_governance_console/adapters/reunification_engine.py` — Layer 3: Generic Governed Reunification & Conservation Matrix Engine (Sections 3 & 4).
- `apps/p1_governance_console/adapters/secret_store_v16.py` — Per-user Windows DPAPI secret storage for the local P1 console.
- `apps/p1_governance_console/adapters/security_boundary_v10.py` — Layer 3: API Security Boundary & Guardrail Verifier V10 (Section 13).
- `apps/p1_governance_console/adapters/telemetry_adapter.py` — Layer 3: Real local system & process telemetry adapter (Priorité 4).
- `apps/p1_governance_console/adapters/terminal_gateway.py` — Layer 3: Documentary Gateway for External Terminals & Agents (V5 Section 7).
- `apps/p1_governance_console/adapters/traceability_v12.py` — Layer 3: V12 Internal Traceability Matrix & 4-Way Strategy Comparison (Sections 4 & 6).
- `apps/p1_governance_console/adapters/translator_adapter.py` — Layer 3: Read-only adapter to Universal Translator (OS Trad, IR L2, OS Reverse, Kernel Language).
- `apps/p1_governance_console/adapters/universal_connector_v13.py` — Layer 3: Universal Connection Center & App Governance Adapter (V13 Sections 9–13).
- `apps/p1_governance_console/adapters/workflow_validator.py` — Layer 3: Candidate Workflow Graph Validator (V5 Section 6).

## G. Contrats utilisables
- CLI : ['P1_FUNCTION_REFERENCE_V1.json', 'P1_FUNCTION_REFERENCE_FR.md', 'P1_ZONES_METADATA_V1.json', 'P1_FUNCTION_METADATA_V1.json']
- routes : ['ce dossier, section E (chemins, méthodes, niveaux de preuve)', '/openapi.json du serveur local en marche (entrées par route)']
- missions : apps/p1_governance_console/contracts/mission_contract_v4.py
- fichiers_d_entree : voir `conventions.formats_des_fichiers_d_entree` dans la référence
- statut_de_la_reference : générée depuis les analyseurs d'arguments réels ; test de synchronisation

## H. Entrées, sorties, préconditions, effets, limites
Pour les commandes : dans P1_FUNCTION_REFERENCE_V1.json (une fiche par commande de la zone fonctions, un contrat par zone native). Pour les routes : entrées dans /openapi.json du serveur en marche ; sorties : schéma non déclaré par la plupart des routes (réponses JSON libres) ; effets : lecture seule sauf méthodes POST/PUT/DELETE/PATCH non sondées ; limites : FRONTEND_AUTHORITY = NONE, NO_CLIENT_REAL_EFFECT = TRUE.

## I. Démarrage et qualification
- **serveur_local_console** : powershell -File assembly\g1_g2_runtime_v1\apps\p1_governance_console\scripts\START_P1_CONSOLE.ps1 (arrêt : STOP_P1_CONSOLE.ps1 ; contrôle : CHECK_P1_CONSOLE.ps1)
- **serveur_local_produit** : …\scripts\START_P1_PRODUCT.ps1
- **serveur_direct** : python assembly\g1_g2_runtime_v1\apps\p1_governance_console\backend\server.py --host 127.0.0.1 --port 8410
- **cli** : python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py <zone> <commande>
- **fonctions_P1** : obsidia_p1_cli_v1.py qualification liste | fiche CNN | verifier CNN
- **guides_et_criteres** : obsidia_p1_cli_v1.py fonctions parcours | criteres | skips | reste
- **rejeu_S34_S35** : obsidia_p1_cli_v1.py rejeu-consolide --suites d7,d6,g4o,s35
- **demonstration** : obsidia_p1_cli_v1.py demo [--pause]
- **tests_cibles** : python -m pytest -p no:cacheprovider assembly/g1_g2_runtime_v1/tests/integration/test_p1_functions_cli_v1.py (environnement isolé : LOCALAPPDATA et APPDATA vides, variables OBSIDIA_* retirées)
- **reference** : obsidia_p1_cli_v1.py fonctions reference --ecrire DOSSIER --remplacer

## J. Règles pour l'interface
- Appeler les commandes comme des fonctions non souveraines ; ne jamais réimplémenter la logique métier.
- Afficher statut, motif et refus (code 2) tels quels ; ne jamais contourner un HOLD.
- Ne jamais appeler les routes d'écriture ou de connecteur externe sans décision explicite de l'utilisateur.
- Ne jamais afficher une route non sondée ou non qualifiée comme « disponible » : afficher son niveau de preuve.
- Ne jamais lire ni exposer la clé K1, ni lancer le test K1 : réservé au Fondateur.
