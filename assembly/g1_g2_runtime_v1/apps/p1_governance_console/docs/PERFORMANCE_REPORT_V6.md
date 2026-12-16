# Rapport de Performance Détaillé 150 000 Entrées (V6)

- **Protocole** : 3 répétitions sur corpus synthétique de 150 000 entrées (variantes, homonymes, dépendances, états de conservation).
- **Machine** : Windows 11 (`10.0.26300`), Python `3.13.3`, RAM `16107.9 MB` (`Win32:GlobalMemoryStatusEx`).
- **Mesures moyennes observées** :
  - `load_ms` : `561.74 ms`
  - `index_ms` : `95.03 ms`
  - `search_ms` : `16.01 ms`
  - `multicriteria_filter_ms` : `35.05 ms`
  - `pagination_ms` : `0.0209 ms` (slicing mémoire Python, non assimilé à une latence réseau nulle)
  - `export_sample_ms` : `2.933 ms` (`97 529` octets)
  - `import_restart_sample_ms` : `67.342 ms`
- **Qualification** : `is_synthetic_benchmark = true`, `represents_real_capabilities = false`.
