"""Layer 3: Real Universal HTTP / OpenAPI Client Adapter V15 (Sections 9 & 10).

Uses `httpx` to perform real HTTP requests, parse real OpenAPI 3.x JSON/YAML specs,
discover declared operations and schemas, enforce network destination safety,
and surface genuine HTTP/auth/timeout/unavailable errors.
"""
from __future__ import annotations

import json
import ipaddress
import re
import socket
import time
from typing import Any
from urllib.parse import urlparse

import httpx
import yaml

SUPPORTED_API_TYPES = ("REST", "OPENAPI")
SUPPORTED_AUTH_MODES = ("none", "bearer", "api_key_header")
_METADATA_HOSTS = {
    "metadata.google.internal", "metadata", "metadata.azure.internal",
    "instance-data.ec2.internal",
}
_METADATA_IPS = {"169.254.169.254", "168.63.129.16", "100.100.100.200"}
_SAFE_HEADER_NAME = re.compile(r"^[!#$%&'*+.^_`|~0-9A-Za-z-]+$")
_RESERVED_HEADERS = {"host", "content-length", "connection", "transfer-encoding", "proxy-authorization"}


def validate_api_destination(base_url: str) -> dict[str, Any]:
    parsed = urlparse((base_url or "").strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc or not parsed.hostname:
        return {"ok": False, "error": "INVALID_BASE_URL"}
    if parsed.username is not None or parsed.password is not None or parsed.fragment or parsed.query:
        return {"ok": False, "error": "URL_CREDENTIALS_OR_FRAGMENT_FORBIDDEN"}
    host = (parsed.hostname or "").lower()
    try:
        port = parsed.port
    except ValueError:
        return {"ok": False, "error": "INVALID_BASE_URL_PORT"}
    if host in _METADATA_HOSTS:
        return {"ok": False, "error": "BLOCKED_METADATA_DESTINATION"}
    try:
        addresses = {ipaddress.ip_address(host)} if _is_ip_literal(host) else {
            ipaddress.ip_address(info[4][0])
            for info in socket.getaddrinfo(host, port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
        }
    except (OSError, ValueError):
        return {"ok": False, "error": "DESTINATION_DNS_RESOLUTION_FAILED"}
    if any(str(addr) in _METADATA_IPS or addr.is_link_local for addr in addresses):
        return {"ok": False, "error": "BLOCKED_METADATA_OR_LINK_LOCAL_DESTINATION"}
    normalized_host = f"[{host}]" if ":" in host else host
    normalized = f"{parsed.scheme.lower()}://{normalized_host}"
    if port is not None:
        normalized += f":{port}"
    normalized += parsed.path.rstrip("/")
    return {"ok": True, "base_url": normalized, "resolved_addresses": sorted(str(a) for a in addresses)}


def _is_ip_literal(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


def is_private_destination(base_url: str) -> bool:
    result = validate_api_destination(base_url)
    if not result["ok"]:
        return False
    return bool(result["resolved_addresses"]) and all(
        (ip := ipaddress.ip_address(addr)).is_private or ip.is_loopback for addr in result["resolved_addresses"]
    )


def parse_openapi_spec(raw_spec: str) -> dict[str, Any]:
    """Parse an OpenAPI 3.x JSON or YAML document and extract declared operations."""
    txt = (raw_spec or "").strip()
    if not txt:
        return {"ok": False, "error": "EMPTY_OPENAPI_SPEC", "operations": []}
    try:
        doc = json.loads(txt) if txt.startswith("{") else yaml.safe_load(txt)
    except Exception as exc:
        return {"ok": False, "error": "INVALID_OPENAPI_SYNTAX", "detail": str(exc), "operations": []}
    if not isinstance(doc, dict) or "paths" not in doc or not isinstance(doc["paths"], dict):
        return {"ok": False, "error": "MISSING_OPENAPI_PATHS", "operations": []}

    ops: list[dict[str, Any]] = []
    for path, methods in doc["paths"].items():
        if not isinstance(methods, dict):
            continue
        for method, meta in methods.items():
            m = method.upper()
            if m not in {"GET", "POST", "PUT", "PATCH", "DELETE"} or not isinstance(meta, dict):
                continue
            path_item = methods
            merged_params = [
                p for p in [*(path_item.get("parameters") or []), *(meta.get("parameters") or [])]
                if isinstance(p, dict)
            ]
            params = []
            for parameter in merged_params:
                schema = parameter.get("schema") if isinstance(parameter.get("schema"), dict) else {}
                params.append({
                    "name": str(parameter.get("name", "")),
                    "in": str(parameter.get("in", "query")),
                    "required": bool(parameter.get("required", False)),
                    "type": schema.get("type", "string"),
                    "description": str(parameter.get("description", "")),
                    "enum": schema.get("enum") if isinstance(schema.get("enum"), list) else [],
                })
            request_schema: dict[str, Any] | None = None
            request_body = meta.get("requestBody")
            if isinstance(request_body, dict):
                content = request_body.get("content") or {}
                for content_type, media in content.items():
                    if "json" in str(content_type).lower() and isinstance(media, dict) and isinstance(media.get("schema"), dict):
                        request_schema = media["schema"]
                        break
            response_schemas: dict[str, Any] = {}
            for status, response in (meta.get("responses") or {}).items():
                if not isinstance(response, dict):
                    continue
                for content_type, media in (response.get("content") or {}).items():
                    if "json" in str(content_type).lower() and isinstance(media, dict) and isinstance(media.get("schema"), dict):
                        response_schemas[str(status)] = media["schema"]
                        break
            ops.append({
                "operation_id": meta.get("operationId") or f"{m}_{path}",
                "method": m,
                "path": path,
                "summary": meta.get("summary") or "",
                "parameters": params,
                "request_schema": request_schema,
                "request_body_required": bool(request_body.get("required", False)) if isinstance(request_body, dict) else False,
                "response_schemas": response_schemas,
                "status": "DECLARED_IN_OPENAPI_NOT_YET_OBSERVED",
            })
    info = doc.get("info") or {}
    return {
        "ok": True,
        "title": info.get("title", "OpenAPI Service"),
        "version": info.get("version", "UNKNOWN"),
        "operations_count": len(ops),
        "operations": ops,
    }


def execute_real_http_request(
    base_url: str,
    path: str = "/",
    method: str = "GET",
    auth_mode: str = "none",
    secret_value: str = "",
    header_name: str = "X-API-Key",
    query_params: dict[str, Any] | None = None,
    json_body: dict[str, Any] | None = None,
    timeout_s: float = 5.0,
    lab_authorized: bool = False,
    extra_headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Execute a genuine HTTP request via httpx (follow_redirects=False)."""
    dest = validate_api_destination(base_url)
    if not dest["ok"]:
        return {**dest, "real_network_called": False}

    m = (method or "GET").upper().strip()
    if m not in {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}:
        return {"ok": False, "error": "UNSUPPORTED_HTTP_METHOD", "real_network_called": False}

    if auth_mode not in SUPPORTED_AUTH_MODES:
        return {"ok": False, "error": "UNSUPPORTED_AUTH_MODE", "real_network_called": False}
    if auth_mode != "none" and not secret_value:
        return {"ok": False, "error": "AUTHENTICATION_SECRET_REQUIRED", "real_network_called": False}
    if auth_mode == "api_key_header":
        header_name = header_name or "X-API-Key"
        if not _SAFE_HEADER_NAME.fullmatch(header_name) or header_name.lower() in _RESERVED_HEADERS:
            return {"ok": False, "error": "INVALID_AUTH_HEADER_NAME", "real_network_called": False}
    mutating = m not in {"GET", "HEAD", "OPTIONS"}
    if mutating and (not lab_authorized or not is_private_destination(dest["base_url"])):
        return {"ok": False, "error": "MUTATING_REQUEST_REQUIRES_EXPLICIT_PRIVATE_LAB_SCOPE", "real_network_called": False}

    requested_path = path or "/"
    parsed_path = urlparse(requested_path)
    if parsed_path.scheme or parsed_path.netloc or parsed_path.query or parsed_path.fragment or "\\" in requested_path:
        return {"ok": False, "error": "INVALID_OPERATION_PATH", "real_network_called": False}
    if any(part in {".", ".."} for part in parsed_path.path.split("/")):
        return {"ok": False, "error": "PATH_TRAVERSAL_REJECTED", "real_network_called": False}
    clean_path = "/" + parsed_path.path.lstrip("/") if parsed_path.path else "/"
    url = dest["base_url"] + clean_path

    headers: dict[str, str] = {"Accept": "application/json"}
    if auth_mode == "bearer" and secret_value:
        headers["Authorization"] = f"Bearer {secret_value}"
    elif auth_mode == "api_key_header" and secret_value:
        headers[header_name] = secret_value
    for name, value in (extra_headers or {}).items():
        if not _SAFE_HEADER_NAME.fullmatch(str(name)) or str(name).lower() in _RESERVED_HEADERS:
            return {"ok": False, "error": "INVALID_EXTRA_HEADER_NAME", "real_network_called": False}
        if not isinstance(value, str) or len(value) > 4096 or any(ch in value for ch in "\r\n\x00"):
            return {"ok": False, "error": "INVALID_EXTRA_HEADER_VALUE", "real_network_called": False}
        if str(name).lower() in {key.lower() for key in headers}:
            return {"ok": False, "error": "EXTRA_HEADER_CONFLICTS_WITH_AUTH_HEADER", "real_network_called": False}
        headers[str(name)] = value

    t0 = time.perf_counter()
    try:
        with httpx.Client(timeout=timeout_s, follow_redirects=False) as client:
            resp = client.request(m, url, headers=headers, params=query_params or None, json=json_body if m in {"POST", "PUT", "PATCH"} else None)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        ctype = resp.headers.get("content-type", "")
        parsed_body: Any = None
        if "application/json" in ctype:
            try:
                parsed_body = resp.json()
            except Exception:
                parsed_body = resp.text[:500]
        else:
            parsed_body = resp.text[:500]

        is_ok = 200 <= resp.status_code < 300
        return {
            "ok": is_ok,
            "real_network_called": True,
            "url": url,
            "method": m,
            "status_code": resp.status_code,
            "latency_ms": elapsed_ms,
            "content_type": ctype,
            "body_preview": parsed_body,
            "error": None if is_ok else f"HTTP_{resp.status_code}",
        }
    except httpx.TimeoutException as exc:
        return {"ok": False, "real_network_called": True, "url": url, "error": "HTTP_TIMEOUT", "detail": str(exc)}
    except Exception as exc:
        return {"ok": False, "real_network_called": True, "url": url, "error": "HTTP_CONNECTION_ERROR", "detail": str(exc)}
