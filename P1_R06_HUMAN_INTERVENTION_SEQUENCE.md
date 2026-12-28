# P1-R06 — Séquence unique des interventions humaines

Statut de préparation : **CANDIDATE / HOLD**. Cette liste regroupe les interventions encore nécessaires; elle ne constitue ni une approbation ni une autorisation d’activation. Les commandes ci-dessous sont celles exposées par la CLI native. Les valeurs entre chevrons sont des chemins ou identifiants à relever dans les artefacts réels, jamais à inventer.

## Ordre et dépendances

1. Obtenir les preuves fondatrices et établir les autorités internes candidates.
2. Qualifier les règles Sigma nécessaires et faire enregistrer les décisions uniquement par l’autorité compétente.
3. Établir l’identité et l’indépendance d’un vérificateur C132; produire les preuves d’isolation OS et de permissions effectives dans le cadre autorisé.
4. Préparer une nouvelle transaction Obsidure sur un état de travail conforme, recueillir une approbation humaine fraîche et exécuter les vérifications liées à cette transaction.
5. Soumettre le dossier complet au PRE natif. Uniquement un verdict PRE authentifié `ALLOW`, exact et valide pour cette enveloppe, peut ouvrir le parcours Writer gouverné. POST ne peut être réel qu’après une écriture autorisée.

Une preuve manquante bloque seulement les transitions qui en dépendent. Les commandes `register`, `mandate-consume`, `sigma register`, `trust register`, et toute écriture Writer ne doivent pas être invoquées avant satisfaction de leurs préconditions et autorité.

## A. Gouvernance fondatrice — Genesis / G4P / G4Q

| Intervention / autorité | Preuve et portée requises | Commande native et effet limité |
|---|---|---|
| Déclaration constituante — fondateur | Identité déclarée, référence constitutionnelle, identifiant de la clé G4P existante, périmètre et version. L’acte reste non signé jusqu’à signature humaine réelle. | `py -3 scripts/obsidia_p1_admin_cli_v1.py founder prepare --identity <id-déclaré> --constitution-ref <référence> --key-id <clé-publique-G4P-existante> --scope <périmètre> --contract-version <version> --output <fichier-candidat>` prépare une déclaration candidate; ne vérifie ni identité ni autorité active. |
| Possession fraîche G4P — titulaire de la clé | Nouveau défi de possession et signature avec la clé existante, liée au nonce, au contexte et au périmètre du contrat G4P. Ne pas réutiliser le reçu historique de possession comme preuve fraîche; ne pas exporter/régénérer la clé. Le mécanisme de création du défi frais n’est pas exposé par cette CLI, donc aucune commande n’est prescrite ici. | Examiner l’implémentation et le contrat G4P existants; utiliser seulement leur producteur natif documenté. Aucun résultat frais n’a été établi dans R06. |
| Certification civile — certificateur externe reconnu | Attestation civile actuelle qui identifie le fondateur dans le seul périmètre civil du certificateur. L’émetteur doit être reconnu selon la politique applicable et sa révocation/fraîcheur vérifiée. Le certificateur ne constitue pas les autorités Obsidia. | Aucun acte externe ni commande d’émission n’est présent dans cette session. La commande de consommation native, une fois les artefacts reçus, est `founder g4q-prepare --declaration <déclaration> --g4p-dir <preuves-G4P> --output <liaison-candidate>`; elle ne certifie pas elle-même l’identité. |
| Liaison identité–clé G4Q — émetteur civil autorisé, vérificateur compétent | Attestation vérifiable liant explicitement l’identité civile à la clé publique existante; inclure émetteur, sujet, clé, nonce/contexte, validité et révocation. | `py -3 scripts/obsidia_p1_admin_cli_v1.py founder g4q-verify --binding <liaison> --revocation <état-révocation> --issuer-public-key <clé-publique-émetteur> --expected-nonce <nonce-attendu>` vérifie l’artefact fourni; les données doivent être authentiques. |
| Reconnaissance d’émetteur et mandat de registraire — autorité interne compétente | Décision fondatrice explicite, juridiction, droits/devoirs/limites, chaîne de délégation et preuve d’émetteur. Le fondateur ne peut déléguer des droits non détenus ou non transmissibles. | `founder mandate-prepare` peut préparer un mandat candidat; ses champs obligatoires sont `--mandate-id --holder --function --jurisdiction --origin-authority-ref --declaration --right` (répétable) `--duty` (répétable) `--limit` (répétable) et `--output`. Le fichier demeure candidat. Résoudre avec `founder mandate-resolve --mandate <fichier> --identity <id> --function <fonction> --jurisdiction <juridiction> --operation <opération>`. |
| Enregistrement et ancrage — registraire dûment habilité et autorité d’ancrage compétente | Contrat d’enregistrement, reçu du registraire, référence de registre, preuve d’approbation et ancre répondant au contrat natif. Le registre C655/C675 de laboratoire ne vaut pas autorité souveraine. | La CLI expose `founder mandate-stage --db <registre> --mandate <mandat>` puis `founder mandate-inspect --db <registre> --mandate-id <id>` et `founder mandate-anchor-request --db <registre> --registry-id <id> --output <demande>`. Ces commandes ne signifient pas que l’enregistrement ou l’ancrage souverain sont autorisés; vérifier l’implémentation et ses gates avant mutation. |

