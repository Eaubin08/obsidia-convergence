# Rapport de Validation — OBSIDIA P1 Universal Governance Console V1

Exécution vérifiée sur PC1 (Windows, Python 3.13.3, PowerShell 5.1) :

- **Tests intégrés pytest** : `11 passed in 1.56s` (`tests/test_p1_governance_console.py`).
- **Scripts PowerShell** : `START_P1_CONSOLE.ps1`, `CHECK_P1_CONSOLE.ps1`, `IMPORT_MISSION_STATE.ps1`, `EXPORT_P1_CONSOLE_STATE.ps1`, `STOP_P1_CONSOLE.ps1` exécutés avec succès (`exit code 0`).
- **Invariants vérifiés** :
  - `KX108_AUTHORITY = UNCHANGED`
  - `KX108_ONLY = TRUE`
  - `BRODY_ACTIVE_RUN_INTERRUPTED = FALSE`
  - `CODEX_PARALLEL_RUNS_INTERRUPTED = FALSE`
  - `UNAUTHORIZED_SOURCE_DELETION = FALSE`
  - `RELEASE = HOLD`
