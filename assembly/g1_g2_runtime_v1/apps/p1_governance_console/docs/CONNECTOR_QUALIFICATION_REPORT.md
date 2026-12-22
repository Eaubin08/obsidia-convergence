# RAPPORT DE QUALIFICATION DES CONNECTEURS (V13)

- **Catalogue** : `20` familles commerciales, `55` applications, `12` types d'interfaces personnalisables (`API REST`, `GraphQL`, `OpenAPI`, `MCP`, `CLI`, `Webhook`, `Logiciel local`, `Script autorisé`, `Base de données`, `Source documentaire`, `Adaptateur spécialisé`, `Passerelle manuelle`).
- **Échelle en 7 états** : `Entrée de catalogue` → `Connecteur construit` → `Configuration disponible` → `Authentification requise` → `Connexion réelle constatée` → `Capacités qualifiées` → `Opération autorisée`.
- **Sécurité** : `real_external_connections_opened = 0`, refus HTTP `403` de tout mot de passe ou secret brut, aucune exécution client réelle (`NO_CLIENT_REAL_EFFECT = TRUE`).
