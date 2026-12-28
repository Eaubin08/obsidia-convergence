"""Banc d'essai des correctifs candidats : version canonique et variantes, côte à côte, dans des copies jetables du runtime (P1-METADATA-04).

Le fichier canonique n'est jamais modifié. Clé éphémère, magasins temporaires. Un essai réussi n'applique rien : la décision appartient au Fondateur.
"""
from __future__ import annotations

import hashlib
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RUNTIME = Path(__file__).resolve().parent
REPO = RUNTIME.parents[1]
VALIDATION = REPO / "P1_CONSOLIDATION" / "07_VALIDATION"
BANC = REPO / "P1_CONSOLIDATION/05_TRANSACTIONS/D6_D7_CONVERGENCE/CONSOLIDATED_QUALIFICATION_20261223/S35_CONSOLIDATED"
CODEX1 = "refs/conservation/metadata-01/codex1"
CV = "P1_CONSOLIDATION/07_VALIDATION/"
ESSAIS = {
    "finalite": {"module": "scripts/obsidia_governed_apply_v0.py", "epreuve": VALIDATION / "P1_METADATA_04/EPREUVE_FINALITE_NEGATIVE/test_finalite_negative_native.py", "autres": (VALIDATION / "P1_METADATA_05/EPREUVE_FINALITE_NEGATIVE/test_finalite_continuite.py",),
                 "correctif": VALIDATION / "P1_METADATA_03/CORRECTIF_CANDIDAT_FINALITE_NEGATIVE_C2.diff", "banc": BANC,
                 "historiques": {"codex1_runtime": "assembly/g1_g2_runtime_v1/scripts/obsidia_governed_apply_v0.py", "codex1_instantane_unifie": CV + "P1_REUNIFICATION_20261213/UNIFIED_RUNTIME_SOURCE_SNAPSHOT/scripts/obsidia_governed_apply_v0.py",
                                 "codex1_rapport_s35_s36": CV + "P1_S35_S36_NATIVE_CONVERGENCE_REPORT/sources/scripts/obsidia_governed_apply_v0.py"}},
    "rejeu": {"module": "scripts/obsidia_canonical_receipt_replay_v1.py", "epreuve": VALIDATION / "P1_METADATA_04/EPREUVE_REJEU_R8_R12/test_rejeu_r8_authentifie.py", "autres": (VALIDATION / "P1_METADATA_05/EPREUVE_REJEU_R8/test_rejeu_r8_autorisation.py",),
              "correctif": VALIDATION / "P1_METADATA_05/EPREUVE_REJEU_R8/CORRECTIF_CANDIDAT_REJEU_R8.diff", "banc": None, "historiques": {}},
    "grammaire": {"module": "obsidia_ir_candidate_grammar_v1.py", "epreuve": VALIDATION / "P1_METADATA_04/EPREUVE_F06/test_f06_statut_nature.py", "autres": (VALIDATION / "P1_METADATA_05/EPREUVE_F06/test_f06_conformite_au_modele.py",), "donnees": (VALIDATION / "P1_METADATA_04/EPREUVE_F06/LEAN_SORTIE.txt",), "correctif": VALIDATION / "P1_METADATA_04/EPREUVE_F06/CORRECTIF_CANDIDAT_STATUT_INVOCATION.diff", "banc": None, "historiques": {}},
    "analyseur": {"module": "python_language.py", "epreuve": VALIDATION / "P1_METADATA_04/EPREUVE_ANALYSEUR_CODEX2/test_analyseur_lambda.py", "autres": (VALIDATION / "P1_METADATA_05/EPREUVE_ANALYSEUR_CODEX2/test_analyseur_limites.py",), "correctif": VALIDATION / "P1_METADATA_04/EPREUVE_ANALYSEUR_CODEX2/CORRECTIF_CANDIDAT_LAMBDA_EN_ARGUMENT.diff", "banc": None, "historiques": {},
                  "paquet": REPO / "candidate/codex2_tinygrad_reverse/obsidia_codex2"},
}
_FN = VALIDATION / "P1_METADATA_04/EPREUVE_FINALITE_NEGATIVE/test_finalite_negative_native.py"
# P1-FUNCTIONAL-01 : même module et même correctif que « finalite », coupé entre deux étapes ; à part pour ne pas changer le compte des 109 essais.
INTERRUPTIONS = {**ESSAIS["finalite"], "epreuve": VALIDATION / "P1_FUNCTIONAL_01/EPREUVE_INTERRUPTIONS/test_finalite_interruptions.py", "autres": (), "donnees": (_FN, VALIDATION / "P1_METADATA_05/EPREUVE_FINALITE_NEGATIVE/test_finalite_continuite.py"), "historiques": {}}
# suites natives rejouées sur la version actuelle et sur la candidate (non-régression)
SUITES = {
    "finalite": tuple(f"tests/integration/test_{x}.py" for x in ("p1_c2_k1_wal_bridge_v1", "p1_c301_toctou_guard_v1", "p1_c307_runtime_denial_v1", "p1_c309_envelope_adversarial_v1", "p1_c318_kx108_pre_authenticity_v1", "kx108_g4c_k1_auth_consumer_stdlib_v1")),
    "rejeu": (*(f"tests/integration/test_{x}.py" for x in ("obsidure_p1_c257_c260_chain_stdlib_v1", "obsidure_p1_c263_c267_stdlib_v1", "p1_c264_c268_c2_d1_adversarial_stdlib_v1", "p1_c346_kx108_consumers_authenticity_v1", "p1_product_adversarial_controls_v1", "r12_r8_apply_patch_binder_stdlib_v1", "obsidure_r12_r8_canonical_stdlib_v1")), "tests/r8_b3_fixture_upstream.py"),
    "grammaire": ("tests/integration/test_ir_candidate_grammar_v1.py",),
    "analyseur": (str(REPO / "candidate/codex2_tinygrad_reverse/tests/test_python_language.py"),),
}


