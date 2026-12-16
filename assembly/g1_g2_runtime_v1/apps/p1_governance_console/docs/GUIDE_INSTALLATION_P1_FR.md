# GUIDE D'INSTALLATION — OBSIDIA P1 COMMAND CENTER V10 (FR)

## 1. Prérequis
- Python 3.11+ (`fastapi`, `uvicorn`, `pydantic`)
- PowerShell 5.1+ (Windows)

## 2. Installation non destructive (Niveau A)
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\INSTALL_P1_CONSOLE.ps1
```

## 3. Démarrage / Vérification / Arrêt
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\START_P1_CONSOLE.ps1
powershell -ExecutionPolicy Bypass -File .\scripts\CHECK_P1_CONSOLE.ps1
powershell -ExecutionPolicy Bypass -File .\scripts\STOP_P1_CONSOLE.ps1
```
URL locale : `http://127.0.0.1:8410`

## 4. Sauvegarde, Restauration & Paquet Autonome
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\BACKUP_P1_CONSOLE.ps1
powershell -ExecutionPolicy Bypass -File .\scripts\RESTORE_P1_CONSOLE.ps1 -BackupFile .\data\backups\...json
powershell -ExecutionPolicy Bypass -File .\scripts\BUILD_PORTABLE_PACKAGE_V10.ps1
```
