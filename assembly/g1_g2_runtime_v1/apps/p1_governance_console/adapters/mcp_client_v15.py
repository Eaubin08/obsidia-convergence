"""Layer 3: Real MCP Client Adapter V15 (Sections 7 & 8).

Uses the official `mcp` Python SDK to perform real protocol negotiation,
tool/resource/prompt discovery, schema inspection, and isolated read-only tool calls.
Never fabricates mock responses or executes ungoverned arbitrary commands.
"""
from __future__ import annotations

import asyncio
import ipaddress
import socket
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
import re

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from ..config.console_config import CONSOLE_ROOT, REPO_ROOT

SUPPORTED_TRANSPORTS = ("stdio", "sse", "streamable_http")


def _validate_stdio_command(command: str, args: list[str]) -> dict[str, Any]:
    cmd_name = Path(command).name.lower()
    if cmd_name not in {"python", "python.exe", "python3", Path(sys.executable).name.lower()}:
        return {"ok": False, "error": "UNAUTHORISED_STDIO_COMMAND", "detail": "Seul l'interpréteur Python gouverné est autorisé en stdio."}
    script_index = next((i for i, value in enumerate(args) if str(value).lower().endswith(".py")), None)
    if script_index is None:
        return {"ok": False, "error": "MISSING_SERVER_SCRIPT"}
    script_arg = args[script_index]
    p = Path(script_arg)
    resolved = p.resolve() if p.is_absolute() else (REPO_ROOT / p).resolve()
    allowed_roots = (CONSOLE_ROOT.resolve(), REPO_ROOT.resolve())
    in_scope = False
    for root in allowed_roots:
        try:
            resolved.relative_to(root)
            in_scope = True
            break
        except ValueError:
            continue
    if not in_scope or not resolved.exists():
        return {"ok": False, "error": "SERVER_SCRIPT_OUT_OF_SCOPE_OR_MISSING", "path": str(resolved)}
    if not resolved.is_file() or resolved.suffix.lower() != ".py":
        return {"ok": False, "error": "SERVER_SCRIPT_NOT_A_PYTHON_FILE"}
    extra_args = [str(x) for x in args[script_index + 1 :]]
    if any("\x00" in value for value in extra_args):
        return {"ok": False, "error": "INVALID_STDIO_ARGUMENT"}
    return {"ok": True, "command": sys.executable, "args": [str(resolved), *extra_args]}


