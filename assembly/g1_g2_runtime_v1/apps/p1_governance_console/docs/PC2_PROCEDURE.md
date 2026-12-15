# Procédure PC2 — Récupération et Lancement

## 1. Récupérer la branche dédiée sur PC2 (sans écraser les travaux locaux)
```powershell
git fetch origin
git checkout -b p1-console-v1 origin/p1-governance-console-v1
```
*(Si un worktree actif PC2 ne doit pas changer de branche, créer un worktree dédié à part :)*
```powershell
git worktree add ..\obsidia-p1-console-pc2 origin/p1-governance-console-v1
```

## 2. Configurer les répertoires locaux PC2 (optionnel)
Définir `OBSIDIA_P1_CONFIG` ou utiliser l'onglet **Config PC1 / PC2** dans l'interface pour pointer `manifests_dir` et `checkpoints_dir` vers les sorties Brody de PC2.

## 3. Lancer la console sur PC2
```powershell
powershell -ExecutionPolicy Bypass -File "assembly/g1_g2_runtime_v1/apps/p1_governance_console/scripts/START_P1_CONSOLE.ps1" -Port 8410
```

## 4. Importer un manifeste Brody PC2
```powershell
powershell -ExecutionPolicy Bypass -File "assembly/g1_g2_runtime_v1/apps/p1_governance_console/scripts/IMPORT_MISSION_STATE.ps1" -InputPath "C:\chemin\vers\manifeste.json" -Mode brody
```
