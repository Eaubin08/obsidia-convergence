"""P1 fonctionnalité 9 : projets de construction / réparation (BUILD09 + Obsidure natif) pilotés depuis la CLI.

Tout est CANDIDAT et NON SOUVERAIN. Ce module réutilise les fonctions natives :
  - contrat d'ingénierie : make/validate/revise_engineering_contract (hash canonique, hash parent, effets interdits échouant fermé) ;
  - préparation : NativePlan + build_native_repair_proposal + validate_repair_proposal d'Obsidure (en mémoire) ;
  - contrôle de patch : check_patch_candidate (git apply --check, jamais d'application) ;
  - qualification : qualify_candidate, compare_conservation, precondition_status (C132 / EAH / binder).
Une affectation d'exécutant est une DÉCLARATION liée à une version précise du contrat : jamais une autorisation d'exécuter.
Aucun fichier du dépôt n'est écrit : les candidats vivent dans le dossier de laboratoire du projet.
"""
from __future__ import annotations

import ast
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import obsidia_product_engineering_governance_v1 as G

RUNTIME = Path(__file__).resolve().parent
REPO = RUNTIME.parents[1]
LANGUAGE_FORMAT = {"python": "PYTHON_SOURCE", "sql": "SQL_SELECT", "html": "HTML_TEXT", "json": "JSON_TEXT", "csv": "CSV_BYTES"}
_AUTH = {"decision_authority": "KX108_ONLY", "authority": "NON_SOVEREIGN", "execution_authorized": False, "action_ticket_issued": False, "applied": False}


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _dir(base: Path, nom: str) -> Path:
    return Path(base) / "projets" / nom


def _journal(d: Path, name: str) -> list[dict]:
    f = d / name
    return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()] if f.is_file() else []


def _append(d: Path, name: str, entry: dict) -> dict:
    jr = _journal(d, name)
    entry = {**entry, "n": len(jr) + 1, "at": _now(), "parent_entry_sha256": jr[-1]["entry_sha256"] if jr else None}
    entry["entry_sha256"] = _sha(json.dumps(entry, sort_keys=True, ensure_ascii=False).encode("utf-8"))
    with open(d / name, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, sort_keys=True, ensure_ascii=False) + "\n")
    return entry


