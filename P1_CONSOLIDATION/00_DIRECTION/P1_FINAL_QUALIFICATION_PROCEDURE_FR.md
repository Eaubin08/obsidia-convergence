# P1 — Procédure unique de qualification finale

Procédure UNIQUE de qualification finale du produit. Elle n'a pas été lancée : elle sera rejouée une seule fois, quand les dernières décisions et préconditions seront réunies.

## 1. Règles
- Aucune campagne n'est relancée à chaque modification documentaire.
- Environnement isolé pour toute suite (LOCALAPPDATA et APPDATA vides, variables OBSIDIA_* retirées).
- Une seule copie de 2 Go à la fois ; vérifier l'espace disque avant ; supprimer ensuite.
- Ne jamais lancer K1 à la place du Fondateur ; ne jamais lire sa clé.
- Un résultat non reproduit est consigné tel quel, jamais arrondi ; aucun échec n'est transformé en SKIP.
- Aucun push, aucune promotion automatique.
- Chemins absolus pour toutes les commandes des zones natives (admin, gouvernance…).

## 2. Isolation de l'environnement (PowerShell, à exécuter dans la session de qualification)

```powershell
$base = Join-Path $env:TEMP "p1_qualif_vide"; New-Item -ItemType Directory -Force "$base\local","$base\app" | Out-Null; $env:LOCALAPPDATA = "$base\local"; $env:APPDATA = "$base\app"; $env:PYTHONUTF8 = "1"; $env:PYTHONDONTWRITEBYTECODE = "1"; Get-ChildItem Env: | Where-Object { $_.Name -like "OBSIDIA_*" } | ForEach-Object { Remove-Item "Env:$($_.Name)" }
```

## 3. Contrôle des empreintes (Q1)

