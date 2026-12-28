# Produit 1 — matrice de capacités cliente
## Etat operationnel au 14 decembre 2026

## Generalisation industrielle et frontiere native KX108 - 14 decembre 2026

| Famille | Raccordement qualifie | Limite / statut epistemique |
|---|---|---|
| JSON/XML et Python | Les parsers standard alimentent l IR STATE/FLOW/VALUE; AST et bytecode exposent COND/LOOP statiques ou observes. | Les claims de provenance UIA/DOM ne sont pas authentifies; le sens metier et la causalite ne sont pas infers. |
| HTTP/OpenAPI | Nouvel adaptateur HTTPX consomme le document OpenAPI, les operations, parametres, schemas, corps, statuts et erreurs observes. Deux apps locales testees, dont une sans instrumentation Obsidia. | Seulement requete/reponse observees; aucune transformation interne invisible ni etat durable infere. Echanges limites au loopback. |
| DOM/accessibilite/UIA | DOM, mutations, evenement click, arbre d accessibilite Chromium/CDP, proprietes et InvokePattern UIA lus; action UIA sur navigateur local controle. Structures encodees STATE/FLOW/VALUE et evenements en EVENT. | Laboratoire local controle; claims provider non authentifies; pas de reconnaissance graphique ni de semantique metier. |
| OS Reverse | Projection IR structurelle construite; client historique OSTradClient utilise. Tentative, confirmation transport, reponse et consommation sont distinctes. | Le backend historique recoit une requete, mais ne confirme pas l ingestion du graphe; projection_consumed=false. Aucune inversion OS3 revendiquee. |
| Frontiere readonly KX108 | IR verifie transporte dans le producteur historique ContextPacketV2; le check_x108_context_boundary natif passe sur son sous-ensemble de flags. | Lean ReadonlyBoundary est un modele formel separe. Le binding complet Lean, le mapping IR->Atom, l admission X108 et la conformite runtime ne sont pas etablis. KX108 mere intacte. |

Validation consolidee locale : **110 PASS, 24 sous-tests, 0 echec, 0 skip**. Validation Lean V1.1 fournie par le fondateur : Lean 4.36.0, warningAsError=true, exit 0, hash verifie. KX108_ONLY; FREEZE=HOLD; RELEASE=HOLD.


## Etat du checkpoint precedent IR Trace / OS3 - 101 PASS

| Axe | Etat qualifie | Limite explicite |
|---|---|---|
| IR L2 operations | Alphabet historique unique de 12 tokens preserve. Les 12 sont exerces dans le sous-ensemble local : STATE/VALUE/READ/WRITE/EVENT par probes; CALL/RETURN/ERROR/TIME/FLOW par trace; COND/LOOP par AST statique et observation d'opcodes. Validation structurelle, qualification de provenance selon le producteur declare et authenticite non attestee restent distinctes. | Cette qualification locale ne qualifie pas tout le pack interlangage, ne prouve pas une capture independante et n'authentifie pas l'origine. |
| AST / bytecode | AST Python et `dis` identifient les noeuds conditionnels et boucles; trace opcode observe les branches parcourues et iterations, y compris terminaison observee. | Limite au code Python execute en laboratoire CPython; aucun sens metier ni causalite unique infere. |
| OS Trad / OS3 | Client `OSTradClient` existant et producteur historique exerces en loopback. Le pont verifie le contenu IR, construit une projection structurelle effective et transmet le graphe projete avec provenance. | Reverse historique textuel; la projection structurelle est construite et preservee par le pont P1. OS3 n'est pas presente comme effectuant lui-meme l'inversion du graphe. Aucun endpoint de production connecte. |
| Chronologie | Collecte commune des probes et evenements du profiler; ordre monotone; phases BEFORE_CAPTURE, DURING_EXECUTION et AFTER_CAPTURE verifiees. Ordre partiel/inconnu conserve pour egalites ou temps absents. | L'ordre observe ne demontre pas la causalite a lui seul. |
| KX108 | Sources retrouvees : squelette Lean historique de frontiere de langage et descendants identiques de l'ingress readonly. | Aucun contrat de langage/action natif etabli, aucun mapping IR arbitraire, aucun raccordement a KX108 mere; aucun PRE ALLOW, ticket, ACT ou execution. |

