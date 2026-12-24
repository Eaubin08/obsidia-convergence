"""Exécute, en LECTURE SEULE, les capacités reprises dans OBSIDIA_UNIFIED (liste blanche, processus isolés).

Chaque appel lance `python -I` sur le dossier de la capacité avec un délai maximal ; rien n'est importé dans le
processus du produit. Aucune capacité n'écrit, n'agit ni ne décide : l'autorité reste à KX108.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

# capacité -> fonction autorisée de son adapter_p1.py (aucune autre n'est appelable)
ALLOWED = {
    "CAP-MEM-01": "search_memory",
    "CAP-CTX-01": "build_context_packet",
    "CAP-ORCH-01": "classify_message",
    "CAP-COMP-01": "compose_answer_sections",
    "CAP-PROV-01": "merkle_seal",
    "CAP-SIG-01": "sigma_consult",
    "CAP-LEAN-01": "proof_status",
    "CAP-BRD-06": "route_message",
    "CAP-BRD-06:converse": "converse",
    "CAP-OBS-03": "compile_preview",
    "CAP-OBS-03:apply": "apply_in_memory",
    "CAP-OBS-03:describe": "describe",
    "CAP-MEM-01:status": "memory_status",
    "CAP-JRV-01": "route",
}
TIMEOUT_SECONDS = 25
TIMEOUT_OVERRIDES = {"CAP-BRD-06:converse": 120}
_RUNNER = ("import sys,json;sys.path.insert(0,sys.argv[1]);import adapter_p1 as a;"
           "fn=getattr(a,sys.argv[2]);args=json.loads(sys.stdin.read());"
           "print(json.dumps(fn(**args),ensure_ascii=False,default=str))")


def unified_root() -> Path:
    return Path(os.environ.get("OBSIDIA_UNIFIED_PATH") or (Path.home() / "OBSIDIA_UNIFIED"))


def labs_root() -> Path:
    return Path(os.environ.get("OBSIDIA_CAPABILITY_LABS") or (Path.home() / "ObsidiaCorpus" / "capability_labs"))


def _capability_dir(cap_id: str) -> Path | None:
    base = unified_root() / "capabilities"
    return next(iter(base.glob(f"{cap_id}_*")), None) if base.is_dir() else None


def prepare_lab(cap_id: str) -> Path | None:
    """Dossier prêt à l'emploi. Pour une capacité qui a des données (lab.json), les copie depuis `sources/` (une seule fois)."""
    cap = _capability_dir(cap_id)
    if cap is None or not (cap / "adapter_p1.py").is_file():
        return None
    lab_file = cap / "lab.json"
    data = json.loads(lab_file.read_text(encoding="utf-8")).get("data", []) if lab_file.is_file() else []
    if not data:
        return cap
    stamp = f"{(cap / 'adapter_p1.py').stat().st_mtime_ns}:{lab_file.stat().st_mtime_ns}"
    lab = labs_root() / cap_id
    marker = lab / ".built_from"
    if marker.is_file() and marker.read_text(encoding="utf-8") == stamp:
        return lab
    if lab.exists():
        shutil.rmtree(lab)
    shutil.copytree(cap, lab, ignore=shutil.ignore_patterns("tests", "STATUS.json", "__pycache__", "PROVENANCE.md", "_copies.json"))
    for item in data:
        source = unified_root() / "sources" / item["from"]
        if not source.is_file():
            shutil.rmtree(lab, ignore_errors=True)
            return None
        target = lab / item["to"]
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    marker.write_text(stamp, encoding="utf-8")
    return lab


def _empty_home() -> Path:
    """Dossier personnel VIDE donné aux capacités : elles ne voient ni Bureau, ni clés, ni jetons de la machine."""
    home = labs_root() / "_home"
    home.mkdir(parents=True, exist_ok=True)
    return home


def run_capability(cap_id: str, **kwargs: Any) -> dict[str, Any] | None:
    """Résultat de la fonction autorisée, ou None si la capacité est absente ou échoue (jamais d'exception)."""
    function = ALLOWED.get(cap_id)
    folder = prepare_lab(cap_id.split(":")[0]) if function else None
    if folder is None:
        return None
    try:
        done = subprocess.run([sys.executable, "-I", "-X", "utf8", "-c", _RUNNER, str(folder), function], input=json.dumps(kwargs, ensure_ascii=False),
                              capture_output=True, text=True, encoding="utf-8", timeout=TIMEOUT_OVERRIDES.get(cap_id, TIMEOUT_SECONDS), cwd=str(folder),
                              env={"PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""), "USERPROFILE": str(_empty_home()), "HOME": str(_empty_home())})
        return json.loads(done.stdout)
    except (subprocess.TimeoutExpired, ValueError, TypeError, OSError):
        return None


MATRIX = {"matrix": {"lecture": {"droit": 1}}}


def ask_chain(question: str, limit: int = 3) -> dict[str, Any]:
    """Chaîne mémoire -> contexte -> voix. Chaque étape dit si elle a tourné ; aucune ne décide ni n'agit."""
    steps: dict[str, Any] = {}
    memory = run_capability("CAP-MEM-01", query=question, limit=limit)
    steps["memory"] = {"ran": memory is not None, "ok": bool(memory and memory.get("ok")), "reason": (memory or {}).get("reason")}
    results = (memory or {}).get("results") or []
    states = [{"state_id": f"mem-{i}", "state_type": "memory_item", "source_ref": str(r.get("source_ref") or "memoire"),
               "payload": {"title": r.get("title")}, "summary": str(r.get("title") or "")[:200]} for i, r in enumerate(results)]
    context = run_capability("CAP-CTX-01", query=question, states=states, capability_matrix=MATRIX)
    steps["context"] = {"ran": context is not None, "ok": bool(context and context.get("ok")), "reason": (context or {}).get("reason"),
                        "states": len(((context or {}).get("packet") or {}).get("state") or [])}
    voice = run_capability("CAP-COMP-01", message=question, items=results, context_packet=(context or {}).get("packet"))
    steps["voice"] = {"ran": voice is not None}
    return {"available": memory is not None, "question": question, "steps": steps, "results": results,
            "sources_lines": (voice or {}).get("sources_lines", []), "qualification_lines": (voice or {}).get("qualification_lines", []),
            "creator_authority_granted": bool((voice or {}).get("creator_authority_granted")),
            "read_only": True, "authority": "NONE", "kernel_authority": "KX108_ONLY"}
