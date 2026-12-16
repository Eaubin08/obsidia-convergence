"""Read-only GitHub connector backed by the official GitHub REST API."""
from __future__ import annotations

from typing import Any
from urllib.parse import quote

import httpx

API_BASE = "https://api.github.com"
API_VERSION = "2022-11-28"


def github_get(token: str, resource: str, params: dict[str, Any] | None = None) -> Any:
    if not resource.startswith("/") or resource.startswith("//"):
        raise ValueError("GITHUB_RESOURCE_PATH_INVALID")
    response = httpx.get(
        f"{API_BASE}{resource}",
        params=params,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": API_VERSION,
            "User-Agent": "Obsidia-P1-Product",
        },
        timeout=20.0,
        follow_redirects=False,
    )
    if response.is_error:
        if response.status_code == 401:
            raise RuntimeError("GITHUB_TOKEN_REJECTED")
        if response.status_code == 403:
            raise RuntimeError("GITHUB_PERMISSION_OR_RATE_LIMIT_DENIED")
        if response.status_code == 404:
            raise RuntimeError("GITHUB_RESOURCE_NOT_FOUND_OR_NOT_AUTHORIZED")
        raise RuntimeError(f"GITHUB_API_HTTP_{response.status_code}")
    try:
        return response.json()
    except ValueError as exc:
        raise RuntimeError("GITHUB_RESPONSE_NOT_JSON") from exc


def list_repositories(token: str, page: int = 1) -> tuple[list[dict[str, Any]], bool]:
    payload = github_get(token, "/user/repos", {
        "per_page": 100,
        "page": page,
        "sort": "updated",
        "affiliation": "owner,collaborator,organization_member",
    })
    if not isinstance(payload, list):
        raise RuntimeError("GITHUB_REPOSITORY_LIST_SHAPE_INVALID")
    repos = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        owner = item.get("owner") if isinstance(item.get("owner"), dict) else {}
        repos.append({
            "id": int(item.get("id") or 0),
            "full_name": str(item.get("full_name") or ""),
            "name": str(item.get("name") or ""),
            "owner": str(owner.get("login") or ""),
            "private": bool(item.get("private")),
            "default_branch": str(item.get("default_branch") or ""),
            "html_url": str(item.get("html_url") or ""),
            "description": str(item.get("description") or ""),
            "permissions": item.get("permissions") if isinstance(item.get("permissions"), dict) else {},
            "updated_at": str(item.get("updated_at") or ""),
        })
    return repos, len(payload) == 100


def read_repository_file(token: str, owner: str, repo: str, file_path: str) -> dict[str, Any]:
    safe_owner = quote(owner, safe="")
    safe_repo = quote(repo, safe="")
    resource_path = quote(file_path.strip("/"), safe="/") if file_path else ""
    suffix = f"/{resource_path}" if resource_path else ""
    payload = github_get(token, f"/repos/{safe_owner}/{safe_repo}/contents{suffix}")
    if isinstance(payload, list):
        return {
            "path": file_path,
            "entries": [{"name": str(item.get("name") or ""), "path": str(item.get("path") or ""),
                         "type": str(item.get("type") or ""), "size": int(item.get("size") or 0),
                         "sha": str(item.get("sha") or "")} for item in payload if isinstance(item, dict)],
            "read_only": True,
            "source": "GITHUB_REST_API",
        }
    if not isinstance(payload, dict) or payload.get("type") != "file":
        raise RuntimeError("GITHUB_CONTENTS_NOT_A_SINGLE_FILE")
    size = int(payload.get("size") or 0)
    if size > 1_000_000:
        raise RuntimeError("GITHUB_FILE_EXCEEDS_READ_LIMIT")
    encoded = str(payload.get("content") or "").replace("\n", "")
    import base64
    try:
        content = base64.b64decode(encoded, validate=True).decode("utf-8")
    except (ValueError, UnicodeDecodeError) as exc:
        raise RuntimeError("GITHUB_FILE_NOT_UTF8_TEXT") from exc
    return {
        "name": str(payload.get("name") or ""),
        "path": str(payload.get("path") or ""),
        "sha": str(payload.get("sha") or ""),
        "size": size,
        "html_url": str(payload.get("html_url") or ""),
        "content": content,
        "read_only": True,
        "source": "GITHUB_REST_API",
    }
