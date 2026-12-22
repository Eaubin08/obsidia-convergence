"""brody/orchestration/qwen_fallback.py — Repli consultatif gouverné vers Qwen (non souverain).

Garantit :
  - Qwen désactivé par défaut (0 appel, 100% CPU).
  - Aucune autorité décisionnelle (decision_authority = "KX108_ONLY").
  - Contexte en lecture seule préalablement sélectionné uniquement (aucun dump complet du corpus).
  - Nettoyage et élimination des balises de réflexion interne (<thinking>, scratchpad).
  - Enveloppe consultative non publiable (publication_permitted = False).

Frontière : KX108_ONLY.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
import re
import urllib.error
import urllib.request
from typing import Any, Callable, Mapping, Optional
from urllib.parse import urlparse


_REASONING_PAIRS = (
    ("<thinking>", "</thinking>"),
    ("<scratchpad>", "</scratchpad>"),
    ("[INTERNAL]", "[/INTERNAL]"),
    ("[HIDDEN]", "[/HIDDEN]"),
)


def clean_model_output(text: str) -> str:
    """Élimine les balises de réflexion privées et normalise le texte de sortie."""
    if not isinstance(text, str):
        return ""
    working = text.strip()
    for opener, closer in _REASONING_PAIRS:
        while opener in working:
            start = working.find(opener)
            end = working.find(closer, start + len(opener))
            if end != -1:
                working = (working[:start] + working[end + len(closer):]).strip()
            else:
                working = working[:start].strip()
                break
    return working


_ALLOWED_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})


def _call_loopback_qwen(endpoint: str, model_name: str, query: str, safe_context: dict[str, Any], timeout: float = 15.0) -> str:
    parsed = urlparse(endpoint)
    if parsed.hostname not in _ALLOWED_LOOPBACK_HOSTS:
        raise ValueError(f"NON_LOOPBACK_ENDPOINT_FORBIDDEN:{parsed.hostname}")
    url = endpoint.rstrip("/") + "/chat/completions"
    system_prompt = (
        "Tu es un assistant consultatif auxiliaire pour Brody (Obsidia). "
        "Tu n'as aucune autorité de décision (KX108_ONLY). Réponds de manière concise et factuelle en français."
    )
    payload = {
        "model": model_name,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Question: {query}\nContexte autorisé: {json.dumps(safe_context, ensure_ascii=False, default=str)[:600]}"},
        ],
        "max_tokens": 220,
        "temperature": 0.2,
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload, default=str).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = json.loads(resp.read().decode("utf-8"))
        choices = body.get("choices") or []
        if choices and isinstance(choices[0], dict):
            msg = choices[0].get("message") or {}
            return str(msg.get("content") or "").strip()
    return ""


@dataclass
class GovernedQwenFallback:
    """Adaptateur de repli consultatif gouverné."""
    enabled: bool = False
    model_name: str = "qwen2.5-3b-instruct-q4_k_m"
    endpoint: str = "http://127.0.0.1:8080/v1"
    model_calls_count: int = 0
    provider_fn: Optional[Callable[[str, dict[str, Any]], str]] = None

    def consult(
        self,
        query: str,
        *,
        preselected_context: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Exécute une consultation de repli uniquement si explicitement activé."""
        if not self.enabled:
            return {
                "status": "DISABLED",
                "consultative_answer": None,
                "model_calls": 0,
                "author": "NATIVE_BRODY",
                "decision_authority": "KX108_ONLY",
                "publication_permitted": False,
                "reason": "Qwen fallback is disabled by configuration (native pure execution).",
            }

        # Contexte sélectionné en lecture seule uniquement
        safe_context = preselected_context or {}

        # Si un fournisseur local connecté/injecté est fourni
        if self.provider_fn is not None:
            try:
                raw_response = self.provider_fn(
                    query, safe_context
                )
                self.model_calls_count += 1

            except Exception as exc:

                return {
                    "status": "FALLBACK_UNAVAILABLE",
                    "consultative_answer": None,
                    "model_calls": 0,
                    "model_calls_attempted": 1,
                    "author": "NATIVE_BRODY",
                    "decision_authority": "KX108_ONLY",
                    "publication_permitted": False,
                    "is_consultative": False,
                    "error_type": type(exc).__name__,
                }
        else:
            try:
                raw_response = _call_loopback_qwen(self.endpoint, self.model_name, query, safe_context)
                self.model_calls_count += 1
            except Exception as exc:
                return {
                    "status": "FALLBACK_UNAVAILABLE",
                    "consultative_answer": (
                        f"Repli consultatif Qwen indisponible sur {self.endpoint} ({type(exc).__name__}). "
                        f"Inconnus exposés sans hallucination (KX108_ONLY)."
                    ),
                    "model_calls": 0,
                    "author": "NATIVE_BRODY",
                    "decision_authority": "KX108_ONLY",
                    "publication_permitted": False,
                    "is_consultative": False,
                    "error": str(exc),
                }

        cleaned_response = clean_model_output(raw_response)
        evidence_hash = hashlib.sha256(
            f"QWEN_CONSULT:{query}:{cleaned_response}".encode("utf-8")
        ).hexdigest()

        return {
            "status": "FALLBACK_CONSULTATIVE",
            "consultative_answer": cleaned_response,
            "model_calls": 1,
            "model_name": self.model_name,
            "author": "QWEN",
            "decision_authority": "KX108_ONLY",
            "publication_permitted": False,
            "is_consultative": True,
            "evidence_hash": evidence_hash,
            "context_summary": {
                "keys_provided": list(safe_context.keys()),
                "readonly_attested": True,
            },
        }


