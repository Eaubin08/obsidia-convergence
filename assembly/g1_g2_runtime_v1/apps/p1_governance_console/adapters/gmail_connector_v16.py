"""Google OAuth and Gmail read-only connector primitives for P1.

No account is considered connected until Google's real callback has been
exchanged and Gmail users.getProfile has returned the authenticated mailbox.
"""
from __future__ import annotations

import base64
import hashlib
import secrets
from typing import Any
from urllib.parse import urlencode

import httpx


AUTHORIZATION_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
REVOKE_ENDPOINT = "https://oauth2.googleapis.com/revoke"
GMAIL_API = "https://gmail.googleapis.com/gmail/v1"
USERINFO_API = "https://openidconnect.googleapis.com/v1/userinfo"
GMAIL_READONLY_SCOPE = "https://www.googleapis.com/auth/gmail.readonly"
REQUESTED_SCOPES = (GMAIL_READONLY_SCOPE,)


def new_state() -> str:
    return secrets.token_urlsafe(32)


def new_pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).rstrip(b"=").decode("ascii")
    return verifier, challenge


def build_authorization_url(client_id: str, redirect_uri: str, state: str, challenge: str) -> str:
    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "response_mode": "form_post",
        "scope": " ".join(REQUESTED_SCOPES),
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    return f"{AUTHORIZATION_ENDPOINT}?{urlencode(params)}"


def exchange_code(*, code: str, client_id: str, client_secret: str, redirect_uri: str, verifier: str) -> dict[str, Any]:
    response = httpx.post(TOKEN_ENDPOINT, data={
        "code": code,
        "client_id": client_id,
        "client_secret": client_secret,
        "redirect_uri": redirect_uri,
        "grant_type": "authorization_code",
        "code_verifier": verifier,
    }, timeout=15.0, follow_redirects=False)
    return _json_response(response, "GOOGLE_TOKEN_EXCHANGE_FAILED")


def refresh_access_token(*, client_id: str, client_secret: str, refresh_token: str) -> dict[str, Any]:
    response = httpx.post(TOKEN_ENDPOINT, data={
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "grant_type": "refresh_token",
    }, timeout=15.0, follow_redirects=False)
    return _json_response(response, "GOOGLE_TOKEN_REFRESH_FAILED")


def gmail_get(access_token: str, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    response = httpx.get(f"{GMAIL_API}/{path.lstrip('/')}", params=params, headers={
        "Authorization": f"Bearer {access_token}", "Accept": "application/json",
    }, timeout=15.0, follow_redirects=False)
    return _json_response(response, "GMAIL_READ_FAILED")


def revoke_google_token(token: str) -> None:
    response = httpx.post(REVOKE_ENDPOINT, data={"token": token}, timeout=15.0, follow_redirects=False)
    if response.status_code not in (200, 400):
        raise RuntimeError("GOOGLE_TOKEN_REVOCATION_FAILED")


def _json_response(response: httpx.Response, fallback: str) -> dict[str, Any]:
    try:
        payload = response.json()
    except ValueError as exc:
        raise RuntimeError(fallback) from exc
    if response.is_error:
        error = payload.get("error") if isinstance(payload, dict) else None
        # Preserve provider's stable machine error only. Never return body text or token material.
        if error in {"invalid_grant", "invalid_client", "access_denied", "unauthorized_client", "insufficient_scope"}:
            raise RuntimeError(f"{fallback}:{error}")
        raise RuntimeError(fallback)
    if not isinstance(payload, dict):
        raise RuntimeError(fallback)
    return payload


# --- Lecture du corps d'un mail envoyé à soi-même (Fondateur, lecture seule, jamais stocké) -----------
import base64
import html as _html
import re as _re
from email.utils import getaddresses

MAX_BODY_CHARS = 40_000


def is_self_sent(headers: dict[str, str], my_address: str) -> bool:
    """Vrai seulement si l'expéditeur ET tous les destinataires (À, Cc) sont l'adresse du compte."""
    me = my_address.strip().lower()
    if not me:
        return False
    senders = [a.lower() for _, a in getaddresses([headers.get("from", "")]) if a]
    recipients = [a.lower() for _, a in getaddresses([headers.get("to", ""), headers.get("cc", "")]) if a]
    return bool(senders) and bool(recipients) and all(a == me for a in senders + recipients)


def _decode(data: str) -> str:
    try:
        return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)).decode("utf-8", errors="replace")
    except (ValueError, TypeError):
        return ""


def extract_text_body(payload: dict[str, Any]) -> str:
    """Texte brut du mail : partie text/plain, à défaut text/html nettoyé. Aucune pièce jointe n'est lue."""
    plain: list[str] = []
    rich: list[str] = []

    def walk(part: dict[str, Any]) -> None:
        if str(part.get("filename") or ""):
            return  # pièce jointe : ignorée
        mime = str(part.get("mimeType") or "")
        data = str((part.get("body") or {}).get("data") or "")
        if data and mime == "text/plain":
            plain.append(_decode(data))
        elif data and mime == "text/html":
            rich.append(_decode(data))
        for child in part.get("parts") or []:
            if isinstance(child, dict):
                walk(child)

    walk(payload)
    if plain:
        return "\n".join(plain).strip()
    text = _re.sub(r"(?is)<(script|style).*?</\1>", " ", "\n".join(rich))
    text = _re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>", "\n", text)
    text = _html.unescape(_re.sub(r"<[^>]+>", " ", text))
    return _re.sub(r"\n\s*\n+", "\n\n", _re.sub(r"[ \t]+", " ", text)).strip()
