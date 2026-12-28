#!/usr/bin/env python3
"""P1-METADATA-01 / LOT 1 — Conservation Git d'un périmètre, sans toucher à sa branche, son index ni ses fichiers.

    python obsidia_p1_metadata_conservation_v1.py PERIMETRE RACINE DOSSIER_RAPPORT [--ecrire]

Sans --ecrire : audit seul. Avec --ecrire : les fichiers retenus UN PAR UN (aucun `git add`) sont enregistrés dans un commit
rattaché à HEAD, visible seulement sous refs/conservation/metadata-01/PERIMETRE. Une référence existante n'est jamais écrasée.
Les octets sont conservés bruts (aucun filtre CRLF ou LFS), puis relus depuis Git et comparés au fichier par sha256.
"""
import collections
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

CAMPAGNE = re.compile(r"(obsidia_p1_metadata_|/P1_METADATA_01/)")          # les productions de cette campagne ne sont pas du patrimoine à conserver
BRUIT = re.compile(r"(^|/)(\.venv|venv|\.candidate-venv[^/]*|site-packages|__pycache__|node_modules|\.pytest_cache|\.mypy_cache)/")
SECRET = re.compile(rb"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----\s*[A-Za-z0-9+/=]{20}|\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}|sk-(?:ant-|proj-)?[A-Za-z0-9_-]{30,}|AKIA[0-9A-Z]{16}|ya29\.[A-Za-z0-9_-]{20,}|AIza[A-Za-z0-9_-]{35})")
NOM_SENSIBLE = re.compile(r"(?i)(secrets_vault|credentials?\.json$|\.pem$|\.key$|\.pfx$|\.p12$|(^|/)\.env($|\.)|console_registry\.db$|\.sqlite3?(-wal|-shm)?$|\.db$)")
RETENUES = ("SOURCE", "TEST", "PREUVE_OU_REGISTRE", "RAPPORT", "EMPREINTE_ARCHIVE", "CAPTURE", "ARTEFACT_CONSTRUIT", "JOURNAL")


def categorie(p: str, contenu_sensible: bool) -> str:
    b, e = p.rsplit("/", 1)[-1].lower(), os.path.splitext(p)[1].lower()
    if NOM_SENSIBLE.search(p) or contenu_sensible:
        return "SENSIBLE_OU_BASE_LOCALE"
    if "/run-temp-" in "/" + p or e == ".pid":
        return "TEMPORAIRE"
    if e in (".zip", ".7z", ".gz", ".tar", ".bundle"):
        return "ARCHIVE"
    if e == ".log":
        return "JOURNAL"
    if e == ".sha256":
        return "EMPREINTE_ARCHIVE"
    if e in (".py", ".ps1", ".cs", ".js", ".ts", ".tsx", ".css", ".html", ".c", ".rs", ".lean", ".sh", ".csproj", ".toml", ".lock"):
        return "TEST" if e == ".py" and (b.startswith("test_") or "/tests/" in p) else "SOURCE"
    if e in (".json", ".jsonl", ".xml", ".csv", ".diff", ".patch", ".dot"):
        return "PREUVE_OU_REGISTRE"
    if e in (".md", ".txt", ".docx", ".pdf"):
        return "RAPPORT"
    return "CAPTURE" if e in (".png", ".jpg", ".svg") else "ARTEFACT_CONSTRUIT"


