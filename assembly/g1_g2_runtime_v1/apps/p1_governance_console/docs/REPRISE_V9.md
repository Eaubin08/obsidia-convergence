# REPRISE V9 — OBSIDIA P1 Command Center

- **Branche dédiée** : `origin/p1-governance-console-v1`
- **Périmètre exclusif** : `assembly/g1_g2_runtime_v1/apps/p1_governance_console/`
- **Démarrage local** :
  ```powershell
  powershell -ExecutionPolicy Bypass -File "assembly/g1_g2_runtime_v1/apps/p1_governance_console/scripts/START_P1_CONSOLE.ps1" -Port 8410
  ```
- **Tests (55 tests)** :
  ```powershell
  python -B -m pytest assembly/g1_g2_runtime_v1/apps/p1_governance_console/tests/test_p1_governance_console.py -v
  ```
- **Invariants** : `KX108_ONLY = TRUE`, `FRONTEND_AUTHORITY = NONE`, `CONSTITUTION_MUTATION = FALSE`, `NO_CLIENT_REAL_EFFECT = TRUE`, `RELEASE = HOLD`.