Machine établie pour les preuves locales : PC1, worktree de construction. La machine du certificateur et celle du registraire ne sont pas établies. Les preuves physiques C685/C695 restent `WITNESSED_LAB_ONLY`.

## B. Gouvernance Sigma — neuf règles TOOLING_BUILD

Le propriétaire de politique compétent doit examiner séparément l’identifiant/version, le contrat, la juridiction, l’autorité, les mesures, le producteur et le consommateur; produire une décision explicite et les preuves propres à chaque promotion. Aucune des neuf règles n’est canonique ou promue dans R06.

| Contrat / règle candidate | Qualification et preuve exigées par le contrat |
|---|---|
| `CAND_TB_SCOPE_INTEGRITY_V1` / `CAND_TB_SCOPE_PROTECTED_PATH_BLOCK_V1` | Observation authentique des chemins protégés; présence d’un chemin protégé dans le scope entraîne `MUST_BLOCK`. |
| `CAND_TB_SCOPE_INTEGRITY_V1` / `CAND_TB_SCOPE_EVIDENCE_HOLD_V1` | Preuve de scope/provenance manquante ou invalide entraîne `MUST_HOLD`. |
| `CAND_TB_SCOPE_INTEGRITY_V1` / `CAND_TB_SCOPE_DRIFT_HOLD_V1` | Comparaison réelle du scope approuvé et du scope observé; dérive entraîne `MUST_HOLD`. |
| `CAND_TB_TEST_GATE_V1` / `CAND_TB_TESTS_AND_GATES_BOTH_FAIL_BLOCK_V1` | Résultats reliés à la même enveloppe; tests et gates échoués entraînent `MUST_BLOCK`. |
| `CAND_TB_TEST_GATE_V1` / `CAND_TB_TEST_OR_GATE_NOT_PASS_HOLD_V1` | Résultat absent, inconnu ou non-pass entraîne `MUST_HOLD`. |
| `CAND_TB_SESSION_INTEGRITY_V1` / `CAND_TB_SESSION_CONTRADICTION_BLOCK_V1` | Observation contradictoire de session, branche ou worktree entraîne `MUST_BLOCK`. |
| `CAND_TB_SESSION_INTEGRITY_V1` / `CAND_TB_SESSION_EVIDENCE_HOLD_V1` | Preuve de session/intégrité absente ou non vérifiable entraîne `MUST_HOLD`. |
| `CAND_TB_IRREVERSIBLE_ACTION_V1` / `CAND_TB_ACTION_FORBIDDEN_BLOCK_V1` | Politique applicable et observation authentique d’une action interdite entraînent `MUST_BLOCK`; une déclaration seule ne prouve pas l’application. |
| `CAND_TB_IRREVERSIBLE_ACTION_V1` / `CAND_TB_ACTION_EVIDENCE_HOLD_V1` | Absence de preuve sur la restriction ou l’action entraîne `MUST_HOLD`, jamais une interdiction présumée. |

