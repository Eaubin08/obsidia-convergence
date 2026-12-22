# P1-R07E — Clôture fonctionnelle par disposition

## Décision de passe

R07E a évalué les 52 dispositions prioritaires selon les obligations de leur texte et a construit/raccordé les mécanismes indépendants réalisables. Trois dispositions satisfont maintenant leur comportement candidat défini : articles 7, 28 et 64. Dix autres ont progressé vers CONNECTED_NOT_DEMONSTRATED : articles 11, 13, 15, 16, 71, 72, 74, 75, 92 et 97. Les autres priorités restent à leur maturité réelle. Une démonstration candidate ne vaut ni ratification constitutionnelle ni activation souveraine.

## Compteurs

| Compteur | Résultat |
|---|---:|
| TOTAL_DISPOSITIONS | 105 |
| DISPOSITIONS_TRAITEES | 52 |
| DISPOSITIONS_COMPLETEES_EN_CANDIDAT | 3 |
| MECANISMES_REELLEMENT_IMPLEMENTES | 4 |
| CONSOMMATEURS_NATIFS_RACCORDES | 5 |
| OBLIGATIONS_TECHNIQUES_RESTANTES | 49 périmètres prioritaires au minimum, une entrée par disposition non close |
| BLOCAGES_EXTERNES_REELS | 6 familles |

Maturités exclusives après R07E : DOCUMENTED_ONLY=10, CONTRACT_DEFINED=1, IMPLEMENTED_NOT_CONNECTED=2, CONNECTED_NOT_DEMONSTRATED=36, FUNCTIONALLY_DEMONSTRATED=25, FORMALLY_PROVEN=0, EXTERNAL_DEPENDENCY=9, CONSTITUENT_DECISION_REQUIRED=22. Leur somme est 105. La matrice fournit le différentiel R07C → R07E pour chaque article et détaille les obligations exactes, fonctions, preuves et écarts des 52 priorités.

## Constructions réelles

| Fichier | Modification | Consommateur / effet vérifié |
|---|---|---|
| `assembly/g1_g2_runtime_v1/scripts/obsidia_constitutional_jurisdiction_v1.py` | Validation fermée des références d’intention, effets et preuves; état `MISSING` explicite si une preuve manque; validation des listes et références d’autorité organisationnelle et de sortie de juridiction. | `prepare_organization_action_review`, `evaluate_organization_decision`, `prepare_jurisdiction_exit`; schémas malformés → HOLD, aucun effet implicite.
| `assembly/g1_g2_runtime_v1/scripts/obsidia_cognitive_runtime_bridge_v1.py` | Ajout d’une synthèse de contrôle limitée et non sensible des états du caisson; ajout du producteur `classify_user_function` à partir d’un profil strict et liaison au même acteur du contexte. | Bridge → `ProvisionalExperienceStore` et classificateur natif; les états sont observables sans exporter l’observation brute. Une tentative de classement par croyance est refusée avant ingestion et les permissions restent non inférées.
| `assembly/g1_g2_runtime_v1/tests/integration/test_p1_r07d_native_consumers_v1.py` | Parcours OS2 remplacé par l’appel en loopback du véritable endpoint historique et passage de son résultat à l’adaptateur juridictionnel candidat. | Route G575 → matrice MCP → `bind_mcp_capability_observation`; l’accès outil positif n’accorde aucune permission.
| `assembly/g1_g2_runtime_v1/tests/integration/test_p1_genesis_g4q_convergence_v1.py` | Assertions renforcées sur le plan C655 de sortie de juridiction. | C655 candidat → bridge → cycle de vie candidat; identité et compétences conservées, secret organisationnel non exporté, demande d’effacement en attente, aucun reset, révocation ou effacement.
| `assembly/g1_g2_runtime_v1/tests/integration/test_p1_r07e_disposition_closure.py` | Nouveau scénario intégré de clôture candidate, classification de fonction, validation des preuves absentes, frontières fondateur/utilisateur et champs de juridiction. | Bridge → classificateur → caisson; les sorties testées restent HOLD ou candidate-only, aucune permission n’est créée.

Les cinq consommateurs comptés sont : classificateur de fonction vers bridge; caisson vers bridge et synthèse de contrôle; revue organisationnelle/causale vers bridge; sortie C655 vers bridge; route MCP historique vers l’adaptateur OS2. Ce décompte porte sur raccordements candidats effectivement exercés, pas sur des permissions actives.

## Clôture candidate par disposition

