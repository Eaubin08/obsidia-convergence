"""Read-only structural encoding for locally observed Python lab transitions.

This profile uses the historical 12-token IR alphabet. It records Python's
documented profiling callbacks (call/return/exception) and explicit probes from
the controlled lab adapter. It is not an executor, semantic interpreter, or
authenticated external observation channel.
"""
from __future__ import annotations

import hashlib
import ast
import dis
import inspect
import json
import math
import sys
import textwrap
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
_CAPTURE_POLICIES = {
    "SYS_PROFILE_CALLBACK": ({"CALL"}, "OBSERVED_IN_LOCAL_LAB"),
    "CALLER_RESULT_CAPTURE": ({"RETURN"}, "OBSERVED_IN_LOCAL_LAB"),
    "CALLER_EXCEPTION_CAPTURE": ({"ERROR"}, "OBSERVED_IN_LOCAL_LAB"),
    "LOCAL_MONOTONIC_CLOCK": ({"TIME"}, "OBSERVED_IN_LOCAL_LAB"),
    "TRACE_SEQUENCE_CONTAINER": ({"FLOW"}, "OBSERVED_IN_LOCAL_LAB"),
    "LAB_PROBE_CALLBACK": ({"READ", "WRITE", "EVENT", "STATE", "VALUE"},
                            "APPLICATION_PROBE_CAPTURED_NOT_AUTHENTICATED"),
    "AST_STATIC_STRUCTURE": ({"COND", "LOOP"}, "STATICALLY_IDENTIFIED"),
    "PYTHON_OPCODE_TRACE": ({"COND", "LOOP"}, "OBSERVED_IN_LOCAL_LAB"),
    "HTTPX_REQUEST_EVENT_HOOK": ({"CALL"}, "OBSERVED_IN_LOCAL_LAB"),
    "HTTPX_RESPONSE_EVENT_HOOK": ({"RETURN"}, "OBSERVED_IN_LOCAL_LAB"),
    "HTTPX_TRANSPORT_ERROR": ({"ERROR"}, "OBSERVED_IN_LOCAL_LAB"),
    "PLAYWRIGHT_DOM_EVENT_LISTENER": ({"EVENT"}, "OBSERVED_IN_LOCAL_LAB"),
    "PLAYWRIGHT_DOM_PERFORMANCE_CLOCK": ({"TIME"}, "OBSERVED_IN_LOCAL_LAB"),
    "PLAYWRIGHT_DOM_STATE_SNAPSHOT": ({"STATE"}, "OBSERVED_IN_LOCAL_LAB"),
    "PLAYWRIGHT_DOM_MUTATION_OBSERVER": ({"WRITE"}, "OBSERVED_IN_LOCAL_LAB"),
    "WINDOWS_UIA_INVOKE_CALL": ({"CALL"}, "OBSERVED_IN_LOCAL_LAB"),
    "STRACE_SYSCALL_RECORD": ({"CALL", "RETURN", "ERROR"}, "OBSERVED_IN_LOCAL_LAB"),
    "STRACE_SYSCALL_TIME": ({"TIME"}, "OBSERVED_IN_LOCAL_LAB"),
    "WSL_FILE_STATE_SNAPSHOT": ({"STATE"}, "OBSERVED_IN_LOCAL_LAB"),
}
_TRACE_PROFILES = {
    "LOCAL_PYTHON_TRANSITION_TRACE_V1",
    "HTTPX_OPENAPI_LOCAL_CAPTURE_V1",
    "BROWSER_DOM_EVENT_CAPTURE_V1",
}
_VALID_PHASES = {"BEFORE_CAPTURE", "DURING_EXECUTION", "AFTER_CAPTURE", "PHASE_UNKNOWN"}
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
        self._sink: list[dict[str, Any]] | None = None
        self._capture_finished = False

    def emit(self, primitive: str, *, source_ref: str, payload: Any) -> None:
        if primitive not in IR_TOKENS:
            raise IRTraceError("IR_TRACE_PRIMITIVE_NOT_IN_HISTORICAL_ALPHABET")
        if primitive in {"CALL", "RETURN", "ERROR", "TIME", "FLOW", "COND", "LOOP"}:
            raise IRTraceError("IR_TRACE_PROFILE_PRIMITIVE_RESERVED")
        if not isinstance(source_ref, str) or not source_ref.strip():
            raise IRTraceError("IR_TRACE_SOURCE_REF_INVALID")
        # Snapshot the JSON value at observation time. JSON round-tripping
        # detaches nested containers and captures exactly the representable
        # value; it does not authenticate the producer.
        try:
            payload_snapshot = json.loads(json.dumps(
                payload, ensure_ascii=False, allow_nan=False))
        except (TypeError, ValueError) as exc:
            raise IRTraceError("IR_TRACE_PAYLOAD_NOT_JSON") from exc
        event = {
            "primitive": primitive, "source_ref": source_ref,
            "payload": payload_snapshot, "capture": "LAB_PROBE_CALLBACK",
            "observed_monotonic_ns": time.monotonic_ns(),
        }
        if self._sink is not None:
            event["phase"] = "DURING_EXECUTION"
            self._sink.append(event)
        else:
            event["phase"] = "AFTER_CAPTURE" if self._capture_finished else "BEFORE_CAPTURE"
            self.events.append(event)


