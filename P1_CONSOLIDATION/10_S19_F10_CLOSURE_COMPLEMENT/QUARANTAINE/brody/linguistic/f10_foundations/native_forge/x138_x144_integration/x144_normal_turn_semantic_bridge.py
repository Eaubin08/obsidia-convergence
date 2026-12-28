
"""Final F10 structural context for the canonical Brody turn.

This bridge does not replace the canonical response.
Historical evidence is not admitted as current truth.
KX108 remains the exclusive decision authority.
"""

from copy import deepcopy
import hashlib
import json

from .x144_semantic_phonetic_chain import (
    x144_native_event_semantic_chain,
)


def _digest(value):

    return hashlib.sha256(
        json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()


def _guard(envelope):

    if not isinstance(envelope, dict):
        raise TypeError("NATIVE_ENVELOPE_REQUIRED")

    if envelope.get("decision_authority") != (
        "KX108_ONLY"
    ):
        raise ValueError("NATIVE_AUTHORITY_DIVERGENCE")

    for field in (
        "execution_authorized",
        "memory_write",
        "verified_fact",
        "method_promoted",
        "emits_act",
    ):

        if envelope.get(field) is True:

            raise ValueError(
                "NATIVE_BOUNDARY_CONFLICT:" + field
            )

    return envelope


def build_x144_turn_context(
    text,
    language,
    f10_evidence=None,
    memory_context=None,
    *,
    existing_frame=None,
):

    if (
        not isinstance(text, str)
        or not 1 <= len(text) <= 8192
    ):

        return {
            "status": "HOLD",
            "reason": "X144_SURFACE_UNSUPPORTED",
        }

    if language not in {"fr", "en"}:

        return {
            "status": "HOLD",
            "reason": "X144_LANGUAGE_UNSUPPORTED",
        }

    source_hash = hashlib.sha256(
        text.encode("utf-8")
    ).hexdigest()

    try:

        envelope = _guard(
            x144_native_event_semantic_chain(
                text=text,
                language=language,
                existing_frame=existing_frame,
            )
        )

        semantic = envelope.get("result")

        if not isinstance(semantic, dict):

            return {
                "status": "HOLD",

                "reason":
                    "X144_SEMANTIC_PAYLOAD_UNAVAILABLE",

                "native_result": envelope,

                "decision_authority": "KX108_ONLY",
            }

        if semantic.get("status") == "HOLD":

            return {
                "status": "HOLD",

                "reason": semantic.get(
                    "reason",
                    "NATIVE_SEMANTIC_HOLD",
                ),

                "native_result": envelope,

                "decision_authority": "KX108_ONLY",
            }

        if semantic.get("source_sha256") != source_hash:

            raise ValueError(
                "X144_SOURCE_HASH_DIVERGENCE"
            )

        if semantic.get("language") != language:

            raise ValueError(
                "X144_LANGUAGE_DIVERGENCE"
            )

        closure = semantic.get("semantic_closure")

        ir = semantic.get("governable_ir")

        if not isinstance(closure, dict):

            raise TypeError(
                "SEMANTIC_CLOSURE_REQUIRED"
            )

        if not isinstance(ir, dict):

            raise TypeError(
                "GOVERNABLE_IR_REQUIRED"
            )

        if type(closure.get("closed")) is not bool:

            raise TypeError(
                "SEMANTIC_CLOSURE_STATE_REQUIRED"
            )

        f10_ref = None

        if isinstance(f10_evidence, dict):

            if f10_evidence.get(
                "source_sha256"
            ) == source_hash:

                f10_ref = {
                    "source_bound": True,

                    "sha256":
                        _digest(f10_evidence),

                    "status":
                        f10_evidence.get("status"),
                }

        memory_ref = None

        if isinstance(memory_context, dict):

            memory_ref = {
                "sha256":
                    _digest(memory_context),

                "status":
                    memory_context.get("status"),

                "session_id":
                    memory_context.get("session_id"),

                "historical_memory_as_live_memory":
                    False,
            }

        context = {

            "schema":
                "F10_X144_NORMAL_TURN_CONTEXT_V1",

            "status": (
                "STRUCTURAL_SEMANTIC_CLOSED"

                if closure["closed"]

                else "STRUCTURAL_SEMANTIC_OPEN"
            ),

            "source_sha256": source_hash,

            "language": language,

            "native_semantic_result":
                semantic,

            "f10_linguistic_reference":
                f10_ref,

            "memory_continuity_reference":
                memory_ref,

            "semantic_closure":
                closure,

            "governable_ir":
                ir,

            "open_reasons":
                deepcopy(
                    semantic.get("open_reasons", [])
                ),

            "event_index_conflicts":
                deepcopy(
                    semantic.get(
                        "event_index_conflicts", []
                    )
                ),

            "semantic_chain_invoked":
                True,

            "semantic_closure_is_verified_truth":
                False,

            "f10_frame_shared_with_x144":
                existing_frame is not None,

            "existing_turn_frame_reused":
                existing_frame is not None,

            "memory_influenced_semantic_inference":
                False,

            "phonetic_projection_invoked":
                False,

            "canonical_response_modified":
                False,

            "decision_authority":
                "KX108_ONLY",

            "execution_authorized":
                False,

            "memory_write":
                False,

            "verified_fact":
                False,

            "effective_gate":
                "HOLD",
        }

        context["context_sha256"] = (
            _digest(context)
        )

        return context

    except Exception as exc:

        return {
            "status": "HOLD",

            "reason": type(exc).__name__,

            "detail": str(exc)[:2048],

            "source_sha256": source_hash,

            "language": language,

            "decision_authority": "KX108_ONLY",

            "execution_authorized": False,

            "memory_write": False,
        }
