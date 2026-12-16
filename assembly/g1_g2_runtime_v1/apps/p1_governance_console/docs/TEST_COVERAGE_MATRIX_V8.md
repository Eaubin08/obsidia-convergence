# Matrice de Couverture & Régression (V8)

- **Tests historiques V7 rejoués** : `43 / 43 PASS`.
- **Nouveaux tests V8 + Univers Constitutionnel** : `6 / 6 PASS` (`test_44` à `test_49`), total **49 PASS, 0 FAIL, 0 SKIP** (`55.25s`).
- **Couverture V8** :
  - `test_44` : Matrice des 7 blocages (`C132`, `PRE`, `EAH`, `Binding`, `POST`, `Tech`, `Validation`), `reduced_to_eah_only = false`.
  - `test_45` : Registre opérationnel des 12 exécutants (Python, PowerShell, Obsidia Natif, Ollama, Qwen non qualifié, Hermes, AGY, Codex, Claude, MCP, Obsidure, Ragnarok) + routage candidat gratuit local.
  - `test_46` : Centre de commandes gouverné (refus shell arbitraire, `CLIENT_WRITE` interdit, `INSPECT` vérifié, `auto_executed = false`).
  - `test_47` : Détection réelle de `BUILD09` (`BUILD09_FOUND` sur worktree local) + `obsidure_reconstructed = false`, `patches_applied = false`.
  - `test_48` : Univers constitutionnel intégral (`105 / 105` entrées verbatim, `manifest_verified = true`, `constitution_mutation_allowed = false`).
  - `test_49` : Recherche et détail (`ART-55_septies`), cartographie OS0–OS4, non-neutralisation par les organisations.
