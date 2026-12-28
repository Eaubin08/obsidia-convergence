# Produit 1 — matrice de capacités cliente
## Etat operationnel au 14 decembre 2026

## Etat operationnel courant du traducteur et des 15 fonctionnalites

Cet etat complete et prevaut sur les descriptions historiques plus bas. Il distingue definition, implementation, raccordement, demo locale, acces client et qualification operationnelle. Les nouveaux raccordements sont internes a G1/G2 et n accordent aucune autorisation d action.

| # | Implementation definie | Adaptateur/consommateur raccorde | Acces client | Integration runtime canonique | Qualification obtenue | Ecart restant |
|---:|---|---|---|---|---|---|
| 1 | Product Intake, IR L2, adaptateurs structurels | Routeur vers CPython AST/bytecode, lxml HTML, OpenAPI, SQLite EXPLAIN, pandas CSV/XLSX, PyArrow IPC, python-docx, pypdf; Pillow formats detectes dynamiquement | CLI locale | Integrations locales readonly; Pillow conversion bytes->bytes en memoire | 63 tests sur 4 suites; PNG->JPEG demontre; DOCX/PDF/CSV/XLSX/Arrow vers IR; 22 adaptateurs de famille et 1176 paires image disponibles | Paires image autres que PNG->JPEG non qualifiees; pertes lexicales/layout declarees; formats IR par primitive non canoniques |
| 2 | Canonicalisation Product Intake | Demande -> IR; contrat explicite -> Product Translator/OS4 readonly | CLI locale | Oui, readonly | Tests cibles; identite et references non authentifiees | Contrat, identite, juridiction, mandat |
| 3 | Traducteurs industriels et transformations natives | Moteurs disponibles introspectes et catalogue rafraichi a l appel; FFmpeg 425 formats et 579 filtres detectes mais pas raccordes | Aucun acces client distant | Adaptateurs family-level locaux; aretes Pillow decouvertes par OPEN/SAVE | 63 tests cibles passent; rejeu handler OS3 depuis la fermeture de dependances exportee: 1 passe supplementaire | FFmpeg ne transforme pas en runtime; OS3 reste une consommation structurelle locale, sans inverse causale ni endpoint production |
| 4 | Company Model C1, C655 | Company Model verifie puis route vers IR; intake admin readonly raccorde au prepareur natif de mandat de role | CLI administrative locale | Intake organisationnel readonly integre; C655 reste candidat/labo | 63 tests cibles passent, dont Company Model et consommateur constitutionnel | Identite/affectation authentifiees; aucun enregistrement souverain |
| 5 | Mandats et permissions contextuelles | Demande de role verifiee contre graphe C1 et mandat parent par le prepareur natif; C655/C675/C875 restent separes | CLI locale | Preparation candidate seulement; aucune permission activee | Tests de mandats, expiration/revocation et refus conserves | Preuves d identite, mandat parent reconnu et cycle natif qualifie |
| 6 | Delegations bornees | L intake transmet une demande explicite au prepareur natif; aucune delegation n est deduite du role | CLI administrative locale | Candidate readonly; pas de mission client executee | Expiration/revocation/limites testees dans les suites natives ciblees | Consommateur produit authentifie et resolution C875 avant usage |
| 7 | PRE/POST, Sigma, transactions candidates | Rails gouvernes; traducteur readonly | Aucun workflow client | Rails integres; routeur ne declenche pas d action | Pas de workflow client requalifie | Orchestration produit et contrat d action |
| 8 | OS4/Sigma | Observation IR -> OS4 readonly; operations/traces restent des representations candidates | CLI technique locale | Oui, observation explicite readonly | Tests OS4 et traduction IR cibles conserves | Aucun lien du signal readonly vers contrat d action etabli |
| 9 | Obsidure et producteurs de propositions | Non raccordes a Product Intake dans cette passe | CLI developpeur | Non integre a ce parcours | Qualification historique de propositions | Liaison intake->audit/proposition |
| 10 | Registre natif; selection allowlistee | Routeur selectionne les formats exacts; trace verifiee -> graphe candidat | Interne, pas d API client | Oui pour formats declares | Route/refus et graphe verifies | Pas de resolution operationnelle par capacite ou sante |
| 11 | Binder/KX108 PRE natifs | Types historiques Kernel Language importes dans binding Lean candidat; deux alphabets distincts | CLI technique | Binding formel de modele, pas runtime | Compilation Lean stricte; vecteurs formels compares au Python | Correspondance runtime et contrat natif d action non etablis |
| 12 | CLI intake existante | Routeur interne reutilise les fonctions natives | CLI locale; API authentifiee absente | Modules locaux G1/G2 | CLI historique, pas de deploiement client | API versionnee, quotas, isolation |
| 13 | HOLD/refus et recovery natifs | Refus exposes dans les sorties Product Translator | CLI locale | HOLD readonly; recovery client absent | Refus cibles, reprise non qualifiee | Suivi d etat et reprise idempotente |
| 14 | Recus/rapports et sorties structurees | Resultat Product Translator et OS4 readonly | Outils locaux seulement | Sorties internes | Demo locale, restitution client non qualifiee | Schema client et politique confidentialite |
| 15 | C675/Merkle/R8 et hash IR | Provenance, pertes, statuts; journal global absent | CLI technique | Traces locales, pas de chaine client | Integrite structurelle; anti-rollback externe non requalifie | Journal intake->PRE->POST->replay, temoin externe |

