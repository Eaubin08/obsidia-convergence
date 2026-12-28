"""Programmes de campagne S35-B retrouvés (P1-METADATA-03) : run_s35b1 (trois révisions) et run_s35b2a à run_s35b2g.

Ils préparaient et qualifiaient des correctifs du runtime. Ce sont des PROGRAMMES DE CAMPAGNE, pas des fonctions du produit : le résultat des correctifs est déjà dans P1.
Les sources sont conservées dans P1_METADATA_03/PROGRAMMES_S35. Le rejeu exige l'archive d'origine (données, correctifs), lue sans être modifiée et extraite dans un dossier temporaire.
"""
from __future__ import annotations

import hashlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath

RUNTIME = Path(__file__).resolve().parent
DOSSIER = RUNTIME.parents[1] / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_METADATA_03" / "PROGRAMMES_S35"
ARCHIVE = Path.home() / "Downloads" / "P1_REUNIFICATION_INTEGRALE_20261213.zip"
# harnais (empreinte) → paquet d'origine, sha256 du paquet, programme visé, tests attendus
HARNAIS = {
    "6e8a80e4": ("P1_S35_B1_NATIVE_BASELINE_REPAIR", "0e8e1a02596d", "run_s35b1.py (révision initiale)", 10),
    "116170d0": ("P1_S35_B1_R1_NATIVE_BASELINE_REPAIR", "1a64d89a32a2", "run_s35b1.py (R1)", 16),
    "23693969": ("P1_S35_B1_R2_NATIVE_BASELINE_REPAIR", "5dc5bef385d8", "run_s35b1.py (R2, conservée dans P1)", 20),
    "f4962bab": ("P1_S35_B2A_NATIVE_SOURCE_INTEGRATION", "52d5ecdab043", "run_s35b2a.py (initiale)", 7),
    "3819e4ad": ("P1_S35_B2A_R1_NATIVE_SOURCE_INTEGRATION", "fdbad0fc33fb", "run_s35b2a.py (R1)", 19),
    "c2d911ae": ("P1_S35_B2A_DIFFERENTIAL_RECONCILIATION", "36a4e205b422", "run_s35b2a_diagnostic.py", 14),
    "83db3fa7": ("P1_S35_B2A_R2_CONTEXT_RESTORE", "3251b702709e", "run_s35b2a_r2.py", 8),
    "653fd7b3": ("P1_S35_B2A_R3_F10_CONTEXT_RESTORE", "a5d7cf9e22a4", "run_s35b2a_r3.py", 17),
    "418c121e": ("P1_S35_B2B_NATIVE_POST_TRANSPORT", "3ffd4b9f5ad0", "run_s35b2b.py", 5),
    "09ab7636": ("P1_S35_B2C_NATIVE_PRE_K1_EVIDENCE", "088928770d38", "run_s35b2c.py", 5),
    "4087b02c": ("P1_S35_B2D_NATIVE_PHASE_CONTRACT", "afdd64337d5a", "run_s35b2d.py", 6),
    "bfb53c88": ("P1_S35_B2E_NATIVE_PHASE_RULE_CANDIDATES", "a86fd7e691f4", "run_s35b2e.py", 7),
    "ec93ac8d": ("P1_S35_B2F_NATIVE_WRITER_CAPABILITY", "1f795f8bf6fb", "run_s35b2f.py", 7),
    "93c1e860": ("P1_S35_B2G_NATIVE_WRITER_K1_SHARED_RESERVATION", "6ae3013bf665", "run_s35b2g.py", 6),
}


class ArchiveError(ValueError):
    pass


def paquets(archive: Path) -> dict[str, bytes]:
    voulus = {v[0]: v[1] for v in HARNAIS.values()}
    out = {}
    with zipfile.ZipFile(archive) as z:
        for n in z.namelist():
            nom = PurePosixPath(n).stem
            if n.endswith(".zip") and nom in voulus:
                b = z.read(n)
                if not hashlib.sha256(b).hexdigest().startswith(voulus[nom]):
                    raise ArchiveError("PAQUET_DIFFERENT_DE_LA_REFERENCE:" + nom)
                out[nom] = b
    if set(out) != set(voulus):
        raise ArchiveError("PAQUETS_ABSENTS:" + ",".join(sorted(set(voulus) - set(out))))
    return out


def extraire(paquet: bytes, vers: Path) -> None:
    vers = vers.resolve()
    with zipfile.ZipFile(io.BytesIO(paquet)) as z:
        for m in z.infolist():
            if m.is_dir():
                continue
            cible = (vers / m.filename).resolve()
            if vers not in cible.parents:
                raise ArchiveError("CHEMIN_HORS_DU_DOSSIER:" + m.filename)
            cible.parent.mkdir(parents=True, exist_ok=True)
            cible.write_bytes(z.read(m))


def conserver(archive: Path = ARCHIVE, dossier: Path = DOSSIER) -> dict[str, str]:
    """Copie une seule fois chaque source Python distincte (programmes, aides, harnais), nommée par son empreinte."""
    dossier.mkdir(parents=True, exist_ok=True)
    out = {}
    for b in paquets(archive).values():
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            for m in z.namelist():
                if m.endswith(".py") and "/" not in m:
                    d = z.read(m)
                    h = hashlib.sha256(d).hexdigest()
                    out[f"{h[:16]}__{m}"] = h
                    (dossier / f"{h[:16]}__{m}").write_bytes(d)
    return out


def rejouer(archive: Path = ARCHIVE) -> list[dict]:
    """Chaque harnais est exécuté contre la révision exacte qu'il visait, dans une extraction temporaire."""
    ps, base = paquets(archive), Path(tempfile.mkdtemp(prefix="p1s35_"))
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"}

    def un(cle: str) -> dict:
        nom, _, programme, attendu = HARNAIS[cle]
        d = base / cle
        extraire(ps[nom], d)
        f = next(x for x in d.glob("test_*.py") if hashlib.sha256(x.read_bytes()).hexdigest().startswith(cle))
        p = subprocess.run([sys.executable, "-m", "pytest", "-q", "--tb=no", "-p", "no:cacheprovider", f.name], cwd=d, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        fin = p.stdout.strip().splitlines()[-1] if p.stdout.strip() else ""
        n = {k: int(v) for v, k in re.findall(r"(\d+) (passed|failed|error|skipped)", fin)}
        ok = p.returncode == 0 and n == {"passed": attendu}
        return {"harnais": f.name, "empreinte": cle, "paquet": nom, "programme": programme, "resultat": n, "conforme": ok}
    try:
        with ThreadPoolExecutor(5) as ex:
            return list(ex.map(un, HARNAIS))
    finally:
        shutil.rmtree(base, ignore_errors=True)
