# P1 — Référence canonique des fonctions (pour le futur chantier interface)

Généré le 2026-12-24 par `fonctions reference` à partir de l'analyseur d'arguments réel et de `P1_FUNCTION_METADATA_V1.json`. **Ne pas modifier à la main** : modifier les métadonnées puis régénérer.

Une interface appelle ces commandes comme des fonctions non souveraines : elle transmet les paramètres, affiche les statuts et les refus (code 2) tels quels, n'invente aucune autorisation et ne contourne aucun HOLD. Elle ne décide rien (FRONTEND_AUTHORITY = NONE).

## Conventions

**Codes de sortie**

- `0` : succès (ou parcours conforme)
- `2` : REFUS LÉGITIME ou précondition non remplie : un résultat attendu, pas une panne (HOLD, mandat absent, reprise sans preuve, etc.)
- `1` : erreur d'usage ou d'exécution (argument invalide, fichier illisible, exception)
- `3` : refus d'export natif (zone organisation : cible existante)

**Option commune** : --base DOSSIER (avant la zone) : dossier de laboratoire (défaut ~/.obsidia_p1_lab ou $OBSIDIA_P1_LAB). Rien n'est écrit ailleurs que dans --base et les fichiers explicitement nommés.

**Effets**

- LECTURE : aucune écriture
- ÉCRIT dans --base (laboratoire) : écriture limitée au dossier de laboratoire ou à un fichier explicitement nommé, jamais écrasé
- CANDIDAT (aucun effet réel) : produit un candidat non autorisant ; rien n'est appliqué

**Vocabulaire des statuts**

- `HOLD` : suspension : preuve ou autorité manquante ; pas une panne
- `CANDIDAT` : proposition non autorisante
- `CANDIDAT_DECLARE_NON_AUTORISANT` : déclaration (affectation, mission) sans pouvoir
- `NON_SOVEREIGN` : aucune autorité propre ; KX108 seul décide
- `MISSING_INFORMATION` : preuves absentes : jamais interprété comme un accord

**Drapeaux d'autorité des sorties JSON** : decision_authority = KX108_ONLY · execution_authorized = false · action_ticket_issued = false · authority = NON_SOVEREIGN · applied = false

**Formats des fichiers d'entrée**

- *mandat (capacites resoudre, construire, projet verifier)* : `{"mandate_id": "str", "allowed_formats": "[str]", "allowed_operations": "[str] (projet)", "domains": "[str] optionnel", "rights": "[READ|WRITE|BUILD_CANDIDATE] optionnel (défaut [READ])", "resources": "[str] optionnel", "expires_at": "ISO-8601 avec fuseau, optionnel"}`
- *besoin (construire)* : `{"titre": "str", "domaine": "str", "formats": "[str]"}`
- *organisation (--entree)* : enveloppe versionnée C1 + BUILD02-04 (copie de laboratoire par `organisation modele`)
- *temoin (ancrage)* : `{"schema": "P1_C26_MONOTONIC_WITNESS_V1", "witness_id": "str", "counter": "int", "state_head_sha256": "str", "issued_at_utc": "str", "signature_b64": "Ed25519 sur le JSON canonique des 5 premiers champs"}`
- *demande produit (intake)* : OBSIDIA_PRODUCT_REQUEST_V1 : schema, request_id, domain, intent, operation + champs optionnels (actor_ref, organization_ref, mandate_ref, …)
- *offre (offres verifier)* : P1_COMMERCIAL_OFFER_DECLARATION_V1 (modèle fourni par `offres modele`)

## Zone `fonctions` (57 commandes)

### `fonctions traducteurs catalogue`

Liste les formats acceptés par les traducteurs et les arêtes de transformation découvertes.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] traducteurs catalogue`
- **Paramètres** : aucun
- **Fonctions natives réutilisées** : obsidia_product_structural_router_v1.CAPABILITIES, obsidia_translation_composition_v1.discover_transformation_edges
- **Résultat** : texte ; code 0
- **Préconditions** : aucune
- **Refus et erreurs** : aucune
- **Preuves** : aucune
- **Effet** : LECTURE
- **Limites** : Le catalogue dépend des moteurs installés sur la machine.

### `fonctions traducteurs relire`

Relit un candidat scellé et revérifie son empreinte et l'absence d'autorité.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] traducteurs relire`
- **Paramètres** : `fichier` (obligatoire)
- **Fonctions natives réutilisées** : (contrôle local P1_PERSISTED_CANDIDATE_V1)
- **Résultat** : CONFORME ou REFUSÉ + statut ; code 0/2
- **Préconditions** : fichier produit par traduire, intake ou construire --sortie
- **Refus et erreurs** : FICHIER_ILLISIBLE ; EMPREINTE_NON_CONFORME_CANDIDAT_ALTERE ; AUTORITE_REVENDIQUEE:*
- **Preuves** : candidate_sha256 recalculée
- **Effet** : LECTURE
- **Limites** : Prouve l'intégrité du fichier, pas la qualité du contenu.

### `fonctions traducteurs traduire`

