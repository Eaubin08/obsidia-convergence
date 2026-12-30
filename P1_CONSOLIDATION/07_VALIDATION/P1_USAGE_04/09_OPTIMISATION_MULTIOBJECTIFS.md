# LOT U34 — OPTIMISATION MULTIOBJECTIFS

- Implémentée dans `optimiser_multiobjectifs` (`obsidia_p1_complex_composition_v1.py`) avec appel natif à `OPT.make_candidate` et `OPT.compare_candidates`.
- Sépare les contraintes strictes (rejet explicite si non satisfaites) des métriques multiobjectifs.
- Calcule la dominance de Pareto (`dominees` vs `non_dominees`), conserve tous les compromis non dominés sans imposer d'optimum unique ni pondération inventée, et déclare explicitement `effets_synthetiques = True`.