Compteurs inchanges : definitions 15/15; acces client effectif 1/15; parcours client end-to-end 0/15. Les demos structurelles et adaptateurs sont des qualifications locales de composants.



## Recentrage du traducteur universel ? 14 decembre 2026

Le contrat historique `REVERSE_OS_INTERLANGUAGE_CANON_V1` confirme l alphabet unique `VALUE, STATE, READ, WRITE, FLOW, COND, LOOP, CALL, RETURN, EVENT, TIME, ERROR` (SHA-256 `5df672eeb8c354747dcece451c118e9654622a334d7cf9487929df24d657bded`). Il ne specifie pas un schema complet de payload par primitive. Le graphe d operations ajoute est donc explicitement candidat P1, sans ajout ni renommage de tokens.

`OBSIDIA_IR_OPERATION_GRAPH_CANDIDATE_V1` convertit une trace verifiee en noeuds plus relations d ordre de capture, puis reconstruit exactement la trace et son empreinte. Les relations ne sont pas causales; CALL et WRITE ne sont pas executes. Les representations JSON/XML et la capture AST/bytecode existantes restent intactes.

La route OS3 G575 a ete raccordee a la projection candidate et valide maintenant son schema, l ordre, les relations non causales et les empreintes graphe/trace. Elle renvoie un recu lie a `source_ir_sha256`; l adaptateur P1 ne met `projection_consumed=true` que si ce recu et le digest concordent. La preuve execute le handler reel en processus isole, sans transport HTTP ni endpoint de production. La provenance reste declaree et non reauthentifiee.

Le binding Lean candidate importe les types historiques authentiques `Obsidia.KernelLanguage.KernelLanguageSignal` et `ReadonlyBoundary` sans les redefinir. Compilation stricte de la source historique et du binding: PASS. Les preuves du constructeur de frontiere, du refus IR non verifie et du refus de famille inconnue sont sans axiomes; l'appartenance de l'atome CONTEXT depend de `propext`. Des vecteurs JSON emis par Lean sont compares aux sorties Python. Cette comparaison ne prouve pas la conformite du runtime ni l admissibilite d une action KX108.

Qualification ciblee de la passe : 60 PASS, 0 echec, 0 skip. KX108_ONLY; KX108 mere intacte; FREEZE=HOLD; RELEASE=HOLD.

## Generalisation industrielle et frontiere native KX108 - 14 decembre 2026

| Famille | Raccordement qualifie | Limite / statut epistemique |
|---|---|---|
| JSON/XML et Python | Les parsers standard alimentent l IR STATE/FLOW/VALUE; AST et bytecode exposent COND/LOOP statiques ou observes. | Les claims de provenance UIA/DOM ne sont pas authentifies; le sens metier et la causalite ne sont pas infers. |
| HTTP/OpenAPI | Adaptateur HTTPX consomme OpenAPI, operations, parametres, schemas, corps, statuts et erreurs observes; l attribution des erreurs vise l operation courante et les suivantes sont marquees NOT_EXECUTED. Deux apps locales, dont une sans instrumentation Obsidia. | Echanges loopback. Query URL et champs sensibles des corps JSON sont occultes avec pertes declarees; texte arbitraire est explicitement omis. Aucune transformation serveur invisible inferee. |
| DOM/accessibilite/UIA | DOM, mutations, evenement click, arbre d accessibilite Chromium/CDP, proprietes et InvokePattern UIA lus; action UIA sur navigateur local controle. Structures encodees STATE/FLOW/VALUE et evenements en EVENT. | Laboratoire local controle; claims provider non authentifies; pas de reconnaissance graphique ni de semantique metier. |
| Reverse structurel | IR JSON et XML existant projette vers une structure cible compatible; types, relations, provenance declaree et pertes sont conservees; schemas non supportes refuses. | Roundtrip de structure JSON/XML verifie. Perte lexicale XML reste explicite. Ceci n est ni inversion causale, ni consommation/inversion par OS3. |
| Binding Kernel Language candidat | Nouveau constructeur Python et modele Lean candidat, distinct des 12 tokens IR et des 14 atomes historiques. Famille inconnue refusee; aucun mapping un-a-un. | La preuve Lean candidate satisfait les 12 champs de ReadonlyBoundary pour le constructeur et la famille inconnue. Axiomes observes: propext. Le binding canonique, la correspondance formelle Python/Lean et la conformite runtime restent non etablis. |
| Product Intake vers consommateur P1 | Routeur structurel allowliste les adaptateurs existants; demande Product Intake -> IR verifiable; contrat/contextes explicites -> Product Translator/OS4 readonly. | Pas de Binder, PRE, ACT ou requete mutante declenchee; contrats, mandats et preuves restent non authentifies. |
| Frontiere native KX108 | Producteur ContextPacketV2 et check_x108_context_boundary historiques passent sur le sous-ensemble de champs apres verification exacte du contenu; bool stricts. | La validation de sept champs Python ne prouve pas l ensemble de ReadonlyBoundary. Le nouveau binding formel est candidat et separe; aucune admission X108 ni conformite runtime. KX108 mere intacte. |

