
"""Source-bound native response evidence context.

Keep linguistic evidence, cognitive observations,
memory candidates and repair requests distinct.

No conversion of structural observations into facts.
No external model invocation.
"""

from copy import deepcopy
from pathlib import Path
import hashlib
import json


HERE = Path(__file__).resolve().parent

BINDINGS_SHA256 = "7b4046c3bbe7c9188578efc7e50f39f4bd29abeef899a4d1b0c1b3497d763bbc"

MAX_CONTEXT_BYTES = 8 * 1024 * 1024

MAX_ENGINE_ORGANS = 32


def _encode(value):

    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")


def _digest(value):

    return hashlib.sha256(
        _encode(value)
    ).hexdigest()


def _boundary():

    return {
        "decision_authority": "KX108_ONLY",
        "execution_authorized": False,
        "verified_fact": False,
        "memory_write": False,
        "method_promotion": False,
    }


def _hold(reason, **details):

    return {
        "status": "HOLD",
        "reason": reason,
        **details,
        **_boundary(),
    }


def load_response_bindings():

    raw = (
        HERE / "NATIVE_RESPONSE_ORGAN_BINDINGS.json"
    ).read_bytes()

    if hashlib.sha256(raw).hexdigest() != BINDINGS_SHA256:
        raise ValueError("NATIVE_RESPONSE_BINDING_HASH_INVALID")

    return json.loads(raw)


# ==================================================
# 4. PRESERVE ACTUAL PRODUCER RESULTS
# ==================================================

def project_native_evidence(name, value):

    if value is None:

        return {
            "organ": name,
            "availability": "ABSENT",
            "source_result_sha256": None,
            "payload": None,
            "fact_admission": False,
        }

    if not isinstance(value, dict):

        return {
            "organ": name,
            "availability": "UNALIGNED_SCHEMA",
            "source_type": type(value).__name__,
            "source_result_sha256": None,
            "payload": None,
            "fact_admission": False,
        }

    encoded = _encode(value)

    if len(encoded) > MAX_CONTEXT_BYTES:

        return {
            "organ": name,
            "availability": "BUDGET_EXCEEDED",
            "source_result_sha256":
                hashlib.sha256(encoded).hexdigest(),
            "payload": None,
            "fact_admission": False,
        }

    status = value.get("status")

    unresolved = (

        isinstance(status, str)

        and status in {

            "HOLD",

            "MULTI",

            "ERROR",

            "FAIL",

            "INSUFFICIENT_EVIDENCE",

            "UNDERDETERMINED",

            "AMBIGUOUS",
        }
    )

    return {

        "organ":
            name,

        "availability": (

            "UNRESOLVED"

            if unresolved

            else "OBSERVATION_AVAILABLE"
        ),

        "native_status":
            status,

        "native_reason":
            value.get("reason"),

        "source_result_sha256":
            hashlib.sha256(encoded).hexdigest(),

        "payload":
            deepcopy(value),

        "fact_admission":
            False,

        "behavioral_correctness_inferred":
            False,
    }


# ==================================================
# 5. BUILD THE NATIVE RESPONSE INPUT
# ==================================================

