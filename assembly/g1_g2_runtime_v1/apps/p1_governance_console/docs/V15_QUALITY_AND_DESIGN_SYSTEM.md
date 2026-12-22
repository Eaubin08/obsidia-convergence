# RAPPORT QUALITÉ PRODUIT & DESIGN SYSTEM V15

## Qualité Produit (`V15_PRODUCT_QUALITY_REPORT`)
- **Suppression du défaut V13 (`test_connector_lab` mocké)** : aucun résultat prédéfini `CONTRACT_MOCK_CHECK_PASSED` ni faux scope `scope:read:{app_id}`.
- **Vrai client MCP (`mcp_client_v15.py`)** : négociation réelle du protocole MCP, découverte des outils/schémas/ressources/prompts, appel isolé en lecture et erreurs réelles.
- **Vrai client API (`api_client_v15.py`)** : requêtes `httpx` réelles, parsing OpenAPI 3.x JSON/YAML, coffre local `data/secrets_vault.json` hors Git, protection destinations métadonnées.
- **Identifiants officiels (`provider_auth_v15.py`)** : scopes Google/GitHub/Shopify/HubSpot/Odoo/Stripe authentiques, sonde HTTP réelle Ollama (`/api/tags`).

## Design System (`V15_UI_DESIGN_SYSTEM`)
- **5 onglets immédiats** dans le Centre de Connexion (`Applications`, `Serveurs MCP`, `API & Interfaces personnalisées`, `Outils & Exécutants locaux`, `Connexions configurées`).
- **55 logos SVG locaux** (`frontend_v12/logos/*.svg`) sans dépendance CDN externe.
- **Couche de présentation fonctionnelle (`presentation.js`)** : zéro JSON brut dans les parcours ordinaires, preuves accessibles sur demande.
