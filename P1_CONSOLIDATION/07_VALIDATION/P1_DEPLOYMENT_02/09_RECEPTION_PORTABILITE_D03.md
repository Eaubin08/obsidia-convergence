# Réception de portabilité D03 (fixe)

- **État sur le fixe (`C:\Users\Aubin\P1_DEPLOYMENT_01_RUNTIME`)** : archive `P1_runtime_b54acc7.zip` (`0245c444db97816fd37455ea6d450baf169cb1875724f4c56cb314187caa3ae8`, `2 764` fichiers, version `p1-b54acc7b2872`) installée et vérifiée **`CONFORME`**.
- **Retours physiques conservés** :
  1. `P1_D03_RETOUR_FIXE_20261230_005546.zip` (SHA-256 `6a5770dbe8b8a7871c5fd4aaff416c75a02939edfe9d9fb870723b577cd7b3cd`) : runtime `CONFORME` avant/après, maintenance isolée intègre, incident lanceur WSL (`CreateProcessCommon:881`).
  2. `P1_D03_RETOUR_FIXE_20261230_010417.zip` (SHA-256 `9c37c622b761648f6e93756e41ea28dd0ca9c5c361385ec348d09abfcb3e7b19`) : 15 collectés, 11 `ERROR` (`BUILD05_DEMO_INPUT.json` absent), 2 `FAIL` (`No module named 'mcp'`), 2 `FAIL` légitimes (`REFUSED_NO_CONFINEMENT` car `WSL_SYSTEMCTL_DISPONIBLE=FALSE`).
- **Complément préparé (`Downloads\P1_D03_COMPLEMENT_QUALIFICATION_FIXE.zip`)** : inclut `BUILD05_DEMO_INPUT.json` authentique (`f2df9728...`), l'installateur `.venv` isolé (`mcp` + dépendances Python 3.14.4), le lanceur `10_REJEU_PORTABILITE_FIXE.ps1` et la validation locale isolée (`15 passed in 28.45s`).
- **Statut** : `REJEU_NON_EXECUTE` (en attente d'exécution du complément sur `DESKTOP-SDOG0EL`).
