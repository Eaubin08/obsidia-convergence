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

## Zone `fonctions` (147 commandes)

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

### `fonctions organisation deleguer`

Déclare une délégation TEMPORAIRE (fenêtre de validité) entre deux acteurs pour une mission, dans l'organisation de laboratoire.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] organisation deleguer`
- **Paramètres** : `ref` (obligatoire); `--de` (obligatoire); `--a` (obligatoire); `--mission` (obligatoire); `--du` (obligatoire); `--jusqu-au` (obligatoire); `--fonction`; `--limite` (répétable); `--ressource` (répétable); `--entree` (obligatoire); `--sortie`
- **Fonctions natives réutilisées** : obsidia_product_mission_delegation_review_v1 (délégations candidates, statut temporel), versionnement chaîné
- **Résultat** : nouvelle version de l'organisation ; la délégation apparaît dans `organisation delegations --at` : IN_EFFECT_AS_DECLARED dans la fenêtre, EXPIRED_DECLARED après ; code 0
- **Préconditions** : organisation chargée ; acteurs et mission déclarés ; le délégataire a déjà une affectation ; --du < --jusqu-au
- **Refus et erreurs** : acteur ou mission inconnus, auto-délégation, fenêtre inversée, délégataire sans affectation, référence déjà utilisée : refus, code 2
- **Preuves** : journal d'historique chaîné ; empreintes recalculées en cascade
- **Effet** : ÉCRITURE de l'organisation de laboratoire (ancienne version conservée)
- **Limites** : Déclaration candidate : aucun mandat parent n'est fabriqué ; la délégation reste « examen externe requis » ; elle n'accorde aucun pouvoir.

### `fonctions organisation revoquer`

Révoque ou suspend (affectation) ou fait expirer plus tôt (délégation) un droit DÉCLARÉ ; permet aussi la levée d'une suspension.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] organisation revoquer`
- **Paramètres** : `cible` (obligatoire) [affectation|delegation]; `ref` (obligatoire); `--etat`; `--a`; `--entree` (obligatoire); `--sortie`
- **Fonctions natives réutilisées** : obsidia_product_organization_assignments_v1 (états DECLARED_ACTIVE, SUSPENDED_DECLARED, REVOKED_DECLARED), versionnement chaîné
- **Résultat** : nouvelle version ; l'état est visible par `organisation assignments --at` (REVOKED_DECLARED, SUSPENDED_DECLARED) ou `delegations --at` (EXPIRED_DECLARED) ; code 0
- **Préconditions** : organisation chargée ; cible existante ; pour une délégation : --a ISO, postérieur au début de validité
- **Refus et erreurs** : cible inconnue, état non admis, fin de validité absente ou antérieure au début : refus, code 2
- **Preuves** : historique chaîné : avant/après consignés, rien n'est supprimé
- **Effet** : ÉCRITURE de l'organisation de laboratoire
- **Limites** : Un état « déclaré » n'est ni une décision souveraine, ni une révocation constitutionnelle ; la restauration d'une version antérieure reste possible et tracée.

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

Affiche la qualification K1 déjà réussie par le Fondateur (provenance conservée) et vérifie l'existence des 4 éléments K1 sur ce poste, sans lire la clé.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] fondateur k1-etat`
- **Paramètres** : aucun
- **Fonctions natives réutilisées** : (existence de fichiers)
- **Résultat** : 4 lignes ✔/✘ ; code 0 si prêt
- **Préconditions** : aucune
- **Refus et erreurs** : éléments absents (code 2)
- **Preuves** : —
- **Effet** : LECTURE
- **Limites** : Ne lit ni ne déchiffre la clé. La qualification affichée est une déclaration du Fondateur ; elle n'est pas une attestation externe d'identité ni une ratification.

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
- **Limites** : Rejeu à la seule initiative du Fondateur ; déjà réussi le 24/12/2026 (P1_FOUNDER_QUALIFICATIONS_V1.json). L'assistant ne la relance jamais.

### `fonctions fondateur confiance`

Montrer où K1 est cherché ; avec --confirmer, créer le dossier dédié, vide.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] fondateur confiance`
- **Paramètres** : `--confirmer`
- **Fonctions natives réutilisées** : obsidia_p1_trust_location_v1.verifier, obsidia_p1_trust_location_v1.preparer, obsidia_p1_trust_location_v1.permissions
- **Résultat** : Emplacement, éléments présents, permissions
- **Préconditions** : Aucune
- **Refus et erreurs** : Emplacement dans un dépôt, dans AppData ou redirigé ; dossier non vide ; code 2
- **Preuves** : Présence des éléments, sans les lire
- **Effet** : LECTURE ; crée un dossier vide avec --confirmer
- **Limites** : Réservé au Fondateur. Aucune clé n'est lue, copiée ni créée.

### `fonctions fondateur finalite-qualifier`

Rejouer l'essai K1 et les cas de finalité du module corrigé, puis écrire le reçu qui clôt les trois lots.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] fondateur finalite-qualifier`
- **Paramètres** : `--confirmer`; `--sortie`
- **Fonctions natives réutilisées** : obsidia_p1_exploitation_cli_v1.qualifier_finalite, obsidia_p1_candidate_trials_v1.executer
- **Résultat** : Reçu JSON local, non signé
- **Préconditions** : --confirmer ; clé K1 locale de la personne qui lance
- **Refus et erreurs** : Essai K1 ou cas de finalité non réussi ; code 2
- **Preuves** : Reçu lié à l'empreinte du module
- **Effet** : Écrit un reçu ; la clé n'est ni lue ni affichée par la CLI et ne signe rien
- **Limites** : Service local de laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD. Réservé au Fondateur.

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

### `fonctions optimisation analyser`

Analyse structurelle d'un modèle (entités, relations, faits) : cycles de dépendance, tâches bloquées, ressources indisponibles, responsabilités sans titulaire, redondances SUSPECTÉES, informations contradictoires ou inconnues.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] optimisation analyser`
- **Paramètres** : `modele` (obligatoire); `--sortie`
- **Fonctions natives réutilisées** : obsidia_product_structural_optimization_v1.analyze_structure, validate_model
- **Résultat** : Liste de constats avec statut (VERIFIED, SUSPECTED_NOT_VERIFIED, UNVERIFIED_INSUFFICIENT_PROVENANCE, CONTRADICTORY) et empreinte du modèle ; code 0.
- **Préconditions** : Fichier JSON du modèle : entities (id uniques), relations (source, target existants), facts (état épistémique valide, sources si non inconnu).
- **Refus et erreurs** : Modèle invalide (identifiants dupliqués, relation vers une entité inconnue, état épistémique invalide, source manquante) : refus, code 2 ; --sortie existante : refus.
- **Preuves** : Chaque constat cite ses sources ; sans source il reste UNVERIFIED ; la similarité seule reste SUSPECTED_NOT_VERIFIED.
- **Effet** : LECTURE (+ écriture scellée d'un fichier neuf avec --sortie).
- **Limites** : Analyse non autorisante ; ne décide rien, ne propose aucun effet réel ; ne remplace ni un graphe du monde ni un moteur cognitif.

### `fonctions optimisation mesurer`

Compare une situation initiale et une situation MESURÉE EN LABORATOIRE ; refuse l'intégration si une fonction à préserver est perdue.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] optimisation mesurer`
- **Paramètres** : `mesure` (obligatoire); `--sortie`
- **Fonctions natives réutilisées** : obsidia_product_structural_optimization_v1.evaluate_synthetic_effects
- **Résultat** : Écarts par indicateur, fonctions préservées perdues, statut d'intégration (ELIGIBLE_FOR_GOVERNED_REVIEW ou REJECTED_CONSERVATION_VIOLATION), classe de preuve LAB_MEASURED ; code 0, ou 2 si une fonction à préserver est perdue.
- **Préconditions** : Fichier JSON avec baseline, projected, measured (metrics, preserved) et required_preserve.
- **Refus et erreurs** : Clé manquante : refus, code 2 ; conservation violée : code 2.
- **Preuves** : Valeurs de base et mesurées fournies par l'utilisateur, écart calculé ; classe de preuve LAB_MEASURED.
- **Effet** : LECTURE (+ écriture scellée avec --sortie).
- **Limites** : Vaut pour VOS conditions initiales et finales documentées : ne prouve aucun gain métier général (BUILD08 : une mesure déterministe, pas d'inférence de population).

### `fonctions optimisation comparer`

Compare des candidats d'optimisation selon des critères SANS pondération universelle : signale les contraintes non négociables violées et les critères inconnus ; ne produit aucun classement.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] optimisation comparer`
- **Paramètres** : `candidats` (obligatoire); `--sortie`
- **Fonctions natives réutilisées** : obsidia_product_structural_optimization_v1.make_candidate, verify_candidate, compare_candidates
- **Résultat** : Par candidat : recevable pour relecture ou INCOMPATIBLE avec telle contrainte ; valeurs par critère (KNOWN ou UNKNOWN) ; classement = None avec motif NO_UNIVERSAL_WEIGHTS_OR_OBJECTIVE_AUTHORIZATION ; code 0.
- **Préconditions** : Fichier JSON : candidats (paramètres de make_candidate, ou candidats déjà scellés avec candidate_sha256) et criteres.
- **Refus et erreurs** : Aucun candidat : refus, code 2 ; candidat scellé altéré (empreinte invalide) : refus, code 2.
- **Preuves** : Empreinte candidate_sha256 vérifiée pour les candidats déjà scellés.
- **Effet** : LECTURE (+ écriture scellée avec --sortie).
- **Limites** : Ne désigne pas de meilleur candidat et n'autorise aucune intégration ; le choix reste humain, l'application KX108.

### `fonctions obsidia observer`

Observe en LECTURE SEULE le développement d'Obsidia (worktrees, branches, étiquettes, sauvegardes, sessions locales, disque) et prépare modèle d'analyse, organisation de laboratoire et propositions NON autorisantes.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] obsidia observer`
- **Paramètres** : `--sortie` (obligatoire); `--depot`; `--sauvegardes`; `--sessions`; `--sans-sessions`
- **Fonctions natives réutilisées** : git (worktree list, rev-parse, for-each-ref, status sans verrou optionnel, log), obsidia_product_structural_optimization_v1.make_candidate
- **Résultat** : dossier neuf contenant observation.json (scellé), modele_structure.json, candidats.json, explications.json, org.json ; code 0
- **Préconditions** : dépôt Git local ; dossier de sortie absent ou vide ; les sessions locales sont lues par leurs noms et dates seulement
- **Refus et erreurs** : dossier de sortie non vide : refus, code 2
- **Preuves** : empreinte de l'état Git avant et après ; liste des commandes Git admises ; aucun agent contacté
- **Effet** : LECTURE des dépôts et dossiers ; ÉCRITURE seulement dans le dossier de sortie neuf
- **Limites** : Ne modifie aucun dépôt, branche ou worktree ; ne contacte aucun agent ; n'attribue aucune mission ; la machine fixe n'est pas observable (déclarée) ; heuristiques explicitées (seuils déclarés, pas des règles du noyau).

### `fonctions campagne rejouer`

Rejoue un scénario longitudinal : chaque étape est une commande de la CLI unique exécutée dans un NOUVEAU processus, dans un environnement persistant ; consigne un reçu avec empreintes.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] campagne rejouer`
- **Paramètres** : `scenario` (obligatoire); `--dossier` (obligatoire); `--reprendre`; `--cycles`
- **Fonctions natives réutilisées** : aucune logique métier : appelle les commandes existantes
- **Résultat** : bilan : étapes, conformes, écarts, refus légitimes attendus, autorité fabriquée détectée, chaîne de versions, continuité ; reçu run_NNN.json avec empreinte normalisée ; code 0 ou 1 en cas d'écart
- **Préconditions** : fichier de scénario ; --dossier neuf (ou --reprendre pour poursuivre un environnement persistant) ; chemins absolus
- **Refus et erreurs** : dossier non vide sans --reprendre : refus, code 2 ; écart, autorité fabriquée ou rupture de continuité : code 1
- **Preuves** : reçu scellé par empreinte ; empreintes d'état après chaque étape ; chaîne de versions vérifiée
- **Effet** : ÉCRITURE dans le dossier d'environnement donné (jamais dans le dépôt, jamais écrasé)
- **Limites** : Simulation organisationnelle sur données FICTIVES : n'est pas une qualification de production ; les refus légitimes sont des résultats attendus ; aucun PRE ALLOW, ticket ni autorité n'est fabriqué.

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

Prépare un candidat par l'exécuteur Obsidure NATIF, en mémoire : création (creer), ajout (ajouter-fonction) ou réparation (modifier-fonction) ; vérifie le patch ; exécute les tests fonctionnels fournis (--tests) UNIQUEMENT dans un confinement (WSL : espaces de noms utilisateur, montage, PID, réseau, limites de ressources, tmpfs sur /mnt /tmp /var/tmp /home /root) ; qualifie. N'écrit rien dans le dépôt.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] projet preparer`
- **Paramètres** : `nom` (obligatoire); `--cible` (obligatoire); `--source-fichier` (obligatoire); `--tests`; `--operation` [creer|ajouter-fonction|modifier-fonction]; `--fonction`; `--source-actuelle`; `--sans-confinement`
- **Fonctions natives réutilisées** : periphery.agents.obsidure_native_plan / obsidure_native_repair_proposal / obsidure_repair_contract, check_patch_candidate, qualify_candidate, compare_conservation
- **Résultat** : préparation N : Obsidure, patch, qualification ; code 0 si prêt pour revue
- **Préconditions** : --cible ∈ sources autorisées, --source-fichier Python valide
- **Refus et erreurs** : CIBLE_HORS_SOURCES_AUTORISEES ; CIBLE_PROTEGEE_OU_INTERDITE ; SYNTAXE_INVALIDE ; CONSERVATION_NOT_PASSED ; PATCH_SCOPE_REJECTED ; REFUSED_NO_CONFINEMENT ; REFUSED_STATIC_SCREEN (avec --sans-confinement : tout ce qui n'est pas du calcul pur) ; SANDBOX_TIME_LIMIT ; SANDBOX_NO_RESULT
- **Preuves** : preparation_NNN.json (candidat + qualification), candidate_sha256
- **Effet** : CANDIDAT (aucun effet réel) ; ÉCRIT dans --base (laboratoire)
- **Limites** : Aucun candidat n'est exécuté sans confinement par défaut : sans WSL, refus (REFUSED_NO_CONFINEMENT) et qualification TECHNICAL_HOLD. Le confinement WSL n'est PAS complet (noyau WSL2 partagé, /usr lisible, Python seulement ; certains cas restent évalués chez le candidat et sont marqués NON_SEPAREE) : voir P1_OBSIDURE_CONFINEMENT_FR.md. --sans-confinement est une décision explicite de l'utilisateur MAIS n'exécute que du CALCUL PUR (liste blanche stricte, fonctions intégrées restreintes) : un candidat arbitraire est refusé même avec cette option, et la liste blanche n'est pas un confinement. Sans --tests, seule la syntaxe est qualifiée et cela est annoncé. Le contrôle git n'a lieu que si la cible existe à l'identique dans le dépôt.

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

Modifie une mission déclarée : responsable, candidats, ressources, échéance, objectif. Option --verificateur : change le vérificateur déclaré (utile pour qualifier un conflit de séparation des tâches, détecté nativement).

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] mission modifier`
- **Paramètres** : `ref` (obligatoire); `--entree` (obligatoire); `--sortie`; `--objectif`; `--responsable`; `--verificateur`; `--ajouter-candidat` (répétable); `--retirer-candidat` (répétable); `--ajouter-ressource` (répétable); `--retirer-ressource` (répétable); `--echeance`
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

