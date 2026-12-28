# P1 ? Bilan final de r?unification fonctionnelle

- S35-A : **223/223** (r?sultat conserv?, non rejou?).
- B2H1-Q : **22/22**; B2H2A : **40/40** (r?sultats conserv?s, non rejou?s).
- B1 : **10/10**; B2A : **36/36**; B2B : **8/8**; B2C : **15/15**; B2D : **17/17**; B2E : **21/21**; B2F : **63/63**; B2G : **17/17**. B2A?B2G : **177/177**.
- R?gression native conserv?e : **732 PASS, 124 SKIP, 146 sous-tests PASS, 0 ?chec**. Aucun SKIP historique n?a ?t? reconstruit.

La fixture B2B ex?cute le contrat et persiste son r?sultat canonique sur la cible temporaire, transmet `phase_result_dir` puis lie le r?sultat au POST. Les six assertions historiques sont conserv?es : stockage, un seul appel KX108, absence d?ALLOW, neuf mesures, absence d?autorisation, authenticit? du re?u et store C132 toujours ? 9. Aucun nouvel appel de consommation C132. Le moteur n?a pas ?t? modifi?.

D4 : le n?ud `test_c2_pilot::test_c2_seal_tamper_after_translation_quarantines` est PASS dans C2_D4_PILOT (16/16) et attend `APPLY_STATE_UNKNOWN_QUARANTINE`. Cette quarantaine ne d?montre pas un rollback r?ussi.

Prochain jalon original : S5 de `PLAN_DIRECTEUR_P1.md`, conditionnel ? l?existence d?actes humains r?ellement n?cessaires apr?s stabilisation locale; S6 suit. KX108_ONLY; FREEZE=HOLD; RELEASE=HOLD. Aucune attestation ind?pendante, preuve anti-rollback ou autorisation de production n?est revendiqu?e.