def _essai(nom: str) -> dict:
    return INTERRUPTIONS if nom == "interruptions" else ESSAIS[nom]


def corriger(source: str, correctif: Path, *, retirer: bool = False) -> str:
    """Applique (ou retire) le correctif morceau par morceau ; un contexte introuvable ou ambigu est une erreur, jamais un ajustement."""
    if 0 < source.count("\n") == source.count("\r\n"):                       # tout en CRLF ; un fichier mélangé est traité tel quel, à l'octet près
        return corriger(source.replace("\r\n", "\n"), correctif, retirer=retirer).replace("\n", "\r\n")
    for m in re.split(r"(?m)^@@.*@@.*\n", correctif.read_text(encoding="utf-8"))[1:]:
        lignes = m.splitlines(keepends=True)
        avant, apres = ("".join(x[1:] for x in lignes if x[0] in s) for s in ((" +", " -") if retirer else (" -", " +")))
        if source.count(avant) != 1:
            raise ValueError("CORRECTIF_INAPPLICABLE")
        source = source.replace(avant, apres)
    return source


def integre(essai: str) -> bool:
    """Le correctif est-il déjà dans le runtime ? Constaté dans le fichier, pas déclaré."""
    x = _essai(essai)
    try:
        corriger((x.get("paquet", RUNTIME) / x["module"]).read_bytes().decode("utf-8"), x["correctif"], retirer=True)
        return True
    except ValueError:
        return False