### `fonctions mission remplacer`

Modifie une mission BORNÉE déjà créée : le contrat natif fige son périmètre à la création, donc la modification est une mission SUCCESSEUR liée à l'ancienne, l'ancienne étant close par l'abandon natif.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] mission remplacer`
- **Paramètres** : `nom` (obligatoire); `--nouveau` (obligatoire); `--raison` (obligatoire); `--objectif`; `--chemins`; `--max-actions`; `--mandat-ref`; `--responsable`; `--executant`; `--ressources`
- **Fonctions natives réutilisées** : obsidia_bounded_mission_v0.project_mission, create_bounded_mission, bind_work_unit, abort_bounded_mission
- **Résultat** : Mission successeur créée (nouveau nom, nouvelle genèse), mission d'origine close (révision d'abandon), liens remplace/remplacee_par enregistrés ; code 0.
- **Préconditions** : Mission d'origine connue, jamais remplacée, dans un état admis à l'abandon (CREATED, WORKTREE_BOUND, ACTION_PREPARED, HELD, ACTION_EXECUTED_KEPT) ; nouveau nom libre ; --raison obligatoire.
- **Refus et erreurs** : Mission inconnue, déjà remplacée, nom existant, état non admis : refus, code 2 ; abandon natif refusé après création du successeur : avertissement explicite, code 2, aucune mission supprimée.
- **Preuves** : Historiques append-only des deux missions ; classe d'abandon et révision citées ; liens croisés dans mission.json.
- **Effet** : ÉCRITURE dans le dossier de laboratoire des missions (jamais votre dépôt) ; nettoyage destructeur automatique désactivé.
- **Limites** : Aucune autorité n'est héritée : périmètre et mandat du successeur sont de nouvelles déclarations non autorisantes.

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

### `fonctions metadonnees synthese`

Bilan du catalogue des métadonnées : sources, objets, symboles, correspondances et lots.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] metadonnees synthese`
- **Paramètres** : `--json`
- **Fonctions natives réutilisées** : obsidia_p1_metadata_governance_v1.construire (résultat relu)
- **Résultat** : texte, ou JSON avec --json ; code 0
- **Préconditions** : catalogue construit (P1_METADATA_01/CATALOGUE)
- **Refus et erreurs** : —
- **Preuves** : empreintes du catalogue (`metadonnees verifier`)
- **Effet** : LECTURE
- **Limites** : Descriptif, non souverain : aucune fusion, aucune autorisation.

### `fonctions metadonnees contrat`

Contrat commun des métadonnées et correspondance avec les champs natifs de chaque nature d'objet.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] metadonnees contrat`
- **Paramètres** : `--nature`
- **Fonctions natives réutilisées** : obsidia_p1_metadata_governance_v1.contrat_commun
- **Résultat** : JSON ; code 0/2
- **Préconditions** : catalogue construit (P1_METADATA_01/CATALOGUE)
- **Refus et erreurs** : nature inconnue (code 2)
- **Preuves** : empreintes du catalogue (`metadonnees verifier`)
- **Effet** : LECTURE
- **Limites** : Descriptif, non souverain : aucune fusion, aucune autorisation.

### `fonctions metadonnees chercher`

Recherche une loi, une contrainte, une capacité, une fonction ou tout autre objet dans les quatre périmètres.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] metadonnees chercher`
- **Paramètres** : `--limite`; `texte` (obligatoire); `--nature`; `--perimetre` [P1|CODEX1|CODEX2|HISTORIQUE]
- **Fonctions natives réutilisées** : obsidia_p1_metadata_governance_v1.lire
- **Résultat** : une ligne par résultat : UID, nature, périmètres, libellé ; code 0/2
- **Préconditions** : catalogue construit (P1_METADATA_01/CATALOGUE)
- **Refus et erreurs** : aucun résultat (code 2)
- **Preuves** : empreintes du catalogue (`metadonnees verifier`)
- **Effet** : LECTURE
- **Limites** : Descriptif, non souverain : aucune fusion, aucune autorisation.

### `fonctions metadonnees voir`

Affiche un objet, son enregistrement natif relu dans Git et ses relations.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] metadonnees voir`
- **Paramètres** : `--limite`; `uid` (obligatoire)
- **Fonctions natives réutilisées** : obsidia_p1_metadata_governance_v1.source_native
- **Résultat** : JSON ; code 0/1/2
- **Préconditions** : catalogue construit (P1_METADATA_01/CATALOGUE)
- **Refus et erreurs** : identifiant introuvable (code 2) ; empreinte différente à la source (code 1)
- **Preuves** : empreinte recalculée sur l'enregistrement natif
- **Effet** : LECTURE
- **Limites** : Descriptif, non souverain : aucune fusion, aucune autorisation.

### `fonctions metadonnees relations`

Liste les correspondances par type : identité, variante, complémentarité, équivalence, contradiction, dépendance, manque, information insuffisante.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] metadonnees relations`
- **Paramètres** : `--limite`; `--type` [IDENTITE_EXACTE|VARIANTE|COMPLEMENTARITE|EQUIVALENCE_DEMONTREE|EQUIVALENCE_CANDIDATE|CONTRADICTION|DEPENDANCE|ACQUISITION_MANQUANTE|INFORMATION_INSUFFISANTE]; `--portee` [OBJET|SYMBOLE|FICHIER|EXPRESSION]; `--texte`; `--json`
- **Fonctions natives réutilisées** : obsidia_p1_metadata_governance_v1.construire (résultat relu)
- **Résultat** : une ligne ou un JSON par correspondance ; code 0/2
- **Préconditions** : catalogue construit (P1_METADATA_01/CATALOGUE)
- **Refus et erreurs** : aucun résultat (code 2)
- **Preuves** : empreintes du catalogue (`metadonnees verifier`)
- **Effet** : LECTURE
- **Limites** : Les dépendances d'import sont dans DEPENDANCES.jsonl.gz. Une équivalence démontrée vaut dans sa portée indiquée seulement.

### `fonctions metadonnees omissions`

Publie ce qui manque, se contredit, reste ambigu ou n'a pas pu être lu.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] metadonnees omissions`
- **Paramètres** : `--detail` [contradictions|collections_non_classees|documents_illisibles|imports_ambigus|invariants_d_autorite]
- **Fonctions natives réutilisées** : obsidia_p1_metadata_governance_v1.construire (résultat relu)
- **Résultat** : texte, détail JSON avec --detail ; code 0
- **Préconditions** : catalogue construit (P1_METADATA_01/CATALOGUE)
- **Refus et erreurs** : —
- **Preuves** : empreintes du catalogue (`metadonnees verifier`)
- **Effet** : LECTURE
- **Limites** : Descriptif, non souverain : aucune fusion, aucune autorisation.

### `fonctions metadonnees lots`

Liste les lots de réunification proposés et leur position dans la chaîne INVENTORY → FREEZE.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] metadonnees lots`
- **Paramètres** : `--limite`; `--categorie`; `--id`
- **Fonctions natives réutilisées** : obsidia_p1_metadata_governance_v1.preparer_lots
- **Résultat** : une ligne par lot, ou JSON avec --id ; code 0/2
- **Préconditions** : catalogue construit (P1_METADATA_01/CATALOGUE)
- **Refus et erreurs** : aucun lot correspondant (code 2)
- **Preuves** : empreintes du catalogue (`metadonnees verifier`)
- **Effet** : LECTURE
- **Limites** : COMPOSE, IMPLEMENT, REPAIR et VALIDATE restent des propositions non autorisées ; FREEZE = HOLD.

### `fonctions metadonnees verifier`

Vérifie les empreintes du catalogue, les commits de conservation et la présence des sources citées.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] metadonnees verifier`
- **Paramètres** : aucun
- **Fonctions natives réutilisées** : obsidia_p1_metadata_governance_v1.verifier
- **Résultat** : CONFORME ou REFUSÉ ; code 0/2
- **Préconditions** : catalogue construit (P1_METADATA_01/CATALOGUE)
- **Refus et erreurs** : EMPREINTE_NON_CONFORME ; SOURCE_DE_CONSERVATION_ABSENTE_OU_DEPLACEE ; BLOBS_ABSENTS
- **Preuves** : sha256 des fichiers ; objets Git
- **Effet** : LECTURE
- **Limites** : Prouve l'intégrité et la traçabilité, pas la qualité du contenu. Exige les références locales refs/conservation/metadata-01/*.

### `fonctions service inscrire`

Inscrire un acteur d'une organisation avec ses droits du service, ou retirer son inscription.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] service inscrire`
- **Paramètres** : `--base-de-donnees`; `organisation` (obligatoire); `principal` (obligatoire); `acteur` (obligatoire); `--droits`; `--retirer`
- **Fonctions natives réutilisées** : obsidia_p1_client_service_v1.Service.inscrire
- **Résultat** : État et droits inscrits
- **Préconditions** : Aucune
- **Refus et erreurs** : Droit inconnu ; code 2
- **Preuves** : Inscription versionnée, entrée de journal
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : Service local de laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD. Réservé à l'exploitant du poste : jamais exposé par l'API.

### `fonctions service confiance`

Enregistrer l'émetteur d'identités de laboratoire et la liste signée des révocations.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] service confiance`
- **Paramètres** : `--base-de-donnees`; `--emetteur`; `--revocations` (obligatoire)
- **Fonctions natives réutilisées** : obsidia_p1_client_service_v1.Service.faire_confiance, obsidia_p1_client_service_v1.Service.actualiser_revocations
- **Résultat** : Nombre de révocations et échéance
- **Préconditions** : Fichiers JSON publics de l'émetteur
- **Refus et erreurs** : Signature invalide, liste périmée ou en recul
- **Preuves** : Confiance enregistrée
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : Service local de laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD. Émetteur de laboratoire : pas un fournisseur d'identité réel.

### `fonctions service quotas`

Voir ou fixer les quotas d'une organisation.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] service quotas`
- **Paramètres** : `--base-de-donnees`; `organisation` (obligatoire); `--valeur` (répétable)
- **Fonctions natives réutilisées** : obsidia_p1_client_service_v1.Service.fixer_quotas
- **Résultat** : Un quota par ligne
- **Préconditions** : Aucune
- **Refus et erreurs** : Quota inconnu ou valeur invalide
- **Preuves** : Quotas versionnés
- **Effet** : LECTURE ; ÉCRIT dans --base (laboratoire) avec --valeur
- **Limites** : Service local de laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD. Un client ne peut pas régler ses propres quotas.

### `fonctions service operations`

Lister les opérations communes à la CLI et à l'API, avec le droit exigé.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] service operations`
- **Paramètres** : `--base-de-donnees`
- **Fonctions natives réutilisées** : obsidia_p1_client_service_v1.OPERATIONS
- **Résultat** : Une opération par ligne
- **Préconditions** : Aucune
- **Refus et erreurs** : Aucun
- **Preuves** : Table lue dans le code
- **Effet** : LECTURE
- **Limites** : Service local de laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD.

### `fonctions service appeler`

Exécuter une opération : organisation, mission, approbation, plan ou preuves.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] service appeler`
- **Paramètres** : `--base-de-donnees`; `operation` (obligatoire); `--organisation` (obligatoire); `--acteur` (obligatoire); `--entree`; `--champ` (répétable); `--sortie`
- **Fonctions natives réutilisées** : obsidia_p1_client_service_v1.Service.appeler
- **Résultat** : Résultat JSON et empreinte du journal
- **Préconditions** : Acteur inscrit avec le droit requis
- **Refus et erreurs** : Refus nommé, code 2 : droit absent, quota dépassé, demande expirée, mission en attente…
- **Preuves** : Objet versionné, journal chaîné
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : Service local de laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD.

### `fonctions service modele`

Écrire une organisation et un workflow fictifs pour essayer le service.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] service modele`
- **Paramètres** : `--base-de-donnees`; `--organisation`; `--dossier` (obligatoire)
- **Fonctions natives réutilisées** : obsidia_p1_service_lab_v1.organisation, obsidia_p1_service_lab_v1.workflow_simple
- **Résultat** : organisation.json et workflow.json
- **Préconditions** : Dossier de sortie
- **Refus et erreurs** : Fichier déjà présent : rien n'est écrasé
- **Preuves** : Aucune
- **Effet** : ÉCRITURE seulement dans le dossier nommé
- **Limites** : Données fictives.

### `fonctions reunification gouverner`

Chaîne GOUVERNER : vues d'administration natives, double représentation, forme des missions, responsabilités, délégations, contrôle, continuité, porte KX108. Avec --contexte : organes natifs (workflows, contrats, pouvoirs, Sigma, continuité, mémoire…), dont un refus arrête la chaîne.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] reunification gouverner`
- **Paramètres** : `--sortie`; `--entree`; `--at`; `--reference`; `--contexte`; `--reprise`
- **Fonctions natives réutilisées** : obsidia_p1_reunification_v1.chaine_gouverner, obsidia_product_admin_cli_v1, obsidia_product_structural_optimization_v1.analyze_structure, obsidia_p1_chain_organs_v1.gouverner
- **Résultat** : Étapes, constats et état de continuité ; code 0 si la chaîne va à son terme, 2 sinon
- **Préconditions** : Enveloppe P1_PRODUCT_ADMIN_DATA_V1 ; --at en ISO 8601 ; --reference : sortie scellée d'un passage précédent ; --contexte [FICHIER] (sans valeur : contexte synthétique) ; --reprise : sortie scellée portant un point de reprise
- **Refus et erreurs** : Vue native refusée ; référence altérée ; sortie existante ; refus d'un organe bloquant ; CONTEXTE_REQUIS ; POINT_DE_REPRISE_ABSENT_OU_ALTERE
- **Preuves** : Empreintes des vues natives, du graphe et de la chaîne
- **Effet** : ÉCRITURE seulement avec --sortie (fichier neuf)
- **Limites** : Laboratoire, non souverain : la chaîne finit à HOLD et n'autorise rien. Déclarations non authentifiées.

### `fonctions reunification optimiser`

