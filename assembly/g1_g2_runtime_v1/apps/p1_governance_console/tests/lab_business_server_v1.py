"""Serveur de laboratoire à données métiers FICTIVES, en lecture seule. Mêmes données par deux portes réelles : HTTP (boucle locale, contrat OpenAPI servi) et MCP (stdio).

Ce n'est le connecteur d'aucun fournisseur. `--etat 2` sert un état plus tardif, pour comparer deux relevés.
"""
from __future__ import annotations

import argparse
import json

ETATS = {
    1: {"commandes": [{"ref": "CMD-1", "client": "Alba", "montant": 420, "etat": "ouverte"}, {"ref": "CMD-2", "client": "Brio", "montant": 90, "etat": "ouverte"}, {"ref": "CMD-3", "client": "Cima", "montant": 1300, "etat": "livree"}],
        "machines": [{"ref": "PRESSE-03", "etat": "marche", "temperature": 71.5}, {"ref": "FOUR-01", "etat": "marche", "temperature": 640.0}],
        "comptes": [{"compte": "a.martin", "actif": True, "permissions": ["commandes.lire", "commandes.ecrire"]}, {"compte": "l.durand", "actif": True, "permissions": ["commandes.lire"]}, {"compte": "ancien.prestataire", "actif": True, "permissions": ["commandes.ecrire"]}],
        "composants": [{"nom": "outil-factures", "version": "1.2.0", "licence": "interne", "depend_de": ["lecteur-csv"]}, {"nom": "lecteur-csv", "version": "0.9.1", "licence": "interne", "depend_de": []}]}}
ETATS[2] = {**ETATS[1], "commandes": [{**ETATS[1]["commandes"][0], "etat": "livree"}, ETATS[1]["commandes"][1], {"ref": "CMD-4", "client": "Alba", "montant": 700, "etat": "ouverte"}],
            "machines": [{**ETATS[1]["machines"][0], "etat": "arret", "temperature": 96.0}, ETATS[1]["machines"][1]]}
CLE = "P1-LAB-ONLY"                                                           # valeur d'essai publique, pas un secret
OPENAPI = {"openapi": "3.0.0", "info": {"title": "laboratoire métier", "version": "1"},
           "paths": {**{"/" + n: {"get": {"operationId": n + ".lister", "responses": {"200": {"content": {"application/json": {"schema": {"type": "array"}}}}}}} for n in ETATS[1]}, "/commandes/annuler": {"post": {"operationId": "commandes.annuler", "responses": {}}}}}


def http(port: int, etat: int) -> None:
    from http.server import BaseHTTPRequestHandler, HTTPServer

    class H(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            n = self.path.strip("/")
            ok = self.headers.get("X-Lab-Key") == CLE
            code, v = (200, OPENAPI) if n == "openapi.json" else (401, {"erreur": "cle"}) if not ok else (200, ETATS[etat][n]) if n in ETATS[etat] else (404, {"erreur": "route"})
            b = json.dumps(v, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def log_message(self, *a) -> None:
            pass
    s = HTTPServer(("127.0.0.1", port), H)
    print(json.dumps({"adresse": f"http://127.0.0.1:{s.server_port}"}), flush=True)
    s.serve_forever()


def mcp(etat: int) -> None:
    import logging

    from mcp.server.fastmcp import FastMCP
    logging.disable(logging.INFO)
    m = FastMCP("p1-lab-metier")
    for n in ETATS[etat]:
        m.tool(name=n + ".lister", description="lecture seule, données fictives")(lambda n=n: {"lignes": ETATS[etat][n]})
    m.run(transport="stdio")


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--mcp", action="store_true"), a.add_argument("--port", type=int, default=0), a.add_argument("--etat", type=int, default=1, choices=sorted(ETATS))
    x = a.parse_args()
    mcp(x.etat) if x.mcp else http(x.port, x.etat)
