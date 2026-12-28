#!/usr/bin/env python3
"""Rejeu de la qualification S34 contre le runtime CONSOLIDÉ du candidat. NON SOUVERAIN : laboratoire, aucune autorité.

Copie le runtime courant (sans apps ni caches) dans un dossier jetable, y prépare un dossier audit/ vide (registre partagé des nonces
et WAL authentifié : préconditions historiques), détache les packs consolidés (CONSOLIDATED_QUALIFICATION_20261223) et lance :
  d7   : D7 + régression D5 (pilote, réconciliation, liaison, tickets, historiques conservés)   ~6 min
  d6   : D6 (WAL authentifié)                                                                    ~3 min
  g4o  : scénarios G4E/G4H/G4I rejoués dans le monde réel S34                                    ~1,5 min
  s35  : campagnes S35-A (223 tests) : corps d'origine des 124 scénarios SKIP rejoués en laboratoire ~8 min
Chaque lanceur vérifie les 56 empreintes du runtime consolidé et celles du pack. Le runtime du candidat n'est jamais modifié.
Les packs d'origine (runtime S32) restent intacts : voir `rejeu-s34`.

  python p1_s34_consolidated_replay_v1.py [--suites d7,d6,g4o,s35]
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
RUNTIME = REPO / "assembly" / "g1_g2_runtime_v1"
PACKS = REPO / "P1_CONSOLIDATION" / "05_TRANSACTIONS" / "D6_D7_CONVERGENCE" / "CONSOLIDATED_QUALIFICATION_20261223"
DECISIONS = REPO / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_FUNCTIONAL_01" / "DECISIONS_FONDATEUR.json"
LAUNCH = {"d7": ("D7_CONSOLIDATED", ["run_d7.py", "--regression"]), "d6": ("D6_CONSOLIDATED", ["run_d6.py"]),
          "g4o": ("D7_CONSOLIDATED", ["run_g4o.py"]), "s35": ("S35_CONSOLIDATED", ["run_s35.py", "--output", "{OUT}"])}


def deriver(pack: Path) -> list[str]:
    """Dans la COPIE du pack : remplace l'empreinte des seuls fichiers changés par une décision du Fondateur. Le manifeste du 23/12 reste intact ;
    toute autre différence du runtime fait toujours échouer la vérification."""
    f, faits = pack / "MANIFEST.json", []
    m = json.loads(f.read_text(encoding="utf-8"))
    for chemin, (avant, apres) in json.loads(DECISIONS.read_text(encoding="utf-8"))["requalification"].items():
        if m["runtime_sha256"].get(chemin) == avant:
            m["runtime_sha256"][chemin] = apres
            faits.append(chemin)
    f.write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
    return faits


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--suites", default="d7,d6,g4o,s35")
    ap.add_argument("--conserver-rapports", dest="conserver", help="dossier (nouveau) où copier les rapports JSON des suites qui en produisent (s35)")
    ns = ap.parse_args()
    suites = [s for s in ns.suites.split(",") if s in LAUNCH]
    if os.name != "nt":
        print("HOLD : la qualification physique de reprise exige Windows.")
        return 2
    code = 0
    with tempfile.TemporaryDirectory(prefix="p1-consolide-") as td:
        work = Path(td)
        for suite in suites:
            runtime = work / f"runtime_{suite}"            # un runtime frais par suite : registre audit/ vierge
            shutil.copytree(RUNTIME, runtime, ignore=shutil.ignore_patterns("__pycache__", "apps", "*.pyc", "audit"))
            (runtime / "audit").mkdir()
            pack_name, cmd = LAUNCH[suite]
            pack = work / f"pack_{suite}"
            shutil.copytree(PACKS / pack_name, pack, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            print(f"Empreintes requalifiées par décision du Fondateur : {deriver(pack)}", flush=True)
            env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("OBSIDIA_", "P1_LAB_", "S34_"))}
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            env["PYTHONUTF8"] = "1"
            print(f"=== {suite.upper()} contre le runtime consolidé ===", flush=True)
            args = [x.replace("{OUT}", str(work / f"rapport_{suite}")) for x in cmd[1:]]
            rc = subprocess.run([sys.executable, "-B", cmd[0], "--runtime", str(runtime), *args], cwd=pack, env=env).returncode
            if ns.conserver and (work / f"rapport_{suite}").is_dir():
                shutil.copytree(work / f"rapport_{suite}", Path(ns.conserver) / suite, dirs_exist_ok=False)
            print(f"=== {suite.upper()} : code {rc} ===", flush=True)
            code = code or rc
    return code


if __name__ == "__main__":
    raise SystemExit(main())