Chaîne OPTIMISER : compare deux versions d'un module Python, prouve ou réfute la préservation des fonctions, mesure, prépare une mission candidate. Avec --contexte : organes natifs (workflows, contrats, pouvoirs, Sigma, continuité, mémoire…), dont un refus arrête la chaîne.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] reunification optimiser`
- **Paramètres** : `--sortie`; `avant` (obligatoire); `apres` (obligatoire); `--fonctions` (obligatoire); `--objectif` (obligatoire); `--cas`; `--exiger` [duree|memoire|instructions_executees|complexite]; `--contexte`; `--reprise`
- **Fonctions natives réutilisées** : obsidia_p1_reunification_v1.chaine_optimiser, obsidia_codex2.native_math_contracts.qualify_expression_pair, obsidia_product_structural_optimization_v1, obsidia_p1_engineering_projects_v1.run_sandbox_tests, obsidia_p1_chain_organs_v1.optimiser
- **Résultat** : Verdict par fonction, écarts mesurés ; code 0 si tout est préservé, 2 sinon
- **Préconditions** : Deux fichiers Python ; --cas : liste JSON {nom, expression, attendu|leve} ; --contexte [FICHIER] (sans valeur : contexte synthétique) ; --reprise : sortie scellée portant un point de reprise ; --exiger duree|memoire|instructions_executees|complexite
- **Refus et erreurs** : PERDUE, CONTRE_EXEMPLE, INDECIDE, SIGNATURE_MODIFIEE ou DEPENDANCE_NON_PRESERVEE arrêtent la chaîne ; refus d'un organe bloquant ; CONTEXTE_REQUIS ; POINT_DE_REPRISE_ABSENT_OU_ALTERE
- **Preuves** : Preuve polynomiale exacte, identité d'arbre ou cas bornés confinés
- **Effet** : ÉCRITURE seulement avec --sortie ; avec --cas, exécution du code dans WSL confiné
- **Limites** : Laboratoire, non souverain : la chaîne finit à HOLD et n'autorise rien. Preuve sur entiers mathématiques ; les gains mesurés valent pour les cas fournis et ce poste ; une réduction de taille n'est pas un gain de vitesse.

### `fonctions reunification construire`

Chaîne CONSTRUIRE : besoin traduit, capacités sous mandat, analyse du code, spécification prouvée si fournie, contrat BUILD09, candidat Obsidure confiné, qualification. Avec --contexte : organes natifs (workflows, contrats, pouvoirs, Sigma, continuité, mémoire…), dont un refus arrête la chaîne.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] reunification construire`
- **Paramètres** : `--sortie`; `--besoin` (obligatoire); `--mandat`; `--contexte`; `--reprise`
- **Fonctions natives réutilisées** : obsidia_p1_reunification_v1.chaine_construire, obsidia_p1_capability_resolver_v1, obsidia_p1_engineering_projects_v1, obsidia_p1_chain_organs_v1.construire_apres
- **Résultat** : Étapes et statut de qualification ; code 0 si le candidat est prêt pour relecture, 2 sinon
- **Préconditions** : Besoin JSON : nom, titre, objectif, formats, cible, fonctions, source, cas ; facultatifs : specification, demande (OBSIDIA_PRODUCT_REQUEST_V1) ; mandat JSON ; --contexte [FICHIER] (sans valeur : contexte synthétique) ; --reprise : sortie scellée portant un point de reprise
- **Refus et erreurs** : BESOIN_INCOMPLET ; capacité hors mandat ; fonction absente ; spécification non prouvée ; projet existant ; cas en échec ; refus d'un organe bloquant ; CONTEXTE_REQUIS ; POINT_DE_REPRISE_ABSENT_OU_ALTERE
- **Preuves** : Contrat, candidat et chaîne identifiés par SHA-256
- **Effet** : ÉCRITURE du projet candidat dans --base ; exécution des cas dans WSL confiné
- **Limites** : Laboratoire, non souverain : la chaîne finit à HOLD et n'autorise rien. Aucun fichier du dépôt n'est modifié.

### `fonctions reunification organes`

Contre-épreuves des organes natifs : une altération réelle doit arrêter la chaîne ou changer le dossier de relecture.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] reunification organes`
- **Paramètres** : `--sortie`; `epreuve` (obligatoire)
- **Fonctions natives réutilisées** : obsidia_p1_organ_trials_v1.eprouver
- **Résultat** : Influence constatée par épreuve ; code 0 si toutes influent, 2 sinon
- **Préconditions** : Noms d'épreuves facultatifs (toutes par défaut) ; WSL
- **Refus et erreurs** : Épreuve inconnue ; une exception n'est pas comptée comme influence
- **Preuves** : Résultat sain et résultat altéré, côte à côte
- **Effet** : ÉCRITURE seulement avec --sortie ; dossiers temporaires supprimés
- **Limites** : Laboratoire, non souverain : aucune autorisation.

### `fonctions reunification programmes`

Rejoue les harnais des programmes de campagne S35-B retrouvés, contre la révision exacte de chacun.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] reunification programmes`
- **Paramètres** : `--archive` (obligatoire)
- **Fonctions natives réutilisées** : obsidia_p1_s35_programs_v1.rejouer
- **Résultat** : Verdict par programme ; code 0 si tous conformes, 2 sinon
- **Préconditions** : --archive : P1_REUNIFICATION_INTEGRALE_20261213.zip
- **Refus et erreurs** : PAQUETS_ABSENTS ; PAQUET_DIFFERENT_DE_LA_REFERENCE ; CHEMIN_HORS_DU_DOSSIER
- **Preuves** : Empreintes des paquets et des harnais
- **Effet** : Extraction dans un dossier temporaire supprimé ; archive lue seulement
- **Limites** : Laboratoire, non souverain : aucune autorisation. Programmes de campagne, pas fonctions du produit.

### `fonctions reunification questions`

Questions structurelles préparées pour décision : F-06 en deux obligations, Resources, relations de contrôle.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] reunification questions`
- **Paramètres** : aucun
- **Fonctions natives réutilisées** : obsidia_p1_structural_obligations_v1.etat
- **Résultat** : Décision attendue par question
- **Préconditions** : Aucune
- **Refus et erreurs** : Aucun
- **Preuves** : Contrôles exécutés sur la grammaire et l'algèbre réelles
- **Effet** : LECTURE
- **Limites** : Laboratoire, non souverain : aucune autorisation. Aucune loi canonique n'est modifiée.

### `fonctions reunification representer`

Représente un fichier JSON par l'IR L2 et par la grammaire typée, exige deux restitutions exactes et dérive les relations.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] reunification representer`
- **Paramètres** : `--sortie`; `fichier` (obligatoire)
- **Fonctions natives réutilisées** : obsidia_p1_reunification_v1.representer, obsidia_ir_l2_v1, obsidia_ir_candidate_grammar_v1, obsidia_ir_relation_algebra_candidate_v1
- **Résultat** : Empreintes, nombre de termes et de relations
- **Préconditions** : Fichier JSON
- **Refus et erreurs** : REPRESENTATIONS_DIVERGENTES ; limites de taille de la grammaire
- **Preuves** : Empreintes de l'IR et du graphe
- **Effet** : ÉCRITURE seulement avec --sortie
- **Limites** : Structure seulement ; une relation dérivée n'est pas une observation.

### `fonctions reunification induire`

Trouve la forme commune d'au moins deux exemples et contrôle la conformité de candidats.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] reunification induire`
- **Paramètres** : `--sortie`; `exemples` (obligatoire); `--candidats`
- **Fonctions natives réutilisées** : obsidia_p1_reunification_v1.induire, obsidia_native_formation_law_extraction_v1
- **Résultat** : Variables, contraintes, conformité ; code 2 si un candidat n'est pas conforme
- **Préconditions** : Listes JSON
- **Refus et erreurs** : DEUX_EXEMPLES_AU_MOINS
- **Preuves** : Empreinte de la forme induite
- **Effet** : ÉCRITURE seulement avec --sortie
- **Limites** : Hypothèse bornée aux exemples : ni règle native, ni équivalence de sens.

### `fonctions reunification equivalence`

Prouve ou réfute l'égalité de deux expressions sur int, bool ou bits:N.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] reunification equivalence`
- **Paramètres** : `--source` (obligatoire); `--cible` (obligatoire); `--domaine`
- **Fonctions natives réutilisées** : obsidia_p1_reunification_v1.equivalence_textuelle, obsidia_codex2.native_math_contracts.qualify_expression_pair
- **Résultat** : Verdict et contre-exemple ; code 0 seulement si l'égalité est prouvée
- **Préconditions** : Expressions Python en + - * & | ^ ; domaine int, bool ou bits:1 à bits:64
- **Refus et erreurs** : EXPRESSION_ILLISIBLE ; DOMAINE_INCONNU ; CONSTRUCTION_HORS_FRAGMENT
- **Preuves** : Forme normale exacte ou énumération complète
- **Effet** : LECTURE
- **Limites** : Vaut dans le modèle déclaré ; au-delà de 200 000 cas, le résultat est borné et le code est 2.

### `fonctions reunification analyser`

Lit un source Python, Java ou TypeScript sans l'exécuter ; pour Python, reconstruit l'arbre à partir du graphe.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] reunification analyser`
- **Paramètres** : `fichier` (obligatoire); `--langage` [python|java|typescript]
- **Fonctions natives réutilisées** : obsidia_p1_reunification_v1.analyser_code, obsidia_p1_reunification_v1.analyser_java, obsidia_codex2.python_language, obsidia_codex2.java_language
- **Résultat** : Compteurs et empreintes
- **Préconditions** : Java : JDK installé ; TypeScript : OBSIDIA_TYPESCRIPT_HOME vers un dossier contenant node_modules/typescript
- **Refus et erreurs** : Syntaxe invalide ; reconstruction non concordante ; JDK absent ; TYPESCRIPT_ABSENT
- **Preuves** : Empreintes de la source et de l'analyse
- **Effet** : LECTURE
- **Limites** : Aucune équivalence de comportement.

### `fonctions reunification lois`

Confronte les lois binaires de Codex 1 et de Codex 2 sur les 256 octets et compose chaque registre.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] reunification lois`
- **Paramètres** : aucun
- **Fonctions natives réutilisées** : obsidia_p1_reunification_v1.confronter_lois, obsidia_binary_representation_v1, obsidia_codex2.binary_representation
- **Résultat** : Écarts et statuts de composition ; code 2 si divergence
- **Préconditions** : Aucune entrée : catalogue interne des deux Codex
- **Refus et erreurs** : LOIS_DIVERGENTES
- **Preuves** : Contrôle exhaustif sur 8 bits
- **Effet** : LECTURE
- **Limites** : Limité aux octets de 8 bits.

### `fonctions reunification registres`

Rejoue les 43 registres récupérés de Codex 1 contre les moteurs de P1.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] reunification registres`
- **Paramètres** : `--sortie`; `--lean`; `--detail`
- **Fonctions natives réutilisées** : obsidia_p1_registry_replay_v1.rejouer
- **Résultat** : CONFORME, DIVERGENCE, NON_REJOUABLE ou DOCUMENTAIRE par règle ; code 2 s'il existe une divergence
- **Préconditions** : WSL avec GLib/Gio pour D-Bus ; Lean 4.36.0 pour --lean
- **Refus et erreurs** : NON_REJOUABLE si l'outil manque ; NON_LANCE pour Lean sans --lean
- **Preuves** : Exécution réelle des moteurs ; compilation Lean avec avertissements en erreurs
- **Effet** : ÉCRITURE seulement avec --sortie ; aucun message envoyé sur un bus
- **Limites** : Une preuve Lean porte sur le modèle, pas sur le programme Python. Une divergence n'est pas arbitrée.

### `fonctions reunification portabilite`

Contrôle les empreintes et l'origine des dépendances épinglées. Montre la provenance établie et la décision attendue.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] reunification portabilite`
- **Paramètres** : aucun
- **Fonctions natives réutilisées** : obsidia_portability_contract_v1.inspect_portability
- **Résultat** : État par module ; code 0 si la fermeture est vérifiée, 2 si HOLD
- **Préconditions** : portability_manifest_v1.json
- **Refus et erreurs** : MISSING ; HASH_DIVERGENT ; WRONG_VERSION_SUPERSEDED ; UNEXPECTED_SOURCE
- **Preuves** : SHA-256 et origine d'import
- **Effet** : LECTURE
- **Limites** : Une empreinte n'est ni une authenticité ni une autorisation.

### `fonctions reunification lots`

État des 172 lots de réunification et motif.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] reunification lots`
- **Paramètres** : `--etat`; `--qualification`; `--id`
- **Fonctions natives réutilisées** : obsidia_p1_native_reunification_state_v1.construire
- **Résultat** : Liste et bilan
- **Préconditions** : P1_METADATA_03/ETAT_LOTS.json
- **Refus et erreurs** : Fichier absent
- **Preuves** : Blobs Git et résultats de rejeu cités par lot
- **Effet** : LECTURE
- **Limites** : Aucun lot n'est autorisé : l'autorisation appartient au Fondateur et à KX108. Un successeur n'est pas un équivalent.

### `fonctions reunification couverture`

Couverture des 15 fonctions commerciales et des 27 capacités, avec huit réponses par élément.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] reunification couverture`
- **Paramètres** : `--id`
- **Fonctions natives réutilisées** : obsidia_p1_reunification_state_v1.construire
- **Résultat** : Synthèse, ou détail avec --id
- **Préconditions** : P1_METADATA_02/COUVERTURE_15_27_105.json
- **Refus et erreurs** : Fichier absent
- **Preuves** : Matrices P1 et chaînes exécutées
- **Effet** : LECTURE
- **Limites** : La présence d'une commande ne vaut pas qualification complète.

### `fonctions reunification campagne`

Organisation fictive suivie sur cinq périodes (remplacement, incident, réorganisation, départ), puis quinze altérations qui doivent être arrêtées.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] reunification campagne`
- **Paramètres** : `--sortie`; `--sans-alterations`
- **Fonctions natives réutilisées** : obsidia_p1_organization_campaign_v1.derouler
- **Résultat** : Périodes et altérations ; code 0 si toutes conformes, 2 sinon
- **Préconditions** : Aucune ; --sans-alterations pour les seules périodes
- **Refus et erreurs** : Altération non arrêtée : code 2
- **Preuves** : Étapes, refus et têtes d'historique par période
- **Effet** : ÉCRITURE seulement avec --sortie ; dossiers temporaires supprimés
- **Limites** : Laboratoire, non souverain : aucune autorisation. Données fictives.

### `fonctions reunification propositions`

Compare plusieurs optimisations d'une même fonction : durée, mémoire, instructions, complexité, croissance ; aucune n'est classée première.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] reunification propositions`
- **Paramètres** : `--sortie`
- **Fonctions natives réutilisées** : obsidia_p1_optimization_depth_v1.etude
- **Résultat** : Mesures, propositions refusées, dominées ou non, gains annoncés contre observés
- **Préconditions** : WSL (bac à sable confiné)
- **Refus et erreurs** : Garantie retirée ou résultat différent : proposition refusée
- **Preuves** : Mesures répétées sur ce poste
- **Effet** : ÉCRITURE seulement avec --sortie ; dossiers temporaires supprimés
- **Limites** : Laboratoire, non souverain : aucune autorisation. Croissance observée entre deux tailles, pas une preuve de complexité.

### `fonctions reunification composer`

