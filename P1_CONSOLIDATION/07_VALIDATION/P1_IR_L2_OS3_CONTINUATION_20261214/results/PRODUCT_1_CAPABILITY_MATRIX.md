# Produit 1 — matrice de capacités cliente
## Etat operationnel au 14 decembre 2026

## Continuation structurelle IR / OS3 au 14 decembre 2026

| Axe | Etat qualifie | Limite explicite |
|---|---|---|
| IR L2 operations | Les 12 tokens historiques restent l alphabet unique. Le profil de trace locale encode CALL, RETURN, ERROR, TIME, FLOW et les probes STATE, VALUE, READ, WRITE, EVENT. Dix tokens sont exerces comme captures locales ou probes applicatives. | COND et LOOP ne sont que DECLARED_NOT_OBSERVED; leur observation reelle n est pas qualifiee. Le pack global reste CANON_DRAFT. |
| OS Trad / OS3 | OSTradClient existant consomme les trois routes historiques en confinement loopback; le test de producteur G575 passe. OS Reverse valide la frontiere readonly et la source du backend. | Pas de service OS3 de production connecte. Le fallback offline est marque OFFLINE; les reponses partielles sont PARTIAL_BACKEND. |
| OS Reverse | Le client P1 appelle /api/os-reverse/project et refuse toute reponse qui viole les flags KX108_ONLY et readonly. IR structurel verifie -> client OSTradClient existant -> projection OS Reverse readonly; seul un resume fixe et le hash sont transmis. | Projection advisory seulement; aucune reconstruction unique, decision ou execution. |
| KX108 | Aucun IR arbitraire transmis au noyau. | Les sources historiques kernel_language_* referencees sont absentes du chemin; contrat d action KX108 non raccorde; aucun PRE ALLOW ni ticket. |

Campagne ciblee consolidee : 95 PASS, 24 sous-tests, 0 echec. KX108_ONLY; FREEZE=HOLD; RELEASE=HOLD.


| Couche | Implementation et raccordement | Qualification actuelle | Limites |
|---|---|---|---|
| A - Traduction structurelle | Product Intake JSON -> IR L2 structurel; profil local de traces Python et OS3 readonly consommes; JSON et XML parse par les bibliotheques Python standard; reconstruction JSON de l'arbre IR; IR d'observation consomme par l'adaptateur OS4 readonly. | 95 PASS et 24 sous-tests dans les suites P1 ciblees; pack IR historique verifie 9/9 fichiers par hash; copie du pack 13/13 fichiers identique. | XML lexical (prefixes, CDATA, commentaires, declaration) signale comme perte; pas d'adaptateur Windows UIA ou API client live.
| B - Qualification semantique | Contrat de domaine explicite et declaratif peut mapper des champs vers une observation OS4; contexte P1 natif prepare et lie aux references acteur/juridiction declarees. | Cas connu et domaine externe couvert; manquants, contradictions et injections refuses; Sigma/OS4 reste HOLD. | Le contrat client n'est pas authentifie; sens metier, identite, mandat, preuves et organisation ne sont pas qualifies.
| C - Canonicalisation Product 1 / KX108 | Product Intake produit `OBSIDIA_CANONICAL_PRODUCT_OPERATION_V1`, hache et marque non authentifiee. | Tests CLI et handoff OS4 readonly passes; KX108_ONLY conserve. | Aucun contrat d'action natif PRE raccorde; aucun ticket, PRE ALLOW, ACT ou execution.
| OS3 / Oestrad | OSTradClient P1 et routes historiques `/api/os-trad/translate`, `/api/ir/candidate`, `/api/os-reverse/project` retrouves; tests sandbox historiques rejoues. | OS3 routes historiques : 6 PASS en sandbox; integration loopback G575 revalidee dans la campagne locale 95/24; pack IR P34/P35 : 49 PASS dans le worktree historique. | Aucun service OS3 de production connecte; l'integration qualification reste confin?e a la sandbox loopback. La source canonique nommee exactement Oestrad n'a pas ete retrouvee; OS Trad reste une source candidate distincte.

