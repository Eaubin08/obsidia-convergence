#!/usr/bin/env python3
"""OBSIDIA P1 — activation en terminal des 27 fonctions de la gouvernance (NON SOUVERAIN).

Sans serveur, sans interface. Lit la matrice de maturité (reference/CAPABILITY_MATURITY_MATRIX.csv) et rejoue, dans une COPIE
temporaire du dépôt (le dépôt n'est jamais modifié), les tests du noyau P1 rattachés à chaque fonction
(reference/P1_CLI_ACTIVATION.json). Clé du fondateur et jetons isolés (LOCALAPPDATA/APPDATA vides, variables OBSIDIA_KX108*/KEY*/ENV* retirées).
Ce programme décide de rien : un test réussi n'autorise rien, un test en échec ne prouve pas une panne (voir « lecture » ci-dessous).

  python cli/p1_capacites.py liste                 # les 27 fonctions, leur statut, le nombre de tests reliés
  python cli/p1_capacites.py fiche C04             # preuve observée, limite, sources, tests reliés
  python cli/p1_capacites.py verifier C04          # rejoue les tests de C04
  python cli/p1_capacites.py verifier --tout       # rejoue toutes les fonctions (~1 minute)
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]                       # .../apps/p1_governance_console
MATRIX = HERE / "reference" / "CAPABILITY_MATURITY_MATRIX.csv"
LINKS = HERE / "reference" / "P1_CLI_ACTIVATION.json"
ASSEMBLY = HERE.parents[1]                                       # .../assembly/g1_g2_runtime_v1
REPO = ASSEMBLY.parents[1]
SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "dist"}
SKIP_PREFIX = ("_BACKUP_ORIGINALS", "_EPHEMERAL_CODE_SANDBOX")
LECTURE = ("Lecture : « réussi » = le comportement testé est démontré en bac à sable ; « échec » = à expliquer (souvent un test qui attend un ALLOW du noyau "
           "alors que KX108 répond HOLD tant que le fondateur n'a pas signé) ; « aucune vérification reliée » = fonction non établie ou seulement envisagée.")


def out(t: str = "") -> None:
    print(t)


def rows() -> list[dict]:
    with MATRIX.open(encoding="utf-8-sig", newline="") as f:
        return [{k: (v or "").strip() for k, v in r.items()} for r in csv.DictReader(f)]


def links() -> dict:
    return json.loads(LINKS.read_text(encoding="utf-8"))


def cmd_liste(_a) -> int:
    ln = links()["fonctions"]
    out(f"{'ID':<4} {'tests':>5}  {'statut':<40} fonction")
    for r in rows():
        out(f"{r['id']:<4} {len(ln.get(r['id'], [])):>5}  {r['status_in_P1'][:40]:<40} {r['capability'][:70]}")
    out(f"\n{sum(1 for v in ln.values() if v)} fonctions sur {len(ln)} ont une vérification automatique reliée. Production : HOLD (aucune fonction n'est autorisée).")
    return 0


def _row(cid: str) -> dict | None:
    return next((r for r in rows() if r["id"].upper() == cid.upper()), None)


def cmd_fiche(a) -> int:
    r = _row(a.id)
    if r is None:
        out(f"✗ fonction inconnue : {a.id} (C01 à C27)")
        return 1
    out(f"{r['id']} — {r['capability']}")
    for k, lab in (("domain", "Domaine"), ("status_in_P1", "Statut P1"), ("evidence_observed", "Observé"), ("limit", "Limite"), ("source_documents", "Sources"), ("operational_authorization", "Autorisation opérationnelle")):
        out(f"  {lab} : {r[k]}")
    tests = links()["fonctions"].get(r["id"], [])
    out("  Tests reliés : " + (f"{len(tests)}" if tests else "aucune vérification automatique reliée"))
    for t in tests:
        out(f"    - {t}")
    return 0


def _copie_du_depot(dest: Path) -> Path:
    """Copie du dépôt (fichiers suivis par Git + non suivis utiles) hors sauvegardes : les tests peuvent écrire sans toucher l'original."""
    for dp, dirs, files in os.walk(REPO):
        rel = Path(dp).relative_to(REPO)
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(SKIP_PREFIX)]
        if rel.parts and rel.parts[0] in ("frontend", "frontend_v12", "frontend_product"):
            continue
        for fn in files:
            if Path(dp, fn).stat().st_size > 5_000_000 or fn.endswith((".zip", ".pyc")):
                continue
            tgt = dest / rel / fn
            tgt.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(Path(dp) / fn, tgt)
    return dest / ASSEMBLY.relative_to(REPO)


