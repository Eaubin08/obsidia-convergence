# P1-R06B — Exécution effective

Constat au 2026-12-03. Worktree de construction `C:\Users\User\obsidia-convergence-p1-build-repair`, branche `repair/p1-governed-build-convergence`, HEAD `064c3e87192b84cb9d7bea2770ac70c83f8f8882`.

## Constructions réalisées

- Producteur candidat du défi G4P frais raccordé à `founder g4p-prepare`. Il utilise le certificat public G4P existant, un nonce aléatoire et un TTL borné; il ne lit aucune clé privée, ne signe pas et ne certifie ni identité ni autorité. Le défi est dans `assembly/g1_g2_runtime_v1/candidate_artifacts/p1_r06b/g4p/fresh_challenge.json`. `founder g4p-verify` vérifie la réponse et consomme le nonce via le magasin SQLite natif G4Q. Ce stockage local reste candidat, sans résistance au rollback.
- G4Q peut consommer cette preuve fraîche pour satisfaire uniquement le slot de possession G4P. `FounderKeyBinding`, révocation fraîche, émetteur reconnu, registraire et ancrage restent exigés.
- Neuf dossiers candidats générés depuis les neuf contrats atomiques présents. Chaque dossier contient contrat/prédicat, mesure/producteur, périmètre, obligations, preuves, questions au propriétaire de politique et critères de promotion. Aucun n’est inscrit comme règle souveraine.
- Sigma Guard exige C132 même si `rule_measurements` manque. L’omission reste HOLD/refus. Les quatre votes métier demeurent dans `aggregate4`; aucune mesure ne devient vote.
- Capture PRE liée au worktree d’exécution explicitement fourni. Référence propre : `...-pre-execution`, branche `repair/p1-pre-update-20261202`, HEAD de référence et hash de cible concordants. La préparation a écrit uniquement dans le magasin candidat/AppData, sans modifier la cible ni le worktree d’exécution.
- Configuration candidate d’isolation Writer préparée sans service, changement ACL/permissions, activation Writer ni écriture directe. Identité de service et instantané ACL absents.

## Transaction observée

Proposition native Obsidure `rp_16b568b61d9d`, hash `13ce519f3555f60b787a676eab92898ebbd8bb644efccad2af6e6949c1afa220`; patch `9f40faa7185a5731b6ff5b6616bd36e72c1434a4c30f13e9a5dcbec89357f795`; hash pré-cible `3d637ed45a7085452123111021e04dd6160aa73fa103ca367a6f4468df98cd95`. Il s’agit d’un changement d’un test dans le scope déclaré, pas d’une approbation.

Demande `apreq-831bb5766bcd447ba9438bd08c2c6768`, hash `ac108c1d19038ddfb19e2f355df55bab00f34b1c1c218724a54348a1527adbbf`, non signée, `UNSIGNED_AWAITING_HUMAN_REVIEW`, expiration 2026-12-03 11:20:01 UTC. Contexte PRE `pec-481bc00436ead61c419c597f9c895f13`, hash `4bbaa2f9fa3c66a6ee1a70edefa88133e525f9b2dc1fb779c668830118e07ada`, autorité KX108_ONLY, scope et hash cible liés. L’absence d’`approval_id` signifie que le noyau KX108 n’a pas été invoqué; ce n’est pas un verdict HOLD authentifié du noyau. `writer_invoked=false`, `target_mutated=false`, POST non créé.

Sigma a conservé quatre votes et retourné `BUILD_HOLD`, `sovereign_allow=false`; les dossiers sont `CANDIDATE_NOT_QUALIFIED_OR_PROMOTED`. `RULELESS_VOTE_CANNOT_AUTHORIZE` reste protégé. Aucune règle n’a été promue.

## Tests ciblés

Commande :

```powershell
py -3 -m pytest -q tests/integration/test_p1_r06b_candidate_wiring_v1.py tests/integration/test_sigma_guard_independent_attestation_v1.py tests/integration/test_p1_genesis_g4q_convergence_v1.py tests/integration/test_p1_admin_cli_v1.py tests/integration/test_p1_r06_transaction_convergence_v1.py
```

Résultat : **35 passed**. `py_compile` des quatre modules concernés et du Guard : succès.

## Première intervention humaine et blocages externes

Aucune commande native de signature G4P n’a été trouvée; aucune n’est inventée ici. Le défi préparé est à durée limitée. La preuve fraîche exige que la clé G4P existante signe le défi sur une machine distincte du vérificateur PC1; déposer ensuite la réponse signée sur PC1 et lancer depuis `assembly/g1_g2_runtime_v1` :

```powershell
py -3 scripts/obsidia_p1_admin_cli_v1.py founder g4p-verify --challenge candidate_artifacts/p1_r06b/g4p/fresh_challenge.json --response <CHEMIN_DE_LA_REPONSE_SIGNEE> --replay-db <CHEMIN_DU_MAGASIN_SQLITE_G4Q_CANDIDAT>
```

Cette preuve n’est ni certification civile, ni liaison identité–clé, ni mandat. La suite exige un émetteur reconnu, `FounderKeyBinding` G4Q signé avec nonce/audience/certificat exacts, `RevocationSnapshot` fraîche, autorité du registraire et C655/C675/C875 conformément à leurs contrats.

C132 : l’audit natif n’établit pas de critères canoniques/registre de vérificateurs indépendants; PC1–PC2 démontrent seulement `WITNESSED_LAB_ONLY`. Une décision de gouvernance doit fixer identités de confiance, séparation de rôles, champs, durée, révocation, anti-rejeu durable et critères d’acceptation, puis l’autorité indépendante reconnue doit produire l’attestation. SQLite local candidat n’équivaut pas à une protection anti-rollback durable.

Sigma : neuf dossiers en attente de qualification et de décision du propriétaire de politique; C132 reste obligatoire. Writer : isolation OS, permissions effectives, identité de service et preuve indépendante manquent. L’approbation BUILD de la transaction manque et sa demande expire bientôt. Freeze et release restent HOLD.