Le pack `REVERSE_OS_INTERLANGUAGE_CANON_V1` est copie byte pour byte dans `assembly/g1_g2_runtime_v1/contracts/REVERSE_OS_INTERLANGUAGE_CANON_V1`. Le runtime charge et verifie le hash de sa specification, puis consomme l'alphabet IR de 12 tokens. Le manifest historique garde `runtime_allowed_now=false`; l'execution runtime qualifiee est limitee au sous-ensemble structurel implemente ci-dessus. L2.5, les projections symboliques et les assertions de sens ne sont pas declares qualifiees.

## Radar avant/apres fonde sur les preuves

| Axe | Avant cette passe | Apres cette passe |
|---|---|---|
| IR L2 structurel | Pack candidat hors runtime, sans consommateur P1 raccorde. | Pack copie 13/13 fichiers; JSON/XML -> IR structurel; trace locale de 10 tokens exercisee; IR verifie projete vers OS Reverse via OSTradClient; OS4 consomme un IR valide en lecture seule. |
| Product Intake vers consommateur P1 | JSON -> operation canonique; aucun pont structurel vers OS4. | Demande -> IR -> bindings declaratifs non authentifies -> IR observation -> OS4/Sigma; HOLD conserve. |
| Qualification semantique | Non qualifiee. | Non qualifiee; inconnues, contradictions, champs manquants et provenance restent explicites. |
| OS3 / Oestrad | Client OSTradClient et producteur historique connus; source canonique Oestrad exacte inconnue. | Routes OS Trad, IR Candidate et OS Reverse exercees contre le producteur historique en loopback sandbox; pas de connexion de production. |
| KX108 / production | Aucun contrat d'action Product 1 raccorde. | Etat identique; aucun ticket, PRE ALLOW, ACT ou execution; FREEZE/RELEASE HOLD. |
FREEZE=HOLD. RELEASE=HOLD. Les resultats sont locaux et non souverains.

État évalué le 9 décembre 2026 à partir des entrées natives présentes. Cette matrice est séparée de la matrice des 105 dispositions constitutionnelles. « Démontré » désigne uniquement le comportement candidat de laboratoire indiqué, pas une mise en service client ou souveraine.

Sources directrices : `PRODUCT_1_GOVERNANCE_DEFINITION.md` à l’historique Obsidia Convergence (commit `9a303712bc597e116f7755eccb404faa15f98f98`); `docs/PLAN_CONVERGENCE.md` et `docs/GATES_G1_G2.md` au checkout local; UDIP V0 dans `obsidia-x108-proofs`, branche `codex/udip-domain-packs-v0`, commit `c15249aafd72c7e05c1adfa16cf3b516c20054d6`; CSSA/Monde, branche `codex/r12-f6-c3r-current-monde`, commit `fb15a44e7138b8e37b1ac9afa80390575ca10cbf`. Les versions X108 examinées décrivent un protocole SPEC_ONLY et un pack administration SCAFFOLD_ONLY, sans consommateur runtime utilisable.