Traduit une entrée (texte ou fichier) vers la structure vérifiée, en lecture seule ; peut sceller la sortie.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] traducteurs traduire`
- **Paramètres** : `--format` (obligatoire); `--texte`; `--fichier`; `--cible`; `--sortie`
- **Fonctions natives réutilisées** : obsidia_product_structural_router_v1.translate_product_input, obsidia_translation_composition_v1.compose_translation
- **Résultat** : statut, raison, drapeaux d'autorité ; fichier scellé P1_PERSISTED_CANDIDATE_V1 avec --sortie ; code 0 si STRUCTURAL_TRANSLATION_CANDIDATE sinon 2
- **Préconditions** : format de la liste blanche ; contenu valide pour ce format
- **Refus et erreurs** : TRANSLATION_CAPABILITY_UNAVAILABLE ; INDUSTRIAL_TRANSLATION_REFUSED:* (ex. SQL sans table) ; sortie existante refusée (jamais écrasée)
- **Preuves** : candidate_sha256 du fichier scellé
- **Effet** : LECTURE ; ÉCRIT dans --base (laboratoire) si --sortie
- **Limites** : Aucune sémantique métier affirmée ; le code fourni n'est jamais exécuté.

### `fonctions capacites liste`

Liste les 17 capacités natives (liste blanche) avec leur santé réelle (dépendances importables).

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] capacites liste`
- **Paramètres** : aucun
- **Fonctions natives réutilisées** : obsidia_p1_capability_resolver_v1.list_capabilities/probe_health
- **Résultat** : une ligne par capacité : format, santé, adaptateur ; code 0
- **Préconditions** : aucune
- **Refus et erreurs** : aucune
- **Preuves** : santé sondée à l'appel
- **Effet** : LECTURE
- **Limites** : Santé locale seulement.

### `fonctions capacites resoudre`

Sélectionne la capacité d'un format dans les limites d'un mandat (candidat, jamais autorisation).

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] capacites resoudre`
- **Paramètres** : `--format` (obligatoire); `--mandat`; `--domaine`; `--cible`; `--ecriture`; `--ressource` (répétable); `--journal`
- **Fonctions natives réutilisées** : obsidia_p1_capability_resolver_v1.resolve_capability
- **Résultat** : JSON : status CAPABILITY_SELECTION_CANDIDATE ou HOLD + reason ; drapeaux d'autorité faux ; code 0/2
- **Préconditions** : mandat JSON : mandate_id, allowed_formats, domains?, rights?, resources?, expires_at (avec fuseau)
- **Refus et erreurs** : MANDATE_REQUIRED_NO_SELECTION_WITHOUT_MANDATE ; MANDATE_EXPIRED ; DOMAIN_OUTSIDE_MANDATE ; FORMAT_OUTSIDE_MANDATE ; INSUFFICIENT_RIGHTS_READ_REQUIRED ; INSUFFICIENT_RIGHTS_WRITE_NOT_GRANTED_BY_MANDATE ; NO_WRITE_CAPABILITY_INSTALLED_FOR_FORMAT ; RESOURCE_UNAVAILABLE_OR_NOT_COVERED_BY_MANDATE ; ADAPTER_EXCLUDED_BY_RESTRICTION ; RESTRICTION_BYPASS_REFUSED_READ_ONLY_CANNOT_BE_RELAXED ; CAPABILITY_NOT_INSTALLED_OR_UNHEALTHY
- **Preuves** : journal --journal (une ligne par décision)
- **Effet** : LECTURE ; ÉCRIT dans --base (laboratoire) si --journal
- **Limites** : --ecriture est une DEMANDE : elle n'accorde jamais de droit ; aucun exécutant n'est invoqué.

### `fonctions workflow creer`

Crée un graphe de workflow candidat.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] workflow creer`
- **Paramètres** : `--nom` (obligatoire); `--etapes` (obligatoire); `--id`; `--acteur`
- **Fonctions natives réutilisées** : registry.store.ConsoleRegistry.save_workflow
- **Résultat** : workflow_id, nombre d'étapes, empreinte
- **Préconditions** : --nom, --etapes a,b,c
- **Refus et erreurs** : —
- **Preuves** : fingerprint_sha256 ; journal d'opérations du registre
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : Graphe candidat : n'exécute rien.

### `fonctions workflow lister`

Liste les workflows du registre de laboratoire.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] workflow lister`
- **Paramètres** : aucun
- **Fonctions natives réutilisées** : ConsoleRegistry.list_workflows
- **Résultat** : une ligne par workflow
- **Préconditions** : aucune
- **Refus et erreurs** : —
- **Preuves** : —
- **Effet** : LECTURE
- **Limites** : Inclut 2 workflows de démonstration du registre.

### `fonctions workflow voir`

Affiche un workflow (JSON).

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] workflow voir`
- **Paramètres** : `id` (obligatoire)
- **Fonctions natives réutilisées** : ConsoleRegistry.get_workflow
- **Résultat** : JSON du workflow ; code 2 si introuvable
- **Préconditions** : identifiant connu
- **Refus et erreurs** : Workflow introuvable
- **Preuves** : fingerprint_sha256
- **Effet** : LECTURE
- **Limites** : —

### `fonctions workflow valider`

Valide le graphe : références, dépendances, cycles.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] workflow valider`
- **Paramètres** : `id` (obligatoire)
- **Fonctions natives réutilisées** : adapters.workflow_validator.validate_candidate_workflow_graph
- **Résultat** : JSON {valid, errors} ; code 0/2
- **Préconditions** : workflow existant
- **Refus et erreurs** : EMPTY_WORKFLOW ; MISSING_REFERENCE ; cycles non autorisés
- **Preuves** : résultat de validation
- **Effet** : LECTURE
- **Limites** : Un graphe valide n'est pas une autorisation.

### `fonctions workflow executer`

Présente une demande d'exécution au noyau : HOLD attendu.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] workflow executer`
- **Paramètres** : `id` (obligatoire)
- **Fonctions natives réutilisées** : obsidia_governance_cli_v1 execute --operation WORLD_ACTION
- **Résultat** : réponse native G1_G2_EXECUTION_NOT_RELEASED ; code 2
- **Préconditions** : workflow existant
- **Refus et erreurs** : exécution non libérée (HOLD)
- **Preuves** : release_authorized false, action_ticket_issued false
- **Effet** : LECTURE (demande refusée par le noyau)
- **Limites** : Aucune exécution réelle tant que le noyau n'est pas libéré.

### `fonctions workflow affecter`

