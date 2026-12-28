"""Read-only HTTP/OpenAPI capture using the existing HTTPX client hooks.

This adapter consumes an OpenAPI document and actual HTTP exchanges. It never
calls application handlers directly and makes no claim about hidden server
transformations or durable state.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from typing import Any
from urllib.parse import parse_qs, urlparse

from obsidia_ir_trace_v1 import IRTraceError, encode_trace_events, verify_trace_ir


PROFILE = "HTTPX_OPENAPI_LOCAL_CAPTURE_V1"
MAX_EXCHANGES = 64
MAX_BODY_BYTES = 32_000
_LOOPBACK = {"localhost", "127.0.0.1", "::1"}


class OpenAPIAdapterError(ValueError):
    pass


def _resolve_ref(document: dict[str, Any], value: Any, *, depth: int = 0,
                 seen: frozenset[str] = frozenset()) -> Any:
    if depth > 16:
        return {"resolution": "DEPTH_LIMIT"}
    if type(value) is list:
        return [_resolve_ref(document, item, depth=depth + 1, seen=seen)
                for item in value]
    if type(value) is not dict:
        return value
    ref = value.get("$ref")
    if type(ref) is str and ref.startswith("#/") and ref not in seen:
        target: Any = document
        try:
            for segment in ref[2:].split("/"):
                segment = segment.replace("~1", "/").replace("~0", "~")
                target = target[segment]
        except (KeyError, TypeError):
            target = {"resolution": "UNRESOLVED_LOCAL_REF", "$ref": ref}
        resolved = _resolve_ref(document, target, depth=depth + 1,
                                seen=seen | {ref})
        return {"$ref": ref, "resolved": resolved}
    return {key: _resolve_ref(document, item, depth=depth + 1, seen=seen)
            for key, item in value.items()}


def _find_operation(openapi: dict[str, Any], method: str, actual_path: str
                    ) -> tuple[str, dict[str, Any], dict[str, str]]:
    paths = openapi.get("paths")
    if type(paths) is not dict:
        raise OpenAPIAdapterError("OPENAPI_PATHS_INVALID")
    normalized = "/" + actual_path.strip("/")
    if normalized == "//":
        normalized = "/"
    for template, path_item in paths.items():
        if type(template) is not str or type(path_item) is not dict:
            continue
        parts = re.split(r"(\{[^{}]+\})", template)
        regex = "^" + "".join(
            "(?P<" + part[1:-1] + ">[^/]+)" if part.startswith("{")
            else re.escape(part) for part in parts) + "$"
        match = re.match(regex, normalized)
        operation = path_item.get(method.lower())
        if match and type(operation) is dict:
            return template, operation, match.groupdict()
    raise OpenAPIAdapterError("OPENAPI_OPERATION_NOT_FOUND")


def _json_or_text(body: bytes, media_type: str) -> tuple[Any, str]:
    if not body:
        return None, "EMPTY"
    if len(body) > MAX_BODY_BYTES:
        return {"omitted": "BODY_LIMIT", "size_bytes": len(body)}, "TRUNCATED"
    if "json" in media_type.lower():
        try:
            return json.loads(body.decode("utf-8")), "JSON"
        except (UnicodeError, json.JSONDecodeError):
            return {"omitted": "INVALID_JSON_BODY", "size_bytes": len(body)}, "INVALID_JSON"
    try:
        return body.decode("utf-8"), "TEXT"
    except UnicodeError:
        return {"omitted": "NON_TEXT_BODY", "size_bytes": len(body)}, "NON_TEXT"


def _contract_for(openapi: dict[str, Any], method: str, actual_path: str
                  ) -> dict[str, Any]:
    template, operation, path_params = _find_operation(openapi, method, actual_path)
    request_body = _resolve_ref(openapi, operation.get("requestBody", {}))
    responses = _resolve_ref(openapi, operation.get("responses", {}))
    parameters = _resolve_ref(
        openapi, list(_resolve_ref(openapi, openapi["paths"][template].get("parameters", [])))
        + list(_resolve_ref(openapi, operation.get("parameters", []))))
    return {
        "operation_id": operation.get("operationId"),
        "method": method.upper(),
        "path_template": template,
        "path_parameters": path_params,
        "parameter_contracts": parameters,
        "request_body_contract": request_body,
        "response_contracts": responses,
        "contract_epistemic_status": "DECLARED_NOT_OBSERVED",
    }


def _observed_parameters(contract: dict[str, Any], request: Any) -> dict[str, Any]:
    parsed = urlparse(str(request.url))
    query = {key: values[-1] if len(values) == 1 else values
             for key, values in parse_qs(parsed.query, keep_blank_values=True).items()}
    observed: dict[str, Any] = {"path": contract["path_parameters"],
                                "query": query, "header": {}, "cookie": {}}
    sensitive = {"authorization", "cookie", "set-cookie", "x-api-key", "api-key",
                 "access_token", "token"}
    specs = contract.get("parameter_contracts", [])
    if type(specs) is not list:
        return observed
    for spec in specs:
        if type(spec) is not dict:
            continue
        name, location = spec.get("name"), spec.get("in")
        if type(name) is not str or location not in observed:
            continue
        if name.lower() in sensitive:
            observed[location][name] = {"omitted": "SENSITIVE_PARAMETER"}
        elif location == "header":
            observed[location][name] = request.headers.get(name)
        elif location == "cookie":
            observed[location][name] = {"omitted": "COOKIE_VALUE_NOT_CAPTURED"}
        elif location == "query" and name not in observed[location]:
            observed[location][name] = None
        elif location == "path" and name not in observed[location]:
            observed[location][name] = None
    return observed


async def capture_openapi_http_sequence(client: Any, openapi: dict[str, Any],
                                        exchanges: list[dict[str, Any]], *,
                                        source_ref: str) -> dict[str, Any]:
    """Capture actual local HTTP requests and responses with a supplied spec.

    The given ``AsyncClient`` may use HTTPX's ASGITransport or a loopback
    server. Remote hosts are rejected. Each exchange accepts method, path,
    optional json/params/headers, and an opaque source_ref.
    """
    try:
        import httpx
    except ImportError as exc:
        raise OpenAPIAdapterError("HTTPX_REQUIRED") from exc
    if not isinstance(client, httpx.AsyncClient):
        raise OpenAPIAdapterError("HTTPX_ASYNC_CLIENT_REQUIRED")
    if (type(openapi) is not dict or type(openapi.get("openapi")) is not str
            or type(openapi.get("paths")) is not dict):
        raise OpenAPIAdapterError("OPENAPI_DOCUMENT_INVALID")
    if (type(exchanges) is not list or not exchanges
            or len(exchanges) > MAX_EXCHANGES):
        raise OpenAPIAdapterError("HTTP_EXCHANGE_LIST_INVALID")
    refs = [item.get("source_ref") if type(item) is dict else None
            for item in exchanges]
    if (any(type(ref) is not str or not ref.strip() or len(ref) > 1024 for ref in refs)
            or len(set(refs)) != len(refs)):
        raise OpenAPIAdapterError("HTTP_EXCHANGE_SOURCE_REF_INVALID")

    records: dict[str, dict[str, Any]] = {}
    events: list[dict[str, Any]] = []
    responses: list[dict[str, Any]] = []

    async def on_request(request: Any) -> None:
        ref = request.extensions.get("p1_source_ref")
        contract = request.extensions.get("p1_openapi_contract")
        if type(ref) is not str or type(contract) is not dict:
            raise OpenAPIAdapterError("HTTP_REQUEST_OBSERVER_CONTEXT_MISSING")
        body = request.content
        media = request.headers.get("content-type", "none").split(";", 1)[0]
        body_value, body_kind = _json_or_text(body, media)
        parsed = urlparse(str(request.url))
        records[ref] = {"contract": contract, "request": body_value}
        payload = {
            **contract,
            "url": f"{parsed.scheme}://{parsed.netloc}{parsed.path}",
            "parameters": _observed_parameters(contract, request),
            "request_body": body_value,
            "request_body_representation": body_kind,
            "request_body_media_type": media,
            "request_body_sha256": hashlib.sha256(body).hexdigest(),
        }
        events.append({"primitive": "CALL", "source_ref": ref,
                       "payload": payload, "capture": "HTTPX_REQUEST_EVENT_HOOK",
                       "observed_monotonic_ns": time.monotonic_ns(),
                       "phase": "DURING_EXECUTION"})

    async def on_response(response: Any) -> None:
        await response.aread()
        request = response.request
        ref = request.extensions.get("p1_source_ref")
        contract = request.extensions.get("p1_openapi_contract")
        if type(ref) is not str or type(contract) is not dict:
            raise OpenAPIAdapterError("HTTP_RESPONSE_OBSERVER_CONTEXT_MISSING")
        media = response.headers.get("content-type", "none").split(";", 1)[0]
        body_value, body_kind = _json_or_text(response.content, media)
        declared_responses = contract["response_contracts"]
        selected_response = declared_responses.get(str(response.status_code),
                                                   declared_responses.get("default"))
        payload = {
            "url": str(response.url),
            "status_code": response.status_code,
            "headers": {key: response.headers[key] for key in ("content-type", "etag")
                        if key in response.headers},
            "response_body": body_value,
            "response_body_representation": body_kind,
            "response_body_media_type": media,
            "response_body_sha256": hashlib.sha256(response.content).hexdigest(),
            "declared_response_contract": selected_response,
            "http_status_is_error_class": response.status_code >= 400,
        }
        if ref not in records:
            raise OpenAPIAdapterError("HTTP_RESPONSE_WITHOUT_REQUEST_OBSERVATION")
        records[ref]["response"] = body_value
        events.append({"primitive": "RETURN", "source_ref": ref,
                       "payload": payload, "capture": "HTTPX_RESPONSE_EVENT_HOOK",
                       "observed_monotonic_ns": time.monotonic_ns(),
                       "phase": "DURING_EXECUTION"})
        responses.append({"source_ref": ref, "status_code": response.status_code,
                          "body": body_value})

    request_hooks = client.event_hooks.setdefault("request", [])
    response_hooks = client.event_hooks.setdefault("response", [])
    request_hooks.append(on_request)
    response_hooks.append(on_response)
    started = time.monotonic_ns()
    try:
        for exchange in exchanges:
            if type(exchange) is not dict or type(exchange.get("method")) is not str:
                raise OpenAPIAdapterError("HTTP_EXCHANGE_SPEC_INVALID")
            method = exchange["method"].upper()
            path = exchange.get("path")
            if type(path) is not str or not path.startswith("/"):
                raise OpenAPIAdapterError("HTTP_EXCHANGE_PATH_INVALID")
            contract = _contract_for(openapi, method, urlparse(path).path)
            request = client.build_request(
                method, path, params=exchange.get("params"),
                json=exchange.get("json"), headers=exchange.get("headers"),
                extensions={"p1_source_ref": exchange["source_ref"],
                            "p1_openapi_contract": contract})
            if (urlparse(str(request.url)).scheme != "http"
                    or (urlparse(str(request.url)).hostname or "").lower() not in _LOOPBACK):
                raise OpenAPIAdapterError("HTTP_TARGET_NOT_LOCAL_LAB")
            await client.send(request, follow_redirects=False)
    except httpx.TransportError as exc:
        ref = next((item.get("source_ref") for item in reversed(exchanges)
                    if type(item) is dict and item.get("source_ref") not in records),
                   source_ref)
        events.append({"primitive": "ERROR", "source_ref": ref,
                       "payload": {"exception_type": type(exc).__name__},
                       "capture": "HTTPX_TRANSPORT_ERROR",
                       "observed_monotonic_ns": time.monotonic_ns(),
                       "phase": "DURING_EXECUTION"})
        responses.append({"source_ref": ref, "transport_error": type(exc).__name__})
    finally:
        ended = time.monotonic_ns()
        request_hooks.remove(on_request)
        response_hooks.remove(on_response)
    if not events:
        raise OpenAPIAdapterError("HTTP_EXCHANGE_NOT_OBSERVED")
    events.sort(key=lambda event: event["observed_monotonic_ns"])
    try:
        ir = encode_trace_events(events, source_ref=source_ref,
                                 capture_window=(started, ended), profile=PROFILE)
        verification = verify_trace_ir(ir)
    except IRTraceError as exc:
        raise OpenAPIAdapterError(f"HTTP_TRACE_INVALID:{exc}") from exc
    return {
        "profile": PROFILE,
        "ir": ir,
        "verification": verification,
        "responses": responses,
        "operations_observed": len(records),
        "application_instrumentation_required": False,
        "hidden_server_transformations_inferred": False,
        "execution_authorized": False,
        "decision_authority": "KX108_ONLY",
    }


__all__ = ["OpenAPIAdapterError", "PROFILE", "capture_openapi_http_sequence"]
