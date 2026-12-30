# LOT U38 — INTEROPÉRABILITÉ INTERSECTORIELLE

- Implémentée dans `transferer_acquis_intersectoriel` (`obsidia_p1_complex_composition_v1.py`) via `NCL.stable_pattern_descriptor`.
- Exerce trois régimes vérifiés :
  - `TRANSFERT_VALIDE` : unités et invariants compatibles -> `cible_enrichie` hérite réellement des contraintes (`influence_appliquee = True`).
  - `TRANSFERT_PARTIEL` : invariants compatibles mais opérations distinctes -> transfert des règles partagées uniquement.
  - `TRANSFERT_REFUSE` : unité incompatible (`h` vs `EUR`) -> `influence_appliquee = False`.
