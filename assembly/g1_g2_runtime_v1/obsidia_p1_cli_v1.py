#!/usr/bin/env python3
"""OBSIDIA P1 — point d'entrée unique du terminal (NON SOUVERAIN, aucune autorité).

Réunit les CLI P1 EXISTANTES sans copier leurs moteurs : chaque zone lance la CLI d'origine telle quelle.

  python obsidia_p1_cli_v1.py zones                        # les zones et leur CLI d'origine
  python obsidia_p1_cli_v1.py commandes [--fonction N]     # les 15 fonctionnalités : commande, paramètres, préconditions, limites, preuves
  python obsidia_p1_cli_v1.py organisation overview --input <json> --at <date>   # CLI d'administration produit (BUILD05)
  python obsidia_p1_cli_v1.py admin status                 # CLI d'administration native (fondateur, confiance, Sigma, writer…)
  python obsidia_p1_cli_v1.py gouvernance execute --operation WORLD_ACTION        # CLI native de gouvernance
  python obsidia_p1_cli_v1.py approbation-pre --request … --execution-dir …       # confirmation humaine d'une demande PRE
  python obsidia_p1_cli_v1.py produit etat                 # CLI du produit (serveur local requis)
  python obsidia_p1_cli_v1.py qualification liste|fiche C04|verifier C04          # rejeu des tests par fonction
  python obsidia_p1_cli_v1.py fonctions traducteurs|capacites|workflow|memoire …     # parcours F3, F10, F7, C16
  python obsidia_p1_cli_v1.py rejeu-consolide [--suites d7,d6,g4o]                 # qualification S34 contre le runtime consolidé
  python obsidia_p1_cli_v1.py rejeu-s34 --sources <dossier historique>             # qualification historique S34 dans ses conditions d'origine
  python obsidia_p1_cli_v1.py demo [--pause] [--bac]        # démonstration complète de P1 (dans une copie jetable)

La CLI ne décide rien : KX108 seul décide ; HOLD n'est pas ouvert ; aucune donnée réelle n'est modifiée (la démonstration travaille sur une copie temporaire).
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

RUNTIME = Path(__file__).resolve().parent
REPO = RUNTIME.parents[1]
CONSOLE = RUNTIME / "apps" / "p1_governance_console"
ZONES = {
    "admin": (RUNTIME / "scripts" / "obsidia_p1_admin_cli_v1.py", "Administration native : fondateur, confiance, vérificateurs, Sigma, writer, build, PRE/POST, transaction, C132, règles contextuelles, constitution, create"),
    "organisation": (RUNTIME / "obsidia_product_admin_cli_v1.py", "Parcours d'administration produit en lecture seule (BUILD05) : organisation, acteurs, rôles, affectations, ressources, missions, délégations, revue, rejeu"),
    "gouvernance": (RUNTIME / "obsidia_governance_cli_v1.py", "CLI native de gouvernance : status, sigma-domains, sigma-tooling, merkle, execute, os4-evaluate, os4-registry-evaluate, r8-inspect"),
    "approbation-pre": (RUNTIME / "scripts" / "obsidia_build_pre_approval_cli_v1.py", "Confirmation humaine interactive d'une demande PRE persistée (aucune signature cryptographique prétendue)"),
    "produit": (CONSOLE / "cli" / "obsidia_p1.py", "CLI du produit (serveur local requis : python …/START_P1_PRODUCT.ps1)"),
    "qualification": (CONSOLE / "cli" / "p1_capacites.py", "Fiches des 27 fonctions et rejeu de leurs tests"),
    "fonctions": (RUNTIME / "scripts" / "obsidia_p1_functions_cli_v1.py", "Parcours complets : traducteurs industriels (F3), workflows gouvernés (F7), sélection des capacités (F10), mémoire fractale (C16)"),
    "rejeu-consolide": (RUNTIME / "scripts" / "p1_s34_consolidated_replay_v1.py", "Rejeu de la qualification S34 (D5/D6/D7) et des scénarios G4O contre le runtime CONSOLIDÉ du candidat (56 empreintes vérifiées)"),
    "rejeu-s34": (RUNTIME / "scripts" / "p1_s34_replay_v1.py", "Rejeu de la qualification historique S34 (D5/D6/D7) : reconstitue le runtime S32 épinglé par empreintes puis rejoue les packs (Windows)"),
}


def out(t: str = "") -> None:
    print(t, flush=True)


def lancer(zone: str, argv: list[str], *, cwd: Path | None = None, env: dict | None = None) -> int:
    script = ZONES[zone][0]
    if not script.is_file():
        out(f"✗ CLI d'origine introuvable : {script}")
        return 2
    return subprocess.call([sys.executable, "-X", "utf8", str(script), *argv], cwd=str(cwd or RUNTIME), env=env)


def cmd_zones(_a) -> int:
    for z, (path, desc) in ZONES.items():
        out(f"{z:<16} {desc}\n{'':<16} → {path.relative_to(REPO)}")
    return 0


def cmd_commandes(a) -> int:
    ref = json.loads((RUNTIME / "reference" / "P1_CLI_ENTRYPOINTS.json").read_text(encoding="utf-8")) if (RUNTIME / "reference" / "P1_CLI_ENTRYPOINTS.json").is_file() else json.loads((CONSOLE / "reference" / "P1_CLI_ENTRYPOINTS.json").read_text(encoding="utf-8"))
    for f in ref["fonctionnalites"]:
        if a.fonction and int(a.fonction) != f["n"]:
            continue
        out(f"\n{f['n']:>2}. {f['nom']}")
        out("    États           : " + ", ".join(k.replace("_", " ") for k, v in f.get("etats", {}).items() if v))
        for k, lab in (("fonction_native", "Fonction native"), ("commande", "Commande"), ("parametres", "Paramètres"), ("preconditions", "Préconditions"), ("resultat", "Résultat"), ("limites", "Limites"), ("preuves", "Preuves")):
            out(f"    {lab:<16}: {f[k]}")
    out(f"\n{ref['_lecture']}")
    return 0


def _copie_jetable(dest: Path) -> Path:
    skip = {".git", "__pycache__", "node_modules", ".venv"}
    for dp, dirs, files in os.walk(REPO):
        rel = Path(dp).relative_to(REPO)
        dirs[:] = [d for d in dirs if d not in skip and not d.startswith(("_BACKUP_ORIGINALS", "_EPHEMERAL_CODE_SANDBOX", "run-temp-"))]
        if rel.parts[:2] in (("P1_CONSOLIDATION", "07_VALIDATION"),) and len(rel.parts) > 2 and not rel.parts[2].startswith(("P1_PRODUCT_BUILD05", "P1_PRODUCT_BUILD08", "P1_PRODUCT_BUILD09")):
            dirs[:] = []
            continue
        for fn in files:
            p = Path(dp) / fn
            if fn.endswith((".zip", ".pyc")) or p.stat().st_size > 5_000_000:
                continue
            t = dest / rel / fn
            t.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, t)
    return dest


_PAUSE_DESACTIVEE = False


def _stdin_est_une_console() -> bool:
    """Vrai seulement si l'entrée est un VRAI clavier. Sous Windows, isatty() est vrai pour NUL (entrée redirigée vers rien) : on interroge la console."""
    try:
        if sys.stdin is None or not sys.stdin.isatty():
            return False
        if os.name == "nt":
            import ctypes
            h = ctypes.windll.kernel32.GetStdHandle(-10)
            mode = ctypes.c_uint32()
            return bool(ctypes.windll.kernel32.GetConsoleMode(h, ctypes.byref(mode)))
        return True
    except Exception:  # noqa: BLE001
        return False


