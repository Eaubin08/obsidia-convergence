
"""Integration of native F10 evidence into the normal Brody turn.

No second cognitive engine.
No sovereign decision.
No automatic memory admission.
"""

from copy import deepcopy
import hashlib
import json

from brody.learning.native_grammar_construction import (
    consume_native_grammar_construction,
)


def _digest(value):

    raw = json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")

    return hashlib.sha256(raw).hexdigest()


def build_f10_turn_evidence(
    text,
    language,
):

    if (
        not isinstance(text, str)
        or not 1 <= len(text) <= 8192
    ):

        return {
            "status": "HOLD",
            "reason": "F10_SURFACE_SIZE_UNSUPPORTED",
            "native_pipeline_invoked": False,
        }

    if language not in {"fr", "en"}:

        return {
            "status": "HOLD",
            "reason": "F10_LANGUAGE_UNSUPPORTED",
            "native_pipeline_invoked": False,
        }

    request = {
        "operation": "X60_UNIFIED_LINGUISTIC_PIPELINE",

        "text": text,

        "language": language,

        "include_senses": True,

        "candidate_budget": 128,
    }

    result = consume_native_grammar_construction(
        deepcopy(request)
    )

    if not isinstance(result, dict):

        raise TypeError("F10_RESULT_CONTRACT_INVALID")

    if result.get("status") == "HOLD":

        return {
            "status": "HOLD",

            "reason": result.get(
                "reason", "F10_NATIVE_HOLD"
            ),

            "native_pipeline_invoked": True,

            "native_result": result,

            "request_sha256": _digest(request),

            "decision_authority": "KX108_ONLY",

            "execution_authorized": False,

            "memory_write": False,
        }

    if result.get("decision_authority") != "KX108_ONLY":

        raise ValueError("F10_AUTHORITY_DIVERGENCE")

    for field in (
        "verified_fact",
        "execution_authorized",
        "memory_write",
        "method_promoted",
        "method_learned",
        "method_discovered",
        "emits_act",
    ):

        if result.get(field) is True:

            raise ValueError(
                "F10_BOUNDARY_CONFLICT:" + field
            )

    return {
        "status": "F10_EVIDENCE_AVAILABLE",

        "source_text": text,

        "source_sha256":
            hashlib.sha256(
                text.encode("utf-8")
            ).hexdigest(),

        "language": language,

        "request_sha256": _digest(request),

        "native_result": result,

        "native_result_sha256":
            _digest(result),

        "native_pipeline_invoked": True,

        "independent_oracle_supplied": False,

        "functional_certification": "HOLD",

        "decision_authority": "KX108_ONLY",

        "execution_authorized": False,

        "memory_write": False,

        "verified_fact": False,
    }
