# -*- coding: utf-8 -*-
"""
OBSIDIA UCR-29 — Dedicated FastAPI Launcher for Final Integration Certification
Port: 8011
"""
import os
import sys
from pathlib import Path

BASE_DIR = Path(r"C:\Users\Aubin\source\obsidia-brody-f10x29-isolated-20261121\x143-ucr29-correction-preparation")
EXACT_DIR = BASE_DIR / "exact_canonical_copy"

os.environ["UCR06_SUPPORT_DIR"] = str(BASE_DIR)
os.environ["APP_ENV"] = "dev"
sys.path.insert(0, str(EXACT_DIR))
sys.path.insert(1, str(BASE_DIR))

import uvicorn
from apps.obsidia_api.main import app

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8011, log_level="info")