Assemble un candidat à partir de fonctions natives existantes et le passe dans la chaîne CONSTRUIRE.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] reunification composer`
- **Paramètres** : `--sortie`; `nom` (obligatoire)
- **Fonctions natives réutilisées** : obsidia_p1_native_assembly_v1.besoin, obsidia_p1_reunification_v1.chaine_construire
- **Résultat** : Sans nom : liste ; avec nom : provenance des fragments et étapes de la chaîne
- **Préconditions** : WSL pour la qualification
- **Refus et erreurs** : Fragment différent de sa source, étape refusée : code 2
- **Preuves** : Empreinte de chaque fragment, essais confinés
- **Effet** : ÉCRITURE seulement avec --sortie ; dossiers temporaires supprimés
- **Limites** : Laboratoire, non souverain : aucune autorisation.

### `fonctions reunification essai`

Compare la version canonique et un correctif candidat dans des copies jetables.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] reunification essai`
- **Paramètres** : `--sortie`; `essai` (obligatoire) [finalite|rejeu|grammaire|analyseur]; `--suites`
- **Fonctions natives réutilisées** : obsidia_p1_candidate_trials_v1.eprouver
- **Résultat** : Réussites et échecs par version ; code 0 si le candidat est conforme sans régression
- **Préconditions** : Nom d'essai : finalite, rejeu, grammaire ou analyseur ; --suites ajoute les suites natives
- **Refus et erreurs** : Correctif inapplicable : refus
- **Preuves** : Résultat de chaque cas, empreintes, canonique inchangé
- **Effet** : ÉCRITURE seulement avec --sortie ; dossiers temporaires supprimés
- **Limites** : Laboratoire, non souverain : aucune autorisation. Un essai réussi n'applique rien : la décision appartient au Fondateur.

### `fonctions reunification decisions`

Correctifs candidats, options de portabilité et questions réservées au Fondateur.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] reunification decisions`
- **Paramètres** : aucun
- **Fonctions natives réutilisées** : obsidia_p1_decision_options_v1.dossier
- **Résultat** : Options, effets et recommandation
- **Préconditions** : P1_METADATA_04/OPTIONS_DE_DECISION.json
- **Refus et erreurs** : Fichier absent
- **Preuves** : Épreuves citées par élément
- **Effet** : LECTURE
- **Limites** : Laboratoire, non souverain : aucune autorisation. Rien n'est appliqué ; les HOLD sont conservés.

### `fonctions reunification fermeture`

Sort des 109 lots restés ouverts après METADATA-03.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] reunification fermeture`
- **Paramètres** : `--ouverts`; `--id`
- **Fonctions natives réutilisées** : obsidia_p1_lots_closure_v1.fermer
- **Résultat** : Liste, sort et motif ; --ouverts pour ce qui reste
- **Préconditions** : P1_METADATA_04/FERMETURE_DES_LOTS.json
- **Refus et erreurs** : Fichier absent
- **Preuves** : Comparaison calculée, anciennes suites et différentiel
- **Effet** : LECTURE
- **Limites** : Laboratoire, non souverain : aucune autorisation. Fermé ne veut dire ni qualifié, ni autorisé.

### `fonctions reunification matrice`

Quinze fonctions commerciales et vingt-sept capacités sur huit dimensions.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] reunification matrice`
- **Paramètres** : `--id`
- **Fonctions natives réutilisées** : obsidia_p1_functional_matrix_v1.matrice
- **Résultat** : Niveau par ligne ; --id pour le détail
- **Préconditions** : P1_METADATA_04/MATRICE_15_27.json
- **Refus et erreurs** : Preuve citée introuvable : code 2
- **Preuves** : Étapes, contre-épreuves et altérations nommées
- **Effet** : LECTURE
- **Limites** : Laboratoire, non souverain : aucune autorisation. Une fonction exercée n'est pas une fonction qualifiée.

### `fonctions reunification controle`

Succession, atteignabilité et garde dans un texte LLVM, sans outil LLVM.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] reunification controle`
- **Paramètres** : `fichier` (obligatoire); `--fonction`; `--garde`; `--effet`
- **Fonctions natives réutilisées** : obsidia_p1_llvm_text_projection_v1.projeter, obsidia_p1_control_relations_v1.garantie_gardee
- **Résultat** : Blocs, chemins témoins ; avec --garde et --effet : l'effet est-il toujours derrière la garde ?
- **Préconditions** : Fichier .ll facultatif (exemple par défaut), nom de fonction
- **Refus et erreurs** : Fonction absente, cible de branchement inconnue
- **Preuves** : Ligne source de chaque arête
- **Effet** : LECTURE
- **Limites** : Laboratoire, non souverain : aucune autorisation. Texte non vérifié par LLVM ; ni exécution, ni cause.

### `fonctions reunification conjointe`

Une mission fictive traverse GOUVERNER, CONSTRUIRE et OPTIMISER ; six altérations et le retrait de chaque Codex.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] reunification conjointe`
- **Paramètres** : `--sortie`
- **Fonctions natives réutilisées** : obsidia_p1_joint_qualification_v1.qualifier
- **Résultat** : Étapes par chaîne, liaisons, altérations arrêtées, dépendances observées
- **Préconditions** : WSL ; environ deux minutes
- **Refus et erreurs** : Code 2 si une liaison est fausse ou une altération non arrêtée
- **Preuves** : Dossier scellé avec --sortie
- **Effet** : ÉCRITURE seulement avec --sortie ; dossiers temporaires supprimés
- **Limites** : Laboratoire, non souverain : aucune autorisation. Données fictives.

### `fonctions reunification approfondir`

Contre-épreuves supplémentaires des fonctions les moins éprouvées.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] reunification approfondir`
- **Paramètres** : `--sortie`; `epreuve` (obligatoire)
- **Fonctions natives réutilisées** : obsidia_p1_function_depth_v1.eprouver
- **Résultat** : Épreuve, influence, étape d'arrêt
- **Préconditions** : Noms d'épreuves facultatifs ; WSL pour CONSTRUIRE et OPTIMISER ; environ une minute
- **Refus et erreurs** : Épreuve inconnue ; code 2 si une épreuve est sans effet
- **Preuves** : Exécutions saine et altérée comparées
- **Effet** : ÉCRITURE seulement avec --sortie ; dossiers temporaires supprimés
- **Limites** : Laboratoire, non souverain : aucune autorisation. Une fonction approfondie n'est pas intégralement qualifiée.

### `fonctions reunification ressources`

Planifier sous capacité variable, relever les conflits, comparer des allocations.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] reunification ressources`
- **Paramètres** : `--sortie`; `fichier` (obligatoire)
- **Fonctions natives réutilisées** : obsidia_p1_resources_v1.placer, obsidia_p1_resources_v1.conflits, obsidia_p1_resources_v1.comparer, obsidia_product_structural_optimization_v1.compare_candidates
- **Résultat** : Plan proposé, conflits, mesures par allocation
- **Préconditions** : Fichier JSON facultatif : organisation, besoins, a (date UTC), allocations facultatives
- **Refus et erreurs** : Capacité inconnue, observations contradictoires, unité incompatible, échéance dépassée
- **Preuves** : Empreinte du plan ; contrôleur indépendant du placement
- **Effet** : ÉCRITURE seulement avec --sortie ; dossiers temporaires supprimés
- **Limites** : Laboratoire, non souverain : aucune autorisation. Acquisition nouvelle, absente du patrimoine. Plan bon, pas optimal ; rien n'est alloué.

### `fonctions reunification candidat`

Les quatre correctifs éprouvés, leurs limites et les commandes pour les appliquer.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] reunification candidat`
- **Paramètres** : aucun
- **Fonctions natives réutilisées** : obsidia_p1_lab_candidate_v1.verifier_application
- **Résultat** : Effet, essais avant et après, limite, commande
- **Préconditions** : Aucune
- **Refus et erreurs** : Code 2 si un correctif ne s'applique plus
- **Preuves** : CORRECTIFS.json et CANDIDAT_LABORATOIRE.json de METADATA-05
- **Effet** : LECTURE
- **Limites** : Laboratoire, non souverain : aucune autorisation. N'applique rien ; décision réservée au Fondateur.

### `fonctions reunification arbitrages`

Les lots encore ouverts, regroupés par décision : problème, options, conséquences, commande.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] reunification arbitrages`
- **Paramètres** : `--lot`
- **Fonctions natives réutilisées** : obsidia_p1_metadata05_state_v1.lots
- **Résultat** : Une fiche par décision
- **Préconditions** : --lot facultatif
- **Refus et erreurs** : Lot qui n'est pas ouvert
- **Preuves** : LOTS_ET_DECISIONS.json
- **Effet** : LECTURE
- **Limites** : Laboratoire, non souverain : aucune autorisation. Documenter une décision ne ferme pas un lot.

### `fonctions reunification dossier`

Dossier final de la réunification : état, limites, décisions restantes.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] reunification dossier`
- **Paramètres** : `--json`
- **Fonctions natives réutilisées** : obsidia_p1_metadata05_state_v1.dossier_final
- **Résultat** : Synthèse, ou dossier complet avec --json
- **Préconditions** : Aucune
- **Refus et erreurs** : Dossier absent ou illisible
- **Preuves** : DOSSIER_FINAL_REUNIFICATION.json
- **Effet** : LECTURE
- **Limites** : Laboratoire, non souverain : aucune autorisation. Résultats enregistrés, non rejoués à l'affichage.

### `fonctions ordonnanceur demarrer`

Démarrer de un à quatre travailleurs de fond qui avancent les missions confiées.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] ordonnanceur demarrer`
- **Paramètres** : `--base-de-donnees`; `--nombre`; `--strategie`; `--heures`; `--inactif-s`
- **Fonctions natives réutilisées** : obsidia_p1_scheduler_v1.demarrer, obsidia_p1_scheduler_v1.Travailleur.boucle
- **Résultat** : Identifiant et pid de chaque travailleur
- **Préconditions** : Missions confiées par `ordonnanceur.confier`
- **Refus et erreurs** : Nombre, durée ou stratégie hors limites ; code 2
- **Preuves** : Baux, journal chaîné, bilan de fin par travailleur
- **Effet** : Processus locaux bornés à 24 h ; ÉCRIT dans --base (laboratoire)
- **Limites** : Service local de laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD. Au moins une fois, avec un seul résultat retenu ; n'approuve rien.

### `fonctions ordonnanceur arreter`

Demander l'arrêt propre des travailleurs.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] ordonnanceur arreter`
- **Paramètres** : `--base-de-donnees`; `--travailleur`
- **Fonctions natives réutilisées** : obsidia_p1_service_store_v1.Magasin.demander_arret
- **Résultat** : Demande enregistrée
- **Préconditions** : Aucune
- **Refus et erreurs** : Base illisible ; code 2
- **Preuves** : État ARRETE du travailleur
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : Service local de laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD. L'étape en cours se termine d'abord.

### `fonctions ordonnanceur etat`

Voir les travailleurs et, pour une organisation, la situation et le motif de chaque mission.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] ordonnanceur etat`
- **Paramètres** : `--base-de-donnees`; `--organisation`; `--acteur`
- **Fonctions natives réutilisées** : obsidia_p1_scheduler_v1.etat
- **Résultat** : Travailleurs ; missions, motifs, réservations
- **Préconditions** : --acteur inscrit avec LIRE pour voir les missions
- **Refus et erreurs** : Accès refusé ; code 2
- **Preuves** : Lu dans l'état versionné
- **Effet** : LECTURE seule
- **Limites** : Service local de laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD.

### `fonctions sauvegarde creer`

Copier l'état du service de façon cohérente, même pendant que les travailleurs tournent.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] sauvegarde creer`
- **Paramètres** : `--base-de-donnees`; `dossier` (obligatoire)
- **Fonctions natives réutilisées** : obsidia_p1_service_backup_v1.sauvegarder
- **Résultat** : Numéro d'état, empreinte, taille
- **Préconditions** : Dossier neuf ; espace libre suffisant
- **Refus et erreurs** : Dossier existant, taille excessive, secret détecté ; code 2
- **Preuves** : Manifeste sha256 de chaque fichier
- **Effet** : Écrit un dossier neuf
- **Limites** : Service local de laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD. 500 Mo au plus ; ni dépôts, ni archives, ni clés.

### `fonctions sauvegarde verifier`

Contrôler qu'une sauvegarde est complète et intacte.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] sauvegarde verifier`
- **Paramètres** : `--base-de-donnees`; `dossier` (obligatoire)
- **Fonctions natives réutilisées** : obsidia_p1_service_backup_v1.verifier
- **Résultat** : Intègre ou motif
- **Préconditions** : Aucune
- **Refus et erreurs** : Fichier absent, ajouté ou changé ; manifeste altéré ; code 2
- **Preuves** : Manifeste recalculé
- **Effet** : LECTURE seule
- **Limites** : Service local de laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD. Intègre ne veut pas dire à jour.

### `fonctions sauvegarde restaurer`

Restaurer dans une base vide, en lecture seule jusqu'à reconnaissance.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] sauvegarde restaurer`
- **Paramètres** : `--base-de-donnees`; `dossier` (obligatoire)
- **Fonctions natives réutilisées** : obsidia_p1_service_backup_v1.restaurer
- **Résultat** : État A_RECONNAITRE
- **Préconditions** : Base --base/service vide
- **Refus et erreurs** : Dossier non vide ; sauvegarde refusée ; code 2
- **Preuves** : Tête d'état comparée au manifeste
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : Service local de laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD. À un autre emplacement, les arrêts natifs restent liés à leur dépôt d'origine.

### `fonctions sauvegarde reconnaitre`

Reconnaître l'état restauré comme état courant.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] sauvegarde reconnaitre`
- **Paramètres** : `--base-de-donnees`; `--declaration`; `--sans-temoin`
- **Fonctions natives réutilisées** : obsidia_p1_service_backup_v1.reconnaitre, obsidia_p1_witness_registry_v1.Registre.fraicheur
- **Résultat** : Verdict et légitimité
- **Préconditions** : Déclaration du témoin, ou motif écrit si aucun témoin n'est reconnu
- **Refus et erreurs** : État plus ancien que le témoin ; témoin muet ; code 2
- **Preuves** : Reconnaissance conservée et journalisée
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : Service local de laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD.

### `fonctions temoin declarer`

Inscrire la fiche publique d'un témoin externe.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] temoin declarer`
- **Paramètres** : `--base-de-donnees`; `fiche` (obligatoire)
- **Fonctions natives réutilisées** : obsidia_p1_witness_registry_v1.Registre.declarer
- **Résultat** : État DECLARE
- **Préconditions** : Fiche produite par p1_temoin_portable_v1.py
- **Refus et erreurs** : Fiche illisible ; déjà déclaré ; code 2
- **Preuves** : Registre versionné
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : Service local de laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD. Un témoin sur ce poste n'est jamais indépendant ; C26 n'est pas qualifiée.

### `fonctions temoin reconnaitre`

Reconnaître un témoin déclaré : acte de la personne qui répond de l'installation.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] temoin reconnaitre`
- **Paramètres** : `--base-de-donnees`; `temoin` (obligatoire)
- **Fonctions natives réutilisées** : obsidia_p1_witness_registry_v1.Registre.reconnaitre
- **Résultat** : État RECONNU
- **Préconditions** : Aucun autre témoin actif
- **Refus et erreurs** : Déjà actif, révoqué ou remplacé ; code 2
- **Preuves** : Registre versionné, journal
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : Service local de laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD. Un témoin sur ce poste n'est jamais indépendant ; C26 n'est pas qualifiée.