```powershell
python -c "import json,hashlib,pathlib;d=pathlib.Path('P1_CONSOLIDATION/00_DIRECTION');m=json.loads((d/'SHA256_MANIFEST.json').read_text(encoding='utf-8'));bad=[f for f,h in m['fichiers'].items() if hashlib.sha256((d/f).read_bytes()).hexdigest()!=h];print('écarts :',bad)"
```
(Le manifeste ne contient pas l'empreinte de lui-même ; la liste affichée doit être vide.)

## 4. Étapes

| # | Objet | Quand | Acteur | Effet |
|---|---|---|---|---|
| Q0 | État, décisions et préconditions | toujours, en premier | opérateur | LECTURE |
| Q1 | Intégrité du dépôt et du lot canonique | toujours | opérateur | LECTURE |
| Q2 | Suites ciblées P1 (rapides) | après toute modification | opérateur | écrit dans des dossiers temporaires |
| Q3 | Qualification S34/S35 et monde réel G4O sur le runtime consolidé | à chaque fois que le noyau ou le runtime consolidé change, et avant toute promotion finale | opérateur | copie jetable ; rapports dans le dossier demandé |
| Q4 | Suite native complète (profil A) | une seule fois, une fois les décisions réunies | opérateur | dossiers temporaires ; ~2 Go à prévoir ; espace disque à vérifier avant |
| Q5 | Profils B (navigateur) et C (WSL) | avec Q4 | opérateur | navigateur local ; WSL |
| Q6 | Parcours, critères et SKIP (lectures) | avec Q4 | opérateur | LECTURE |
| Q7 | Garanties résiduelles (16 tests) : pont conservé | avec Q4 | opérateur | dossiers temporaires |
| Q8 | Serveur local et routes | avant le raccordement de l'interface | opérateur | processus local temporaire |
| Q9 | Démonstration complète | en dernier, une seule fois | opérateur | copie jetable (~2 Go) |
| Q10 | Qualification fondatrice K1 | à votre initiative seulement | FONDATEUR SEUL | lit votre clé en mémoire seulement ; l'assistant ne la lance JAMAIS |
| Q11 | Clôture : reçu, manifeste, sauvegarde | après Q0 à Q9 | opérateur puis Fondateur | écriture dans le dépôt local ; promotion dans main par le Fondateur seul |

### Q0 — État, décisions et préconditions

- **Commande** : `python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py fonctions reste ; python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py fonctions fondateur k1-etat`
- **Attendu** : liste des décisions restantes ; K1 : qualification réussie affichée avec sa provenance
- **Arrêt si** : incohérence avec le reçu canonique P1_FINAL_RECEIPT.json

### Q1 — Intégrité du dépôt et du lot canonique

- **Commande** : `git -C <dépôt> rev-parse HEAD ; git -C <dépôt> status --short ; vérification des empreintes de P1_CONSOLIDATION\00_DIRECTION\SHA256_MANIFEST.json (voir §3)`
- **Attendu** : HEAD = la référence de clôture annoncée ; aucun fichier suivi modifié ; empreintes conformes
- **Arrêt si** : écart d'empreinte ou fichier modifié : HOLD, conserver l'état

### Q2 — Suites ciblées P1 (rapides)

- **Commande** : `python -m pytest -q -p no:cacheprovider apps/p1_governance_console/tests/test_p1_unified_cli.py apps/p1_governance_console/tests/test_p1_capacites_cli.py tests/integration/test_p1_functions_cli_v1.py tests/integration/test_p1_engineering_projects_v1.py tests/integration/test_p1_binder_current_contract_v1.py (depuis assembly\g1_g2_runtime_v1, environnement isolé)`
- **Attendu** : tous verts (62 le 24/12 avant ajouts de cette passe : le nombre ne doit pas baisser)
- **Arrêt si** : un seul échec : stopper et analyser

### Q3 — Qualification S34/S35 et monde réel G4O sur le runtime consolidé

- **Commande** : `python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py rejeu-consolide --suites d7,d6,g4o,s35 --conserver-rapports <DOSSIER_NEUF>`
- **Attendu** : D7 30/30 · D5 63 · D6 16/16 · G4O monde réel 17/17 · S35-A 223/223 · 56 empreintes du runtime conformes
- **Arrêt si** : tout écart

### Q4 — Suite native complète (profil A)

- **Commande** : `python -m pytest tests -p no:cacheprovider (depuis assembly\g1_g2_runtime_v1, environnement isolé, dépôt Git de laboratoire présent)`
- **Attendu** : référence du 23/12 (5bc83d9) : 1573 réussis, 124 SKIP, 18 échecs = 16 historiques conservés (P1_GUARANTEE_BRIDGE_16_V1.json) + 1 test K1 (clé absente par conception en isolation) + 1 Playwright (instable sous isolation : rejouer en profil B) ; depuis, des tests ont été ajoutés : le nombre de réussis ne doit pas baisser et les échecs doivent rester exactement ceux-là
- **Arrêt si** : tout échec supplémentaire ; un identifiant historique disparu

### Q5 — Profils B (navigateur) et C (WSL)

- **Commande** : `python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py qualification verifier C25 (profil B : le seul test de navigateur est rattaché à C25 ; la CLI crée elle-même la jonction vers le Chromium installé) ; pytest tests/integration/test_ir_native_formation_laws_v1.py -k wsl_gtk4_atspi (profil C)`
- **Attendu** : Playwright 1/1 ; WSL 1/1 (30/30 tests WSL isolés au dernier passage)
- **Arrêt si** : échec persistant après rejeu

### Q6 — Parcours, critères et SKIP (lectures)

- **Commande** : `python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py fonctions parcours ; … fonctions criteres ; … fonctions skips`
- **Attendu** : 15 parcours conformes, 0 écart ; 150 critères (115 démontrés, 35 non applicables justifiés, 0 non démontré) ; 124 SKIP classés (aucun levé)
- **Arrêt si** : un parcours non conforme ou un critère non démontré

### Q7 — Garanties résiduelles (16 tests) : pont conservé

- **Commande** : `python -m pytest -q -p no:cacheprovider tests/integration/test_kx108_g4e_post_mutation_exception_stdlib_v1.py tests/integration/test_c2_write_intent_g4h_prewrite_stdlib_v1.py tests/integration/test_c2_wal_outcome_g4i_stdlib_v1.py tests/integration/test_r12_r8_apply_patch_binder_stdlib_v1.py tests/integration/test_obsidure_r12_r8_canonical_stdlib_v1.py`
- **Attendu** : exactement 16 échecs identiques à la liste du pont (jamais plus, jamais moins sans analyse) ; équivalents réels verts (Q3)
- **Arrêt si** : un 17e échec, ou un des 16 qui passe sans explication

### Q8 — Serveur local et routes

- **Commande** : `démarrer le serveur sur 127.0.0.1 (voir dossier de transmission §4) ; sonder SEULEMENT les routes GET sans paramètre et hors connecteurs ; arrêter le serveur`
- **Attendu** : 222 routes enregistrées ; 80 GET accessibles ; 5 réponses 4xx connues (3 paramètres manquants, /product et /product/ absents) ; aucune route d'écriture appelée
- **Arrêt si** : une route GET accessible devient 5xx ; une route de plus ou de moins

### Q9 — Démonstration complète

- **Commande** : `python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py demo --pause (Entrée = suite, q = arrêt)`
- **Attendu** : 66 étapes ; 58 sans refus, 7 refus légitimes, 1 non démontrée ; 54 exécutées, 11 consultées
- **Arrêt si** : blocage, étape manquante ou refus nouveau

### Q10 — Qualification fondatrice K1

- **Commande** : `python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py fonctions fondateur k1-rejouer --confirmer`
- **Attendu** : 1 passed ; « Qualification K1 du Fondateur : RÉUSSIE »
- **Arrêt si** : —

### Q11 — Clôture : reçu, manifeste, sauvegarde

- **Commande** : `mise à jour de P1_FINAL_RECEIPT.json et SHA256_MANIFEST.json ; tag local ; bundle dans ObsidiaP1Backups (nouveau nom, jamais de suppression)`
- **Attendu** : reçu signé des résultats réels, écarts consignés tels quels
- **Arrêt si** : résultat non reproduit : le consigner, ne pas l'arrondir

## 5. Rejeux à faire SEULEMENT quand la condition est réunie

| Condition | À rejouer | Tant que non réunie |
|---|---|---|
| décision C26 prise et témoin en service | `ancrage fraicheur` avec une déclaration réelle du témoin choisi ; scénarios de restauration du dossier P1_C26_PORTABILITY ; consigner l'indépendance observée | ANTI_ROLLBACK_NOT_PROVEN conservé |
| émetteur civil reconnu et liaison identité-clé signée fournis | `admin founder g4q-verify` / `g4q-admit` selon la procédure unique des actes humains (pas avant) | G4Q = HOLD ; aucune identité civile affirmée |
| attestation C132 indépendante d'un vérificateur reconnu | parcours PRE ALLOW authentiques (les 124 SKIP natifs restent des SKIP tant qu'elle n'existe pas : jamais « levés » sans elle) | PRE sans mesures C132 = HOLD |
| PRE ALLOW authentique obtenu | qualification Windows C2 de bout en bout, concurrence, interruption/reprise (hors périmètre de cette procédure : à définir avec le noyau) | HOLD/QUARANTINE ne prouvent pas un rollback réussi |
| mécanisme de confinement complet choisi (décision H9) | Q2 (tests de candidats) et rejeu de la sonde de non-persistance sous le nouveau mécanisme | aucun candidat arbitraire n'est exécuté |
| acte R8 de ratification existant | aucune campagne : enregistrer l'acte et mettre à jour les états ; ne rien activer | CONSTITUTION_RATIFIED = FALSE |

## 6. Ordre recommandé

Q0, Q1, Q2, Q3, Q4+Q5+Q6+Q7 (une seule session isolée), Q8, Q9, puis Q10 par vous, puis Q11. Rien n'est lancé tant que les décisions utiles ne sont pas prises ; un rejeu partiel n'est jamais présenté comme une qualification finale.
