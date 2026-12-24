"""Espace de travail RÉEL d'Obsidure : un dossier à vous (~/ObsidiaWorkspace/default) avec son propre petit dépôt Git local.

Ce qu'Obsidure produit s'écrit ICI, après confirmation, avec contrôle, différences visibles, « Garder » (commit local) ou « Annuler ».
Rien ne sort de ce dossier : pas de push, pas de dépôt du projet, pas de secret. Ce n'est pas une exécution KX108 (Voie B) : c'est de la
préparation et de la vérification en laboratoire (Voie A), confirmée par la personne.
"""
from __future__ import annotations

import contextlib
import os
import re
import subprocess
import sys
from contextvars import ContextVar
from pathlib import Path
from typing import Any, Iterator

SAFE_NAME = "ObsidiaWorkspace"
ALLOWED_EXT = {".py", ".md", ".txt", ".json"}
MAX_FILE = 200_000
MAX_FILES = 20
IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,60}")
PATH_OK = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_/]{0,80}\.py")
DEFAULTS = {"str": "", "int": 0, "float": 0.0, "bool": False}


ESPACE_OK = re.compile(r"[a-z0-9]{4,16}")
_ESPACE: ContextVar[str] = ContextVar("obsidure_espace", default="")


@contextlib.contextmanager
def dans(espace: str = "") -> Iterator[None]:
    """Toutes les opérations du bloc portent sur le dossier de cet espace de travail. Vide : le dossier commun d'origine."""
    if espace and not ESPACE_OK.fullmatch(espace):
        raise ValueError("Identifiant d'espace invalide.")
    jeton = _ESPACE.set(espace)
    try:
        yield
    finally:
        _ESPACE.reset(jeton)


def root() -> Path:
    base = Path(os.environ.get("OBSIDIA_WORKSPACE") or (Path.home() / SAFE_NAME / "default"))
    return base.with_name(f"espace-{_ESPACE.get()}") if _ESPACE.get() else base


