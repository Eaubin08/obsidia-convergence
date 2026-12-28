"""Relevé des dépendances réelles du runtime P1. Lecture seule, bibliothèque standard.

Usage : python -I cartographier_dependances.py [fichier_sortie.json]
Un module est « sans appelant produit » quand aucun fichier hors essais ne l'importe ni ne le nomme.
Ce relevé est statique : il ne prouve ni l'exécution, ni l'utilité, ni l'inutilité d'un module.
"""
import ast, collections, json, os, re, sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2] / "assembly" / "g1_g2_runtime_v1"
EXCLUS = {"node_modules", "target", "__pycache__", "dist"}


def essai(p): return p.startswith("tests/") or "/tests/" in p
def console(p): return p.startswith("apps/")


def relever():
    textes = {}
    for dp, dirs, fs in os.walk(RACINE):
        dirs[:] = [d for d in dirs if d not in EXCLUS]
        for f in fs:
            if f.endswith((".py", ".ps1")):
                q = Path(dp) / f
                textes[q.relative_to(RACINE).as_posix()] = q.read_bytes().decode("utf-8-sig", "replace")
    par_nom, par_chemin = collections.defaultdict(set), {}
    for p in textes:
        if p.endswith(".py"):
            par_chemin[p[:-3].replace("/", ".")] = p
            par_nom[Path(p).stem].add(p)
    aretes = collections.defaultdict(set)
    for p, s in textes.items():
        mots = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]{9,}", s))          # imports, import_module("…"), chemins de fichiers
        for m in mots & par_nom.keys():
            if len(par_nom[m]) == 1:
                aretes[p] |= par_nom[m]
        if p.endswith(".py"):
            for n in ast.walk(ast.parse(s)):                               # noms courts : seulement par import explicite
                if isinstance(n, ast.Import):
                    noms = [a.name for a in n.names]
                elif isinstance(n, ast.ImportFrom):
                    base = ".".join(p.split("/")[:-n.level]) if n.level else ""
                    tete = ".".join(x for x in (base, n.module) if x)
                    noms = [tete] + [f"{tete}.{a.name}" for a in n.names]
                else:
                    continue
                for x in noms:
                    if x in par_chemin:
                        aretes[p].add(par_chemin[x])
        aretes[p].discard(p)
    inverse = collections.defaultdict(set)
    for a, bs in aretes.items():
        for b in bs:
            inverse[b].add(a)
    modules = {}
    for p in sorted(textes):
        if essai(p) or p.endswith("__init__.py"):
            continue
        c = inverse[p]
        modules[p] = {"natif": sorted(x for x in c if not essai(x) and not console(x)),
                      "console": sorted(x for x in c if console(x) and not essai(x)),
                      "essais": sorted(x for x in c if essai(x)), "utilise": sorted(b for b in aretes[p] if not essai(b))}
    return modules


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    m = relever()
    sans = [p for p, v in m.items() if not v["natif"] and not v["console"]]
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(json.dumps({"schema": "OBSIDIA_DEPENDANCES_V1", "nature": "releve statique", "modules": m, "sans_appelant_produit": sans}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(len(m), "modules,", len(sans), "sans appelant produit")
