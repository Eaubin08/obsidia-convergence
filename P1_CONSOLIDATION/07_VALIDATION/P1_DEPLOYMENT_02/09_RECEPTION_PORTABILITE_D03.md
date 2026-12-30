# Réception de portabilité D03 (fixe) — Clôture technique

**Statut D03** : **`PORTABILITE_EPROUVEE_AVEC_LIMITATION_CONFINEMENT`**

- **Installation sur `DESKTOP-SDOG0EL` (`C:\Users\Aubin\P1_DEPLOYMENT_01_RUNTIME`)** : archive `P1_runtime_b54acc7.zip` (`0245c444db97816fd37455ea6d450baf169cb1875724f4c56cb314187caa3ae8`, `2 764` fichiers, version `p1-b54acc7b2872`) installée et vérifiée **`CONFORME`**.
- **Validation isolée sur le portable** : `15/15 PASS` (`28.45s`, sans accès au dépôt principal).
- **Bilan cumulatif sur `DESKTOP-SDOG0EL` (exécutions distinctes conservées séparément)** :
  - **13/15 PASS cumulés** (11 essais hors TLS/WSL après ajout de `BUILD05_DEMO_INPUT.json` + **2/2 PASS TLS** dans `P1_D03_TLS_FINAL_20261230_011425.zip` : `test_hors_de_ce_poste_le_chiffrement_est_exige` et `test_liaison_chiffree_reelle_sur_la_boucle_locale`, `2 passed in 3.03s`, `PYTEST_EXIT_CODE=0`, Python `3.14.4`, Pytest `9.2.0`, PyYAML `6.0.5`).
  - **2 FAIL légitimes liés au confinement WSL indisponible** (`WSL_SYSTEMCTL_DISPONIBLE = FALSE`) : `test_candidat_inconnu_refuse_sur_non_separee` et `test_limite_taches_cgroup_est_eprouvee_avec_charge_faible` (refus natif `REFUSED_NO_CONFINEMENT` conservé sans contournement).
  - **0 erreur de dépendances restante, 0 erreur de collecte restante**.
- **Dépendances Python du kit (actualisées)** : `pytest`, `cryptography`, `jsonschema`, `fastapi`, `uvicorn`, `pydantic`, `httpx`, `websockets`, `mcp`, **`PyYAML`** (`PyYAML==6.0.5` vérifié sur `DESKTOP-SDOG0EL`, liste complète conservée dans `PREUVES/TLS_FINAL_DESKTOP_SDOG0EL/dependances.txt`).
- **Archives physiques successives conservées** :
  1. `P1_D03_RETOUR_FIXE_20261230_005546.zip` (SHA-256 `6a5770dbe8b8a7871c5fd4aaff416c75a02939edfe9d9fb870723b577cd7b3cd`) : runtime `CONFORME`, incident WSL `CreateProcessCommon:881`.
  2. `P1_D03_RETOUR_FIXE_20261230_010417.zip` (SHA-256 `9c37c622b761648f6e93756e41ea28dd0ca9c5c361385ec348d09abfcb3e7b19`) : 15 collectés, 11 `ERROR` (`BUILD05_DEMO_INPUT.json`), 2 `FAIL` (`mcp`), 2 `FAIL` (`REFUSED_NO_CONFINEMENT`).
  3. `P1_D03_TLS_FINAL_20261230_011425.zip` (SHA-256 `70051b95aa42e01b7195822932f09bf70de9c45eba49fbc271faabf4b561d4fd`) : `2 passed in 3.03s`, `PYTEST_EXIT_CODE=0`, preuves extraites dans `PREUVES/TLS_FINAL_DESKTOP_SDOG0EL/`.
