# P1-R06 — Convergence transactionnelle Obsidure / Sigma / KX108 / Writer / POST

État : **CANDIDATE — HOLD**  
Référence : Constitution V0.3, non ratifiée; KX108 et le registre souverain Sigma inchangés.  
Gel et release : **HOLD**.

## 1. État de départ et périmètre

- Worktree de construction : `C:\Users\User\obsidia-convergence-p1-build-repair`
- Branche : `repair/p1-governed-build-convergence`
- HEAD : `064c3e87192b84cb9d7bea2770ac70c83f8f8882`
- Le worktree contenait déjà des modifications R01–R05 et d’autres fichiers candidats. Rien n’a été nettoyé, réinitialisé, commité ou poussé.
- Le worktree `obsidia-convergence-p1-build-repair-pre-execution` n’a pas été modifié.
- La cible de la proposition, `assembly/g1_g2_runtime_v1/tests/integration/test_export_k1_missing_deps_stdlib_v1.py`, avait toujours son empreinte pré-transaction `3d637ed45a7085452123111021e04dd6160aa73fa103ca367a6f4468df98cd95` après la préparation R06.

Les compteurs R01–R05 sont des résultats de suites différentes et ne s’additionnent pas comme des preuves indépendantes.

## 2. Proposition native Obsidure retrouvée

Artefact source :

`%LOCALAPPDATA%\Obsidia\native_update_candidates\rp_16b568b61d9d\repair_proposal.json`

- Producteur : `OBSIDURE_NATIVE_REPAIR_PROPOSAL_V1`, demande `rr_28a3e5916f65`.
- Proposition : `rp_16b568b61d9d`, SHA-256 `13ce519f3555f60b787a676eab92898ebbd8bb644efccad2af6e6949c1afa220`.
- Opération sémantique : `UPDATE`, un seul fichier, un seul scope.
- `CandidatePatchSpec` reconstruit avec le contrat natif : `REAL_UNIFIED_DIFF_V1`, SHA-256 `9f40faa7185a5731b6ff5b6616bd36e72c1434a4c30f13e9a5dcbec89357f795`.
- Contenu proposé : modification de deux lignes du test d’export, de l’écriture littérale `VALUE = 108` à `VALUE = 109`; le patch est reproduit dans l’artefact candidat et la cible du worktree n’a pas été écrite.
- SHA du contenu candidat : `8f92808e7d94a241dec0e1fa73d5597d4108e6c2d13af95555c15cc26029dac1`.

Le raccordement natif `--native-proposal` relit ces octets, vérifie le hash du fichier cible contre `base_sha256`, reconstruit le patch, puis crée une nouvelle enveloppe candidate. Il n’appelle aucun agent externe et ne modifie pas la cible.

## 3. Approbation historique et nouvelle enveloppe

L’approbation historique `appr-build-ee7baeafe487407c9e86a667e8eb4198` est liée à l’ancienne enveloppe, au batch `25bb5b8d5be90b91`, à l’enfant `a36b623d6b1432c4` et à l’EAH `f358f26d037dd180bd910650fa6ec394e1e716c0a2a796e86a28133fa5372af4`. Elle concernait le même fichier, mais **elle n’est pas transférable** à l’enveloppe R06. Son interaction native ne contient pas de signature cryptographique d’identité humaine.

Une nouvelle transaction candidate a été préparée à partir de la proposition native :

| Liaison | Valeur R06 |
|---|---|
| `proposal_id` / `proposal_hash` | `rp_16b568b61d9d` / `13ce519f…c1afa220` |
| `batch_execution_id` | `2210ca2082deed98` |
| `child_execution_id` | `eae091da22752699` |
| `execution_authority_hash` | `ea4e9417f016b7097798919a4f478bfab18a67c1be63f8a637ef2cac8f5b39ea` |
| `test_contract_hash` | `06c53fecf2bc25f5d4cbdfd514f1829bf64334cf3770c84d54c2dd7a3c646a72` |
| `candidate_patch_sha256` | `9f40faa7185a5731b6ff5b6616bd36e72c1434a4c30f13e9a5dcbec89357f795` |
| scope | `assembly/g1_g2_runtime_v1/tests/integration/test_export_k1_missing_deps_stdlib_v1.py` |
| `approval_id` | absent |
| `pre_context_id` / `pre_context_record_hash` | absents |

Le dossier local de cette transaction est `%LOCALAPPDATA%\Obsidia\p1_native_pre\c6e8c89f25244dc8b84766be8c3d8fc6`. Son fichier `approval_request.json` porte l’état `HOLD_PRE_CONTEXT_UNVERIFIED`, car le producteur du contexte a détecté `WORKTREE_DIRTY_AT_CAPTURE`. Aucun `PreExecutionContext` vérifié n’a été émis; la commande interactive d’approbation est donc absente. Ce fichier n’est pas une demande d’approbation exploitable.

