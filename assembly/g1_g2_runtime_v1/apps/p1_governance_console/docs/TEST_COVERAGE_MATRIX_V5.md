# Matrice de Couverture des Tests & Rapport Visuel (V5)

- **Tests V4 rejoués** : 24/24 PASS (`test_01` à `test_24`).
- **Nouveaux tests V5** : 8/8 PASS (`test_25` à `test_32`), total **32 PASS, 0 FAIL, 0 SKIP** (`16.92s`).
- **Couverture V5** :
  - `test_25` : Persistance multiprojets après redémarrage + séparation stricte des données (`PROJ-A` / `PROJ-B`).
  - `test_26` : Import de source, intégrité SHA-256, refus chemin hors périmètre (`REFUSED_OUT_OF_SCOPE`), refus archive ZipSlip (`REFUSED_DANGEROUS_ARCHIVE`).
  - `test_27` : Exploration volumineuse 150 000 entrées synthétiques, recherche et pagination.
  - `test_28` : Validation graphe workflow candidat (détection cycle `UNAUTHORIZED_CYCLE` et référence manquante `MISSING_REFERENCE`).
  - `test_29` : Passerelle terminaux (préparation, export TXT/JSON, import retour, détection omissions).
  - `test_30` : Ressources locales (`Python` connecté, `MCP` `NOT_CONNECTED`) et convergence `BUILD07` (`NATIVE_BUILD07_PENDING`).
  - `test_31` : 4 campagnes simultanées isolées sans contamination croisée.
  - `test_32` : Transfert portable entre 2 bases SQLite distinctes + détection de conflits sans écrasement.
- **Contrôle visuel Playwright (Edge headless)** : `17 views verified, 0 errors`, création de projet, création de mission, export d'instruction, import/vérification de retour testés en direct ; captures dans `docs/screenshots/`.
