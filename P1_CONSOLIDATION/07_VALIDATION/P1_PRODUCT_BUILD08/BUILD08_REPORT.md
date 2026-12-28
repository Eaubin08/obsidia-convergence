# BUILD08 — analyse structurelle et optimisation gouvernée

## État de reprise BUILD07

HEAD observé: `7849d5747be8a62b2b0d1af18425f6a761271bdf`, branche `repair/p1-governed-build-convergence`. Aucun HEAD restauré. Les branches listées sont conservées; les deux branches de quarantaine déjà worktree actives n'ont pas été touchées.

BUILD07 a été rejoué partiellement avec `pytest -q -rs` sur les chemins PRE/POST puis dans la régression BUILD08. Les 22 SKIP sont classés individuellement dans `BUILD07_SKIP_CLOSURE_MATRIX.json`. Un test additionnel valide désormais un refus POST natif sans ALLOW (binding manquant, kernel count 0). Le correctif purement technique porte sur la couverture négative; les chaînes positives gardent leur HOLD légitime faute de mesure indépendante C132. Aucune hypothèse de « 22 autorisations manquantes » n'est faite.

Les tests PRE/POST démontrent des refus avant kernel, une liaison d'EAH, les gardes de mutation et le fait que PRE/POST dépendent de décision authentique. Ils ne démontrent pas l'isolation OS du BUILD08, les effets client, ni une activation de registre. BUILD08 est un transformateur de données en mémoire et ses démos n'écrivent que leurs reçus sous ce dossier.

## Capacités construites

Nouveau module `obsidia_product_structural_optimization_v1.py`: représentation structurée d'entités/relations/faits avec provenance et états épistémiques; analyse de dépendances circulaires, tâches bloquées, ressources indisponibles, responsabilités sans titulaire, information contradictoire et similarité seulement suspecte; sollicitation consultative sans invocation fabriquée; possibilités candidates avec hash vérifiable, provenance, effets attendus/indésirables; comparaison partielle sans poids universel ni classement; mesure laboratoire séparée de projection; détection de perte de préservation; transformation en contrat BUILD07 de mission candidate avec activation NOT_GRANTED.

Aucun nouveau moteur cognitif ou graphe universel n'est construit. Les contrats BUILD07 sont réutilisés par `validate_mission_contract`. L'interface Brody n'a pas été invoquée dans cette campagne; l'interface qualifiée directe est absente ici. Aucun appel de modèle payant. Sigma demeure consultatif et aucun oracle de décision n'a été ajouté. Interface de réalisation Obsidure identifiée seulement comme passage contractuel futur; aucune construction de source réelle n'a été lancée.

## Démonstrateurs

A. Organisation: 3 constats sourcés (tâche bloquée, ressource indisponible, responsabilité non affectée), information de capacité UNKNOWN, deux possibilités comparées partiellement et une mission candidate non autorisée.

B. Workflow technique: rejeu synthétique exécuté; appels d'étapes mesurés 5 avant / 4 après, sortie fonctionnelle identique. Ce compteur est une mesure de laboratoire locale, pas une projection métier.

C. Conservation: variante risquée projetant 8→2 étapes mais omettant un élément protégé; décision de comparaison incompatible et mesure marquée REJECTED_CONSERVATION_VIOLATION. Variante cache groupée mesurée à 6 appels sur le corpus (contre 8 baseline), conserve les deux variantes et demeure admissible à revue candidate seulement.

Détails et reçus: `DEMO_A_ORGANIZATIONAL.json`, `DEMO_B_TECHNICAL.json`, `DEMO_C_CONSERVATION.json`.

## Tests et régressions

BUILD08 + BUILD07 et régressions ciblées: 93 PASS, 22 SKIP, 0 FAIL. Les SKIP restent précisément les exercices positifs dépendant d'un PRE ALLOW authentique; la matrice en donne chaque nodeid et dépendances. Une invocation négative du POST natif avec binding manquant a été ajoutée: REJECTED, kernel count 0. Pas de rejeu intégral de toutes les campagnes BUILD01–06.

## Invariants et limites

KX108_ONLY, autorité KX108 inchangée, Sigma consultatif, aucune souveraineté Brody/Obsidure/frontend, aucun effet client réel, FREEZE/RELEASE/VOIE_B HOLD. Aucun appel PRE ALLOW, POST positif, Binder, C655 écrivant ou Obsidure constructeur n'a été effectué par BUILD08. Pas de modification console, source Brody, campagne de traducteur concurrent, reset, clean, stash, commit ou push.




Final HEAD check: $head at start was 7849d5747be8a62b2b0d1af18425f6a761271bdf; final HEAD is $head. Reflog shows a separate V6 Command Center commit at 02:13 during this work. It was not created, amended, reverted or otherwise touched by BUILD08. Protected-console files were not edited by this BUILD08 work; concurrent HEAD movement is recorded for provenance.
