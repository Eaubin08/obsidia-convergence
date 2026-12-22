# INTÉGRATION WORKFLOWS, ESPACE FONDATEUR & PARCOURS V15

## Intégration Workflows (`V15_WORKFLOW_CONNECTOR_INTEGRATION_REPORT`)
- Les outils MCP découverts et les opérations API enregistrées sont directement sélectionnables dans `#wf-conn-tool-sel` de l'éditeur de workflow (`Mes Opérations & Processus`), avec ajout d'étape (`#wf-add-tool-step`).

## Espace Fondateur (`V15_FOUNDER_CONNECTIVITY_REPORT`)
- Le Fondateur dispose du même socle MCP, API, sonde HTTP Ollama (`/api/v15/ollama/probe`), exécutants locaux et passerelles documentaires sans interruption des campagnes actives (`PC2 Brody`, `Codex 1/2/3`).

## Parcours Navigateur (`V15_BROWSER_USER_JOURNEYS`)
- **Commande exécutée** : `START_P1_CONSOLE.ps1 -Restart` + `playwright_v15_check.py 8410`
- **Résultat** : **`PLAYWRIGHT_V15_OK: 5 real connectivity journeys verified, 0 errors`**
- **Captures** : `docs/screenshots_v15/` (`01_apps_logos.png`, `02_gmail_auth_readiness.png`, `03_mcp_real_discovery.png`, `04_api_real_http.png`, `05_workflow_connected_tools.png`).