def executer(essai: str, version: str, base: Path, suites: tuple[str, ...] = ()) -> dict:
    """Une version, une copie du runtime. `suites` : tests natifs à lancer à la place de l'épreuve dédiée (non-régression)."""
    x, d = _essai(essai), base / f"{essai}_{version}{'_natif' if suites else ''}"
    rt, banc, lab = d / "runtime", d / "banc", d / "lab"
    if "paquet" in x:                                                       # module d'un autre dossier que le runtime : seul son paquet est copié
        shutil.copytree(x["paquet"], rt / x["paquet"].name, ignore=shutil.ignore_patterns("__pycache__"))
    else:
        shutil.copytree(RUNTIME, rt, ignore=shutil.ignore_patterns("apps", "__pycache__", "audit", "node_modules", "_*[!_].*"))
    if x["banc"]:
        shutil.copytree(x["banc"], banc, ignore=shutil.ignore_patterns("__pycache__"))
    else:
        banc.mkdir()
    epreuves = (x["epreuve"], *x.get("autres", ()))
    for f in (*epreuves, *x.get("donnees", ())):
        shutil.copy(f, banc)
    lab.mkdir()
    (rt / "audit").mkdir(exist_ok=True)
    (d / "gitconfig").write_text("", encoding="utf-8")
    module = (rt / x["paquet"].name if "paquet" in x else rt) / x["module"]
    if version == ("actuel" if integre(essai) else "candidat"):               # une fois intégré : « actuel » est la version d'AVANT, reconstituée ; « candidat » est le fichier présent
        module.write_bytes(corriger(module.read_bytes().decode("utf-8"), x["correctif"], retirer=integre(essai)).encode("utf-8"))
    elif version in x["historiques"]:
        module.write_bytes(subprocess.run(["git", "show", f"{CODEX1}:{x['historiques'][version]}"], cwd=REPO, capture_output=True, check=True).stdout)
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("OBSIDIA_", "PYTEST_", "S34_", "S35_", "P1_LAB_", "GIT_"))}
    env.update(PYTHONPATH=os.pathsep.join(map(str, (banc, rt, rt / "scripts", rt / "tests"))), P1_LAB_RUNTIME=str(rt), PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", LOCALAPPDATA=str(lab), APPDATA=str(lab),
               S34_D_LAB_ROOT=str(lab), OBSIDIA_ENV="TEST", OBSIDIA_KX108_SECRET_KEY=secrets.token_hex(32), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=str(d / "gitconfig"), GIT_TERMINAL_PROMPT="0")
    p = subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", "--tb=short", "-p", "no:cacheprovider", "-o", "addopts=", "--basetemp", str(lab / "t"), "--junitxml", str(d / "r.xml"), *(suites or [f.name for f in epreuves])],
                       cwd=rt if suites else banc, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    cas = {}
    if (d / "r.xml").is_file():
        for c in ET.parse(d / "r.xml").getroot().iter("testcase"):
            genre, mauvais = next(((k, c.find(k)) for k in ("failure", "error", "skipped") if c.find(k) is not None), (None, None))
            cas[(c.get("classname") + "::" if suites else "") + c.get("name")] = "REUSSI" if mauvais is None else ("IGNORE" if genre == "skipped" else "ECHEC") + ":" + ((mauvais.get("message") or "").splitlines() or [""])[0][:140]
    return {"version": version, "module_sha256": hashlib.sha256(module.read_bytes()).hexdigest(), "cas": cas, "reussis": sum(v == "REUSSI" for v in cas.values()), "echecs": sum(v.startswith("ECHEC") for v in cas.values()), "sortie": "" if cas else (p.stdout + p.stderr)[-1500:]}


def eprouver(essai: str, *, historiques: bool = False, suites: tuple[str, ...] = ()) -> dict:
    x = _essai(essai)
    source = x.get("paquet", RUNTIME) / x["module"]
    canonique = hashlib.sha256(source.read_bytes()).hexdigest()
    base = Path(tempfile.mkdtemp(prefix="p1essai_"))
    try:
        travaux = [(v, ()) for v in ("actuel", "candidat", *(x["historiques"] if historiques else ()))] + ([("actuel", suites), ("candidat", suites)] if suites else [])
        with ThreadPoolExecutor(3) as ex:
            faits = list(ex.map(lambda t: executer(essai, t[0], base, t[1]), travaux))
    finally:
        shutil.rmtree(base, ignore_errors=True)
    if hashlib.sha256(source.read_bytes()).hexdigest() != canonique:
        raise RuntimeError("FICHIER_CANONIQUE_MODIFIE")
    n = len(travaux) - (2 if suites else 0)
    r = {f["version"]: f for f in faits[:n]}
    a, c = r["actuel"]["cas"], r["candidat"]["cas"]
    out = {"schema": "P1_METADATA_04_CANDIDATE_TRIAL_V1", "essai": essai, "module": x["module"], "correctif_sha256": hashlib.sha256(x["correctif"].read_bytes().replace(b"\r\n", b"\n")).hexdigest(), "versions": r,
           "corriges_par_le_candidat": sorted(k for k in c if c[k] == "REUSSI" and a.get(k) != "REUSSI"), "regressions_du_candidat": sorted(k for k in a if a[k] == "REUSSI" and c.get(k) != "REUSSI"),
           "candidat_conforme": bool(c) and all(v == "REUSSI" for v in c.values()), "canonique_inchange": True, "applique_au_canonique": integre(essai), "cle": "éphémère", "execution_authorized": False, "decision_authority": "KX108_ONLY"}
    if suites:
        na, nc = faits[n]["cas"], faits[n + 1]["cas"]
        out["suites_natives"] = {"suites": [Path(q).relative_to(RUNTIME.parents[1]).as_posix() if Path(q).is_absolute() else q for q in suites], "actuel": [faits[n]["reussis"], faits[n]["echecs"]], "candidat": [faits[n + 1]["reussis"], faits[n + 1]["echecs"]], "changements": {k: [na.get(k), nc.get(k)] for k in sorted({*na, *nc}) if (na.get(k) == "REUSSI") != (nc.get(k) == "REUSSI")}, "sortie": faits[n]["sortie"]}
    return out
