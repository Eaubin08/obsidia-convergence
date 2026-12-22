# REPRISE V5 — OBSIDIA P1 Command Center

- **Branche dédiée** : `origin/p1-governance-console-v1`
- **Périmètre exclusif** : `assembly/g1_g2_runtime_v1/apps/p1_governance_console/`
- **Démarrage local** :
  ```powershell
  powershell -ExecutionPolicy Bypass -File "assembly/g1_g2_runtime_v1/apps/p1_governance_console/scripts/START_P1_CONSOLE.ps1" -Port 8410
  ```
- **Tests complets (32 tests)** :
  ```powershell
  python -B -m pytest assembly/g1_g2_runtime_v1/apps/p1_governance_console/tests/test_p1_governance_console.py -v
  ```
- **Invariants** : `KX108_ONLY = TRUE`, `FRONTEND_AUTHORITY = NONE`, `NO_CLIENT_REAL_EFFECT = TRUE`, `RELEASE = HOLD`, `BRODY_ACTIVE_RUN_INTERRUPTED = FALSE`, `CODEX_PARALLEL_RUNS_INTERRUPTED = FALSE`.
