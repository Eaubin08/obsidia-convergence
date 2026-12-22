# RAPPORT D'INTÉGRATION BUILD10 (V13)

- **Statut BUILD10 réel** : `BUILD10_VERIFIED` (`17/17` artefacts vérifiés par SHA-256 dans `P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD10/`).
- **Statut reçu BUILD10** : `BUILT_SYNTHETIC_LINKAGE_ONLY; CONSTITUTIONAL_CLOSURE_NOT_ESTABLISHED`.
- **Suites rapportées par BUILD10** : `267 PASS` (régression) + `15 PASS` (nouveaux), `22 SKIP`, `50 subtests PASS`, `0 FAIL`.
- **Compteurs conservés séparément** :
  - `99` articles + `6` dispositions = `105` entrées constitutionnelles
  - `12` décisions constituantes (`D1–D12`)
  - `3` lois structurelles, `3` règles natives, `5` invariants mathématiques
  - `10` invariants runtime `BUILD07`
  - `9` règles de mesure `C132` candidates (**non promues** en mesures indépendantes)
- **Appel natif raccordé** : `POST /api/v13/build10/link-operation` -> `CANDIDATE_LINKAGE_ONLY`, `constitutional_applicability = NOT_EVALUATED`, `authorizing = false`, `execution_requested = false`.