Déclare un acteur candidat pour une étape ; l'acteur doit exister dans l'organisation fournie.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] workflow affecter`
- **Paramètres** : `id` (obligatoire); `--etape` (obligatoire); `--acteur` (obligatoire); `--organisation` (obligatoire); `--acteur-operateur`
- **Fonctions natives réutilisées** : ConsoleRegistry.save_workflow
- **Résultat** : nouvelle empreinte
- **Préconditions** : --etape, --acteur, --organisation (enveloppe)
- **Refus et erreurs** : acteur non déclaré ; étape inconnue ; workflow introuvable
- **Preuves** : fingerprint_sha256 ; assignment_state CANDIDATE_DECLARED_NO_AUTHORITY
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : Aucune autorité accordée.

### `fonctions workflow modifier`

Ajoute une étape (et un lien) à un workflow candidat.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] workflow modifier`
- **Paramètres** : `id` (obligatoire); `--ajouter` (obligatoire); `--apres`; `--acteur`
- **Fonctions natives réutilisées** : ConsoleRegistry.save_workflow
- **Résultat** : nouvelle empreinte
- **Préconditions** : --ajouter, --apres
- **Refus et erreurs** : workflow introuvable
- **Preuves** : fingerprint_sha256
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : —

### `fonctions diagnostic`

Boucle du niveau 2 : observer, comprendre, diagnostiquer, proposer ; mesurer et réexaminer par comparaison ; décider/appliquer réservés.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] diagnostic`
- **Paramètres** : `--entree`; `--at`
- **Fonctions natives réutilisées** : obsidia_product_admin_cli_v1 : overview, completeness, structure, responsibilities, delegations, resources
- **Résultat** : constats (inconnus, preuves externes requises), propositions, comparaison au diagnostic précédent ; code 0
- **Préconditions** : --entree : enveloppe d'organisation (C1 + BUILD02-04) ; --at ISO avec fuseau
- **Refus et erreurs** : enveloppe invalide (statut REFUSED d'une opération)
- **Preuves** : result_hash par opération ; diagnostics/<empreinte>.json
- **Effet** : LECTURE ; ÉCRIT dans --base (laboratoire)
- **Limites** : Amélioration chiffrée non démontrée ; ne décide ni n'applique.

### `fonctions construire`

Plan d'assemblage candidat : capacités existantes sous mandat, manques, étapes ; peut sceller le plan.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] construire`
- **Paramètres** : `--besoin` (obligatoire); `--mandat`; `--sortie`
- **Fonctions natives réutilisées** : obsidia_p1_capability_resolver_v1.resolve_capability
- **Résultat** : capacités existantes, manques, plan ; code 0 si aucun manque sinon 2
- **Préconditions** : --besoin JSON {titre, domaine, formats[]}, --mandat
- **Refus et erreurs** : formats hors mandat listés comme manques
- **Preuves** : plan scellé avec --sortie
- **Effet** : CANDIDAT (aucun effet réel) ; ÉCRIT dans --base (laboratoire) si --sortie
- **Limites** : Aucune construction ni test réel.

### `fonctions organisation modele`

Copie l'organisation de laboratoire synthétique (org:synthetic) et ouvre son historique.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] organisation modele`
- **Paramètres** : `--sortie` (obligatoire)
- **Fonctions natives réutilisées** : BUILD05_DEMO_INPUT.json
- **Résultat** : fichier JSON + dossier .versions ; code 0
- **Préconditions** : --sortie nouvelle
- **Refus et erreurs** : sortie existante refusée
- **Preuves** : journal chaîné v001
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : Organisation synthétique, pas une organisation cliente.

### `fonctions organisation ajouter`

Ajoute un acteur, un service, une ressource ou une responsabilité (déclaration non authentifiée) ; recalcule les empreintes en cascade.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] organisation ajouter`
- **Paramètres** : `nature` (obligatoire) [acteur|service|ressource|responsabilite]; `ref` (obligatoire); `--entree` (obligatoire); `--sortie`
- **Fonctions natives réutilisées** : obsidia_product_mission_delegation_review_v1.canonical_hash (cascade)
- **Résultat** : [version N] confirmation
- **Préconditions** : --entree ; nature ∈ {acteur, service, ressource, responsabilite} ; ref
- **Refus et erreurs** : référence déjà existante
- **Preuves** : journal chaîné + instantané vNNN.json
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : Déclaré, jamais authentifié.

### `fonctions organisation affecter`

Déclare l'affectation d'un acteur à une fonction (aucun pouvoir conféré).

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] organisation affecter`
- **Paramètres** : `--acteur` (obligatoire); `--fonction` (obligatoire); `--entree` (obligatoire); `--sortie`
- **Fonctions natives réutilisées** : canonical_hash (cascade)
- **Résultat** : [version N] confirmation
- **Préconditions** : acteur déjà déclaré
- **Refus et erreurs** : acteur inconnu
- **Preuves** : journal chaîné
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : L'habilitation se vérifie avec organisation eligibility (zone organisation).

### `fonctions organisation historique`

Vérifie l'historique : chaînage, entrées recalculées, instantanés.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] organisation historique`
- **Paramètres** : `--entree` (obligatoire)
- **Fonctions natives réutilisées** : (journal P1)
- **Résultat** : nombre de versions, INTACTE ou ROMPUE + problèmes ; code 0/2
- **Préconditions** : fichier versionné par la CLI
- **Refus et erreurs** : chaînage rompu ; entrée falsifiée ; instantané absent ou altéré
- **Preuves** : entry_sha256 recalculées
- **Effet** : LECTURE
- **Limites** : —

### `fonctions organisation restaurer`

