# P1-R07D — Construction et raccordement natifs

## Résultat

R07D a ajouté des consommateurs aux composants candidats existants et exercé OS3 contre le producteur historique authentique en boucle locale. Il n'a modifié aucun statut de maturité constitutionnelle : aucun test partiel de R07D ne suffit à démontrer intégralement un article. Les compteurs restent ceux de R07C : 105 dispositions, 11 DOCUMENTED_ONLY, 3 CONTRACT_DEFINED, 10 IMPLEMENTED_NOT_CONNECTED, 28 CONNECTED_NOT_DEMONSTRATED, 22 FUNCTIONALLY_DEMONSTRATED, 0 FORMALLY_PROVEN, 9 EXTERNAL_DEPENDENCY et 22 CONSTITUENT_DECISION_REQUIRED.

## Constructions R07D

| Composant / fichier | Entrées consommées | Sorties et refus | Consommateur raccordé | Preuve de passe |
|---|---|---|---|---|
| `assembly/g1_g2_runtime_v1/scripts/obsidia_caisson_vide_v1.py` | Classe de représentation déclarée, types de référents, demande de correction, enveloppe d'examen contextuel | Les étiquettes sont des déclarations et ne valent pas vérification; frontière entre types conservée; correction sans attribution de faute; revue contextuelle candidate. Schéma invalide ou preuve de correction absente → HOLD avant stockage. Aucune mémoire native écrite. | `ProvisionalExperienceStore.ingest_untrusted`, lui-même appelé par le bridge cognitif | Tests d'intégration R07D ci-dessous; les labels `INDEPENDENTLY_VERIFIED` sont rétrogradés en `DECLARED_CLAIM`.
| `assembly/g1_g2_runtime_v1/scripts/obsidia_cognitive_runtime_bridge_v1.py` | Contexte d'opération, décision organisationnelle candidate, demande de sortie de juridiction | Passe par les fonctions de juridiction et de responsabilité existantes; construit le candidat d'action organisationnelle et lit C655 en lecture seule. Sans résolveur de confiance/mandat établi → HOLD, aucune ingestion provisoire, révocation ou suppression. | Pipeline cognitif P1 → caisson provisoire; sortie de juridiction → registre candidat C655 | Tests org et lifecycle; opérations de cycle de vie demeurent non exécutées.
| `assembly/g1_g2_runtime_v1/scripts/obsidia_os_authority_bindings_v1.py` | Résultat exact de la matrice MCP historique, contexte lié à `capability:mcp:<tool>` | Distingue disponibilité d'outil, habilitation et autorisation. Omission de contexte, incohérence d'outil ou absence de résolveur de confiance → HOLD. `permission_granted=false`, `execution_authorized=false`. | Adaptateur du contrôle d'accès OS2 vers le contexte juridictionnel candidat | Matrice G575 réellement chargée et appelée; son résultat positif n'a pas produit de permission.
| `assembly/g1_g2_runtime_v1/periphery/agents/agent_obsidure.py::OSTradClient` (source candidate préexistante) + test R07D | Texte d'observation non fiable, session | Appels `/api/os-trad/translate` et `/api/ir/candidate`; résultats en lecture seule et consultatifs; aucun acte, verdict ou écrit mémoire | Client Obsidure vers les vraies routes du producteur historique `G575_OBSIDURE_PC2_VERIFY/apps/obsidia_api/routes/os_trad_ir_reverse.py` | Serveur temporaire lié à `127.0.0.1`, arrêté en `finally`; client a reçu `REAL_BACKEND`, langue `en`, contraintes `READONLY` et `ADVISORY_ONLY`.
| Signal passif → Sigma → demande de HOLD | Signal et références de preuve de fixture | Sigma reste consultatif; demande HOLD préparée; trigger et autorité indépendants non qualifiés → aucune ouverture/écriture native | `prepare_passive_signal` → `route_passive_signal_to_sigma` → `prepare_active_hold_request_from_signal` | Le test confirme `native_hold_opened=false` et les deux blocages exacts.
| Chaîne causale PRE/POST | Liens proposition/patch/contexte PRE, contributions Brody/Obsidure/Sigma réellement disponibles | Les événements humains, C132, KX108 authentifié, Writer, POST et effets restent explicitement inconnus quand absents; trace candidate non autorisante | Trace candidate déjà raccordée au dossier PRE natif par R06/R07C | Couvert par les suites R06/R06B/R07C; aucun événement absent n'a été synthétisé.

### OS2 : limite de raccordement

Le producteur réel est `G575_OBSIDURE_PC2_VERIFY/periphery/mcp/mcp_permission_matrix.py::evaluate_tool_access`, SHA-256 `7F38692CDEB1ADEC8CD07B46CC60FD508DF437A0F8D3BF9383311A3AC3D219BD`. Le consommateur exposé est `apps/obsidia_api/routes/periphery_ops.py::periphery_mcp_access`, route `POST /api/periphery/interface/mcp-access`, qui évalue la matrice puis retourne un état consultatif; il n'invoque pas l'outil. L'import de ce module de routes complet échoue dans le corpus disponible, car `periphery.workflow_governance_readonly` manque. R07D a donc exercé directement la fonction native de matrice et vérifié le corps du wrapper, mais ne revendique pas l'exécution intégrée de la route. Le dispatcher MCP et l'appel effectif de capacité ne sont pas présents dans ce producteur; aucun ne sont simulés.

### OS3 : frontière de source