def capture_python_transition(callable_: Callable[..., Any], *args: Any,
                              source_ref: str, probe: LabProbe | None = None,
                              profile_modules: set[str] | None = None,
                              **kwargs: Any) -> tuple[Any, dict[str, Any]]:
    """Run only the caller-supplied lab callable and capture its Python trace.

    The callable runs as a laboratory action. This function does not authorize
    or invoke a production target and does not infer a unique cause.
    """
    if not callable(callable_) or not isinstance(source_ref, str) or not source_ref.strip():
        raise IRTraceError("IR_TRACE_CAPTURE_INPUT_INVALID")
    events: list[dict[str, Any]] = []
    prior = sys.getprofile()
    pre_events = list(probe.events) if probe else []
    if probe:
        probe.events.clear()
        probe._sink = events
    for event in pre_events:
        event["phase"] = "BEFORE_CAPTURE"
        events.append(event)

    def profiler(frame: Any, event: str, arg: Any) -> None:
        if event != "call":
            return
        module = str(frame.f_globals.get("__name__", "unknown"))
        if profile_modules is not None and module not in profile_modules:
            return
        primitive = "CALL"
        payload: dict[str, Any] = {
            "module": module,
            "qualname": str(frame.f_code.co_qualname), "line": frame.f_lineno,
        }
        events.append({"primitive": primitive, "source_ref": source_ref,
                       "payload": payload, "capture": "SYS_PROFILE_CALLBACK",
                       "observed_monotonic_ns": time.monotonic_ns(),
                       "phase": "DURING_EXECUTION"})

    started = time.monotonic_ns()
    sys.setprofile(profiler)
    error: Exception | None = None
    result: Any = None
    try:
        result = callable_(*args, **kwargs)
    except Exception as exc:
        error = exc
        events.append({"primitive": "ERROR", "source_ref": source_ref,
                       "payload": {"exception_type": type(exc).__name__,
                                   "exception_message": str(exc)[:512]},
                       "capture": "CALLER_EXCEPTION_CAPTURE",
                       "observed_monotonic_ns": time.monotonic_ns(),
                       "phase": "DURING_EXECUTION"})
    finally:
        sys.setprofile(prior)
        if probe:
            probe._sink = None
            probe._capture_finished = True
    ended = time.monotonic_ns()
    events.append({"primitive": "TIME", "source_ref": source_ref,
                   "payload": {"started_ns": started, "ended_ns": ended},
                   "capture": "LOCAL_MONOTONIC_CLOCK",
                   "observed_monotonic_ns": ended, "phase": "DURING_EXECUTION"})
    if error is None:
        return_payload: dict[str, Any] = {
            "module": getattr(callable_, "__module__", "unknown"),
            "qualname": getattr(callable_, "__qualname__", type(callable_).__name__),
        }
        try:
            json.dumps(result, ensure_ascii=False, allow_nan=False)
            return_payload["return_value"] = result
        except (TypeError, ValueError):
            return_payload["return_value_type"] = type(result).__name__
        events.append({"primitive": "RETURN", "source_ref": source_ref,
                       "payload": return_payload, "capture": "CALLER_RESULT_CAPTURE",
                       "observed_monotonic_ns": time.monotonic_ns(),
                       "phase": "DURING_EXECUTION"})
    flow_time = time.monotonic_ns()
    events.append({"primitive": "FLOW", "source_ref": source_ref,
                   "payload": {"ordered_event_count": len(events)},
                   "capture": "TRACE_SEQUENCE_CONTAINER",
                   "observed_monotonic_ns": flow_time,
                   "phase": "DURING_EXECUTION"})
    events.sort(key=lambda event: event.get("observed_monotonic_ns", float("inf")))
    if error is not None:
        result = {"status": "LAB_CALL_ERROR", "exception_type": type(error).__name__,
                  "exception_message": str(error)[:512]}
    return result, encode_trace_events(events, source_ref=source_ref,
                                       capture_window=(started, flow_time))


