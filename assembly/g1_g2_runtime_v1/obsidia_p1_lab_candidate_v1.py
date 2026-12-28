"""Candidat de laboratoire (P1-METADATA-05) : le runtime complet avec les QUATRE correctifs réunis, dans une copie jetable, comparé au runtime actuel.

Les correctifs y sont posés par la commande même que le Fondateur utiliserait (`git apply`). La copie a son propre dépôt Git : index, HEAD et configuration séparés ;
elle lit les objets du dépôt d'origine sans pouvoir y écrire. Aucun fichier canonique n'est modifié. Un candidat vert n'est ni appliqué, ni autorisé.
"""
from __future__ import annotations

import contextlib
import hashlib
import os
import secrets
import shutil
import stat
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import obsidia_p1_candidate_trials_v1 as T

REPO, RT = T.REPO, "assembly/g1_g2_runtime_v1"
CORRECTIFS = {k: T.ESSAIS[k]["correctif"].relative_to(REPO).as_posix() for k in ("rejeu", "finalite", "grammaire", "analyseur")}
CIBLES = {"rejeu": RT + "/scripts/obsidia_canonical_receipt_replay_v1.py", "finalite": RT + "/scripts/obsidia_governed_apply_v0.py", "grammaire": RT + "/obsidia_ir_candidate_grammar_v1.py", "analyseur": "candidate/codex2_tinygrad_reverse/obsidia_codex2/python_language.py"}
# décisions séparées des quatre correctifs : chacune s'éprouve seule
_M5 = "P1_CONSOLIDATION/07_VALIDATION/P1_METADATA_05/"
FACULTATIFS = {
    "obsidure": {"correctif": _M5 + "EPREUVE_OBSIDURE/CORRECTIF_CANDIDAT_RECONNAISSANCE.diff", "cibles": [RT + "/portability_manifest_v1.json"], "epreuve": "../../" + _M5 + "EPREUVE_OBSIDURE/test_obsidure_reconnue.py", "natifs": ("tests/integration/test_p1_portability_contract_stdlib_v1.py",)},
    "gobject": {"correctif": _M5 + "EPREUVE_GOBJECT/CORRECTIF_CANDIDAT_LISTE_DECLAREE.diff", "cibles": [RT + "/obsidia_gobject_introspection_probe_v1.py", RT + "/obsidia_application_model_discovery_v1.py"], "epreuve": "../../" + _M5 + "EPREUVE_GOBJECT/test_gobject_liste_declaree.py",
                "natifs": ("tests/integration/test_application_model_discovery_v1.py::test_wsl_gobject_typelib_introspection_reads_gio_metadata_without_invocation",)}}
MAX_FICHIER = 6_000_000                                                      # archives et relevés volumineux : lus par personne à l'exécution, donc non copiés


def _git(d: Path, *x: str, **k) -> str:
    p = subprocess.run(["git", "-c", "core.autocrlf=false", "-C", str(d), *x], capture_output=True, text=True, encoding="utf-8", errors="replace", **k)
    if p.returncode:
        raise RuntimeError(f"GIT:{x[0]}:{p.stderr[-400:]}")
    return p.stdout


def commandes() -> list[dict]:
    """Ce que le Fondateur exécuterait, s'il le décide. Rien n'est exécuté ici sur le dépôt d'origine."""
    return [{"correctif": k, "fichier": CIBLES[k], "verifier": f"git apply --check {c}", "appliquer": f"git apply {c}", "revenir": f"git apply -R {c}"} for k, c in CORRECTIFS.items()]


def integres() -> dict:
    """Correctifs déjà présents dans le runtime, constatés dans les fichiers."""
    return {k: T.integre(k) for k in CORRECTIFS}


def verifier_application() -> dict:
    return {k: subprocess.run(["git", "-C", str(REPO), "apply", "--check", c], capture_output=True).returncode == 0 for k, c in CORRECTIFS.items()}


