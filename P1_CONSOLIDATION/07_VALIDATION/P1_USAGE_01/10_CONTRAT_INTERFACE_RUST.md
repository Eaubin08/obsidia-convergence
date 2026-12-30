# Contrat d'interface Rust UI-R08 (LOT U07)

- **État audité** : Le client Rust Tauri (`desktop_rust/desktop/src/main.rs`) se trouve dans `C:\Users\User\obsidia-ui-r08-build08` (branche `ui-r08-final-stabilisation`, `8b6c358`, propre) et sert la console locale sur `http://127.0.0.1:<port>/product/#acces=<key>` sans aucune capability Tauri ni autorité souveraine (`FRONTEND_AUTHORITY = NONE`).
- **Raccordement ajouté dans `backend/api.py` (`usage_routes.py`)** :
  - `GET /api/p1/usage/summary` (accueil, chantier actif, compteurs, invariants)
  - `GET /api/p1/usage/projects` (projets et chantier actif)
  - `POST /api/p1/usage/active-project` (exige `explicit_founder_action: true`, sinon HTTP 403)
  - `GET /api/p1/usage/resources` (`RESOURCE_ALLOCATION_AUTHORITY = NONE`, consultatif)
  - `POST /api/p1/usage/translate` (chaîne traducteur `READ_AND_PROPOSE`)
  - `POST /api/p1/usage/handoff` (préparation de dossier de transmission, `envoi_automatique: false`)
- **Protection** : `obsidia-ui-r08-build08` n'a pas été modifié ni écrasé ; le contrat est prêt côté backend P1.
