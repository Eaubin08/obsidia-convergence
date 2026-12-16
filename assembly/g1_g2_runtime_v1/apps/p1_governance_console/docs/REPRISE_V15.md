# REPRISE V15 — OBSIDIA P1 REAL CONNECTIVITY

- **Version** : `V15`
- **URL V12/V15** : `http://127.0.0.1:8410/v12` (console historique : `http://127.0.0.1:8410/`)
- **Tests Pytest** : `94 PASS, 0 FAIL, 0 SKIP` (`89` historiques V14 + `5` nouveaux V15 : `test_90` à `test_94`)
- **Playwright V15** : `PLAYWRIGHT_V15_OK: 5 real connectivity journeys verified, 0 errors`
- **MCP réel** : `mcp_client_v15.py` (négociation réelle + découverte outils + appel lecture isolé)
- **API réelle** : `api_client_v15.py` (`httpx` réel + OpenAPI 3.x + garde destinations)
- **Logos SVG locaux** : `55/55` présents dans `frontend_v12/logos/`
- **Invariants** : `KX108_ONLY = TRUE`, `FRONTEND_AUTHORITY = NONE`, `CONSTITUTION_MUTATION = FALSE`, `NO_CLIENT_REAL_EFFECT = TRUE`, `FREEZE = HOLD`, `RELEASE = HOLD`, `VOIE_B = HOLD`
