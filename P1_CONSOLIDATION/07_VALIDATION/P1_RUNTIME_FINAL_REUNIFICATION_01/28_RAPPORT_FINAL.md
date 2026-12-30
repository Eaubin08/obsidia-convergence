# RAPPORT FINAL — P1-RUNTIME-FINAL-REUNIFICATION-01

## Réponses aux 20 questions du Fondateur

1. **Quel est le point d'entrée canonique ?** `besoin.soumettre` enregistré dans `S.OPERATIONS` sur `obsidia_p1_client_service_v1.Service`.
2. **Quel est le service métier canonique ?** `obsidia_p1_client_service_v1.Service`, étendu sans concurrence par `obsidia_p1_canonical_runtime_v1.py`.
3. **Quelles capacités historiques ont été réutilisées ?** Codex 1/2/3, UDIP, NCL, OPT, EG, Obsidure (`EP.create`/`EP.prepare`), `Resources`, `Service` et `Magasin` SQLite.
4. **Quelles dépendances ont été fermées ?** Persistance des résultats dans `Magasin`, graphe générique, apprentissage causal mesuré, construction multi-familles et parité `S.OPERATIONS`.
5. **Quels moteurs sont réellement mobilisés ?** `obsidia_domain_translator_v0`, `obsidia_p1_reunification_v1`, `obsidia_udip_contract_v1`, `obsidia_udip_composition_v1`, `native_constraint_learning`, `obsidia_product_structural_optimization_v1`, `obsidia_p1_engineering_projects_v1`, `obsidia_p1_resources_v1`, `obsidia_p1_client_service_v1`.
6. **Où sont persistés les résultats ?** Dans le magasin SQLite natif `Magasin` (`p1c_objets`, `genre="resultat_metier"`, `p1c_journal`), isolé par organisation via `Espace`.
7. **Comment les résultats sont-ils récupérés après fermeture ?** Par réouverture de `Service(svc_dir, magasin=magasin_path)` et appel à `resultat.lire` sans passage d'argument métier.
8. **Comment les dépendances sont-elles déterminées ?** Depuis le graphe `graphe_mission` persisté dans `Magasin` et validé par `valider_graphe_generique`.
9. **Comment l'invalidation transitive est-elle calculée ?** Par fermeture transitive BFS sur les dépendances actives (`DEPENDANCE_OBLIGATOIRE`, `DEPENDANCE_CONDITIONNELLE`) depuis `noeud_cible`.
10. **Quels recalculs sont réellement exécutés ?** Uniquement les nœuds invalidés non bloqués (`N2`, `N4`, puis `N6` après activation conditionnelle), tandis que `N1`, `N3`, `N5` sont préservés (`exec_counts` inchangés).
11. **Quels acquis évitent effectivement des opérations ?** `comparer_apprentissage_causal_reel` démontre une réduction mesurée d'appels moteurs (`gain_appels_mesure = 3`, soit 4 appels vs 1) et d'étapes (`gain_etapes_mesure = 3`).
12. **Quelles constructions proviennent des moteurs natifs ?** Les familles `GOVERNANCE_CHECKER`, `OPTIMIZATION_SCORER`, `LOGISTICS_VALIDATOR`, `ADMIN_WORKFLOW_GATE` traduites par `REU.traduire_structure` et préparées/qualifiées par `EP.create` + `EP.prepare` (`CANDIDAT_QUALIFIE`).
13. **Quelles missions intégrales ont été exécutées ?** Soumission multi-finalités `m_canon_1` / `obsidia_pilote`, graphe diamant `m_dag`, continuité autonome 3 processus `m_3p`, apprentissage causal et constructions multi-familles.
14. **Quels besoins réels d'Obsidia ont été traités ?** `convergence_patrimoine` en lecture seule sur le point d'entrée canonique `besoin.soumettre`.
15. **Quelles propositions exploitables ont été produites ?** Propositions `PROPOSITION_ENREGISTREE_READ_AND_PROPOSE` persistées dans `Magasin` sans mutation des chantiers externes.
16. **Comment utiliser immédiatement le runtime ?** Voir [26_GUIDE_UTILISATION_RUNTIME.md](file:///C:/Users/User/OBSIDIA_CONSOLIDATION_P1_TMP/P1_CONSOLIDATION/07_VALIDATION/P1_RUNTIME_FINAL_REUNIFICATION_01/26_GUIDE_UTILISATION_RUNTIME.md).
17. **Quel est l'état individuel des 15 fonctions principales ?** Détaillé dans [23_MATRICE_15_FONCTIONS.json](file:///C:/Users/User/OBSIDIA_CONSOLIDATION_P1_TMP/P1_CONSOLIDATION/07_VALIDATION/P1_RUNTIME_FINAL_REUNIFICATION_01/23_MATRICE_15_FONCTIONS.json).
18. **Quel est l'état individuel des 27 fonctions approfondies ?** Détaillé dans [24_MATRICE_27_FONCTIONS.json](file:///C:/Users/User/OBSIDIA_CONSOLIDATION_P1_TMP/P1_CONSOLIDATION/07_VALIDATION/P1_RUNTIME_FINAL_REUNIFICATION_01/24_MATRICE_27_FONCTIONS.json).
19. **Quelles limites fonctionnelles subsistent réellement ?** Aucun patch appliqué aux dépôts réels (`READ_AND_PROPOSE`) ; verrouillage optimiste sans garantie exactement-une-fois inter-processus au-delà de `Magasin`.
20. **Quelles limites relèvent uniquement des conditions d'exploitation ?** `KX108_ONLY = TRUE`, `RELEASE = HOLD`, `VOIE_B = HOLD`, `ECOM = HOLD`, `C26_QUALIFIEE = FALSE`, `WSL_SYSTEMCTL_DISPONIBLE = FALSE`.
