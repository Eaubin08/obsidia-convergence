# RAPPORT DE QUALIFICATION PRODUIT V10

- **Qualification de production** : `NON_QUALIFIEE` (`RELEASE = HOLD`, `FREEZE = HOLD`, `VOIE_B = HOLD`)
- **Addition cumulative des suites** : **Interdite** (`cumulative_summing_disabled = true`)

## Suites distinctes

| Suite | PASS | SKIP | FAIL | Sous-tests | Note |
|---|---:|---:|---:|---:|---|
| AGY Command Center V10 | 65 | 0 | 0 | 0 | 55 historiques V9 + 10 nouveaux V10 |
| Codex 3 BUILD07 | 66 | 22 | 0 | 0 | 22 SKIP = PRE HOLD sans C132/EAH/Binder |
| Codex 3 BUILD08 | 94 | 22 | 0 | 0 | Candidats synthétiques uniquement |
| Codex 3 BUILD09 | 184 | 22 | 0 | 50 | Candidats AST Obsidure `NOT_APPLIED` |

## Causes des 22 SKIP natifs (non réduites au seul EAH)
- **PRE authentique** : `HOLD/RULELESS_VOTE_CANNOT_AUTHORIZE`
- **C132** : Mesures indépendantes C132 manquantes
- **EAH** : Autorisation humaine exacte absente
- **Binder / POST** : Binding absent -> POST retourne `REJECTED` avec 0 appel kernel