def _validate_remote_url(url: str) -> dict[str, Any]:
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc or not parsed.hostname:
        return {"ok": False, "error": "INVALID_MCP_URL"}
    if parsed.username is not None or parsed.password is not None or parsed.fragment or parsed.query:
        return {"ok": False, "error": "MCP_URL_CREDENTIALS_OR_QUERY_FORBIDDEN"}
    host = (parsed.hostname or "").lower()
    if host in {"metadata", "metadata.google.internal", "metadata.azure.internal", "instance-data.ec2.internal"}:
        return {"ok": False, "error": "BLOCKED_METADATA_DESTINATION"}
    try:
        port = parsed.port
        addresses = {ipaddress.ip_address(host)} if _is_ip_literal(host) else {
            ipaddress.ip_address(info[4][0])
            for info in socket.getaddrinfo(host, port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
        }
    except (OSError, ValueError):
        return {"ok": False, "error": "MCP_DESTINATION_DNS_RESOLUTION_FAILED"}
    if any(str(addr) in {"169.254.169.254", "168.63.129.16", "100.100.100.200"} or addr.is_link_local for addr in addresses):
        return {"ok": False, "error": "BLOCKED_METADATA_OR_LINK_LOCAL_DESTINATION"}
    return {"ok": True, "url": url.strip(), "resolved_addresses": sorted(str(a) for a in addresses)}


def _is_ip_literal(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


async def _stdio_negotiate_and_discover(
    command: str,
    args: list[str],
    call_tool_name: str | None = None,
    call_tool_args: dict[str, Any] | None = None,
) -> dict[str, Any]:
    params = StdioServerParameters(command=command, args=args)
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            init_res = await session.initialize()
            tools_res = await session.list_tools()
            tools = [
                {
                    "name": t.name,
                    "description": t.description or "",
                    "input_schema": t.inputSchema or {},
                }
                for t in (tools_res.tools or [])
            ]
            resources: list[dict[str, Any]] = []
            try:
                res_list = await session.list_resources()
                resources = [{"uri": str(r.uri), "name": r.name or ""} for r in (res_list.resources or [])]
            except Exception:
                resources = []

            prompts: list[dict[str, Any]] = []
            try:
                prm_list = await session.list_prompts()
                prompts = [{"name": p.name, "description": p.description or ""} for p in (prm_list.prompts or [])]
            except Exception:
                prompts = []

            tool_call_output: dict[str, Any] | None = None
            if call_tool_name:
                matched = next((t for t in tools if t["name"] == call_tool_name), None)
                if not matched:
                    return {"ok": False, "error": "TOOL_NOT_FOUND", "tool": call_tool_name, "tools": tools}
                call_res = await session.call_tool(call_tool_name, arguments=call_tool_args or {})
                texts = [getattr(c, "text", str(c)) for c in (call_res.content or [])]
                tool_call_output = {
                    "tool": call_tool_name,
                    "is_error": bool(getattr(call_res, "isError", False)),
                    "content": texts,
                }

            srv_info = getattr(init_res, "serverInfo", None)
            return {
                "ok": True,
                "protocol_version": getattr(init_res, "protocolVersion", "UNKNOWN"),
                "server_name": getattr(srv_info, "name", "UNKNOWN") if srv_info else "UNKNOWN",
                "server_version": getattr(srv_info, "version", "UNKNOWN") if srv_info else "UNKNOWN",
                "tools_count": len(tools),
                "tools": tools,
                "resources": resources,
                "prompts": prompts,
                "tool_call_output": tool_call_output,
                "real_mcp_negotiation": True,
            }


async def _http_mcp_negotiate(url: str, transport: str, headers: dict[str, str] | None = None) -> dict[str, Any]:
    if transport == "sse":
        from mcp.client.sse import sse_client
        ctx = sse_client(url, headers=headers or {})
    else:
        from mcp.client.streamable_http import streamablehttp_client
        ctx = streamablehttp_client(url, headers=headers or {})
    async with ctx as streams:
        read, write = streams[0], streams[1]
        async with ClientSession(read, write) as session:
            init_res = await session.initialize()
            tools_res = await session.list_tools()
            tools = [
                {"name": t.name, "description": t.description or "", "input_schema": t.inputSchema or {}}
                for t in (tools_res.tools or [])
            ]
            srv_info = getattr(init_res, "serverInfo", None)
            return {
                "ok": True,
                "protocol_version": getattr(init_res, "protocolVersion", "UNKNOWN"),
                "server_name": getattr(srv_info, "name", "UNKNOWN") if srv_info else "UNKNOWN",
                "tools_count": len(tools),
                "tools": tools,
                "real_mcp_negotiation": True,
            }


def connect_and_discover_mcp(
    transport: str,
    command: str = "python",
    args: list[str] | None = None,
    url: str = "",
    call_tool_name: str | None = None,
    call_tool_args: dict[str, Any] | None = None,
    auth_mode: str = "none",
    secret_value: str = "",
    header_name: str = "Authorization",
) -> dict[str, Any]:
    """Perform a real MCP connection, protocol negotiation, and discovery."""
    tr = (transport or "").lower().strip()
    if tr not in SUPPORTED_TRANSPORTS:
        return {"ok": False, "error": "INCOMPATIBLE_TRANSPORT", "supported": list(SUPPORTED_TRANSPORTS), "real_mcp_negotiation": False}

    if tr == "stdio":
        chk = _validate_stdio_command(command, args or [])
        if not chk["ok"]:
            return {**chk, "real_mcp_negotiation": False}
        try:
            return asyncio.run(
                _stdio_negotiate_and_discover(
                    chk["command"], chk["args"], call_tool_name=call_tool_name, call_tool_args=call_tool_args
                )
            )
        except Exception as exc:
            return {"ok": False, "error": "MCP_STDIO_CONNECTION_FAILED", "detail": str(exc), "real_mcp_negotiation": False}

    uchk = _validate_remote_url(url)
    if not uchk["ok"]:
        return {**uchk, "real_mcp_negotiation": False}
    mode = str(auth_mode or "none").lower().strip()
    if mode not in {"none", "bearer", "api_key_header"}:
        return {"ok": False, "error": "UNSUPPORTED_MCP_AUTH_MODE", "real_mcp_negotiation": False}
    if mode != "none" and not secret_value:
        return {"ok": False, "error": "MCP_AUTHENTICATION_SECRET_REQUIRED", "real_mcp_negotiation": False}
    headers: dict[str, str] = {}
    if mode == "bearer":
        headers["Authorization"] = f"Bearer {secret_value}"
    elif mode == "api_key_header":
        name = str(header_name or "X-API-Key")
        if not re.fullmatch(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+", name) or name.lower() in {
            "host", "content-length", "connection", "transfer-encoding", "proxy-authorization",
        }:
            return {"ok": False, "error": "INVALID_MCP_AUTH_HEADER_NAME", "real_mcp_negotiation": False}
        headers[name] = secret_value
    parsed_url = urlparse(uchk["url"])
    if secret_value and parsed_url.scheme != "https" and not _is_private_destination(uchk["resolved_addresses"]):
        return {"ok": False, "error": "MCP_AUTH_REQUIRES_TLS_FOR_NONLOCAL_DESTINATIONS", "real_mcp_negotiation": False}
    try:
        return asyncio.run(_http_mcp_negotiate(uchk["url"], tr, headers=headers))
    except Exception as exc:
        return {"ok": False, "error": "MCP_REMOTE_CONNECTION_FAILED", "detail": str(exc), "real_mcp_negotiation": False}


def _is_private_destination(addresses: list[str]) -> bool:
    ips = [ipaddress.ip_address(a) for a in addresses]
    return bool(ips) and all(ip.is_private or ip.is_loopback for ip in ips)