def main() -> int:
    nom, racine, rapport = sys.argv[1:4]
    ecrire = "--ecrire" in sys.argv
    env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0"}

    def git(*a, entree=None, e=None) -> bytes:
        return subprocess.run(["git", "-c", "core.longpaths=true", "-C", racine, *a], input=entree, capture_output=True, check=True, env=e or env).stdout

    def noms(*a):
        return [x for x in git(*a).decode("utf-8").split("\0") if x]

    def reel(p):
        f = os.path.abspath(os.path.join(racine, p))
        return "\\\\?\\" + f if os.name == "nt" else f

    def temoin():
        gd = git("rev-parse", "--absolute-git-dir").decode().strip()
        return {"head": git("rev-parse", "HEAD").decode().strip(), "branche": git("branch", "--show-current").decode().strip() or "(détachée)",
                "index_sha256": hashlib.sha256(open(os.path.join(gd, "index"), "rb").read()).hexdigest()}

    avant = temoin()
    etats = {p: "MODIFIE" for p in noms("diff", "--name-only", "-z", "HEAD")}
    etats.update({p: "NON_SUIVI" for p in noms("ls-files", "-o", "--exclude-standard", "-z")})
    ignores = noms("ls-files", "-o", "-i", "--exclude-standard", "-z")
    bruit = [p for p in ignores if BRUIT.search(p)]
    etats.update({p: "IGNORE" for p in ignores if not BRUIT.search(p)})

    etats = {p: e for p, e in etats.items() if not CAMPAGNE.search(p)}

    def lire(it):
        p, etat = it
        if p.endswith("/"):
            return {"p": p, "etat": etat, "categorie": "DEPOT_GIT_IMBRIQUE"}
        try:
            b = open(reel(p), "rb").read()
        except FileNotFoundError:
            return {"p": p, "etat": "SUPPRIME", "categorie": "SUPPRIME"}
        c = categorie(p, bool(SECRET.search(b)))
        return {"p": p, "etat": etat, "categorie": c, "taille": len(b), "sha256": hashlib.sha256(b).hexdigest()}
    with ThreadPoolExecutor(8) as ex:
        lignes = sorted(ex.map(lire, etats.items()), key=lambda r: r["p"])
    # Un fichier ignoré n'est retenu que s'il porte une preuve ou une source (ex. JSON masqué par le motif *token*, journal *.log), jamais une sortie de compilation.
    retenus = [r for r in lignes if r["categorie"] in RETENUES and not (r["etat"] == "IGNORE" and (r["categorie"] not in ("SOURCE", "TEST", "PREUVE_OU_REGISTRE", "JOURNAL") or re.search(r"/(bin|obj)/", r["p"])))]
    for r in lignes:
        r["conserve_dans_git"] = False
    ref = f"refs/conservation/metadata-01/{nom.lower()}"
    commit, ecarts = None, []
    if ecrire:
        if subprocess.run(["git", "-C", racine, "rev-parse", "-q", "--verify", ref], capture_output=True).returncode == 0:
            print(f"Refus : {ref} existe déjà (jamais écrasée).")
            return 2
        oids = git("hash-object", "-w", "--no-filters", "--stdin-paths", entree="".join(r["p"] + "\n" for r in retenus).encode("utf-8")).decode().split()
        assert len(oids) == len(retenus)
        with tempfile.TemporaryDirectory() as t:
            e = {**env, "GIT_INDEX_FILE": os.path.join(t, "index")}
            git("read-tree", "HEAD", e=e)
            modes = {l.split("\t", 1)[1]: l.split()[0] for l in git("ls-files", "-s", "-z", e=e).decode("utf-8").split("\0") if l}
            git("update-index", "-z", "--index-info", entree=b"".join(f"{modes.get(r['p'], '100644')} {o}\t{r['p']}\0".encode("utf-8") for r, o in zip(retenus, oids)), e=e)
            arbre = git("write-tree", e=e).decode().strip()
        msg = f"P1-METADATA-01 : conservation du périmètre {nom} ({len(retenus)} fichiers non commités, sélection explicite)\n\nInstantané local ; branche, index et fichiers du périmètre inchangés ; aucune fusion.\n\nCo-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>\n"
        commit = git("commit-tree", arbre, "-p", avant["head"], entree=msg.encode("utf-8")).decode().strip()
        git("update-ref", ref, commit, "0" * 40)
        flux = git("cat-file", "--batch", entree="".join(f"{o}\n" for o in oids).encode())      # relecture depuis Git
        i = 0
        for r, o in zip(retenus, oids):
            j = flux.index(b"\n", i)
            n = int(flux[i:j].split()[2])
            if hashlib.sha256(flux[j + 1:j + 1 + n]).hexdigest() != r["sha256"]:
                ecarts.append(r["p"])
            r["blob"], r["conserve_dans_git"] = o, True
            i = j + 2 + n
    apres = temoin()
    syn = collections.defaultdict(lambda: [0, 0])
    for r in lignes:
        s = syn[f"{r['etat']} / {r['categorie']}"]
        s[0] += 1
        s[1] += r.get("taille", 0)
    corps = {"schema": "P1_METADATA_CONSERVATION_V1", "perimetre": nom, "racine": racine, "avant": avant, "apres": apres, "perimetre_inchange": avant == apres, "reference": ref if commit else None,
             "commit_de_conservation": commit, "fichiers_conserves": len(retenus) if commit else 0, "relus_conformes": len(retenus) - len(ecarts) if commit else 0, "ecarts_de_relecture": ecarts,
             "ignores_de_bruit_non_examines": len(bruit), "synthese": {k: {"fichiers": v[0], "octets": v[1]} for k, v in sorted(syn.items())},
             "non_conserves_dans_git_laisses_en_place": sum(not r["conserve_dans_git"] for r in lignes), "fichiers": lignes}
    os.makedirs(rapport, exist_ok=True)
    import gzip
    synthese = {k: v for k, v in corps.items() if k != "fichiers"}
    with open(os.path.join(rapport, f"CONSERVATION_{nom}.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(synthese, f, ensure_ascii=False, indent=1)
    with open(os.path.join(rapport, f"CONSERVATION_{nom}_FICHIERS.jsonl.gz"), "wb") as f:
        f.write(gzip.compress("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in lignes).encode("utf-8"), mtime=0))
    print(json.dumps(synthese, ensure_ascii=False, indent=1))
    return 0 if avant == apres and not ecarts else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