Validation consolidee locale de la passe courante : **128 PASS, 24 sous-tests, 0 echec, 0 skip** sur les suites ciblees incluant les trois contre-tests, le reverse JSON/XML, les deux handoffs IR readonly et le routeur Product 1. Validation Lean V1.1 historique fournie par le fondateur : Lean 4.36.0, warningAsError=true, exit 0, hash verifie. Le binding candidat est compile separement avec warningAsError=true; ses axiomes sont listes dans son rapport. KX108_ONLY; FREEZE=HOLD; RELEASE=HOLD.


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
| 1 | Product Intake, IR L2, adaptateurs structurels | Routeur vers CPython AST/bytecode, lxml HTML, OpenAPI, SQLite EXPLAIN, pandas CSV/XLSX, PyArrow IPC, python-docx, pypdf; Pillow formats detectes dynamiquement | CLI locale | Integrations locales readonly; Pillow conversion bytes->bytes en memoire | 63 tests sur 4 suites; PNG->JPEG demontre; DOCX/PDF/CSV/XLSX/Arrow vers IR; 22 adaptateurs de famille et 1176 paires image disponibles | Paires image autres que PNG->JPEG non qualifiees; pertes lexicales/layout declarees; formats IR par primitive non canoniques |
| 2 | Traduction d’intentions/opérations en contrats canoniques | Définie | Canonicaliseur de demande Produit 1 ajouté à l’entrée CLI unifiée | Demande JSON → opération canonique hachée et marquée non authentifiée | CLI locale, stdin JSON | Oui : hash déterministe, validation stricte, champs d’autorité caller refusés | Liaison automatique à la règle, juridiction, mandat et mesures applicables | Politique/domaine reconnu pour qualification |
| 3 | Traducteurs industriels et transformations natives | Moteurs disponibles introspectes et catalogue rafraichi a l appel; FFmpeg 425 formats et 579 filtres detectes mais pas raccordes | Aucun acces client distant | Adaptateurs family-level locaux; aretes Pillow decouvertes par OPEN/SAVE | 63 tests cibles passent; rejeu handler OS3 depuis la fermeture de dependances exportee: 1 passe supplementaire | FFmpeg ne transforme pas en runtime; OS3 reste une consommation structurelle locale, sans inverse causale ni endpoint production |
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


## Administration organisationnelle P1 ? 14 decembre 2026

Le parcours `intake_organization()` consomme le Company Model C1 historique, le routeur structurel Product 1 et le prepareur natif `prepare_company_role_mandate_candidate`. Les roles, relations, preuves et etats restent des revendications fournies; aucune authenticite, reconnaissance d organisation ou autorite n est inferee. Les dependances C655 (inscription), C675 (ancrage, si requis) et C875 (resolution contextuelle) restent explicites et non executees par cet intake. Les controles de tenant, d integrite, de permission injectee et de mandats parent expires/revoques sont qualifies dans des tests locaux.

Roundtrip JSON/XML : egalite structurelle qualifiee; egalite textuelle rapportee separement; pertes lexicales exposees.

Qualification de cette passe : 63 tests cibles passes; pas de mutation de registre, d activation, de PRE ALLOW ni d execution client. FREEZE=HOLD; RELEASE=HOLD.

## Composition industrielle et limites — 14 decembre 2026

Le catalogue `obsidia_translation_composition_v1.py` est un registre candidat local des chemins, car aucun registre historique de chemins de traduction n a ete retrouve dans le runtime. Il reutilise CPython `ast`/`compile`/`dis`, lxml HTML, SQLite `EXPLAIN QUERY PLAN`, les parseurs OpenAPI/HTTPX existants et l encodeur IR L2; aucune dependance n est installee par cette passe. Le routeur P1 selectionne quatre formats additionnels et compose chacun jusqu a IR.

