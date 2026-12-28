# P1 ? cl?ture S27, r?sultats consolid?s

Date UTC : 2026-12-12.

## R?sultat dispositionnel

- 84/105 FUNCTIONALLY_DEMONSTRATED (79 auparavant; cinq promotions justifi?es : 22, 31, 39, 41, 57).
- 5 CONNECTED_NOT_DEMONSTRATED : 11, 15, 16, 43, 49.
- 16 autres statuts interm?diaires; 0 FORMALLY_PROVEN.
- Aucun statut externe, preuve formelle, autorisation ou activation n'est inf?r? d'une r?ussite de test.

## Validation

Suites cibl?es ex?cut?es : `tests/integration/test_p1_s22_c655_contextual_mandate_controls.py`, `test_p1_s8_normative_contracts.py`, `test_p1_constitutional_native_admin_consumer.py`, `test_p1_priority_closure_contracts.py`, `test_p1_s26_remaining_dispositions.py`, `test_p1_s27_founder_arbitrages_and_closure.py`, `test_founder_genesis_candidate_v1.py`, `test_p1_r07e_disposition_closure.py`. R?sultat : **70 PASS, 0 ?chec**; journal `P1_TARGETED_CLOSURE_S27_20261212.log`.

R?gression globale : `python -m pytest -q -rs`, dans `assembly/g1_g2_runtime_v1` (runtime et Sigma). R?sultat conserv? dans `P1_GLOBAL_REGRESSION_S27_20261212.log` : **687 PASS, 0 FAIL, 0 ERROR, 130 SKIP, 146 sous-tests PASS**, 48,78 s. Comparaison S26 : 671 PASS, 130 SKIP, 146 sous-tests; +16 PASS, sans variation des autres compteurs.

SKIP : 124 exigent la preuve ind?pendante C132 absente; 4 d?pendent du privil?ge Windows de cr?ation de symlink; 1 concerne un consommateur de session synth?tique historique obsol?te; 1 d?pend de l'import Ecom absent, hors chemin P1.

## Limites fonctionnelles restantes

Articles 11, 15, 16, 43 et 49 restent raccord?s sans d?monstration compl?te. Sont notamment manquants : une validation s?mantique d'?quilibre sur sortie g?n?r?e (11), une v?rification conjointe de provenance/consentement/usurpation/falsification (15), une couverture de tous les chemins d'ex?cution pertinents (16), une revue anti-corruption sur preuves authentifi?es et autorit? comp?tente (43), et une comparaison de b?n?fices sur mesures communes par ?valuateur ind?pendant qualifi? (49). Les expressions du fondateur pour 9, 37, 38, 41, 45, 50, 51 sont enregistr?es, non authentifi?es par un nouvel acte sign?.

## Invariants

`KX108_ONLY`; `ANTI_ROLLBACK_PROVEN=False`; `G4Q_CIVIL_ADMISSION=HOLD`; `CONSTITUTION_RATIFIED=FALSE`; `FREEZE=HOLD`; `RELEASE=HOLD`. KX108 m?re et registres actifs pr?serv?s; aucun Writer r?el, signature, cl?, activation, commit ou push.
