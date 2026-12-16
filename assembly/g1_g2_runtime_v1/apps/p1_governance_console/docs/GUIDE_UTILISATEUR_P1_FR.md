# Guide Utilisateur — OBSIDIA P1 Command Center V7

## Les trois univers du poste de travail
1. **Univers A — Administration** : Consultation en lecture seule des organisations, acteurs, responsabilités, autorisations et preuves (`BUILD01` à `BUILD06`), contrats et contraintes, et journal des preuves.
2. **Univers B — Opérationnel** : Gestion des projets, missions, workflows, agents/moteurs, outils/skills, exécutions et retours, checkpoints et reprises, passerelle documentaire des terminaux et suivi multicampagnes.
3. **Univers C — Intelligence & Ingénierie** : Atelier de réunification gouvernée, matrice de conservation à 7 états, explorateur de patrimoine, ressources PC1/PC2 et intelligence structurelle `BUILD08`.

## Démarrage et arrêt
```powershell
powershell -ExecutionPolicy Bypass -File "assembly/g1_g2_runtime_v1/apps/p1_governance_console/scripts/START_P1_CONSOLE.ps1" -Port 8410
powershell -ExecutionPolicy Bypass -File "assembly/g1_g2_runtime_v1/apps/p1_governance_console/scripts/STOP_P1_CONSOLE.ps1"
```
Ouvrir `http://127.0.0.1:8410` dans le navigateur local.