def capture_python_control_flow(callable_: Callable[..., Any], *args: Any,
                                source_ref: str, probe: LabProbe | None = None,
                                **kwargs: Any) -> tuple[Any, dict[str, Any]]:
    """Use AST and CPython opcode tracing to separate static and taken flow.

    This records supported Python bytecode branches and loop iterator steps.
    It does not infer a business meaning for conditions or statements.
    """
    if not callable(callable_) or not hasattr(callable_, "__code__"):
        raise IRTraceError("IR_CONTROL_CALLABLE_NOT_PYTHON")
    if probe is None:
        probe = LabProbe()
    try:
        source_lines, base_line = inspect.getsourcelines(callable_)
        source = textwrap.dedent("".join(source_lines))
        tree = ast.parse(source)
    except (OSError, TypeError, IndentationError, SyntaxError) as exc:
        raise IRTraceError("IR_CONTROL_SOURCE_UNAVAILABLE") from exc
    functions = [node for node in ast.walk(tree)
                 if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                 and node.name == callable_.__name__]
    if not functions:
        raise IRTraceError("IR_CONTROL_FUNCTION_AST_NOT_FOUND")
    function_node = functions[0]
    controls = [node for node in ast.walk(function_node)
                if isinstance(node, (ast.If, ast.IfExp, ast.While, ast.For, ast.AsyncFor))]
    control_records: list[dict[str, Any]] = []
    for node in controls:
        if isinstance(node, (ast.If, ast.IfExp, ast.While)):
            control_records.append(("COND", node))
        if isinstance(node, (ast.While, ast.For, ast.AsyncFor)):
            control_records.append(("LOOP", node))
    for primitive, node in control_records:
        probe.events.append({
            "primitive": primitive,
            "source_ref": f"{source_ref}#ast:{type(node).__name__}:{node.lineno}",
            "payload": {"status": "STATICALLY_IDENTIFIED",
                        "node_kind": type(node).__name__,
                        "source_line": node.lineno + base_line - 1,
                        "end_line": getattr(node, "end_lineno", node.lineno) + base_line - 1},
            "capture": "AST_STATIC_STRUCTURE",
            "observed_monotonic_ns": time.monotonic_ns(),
            "phase": "BEFORE_CAPTURE",
        })

    instructions = list(dis.get_instructions(callable_))
    by_offset = {instruction.offset: instruction for instruction in instructions}
    loop_counts: dict[int, int] = {}
    pending: dict[int, tuple[str, dis.Instruction, int | None, int | None]] = {}
    previous_trace = sys.gettrace()

    def ast_node_for(kind: type[ast.AST], line: int | None) -> ast.AST | None:
        candidates = [node for node in controls if isinstance(node, kind)
                      and line is not None
                      and node.lineno + base_line - 1 <= line
                      <= getattr(node, "end_lineno", node.lineno) + base_line - 1]
        return min(candidates, key=lambda node: getattr(node, "end_lineno", node.lineno) - node.lineno) if candidates else None

    def append_dynamic(primitive: str, instruction: dis.Instruction,
                       payload: dict[str, Any]) -> None:
        if probe._sink is None:
            return
        probe._sink.append({
            "primitive": primitive,
            "source_ref": f"{source_ref}#bytecode:{instruction.offset}",
            "payload": {"opcode": instruction.opname, "offset": instruction.offset,
                        **payload},
            "capture": "PYTHON_OPCODE_TRACE",
            "observed_monotonic_ns": time.monotonic_ns(),
            "phase": "DURING_EXECUTION",
        })

    def local_trace(frame: Any, event: str, arg: Any) -> Any:
        frame.f_trace_opcodes = True
        if event != "opcode":
            return local_trace
        offset = frame.f_lasti
        instruction = by_offset.get(offset)
        if instruction is None:
            return local_trace
        key = id(frame)
        previous = pending.pop(key, None)
        if previous is not None:
            previous_kind, previous_instruction, target, fallthrough = previous
            line = getattr(getattr(previous_instruction, "positions", None), "lineno", None)
            if line is None:
                line = previous_instruction.starts_line
            if previous_kind == "COND":
                node = ast_node_for((ast.If, ast.IfExp, ast.While), line)
                taken = offset == target if target is not None else offset != fallthrough
                opname = previous_instruction.opname
                condition_value: bool | None = None
                if "IF_FALSE" in opname:
                    condition_value = not taken
                elif "IF_TRUE" in opname:
                    condition_value = taken
                append_dynamic("COND", previous_instruction, {
                    "status": "BRANCH_OBSERVED",
                    "ast_node_kind": type(node).__name__ if node else None,
                    "ast_source_line": node.lineno if node else None,
                    "branch_taken": bool(taken),
                    "condition_value": condition_value,
                    "successor_offset": offset,
                    "causal_uniqueness": "NOT_ASSERTED",
                })
            elif previous_kind == "FOR_ITER":
                node = ast_node_for((ast.For, ast.AsyncFor), line)
                terminated = target is not None and offset != fallthrough
                loop_counts[previous_instruction.offset] = loop_counts.get(previous_instruction.offset, 0) + (0 if terminated else 1)
                append_dynamic("LOOP", previous_instruction, {
                    "status": "ITERATION_TERMINATION_OBSERVED" if terminated else "ITERATION_OBSERVED",
                    "ast_node_kind": type(node).__name__ if node else None,
                    "ast_source_line": node.lineno if node else None,
                    "iteration_index": loop_counts[previous_instruction.offset],
                    "successor_offset": offset,
                })
        opname = instruction.opname
        offsets = [item.offset for item in instructions]
        next_offset = next((value for value in offsets if value > offset), None)
        if ((opname.startswith("POP_JUMP") or opname.startswith("JUMP_IF"))
                and "IF" in opname):
            pending[key] = ("COND", instruction,
                            instruction.argval if isinstance(instruction.argval, int) else None,
                            next_offset)
        elif opname == "FOR_ITER":
            pending[key] = ("FOR_ITER", instruction,
                            instruction.argval if isinstance(instruction.argval, int) else None,
                            next_offset)
        elif "JUMP_BACKWARD" in opname:
            line = getattr(getattr(instruction, "positions", None), "lineno", None)
            node = ast_node_for(ast.While, line or frame.f_lineno)
            if node is not None:
                loop_counts[offset] = loop_counts.get(offset, 0) + 1
                append_dynamic("LOOP", instruction, {
                    "status": "ITERATION_OBSERVED", "ast_node_kind": "While",
                    "ast_source_line": node.lineno,
                    "iteration_index": loop_counts[offset],
                    "successor_offset": instruction.argval,
                })
        return local_trace

    def traced_call() -> Any:
        def global_trace(frame: Any, event: str, arg: Any) -> Any:
            if event == "call" and frame.f_code is callable_.__code__:
                frame.f_trace_opcodes = True
                return local_trace
            return None
        sys.settrace(global_trace)
        try:
            return callable_(*args, **kwargs)
        finally:
            sys.settrace(previous_trace)

    return capture_python_transition(traced_call, source_ref=source_ref, probe=probe,
                                     profile_modules={callable_.__module__})


