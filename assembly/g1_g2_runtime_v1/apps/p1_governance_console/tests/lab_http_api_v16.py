"""Loopback-only read-only HTTP laboratory for real P1 API connector checks.

This is synthetic fixture data served by a real HTTP server. It exposes no
write operation and binds only to 127.0.0.1. It is not a provider connector.
"""
from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, HTTPServer


class LabHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802 - stdlib handler contract
        if self.path == "/ready":
            body = b'{"ready":true,"fixture":true}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path != "/health":
            self.send_error(404, "LAB_ROUTE_NOT_FOUND")
            return
        if self.headers.get("X-Lab-Key") != "P1-LAB-ONLY":
            self.send_response(401)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(b'{"status":"unauthorized","fixture":true}')
            return
        body = json.dumps({
            "status": "ok",
            "service": "obsidia-p1-http-lab",
            "fixture": True,
            "read_only": True,
        }).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt: str, *args: object) -> None:
        print("LAB_HTTP " + fmt % args, flush=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8430)
    args = parser.parse_args()
    server = HTTPServer(("127.0.0.1", args.port), LabHandler)
    print(f"OBSIDIA_P1_HTTP_LAB_READY http://127.0.0.1:{args.port}/health", flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
