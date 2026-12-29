"""P1-OPERATIONAL-01 (O08) : paquet d'exploitation reproductible — construire, installer, mettre à jour, revenir, désinstaller.

Le paquet vient d'un COMMIT, pas d'un dossier de travail : même commit, mêmes octets. Installation dans un dossier choisi, sans droit d'administrateur, sans réseau, sans
service système. Les données vivent hors des versions : mettre à jour, revenir ou désinstaller ne les touche pas. Le paquet contient des sources du noyau : NE PAS LE PUBLIER.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

RT = "assembly/g1_g2_runtime_v1"
SCHEMA = "P1_PAQUET_D_EXPLOITATION_V1"
EXCLUS = (RT + "/tests/", RT + "/candidate_artifacts/", RT + "/apps/p1_governance_console/tests/")
GARDES = (RT + "/tests/integration/test_p1_admin_cli_v1.py",                  # le seul essai embarqué : le rejeu personnel K1
          "candidate/codex2_tinygrad_reverse/references/kernel_native_action_search_index/c515_abi/agent_obsidure.py")      # comparé par l'état de réunification
DOCUMENTS = ("P1_CONSOLIDATION/", "candidate/codex2_tinygrad_reverse/obsidia_codex2/")      # lus par le runtime : constitution, preuves des lots, quarantaine F10, analyseur de Codex 2
V, Q = "P1_CONSOLIDATION/07_VALIDATION/", "P1_CONSOLIDATION/10_S19_F10_CLOSURE_COMPLEMENT/"
JAMAIS = {V + "P1_TRANSLATOR_CODEX1_STRUCTURAL_TRANSFORMATION_ALGEBRA_AND_SHARED_COMPOSITION_20261216/": "corpus de recherche, lu par les seuls outils de campagne", V + "P1_FUNCTIONAL_CLOSURE_REQUAL_20261213/": "bancs d'essai anciens",
          Q + "QUARANTAINE/data/native_memory/": "traces de sessions", Q + "DEMO_ENV/": "environnement de démonstration", Q + "SOURCE_B/": "copie de source"}
NON_LUS = (".pyc", ".zip", ".log", ".png", ".whl", ".tgz")
GROS = 1_000_000
REQUIS = {"cryptography": "signatures et identités de laboratoire", "jsonschema": "contrats"}
FACULTATIFS = {"fastapi": "API locale", "uvicorn": "API locale", "pydantic": "API locale", "httpx": "connecteurs", "mcp": "connecteurs MCP", "docx": "documents produits", "lxml": "traducteurs", "psutil": "mesures de charge", "pytest": "rejeu K1 personnel"}
LANCEUR = '''"""Lanceur P1 : lit la version courante, garde toutes les données dans donnees/, n'ouvre aucun port."""
import json, os, subprocess, sys
from pathlib import Path
R = Path(__file__).resolve().parent
c = json.loads((R / "courant.json").read_text(encoding="utf-8"))
rt = R / "versions" / c["version"] / "assembly" / "g1_g2_runtime_v1"
d = R / "donnees"
env = {**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1", "OBSIDIA_P1_LAB": str(d / "labo"), "LOCALAPPDATA": str(d / "local")}
a = sys.argv[1:]
if a[:2] == ["fonctions", "fondateur"] and "OBSIDIA_P1_CONFIANCE" not in env:
    env["OBSIDIA_P1_CONFIANCE"] = str(Path.home() / "ObsidiaP1Confiance")
raise SystemExit(subprocess.call([sys.executable, "-X", "utf8", str(rt / "obsidia_p1_cli_v1.py"), *a], env=env))
'''


class PaquetRefuse(ValueError):
    pass


def _h(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _canon(v) -> bytes:
    return json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def _garder(n: str, taille: int, code: str) -> bool:
    """Runtime sans ses essais, et documents qu'il lit. Un document de plus de 1 Mo n'entre que si le code le nomme, ou s'il appartient à une livraison BUILD vérifiée en bloc."""
    if n in GARDES:
        return True
    if n.endswith(NON_LUS) or n.startswith((*EXCLUS, *JAMAIS)):
        return False
    if n.startswith(RT + "/"):
        return True
    if not n.startswith(DOCUMENTS) and not ("/" not in n and n.endswith(".md")):
        return False
    return taille <= GROS or "/P1_PRODUCT_BUILD" in n or n.rsplit("/", 1)[-1] in code


def _objets(g, noms: list[str], ids: dict) -> dict:
    """Octets exacts du commit : ni conversion de fins de ligne, ni filtre."""
    b, out, i = g("cat-file", "--batch", entree="".join(ids[n] + "\n" for n in noms).encode()).stdout, {}, 0
    for n in noms:
        f = b.index(b"\n", i)
        t = int(b[i:f].split()[2])
        out[n], i = b[f + 1:f + 1 + t], f + 2 + t
    return out


# ───────────── construire ─────────────
def construire(depot: str | Path, sortie: str | Path, *, commit: str = "HEAD") -> dict:
    """Octets lus dans le commit, sans conversion de fins de ligne ; archive triée, sans date : reproductible sur un autre poste."""
    z = Path(sortie)
    if z.exists():
        raise PaquetRefuse("PAQUET_DEJA_PRESENT")
    g = lambda *a, entree=None: subprocess.run(["git", "--no-optional-locks", "-C", str(depot), *a], input=entree, capture_output=True)  # noqa: E731
    p = g("rev-parse", "--verify", commit + "^{commit}")
    if p.returncode:
        raise PaquetRefuse("COMMIT_INCONNU")
    c, ids, tailles = p.stdout.decode().strip(), {}, {}
    for l in g("ls-tree", "-r", "-l", "-z", "--full-tree", c).stdout.decode("utf-8").split("\0"):
        m = l.split("\t", 1)[0].split()
        if l and m[1] == "blob" and m[0] != "120000":
            ids[l.split("\t", 1)[1]], tailles[l.split("\t", 1)[1]] = m[2], int(m[3])
    sources = [n for n in ids if n.startswith(RT + "/") and n.endswith(".py") and not n.startswith(EXCLUS)]
    if not sources:
        raise PaquetRefuse("RUNTIME_ABSENT_DU_COMMIT")
    fs = _objets(g, sources, ids)
    code = b"\n".join(fs.values()).decode("utf-8", "replace")
    pris = [n for n in ids if _garder(n, tailles[n], code)]
    fs |= _objets(g, [n for n in pris if n not in fs], ids)
    ecartes = [n for n in ids if n.startswith(DOCUMENTS) and n not in fs]
    x = re.search(rb"^VERSION, LISIBLES = (\d+), \(([\d, ]+)\)", fs.get(RT + "/obsidia_p1_service_store_v1.py", b""), re.M)      # ce que CE commit sait lire ; avant la numérotation : schéma 1
    vs, lis = (int(x[1]), [int(y) for y in x[2].split(b",") if y.strip()]) if x else (1, [1])
    corps = {"schema": SCHEMA, "commit": c, "schema_de_la_base": vs, "schemas_lisibles": lis, "python_minimum": [3, 11], "requis": REQUIS, "facultatifs": FACULTATIFS, "fichiers": {n: [len(b), _h(b)] for n, b in sorted(fs.items())}, "exclus": list(EXCLUS), "documents_non_embarques": {"nombre": len(ecartes), "octets": sum(tailles[n] for n in ecartes), "dossiers": JAMAIS, "autres": sorted(n for n in ecartes if not n.startswith(tuple(JAMAIS)))}, "diffusion": "NE_PAS_PUBLIER : contient des sources du noyau", "autorisation_de_production": False}
    m = {**corps, "version": f"p1-{c[:12]}", "sha256": _h(_canon(corps))}
    tmp = z.with_name(z.name + ".partiel")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as a:
        for n, b in [("MANIFESTE_PAQUET.json", json.dumps(m, ensure_ascii=False, indent=1).encode()), *sorted(fs.items())]:
            i = zipfile.ZipInfo(n, (1980, 1, 1, 0, 0, 0))
            i.compress_type, i.create_system = zipfile.ZIP_DEFLATED, 3
            a.writestr(i, b)
    os.replace(tmp, z)
    return {"paquet": z.name, "version": m["version"], "commit": c, "fichiers": len(fs), "octets": z.stat().st_size, "octets_deplies": sum(map(len, fs.values())), "sha256": _h(z.read_bytes()), "manifeste_sha256": m["sha256"]}


def lire_paquet(z: str | Path) -> dict:
    """Tout est vérifié AVANT de déplier : rien d'absent, d'ajouté, de changé, ni de chemin qui sort du dossier."""
    try:
        with zipfile.ZipFile(z) as a:
            m = json.loads(a.read("MANIFESTE_PAQUET.json"))
            noms = [n for n in a.namelist() if n != "MANIFESTE_PAQUET.json"]
            corps = {k: v for k, v in m.items() if k not in ("version", "sha256")}
            if m["schema"] != SCHEMA or _h(_canon(corps)) != m["sha256"] or m["version"] != f"p1-{m['commit'][:12]}":
                raise PaquetRefuse("MANIFESTE_ALTERE")
            if sorted(noms) != sorted(m["fichiers"]) or len(set(noms)) != len(noms):
                raise PaquetRefuse("CONTENU_DIFFERENT_DU_MANIFESTE")
            if any(n.startswith(("/", "\\")) or ".." in n.split("/") or ":" in n or "\\" in n for n in noms):
                raise PaquetRefuse("CHEMIN_INTERDIT")
            if x := [n for n in noms if [len(b := a.read(n)), _h(b)] != m["fichiers"][n]]:
                raise PaquetRefuse("FICHIER_ALTERE:" + x[0])
    except (zipfile.BadZipFile, KeyError, OSError, json.JSONDecodeError) as exc:
        raise PaquetRefuse("PAQUET_ILLISIBLE:" + type(exc).__name__) from exc
    return m


# ───────────── installer ─────────────
def preconditions(m: dict) -> dict:
    present = lambda n: importlib.util.find_spec(n) is not None  # noqa: E731
    return {"python": list(sys.version_info[:3]), "python_suffisant": list(sys.version_info[:2]) >= m["python_minimum"], "requis_absents": [n for n in m["requis"] if not present(n)], "facultatifs_absents": {n: v for n, v in m["facultatifs"].items() if not present(n)}, "git": shutil.which("git") is not None, "bac_a_sable_wsl": shutil.which("wsl") is not None if os.name == "nt" else shutil.which("bwrap") is not None}


def _ecrire(f: Path, v) -> None:
    t = f.with_name(f.name + ".nouveau")
    t.write_text(json.dumps(v, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(t, f)                                                          # l'ancien reste valable jusqu'au dernier instant


def _lire(f: Path):
    return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else None


def _chemins_longs() -> bool:
    if os.name != "nt":
        return True
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\FileSystem") as k:
            return bool(winreg.QueryValueEx(k, "LongPathsEnabled")[0])
    except OSError:
        return False


def _deplier(z: Path, m: dict, r: Path) -> Path:
    n = len(str(r.absolute())) + len(m["version"]) + 20 + max(map(len, m["fichiers"]))
    if n > 259 and not _chemins_longs():
        raise PaquetRefuse(f"CHEMIN_TROP_LONG:{n} ; choisir un dossier plus court, par exemple C:\\P1")
    d, tmp = r / "versions" / m["version"], r / "versions" / (m["version"] + ".partiel")
    if d.exists():
        if ecarts(r, m["version"]):
            raise PaquetRefuse("VERSION_PRESENTE_MAIS_MODIFIEE")
        return d
    if tmp.exists():
        shutil.rmtree(tmp)                                                    # reste d'une installation interrompue, jamais employé
    with zipfile.ZipFile(z) as a:
        for n in ["MANIFESTE_PAQUET.json", *m["fichiers"]]:
            f = tmp / n
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(a.read(n))
    os.replace(tmp, d)
    return d


def ecarts(racine: str | Path, version: str | None = None) -> list[str]:
    r = Path(racine)
    v = version or _lire(r / "courant.json")["version"]
    d = r / "versions" / v
    m = _lire(d / "MANIFESTE_PAQUET.json")
    if m is None:
        return ["MANIFESTE_ABSENT"]
    vus = {f.relative_to(d).as_posix() for f in d.rglob("*") if f.is_file() and "__pycache__" not in f.parts and f.name != "MANIFESTE_PAQUET.json"}
    return [f"ABSENT:{n}" for n in sorted(set(m["fichiers"]) - vus)] + [f"AJOUTE:{n}" for n in sorted(vus - set(m["fichiers"]))] + [f"MODIFIE:{n}" for n, (_, h) in m["fichiers"].items() if n in vus and _h((d / n).read_bytes()) != h]


def installer(paquet: str | Path, racine: str | Path) -> dict:
    z, r = Path(paquet), Path(racine)
    m = lire_paquet(z)
    p = preconditions(m)
    if not p["python_suffisant"] or p["requis_absents"]:
        raise PaquetRefuse("PRECONDITIONS_ABSENTES:" + ",".join(p["requis_absents"] or ["python"]))
    if (r / "courant.json").exists():
        raise PaquetRefuse("DEJA_INSTALLE:utiliser la mise à jour")
    if r.exists() and any(x.name not in ("versions", "donnees") for x in r.iterdir()):
        raise PaquetRefuse("DOSSIER_OCCUPE")
    for x in ("donnees/labo", "donnees/local", "donnees/sauvegardes"):
        (r / x).mkdir(parents=True, exist_ok=True)
    _deplier(z, m, r)
    (r / "p1.py").write_text(LANCEUR, encoding="utf-8", newline="\n")
    (r / "p1.cmd").write_bytes(b'@echo off\r\npython -X utf8 "%~dp0p1.py" %*\r\n')
    _ecrire(r / "courant.json", {"version": m["version"], "commit": m["commit"], "precedentes": [], "installe_a": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
    return {"etat": "INSTALLE", "version": m["version"], "racine": str(r), "preconditions": p, "ecarts": ecarts(r), "autorisation_de_production": False}


def _p1(racine: Path, version: str, code: str, *args: str) -> dict:
    """Exécute le code de CETTE version sur les données de l'installation."""
    rt = racine / "versions" / version / RT
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1", "OBSIDIA_P1_LAB": str(racine / "donnees" / "labo"), "LOCALAPPDATA": str(racine / "donnees" / "local")}
    p = subprocess.run([sys.executable, "-X", "utf8", "-c", "import sys,json;sys.path[:0]=[sys.argv[1],sys.argv[1]+'/scripts']\n" + code, str(rt), *args], cwd=str(rt), env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    l = [x for x in p.stdout.splitlines() if x.startswith("{")]
    return json.loads(l[-1]) if p.returncode == 0 and l else {"erreur": (p.stderr.strip().splitlines() or ["SANS_SORTIE"])[-1][:300]}


_ETAT = "import obsidia_p1_service_maintenance_v1 as M\nfrom obsidia_p1_client_service_v1 import Service\nprint(json.dumps(M.etat(Service(sys.argv[2])),default=str))"
_SAUVE = "import obsidia_p1_service_backup_v1 as B\nfrom obsidia_p1_client_service_v1 import Service\nprint(json.dumps(B.sauvegarder(Service(sys.argv[2]),sys.argv[3]),default=str))"
_MIGRE = "import obsidia_p1_service_maintenance_v1 as M\nfrom obsidia_p1_client_service_v1 import Service\nprint(json.dumps(M.migrer(Service(sys.argv[2]),sys.argv[3]),default=str))"
ETAPES = ("PAQUET_VERIFIE", "DEPLIE", "ETAT_LU", "SAUVEGARDE", "MIGRE", "VERIFIE", "BASCULE")


def mettre_a_jour(paquet: str | Path, racine: str | Path, *, apres=None) -> dict:
    """La version courante reste employable jusqu'à la bascule, qui est le dernier geste. Interrompue, la mise à jour se relance entière. `apres` : point d'arrêt pour les essais."""
    r, z = Path(racine), Path(paquet)
    c = _lire(r / "courant.json")
    if c is None:
        raise PaquetRefuse("PAS_INSTALLE")
    faites: list = []

    def fait(n):
        faites.append(n)
        _ecrire(r / "mise_a_jour.json", {"vers": m["version"], "faites": faites})
        if apres:
            apres(n)
    m = lire_paquet(z)
    if m["version"] == c["version"]:
        return {"etat": "DEJA_A_JOUR", "version": c["version"]}
    p = preconditions(m)
    if not p["python_suffisant"] or p["requis_absents"]:
        raise PaquetRefuse("PRECONDITIONS_ABSENTES:" + ",".join(p["requis_absents"] or ["python"]))
    fait("PAQUET_VERIFIE")
    _deplier(z, m, r)
    fait("DEPLIE")
    base, sauve, mig, e = r / "donnees" / "labo" / "service", None, None, None
    if (base / "service.db").is_file():
        e = _p1(r, m["version"], _ETAT, str(base))
        if e.get("erreur") or not e["integre"] or e["migration"] == "INCOMPATIBLE" or e["travailleurs_actifs"]:
            raise PaquetRefuse("DONNEES_NON_PRETES:" + str(e.get("erreur") or {k: e[k] for k in ("integre", "migration", "travailleurs_actifs")}))
        fait("ETAT_LU")
        sauve = r / "donnees" / "sauvegardes" / f"avant-{m['version']}-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f')}"
        if x := _p1(r, m["version"], _SAUVE, str(base), str(sauve)).get("erreur"):
            raise PaquetRefuse("SAUVEGARDE_IMPOSSIBLE:" + x)
        fait("SAUVEGARDE")
        mig = _p1(r, m["version"], _MIGRE, str(base), str(sauve))
        if mig.get("erreur"):
            raise PaquetRefuse("MIGRATION_REFUSEE:" + mig["erreur"])
        fait("MIGRE")
        e2 = _p1(r, m["version"], _ETAT, str(base))
        if e2.get("erreur") or not e2["integre"] or (e2["compteur"], e2["tete"]) != (e["compteur"], e["tete"]):
            raise PaquetRefuse("DONNEES_CHANGEES_PAR_LA_MISE_A_JOUR")
        fait("VERIFIE")
    _ecrire(r / "courant.json", {**c, "version": m["version"], "commit": m["commit"], "precedentes": [*c["precedentes"], {"version": c["version"], "commit": c["commit"], "sauvegarde": sauve.name if sauve else None}]})
    fait("BASCULE")
    (r / "mise_a_jour.json").unlink()
    return {"etat": "A_JOUR", "de": c["version"], "vers": m["version"], "etapes": faites, "sauvegarde": sauve.name if sauve else None, "migration": mig, "donnees_conservees": e and {"compteur": e["compteur"], "tete": e["tete"]}}


def revenir(racine: str | Path) -> dict:
    """Version précédente, SANS toucher aux données : seulement si elle sait lire la base présente. Sinon, passer par une sauvegarde et sa reconnaissance."""
    r = Path(racine)
    c = _lire(r / "courant.json")
    if not c or not c["precedentes"]:
        raise PaquetRefuse("AUCUNE_VERSION_PRECEDENTE")
    v = c["precedentes"][-1]
    if x := ecarts(r, v["version"]):
        raise PaquetRefuse("VERSION_PRECEDENTE_ALTEREE:" + x[0])
    m, base = _lire(r / "versions" / v["version"] / "MANIFESTE_PAQUET.json"), r / "donnees" / "labo" / "service"
    if (base / "service.db").is_file():
        import sqlite3

        from obsidia_p1_service_store_v1 import version_de
        con = sqlite3.connect(f"file:{(base / 'service.db').as_posix()}?mode=ro", uri=True)
        try:
            s = version_de(con) or 1
        finally:
            con.close()
        if s not in m.get("schemas_lisibles", [1]):
            raise PaquetRefuse(f"BASE_ILLISIBLE_PAR_LA_VERSION_PRECEDENTE:schéma {s} ; restaurer la sauvegarde {v['sauvegarde']} dans un dossier neuf")
    _ecrire(r / "courant.json", {**c, "version": v["version"], "commit": v["commit"], "precedentes": c["precedentes"][:-1]})
    return {"etat": "REVENU", "de": c["version"], "vers": v["version"], "donnees": "INCHANGEES"}


def etat(racine: str | Path) -> dict:
    r = Path(racine)
    c, i = _lire(r / "courant.json"), _lire(r / "mise_a_jour.json")
    if c is None:
        return {"etat": "NON_INSTALLE"}
    x = ecarts(r)
    return {"etat": "MISE_A_JOUR_INTERROMPUE" if i else "MODIFIE" if x else "CONFORME", "version": c["version"], "commit": c["commit"], "precedentes": [p["version"] for p in c["precedentes"]], "ecarts": x[:10], "interrompue": i, "suite": None if not i else "base déjà migrée : relancer la mise à jour avant tout autre usage" if "MIGRE" in i["faites"] else "relancer la mise à jour ; la version courante reste utilisable"}


def desinstaller(racine: str | Path) -> dict:
    """Retire seulement ce que le paquet a posé et qui n'a pas changé. Les données, les sauvegardes et tout fichier modifié ou ajouté restent."""
    r = Path(racine)
    if _lire(r / "courant.json") is None:
        raise PaquetRefuse("PAS_INSTALLE")
    n, gardes = 0, []
    for d in sorted((r / "versions").iterdir()):
        m = _lire(d / "MANIFESTE_PAQUET.json")
        if m is None:
            gardes.append(d.name)
            continue
        for nom, (_, h) in m["fichiers"].items():
            f = d / nom
            if f.is_file() and _h(f.read_bytes()) == h:
                f.unlink()
                n += 1
        for f in list(d.rglob("*.pyc")):
            f.unlink()
        reste = [f.relative_to(r).as_posix() for f in d.rglob("*") if f.is_file() and f.name != "MANIFESTE_PAQUET.json"]
        gardes += reste
        if not reste:
            (d / "MANIFESTE_PAQUET.json").unlink()
        for x in sorted((x for x in d.rglob("*") if x.is_dir()), key=lambda x: -len(x.parts)):
            if not any(x.iterdir()):
                x.rmdir()
        if not any(d.iterdir()):
            d.rmdir()
    if (r / "p1.py").is_file() and (r / "p1.py").read_text(encoding="utf-8") == LANCEUR:
        (r / "p1.py").unlink(), (r / "p1.cmd").unlink(missing_ok=True)
    (r / "courant.json").unlink()
    if not any((r / "versions").iterdir()):
        (r / "versions").rmdir()
    return {"etat": "DESINSTALLE", "fichiers_retires": n, "conserves": gardes[:20], "donnees": "CONSERVEES dans donnees/"}
