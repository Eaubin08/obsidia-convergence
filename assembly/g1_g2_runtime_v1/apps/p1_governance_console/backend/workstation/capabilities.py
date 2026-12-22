"""Capacités par type de ressource : seules les capacités dont le moteur est présent sont proposées comme disponibles.

Une transformation produit toujours un nouveau fichier dans le dossier des dérivés ; l'original n'est jamais modifié.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import time
import uuid
from pathlib import Path
from typing import Any

from .files import FileError, kind_of, resolve
from .machine import NO_WINDOW, run

IMAGE_FORMATS = {"png": "PNG", "jpg": "JPEG", "webp": "WEBP"}
CLIP = re.compile(r"\d{1,2}:\d{2}:\d{2}(\.\d{1,3})?\Z")


def _pil() -> bool:
    try:
        import PIL  # noqa: F401
        return True
    except ImportError:
        return False


def _py(name: str) -> bool:
    import importlib.util
    return importlib.util.find_spec(name) is not None


def catalogue() -> list[dict[str, Any]]:
    """Registre des capacités contextuelles. `state` : AVAILABLE, ENGINE_MISSING ou NOT_CONNECTED (moteur existant, contrat non raccordé)."""
    pil, ff, probe = _pil(), bool(shutil.which("ffmpeg")), bool(shutil.which("ffprobe"))
    ok = lambda cond: "AVAILABLE" if cond else "ENGINE_MISSING"  # noqa: E731
    rows = [
        ("image", "view", "Galerie et aperçu", "Obsidia", "AVAILABLE", ""), ("image", "convert", "Convertir et régler la qualité", "Pillow", ok(pil), ""), ("image", "resize", "Redimensionner", "Pillow", ok(pil), ""),
        ("image", "rotate", "Pivoter", "Pillow", ok(pil), ""), ("image", "cutout", "Détourer", "", "ENGINE_MISSING", "Aucun moteur de détourage installé"), ("image", "upscale", "Agrandir par modèle", "", "ENGINE_MISSING", "Aucun modèle d’agrandissement installé"),
        ("image", "generate", "Créer, retoucher, animer", "", "ENGINE_MISSING", "Aucun moteur de création d’images raccordé"),
        ("video", "view", "Lire", "Navigateur", "AVAILABLE", "Selon le format"), ("video", "metadata", "Métadonnées", "ffprobe", ok(probe), ""), ("video", "convert", "Convertir", "ffmpeg", ok(ff), ""), ("video", "clip", "Découper", "ffmpeg", ok(ff), ""),
        ("video", "audio", "Extraire le son", "ffmpeg", ok(ff), ""), ("video", "transcribe", "Transcrire", "", "ENGINE_MISSING", "Aucun moteur de transcription installé"),
        ("audio", "view", "Écouter", "Navigateur", "AVAILABLE", "Selon le format"), ("audio", "metadata", "Métadonnées", "ffprobe", ok(probe), ""), ("audio", "convert", "Convertir", "ffmpeg", ok(ff), ""), ("audio", "clip", "Découper", "ffmpeg", ok(ff), ""),
        ("audio", "transcribe", "Transcrire", "", "ENGINE_MISSING", "Aucun moteur de transcription installé"), ("audio", "speech", "Synthèse vocale", "", "NOT_CONNECTED", "CAP-BRD-05 existe dans OBSIDIA_UNIFIED ; aucun adaptateur P1"),
        ("document", "view", "Lire", "Obsidia", "AVAILABLE", "Texte et PDF"), ("document", "extract", "Extraire le texte", "pypdf, python-docx", ok(_py("pypdf") and _py("docx")), "PDF et DOCX"), ("document", "compare", "Comparer deux fichiers texte", "difflib", "AVAILABLE", ""),
        ("document", "ask", "Demander sur ce document", "Modèle local ou agent au choix", "AVAILABLE", "Le contexte transmis est affiché avant l’envoi"), ("document", "convert", "Convertir", "", "ENGINE_MISSING", "Ni pandoc ni LibreOffice installés"), ("document", "edit", "Modifier", "", "NOT_CONNECTED", "Écriture hors de l’espace d’Obsidure non autorisée par un mécanisme existant"),
        ("code", "view", "Lire et suivre les différences", "Git", ok(shutil.which("git")), ""), ("code", "edit", "Modifier dans l’éditeur", "VS Code", ok(shutil.which("code")), "Éditeur externe"), ("code", "agent", "Confier à un exécutant", "Claude Code, Codex, AGY", "AVAILABLE", "Selon les outils présents"),
        ("math", "lean_check", "Vérifier un fichier Lean", "Lean", ok(shutil.which("lean")), "Vérification du compilateur ; ne vaut pas validation du théorème par la gouvernance"), ("math", "axioms", "Relever sorry et axiomes", "Lecture du texte", "AVAILABLE", "Repérage textuel"),
        ("math", "symbolic", "Calcul symbolique", "SymPy", ok(_py("sympy")), "Expressions seulement"),
    ]
    return [{"type": t, "id": i, "label": n, "engine": e, "state": s, "limit": lim} for t, i, n, e, s, lim in rows]


class Derivatives:
    def __init__(self, folder: Path, load, save):
        self.folder, self._load, self._save = folder, load, save

    def history(self) -> list[dict[str, Any]]:
        return self._load() or []

    def _target(self, src: Path, ext: str) -> Path:
        self.folder.mkdir(parents=True, exist_ok=True)
        return self.folder / f"{src.stem[:80]}-{uuid.uuid4().hex[:6]}.{ext}"

    def transform(self, body: dict[str, Any]) -> dict[str, Any]:
        src, op = resolve(str(body.get("path") or "")), str(body.get("operation") or "")
        kind, start = kind_of(src.suffix.lower()), time.time()
        fmt = str(body.get("format") or "").lower()
        if kind == "image" and op in {"convert", "resize", "rotate"}:
            out = self._image(src, op, fmt, body)
        elif kind in {"video", "audio"} and op in {"convert", "clip", "audio"}:
            out = self._media(src, kind, op, fmt, body)
        else:
            raise FileError("CAPABILITY_NOT_AVAILABLE_FOR_THIS_TYPE", 409)
        entry = {"id": uuid.uuid4().hex[:10], "at": time.time(), "source": str(src), "result": str(out), "operation": op, "size": out.stat().st_size, "duration_s": round(time.time() - start, 2), "original_preserved": True}
        self._save(([entry] + self.history())[:300])
        return entry

    def _image(self, src: Path, op: str, fmt: str, body: dict[str, Any]) -> Path:
        from PIL import Image, ImageOps, UnidentifiedImageError
        fmt = fmt or {".jpeg": "jpg"}.get(src.suffix.lower(), src.suffix.lower().lstrip("."))
        if fmt not in IMAGE_FORMATS:
            fmt = "png"
        try:
            with Image.open(src) as im:
                im = ImageOps.exif_transpose(im)
                if op == "resize":
                    w = max(1, min(int(body.get("width") or im.width), 12000))
                    im = im.resize((w, max(1, round(im.height * w / im.width))), Image.LANCZOS)
                if op == "rotate":
                    im = im.rotate(-int(body.get("degrees") or 90), expand=True)
                if fmt == "jpg" and im.mode != "RGB":
                    im = im.convert("RGBA")
                    base = Image.new("RGB", im.size, "white")
                    base.paste(im, mask=im.getchannel("A"))
                    im = base
                out = self._target(src, fmt)
                im.save(out, IMAGE_FORMATS[fmt], **({"quality": max(1, min(int(body.get("quality") or 88), 100))} if fmt != "png" else {}))
                return out
        except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
            raise FileError(f"IMAGE_TRANSFORM_FAILED: {type(exc).__name__}", 422) from exc

    def _media(self, src: Path, kind: str, op: str, fmt: str, body: dict[str, Any]) -> Path:
        exe = shutil.which("ffmpeg")
        if not exe:
            raise FileError("ENGINE_MISSING", 409)
        allowed = {"mp3", "wav", "ogg", "flac", "m4a"} if kind == "audio" or op == "audio" else {"mp4", "webm"}
        fmt = fmt if fmt in allowed else ("mp3" if "mp3" in allowed else "mp4")
        cut: list[str] = []
        if op == "clip":
            a, b = str(body.get("start") or ""), str(body.get("end") or "")
            if not CLIP.match(a) or not CLIP.match(b):
                raise FileError("CLIP_BOUNDS_INVALID")
            cut = ["-ss", a, "-to", b]
        out = self._target(src, fmt)
        r = subprocess.run([exe, "-nostdin", "-v", "error", "-n", *cut, "-i", str(src), *(["-vn"] if op == "audio" else []), str(out)], capture_output=True, timeout=1800, creationflags=NO_WINDOW, stdin=subprocess.DEVNULL)
        if r.returncode or not out.exists():
            out.unlink(missing_ok=True)
            raise FileError("MEDIA_TRANSFORM_FAILED: " + r.stderr.decode("utf-8", "replace")[-300:], 422)
        return out


def media_metadata(raw: str) -> dict[str, Any]:
    p = resolve(raw)
    if kind_of(p.suffix.lower()) == "image":
        from PIL import Image
        with Image.open(p) as im:
            return {"format": im.format, "width": im.width, "height": im.height, "mode": im.mode}
    code, out, err = run(["ffprobe", "-v", "error", "-show_entries", "format=duration,bit_rate,format_long_name:stream=codec_type,codec_name,width,height,channels,sample_rate", "-of", "json", str(p)], 20)
    if code != 0:
        raise FileError("METADATA_NOT_READABLE", 422)
    return json.loads(out)


def extract_text(raw: str, limit: int = 200_000) -> dict[str, Any]:
    from .agents import redact
    from .files import text
    p = resolve(raw)
    ext = p.suffix.lower()
    try:
        if ext == ".pdf":
            from pypdf import PdfReader
            reader, parts, size = PdfReader(str(p)), [], 0
            for page in reader.pages[:400]:
                parts.append(page.extract_text() or "")
                size += len(parts[-1])
                if size > limit:
                    break
            full = "\n\n".join(parts)
        elif ext == ".docx":
            from docx import Document
            full = "\n".join(x.text for x in Document(str(p)).paragraphs)
        else:
            return text(raw, limit)
    except FileError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise FileError(f"EXTRACTION_FAILED: {type(exc).__name__}", 422) from exc
    return {"path": str(p), "text": redact(full[:limit]), "truncated": len(full) > limit, "size": p.stat().st_size}


def compare(a: str, b: str) -> dict[str, Any]:
    import difflib
    x, y = extract_text(a), extract_text(b)
    lines = list(difflib.unified_diff(x["text"].splitlines()[:8000], y["text"].splitlines()[:8000], x["path"], y["path"], lineterm=""))
    return {"identical": not lines, "text": "\n".join(lines[:6000]), "truncated": x["truncated"] or y["truncated"] or len(lines) > 6000}


def lean_project(p: Path) -> Path | None:
    return next((c for c in p.parents if (c / "lean-toolchain").exists() and ((c / "lakefile.lean").exists() or (c / "lakefile.toml").exists())), None)


def lean_scan(raw: str) -> dict[str, Any]:
    p = resolve(raw)
    if p.suffix.lower() != ".lean":
        raise FileError("NOT_A_LEAN_FILE")
    src = re.sub(r"/-[\s\S]*?-/|--[^\n]*", lambda m: "\n" * m.group(0).count("\n"), p.read_text(encoding="utf-8", errors="replace"))
    find = lambda rx: [{"line": src.count("\n", 0, m.start()) + 1, "name": m.group(1) if m.groups() else m.group(0)} for m in re.finditer(rx, src, re.M)]  # noqa: E731
    project = lean_project(p)
    return {"path": str(p), "theorems": find(r"^\s*(?:@\[[^\]]*\]\s*)?(?:private |protected )?(?:theorem|lemma)\s+(\S+)"), "axioms": find(r"^\s*(?:private |protected )?axiom\s+(\S+)"), "sorry": find(r"\b(?:sorry|admit)\b"),
            "project": str(project) if project else None, "toolchain": (project / "lean-toolchain").read_text(encoding="utf-8").strip() if project else None, "basis": "TEXT_ONLY"}


def lean_command(raw: str) -> dict[str, Any]:
    """Commande de vérification à exécuter dans un terminal visible : la sortie du compilateur fait foi, elle n'est pas résumée."""
    p = resolve(raw)
    if p.suffix.lower() != ".lean":
        raise FileError("NOT_A_LEAN_FILE")
    project = lean_project(p)
    quoted = "'" + str(p).replace("'", "''") + "'"
    return {"cwd": str(project or p.parent), "command": f"lake env lean {quoted}" if project else f"lean {quoted}"}


