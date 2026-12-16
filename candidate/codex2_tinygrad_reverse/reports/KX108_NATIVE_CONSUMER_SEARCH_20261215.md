# Recherche inverse du langage consomm? par KX108

## Sources et provenance relues

- Archive C515 `OBSIDIA_P1_C515001_C525000_OBSIDURE_NATIVE_CONTRACT.zip`, SHA256 `5e93b961ae602b3480803b08a34b1a2dddec55f1b58096aff175d4d2eecba0ba`, CRC valide, 581 membres. Les extraits et empreintes des consommateurs sont dans `matrices/kernel_native_contracts_20261215.json` et `references/kernel_native_action_search_index/c515_abi/`.
- Archive C525 PRE, SHA256 `4f90fb907402413027517ffddba3b9264c8379029a7215ca16a5058ce760ef1b`, 651 membres, s?lection de sources dans le m?me index.
- Archive P0 Action Binding, SHA256 `0c06baa50e5efaf6687b69426145756098c4f18d5a550edcb2f73397966361f1`, trois membres; patch, README et tests sont index?s en lecture seule.
- R?f?rences historiques du chemin ContextPacketV2 et tests readonly figurent dans `reports/kernel_language_discovery_20261215.json` et leurs copies hash?es.

## Remont?e depuis K1/KX108

Le snapshot `K1_CANONICAL_ABI_SNAPSHOT_20261118.json` donne les points d'entr?e observ?s par AST dans six fichiers :

| Point d'entr?e / type | Entr?e visible | Interpr?tation et limite |
|---|---|---|
| `BaseAgent.evaluate` | `state` | Signature seulement; le snapshot pr?cise que l'AST ne prouve ni le comportement runtime ni les types de retour. |
| `run_tooling_build_pipeline` | `ToolingBuildState` | ?tat du pipeline d'outillage/gouvernance; il contient session, objectif, hashes, scope approuv?, fichiers, tests, gates et champs d'autorit?. Ce n'est pas un graphe d'op?rations d'un programme. |
| `AgentObsidure.evaluate_repair_proposal` | source de proposition, tests | ?value une proposition de r?paration; ABI seulement dans le snapshot. |
| `AgentObsidure.get_last_repair_runtime_evidence` | aucun argument | R?cup?re des preuves de runtime; aucun contrat d'op?ration de programme r?v?l?. |
| `AgentObsidure.apply_proposal` | proposition, cible, stockage | Le snapshot marque les entrypoints de mutation directe comme non released; pas une interface de traduction logicielle. |
| `build_child_execution_from_obsidure_proposal` | proposal/session/base/worktree/scope/family | Construction d'enfant gouvern?, non consommation de UOps/AST/IR d'un programme. |

Le code `obsidia_build._call_kx108(plan, full_state)` montre l'ancien payload JSON `{"domain":"tooling_build","state":...}`, mais la version C515 observ?e retourne imm?diatement `BLOCKED_KX108_K12201 LEGACY_TRANSPORT_DISABLED` / `BLOCKED_KX108_CONTRACT_UNAVAILABLE` avant le transport. Le pipeline PRE C525 ajoute une liaison de preuves de mission et une d?cision de build; il ne d?finit pas un langage g?n?ral d'instructions logiciel.

## Binding d'action P0 et port?e r?elle

Le patch P0 est explicitement candidat et limit? ? un payload unique de forme `{path, content, type: WRITE}`, de source `FILESYSTEM_FILE`, op?ration `UPDATE_TARGET_FROM_SOURCE`, une cible et une port?e approuv?e exacte. Il lie le contenu et l'identit? worktree/base ? une preuve PRE. Le README demande une application en worktree isol?; ce ZIP n'est pas un consommateur de langage natif KX108 m?re. Cette structure peut inspirer un mapping born? de `IR.WRITE` vers un contrat gouvern? de mise ? jour de fichier uniquement si son producteur/consommateur authentique et l'admission correspondante sont raccord?s. Aucun binding Tinygrad ou graphe d'op?rations n'est ?tabli.

## Autres chemins historiques

- `ContextPacketV2 ? ContextPacket ? fronti?re readonly ? admission consultative ? x108_admission_stub.evaluate_dry_run`: contexte readonly seulement; le stub dit dry-run, sans cha?ne de preuve, sans ACT et sans v?ritable ALLOW.
- `run_and_persist_kx108_pre_execution_decision(...)`: exige les identifiants de batch/enfant, hash d'autorit?, approval, r?f?rences de contexte PRE, hashes de contrat et `kx108_input_translation_hash`; construit `ToolingBuildState`. C'est un binding d'ex?cution de build et de preuve, pas un conteneur arbitraire de DAG.
- Le chemin `OSTradClient.translate_and_build_ir(text, session_id)` dans C515 cible des routes OS Trad/IR; il n'est pas un producteur natif KX108 et ne prouve pas l'acceptation de ses structures par le noyau.
- La fronti?re ACT/proof historique retourne des receipts d'observation et d?clare ne pas autoriser l'ACT.

## Matrice de correspondance et statut

| Famille IR | Contrat natif identifi? | Informations transf?rables | Perte / blocage | Statut |
|---|---|---|---|---|
| `VALUE`, `STATE`, `READ`, `WRITE` | Pas de langage logiciel g?n?ral consomm?. P0 candidate limit? ? un seul fichier `WRITE`. | Au plus un contenu de fichier et hashes/scopes PRE dans ce chemin tr?s born?. | Types/valeurs UOp, appels, m?moire, effets, graphe et relations ne sont pas repr?sent?s par P0. | Mapping op?rationnel g?n?ral non ?tabli; mapping fichier candidat uniquement. |
| `FLOW`, `COND`, `LOOP`, `CALL`, `RETURN` | Aucun champ d'op?ration correspondant dans l'ABI K1 observ?. | Aucun mapping natif attest?. | Pas de grammaire ou consommateur correspondant. | `REFUSE` pour la traduction intrins?que. |
| `EVENT`, `TIME`, `ERROR` | Contexte/receipts peuvent transporter des r?f?rences d'observation selon d'autres contrats. | Contexte/r?f?rence/diagnostic quand attest?s par leur producteur. | Transport de preuve/contexte ne signifie pas entr?e de langage d'action. | Consultatif/observation seulement. |
| graphe UOp complet | ContextPacketV2 re?oit r?sum?/hash reli? ? IR L2; PRE re?oit hashes de traduction/preuve. | Hash, compteurs, contexte mission selon les contrats. | Hash n'est pas le graphe; aucun consommateur de DAG complet n'a ?t? retrouv?. | R?sum? qualifi?; traduction du graphe non ?tablie. |

Les 14 atomes consultatifs et `KernelLanguageSignal`/`ReadonlyBoundary` sont pr?serv?s dans les r?f?rences historiques. Ils ne constituent pas une grammaire compl?te d'action. Aucun nouvel alphabet Kernel n'est ajout?.

## Blocage restant

Les archives C515/C525/P0 identifient des consommateurs et ?tats de gouvernance K1, une fronti?re consultative et un binding candidat d'?criture de fichier. Elles ne fournissent pas un type ou constructeur natif consomm? par KX108 m?re qui exprime les op?rations d'un programme arbitraire, ni un mapping IR?ce type. Le blocage exact est donc le contrat d'entr?e logiciel intrins?que et son consommateur dans KX108 m?re; aucune source authentique dans ces trois archives ne le d?finit. L'adaptateur doit rester en `REFUSE` pour la traduction op?rationnelle g?n?rale. KX108 m?re n'a pas ?t? modifi?e ni invoqu?e.