### `fonctions temoin demande`

Écrire la demande à porter au témoin : un numéro et une empreinte ; avec --controle, un défi à usage unique.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] temoin demande`
- **Paramètres** : `--base-de-donnees`; `--sortie` (obligatoire); `--controle`
- **Fonctions natives réutilisées** : obsidia_p1_witness_registry_v1.Registre.demande
- **Résultat** : Fichier JSON
- **Préconditions** : Fichier de sortie neuf
- **Refus et erreurs** : Fichier existant ; code 2
- **Preuves** : Têtes des journaux revérifiées
- **Effet** : Écrit un fichier neuf
- **Limites** : Service local de laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD. Un témoin sur ce poste n'est jamais indépendant ; C26 n'est pas qualifiée.

### `fonctions temoin enregistrer`

Ranger la réponse signée du témoin comme ancre.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] temoin enregistrer`
- **Paramètres** : `--base-de-donnees`; `reponse` (obligatoire); `--demande` (obligatoire)
- **Fonctions natives réutilisées** : obsidia_p1_witness_registry_v1.Registre.enregistrer, obsidia_p1_functions_cli_v1.verify_witness
- **Résultat** : Compteur et nombre d'ancres
- **Préconditions** : Témoin reconnu ; demande correspondante
- **Refus et erreurs** : Signature, tête ou compteur refusés ; état changé depuis ; code 2
- **Preuves** : Déclaration signée conservée
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : Service local de laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD. Un témoin sur ce poste n'est jamais indépendant ; C26 n'est pas qualifiée.

### `fonctions temoin fraicheur`

Confronter l'état local à la dernière déclaration du témoin ; dit si une réponse ancienne rejouée est exclue.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] temoin fraicheur`
- **Paramètres** : `--base-de-donnees`; `--reponse`
- **Fonctions natives réutilisées** : obsidia_p1_witness_registry_v1.Registre.fraicheur, obsidia_p1_functions_cli_v1.freshness
- **Résultat** : A_JOUR, CONTINU, ROLLBACK_SUSPECTE, FORK_SUSPECT, INDETERMINE ou INCONNU
- **Préconditions** : Témoin reconnu
- **Refus et erreurs** : Verdict non admissible ; code 2
- **Preuves** : Signature vérifiée
- **Effet** : LECTURE seule
- **Limites** : Service local de laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD. Un témoin sur ce poste n'est jamais indépendant ; C26 n'est pas qualifiée.

### `fonctions temoin revoquer`

Révoquer ou retirer un témoin.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] temoin revoquer`
- **Paramètres** : `--base-de-donnees`; `temoin` (obligatoire); `--retrait`
- **Fonctions natives réutilisées** : obsidia_p1_witness_registry_v1.Registre.revoquer
- **Résultat** : Nouvel état
- **Préconditions** : Témoin déclaré ou reconnu
- **Refus et erreurs** : Déjà révoqué ; code 2
- **Preuves** : Registre versionné
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : Service local de laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD. Un témoin sur ce poste n'est jamais indépendant ; C26 n'est pas qualifiée.

### `fonctions temoin remplacer`

Remplacer un témoin en gardant la suite des compteurs.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] temoin remplacer`
- **Paramètres** : `--base-de-donnees`; `ancien` (obligatoire); `nouveau` (obligatoire); `--derniere`
- **Fonctions natives réutilisées** : obsidia_p1_witness_registry_v1.Registre.remplacer
- **Résultat** : Continuité démontrée ou rupture déclarée
- **Préconditions** : Nouveau témoin déclaré
- **Refus et erreurs** : Même clé ; état local en recul ; code 2
- **Preuves** : Succession conservée
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : Service local de laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD. Un témoin sur ce poste n'est jamais indépendant ; C26 n'est pas qualifiée.

### `fonctions temoin etat`

Lister les témoins et la dernière ancre.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] temoin etat`
- **Paramètres** : `--base-de-donnees`
- **Fonctions natives réutilisées** : obsidia_p1_witness_registry_v1.Registre.etat
- **Résultat** : Témoins, ancres, indépendance
- **Préconditions** : Aucune
- **Refus et erreurs** : Base illisible ; code 2
- **Preuves** : Registre versionné
- **Effet** : LECTURE seule
- **Limites** : Service local de laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD. Un témoin sur ce poste n'est jamais indépendant ; C26 n'est pas qualifiée.

### `fonctions pilote observer`

Relever les chantiers Git du poste sans rien modifier. Le relevé est confronté à l'historique Git et aux dossiers des campagnes, sauf --sans-acquis. Avec --sans-contenu, aucun fichier n'est ouvert et aucune identité n'est affirmée ; --non-suivis compte aussi les fichiers hors Git.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] pilote observer`
- **Paramètres** : `--base-de-donnees`; `--sortie` (obligatoire); `--depot`; `--sans-sessions`; `--sans-acquis`; `--sans-contenu`; `--non-suivis`; `--archive` (répétable)
- **Fonctions natives réutilisées** : obsidia_p1_internal_pilot_v1.observer
- **Résultat** : Relevé JSON : observé, déclaré, déduit, inconnu
- **Préconditions** : Fichier de sortie neuf
- **Refus et erreurs** : Fichier existant ; code 2
- **Preuves** : Empreinte du dépôt avant et après
- **Effet** : Écrit un fichier neuf ; Git en lecture seule
- **Limites** : Service local de laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD. Lecture et propositions seulement : aucun chantier n'est modifié.

### `fonctions pilote lancer`

Ouvrir ou réviser la mission du pilote Obsidia et mener l'analyse jusqu'à votre décision. Chaque proposition porte son avancement : restant, partiel, déjà effectué, non établi ou obsolète.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] pilote lancer`
- **Paramètres** : `--base-de-donnees`; `--releve`
- **Fonctions natives réutilisées** : obsidia_p1_internal_pilot_v1.lancer, obsidia_p1_internal_pilot_v1.workflow
- **Résultat** : Mission en attente d'approbation
- **Préconditions** : Aucune
- **Refus et erreurs** : Relevé illisible ; code 2
- **Preuves** : Mission versionnée, contrôleur indépendant
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : Service local de laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD. Lecture et propositions seulement : aucun chantier n'est modifié.

### `fonctions pilote etat`

Lire la situation et les propositions du pilote.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] pilote etat`
- **Paramètres** : `--base-de-donnees`; `--json`
- **Fonctions natives réutilisées** : obsidia_p1_internal_pilot_v1.etape
- **Résultat** : Situation, propositions, qualification
- **Préconditions** : Mission lancée
- **Refus et erreurs** : Mission absente ; code 2
- **Preuves** : Résultats versionnés
- **Effet** : LECTURE seule
- **Limites** : Service local de laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD. Lecture et propositions seulement : aucun chantier n'est modifié.

### `fonctions metiers catalogue`

Lister les domaines métiers et leurs opérations : mandat exigé, entrées, contraintes, dépendances, preuves.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] metiers catalogue`
- **Paramètres** : `--base-de-donnees`
- **Fonctions natives réutilisées** : obsidia_p1_business_domains_v1.catalogue
- **Résultat** : Domaines et opérations
- **Préconditions** : Aucune
- **Refus et erreurs** : Aucun ; code 2
- **Preuves** : Packs UDIP V1 validés
- **Effet** : LECTURE seule
- **Limites** : Laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD. Une organisation peut fournir son propre domaine dans son besoin.

### `fonctions metiers traduire`

Traduire un besoin métier structuré en workflow, sans ouvrir de mission.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] metiers traduire`
- **Paramètres** : `--base-de-donnees`; `besoin` (obligatoire); `--json`
- **Fonctions natives réutilisées** : obsidia_p1_need_translation_v1.traduire, obsidia_p1_business_workflow_v1.composer
- **Résultat** : Trace de chaque niveau, analyse, empreinte de l'IR
- **Préconditions** : Besoin JSON d'une des neuf classes
- **Refus et erreurs** : Domaine, opération, entrée ou constat manquant, nommé ; code 2
- **Preuves** : IR natif, contrat haché
- **Effet** : LECTURE seule
- **Limites** : Laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD. Besoin structuré : aucune compréhension libre du langage.

### `fonctions metiers optimiser`

Optimiser les données d'une organisation dans un des quatorze domaines : diagnostic, propositions concurrentes, arbitrages, second calcul.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] metiers optimiser`
- **Paramètres** : `--base-de-donnees`; `contrat` (obligatoire); `--json`
- **Fonctions natives réutilisées** : obsidia_p1_domain_optimization_v1.derouler
- **Résultat** : Insuffisances, propositions à relire, refus motivés, nature des gains
- **Préconditions** : Contrat JSON : domaine, tables, indicateurs, contraintes, leviers
- **Refus et erreurs** : Contrat illisible, requête refusée, levier sur une donnée protégée ; code 2
- **Preuves** : Chaque chiffre refait par un second chemin
- **Effet** : LECTURE seule
- **Limites** : Laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD. Gains simulés ou estimés tant qu'aucune exécution ne les a mesurés.

### `fonctions metiers inverser`

Ramener un workflow ou un outil de gestion au besoin, en nommant ce qui ne revient pas.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] metiers inverser`
- **Paramètres** : `--base-de-donnees`; `fichier` (obligatoire)
- **Fonctions natives réutilisées** : obsidia_p1_need_translation_v1.inverser
- **Résultat** : Besoin et liste des pertes
- **Préconditions** : Workflow JSON ou outil produit (.py)
- **Refus et erreurs** : NON_INVERSIBLE ; code 2
- **Preuves** : Retour recompilé à l'identique pour un workflow
- **Effet** : LECTURE seule
- **Limites** : Laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD. Objectif, exemples et noms de rôles ne sont pas retrouvés.

### `fonctions metiers parcours`

Mener le parcours d'une organisation fictive (A à E) dans le service commun, jusqu'à la décision d'une personne.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] metiers parcours`
- **Paramètres** : `--base-de-donnees`; `organisation` (obligatoire); `--releve`; `--relecture-fictive`; `--json`
- **Fonctions natives réutilisées** : obsidia_p1_integrated_journeys_v1.ouvrir, obsidia_p1_scheduler_v1.Travailleur.tour
- **Résultat** : État de la mission, étapes, proposition
- **Préconditions** : --base de laboratoire où ce parcours n'est pas déjà ouvert
- **Refus et erreurs** : Organisation inconnue ; mission déjà ouverte ; code 2
- **Preuves** : Mission versionnée, journal chaîné
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : Laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD. Données et personnes fictives.

### `fonctions accueil modele`

Écrire une déclaration d'organisation fictive, à remplacer par la vôtre.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] accueil modele`
- **Paramètres** : `--base-de-donnees`; `--sortie` (obligatoire); `--cas` [COMMERCE|INDUSTRIE|ADMINISTRATION]
- **Fonctions natives réutilisées** : obsidia_p1_operational01_data_v1.declaration
- **Résultat** : Fichier JSON
- **Préconditions** : Fichier de sortie neuf
- **Refus et erreurs** : Fichier existant ; code 2
- **Preuves** : Aucune
- **Effet** : Écrit un fichier neuf
- **Limites** : Service local de laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD. Exemple fictif.

### `fonctions accueil verifier`

Contrôler une déclaration : chaque erreur est nommée, chaque manque signalé.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] accueil verifier`
- **Paramètres** : `--base-de-donnees`; `declaration` (obligatoire)
- **Fonctions natives réutilisées** : obsidia_p1_operation_v1.verifier
- **Résultat** : Recevable ou non, erreurs, signalements
- **Préconditions** : Aucune
- **Refus et erreurs** : Référence inconnue, mandat sans fin, aucune personne pour approuver, donnée personnelle ; code 2
- **Preuves** : Aucune
- **Effet** : LECTURE seule
- **Limites** : Service local de laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD. Ne prouve pas l'exactitude de ce qui est déclaré.

### `fonctions accueil accueillir`

Créer l'organisation, ses acteurs, ses droits et son premier palier.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] accueil accueillir`
- **Paramètres** : `--base-de-donnees`; `declaration` (obligatoire)
- **Fonctions natives réutilisées** : obsidia_p1_operation_v1.accueillir, obsidia_p1_operation_v1.compiler
- **Résultat** : État ACCUEILLIE
- **Préconditions** : Déclaration recevable
- **Refus et erreurs** : Déclaration refusée ; organisation déjà accueillie autrement ; code 2
- **Preuves** : Objets versionnés et journal
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : Service local de laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD. Relancer la commande est sans danger. Aucune donnée personnelle : l'historique ne s'efface pas.

### `fonctions maintenance etat`

Lire la version de la base, son intégrité et son compteur.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] maintenance etat`
- **Paramètres** : `--base-de-donnees`
- **Fonctions natives réutilisées** : obsidia_p1_service_maintenance_v1.etat
- **Résultat** : Schéma, intégrité, travailleurs, taille
- **Préconditions** : Aucune
- **Refus et erreurs** : Base altérée ou plus récente que le programme ; code 2
- **Preuves** : Toutes les chaînes relues
- **Effet** : LECTURE seule
- **Limites** : Service local de laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD.

### `fonctions maintenance migrer`

Changer la version de la base, dans un sens ou dans l'autre.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] maintenance migrer`
- **Paramètres** : `--base-de-donnees`; `--sauvegarde` (obligatoire); `--vers`
- **Fonctions natives réutilisées** : obsidia_p1_service_maintenance_v1.migrer
- **Résultat** : Versions de départ et d'arrivée, contenu comparé
- **Préconditions** : Sauvegarde de l'état exact ; aucun travailleur actif
- **Refus et erreurs** : Sauvegarde d'un autre état ; étape en cours ; contenu changé ; code 2
- **Preuves** : Empreinte du contenu avant et après
- **Effet** : ÉCRIT dans --base (laboratoire)
- **Limites** : Service local de laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD. Interrompue, elle n'a pas eu lieu.

### `fonctions maintenance revenir`

Revenir à une sauvegarde dans un dossier neuf, sans rendre une autorité retirée depuis.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] maintenance revenir`
- **Paramètres** : `--base-de-donnees`; `sauvegarde` (obligatoire); `nouveau_dossier` (obligatoire)
- **Fonctions natives réutilisées** : obsidia_p1_service_maintenance_v1.revenir, obsidia_p1_service_maintenance_v1.reporter_autorite, obsidia_p1_service_backup_v1.restaurer
- **Résultat** : État à reconnaître, retraits reportés
- **Préconditions** : Dossier neuf ; sauvegarde intègre
- **Refus et erreurs** : Sauvegarde altérée ; dossier non vide ; code 2
- **Preuves** : Report compté par genre
- **Effet** : Écrit un dossier neuf
- **Limites** : Service local de laboratoire, non souverain : aucune autorisation d'exécution, KX108 répond HOLD. L'état quitté reste intact. S'il est illisible, le report est dit non établi.

### `fonctions paquet construire`

Fabriquer le paquet d'exploitation depuis un commit : même commit, mêmes octets.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] paquet construire`
- **Paramètres** : `--base-de-donnees`; `--sortie` (obligatoire); `--commit`
- **Fonctions natives réutilisées** : obsidia_p1_package_v1.construire
- **Résultat** : Fichier ZIP, empreinte, taille
- **Préconditions** : Fichier de sortie neuf ; dépôt Git
- **Refus et erreurs** : Commit inconnu ; fichier existant ; code 2
- **Preuves** : Manifeste sha256 de chaque fichier
- **Effet** : Écrit un fichier neuf ; Git en lecture seule
- **Limites** : Le paquet contient des sources du noyau : ne pas le publier. Essayé sur ce poste seulement, dans un dossier isolé.