Référence de périmètre fonctionnel et commercial actuelle : [`PRODUCT_1_PERIMETRE_FONCTIONNEL_COMMERCIAL_2026-12-09.md`](https://github.com/Eaubin08/obsidia-convergence/blob/8215e4d475df5c70e7715f655bfb14eaf7d861c4/PRODUCT_1_PERIMETRE_FONCTIONNEL_COMMERCIAL_2026-12-09.md), commit `8215e4d475df5c70e7715f655bfb14eaf7d861c4`. Les fonctionnalités ci-dessous doivent être interprétées sur cette trajectoire produit en trois niveaux, sans les confondre avec la maturité constitutionnelle.

| Niveau produit | Périmètre validé | Statut de cadrage |
|---|---|---|
| 1 — Gouvernance universelle | Diriger et gouverner les infrastructures, logiciels, agents et processus déjà utilisés par l’organisation, dans leurs permissions applicables. | Priorité d’achèvement pour la première commercialisation. |
| 2 — Intelligence organisationnelle et optimisation métier | Comprendre l’organisation, diagnostiquer des problèmes, proposer des améliorations et mesurer les résultats. | Inclus à la première sortie avec profondeur de démonstration progressive. |
| 3 — Autonomie infrastructurelle progressive | Construire, maintenir et réparer certaines capacités avec la stack native Obsidia. | Construction initiale bornée; l’autonomie totale et l’industrialisation de chaque métier ne sont pas des préconditions de sortie. |

| # | Fonctionnalité produit | Définition historique | Implémentation existante | Raccordement effectif | Accès client | Démonstration fonctionnelle | Construction manquante | Dépendance externe éventuelle |
|---:|---|---|---|---|---|---|---|---|
| 1 | Intégration universelle des domaines connus/inconnus | Définie dans Product 1/UDIP | Canonicaliseur OS4 d’observations et intake générique | CLI `product-intake` vers canonicaliseur structurel | CLI locale | Oui : domaine inconnu conservé comme candidat; règle non authentifiée reste non résolue | Chargeur/conformance de packs, sémantique métier vérifiée, véritable route vers contrat de domaine | Pack authentique et contrat propre au domaine |
| 2 | Traduction d’intentions/opérations en contrats canoniques | Définie | Canonicaliseur de demande Produit 1 ajouté à l’entrée CLI unifiée | Demande JSON → opération canonique hachée et marquée non authentifiée | CLI locale, stdin JSON | Oui : hash déterministe, validation stricte, champs d’autorité caller refusés | Liaison automatique à la règle, juridiction, mandat et mesures applicables | Politique/domaine reconnu pour qualification |
| 3 | Raccordement logiciels, API, agents et outils clients | Définie | Adaptateurs et interfaces existent par périmètre; pas d’adaptateur universel Product 1 démontré | Aucun parcours client générique de bout en bout | CLI locale seulement; API client non fournie | Non | Contrats d’adaptateur, authentification client, connecteurs, réponses et erreurs | Systèmes/API du client et leurs preuves d’identité/configuration |
| 4 | Administration des organisations | Définie | Company Model C0/C1, `organization-role-mandate`, C655 | CLI administrative native et contrats C655 candidats | CLI locale administrative | Oui en tests ciblés antérieurs; pas de démonstration de service multi-client | Parcours d’administration client authentifié et audit d’opérations | Émetteur organisationnel reconnu pour l’état réel |
| 5 | Utilisateurs, fonctions, responsabilités, permissions | Définie | Mandats/casquettes et qualification contextuelle C655/C875 | Résolution candidate des mandats; aucune permission hôte modifiée | CLI locale | Oui en laboratoire antérieur | Gestion des comptes et des changements organisationnels reliée à la source authentique de l’organisation | Preuves d’appartenance/mandat, selon politique |
| 6 | Délégation de tâches et missions | Définie | Délégations bornées par mandat parent | Cycle de mandat natif; délégation de tâches produit non raccordée | CLI administrative, non workflow client | Partiel : contraintes de délégation exercées; mission client bout en bout non démontrée | Consommateur des missions qui applique scope, échéance, révocation et reprise | Autorité délégante reconnue |
| 7 | Automatisation gouvernée des workflows | Définie | PRE/POST, Sigma/Guard, transactions candidates | Les rails existent mais pas de workflow produit intégral accessible au client | Pas d’entrée workflow client dédiée | Partiel en laboratoires P1, pas de workflow métier client complet | Orchestration de workflow par contrats natifs réutilisés, état/récupération et UI/API | Règles de workflow du domaine/client |
| 8 | Évaluation des propositions par Sigma | Définie | Sigma natif, avis `tooling_build` et autres contrats | `sigma-tooling` consultatif; aucun verdict ne donne autorisation | CLI locale | Oui pour avis tooling candidat; pas pour domaines client arbitraires | Adaptateur générique de proposition/mesures vers le Sigma qualifié du domaine | Règle reconnue, mesures et éventuelle attestation C132 |
| 9 | Construction/réparation via Obsidure | Définie | `scripts/obsidure_cli.py`, AgentObsidure et producteurs de propositions | Entrée Obsidure autonome; pas de chaîne de demande client canonique intégrée | CLI locale développeur | Oui pour production candidate de propositions seulement, non revalidé dans cette passe | Liaison typée intake→audit/proposition, références de preuves et statut à l’interface client | Fournisseurs locaux éventuels; approbation gouvernée avant toute écriture |
| 10 | Sélection des capacités et exécuteurs | Définie | Registre de runtime et agents spécialisés natifs | Découverte déclarative disponible, sélection pour opérations client non raccordée | CLI technique | Partiel | Résolveur de capacité par mandat/contexte/domaine et restrictions | Installations/outils du client et état de santé réel |
| 11 | Binder et permissions d’exécution | Définie | Binder/KX108 PRE et contrôles natifs | Présents dans les chemins gouvernés; pas consommés par `product-intake` | CLI technique seulement | Démonstrations candidates existantes; aucune activation réelle | Liaison de la demande canonique au descripteur d’action et au Binder sans adapter décision | Autorisation native applicable; pas de changement de permissions hôte |
| 12 | CLI et API client | Définie | CLI unifiée existante | `product-intake --stdin` ajouté; API serveur client absente | CLI locale | Oui pour intake via processus réel | API authentifiée, versionnée, quotas et isolation client | Déploiement/réseau/client |
| 13 | Attentes, refus et reprise | Définie | HOLD, BLOCK, R8 inspect/replay et états PRE/POST | Les refus s’expriment par les CLI natives; cycle client/réouverture non unifié | CLI locale | Oui pour refus/HOLD de rails existants; reprise produit non | Suivi d’état client, motifs, préconditions et reprise idempotente | Dépendances contextuelles selon action |
| 14 | Restitution des résultats | Définie | Reçus et rapports natifs ciblés | Résultats accessibles via les outils natifs, pas via interface client unifiée | CLI technique | Partiel | Schéma de résultat client stable et restitution des causes/proofs sans fuite | Connecteur et politique de confidentialité |
| 15 | Audit, preuves et replay | Définie | C675/Merkle, receipts, anti-rejeu et inspection R8 | Parcours P1 partiels natifs; aucun journal client global de workflows | CLI technique | Oui sur certains chemins candidats; non sur le parcours Product 1 complet | Liaison durable requête→évaluation→PRE→POST→replay et export client | Témoin externe pour garanties anti-rollback réelles |

## Compteurs Produit 1

- Fonctionnalités définies historiquement : 15/15.
- Accès produit client effectif créé ou confirmé dans cette passe : 1/15 (CLI locale d’intake).
- Démonstrations nouvelles de cette passe : 3 (canonicalisation stable, domaine inconnu conservé sans admission, injections d’autorité refusées); ce sont des tests du chemin d’intake et non des démonstrations de workflow métier complet.
- Fonctionnalités produit entièrement démontrées de bout en bout pour un client : 0/15.
- Packs UDIP runtime opérationnels retrouvés : 0; Administration demeure scaffold.
- API client authentifiée disponible : non.

## Limites de généralisation

Le modèle CSSA/Monde fournit des capacités propres à l’entreprise universelle et à ses règles de domaine. Elles ne sont pas promues en règles universelles. Une demande canonicalisée par `product-intake` reste une déclaration du client : aucun agent, organisation, mandat, preuve, règle Sigma ou autorisation n’est reconnue sur la base de cette seule entrée. L’étape suivante doit raccorder les consommateurs natifs authentiques au contrat canonique et maintenir HOLD seulement sur les dépendances de chaque opération.