Rétablit une version antérieure comme NOUVELLE version.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] organisation restaurer`
- **Paramètres** : `--entree` (obligatoire); `--version` (obligatoire)
- **Fonctions natives réutilisées** : (journal P1)
- **Résultat** : confirmation ; code 0/2
- **Préconditions** : --version existante
- **Refus et erreurs** : version inconnue
- **Preuves** : nouvelle entrée chaînée
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : Rien n'est supprimé.

### `fonctions organisation comparer`

Compare deux versions avec le comparateur natif des missions.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] organisation comparer`
- **Paramètres** : `--entree` (obligatoire); `--v1` (obligatoire); `--v2` (obligatoire); `--at`
- **Fonctions natives réutilisées** : obsidia_product_mission_delegation_review_v1.compare_mission_review_dossiers
- **Résultat** : missions ajoutées / retirées / modifiées ; authorization_inferred false
- **Préconditions** : --v1 et --v2 existantes
- **Refus et erreurs** : version inconnue
- **Preuves** : comparaison native
- **Effet** : LECTURE
- **Limites** : Ne compare que les missions.

### `fonctions criteres`

Audite les 150 critères de couverture (statut valide, preuve écrite).

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] criteres`
- **Paramètres** : aucun
- **Fonctions natives réutilisées** : P1_FEATURE_JOURNEYS.json
- **Résultat** : comptes ; code 0/2
- **Préconditions** : aucune
- **Refus et erreurs** : critère sans preuve ; jeu de critères incomplet
- **Preuves** : —
- **Effet** : LECTURE
- **Limites** : Contrôle de structure : n'exécute pas les parcours.

### `fonctions reste`

Liste ce qui reste à faire, classé : construction technique, décision humaine seule, infrastructure externe.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] reste`
- **Paramètres** : `--nature`
- **Fonctions natives réutilisées** : P1_REMAINING_WORK_V1.json
- **Résultat** : liste par nature ; code 0
- **Préconditions** : aucune
- **Refus et erreurs** : aucune
- **Preuves** : source de chaque élément indiquée
- **Effet** : LECTURE
- **Limites** : Référentiel rédigé : à tenir à jour avec les reçus.

### `fonctions reference`

Génère la référence canonique des fonctions (ce document) à partir de l'analyseur d'arguments réel et des métadonnées.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] reference`
- **Paramètres** : `--ecrire`; `--remplacer`; `--json`
- **Fonctions natives réutilisées** : (introspection argparse)
- **Résultat** : Markdown, ou JSON avec --json ; deux fichiers avec --ecrire DOSSIER (jamais écrasés sans --remplacer) ; code 2 si des métadonnées manquent
- **Préconditions** : aucune
- **Refus et erreurs** : fichier de sortie existant sans --remplacer ; métadonnées manquantes pour une commande
- **Preuves** : la référence est recalculée et comparée aux fichiers versionnés par un test
- **Effet** : LECTURE ; ÉCRIT dans le dossier nommé avec --ecrire
- **Limites** : Décrit la zone fonctions ; les autres zones sont résumées.

### `fonctions skips`

Consulte les 124 SKIP historiques : nœud de laboratoire, classification, résultats, cinq dimensions.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] skips`
- **Paramètres** : `--fichier`; `--scenario`
- **Fonctions natives réutilisées** : P1_SKIP_QUALIFICATION_MATRIX.json
- **Résultat** : synthèse ou détail ; code 0/2
- **Préconditions** : aucune
- **Refus et erreurs** : aucun scénario trouvé (code 2)
- **Preuves** : résultats S32 13/12 et runtime consolidé 23/12 (enregistrés)
- **Effet** : LECTURE
- **Limites** : CONSULTE des résultats enregistrés : rien n'est rejoué (voir rejeu-consolide --suites s35).

### `fonctions parcours`

Rejoue les parcours réels des 15 fonctionnalités et affiche leurs critères.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] parcours`
- **Paramètres** : `numero` (obligatoire)
- **Fonctions natives réutilisées** : la CLI P1 elle-même (sous-processus)
- **Résultat** : ✔/✘ par commande ; code 0 si tous conformes
- **Préconditions** : aucune
- **Refus et erreurs** : commande hors résultat attendu
- **Preuves** : P1_FEATURE_JOURNEYS.json
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : Organisations de laboratoire uniquement.

### `fonctions fondateur k1-etat`

Vérifie l'existence des 4 éléments K1 sur ce poste, sans lire la clé.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] fondateur k1-etat`
- **Paramètres** : aucun
- **Fonctions natives réutilisées** : (existence de fichiers)
- **Résultat** : 4 lignes ✔/✘ ; code 0 si prêt
- **Préconditions** : aucune
- **Refus et erreurs** : éléments absents (code 2)
- **Preuves** : —
- **Effet** : LECTURE
- **Limites** : Ne lit ni ne déchiffre la clé.

### `fonctions fondateur k1-procedure`

Affiche la procédure française de la qualification fondatrice K1 (ce que k1-rejouer lit, vérifie et modifie).

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] fondateur k1-procedure`
- **Paramètres** : aucun
- **Fonctions natives réutilisées** : P1_FOUNDER_REPLAY_COMMANDS.md
- **Résultat** : texte de la procédure ; code 0
- **Préconditions** : aucune
- **Refus et erreurs** : procédure introuvable (code 2)
- **Preuves** : —
- **Effet** : LECTURE
- **Limites** : N'exécute rien ; ne lit pas la clé.

### `fonctions fondateur k1-rejouer`

Rejoue le test K1 avec la clé locale du Fondateur ; exige --confirmer.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] fondateur k1-rejouer`
- **Paramètres** : `--confirmer`
- **Fonctions natives réutilisées** : tests/integration/test_p1_admin_cli_v1.py::test_current_pre_status_revalidates_…
- **Résultat** : 6 dernières lignes du test + verdict ; code 0/2
- **Préconditions** : LOCALAPPDATA réel ; --confirmer ; à lancer par le Fondateur seul
- **Refus et erreurs** : sans --confirmer : refus ; échec : enregistrement/clé/authenticité
- **Preuves** : aucune écriture disque ; clé en mémoire seulement
- **Effet** : LECTURE (clé déchiffrée en mémoire)
- **Limites** : Voir P1_FOUNDER_REPLAY_COMMANDS.md.

