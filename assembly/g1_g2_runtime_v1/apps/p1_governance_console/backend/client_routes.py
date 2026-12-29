"""Routes authentifiées du service client (P1-FUNCTIONAL-01), ajoutées à l'API EXISTANTE. Aucune règle ici : tout passe par `Service.appeler`."""
from __future__ import annotations

import sys
import threading
from pathlib import Path
from typing import Any, Callable

from fastapi import Body, FastAPI, Header, Request
from fastapi.responses import JSONResponse

_RUNTIME = Path(__file__).resolve().parents[3]
for _p in (str(_RUNTIME / "scripts"), str(_RUNTIME)):                         # le lanceur server.py n'ajoute que apps/ au chemin
    if _p not in sys.path:
        sys.path.insert(0, _p)

PREFIXE = "/api/p1/client"
CORPS_MAX = 4_000_000


class Frontiere:
    """Avant toute route : borne la taille des corps du service client et, en mode « clients seulement », ferme toutes les routes historiques non authentifiées."""

    def __init__(self, inner, clients_only: bool = False):
        self.inner, self.clients_only = inner, clients_only

    async def __call__(self, scope, receive, send):
        if scope["type"] == "websocket" and self.clients_only:
            return await send({"type": "websocket.close", "code": 1008})
        if scope["type"] == "http":
            chemin = scope["path"]
            client = chemin.startswith(PREFIXE + "/")
            if self.clients_only and not client:
                return await JSONResponse({"statut": "REFUS", "raison": "ROUTE_FERMEE_EN_MODE_CLIENT"}, 404)(scope, receive, send)
            if client and scope["method"] == "POST":
                n = dict(scope["headers"]).get(b"content-length", b"")
                if not n.isdigit() or int(n) > CORPS_MAX:                       # taille non annoncée (envoi par morceaux) ou excessive
                    return await JSONResponse({"statut": "REFUS", "raison": "CORPS_TROP_GRAND_OU_NON_ANNONCE"}, 413)(scope, receive, send)
        await self.inner(scope, receive, send)


class PosteLocal:
    """Console locale, non authentifiée : seul ce poste l'atteint. Une page d'un site tiers ouverte dans le navigateur ne doit pas pouvoir lui parler,
    ni par un nom de domaine redirigé vers la boucle locale (Host), ni par une requête intersites (Origin, Sec-Fetch-Site)."""

    LOCAUX = {"localhost", "127.0.0.1", "::1", "tauri.localhost"}

    def __init__(self, inner):
        self.inner = inner

    def _local(self, url: str) -> bool:
        from urllib.parse import urlsplit
        try:
            return (urlsplit(url).hostname or "").lower() in self.LOCAUX
        except ValueError:
            return False

    async def __call__(self, scope, receive, send):
        if scope["type"] in ("http", "websocket"):
            h = {k: v.decode("latin-1") for k, v in scope["headers"]}
            origine = h.get(b"origin")
            admis = self._local("//" + h.get(b"host", "")) and (self._local(origine) if origine is not None else h.get(b"sec-fetch-site") != "cross-site")
            if not admis:
                if scope["type"] == "websocket":
                    return await send({"type": "websocket.close", "code": 1008})
                return await JSONResponse({"statut": "REFUS", "raison": "ORIGINE_ETRANGERE_AU_POSTE"}, 403)(scope, receive, send)
        await self.inner(scope, receive, send)


def enregistrer(app: FastAPI, fabrique: Callable[[], Any], *, clients_only: bool = False) -> None:
    from obsidia_p1_service_store_v1 import Refus
    verrou, garde = threading.Lock(), {}

    def service():
        with verrou:                                                          # créé à la première demande : importer l'API n'écrit rien
            if "s" not in garde:
                garde["s"] = fabrique()
        return garde["s"]

    def repondre(f) -> JSONResponse:
        try:
            return JSONResponse(f())
        except Refus as exc:
            return JSONResponse({"statut": "REFUS", "raison": exc.code, "detail": exc.detail, "execution_authorized": False, "decision_authority": "KX108_ONLY"}, exc.http)

    app.add_middleware(Frontiere, clients_only=clients_only)
    app.state.p1_client_service = service

    def _fermer_service() -> None:
        with verrou:
            s = garde.pop("s", None)
        if s is not None and hasattr(s, "fermer"):
            s.fermer()

    app.router.on_shutdown.append(_fermer_service)

    @app.post(PREFIXE + "/defi")
    def p1_client_defi(request: Request) -> JSONResponse:
        return repondre(lambda: service().defi(source=request.client.host if request.client else "inconnue"))

    @app.post(PREFIXE + "/session")
    def p1_client_session(preuve: dict[str, Any] = Body(...)) -> JSONResponse:
        return repondre(lambda: service().ouvrir_session(preuve))

    @app.post(PREFIXE + "/session/fermer")
    def p1_client_fermer(x_obsidia_session: str = Header(default="")) -> JSONResponse:
        return repondre(lambda: (service().appelant(x_obsidia_session), service().fermer_session(x_obsidia_session))[1])

    @app.post(PREFIXE + "/op/{operation}")
    def p1_client_operation(operation: str, entree: dict[str, Any] = Body(default={}), x_obsidia_session: str = Header(default="")) -> JSONResponse:
        return repondre(lambda: service().appeler(service().appelant(x_obsidia_session), operation, entree))


def service_par_defaut(base_de_donnees: Path):
    from obsidia_p1_client_service_v1 import Service
    return Service(base_de_donnees.parent / "p1_client", magasin=base_de_donnees)
