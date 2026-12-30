# LOT U32 — COMPOSITION DE BESOINS MULTIDOMAINES

- Implémentée dans `composer_besoins_multidomaines` (`obsidia_p1_complex_composition_v1.py`).
- Types de liens supportés : `DEPENDANCE_OBLIGATOIRE`, `DEPENDANCE_OPTIONNELLE`, `DEPENDANCE_CONDITIONNELLE`, `INCOMPATIBILITE`, `EQUIVALENCE_STRUCTURELLE`, `INFORMATION_MANQUANTE`.
- Détection des cycles par DFS (`CYCLE_DETECTED`, `global_authorized = False`).
- Tri topologique et propagation réelle des sorties amont (`c1_sha256`, `sorties_attendues`) vers les entrées des sous-besoins aval (`dep_<id>`).
- Abstention partielle (`COMPOSE_PARTIEL`) : les sous-besoins valides progressent sans transformer une abstention locale en autorisation globale.