### `fonctions ancrage contrat`

Affiche le contrat C26 (témoin monotone externe) et ses préconditions.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] ancrage contrat`
- **Paramètres** : aucun
- **Fonctions natives réutilisées** : (texte du contrat)
- **Résultat** : texte
- **Préconditions** : aucune
- **Refus et erreurs** : aucune
- **Preuves** : —
- **Effet** : LECTURE
- **Limites** : Informatif.

### `fonctions ancrage etat`

Affiche le plus haut compteur de témoin accepté localement.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] ancrage etat`
- **Paramètres** : aucun
- **Fonctions natives réutilisées** : (hwm.json local)
- **Résultat** : compteur et nombre d'ancrages
- **Préconditions** : aucune
- **Refus et erreurs** : —
- **Preuves** : —
- **Effet** : LECTURE
- **Limites** : État LOCAL : non indépendant.

### `fonctions ancrage fraicheur`

Compare l'état local à une déclaration FRAÎCHE du témoin : détecte restauration et fork.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] ancrage fraicheur`
- **Paramètres** : `--etat` (obligatoire); `--temoin-courant` (obligatoire); `--cle-publique-b64` (obligatoire)
- **Fonctions natives réutilisées** : freshness (Ed25519)
- **Résultat** : A_JOUR, ROLLBACK_SUSPECTE, FORK_SUSPECT, TEMOIN_EN_RETARD ou INDETERMINE ; code 0 seulement si A_JOUR
- **Préconditions** : --temoin-courant signé par la clé reconnue
- **Refus et erreurs** : signature invalide → INDETERMINE
- **Preuves** : verdict
- **Effet** : LECTURE
- **Limites** : Vaut seulement si le témoin est exploité hors du poste.

### `fonctions ancrage enregistrer`

Vérifie une déclaration de témoin signée et enregistre le compteur.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] ancrage enregistrer`
- **Paramètres** : `--etat` (obligatoire); `--temoin` (obligatoire); `--cle-publique-b64` (obligatoire)
- **Fonctions natives réutilisées** : verify_witness (Ed25519)
- **Résultat** : ACCEPTÉ/REFUSÉ + raison ; code 0/2
- **Préconditions** : --etat (fichier versionné), --temoin JSON P1_C26_MONOTONIC_WITNESS_V1, --cle-publique-b64
- **Refus et erreurs** : WITNESS_SHAPE_INVALID ; WITNESS_SIGNATURE_INVALID ; STATE_HEAD_MISMATCH_POSSIBLE_ROLLBACK_OR_FORK ; COUNTER_NOT_INCREASING_ROLLBACK_SUSPECTED
- **Preuves** : ancrage/hwm.json
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : Indépendance NON démontrée.

### `fonctions intake`

Canonicalise une demande produit (candidat non autorisant) ; peut la sceller.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] intake`
- **Paramètres** : `--fichier` (obligatoire); `--sortie`
- **Fonctions natives réutilisées** : obsidia_domain_translator_v0.canonicalize_product_request
- **Résultat** : statut, raison, drapeaux ; fichier scellé avec --sortie
- **Préconditions** : --fichier : JSON OBSIDIA_PRODUCT_REQUEST_V1 (schema, request_id, domain, intent, operation + champs optionnels)
- **Refus et erreurs** : PRODUCT_REQUEST_FIELDS_INVALID ; _SCHEMA_UNSUPPORTED ; _<CHAMP>_INVALID
- **Preuves** : candidate_sha256
- **Effet** : LECTURE ; ÉCRIT dans --base (laboratoire) si --sortie
- **Limites** : Une demande n'est jamais une autorisation.

### `fonctions relire`

Relit un candidat scellé (alias de traducteurs relire).

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] relire`
- **Paramètres** : `fichier` (obligatoire)
- **Fonctions natives réutilisées** : (contrôle local)
- **Résultat** : CONFORME ou REFUSÉ ; code 0/2
- **Préconditions** : fichier scellé
- **Refus et erreurs** : voir traducteurs relire
- **Preuves** : candidate_sha256
- **Effet** : LECTURE
- **Limites** : —

### `fonctions projet creer`

Crée un projet de construction/réparation avec son contrat d'ingénierie natif (v1).

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] projet creer`
- **Paramètres** : `nom` (obligatoire); `--objectif` (obligatoire); `--operation` (obligatoire) [CONSTRUCT|ADAPT|REPAIR|EXTEND|INTEGRATE|TRANSFORM|MIGRATE|OPTIMIZE|REUNIFY]; `--sources` (obligatoire); `--protegees`; `--langage`; `--fonctions`; `--preserver`
- **Fonctions natives réutilisées** : obsidia_product_engineering_governance_v1.make_engineering_contract/validate_engineering_contract
- **Résultat** : empreinte du contrat
- **Préconditions** : --objectif, --operation ∈ {CONSTRUCT, ADAPT, REPAIR, EXTEND, INTEGRATE, TRANSFORM, MIGRATE, OPTIMIZE, REUNIFY}, --sources
- **Refus et erreurs** : PROJECT_EXISTS ; ENGINEERING_*
- **Preuves** : contrat_v001.json + journal chaîné
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : Effets interdits imposés par le contrat (AUTO_APPLY, AUTO_COMMIT, AUTO_PUSH, AUTO_MERGE, CLIENT_REAL_EFFECT, SOVEREIGN_ACT).

### `fonctions projet voir`

