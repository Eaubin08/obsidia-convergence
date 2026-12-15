# Installation — OBSIDIA P1 Universal Governance Console V1

## Prérequis
- Python 3.11+ (testé sur Python 3.13.3) avec `fastapi`, `uvicorn`, `pydantic`, `pytest`.
- PowerShell 5.1+ (Windows) ou `pwsh`.
- Aucune connexion cloud payante requise.

## Démarrage rapide (PC1 / PC2)
```powershell
powershell -ExecutionPolicy Bypass -File "assembly/g1_g2_runtime_v1/apps/p1_governance_console/scripts/START_P1_CONSOLE.ps1"
```
Ouvrir ensuite `http://127.0.0.1:8410` dans un navigateur local.

## Vérification et arrêt
```powershell
powershell -ExecutionPolicy Bypass -File "assembly/g1_g2_runtime_v1/apps/p1_governance_console/scripts/CHECK_P1_CONSOLE.ps1"
powershell -ExecutionPolicy Bypass -File "assembly/g1_g2_runtime_v1/apps/p1_governance_console/scripts/STOP_P1_CONSOLE.ps1"
```

## Configuration portable
Copier `config/console_config.example.json` vers `data/console_config.local.json` (ou définir `OBSIDIA_P1_CONFIG`) pour personnaliser `sources_dir`, `manifests_dir`, `checkpoints_dir`, `database_path`, `external_api_url` et `allowed_dirs` sans chemin utilisateur codé en dur.
