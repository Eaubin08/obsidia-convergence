# CONSTRUCTION NATIVE OBSIDURE (`R10`)

`construire_par_famille` (`obsidia_p1_canonical_runtime_v1.py`) génère des candidats selon 4 familles (`GOVERNANCE_CHECKER`, `OPTIMIZATION_SCORER`, `LOGISTICS_VALIDATOR`, `ADMIN_WORKFLOW_GATE`), traduit la structure via `REU.traduire_structure`, contractualise via `EP.create`, puis prépare et qualifie via `EP.prepare` (`NativePlan`, `build_native_repair_proposal`, `run_sandbox_tests`, `G.qualify_candidate` -> `CANDIDAT_QUALIFIE`). Toute famille inconnue est refusée (`REFUSED_NON_REPRESENTABLE`).