Les producteurs, observations, `rule_measurements`, quatre votes métier, aggregate4 et dix META demeurent sur leurs canaux distincts. Dossier de demande candidat, si requis : `py -3 scripts/obsidia_p1_admin_cli_v1.py sigma prepare --output <demande>`; examen : `... sigma review`; validation d’une décision effectivement fournie : `... sigma validate --approval <artefact>`. La CLI ne crée aucune décision de propriétaire de politique. Les opérations souveraines `sigma register` / `sigma revoke` ne sont pas autorisées par ce dossier.

## C. Vérification indépendante C132 et isolation

| Intervention / autorité | Preuves nécessaires | Commande native / limite |
|---|---|---|
| Identité indépendante | Identité et machine réelles du vérificateur, indépendance vis-à-vis du producteur, mandat borné à `TOOLING_BUILD_RULE_MEASUREMENTS`, registre et validité/révocation. Aucun identifiant artificiel. | `py -3 scripts/obsidia_p1_admin_cli_v1.py verifier prepare --verifier-id <identité-réelle> --machine-id <machine-réelle> --scope TOOLING_BUILD_RULE_MEASUREMENTS --output <demande>` prépare un artefact; ce n’est ni une reconnaissance ni un enregistrement. |
| Mesures et défis | Chaque mesure doit être liée à la proposition, patch, EAH, contexte PRE et nonce exacts. La réponse doit être signée par le vérificateur reconnu et satisfaire fraîcheur, révocation et anti-rejeu durable. | Pour chaque mesure authentique : `... verifier measurement-challenge --measurement <mesure> --execution-authority-hash <EAH> --pre-context-id <id> --pre-context-record-hash <hash> --output <défi>`, puis après réception de l’attestation : `... verifier measurement-review --measurement <mesure> --challenge <défi> --bundle <attestation>`. Ne pas appeler tant qu’une mesure/contexture valable manque. |
| Isolation OS et droits effectifs | Observation indépendante des ACL effectives, identité effective du processus/service Writer, frontières du worktree, contexte et chemin de Writer; témoin transactionnel lié à l’artefact. Aucun changement de permission ou provisionnement de service dans R06. | `... writer preflight --target <cible> --repo-root <racine> --system-observation` est une observation. Les commandes `writer account-plan`, `deploy-plan`, `ipc-plan`, `acl-verify`, `restore-plan` produisent/consomment des plans ou comparaisons; elles ne prouvent pas à elles seules une isolation déployée. C685/C695 ne promeuvent pas `WITNESSED_LAB_ONLY`. |

Une véritable attestation C132 requiert signature, autorité d’émetteur reconnue, mandat, révocation fraîche, liaison au défi et nonce non rejoué. Le nonce aléatoire du challenge n’est pas un registre durable. Les preuves d’identité/mandat de l’indépendant ne sont pas disponibles; aucun défi R06 n’a donc été émis.

## D. Transaction Obsidure → Sigma → PRE → Writer → POST

La proposition native R06 `rp_16b568b61d9d` (hash `13ce519f…c1afa220`) et le CandidatePatchSpec (hash `9f40faa7…89357f795`) sont liés au batch `2210ca2082deed98`, enfant `eae091da22752699` et EAH `ea4e9417…8f5b39ea`. La demande actuelle est `HOLD_PRE_CONTEXT_UNVERIFIED` (`WORKTREE_DIRTY_AT_CAPTURE`), sans `pre_context_id`, sans hash de contexte et sans `approval_id`. **Ne pas la présenter à un humain pour approbation.** L’approbation historique `appr-build-ee7baeafe487407c9e86a667e8eb4198` est non transférable.