### `fonctions paquet verifier`

Contrôler un paquet sans le déplier.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] paquet verifier`
- **Paramètres** : `--base-de-donnees`; `paquet` (obligatoire)
- **Fonctions natives réutilisées** : obsidia_p1_package_v1.lire_paquet
- **Résultat** : Version, commit, dépendances, exclusions
- **Préconditions** : Aucune
- **Refus et erreurs** : Fichier absent, ajouté ou changé ; chemin interdit ; code 2
- **Preuves** : Manifeste recalculé
- **Effet** : LECTURE seule
- **Limites** : Le paquet contient des sources du noyau : ne pas le publier. Essayé sur ce poste seulement, dans un dossier isolé.

### `fonctions paquet installer`

Installer dans un dossier choisi, sans réseau ni droit d'administrateur.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] paquet installer`
- **Paramètres** : `--base-de-donnees`; `paquet` (obligatoire); `racine` (obligatoire)
- **Fonctions natives réutilisées** : obsidia_p1_package_v1.installer
- **Résultat** : Version installée, ce qui manque sur le poste
- **Préconditions** : Dossier neuf ; Python 3.11 ou plus
- **Refus et erreurs** : Paquet altéré ; dépendance absente ; dossier occupé ; chemin trop long ; code 2
- **Preuves** : Fichiers comparés au manifeste
- **Effet** : Écrit un dossier neuf
- **Limites** : Le paquet contient des sources du noyau : ne pas le publier. Essayé sur ce poste seulement, dans un dossier isolé. N'installe pas les dépendances Python.

### `fonctions paquet mettre-a-jour`

Passer à une version nouvelle ; la bascule est le dernier geste.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] paquet mettre-a-jour`
- **Paramètres** : `--base-de-donnees`; `paquet` (obligatoire); `racine` (obligatoire)
- **Fonctions natives réutilisées** : obsidia_p1_package_v1.mettre_a_jour, obsidia_p1_service_maintenance_v1.migrer, obsidia_p1_service_backup_v1.sauvegarder
- **Résultat** : Étapes faites, sauvegarde, données conservées
- **Préconditions** : Aucun travailleur actif
- **Refus et erreurs** : Paquet altéré ; données non prêtes ou changées ; code 2
- **Preuves** : Compteur et tête comparés
- **Effet** : ÉCRITURE seulement dans le dossier nommé
- **Limites** : Le paquet contient des sources du noyau : ne pas le publier. Essayé sur ce poste seulement, dans un dossier isolé. Interrompue, la relancer.

### `fonctions paquet revenir`

Reprendre la version précédente sans toucher aux données.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] paquet revenir`
- **Paramètres** : `--base-de-donnees`; `racine` (obligatoire)
- **Fonctions natives réutilisées** : obsidia_p1_package_v1.revenir
- **Résultat** : Version reprise
- **Préconditions** : Version précédente intacte et capable de lire la base
- **Refus et erreurs** : Base illisible par cette version ; aucune version précédente ; code 2
- **Preuves** : Fichiers comparés au manifeste
- **Effet** : ÉCRITURE seulement dans le dossier nommé
- **Limites** : Le paquet contient des sources du noyau : ne pas le publier. Essayé sur ce poste seulement, dans un dossier isolé.

### `fonctions paquet etat`

Dire si l'installation est conforme, modifiée ou en cours de mise à jour.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] paquet etat`
- **Paramètres** : `--base-de-donnees`; `racine` (obligatoire)
- **Fonctions natives réutilisées** : obsidia_p1_package_v1.etat
- **Résultat** : État, version, écarts
- **Préconditions** : Aucune
- **Refus et erreurs** : Non installé, modifié ou interrompu ; code 2
- **Preuves** : Fichiers comparés au manifeste
- **Effet** : LECTURE seule
- **Limites** : Le paquet contient des sources du noyau : ne pas le publier. Essayé sur ce poste seulement, dans un dossier isolé.

### `fonctions paquet desinstaller`

Retirer les fichiers du programme, en gardant les données.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] paquet desinstaller`
- **Paramètres** : `--base-de-donnees`; `racine` (obligatoire)
- **Fonctions natives réutilisées** : obsidia_p1_package_v1.desinstaller
- **Résultat** : Nombre retiré, fichiers conservés
- **Préconditions** : Installation présente
- **Refus et erreurs** : Non installé ; code 2
- **Preuves** : Seuls les fichiers identiques au manifeste sont retirés
- **Effet** : ÉCRITURE seulement dans le dossier nommé
- **Limites** : Le paquet contient des sources du noyau : ne pas le publier. Essayé sur ce poste seulement, dans un dossier isolé. Les données et tout fichier modifié ou ajouté restent.

### `fonctions memoire creer`

Crée et persiste un checkpoint de mémoire fractale à partir d'une session de laboratoire. Avec --persister : enregistre aussi l'association de session (chaînée) pour la retrouver après un redémarrage (`memoire session-retrouver`).

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] memoire creer`
- **Paramètres** : `--session` (obligatoire); `--relation` (répétable); `--persister`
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

### `fonctions memoire session-retrouver`

Après un redémarrage : retrouve la référence persistée d'une session et la ré-associe à son checkpoint.

- **Commande** : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] memoire session-retrouver`
- **Paramètres** : `--session` (obligatoire)
- **Fonctions natives réutilisées** : persistent_fractal_memory.rehydrate_session_checkpoint_reference
- **Résultat** : Checkpoint retrouvé et projection de continuité ; indicateurs : registre cognitif restauré faux, autorité des preuves restaurée fausse, admission de connaissance fausse, exécution autorisée fausse ; code 0.
- **Préconditions** : Une association de session persistée avec `memoire creer --persister`.
- **Refus et erreurs** : Aucune association pour cette session, divergence de référence ou checkpoint altéré : HOLD natif, code 2.
- **Preuves** : Chaîne d'associations (séquence, parent) et checkpoint rechargé et validé par hachage.
- **Effet** : LECTURE du magasin de laboratoire.
- **Limites** : Ne restaure ni le registre cognitif ni l'autorité des preuves ; KX108 seul admet une connaissance.

## Zones natives (introspection de leurs analyseurs réels)

Appelables par la même porte unique : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py <zone> <commande> [options]`. Chaque zone garde son contrat natif ; la CLI unique ne les réécrit pas.

### Zone `admin`

Surface d'administration NON souveraine : revue, préparation et vérification. Les opérations de registre G4Q ne s'exécutent que contre le registre de LABORATOIRE (C655) explicitement fourni et des preuves signées de laboratoire.

- **Source native** : scripts/obsidia_p1_admin_cli_v1.py (module natif ; 80 commandes, 14 groupes)
- **Entrées** : Arguments en ligne de commande ; fichiers JSON de déclaration, de demande ou de réponse ; bases de laboratoire (--db, --replay-db, --config) ; certaines commandes lisent des dossiers de dépendances G4P/G4Q situés dans le dossier Téléchargements de l'utilisateur.
- **Sorties** : JSON sur la sortie standard (un schéma par commande, par exemple P1_ADMIN_STATUS_V1) ; les commandes à --output écrivent en plus le fichier demandé.
- **Codes de sortie** : `0` = opération aboutie ; `2` = statut HOLD, REJECTED ou BLOCK, ou exception interceptée (refus légitime ou entrée invalide)
- **Préconditions** : Dossiers de dépendances G4P/G4Q présents dans Téléchargements pour founder review, g4p/g4q et trust ; fichiers d'entrée valides ; base de laboratoire initialisée (trust lab-init) avant register, read, suspend, revoke, verify.
- **Refus et erreurs** : Entrée absente ou invalide, hachage non conforme, rejeu détecté (base de rejeu), registre non initialisé : réponse HOLD ou REJECTED avec le motif, code 2.
- **Preuves** : Reçus et dossiers JSON chaînés par hachage ; journal d'historique du registre de laboratoire (trust history) ; la section physical_witness de `status` est une DÉCLARATION fournie par l'utilisateur (USER_SUPPLIED_DECLARATION_NOT_REVALIDATED), pas une mesure.
- **Effet** : LECTURE, ou ÉCRITURE d'un fichier candidat (--output), ou écriture dans une base de LABORATOIRE fournie (--db, --replay-db). Jamais d'effet sur le monde réel.
- **Limites d'autorité** : Ne modifie jamais RULE_CONTRACT_REGISTRY, ne crée ni compte, ni service, ni ACL Windows, ne démarre aucun IPC, n'invoque pas le writer gouverné, n'émet aucune décision KX108, ne synthétise aucune approbation du Fondateur. FREEZE et RELEASE restent HOLD.

**Groupes**

- `status` : Instantané d'état (P1_ADMIN_STATUS_V1) : règles de registre TOOLING_BUILD actives, indicateurs d'autorité, liste des commandes.
- `founder` : Préparation, vérification et revue des artefacts d'identité et de mandat du Fondateur (genèse, déclarations constituantes, challenges et signatures G4P/G4Q, mandats). Prépare des dossiers à signer ailleurs ; ne signe rien.
- `trust` : Registre de confiance : demandes d'ancrage, validation, et registre de LABORATOIRE (lab-init, register, suspend, revoke, verify, history).
- `verifier` : Demandes de vérificateur, défi et revue d'attestation de mesure ; préparation uniquement.
- `sigma` : Revue, demande, dossiers de qualification, validation d'approbation et collecte de mesures natives de Sigma (consultatif).
- `writer` : Plans et contrôles préalables du writer gouverné (preflight, isolation, comptes, déploiement, IPC, ACL, restauration) : PLANS seulement, le writer n'est jamais invoqué.
- `build` : Revue des demandes de construction (build review).
- `pre` : Statut des décisions PRE et soumission d'un PRE depuis une transaction.
- `post` : Statut des décisions POST.
- `transaction` : Colonne vertébrale de preuve d'une transaction (spine).
- `c132` : Export de point de contrôle et demandes/revues de témoin C132.
- `contextual-rule` : Déclaration, consommation et cycle de vie d'une règle contextuelle candidate.
- `constitution` : Évaluation constitutionnelle d'une opération native (lecture ; le fichier de sortie doit être nouveau).
- `create` : Préparation et revue d'une création.

**Commandes de la zone `admin` (80)**