13 aretes de traduction sont declarees dans le catalogue; 4 chemins multi-etapes depuis Python, HTML, OpenAPI et SQL convergent vers IR. Des projections inverses IR->HTML et IR->JSON sont limitees a la structure et reportent les pertes lexicales et de hash source. Les relations `COMPOSES_WITH_CANDIDATE` signifient seulement que le format de sortie declare egale le format d entree declare suivant; elles ne sont ni canoniques ni causales. Les operations AST, bytecode et SQLite sont statiques ou EXPLAIN en base memoire et n executent pas le programme ou la requete d entree.

Qualification de cette passe: 49 tests passes, 0 echec, 0 skip sur les quatre suites ciblees (composition, routeur produit, graphe IR, liaison IR/OS3). Cela ne remplace pas la qualification Windows anterieure des adaptateurs UIA/CDP/HTTPX et ne demontre aucun endpoint OS3 de production. Les compteurs fonctionnels Produit 1 restent inchanges. `KX108_ONLY`, `FREEZE=HOLD`, `RELEASE=HOLD`.

## Exploitation industrielle par familles — 14 decembre 2026

La decouverte locale est rafraichie a chaque appel et separe detection, disponibilite, raccordement, demonstration et qualification. Aucune dependance n a ete installee. Pillow expose 41 formats ouvrables et 28 enregistrables dans cet environnement; le catalogue forme 1176 paires possibles, dont une seule, PNG->JPEG, a ete qualifiee par conversion en memoire. pandas/openpyxl traitent CSV et XLSX; PyArrow lit/ecrit IPC; python-docx extrait paragraphes et tableaux; pypdf extrait le texte des pages; lxml exploite les arbres HTML. SQLite utilise EXPLAIN QUERY PLAN dans une base memoire.

FFmpeg est detecte; ses catalogues locaux publient 425 formats et 579 filtres, mais aucune transformation FFmpeg n est raccordee ou qualifiee. Pandoc, LibreOffice, ImageMagick, LLVM/Clang, protoc, wasm-tools et DuckDB ne sont pas detectes. Le nom Windows `convert` est ambigu et n est pas traite comme ImageMagick.

Le choix de chemin minimise d abord les pertes declarees, ensuite les limites d inversibilite, puis le nombre d aretes. Chaque composition verifie contrat de representation/type/schema et revalide les preconditions aval. Ces contrats restent candidats; leur egalite ne prouve pas une equivalence semantique. Les trois controles de verification d enveloppe refusent l injection d autorite, un resultat non lie a la derniere sortie et une rupture de digest intermediaire. L integrite interne n est ni authenticite ni rejeu.

63 tests passes, 0 echec, 0 skip sur les quatre suites ciblees; 1 rejeu OS3 supplementaire a partir du ZIP extrait. Compteurs Produit 1 inchanges: 15/15 definies, 1/15 avec acces client et 0/15 end-to-end. Les niveaux KX108_ONLY, FREEZE=HOLD et RELEASE=HOLD restent inchanges.

## Qualification industrielle par familles — mise à jour 14 décembre 2026

Le moteur conserve 22 adaptateurs familiaux et ajoute des interfaces de décodage, d'encodage et de normalisation Pillow. Le catalogue d'images expose 1 176 routes format-source/format-cible disponibles; aucune n'est qualifiée du seul fait de sa découverte. La campagne par profils a exécuté 154 cas représentatifs Pillow : 69 profils sont qualifiés dans les limites déclarées, les autres sont REFUSED ou non pris en charge pour ce profil. Les profils ne représentent pas le produit cartésien des couples entrée/sortie.

FFmpeg et FFprobe sont raccordés par un profil fixe WAV PCM mono 16 kHz/16-bit vers OGG Vorbis. Le profil synthétique a réussi la conversion dans un répertoire temporaire, la vérification FFprobe et la vérification de composition. Les catalogues détectés comprennent formats, muxers, demuxers, codecs, encodeurs, décodeurs et filtres. Sur cette machine : 425 formats, 186 muxers, 374 demuxers, 549 codecs, 249 encodeurs, 562 décodeurs et 579 filtres. La conversion OGG est destructive et ne s'exécute que dans le contexte LABORATORY avec approbation explicite des pertes.

La recherche conserve les états alternatifs par représentation, contrat, type, schéma et propriétés de profil. Le contre-test A→B1/B2→C démontre que le chemin valide n'est pas éliminé par un chemin moins coûteux mais incompatible. PNG RGBA→JPEG exige une politique de composition explicite, un fond RGB et l'approbation de la perte alpha; aucune suppression automatique de transparence n'est permise. Les préconditions et transitions de propriétés sont vérifiées dans l'enveloppe.

Campagne consolidée : 69 PASS, 0 échec, 0 erreur, 0 skip sur les quatre suites ciblées. Les six fixtures historiques `p1_kx108_historical` (ContextPacketV2 readonly ingress/boundary et provenance) sont incluses au pack pour restaurer les rejeux précédemment incomplets.

