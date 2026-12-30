# RAPPORT FINAL — P1-USAGE-04

## Réponses aux 14 questions du Fondateur

1. **Quels raccordements USAGE-03 étaient incomplets ?**
   - `translate_udip_operation` recevait `actor_ref="fondateur"` et `status="ACTIVE_CANDIDATE"`, provoquant un `HOLD` identique (`UDIP_ACTOR_IDENTITY_INVALID`) sur les parcours A et C.
   - `get_codex3_capability_registry()` ne faisait qu'une lecture de registre.
   - `run_sandbox_tests` testait uniquement un code fourni statiquement.
2. **Quels raccordements ont été réellement fermés ?**
   - UDIP discriminant (`traduire_udip_discriminant` -> `UDIP_TRANSLATED_CANDIDATE`), qualification Codex 3 (`qualifier_codex3_candidat`), construction paramétrée + Obsidure (`construire_candidat_compose`), composition multidomaines (`composer_besoins_multidomaines`), gouvernance inter-missions (`gouverner_missions_interdependantes`), optimisation Pareto (`optimiser_multiobjectifs`), conflits `Resources` (`planifier_resources_concurrentes`), scénarios (`comparer_scenarios_alternatifs`), transfert intersectoriel (`transferer_acquis_intersectoriel`), continuité + invalidation sélective (`executer_continuite_et_invalidation`).
3. **Quelles transformations natives supplémentaires sont mobilisées ?**
   - `REU.representer`, `OPT.make_candidate`, `OPT.compare_candidates`, `OPT.to_mission_candidate`, `EP.create`, `RES.conflits`, `NCL.stable_pattern_descriptor`.
4. **Le Codex 3 qualifie-t-il effectivement les résultats ?**
   - Oui, via `OPT.compare_candidates` / `OPT.to_mission_candidate` (`CANDIDAT_QUALIFIE`) et `EP.create` + `EP.run_sandbox_tests`, sans jamais émettre d'autorisation souveraine (`execution_authorized = False`).
5. **Obsidure construit-il des candidats ou teste-t-il uniquement des candidats fournis ?**
   - `run_sandbox_tests` teste un candidat fourni ; dans `construire_candidat_compose`, le candidat est généré depuis le besoin formalisé (vérifié par variation de `code_sha256`), contractualisé via `EP.create` puis qualifié par `run_sandbox_tests(..., exiger_separee=True)`. (Le moteur `EP.prepare` du module natif encapsule aussi `NativePlan` + `build_native_repair_proposal`.)
6. **Quels organes influencent causalement les résultats ?**
   - Codex 1/2 (`traduire_udip_discriminant`), `Resources` (`PROPOSE` vs `REFUSE` selon capacité), `OPT` (rejet contraintes strictes et dominance Pareto), `transferer_acquis_intersectoriel` (refus sur unité incompatible `EUR` vs `h`), et la vérification de contrats inter-composants (`CANDIDAT_NON_ADMISSIBLE`).
7. **Quelles compositions métier sont désormais possibles ?**
   - Graphes multidomaines avec propagation amont -> aval, missions interdépendances dans `Service`, optimisation Pareto multiobjectifs, construction composée, arbitrage de scénarios.
8. **Quels conflits de ressources sont détectés ?**
   - Placements individuellement `PROPOSE` mais conjointement en conflit via `RES.conflits`, ainsi que `BESOIN_SUPERIEUR_A_LA_CAPACITE`.
9. **Quels scénarios alternatifs sont produits ?**
   - `SCENARIO_ADMISSIBLE`, `SCENARIO_DOMINE`, `SCENARIO_INDETERMINE`, `SCENARIO_INCOMPATIBLE` (sans décision automatique).
10. **Quels acquis sont transférables entre domaines ?**
    - Ceux dont les unités et invariants sont compatibles (`TRANSFERT_VALIDE` ou `TRANSFERT_PARTIEL`) ; les unités incompatibles sont refusées (`TRANSFERT_REFUSE`).
11. **Quelles missions reprennent réellement après fermeture ?**
    - Les missions persistées dans `Service` (`mission:relecture`), rouvertes depuis le magasin SQLite (`etat_apres_reouverture == "EN_ATTENTE"`) avec le même émetteur de laboratoire.
12. **Quels résultats peuvent être invalidés sélectivement ?**
    - Ceux dont les dépendances incluent la contrainte modifiée (`etape_2_placement` sur `capacite_r1`), tandis que les étapes indépendantes (`etape_1_cadrage`, `etape_3_audit`) sont préservées.
13. **Quelles capacités restent partielles ?**
    - Les effets d'optimisation de laboratoire restent synthétiques (`effets_synthetiques = True`), aucun patch n'est appliqué au dépôt réel, et la souveraineté demeure `KX108_ONLY` (`RELEASE = HOLD`).
14. **Que reste-t-il précisément à traiter dans USAGE-05 ?**
    - Exploitation longitudinale multi-cycles sur le même magasin `Service` avec réutilisation d'acquis et invalidations en chaîne sur la durée.
