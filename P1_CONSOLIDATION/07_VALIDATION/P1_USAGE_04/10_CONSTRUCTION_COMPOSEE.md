# LOT U35 — CONSTRUCTION FONCTIONNELLE COMPOSÉE

- Implémentée dans `construire_candidat_compose` (`obsidia_p1_complex_composition_v1.py`).
- Vérifie la compatibilité des contrats fournis/requis entre composants (refuse `CANDIDAT_NON_ADMISSIBLE` en cas d'incompatibilité composée même si chaque composant est valide isolément).
- Génère le code candidat à partir des paramètres du besoin (`seuil_max`, `nom_fonction`, `mode_strict`) : une variation du besoin modifie effectivement le `code_sha256` produit.
- Contractualise via `EP.create` et qualifie en laboratoire via `EP.run_sandbox_tests(..., exiger_separee=True)` (`CANDIDAT_QUALIFIE`, `observation_separee_uniquement = True`, `execution_authorized = False`).