Les compteurs Produit 1 restent inchangés. Les conversions démontrées sont limitées aux profils rapportés et aux données synthétiques/locales. Les moteurs non présents restent UNSUPPORTED; les transformations non exécutées restent disponibles ou déclarées sans qualification. KX108_ONLY, FREEZE=HOLD, RELEASE=HOLD.


## Resolution multimoteur et profils directionnels ? 14 decembre 2026

La qualification Pillow separe 42 profils decodeur (21 testes et qualifies; 21 sans fixture locale, classes FIXTURE_UNAVAILABLE) et 28 profils encodeur (21 profils qualifies, dont PALM en profil de sortie entete seulement; aucun roundtrip PALM revendique). Les formats sont testes selon leurs contraintes de profil, dont ICO 32x32, BLP palette, XBM/MSP monochrome et ICNS 1024 natif. Aucun produit cartesien source/cible n est declare qualifie.

Les profils fixes FFmpeg WAV/OGG, PNG/WEBP sans perte (egalite pixel RGBA, octets et metadonnees differents) et le compositeur PNG RGBA/JPEG avec politique de perte explicite ont passe. Le test de repli multimoteur a conserve le refus concret du premier moteur puis valide le second. Le paquet de reconstruction source exige le consentement de conservation; il est RESTORE_FROM_PRESERVED_SOURCE, pas un inverse intrinseque.

Regression ciblee IR / routeur / composition : 55 PASS, 0 echec, 0 erreur, 0 skip. Rejeu du test de composition depuis le ZIP extrait : 31 PASS, 0 echec, 0 erreur, 0 skip. Voir P1_CONSOLIDATION/07_VALIDATION/P1_TRANSLATOR_MULTIMOTOR_RESOLUTION_20261214.json et son manifeste. Compteurs d acces client inchanges; KX108_ONLY, FREEZE=HOLD, RELEASE=HOLD.


## Addendum de qualification industrielle Windows / Ubuntu WSL2 ? 14 decembre 2026

La campagne actuelle a execute 93 tests cibles (0 echec, 0 erreur, 0 skip). Le meme moteur de composition et le meme alphabet IR historique ont qualifie 12 profils GCC/binutils Windows MinGW et 13 profils GCC/binutils Ubuntu WSL2, puis deux compositions croisees : COFF/PE cible Windows -> IR partage -> JSON WSL, et objet ELF WSL -> IR partage -> JSON Windows. COFF et ELF restent incompatibles comme binaires directs. Aucun programme compile n a ete execute ou lie.

Le guest WSL est Ubuntu 24.04.4, WSL2 2.7.3.0, noyau 6.6.114.1, x86_64. Pygments, Markdown-it, PyYAML, Node syntax-check, /proc et les metadonnees POSIX sont raccordes en readonly ou en analyse sans execution du source. Le profil de qualification enregistre 36/36 profils multiplateformes et 42/49 profils Pillow dans les versions Windows indiquees par chaque empreinte d environnement. WSL ne vaut pas qualification Linux native; macOS, Android et iOS restent non detectes/non qualifies.

Estimation apt locale, sans installation : clang+llvm 77.5 MB telecharges / 368 MB disque; gdb+strace 5.549 / 14.5 MB; pandoc 27.1 / 200 MB; wabt+binaryen 5.794 / 40.3 MB. La campagne et son plan sont detailles dans P1_CONSOLIDATION/07_VALIDATION/P1_MULTIPLATFORM_WSL2_CAMPAIGN_20261214.json. KX108_ONLY; FREEZE=HOLD; RELEASE=HOLD.

Rejeu independant depuis le ZIP extrait : 69 tests de composition passes, 0 echec, 0 erreur, 0 skip. Le ZIP et son manifeste integrent ce recu; voir P1_TRANSLATOR_MULTIPLATFORM_EXTRACTED_REPLAY_20261214.xml.


## Convergence industrielle LLVM / MLIR / WASM ? 14 decembre 2026

Le runtime canonique compose des sorties LLVM natives entre LLVM IR, bitcode, IR optimise, assembleur, objets ELF, symboles, desassemblage et metadonnees. Les contrats d entree/sortie conservent les re?us natifs pour permettre la composition; les programmes et objets ne sont pas executes.

Les lecteurs Pandoc sont selectionnes par le contexte, puis controles au moyen de marqueurs structurels distinctifs dans l AST et du re?u natif. La campagne utilise 12 profils lecteur/redacteur. MLIR est exerce sur des operations representatives de 11 profils et 44 dialectes sont decouverts; cela ne qualifie pas integralement ces dialectes. LLVM expose 318 noms de passes; 64 profils bornes sont executes sur les fixtures retenues, dont 59 qualifi?s.

Le backend LLVM wasm32 a produit un objet relocatable inspecte par WABT dans une chaine LLVM?WASM_OBJECT?WABT. `wasm-ld`/`lld` ne sont pas disponibles dans le profil courant : aucun module final lie n est revendique.

