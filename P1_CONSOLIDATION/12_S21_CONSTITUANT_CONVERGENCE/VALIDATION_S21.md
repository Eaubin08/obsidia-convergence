# Validation ciblée consolidée S21

Les commandes sont restées dans les racines attendues pour résoudre les imports natifs `scripts.*` et le bac X143.

```powershell
python -m pytest P1_CONSOLIDATION/12_S21_CONSTITUANT_CONVERGENCE/tests/test_p1_s21_candidates.py -q
# 3 passed

Push-Location assembly/g1_g2_runtime_v1
python -m pytest tests/integration/test_p1_d10_d12_constructed_candidates.py tests/integration/test_p1_r07d_native_consumers_v1.py tests/integration/test_p1_r08_vertical_convergence.py -q
# 28 passed
python -m pytest ../../P1_CONSOLIDATION/11_S20_MEMORY_CONSTITUTIONAL_CLOSURE/tests/test_p1_memory_constitutional_gate_v1.py -q
# 7 passed
Pop-Location

Push-Location P1_CONSOLIDATION/10_S19_F10_CLOSURE_COMPLEMENT/DEMO_ENV
python -m pytest tests/test_brody_memzum_activation_c2b_m2a.py tests/test_brody_memory_retrieval_query_c2b_m4b2b_p2a.py -q
# 18 passed
Pop-Location
```

Total : 38 tests P1 et 18 tests X143. Le périmètre X143 est celui sélectionné en S19. Les 192 tests historiques certifiés et la régression globale ne sont pas comptés.
