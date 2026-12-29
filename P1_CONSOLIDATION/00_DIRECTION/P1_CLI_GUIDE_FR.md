# Guide simple : utiliser P1 au terminal

Tout part d'un seul fichier : `assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py`. Python 3.11 ou plus, Windows. Aucun serveur, aucune interface, aucun effet chez un client.

## Les 3 réflexes
1. **Voir ce qui existe** : `python obsidia_p1_cli_v1.py zones` (les 9 zones) puis `python obsidia_p1_cli_v1.py commandes` (les 15 fonctionnalités, avec leurs commandes réelles et leurs états).
2. **Voir P1 fonctionner** : `python obsidia_p1_cli_v1.py demo` (36 étapes, ≈ 10 minutes, travaille sur une copie jetable, rien n'est modifié). Ajoutez `--pause` pour avancer étape par étape.
3. **Comprendre un refus** : un résultat **HOLD** n'est pas une panne. Il veut dire : « il manque une preuve, je n'agis pas ». C'est voulu. La décision appartient uniquement au noyau KX108 ; ni la CLI, ni Sigma, ni l'interface ne décident.

## Les zones
| Zone | À quoi elle sert | Exemple |
|---|---|---|
| `admin` | Fondateur, confiance, vérificateurs, PRE/POST, transactions | `admin pre status` |
| `organisation` | Organisation, acteurs, rôles, affectations (lecture seule) | `organisation --help` |
| `gouvernance` | Noyau de gouvernance : état, domaines Sigma, preuves | `gouvernance status` |
| `approbation-pre` | Confirmation humaine d'une demande PRE | `approbation-pre --help` |
| `produit` | Parcours produit (serveur local requis) | voir `START_P1_PRODUCT.ps1` |
| `qualification` | Fiches des 27 fonctions et rejeu de leurs tests | `qualification fiche C04`, `qualification verifier C04` |
| `rejeu-consolide` | Qualification S34 contre le runtime consolidé | `rejeu-consolide --suites g4o` |
| `rejeu-s34` | Qualification historique S34 dans ses conditions d'origine | `rejeu-s34 --sources <dossier>` |

## Les 6 états d'une fonctionnalité
Disponible · Qualifié en sandbox · Appelable en CLI · Autorisation requise · Refus légitime observé · Non construit. Ils s'affichent avec `commandes`.

## Rejouer les preuves (≈ 10 minutes, sans toucher au dépôt)
`python obsidia_p1_cli_v1.py rejeu-consolide` : copie le runtime dans un dossier jetable, vérifie 56 empreintes, rejoue D7 (+ régression D5), D6 et 14 scénarios G4O. Résultats attendus : D7 30/30, D5 63, D6 16, G4O 14.

## Ce que seul le Fondateur peut faire
- Rejouer le test qui relit **votre** enregistrement PRE avec **votre** clé K1 : voir `P1_FOUNDER_REPLAY_COMMANDS.md`. Ne copiez jamais votre clé.
- Décider de la promotion dans `main` : voir `P1_FINAL_RECEIPT.json` (commande préparée, jamais exécutée par l'assistant).

## Ce qui n'est pas construit
Six capacités (C16 raccordement, C19, C20, C22, C26 indépendante, C27) : voir `P1_SIX_CAPABILITIES_RESEARCH.md`.

## Nouveau : la zone `fonctions` (parcours complets, sans serveur ni interface)
Toutes les commandes s'écrivent `python obsidia_p1_cli_v1.py fonctions …`. Le dossier de travail de laboratoire est `~/.obsidia_p1_lab` (option `--base` pour en changer).

| Je veux… | Commande |
|---|---|
| Créer une organisation de laboratoire | `fonctions organisation modele --sortie org.json` |
| Y ajouter un acteur, un service, une ressource | `fonctions organisation ajouter acteur actor:martin --entree org.json` |
| Affecter un acteur à une fonction | `fonctions organisation affecter --acteur actor:martin --fonction function:comptable --entree org.json` |
| La consulter, vérifier une habilitation | `organisation overview|actors|assignments|eligibility --input org.json --at 2026-12-15T10:00:00Z` |
| Faire un diagnostic (niveau 2) | `fonctions diagnostic --entree org.json` |
| Traduire un document ou du code | `fonctions traducteurs traduire --format PYTHON_SOURCE --fichier code.py` (liste : `traducteurs catalogue`) |
| Choisir la capacité d'un format dans un mandat | `fonctions capacites resoudre --format CSV_BYTES --mandat mandat.json --domaine mon-domaine [--ressource tool:desk] [--ecriture]` (`--ecriture` n'est qu'une demande : elle n'accorde jamais de droit) |
| Créer, modifier, valider un workflow | `fonctions workflow creer --nom X --etapes a,b,c` puis `modifier`, `valider`, `lister`, `executer` (= HOLD) |
| Préparer une construction (niveau 3) | `fonctions construire --besoin besoin.json --mandat mandat.json` |
| Déclarer une mission dans l'organisation | `fonctions mission declarer mission:x --objectif "…" --responsable actor:ada --candidats actor:martin --ressources tool:desk --entree org.json` |
| Créer une mission bornée persistante (laboratoire) | `fonctions mission creer NOM --objectif "…" --chemins notes.txt --mandat-ref fondateur:mandat` puis `mission etat NOM` |
| Suspendre, décider, reprendre | `mission suspendre NOM --raison … --question … --option A --option B` · `mission decision NOM --option A --ref-humaine fondateur:ref` · `mission reprendre NOM` · `mission verifier-reprise NOM` |
| Modifier une mission déclarée (nouvelle version) | `fonctions mission modifier mission:x --entree org.json [--responsable A] [--ajouter-candidat A] [--retirer-candidat A] [--ajouter-ressource R] [--echeance ISO] [--objectif "…"]` |
| Voir l'historique, comparer, revenir en arrière | `fonctions organisation historique|comparer --v1 1 --v2 3|restaurer --version 2 --entree org.json` (rien n'est supprimé) |
| Affecter un acteur candidat à une étape de workflow | `fonctions workflow affecter ID --etape revue --acteur actor:ada --organisation org.json` |
| Persister et relire un candidat (intake, traduction, plan) | `fonctions intake --fichier demande.json --sortie c.json` · `fonctions relire c.json` · `construire … --sortie plan.json` |
| Vérifier un témoin anti-rollback externe (C26) | `fonctions ancrage contrat` · `ancrage enregistrer --etat org.json --temoin t.json --cle-publique-b64 K` (indépendance non démontrée) |
| Qualifier mon test K1 (Fondateur) | `fonctions fondateur k1-etat` puis, vous seul : `fonctions fondateur k1-rejouer --confirmer` |
| Créer un projet de construction/réparation (F9) | `fonctions projet creer NOM --objectif "…" --operation CONSTRUCT --sources chemin/cible.py --protegees sigma/guard.py --fonctions f1` |
| Consulter, modifier, comparer ses versions | `projet voir NOM [--version N]` · `projet modifier NOM --objectif "…" [--ajouter-source P]` · `projet comparer NOM --v1 1 --v2 2` |
| Affecter un exécutant candidat | `projet affecter NOM --executant actor:lin --organisation org.json` (déclaration liée à une version du contrat ; jamais une autorisation) |
| Vérifier le mandat et les capacités | `projet verifier NOM --mandat m.json` (opération, format, droits, expiration ; C132, EAH et binder restent en HOLD) |
| Préparer le candidat par Obsidure, puis consulter | `projet preparer NOM --cible chemin/cible.py --source-fichier candidat.py` · `projet resultats NOM` (rien n'est écrit dans le dépôt) |
| Voir le périmètre commercial (3 niveaux, 16 domaines) | `fonctions offres perimetre [--domaine CRM]` |
| Voir les 124 SKIP historiques, un par un, et leur qualification | `fonctions skips` · `fonctions skips --fichier test_k1_governed_singlewrite_v1.py` · `fonctions skips --scenario test_07` |
| Rejouer les campagnes S35-A (corps d'origine des 124) sur le runtime consolidé | `obsidia_p1_cli_v1.py rejeu-consolide --suites s35` (≈ 8 min, Windows) |
| Analyser une structure, mesurer un gain en laboratoire, comparer des candidats (C19, BUILD08) | `fonctions optimisation analyser MODELE.json` · `mesurer MESURE.json` · `comparer CANDIDATS.json` |
| Préparer un candidat de construction/réparation et le TESTER dans un bac à sable (C20, BUILD09) | `fonctions projet preparer NOM --cible C --source-fichier F [--operation creer\|ajouter-fonction\|modifier-fonction] [--fonction N] [--source-actuelle A] [--tests CAS.json]` |
| Modifier une mission bornée déjà créée (F6) | `fonctions mission remplacer NOM --nouveau NOM2 --raison R [options]` (successeur lié ; l'ancienne est close par l'abandon natif) |
| Garder une session de mémoire après un redémarrage (C16) | `fonctions memoire creer --session S --relation … --persister` puis `fonctions memoire session-retrouver --session S` |
| Voir ce qui reste (construction / décision humaine / infrastructure externe) | `fonctions reste [--nature DECISION]` |
| Lire la procédure K1 en français | `fonctions fondateur k1-procedure` |
| Obtenir la référence canonique des fonctions (pour l'interface) | `fonctions reference [--json | --ecrire DOSSIER]` · fichiers : `P1_FUNCTION_REFERENCE_FR.md` et `_V1.json` |
| Vérifier les 150 critères de couverture | `fonctions criteres` |
| Détecter une restauration (témoin externe) | `fonctions ancrage fraicheur --etat org.json --temoin-courant t.json --cle-publique-b64 K` |
| Préparer la structure d'une offre | `fonctions offres modele --segment B2B --sortie offre.json` puis `offres verifier offre.json` (aucun prix inventé) |
| Créer et reprendre un checkpoint de mémoire | `fonctions memoire creer --session S --relation src,cible,DIRECT,STRONG,preuve` puis `lister`, `voir`, `reprendre` |
| Vérifier les 15 fonctionnalités d'un coup | `fonctions parcours` (ou `fonctions parcours 7`) |

Un mandat de capacités est un petit fichier JSON (pour un projet de construction, ajoutez `allowed_operations` et le droit `BUILD_CANDIDATE`) : `{"mandate_id":"m1","allowed_formats":["CSV_BYTES"],"domains":["mon-domaine"],"rights":["READ"],"resources":["tool:desk"],"expires_at":"2099-01-01T00:00:00+00:00"}`. Sans mandat valide, la sélection est refusée : c'est voulu.

## Fonctionnalités commerciales : état au 23/12/2026
Chacune a un parcours réel rejoué par `fonctions parcours` (15 sur 15 conformes ; `fonctions criteres` audite les 150 critères : statut valide et preuve écrite) et des critères de contrat (création, consultation, modification, affectations, préparation, contrôles, résultat, persistance, reprise, preuves) classés « démontré », « non applicable » ou « non démontré » dans `P1_FEATURE_JOURNEYS.json`.
- Complètes au terminal sur leur périmètre : 3 Traducteurs industriels · 4 Administration des organisations (création, modification, consultation, diagnostic) · 5 Utilisateurs, fonctions, permissions · 7 Workflows (graphe candidat) · 10 Sélection des capacités (résolveur par mandat, santé réelle).
- Lecture, préparation et refus légitimes : 1, 2, 6, 8, 9, 11, 12, 13, 14, 15.
- Limites déclarées : 9 (l'application réelle d'un candidat = KX108 et décision humaine ; rien n'est appliqué par la CLI), 11 (exécution = HOLD), 13 (reprise effective en laboratoire sur dépôt isolé), 12/14/15 (pas d'écriture).
- Compteurs officiels inchangés : accès client 1/15, bout en bout 0/15 : aucun effet réel chez un client n'est libéré (`NO_CLIENT_REAL_EFFECT`).
Correspondance des trois niveaux : niveau 1 gouverner = 4, 5, 6, 11, 13, 15 ; niveau 2 comprendre/optimiser = 8, 14 et `fonctions diagnostic` (C19) ; niveau 3 construire = 1, 2, 3, 9, 10 et `fonctions construire` (C20).

## Six catégories (ne pas les confondre)
Construite · directement utilisable · qualifiée en laboratoire · nécessite une autorisation · nécessite une infrastructure externe · manquante. Elles sont dans `P1_FEATURE_JOURNEYS.json` (`categories`) et `commandes`. Aucune fonctionnalité n'est qualifiée en production : les parcours utilisent des organisations de laboratoire (`org:synthetic`), jamais une opération cliente réelle.

## Les 124 SKIP historiques : à ne plus confondre (cinq dimensions)
1. **Construction technique** : faite (tests natifs d'origine + mondes de laboratoire S34/S35-A).
2. **Qualification en laboratoire** : faite (S35-A 223/223 sur le runtime S32 ; 223/223 sur le runtime consolidé).
3. **Intégration des versions qualifiées** : faite (pack `S35_CONSOLIDATED`, 56 empreintes vérifiées, commande `rejeu-consolide --suites s35`).
4. **Authentification de votre identité fondatrice** : non requise en laboratoire (clés de laboratoire) ; requise en conditions réelles : ouverte.
5. **Autorisation souveraine réelle** : non accordée (mesures C132 indépendantes, décision du noyau ; HOLD).
Les SKIP restent des SKIP dans la suite native par construction ; leur clôture est une qualification de remplacement. `fonctions skips` donne, pour chacun, le nœud de laboratoire exécuté.

## Démonstration : `demo` et `demo --pause`
La démonstration compte 66 étapes. Chaque étape est étiquetée **EXÉCUTÉ** (une fonction native est appelée maintenant) ou **CONSULTÉ** (un résultat historique ou un référentiel est lu, rien n'est rejoué) ; le bilan donne les deux comptes.
`demo --pause` s'arrête après chaque étape : **Entrée** continue, **q** (ou Ctrl+C) arrête proprement avec le bilan. Hors terminal (entrée redirigée), la pause est ignorée au lieu de bloquer. Les programmes lancés par la démonstration n'héritent plus du clavier (sous Windows ils pouvaient consommer la touche Entrée, d'où le blocage).

## Ce qui a été raccordé le 24/12 (acquis déjà construits, sans nouveau moteur)
- **C19** : BUILD08 (analyse structurelle, mesure comparative, comparaison sans pondération universelle) est appelable par `fonctions optimisation`.
- **C20 / F9** : les tests fonctionnels d'un candidat s'exécutent dans un bac à sable (processus isolé, dossier jetable) ; création, ajout et réparation de fonction passent par l'exécuteur Obsidure natif. **Limite annoncée** : pas de confinement réseau ni système de fichiers.
- **C16** : l'association de session est persistée puis retrouvée après un redémarrage (rien n'est restauré en autorité).
- **F6** : une mission bornée ne se modifie pas en place (périmètre figé par le contrat natif) ; `mission remplacer` crée un successeur lié et clôt l'ancienne.
- **F12** : l'inventaire des interfaces existantes est dans `P1_API_INVENTORY_V1.json` ; le contrat complet est `P1_FUNCTION_REFERENCE_FR.md` (zone `fonctions` + 8 zones natives).
- **K1** : qualification réussie par le Fondateur (24/12) ; voir `fonctions fondateur k1-etat`.

## Clôture du socle natif (24/12) : à retenir
- **Confinement** : `projet preparer --tests` n'exécute plus rien sans confinement. Sans WSL : refus. `--sans-confinement` est votre décision explicite (filtre statique, qui n'est pas un confinement). Le confinement WSL est PARTIEL : lisez `P1_OBSIDURE_CONFINEMENT_FR.md`.
- **16 tests historiques** : `P1_GUARANTEE_BRIDGE_16_V1.json` relie chaque ancienne garantie à l'actuelle (14 renforcements, 2 incompatibilités, aucune régression identifiée).
- **C26** : `P1_C26_ASSURANCE_MODELS_FR.md` compare les modèles ; rien n'est installé avant votre décision.
- **Interface** : `P1_INTERFACE_CONNECTION_DOSSIER_FR.md` (inventaire, niveaux de preuve, démarrage).

## Passage à l'exploitation (24/12) : où trouver quoi
- **Transmettre à l'interface** : `P1_TRANSMISSION_INTERFACE_FR.md` (références Git, chemins exacts, démarrage, index avec empreintes).
- **Décisions à prendre** : `P1_DECISION_C22_COMMERCIAL_FR.md`, `P1_DECISION_C26_PORTABILITY_FR.md`, `P1_DECISION_IDENTITY_FR.md`, `P1_DECISION_RATIFICATION_PROCEDURE_FR.md`.
- **Qualification finale** : `P1_FINAL_QUALIFICATION_PROCEDURE_FR.md` (une seule fois, quand les décisions seront réunies).
- **Sécurité** : `--sans-confinement` n'exécute plus que du calcul pur ; le confinement WSL reste partiel.
- **Chemins absolus** : les zones natives (`admin`, `gouvernance`…) s'exécutent depuis le dossier du runtime ; donnez-leur des chemins absolus.

## Phase d'achèvement opérationnel (P1-OPERATIONAL-01)
- **Organisation vivante** : `fonctions organisation deleguer | revoquer`, `fonctions mission modifier --verificateur`, `fonctions organisation comparer` (acteurs, affectations, délégations…).
- **Campagne longitudinale rejouable** : `fonctions campagne rejouer SCENARIO --dossier DOSSIER_NEUF` (`--reprendre --cycles C3,C4` pour poursuivre un environnement persistant). Scénarios : `P1_QUALIF_CAMPAIGN_V1.json` (78 étapes fictives) et `P1_OBSIDIA_CASE_V1.json` (lecture seule).
- **Observer Obsidia sans rien toucher** : `fonctions obsidia observer --sortie DOSSIER_NEUF`.
- **Décisions** : `P1_FOUNDER_DECISIONS_PROCEDURES_FR.md` ; **garanties** : `P1_OPERATIONAL_GUARANTEES_MATRIX_FR.md`.

## Métadonnées du patrimoine (P1-METADATA-01)

Lecture seule ; catalogue des quatre périmètres (P1, Codex 1, Codex 2, historique), sans fusion. Détail : `P1_CONSOLIDATION/07_VALIDATION/P1_METADATA_01/LISEZMOI.md`.

- `fonctions metadonnees synthese` · `omissions` · `lots` : bilan, manques et ambiguïtés, lots proposés
- `fonctions metadonnees chercher TEXTE [--nature LOI] [--perimetre CODEX2]`, puis `voir UID` : objet, enregistrement natif relu dans Git, relations
- `fonctions metadonnees relations --type VARIANTE [--texte MODULE]` · `contrat [--nature CONTRAINTE]` · `verifier`

## Réunification des trois Codex (P1-METADATA-02)

Chaînes de laboratoire, sans autorité : chacune finit par la réponse HOLD de KX108. Code 0 = chaîne conforme, 2 = refus ou arrêt. Détail : `P1_CONSOLIDATION/07_VALIDATION/P1_METADATA_02/LISEZMOI.md`.

- `fonctions reunification gouverner [--entree ORG.json] [--reference SORTIE.json]` : organisation, responsabilités, missions, contrôle, continuité
- `fonctions reunification optimiser AVANT.py APRES.py --fonctions f,g --objectif TEXTE [--cas CAS.json]` : préservation prouvée ou réfutée, mesure statique
- `fonctions reunification construire --besoin BESOIN.json --mandat MANDAT.json` : du besoin au candidat qualifié en bac à sable
- `fonctions reunification equivalence --source "(x+1)*(x-1)" --cible "x*x-1"` · `representer FICHIER.json` · `induire EXEMPLES.json [--candidats C.json]` · `analyser FICHIER [--langage java|typescript]` · `lois`
- `fonctions reunification registres [--lean] [--detail]` : rejeu des 43 registres (code 2 tant qu'une divergence reste à trancher)
- `fonctions reunification lots [--etat E]` · `couverture [--id C11]` · `portabilite` : état, couverture et dépendances épinglées

## Organes natifs dans les chaînes (P1-METADATA-03)

Avec `--contexte`, les chaînes appellent les organes natifs (workflows, contrats, pouvoirs, Sigma, continuité, mémoire, préparation gouvernée). Un organe bloquant qui refuse arrête la chaîne ; Sigma conseille seulement. Réponse finale : HOLD. Détail : `P1_CONSOLIDATION/07_VALIDATION/P1_METADATA_03/LISEZMOI.md`.

- `fonctions reunification gouverner --contexte [CONTEXTE.json] [--reprise SORTIE.json]` : sans valeur, contexte synthétique d'exemple
- `fonctions reunification optimiser … --contexte --exiger duree|memoire|instructions_executees|complexite` : gain mesuré exigé
- `fonctions reunification construire … --contexte` : traduction, composition, préparation de l'exécution gouvernée
- `fonctions reunification organes [EPREUVE…]` : contre-épreuves d'influence · `programmes --archive ARCHIVE.zip` · `questions`

## Fermeture et profondeur (P1-METADATA-04)

Toujours en laboratoire : aucun correctif n'est appliqué, KX108 répond HOLD. Détail : `P1_CONSOLIDATION/07_VALIDATION/P1_METADATA_04/LISEZMOI.md`.

- `fonctions reunification campagne [--sans-alterations]` : une organisation fictive sur cinq périodes, puis quinze altérations à arrêter
- `fonctions reunification propositions` : cinq optimisations comparées sur des mesures, sans classement (WSL requis)
- `fonctions reunification composer [NOM]` : candidats assemblés à partir de fonctions natives inchangées (WSL requis)
- `fonctions reunification controle [FICHIER.ll] [--fonction F] [--garde G --effet E]` : un effet est-il toujours derrière son contrôle ?
- `fonctions reunification essai finalite|rejeu|grammaire|analyseur [--suites]` : version actuelle contre correctif candidat, sur des copies
- `fonctions reunification decisions` · `fermeture [--ouverts]` · `matrice [--id C11]` : ce qui attend une décision, sort des lots, niveau de chaque fonction

## Runtime réunifié et dossier final (P1-METADATA-05)

Toujours en laboratoire : rien n'est appliqué ni alloué, KX108 répond HOLD. Détail : `P1_CONSOLIDATION/07_VALIDATION/P1_METADATA_05/LISEZMOI.md`.

- `fonctions reunification dossier [--json]` : état final de la réunification, limites, décisions restantes
- `fonctions reunification arbitrages [--lot LOT]` : les lots encore ouverts, leurs options et leurs conséquences
- `fonctions reunification candidat` : les quatre correctifs éprouvés et les commandes pour les appliquer
- `fonctions reunification conjointe` : une mission fictive à travers les trois chaînes, six altérations (WSL, environ deux minutes)
- `fonctions reunification approfondir [EPREUVE…]` : contre-épreuves des fonctions les moins éprouvées
- `fonctions reunification ressources [FICHIER.json]` : planifier sous capacité variable, conflits, allocations comparées

## Service persistant (P1-FUNCTIONAL-01)

Organisations isolées, missions, approbations humaines et plans, conservés après un redémarrage. Local, de laboratoire : KX108 répond HOLD. Détail : `P1_CONSOLIDATION/07_VALIDATION/P1_FUNCTIONAL_01/LISEZMOI.md`.

- `fonctions service modele --dossier D` : organisation et workflow fictifs pour essayer
- `fonctions service inscrire ORG PRINCIPAL ACTEUR --droits LIRE,PILOTER` · `quotas ORG [--valeur nom=nombre]` · `confiance` : réservé à l'exploitant du poste
- `fonctions service operations` : les opérations, le droit exigé et les champs attendus
- `fonctions service appeler OPERATION --organisation ORG --acteur ACTEUR [--entree f.json] [--champ nom=valeur]` : par exemple `mission.creer`, `mission.avancer`, `approbation.decider`, `plan.proposer`, `preuves.verifier`
- API : `python apps/p1_governance_console/backend/server.py --clients-seulement`, puis `POST /api/p1/client/op/OPERATION` ; toutes les autres routes sont fermées dans ce mode
- Réservé au Fondateur, avec sa clé : `fonctions fondateur k1-etat`, puis `fonctions fondateur k1-rejouer --confirmer`

## Exploitation continue (P1-FUNCTIONAL-02)

Même base que `fonctions service`. Local, de laboratoire : KX108 répond HOLD. Détail : `P1_CONSOLIDATION/07_VALIDATION/P1_FUNCTIONAL_02/LISEZMOI.md`.

- `fonctions service appeler ordonnanceur.confier … --champ mission_ref=M` : confier une mission ; `.retirer`, `.impact`, `.recu`, `.reconcilier`
- `fonctions ordonnanceur demarrer [--nombre N] [--heures H]` · `etat` · `arreter` : travailleurs de fond, bornés dans le temps
- `fonctions service appeler ressource.declarer …` : porteurs de ressources ; `.reconnaitre`, `.observer`, `.planifier`, `.reviser` ; propositions seulement
- `fonctions sauvegarde creer|verifier|restaurer DOSSIER` · `reconnaitre` : un état restauré reste en lecture seule jusqu'à sa reconnaissance
- `fonctions temoin …` : témoin externe ; sur l'autre machine, `python p1_temoin_portable_v1.py initialiser|recevoir|derniere`
- `fonctions pilote observer|lancer|etat` : chantiers Obsidia, lecture et propositions
- Réservé au Fondateur, avec sa clé : `fonctions fondateur finalite-qualifier --confirmer` écrit le reçu qui clôt les trois derniers lots

## Métiers dans le runtime commun (P1-RUNTIME-UNIFICATION-01)

Une opération métier est une étape de mission ordinaire : mêmes identités, mandats, ordonnanceur, base et accords humains. Organisations et personnes fictives, aucun effet réel. Détail : `P1_CONSOLIDATION/07_VALIDATION/P1_RUNTIME_UNIFICATION_01/LISEZMOI.md`.

- `fonctions metiers catalogue` : domaines, opérations, mandat exigé, entrées, contraintes, dépendances, preuves
- `fonctions metiers traduire BESOIN.json [--json]` : besoin → contrat → représentation → workflow, sans ouvrir de mission
- `fonctions metiers parcours A|B|C|D|E [--relecture-fictive] [--releve R.json] [--json]` : Obsidia, commerciale, industrielle, administrative, technique ; s'arrête à la décision d'une personne
- `fonctions pilote observer --sortie R.json [--sans-acquis]` : relevé confronté à l'historique Git et aux dossiers ; chaque proposition dit ce qui reste, ce qui est fait, et ce qui n'est pas établi

Un mandat métier est tenu par une affectation native active qui porte cette référence (`mandate_ref`), ou transmis par une délégation native. Le retirer se fait par `organisation.evoluer`.

## Optimiser, construire, relire un besoin (P1-FUNCTIONAL-03)

Même service, mêmes missions. Organisations, personnes et logiciels de laboratoire fictifs ; KX108 répond HOLD. Détail : `P1_CONSOLIDATION/07_VALIDATION/P1_FUNCTIONAL_03/23_DOSSIER_FONDATEUR.md`.

- `fonctions metiers optimiser CONTRAT.json [--json]` : tables, indicateurs, contraintes et leviers d'un des quatorze domaines → propositions concurrentes ; rien n'est appliqué
- `fonctions metiers inverser WORKFLOW.json|OUTIL.py` : revenir au besoin, pertes nommées
- `fonctions metiers traduire BESOIN.json` accepte aussi les classes `APPLICATION`, `EVOLUER`, `OPTIMISER` et `COMPOSER`

## Accueillir, maintenir, installer (P1-OPERATIONAL-01)

Laboratoire : organisations fictives, KX108 répond HOLD. Guides : `P1_CONSOLIDATION/07_VALIDATION/P1_OPERATIONAL_01/15_GUIDE_EXPLOITANT.md`, `16_GUIDE_ADMINISTRATION.md`, `17_GUIDE_TRANSMISSION.md`.

- `fonctions accueil modele --sortie D.json` · `verifier D.json` · `accueillir D.json` : entrée d'une organisation ; aucune donnée personnelle
- `fonctions service appeler progression.lire|passer|revenir|suspendre|rouvrir …` : paliers ; `accueil.lire|identites|reviser|retirer`
- `fonctions maintenance etat` · `migrer --sauvegarde S [--vers N]` · `revenir SAUVEGARDE DOSSIER_NEUF` : base du service
- `fonctions paquet construire --sortie P1.zip` · `verifier` · `installer P1.zip DOSSIER` · `mettre-a-jour` · `revenir` · `etat` · `desinstaller` : ne pas publier le paquet, il contient des sources du noyau
- `fonctions pilote observer … [--sans-contenu] [--non-suivis] [--archive INDEX.json]` : ce qui est conservé, où, et ce qui n'est pas établi
- Réservé au Fondateur : `fonctions fondateur confiance [--confirmer]` montre ou crée, vide, le dossier de confiance

## Contrôler la fraîcheur sans rejeu possible (P1-QUALIFICATION-01)

Une ancienne réponse du témoin peut être rejouée avec une ancienne sauvegarde. Pour l'exclure, P1 tire un défi que le témoin signe. Protocole : `P1_CONSOLIDATION/07_VALIDATION/P1_QUALIFICATION_01/18_PROTOCOLE_MACHINE_EXTERNE.md`.

- `fonctions temoin demande --controle --sortie defi.json` : défi à usage unique, valable sept jours
- sur le témoin : `python p1_temoin_portable_v1.py attester --dossier D --demande defi.json --sortie r.json`
- `fonctions temoin fraicheur --reponse r.json` : dit si le rejeu est exclu ; `fonctions sauvegarde reconnaitre --declaration r.json` l'exige dès qu'un témoin est reconnu

## Essais de candidats, restauration, écoute réseau (P1-QUALIFICATION-02)

Détail : `P1_CONSOLIDATION/07_VALIDATION/P1_QUALIFICATION_02/18_TRANSMISSION_AUTONOME.md`.

- Un essai de candidat exige `systemd` utilisateur dans WSL ; chaque résultat dit s'il a été observé hors du candidat (`SEPAREE`) ou non (`NON_SEPAREE`)
- Une ancienne base recopiée ou un dossier déplacé passe le service en `A_RECONNAITRE` : `fonctions sauvegarde reconnaitre`
- `fonctions service quotas ORG --valeur journal_entrees=N` : relever le plafond du journal ; rien n'est jamais effacé
- Hors de ce poste : `server.py --clients-seulement --host ADRESSE --tls-cert C.pem --tls-cle K.pem`, sinon refus