Une projection candidate relie les instructions LLVM explicitement presentes aux tokens IR historiques VALUE, FLOW, READ, WRITE, CALL, RETURN et COND. Les autres primitives restent non representees dans ce sous-ensemble. Les relations sont candidates, sans execution, comprehension semantique ni causalite. La construction n autorise aucune action.

Qualification locale de la suite d integration et profils d?taill?s : P1_CONSOLIDATION/07_VALIDATION/P1_TRANSLATOR_LLVM_MLIR_WASM_CONVERGENCE_20261214_QUALIFICATION.json et P1_TRANSLATOR_LLVM_MLIR_WASM_CONVERGENCE_20261214_TARGETED_FINAL.xml. Perimetre WSL2 Ubuntu uniquement, non equivalent a Linux natif. KX108_ONLY; FREEZE=HOLD; RELEASE=HOLD.


## Native operational projections / 14 December 2026

LLVM IR now uses the LLVM C API parser and native module iterators for a candidate operational projection. MLIR uses the verified generic operation printer; WebAssembly uses WABT validation and native disassembly. All mappings remain candidate bindings. The current targeted suite reports 89 PASS, 0 failures, 0 errors, 0 skips. No code or module was executed. MLIR coverage remains 11 representative profiles of 44 discovered dialects; LLVM pass coverage remains 59 qualified of 64 sampled. KX108_ONLY; FREEZE=HOLD; RELEASE=HOLD.


## Convergence operationnelle native LLVM / MLIR / WebAssembly - 14 decembre 2026

Le binding LLVM C API verifie le module avec `LLVMVerifyModule` avant projection, retourne les diagnostics sans arreter le processus et represente les successeurs des terminateurs natifs pris en charge, dont `invoke`. Le test de non-dominance est refuse avec diagnostic natif. La projection statique ne pretend pas a l execution.

WABT conserve les entrees natives des sections de module (types, imports, fonctions, tables, memoire, globals, exports et code) et projette des relations candidates de regions `block`/`loop`/`if`, `else`, branches par profondeur et appels directs. La reconstruction WAT reste bornee aux profils pris en charge; les modules avec sections importees, memoire, table ou globals sont refuses par le reconstructeur actuel. Aucun module n est instancie ou execute.

La chaine LLVM IR -> objet WASM relogeable -> `wasm-ld` 18.1.3 -> module lie -> validation WABT -> WAT -> validation du reencodage a ete qualifiee sur fixture. La reconstruction depuis les enregistrements operationnels WABT et la validation native reussissent pour le profil borne; ce resultat n est ni une identite octet a octet, ni une reconstruction du code source original.

MLIR separe desormais les portees de fonctions/regions exercees et ne relie pas des noms SSA homonymes de fonctions independantes. Les cas de portees imbriquees non resolus restent explicitement inconnus; aucun binding C MLIR exploitable n a ete detecte dans le profil courant.

EVENT et TIME sont captures par l evenement DOM Chromium et son horloge monotone de performance sur interaction de laboratoire UIA; ERROR est represente a partir de diagnostics natifs LLVM et des erreurs verifiees des traces. Les douze noms IR sont utilises par des producteurs complementaires, mais toutes les primitives ne sont pas couvertes par chaque famille et les relations restent candidates. Aucun lien temporel ne vaut preuve de causalite.

Qualification consolidee : 122/123 tests passent dans la campagne complete; un controle UIA a observe un compteur a 2 au lieu de 1, puis le rejeu isole du meme test a reussi (1/1). L assertion n a pas ete affaiblie. La campagne est rapportee comme partielle avec un defaut intermittent de fixture/UIA encore a stabiliser. KX108_ONLY; FREEZE=HOLD; RELEASE=HOLD.


## User pathways and operational reverse ? 2026-12-14

Consolidated runtime suites: **124 PASS, 0 failures, 0 errors, 0 skips**. Five consecutive controlled Chromium/UIA replays passed with one Invoke call each and the assertion unchanged. The earlier count=2 failure was not reproduced under instrumented runs; its original cause is **not established**. DOM-to-HTML is a bounded structural projection through the existing serializer; it does not restore original lexical HTML, CSSOM/layout, or rendering. A controlled file transition was observed through strace in Ubuntu WSL2; this is not native Linux desktop qualification. D-Bus was discovered, but no AT-SPI application object was qualified. UIA-to-DOM object identity remains unestablished. See the user pathway matrices and qualification report under `P1_CONSOLIDATION/07_VALIDATION`. KX108_ONLY; FREEZE=HOLD; RELEASE=HOLD.


## Application model discovery and user reverse ? 2026-12-15

