"""Layer 3: Universal Connection Center & App Governance Adapter (V13 Sections 9–13).

Provides a searchable, filterable catalog of 20 families and 50+ applications,
custom universal connector registration (REST/GraphQL/OpenAPI/MCP/CLI/Webhook/etc.),
and explicit 7-stage status + App Governance (Read / Propose / Prepare / Real Effect HOLD).
Never stores secrets or opens unauthorized external connections.
"""
from __future__ import annotations

from typing import Any

from .provider_auth_v15 import get_official_provider_spec

UNIVERSAL_FAMILIES_20: list[str] = [
    "Commerce et e-commerce",
    "CRM",
    "ERP",
    "Comptabilité et facturation",
    "Paiements",
    "Messagerie",
    "Réseaux sociaux",
    "Marketing",
    "Documents",
    "Stockage",
    "Calendriers",
    "Gestion de projets",
    "Développement",
    "Agents IA",
    "Modèles locaux et distants",
    "Automatisation",
    "Bases de données",
    "Infrastructure",
    "Applications métier",
    "Systèmes physiques",
]

CONNECTION_STAGES_7: list[str] = [
    "Entrée de catalogue",
    "Connecteur construit",
    "Configuration disponible",
    "Authentification requise",
    "Connexion réelle constatée",
    "Capacités qualifiées",
    "Opération autorisée",
]

INTERFACE_TYPES_12: list[str] = [
    "API REST", "GraphQL", "OpenAPI", "MCP", "CLI", "Webhook",
    "Logiciel local", "Script autorisé", "Base de données",
    "Source documentaire", "Adaptateur spécialisé", "Passerelle manuelle",
]

_APP_OPS_BY_NAME: dict[str, list[dict[str, str]]] = {
    "Gmail": [
        {"op": "Consulter les messages", "tier": "LECTURE", "auth": "OAUTH2_SCOPED_NOT_CONNECTED"},
        {"op": "Rechercher", "tier": "LECTURE", "auth": "OAUTH2_SCOPED_NOT_CONNECTED"},
        {"op": "Préparer un brouillon", "tier": "PREPARATION", "auth": "CANDIDATE_ONLY"},
        {"op": "Envoyer un message", "tier": "EFFET_REEL", "auth": "HOLD_EAH_REQUIRED"},
        {"op": "Classer / Archiver", "tier": "EFFET_REEL", "auth": "HOLD_EAH_REQUIRED"},
    ],
    "Shopify": [
        {"op": "Consulter les produits", "tier": "LECTURE", "auth": "API_TOKEN_NOT_CONNECTED"},
        {"op": "Consulter les commandes", "tier": "LECTURE", "auth": "API_TOKEN_NOT_CONNECTED"},
        {"op": "Analyser les stocks", "tier": "PROPOSITION", "auth": "BUILD08_CONSULTATIVE"},
        {"op": "Préparer une modification", "tier": "PREPARATION", "auth": "CANDIDATE_ONLY"},
        {"op": "Préparer une opération commerciale", "tier": "EFFET_REEL", "auth": "HOLD_EAH_REQUIRED"},
    ],
    "GitHub": [
        {"op": "Consulter un dépôt", "tier": "LECTURE", "auth": "LOCAL_OR_TOKEN_READONLY"},
        {"op": "Analyser des fichiers", "tier": "PROPOSITION", "auth": "AST_READONLY"},
        {"op": "Préparer une modification", "tier": "PREPARATION", "auth": "BUILD09_NOT_APPLIED"},
        {"op": "Préparer une intervention", "tier": "EFFET_REEL", "auth": "HOLD_EAH_REQUIRED"},
    ],
}


