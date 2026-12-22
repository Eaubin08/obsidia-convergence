# P1 — Qualification historique S32 / S34 et runtime consolidé (22/12/2026)

## 1. Runtime S32 historique : reconstitué, empreintes intactes
Les packs S34 (D5/D6/D7) épinglent 56 fichiers par SHA-256. Reconstitution le 22/12 : **56/56 conformes**, à partir de sources existantes uniquement (aucun fichier inventé) : `BEFORE.zip` de la promotion B2H2A du 13/12 (decision_store, guard, protocols), `imports/pc1-k1-v5-runtime`, `imports/k1-zero-vote-guard`, worktree principal et sauvegardes (S16, D10-D12). Outil : `p1 rejeu-s34 --sources …`.

## 2. Rejeu des packs sur le runtime S32 (Windows, sources inchangées)
D5 : pilote 16 · réconciliation 9 · liaison 11 · tickets 12 · historiques conservés 15 — verts. D6 : 16 tests verts + régression D5. D7 : 30 tests verts (15 D6 conservés + 15 nouveaux) + régression D5. Journaux : `05_TRANSACTIONS/D6_D7_CONVERGENCE/REPLAY_20261222/`.
**Les 124 SKIP officiels ne sont pas levés** : le pack lui-même le déclare (« zéro SKIP officiel levé », mapping de nœuds non vérifié). Ces tests sont une qualification de REMPLACEMENT.

## 3. Les 13 fichiers où le candidat diffère du runtime S32
Détail et empreintes : `P1_S32_VS_CONSOLIDATED_13_FILES.json`. Constat : **11 sur 13 sont identiques à la version du 13/12** (promotion B2H2A, 19:02) — l'ordre chronologique est S32 (12/12) → promotion B2H2A (13/12) → candidat. Deux sont identiques à build11 (`audit_merkle_readonly_4a1.py`, `obsidia_windows_acl_scope_v1.py`), un est l'union de consolidation (`obsidia_governed_apply_v0.py` : réservation C2 du 13/12 + WAL G4H de G4O + durcissement du 25/11). Aucune de ces différences n'est une régression : ce sont des garanties plus récentes (authentification K1, réservation C2 partagée, journal d'intention) ; ne pas restaurer la version S32 supprimerait ces garanties.

## 4. Requalification du runtime consolidé (tentée)
Pack dérivé `D6/D7_CONSOLIDATED` : manifeste d'empreintes du runtime remplacé par celui du candidat (13/56 empreintes), original conservé (`MANIFEST_S32_ORIGINAL.json`), contrôle d'empreintes intact. Résultat D7 + régression D5 : liaison 11/11, tickets 12/12 ; pilote 6/16, réconciliation 0/9, historiques conservés 11/15, D7 21/30. Cause démontrée par instrumentation d'une copie de diagnostic : `SOVEREIGN_TICKET_PRE_ACTION_BINDING:PROPOSAL_CHILD_ID_MISMATCH` dans `_reserve_c2_shared_pre` → `issue_sovereign_ticket_from_decision_record`. La liaison K1 du 13/12 exige `child_execution_id == "child-" + sha256(action_id | cible | hash du contenu)[:24]` ; les fixtures S34 (`c2_world.py`, `k1_world.py`) construisent un autre identifiant d'enfant (S32 ne l'exigeait pas). Deux préconditions d'environnement ont aussi été établies : le répertoire `audit/` du runtime (registre partagé des nonces) doit exister (« CAPABILITY_DIRECTORY_REDIRECTED_OR_MISSING » sinon).
**Adaptation possible dans le cadre du contrat historique** : faire construire par les fixtures le PRE avec l'identifiant d'enfant canonique (aucun ticket fabriqué : l'émission reste faite par la fonction souveraine native avec la clé de laboratoire du pack). Non réalisée à ce stade — elle modifie les fixtures du pack et exige de recalculer l'enveloppe, les empreintes de preuve et les hash du manifeste dérivé.

## 5. Conséquence pour les 15 tests G4O en échec
Même racine : le chemin d'écriture du 13/12 exige un PRE canonique lié à l'action ; les tests G4O (19/11) utilisent des fiches PRE synthétiques. Les garanties G4E/G4H/G4I/G4C sont dans le code ; leurs tests ne sont rejouables qu'avec des fixtures canoniques (même adaptation).

## 6. Dépendance Playwright : levée
Un Chromium compatible est déjà installé (`%LOCALAPPDATA%\ms-playwright\chromium-1255|1259`). L'échec venait de l'isolation de `LOCALAPPDATA` : avec une jonction vers ce dossier (sans copie ni clé), le test passe (1/1). `p1 qualification verifier` crée désormais cette jonction.

## 7. Sources manquantes
Le journal de base S32 (SHA-256 06b95919bba5…) est introuvable sous forme de fichier ; la correspondance 124 ↔ lab ne peut donc pas être établie au niveau du nœud (voir `P1_SKIP_QUALIFICATION_MATRIX.json`, 123 scénarios individualisés, 1 écart documenté).
