# RAPPORT FINAL — P1-USAGE-03

## 1. Synthèse

La passe **P1-USAGE-03** (`U19` à `U30`) sur la branche isolée `p1-usage-03` a réuni les organes natifs de P1 dans `assembly/g1_g2_runtime_v1/obsidia_p1_unified_chains_v1.py` et démontré les sept parcours A à G via `assembly/g1_g2_runtime_v1/tests/integration/test_p1_usage03_chains_v1.py` (**6/6 PASS** en 11.67 s).

## 2. Réponses aux 11 questions directrices

1. **Capacités réunifiées** : Codex 1 (`obsidia_domain_translator_v0.py`, `ApprentissageStructurelPersistant`), Codex 2 (`obsidia_udip_contract_v1.py`, `obsidia_udip_packs_v1.py`, `obsidia_udip_composition_v1.py`), Codex 3 (`codex3_convergence.py`), Obsidure (`obsidia_p1_engineering_projects_v1.py`), Resources (`obsidia_p1_resources_v1.py`), Optimisation (`obsidia_product_structural_optimization_v1.py`), Service (`obsidia_p1_client_service_v1.py`).
2. **Preuve d'appels natifs réels** : consignée dans `16_TRACES_APPELS_NATIFS.json` et `15_CHAINES_FONCTIONNELLES.json` (aucun dictionnaire simulé).
3. **Parcours A (Gouvernance)** : Codex 1 -> Codex 2 UDIP -> `Resources.placer` (`PROPOSE`) -> Codex 3 (`get_codex3_capability_registry`).
4. **Parcours B (Optimisation)** : `compose_constraints` -> `analyze_structure` (`TASK_BLOCKED`) -> `evaluate_synthetic_effects`.
5. **Parcours C (Construction substantielle)** : `verifier_equilibre_ressources` qualifié par Obsidure (`run_sandbox_tests(..., exiger_separee=True)` -> `ALL_PASS`, `observation_separee_uniquement = True`).
6. **Parcours D (Composition des trois finalités)** : constat d'optimisation -> test Obsidure (`ALL_PASS`) -> ouverture de mission dans `Service` (`OUVERTE`).
7. **Parcours E (Continuité)** : mission avancée à `EN_ATTENTE`, fermeture `Service.fermer()`, réouverture et lecture confirmant `EN_ATTENTE`.
8. **Parcours F (Apprentissage structurel persistant)** : `NOUVEL_ACQUIS_PERSISTE` puis `REUTILISE_DEPUIS_ACQUIS` avec `provenance_originale`.
9. **Parcours G (Refus et abstentions)** : `HOLD` sur domaine inconnu, `contradictoire` sur contraintes incompatibles, `BESOIN_SUPERIEUR_A_LA_CAPACITE` sur ressource insuffisante, `DROIT_ABSENT:APPROUVER` sur décision non autorisée.
10. **Tests exécutés** : `python -m pytest -v -p no:cacheprovider tests/integration/test_p1_usage03_chains_v1.py` -> **6 passed in 11.67s** (exit code 0). Aucune campagne historique relancée.
11. **Invariants et limites** : `KX108_ONLY = TRUE`, `KX108_MUTATION = FALSE`, `CORE_FREEZE = PRESERVED`, `FRONTEND_AUTHORITY = NONE`, `RESOURCE_ALLOCATION_AUTHORITY = NONE`, `PILOT_SCOPE = READ_AND_PROPOSE`, `RELEASE = HOLD`, `VOIE_B = HOLD`, `ECOM = HOLD`, `ACTIVE_RUN_INTERRUPTION = FALSE`. Branche `p1-usage-03` non poussée sans autorisation explicite du Fondateur.