def _make_app(app_id: str, name: str, family: str, auth_mode: str, stage: str = "Entrée de catalogue", local_available: bool = False) -> dict[str, Any]:
    ops = _APP_OPS_BY_NAME.get(name, [
        {"op": f"Consulter {name}", "tier": "LECTURE", "auth": auth_mode},
        {"op": f"Préparer action {name}", "tier": "PREPARATION", "auth": "CANDIDATE_ONLY"},
        {"op": f"Exécuter action {name}", "tier": "EFFET_REEL", "auth": "HOLD_EAH_REQUIRED"},
    ])
    spec = get_official_provider_spec(app_id)
    logo_slug = app_id.replace("APP-", "").lower()
    return {
        "app_id": app_id,
        "name": name,
        "family": family,
        "logo": f"/static_v12/logos/{logo_slug}.svg",
        "auth_mode": spec.get("auth_type", auth_mode),
        "stage": stage,
        "real_connection_observed": False,
        "local_available": local_available,
        "operations": ops,
        "permissions_required": spec.get("official_scopes", []),
        "scope_status": spec.get("scope_status", "NOT_DOCUMENTED"),
        "external_prerequisites": spec.get("external_prerequisites", []),
        "official_docs_url": spec.get("official_docs_url", ""),
        "generic_http_client_available": bool(spec.get("generic_http_client_available", True)),
        "connector_built": bool(spec.get("connector_built", False)),
        "readiness_state": spec.get("readiness_state", "ENTREE_CATALOGUE_UNIQUEMENT"),
    }