Affiche une version du contrat et l'historique.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] projet voir`
- **Paramètres** : `nom` (obligatoire); `--version`
- **Fonctions natives réutilisées** : (journal du projet)
- **Résultat** : champs principaux, versions
- **Préconditions** : projet existant
- **Refus et erreurs** : projet ou version inconnu
- **Preuves** : empreintes
- **Effet** : LECTURE
- **Limites** : —

### `fonctions projet modifier`

Révise le contrat (nouvelle version liée par hash parent) : objectif, opération, sources, effets.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] projet modifier`
- **Paramètres** : `nom` (obligatoire); `--objectif`; `--operation`; `--ajouter-source` (répétable); `--retirer-source` (répétable); `--ajouter-effet` (répétable)
- **Fonctions natives réutilisées** : revise_engineering_contract
- **Résultat** : nouvelle révision ; nombre d'affectations à revalider
- **Préconditions** : au moins une option
- **Refus et erreurs** : ENGINEERING_EFFECT_POLICY_NOT_FAIL_CLOSED (ex. AUTO_APPLY) ; ENGINEERING_OPERATION_UNSUPPORTED ; rien à modifier
- **Preuves** : parent_contract_sha256
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : Les affectations deviennent « à revalider ».

### `fonctions projet comparer`

Compare deux versions du contrat et vérifie le lignage par hash parent.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] projet comparer`
- **Paramètres** : `nom` (obligatoire); `--v1` (obligatoire); `--v2` (obligatoire)
- **Fonctions natives réutilisées** : (contrats versionnés)
- **Résultat** : champs modifiés ; lignage vérifié
- **Préconditions** : --v1 --v2 existantes
- **Refus et erreurs** : VERSION_UNKNOWN
- **Preuves** : contract_sha256
- **Effet** : LECTURE
- **Limites** : authorization_inferred toujours false.

### `fonctions projet affecter`

Déclare un exécutant candidat lié à la version courante du contrat.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] projet affecter`
- **Paramètres** : `nom` (obligatoire); `--executant` (obligatoire); `--organisation` (obligatoire)
- **Fonctions natives réutilisées** : (journal d'affectations)
- **Résultat** : ASSIGNED_CANDIDATE
- **Préconditions** : --executant déclaré dans --organisation
- **Refus et erreurs** : ACTOR_NOT_DECLARED_IN_ORGANIZATION ; PROJECT_UNKNOWN
- **Preuves** : affectations.jsonl chaîné
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : Jamais une autorisation d'exécuter.

### `fonctions projet verifier`

Vérifie mandat, capacités, dépendances ; rappelle C132/EAH/binder.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] projet verifier`
- **Paramètres** : `nom` (obligatoire); `--mandat`
- **Fonctions natives réutilisées** : obsidia_product_engineering_governance_v1.precondition_status, obsidia_p1_capability_resolver_v1.resolve_capability
- **Résultat** : MANDAT_ET_CAPACITES_COMPATIBLES_NON_AUTORISANT ou REFUSED + problèmes ; code 0/2
- **Préconditions** : --mandat JSON (allowed_operations, allowed_formats, rights incl. BUILD_CANDIDATE, resources, expires_at)
- **Refus et erreurs** : MANDAT_ABSENT ; MANDAT_EXPIRE ; OPERATION_HORS_MANDAT ; CAPACITE:* ; DEPENDANCES_NON_COUVERTES ; DROITS_INSUFFISANTS ; CONTRAT_INVALIDE
- **Preuves** : —
- **Effet** : LECTURE
- **Limites** : Compatible ≠ autorisé : C132, EAH, binder en HOLD.

### `fonctions projet preparer`

Prépare un candidat par le plan Obsidure natif, en mémoire ; vérifie le patch (check-only) et qualifie.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] projet preparer`
- **Paramètres** : `nom` (obligatoire); `--cible` (obligatoire); `--source-fichier` (obligatoire)
- **Fonctions natives réutilisées** : periphery.agents.obsidure_native_plan / obsidure_native_repair_proposal / obsidure_repair_contract, check_patch_candidate, qualify_candidate, compare_conservation
- **Résultat** : préparation N : Obsidure, patch, qualification ; code 0 si prêt pour revue
- **Préconditions** : --cible ∈ sources autorisées, --source-fichier Python valide
- **Refus et erreurs** : CIBLE_HORS_SOURCES_AUTORISEES ; CIBLE_PROTEGEE_OU_INTERDITE ; SYNTAXE_INVALIDE ; CONSERVATION_NOT_PASSED ; PATCH_SCOPE_REJECTED
- **Preuves** : preparation_NNN.json (candidat + qualification), candidate_sha256
- **Effet** : CANDIDAT (aucun effet réel) ; ÉCRIT dans --base (laboratoire)
- **Limites** : Rien n'est écrit dans le dépôt ; appliqué=false ; validation indépendante NOT_DEMONSTRATED.

### `fonctions projet resultats`

Résultats et preuves : versions, affectations, préparations, intégrité de l'historique.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] projet resultats`
- **Paramètres** : `nom` (obligatoire)
- **Fonctions natives réutilisées** : verify_history
- **Résultat** : synthèse ; code 2 si historique altéré
- **Préconditions** : projet existant
- **Refus et erreurs** : altération détectée
- **Preuves** : journaux chaînés
- **Effet** : LECTURE
- **Limites** : —

### `fonctions mission declarer`

Déclare une mission dans l'organisation : objectif, responsable, candidats, ressources.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] mission declarer`
- **Paramètres** : `ref` (obligatoire); `--objectif` (obligatoire); `--responsable` (obligatoire); `--candidats`; `--ressources`; `--unite`; `--capacites`; `--entree` (obligatoire); `--sortie`
- **Fonctions natives réutilisées** : canonical_hash (cascade) ; mission_extension
- **Résultat** : [version N] confirmation
- **Préconditions** : --responsable et --candidats déclarés dans l'organisation
- **Refus et erreurs** : acteur non déclaré ; mission déjà déclarée
- **Preuves** : journal chaîné ; objectifs.json
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : Déclaration : aucune affectation validée.

