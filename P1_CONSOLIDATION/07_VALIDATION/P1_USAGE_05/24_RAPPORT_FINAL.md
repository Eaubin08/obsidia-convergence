# RAPPORT FINAL — P1-USAGE-05 (Clôture U41–U52)

## Réponses aux 20 questions du Fondateur

1. **Défauts USAGE-04 corrigés** : distinction `CANDIDAT_ADMISSIBLE_POUR_REVUE` vs `CANDIDAT_QUALIFIE`, suppression de toute substitution de preuves UDIP par `c1_sha`, raccordement réel à `EP.prepare`, séparation `SORTIE_ATTENDUE` vs `RESULTAT_EFFECTIVEMENT_PRODUIT`, reprise multi-processus réelle (`pid_1 != pid_2`) et recalcul sélectif réel (`A->B->C->D`, `E` préservée).
2. **Capacités natives mobilisées** : `OPT.make_candidate`/`compare_candidates`/`to_mission_candidate`, `UDIP.translate_udip_operation`, `EP.create`/`EP.prepare` (`NativePlan`, `build_native_repair_proposal`, `qualify_candidate`, `run_sandbox_tests`), `Service`, `RES.placer`/`conflits`, `NCL.stable_pattern_descriptor`.
3. **Qualifications produites** : `CANDIDAT_ADMISSIBLE_POUR_REVUE` (revue OPT), `CANDIDAT_TESTE` / `CANDIDAT_QUALIFIE` (via `EP.prepare`), `CANDIDAT_NON_ADMISSIBLE` (refus).
4. **Constructions issues des moteurs natifs** : deux architectures distinctes (`AGREGATEUR_ETAT_SEUIL` et `FILTRE_TRANSFORMATION_CHAINE`) passées par `EP.create` + `EP.prepare` (`REPAIR_PROPOSAL_READY`).
5. **Résultats métier calculés** : résultats de `MoteurGrapheCalcul`, `reprendre_etape2_nouveau_processus`, `RES.placer` et producteurs réels dans `composer_besoins_strict`.
6. **Résultats consommés par les étapes suivantes** : `resultat_etape1` consommé par le processus 2 (`base_sha256` et `valeur_derivee = 25.0`), et sorties `A -> B -> C -> D` recalculées en cascade.
7. **Missions reprises après fermeture** : `mission:relecture` créée et avancée dans le processus 1 (`EN_ATTENTE`), reprise et approuvée dans un nouveau processus Python isolé (`pid_2 != pid_1`) jusqu'à `TERMINEE`.
8. **Résultats invalidés transitivement** : `B`, `C`, `D` lors d'une modification sur `B`.
9. **Résultats effectivement recalculés** : `B`, `C`, `D` (`exec_counts = 2`), sauf si `D` est bloqué (`etapes_bloquees = ["D"]`, non marqué recalculé).
10. **Résultats indépendants préservés** : `A`, `E` et `F_cond` (`exec_counts` inchangés et empreintes SHA-256 identiques).
11. **Acquis réutilisés sur plusieurs cycles** : 5 cycles sur `ApprentissageStructurelPersistant` (`NOUVEL_ACQUIS_PERSISTE` -> `REUTILISE_DEPUIS_ACQUIS` -> variation -> `TRANSFERT_REFUSE` -> réouverture `REUTILISE_DEPUIS_ACQUIS`).
12. **Acquis influençant causalement les traitements** : `comparer_avec_et_sans_acquis` démontre l'héritage effectif de contraintes (`["MAX_2H"]`) et la réduction d'étapes (`recalculs_evites = 2` vs `0`).
13. **Propositions utiles pour Obsidia** : fermeture des raccordements natifs sans toucher aux chantiers externes et continuité multi-processus sur le magasin SQLite natif.
14. **Compositions dans les autres domaines** : Industrie (Pareto), Commerce/Logistique (scénarios), Administration (abstention partielle + résultats produits vs indisponibles), Transfert inter-organisations (valide vs refusé sur unité incompatible).
15. **État des 15 fonctions principales** : 13 `EXERCEE`/`COMPOSEE`/`PERSISTANTE`/`CAUSALEMENT_INFLUENTE`/`REUTILISABLE`/`RACCORDEE`, 1 `PARTIELLE` (confinement/C26), 1 `PRESENTE` (KX108 gelé) — voir [21_MATRICE_FONCTIONNELLE_FINALE.json](file:///C:/Users/User/OBSIDIA_CONSOLIDATION_P1_TMP/P1_CONSOLIDATION/07_VALIDATION/P1_USAGE_05/21_MATRICE_FONCTIONNELLE_FINALE.json).
16. **État des 27 fonctions approfondies** : 27 suivies et 105 dispositions historiquement démontrées (QUALIFICATION-02) ; 24 exercées en laboratoire `READ_AND_PROPOSE`, 3 partielles liées aux conditions d'exploitation.
17. **Capacités partielles** : confinement WSL sur `DESKTOP-SDOG0EL`, témoin C26 administrativement indépendant (`ACTIVE_WITNESSES = 0`), autorisation souveraine KX108 (`RELEASE = HOLD`).
18. **Limites de construction fonctionnelle** : effets multiobjectifs synthétiques en laboratoire ; candidats jamais appliqués aux dépôts réels.
19. **Limites d'exploitation** : `KX108_ONLY = TRUE`, `RELEASE = HOLD`, `VOIE_B = HOLD`, `ECOM = HOLD`, `C26_QUALIFIEE = FALSE`.
20. **Capacités utilisables immédiatement en `READ_AND_PROPOSE`** : observation multi-chantiers, composition de besoins, détection de conflits `Resources`, optimisation Pareto consultative, construction/test en bac à sable séparé, continuité multi-processus et recalcul sélectif.