Campagne ciblee consolidee : **101 PASS, 24 sous-tests, 0 echec, 0 skip**. KX108_ONLY; FREEZE=HOLD; RELEASE=HOLD.

| Couche | Implementation et raccordement | Qualification actuelle | Limites |
|---|---|---|---|
| A - Traduction structurelle | Product Intake JSON -> IR L2 structurel; profil local de traces Python et OS3 readonly consommes; JSON et XML parse par les bibliotheques Python standard; reconstruction JSON de l'arbre IR; IR d'observation consomme par l'adaptateur OS4 readonly. | 110 PASS et 24 sous-tests dans les suites P1 ciblees; pack IR historique verifie 9/9 fichiers par hash; copie du pack 13/13 fichiers identique. | XML lexical (prefixes, CDATA, commentaires, declaration) signale comme perte; UIA/DOM et API HTTP ne sont qualifiees qu'en laboratoire local, aucune connexion d'API de production.
| B - Qualification semantique | Contrat de domaine explicite et declaratif peut mapper des champs vers une observation OS4; contexte P1 natif prepare et lie aux references acteur/juridiction declarees. | Cas connu et domaine externe couvert; manquants, contradictions et injections refuses; Sigma/OS4 reste HOLD. | Le contrat client n'est pas authentifie; sens metier, identite, mandat, preuves et organisation ne sont pas qualifies.
| C - Canonicalisation Product 1 / KX108 | Product Intake produit `OBSIDIA_CANONICAL_PRODUCT_OPERATION_V1`, hache et marque non authentifiee. | Tests CLI et handoff OS4 readonly passes; KX108_ONLY conserve. | Aucun contrat d'action natif PRE raccorde; aucun ticket, PRE ALLOW, ACT ou execution.
| OS3 / Oestrad | OSTradClient P1 et routes historiques `/api/os-trad/translate`, `/api/ir/candidate`, `/api/os-reverse/project` retrouves; tests sandbox historiques rejoues. | OS3 routes historiques : 6 PASS en sandbox; integration loopback G575 revalidee dans la campagne locale 110/24; pack IR P34/P35 : 49 PASS dans le worktree historique. | Aucun service OS3 de production connecte; l'integration qualification reste confin?e a la sandbox loopback. La source canonique nommee exactement Oestrad n'a pas ete retrouvee; OS Trad reste une source candidate distincte.

Le pack `REVERSE_OS_INTERLANGUAGE_CANON_V1` est copie byte pour byte dans `assembly/g1_g2_runtime_v1/contracts/REVERSE_OS_INTERLANGUAGE_CANON_V1`. Le runtime charge et verifie le hash de sa specification, puis consomme l'alphabet IR de 12 tokens. Le manifest historique garde `runtime_allowed_now=false`; l'execution runtime qualifiee est limitee au sous-ensemble structurel implemente ci-dessus. L2.5, les projections symboliques et les assertions de sens ne sont pas declares qualifiees.

## Radar avant/apres fonde sur les preuves

| Axe | Avant cette passe | Apres cette passe |
|---|---|---|
| IR L2 structurel | Pack candidat hors runtime, sans consommateur P1 raccorde. | Pack copie 13/13 fichiers; JSON/XML -> IR structurel; trace des 12 tokens via probes, AST et opcodes; HTTP/OpenAPI generique; DOM/UIA local; pont consultatif vers le check readonly natif; projection IR OS Reverse avec etapes transport separees; OS4 consomme un IR valide en lecture seule. |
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