def encode_trace_events(events: list[dict[str, Any]], *, source_ref: str,
                        capture_window: tuple[int, int] | None = None,
                        profile: str = "LOCAL_PYTHON_TRANSITION_TRACE_V1") -> dict[str, Any]:
    if type(events) is not list or not events or len(events) > 4096:
        raise IRTraceError("IR_TRACE_EVENTS_INVALID")
    if profile not in _TRACE_PROFILES:
        raise IRTraceError("IR_TRACE_PROFILE_UNKNOWN")
    normalized = []
    for seq, event in enumerate(events):
        if (type(event) is not dict or set(event) - {
                "primitive", "source_ref", "payload", "capture", "observed_monotonic_ns",
                "phase"}):
            raise IRTraceError("IR_TRACE_EVENT_FIELDS_INVALID")
        if event.get("primitive") not in IR_TOKENS:
            raise IRTraceError("IR_TRACE_PRIMITIVE_NOT_IN_HISTORICAL_ALPHABET")
        if (type(event.get("source_ref")) is not str or type(event.get("capture")) is not str
                or not event.get("capture")):
            raise IRTraceError("IR_TRACE_EVENT_PROVENANCE_INVALID")
        payload = event.get("payload")
        try:
            json.dumps(payload, ensure_ascii=False, allow_nan=False)
        except (TypeError, ValueError) as exc:
            raise IRTraceError("IR_TRACE_PAYLOAD_NOT_JSON") from exc
        item = {"sequence": seq, "primitive": event["primitive"],
                "source_ref": event["source_ref"], "capture": event["capture"],
                "payload": payload,
                "phase": event.get("phase", "PHASE_UNKNOWN")}
        item["epistemic_status"] = _event_epistemic_status(item)
        if "observed_monotonic_ns" in event:
            item["observed_monotonic_ns"] = event["observed_monotonic_ns"]
        normalized.append(item)
    body = {
        "schema": TRACE_SCHEMA, "profile": profile,
        "source_spec_sha256": IR_SOURCE_SPEC_SHA256,
        "ir_alphabet": sorted(IR_TOKENS), "source_ref": source_ref,
        "capture_window": ({"started_ns": capture_window[0],
                            "ended_ns": capture_window[1]}
                           if capture_window is not None else None),
        "source": {"raw_source_bytes_observed": False,
                   "provenance": "CAPTURE_PROVENANCE_IS_A_CLAIM",
                   "authenticity": "NOT_AUTHENTICATED"},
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


def _event_epistemic_status(event: dict[str, Any]) -> str:
    capture = event.get("capture")
    primitive = event.get("primitive")
    policy = _CAPTURE_POLICIES.get(capture)
    if policy is None:
        return "UNQUALIFIED_PROVENANCE"
    allowed_primitives, status = policy
    if primitive not in allowed_primitives:
        raise IRTraceError("IR_TRACE_PRODUCER_PRIMITIVE_MISMATCH")
    payload = event.get("payload")
    if capture == "LAB_PROBE_CALLBACK":
        if type(payload) is dict and payload.get("source") == "client declaration":
            return "DECLARED_NOT_OBSERVED"
        if event.get("phase") != "DURING_EXECUTION":
            return "APPLICATION_PROBE_OUTSIDE_CAPTURE"
    if capture == "AST_STATIC_STRUCTURE":
        expected = ({"If", "IfExp", "While"} if primitive == "COND"
                    else {"While", "For", "AsyncFor"})
        if (type(payload) is not dict or payload.get("node_kind") not in expected
                or payload.get("status") != "STATICALLY_IDENTIFIED"
                or type(payload.get("source_line")) is not int
                or type(payload.get("end_line")) is not int):
            raise IRTraceError("IR_TRACE_STATIC_AST_PAYLOAD_INVALID")
    if capture == "PYTHON_OPCODE_TRACE":
        if type(payload) is not dict:
            raise IRTraceError("IR_TRACE_OPCODE_PAYLOAD_INVALID")
        if primitive == "COND" and (payload.get("status") != "BRANCH_OBSERVED"
                or type(payload.get("branch_taken")) is not bool
                or type(payload.get("successor_offset")) is not int):
            raise IRTraceError("IR_TRACE_BRANCH_PAYLOAD_INVALID")
        if primitive == "LOOP" and (type(payload.get("iteration_index")) is not int
                or payload.get("iteration_index") < (
                    0 if payload.get("status") == "ITERATION_TERMINATION_OBSERVED" else 1)
                or type(payload.get("successor_offset")) is not int):
            raise IRTraceError("IR_TRACE_LOOP_PAYLOAD_INVALID")
    if capture == "AST_STATIC_STRUCTURE" and payload.get("node_kind") not in {
                "If", "IfExp", "While", "For", "AsyncFor"}:
        raise IRTraceError("IR_TRACE_STATIC_AST_PAYLOAD_INVALID")
    if capture == "SYS_PROFILE_CALLBACK":
        if (type(payload) is not dict or type(payload.get("module")) is not str
                or type(payload.get("qualname")) is not str
                or type(payload.get("line")) is not int):
            raise IRTraceError("IR_TRACE_PROFILE_PAYLOAD_INVALID")
        if any(k in payload for k in ("return_value", "return_value_type")):
            raise IRTraceError("IR_TRACE_CALL_PROFILE_PAYLOAD_INVALID")
    if capture == "CALLER_RESULT_CAPTURE":
        if (type(payload) is not dict or type(payload.get("module")) is not str
                or type(payload.get("qualname")) is not str
                or not ({"return_value", "return_value_type"} & set(payload))):
            raise IRTraceError("IR_TRACE_CALLER_RESULT_PAYLOAD_INVALID")
    if capture == "HTTPX_REQUEST_EVENT_HOOK":
        if (type(payload) is not dict or type(payload.get("method")) is not str
                or type(payload.get("url")) is not str
                or type(payload.get("path_template")) is not str
                or type(payload.get("parameters")) is not dict
                or type(payload.get("request_body_sha256")) is not str
                or type(payload.get("request_body_media_type")) is not str):
            raise IRTraceError("IR_TRACE_HTTP_REQUEST_PAYLOAD_INVALID")
    if capture == "HTTPX_RESPONSE_EVENT_HOOK":
        if (type(payload) is not dict or type(payload.get("status_code")) is not int
                or type(payload.get("url")) is not str
                or type(payload.get("response_body_sha256")) is not str
                or type(payload.get("response_body_media_type")) is not str):
            raise IRTraceError("IR_TRACE_HTTP_RESPONSE_PAYLOAD_INVALID")
    if capture == "HTTPX_TRANSPORT_ERROR":
        if type(payload) is not dict or type(payload.get("exception_type")) is not str:
            raise IRTraceError("IR_TRACE_HTTP_TRANSPORT_ERROR_PAYLOAD_INVALID")
    if capture == "PLAYWRIGHT_DOM_EVENT_LISTENER":
        if (type(payload) is not dict or type(payload.get("event_type")) is not str
                or type(payload.get("target")) is not dict
                or type(payload.get("browser_sequence")) is not int):
            raise IRTraceError("IR_TRACE_DOM_EVENT_PAYLOAD_INVALID")
    if capture == "PLAYWRIGHT_DOM_PERFORMANCE_CLOCK":
        value_ms=payload.get("value_ms") if type(payload) is dict else None
        if (type(payload) is not dict or payload.get("clock_domain")!="BROWSER_PERFORMANCE_MONOTONIC"
                or type(value_ms) not in (int,float) or not math.isfinite(value_ms) or value_ms<0
                or type(payload.get("event_sequence")) is not int or payload["event_sequence"]<0
                or payload.get("unit")!="milliseconds"):
            raise IRTraceError("IR_TRACE_BROWSER_CLOCK_PAYLOAD_INVALID")
    if capture == "PYTHON_OPCODE_TRACE":
        if (type(payload) is not dict or type(payload.get("opcode")) is not str
                or type(payload.get("offset")) is not int):
            raise IRTraceError("IR_TRACE_OPCODE_PAYLOAD_INVALID")
        if primitive == "COND":
            if (not (payload["opcode"].startswith("POP_JUMP")
                     or payload["opcode"].startswith("JUMP_IF"))
                    or payload.get("status") != "BRANCH_OBSERVED"
                    or type(payload.get("branch_taken")) is not bool
                    or type(payload.get("successor_offset")) is not int):
                raise IRTraceError("IR_TRACE_BRANCH_PAYLOAD_INVALID")
            if payload.get("ast_node_kind") not in {None, "If", "IfExp", "While"}:
                raise IRTraceError("IR_TRACE_BRANCH_AST_BINDING_INVALID")
        if primitive == "LOOP":
            status = payload.get("status")
            iteration_index = payload.get("iteration_index")
            valid_index = (type(iteration_index) is int and
                           (iteration_index >= 1 if status == "ITERATION_OBSERVED"
                            else iteration_index >= 0))
            if (payload["opcode"] != "FOR_ITER"
                    and "JUMP_BACKWARD" not in payload["opcode"]):
                raise IRTraceError("IR_TRACE_LOOP_OPCODE_INVALID")
            if (status not in {"ITERATION_OBSERVED", "ITERATION_TERMINATION_OBSERVED"}
                    or not valid_index
                    or type(payload.get("successor_offset")) is not int):
                raise IRTraceError("IR_TRACE_LOOP_PAYLOAD_INVALID")
            if payload.get("ast_node_kind") not in {None, "For", "AsyncFor", "While"}:
                raise IRTraceError("IR_TRACE_LOOP_AST_BINDING_INVALID")
    if capture == "CALLER_EXCEPTION_CAPTURE":
        if type(payload) is not dict or type(payload.get("exception_type")) is not str:
            raise IRTraceError("IR_TRACE_EXCEPTION_PAYLOAD_INVALID")
    if capture == "LOCAL_MONOTONIC_CLOCK":
        if (type(payload) is not dict or type(payload.get("started_ns")) is not int
                or type(payload.get("ended_ns")) is not int
                or payload["ended_ns"] < payload["started_ns"]):
            raise IRTraceError("IR_TRACE_CLOCK_PAYLOAD_INVALID")
    if capture == "STRACE_SYSCALL_TIME":
        if (type(payload) is not dict or type(payload.get("timestamp_epoch_seconds")) not in (int,float)
                or type(payload.get("duration_seconds")) not in (int,float)
                or payload["timestamp_epoch_seconds"] < 0 or payload["duration_seconds"] < 0
                or payload.get("timestamp_clock_domain") != "UNIX_REALTIME_EPOCH"):
            raise IRTraceError("IR_TRACE_STRACE_TIME_PAYLOAD_INVALID")
    if capture == "TRACE_SEQUENCE_CONTAINER":
        if type(payload) is not dict or type(payload.get("ordered_event_count")) is not int:
            raise IRTraceError("IR_TRACE_FLOW_PAYLOAD_INVALID")
    return status


def verify_trace_ir(ir: Any) -> dict[str, Any]:
    required = {"schema", "profile", "source_spec_sha256", "ir_alphabet", "source_ref",
                "capture_window", "source", "events", "unknowns", "information_loss",
                "authority", "ir_sha256"}
    if type(ir) is not dict or set(ir) != required or ir.get("schema") != TRACE_SCHEMA:
        raise IRTraceError("IR_TRACE_ENVELOPE_INVALID")
    if ir.get("profile") not in _TRACE_PROFILES or ir.get("source_spec_sha256") != IR_SOURCE_SPEC_SHA256:
        raise IRTraceError("IR_TRACE_CONTRACT_MISMATCH")
    digest_body = {key: value for key, value in ir.items() if key != "ir_sha256"}
    if hashlib.sha256(_CANONICAL(digest_body)).hexdigest() != ir.get("ir_sha256"):
        raise IRTraceError("IR_TRACE_DIGEST_MISMATCH")
    if ir["ir_alphabet"] != sorted(IR_TOKENS):
        raise IRTraceError("IR_TRACE_ALPHABET_MISMATCH")
    source = ir["source"]
    if (source != {"raw_source_bytes_observed": False,
                   "provenance": "CAPTURE_PROVENANCE_IS_A_CLAIM",
                   "authenticity": "NOT_AUTHENTICATED"}):
        raise IRTraceError("IR_TRACE_PROVENANCE_INVALID")
    auth = ir["authority"]
    if (auth.get("decision_authority") != "KX108_ONLY" or auth.get("allowed_to_decide") is not False
            or auth.get("allowed_to_act") is not False or auth.get("execution_authorized") is not False
            or auth.get("readonly") is not True):
        raise IRTraceError("IR_TRACE_AUTHORITY_BOUNDARY_INVALID")
    events = ir["events"]
    if type(events) is not list or not events:
        raise IRTraceError("IR_TRACE_EVENTS_INVALID")
    window = ir["capture_window"]
    if window is not None and (type(window) is not dict
            or type(window.get("started_ns")) is not int
            or type(window.get("ended_ns")) is not int
            or window["ended_ns"] < window["started_ns"]):
        raise IRTraceError("IR_TRACE_CAPTURE_WINDOW_INVALID")
    known_times: list[int] = []
    qualifications: set[str] = set()
    for seq, event in enumerate(events):
        if (type(event) is not dict or event.get("sequence") != seq
                or event.get("primitive") not in IR_TOKENS
                or type(event.get("source_ref")) is not str
                or type(event.get("capture")) is not str
                or event.get("phase") not in _VALID_PHASES):
            raise IRTraceError("IR_TRACE_EVENT_INVALID")
        expected_status = _event_epistemic_status(event)
        if event.get("epistemic_status") != expected_status:
            raise IRTraceError("IR_TRACE_EPISTEMIC_STATUS_MISMATCH")
        qualifications.add(expected_status)
        timestamp = event.get("observed_monotonic_ns")
        if timestamp is not None:
            if type(timestamp) is not int:
                raise IRTraceError("IR_TRACE_TIMESTAMP_INVALID")
            known_times.append(timestamp)
            if window is not None:
                if event["phase"] == "BEFORE_CAPTURE" and timestamp >= window["started_ns"]:
                    raise IRTraceError("IR_TRACE_BEFORE_CAPTURE_TIME_MISMATCH")
                if event["phase"] == "DURING_EXECUTION" and not (
                        window["started_ns"] <= timestamp <= window["ended_ns"]):
                    raise IRTraceError("IR_TRACE_DURING_CAPTURE_TIME_MISMATCH")
                if event["phase"] == "AFTER_CAPTURE" and timestamp <= window["ended_ns"]:
                    raise IRTraceError("IR_TRACE_AFTER_CAPTURE_TIME_MISMATCH")
        elif event["phase"] != "PHASE_UNKNOWN":
            raise IRTraceError("IR_TRACE_PHASE_WITHOUT_TIMESTAMP")
    if known_times != sorted(known_times):
        raise IRTraceError("IR_TRACE_CHRONOLOGY_NOT_MONOTONIC")
    provenance_qualification = (
        "UNQUALIFIED_PROVENANCE_PRESENT" if "UNQUALIFIED_PROVENANCE" in qualifications
        else "DECLARATIONS_PRESENT" if "DECLARED_NOT_OBSERVED" in qualifications
        else "STATIC_STRUCTURE_ONLY" if qualifications <= {"STATICALLY_IDENTIFIED"}
        else "LOCAL_CAPTURE_PROFILE_MATCHED_NOT_AUTHENTICATED")
    chronology_qualification = (
        "ORDER_NOT_QUALIFIED" if window is None
        else "PARTIAL_ORDER_UNKNOWN" if any(
            event["phase"] == "PHASE_UNKNOWN" or "observed_monotonic_ns" not in event
            for event in events) or len(known_times) != len(set(known_times))
        else "MONOTONIC_CAPTURE_ORDER_VERIFIED")
    return {"status": "VERIFIED_STRUCTURE_ONLY", "event_count": len(events),
            "primitives": sorted({event["primitive"] for event in events}),
            "structural_validation": "PASS",
            "provenance_qualification": provenance_qualification,
            "chronology_qualification": chronology_qualification,
            "authenticity": source["authenticity"], "execution_authorized": False}


def append_post_capture_probe_events(ir: Any, probe: LabProbe) -> dict[str, Any]:
    """Append delayed probe records as post-capture events with honest timing."""
    verify_trace_ir(ir)
    post = [event for event in probe.events if event.get("phase") == "AFTER_CAPTURE"]
    if not post:
        return ir
    old_window = ir["capture_window"]
    if old_window is None:
        raise IRTraceError("IR_TRACE_POST_CAPTURE_WINDOW_UNAVAILABLE")
    events = [{"primitive": event["primitive"], "source_ref": event["source_ref"],
               "payload": event["payload"], "capture": event["capture"],
               "phase": event["phase"],
               "observed_monotonic_ns": event["observed_monotonic_ns"]}
              for event in ir["events"]]
    events.extend(post)
    events.sort(key=lambda event: event.get("observed_monotonic_ns", float("inf")))
    updated = encode_trace_events(events, source_ref=ir["source_ref"],
        capture_window=(old_window["started_ns"], old_window["ended_ns"]))
    verify_trace_ir(updated)
    return updated


def project_verified_ir_to_os3_readonly(ir: Any, *, text: str, client: Any = None) -> dict[str, Any]:
    """Reconstruct structure locally, then use the existing OS3 text projection.

    The historical OS Reverse endpoint is text-oriented. This adapter decodes
    and preserves the verified IR content locally, supplies the resulting
    structure in the endpoint's text/candidate fields, and reports separately
    what the producer returned. The producer response is not described as an
    inverse reconstruction.
    """
    if type(ir) is not dict or type(ir.get("ir_sha256")) is not str:
        return {"status": "HOLD", "reason": "IR_OS3_INPUT_INVALID",
                "input_ir_verified": False, "execution_authorized": False,
                "decision_authority": "KX108_ONLY"}
    structural_projection: dict[str, Any]
    try:
        if ir.get("profile") in _TRACE_PROFILES:
            from obsidia_ir_operation_graph_v1 import trace_to_operation_graph
            graph = trace_to_operation_graph(ir)
            structural_projection = graph
        else:
            decoded = decode_ir_to_value(ir)
            structural_projection = {
                "representation": "TYPED_IR_NODE_GRAPH_PROJECTION",
                "root_value": decoded,
                "nodes": [{"node_id": node["node_id"],
                           "primitive": node["primitive"],
                           "path": node["path"],
                           "member_key": node["member_key"],
                           "index": node["index"],
                           "value_type": node["value_type"],
                           "value": node["value"],
                           "children": node["children"],
                           "source_ref": node["source_ref"],
                           "provenance": node["provenance"]}
                          for node in ir["nodes"]],
                "information_loss": list(ir["information_loss"]),
                "unknowns": list(ir["unknowns"]),
                "source": dict(ir["source"]),
            }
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
    projected_text = json.dumps({"caller_text": text,
                                 "structural_ir_projection": structural_projection},
                                ensure_ascii=False, sort_keys=True,
                                separators=(",", ":"))
    if len(projected_text.encode("utf-8")) > 32_000:
        return {"status": "HOLD", "reason": "IR_OS3_STRUCTURAL_PROJECTION_TOO_LARGE",
                "input_ir_verified": True, "execution_authorized": False,
                "decision_authority": "KX108_ONLY"}
    candidate = {
        "intent": "analysis",
        "constraints": ["READONLY", "ADVISORY_ONLY", "NO_ACT", "NO_VERDICT"],
        "unknowns": ["SEMANTIC_INTERPRETATION_NOT_PERFORMED"],
        "verified_ir_sha256": ir["ir_sha256"],
        "structural_projection": structural_projection,
    }
    try:
        result = client.project_readonly(projected_text, ir_candidate=candidate)
    except Exception as exc:
        result = {"status": "CLIENT_CALL_FAILED", "source": "CLIENT_ERROR",
                  "reason": type(exc).__name__, "transmission_attempted": True,
                  "transmission_confirmed": False,
                  "transport_response_received": False,
                  "execution_authorized": False}
    if type(result) is not dict:
        return {"status": "HOLD", "reason": "OS3_CLIENT_RESPONSE_INVALID",
                "input_ir_verified": True, "input_ir_sha256": ir["ir_sha256"],
                "execution_authorized": False}
    client_result_received = type(result) is dict
    response_received = bool(
        result.get("transport_response_received") is True
        or (result.get("source") == "REAL_BACKEND"
            and result.get("route") == "/api/os-reverse/project"
            and result.get("status") == "READONLY_PROJECTION"))
    transmission_confirmed = bool(
        result.get("transmission_confirmed") is True
        or (response_received
            and result.get("response_route", result.get("route")) == "/api/os-reverse/project"))
    transmission_attempted = bool(result.get("transmission_attempted", True))
    response_payload = result.get("payload")
    if type(response_payload) is not dict:
        response_payload = result
    consumption_receipt = response_payload.get("ir_structural_consumption")
    receipt_status = (consumption_receipt.get("status")
                      if type(consumption_receipt) is dict else None)
    acknowledged_digest = response_payload.get("consumed_ir_sha256")
    projection_consumed = bool(
        transmission_confirmed
        and response_payload.get("structural_projection_consumed") is True
        and receipt_status == "CONSUMED_READONLY_STRUCTURAL_GRAPH"
        and acknowledged_digest == ir["ir_sha256"])
    return {**result, "input_ir_verified": True, "input_ir_sha256": ir["ir_sha256"],
            "structural_projection": structural_projection,
            "structural_projection_built": True,
            "transmission_attempted": transmission_attempted,
            "transmission_confirmed": transmission_confirmed,
            "response_received": response_received,
            "client_result_received": client_result_received,
            "projection_consumed": projection_consumed,
            "consumed_ir_sha256": (acknowledged_digest
                                    if projection_consumed else None),
            "consumer_receipt": (consumption_receipt
                                 if projection_consumed else None),
            "projection_consumption_status": (
                "PRODUCER_ACKNOWLEDGED_DIGEST" if projection_consumed
                else "NOT_ATTESTED_BY_PRODUCER"),
            "structural_projection_forwarded": transmission_confirmed,
            "raw_ir_envelope_forwarded": False,
            "historical_os3_performs_structural_inverse": False,
            "execution_authorized": False, "decision_authority": "KX108_ONLY"}