Le producteur historique `os_trad_ir_reverse.py` conserve son SHA-256 `D2F1239E694921C9C6470E7EE407A54718B20CA547E89AA9B1BFE26832E90B0D`. Il n'a pas été modifié. Le serveur de test ne sort pas de loopback et n'est pas un service déployé. Les réponses restent des observations non attestées et ne deviennent ni juridiction, ni permission, ni qualification souveraine.

## Exercice intégré et régression

Fichiers R07D créés/modifiés :

- `assembly/g1_g2_runtime_v1/scripts/obsidia_caisson_vide_v1.py`
- `assembly/g1_g2_runtime_v1/scripts/obsidia_cognitive_runtime_bridge_v1.py`
- `assembly/g1_g2_runtime_v1/scripts/obsidia_os_authority_bindings_v1.py`
- `assembly/g1_g2_runtime_v1/tests/integration/test_p1_r07d_native_consumers_v1.py`
- `P1_R07D_CONSTRUCTION_REPORT.md`

Compilation `py_compile` des modules et tests modifiés : PASS.

Suite intégrée R01–R07D (R07A/B/C/D, Genesis/CLI, C275/C297, Sigma/C132, OS4, R06/R06B) : **112 passed, 1 skipped, 8 subtests passed**. Le seul skip est `test_sigma_tooling_build_atomic_candidates_v1.py:259` : runtime Ecom absent dans ce worktree; aucun contournement. Aucun test n'a relancé G4P.

## Différentiel R07C → R07D, disposition par disposition

Delta de statut : **0/105**. Les statuts ci-dessous sont les statuts R07C repris sans changement. R07D ajoute des raccordements candidats et des tests de chaînes; il ne prétend pas appliquer la constitution activée. La classification de maturité demeure inchangée.

- DOCUMENTED_ONLY (11, inchangés) : 1, 4, 8, 10, 11, 14, 46, 47, 94, 96, 99.
- CONTRACT_DEFINED (3, inchangés) : 12, 13, 16.
- IMPLEMENTED_NOT_CONNECTED (10, inchangés) : 7, 15, 65, 71, 72, 73, 74, 75, 92, 97.
- CONNECTED_NOT_DEMONSTRATED (28, inchangés) : 2, 3, 6, 28, 29, 30, 31, 32, 35, 39, 43, 49, 53, 54, 55, 55 sexies, 55 septies, 64, 77, 78, 79, 80, 82, 83, 84, 89, 90, 91.
- FUNCTIONALLY_DEMONSTRATED (22, inchangés) : 20, 23, 24, 34, 36, 40, 48, 55 bis, 55 quater, 56, 59, 61, 62, 63, 67, 68, 69, 81, 85, 87, 88, 98.
- FORMALLY_PROVEN (0) : aucun.
- EXTERNAL_DEPENDENCY (9, inchangés) : 17, 18, 25, 26, 27, 42, 66, 70, 76.
- CONSTITUENT_DECISION_REQUIRED (22, inchangés) : 5, 9, 19, 21, 22, 33, 37, 38, 41, 44, 45, 50, 51, 52, 55 ter, 55 quinquies, 57, 58, 60, 86, 93, 95.

Les parcours caisson, organisation et sortie C655 touchent notamment les domaines des articles 7, 15, 64, 65, 71–75, 92 et 97; cela ne suffit pas à faire progresser leur maturité. Les 28 chaînes raccordées n'ont pas toutes été démontrées article par article par cette passe.

## Mémoire fractale et articles encore ouverts

Aucune interface exécutable de mémoire fractale native n'a été retrouvée dans les sources locales documentées. Le registre de vie des mandats C655 et le magasin d'expérience provisoire ne sont pas la mémoire fractale. Les interfaces candidates de séparation, de finalité et de sortie restent non mutatrices; aucun espace mémoire protégé n'a été lu ou modifié.

Les 14 dispositions non implémentées restent à leurs statuts R07C. Cette passe a relié des protections structurées d'ingestion et de contexte à un consommateur réel, mais n'a pas inventé de politique éthique ou juridique pour universalité, finalité, neutralité, recherche, protection pénale ou législation contextuelle. L'évolution constitutionnelle et les prérogatives fondatrices restent inactives en attente des décisions identifiées dans les dossiers R07B.

## Blocages réels et préservation

- OS2 : dépendance manquante `periphery.workflow_governance_readonly` empêchant le chargement complet de la route; aucun dispatcher ou appel d'outil démontré.
- OS3 : serveur de production et mode d'authentification/déploiement non établis; seul le parcours candidat loopback est prouvé.
- Mémoire fractale : interface native exécutable non retrouvée.
- Activation/gouvernance : restent requis selon transition, G4Q, preuves indépendantes C132 et d'isolation OS, qualifications des règles Sigma, approbation humaine exactement liée, verdict PRE authentifié, et autorisations Writer/POST prévues par les contrats.
- Six corps constitutionnels absents, questions constituantes et validation juridique restent hors de cette passe; aucune formulation n'a été inventée.

État vérifié après les tests : branche `repair/p1-governed-build-convergence`, HEAD `064c3e87192b84cb9d7bea2770ac70c83f8f8882`. Le worktree d'exécution conserve le même HEAD, branche `repair/p1-pre-update-20261202`, et zéro entrée Git. Le reçu G4P candidat conserve le SHA-256 `6261864F7B0480EC129F634FDD72073D2646F3433F9EAB9AA5A5C4E9BBDD26FE`; aucun nonce n'a été réutilisé. Source G575 OS2/OS3 non modifiée. Aucun reset, nettoyage, commit, push, activation Sigma, écriture canonique, Writer réel ou changement de permissions hôte n'a été effectué.
