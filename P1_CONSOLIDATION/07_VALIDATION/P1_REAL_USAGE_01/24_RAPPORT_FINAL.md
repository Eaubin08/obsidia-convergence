# RAPPORT FINAL — P1-REAL-USAGE-01

## Réponses aux 20 questions du Fondateur

1. **P1 a-t-il réellement traité le besoin soumis ?** Oui, la mission `brody:reunif:01` a été soumise, formalisée, exécutée dans `Service`, persistée dans `Magasin`, reprise dans un processus isolé et actualisée.
2. **Quel point d'entrée a été utilisé ?** `besoin.soumettre` sur `obsidia_p1_client_service_v1.Service` (et exposé via `obsidia_p1_cli_v1.py fonctions service`).
3. **Quelles observations réelles ont été consommées ?** Les 20 sous-modules observés dans `C:\Users\User\OBSIDIA_X138_BRODY\brody\` et les cartes `_runtime_wiring_preflight` (`P43`, `P51`, `P55`) au commit `f72f421ef3a428151978ff427e16ee8e231fae6a`.
4. **Quels moteurs ont effectivement produit des résultats ?** `obsidia_domain_translator_v0`, `obsidia_p1_canonical_runtime_v1`, `obsidia_product_structural_optimization_v1`, `obsidia_p1_resources_v1`, `obsidia_p1_client_service_v1`, `ApprentissageStructurelPersistant`.
5. **La formalisation native a-t-elle abouti ?** Oui, `DT.canonicalize_product_request` a retourné `PRODUCT_REQUEST_CANDIDATE` sur un contrat `OBSIDIA_PRODUCT_REQUEST_V1` valide.
6. **Quelles capacités Brody ont été identifiées ?** Les 20 sous-modules (`adapters`, `agents`, `cognition`, `composition`, `context`, `core`, `graph`, `ir`, `kernel`, `learning`, `linguistic`, `math`, `memory`, `methods`, `monde`, `orchestration`, `reasoning`, `voice`, `workflow`, `world`).
7. **Quelles relations fonctionnelles ont été établies ?** Dépendances `OBS_BRODY -> CARTO_CAPACITES -> RELATIONS_REUNIF -> OPT_SCENARIOS -> PLAN_RESOURCES -> PROP_GOUVERNANCE`, avec préservation de l'indépendance de `SEPARATION_EDUCATION`.
8. **Quelles dépendances ont été identifiées ?** Dépendances obligatoires de cartographie/optimisation/planification avant proposition de gouvernance, sans fusion avec Éducation.
9. **Quels scénarios ont été calculés ?** `S1_REUTILISATION_MAX`, `S2_FERMETURE_CRITIQUE` et `S3_PROGRESSIVE_SANS_PERTURBATION` (via `OPT.compare_candidates`).
10. **Quelles propositions Resources ont été produites ?** Plan `PROPOSE` (`suppositions = ["t_b"]`, `allocation_authority = NONE`).
11. **Une construction candidate était-elle nécessaire ?** Non : la gouvernance en lecture seule et la planification suffisent sans nouveau patch dans Brody (`construction_necessaire = False`).
12. **Quel plan de réunification P1 propose-t-il ?** Détaillé dans [22_PLAN_REUNIFICATION_BRODY_PROPOSE.md](file:///C:/Users/User/OBSIDIA_CONSOLIDATION_P1_TMP/P1_CONSOLIDATION/07_VALIDATION/P1_REAL_USAGE_01/22_PLAN_REUNIFICATION_BRODY_PROPOSE.md).
13. **Quels résultats ont été persistés ?** `OBS_BRODY`, `CARTO_CAPACITES`, `RELATIONS_REUNIF`, `OPT_SCENARIOS`, `PLAN_RESOURCES`, `PROP_GOUVERNANCE`, `SEPARATION_EDUCATION` et `COMPLEMENT_REPRISE` dans `Magasin` (`p1c_objets`).
14. **La mission a-t-elle réellement repris après fermeture ?** Oui, dans un processus Python isolé (`pid_2 != pid_1`) récupérant `PLAN_RESOURCES` depuis `Magasin` sans argument métier.
15. **Quels acquis ont été réutilisés ?** Schéma de requête validé dans `ApprentissageStructurelPersistant` (`gain_appels_mesure = 3`).
16. **Quels correctifs P1 ont été nécessaires ?** Import de `obsidia_p1_canonical_runtime_v1` dans `scripts/obsidia_p1_service_cli_v1.py` pour exposer `besoin.soumettre` et `resultat.*` à la CLI.
17. **Quels résultats proviennent de P1 et lesquels proviennent de l'opérateur ?** Chaque livrable porte `PRODUIT_PAR_P1`, `OBSERVE_PAR_OPERATEUR`, `FOURNI_PAR_FONDATEUR`, `ESTIMATION` ou `NON_VERIFIE`.
18. **Comment le fondateur peut-il utiliser P1 directement ?** Par les 8 commandes CLI documentées et exécutées dans [21_GUIDE_UTILISATION_FONDATEUR.md](file:///C:/Users/User/OBSIDIA_CONSOLIDATION_P1_TMP/P1_CONSOLIDATION/07_VALIDATION/P1_REAL_USAGE_01/21_GUIDE_UTILISATION_FONDATEUR.md).
19. **Quelles limites fonctionnelles ont été observées ?** Exécution live de `brody/api_server.py` et branches distantes non locales `NON_VERIFIE` ; `PILOT_SCOPE = READ_AND_PROPOSE`.
20. **Quelle utilité métier concrète cette première mission apporte-t-elle ?** Elle fournit un plan ordonné, traçable et non destructif de réunification de Brody tout en validant la CLI réelle du Fondateur.