def copier(d: Path, correctifs: tuple = (), *, retirer: bool = False) -> dict:
    """Copie de travail bornée. Rend l'inventaire et les empreintes avant/après."""
    d.mkdir(parents=True)
    suivis = _git(REPO, "ls-files", "-z").split("\0") + _git(REPO, "ls-files", "-z", "--others", "--exclude-standard", "--", RT, "P1_CONSOLIDATION/07_VALIDATION/P1_METADATA_05").split("\0")
    ecartes, octets = [], 0
    for r in filter(None, suivis):
        f = REPO / r
        if not f.is_file():
            continue
        n = f.stat().st_size
        if n > MAX_FICHIER:
            ecartes.append(r)
            continue
        (d / r).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, d / r)
        octets += n
    commun = Path(_git(REPO, "rev-parse", "--path-format=absolute", "--git-common-dir").strip())
    _git(d, "init", "-q", ".")
    (d / ".git/objects/info/alternates").write_text((commun / "objects").as_posix() + "\n", encoding="utf-8", newline="\n")
    _git(d, "update-ref", "--no-deref", "HEAD", _git(REPO, "rev-parse", "HEAD").strip())
    for ligne in _git(REPO, "for-each-ref", "--format=%(objectname) %(refname)", "refs/conservation").splitlines():
        h, ref = ligne.split()
        _git(d, "update-ref", ref, h)
    _git(d, "read-tree", "HEAD")
    avant = {k: hashlib.sha256((d / c).read_bytes()).hexdigest() for k, c in CIBLES.items()}
    sens = ("-R",) if retirer else ()
    for k in correctifs:
        _git(d, "apply", "--check", *sens, CORRECTIFS[k])
        _git(d, "apply", *sens, CORRECTIFS[k])
    apres = {k: hashlib.sha256((d / c).read_bytes()).hexdigest() for k, c in CIBLES.items()}
    if any((avant[k] != apres[k]) != (k in correctifs) for k in CIBLES):
        raise RuntimeError("CORRECTIF_SANS_EFFET_OU_DEBORDANT")
    return {"octets": octets, "ecartes": len(ecartes), "avant": avant, "apres": apres}


def environnement(d: Path, lab: Path) -> dict:
    """Clé éphémère, dossiers temporaires propres, aucun réglage hérité d'Obsidia ni de Git."""
    lab.mkdir(parents=True, exist_ok=True)
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("OBSIDIA_", "PYTEST_", "S34_", "S35_", "P1_LAB_", "GIT_"))}
    env.update(PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1", PYTHONIOENCODING="utf-8", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", OBSIDIA_KX108_SECRET_KEY=secrets.token_hex(32), TEMP=str(lab), TMP=str(lab))
    env["PYTHONPATH"] = os.pathsep.join(map(str, (d / RT, d / RT / "scripts", d / "candidate/codex2_tinygrad_reverse")))         # la suite de Codex 2 suppose son dossier sur le chemin
    return env


def suite(d: Path, fichiers: tuple[str, ...], nom: str) -> dict:
    lab, xml = d.parent / f"t_{d.name}_{nom}", d.parent / f"r_{d.name}_{nom}.xml"
    p = subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", "--tb=line", "-p", "no:cacheprovider", "--basetemp", str(lab / "b"), "--junitxml", str(xml), *fichiers], cwd=d / RT, env=environnement(d, lab), capture_output=True, text=True, encoding="utf-8", errors="replace")
    if not xml.is_file():
        return {"SANS_RESULTAT:" + nom: "ECHEC:" + (p.stdout + p.stderr)[-300:]}
    cas = {}
    for c in ET.parse(xml).getroot().iter("testcase"):
        g, m = next(((k, c.find(k)) for k in ("failure", "error", "skipped") if c.find(k) is not None), ("", None))
        cas[f"{c.get('classname')}::{c.get('name')}"] = "REUSSI" if m is None else ("IGNORE" if g == "skipped" else "ECHEC") + ":" + ((m.get("message") or "").splitlines() or [""])[0].replace(str(Path.home()).replace("\\", "\\\\"), "~").replace(str(Path.home()), "~")[:160]
    return cas


def nettoyer(d: Path) -> None:
    """Git écrit ses objets en lecture seule : Windows refuse de les supprimer tant que l'attribut n'est pas levé."""
    def forcer(f, chemin, _):
        os.chmod(chemin, stat.S_IWRITE)
        f(chemin)
    with contextlib.suppress(OSError):
        shutil.rmtree(d, onexc=forcer)