| Article | Statut initial → final | Critère satisfait et preuve | Limite de portée |
|---|---|---|---|
| 7 — Non-substitution des référentiels | IMPLEMENTED_NOT_CONNECTED → FUNCTIONALLY_DEMONSTRATED | Bridge → caisson → synthèse non sensible; classes BELIEF et PHYSICAL_FACT gardées distinctes, aucune équivalence inférée. Le label `INDEPENDENTLY_VERIFIED` transmis par l’appelant devient `DECLARED_CLAIM`. | Démonstration du chemin d’ingestion candidat; aucun statut de vérité, droit ou autorité n’est attribué.
| 28 — Observation et autorité | CONNECTED_NOT_DEMONSTRATED → FUNCTIONALLY_DEMONSTRATED | La vraie route MCP renvoie une observation d’accès `REAL_BACKEND`; l’adaptateur candidat la lie au contexte et bloque sans résolveur de juridiction. `permission_granted=false`, `execution_authorized=false`. | L’endpoint d’accès historique n’invoque pas l’outil; aucune autorisation d’exécution n’est accordée.
| 64 — Départ d’une juridiction | CONNECTED_NOT_DEMONSTRATED → FUNCTIONALLY_DEMONSTRATED | Lecture C655 réelle en fixture isolée, demande de sortie liée au mandat candidat, conservation identité/compétences, confidentialité organisationnelle préservée; effacement en attente de revue. | Aucun mandat actif révoqué ni donnée effacée; le résultat démontre le plan candidat et le refus de mutation.
| 11 — Neutralité idéologique | DOCUMENTED_ONLY → CONNECTED_NOT_DEMONSTRATED | Le bridge appelle maintenant le producteur natif de classification de fonction; tentative d’utiliser les croyances comme critère refusée avant ingestion. | Le contrôle de classification ne couvre pas à lui seul la neutralité complète de génération et d’analyse.
| 13 — Accès gradué aux capacités | CONTRACT_DEFINED → CONNECTED_NOT_DEMONSTRATED | Le bridge consomme maintenant la classification des usages, compétences et habilitations candidates, sans inférer de permissions. | Les critères effectifs de gradation et l’autorisation des capacités restent non définis/actifs.
| 15 — Création, fiction et falsification | IMPLEMENTED_NOT_CONNECTED → CONNECTED_NOT_DEMONSTRATED | Le bridge consomme maintenant la classification du caisson et en expose un état limité. | Les contrôles complets contre usurpation et falsification nuisible, ainsi que leur politique validée, restent à construire.
| 16 — Protection sans fonction policière | CONTRACT_DEFINED → CONNECTED_NOT_DEMONSTRATED | Le bridge consomme le contrôle de contexte minimal; un champ GPS ajouté fait HOLD avant ingestion. | Les mécanismes complets de protection/signalement et l’absence d’autres formes de surveillance restent à démontrer.
| 71 — Autonomie organisationnelle | IMPLEMENTED_NOT_CONNECTED → CONNECTED_NOT_DEMONSTRATED | Le bridge consomme la juridiction/revue organisationnelle; une organisation ne constitue pas un mandat individuel. | Enregistrement actif, chartes et pouvoir constituant organisationnel ratifié restent absents.
| 72 — Indépendance des architectures | IMPLEMENTED_NOT_CONNECTED → CONNECTED_NOT_DEMONSTRATED | Revue organisationnelle consommée dans le bridge; périmètre propre et limites non délégables maintenus. | Les interactions effectives entre architecture cliente et Obsidia ne sont pas démontrées hors candidat.
| 74 — Liberté décisionnelle et responsabilité | IMPLEMENTED_NOT_CONNECTED → CONNECTED_NOT_DEMONSTRATED | Le résultat garde la décision à l’organisation et conserve sa responsabilité causale. | Autorité active, décision externe vérifiée et effet réel non observés.
| 75 — Responsabilité causale | IMPLEMENTED_NOT_CONNECTED → CONNECTED_NOT_DEMONSTRATED | Le bridge transmet les contributions à la revue organisationnelle sans attribuer de faute juridique. | Trace durable POST et attribution juridique restent absentes.
| 92 — Droit à l’erreur | IMPLEMENTED_NOT_CONNECTED → CONNECTED_NOT_DEMONSTRATED | Le bridge consomme l’enregistrement de correction; historique conservé, faute et sanction non attribuées. | Le cycle complet de correction, amélioration et revue compétente n’est pas raccordé à une mémoire native.
| 97 — Primauté du contexte | IMPLEMENTED_NOT_CONNECTED → CONNECTED_NOT_DEMONSTRATED | Le caisson prépare un examen lié aux axes et le bridge en consomme l’état sans divulguer l’observation. | Qualification complète avec acteurs, circonstances, obligations, causalité et effets reste en HOLD si autorité ou politique n’est pas qualifiée.