# T09B21_NATIVE_QWEN_PROVIDER

def native_qwen_provider(
    query: str,
    safe_context: dict,
) -> str:

    """Reuse the existing subordinate Ollama executor."""

    import json
    import os

    from brody.composition.qwen_executor import (
        execute_qwen_subordinate,
    )

    model = os.getenv(
        "OBSIDIA_QWEN_MODEL", ""
    ).strip()

    if model != "qwen2.5-coder:3b":

        raise ValueError(
            "EXPECTED_LOCAL_QWEN_MODEL_NOT_CONFIGURED"
        )

    if not isinstance(query, str):

        raise ValueError("QUERY_REQUIRED")

    if len(query) > 16000:

        raise ValueError("QUERY_BOUND_EXCEEDED")

    if not isinstance(safe_context, dict):

        raise ValueError(
            "PRESELECTED_CONTEXT_REQUIRED"
        )

    # Reuse the historic bounded context convention.
    # No filesystem, tools or full-memory export.

    context = json.dumps(
        safe_context,
        ensure_ascii=False,
        default=str,
    )[:600]

    result = execute_qwen_subordinate(
        prompt=query,
        system_context=(
            "Auxiliary local language model for Brody. "
            "Return proposals only. "
            "No decision authority. "
            "No execution or authorization. "
            "Selected advisory context: " + context
        ),
        timeout=120,
        max_tokens=512,
    )

    if not isinstance(result, dict):

        raise ValueError("NATIVE_QWEN_RESULT_REQUIRED")

    if (
        result.get("provenance")
            != "SUBORDINATE_OUTPUT"
        or result.get("qwen_model") != model
        or result.get("advisory_only") is not True
        or result.get("decision_authority")
            != "KX108_ONLY"
        or result.get("is_sovereign") is not False
        or result.get("is_brody_native") is not False
        or result.get("human_approval_required")
            is not True
    ):

        raise ValueError(
            "QWEN_UNAVAILABLE_OR_BOUNDARY_REJECTED"
        )

    text = clean_model_output(
        result.get("text", "")
    )

    if not text:

        raise ValueError("EMPTY_QWEN_OUTPUT")

    return text
