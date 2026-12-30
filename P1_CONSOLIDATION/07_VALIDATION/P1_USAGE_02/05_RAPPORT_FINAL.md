# Rapport final — P1-USAGE-02 (Intégration native et exploitation effective)

1. **Organes natifs effectivement mobilisés** : `obsidia_udip_contract_v1` (`PACK_E01_OBSIDIA`), `obsidia_udip_composition_v1`, `obsidia_product_structural_optimization_v1`, `obsidia_p1_client_service_v1.Service`, `obsidia_p1_engineering_projects_v1`.
2. **Fonctions réellement appelées** : `translate_udip_operation`, `compose_constraints`, `analyze_structure`, `Service.appeler` (`mission.creer`, `preuves.journal`), `observer_chantier_git`, `PiloteUsage.changer_chantier_actif`, `PiloteUsage.declarer_chantier`, `PiloteUsage.preparer_dossier_transmission`.
3. **Nouveaux raccordements** :
   - [usage_routes.py](file:///C:/Users/User/OBSIDIA_CONSOLIDATION_P1_TMP/assembly/g1_g2_runtime_v1/apps/p1_governance_console/backend/usage_routes.py) exposé dans `backend/api.py` (`GET /usage`, `GET/POST /api/p1/usage/projects`, `GET /api/p1/usage/summary`, `POST /api/p1/usage/active-project`, `GET /api/p1/usage/resources`, `POST /api/p1/usage/translate`, `POST /api/p1/usage/optimize`, `POST /api/p1/usage/handoff`).
   - [usage_cockpit.html](file:///C:/Users/User/OBSIDIA_CONSOLIDATION_P1_TMP/assembly/g1_g2_runtime_v1/apps/p1_governance_console/reference/usage_cockpit.html) et [cartographie.json](file:///C:/Users/User/OBSIDIA_CONSOLIDATION_P1_TMP/assembly/g1_g2_runtime_v1/apps/p1_governance_console/reference/cartographie.json) (copie de UI-R08 `obsidia-ui-r08-build08`).
   - [LANCER_INSTANCE_USAGE_02.ps1](file:///C:/Users/User/OBSIDIA_CONSOLIDATION_P1_TMP/P1_CONSOLIDATION/07_VALIDATION/P1_USAGE_02/LANCER_INSTANCE_USAGE_02.ps1) (testé en isolé : `pid 6468`, HTTP 200 sur `/usage`).
4. **Duplications éliminées** : `usage_state.json` cantonné au seul rôle de présentation et registre déclaratif UI ; la vérité métier des missions reste exclusivement dans `Service` / SQLite (`p1c_journal`, `p1c_objets`).
5. **Tests ciblés** : [test_p1_usage02_v1.py](file:///C:/Users/User/OBSIDIA_CONSOLIDATION_P1_TMP/assembly/g1_g2_runtime_v1/tests/integration/test_p1_usage02_v1.py) -> **`4 passed in 4.05s`**.
6. **Limites** : `explicit_founder_action` est un garde-fou d'intention UI (non une authentification cryptographique) ; `KX108_ONLY = TRUE`, `FRONTEND_AUTHORITY = NONE`, `RESOURCE_ALLOCATION_AUTHORITY = NONE`, `RELEASE = HOLD`, `VOIE_B = HOLD`, `ECOM = HOLD`.
7. **Procédure de lancement** :
```powershell
powershell -ExecutionPolicy Bypass -File P1_CONSOLIDATION/07_VALIDATION/P1_USAGE_02/LANCER_INSTANCE_USAGE_02.ps1
```
8. **Publication GitHub (Fondateur seul)** :
```powershell
git push origin refs/heads/p1-usage-02:refs/heads/p1-usage-02
```
