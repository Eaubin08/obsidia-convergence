# LOT U41.1 — QUALIFICATION ET PROVENANCE NATIVE

- `CANDIDAT_ADMISSIBLE_POUR_REVUE` : produit par `OPT.make_candidate`, `OPT.compare_candidates` et `OPT.to_mission_candidate` (`obsidia_product_structural_optimization_v1.py`).
- `CANDIDAT_PRODUIT` : généré par `NativePlan` + `build_native_repair_proposal` dans `EP.prepare` (`obsidia_p1_engineering_projects_v1.py`).
- `CANDIDAT_TESTE` : exécuté en bac à sable via `run_sandbox_tests` (`ALL_PASS`).
- `CANDIDAT_QUALIFIE` : `EP.prepare` retournant `qualification == "TECHNICAL_CANDIDATE_READY_FOR_REVIEW"` et `bac_a_sable == "ALL_PASS"` (via `obsidia_product_engineering_governance_v1.qualify_candidate`).
- `CANDIDAT_NON_AUTORISE` / `KX108_ONLY` : aucune autorisation d'exécution (`execution_authorized = False`).