### `fonctions mission modifier`

Modifie une mission déclarée : responsable, candidats, ressources, échéance, objectif.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] mission modifier`
- **Paramètres** : `ref` (obligatoire); `--entree` (obligatoire); `--sortie`; `--objectif`; `--responsable`; `--ajouter-candidat` (répétable); `--retirer-candidat` (répétable); `--ajouter-ressource` (répétable); `--retirer-ressource` (répétable); `--echeance`
- **Fonctions natives réutilisées** : canonical_hash (cascade)
- **Résultat** : [version N] changements
- **Préconditions** : au moins une option ; acteurs déclarés
- **Refus et erreurs** : acteur non déclaré ; responsable non retirable des candidats ; mission inconnue ; rien à modifier
- **Preuves** : journal chaîné
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : Ancienne version conservée ; comparaison via organisation comparer.

### `fonctions mission creer`

Crée une mission bornée native persistante dans un dépôt de LABORATOIRE et lie son unité de travail isolée.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] mission creer`
- **Paramètres** : `nom` (obligatoire); `--objectif` (obligatoire); `--chemins` (obligatoire); `--max-actions`; `--mandat-ref` (obligatoire); `--responsable`; `--executant`; `--ressources`
- **Fonctions natives réutilisées** : obsidia_bounded_mission_v0.create_bounded_mission/bind_work_unit, obsidia_isolated_work_unit_v0
- **Résultat** : mission_id, état WORKTREE_BOUND
- **Préconditions** : git installé ; --objectif, --chemins, --mandat-ref
- **Refus et erreurs** : mission existante ; unité de travail non créée
- **Preuves** : store/ (révisions immuables) ; mission.json
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : Jamais le dépôt de l'utilisateur ; contrat candidat non autorisant.

### `fonctions mission etat`

Projette l'état courant de la mission par rejeu de la chaîne de révisions.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] mission etat`
- **Paramètres** : `nom` (obligatoire)
- **Fonctions natives réutilisées** : obsidia_bounded_mission_v0.project_mission
- **Résultat** : état, révision, HOLD actif, checkpoint
- **Préconditions** : mission créée
- **Refus et erreurs** : projection invalide (code 2)
- **Preuves** : hash de révision
- **Effet** : LECTURE
- **Limites** : —

### `fonctions mission reprendre`

Reprend la mission : exige HOLD + décision humaine + dépôt propre ; persiste le checkpoint de reprise.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] mission reprendre`
- **Paramètres** : `nom` (obligatoire)
- **Fonctions natives réutilisées** : resolve_mission_hold, build_resume_reference
- **Résultat** : HOLD_RESOLVED, état, révision ; reprise.json
- **Préconditions** : HOLD ouvert ET décision enregistrée
- **Refus et erreurs** : reprise impossible sans HOLD et décision ; dépôt non propre (dérive) ; HOLD_NOT_ACTIVE
- **Preuves** : reprise.json (resume_reference_hash)
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : Aucun ticket ni EAH créé.

### `fonctions mission verifier-reprise`

Revalide le checkpoint de reprise contre l'état courant (dérive, dépôt, décision).

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] mission verifier-reprise`
- **Paramètres** : `nom` (obligatoire)
- **Fonctions natives réutilisées** : check_resume_preconditions
- **Résultat** : resumable true/false + raison ; code 0/2
- **Préconditions** : reprise.json présent
- **Refus et erreurs** : aucun checkpoint ; dérive du dépôt
- **Preuves** : revalidation
- **Effet** : LECTURE
- **Limites** : Peut être lancée dans un nouveau processus.

### `fonctions mission suspendre`

Ouvre un HOLD borné : la mission attend une décision humaine.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] mission suspendre`
- **Paramètres** : `nom` (obligatoire); `--type`; `--raison` (obligatoire); `--question` (obligatoire); `--option` (répétable); `--preuve` (répétable)
- **Fonctions natives réutilisées** : open_mission_hold
- **Résultat** : HOLD_OPENED + hold_id
- **Préconditions** : état WORKTREE_BOUND ou ACTION_PREPARED ; --raison, --question
- **Refus et erreurs** : MISSION_NOT_HOLDABLE_FROM_STATE ; UNKNOWN_HOLD_TYPE
- **Preuves** : holds/<id>.json
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : —

### `fonctions mission decision`

Enregistre la décision HUMAINE du HOLD (option bornée + référence humaine).

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] mission decision`
- **Paramètres** : `nom` (obligatoire); `--option` (obligatoire); `--ref-humaine` (obligatoire)
- **Fonctions natives réutilisées** : record_human_mission_decision
- **Résultat** : DECISION_RECORDED
- **Préconditions** : HOLD actif ; --option dans les options bornées ; --ref-humaine
- **Refus et erreurs** : HOLD_NOT_ACTIVE ; DECISION_OPTION_OUT_OF_BOUNDS
- **Preuves** : decisions/<id>.json
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : La CLI ne décide pas : l'option et la référence sont celles de l'opérateur.

### `fonctions offres modele`