def build_native_response_context(
    user_text,
    language,
    *,
    linguistic_evidence=None,
    cognitive_packet=None,
    memory_context=None,
    semantic_context=None,
    learning_context=None,
    repair_context=None,
    engine_results=None,
):

    try:

        if not isinstance(user_text, str) or not user_text:
            return _hold("RESPONSE_SOURCE_TEXT_REQUIRED")

        if len(user_text) > 32768:
            return _hold("RESPONSE_TEXT_BUDGET_EXCEEDED")

        if language not in {"fr", "en"}:
            return _hold("RESPONSE_LANGUAGE_UNSUPPORTED")

        bindings = load_response_bindings()

        inputs = {

            "linguistic":
                linguistic_evidence,

            "cognitive":
                cognitive_packet,

            "memory":
                memory_context,

            "semantic":
                semantic_context,

            "learning":
                learning_context,

            "repair":
                repair_context,
        }

        organs = [

            project_native_evidence(name, value)

            for name, value in inputs.items()
        ]

        additional = []

        if isinstance(engine_results, dict):

            declared = set(
                bindings["turn_engine_result_fields"]
            )

            for name in sorted(
                declared & set(engine_results)
            ):

                if not name.startswith("f10_"):
                    continue

                if len(additional) >= MAX_ENGINE_ORGANS:
                    break

                additional.append(

                    project_native_evidence(
                        name,
                        engine_results[name],
                    )
                )

        available = [

            item["organ"]

            for item in organs + additional

            if item["availability"] == (
                "OBSERVATION_AVAILABLE"
            )
        ]

        unresolved = [

            {
                "organ": item["organ"],
                "native_status": item.get("native_status"),
                "native_reason": item.get("native_reason"),
            }

            for item in organs + additional

            if item["availability"] != (
                "OBSERVATION_AVAILABLE"
            )
        ]

        body = {

            "schema":
                "F10_NATIVE_RESPONSE_CONTEXT_V1",

            "user_text":
                user_text,

            "user_text_sha256":
                hashlib.sha256(
                    user_text.encode("utf-8")
                ).hexdigest(),

            "language":
                language,

            "native_evidence_organs":
                organs,

            "additional_engine_observations":
                additional,

            "available_organ_names":
                available,

            "unresolved_organ_observations":
                unresolved,

            "verified_propositions":
                [],

            "propositions_admitted":
                False,

            "response_semantic_plan":
                None,

            "native_realization_performed":
                False,

            "external_model_called":
                False,

            **_boundary(),
        }

        encoded = _encode(body)

        if len(encoded) > MAX_CONTEXT_BYTES:

            return _hold(

                "NATIVE_RESPONSE_CONTEXT_BUDGET_EXCEEDED",

                context_bytes=len(encoded),
            )

        return {

            "status": (

                "NATIVE_RESPONSE_EVIDENCE_CONTEXT_AVAILABLE"

                if available

                else "HOLD"
            ),

            "context":
                body,

            "context_sha256":
                hashlib.sha256(encoded).hexdigest(),

            "available_organ_count":
                len(available),

            "unresolved_organ_count":
                len(unresolved),

            "native_response_generated":
                False,

            "response_semantic_planning_required":
                True,

            **_boundary(),
        }

    except Exception as exc:

        return _hold(

            type(exc).__name__,

            detail=str(exc)[:2048],
        )


# ==================================================
# 6. RELOAD AND VALIDATE A RESPONSE CONTEXT
# ==================================================

def validate_native_response_context(context):

    try:

        if not isinstance(context, dict):
            return _hold("NATIVE_RESPONSE_CONTEXT_REQUIRED")

        if context.get("status") != (
            "NATIVE_RESPONSE_EVIDENCE_CONTEXT_AVAILABLE"
        ):
            return _hold("NATIVE_RESPONSE_CONTEXT_NOT_AVAILABLE")

        body = context["context"]

        if _digest(body) != context["context_sha256"]:
            return _hold("RESPONSE_CONTEXT_HASH_DIVERGENCE")

        if body.get("decision_authority") != "KX108_ONLY":
            return _hold("RESPONSE_CONTEXT_AUTHORITY_INVALID")

        for organ in (

            body["native_evidence_organs"]

            + body["additional_engine_observations"]
        ):

            payload = organ.get("payload")

            if payload is None:
                continue

            if _digest(payload) != organ[
                "source_result_sha256"
            ]:
                return _hold("NATIVE_EVIDENCE_HASH_DIVERGENCE")

            if organ.get("fact_admission") is not False:
                return _hold("UNAUTHORIZED_FACT_ADMISSION")

        return {

            "status":
                "NATIVE_RESPONSE_CONTEXT_INTEGRITY_AVAILABLE",

            "context_sha256":
                context["context_sha256"],

            "native_evidence_integrity_checked":
                True,

            "native_evidence_truth_certified":
                False,

            **_boundary(),
        }

    except Exception as exc:

        return _hold(

            type(exc).__name__,

            detail=str(exc)[:2048],
        )