The full prior translator suite plus six application-model tests passes: **130 PASS, 0 failures, 0 errors, 0 skips**; fresh extracted-package replay: **8 PASS**. COM TypeLib/ITypeInfo, Windows WinMD metadata, D-Bus introspection and fixed read-only ListNames, and Gio/GIRepository metadata are now connected to the existing IR L2 representation; D-Bus contracts also reconstruct to standard introspection XML with structural roundtrip. COM/WinRT/GI members were not invoked. UIA patterns remain advertised capabilities unless a controlled test invoked them. The 8ca9 trace omitted from the predecessor ZIP is recovered and the five old JUnit links are timestamp-matched; the historic count=2 remains unexplained. IDispatch dynamic resolution, generic Win32 messages, ETW, AT-SPI application objects, Qt, UNO and Office application models remain unqualified. See P1_APPLICATION_MODEL_FAMILY_MATRIX_20261215.json, P1_APPLICATION_MODEL_JOURNEYS_MATRIX_20261215.json and P1_UIA_TRACE_RECONCILIATION_20261215.json. KX108_ONLY; FREEZE=HOLD; RELEASE=HOLD.


## Mise à jour — modèles applicatifs et Reverse utilisateur (2026-12-15)

- **Découverte de contrats** : 435 TypeLib COM recensées, 397 fichiers uniques testés, 391 métadonnées lues, 6 refus documentés; 20/20 WinMD lus; 21/21 espaces GI présents lus.
- **Traduction opérationnelle** : projections candidates vers les 12 tokens IR ajoutées pour COM, WinRT, GObject/GI, D-Bus, UIA et AT-SPI. Les méthodes et actions découvertes restent déclaratives tant qu'elles ne sont pas observées.
- **Parcours D-Bus de laboratoire** : contrat Gio natif → appel fixe sur service synthétique → retour, signal et propriété; aucun autre service ni aucune méthode arbitraire.
- **AT-SPI** : bindings et capture native raccordés; le registre n'a aucun propriétaire actif et le desktop ne contient aucun objet accessible dans cette session. Le parcours d'action d'application reste non qualifié.
- **Reverse D-Bus** : root node, annotations, hiérarchie et signatures préservés pour le sous-ensemble supporté; attributs inconnus et noms de méthodes ambigus refusés.
- **Limites** : COM/WinMD/GI qualifient les lectures de métadonnées, pas l'activation ou le comportement des composants. Les 130/130 du pack précédent restent une preuve historique; la campagne ciblée actuelle est 61/61.
- **Autorité** : KX108_ONLY; FREEZE=HOLD; RELEASE=HOLD.
- **Windows ETW** : 1,224 noms/GUID détectés; six manifestes fixes lus, 2,792 descripteurs; aucune session ni donnée d'événement capturée.

## IR structural expressivity research (2026-12-15)

The application corpus now drives a finite-corpus sufficiency study (137,804 raw descriptors, not unique or qualified capabilities). The 12 historical tokens remain unchanged. Candidate graph verification checks complete node/relation fields, deterministic IDs, known relation domains and optional exact reprojection against the source model. The result is a tested P1 candidate binding, not a canonical grammar or authenticity proof. New targeted run: 70/70 PASS. Universal sufficiency and new-token irreducibility remain OPEN. See `P1_CONSOLIDATION/07_VALIDATION/P1_IR_SUFFICIENCY_20261215/IR_SUFFICIENCY_RESEARCH_REPORT.md`.


## IR grammar / application sufficiency continuation - 15 December 2026

The historical 12-token IR alphabet remains unchanged. This pass adds an isolated typed grammar candidate with percent-escaped scoped identities, native scalar/container types, operator descriptors, typed relation domains, explicit epistemic phases, constraints, ordered operands, loss boundaries and structural reverse for bounded JSON-compatible contract trees. The application projection verifier now rejects duplicate IDs before dictionary insertion and rejects undeclared node kinds, epistemic statuses and relations after digest recomputation; declared extensions are explicitly partial and unqualified.

The independent Codex 2 archive was verified read-only (SHA256 92878b899de7f03d1ec4fc0ab8d8abe445a274e0a25d2910606d49b444240cb0). Its 8 counterexamples and the 18 Codex 1 cases are preserved as 26 variants grouped into 23 distinction classes. No source was integrated from the Codex 2 worktree. Models A/B/C are compared; no new canonical token is adopted and no universal sufficiency or irreducibility claim is made.

Qualification: 175 PASS, 0 failures, 0 errors, 0 skips across the application-model, grammar, IR, reverse, trace, sufficiency and composition suites. Lean 4.36.0 strict compilation passed for the bounded candidate model; runtime Python conformance is not formally proven. A WSL fallback import path was corrected and its five affected tests pass.

AT-SPI bindings, bus and registry are available, but GTK 4 is not installed and no controlled accessible GTK application has been qualified. APT simulation proposes 13 packages, 20.21 MiB installed and 5.09 MiB downloaded; no packages were installed. KX108_ONLY; FREEZE=HOLD; RELEASE=HOLD.


