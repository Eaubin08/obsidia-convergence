"""Layer 3: Official Provider Auth Readiness & Authentic Scopes V15 (Sections 11 & 12).

Uses authentic documented scopes and auth mechanisms without fabricating
OAuth URLs, fake tokens, or simulated connections.
"""
from __future__ import annotations

from typing import Any

import httpx

OFFICIAL_PROVIDERS: dict[str, dict[str, Any]] = {
    "APP-GMAIL": {
        "provider": "Google Workspace / Gmail API",
        "auth_type": "OAuth 2.0 (Authorization Code + PKCE)",
        "official_scopes": [
            "https://www.googleapis.com/auth/gmail.readonly",
            "https://www.googleapis.com/auth/gmail.compose",
            "https://www.googleapis.com/auth/gmail.modify",
        ],
        "external_prerequisites": [
            "Projet Google Cloud avec Gmail API activée",
            "Identifiant client OAuth 2.0 configuré",
            "Écran de consentement OAuth validé",
        ],
        "connector_built": False,
        "readiness_state": "CONFIGURATION_EXTERNE_REQUISE",
    },
    "APP-GDRIVE": {
        "provider": "Google Drive API v3",
        "auth_type": "OAuth 2.0 (Authorization Code + PKCE)",
        "official_scopes": [
            "https://www.googleapis.com/auth/drive.readonly",
            "https://www.googleapis.com/auth/drive.file",
        ],
        "external_prerequisites": ["Projet Google Cloud avec Drive API activée", "OAuth Client ID"],
        "connector_built": False,
        "readiness_state": "CONFIGURATION_EXTERNE_REQUISE",
    },
    "APP-GCAL": {
        "provider": "Google Calendar API v3",
        "auth_type": "OAuth 2.0 (Authorization Code + PKCE)",
        "official_scopes": [
            "https://www.googleapis.com/auth/calendar.readonly",
            "https://www.googleapis.com/auth/calendar.events",
        ],
        "external_prerequisites": ["Projet Google Cloud avec Calendar API activée", "OAuth Client ID"],
        "connector_built": False,
        "readiness_state": "CONFIGURATION_EXTERNE_REQUISE",
    },
    "APP-GITHUB": {
        "provider": "GitHub REST / GraphQL API",
        "auth_type": "Fine-grained Personal Access Token ou GitHub App OAuth",
        "official_scopes": ["repo", "read:user", "read:org"],
        "external_prerequisites": ["Jeton PAT borné ou GitHub App installée"],
        "connector_built": True,
        "readiness_state": "DISPONIBLE_VIA_CLIENT_API_ET_GIT_LOCAL",
    },
    "APP-SHOPIFY": {
        "provider": "Shopify Admin API",
        "auth_type": "Shopify Custom App Admin API Access Token / OAuth 2.0",
        "official_scopes": ["read_products", "read_orders", "read_inventory"],
        "external_prerequisites": ["Boutique Shopify", "App privée/Custom App avec Admin API Token"],
        "connector_built": True,
        "readiness_state": "DISPONIBLE_VIA_CLIENT_API_SI_TOKEN",
    },
    "APP-HUBSPOT": {
        "provider": "HubSpot CRM API v3",
        "auth_type": "Private App Access Token / OAuth 2.0",
        "official_scopes": ["crm.objects.contacts.read", "crm.objects.deals.read"],
        "external_prerequisites": ["Compte HubSpot", "Private App Token ou OAuth App"],
        "connector_built": True,
        "readiness_state": "DISPONIBLE_VIA_CLIENT_API_SI_TOKEN",
    },
    "APP-SALESFORCE": {
        "provider": "Salesforce REST API",
        "auth_type": "OAuth 2.0 Connected App",
        "official_scopes": ["api", "refresh_token"],
        "external_prerequisites": ["Org Salesforce", "Connected App Consumer Key/Secret"],
        "connector_built": False,
        "readiness_state": "CONFIGURATION_EXTERNE_REQUISE",
    },
    "APP-NOTION": {
        "provider": "Notion API",
        "auth_type": "Internal Integration Token / Public OAuth 2.0",
        "official_scopes": ["read_content", "insert_content"],
        "external_prerequisites": ["Workspace Notion", "Internal Integration Secret partagé sur les pages"],
        "connector_built": True,
        "readiness_state": "DISPONIBLE_VIA_CLIENT_API_SI_TOKEN",
    },
    "APP-ODOO": {
        "provider": "Odoo External API (JSON-RPC / REST)",
        "auth_type": "API Key utilisateur Odoo",
        "official_scopes": ["sale.order:read", "stock.quant:read", "account.move:read"],
        "external_prerequisites": ["Instance Odoo accessible", "Clé API utilisateur"],
        "connector_built": True,
        "readiness_state": "DISPONIBLE_VIA_CLIENT_API_SI_TOKEN",
    },
    "APP-STRIPE": {
        "provider": "Stripe API",
        "auth_type": "Restricted API Key (rk_live_ / rk_test_)",
        "official_scopes": ["rak_charge_read", "rak_invoice_read"],
        "external_prerequisites": ["Compte Stripe", "Clé restreinte en lecture seule"],
        "connector_built": True,
        "readiness_state": "DISPONIBLE_VIA_CLIENT_API_SI_TOKEN",
    },
    "APP-N8N": {
        "provider": "n8n REST API & Webhooks",
        "auth_type": "X-N8N-API-KEY Header",
        "official_scopes": ["workflow:read", "execution:read"],
        "external_prerequisites": ["Instance n8n locale ou distante", "Clé API n8n"],
        "connector_built": True,
        "readiness_state": "DISPONIBLE_VIA_CLIENT_API",
    },
    "APP-MAKE": {
        "provider": "Make API / Webhooks",
        "auth_type": "API Token Header",
        "official_scopes": ["scenarios:read"],
        "external_prerequisites": ["Organisation Make", "Token API"],
        "connector_built": False,
        "readiness_state": "CONFIGURATION_EXTERNE_REQUISE",
    },
    "APP-OLLAMA": {
        "provider": "Ollama Local HTTP API",
        "auth_type": "Localhost HTTP (http://127.0.0.1:11434)",
        "official_scopes": ["GET /api/tags (inventaire modèles)"],
        "external_prerequisites": ["Service Ollama local démarré sur le port 11434"],
        "connector_built": True,
        "readiness_state": "SONDE_HTTP_LOCALE_DISPONIBLE",
    },
}


def get_official_provider_spec(app_id: str) -> dict[str, Any]:
    return OFFICIAL_PROVIDERS.get(app_id, {
        "provider": app_id,
        "auth_type": "Authentification fournisseur à définir",
        "official_scopes": [],
        "external_prerequisites": ["Documentation et identifiants fournisseur requis"],
        "connector_built": False,
        "readiness_state": "ENTREE_CATALOGUE_UNIQUEMENT",
    })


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
