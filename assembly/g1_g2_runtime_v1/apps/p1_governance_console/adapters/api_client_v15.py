"""Layer 3: Real Universal HTTP / OpenAPI Client Adapter V15 (Sections 9 & 10).

Uses `httpx` to perform real HTTP requests, parse real OpenAPI 3.x JSON/YAML specs,
discover declared operations and schemas, enforce network destination safety,
and surface genuine HTTP/auth/timeout/unavailable errors.
"""
from __future__ import annotations

import json
import time
from typing import Any
from urllib.parse import urlparse

import httpx
import yaml

SUPPORTED_API_TYPES = ("REST", "OPENAPI")
SUPPORTED_AUTH_MODES = ("none", "bearer", "api_key_header", "basic")


def validate_api_destination(base_url: str) -> dict[str, Any]:
    parsed = urlparse((base_url or "").strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return {"ok": False, "error": "INVALID_BASE_URL"}
    host = (parsed.hostname or "").lower()
    if host.startswith("169.254.") or host == "metadata.google.internal":
        return {"ok": False, "error": "BLOCKED_METADATA_DESTINATION"}
    return {"ok": True, "base_url": base_url.strip().rstrip("/")}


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
            params = [
                {"name": p.get("name", ""), "in": p.get("in", "query"), "required": bool(p.get("required", False))}
                for p in (meta.get("parameters") or [])
                if isinstance(p, dict)
            ]
            ops.append({
                "operation_id": meta.get("operationId") or f"{m}_{path}",
                "method": m,
                "path": path,
                "summary": meta.get("summary") or "",
                "parameters": params,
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
) -> dict[str, Any]:
    """Execute a genuine HTTP request via httpx (follow_redirects=False)."""
    dest = validate_api_destination(base_url)
    if not dest["ok"]:
        return {**dest, "real_network_called": False}

    m = (method or "GET").upper().strip()
    if m not in {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"}:
        return {"ok": False, "error": "UNSUPPORTED_HTTP_METHOD", "real_network_called": False}

    clean_path = "/" + path.lstrip("/") if path else "/"
    url = dest["base_url"] + clean_path

    headers: dict[str, str] = {"Accept": "application/json"}
    if auth_mode == "bearer" and secret_value:
        headers["Authorization"] = f"Bearer {secret_value}"
    elif auth_mode == "api_key_header" and secret_value:
        headers[header_name or "X-API-Key"] = secret_value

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