def _save_contract(d: Path, contract: dict, action: str, detail: dict) -> dict:
    v = contract["revision"]
    (d / f"contrat_v{v:03d}.json").write_text(json.dumps(contract, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    return _append(d, "journal.jsonl", {"action": action, "revision": v, "contract_sha256": contract["contract_sha256"],
                                         "parent_contract_sha256": contract.get("parent_contract_sha256"), "detail": detail})


def versions(base: Path, nom: str) -> list[dict]:
    return _journal(_dir(base, nom), "journal.jsonl")


def load(base: Path, nom: str, revision: int | None = None) -> dict | None:
    d = _dir(base, nom)
    jr = versions(base, nom)
    if not jr:
        return None
    rev = revision or jr[-1]["revision"]
    f = d / f"contrat_v{rev:03d}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else None


def verify_history(base: Path, nom: str) -> list[str]:
    """Chaîne de journal, empreintes de contrat recalculées nativement, lignage parent_contract_sha256."""
    d = _dir(base, nom)
    jr = versions(base, nom)
    problems = []
    for i, e in enumerate(jr):
        body = {k: v for k, v in e.items() if k != "entry_sha256"}
        if e["entry_sha256"] != _sha(json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8")):
            problems.append(f"entrée {e['n']} falsifiée")
        if e["parent_entry_sha256"] != (jr[i - 1]["entry_sha256"] if i else None):
            problems.append(f"entrée {e['n']} : chaînage rompu")
        c = load(base, nom, e["revision"])
        if c is None or not G.validate_engineering_contract(c)["valid"] or c["contract_sha256"] != e["contract_sha256"]:
            problems.append(f"contrat v{e['revision']} absent, invalide ou altéré")
        elif i and c.get("parent_contract_sha256") != jr[i - 1]["contract_sha256"]:
            problems.append(f"contrat v{e['revision']} : lignage parent rompu")
    return problems


def create(base: Path, nom: str, *, objectif: str, operation: str, sources: list[str], protegees: list[str] | None = None,
           mission_id: str | None = None, langage: str = "python", features: list[str] | None = None, preserver: list[str] | None = None) -> dict:
    d = _dir(base, nom)
    if (d / "journal.jsonl").exists():
        return {"status": "REFUSED", "reason": "PROJECT_EXISTS"}
    contract = G.make_engineering_contract(
        engineering_id="eng-" + nom, mission_id=mission_id or "mission:" + nom, task_id="t1", source_contract="P1_BUILD07_GOVERNED_MISSION_V1",
        objective=objectif, operation_type=operation, reference_heritage={"features": {f: "present" for f in (preserver or [])}},
        authorized_sources=list(sources), protected_sources=list(protegees or []), expected_features=list(features or []),
        preserve_features=list(preserver or []), constraints=["NO_CLIENT_REAL_EFFECT"], dependencies=[], target_language=langage,
        target_environment="isole-laboratoire", validation_criteria=["syntax"], conservation_criteria=["preserve_features"],
        proposed_allowed_effects=["WRITE_CANDIDATE_ONLY"], forbidden_effects=sorted(G.FORBIDDEN_EFFECTS),
        resume_conditions=["source hashes match"], rollback_conditions=["discard candidate"], expected_evidence=["source digest", "qualification"],
        build08_provenance={"origine": "creation CLI P1 (laboratoire)"}, build07_restrictions={"effect_policy": "NO_CLIENT_REAL_EFFECT", "authorization": "NOT_GRANTED"})
    check = G.validate_engineering_contract(contract)
    if not check["valid"]:
        return {"status": "REFUSED", "reason": check["reason"], "check": check}
    d.mkdir(parents=True, exist_ok=True)
    e = _save_contract(d, contract, "creer", {"objectif": objectif, "operation": operation})
    return {"status": "CREATED", "revision": 1, "contract_sha256": contract["contract_sha256"], "entry": e, **_AUTH}


def revise(base: Path, nom: str, changes: dict) -> dict:
    cur = load(base, nom)
    if cur is None:
        return {"status": "REFUSED", "reason": "PROJECT_UNKNOWN"}
    r = G.revise_engineering_contract(cur, changes)
    if r["status"] != "CANDIDATE_REVISION":
        return {"status": "REFUSED", "reason": r.get("reason") or r["validation"].get("reason"), "validation": r.get("validation")}
    d = _dir(base, nom)
    e = _save_contract(d, r["contract"], "modifier", {k: (v if len(json.dumps(v)) < 200 else "…") for k, v in changes.items()})
    stale = [a for a in _journal(d, "affectations.jsonl") if a.get("contract_sha256") != r["contract"]["contract_sha256"]]
    return {"status": "REVISED", "revision": r["contract"]["revision"], "contract_sha256": r["contract"]["contract_sha256"],
            "affectations_a_revalider": len({a["executant"] for a in stale}), "entry": e, **_AUTH}


def compare(base: Path, nom: str, v1: int, v2: int) -> dict:
    a, b = load(base, nom, v1), load(base, nom, v2)
    if a is None or b is None:
        return {"status": "REFUSED", "reason": "VERSION_UNKNOWN"}
    keys = sorted((set(a) | set(b)) - {"contract_sha256", "parent_contract_sha256", "revision"})
    diffs = {k: {"avant": a.get(k), "après": b.get(k)} for k in keys if a.get(k) != b.get(k)}
    lineage = []
    cur = b
    for rev in range(v2, v1, -1):
        c = load(base, nom, rev)
        lineage.append(bool(c and c.get("parent_contract_sha256") == load(base, nom, rev - 1)["contract_sha256"]))
    return {"status": "COMPARED", "v1": v1, "v2": v2, "champs_modifies": diffs, "lignage_parent_verifie": all(lineage) if lineage else True, "authorization_inferred": False}


def assign(base: Path, nom: str, *, executant: str, organisation: dict, role: str = "EXECUTANT_CANDIDAT") -> dict:
    cur = load(base, nom)
    if cur is None:
        return {"status": "REFUSED", "reason": "PROJECT_UNKNOWN"}
    if executant not in {x["actor_ref"] for x in organisation["actor_assignment_extension"]["actors"]}:
        return {"status": "REFUSED", "reason": "ACTOR_NOT_DECLARED_IN_ORGANIZATION"}
    d = _dir(base, nom)
    e = _append(d, "affectations.jsonl", {"executant": executant, "role": role, "contract_sha256": cur["contract_sha256"], "revision": cur["revision"],
                                          "statut": "CANDIDAT_DECLARE_NON_AUTORISANT"})
    return {"status": "ASSIGNED_CANDIDATE", "executant": executant, "bound_to_revision": cur["revision"],
            "note": "Affectation = déclaration liée à cette version du contrat ; elle n'autorise jamais l'exécution.", "entry": e, **_AUTH}


def assignments(base: Path, nom: str) -> list[dict]:
    cur = load(base, nom)
    out = []
    for a in _journal(_dir(base, nom), "affectations.jsonl"):
        out.append({**a, "valide_pour_version_courante": bool(cur and a["contract_sha256"] == cur["contract_sha256"])})
    return out


def verify(base: Path, nom: str, mandate: dict | None, now: datetime | None = None) -> dict:
    """Mandat, capacités, dépendances et préconditions natives d'autorisation. Ne rend JAMAIS une autorisation."""
    cur = load(base, nom)
    if cur is None:
        return {"status": "REFUSED", "reason": "PROJECT_UNKNOWN"}
    problems = []
    check = G.validate_engineering_contract(cur)
    if not check["valid"]:
        problems.append("CONTRAT_INVALIDE:" + check["reason"])
    if not isinstance(mandate, dict):
        problems.append("MANDAT_ABSENT")
    else:
        exp = mandate.get("expires_at")
        if exp:
            try:
                if (now or datetime.now(timezone.utc)) >= datetime.fromisoformat(str(exp).replace("Z", "+00:00")):
                    problems.append("MANDAT_EXPIRE")
            except ValueError:
                problems.append("MANDAT_EXPIRATION_INVALIDE")
        if cur["operation_type"] not in mandate.get("allowed_operations", []):
            problems.append("OPERATION_HORS_MANDAT:" + cur["operation_type"])
        fmt = LANGUAGE_FORMAT.get(cur["target_language"])
        if fmt is None:
            problems.append("LANGAGE_CIBLE_NON_PRIS_EN_CHARGE:" + cur["target_language"])
        else:
            import obsidia_p1_capability_resolver_v1 as R
            r = R.resolve_capability(source_format=fmt, mandate={**mandate, "allowed_formats": mandate.get("allowed_formats", [])})
            if r["status"] != "CAPABILITY_SELECTION_CANDIDATE":
                problems.append("CAPACITE:" + r["reason"])
        missing = [x for x in cur["dependencies"] if x not in mandate.get("resources", [])]
        if missing:
            problems.append("DEPENDANCES_NON_COUVERTES:" + ",".join(missing))
        if mandate.get("rights") is not None and "BUILD_CANDIDATE" not in mandate["rights"]:
            problems.append("DROITS_INSUFFISANTS:BUILD_CANDIDATE")
    pre = G.precondition_status()
    return {"status": "MANDAT_ET_CAPACITES_COMPATIBLES_NON_AUTORISANT" if not problems else "REFUSED", "problemes": problems,
            "preconditions_autorisation_natives": pre,
            "note": "Compatible ne veut pas dire autorisé : C132, EAH et binder restent en HOLD tant que les preuves indépendantes manquent.", **_AUTH}


_RUNNER_BODY = r'''
import json
res = []
try:
    ns = {"__name__": "candidate", "__builtins__": ({k: getattr(__import__("builtins"), k) for k in PURE} if PURE is not None else __import__("builtins").__dict__)}
    exec(compile(SRC, "candidate.py", "exec"), ns)
    load_error = None
except BaseException as exc:
    ns, load_error = None, type(exc).__name__ + ": " + str(exc)[:160]
for c in CASES:
    r = {"name": c["nom"]}
    if ns is not None:
        try:
            val = eval(c["expression"], dict(ns))
            try:
                r["valeur"] = json.loads(json.dumps(val)); r["fidele"] = bool(r["valeur"] == val)
            except BaseException:
                r["valeur"], r["fidele"] = json.dumps(val, default=str), False
        except BaseException as exc:
            r["leve"], r["message"] = type(exc).__name__, str(exc)[:120]
    res.append(r)
print("RESULT:" + json.dumps({"load_error": load_error, "results": res}))
'''


def _lire_resultat(cases: list, ligne: str | None) -> dict | None:
    try:
        return _juger(cases, json.loads(ligne[7:])) if ligne else None
    except (ValueError, RecursionError):
        return None


def _juger(cases: list, data) -> dict | None:
    """Le jugement se fait HORS du bac : le candidat partage le processus du lanceur, il pourrait imprimer sa propre réussite. Il ne rend que des valeurs ; il ne reçoit jamais l'attendu."""
    if not isinstance(data, dict) or not isinstance(data.get("results"), list) or len(data["results"]) != len(cases) or any(not isinstance(r, dict) or r.get("name") != c["nom"] for r, c in zip(data["results"], cases)):
        return None
    err, out = data.get("load_error"), []
    for r, c in zip(data["results"], cases):
        d = ""
        if err is not None:
            d = "CHARGEMENT_IMPOSSIBLE " + str(err)[:200]
        elif "leve" in r:
            d = "" if c.get("leve") == r["leve"] else "EXCEPTION " + str(r["leve"]) + ": " + str(r.get("message"))
        elif "leve" in c:
            d = "AUCUNE_EXCEPTION (attendu " + c["leve"] + ")"
        elif r.get("fidele") is not True or "valeur" not in r or r["valeur"] != c["attendu"]:
            d = "ATTENDU " + json.dumps(c["attendu"]) + " OBTENU " + json.dumps(r.get("valeur"), default=str)
        out.append({"name": c["nom"], "status": "FAIL" if d else "PASS", "detail": d})
    return {"load_error": err, "results": out}


# Filtre d'appels système posé dans le processus AVANT le candidat, irrévocable. Refuse ce que les espaces de noms laissent ouvert : le canal vsock vers l'hôte Windows, les montages, les nouveaux espaces de noms, ptrace, bpf, io_uring.
_FILTRE = r'''
def _filtre():
    import ctypes, platform, struct, sys
    if platform.machine() != "x86_64" or sys.byteorder != "little":
        raise SystemExit(96)
    refuser, tuer = (0x06, 0, 0, 0x00050001), (0x06, 0, 0, 0x80000000)
    f = [(0x20, 0, 0, 4), (0x15, 1, 0, 0xC000003E), tuer, (0x20, 0, 0, 0), (0x35, 0, 1, 0x40000000), tuer]
    for n in (101, 135, 155, 165, 166, 175, 176, 246, 248, 249, 250, 272, 298, 304, 308, 310, 311, 313, 320, 321, 323, 425, 426, 427, 428, 429, 430, 431, 432, 433, 442):
        f += [(0x15, 0, 1, n), refuser]
    f += [(0x15, 0, 1, 435), (0x06, 0, 0, 0x00050026)]
    f += [(0x15, 0, 3, 56), (0x20, 0, 0, 16), (0x45, 0, 1, 0x7E020000), refuser, (0x20, 0, 0, 0)]
    f += [(0x15, 0, 4, 41), (0x20, 0, 0, 16), (0x15, 2, 0, 1), (0x15, 1, 0, 2), (0x06, 0, 0, 0x00050061), (0x06, 0, 0, 0x7FFF0000)]
    b = ctypes.create_string_buffer(b"".join(struct.pack("<HBBI", *x) for x in f))
    p = ctypes.create_string_buffer(struct.pack("<HxxxxxxQ", len(f), ctypes.addressof(b)))
    if ctypes.CDLL(None, use_errno=True).prctl(22, 2, p, 0, 0) != 0:
        raise SystemExit(96)
_filtre()
'''
# Mécanisme de confinement DÉJÀ présent dans le patrimoine (obsidia_translation_composition_v1.qualify_wsl_gdb_strace_lab_profile) : unshare --user --map-root-user --mount --pid --net --fork + prlimit.
# Le candidat y est « root » : tant qu'il en garde les capacités, il démonte les masques et retrouve les disques Windows (démontré le 29/12/2026). Elles lui sont donc retirées, définitivement, avant son lancement.
# Racine en lecture seule, /dev réduit à cinq périphériques, /run masqué (canal des programmes Windows), environnement vide, 64 processus. Le programme et ses données arrivent par l'entrée standard.
_WSL_CONFINED_CMD = ["--exec", "env", "-i", "PATH=/usr/bin:/bin", "HOME=/tmp", "LANG=C.UTF-8", "timeout", "-s", "KILL", "{mur}",
                     "unshare", "--user", "--map-root-user", "--mount", "--pid", "--net", "--ipc", "--uts", "--fork", "--kill-child", "sh", "-c",
                     "mount -t tmpfs tmpfs /run && mkdir /run/dev || exit 97; for n in null zero full random urandom; do : > /run/dev/$n && mount --bind /dev/$n /run/dev/$n || exit 97; done; mount --rbind /run/dev /dev || exit 97; "
                     "for d in /mnt /tmp /var/tmp /var/crash /home /root; do [ ! -d $d ] || mount -t tmpfs tmpfs $d || exit 97; done; mount -o remount,bind,ro / || exit 97; mount -t proc proc /proc || exit 97; cd /tmp; "
                     "exec setpriv --bounding-set=-all --inh-caps=-all --no-new-privs prlimit --cpu={cpu} --as=1073741824 --fsize=1048576 --nofile=64 --nproc=64 --core=0 -- python3 -I -"]
_ISOLATION = "WSL_NAMESPACES_UTILISATEUR_MONTAGE_PID_RESEAU + prlimit (cpu, mémoire 1 Go, fichier 1 Mo, 64 descripteurs, 64 processus) + racine en lecture seule, /mnt /tmp /var/tmp /home /root /run en tmpfs + aucune capacité + filtre d'appels système ; PAS un confinement complet"
# SANS CONFINEMENT : uniquement du CALCUL PUR. Liste blanche stricte (pas de liste noire) : tout ce qui n'est pas explicitement admis est refusé.
_PURE_NODES = (ast.Module, ast.FunctionDef, ast.arguments, ast.arg, ast.Return, ast.Assign, ast.AugAssign, ast.AnnAssign, ast.Expr, ast.If, ast.For, ast.Pass, ast.Break, ast.Continue,
               ast.BinOp, ast.BoolOp, ast.UnaryOp, ast.Compare, ast.IfExp, ast.Call, ast.Name, ast.Constant, ast.List, ast.Tuple, ast.Dict, ast.Set, ast.Subscript, ast.Slice,
               ast.ListComp, ast.DictComp, ast.SetComp, ast.GeneratorExp, ast.comprehension, ast.Attribute, ast.Load, ast.Store, ast.keyword, ast.JoinedStr, ast.FormattedValue,
               ast.operator, ast.boolop, ast.unaryop, ast.cmpop, ast.expr_context, ast.Lambda)
_PURE_BUILTINS = ("abs", "all", "any", "bool", "dict", "enumerate", "float", "int", "isinstance", "len", "list", "max", "min", "range", "reversed", "round", "set", "sorted", "str", "sum", "tuple", "zip", "True", "False", "None")
_PURE_METHODS = {"append", "extend", "get", "items", "keys", "values", "join", "split", "strip", "lower", "upper", "startswith", "endswith", "format", "replace", "count", "index", "sort", "pop", "add", "update", "copy"}


def static_screen(content: str, *, is_expression: bool = False, known: tuple = ()) -> list:
    """LISTE BLANCHE de calcul pur, PAS UN CONFINEMENT : ni import, ni boucle while, ni classe, ni accès fichier, réseau ou processus, ni attribut caché ; seuls des appels aux fonctions intégrées de la liste et à des méthodes de données sont admis."""
    try:
        tree = ast.parse(content, mode="eval" if is_expression else "exec")
    except SyntaxError as exc:
        return [f"syntaxe invalide : {exc.msg}"]
    defined = set(known) | {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)} | {a.arg for n in ast.walk(tree) if isinstance(n, ast.arguments) for a in n.args + n.kwonlyargs + n.posonlyargs}
    problems = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Expression):
            continue
        if not isinstance(n, _PURE_NODES):
            problems.append(f"construction non admise : {type(n).__name__}")
        elif isinstance(n, ast.Attribute) and (n.attr.startswith("_") or n.attr not in _PURE_METHODS):
            problems.append(f"attribut non admis : {n.attr}")
        elif isinstance(n, ast.Name) and (n.id.startswith("_") or (isinstance(n.ctx, ast.Load) and n.id not in _PURE_BUILTINS and n.id not in defined and n.id not in {t.id for t in ast.walk(tree) if isinstance(t, ast.Name) and isinstance(t.ctx, ast.Store)})):
            problems.append(f"nom non admis : {n.id}")
        elif isinstance(n, ast.FunctionDef) and (n.decorator_list or n.name.startswith("_")):
            problems.append(f"fonction non admise : {n.name}")
    return sorted(set(problems))


def run_sandbox_tests(content: str, cases: list, *, limite_s: int = 120, confinement: str = "wsl") -> dict:
    """Exécute des cas de test sur un candidat.
    confinement="wsl" (défaut) : espaces de noms Linux sous WSL (utilisateur, montage, PID, RÉSEAU) + limites prlimit (CPU, mémoire, taille de fichier, descripteurs) ; /mnt, /tmp, /var/tmp, /home et /root remplacés par des tmpfs (les écritures disparaissent) ; entrée standard seulement.
      Refus (REFUSED_NO_CONFINEMENT) si WSL est absent : un candidat n'est JAMAIS exécuté sans confinement par défaut.
    confinement="aucun" : DÉCISION EXPLICITE de l'utilisateur, MAIS limitée au CALCUL PUR (liste blanche stricte, fonctions intégrées restreintes) : un candidat arbitraire est refusé même avec cette option."""
    import base64, os, shutil, subprocess, sys, tempfile
    if not isinstance(cases, list) or not cases:
        return {"status": "NO_CASES", "results": [], "isolation": "AUCUN_TEST_FOURNI"}
    for c in cases:
        if not isinstance(c, dict) or not c.get("nom") or not c.get("expression") or ("attendu" not in c and "leve" not in c):
            return {"status": "CASES_INVALID", "results": [], "reason": "chaque cas : nom, expression, et attendu OU leve"}
    sans_reponse = [{k: c[k] for k in ("nom", "expression")} for c in cases]
    if confinement not in ("wsl", "aucun"):
        return {"status": "REFUSED", "results": [], "reason": "CONFINEMENT_INCONNU"}
    if confinement == "wsl":
        wsl = shutil.which("wsl.exe")
        if not wsl:
            return {"status": "REFUSED_NO_CONFINEMENT", "results": [], "reason": "WSL absent : aucun candidat n'est exécuté sans confinement (utilisez --sans-confinement sous votre seule responsabilité)"}
        payload = _FILTRE + "import json,base64\nPURE=None\nD=json.loads(base64.b64decode(%r))\nSRC=D['src']\nCASES=D['cases']\n" % base64.b64encode(json.dumps({"src": content, "cases": sans_reponse}).encode()).decode() + _RUNNER_BODY
        try:
            for _ in range(2):                                               # le lanceur wsl.exe peut échouer (code -1) quand WSL démarre : une seule nouvelle tentative, dans le même confinement
                p = subprocess.run([wsl, *[x.format(cpu=limite_s, mur=limite_s + 5) for x in _WSL_CONFINED_CMD]], input=payload.encode(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=False, timeout=limite_s + 15)
                if p.returncode != 0xFFFFFFFF or b"RESULT:" in p.stdout:
                    break
        except subprocess.TimeoutExpired:
            return {"status": "SANDBOX_TIME_LIMIT", "results": [], "isolation": "WSL_NAMESPACES_UTILISATEUR_MONTAGE_PID_RESEAU", "limite_s": limite_s}
        out_text = p.stdout.decode("utf-8", "replace")
        ligne = next((l for l in out_text.splitlines() if l.startswith("RESULT:")), None)
        if ligne is None and p.returncode in (9, 124, 137):
            return {"status": "SANDBOX_TIME_LIMIT", "results": [], "isolation": "WSL_NAMESPACES_UTILISATEUR_MONTAGE_PID_RESEAU", "limite_s": limite_s}
        data = _lire_resultat(cases, ligne)
        if data is None:
            return {"status": "SANDBOX_NO_RESULT", "results": [], "stderr": p.stderr.decode("utf-8", "replace")[-300:], "lanceur": p.stdout.replace(b"\x00", b"").decode("utf-8", "replace")[-300:], "exit": p.returncode}
        ok = data["load_error"] is None and all(r["status"] == "PASS" for r in data["results"])
        return {"status": "ALL_PASS" if ok else "FAILED", **data, "isolation": _ISOLATION, "limite_s": limite_s}
    problems = static_screen(content)
    if not problems:
        funcs = tuple(n.name for n in ast.walk(ast.parse(content)) if isinstance(n, ast.FunctionDef))
        for c in cases:
            problems += [f"expression « {c['nom']} » : {x}" for x in static_screen(c["expression"], is_expression=True, known=funcs)]
    if problems:
        return {"status": "REFUSED_STATIC_SCREEN", "results": [], "reason": "sans confinement, seul le calcul pur est exécuté ; refusé : " + ", ".join(sorted(set(problems))[:8])}
    tmp = Path(tempfile.mkdtemp(prefix="p1sbx_"))
    try:
        (tmp / "runner.py").write_text("import json\nPURE=%r\nSRC=open('candidate.py',encoding='utf-8').read()\nCASES=json.load(open('cases.json',encoding='utf-8'))\n" % list(_PURE_BUILTINS) + _RUNNER_BODY, encoding="utf-8")
        (tmp / "candidate.py").write_text(content, encoding="utf-8")
        (tmp / "cases.json").write_text(json.dumps(sans_reponse), encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if k.upper() in ("SYSTEMROOT", "PATH", "TEMP", "TMP")}
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        try:
            p = subprocess.run([sys.executable, "-I", "runner.py"], cwd=str(tmp), env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=limite_s)
        except subprocess.TimeoutExpired:
            return {"status": "SANDBOX_TIME_LIMIT", "results": [], "isolation": "AUCUN_CONFINEMENT", "limite_s": limite_s}
        ligne = next((l for l in p.stdout.splitlines() if l.startswith("RESULT:")), None)
        data = _lire_resultat(cases, ligne)
        if data is None:
            return {"status": "SANDBOX_NO_RESULT", "results": [], "stderr": p.stderr[-300:], "exit": p.returncode}
        ok = data["load_error"] is None and all(r["status"] == "PASS" for r in data["results"])
        return {"status": "ALL_PASS" if ok else "FAILED", **data, "isolation": "AUCUN_CONFINEMENT : calcul pur uniquement (liste blanche statique + fonctions intégrées restreintes + processus -I + dossier jetable) ; code arbitraire REFUSÉ", "limite_s": limite_s}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def prepare(base: Path, nom: str, *, cible: str, source: str, tests: list | None = None, operation: str = "creer",
            fonction: str | None = None, actuelle: str | None = None, confinement: str = "wsl") -> dict:
    """Prépare un candidat par l'exécuteur Obsidure NATIF, en mémoire ; vérifie le patch (check-only) ; exécute les tests fournis dans un bac à sable ; qualifie.
    operation : creer (CREATE_FILE) | ajouter-fonction (ADD_FUNCTION) | modifier-fonction (MODIFY_FUNCTION, exige `fonction`) ; les deux dernières partent de `actuelle`.
    N'écrit rien dans le dépôt."""
    cur = load(base, nom)
    if cur is None:
        return {"status": "REFUSED", "reason": "PROJECT_UNKNOWN"}
    if not G.validate_engineering_contract(cur)["valid"]:
        return {"status": "REFUSED", "reason": "CONTRAT_INVALIDE"}
    if cible not in cur["authorized_sources"]:
        return {"status": "REFUSED", "reason": "CIBLE_HORS_SOURCES_AUTORISEES"}
    if cible in cur["protected_sources"] or cible.replace("\\", "/").startswith(G.PROHIBITED_PREFIXES):
        return {"status": "REFUSED", "reason": "CIBLE_PROTEGEE_OU_INTERDITE"}
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return {"status": "REFUSED", "reason": "SYNTAXE_INVALIDE", "detail": str(exc)[:120]}
    from periphery.agents.obsidure_native_plan import NativePlan, NativePlanStep
    from periphery.agents.obsidure_native_repair_proposal import build_native_repair_proposal
    from periphery.agents.obsidure_repair_contract import RepairRequest, validate_repair_proposal
    from scripts.obsidia_candidate_patch_v1 import CandidatePatchSpec
    from types import SimpleNamespace
    if operation not in ("creer", "ajouter-fonction", "modifier-fonction"):
        return {"status": "REFUSED", "reason": "OPERATION_INCONNUE"}
    if operation != "creer" and actuelle is None:
        return {"status": "REFUSED", "reason": "SOURCE_ACTUELLE_REQUISE"}
    if operation == "modifier-fonction" and not fonction:
        return {"status": "REFUSED", "reason": "FONCTION_REQUISE"}
    if operation == "creer":
        plan = NativePlan("p1-" + nom, "spec-" + nom, cur["objective"], steps=[NativePlanStep("create", "CREATE_FILE", cible, "création bornée candidate", {"source": source})])
        res = build_native_repair_proposal(plan, request=RepairRequest(request_id="p1-" + nom, objective=cur["objective"], repo_targets=[cible]), repo_root=RUNTIME)
        errors = validate_repair_proposal(res.proposal) if res.proposal else [{"type": "NO_PROPOSAL"}]
        content = res.proposal.candidate_files[0].full_content if res.proposal and res.proposal.candidate_files else ""
        lines = content.rstrip().splitlines()
        patch = (f"diff --git a/{cible} b/{cible}\nnew file mode 100644\nindex 0000000..0000000\n--- /dev/null\n+++ b/{cible}\n@@ -0,0 +1,{len(lines)} @@\n"
                 + "\n".join("+" + l for l in lines) + "\n")
        patch_check = G.check_patch_candidate(CandidatePatchSpec("p1-" + nom, patch, hashlib.sha256(patch.encode()).hexdigest(), (cible,)), REPO)
    else:
        from periphery.agents.obsidure_native_executor import execute_native_step
        import difflib
        payload = {"source": source} if operation == "ajouter-fonction" else {"name": fonction, "source": source}
        step = NativePlanStep("op", "ADD_FUNCTION" if operation == "ajouter-fonction" else "MODIFY_FUNCTION", cible, "adaptation/réparation candidate", payload)
        r0 = execute_native_step(step, actuelle)
        res = SimpleNamespace(status=str(getattr(r0, "status", "UNKNOWN")), proposal=None)
        errors = [] if res.status == "PASS" else [{"type": "EXECUTEUR_" + res.status, "detail": str(getattr(r0, "reason", ""))[:160]}]
        content = getattr(r0, "generated_source", None) or actuelle
        diff = "\n".join(difflib.unified_diff(actuelle.splitlines(), content.splitlines(), f"a/{cible}", f"b/{cible}", lineterm=""))
        if (REPO / cible).is_file() and (REPO / cible).read_text(encoding="utf-8", errors="replace") == actuelle:
            pt = f"diff --git a/{cible} b/{cible}\n{diff}\n"
            patch_check = G.check_patch_candidate(CandidatePatchSpec("p1-" + nom, pt, hashlib.sha256(pt.encode()).hexdigest(), (cible,)), REPO)
        else:
            patch_check = {"status": "PATCH_CHECK_NOT_RUN", "detail": "la cible n'existe pas à l'identique dans le dépôt : le candidat est comparé à la source actuelle fournie, sans contrôle git"}
        tree = ast.parse(content)
    funcs = {n.name: "present" for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    reference = cur["reference_heritage"]
    conservation = G.compare_conservation(reference, {"features": funcs}, protected=cur["preserve_features"])   # le candidat n'est jugé que sur SES fonctions
    sandbox = run_sandbox_tests(content, tests, confinement=confinement) if tests else {"status": "NO_CASES", "results": [], "isolation": "AUCUN_TEST_FOURNI"}
    tests_q = [{"name": "syntaxe", "status": "PASS"}] + [{"name": r["name"], "status": r["status"]} for r in sandbox["results"]]
    if sandbox["status"] in ("FAILED", "CASES_INVALID", "SANDBOX_TIME_LIMIT", "SANDBOX_NO_RESULT", "REFUSED_NO_CONFINEMENT", "REFUSED_STATIC_SCREEN", "REFUSED"):
        tests_q.append({"name": "bac_a_sable:" + sandbox["status"], "status": "FAIL"})
    qual = G.qualify_candidate(contract=cur, candidate_files={cible: content}, tests=tests_q,
                               dependency_status={x: "AVAILABLE" for x in cur["dependencies"]}, conservation=conservation, expected_scope=cur["authorized_sources"])
    d = _dir(base, nom)
    prep = {"schema": "P1_ENGINEERING_PREPARATION_V1", "contract_sha256": cur["contract_sha256"], "revision": cur["revision"], "cible": cible,
            "candidate_sha256": _sha(content.encode("utf-8")), "obsidure_proposal_status": res.status, "proposal_validation_errors": errors,
            "operation": operation, "patch_check": patch_check, "conservation": conservation, "bac_a_sable": sandbox, "qualification": qual, "candidate_content": content, **_AUTH}
    n = len(_journal(d, "preparations.jsonl")) + 1
    (d / f"preparation_{n:03d}.json").write_text(json.dumps(prep, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    e = _append(d, "preparations.jsonl", {"preparation": n, "contract_sha256": cur["contract_sha256"], "candidate_sha256": prep["candidate_sha256"], "qualification": qual["status"]})
    return {"status": "PREPARED_CANDIDATE_ONLY", "preparation": n, "obsidure": res.status, "patch_check": patch_check["status"], "qualification": qual["status"], "bac_a_sable": sandbox["status"],
            "reasons": qual["reasons"], "candidate_sha256": prep["candidate_sha256"], "entry": e, **_AUTH}


def results(base: Path, nom: str) -> dict:
    d = _dir(base, nom)
    preps = _journal(d, "preparations.jsonl")
    return {"versions": len(versions(base, nom)), "historique_problemes": verify_history(base, nom), "affectations": assignments(base, nom),
            "preparations": preps, "derniere_qualification": preps[-1]["qualification"] if preps else None, "dossier": str(d), **_AUTH}