# Essais qui CONSTATENT le défaut actuel ou l'applicabilité d'un correctif : ils doivent changer quand les correctifs sont posés.
CONSTATS = ("test_epreuve_analyseur_rejouee", "test_f06_distingue_modele_et_programme", "test_le_refus_de_l_analyseur_est_montre", "test_les_correctifs_s_appliquent_et_ne_sont_pas_appliques", "test_les_syntheses_se_recalculent_a_l_identique", "test_f06_is_split_and_the_implementation_gaps_are_shown", "test_state_is_reproducible_and_claims_no_authorization")
# Échecs présents des deux côtés : cause établie une par une.
ECHECS_EXPLIQUES = {
    "test_real_r8_complete_fixture_with_binder_limits_stays_on_hold": "incompatibilité historique R8/R12, connue avant METADATA", "test_real_binder_reconstructs_but_policy_coverage_stays_limited": "incompatibilité historique R8/R12, connue avant METADATA",
    "test_missing_artifact_is_incomplete_not_tampered": "incompatibilité historique R8/R12, connue avant METADATA", "test_replays_success_noop_negative_and_uncertain_outcomes": "incompatibilité historique R8/R12, connue avant METADATA",
    "test_current_pre_status_revalidates_the_persisted_hold_and_build_approval": "précondition absente : la copie reçoit une clé éphémère, pas celle du poste ; réussit dans le runtime réel, et y échoue de même avec une clé éphémère",
    "test_function_reference_is_complete_and_in_sync_with_the_real_parser": "propre à la copie : la référence contient des chemins par défaut du dépôt d'origine ; réussit dans le runtime réel"}


def qualifier_ecarts(regressions: list[str], communs: dict) -> dict:
    """Aucun écart n'est masqué : ce qui n'est pas reconnu nommément reste une régression, ou un échec inexpliqué."""
    nom = lambda k: k.split("::")[-1].split("[")[0]  # noqa: E731
    return {"constats_de_l_etat_actuel": [k for k in regressions if nom(k) in CONSTATS], "regressions_fonctionnelles": [k for k in regressions if nom(k) not in CONSTATS],
            "echecs_communs_expliques": {k: ECHECS_EXPLIQUES[nom(k)] for k in communs if nom(k) in ECHECS_EXPLIQUES}, "echecs_communs_inexpliques": [k for k in communs if nom(k) not in ECHECS_EXPLIQUES]}


def relancer_au_calme(base: Path, lots: dict, cas: dict) -> dict:
    """Un délai WSL dépassé pendant que d'autres suites tournent ne prouve rien : la suite est relancée SEULE, une fois. Le premier résultat reste écrit ; un second échec reste un échec."""
    out = {}
    for v in cas:
        for k in [k for k, x in cas[v].items() if x.startswith("ECHEC:subprocess.TimeoutExpired") and "wsl.exe" in x]:
            f = next((f for fs in lots.values() for f in fs if Path(f).stem in k.split("::")[0]), None)
            if f:
                essai = k.split("::")[-1]                                     # le préfixe du nom dépend des fichiers lancés ensemble : seul le nom de l'essai est stable
                seul = next((x for n, x in suite(base / v, (f, "-k", essai.split("[")[0]), f"calme{len(out)}").items() if n.split("::")[-1] == essai), "ECHEC:NON_REJOUE")
                out[f"{v}:{k}"] = ["DELAI_WSL_SOUS_CHARGE", seul]
                cas[v][k] = seul
    return out


