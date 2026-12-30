# LOT U46 — CAPITALISATION DES RÉSULTATS MÉTIER

Les résultats produits par les moteurs conservent leur nature exacte :
- `OBSERVES` : lectures réelles du dépôt et des registres en lecture seule.
- `CALCULES` : sorties de `MoteurGrapheCalcul`, `RES.placer`, `reprendre_etape2_nouveau_processus`.
- `SYNTHETIQUES` : métriques de laboratoire multiobjectifs (`effets_synthetiques = True`).
- `PROPOSES` : plans `Resources` (`PROPOSE`) et propositions de gouvernance.
- `TESTES` / `QUALIFIES` : préparations Obsidure (`EP.prepare`).
- `AUTORISES` / `APPLIQUES` : **aucun** (`KX108_ONLY = TRUE`, `RELEASE = HOLD`).