def _git(*args: str, check_root: bool = True) -> subprocess.CompletedProcess:
    r = root()
    if check_root and not (r / ".git").is_dir():
        raise RuntimeError("Espace de travail non initialisé.")
    env = {"PATH": os.environ.get("PATH", ""), "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""), "HOME": str(r.parent), "GIT_TERMINAL_PROMPT": "0"}
    return subprocess.run(["git", "-c", "user.name=Etienne Aubin", "-c", "user.email=noreply@local.invalid", "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", *args],
                          cwd=str(r), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, env=env, shell=False)


def ensure() -> Path:
    r = root()
    r.mkdir(parents=True, exist_ok=True)
    ignore = r / ".gitignore"
    if not ignore.exists():
        ignore.write_text("__pycache__/\n*.pyc\n.pytest_cache/\n", encoding="utf-8")
    if not (r / ".git").is_dir():
        _git("init", "-q", check_root=False)
        (r / "README.md").write_text("# Espace de travail Obsidia\n\nCe dossier reçoit ce qu'Obsidure produit après votre confirmation. Il a son propre dépôt Git local.\n", encoding="utf-8")
        _git("add", "-A")
        _git("commit", "-q", "-m", "Espace de travail créé")
    elif ignore.exists() and _git("ls-files", ".gitignore").stdout.strip() == "":
        _git("add", ".gitignore")
        _git("commit", "-q", "-m", "Ignorer les fichiers générés")
    return r


def build_class_ops(body: dict[str, Any]) -> tuple[str, list[dict[str, Any]]]:
    path = str(body.get("path") or "").strip().replace("\\", "/")
    cls = str(body.get("class_name") or "").strip()
    if not PATH_OK.fullmatch(path) or ".." in path or path.startswith("/"):
        raise ValueError("Chemin invalide : relatif, se terminant par .py (ex. src/client.py).")
    if not IDENT.fullmatch(cls):
        raise ValueError("Nom de classe invalide.")
    ops: list[dict[str, Any]] = [{"kind": "CREATE_MODULE", "target_path": path, "payload": {"docstring": str(body.get("docstring") or "")[:300]}},
                                 {"kind": "ADD_CLASS", "target_path": path, "payload": {"name": cls}}]
    for f in (body.get("fields") or [])[:10]:
        name, ann = str(f.get("name") or "").strip(), str(f.get("annotation") or "str")
        if not IDENT.fullmatch(name) or ann not in DEFAULTS:
            raise ValueError("Champ invalide (nom simple, type texte/entier/décimal/oui-non).")
        ops.append({"kind": "ADD_FIELD", "target_path": path, "payload": {"class_name": cls, "name": name, "annotation": ann, "default_expr": {"kind": "CONSTANT", "value": DEFAULTS[ann]}}})
    return path, ops


def _path_arg(body: dict[str, Any]) -> str:
    path = str(body.get("path") or "").strip().replace("\\", "/")
    if not PATH_OK.fullmatch(path) or ".." in path or path.startswith("/"):
        raise ValueError("Chemin invalide : relatif, se terminant par .py (ex. src/client.py).")
    return path


def _fields_arg(raw: Any, limit: int = 10) -> list[dict[str, str]]:
    out = []
    for f in (raw or [])[:limit]:
        name, ann = str(f.get("name") or "").strip(), str(f.get("annotation") or "str")
        if not IDENT.fullmatch(name) or ann not in DEFAULTS:
            raise ValueError("Paramètre invalide (nom simple, type texte/entier/décimal/oui-non).")
        out.append({"name": name, "annotation": ann})
    return out


def build_ops(body: dict[str, Any]) -> tuple[str, list[dict[str, Any]], str]:
    """(chemin, opérations Obsidure, mode) — mode « new » : le fichier ne doit pas exister ; « edit » : il doit exister ; « any » : l'un ou l'autre."""
    kind = str(body.get("kind") or "classe")
    if kind == "classe":
        path, ops = build_class_ops(body)
        return path, ops, "new"
    path = _path_arg(body)
    if kind == "champ":
        cls = str(body.get("class_name") or "").strip()
        fields = _fields_arg(body.get("fields") or [{"name": body.get("name"), "annotation": body.get("annotation") or "str"}], 1)
        if not IDENT.fullmatch(cls) or not fields:
            raise ValueError("Il faut le nom de la classe et un champ valide.")
        f = fields[0]
        return path, [{"kind": "ADD_FIELD", "target_path": path, "payload": {"class_name": cls, "name": f["name"], "annotation": f["annotation"], "default_expr": {"kind": "CONSTANT", "value": DEFAULTS[f["annotation"]]}}}], "edit"
    if kind == "fonction":
        name = str(body.get("name") or "").strip()
        if not IDENT.fullmatch(name):
            raise ValueError("Nom de fonction invalide.")
        args = _fields_arg(body.get("args"), 6)
        returns = str(body.get("returns") or "str")
        if returns not in DEFAULTS:
            raise ValueError("Type de retour invalide (texte, entier, décimal, oui/non).")
        ret_arg = str(body.get("returns_arg") or "").strip()
        if ret_arg and ret_arg not in {a["name"] for a in args}:
            raise ValueError("« retourne » doit nommer un des paramètres.")
        expr = {"kind": "NAME", "id": ret_arg} if ret_arg else {"kind": "CONSTANT", "value": DEFAULTS[returns]}
        ops = [{"kind": "ADD_FUNCTION", "target_path": path, "payload": {"name": name, "args": args, "returns": returns, "return_expr": expr}}]
        return path, ops, "any"
    raise ValueError("Geste Obsidure inconnu (classe, champ, fonction).")


def read_source(rel: str) -> str | None:
    t = _safe_target(rel)
    return t.read_text(encoding="utf-8") if t.is_file() else None


def _safe_target(rel: str) -> Path:
    p = Path(rel)
    if p.is_absolute() or ".." in p.parts or p.suffix not in ALLOWED_EXT or any(part.startswith(".") for part in p.parts):
        raise ValueError(f"Chemin refusé : {rel}")
    target = (root() / p).resolve()
    if root().resolve() not in target.parents:
        raise ValueError(f"Chemin hors de l'espace de travail : {rel}")
    return target


def exists(rel: str) -> bool:
    return _safe_target(rel).exists()


def write_files(files: dict[str, str]) -> list[str]:
    ensure()
    if not files or len(files) > MAX_FILES:
        raise ValueError("Entre 1 et 20 fichiers.")
    for rel, text in files.items():
        if len(text.encode("utf-8")) > MAX_FILE:
            raise ValueError(f"Fichier trop gros : {rel}")
    written = []
    for rel, text in files.items():
        target = _safe_target(rel)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")
        written.append(rel)
    return written


def check() -> dict[str, Any]:
    """Contrôle réel : compilation de chaque .py, puis pytest si un dossier tests/ existe (processus isolé, dossier personnel vide)."""
    r = ensure()
    problems: list[str] = []
    pys = [p for p in r.rglob("*.py") if ".git" not in p.parts]
    for p in pys:
        done = subprocess.run([sys.executable, "-I", "-X", "utf8", "-c", "import sys;compile(open(sys.argv[1],encoding='utf-8').read(),sys.argv[1],'exec')", str(p)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
                              env={"PYTHONDONTWRITEBYTECODE": "1", "SYSTEMROOT": os.environ.get("SYSTEMROOT", "")})
        if done.returncode != 0:
            problems.append(f"{p.relative_to(r).as_posix()} : {(done.stderr or done.stdout).strip().splitlines()[-1] if (done.stderr or done.stdout).strip() else 'erreur'}")
    tests = None
    if (r / "tests").is_dir():
        done = subprocess.run([sys.executable, "-I", "-X", "utf8", "-m", "pytest", "-q", "-p", "no:cacheprovider"], cwd=str(r), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90,
                              env={"PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(r), "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""), "USERPROFILE": str(r.parent), "HOME": str(r.parent)})
        tests = {"ok": done.returncode == 0, "tail": [l for l in (done.stdout + done.stderr).strip().splitlines() if l.strip()][-4:]}
    return {"files_checked": len(pys), "problems": problems, "compiles": not problems, "tests": tests}


def state() -> dict[str, Any]:
    if _ESPACE.get() and not (root() / ".git").is_dir():  # regarder un espace neuf ne crée rien sur le disque
        return {"root": str(root()), "files": [], "pending": [], "has_changes": False, "diff_stat": "", "diff": "", "history": [], "created": False}
    r = ensure()
    status = [l for l in _git("status", "--porcelain", "-uall").stdout.splitlines() if l.strip()]
    _git("add", "-N", ".")  # rend les nouveaux fichiers visibles dans le diff sans les valider
    diff = _git("diff", "--no-color", "--stat").stdout.strip(), _git("diff", "--no-color").stdout[:20000]
    files = sorted(p.relative_to(r).as_posix() for p in r.rglob("*") if p.is_file() and ".git" not in p.parts)
    log = [l for l in _git("log", "--oneline", "-n", "8").stdout.splitlines() if l.strip()]
    return {"root": str(r), "files": files, "pending": status, "has_changes": bool(status), "diff_stat": diff[0], "diff": diff[1], "history": log}


def keep(message: str) -> dict[str, Any]:
    ensure()
    msg = (message or "").strip()[:120] or "Travail Obsidure confirmé"
    _git("add", "-A")
    done = _git("commit", "-q", "-m", msg)
    return {"ok": done.returncode == 0, "output": (done.stdout + done.stderr).strip()[-300:], "pushed": False}


def undo() -> dict[str, Any]:
    r = ensure()
    resolved = r.resolve()
    if not os.environ.get("OBSIDIA_WORKSPACE") and not ((resolved.name == "default" or (_ESPACE.get() and resolved.name == f"espace-{_ESPACE.get()}")) and resolved.parent.name == SAFE_NAME):
        raise RuntimeError("Annulation refusée hors de l'espace de travail.")
    _git("reset", "-q", "--hard")
    _git("clean", "-fdq")
    return {"ok": True}
