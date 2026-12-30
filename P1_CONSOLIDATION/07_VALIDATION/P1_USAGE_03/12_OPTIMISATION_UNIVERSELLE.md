# LOT U26 — OPTIMISATION UNIVERSELLE

## 1. Sources natives mobilisées

- `assembly/g1_g2_runtime_v1/obsidia_udip_composition_v1.py` : `compose_constraints`.
- `assembly/g1_g2_runtime_v1/obsidia_product_structural_optimization_v1.py` : `analyze_structure`, `evaluate_synthetic_effects`.
- `assembly/g1_g2_runtime_v1/obsidia_p1_unified_chains_v1.py` : `executer_chaine_optimisation`.

## 2. Comportement vérifié (Parcours B & G)

- **Composition multi-domaines** : `compose_constraints` agrège les contraintes compatibles et isole les incompatibilités dans `contradictoire`.
- **Analyse structurelle** : `analyze_structure` identifie les entités bloquées (`TASK_BLOCKED`).
- **Mesure comparative** : `evaluate_synthetic_effects` compare `baseline`, `projected` et `measured` en vérifiant la préservation des invariants (`required_preserve`).
- **Aucune application automatique** : `execution_authorized = False`.
