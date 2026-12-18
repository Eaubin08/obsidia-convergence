#!/usr/bin/env python3
"""Importe en local le code et la documentation d'une branche GitHub dans le corpus (lecture seule).

Passe par le produit local (127.0.0.1) : le jeton GitHub reste dans le coffre, ce script ne le voit jamais.
N'écrit que sous le dossier de sortie, jamais dans le dépôt Git. Bibliothèque standard uniquement.

  python IMPORT_GITHUB_CORPUS.py --repo obsidia-obsidure --ref reconciliation/fixe-20261202
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = "http://127.0.0.1:8413"
OWNER = "Eaubin08"
OUT_ROOT = Path.home() / "ObsidiaCorpus" / "github"
EXT = {".py", ".ts", ".tsx", ".js", ".jsx", ".cjs", ".mjs", ".ps1", ".sh", ".html", ".md", ".txt", ".rst"}
MAX_BYTES = 300_000
SKIP_DIRS = {"node_modules", "dist", "build", "__pycache__", ".git", "artifacts", "vendor", ".venv", "venv", "site-packages", "coverage"}
SKIP_NAMES = re.compile(r"(^\.env|\.pem$|\.key$|\.p12$|\.pfx$|id_rsa|credentials|secret|token)", re.I)
SECRET = re.compile(r"github_pat_|ghp_[A-Za-z0-9]{20}|BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY|sk-[A-Za-z0-9]{20}|AIza[0-9A-Za-z_-]{30}")


def call(endpoint: str, **query) -> dict:
    query["environment"] = "FOUNDER"
    url = f"{BASE}{endpoint}?{urllib.parse.urlencode(query)}"
    request = urllib.request.Request(url, headers={"X-Obsidia-Environment": "FOUNDER"})
    with urllib.request.urlopen(request, timeout=90) as response:
        return json.loads(response.read().decode("utf-8"))


def wanted(path: str, size: int) -> bool:
    parts = path.split("/")
    name = parts[-1]
    if size > MAX_BYTES or ".." in parts or path.startswith("/") or ":" in path:
        return False
    if any(p in SKIP_DIRS or p.startswith(".") for p in parts[:-1]) or SKIP_NAMES.search(name):
        return False
    return ("." + name.rsplit(".", 1)[-1].lower()) in EXT if "." in name else False


def fetch(repo: str, ref: str, path: str) -> tuple[str, str | None, str]:
    for attempt in range(2):
        try:
            data = call(f"/api/v16/github/repositories/{OWNER}/{urllib.parse.quote(repo, safe='')}/contents", path=path, ref=ref)
            return path, data["file"].get("content"), "ok"
        except urllib.error.HTTPError as exc:
            if exc.code in (502, 404) or attempt:
                return path, None, f"http{exc.code}"
        except Exception as exc:  # noqa: BLE001
            if attempt:
                return path, None, type(exc).__name__
    return path, None, "erreur"


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        except Exception:
            pass
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True)
    parser.add_argument("--ref", required=True)
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,100}", args.repo):
        sys.exit("Nom de dépôt invalide.")
    tree = call(f"/api/v16/github/repositories/{OWNER}/{urllib.parse.quote(args.repo, safe='')}/tree", ref=args.ref)
    files = [f for f in tree["files"] if wanted(f["path"], f["size"])]
    target = (OUT_ROOT / args.repo / re.sub(r"[^A-Za-z0-9._-]+", "-", args.ref)).resolve()
    if OUT_ROOT.resolve() not in target.parents:
        sys.exit("Dossier de sortie hors du corpus.")
    print(f"{args.repo} @ {args.ref} : {len(files)} fichiers retenus sur {tree['file_count']} ({sum(f['size'] for f in files) / 1e6:.1f} Mo) → {target}")
    written, skipped, manifest = 0, {"secret": 0, "non-texte/erreur": 0, "chemin": 0}, []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for i, (path, content, status) in enumerate(pool.map(lambda f: fetch(args.repo, args.ref, f["path"]), files), 1):
            if content is None:
                skipped["non-texte/erreur"] += 1
            elif SECRET.search(content):
                skipped["secret"] += 1
            else:
                dest = (target / path).resolve()
                if target not in dest.parents:
                    skipped["chemin"] += 1
                else:
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_text(content, encoding="utf-8")
                    manifest.append({"path": path, "bytes": len(content.encode("utf-8")), "sha256": hashlib.sha256(content.encode("utf-8")).hexdigest()})
                    written += 1
            if i % 200 == 0:
                print(f"  {i}/{len(files)}")
    target.mkdir(parents=True, exist_ok=True)
    (target / "MANIFEST.json").write_text(json.dumps({"repository": f"{OWNER}/{args.repo}", "ref": args.ref, "files": manifest, "skipped": skipped}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"écrits : {written} · écartés : {skipped} · manifeste : {target / 'MANIFEST.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
