"""Séparation effective des espaces Fondateur et Client, côté service.

Le sélecteur de l'interface ne crée aucun droit. L'espace Fondateur exige une clé locale créée au lancement
(fichier lisible par la seule session Windows) échangée contre un témoin HttpOnly. Une requête sans ce témoin,
ou déclarée CLIENT, n'atteint que la liste fermée des routes Client.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, urlsplit

LOCAL_HOSTS = {"127.0.0.1", "localhost", "[::1]"}

# Routes accessibles à l'espace Client. Tout le reste est réservé au Fondateur.
CLIENT_ROUTES: tuple[tuple[str, str], ...] = (
    ("GET", r"/api/health"),
    ("*", r"/api/access/.*"),
    ("*", r"/api/client/.*"),
    ("*", r"/api/v13/nova(/.*)?"),
    ("GET", r"/api/v13/connectors/catalog"),
    ("*", r"/api/v14/apps/[^/]+/governance"),
    ("*", r"/api/v15/(mcp|api-client)/.*"),
    ("*", r"/api/v16/github/.*"),
    ("*", r"/api/v16/gmail/.*"),
    ("*", r"/api/v16/resources"),
    ("*", r"/api/v16/projects"),
    ("*", r"/api/v16/composition(/.*)?"),
    ("GET", r"/api/v16/organization/.*"),
    ("*", r"/api/v16/workflows/.*"),
    ("*", r"/api/v16/build/.*"),
    ("*", r"/api/v16/build06/lab-demo"),
    ("*", r"/api/v16/build09/.*"),
    ("*", r"/api/v16/build10/.*"),
    ("POST", r"/api/v16/build11/resource-admission"),
    ("GET", r"/api/v16/guide/status"),
    ("POST", r"/api/v16/guide/ask"),
    ("GET", r"/api/v16/capability-matrix"),
    ("GET", r"/api/v16/kx108/status"),
    ("POST", r"/api/v16/sigma/tooling-advisory"),
    ("POST", r"/api/governed/execute-attempt"),
    ("GET", r"/api/v8/constitution/.*"),
    ("GET", r"/api/v9/constitution/.*"),
    ("GET", r"/api/v10/constitution/.*"),
    ("POST", r"/api/workflows/validate"),
    ("POST", r"/api/v12/compare-strategies"),
)
_COMPILED = [(m, re.compile(p + r"\Z")) for m, p in CLIENT_ROUTES]


def client_may(method: str, path: str) -> bool:
    return any((m == "*" or m == method) and rx.match(path) for m, rx in _COMPILED)


class FounderAccess:
    """Clé locale du Fondateur et témoins de session. La clé n'est jamais journalisée ni renvoyée."""

    def __init__(self, key: str):
        if len(key) < 32:
            raise ValueError("FOUNDER_KEY_TOO_SHORT")
        self._key = key.encode()
        self.cookie_name = "obsidia_founder_" + hashlib.sha256(self._key).hexdigest()[:8]
        self._sessions: set[str] = set()

    @classmethod
    def from_file(cls, path: str | Path) -> "FounderAccess":
        p = Path(path)
        if not p.exists():
            p.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w", encoding="ascii") as fh:
                fh.write(secrets.token_urlsafe(48))
        return cls(p.read_text(encoding="ascii").strip())

    def open(self, key: str) -> str | None:
        if not hmac.compare_digest(str(key or "").encode(), self._key):
            return None
        witness = secrets.token_urlsafe(32)
        self._sessions.add(witness)
        return witness

    def close(self, witness: str) -> None:
        self._sessions.discard(witness)

    def valid(self, headers: dict[bytes, bytes]) -> bool:
        direct = headers.get(b"x-obsidia-founder-key", b"")
        if direct and hmac.compare_digest(direct, self._key):
            return True
        return self.witness(headers) in self._sessions

    def witness(self, headers: dict[bytes, bytes]) -> str:
        for part in headers.get(b"cookie", b"").decode("latin-1").split(";"):
            name, _, value = part.strip().partition("=")
            if name == self.cookie_name:
                return value
        return ""


