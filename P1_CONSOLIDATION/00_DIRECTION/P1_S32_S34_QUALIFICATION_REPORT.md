# P1 — Qualification historique S32 / S34 et runtime consolidé (22/12/2026)

## 1. Runtime S32 historique : reconstitué, empreintes intactes
Les packs S34 (D5/D6/D7) épinglent 56 fichiers par SHA-256. Reconstitution le 22/12 : **56/56 conformes**, à partir de sources existantes uniquement (aucun fichier inventé) : `BEFORE.zip` de la promotion B2H2A du 13/12 (decision_store, guard, protocols), `imports/pc1-k1-v5-runtime`, `imports/k1-zero-vote-guard`, worktree principal et sauvegardes (S16, D10-D12). Outil : `p1 rejeu-s34 --sources …`.

## 2. Rejeu des packs sur le runtime S32 (Windows, sources inchangées)
D5 : pilote 16 · réconciliation 9 · liaison 11 · tickets 12 · historiques conservés 15 — verts. D6 : 16 tests verts + régression D5. D7 : 30 tests verts (15 D6 conservés + 15 nouveaux) + régression D5. Journaux : `05_TRANSACTIONS/D6_D7_CONVERGENCE/REPLAY_20261222/`.
**Les 124 SKIP officiels ne sont pas levés** : le pack lui-même le déclare (« zéro SKIP officiel levé », mapping de nœuds non vérifié). Ces tests sont une qualification de REMPLACEMENT.

## 3. Les 13 fichiers où le candidat diffère du runtime S32
Détail et empreintes : `P1_S32_VS_CONSOLIDATED_13_FILES.json`. Constat : **11 sur 13 sont identiques à la version du 13/12** (promotion B2H2A, 19:02) — l'ordre chronologique est S32 (12/12) → promotion B2H2A (13/12) → candidat. Deux sont identiques à build11 (`audit_merkle_readonly_4a1.py`, `obsidia_windows_acl_scope_v1.py`), un est l'union de consolidation (`obsidia_governed_apply_v0.py` : réservation C2 du 13/12 + WAL G4H de G4O + durcissement du 25/11). Aucune de ces différences n'est une régression : ce sont des garanties plus récentes (authentification K1, réservation C2 partagée, journal d'intention) ; ne pas restaurer la version S32 supprimerait ces garanties.

## 4. Requalification du runtime consolidé : RÉUSSIE (23/12/2026)
Packs dérivés `D6_CONSOLIDATED` / `D7_CONSOLIDATED` (`05_TRANSACTIONS/D6_D7_CONVERGENCE/CONSOLIDATED_QUALIFICATION_20261223/`), manifeste dérivé : 56 empreintes du runtime **du candidat** (les 56 fichiers sont identiques à ceux du commit), manifeste S32 d'origine conservé (`MANIFEST_S32_ORIGINAL.json`), packs S32 d'origine intacts.
**Résultat contre le runtime consolidé** : D7 30/30 ; régression D5 : pilote 16/16, réconciliation 9/9, liaison 11/11, tickets 12/12, historiques conservés 15/15 ; D6 16/16 ; scénarios G4O en monde réel 14/14. Sources du runtime vérifiées inchangées après chaque lanceur. Journaux : `CONSOLIDATED_QUALIFICATION_20261223/logs/`.

**Causes démontrées, chacune corrigée côté données de qualification (aucune modification de KX108, Sigma ou Obsidure, aucun ticket fabriqué, aucun ALLOW imposé) :**
1. `PROPOSAL_CHILD_ID_MISMATCH` : la liaison PRE du 13/12 exige `child_execution_id = "child-" + sha256(action|cible|contenu)[:24]` ; les fixtures S34 construisaient un autre identifiant. → les fixtures utilisent le pont natif `build_child_execution_from_obsidure_proposal` (fonction native qui produit cet identifiant, algorithme non dupliqué).
2. `audit/` du runtime : le registre partagé des nonces et le WAL authentifié y vivent ; clé de laboratoire propre à chaque suite. → dossier créé et vidé avant chaque suite (le lanceur du pack le fait).
3. Magasin de décisions : la copie de laboratoire `post_decision_candidate.py`, dérivée de la version S32, ignorait `pre_c132_evidence` et le POST mesuré. → re-dérivée par fusion à trois voies (base S32, delta de laboratoire, magasin consolidé) ; la qualification du pack alimente les trois paramètres C132 natifs.
4. POST mesuré : le paramètre natif d'hôte `phase_result_dir` n'était pas fourni. → dossier des résultats de test du laboratoire.
5. Écriture physique : le writer consolidé n'utilise plus `os.replace` ; les tests d'injection de panne visent le seam natif K1 `_k1_physical_write_bytes` (déjà utilisé par les tests de reprise du pack), mêmes assertions.
Modifications listées dans `MANIFEST.json` (`_adaptation_fixtures`), avec nouvelles empreintes des fichiers du pack.

## 5. Les 15 tests G4O
Voir `P1_G4O_AND_FAILURE_CLOSURE.md` : G4C fermé ; G4E/G4H/G4I (14) conservés tels quels et requalifiés par 14 tests équivalents en monde réel.

## 6. Dépendance Playwright : levée
Un Chromium compatible est déjà installé (`%LOCALAPPDATA%\ms-playwright\chromium-1255|1259`). L'échec venait de l'isolation de `LOCALAPPDATA` : avec une jonction vers ce dossier (sans copie ni clé), le test passe (1/1). `p1 qualification verifier` crée cette jonction **uniquement** pour le test navigateur : placée dans l'environnement de toute la suite, elle ralentit les tests WSL/ETW qui parcourent `LOCALAPPDATA` (constaté le 23/12).

## 7. Sources manquantes
Le journal de base S32 (SHA-256 06b95919bba5…) est introuvable sous forme de fichier ; la correspondance 124 ↔ lab ne peut donc pas être établie au niveau du nœud (voir `P1_SKIP_QUALIFICATION_MATRIX.json`, 123 scénarios individualisés, 1 écart documenté).
