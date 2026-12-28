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
from urllib.parse import parse_qs, parse_qsl, urlencode, urlparse, urlunparse

from obsidia_ir_trace_v1 import IRTraceError, encode_trace_events, verify_trace_ir


PROFILE = "HTTPX_OPENAPI_LOCAL_CAPTURE_V1"
MAX_EXCHANGES = 64
MAX_BODY_BYTES = 32_000
_LOOPBACK = {"localhost", "127.0.0.1", "::1"}
_SENSITIVE_NAMES = {"authorization", "cookie", "setcookie", "xapikey", "apikey",
                    "accesstoken", "token", "password", "passwd", "secret",
                    "clientsecret", "credential", "credentials", "privatekey"}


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
            return _redact_structure(json.loads(body.decode("utf-8"))), "JSON_REDACTED"
        except (UnicodeError, json.JSONDecodeError):
            return {"omitted": "INVALID_JSON_BODY", "size_bytes": len(body)}, "INVALID_JSON"
    # Arbitrary text cannot be safely inspected for every secret format. Keep
    # its size and digest at the caller, but explicitly record the content loss.
    try:
        body.decode("utf-8")
        return {"omitted": "NON_JSON_BODY_PRIVACY_POLICY",
                "size_bytes": len(body)}, "TEXT_REDACTED"
    except UnicodeError:
        return {"omitted": "NON_TEXT_BODY", "size_bytes": len(body)}, "NON_TEXT"


def _is_sensitive_name(name: Any) -> bool:
    if type(name) is not str:
        return False
    normalized = re.sub(r"[^a-z0-9]", "", name.lower())
    return (normalized in _SENSITIVE_NAMES or any(
        part in normalized for part in
        ("token", "password", "passwd", "secret", "credential", "authorization")))


def _redact_structure(value: Any) -> Any:
    if type(value) is dict:
        return {key: ({"omitted": "SENSITIVE_VALUE"} if _is_sensitive_name(key)
                      else _redact_structure(child)) for key, child in value.items()}
    if type(value) is list:
        return [_redact_structure(child) for child in value]
    return value


def _safe_url(value: Any) -> tuple[str, list[str]]:
    parsed = urlparse(str(value))
    query = []
    losses = []
    for key, item in parse_qsl(parsed.query, keep_blank_values=True):
        if _is_sensitive_name(key):
            query.append((key, "[REDACTED]"))
            losses.append(f"URL_QUERY_VALUE_REDACTED:{key}")
        else:
            query.append((key, item))
    safe = urlunparse((parsed.scheme, parsed.netloc, parsed.path, parsed.params,
                       urlencode(query), ""))
    return safe, losses


