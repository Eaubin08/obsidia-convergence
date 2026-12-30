# PLAN DIRECTEUR — P1-USAGE-05 (Lots U41 à U52)

1. **U41** : Corriger qualification Codex 3 (`CANDIDAT_ADMISSIBLE_POUR_REVUE` vs `CANDIDAT_QUALIFIE`), preuves UDIP authentiques (sans substitution par `c1_sha`), construction Obsidure via `EP.prepare` + deux structures distinctes, contrats de composition (`SORTIE_ATTENDUE` vs `RESULTAT_EFFECTIVEMENT_PRODUIT`).
2. **U42–U43** : État longitudinal persistant dans `Service` et reprise effective d'une mission dans un **nouveau processus isolé** exécutant l'étape suivante (consommant le résultat de l'étape 1).
3. **U44–U45** : Propagation de contraintes, invalidation transitive (`A -> B -> C -> D`, `E` indépendante) et recalcul sélectif effectif (avec compteurs d'exécution prouvant que `A` et `E` ne sont pas réexécutés).
4. **U46–U49** : Capitalisation des résultats métier, apprentissage multi-cycles (5 cycles), réutilisation causale avec/sans acquis, optimisation longitudinale sur métriques calculées.
5. **U50–U51** : Pilote réel Obsidia en lecture seule + 3 organisations de laboratoire (Industrie, Commerce/Logistique, Administration) + transfert inter-organisations + contre-épreuves longitudinales (Cas E).
6. **U52** : Matrice finale (15 fonctions principales, 27 approfondies), 26 livrables `00_`..`25_`, export `P1_USAGE_05_REPORT.zip` vérifié, commit sélectif sur `p1-usage-05`.
