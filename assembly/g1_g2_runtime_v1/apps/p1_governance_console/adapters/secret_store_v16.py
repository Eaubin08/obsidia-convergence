"""Per-user Windows DPAPI secret storage for the local P1 console.

The vault file contains only DPAPI ciphertext. Plaintext is returned to the
calling adapter for the duration of a request and is never part of registry
records, list responses, logs, or receipts.
"""
from __future__ import annotations

import base64
import ctypes
import json
import os
from ctypes import wintypes
from pathlib import Path
from typing import Any

from ..config.console_config import CONSOLE_ROOT

VAULT_PATH = CONSOLE_ROOT / "data" / "secrets_vault.json"


class DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_ubyte))]


def _blob(data: bytes) -> tuple[DATA_BLOB, Any]:
    buf = ctypes.create_string_buffer(data, max(1, len(data)))
    return DATA_BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_ubyte))), buf


def _dpapi(data: bytes, entropy: bytes, *, protect: bool) -> bytes:
    if os.name != "nt":
        raise RuntimeError("OS_SECRET_STORE_UNAVAILABLE")
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    local_free = kernel32.LocalFree
    local_free.argtypes = [ctypes.c_void_p]
    local_free.restype = ctypes.c_void_p
    source, source_buf = _blob(data)
    extra, entropy_buf = _blob(entropy)
    result = DATA_BLOB()
    if protect:
        fn = crypt32.CryptProtectData
        fn.argtypes = [ctypes.POINTER(DATA_BLOB), wintypes.LPCWSTR, ctypes.POINTER(DATA_BLOB), wintypes.LPVOID, wintypes.LPVOID, wintypes.DWORD, ctypes.POINTER(DATA_BLOB)]
        fn.restype = wintypes.BOOL
        ok = fn(ctypes.byref(source), "Obsidia P1 local API credential", ctypes.byref(extra), None, None, 0x1, ctypes.byref(result))
    else:
        description = wintypes.LPWSTR()
        fn = crypt32.CryptUnprotectData
        fn.argtypes = [ctypes.POINTER(DATA_BLOB), ctypes.POINTER(wintypes.LPWSTR), ctypes.POINTER(DATA_BLOB), wintypes.LPVOID, wintypes.LPVOID, wintypes.DWORD, ctypes.POINTER(DATA_BLOB)]
        fn.restype = wintypes.BOOL
        ok = fn(ctypes.byref(source), ctypes.byref(description), ctypes.byref(extra), None, None, 0, ctypes.byref(result))
        if description:
            local_free(ctypes.cast(description, ctypes.c_void_p))
    if not ok:
        raise RuntimeError("OS_SECRET_STORE_OPERATION_FAILED")
    try:
        return ctypes.string_at(result.pbData, result.cbData)
    finally:
        local_free(ctypes.cast(result.pbData, ctypes.c_void_p))
        # Keep input buffers alive through the native call and output copy.
        _ = source_buf, entropy_buf


def _binding(service_id: str, base_url: str, auth_mode: str) -> bytes:
    return json.dumps(
        {"service_id": service_id, "base_url": base_url.rstrip("/"), "auth_mode": auth_mode},
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def _read_vault(path: Path = VAULT_PATH) -> dict[str, Any]:
    if not path.exists():
        return {"schema": "OBSIDIA_DPAPI_SECRET_VAULT_V1", "entries": {}}
    try:
        vault = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise RuntimeError("SECRET_VAULT_UNREADABLE") from exc
    if vault.get("schema") != "OBSIDIA_DPAPI_SECRET_VAULT_V1" or not isinstance(vault.get("entries"), dict):
        raise RuntimeError("LEGACY_PLAINTEXT_VAULT_MIGRATION_REQUIRED")
    return vault


def _write_vault(vault: dict[str, Any], path: Path = VAULT_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".json.tmp")
    temp.write_text(json.dumps(vault, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temp, path)


def put_secret(service_id: str, base_url: str, auth_mode: str, secret: str, path: Path = VAULT_PATH) -> None:
    if not secret:
        delete_secret(service_id, path)
        return
    context = _binding(service_id, base_url, auth_mode)
    encrypted = _dpapi(secret.encode("utf-8"), context, protect=True)
    vault = _read_vault(path)
    vault["entries"][service_id] = {
        "binding": json.loads(context),
        "ciphertext": base64.b64encode(encrypted).decode("ascii"),
    }
    _write_vault(vault, path)


def get_secret(service_id: str, base_url: str, auth_mode: str, path: Path = VAULT_PATH) -> str:
    vault = _read_vault(path)
    entry = vault["entries"].get(service_id)
    if not entry:
        return ""
    context = _binding(service_id, base_url, auth_mode)
    if entry.get("binding") != json.loads(context):
        raise RuntimeError("SECRET_DESTINATION_BINDING_MISMATCH")
    try:
        ciphertext = base64.b64decode(entry["ciphertext"], validate=True)
        return _dpapi(ciphertext, context, protect=False).decode("utf-8")
    except Exception as exc:
        raise RuntimeError("SECRET_DECRYPTION_FAILED") from exc


def delete_secret(service_id: str, path: Path = VAULT_PATH) -> None:
    if not path.exists():
        return
    vault = _read_vault(path)
    if service_id in vault["entries"]:
        del vault["entries"][service_id]
        _write_vault(vault, path)


def migrate_legacy_plaintext_vault(
    service_records: list[dict[str, Any]],
    path: Path = VAULT_PATH,
) -> dict[str, Any]:
    """Encrypt the V15 flat {service_id: secret} vault in place without exposing values."""
    if os.name != "nt":
        raise RuntimeError("OS_SECRET_STORE_UNAVAILABLE")
    if not path.exists():
        return {"status": "NO_LEGACY_VAULT", "migrated_entries": 0}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise RuntimeError("LEGACY_VAULT_UNREADABLE") from exc
    if isinstance(raw, dict) and raw.get("schema") == "OBSIDIA_DPAPI_SECRET_VAULT_V1":
        if not isinstance(raw.get("entries"), dict):
            raise RuntimeError("ENCRYPTED_VAULT_FORMAT_INVALID")
        return {"status": "ALREADY_ENCRYPTED", "migrated_entries": 0}
    if not isinstance(raw, dict) or any(not isinstance(key, str) or not isinstance(value, str) for key, value in raw.items()):
        raise RuntimeError("LEGACY_VAULT_FORMAT_UNSUPPORTED")

    records = {
        str(record.get("service_id") or record.get("server_id")): record
        for record in service_records
        if record.get("service_id") or record.get("server_id")
    }
    entries: dict[str, Any] = {}
    for service_id, secret in raw.items():
        if not secret:
            continue
        record = records.get(service_id)
        base_url = str((record or {}).get("base_url") or (record or {}).get("url") or "")
        auth_mode = str((record or {}).get("auth_mode") or "")
        if not record or not base_url or auth_mode in {"", "none"}:
            raise RuntimeError("LEGACY_SECRET_SERVICE_BINDING_MISSING")
        context = _binding(service_id, base_url, auth_mode)
        ciphertext = _dpapi(secret.encode("utf-8"), context, protect=True)
        entries[service_id] = {
            "binding": json.loads(context),
            "ciphertext": base64.b64encode(ciphertext).decode("ascii"),
        }
    _write_vault({"schema": "OBSIDIA_DPAPI_SECRET_VAULT_V1", "entries": entries}, path)
    return {"status": "MIGRATED_TO_DPAPI", "migrated_entries": len(entries)}