def _safe_request_url(value: Any, contract: dict[str, Any]) -> tuple[str, list[str]]:
    safe, losses = _safe_url(value)
    parsed = urlparse(safe)
    path = parsed.path
    for name, actual in contract.get("path_parameters", {}).items():
        if _is_sensitive_name(name) and type(actual) is str and actual:
            if actual in path:
                path = path.replace(actual, "[REDACTED]")
            losses.append(f"URL_PATH_VALUE_REDACTED:{name}")
    return urlunparse((parsed.scheme, parsed.netloc, path, parsed.params,
                       parsed.query, "")), losses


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
    query = _redact_structure({
        key: values[-1] if len(values) == 1 else values
        for key, values in parse_qs(parsed.query, keep_blank_values=True).items()})
    observed: dict[str, Any] = {"path": _redact_structure(contract["path_parameters"]),
                                "query": query, "header": {}, "cookie": {}}
    specs = contract.get("parameter_contracts", [])
    if type(specs) is not list:
        return observed
    for spec in specs:
        if type(spec) is not dict:
            continue
        name, location = spec.get("name"), spec.get("in")
        if type(name) is not str or location not in observed:
            continue
        if _is_sensitive_name(name):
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
    operation_statuses: dict[str, dict[str, Any]] = {}

    def transition(ref: str, status: str, **details: Any) -> None:
        record = operation_statuses.setdefault(
            ref, {"source_ref": ref, "stages": []})
        record["status"] = status
        record.setdefault("stages", []).append(status)
        record.update(details)

    async def on_request(request: Any) -> None:
        ref = request.extensions.get("p1_source_ref")
        contract = request.extensions.get("p1_openapi_contract")
        if type(ref) is not str or type(contract) is not dict:
            raise OpenAPIAdapterError("HTTP_REQUEST_OBSERVER_CONTEXT_MISSING")
        body = request.content
        media = request.headers.get("content-type", "none").split(";", 1)[0]
        body_value, body_kind = _json_or_text(body, media)
        parsed = urlparse(str(request.url))
        safe_url, url_losses = _safe_request_url(request.url, contract)
        records[ref] = {"contract": contract, "request": body_value}
        payload = {
            **contract,
            "url": safe_url,
            "parameters": _observed_parameters(contract, request),
            "request_body": body_value,
            "request_body_representation": body_kind,
            "request_body_media_type": media,
            "request_body_sha256": hashlib.sha256(body).hexdigest(),
            "redaction_and_loss": url_losses + (["REQUEST_BODY_CONTENT_REDACTED"]
                                  if body_kind in {"TEXT_REDACTED", "NON_TEXT"}
                                  else _find_redactions(body_value)),
        }
        transition(ref, "REQUEST_OBSERVED")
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
        safe_url, url_losses = _safe_request_url(response.url, contract)
        payload = {
            "url": safe_url,
            "status_code": response.status_code,
            "headers": {key: response.headers[key] for key in ("content-type", "etag")
                        if key in response.headers},
            "response_body": body_value,
            "response_body_representation": body_kind,
            "response_body_media_type": media,
            "response_body_sha256": hashlib.sha256(response.content).hexdigest(),
            "declared_response_contract": selected_response,
            "http_status_is_error_class": response.status_code >= 400,
            "redaction_and_loss": url_losses + (["RESPONSE_BODY_CONTENT_REDACTED"]
                                  if body_kind in {"TEXT_REDACTED", "NON_TEXT"}
                                  else _find_redactions(body_value)),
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
        transition(ref, "COMPLETED_RESPONSE")

    request_hooks = client.event_hooks.setdefault("request", [])
    response_hooks = client.event_hooks.setdefault("response", [])
    request_hooks.append(on_request)
    response_hooks.append(on_response)
    started = time.monotonic_ns()
    stopped = False
    try:
        for exchange in exchanges:
            ref = exchange.get("source_ref") if type(exchange) is dict else None
            if stopped:
                if type(ref) is str:
                    transition(ref, "NOT_EXECUTED")
                continue
            try:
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
                transition(ref, "PREPARED", method=method,
                           path_template=contract["path_template"])
                if (urlparse(str(request.url)).scheme != "http"
                        or (urlparse(str(request.url)).hostname or "").lower() not in _LOOPBACK):
                    raise OpenAPIAdapterError("HTTP_TARGET_NOT_LOCAL_LAB")
                transition(ref, "ATTEMPTED")
                await client.send(request, follow_redirects=False)
                if operation_statuses[ref]["status"] == "ATTEMPTED":
                    transition(ref, "COMPLETED_UNOBSERVED_RESPONSE")
            except httpx.TransportError as exc:
                if type(ref) is not str:
                    ref = source_ref
                transition(ref, "TRANSPORT_FAILED")
                events.append({"primitive": "ERROR", "source_ref": ref,
                               "payload": {"exception_type": type(exc).__name__},
                               "capture": "HTTPX_TRANSPORT_ERROR",
                               "observed_monotonic_ns": time.monotonic_ns(),
                               "phase": "DURING_EXECUTION"})
                responses.append({"source_ref": ref,
                                  "transport_error": type(exc).__name__})
                stopped = True
            except OpenAPIAdapterError:
                if type(ref) is str:
                    transition(ref, "PREPARATION_FAILED")
                stopped = True
                raise
    finally:
        ended = time.monotonic_ns()
        if on_request in request_hooks:
            request_hooks.remove(on_request)
        if on_response in response_hooks:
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
        "operation_statuses": list(operation_statuses.values()),
        "application_instrumentation_required": False,
        "hidden_server_transformations_inferred": False,
        "execution_authorized": False,
        "decision_authority": "KX108_ONLY",
    }


def _find_redactions(value: Any, path: str = "") -> list[str]:
    found: list[str] = []
    if type(value) is dict:
        for key, child in value.items():
            child_path = f"{path}.{key}" if path else str(key)
            if type(child) is dict and child.get("omitted") == "SENSITIVE_VALUE":
                found.append(f"BODY_FIELD_REDACTED:{child_path}")
            else:
                found.extend(_find_redactions(child, child_path))
    elif type(value) is list:
        for index, child in enumerate(value):
            found.extend(_find_redactions(child, f"{path}[{index}]"))
    return found


__all__ = ["OpenAPIAdapterError", "PROFILE", "capture_openapi_http_sequence"]
