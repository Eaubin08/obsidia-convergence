"""Uvicorn launcher for P1 Universal Governance Console V1."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import uvicorn

# Ensure assembly/g1_g2_runtime_v1/apps is importable
_APPS_DIR = Path(__file__).resolve().parents[2]
if str(_APPS_DIR) not in sys.path:
    sys.path.insert(0, str(_APPS_DIR))

from p1_governance_console.config.console_config import load_config


def main() -> None:
    cfg = load_config()
    parser = argparse.ArgumentParser(description="Start OBSIDIA P1 Universal Governance Console V1")
    parser.add_argument("--host", default=cfg.get("host", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(cfg.get("port", 8410)))
    parser.add_argument("--clients-seulement", action="store_true", help="n'ouvre que le service client authentifié (/api/p1/client) ; toutes les routes de la console locale sont fermées")
    args = parser.parse_args()
    if args.host not in ("127.0.0.1", "localhost", "::1") and not args.clients_seulement:
        parser.error("hors de ce poste, seule l'option --clients-seulement est admise : la console locale n'est pas authentifiée")
    if args.clients_seulement:
        from p1_governance_console.backend.api import create_app
        uvicorn.run(create_app(clients_only=True), host=args.host, port=args.port, log_level="info")
        return

    from p1_governance_console.backend.api import app
    from p1_governance_console.backend.client_routes import PosteLocal
    uvicorn.run(
        PosteLocal(app),
        host=args.host,
        port=args.port,
        reload=False,
        log_level="info",
    )


if __name__ == "__main__":
    main()