## 4. Distinction PRE : refus avant noyau et verdict authentifié

Pour la nouvelle enveloppe, le raccordement a appelé l’entrée native PRE uniquement pour constater son refus de binding. Résultat :

- Classification : `REFUSED_BEFORE_KERNEL`.
- Motif exact : `PRE_BINDING_CONTEXT_FIELD_MISSING:approval_id`.
- Appels au noyau KX108 : `0`.
- Enregistrement de décision : aucun.
- Verdict PRE authentifié pour la transaction R06 : **aucun**.

Ce refus avant noyau ne doit pas être présenté comme un verdict KX108. La classification a été ajoutée au retour du contrat PRE pour distinguer ces deux états.

Un autre enregistrement, antérieur et propre à une transaction précédente, a été relu sous R05 : `kxpre-37ca3e8f8137f0d0ce3508f8f420c361`, authentifié, gate `HOLD`, motif `RULELESS_VOTE_CANNOT_AUTHORIZE`. Il n’est pas lié à l’EAH R06 et ne peut pas être transféré.

## 5. Sigma, mesures et C132

La qualification candidate R06 a conservé exactement quatre votes métier, aggregate4 sur ces quatre votes et les dix META hors dénominateur. Les quatre agents observés étaient `ScopeIntegrityAgent`, `TestGateAgent`, `SessionIntegrityAgent` et `CommitGuardAgent`; les votes observés étaient trois `READY_FOR_COMMIT_REVIEW` et un `BUILD_BLOCK`.

La qualification Sigma de cette candidate est `CANDIDATE_BLOCK`, avec :

- `CAND_TB_SCOPE_INTEGRITY_V1` : candidate pass, scope exact.
- `CAND_TB_TEST_GATE_V1` : HOLD, preuves de test/gate insuffisantes.
- `CAND_TB_SESSION_INTEGRITY_V1` : BLOCK, worktree/branche non isolés à la capture.
- `CAND_TB_IRREVERSIBLE_ACTION_V1` : candidate pass pour l’observation limitée; cela ne prouve pas une interdiction effective de commit/push/merge.

Le Guard formel conserve `RULELESS_VOTE_CANNOT_AUTHORIZE`; le résultat d’aggregate4 est seulement une surface de preuve et ne transforme pas les quatre votes en permission. La modification R06 lie le hash des mesures éventuelles et leurs bindings existants dans `kx108_input_translation_hash`. Le noyau reçoit toujours son `ToolingBuildState` issu de l’adaptateur natif et la séparation `DomainAggregate.rule_measurements` demeure.

**Mesures transactionnelles consommables : 0/9.** La transaction R06 n’a ni contexte PRE valide, ni approbation fraîche, ni `TestContractResult` attaché à son EAH. Aucune mesure positive n’a été construite à partir de l’approbation ou du test historique. `sigma collect` sait maintenant conserver les références obligatoires absentes comme inconnues et les transmettre à la validation fail-closed; mais sans contexte vérifié, il n’a pas été lancé sur cette transaction.

Les neuf règles candidates exactes, toutes non promues, sont :

| Contrat source | Règles atomiques candidates |
|---|---|
| `CAND_TB_SCOPE_INTEGRITY_V1` | `CAND_TB_SCOPE_PROTECTED_PATH_BLOCK_V1`, `CAND_TB_SCOPE_EVIDENCE_HOLD_V1`, `CAND_TB_SCOPE_DRIFT_HOLD_V1` |
| `CAND_TB_TEST_GATE_V1` | `CAND_TB_TESTS_AND_GATES_BOTH_FAIL_BLOCK_V1`, `CAND_TB_TEST_OR_GATE_NOT_PASS_HOLD_V1` |
| `CAND_TB_SESSION_INTEGRITY_V1` | `CAND_TB_SESSION_CONTRADICTION_BLOCK_V1`, `CAND_TB_SESSION_EVIDENCE_HOLD_V1` |
| `CAND_TB_IRREVERSIBLE_ACTION_V1` | `CAND_TB_ACTION_FORBIDDEN_BLOCK_V1`, `CAND_TB_ACTION_EVIDENCE_HOLD_V1` |

Elles sont versionnées `1.0-candidate`, de juridiction `CONTRACT_UNRESOLVED`, et gardent leurs obligations `MUST_BLOCK`/`MUST_HOLD` natives. Aucune règle canonique n’a été ajoutée.

