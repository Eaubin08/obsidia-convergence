# Raccordement BRODY — Réunification Sens / Cognition / Linguistique

## Principes de coactivité PC1 / PC2
- La campagne PowerShell active sur **PC2** n'est jamais interrompue, modifiée ou déplacée.
- Aucune réunification Brody n'est lancée depuis **PC1**.
- Les chiffres communiqués par le fondateur (117 000 occurrences, 25 000 regroupements, 65 000 symboles AST, etc.) sont affichés avec le statut explicite `INDICATIVE_UNCONSOLIDATED`.

## Import progressif des manifestes PC2
Formats supportés en lecture seule (aucune suppression, aucune fusion automatique) :
- `.json`
- `.jsonl`
- `.csv`
- `.db` / `.sqlite` / `.sqlite3` (ouvert avec `mode=ro`)
- `.log` / `.txt` / `.ps1` (tail des checkpoints PowerShell)

Commande PowerShell d'import :
```powershell
powershell -ExecutionPolicy Bypass -File "assembly/g1_g2_runtime_v1/apps/p1_governance_console/scripts/IMPORT_MISSION_STATE.ps1" -InputPath "<chemin_manifeste>" -Mode brody
```
