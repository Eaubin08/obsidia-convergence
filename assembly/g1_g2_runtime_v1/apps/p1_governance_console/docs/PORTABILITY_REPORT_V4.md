# Rapport de Portabilité PC1 / PC2 (V4)

## Fermeture des dépendances (`GET /api/dependencies/closure`)
- **Total vérifié** : 14 modules natifs (`missing_count = 0` sur PC1).
- **9 dépendances non committées** dans le worktree principal, classées selon les 6 axes V4 :
  - `available_on_remote` : `False` (non committées dans le dépôt distant).
  - `required_for_boot` : `obsidia_governance_cli_v1.py`, `proofs/audit_merkle_readonly_4a1.py`, `sigma/guard.py`, `sigma/contracts.py`.
  - `required_for_capability_only` : `obsidia_ir_l2_v1.py`, `obsidia_translation_composition_v1.py`, `scripts/obsidia_constitutional_jurisdiction_v1.py`, `periphery/company_model_v0.py`, `contracts/ObsidiaKernelLanguageBoundaryV1_1.lean`.
  - `concurrent_campaign_dependent` : les 4 modules Codex IR/Traducteur (`CODEX_IR_TRAD`).

## Procédure de transfert autonome PC2
1. Récupérer `origin/p1-governance-console-v1` dans un worktree dédié (`git worktree add ..\obsidia-p1-console-pc2 origin/p1-governance-console-v1`).
2. Sur PC1, exporter le snapshot isolé sans secrets si les 9 dépendances ne sont pas encore committées : `scripts/EXPORT_DEPENDENCY_SNAPSHOT.ps1`.
3. Sur PC2, démarrer avec `scripts/START_P1_CONSOLE.ps1 -Port 8410` et vérifier avec `scripts/CHECK_P1_CONSOLE.ps1`.
