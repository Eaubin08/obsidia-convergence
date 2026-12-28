# P1-R07A — Résultats de régression

## Portée exécutée

Les suites ciblées portent sur les modules et raccordements concernés par cette passe et sur leurs frontières immédiates. Aucune campagne historique générale n'a été rejouée. G4P n'a pas été relancé et le nonce existant n'a pas été consommé.

Commande, exécutée depuis `assembly/g1_g2_runtime_v1` :

```powershell
python -m pytest -q -rs tests/integration/test_p1_r07a_constitution_connections_v1.py tests/integration/test_p1_genesis_g4q_convergence_v1.py tests/integration/test_p1_admin_cli_v1.py tests/integration/test_founder_genesis_candidate_v1.py tests/integration/test_p1_c275_authority_boundaries_stdlib_v1.py tests/integration/test_p1_c297_authority_preflight_v1.py tests/integration/test_sigma_guard_independent_attestation_v1.py tests/integration/test_sigma_tooling_build_atomic_candidates_v1.py tests/integration/test_sigma_rule_measurements_candidate_v1.py tests/integration/test_os4_sigma_guard_boundary_v1.py tests/integration/test_p1_r06_transaction_convergence_v1.py tests/integration/test_p1_r06b_candidate_wiring_v1.py
```

**Résultat final : 77 passed, 1 skipped, 8 subtests passed.**

Le seul test sauté est `tests/integration/test_sigma_tooling_build_atomic_candidates_v1.py:259`, raison exacte : `Ecom runtime import is absent in this worktree`. Cette dépendance facultative n'est pas présente dans ce worktree; le test n'a pas été contourné.

Une première exécution a exposé une fixture de test héritée dont le mandat parent portait la juridiction générique `P1`, alors que l'enfant était correctement borné à `P1_G4Q_LAB`. La fixture a été corrigée pour représenter la même juridiction. Le contrat de contrôle d'extension reste strict et aucun code de protection n'a été relâché. Après correction, toutes les suites ciblées ont passé, à l'exception du saut Ecom explicité ci-dessus.

Compilation syntaxique :

```powershell
python -m py_compile scripts/obsidia_p1_genesis_g4q_v1.py scripts/obsidia_p1_admin_cli_v1.py scripts/obsidia_founder_genesis_candidate_v1.py tests/integration/test_p1_genesis_g4q_convergence_v1.py tests/integration/test_p1_r07a_constitution_connections_v1.py
```

Résultat : exit code 0.

## Contrôles de livrable et de préservation

- Matrice : 105 lignes de disposition et sommes de statuts exclusifs = 105.
- Import du reçu : SHA-256 recalculé `6261864F7B0480EC129F634FDD72073D2646F3433F9EAB9AA5A5C4E9BBDD26FE`, conforme à la référence fournie; entrée du candidat marque `nonce_reconsumed=false`, `machine_identity_authenticated=false`, `authorizing=false`.
- Worktree de construction : branche `repair/p1-governed-build-convergence`, HEAD `064c3e87192b84cb9d7bea2770ac70c83f8f8882`; aucun commit, reset, clean ou push exécuté. Le status contient 84 chemins modifiés/non suivis à la vérification finale; il inclut le WIP initial et tous les artefacts candidats, non attribués globalement à R07A.
- Worktree d'exécution `C:\Users\User\obsidia-convergence-p1-build-repair-pre-execution` : status propre à la vérification; branche `repair/p1-pre-update-20261202`, HEAD `064c3e87192b84cb9d7bea2770ac70c83f8f8882`.
- `KX108_AUTHORITY=UNCHANGED`; aucune cible canonique ni permission hôte modifiée. Writer réel inactif; FREEZE/RELEASE restent HOLD.

## Interprétation

Ces tests démontrent les chemins exercés dans le runtime candidat. Ils ne constituent pas une preuve formelle, une validation juridique, une isolation OS, une attestation C132, une inscription souveraine C655/C675/C875, une promotion Sigma, une approbation de transaction nouvelle ou une autorisation KX108.
