#!/usr/bin/env python3
"""Rejeu de la qualification historique S34 (D5/D6/D7) dans ses conditions d'origine. NON SOUVERAIN : lecture/lab, aucune autorité.

1. Reconstitue le runtime S32 épinglé par empreintes (MANIFEST.json des packs S34) à partir de sources HISTORIQUES existantes
   (dépôt courant, imports/, sauvegardes, archives BEFORE.zip des promotions) : aucun fichier n'est écrit ni inventé ;
   une empreinte qui ne correspond pas est signalée et le rejeu s'arrête.
2. Copie les packs hors du runtime (exigence « pack détaché ») et lance run_d6.py puis run_d7.py avec --regression (Windows).

  python p1_s34_replay_v1.py --sources <dossier> [--sources …] [--reconstruire-seulement]
Les protections ne sont pas retirées ; les tests historiques « SKIP » du baseline officiel restent des SKIP dans la suite officielle :
ce rejeu qualifie les scénarios de remplacement S34 (voir LIRE_MOI_D7 : « zéro SKIP officiel levé »).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
RUNTIME = REPO / "assembly" / "g1_g2_runtime_v1"
LABS = REPO / "P1_CONSOLIDATION" / "05_TRANSACTIONS" / "D6_D7_CONVERGENCE"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def reconstruire(dest: Path, sources: list[Path], pinned: dict) -> dict:
    shutil.copytree(RUNTIME, dest, ignore=shutil.ignore_patterns("__pycache__", "apps"))
    need = {rel: h for rel, h in pinned.items() if not (dest / rel).is_file() or sha((dest / rel).read_bytes()) != h}
    trouves: dict[str, str] = {}
    roots = [REPO, *sources]
    for root in roots:
        for dp, dn, fn in os.walk(root):
            dn[:] = [d for d in dn if d not in (".git", "node_modules", "__pycache__")]
            for f in fn:
                p = Path(dp) / f
                if f.endswith(".py") and len(trouves) < len(need):
                    try:
                        if p.stat().st_size > 3_000_000:
                            continue
                        h = sha(p.read_bytes())
                    except OSError:
                        continue
                    for rel, hh in need.items():
                        if h == hh and rel not in trouves:
                            trouves[rel] = str(p)
                            (dest / rel).parent.mkdir(parents=True, exist_ok=True)
                            shutil.copyfile(p, dest / rel)
                elif f.endswith(".zip") and len(trouves) < len(need) and p.stat().st_size < 700_000_000:
                    try:
                        with zipfile.ZipFile(p) as zf:
                            for i in zf.infolist():
                                n = i.filename.replace("\\", "/")
                                for rel, hh in need.items():
                                    if rel not in trouves and (n == rel or n.endswith("/" + rel)) and i.file_size < 3_000_000:
                                        data = zf.read(i)
                                        if sha(data) == hh:
                                            trouves[rel] = f"{p}!{i.filename}"
                                            (dest / rel).parent.mkdir(parents=True, exist_ok=True)
                                            (dest / rel).write_bytes(data)
                    except (zipfile.BadZipFile, OSError):
                        pass
    return {"a_remplacer": list(need), "trouves": trouves}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sources", action="append", default=[], help="dossier supplémentaire où chercher les versions historiques (sauvegardes, worktrees…)")
    ap.add_argument("--reconstruire-seulement", action="store_true")
    a = ap.parse_args(argv)
    d7 = LABS / "P1_S34_D7_C2_NEGATIVE_TERMINAL_LAB"
    pinned = json.loads((d7 / "MANIFEST.json").read_text(encoding="utf-8"))["runtime_sha256"]
    with tempfile.TemporaryDirectory(prefix="p1-s32-runtime-") as t:
        runtime = Path(t) / "runtime"
        r = reconstruire(runtime, [Path(s) for s in a.sources], pinned)
        bad = [rel for rel, h in pinned.items() if not (runtime / rel).is_file() or sha((runtime / rel).read_bytes()) != h]
        print(f"Runtime S32 reconstitué : {len(pinned) - len(bad)}/{len(pinned)} empreintes conformes ; {len(r['trouves'])} fichiers retrouvés dans des sources historiques.")
        for rel, src in r["trouves"].items():
            print(f"   {rel}  <-  {src}")
        if bad:
            print("✗ Fichiers non retrouvés (dépendance manquante, rien n'est inventé) :", ", ".join(bad))
            return 2
        if a.reconstruire_seulement:
            return 0
        if os.name != "nt":
            print("✗ Les tests physiques exigent Windows.")
            return 2
        packs = Path(t) / "packs"
        packs.mkdir()
        for name, src in (("D6", LABS / "P1_S34_D6_C2_AUTHENTICATED_WAL_LAB"), ("D7", d7)):
            shutil.copytree(src, packs / name)
        ok = True
        for name, script in (("D6", "run_d6.py"), ("D7", "run_d7.py")):
            print(f"\n=== Rejeu {name} (+ régression D5) ===", flush=True)
            env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("OBSIDIA_", "PYTEST_", "S34_", "P1_LAB_", "GIT_"))}
            p = subprocess.run([sys.executable, "-B", script, "--runtime", str(runtime), "--regression"], cwd=packs / name, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
            lignes = [ln for ln in (p.stdout or "").splitlines() if "KERNEL_TRACE" not in ln]
            for ln in lignes:
                if ln.startswith(("D5_", "D6_", "D7_", "S32_", "CHECKED_", "LAB_")) or " passed" in ln:
                    print("  ", ln[:160])
            print(f"   code de sortie : {p.returncode}")
            ok = ok and p.returncode == 0
    print("\nRejeu S34 :", "RÉUSSI" if ok else "ÉCHEC")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
