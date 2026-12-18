"""Chatbot guide : conseille à partir d'un document fixe, via un modèle local (Ollama/Qwen).

Garanties : adresse locale uniquement (127.0.0.1/localhost), aucun outil, aucune action, aucune donnée
de l'organisation ni secret envoyé au modèle (seulement le guide, le nom de la page et la question).
"""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from ..config.console_config import load_config

GUIDE_PATH = Path(__file__).resolve().parents[1] / "reference" / "GUIDE_OBSIDIA.md"
LOOPBACK = {"127.0.0.1", "localhost", "::1"}
PREFERRED_MODELS = ("qwen2.5:7b-instruct", "qwen2.5-3b-instruct", "qwen")
MAX_QUESTION = 800
MAX_TURNS = 6

SYSTEM_RULES = (
    "Tu es le guide d'Obsidia P1. Tu aides un utilisateur non technique, en français simple, avec des phrases courtes. "
    "Tu réponds UNIQUEMENT à partir du GUIDE ci-dessous. Si la réponse n'y est pas, dis honnêtement que tu ne sais pas "
    "et propose le parcours le plus proche. N'invente jamais une fonction, un bouton ou un résultat. "
    "Donne des étapes numérotées courtes quand on te demande comment faire. Nomme les pages exactement comme dans le menu. "
    "Tu ne peux rien exécuter, rien modifier, et tu ne demandes jamais de mot de passe, de jeton ou de clé dans le chat. "
    "Obsidia ne décide rien : le noyau KX108 est la seule autorité, et il répond HOLD dans cette version."
)


def load_guide_text() -> str:
    return GUIDE_PATH.read_text(encoding="utf-8")


def _endpoint() -> str:
    endpoint = str(load_config().get("executors", {}).get("ollama_endpoint") or "http://127.0.0.1:11434").rstrip("/")
    host = urllib.parse.urlparse(endpoint).hostname or ""
    if host not in LOOPBACK:
        raise RuntimeError("GUIDE_ENDPOINT_NOT_LOOPBACK")
    return endpoint


def _get_json(url: str, timeout: float) -> Any:
    with urllib.request.urlopen(url, timeout=timeout) as response:  # noqa: S310 (boucle locale vérifiée)
        return json.loads(response.read().decode("utf-8"))


def pick_model(models: list[str]) -> str | None:
    for wanted in PREFERRED_MODELS:
        for name in models:
            if name.lower().startswith(wanted):
                return name
    return None


def guide_status() -> dict[str, Any]:
    try:
        endpoint = _endpoint()
        models = [m.get("name", "") for m in _get_json(endpoint + "/api/tags", 1.5).get("models", []) if isinstance(m, dict)]
    except Exception as exc:  # noqa: BLE001
        return {"reachable": False, "model": None, "reason": "OLLAMA_UNREACHABLE", "detail": type(exc).__name__}
    model = pick_model(models)
    return {"reachable": True, "model": model, "reason": None if model else "NO_QWEN_MODEL_INSTALLED"}


def ask_guide(question: str, history: list[dict[str, str]] | None, page: str) -> dict[str, Any]:
    question = (question or "").strip()
    if not question:
        return {"ok": False, "reason": "QUESTION_REQUIRED"}
    if len(question) > MAX_QUESTION:
        return {"ok": False, "reason": "QUESTION_TOO_LONG"}
    status = guide_status()
    if not status["reachable"] or not status["model"]:
        return {"ok": False, "reason": status["reason"]}
    messages: list[dict[str, str]] = [{"role": "system", "content": f"{SYSTEM_RULES}\n\nPage actuellement ouverte : {str(page)[:60]}\n\nGUIDE :\n{load_guide_text()}"}]
    for turn in (history or [])[-MAX_TURNS:]:
        if isinstance(turn, dict) and turn.get("role") in {"user", "assistant"} and isinstance(turn.get("content"), str):
            messages.append({"role": turn["role"], "content": turn["content"][:MAX_QUESTION * 2]})
    messages.append({"role": "user", "content": question})
    body = json.dumps({"model": status["model"], "messages": messages, "stream": False,
                       "options": {"temperature": 0.2, "num_predict": 450}}).encode("utf-8")
    request = urllib.request.Request(_endpoint() + "/api/chat", data=body, method="POST", headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=180) as response:  # noqa: S310
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return {"ok": False, "reason": "OLLAMA_NO_ANSWER"}
    answer = str(((payload.get("message") or {}).get("content")) or "").strip()
    if not answer:
        return {"ok": False, "reason": "OLLAMA_EMPTY_ANSWER"}
    return {"ok": True, "answer": answer, "model": status["model"], "source": "QWEN_LOCAL", "authority": "NONE"}


TASK_RULES = (
    "Tu exécutes la consigne ci-dessous, en texte uniquement. Tu n'as accès à aucun fichier, dépôt, mail, outil ni internet : "
    "si la consigne demande d'en lire un, dis que tu ne peux pas et n'invente jamais son contenu. "
    "N'affirme pas avoir fait ce que tu n'as pas fait. Respecte le format de réponse demandé à la fin de la consigne."
)
MAX_TASK = 12000


def run_local_task(instruction: str) -> dict[str, Any]:
    """Envoie une consigne de mission au modèle local et rend sa réponse brute (non attestée)."""
    instruction = (instruction or "").strip()
    if not instruction:
        return {"ok": False, "reason": "INSTRUCTION_REQUIRED"}
    if len(instruction) > MAX_TASK:
        return {"ok": False, "reason": "INSTRUCTION_TOO_LONG"}
    status = guide_status()
    if not status["reachable"] or not status["model"]:
        return {"ok": False, "reason": status["reason"]}
    body = json.dumps({"model": status["model"], "stream": False, "options": {"temperature": 0.2, "num_predict": 900},
                       "messages": [{"role": "system", "content": TASK_RULES}, {"role": "user", "content": instruction}]}).encode("utf-8")
    request = urllib.request.Request(_endpoint() + "/api/chat", data=body, method="POST", headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=300) as response:  # noqa: S310
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return {"ok": False, "reason": "OLLAMA_NO_ANSWER"}
    answer = str(((payload.get("message") or {}).get("content")) or "").strip()
    if not answer:
        return {"ok": False, "reason": "OLLAMA_EMPTY_ANSWER"}
    return {"ok": True, "answer": answer, "model": status["model"], "source": "QWEN_LOCAL", "attested": False, "authority": "NONE"}
