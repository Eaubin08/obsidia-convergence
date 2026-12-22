"""Layer 3: Official Provider Auth Readiness & Authentic Scopes V15 (Sections 11 & 12).

Uses authentic documented scopes and auth mechanisms without fabricating
OAuth URLs, fake tokens, or simulated connections.
"""
from __future__ import annotations

from typing import Any

import httpx

# `connector_built` means a provider-specific client and supported workflows exist.
# Generic HTTP capability is reported separately and never upgrades that status.
OFFICIAL_PROVIDERS: dict[str, dict[str, Any]] = {
    "APP-GMAIL": {
        "provider": "Google Workspace / Gmail API",
        "auth_type": "Google OAuth 2.0 authorization-code flow",
        "official_scopes": ["https://www.googleapis.com/auth/gmail.readonly"],
        "scope_status": "READ_ONLY_SCOPE_SELECTED; USER_CONSENT_REQUIRED",
        "external_prerequisites": ["Google Cloud project with Gmail API enabled", "User-owned OAuth client and consent setup", "Google OAuth verification where required"],
        "official_docs_url": "https://developers.google.com/workspace/gmail/api/auth/scopes",
        "connector_built": True,
        "readiness_state": "OAUTH_CONFIGURATION_REQUIRED",
    },
    "APP-GDRIVE": {
        "provider": "Google Drive API v3",
        "auth_type": "Google OAuth 2.0 authorization-code flow",
        "official_scopes": [],
        "scope_status": "NOT_SELECTED_FOR_AN_OPERATION",
        "external_prerequisites": ["Google Cloud project with Drive API enabled", "User-owned OAuth client and consent setup"],
        "official_docs_url": "https://developers.google.com/drive/api/guides/api-specific-auth",
        "connector_built": False,
        "readiness_state": "OAUTH_FLOW_NOT_IMPLEMENTED",
    },
    "APP-GCAL": {
        "provider": "Google Calendar API v3",
        "auth_type": "Google OAuth 2.0 authorization-code flow",
        "official_scopes": [],
        "scope_status": "NOT_SELECTED_FOR_AN_OPERATION",
        "external_prerequisites": ["Google Cloud project with Calendar API enabled", "User-owned OAuth client and consent setup"],
        "official_docs_url": "https://developers.google.com/workspace/calendar/api/auth",
        "connector_built": False,
        "readiness_state": "OAUTH_FLOW_NOT_IMPLEMENTED",
    },
    "APP-GITHUB": {
        "provider": "GitHub REST / GraphQL API",
        "auth_type": "Fine-grained personal access token or GitHub App installation token",
        "official_scopes": [],
        "scope_status": "FINE_GRAINED_TOKEN_PERMISSIONS_CONFIGURED_IN_GITHUB",
        "external_prerequisites": ["User-created fine-grained personal access token limited to selected repositories with Metadata read and Contents read"],
        "official_docs_url": "https://docs.github.com/en/rest/authentication/permissions-required-for-fine-grained-personal-access-tokens",
        "connector_built": True,
        "readiness_state": "TOKEN_CONFIGURATION_REQUIRED",
    },
    "APP-SHOPIFY": {
        "provider": "Shopify Admin API",
        "auth_type": "Shopify app installation access token",
        "official_scopes": [],
        "scope_status": "SET_BY_USER_APP_INSTALLATION_AND_OPERATION",
        "external_prerequisites": ["Store-specific Shopify app and installed access token", "Merchant approval for the exact access scopes"],
        "official_docs_url": "https://shopify.dev/docs/apps/build/authentication-authorization",
        "connector_built": False,
        "readiness_state": "GENERIC_HTTP_CLIENT_ONLY",
    },
    "APP-HUBSPOT": {
        "provider": "HubSpot APIs",
        "auth_type": "HubSpot Service Key, legacy private app token, or OAuth app token",
        "official_scopes": [],
        "scope_status": "SET_BY_USER_KEY_OR_OAUTH_APP",
        "external_prerequisites": ["HubSpot developer/account configuration and API permission selection"],
        "official_docs_url": "https://developers.hubspot.com/changelog/service-keys",
        "connector_built": False,
        "readiness_state": "GENERIC_HTTP_CLIENT_ONLY",
    },
    "APP-SALESFORCE": {
        "provider": "Salesforce REST API",
        "auth_type": "OAuth connected app",
        "official_scopes": [],
        "scope_status": "NOT_CONFIGURED",
        "external_prerequisites": ["Salesforce org and admin-configured connected app"],
        "connector_built": False,
        "readiness_state": "OAUTH_FLOW_NOT_IMPLEMENTED",
    },
    "APP-NOTION": {
        "provider": "Notion API",
        "auth_type": "Bearer token for an internal integration or OAuth connection",
        "official_scopes": [],
        "scope_status": "ACCESS_GRANTS_AND_PAGE_SHARES_CONFIGURED_IN_NOTION",
        "external_prerequisites": ["User-created integration and access granted to the required pages or data sources"],
        "official_docs_url": "https://developers.notion.com/reference/authentication",
        "connector_built": False,
        "readiness_state": "GENERIC_HTTP_CLIENT_ONLY",
    },
    "APP-ODOO": {
        "provider": "Odoo External JSON-2 / RPC API",
        "auth_type": "Version-dependent Odoo API key and account",
        "official_scopes": [],
        "scope_status": "INSTANCE_VERSION_PLAN_AND_USER_ACCESS_RULES_CONTROL_ACCESS",
        "external_prerequisites": ["Odoo version and hosting plan supporting external API access", "User API key and model/method permissions"],
        "official_docs_url": "https://www.odoo.com/documentation/19.0/developer/reference/external_api.html",
        "connector_built": False,
        "readiness_state": "GENERIC_HTTP_CLIENT_ONLY",
    },
    "APP-N8N": {
        "provider": "n8n Public REST API",
        "auth_type": "Instance-generated API key in X-N8N-API-KEY header",
        "official_scopes": [],
        "scope_status": "INSTANCE_API_KEY_AND_ROLE_PERMISSIONS",
        "external_prerequisites": ["Reachable n8n instance and an API key created by its administrator"],
        "official_docs_url": "https://docs.n8n.io/api/authentication/",
        "connector_built": False,
        "readiness_state": "GENERIC_HTTP_CLIENT_ONLY",
    },
    "APP-FB": {
        "provider": "Meta / Facebook Graph API",
        "auth_type": "Meta app user or page access token",
        "official_scopes": [],
        "scope_status": "PRODUCT_AND_ENDPOINT_PERMISSIONS_NOT_SELECTED",
        "external_prerequisites": ["Meta developer app, selected product, account consent, and any required review"],
        "official_docs_url": "https://developers.facebook.com/docs/graph-api/overview",
        "connector_built": False,
        "readiness_state": "PROVIDER_CONNECTOR_NOT_IMPLEMENTED",
    },
    "APP-IG": {
        "provider": "Instagram Platform APIs",
        "auth_type": "Meta app and Instagram account-specific token flow",
        "official_scopes": [],
        "scope_status": "PRODUCT_AND_ENDPOINT_PERMISSIONS_NOT_SELECTED",
        "external_prerequisites": ["Meta developer app, supported Instagram product/account type, and endpoint permissions"],
        "official_docs_url": "https://developers.facebook.com/docs/instagram-platform/",
        "connector_built": False,
        "readiness_state": "PROVIDER_CONNECTOR_NOT_IMPLEMENTED",
    },
    "APP-TIKTOK": {
        "provider": "TikTok for Developers APIs",
        "auth_type": "TikTok Login Kit OAuth 2.0 authorization code flow",
        "official_scopes": [],
        "scope_status": "SCOPES_REQUIRE_APP_CONFIGURATION_AND_USER_CONSENT",
        "external_prerequisites": ["TikTok developer app, product activation, registered HTTPS redirect URI, and any required scope approval"],
        "official_docs_url": "https://developers.tiktok.com/docs/en/login-kit-web",
        "connector_built": False,
        "readiness_state": "OAUTH_FLOW_NOT_IMPLEMENTED",
    },
    "APP-OLLAMA": {
        "provider": "Ollama local HTTP API",
        "auth_type": "Local HTTP endpoint (default 127.0.0.1:11434)",
        "official_scopes": [],
        "scope_status": "LOCAL_READ_ONLY_PROBE_ONLY",
        "external_prerequisites": ["Ollama service running on the selected local endpoint"],
        "official_docs_url": "https://docs.ollama.com/api/introduction",
        "connector_built": True,
        "readiness_state": "REAL_LOCAL_READ_ONLY_PROBE_AVAILABLE",
    },
}