def comparer(lots: dict[str, tuple[str, ...]], *, paralleles: int = 3, apres=None) -> dict:
    """Mêmes suites dans la copie actuelle et dans la copie corrigée. `apres(dossier, version)` : contrôle supplémentaire facultatif."""
    deja = all(integres().values())                                            # après intégration : « actuel » = runtime sans les correctifs, « candidat » = runtime présent
    canon = {k: hashlib.sha256((REPO / c).read_bytes()).hexdigest() for k, c in CIBLES.items()}
    base = Path(tempfile.mkdtemp(prefix="p1lab_"))
    try:
        with ThreadPoolExecutor(2) as ex:
            faits = dict(zip(("actuel", "candidat"), ex.map(lambda v: copier(base / v, tuple(CORRECTIFS) if v == ("actuel" if deja else "candidat") else (), retirer=deja), ("actuel", "candidat"))))
        with ThreadPoolExecutor(paralleles) as ex:
            rs = {(v, n): ex.submit(suite, base / v, f, n) for n, f in lots.items() for v in ("actuel", "candidat")}
            cas = {v: {k: x for n in lots for k, x in rs[(v, n)].result().items()} for v in ("actuel", "candidat")}
        relances = relancer_au_calme(base, lots, cas)
        plus = {v: apres(base / v, v) for v in ("actuel", "candidat")} if apres else {}
    finally:
        nettoyer(base)
    if canon != {k: hashlib.sha256((REPO / c).read_bytes()).hexdigest() for k, c in CIBLES.items()}:
        raise RuntimeError("FICHIER_CANONIQUE_MODIFIE")
    a, c = cas["actuel"], cas["candidat"]
    n = lambda x, q: sum(v.startswith(q) for v in x.values())  # noqa: E731
    communs = {k: a[k] for k in sorted(a) if a[k].startswith("ECHEC") and c.get(k, "").startswith("ECHEC")}
    regressions = sorted(k for k in a if a[k] == "REUSSI" and c.get(k) != "REUSSI")
    return {**qualifier_ecarts(regressions, communs), "schema": "P1_METADATA_05_LAB_CANDIDATE_V1", "correctifs": CORRECTIFS, "empreintes": {k: [faits["candidat"]["avant"][k], faits["candidat"]["apres"][k]] for k in CIBLES}, "octets_par_copie": faits["candidat"]["octets"], "suites": {k: list(v) for k, v in lots.items()},
            "bilan": {v: {"reussis": n(x, "REUSSI"), "echecs": n(x, "ECHEC"), "ignores": n(x, "IGNORE")} for v, x in cas.items()}, "changements": {k: [a.get(k), c.get(k)] for k in sorted({*a, *c}) if (a.get(k) or "").split(":")[0] != (c.get(k) or "").split(":")[0]},
            "echecs_communs": communs, "regressions": regressions, "relances_au_calme": relances, "controles": plus,
            "canonique_inchange": True, "applique_au_canonique": deja, "commandes": commandes(), "execution_authorized": False, "decision_authority": "KX108_ONLY"}


def facultatif(nom: str) -> dict:
    """Un correctif facultatif, éprouvé seul : épreuve dédiée et essais natifs concernés, avant et après."""
    x = FACULTATIFS[nom]
    canon = [hashlib.sha256((REPO / c).read_bytes()).hexdigest() for c in x["cibles"]]
    base = Path(tempfile.mkdtemp(prefix="p1lab_"))

    def version(v: str) -> dict:
        copier(base / v)
        if v == "candidat":
            _git(base / v, "apply", "--check", x["correctif"])
            _git(base / v, "apply", x["correctif"])
        return {"epreuve": suite(base / v, (x["epreuve"],), "epreuve"), "natifs": suite(base / v, x["natifs"], "natifs")}
    try:
        with ThreadPoolExecutor(1 if nom == "gobject" else 2) as ex:         # la sonde native donne 5 s à WSL : deux copies à la fois suffisent à les dépasser
            r = dict(zip(("actuel", "candidat"), ex.map(version, ("actuel", "candidat"))))
    finally:
        nettoyer(base)
    if canon != [hashlib.sha256((REPO / c).read_bytes()).hexdigest() for c in x["cibles"]]:
        raise RuntimeError("FICHIER_CANONIQUE_MODIFIE")
    c = r["candidat"]
    return {"schema": "P1_METADATA_05_OPTIONAL_TRIAL_V1", "decision": nom, "correctif": x["correctif"], "cibles": x["cibles"], "versions": r, "candidat_conforme": bool(c["epreuve"]) and all(v == "REUSSI" for v in c["epreuve"].values()),
            "essais_natifs_a_adapter": sorted(k for k, v in c["natifs"].items() if v.startswith("ECHEC") and r["actuel"]["natifs"].get(k) == "REUSSI"), "applique": False, "commande": f"git apply {x['correctif']}", "execution_authorized": False, "decision_authority": "KX108_ONLY"}
