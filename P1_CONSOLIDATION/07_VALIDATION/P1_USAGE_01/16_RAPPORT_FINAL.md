# Rapport final — P1-USAGE-01 (Exploitation fonctionnelle transversale)

1. **Ce qui existait déjà** : 22 domaines de capacités natives P1 (`client_service`, `engineering_projects`, `service_store`, `functions_cli`, `backend/api.py`, `desktop_rust` dans `obsidia-ui-r08-build08`), plus `DEPLOYMENT-02` clôturé techniquement.
2. **Ce qui a été réutilisé** : `obsidia_p1_engineering_projects_v1.run_sandbox_tests`, `backend/api.py`, `git` en lecture seule sur les worktrees locaux, et le modèle d'interface UI-R08.
3. **Ce qui a été raccordé** : contrat `/api/p1/usage/*` (`summary`, `projects`, `active-project`, `resources`, `translate`, `handoff`) via `usage_routes.py` dans `backend/api.py`.
4. **Ce qui a réellement été développé** : `obsidia_p1_usage_pilot_v1.py`, `apps/p1_governance_console/backend/usage_routes.py`, et `tests/integration/test_p1_usage01_v1.py` (`4 passed in 2.70s`).
5. **Ce qui fonctionne sur les données réelles** : observation en lecture seule de 6 worktrees réels en `1.107` s, génération de 5 propositions sourcées (dont 532 fichiers non suivis dans `build-repair` et UI-R08 non fusionnée), traduction de 3 besoins réels, et dossier de transmission persistant.
6. **Ce qui reste une démonstration en laboratoire** : l'évaluation de code candidat dans Obsidure (`BESOIN_REEL_03` `ALL_PASS`) et le service client en mode `READ_AND_PROPOSE`.
7. **Ce qui est bloqué** : toute exécution réelle (`KX108_ONLY = TRUE`, `RELEASE = HOLD`), `C26_QUALIFIEE = FALSE`, `C132` sans vérificateur tiers, `World Physique Éducation` et `Universal World Graph` non déclarés dans le worktree P1.
8. **Ce qui nécessite une décision du fondateur** : tri des 532 fichiers non suivis de `build-repair`, fusion de `ui-r08-final-stabilisation`, déclaration éventuelle des dépôts `World Physique Éducation` / `UWG`, et publication de `p1-usage-01`.
9. **Ce que P1 apporte concrètement au travail quotidien** : vision consolidée multi-worktrees en ~1 s, détection factuelle des risques de perte/chevauchement, formalisation structurée des besoins sans perte de contexte, et protection stricte du chantier actif.
10. **Prochaines améliorations utiles** : selon le retour d'usage quotidien, raccorder les vues UI-R08 côté client Rust aux routes `/api/p1/usage/*` et exposer la liste des worktrees dans `GET /api/p1/usage/projects`.