- `admin status` — aucun paramètre · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `admin founder review` — aucun paramètre · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `admin founder genesis` — `--registry-db` · effet d'après les paramètres : ÉCRITURE possible dans une base de LABORATOIRE fournie (paramètre --db / --replay-db) — à confirmer dans la source native
- `admin founder prepare` — `--identity` (obligatoire); `--constitution-ref` (obligatoire); `--key-id` (obligatoire); `--scope` (obligatoire); `--contract-version` (obligatoire); `--source-ref`; `--output` (obligatoire) · effet d'après les paramètres : ÉCRIT le fichier candidat demandé (--output) ; sans autre effet connu — à confirmer dans la source native
- `admin founder g4p-prepare` — `--output` (obligatoire); `--ttl-seconds` · effet d'après les paramètres : ÉCRIT le fichier candidat demandé (--output) ; sans autre effet connu — à confirmer dans la source native
- `admin founder g4p-verify` — `--challenge` (obligatoire); `--response` (obligatoire); `--replay-db` (obligatoire) · effet d'après les paramètres : ÉCRITURE possible dans une base de LABORATOIRE fournie (paramètre --db / --replay-db) — à confirmer dans la source native
- `admin founder g4p-import` — `--receipt` (obligatoire); `--receipt-sha256` (obligatoire); `--output` (obligatoire) · effet d'après les paramètres : ÉCRIT le fichier candidat demandé (--output) ; sans autre effet connu — à confirmer dans la source native
- `admin founder g4q-prepare` — `--declaration` (obligatoire); `--mandate`; `--g4p-dir`; `--output` (obligatoire); `--fresh-challenge`; `--fresh-response`; `--replay-db`; `--g4p-receipt`; `--g4p-receipt-sha256` · effet d'après les paramètres : ÉCRITURE possible dans une base de LABORATOIRE fournie (paramètre --db / --replay-db) — à confirmer dans la source native
- `admin founder signature-prepare` — `--declaration` (obligatoire); `--constitution` (obligatoire); `--output` (obligatoire); `--lifetime-seconds` · effet d'après les paramètres : ÉCRIT le fichier candidat demandé (--output) ; sans autre effet connu — à confirmer dans la source native
- `admin founder signature-import` — `--dossier` (obligatoire); `--response` (obligatoire); `--output` (obligatoire) · effet d'après les paramètres : ÉCRIT le fichier candidat demandé (--output) ; sans autre effet connu — à confirmer dans la source native
- `admin founder signature-verify` — `--declaration` (obligatoire); `--constitution` (obligatoire); `--package` (obligatoire); `--replay-db` (obligatoire); `--output` (obligatoire) · effet d'après les paramètres : ÉCRITURE possible dans une base de LABORATOIRE fournie (paramètre --db / --replay-db) — à confirmer dans la source native
- `admin founder signature-consume-g4q` — `--declaration` (obligatoire); `--package` (obligatoire); `--receipt` (obligatoire); `--constitution` (obligatoire); `--replay-db` (obligatoire); `--g4p-dir`; `--output` (obligatoire) · effet d'après les paramètres : ÉCRITURE possible dans une base de LABORATOIRE fournie (paramètre --db / --replay-db) — à confirmer dans la source native
- `admin founder g4q-policy-prepare` — `--policy-body` (obligatoire); `--root-certificate-der` (obligatoire); `--output` (obligatoire) · effet d'après les paramètres : ÉCRIT le fichier candidat demandé (--output) ; sans autre effet connu — à confirmer dans la source native
- `admin founder g4q-policy-import` — `--dossier` (obligatoire); `--response` (obligatoire); `--output` (obligatoire) · effet d'après les paramètres : ÉCRIT le fichier candidat demandé (--output) ; sans autre effet connu — à confirmer dans la source native
- `admin founder g4q-policy-verify-candidate` — `--policy` (obligatoire) · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `admin founder g4q-challenge-prepare` — `--issuer-id` (obligatoire); `--issuer-jurisdiction-ref` (obligatoire); `--issuer-certificate-chain` (obligatoire); `--policy` (obligatoire); `--policy-predecessors` (obligatoire); `--replay-db` (obligatoire); `--ttl-seconds`; `--output` (obligatoire) · effet d'après les paramètres : ÉCRITURE possible dans une base de LABORATOIRE fournie (paramètre --db / --replay-db) — à confirmer dans la source native
- `admin founder g4q-verify` — `--binding`; `--revocation`; `--issuer-public-key`; `--expected-nonce` · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `admin founder g4q-admit` — `--evidence-package` (obligatoire); `--policy` (obligatoire); `--policy-predecessors` (obligatoire); `--challenge` (obligatoire); `--expected-nonce` (obligatoire); `--replay-db` (obligatoire); `--output` (obligatoire) · effet d'après les paramètres : ÉCRITURE possible dans une base de LABORATOIRE fournie (paramètre --db / --replay-db) — à confirmer dans la source native
- `admin founder c875-review` — `--config` (obligatoire); `--machine-id` (obligatoire) · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `admin founder mandate-prepare` — `--mandate-id` (obligatoire); `--holder` (obligatoire); `--function` (obligatoire); `--jurisdiction` (obligatoire); `--origin-authority-ref` (obligatoire); `--declaration` (obligatoire); `--right` (obligatoire) (répétable); `--duty` (obligatoire) (répétable); `--limit` (obligatoire) (répétable); `--delegable-right` (répétable); `--delegation-condition` (répétable); `--delegable-function` (répétable); `--require-delegated-organization-relationship`; `--delegated-relationship-kind` (répétable); `--delegated-organization-ref`; `--authority-family`; `--principal-kind`; `--parent-mandate`; `--valid-from-utc`; `--expires-utc`; `--validity-kind` [FIXED_TERM|INDEFINITE]; `--organization-binding`; `--temporal-basis-ref` (répétable); `--evidence-ref` (répétable); `--output` (obligatoire) · effet d'après les paramètres : ÉCRIT le fichier candidat demandé (--output) ; sans autre effet connu — à confirmer dans la source native
- `admin founder mandate-resolve` — `--mandate` (obligatoire); `--identity` (obligatoire); `--function` (obligatoire); `--jurisdiction` (obligatoire); `--operation` (obligatoire); `--parent-mandate`; `--proof-state` · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `admin founder mandate-stage` — `--db` (obligatoire); `--mandate` (obligatoire) · effet d'après les paramètres : ÉCRITURE possible dans une base de LABORATOIRE fournie (paramètre --db / --replay-db) — à confirmer dans la source native
- `admin founder mandate-registration-request` — `--mandate` (obligatoire); `--genesis-transition`; `--g4q-evidence`; `--origin-authority`; `--output` (obligatoire) · effet d'après les paramètres : ÉCRIT le fichier candidat demandé (--output) ; sans autre effet connu — à confirmer dans la source native
- `admin founder mandate-origin-grant-prepare` — `--mandate` (obligatoire); `--constitution-ref` (obligatoire); `--g4p-public-key-id` (obligatoire); `--output` (obligatoire) · effet d'après les paramètres : ÉCRIT le fichier candidat demandé (--output) ; sans autre effet connu — à confirmer dans la source native
- `admin founder mandate-registration-receipt-review` — `--receipt` (obligatoire); `--mandate` (obligatoire); `--registry-id` (obligatoire); `--signer-public-key` (obligatoire); `--output` (obligatoire) · effet d'après les paramètres : ÉCRIT le fichier candidat demandé (--output) ; sans autre effet connu — à confirmer dans la source native
- `admin founder mandate-registration-receipt-lab-emit` — `--config` (obligatoire); `--db` (obligatoire); `--mandate-id` (obligatoire); `--registration-request` (obligatoire); `--approval` (obligatoire); `--nonce` (obligatoire); `--output` (obligatoire); `--signer-public-key-output` (obligatoire) · effet d'après les paramètres : ÉCRITURE possible dans une base de LABORATOIRE fournie (paramètre --db / --replay-db) — à confirmer dans la source native
- `admin founder mandate-inspect` — `--db` (obligatoire); `--mandate-id` (obligatoire) · effet d'après les paramètres : ÉCRITURE possible dans une base de LABORATOIRE fournie (paramètre --db / --replay-db) — à confirmer dans la source native
- `admin founder mandate-context-review` — `--db` (obligatoire); `--mandate-id` (obligatoire); `--identity` (obligatoire); `--function` (obligatoire); `--jurisdiction` (obligatoire); `--operation` (obligatoire); `--context` (obligatoire); `--required-scope` (obligatoire); `--output` (obligatoire) · effet d'après les paramètres : ÉCRITURE possible dans une base de LABORATOIRE fournie (paramètre --db / --replay-db) — à confirmer dans la source native
- `admin founder mandate-lifecycle-request` — `--db` (obligatoire); `--mandate-id` (obligatoire); `--admin-id` (obligatoire); `--operation` (obligatoire) [SUSPEND|RESTRICT|REVOKE]; `--nonce` (obligatoire); `--payload`; `--expires-utc`; `--output` (obligatoire) · effet d'après les paramètres : ÉCRITURE possible dans une base de LABORATOIRE fournie (paramètre --db / --replay-db) — à confirmer dans la source native
- `admin founder mandate-qualification-request` — `--db` (obligatoire); `--mandate-id` (obligatoire); `--admin-id` (obligatoire); `--bundle` (obligatoire); `--nonce` (obligatoire); `--expires-utc`; `--output` (obligatoire) · effet d'après les paramètres : ÉCRITURE possible dans une base de LABORATOIRE fournie (paramètre --db / --replay-db) — à confirmer dans la source native
- `admin founder mandate-anchor-request` — `--db` (obligatoire); `--registry-id` (obligatoire); `--output` (obligatoire) · effet d'après les paramètres : ÉCRITURE possible dans une base de LABORATOIRE fournie (paramètre --db / --replay-db) — à confirmer dans la source native
- `admin founder mandate-anchor-verify` — `--request` (obligatoire); `--receipt` (obligatoire); `--signer-public-key` (obligatoire); `--output` (obligatoire); `--config`; `--db` · effet d'après les paramètres : ÉCRITURE possible dans une base de LABORATOIRE fournie (paramètre --db / --replay-db) — à confirmer dans la source native
- `admin founder mandate-chain-resolve` — `--db` (obligatoire); `--mandate-id` (obligatoire); `--anchor-request` (obligatoire); `--anchor-verification` (obligatoire); `--c655-registration-receipt-review`; `--g4q-evidence` (obligatoire); `--genesis-transition` (obligatoire); `--origin-authority` (obligatoire); `--identity` (obligatoire); `--function` (obligatoire); `--jurisdiction` (obligatoire); `--operation` (obligatoire); `--output` (obligatoire) · effet d'après les paramètres : ÉCRITURE possible dans une base de LABORATOIRE fournie (paramètre --db / --replay-db) — à confirmer dans la source native
- `admin founder mandate-consume` — `--c875-config` (obligatoire); `--machine-id` (obligatoire); `--db` (obligatoire); `--mandate-id` (obligatoire); `--identity` (obligatoire); `--function` (obligatoire); `--jurisdiction` (obligatoire); `--operation` (obligatoire); `--parent-mandate`; `--proof-state` · effet d'après les paramètres : ÉCRITURE possible dans une base de LABORATOIRE fournie (paramètre --db / --replay-db) — à confirmer dans la source native
- `admin trust review` — aucun paramètre · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `admin trust inspect` — `--db` · effet d'après les paramètres : ÉCRITURE possible dans une base de LABORATOIRE fournie (paramètre --db / --replay-db) — à confirmer dans la source native
- `admin trust history` — `--db` (obligatoire) · effet d'après les paramètres : ÉCRITURE possible dans une base de LABORATOIRE fournie (paramètre --db / --replay-db) — à confirmer dans la source native
- `admin trust prepare` — `--request` (obligatoire); `--output` (obligatoire) · effet d'après les paramètres : ÉCRIT le fichier candidat demandé (--output) ; sans autre effet connu — à confirmer dans la source native
- `admin trust validate` — `--request` (obligatoire) · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `admin trust lab-init` — `--config` (obligatoire); `--db` (obligatoire) · effet d'après les paramètres : ÉCRITURE possible dans une base de LABORATOIRE fournie (paramètre --db / --replay-db) — à confirmer dans la source native
- `admin trust lab-prepare` — `--config` (obligatoire); `--db` (obligatoire); `--request` (obligatoire); `--certificate` (obligatoire) · effet d'après les paramètres : ÉCRITURE possible dans une base de LABORATOIRE fournie (paramètre --db / --replay-db) — à confirmer dans la source native
- `admin trust register` — `--config` (obligatoire); `--db` (obligatoire); `--request` (obligatoire); `--certificate` (obligatoire) · effet d'après les paramètres : ÉCRITURE possible dans une base de LABORATOIRE fournie (paramètre --db / --replay-db) — à confirmer dans la source native
- `admin trust read` — `--config` (obligatoire); `--db` (obligatoire); `--anchor-id` (obligatoire) · effet d'après les paramètres : ÉCRITURE possible dans une base de LABORATOIRE fournie (paramètre --db / --replay-db) — à confirmer dans la source native
- `admin trust suspend` — `--config` (obligatoire); `--db` (obligatoire); `--anchor-id` (obligatoire); `--approval` (obligatoire) · effet d'après les paramètres : ÉCRITURE possible dans une base de LABORATOIRE fournie (paramètre --db / --replay-db) — à confirmer dans la source native
- `admin trust revoke` — `--config` (obligatoire); `--db` (obligatoire); `--anchor-id` (obligatoire); `--approval` (obligatoire) · effet d'après les paramètres : ÉCRITURE possible dans une base de LABORATOIRE fournie (paramètre --db / --replay-db) — à confirmer dans la source native
- `admin trust verify` — `--config` (obligatoire); `--db` (obligatoire) · effet d'après les paramètres : ÉCRITURE possible dans une base de LABORATOIRE fournie (paramètre --db / --replay-db) — à confirmer dans la source native
- `admin verifier review` — `--bundle` (obligatoire) · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `admin verifier prepare` — `--verifier-id` (obligatoire); `--machine-id` (obligatoire); `--scope`; `--output` (obligatoire) · effet d'après les paramètres : ÉCRIT le fichier candidat demandé (--output) ; sans autre effet connu — à confirmer dans la source native
- `admin verifier measurement-challenge` — `--measurement` (obligatoire); `--execution-authority-hash` (obligatoire); `--pre-context-id` (obligatoire); `--pre-context-record-hash` (obligatoire); `--output` (obligatoire) · effet d'après les paramètres : ÉCRIT le fichier candidat demandé (--output) ; sans autre effet connu — à confirmer dans la source native
- `admin verifier measurement-review` — `--measurement` (obligatoire); `--challenge` (obligatoire); `--bundle` (obligatoire); `--replay-db`; `--lab-policy` · effet d'après les paramètres : ÉCRITURE possible dans une base de LABORATOIRE fournie (paramètre --db / --replay-db) — à confirmer dans la source native
- `admin verifier register` — `--request-id` (obligatoire) · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `admin verifier suspend` — `--request-id` (obligatoire) · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `admin verifier revoke` — `--request-id` (obligatoire) · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `admin sigma review` — aucun paramètre · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `admin sigma prepare` — `--output` (obligatoire) · effet d'après les paramètres : ÉCRIT le fichier candidat demandé (--output) ; sans autre effet connu — à confirmer dans la source native
- `admin sigma qualification-dossiers` — `--output-dir` (obligatoire) · effet d'après les paramètres : ÉCRIT le fichier candidat demandé (--output) ; sans autre effet connu — à confirmer dans la source native
- `admin sigma validate` — `--approval` (obligatoire) · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `admin sigma collect` — `--context-id` (obligatoire); `--context-record-hash` (obligatoire); `--batch-execution-id` (obligatoire); `--child-execution-id` (obligatoire); `--proposal-id` (obligatoire); `--proposal-hash` (obligatoire); `--execution-dir` (obligatoire); `--pre-context-dir` (obligatoire); `--test-results-dir` (obligatoire); `--output` (obligatoire); `--approval-id`; `--test-result-id`; `--approved-scope` (obligatoire) (répétable); `--approval-request` · effet d'après les paramètres : ÉCRIT le fichier candidat demandé (--output) ; sans autre effet connu — à confirmer dans la source native
- `admin sigma register` — `--request-id` (obligatoire) · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `admin sigma revoke` — `--request-id` (obligatoire) · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `admin writer preflight` — `--target`; `--repo-root`; `--system-observation` · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `admin writer isolation-candidate` — `--output` (obligatoire) · effet d'après les paramètres : ÉCRIT le fichier candidat demandé (--output) ; sans autre effet connu — à confirmer dans la source native
- `admin writer account-plan` — aucun paramètre · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `admin writer deploy-plan` — aucun paramètre · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `admin writer ipc-plan` — aucun paramètre · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `admin writer acl-verify` — `--initial`; `--observed` · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `admin writer restore-plan` — `--manifest`; `--backup-file` · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `admin build review` — `--request` (obligatoire); `--execution-dir` (obligatoire) · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `admin pre` — `action` (obligatoire) [status|submit]; `--store`; `--request`; `--execution-dir`; `--pre-context-dir`; `--repo-root`; `--approval-id`; `--sigma-bundle`; `--c132-host-config`; `--c132-host-config-sha256` · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `admin post` — `action` (obligatoire) [status]; `--store` · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `admin transaction spine` — `--events` (obligatoire); `--output` (obligatoire) · effet d'après les paramètres : ÉCRIT le fichier candidat demandé (--output) ; sans autre effet connu — à confirmer dans la source native
- `admin c132 checkpoint-export` — `--db` (obligatoire); `--output` (obligatoire) · effet d'après les paramètres : ÉCRITURE possible dans une base de LABORATOIRE fournie (paramètre --db / --replay-db) — à confirmer dans la source native
- `admin c132 witness-request` — `--db` (obligatoire); `--output` (obligatoire); `--previous-receipt`; `--c675-request`; `--c675-receipt` · effet d'après les paramètres : ÉCRITURE possible dans une base de LABORATOIRE fournie (paramètre --db / --replay-db) — à confirmer dans la source native
- `admin c132 witness-review` — `--checkpoint` (obligatoire); `--receipt` (obligatoire); `--witness-public-key` (obligatoire); `--previous-receipt`; `--output` (obligatoire) · effet d'après les paramètres : ÉCRIT le fichier candidat demandé (--output) ; sans autre effet connu — à confirmer dans la source native
- `admin contextual-rule declare` — `--rule` (obligatoire); `--output` (obligatoire) · effet d'après les paramètres : ÉCRIT le fichier candidat demandé (--output) ; sans autre effet connu — à confirmer dans la source native
- `admin contextual-rule consume` — `--rule` (obligatoire); `--context` (obligatoire); `--mode` [production|laboratory]; `--output` (obligatoire) · effet d'après les paramètres : ÉCRIT le fichier candidat demandé (--output) ; sans autre effet connu — à confirmer dans la source native
- `admin contextual-rule lifecycle` — `--rule` (obligatoire); `--event-action` (obligatoire) [SUSPEND|REVOKE|CONTEST]; `--event-ref` (obligatoire); `--authority-ref` (obligatoire); `--evidence` (obligatoire); `--output` (obligatoire) · effet d'après les paramètres : ÉCRIT le fichier candidat demandé (--output) ; sans autre effet connu — à confirmer dans la source native
- `admin constitution evaluate` — `--operation` (obligatoire) [information-flow|charter-acceptance|individual-rights|charter-compatibility|serious-harm|c875-review-route|enhanced-traceability|minimal-context|contextual-scope|jurisdiction-exit|jurisdiction-exit-lifecycle|organization-jurisdiction|organization-decision|organization-mandate|organization-role-mandate|organization-action-review|causal-responsibility|transaction-causal-trace|action-effect-build|action-effect-verify|passive-signal|active-hold-request|scoped-active-hold|external-report-receive|external-report-qualify|external-report-route|external-report-dispose|external-report-verify|error-correction|contextual-review|representation-classify|context-envelope|preserve-referent-boundaries|typed-indicator|article5-prohibition-review|article19-dimension-vector|article44-economic-right|timestamped-document|timestamp-request-prepare|c675-timestamp-request-prepare|timestamped-c675-seal|doctrine-boundary|governance-transition-prepare|governance-transition-verify]; `--request` (obligatoire); `--output` (obligatoire) · effet d'après les paramètres : ÉCRIT le fichier candidat demandé (--output) ; sans autre effet connu — à confirmer dans la source native
- `admin create prepare` — `--root` (obligatoire); `--target` (obligatoire); `--content` (obligatoire); `--patch` (obligatoire); `--proposal-file` (obligatoire); `--proposal-id` (obligatoire); `--proposal-sha256` (obligatoire); `--batch-id` (obligatoire); `--child-id` (obligatoire); `--execution-dir` (obligatoire); `--pre-context-dir` (obligatoire); `--policy-id` (obligatoire); `--output` · effet d'après les paramètres : ÉCRIT le fichier candidat demandé (--output) ; sans autre effet connu — à confirmer dans la source native
- `admin create review` — `--bundle` (obligatoire) · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)

