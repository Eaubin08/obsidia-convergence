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


def certificat_refuse(cert: str | None, cle: str | None) -> str | None:
    """Motif de refus, ou None. Vérifie au DÉMARRAGE seulement : présence, correspondance de la clé, dates. Le renouvellement se fait par remplacement puis redémarrage."""
    if not cert or not cle:
        return "--tls-cert et --tls-cle vont ensemble"
    import datetime
    import ssl
    from cryptography import x509
    try:
        c = x509.load_pem_x509_certificate(Path(cert).read_bytes())
        ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER).load_cert_chain(cert, cle, password=lambda: b"")
    except (OSError, ValueError, ssl.SSLError):
        return "certificat ou clé illisible, ou qui ne vont pas ensemble"
    j = datetime.datetime.now(datetime.timezone.utc)
    if not c.not_valid_before_utc <= j < c.not_valid_after_utc:
        return f"certificat hors de sa période de validité ({c.not_valid_before_utc:%Y-%m-%d} au {c.not_valid_after_utc:%Y-%m-%d})"
    if c.not_valid_after_utc - j < datetime.timedelta(days=14):
        print(f"AVERTISSEMENT : le certificat expire le {c.not_valid_after_utc:%Y-%m-%d}", file=sys.stderr)
    return None


def main() -> None:
    cfg = load_config()
    parser = argparse.ArgumentParser(description="Start OBSIDIA P1 Universal Governance Console V1")
    parser.add_argument("--host", default=cfg.get("host", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(cfg.get("port", 8410)))
    parser.add_argument("--clients-seulement", action="store_true", help="n'ouvre que le service client authentifié (/api/p1/client) ; toutes les routes de la console locale sont fermées")
    parser.add_argument("--tls-cert", help="certificat (PEM) ; obligatoire hors de ce poste")
    parser.add_argument("--tls-cle", help="clé privée (PEM) du certificat, sans phrase de passe")
    args = parser.parse_args()
    if args.host not in ("127.0.0.1", "localhost", "::1") and not args.clients_seulement:
        parser.error("hors de ce poste, seule l'option --clients-seulement est admise : la console locale n'est pas authentifiée")
    tls = {}
    if args.tls_cert or args.tls_cle:
        if defaut := certificat_refuse(args.tls_cert, args.tls_cle):
            parser.error(defaut)
        tls = {"ssl_certfile": args.tls_cert, "ssl_keyfile": args.tls_cle}
    elif args.host not in ("127.0.0.1", "localhost", "::1"):
        parser.error("hors de ce poste, le chiffrement est exigé : --tls-cert et --tls-cle (sans eux, les sessions circuleraient en clair)")
    if args.clients_seulement:
        from p1_governance_console.backend.api import create_app
        uvicorn.run(create_app(clients_only=True), host=args.host, port=args.port, log_level="info", **tls)
        return

    from p1_governance_console.backend.api import app
    from p1_governance_console.backend.client_routes import PosteLocal
    uvicorn.run(
        PosteLocal(app),
        host=args.host,
        port=args.port,
        reload=False,
        log_level="info",
        **tls,
    )


if __name__ == "__main__":
    main()
