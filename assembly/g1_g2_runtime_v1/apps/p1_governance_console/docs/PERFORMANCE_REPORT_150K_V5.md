# Rapport de Performance — Inventaire Synthétique 150 000 Entrées (V5)

- **Endpoint / Fonction** : `GET /api/heritage/benchmark-150k` (`benchmark_150k_synthetic_inventory`)
- **Avertissement** : `is_synthetic_benchmark = true`, `represents_real_capabilities = false`. Ne constitue pas une validation de 150 000 fonctionnalités réelles.
- **Mesures observées sur PC1** :
  - `total_entries` : `150 000`
  - `matched_count` (`q=sym_149`) : `1 111`
  - `load_ms` : `209.67 ms`
  - `search_ms` : `13.01 ms`
  - `pagination_ms` (`offset=0, limit=50`) : `0.0 ms`
