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
    args = parser.parse_args()

    # Prépare l'index du corpus en arrière-plan : la première question du guide ne l'attend pas.
    import threading

    def _warm_corpus() -> None:
        try:
            from p1_governance_console.adapters import corpus_v16
            corpus_v16.corpus_stats()
        except Exception:  # noqa: BLE001 (le guide reconstruira l'index à la demande)
            pass

    threading.Thread(target=_warm_corpus, name="corpus-warmup", daemon=True).start()

    uvicorn.run(
        "p1_governance_console.backend.api:app",
        host=args.host,
        port=args.port,
        reload=False,
        log_level="info",
    )


if __name__ == "__main__":
    main()