### Zone `organisation`

Opérations de lecture et de projection d'une organisation déclarée (acteurs, rôles, affectations, responsabilités, délégations, ressources) à partir d'une enveloppe JSON.

- **Source native** : obsidia_product_admin_cli_v1.py (BUILD05, parcours d'administration produit)
- **Entrées** : Une opération (argument positionnel à choix), --input ENVELOPPE.json, --at HORODATAGE ISO, filtres optionnels (acteur, unité, mission…), --format.
- **Sorties** : Rapport de l'opération au format demandé (JSON ou texte) avec le statut d'opération (operation_status).
- **Codes de sortie** : `0` = opération aboutie ; `2` = opération refusée ou entrée invalide
- **Préconditions** : Enveloppe JSON conforme au schéma du parcours produit ; un modèle s'obtient avec `fonctions organisation modele`.
- **Refus et erreurs** : Opération inconnue, enveloppe invalide, acteur ou unité inconnus : statut REFUSED avec motif.
- **Preuves** : Chaque rapport cite les couches et empreintes de l'enveloppe lue.
- **Effet** : LECTURE SEULE : aucune écriture. La création et la modification passent par `fonctions organisation …` (déclarations versionnées).
- **Limites d'autorité** : Une projection ne décide rien et n'accorde aucun droit ; elle décrit ce qui est déclaré.

**Commandes de la zone `organisation` (1)**

- `organisation (sans sous-commande)` — `operation` (obligatoire) [overview|completeness|structure|units|actors|actor|roles|assignments|responsibilities|resources|missions|mission|tasks|delegations|dependencies|impacts|project-change|compare|eligibility|review|explain|evidence|replay|export]; `--input` (obligatoire); `--request`; `--organization`; `--actor`; `--unit`; `--mission`; `--resource`; `--at`; `--format` [json|text|markdown]; `--output`; `--transition` (répétable); `--changed-actor` (répétable); `--changed-assignment` (répétable); `--changed-resource` (répétable); `--changed-unit` (répétable); `--assignment`; `--prepare-native-mandate-candidate`; `--target-operation` [overview|completeness|structure|units|actors|actor|roles|assignments|responsibilities|resources|missions|mission|tasks|delegations|dependencies|impacts|project-change|compare|eligibility|review|explain|evidence]; `--request-id`; `--requester`; `--evidence-ref` (répétable); `--mandate-ref` (répétable) · effet d'après les paramètres : ÉCRIT le fichier candidat demandé (--output) ; sans autre effet connu — à confirmer dans la source native

### Zone `gouvernance`

Démonstration technique en lecture seule de la gouvernance : état du noyau, domaines et outillage Sigma (consultatif), arbre de Merkle, évaluations OS4, inspection R8, simulation d'exécution.

- **Source native** : obsidia_governance_cli_v1.py (CLI native de gouvernance)
- **Entrées** : Sous-commande ; options propres à chacune (--operation, --sha256 répétable, --stdin pour un avis Sigma JSON limité à 64 Kio).
- **Sorties** : JSON (schema OBSIDIA_GOVERNANCE_CLI_V1) avec status, decision_authority = KX108_ONLY et readonly.
- **Codes de sortie** : `0` = réponse obtenue ; `2` = statut HOLD (refus légitime : le doute donne HOLD)
- **Préconditions** : Aucune connexion réseau ni serveur requis ; --stdin attend un JSON de schéma OBSIDIA_GOVERNANCE_SIGMA_TOOLING_ADVISORY_INPUT_V1 (champs agent_id, domain, claim, proposed_verdict, confidence).
- **Refus et erreurs** : Entrée trop grande ou hors schéma, opération hors liste (CREATE_TARGET_FROM_SOURCE, UPDATE_TARGET_FROM_SOURCE, WORLD_ACTION) : HOLD avec motif.
- **Preuves** : Empreintes calculées (Merkle) ; réponses du runtime natif ; aucun enregistrement de preuve n'est écrit.
- **Effet** : LECTURE SEULE. Aucun réseau, aucun agent lancé, aucun serveur, aucune écriture.
- **Limites d'autorité** : Sigma reste consultatif ; KX108 garde seul l'autorité ; toute mutation reste HOLD. `execute --operation X` soumet l'opération au runtime natif, qui répond HOLD (motif G1_G2_EXECUTION_NOT_RELEASED:X, action_ticket_issued faux, target_mutated faux) : il n'exécute rien.

**Commandes de la zone `gouvernance` (11)**

- `gouvernance status` — aucun paramètre · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `gouvernance sigma-domains` — aucun paramètre · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `gouvernance sigma-tooling` — `--stdin` (obligatoire) · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `gouvernance product-intake` — `--stdin` (obligatoire) · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `gouvernance product-translate` — `--stdin` (obligatoire) · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `gouvernance os4-evaluate` — `--stdin` (obligatoire) · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `gouvernance os4-registry-evaluate` — `--stdin` (obligatoire) · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `gouvernance c875-jurisdiction-pair` — `--stdin` (obligatoire) · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `gouvernance merkle` — `--sha256` (obligatoire) (répétable) · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `gouvernance execute` — `--operation` (obligatoire) [CREATE_TARGET_FROM_SOURCE|UPDATE_TARGET_FROM_SOURCE|WORLD_ACTION] · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `gouvernance r8-inspect` — `--action-evidence-id` (obligatoire); `--stores-dir` (obligatoire) · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)

### Zone `approbation-pre`

Confirmation humaine INTERACTIVE d'une demande PRE de construction déjà enregistrée, par le schéma HumanApproval et un magasin en ajout seul.

- **Source native** : scripts/obsidia_build_pre_approval_cli_v1.py
- **Entrées** : --request FICHIER_DE_DEMANDE et --execution-dir DOSSIER (obligatoires) ; un terminal interactif ; la saisie exacte « APPROVE <nonce> » au clavier.
- **Sorties** : Résumé de la confirmation ; approval_created vrai ou faux.
- **Codes de sortie** : `0` = approbation bornée enregistrée ; `1` = non approuvé (confirmation absente ou inexacte) ; `2` = hors terminal ou demande invalide (HOLD)
- **Préconditions** : Entrée standard = vrai terminal (sinon HOLD_INTERACTIVE_TERMINAL_REQUIRED) ; demande PRE persistée valide dans le dossier d'exécution ; le diff exact du candidat est affiché avant la confirmation.
- **Refus et erreurs** : Hors terminal : HOLD_INTERACTIVE_TERMINAL_REQUIRED (code 2) ; demande invalide : HOLD_APPROVAL_REQUEST_INVALID (code 2) ; fin d'entrée, Ctrl+C ou confirmation différente : NOT_APPROVED ou approval_created faux (code 1).
- **Preuves** : Enregistrement HumanApproval lié par hachage natif à la demande ; la CLI précise que la signature cryptographique d'identité humaine ne fait pas partie du schéma d'approbation BUILD actif.
- **Effet** : ÉCRITURE en ajout seul dans le magasin d'approbations (uniquement si l'humain confirme).
- **Limites d'autorité** : Le contrat actif ne contient ni signature cryptographique humaine ni signataire de confiance configuré : la CLI enregistre honnêtement une confirmation de terminal et ne prétend à aucune identité cryptographique ni autorisation souveraine.

**Commandes de la zone `approbation-pre` (1)**

- `approbation-pre (sans sous-commande)` — `--request` (obligatoire); `--execution-dir` (obligatoire) · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)

### Zone `produit`

Consultation en lecture du produit P1 local par ses points d'accès : santé, état, connexions, organisation, processus, noyau, etc.

- **Source native** : apps/p1_governance_console/cli/obsidia_p1.py (CLI du produit)
- **Entrées** : Sous-commande ; un serveur local du produit doit tourner (START_P1_PRODUCT.ps1).
- **Sorties** : Réponse du serveur local (JSON ou texte).
- **Codes de sortie** : `0` = réponse obtenue ; `1` = serveur injoignable ou erreur
- **Préconditions** : Serveur local du produit démarré ; sans lui toutes les commandes échouent (code 1).
- **Refus et erreurs** : Serveur absent, route inconnue : code 1 avec message.
- **Preuves** : Celles que le serveur renvoie.
- **Effet** : LECTURE vers un serveur LOCAL ; aucun effet client réel.
- **Limites d'autorité** : FRONTEND_AUTHORITY = NONE : la CLI du produit n'autorise rien.

**Commandes de la zone `produit` (13)**

- `produit sante` — aucun paramètre · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `produit etat` — `--statut`; `--detail` · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `produit connexions` — aucun paramètre · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `produit organisation` — aucun paramètre · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `produit processus` — `action` (obligatoire) [liste|lancer]; `ref` (obligatoire) · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `produit noyau` — aucun paramètre · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `produit demande` — `operation` (obligatoire) [CREATE_TARGET_FROM_SOURCE|UPDATE_TARGET_FROM_SOURCE|WORLD_ACTION] · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `produit preuves` — `action` (obligatoire) [racine]; `digests` (obligatoire) · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `produit github` — `action` (obligatoire) [depots]; `--max` · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `produit gmail` — `action` (obligatoire) [messages]; `--max`; `--recherche` · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `produit approbations` — aucun paramètre · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `produit approuver` — `id` (obligatoire) · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `produit refuser` — `id` (obligatoire) · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)

### Zone `qualification`

Fiches des 27 fonctions du produit et rejeu isolé des tests qui les prouvent.

- **Source native** : apps/p1_governance_console/cli/p1_capacites.py
- **Entrées** : liste ; fiche IDENTIFIANT ; verifier IDENTIFIANT.
- **Sorties** : Fiche lisible ou résultat de rejeu avec décompte des tests.
- **Codes de sortie** : `0` = tests tous verts ou fiche affichée ; `1` = fonction inconnue ou erreur ; `2` = au moins un test de la fonction échoue
- **Préconditions** : Aucune pour liste et fiche ; verifier lance les tests de la fonction dans un environnement isolé.
- **Refus et erreurs** : Identifiant inconnu (code 1) ; test en échec (code 2, avec le décompte).
- **Preuves** : Les tests rejoués eux-mêmes ; leur décompte est affiché.
- **Effet** : LECTURE (liste, fiche) ; verifier exécute des tests dans une copie isolée sans toucher aux données réelles.
- **Limites d'autorité** : Le rejeu d'un test vert n'autorise ni ne libère rien.

**Commandes de la zone `qualification` (3)**

- `qualification liste` — aucun paramètre · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `qualification fiche` — `id` (obligatoire) · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)
- `qualification verifier` — `id` (obligatoire); `--tout` · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)

### Zone `rejeu-consolide`

Requalification S34 (D5, D6, D7), scénarios G4O et pack S35-A contre le runtime consolidé (rejeu-consolide) ou le runtime S32 reconstitué par empreintes (rejeu-s34).

- **Source native** : scripts/p1_s34_consolidated_replay_v1.py
- **Entrées** : --suites d7,d6,g4o,s35 ; --conserver-rapports DOSSIER (option) ; Windows requis.
- **Sorties** : Décompte par suite (réussis, échecs, SKIP) ; rapports JSON conservés si demandé.
- **Codes de sortie** : `0` = toutes les suites choisies sont vertes ; `2` = échec ou environnement non conforme
- **Préconditions** : Windows ; espace disque suffisant pour une copie de laboratoire ; aucune clé du Fondateur n'est utilisée.
- **Refus et erreurs** : Suite inconnue, runtime non conforme aux empreintes, test en échec : code 2 avec le détail.
- **Preuves** : Résultats chiffrés et empreintes des 56 fichiers du runtime ; rapports si conservés.
- **Effet** : LECTURE du dépôt ; ÉCRITURE dans un dossier de laboratoire jetable ; rapports dans le dossier demandé.
- **Limites d'autorité** : La qualification de laboratoire ne prouve ni indépendance C132 réelle, ni D8 ; elle ne lève aucun SKIP natif ni aucun HOLD.

**Commandes de la zone `rejeu-consolide` (1)**

- `rejeu-consolide (sans sous-commande)` — `--suites`; `--conserver-rapports` · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)

### Zone `rejeu-s34`

Rejeu de la qualification historique S34 (D5, D6, D7) : reconstitue le runtime S32 épinglé par empreintes puis rejoue les campagnes.

- **Source native** : scripts/p1_s34_replay_v1.py
- **Entrées** : Options propres au script (voir les paramètres) ; Windows requis.
- **Sorties** : Décompte par suite ; rapports.
- **Codes de sortie** : `0` = campagnes vertes ; `2` = échec ou environnement non conforme
- **Préconditions** : Sources S32 épinglées retrouvables ; espace disque pour la reconstitution ; aucune clé du Fondateur n'est utilisée.
- **Refus et erreurs** : Empreinte non conforme ou test en échec : code 2 avec le détail.
- **Preuves** : Empreintes des sources épinglées ; décomptes.
- **Effet** : LECTURE ; ÉCRITURE dans un dossier de laboratoire jetable.
- **Limites d'autorité** : Qualification de laboratoire : elle ne lève aucun SKIP ni aucun HOLD.

**Commandes de la zone `rejeu-s34` (1)**

- `rejeu-s34 (sans sous-commande)` — `--sources` (répétable); `--reconstruire-seulement` · effet d'après les paramètres : LECTURE (aucun paramètre de sortie ou de base)

## Autres commandes de la porte unique

- **demo** : [--pause] : démonstration (66 étapes) dans une copie jetable ; chaque étape est étiquetée EXÉCUTÉ ou CONSULTÉ ; `--pause` ne bloque jamais hors terminal.
