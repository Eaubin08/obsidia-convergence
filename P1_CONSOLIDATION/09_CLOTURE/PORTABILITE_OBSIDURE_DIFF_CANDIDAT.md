# Qualification de portabilit? Obsidure ? candidat local

- Source canonique : pin conserv? dans `assembly/g1_g2_runtime_v1/contracts/K1_CANONICAL_ABI_SNAPSHOT_20261118.json`.
- Empreinte du pin canonique r?f?renc?e : `fbf8f84de0f21e74f2b5faa55a6e6cef38b2a3fc812e26a6636935da06030d25`.
- Candidat local : `assembly/g1_g2_runtime_v1/periphery/agents/agent_obsidure.py`.
- SHA-256 recalcul? : `eea485bfe7d6a0444ae9a2d2ac5c02140403644a7b4d362b2306c0a729610176`.
- R?sultat : `HASH_DIVERGENT`; le candidat local reste distinct et non promu.
- La copie canonique source n?est pas pr?sente sous le chemin local document? `C:\Users\User\source\obsidia-x108-proofs`; un diff source-?-source complet n?est donc pas v?rifiable sur PC1 ? cette passe.

## Proc?dure de qualification ult?rieure

1. R?cup?rer la source canonique exacte depuis son d?p?t et sa r?vision document?s, sans toucher au candidat local.
2. V?rifier branche, commit, arbre Git, SHA-256, ABI et provenance du paquet.
3. Produire un diff en lecture seule entre source canonique et candidat; classer chaque diff?rence par contrat et consommateur.
4. Ex?cuter les tests de portabilit? cibl?s dans un environnement isol?.
5. Faire examiner toute divergence par le m?canisme de gouvernance applicable; ne promouvoir qu?apr?s d?cision et autorisation explicites.

Aucun pin, fichier canonique, registre ou permission n?a ?t? modifi?.


## S28 ? r?conciliation du candidat local (2026-12-12)

- Pin canonique conserv? : `fbf8f84de0f21e74f2b5faa55a6e6cef38b2a3fc812e26a6636935da06030d25`, r?f?renc? par `contracts/K1_CANONICAL_ABI_SNAPSHOT_20261118.json` (empreinte du snapshot : `bbf75a67541f608b6e4253889553c0f0cf49bd01eeeb0eb50782b50a4edf63c4`).
- La source de r?f?rence historique identifie `obsidia-x108-proofs`, machine `DESKTOP-Q5MD7J7`, branche observ?e `feat/gencoin-world-bus-dryrun-v1`, HEAD observ? `6fb69ec45e1aec31e382eee58510fe691ed27e7f` et HEAD K1 gel? `ecaf6729f1bcdb05bb8896b7c698d1ae90e56de7`. Le snapshot n'atteste que l'ABI des points d'entr?e et leurs signatures, pas le corps canonique du module.
- Candidat courant : `assembly/g1_g2_runtime_v1/periphery/agents/agent_obsidure.py`, SHA-256 `467c6568a7362281a17677757d5b6b73bd2c0948bb5e8d106b064ce27ac0a977`; le fichier est non suivi par Git et n'a aucun blob HEAD dans ce d?p?t.
- Historique local disponible : S13/S14 consignait le candidat sous SHA-256 `eea485bfe7d6a0444ae9a2d2ac5c02140403644a7b4d362b2306c0a729610176`; le checkpoint global S27 consigne `467c6568a7362281a17677757d5b6b73bd2c0948bb5e8d106b064ce27ac0a977`. L'ancien octet source n'est pas pr?sent, donc le delta entre ces deux ?tats ne peut pas ?tre reconstruit.
- R?sultat : le test r?el de portabilit? garde `HASH_DIVERGENT` face au pin `fbf8?`; 15 tests cibl?s passent (2 sous-tests compris). Ce n'est pas une r?gression du test. La divergence du candidat courant ? la r?f?rence canonique est mesur?e; la provenance de ses octets courants et la cause exacte de l'?volution depuis le candidat S13/S14 restent **non ?tablies**.
- Action r?siduelle : obtenir le corps canonique depuis la r?vision Git document?e, comparer en lecture seule, puis qualifier chaque diff?rence. Aucun hash attendu n'a ?t? remplac?; le candidat local reste intact et non promu.
