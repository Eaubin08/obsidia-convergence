#!/usr/bin/env python3
"""À TAPER PAR VOUS (préfixe « ! ») : autorise les push pendant quelques minutes, puis le garde-fou se referme.

    python hooks/autoriser_push.py            -> 15 minutes
    python hooks/autoriser_push.py 30         -> 30 minutes (60 au maximum)
    python hooks/autoriser_push.py retirer    -> retire l'autorisation tout de suite

Le garde-fou refuse tout appel de l'IA qui nommerait ce fichier : elle ne peut pas se l'accorder.
Ne lève jamais l'interdiction de supprimer les sauvegardes.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

NAME = ".obsidia_allow_push"
f = Path(os.environ.get("OBSIDIA_ALLOW_FILE") or (Path.home() / NAME))
arg = sys.argv[1] if len(sys.argv) > 1 else "15"
if arg.lower() in {"retirer", "stop", "off"}:
    f.unlink(missing_ok=True)
    print("Autorisation de push retirée.")
else:
    minutes = max(1, min(60, int(arg)))
    f.write_text(str(time.time() + minutes * 60), encoding="utf-8")
    print(f"Push autorisé pendant {minutes} minute(s). Pour retirer : python hooks/autoriser_push.py retirer")