def _pause(i: int, total: int, *, interactif: bool | None = None) -> bool:
    """Pause entre deux étapes. Retourne False seulement si l'opérateur veut s'arrêter ('q' ou Ctrl+C).
    Ne bloque jamais : sans clavier, ou si l'entrée se termine, les pauses sont désactivées et la démonstration continue."""
    global _PAUSE_DESACTIVEE
    if _PAUSE_DESACTIVEE:
        return True
    if interactif is None:
        interactif = _stdin_est_une_console()
    if not interactif:
        out("\n   [pause ignorée : l'entrée n'est pas un clavier ; la démonstration continue sans pause]")
        _PAUSE_DESACTIVEE = True
        return True
    try:
        rep = input("\n   [Entrée = étape suivante · q = arrêter la démonstration] ")
    except EOFError:
        out("\n   [fin de l'entrée : les pauses sont désactivées, la démonstration continue]")
        _PAUSE_DESACTIVEE = True
        return True
    except KeyboardInterrupt:
        out("\n   [Ctrl+C : arrêt propre de la démonstration]")
        return False
    return rep.strip().lower() not in {"q", "quit", "stop", "arreter", "arrêter"}


def cmd_demo(a) -> int:
    scen = json.loads((CONSOLE / "reference" / "P1_DEMO_SCENARIO.json").read_text(encoding="utf-8"))
    out("=" * 76 + f"\n{scen['titre']}\n" + "=" * 76)
    out(scen["intro"])
    with tempfile.TemporaryDirectory() as t:
        out("\nCopie jetable du dépôt (aucune donnée réelle n'est modifiée)…")
        sandbox = _copie_jetable(Path(t) / "depot")
        runtime = sandbox / RUNTIME.relative_to(REPO)
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("OBSIDIA_KX108", "OBSIDIA_KEY", "OBSIDIA_ENV"))}
        vide = Path(t) / "_vide"
        vide.mkdir()
        env.update(LOCALAPPDATA=str(vide), APPDATA=str(vide), PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
        bilan = {"ok": 0, "refus_ou_limite": 0, "non_disponible": 0, "nature": {}}
        for i, e in enumerate(scen["etapes"], 1):
            out(f"\n── Étape {i}/{len(scen['etapes'])} — {e['titre']}")
            out(f"   Rôle dans P1 : {e['role']}")
            nature = "NON DÉMONTRÉ" if e.get("indisponible") else e.get("nature", "EXÉCUTÉ")
            out(f"   Nature : {nature}" + (" — fonction native appelée maintenant" if nature == "EXÉCUTÉ" else " — résultat historique ou référentiel LU, rien n'est rejoué ici" if nature == "CONSULTÉ" else ""))
            out(f"   Fonction native appelée : {e['native']}")
            bilan["nature"][nature] = bilan["nature"].get(nature, 0) + 1
            if e.get("indisponible"):
                out(f"   ⚠ Non démontrée ici : {e['indisponible']}")
                bilan["non_disponible"] += 1
            else:
                argv = [x.replace("{INPUT}", str(sandbox / scen["entree_synthetique"])).replace("{LAB}", str(Path(t) / "_lab")) for x in e.get("argv", [])]
                if e.get("code"):
                    cmd, cwd = [sys.executable, "-X", "utf8", "-c", e["code"]], sandbox
                    out("   $ python (appel direct de la fonction native, voir ci-dessus)")
                elif e.get("script"):
                    cmd, cwd = [sys.executable, "-X", "utf8", str(sandbox / e["script"]), *argv], sandbox
                    out("   $ python " + e["script"])
                else:
                    cmd = [sys.executable, "-X", "utf8", str(sandbox / ZONES[e["zone"]][0].relative_to(REPO)), *argv]
                    cwd = runtime
                    out("   $ p1 " + e["zone"] + " " + " ".join(argv)[:200])
                out()
                p = subprocess.run(cmd, cwd=str(cwd), env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
                text = (p.stdout or "") + (p.stderr or "")
                lines = text.strip().splitlines()
                for ln in lines[: e.get("lignes", 18)]:
                    out("   | " + ln[:170])
                if len(lines) > e.get("lignes", 18):
                    out(f"   | … ({len(lines) - e.get('lignes', 18)} lignes de plus)")
                bilan["ok" if p.returncode == 0 else "refus_ou_limite"] += 1
                if p.returncode != 0:
                    bilan.setdefault("refus_par_nature", {})[nature] = bilan.get("refus_par_nature", {}).get(nature, 0) + 1
                if p.returncode != 0:
                    out(f"   (code de sortie {p.returncode} : refus ou précondition non remplie, rapporté tel quel)")
            out(f"\n   → CE QUE CELA REPRÉSENTE : {e['sens']}")
            if e.get("limite"):
                out(f"   → LIMITE / ÉTAT RÉEL : {e['limite']}")
            if a.pause and i < len(scen["etapes"]) and not _pause(i, len(scen["etapes"])):
                bilan["arret_operateur"] = i
                break
        nat = bilan["nature"]
        refus = bilan.get("refus_par_nature", {})
        out("\n" + "─" * 76 + f"\nBILAN — étapes sans refus : {bilan['ok']} ; refus ou limite rapportés : {bilan['refus_ou_limite']} ; non démontrées : {bilan['non_disponible']}.")
        out(f"NATURE DES ÉTAPES — exécutées maintenant : {nat.get('EXÉCUTÉ', 0)} (dont {refus.get('EXÉCUTÉ', 0)} refus légitimes) · consultées (résultats historiques ou référentiels lus, non rejoués) : {nat.get('CONSULTÉ', 0)} · non démontrées : {nat.get('NON DÉMONTRÉ', 0)}.")
        if bilan.get("arret_operateur"):
            out(f"Démonstration arrêtée par l'opérateur après l'étape {bilan['arret_operateur']}.")
        out(scen["bilan"])
    return 0


def main(argv: list[str] | None = None) -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        except Exception:  # noqa: BLE001
            pass
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in ZONES:
        return lancer(argv[0], argv[1:])
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("zones").set_defaults(fn=cmd_zones)
    c = sub.add_parser("commandes"); c.add_argument("--fonction"); c.set_defaults(fn=cmd_commandes)
    d = sub.add_parser("demo"); d.add_argument("--pause", action="store_true"); d.add_argument("--bac", action="store_true", help="(par défaut) copie jetable"); d.set_defaults(fn=cmd_demo)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())
