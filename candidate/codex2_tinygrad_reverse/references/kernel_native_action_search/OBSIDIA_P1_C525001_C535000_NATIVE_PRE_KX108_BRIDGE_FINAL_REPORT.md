# Rapport final ? C515001?C525000

## Impl?mentation r?elle en laboratoire

Le candidat appelle la CLI et l?agent Obsidure existants dans une copie locale, puis consomme leur proposition par le vrai `CandidatePatchSpec`. L?int?grit? structurelle passe et BUILD P1 g?n?re un plan `PLAN_PROPOSED`. Le patch reste uniquement sous `lab/candidate_patches`. Aucun appel au writer ou ? `apply_proposal` n?est effectu?. La vraie fonction `apply_candidate_patch` est v?rifi?e comme bloqu?e.

Les quatre agents natifs produisent les votes observ?s dans `FOUR_AGENT_SIGMA_TRACE.json`. La qualification Sigma est `SIGMA_ADVISORY_ONLY` avec verdict local `BUILD_BLOCK`; les votes ont `rule_id` vide et aucune mesure ind?pendante attest?e. Le `cmd_execute` r?el renvoie `HOLD_KX108_PRE_AUTHORITY_BINDING_REQUIRED` avant le transport PRE. Le service KX108 n?a pas ?t? sollicit?.

L?objet `OWNER_RECOGNITION_REQUEST.json` porte le digest G575, le blob et commit identifi?s, mais tous les champs de reconnaissance/signature sont nuls et le statut est `PREPARED_NOT_SIGNED`.

## Tests et r?gressions

- Provenance/int?gration/attestation : 6 PASS.
- `test_19` + `test_22` : 2 PASS.
- BUILD P1 cibl?s : 16 PASS.
- P1-C128/C132 : 9 PASS et 6 sous-tests PASS.
- Sigma/KX108 additionnel : 14 PASS.
- Suite native comparable : 37 PASS, 2 SKIP, 1 FAIL de portabilit? conserv?.
- Diff?rentiel C515 : 23 FAIL, 41 PASS, 2 SKIP et 21 sous-tests PASS avant et apr?s; ?chec sets identiques, 0 nouveau FAIL dans le p?rim?tre compar?. Les 22 fixtures ALLOW observent HOLD; l?assertion restante conserve MISSING alors que le laboratoire est AVAILABLE_PINNED.
- CLI `--apply` : code 4, `LEGACY_DIRECT_APPLY_DISABLED`.

Les ?checs ne sont pas masqu?s et aucune attente n?est modifi?e. Le blocage restant est l?absence de signature v?rifiable/attestation propri?taire, d?attestation de mesures ind?pendante et de PRE KX108 authentique.


Les premi?res traces d?essai sont conserv?es : un lancement a d?abord compt? un ?chec suppl?mentaire parce que la copie de r?gression ne contenait pas encore le module synth?se que le test 22 inspecte; ce module exact a ?t? ajout? ? la copie de test uniquement, jamais ex?cut? par l?adaptateur. Une commande initiale pointait vers un fichier de test absent; le lancement corrig? de test_19/test_22 a r?ussi. Voir `lab/raw/RUN_NOTES.json`. `git diff --check` reste ? code 2 pour des espaces de fin pr?existants dans le rollback modifi? avant cette mission.