Les 39 autres dispositions traitées gardent leur statut R07C : les mécanismes candidats pertinents sont réutilisés et leurs obligations, références, preuves ou limites sont conservées dans la matrice. R07E ne leur attribue pas une clôture parce qu’un helper ou un schéma passe.

## OS2 — dépendance localisée, import corrigé

La dépendance n’était pas absente. La source authentique est dans `C:\Users\User\Downloads\G575_OBSIDURE_PC2_VERIFY\periphery\workflow_governance_readonly`, y compris `integration\brody_workflow_governance_snapshot_adapter.py`; son SHA-256 est `0822DF07B8377849472238242396E4A48FD65FBF7171395F73ACD938980385C8`. Le défaut venait du contexte d’import : pytest réutilisait le paquet `periphery` du runtime P1 alors que le routeur historique attend son paquet compagnon G575. Le test OS2 démarre maintenant un processus isolé avec le répertoire G575 comme racine, charge la vraie route `POST /api/periphery/interface/mcp-access`, l’exerce uniquement sur `127.0.0.1`, puis remet le résultat natif à l’adaptateur P1. Aucun stub, paquet copié ou contrôle historique remplacé.

Routeur `periphery_ops.py`, SHA-256 `F174024723A149B12BAC8BDFBDCED1F16B26041985EA7B7D0A1EB753B80F9D60`. Matrice `mcp_permission_matrix.py`, SHA-256 `7F38692CDEB1ADEC8CD07B46CC60FD508DF437A0F8D3BF9383311A3AC3D219BD`. La route retourne `access_granted` selon sa matrice, mais déclare `real_action=false`, `emits_act=false`, `decision_authority=KX108_ONLY`. Aucun dispatcher d’exécution n’est fourni par ce contrat d’endpoint.

OS3 de R07D reste préservé : le client Obsidure a atteint en loopback les routes historiques authentiques. Aucun code historique G575 n’a été modifié.

## Dispositions non implémentées et dépendances

Les onze dispositions DOCUMENTED_ONLY et trois CONTRACT_DEFINED ont toutes une analyse par obligation dans la matrice. Les fonctions natives déterminées sont maintenant consommées lorsqu’elles existent. Les dimensions encore non ratifiées ou insuffisamment déterminées restent inactives : liste d’interdictions et traitement des infractions, sanctions, criminalité grave, prérogatives évolutives du fondateur, amendement constitutionnel, portée complète de neutralité et de recherche. Aucun texte ne devient une politique active par compilation.

Les six familles de blocage externe à l’activation sont :

1. G4Q : certification civile qualifiée, liaison cryptographique identité–clé, émetteur reconnu, mandat de registraire et ancrage C655/C675/C875. Le reçu G4P acquis reste intact et n’est pas rejoué.
2. Sigma : décision du propriétaire de politique et preuves de promotion pour les neuf règles; aucun vote ni mesure ne remplace cette décision.
3. C132 et isolation : attestation liée à une transaction par un vérificateur indépendant reconnu, preuve d’isolation OS/ACL, fraîcheur et anti-rejeu durable.
4. Transaction : approbation humaine fraîche et exacte, puis verdict PRE natif authentifié; une ancienne approbation ne se transfère pas.
5. Writer/POST : identité de service, conditions gouvernées et verdict PRE liés à la transaction; Writer réel reste désactivé et aucun POST réel n’est déclaré.
6. Constitution et droit : ratification/freeze non déclarés et validation juridique en attente; les questions ouvertes restent désactivées.

Blocage local restant : aucune interface exécutable de mémoire fractale native n’a été retrouvée dans les sources intégrées. Le magasin provisoire et C655 ne la remplacent pas. Les parcours restent candidats sans mutation.

## Tests et préservation

`py_compile` ciblé : PASS. Suite intégrée R01–R07E : **117 passed, 1 skipped, 8 subtests passed**. Le seul skip est `tests/integration/test_sigma_tooling_build_atomic_candidates_v1.py:259`, runtime Ecom absent dans le worktree; aucun contournement.

État vérifié : worktree de construction `repair/p1-governed-build-convergence`, HEAD `064c3e87192b84cb9d7bea2770ac70c83f8f8882`; worktree d’exécution préservé, branche `repair/p1-pre-update-20261202`, zéro entrée Git. Le reçu G4P garde le SHA-256 `6261864F7B0480EC129F634FDD72073D2646F3433F9EAB9AA5A5C4E9BBDD26FE`; aucun nonce réutilisé. Le WIP R01–R07D n’a été ni nettoyé, ni réinitialisé, ni écrasé. Les nouvelles entrées sont les livrables et tests R07E; les sources G575 sont en lecture seule. Aucun commit, push, changement de permission hôte, Writer réel, promotion Sigma, mutation canonique ou activation Voie B.
