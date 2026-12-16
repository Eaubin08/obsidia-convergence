# Fermeture des Dépendances & Stratégie de Synchronisation PC2 (V2)

## 1. Résultat observé de fermeture des dépendances (14 modules natifs)
- **Présents sur PC1** : `14 / 14` (`missing_count = 0`).
- **Commités et propres (`COMMITTED_CLEAN`)** : 5 modules (`obsidia_governance_runtime_v1.py`, `sigma_registry_descriptor_v1.py`, `sigma/aggregation.py`, `apps/obsidia_api/brody_code_state.py`, `reverse_os_interlanguage_canon_v1.json`).
- **Modifiés non commités (`M`)** : 4 modules (`obsidia_governance_cli_v1.py`, `proofs/audit_merkle_readonly_4a1.py`, `sigma/guard.py`, `sigma/contracts.py`).
- **Non suivis (`??`)** : 5 modules (`obsidia_ir_l2_v1.py`, `obsidia_translation_composition_v1.py`, `scripts/obsidia_constitutional_jurisdiction_v1.py`, `periphery/company_model_v0.py`, `contracts/ObsidiaKernelLanguageBoundaryV1_1.lean`).

> **Règle de coactivité** : Ces 9 modules non commités appartiennent aux campagnes P1 / Codex en cours et **ne sont pas commités arbitrairement** dans la branche de la console.

## 2. Stratégie de synchronisation vers PC2
1. **Récupérer la console isolée depuis GitHub** :
   ```powershell
   git fetch origin
   git worktree add ..\obsidia-p1-console-pc2 origin/p1-governance-console-v1
   ```
2. **Compléter les 9 modules natifs non encore commités sur PC2** (sans toucher aux branches Codex) :
   - Soit après clôture et commit officiel des campagnes Codex/P1 sur la branche dédiée.
   - Soit en copiant en lecture seule les 9 fichiers listés ci-dessus dans le worktree `obsidia-p1-console-pc2` via un bundle local vérifié par SHA-256.
   - En l'absence d'un module optionnel (ex: `obsidia_ir_l2_v1.py`), les adaptateurs de la console dégradent proprement vers `NOT_CONNECTED` sans lever d'exception bloquante.