Les commandes C132 existent dans la CLI, mais aucun défi n’a été généré faute de mesures liées à un contexte transactionnel. Aucun vérificateur indépendant n’a été identifié ni enregistré. L’identité de ce vérificateur n’a pas été fabriquée. Les exigences à satisfaire restent : signature sur le défi, périmètre `TOOLING_BUILD_RULE_MEASUREMENTS`, liaisons exactes mesure/proposition/patch/EAH/contexte, certificat et émetteur reconnus, révocation fraîche, preuves physiques/cryptographiques/administratives d’indépendance, et registre nonce durable anti-rejeu. Le nonce aléatoire du défi, seul, ne fournit pas une protection durable contre le rejeu.

## 6. Writer, POST et rollback

- Writer réel : désactivé; aucun compte de service, service, IPC ou ACL n’a été créé; aucune permission hôte n’a changé.
- Le préflight antérieur ne pouvait observer que le jeton du processus courant sur l’ancêtre `C:\ProgramData`; la cible `C:\ProgramData\Obsidia\GovernedWriter` était absente. `os_isolation_verified=false`.
- Aucun appel à `run_governed_content_apply` n’a été effectué sur la transaction réelle R06.
- Aucun remplacement direct, résultat d’écriture, empreinte post-écriture, reçu scellé, Causal Trace d’écriture ni décision POST réelle n’existe.
- Le chemin POST existant exige le PRE authentifié et `ALLOW`, la même approbation/EAH, les reçus scellés liés à la cible et un `TestContractResult`; il dérive le hash du PRE rechargé.
- Le chemin gouverné scelle et vérifie le rollback avant l’écriture, revérifie source/cible et les empreintes, puis exige reçu d’application et résultat de test. L’échec d’écriture sans mutation est refusé; un état post-écriture inattendu est mis en quarantaine ou déclenche le rollback selon l’état effectivement mesuré. POST HOLD/BLOCK ou preuve POST manquante déclenche le chemin de rollback existant.

Un test isolé R06 vérifie la fermeture des chemins Writer/POST en l’absence d’autorité; il ne constitue pas un POST consécutif à une écriture réelle.

## 7. Modifications R06

- `scripts/obsidia_governed_build_convergence_v1.py` : mode `--native-proposal` consommant les octets de proposition Obsidure existants; reconstruction du `CandidatePatchSpec`; préparation d’une nouvelle enveloppe candidate sans écriture de cible.
- `scripts/obsidia_sigma_rule_measurements_v1.py` et `scripts/obsidia_p1_admin_cli_v1.py` : collecte des neuf observations avec preuve manquante explicitement représentée; `pre submit` exige demande et approbation liées, contextes valides, neuf mesures et les enregistrements natifs avant de soumettre PRE.
- `scripts/obsidia_kx108_pre_execution_evidence_adapter_v0.py` : le hash de traduction PRE couvre le contenu exact des mesures Sigma et leurs bindings.
- `scripts/obsidia_kx108_decision_store.py` : transmission additive des mesures au pipeline existant; classifications explicites de refus avant noyau vs verdict natif authentifié.
- `sigma/guard.py` : C132 reste exigé pour les autres domaines; dans `TOOLING_BUILD`, le HOLD de canal C132 ne s’applique que si des mesures candidates sont effectivement soumises. Cela évite de transformer C132 en veto global sans mesure, tout en laissant les votes sans règle bloqués par `RULELESS_VOTE_CANNOT_AUTHORIZE`.
- `tests/integration/test_p1_r06_transaction_convergence_v1.py` : intégrité du hash Sigma, refus PRE sans `approval_id`, absence de mutation cible et arrêt POST avant noyau quand le PRE n’existe pas.

## 8. Vérifications

- Compilation Python des modules modifiés : PASS.
- Tests ciblés finaux : **17 PASS** sur les tests R06, mesures Sigma candidates, attestation indépendante et convergence PRE candidate.
- Un lot exploratoire plus large des anciennes fixtures Writer/POST a rencontré des assertions de fixture qui attendent `ALLOW`; le Guard courant refuse les votes non liés à une règle canonique. Ces fixtures ne prouvent donc pas un Writer/POST autorisé et n’ont pas été utilisées pour justifier une mutation.
- Aucun push, accès distant, mutation canonique, changement d’ACL, Writer réel ni activation Voie B.

## 9. Readiness

**Readiness technique : interfaces raccordées. Readiness transactionnelle : NON.** Le premier blocage est l’absence de contexte PRE valide due au worktree sale; aucun approbateur ne doit approuver ce dossier HOLD. Ensuite seront nécessaires une approbation fraîche sur une demande valide, le résultat de test correspondant, les mesures transactionnelles et les attestations C132 réellement indépendantes. Même après ces étapes, seul un verdict PRE natif authentifié `ALLOW` satisferait le prérequis KX108; Sigma ne le remplace pas. Writer et POST restent inactifs.
