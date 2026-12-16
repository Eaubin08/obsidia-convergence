# Contrat d'intégration AGY BUILD08

Version additive P1_BUILD08. Les identifiants BUILD07 (`P1_BUILD07_GOVERNED_MISSION_V1`) et ses champs d'effet sont inchangés.

AGY peut appeler les fonctions pures de `obsidia_product_structural_optimization_v1`:

- `validate_model` / `analyze_structure` pour analyses avec périmètre et provenance.
- `consult_producer` pour envelopper une proposition consultative; sans callable qualifié le résultat est `PRODUCER_UNAVAILABLE`.
- `make_candidate` / `compare_candidates` pour possibilités et comparaison partielle; pas de pondération ni classement implicite.
- `evaluate_synthetic_effects` pour distinguer projection et résultats de laboratoire et vérifier le patrimoine protégé.
- `to_mission_candidate` pour réutiliser le contrat BUILD07. `authorization` reste `NOT_GRANTED`.

Chaque constat, proposition, candidate, simulation ou mesure ne confère aucune autorité. Les sorties de laboratoire doivent conserver `evidence_class`, sources, périmètre et protocole. Les contraintes non négociables incompatibles excluent la candidate de revue d'intégration. Aucune API de console/backend ni effet client n'est fourni par BUILD08.