def get_official_provider_spec(app_id: str) -> dict[str, Any]:
    spec = OFFICIAL_PROVIDERS.get(app_id, {
        "provider": app_id,
        "auth_type": "Authentification fournisseur a definir",
        "official_scopes": [],
        "scope_status": "NOT_DOCUMENTED",
        "external_prerequisites": ["Documentation et identifiants fournisseur requis"],
        "official_docs_url": "",
        "connector_built": False,
        "readiness_state": "ENTREE_CATALOGUE_UNIQUEMENT",
    })
    return {**spec, "generic_http_client_available": True}


def probe_ollama_live(base_url: str = "http://127.0.0.1:11434") -> dict[str, Any]:
    """Real HTTP GET probe against local Ollama /api/tags (no model download, no inference)."""
    try:
        with httpx.Client(timeout=2.0, follow_redirects=False) as client:
            r = client.get(f"{base_url.rstrip('/')}/api/tags")
        if r.status_code == 200:
            data = r.json()
            models = [m.get("name", "") for m in (data.get("models") or [])]
            return {"ok": True, "reachable": True, "models_count": len(models), "models": models, "real_http_probe": True}
        return {"ok": False, "reachable": True, "status_code": r.status_code, "real_http_probe": True}
    except Exception as exc:
        return {"ok": False, "reachable": False, "error": "OLLAMA_UNREACHABLE", "detail": str(exc), "real_http_probe": True}
