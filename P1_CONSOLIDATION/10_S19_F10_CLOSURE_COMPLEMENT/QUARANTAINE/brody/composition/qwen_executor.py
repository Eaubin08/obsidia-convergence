"""brody/composition/qwen_executor.py — Qwen comme exécuteur subordonné uniquement.

Qwen/Ollama est utilisé UNIQUEMENT comme générateur de texte subordonné,
jamais comme arbitre souverain ou moteur de décision cognitive.

Gouvernance :
- Toute sortie est SUBORDINATE_OUTPUT, jamais BRODY_NATIVE_OUTPUT
- Aucune autorité sur les décisions Brody/KX108
- advisory_only=True, les sorties ne sont jamais des preuves
- Le contexte cognitif (IS, IST, Lyapunov, OS3) est géré par Brody, pas Qwen
- Si Qwen est absent (QWEN_UNAVAILABLE), Brody continue sans lui

Source: X138 scope item 14 — Qwen as subordinate executor only.
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, Optional
import urllib.error
import urllib.request
from urllib.parse import urlparse

EXECUTOR_ID = "QWEN_SUBORDINATE_EXECUTOR_V1"
DECISION_AUTHORITY = "KX108_ONLY"
OUTPUT_PROVENANCE = "SUBORDINATE_OUTPUT"


class QwenUnavailableError(RuntimeError):
    """Qwen/Ollama not reachable or not configured."""
    pass


def _ollama_endpoint() -> str:
    """Resolve and validate Ollama endpoint (loopback only)."""
    raw = os.getenv("OBSIDIA_STUDIO_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
    u = urlparse(raw)
    if (
        u.scheme != "http"
        or u.hostname not in ("localhost", "127.0.0.1", "::1")
        or u.username
        or u.password
        or u.query
        or u.fragment
        or u.path not in ("", "/")
    ):
        raise QwenUnavailableError(
            "QWEN_ENDPOINT_MUST_BE_LOOPBACK: set OBSIDIA_STUDIO_OLLAMA_URL"
        )
    return raw + "/api/chat"


def _qwen_model() -> str:
    model = os.getenv("OBSIDIA_QWEN_MODEL", "").strip()
    if not model:
        # Fallback to generic studio model
        model = os.getenv("OBSIDIA_STUDIO_OLLAMA_MODEL", "").strip()
    if not model:
        raise QwenUnavailableError(
            "QWEN_MODEL_NOT_CONFIGURED: set OBSIDIA_QWEN_MODEL"
        )
    return model


def execute_qwen_subordinate(
    prompt: str,
    *,
    system_context: Optional[str] = None,
    timeout: int = 60,
    max_tokens: int = 512,
) -> Dict[str, Any]:
    """Execute Qwen as a subordinate text generator.

    Qwen receives a prompt prepared by Brody's native pipeline and returns
    raw text. Brody retains all cognitive authority — Qwen only generates text.

    Args:
        prompt: The text prompt prepared by Brody.
        system_context: Optional system context message.
        timeout: Request timeout in seconds.
        max_tokens: Maximum response tokens.

    Returns:
        Dict with 'text', 'provenance', 'qwen_model', governance flags.
        On failure, returns a QWEN_UNAVAILABLE result (never raises by default).

    Raises:
        QwenUnavailableError only if explicitly re-raised by caller.
    """
    try:
        endpoint = _ollama_endpoint()
        model = _qwen_model()
    except QwenUnavailableError as exc:
        return _unavailable_result(str(exc))

    messages = []
    if system_context:
        messages.append({"role": "system", "content": system_context})
    messages.append({"role": "user", "content": prompt})

    payload = json.dumps({
        "model": model,
        "messages": messages,
        "stream": False,
        "options": {"num_predict": max_tokens},
    }).encode("utf-8")

    req = urllib.request.Request(
        endpoint,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, json.JSONDecodeError) as exc:
        return _unavailable_result(f"QWEN_REQUEST_FAILED:{type(exc).__name__}:{exc}")

    text = (
        body.get("message", {}).get("content", "")
        or body.get("response", "")
        or ""
    ).strip()

    return {
        "text": text,
        "qwen_model": model,
        "provenance": OUTPUT_PROVENANCE,
        "decision_authority": DECISION_AUTHORITY,
        "is_sovereign": False,
        "is_brody_native": False,
        "advisory_only": True,
        "human_approval_required": True,
        "qwen_evidence_applied": True,
    }


def _unavailable_result(reason: str) -> Dict[str, Any]:
    return {
        "text": "",
        "qwen_model": "QWEN_UNAVAILABLE",
        "provenance": "QWEN_UNAVAILABLE",
        "unavailable_reason": reason,
        "decision_authority": DECISION_AUTHORITY,
        "is_sovereign": False,
        "is_brody_native": False,
        "advisory_only": True,
        "human_approval_required": True,
        "qwen_evidence_applied": False,
    }


def qwen_executor_self_check() -> Dict[str, Any]:
    return {
        "executor_id": EXECUTOR_ID,
        "role": "SUBORDINATE_TEXT_GENERATOR",
        "decision_authority": DECISION_AUTHORITY,
        "is_sovereign": False,
        "emits_act": False,
        "kernel_mutation": False,
        "memory_write": False,
        "canonical_write": False,
        "advisory_only": True,
        "output_provenance": OUTPUT_PROVENANCE,
        "qwen_model": os.getenv("OBSIDIA_QWEN_MODEL", "NOT_CONFIGURED"),
    }
