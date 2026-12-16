# RAPPORT DE PERSISTANCE, PORTABILITÉ & PARCOURS NAVIGATEUR V10

## Persistance (`PERSISTENCE_REPORT_V10`)
- SQLite `ConsoleRegistry` : projets, missions, contrats versionnés, checkpoints, retours, preuves et préférences (`theme`, `last_project_id`, `last_view`, `favorites_json`).
- Sauvegarde / restauration bornée (`/api/v10/backup/export`, `/api/v10/backup/restore`) avec SHA-256, contrôle de schéma v10 et refus d'écrasement non autorisé (`test_61`, `test_62` PASS).

## Portabilité (`PORTABILITY_REPORT_V10`)
- Niveaux acquis : **A** (Console documentaire autonome), **B** (Capacités natives locales PC1), **C** (Ressources supplémentaires selon diagnostic PC2).
- Paquet autonome documentaire généré : `data/packages/OBSIDIA_P1_CONSOLE_DOC_V10.zip` (`SHA256: c551440e77ce1df799c7b6722c47daee76d18f7da84c5ed0ea8e131e6c9f5e25`).
- PC2 : `DIAGNOSE_PC2.ps1` prêt ; compatibilité PC2 non déclarée acquise avant exécution réelle sur PC2.

## Parcours Navigateur (`BROWSER_JOURNEY_REPORT_V10`)
- Exécution Edge headless (`playwright_visual_check.py`) : `PLAYWRIGHT_14_VIEWS_OK: 18 views verified, 0 errors`.
- Captures des 4 univers : `universe_0_dashboard_v10.png`, `universe_A_admin_v10.png`, `universe_B_operations_v10.png`, `universe_C_intelligence_v10.png`, `universe_D_constitution_v10.png`.
- Persistance du thème clair (`theme-light`) vérifiée après rechargement (`page.reload()`).