## IR binary representation and transformation-learning campaign (15 December 2026)

The canonical twelve-token alphabet is preserved. Candidate grammar coverage now exercises 12/12 token productions. The candidate ADD/SUB rule is limited to arbitrary-precision integers; bounded overflow and floating-point operator semantics remain open. The u8 low-to-high bit/octet mapping was exhaustively checked over 256 values. Signed i32, strict UTF-8 and an IEEE binary32 rounding profile were exercised under explicit contracts.

The relation algebra is partial and candidate-only; it does not derive causality from order. A provenance-bearing transformation-law registry checks representation seams and propagates preconditions and losses. The bounded learning demonstration extracts named standard-library profiles and reuses them in two tested compositions; it is not autonomous inference. Current consolidated qualification: 185/185 PASS; targeted grammar: 20/20 PASS; Lean 4.36.0 strict compile: PASS. No universal sufficiency, minimality, runtime binding proof or new canonical primitive is claimed.


## Formation-law extraction and binary representation convergence — 2026-12-15

Current relevant suites: **192 PASS, 0 failures, 0 errors, 0 skips**; targeted grammar and native-formation suites: **27/27 PASS**. The integer-to-float codec now records conversion rounding before target encoding, retains a source-value digest, and reports intermediate and target-width losses separately. Transformation composition refuses the reproduced contradictory seam; unsupported predicates remain OPEN, and PROFILE_TESTED is limited to locally replayed profiles. Two CONTROL_SUCCESSOR edges derive only a `CONTROL_REACHABILITY_CANDIDATE`, never an observed immediate successor.

Native metadata was re-read through COM, WinMD, GIRepository and an allowlisted set of ETW manifests; these are structural descriptor counts, not executable capability qualifications. Gio performed 34 typed D-Bus endian roundtrips and rejected two invalid header profiles; no D-Bus call was sent. Lean 4.36.0 strict compilation passed for the bounded bit-list/Fin bridge; this proves no Python runtime binding. Codex2 archive was hash-verified read-only. The canonical 12-token IR alphabet remains unchanged; universal sufficiency, minimality and autonomous learning are not claimed. KX108_ONLY; FREEZE=HOLD; RELEASE=HOLD.


## Structural learning and application convergence — 2026-12-15

- Regression campaign: **208 PASS, 0 failures, 0 errors, 0 skips** across the selected IR, application-model, reverse, UI/DOM, OpenAPI and composition suites.
- Native metadata re-read: **154,969 descriptor records**, **15,282 observed family-local shapes**; recurrence is empirical, not a universal law proof.
- GTK4/AT-SPI under WSLg: registry owner observed on the AT-SPI bus; controlled click, GObject signal, state transition and accessible event observed. Persistent widget identity is not established.
- Gio D-Bus: 34/34 bounded binary profiles pass, generated invalid candidates are rejected, and the typed IR-tree reconstruction does not retain source blobs or send messages to the bus.
- Codex2 interop: exact equality AST seam was profile-tested; unsupported interval predicates remain opaque. Codex2 archive was read-only.
- No canonical IR token added; KX108_ONLY, FREEZE=HOLD, RELEASE=HOLD; no commit/push/reset/stash.


---
## MISE À JOUR DU 24/12/2026 (état intégré dans `main`) — l'historique ci-dessus est conservé
Les lignes datées du 14/12 décrivent l'état de l'époque. État actuel, par fonctionnalité (source : `P1_CAPABILITY_REGISTRY.json`, `P1_FEATURE_JOURNEYS.json`) :
| N° | Fonctionnalité | Ce qui a changé depuis le 14/12 | Reste |
|---|---|---|---|
| 3 | Traducteurs industriels | commande dédiée `fonctions traducteurs catalogue|traduire|relire` ; sorties scellées et relues | pas d'accès client distant |
| 4-5 | Organisations, acteurs | création et modification de déclarations (`fonctions organisation`), historique chaîné, restauration, diagnostic | identité non authentifiée |
| 6 | Délégation et missions | déclaration, modification versionnée, mission bornée native persistante | pas d'effet réel |
| 7 | Workflows | `fonctions workflow` sans serveur : création, modification, validation, affectation candidate ; exécution = HOLD | pas de workflow client |
| 9 | Construction / réparation | `fonctions projet` : contrat BUILD09 versionné, affectation, mandat, préparation Obsidure en mémoire | application réelle = KX108 + humain |
| 10 | Sélection des capacités | résolveur non souverain par mandat, domaine, droits, ressources, santé | pas de santé distante |
| 13 | Attentes, refus, reprise | reprise effective (HOLD, décision humaine, checkpoint, redémarrage) | laboratoire |
Aucune de ces évolutions ne confère d'accès client réel ni ne lève un HOLD : compteurs officiels inchangés (accès client 1/15, bout en bout 0/15).