def same_origin(headers: dict[bytes, bytes]) -> bool:
    """Refuse les appels venus d'une autre page (autre port compris) et les noms d'hôte détournés."""
    host = headers.get(b"host", b"").decode("latin-1").lower()
    name = host.rsplit(":", 1)[0] if not host.endswith("]") else host
    if name not in LOCAL_HOSTS:
        return False
    origin = headers.get(b"origin", b"").decode("latin-1").lower()
    return not origin or urlsplit(origin).netloc == host


class SpaceGuard:
    """Intergiciel ASGI : applique la séparation à toutes les routes /api, historiques comprises."""

    def __init__(self, app: Any, access: FounderAccess, on_client_write: Callable[[str, str, int], None] | None = None):
        self.app, self.access, self.on_client_write = app, access, on_client_write

    async def __call__(self, scope, receive, send):
        if scope["type"] not in {"http", "websocket"}:
            return await self.app(scope, receive, send)
        path = scope["path"]
        if not (path.startswith("/api") or path in {"/docs", "/redoc", "/openapi.json"}):
            return await self.app(scope, receive, send)
        headers = dict(scope.get("headers") or [])
        method = scope.get("method", "GET")
        if not same_origin(headers):
            return await self._refuse(scope, receive, send, "ORIGIN_REFUSED")
        founder = self.access.valid(headers)
        declared = headers.get(b"x-obsidia-environment", b"").decode("latin-1").strip().upper()
        query = parse_qs(scope.get("query_string", b"").decode("latin-1"))
        asks_founder = declared == "FOUNDER" or any(v.upper() == "FOUNDER" for v in query.get("environment", []))
        if founder and declared != "CLIENT":
            return await self.app(scope, receive, send)
        # À partir d'ici : espace Client (ou personne non identifiée).
        if scope["type"] == "websocket" or not client_may(method, path):
            return await self._refuse(scope, receive, send, "FOUNDER_SPACE_ONLY")
        if asks_founder and not path.startswith("/api/access/"):
            return await self._refuse(scope, receive, send, "FOUNDER_SPACE_ONLY")
        if method in {"POST", "PUT", "PATCH", "DELETE"}:
            body, more = b"", True
            while more:
                message = await receive()
                if message["type"] == "http.disconnect":
                    return
                body += message.get("body", b"")
                more = message.get("more_body", False)
                if len(body) > 8_000_000:
                    return await self._refuse(scope, receive, send, "REQUEST_TOO_LARGE", 413)
            try:
                payload = json.loads(body) if body else {}
            except ValueError:
                payload = {}
            if isinstance(payload, dict) and str(payload.get("environment", "")).upper() == "FOUNDER":
                return await self._refuse(scope, receive, send, "FOUNDER_SPACE_ONLY")
            sent = False

            async def replay():
                nonlocal sent
                if not sent:
                    sent = True
                    return {"type": "http.request", "body": body, "more_body": False}
                return await receive()

            status = 0

            async def watch(message):
                nonlocal status
                if message["type"] == "http.response.start":
                    status = message["status"]
                await send(message)

            await self.app(scope, replay, watch)
            if self.on_client_write and not path.startswith("/api/access/"):
                self.on_client_write(method, path, status)
            return
        await self.app(scope, receive, send)

    @staticmethod
    async def _refuse(scope, receive, send, reason: str, status: int = 403):
        if scope["type"] == "websocket":
            await receive()
            await send({"type": "websocket.close", "code": 4403, "reason": reason})
            return
        body = json.dumps({"detail": {"reason": reason}}).encode()
        await send({"type": "http.response.start", "status": status, "headers": [(b"content-type", b"application/json")]})
        await send({"type": "http.response.body", "body": body})