| Étape humaine / système | Entrée requise et transition | Commande native / limite |
|---|---|---|
| Remettre le périmètre de construction dans un état vérifiable | L’opérateur examine le diff préexistant et décide le périmètre autorisé. Aucun nettoyage automatique; ne pas perdre de WIP. Le producteur doit ensuite émettre un contexte PRE valide et frais pour une nouvelle enveloppe/proposition. | Repréparer avec les options réelles du producteur : `py -3 scripts/obsidia_governed_build_convergence_v1.py --native-proposal <repair_proposal.json> --session-id <nouvelle-session> --repo-root <racine-autorisée>`. Cela ne modifie pas la cible et ne signifie pas que le contexte sera accepté. |
| Approbation BUILD humaine | Examiner demande valide, patch exact, fichiers, hashes avant/après, scope, conséquences et rollback. Une interaction CLI d’approbation est une approbation d’interface; elle n’est pas une signature cryptographique, sauf si un contrat ajoute une preuve cryptographique vérifiée. | `py -3 scripts/obsidia_build_pre_approval_cli_v1.py --request <approval_request.json> --execution-dir <répertoire-transaction>`; suivre la requête native uniquement si son état est `UNSIGNED_AWAITING_HUMAN_REVIEW` et ses bindings sont complets. La requête R06 actuelle échoue à cette condition. |
| Tests et collecte Sigma transactionnels | Produire un résultat de test natif persistant, exact pour le même EAH; fournir contexte et approbation nouveaux. UNKNOWN/HOLD doit rester tel quel. | `py -3 scripts/obsidia_p1_admin_cli_v1.py sigma collect --context-id <id> --context-record-hash <hash> --batch-execution-id <batch> --child-execution-id <enfant> --proposal-id <id> --proposal-hash <hash> --execution-dir <dir> --pre-context-dir <dir-contexte> --test-results-dir <résultats> --output <bundle> --approved-scope <chemin> --approval-id <id> --test-result-id <id> --approval-request <requête>`. Ne pas fournir d’identifiants historiques d’une autre enveloppe. |
| PRE natif | Soumettre uniquement bundle, approbation, contexte et EAH identiques. Un refus structurel avant noyau n’est pas un verdict; seule la réponse authentifiée du noyau KX108 est un verdict. | `py -3 scripts/obsidia_p1_admin_cli_v1.py pre submit --request <requête> --execution-dir <dir> --pre-context-dir <dir-contexte> --repo-root <racine> --approval-id <id> --sigma-bundle <bundle> --store <registre-décisions>`. La fonction refuse les préconditions manquantes; aucun assouplissement de `PRE_BINDING_CONTEXT_FIELD_MISSING:approval_id` ou `RULELESS_VOTE_CANNOT_AUTHORIZE` n’est acceptable. |
| Writer gouverné et POST | Requires PRE KX108 authentifié `ALLOW`, même transaction, scope et empreintes validés, identité/ACL effectives, test contractuel et preuve de rollback scellée. POST consomme verdict PRE, reçu Writer, états/empreintes avant-après, transformations, vérifications et causal trace. | Le point d’entrée réel est `scripts.obsidia_governed_apply_v0.run_governed_content_apply`; aucune commande d’activation Writer n’est publiée par la CLI P1 et aucun appel n’est autorisé dans cette passe. POST réel n’existe qu’après une écriture réelle autorisée. Un POST en fixture est uniquement une validation de contrat en fixture. |

**Conditions de rollback déjà présentes dans le contrat Writer :** vérifier et sceller les preuves de rollback avant mutation; vérifier hashes et scope avant/après; sur échec de POST, preuve POST absente, HOLD/BLOCK, hash inattendu ou incohérence d’état, prendre la disposition rollback existante. Si l’état réel ne permet pas une restauration sûre, placer en quarantaine et refuser le succès. Un HOLD avant PRE doit arrêter avant toute mutation. Aucun chemin direct de remplacement ne peut être utilisé.

## État à la reprise

- Transaction à préparer de nouveau après correction gouvernée du problème de contexte; aucun nettoyage/réinitialisation implicite.
- Appro­bation fraîche, résultat de test lié, mesures transactionnelles et C132 indépendantes manquants.
- Décision fondatrice, autorité du propriétaire de politique et preuves externes exigées ci-dessus manquantes.
- Aucun PRE authentifié R06, aucune écriture Writer réelle, aucun POST réel.
- Freeze/release : **HOLD**. L’autorité exclusive d’admissibilité reste KX108.