CATALOG_APPS: list[dict[str, Any]] = [
    _make_app("APP-SHOPIFY", "Shopify", "Commerce et e-commerce", "OAuth2 / Store Token"),
    _make_app("APP-WOO", "WooCommerce", "Commerce et e-commerce", "API Key Scoped"),
    _make_app("APP-PRESTA", "PrestaShop", "Commerce et e-commerce", "API Key Scoped"),
    _make_app("APP-HUBSPOT", "HubSpot", "CRM", "OAuth2 Scoped"),
    _make_app("APP-SALESFORCE", "Salesforce", "CRM", "OAuth2 Scoped"),
    _make_app("APP-PIPEDRIVE", "Pipedrive", "CRM", "API Token Scoped"),
    _make_app("APP-ODOO", "Odoo", "ERP", "API Key / XML-RPC"),
    _make_app("APP-SAP", "SAP", "ERP", "OAuth2 / RFC"),
    _make_app("APP-DYNAMICS", "Microsoft Dynamics", "ERP", "OAuth2 Entra"),
    _make_app("APP-GMAIL", "Gmail", "Messagerie", "OAuth2 Scoped"),
    _make_app("APP-OUTLOOK", "Outlook", "Messagerie", "OAuth2 Graph"),
    _make_app("APP-TEAMS", "Teams", "Messagerie", "OAuth2 Graph"),
    _make_app("APP-SLACK", "Slack", "Messagerie", "OAuth2 Bot Token"),
    _make_app("APP-DISCORD", "Discord", "Messagerie", "Bot Token Scoped"),
    _make_app("APP-TELEGRAM", "Telegram", "Messagerie", "Bot Token Scoped"),
    _make_app("APP-WHATSAPP", "WhatsApp Business", "Messagerie", "Meta Cloud Token"),
    _make_app("APP-FB", "Facebook", "Réseaux sociaux", "OAuth2 Meta"),
    _make_app("APP-IG", "Instagram", "Réseaux sociaux", "OAuth2 Meta"),
    _make_app("APP-TIKTOK", "TikTok", "Réseaux sociaux", "OAuth2 TikTok"),
    _make_app("APP-YT", "YouTube", "Réseaux sociaux", "OAuth2 Google"),
    _make_app("APP-LINKEDIN", "LinkedIn", "Réseaux sociaux", "OAuth2 LinkedIn"),
    _make_app("APP-X", "X", "Réseaux sociaux", "OAuth2 X"),
    _make_app("APP-MARKETING", "Campagnes Marketing", "Marketing", "Contrat interne"),
    _make_app("APP-GDRIVE", "Google Drive", "Stockage", "OAuth2 Scoped"),
    _make_app("APP-ONEDRIVE", "OneDrive", "Stockage", "OAuth2 Graph"),
    _make_app("APP-GDOCS", "Google Docs", "Documents", "OAuth2 Scoped"),
    _make_app("APP-GSHEETS", "Google Sheets", "Documents", "OAuth2 Scoped"),
    _make_app("APP-NOTION", "Notion", "Gestion de projets", "OAuth2 / Integration Token"),
    _make_app("APP-MONDAY", "Monday", "Gestion de projets", "API Token"),
    _make_app("APP-JIRA", "Jira", "Gestion de projets", "OAuth2 Atlassian"),
    _make_app("APP-TRELLO", "Trello", "Gestion de projets", "API Key + Token"),
    _make_app("APP-GCAL", "Google Calendar", "Calendriers", "OAuth2 Scoped"),
    _make_app("APP-GITHUB", "GitHub", "Développement", "OAuth2 / Git Local", local_available=True),
    _make_app("APP-GITLAB", "GitLab", "Développement", "OAuth2 / PAT Scoped"),
    _make_app("APP-LOCAL-REPOS", "Dépôts locaux", "Développement", "Accès lecture borné", stage="Connecteur construit", local_available=True),
    _make_app("APP-N8N", "n8n", "Automatisation", "API Key / Webhook"),
    _make_app("APP-MAKE", "Make", "Automatisation", "API Token / Webhook"),
    _make_app("APP-ZAPIER", "Zapier", "Automatisation", "Webhook signé"),
    _make_app("APP-WEBHOOKS", "Webhooks", "Automatisation", "HMAC Signature"),
    _make_app("APP-OLLAMA", "Ollama", "Modèles locaux et distants", "Endpoint local", stage="Configuration disponible", local_available=True),
    _make_app("APP-QWEN", "Qwen", "Modèles locaux et distants", "Modèle local / API"),
    _make_app("APP-LOCAL-AGENTS", "Agents locaux (Python/PS)", "Agents IA", "Exécution locale bornée", stage="Connecteur construit", local_available=True),
    _make_app("APP-EXT-AGENTS", "Agents externes", "Agents IA", "Passerelle documentaire"),
    _make_app("APP-HERMES", "Hermes", "Agents IA", "Passerelle documentaire"),
    _make_app("APP-AGY", "AGY", "Agents IA", "Passerelle documentaire"),
    _make_app("APP-CODEX", "Codex", "Agents IA", "Passerelle documentaire"),
    _make_app("APP-CLAUDE", "Claude", "Agents IA", "Passerelle documentaire"),
    _make_app("APP-STRIPE", "Stripe", "Paiements", "API Key Restricted"),
    _make_app("APP-PAYPAL", "PayPal", "Paiements", "OAuth2 Client"),
    _make_app("APP-COMPTA", "Logiciels comptables", "Comptabilité et facturation", "Export / API"),
    _make_app("APP-FACTURE", "Logiciels de facturation", "Comptabilité et facturation", "API Key"),
    _make_app("APP-SQLITE", "SQLite Local", "Bases de données", "Registre borné", stage="Connecteur construit", local_available=True),
    _make_app("APP-INFRA", "Infrastructure PC1/PC2", "Infrastructure", "Diagnostic non destructif", stage="Connecteur construit", local_available=True),
    _make_app("APP-CUSTOM", "Applications métier", "Applications métier", "Adaptateur candidat"),
    _make_app("APP-PHYS", "Systèmes physiques", "Systèmes physiques", "Qualification C132 requise"),
]


def query_universal_catalog(q: str = "", family: str = "") -> dict[str, Any]:
    ql = (q or "").lower().strip()
    fl = (family or "").lower().strip()
    items = [
        a for a in CATALOG_APPS
        if (not ql or ql in a["name"].lower() or ql in a["family"].lower())
        and (not fl or fl == a["family"].lower())
    ]
    return {
        "schema": "OBSIDIA_P1_UNIVERSAL_CATALOG_V13",
        "families": UNIVERSAL_FAMILIES_20,
        "stages": CONNECTION_STAGES_7,
        "interface_types": INTERFACE_TYPES_12,
        "total_catalog_apps": len(CATALOG_APPS),
        "filtered_count": len(items),
        "apps": items,
        "real_external_connections_opened": 0,
    }


def get_app_by_id(app_id: str) -> dict[str, Any] | None:
    return next((a for a in CATALOG_APPS if a["app_id"] == app_id), None)