def symbolic(expression: str, operation: str) -> dict[str, Any]:
    """Calcul symbolique isolé dans un sous-processus limité en temps. Grammaire fermée : ni attribut, ni appel libre."""
    if not re.fullmatch(r"[0-9a-zA-Z_+\-*/^()., =]{1,400}", expression or "") or "__" in expression:
        raise FileError("EXPRESSION_INVALID")
    names = set(re.findall(r"[A-Za-z_]\w*", expression))
    functions = {"sin", "cos", "tan", "exp", "log", "sqrt", "pi", "E", "I", "Abs", "factorial"}
    if any(len(n) > 1 and n not in functions for n in names) or operation not in {"simplify", "expand", "factor", "diff", "integrate", "solve"}:
        raise FileError("EXPRESSION_INVALID")
    code = ("import sys,sympy as s\nfrom sympy.parsing.sympy_parser import parse_expr,standard_transformations as t,convert_xor\n"
            "e=parse_expr(sys.argv[1].replace('=','-(')+(')' if '=' in sys.argv[1] else ''),transformations=t+(convert_xor,))\nv=sorted(e.free_symbols,key=str);op=sys.argv[2]\n"
            "r=getattr(s,op)(e,v[0]) if op in('diff','integrate','solve') and v else getattr(s,op)(e)\nprint(r)")
    import sys
    try:
        r = subprocess.run([sys.executable, "-I", "-c", code, expression, operation], capture_output=True, timeout=15, creationflags=NO_WINDOW, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired as exc:
        raise FileError("CALCULATION_TIMEOUT", 408) from exc
    if r.returncode:
        raise FileError("CALCULATION_FAILED: " + r.stderr.decode("utf-8", "replace").strip().splitlines()[-1][:200], 422)
    return {"result": r.stdout.decode("utf-8", "replace").strip(), "engine": "SymPy", "status": "CALCULATED_NOT_PROVED"}
