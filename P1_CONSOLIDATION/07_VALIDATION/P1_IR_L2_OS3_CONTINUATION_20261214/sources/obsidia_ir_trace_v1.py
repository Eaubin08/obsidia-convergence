"""Read-only structural encoding for locally observed Python lab transitions.

This profile uses the historical 12-token IR alphabet. It records Python's
documented profiling callbacks (call/return/exception) and explicit probes from
the controlled lab adapter. It is not an executor, semantic interpreter, or
authenticated external observation channel.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from typing import Any, Callable

from obsidia_ir_l2_v1 import (
    IR_SOURCE_SPEC_SHA256,
    IR_TOKENS,
    IRStructureError,
    decode_ir_to_value,
)

TRACE_SCHEMA = "OBSIDIA_IR_L2_STRUCTURAL_V1"
_CAPTURE_PROVENANCE = "LOCAL_LAB_PYTHON_PROFILE_CAPTURE"
_CANONICAL = lambda value: json.dumps(
    value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
    allow_nan=False,
).encode("utf-8")


class IRTraceError(ValueError):
    pass


class LabProbe:
    """Explicit observations emitted by the controlled laboratory app."""

    def __init__(self) -> None:
        self.events: list[dict[str, Any]] = []

    def emit(self, primitive: str, *, source_ref: str, payload: Any) -> None:
        if primitive not in IR_TOKENS:
            raise IRTraceError("IR_TRACE_PRIMITIVE_NOT_IN_HISTORICAL_ALPHABET")
        if primitive in {"CALL", "RETURN", "ERROR", "TIME"}:
            raise IRTraceError("IR_TRACE_PROFILE_PRIMITIVE_RESERVED")
        if not isinstance(source_ref, str) or not source_ref.strip():
            raise IRTraceError("IR_TRACE_SOURCE_REF_INVALID")
        # A probe is an application-provided observation; it is not proof of
        # authenticity and is never upgraded to external attestation.
        json.dumps(payload, ensure_ascii=False, allow_nan=False)
        self.events.append({
            "primitive": primitive, "source_ref": source_ref,
            "payload": payload, "capture": "LAB_PROBE_CALLBACK",
        })


def capture_python_transition(callable_: Callable[..., Any], *args: Any,
                              source_ref: str, probe: LabProbe | None = None,
                              **kwargs: Any) -> tuple[Any, dict[str, Any]]:
    """Run only the caller-supplied lab callable and capture its Python trace.

    The callable runs as a laboratory action. This function does not authorize
    or invoke a production target and does not infer a unique cause.
    """
    if not callable(callable_) or not isinstance(source_ref, str) or not source_ref.strip():
        raise IRTraceError("IR_TRACE_CAPTURE_INPUT_INVALID")
    events: list[dict[str, Any]] = []
    prior = sys.getprofile()

    def profiler(frame: Any, event: str, arg: Any) -> None:
        if event not in {"call", "return", "exception"}:
            return
        primitive = {"call": "CALL", "return": "RETURN", "exception": "ERROR"}[event]
        module = str(frame.f_globals.get("__name__", "unknown"))
        qualname = str(frame.f_code.co_qualname)
        payload: dict[str, Any] = {"module": module, "qualname": qualname,
                                  "line": frame.f_lineno}
        if event == "return":
            try:
                json.dumps(arg, ensure_ascii=False, allow_nan=False)
                payload["return_value"] = arg
            except (TypeError, ValueError):
                payload["return_value_type"] = type(arg).__name__
        elif event == "exception":
            exc_type, exc_value, _tb = arg
            payload.update({"exception_type": getattr(exc_type, "__name__", "unknown"),
                            "exception_message": str(exc_value)[:512]})
        events.append({"primitive": primitive, "source_ref": source_ref,
                       "payload": payload, "capture": "SYS_PROFILE_CALLBACK",
                       "observed_monotonic_ns": time.monotonic_ns()})

    started = time.monotonic_ns()
    sys.setprofile(profiler)
    error: BaseException | None = None
    result: Any = None
    try:
        result = callable_(*args, **kwargs)
    except Exception as exc:
        # Return the captured failure as evidence; do not hide it or retry.
        error = exc
        events.append({"primitive": "ERROR", "source_ref": source_ref,
                       "payload": {"exception_type": type(exc).__name__,
                                   "exception_message": str(exc)[:512]},
                       "capture": "CALLER_EXCEPTION_CAPTURE",
                       "observed_monotonic_ns": time.monotonic_ns()})
    finally:
        sys.setprofile(prior)
    events.extend(probe.events if probe else [])
    events.append({"primitive": "TIME", "source_ref": source_ref,
                   "payload": {"started_ns": started,
                               "ended_ns": time.monotonic_ns()},
                   "capture": "LOCAL_MONOTONIC_CLOCK"})
    events.append({"primitive": "FLOW", "source_ref": source_ref,
                   "payload": {"ordered_event_count": len(events)},
                   "capture": "TRACE_SEQUENCE_CONTAINER"})
    if error is not None:
        result = {"status": "LAB_CALL_ERROR", "exception_type": type(error).__name__,
                  "exception_message": str(error)[:512]}
    return result, encode_trace_events(events, source_ref=source_ref)


def encode_trace_events(events: list[dict[str, Any]], *, source_ref: str) -> dict[str, Any]:
    if type(events) is not list or not events or len(events) > 4096:
        raise IRTraceError("IR_TRACE_EVENTS_INVALID")
    normalized = []
    for seq, event in enumerate(events):
        if (type(event) is not dict or set(event) - {
                "primitive", "source_ref", "payload", "capture", "observed_monotonic_ns"}):
            raise IRTraceError("IR_TRACE_EVENT_FIELDS_INVALID")
        if event.get("primitive") not in IR_TOKENS:
            raise IRTraceError("IR_TRACE_PRIMITIVE_NOT_IN_HISTORICAL_ALPHABET")
        if type(event.get("source_ref")) is not str or type(event.get("capture")) is not str:
            raise IRTraceError("IR_TRACE_EVENT_PROVENANCE_INVALID")
        payload = event.get("payload")
        try:
            json.dumps(payload, ensure_ascii=False, allow_nan=False)
        except (TypeError, ValueError) as exc:
            raise IRTraceError("IR_TRACE_PAYLOAD_NOT_JSON") from exc
        item = {"sequence": seq, "primitive": event["primitive"],
                "source_ref": event["source_ref"], "capture": event["capture"],
                "payload": payload}
        if (event["capture"] == "LAB_PROBE_CALLBACK" and type(payload) is dict
                and payload.get("source") == "client declaration"):
            item["epistemic_status"] = "DECLARED_NOT_OBSERVED"
        elif event["capture"] == "LAB_PROBE_CALLBACK":
            item["epistemic_status"] = "APPLICATION_PROBE_CAPTURED_NOT_AUTHENTICATED"
        else:
            item["epistemic_status"] = "OBSERVED_IN_LOCAL_LAB"
        if "observed_monotonic_ns" in event:
            item["observed_monotonic_ns"] = event["observed_monotonic_ns"]
        normalized.append(item)
    body = {
        "schema": TRACE_SCHEMA, "profile": "LOCAL_PYTHON_TRANSITION_TRACE_V1",
        "source_spec_sha256": IR_SOURCE_SPEC_SHA256,
        "ir_alphabet": sorted(IR_TOKENS), "source_ref": source_ref,
        "source": {"raw_source_bytes_observed": False,
                   "provenance": _CAPTURE_PROVENANCE,
                   "authenticity": "LOCAL_CAPTURE_NOT_EXTERNALLY_ATTESTED"},
        "events": normalized,
        "unknowns": ["APPLICATION_SEMANTICS_NOT_INFERRED",
                     "CAUSALITY_MAY_BE_NON_UNIQUE"],
        "information_loss": [],
        "authority": {"decision_authority": "KX108_ONLY", "allowed_to_decide": False,
                      "allowed_to_act": False, "execution_authorized": False,
                      "readonly": True},
    }
    body["ir_sha256"] = hashlib.sha256(_CANONICAL(body)).hexdigest()
    return body


def verify_trace_ir(ir: Any) -> dict[str, Any]:
    required = {"schema", "profile", "source_spec_sha256", "ir_alphabet", "source_ref",
                "source", "events", "unknowns", "information_loss", "authority", "ir_sha256"}
    if type(ir) is not dict or set(ir) != required or ir.get("schema") != TRACE_SCHEMA:
        raise IRTraceError("IR_TRACE_ENVELOPE_INVALID")
    if ir.get("profile") != "LOCAL_PYTHON_TRANSITION_TRACE_V1" or ir.get("source_spec_sha256") != IR_SOURCE_SPEC_SHA256:
        raise IRTraceError("IR_TRACE_CONTRACT_MISMATCH")
    digest_body = {key: value for key, value in ir.items() if key != "ir_sha256"}
    if hashlib.sha256(_CANONICAL(digest_body)).hexdigest() != ir.get("ir_sha256"):
        raise IRTraceError("IR_TRACE_DIGEST_MISMATCH")
    if ir["ir_alphabet"] != sorted(IR_TOKENS):
        raise IRTraceError("IR_TRACE_ALPHABET_MISMATCH")
    source = ir["source"]
    if (source != {"raw_source_bytes_observed": False,
                   "provenance": _CAPTURE_PROVENANCE,
                   "authenticity": "LOCAL_CAPTURE_NOT_EXTERNALLY_ATTESTED"}):
        raise IRTraceError("IR_TRACE_PROVENANCE_INVALID")
    auth = ir["authority"]
    if (auth.get("decision_authority") != "KX108_ONLY" or auth.get("allowed_to_decide") is not False
            or auth.get("allowed_to_act") is not False or auth.get("execution_authorized") is not False
            or auth.get("readonly") is not True):
        raise IRTraceError("IR_TRACE_AUTHORITY_BOUNDARY_INVALID")
    events = ir["events"]
    if type(events) is not list or not events:
        raise IRTraceError("IR_TRACE_EVENTS_INVALID")
    for seq, event in enumerate(events):
        if (type(event) is not dict or event.get("sequence") != seq
                or event.get("primitive") not in IR_TOKENS
                or type(event.get("source_ref")) is not str
                or event.get("epistemic_status") not in {
                    "DECLARED_NOT_OBSERVED", "APPLICATION_PROBE_CAPTURED_NOT_AUTHENTICATED",
                    "OBSERVED_IN_LOCAL_LAB"}):
            raise IRTraceError("IR_TRACE_EVENT_INVALID")
    return {"status": "VERIFIED_STRUCTURE_ONLY", "event_count": len(events),
            "primitives": sorted({event["primitive"] for event in events}),
            "authenticity": source["authenticity"], "execution_authorized": False}


def project_verified_ir_to_os3_readonly(ir: Any, *, text: str, client: Any = None) -> dict[str, Any]:
    """Send only a fixed advisory projection request through the existing OS3 client.

    Raw IR is not forwarded as an action, instruction, or authority. The
    historical OS Reverse contract receives a text projection and a fixed
    readonly IR-candidate summary containing the verified IR digest.
    """
    if type(ir) is not dict or type(ir.get("ir_sha256")) is not str:
        return {"status": "HOLD", "reason": "IR_OS3_INPUT_INVALID",
                "input_ir_verified": False, "execution_authorized": False,
                "decision_authority": "KX108_ONLY"}
    try:
        if ir.get("profile") == "LOCAL_PYTHON_TRANSITION_TRACE_V1":
            verify_trace_ir(ir)
        else:
            decode_ir_to_value(ir)
    except (IRTraceError, IRStructureError) as exc:
        return {"status": "HOLD", "reason": f"IR_OS3_INPUT_UNVERIFIED:{exc}",
                "input_ir_verified": False, "execution_authorized": False,
                "decision_authority": "KX108_ONLY"}
    if type(text) is not str or len(text) > 32_000:
        return {"status": "HOLD", "reason": "IR_OS3_PROJECTION_TEXT_INVALID",
                "input_ir_verified": True, "execution_authorized": False,
                "decision_authority": "KX108_ONLY"}
    if client is None:
        from periphery.agents.agent_obsidure import OSTradClient
        client = OSTradClient()
    candidate = {
        "intent": "analysis",
        "constraints": ["READONLY", "ADVISORY_ONLY", "NO_ACT", "NO_VERDICT"],
        "unknowns": ["SEMANTIC_INTERPRETATION_NOT_PERFORMED"],
        "verified_ir_sha256": ir["ir_sha256"],
    }
    result = client.project_readonly(text, ir_candidate=candidate)
    if type(result) is not dict:
        return {"status": "HOLD", "reason": "OS3_CLIENT_RESPONSE_INVALID",
                "input_ir_verified": True, "input_ir_sha256": ir["ir_sha256"],
                "execution_authorized": False}
    return {**result, "input_ir_verified": True, "input_ir_sha256": ir["ir_sha256"],
            "raw_ir_forwarded": False, "execution_authorized": False,
            "decision_authority": "KX108_ONLY"}