def _lancer(assembly: Path, tests: list[str], tmp: Path) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("OBSIDIA_KX108", "OBSIDIA_KEY", "OBSIDIA_ENV"))}
    empty = tmp / "_vide"
    empty.mkdir(exist_ok=True)
    env.update(LOCALAPPDATA=str(empty), APPDATA=str(empty), PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
    real_pw = Path(os.environ.get("LOCALAPPDATA", "")) / "ms-playwright"
    # La jonction n'est créée que pour le test navigateur : ailleurs elle ralentirait les tests qui parcourent LOCALAPPDATA (WSL, ETW).
    if os.name == "nt" and any("windows_ui_dom_adapter" in t for t in tests) and real_pw.is_dir() and not (empty / "ms-playwright").exists():   # navigateurs déjà installés : visibles, sans exposer la clé du Fondateur
        subprocess.run(["cmd", "/c", "mklink", "/J", str(empty / "ms-playwright"), str(real_pw)], capture_output=True)
    cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--tb=no", *[f"tests/{t}" for t in tests]]
    p = subprocess.run(cmd, cwd=assembly, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
    o = p.stdout + p.stderr
    c = {k: int(n) for n, k in re.findall(r"(\d+) (passed|failed|error|errors|skipped)", o)}
    return {"passed": c.get("passed", 0), "failed": c.get("failed", 0) + c.get("error", 0) + c.get("errors", 0), "skipped": c.get("skipped", 0),
            "echecs": sorted(set(re.findall(r"^(?:FAILED|ERROR) (\S+)", o, re.M)))}


def cmd_verifier(a) -> int:
    ln = links()["fonctions"]
    cibles = sorted(ln) if a.tout else [a.id.upper()] if a.id else []
    if not cibles:
        out("Indiquez une fonction (C04) ou --tout.")
        return 1
    if any(c not in ln for c in cibles):
        out(f"✗ fonction inconnue : {a.id}")
        return 1
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        out("Copie du dépôt dans un dossier temporaire (l'original n'est pas touché)…")
        assembly = _copie_du_depot(tmp / "depot")
        total_ok = total_ko = 0
        cache: dict[str, dict] = {}
        for cid in cibles:
            tests = ln[cid]
            r = _row(cid)
            titre = f"{cid} — {r['capability'] if r else ''}"[:90]
            if not tests:
                out(f"\n{titre}\n   aucune vérification automatique reliée (statut : {r['status_in_P1'] if r else '?'})")
                continue
            res = _lancer(assembly, tests, tmp)
            total_ok += res["passed"]
            total_ko += res["failed"]
            cache[cid] = res
            out(f"\n{titre}\n   {res['passed']} réussis · {res['failed']} échecs/erreurs · {res['skipped']} ignorés  ({len(tests)} fichiers de tests)")
            for e in res["echecs"][:6]:
                out(f"     ✗ {e.split('/')[-1]}")
            if len(res["echecs"]) > 6:
                out(f"     … {len(res['echecs']) - 6} autres")
        out(f"\nTotal : {total_ok} réussis, {total_ko} échecs/erreurs.\n{LECTURE}")
    return 0 if total_ko == 0 else 2


def main(argv: list[str] | None = None) -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        except Exception:  # noqa: BLE001
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("liste").set_defaults(fn=cmd_liste)
    f = sub.add_parser("fiche"); f.add_argument("id"); f.set_defaults(fn=cmd_fiche)
    v = sub.add_parser("verifier"); v.add_argument("id", nargs="?"); v.add_argument("--tout", action="store_true"); v.set_defaults(fn=cmd_verifier)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())
