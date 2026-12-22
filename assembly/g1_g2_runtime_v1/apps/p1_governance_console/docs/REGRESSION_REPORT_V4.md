# Rapport de Régression & Qualification par Module (V4)

## Résultats des tests
- **Suite pytest complète** : `24 passed in 14.65s` (19 tests V3 conservés et rejoués + 5 suites V4 couvrant les 20 scénarios).
- **Contrôle visuel Playwright (Edge headless)** : `14 views verified, 0 errors`, captures enregistrées dans `docs/screenshots/`.
- **Boot environnement propre** (`VERIFY_CLEAN_ENV_BOOT.ps1`) : `CLEAN_ENV_BOOT_VERIFIED`.

## Qualification par module
| Module | Niveau réel |
|---|---|
| Direction des missions & Contrats versionnés | `Exécution isolée démontrée` |
| Contrôleur de retours & Événements structurés | `Exécution isolée démontrée` |
| Orchestration locale (Python / PowerShell) | `Exécution isolée démontrée` |
| Atelier de réunification & Matrice 7 états | `Exécution isolée démontrée` |
| Adaptateur reçus réels Brody | `Adaptateur connecté` (`SOURCE_ABSENTE` sur PC1) |
| Runtime natif G1/G2 & Merkle 4A1 & IR L2 | `Capacité native disponible` |
| Convergence Codex 3 | `Adaptateur connecté` (lecture seule) |
| Ragnarok / Ollama / Claude / Hermes / Qwen / MCP | `Fonctionnalité non construite` / `NOT_CONNECTED` |