Écrit une déclaration d'offre VIDE (B2B, B2C ou B2G).

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] offres modele`
- **Paramètres** : `--segment` (obligatoire) [B2B|B2C|B2G]; `--sortie` (obligatoire)
- **Fonctions natives réutilisées** : (structure P1_COMMERCIAL_OFFER_DECLARATION_V1)
- **Résultat** : fichier JSON
- **Préconditions** : --segment ; --sortie nouvelle
- **Refus et erreurs** : sortie existante refusée
- **Preuves** : —
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : Aucun prix, aucune condition.

### `fonctions offres verifier`

Vérifie une déclaration d'offre : catalogue (niveaux, domaines, mesures) et champs réservés au Fondateur.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] offres verifier`
- **Paramètres** : `fichier` (obligatoire)
- **Fonctions natives réutilisées** : P1_COMMERCIAL_SCOPE_V1.json
- **Résultat** : structure conforme ou REFUSÉE + motifs
- **Préconditions** : fichier d'offre
- **Refus et erreurs** : NIVEAU_INCONNU ; DOMAINES_HORS_CATALOGUE ; MESURES_HORS_CATALOGUE ; CHAMPS_DU_FONDATEUR_RENSEIGNES_SANS_DECISION_FONDATEUR_REF ; VALIDATION_COMMERCIALE_NON_PORTEE_PAR_LA_CLI
- **Preuves** : —
- **Effet** : LECTURE
- **Limites** : Conforme ≠ validé commercialement.

### `fonctions offres perimetre`

Affiche le périmètre commercial du livre blanc : 3 niveaux, 16 domaines, 10 mesures.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] offres perimetre`
- **Paramètres** : `--domaine`
- **Fonctions natives réutilisées** : P1_COMMERCIAL_SCOPE_V1.json
- **Résultat** : texte
- **Préconditions** : aucune
- **Refus et erreurs** : —
- **Preuves** : source : livre blanc E.2/E.3
- **Effet** : LECTURE
- **Limites** : CONSULTE un référentiel : aucune offre, aucun prix.

### `fonctions memoire creer`

Crée et persiste un checkpoint de mémoire fractale à partir d'une session de laboratoire.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] memoire creer`
- **Paramètres** : `--session` (obligatoire); `--relation` (répétable)
- **Fonctions natives réutilisées** : persistent_fractal_memory.build_fractal_checkpoint/validate_checkpoint/persist_fractal_checkpoint
- **Résultat** : checkpoint_id, liens retenus
- **Préconditions** : --session ; --relation src,cible,TYPE,FORCE,preuve (TYPE ∈ DIRECT, INDIRECT, HYPOTHETICAL, CONFLICT, TEMPORAL, HIERARCHICAL, ANALOGICAL ; FORCE ∈ STRONG, MEDIUM, WEAK, UNCERTAIN)
- **Refus et erreurs** : LIVE_GRAPH_UNAVAILABLE ; liens sans preuve élagués
- **Preuves** : data/native_memory/fractal_checkpoints/<id>.json
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : Aucune admission de connaissance ni promotion de méthode (KX108).

### `fonctions memoire lister`

Liste les checkpoints.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] memoire lister`
- **Paramètres** : aucun
- **Fonctions natives réutilisées** : (magasin)
- **Résultat** : identifiants
- **Préconditions** : aucune
- **Refus et erreurs** : —
- **Preuves** : —
- **Effet** : LECTURE
- **Limites** : —

### `fonctions memoire voir`

Recharge un checkpoint.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] memoire voir`
- **Paramètres** : `id` (obligatoire)
- **Fonctions natives réutilisées** : reload_fractal_checkpoint
- **Résultat** : statut CHECKPOINT_RELOADED ; code 0/2
- **Préconditions** : identifiant connu
- **Refus et erreurs** : identifiant invalide ou inconnu
- **Preuves** : checkpoint_id (SHA-256 du contenu)
- **Effet** : LECTURE
- **Limites** : —

### `fonctions memoire reprendre`

Projette la continuité et associe le checkpoint à une nouvelle session.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] memoire reprendre`
- **Paramètres** : `id` (obligatoire); `--session` (obligatoire)
- **Fonctions natives réutilisées** : project_checkpoint_continuity, associate_checkpoint
- **Résultat** : CONTINUITY_CANDIDATES_AVAILABLE ; SESSION_CHECKPOINT_ASSOCIATED
- **Préconditions** : --session ; checkpoint existant
- **Refus et erreurs** : identifiant inconnu
- **Preuves** : session_ledger_mutated false
- **Effet** : LECTURE
- **Limites** : Sans admission de connaissance.

## Autres zones

- **organisation** : opérations de lecture/projection du parcours d'administration (24) : `obsidia_p1_cli_v1.py organisation <opération> --input ENVELOPPE --at ISO [--actor --unit --mission --resource --assignment --transition …] [--format json|text|markdown] [--output NOUVEAU_FICHIER]` ; résultat READ_ONLY_RESULT avec result_hash ; aucune autorité ; --output refuse d'écraser (code 3) ; détail : `organisation --help`.
- **gouvernance** : status, sigma-domains, sigma-tooling, product-intake, product-translate, os4-evaluate, os4-registry-evaluate, c875-jurisdiction-pair, merkle, execute, r8-inspect : lecture seule, KX108_ONLY, `execute` répond HOLD (G1_G2_EXECUTION_NOT_RELEASED) ; entrées JSON sur STDIN avec --stdin.
- **admin** : 14 zones d'administration native (status, founder, trust, verifier, sigma, writer, build, pre, post, transaction, c132, contextual-rule, constitution, create) : consultation et préparation non souveraines ; `admin founder review` et `admin pre status` rapportent l'état réel (HOLD).
- **qualification** : liste | fiche CNN | verifier CNN : fiches des 27 fonctions et rejeu isolé de leurs tests.
- **rejeu-consolide** : --suites d7,d6,g4o,s35 [--conserver-rapports DOSSIER] : requalification S34/S35 contre le runtime consolidé (Windows).
- **demo** : [--pause] : démonstration (66 étapes) dans une copie jetable ; chaque étape est étiquetée EXÉCUTÉ ou CONSULTÉ ; `--pause` ne bloque jamais hors terminal.
