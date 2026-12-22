# P1-R07B — Résultats de régression

## Suite finale

Commande exécutée depuis `assembly/g1_g2_runtime_v1` après l’implémentation :

```powershell
python -m pytest -q -rs tests/integration/test_p1_r07b_constitution_connections_v1.py tests/integration/test_p1_r07a_constitution_connections_v1.py tests/integration/test_p1_genesis_g4q_convergence_v1.py tests/integration/test_p1_admin_cli_v1.py tests/integration/test_founder_genesis_candidate_v1.py tests/integration/test_p1_c275_authority_boundaries_stdlib_v1.py tests/integration/test_p1_c297_authority_preflight_v1.py tests/integration/test_sigma_guard_independent_attestation_v1.py tests/integration/test_sigma_tooling_build_atomic_candidates_v1.py tests/integration/test_sigma_rule_measurements_candidate_v1.py tests/integration/test_os4_sigma_guard_boundary_v1.py tests/integration/test_p1_r06_transaction_convergence_v1.py tests/integration/test_p1_r06b_candidate_wiring_v1.py
```

**Résultat : 97 passed, 1 skipped, 8 subtests passed.**

Le test sauté est `tests/integration/test_sigma_tooling_build_atomic_candidates_v1.py:259` : `Ecom runtime import is absent in this worktree`. Il n’a pas été contourné.

La fixture de conversion en HOLD construit un dépôt Git temporaire sous le répertoire temporaire pytest, attache une mission candidate au worktree de fixture, puis vérifie l’ouverture du HOLD natif append-only. Elle n’utilise ni le dépôt P1, ni le worktree d’exécution, ni un store persistant réel.

Compilation syntaxique des modules et tests R07B :

```powershell
python -m py_compile scripts/obsidia_constitutional_jurisdiction_v1.py scripts/obsidia_os_authority_bindings_v1.py scripts/obsidia_cognitive_runtime_bridge_v1.py tests/integration/test_p1_r07b_constitution_connections_v1.py
```

Résultat : exit code 0.

Deux défauts détectés dans la première exécution intégrée ont été corrigés avant le résultat final : l’AST OS4 lisait un fichier UTF-8 avec BOM sans le retirer; la fixture HOLD chargeait la classe `IsolatedWorkUnit` sous un nom de module différent de celui importé par le composant natif. L’inventaire lit maintenant UTF-8-sig; le test utilise l’objet de classe natif partagé. Les protections mission/HOLD et les contrats OS4 n’ont pas été affaiblis.

## Maturité et preuve

- 105 lignes de disposition, compteurs exclusifs totalisant 105 : DOCUMENTED_ONLY=11, CONTRACT_DEFINED=3, IMPLEMENTED_NOT_CONNECTED=15, CONNECTED_NOT_DEMONSTRATED=23, FUNCTIONALLY_DEMONSTRATED=22, FORMALLY_PROVEN=0, EXTERNAL_DEPENDENCY=9, CONSTITUENT_DECISION_REQUIRED=22. Total des changements de maturit? R07A?R07B : 23.
- 15 dispositions promues vers `FUNCTIONALLY_DEMONSTRATED` sur un comportement candidat spécifique exercé par les tests.
- Articles 2, 3, 6, 7, 15, 91, 92 et 97 sont `IMPLEMENTED_NOT_CONNECTED`: m?canismes sp?cifiques exerc?s, sans consommateur op?rationnel connect?.
- Articles 64, 65 et 74 maintenus `IMPLEMENTED_NOT_CONNECTED`: plan de sortie sans révocation effective; aucune mémoire personnelle persistante; décision d’organisation non enregistrée.
- `FORMALLY_PROVEN=0`; aucun article activé par le test ou par le nouveau schéma.
- G4P non relancé; reçu et nonce laissés intacts.
- Sigma candidates et règle sans autorisation canonique restent non autorisantes; KX108 n’a pas été modifié.
