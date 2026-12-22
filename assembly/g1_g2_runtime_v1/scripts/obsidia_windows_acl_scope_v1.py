"""
obsidia_windows_acl_scope_v1.py
=============================
Contrat préparatoire de confinement des cibles ACL Windows et de
vérification de sauvegarde/restauration (P1 C85001-C87500).

Invariants :
- Aucun compte Windows créé, aucune ACL modifiée, aucun service installé.
- Le dépôt Git (C:\\Users\\User\\obsidia-convergence) et les racines larges
  (C:\\, C:\\Users, C:\\Users\\User) sont strictement interdits comme cibles ACL.
- Un chemin confiné ne confère jamais d'autorité implicite.
"""
from __future__ import annotations

import hashlib
import json
import os
import stat
import ctypes
from ctypes import wintypes
from pathlib import Path
from typing import Any, Optional

CONTRACT_ID = "OBSIDIA_WINDOWS_ACL_SCOPE_V1"

FORBIDDEN_BROAD_ROOTS = (
    r"C:\\",
    r"C:\Users",
    r"C:\Users\User",
    r"C:\Users\User\obsidia-convergence",
)

CANDIDATE_ROOT_SUBDIRS = (
    "targets",
    "capability_journal",
    "service_config",
    "acl_backups",
    "deploy_logs",
)

_PROTECTED_NAMES = frozenset({".git", "sigma", "kx108", "obsidia_build.py"})
_DANGEROUS_INHERITED_PRINCIPALS = frozenset({"EVERYONE", "BUILTIN\\USERS", "USERS", "AUTHENTICATED USERS"})


def observe_effective_file_rights(path: str | Path) -> dict[str, Any]:
    """Read effective DACL access for the current Windows process token.

    Uses the OS AccessCheck API against the object's persisted security
    descriptor. It never writes ACLs or creates a target. This is observation
    for the current token only; it does not attest a future service identity.
    """
    target = Path(path)
    if os.name != "nt":
        return {"status": "UNKNOWN_NOT_WINDOWS", "path": str(target),
                "effective_rights": None, "permission_mutated": False}
    if not target.exists():
        return {"status": "UNKNOWN_TARGET_ABSENT", "path": str(target),
                "effective_rights": None, "permission_mutated": False}

    advapi = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    dword = wintypes.DWORD
    handle = wintypes.HANDLE()
    impersonation_token = wintypes.HANDLE()
    needed = dword(0)
    advapi.GetFileSecurityW.argtypes = [wintypes.LPCWSTR, dword, wintypes.LPVOID, dword, ctypes.POINTER(dword)]
    advapi.GetFileSecurityW.restype = wintypes.BOOL
    security_information = 0x00000001 | 0x00000002 | 0x00000004
    if advapi.GetFileSecurityW(str(target), security_information, None, 0, ctypes.byref(needed)):
        return {"status": "HOLD_SECURITY_DESCRIPTOR_QUERY_UNEXPECTEDLY_SUCCEEDED", "path": str(target),
                "effective_rights": None, "permission_mutated": False}
    if ctypes.get_last_error() != 122 or not needed.value:
        return {"status": "UNKNOWN_SECURITY_DESCRIPTOR_UNAVAILABLE", "path": str(target),
                "winerror": ctypes.get_last_error(), "effective_rights": None, "permission_mutated": False}
    descriptor = ctypes.create_string_buffer(needed.value)
    if not advapi.GetFileSecurityW(str(target), security_information, descriptor, needed.value, ctypes.byref(needed)):
        return {"status": "UNKNOWN_SECURITY_DESCRIPTOR_READ_FAILED", "path": str(target),
                "winerror": ctypes.get_last_error(), "effective_rights": None, "permission_mutated": False}

    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL
    advapi.OpenProcessToken.argtypes = [wintypes.HANDLE, dword, ctypes.POINTER(wintypes.HANDLE)]
    advapi.OpenProcessToken.restype = wintypes.BOOL
    if not advapi.OpenProcessToken(kernel.GetCurrentProcess(), 0x0002 | 0x0008, ctypes.byref(handle)):
        return {"status": "UNKNOWN_PROCESS_TOKEN_UNAVAILABLE", "path": str(target),
                "winerror": ctypes.get_last_error(), "effective_rights": None, "permission_mutated": False}
    advapi.DuplicateToken.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.POINTER(wintypes.HANDLE)]
    advapi.DuplicateToken.restype = wintypes.BOOL
    if not advapi.DuplicateToken(handle, 2, ctypes.byref(impersonation_token)):
        kernel.CloseHandle(handle)
        return {"status": "UNKNOWN_IMPERSONATION_TOKEN_UNAVAILABLE", "path": str(target),
                "winerror": ctypes.get_last_error(), "effective_rights": None, "permission_mutated": False}

    class GenericMapping(ctypes.Structure):
        _fields_ = [("GenericRead", dword), ("GenericWrite", dword),
                    ("GenericExecute", dword), ("GenericAll", dword)]

    access_check = advapi.AccessCheck
    access_check.argtypes = [wintypes.LPVOID, wintypes.HANDLE, dword,
                             ctypes.POINTER(GenericMapping), wintypes.LPVOID,
                             ctypes.POINTER(dword), ctypes.POINTER(dword), ctypes.POINTER(wintypes.BOOL)]
    access_check.restype = wintypes.BOOL
    mapping = GenericMapping(0x00120089, 0x00120116, 0x001200A0, 0x001F01FF)
    rights = {
        "read_data_or_list_directory": 0x00000001,
        "write_data_or_add_file": 0x00000002,
        "append_data_or_add_subdirectory": 0x00000004,
        "read_extended_attributes": 0x00000008,
        "write_extended_attributes": 0x00000010,
        "execute_or_traverse": 0x00000020,
        "delete_child": 0x00000040,
        "read_attributes": 0x00000080,
        "write_attributes": 0x00000100,
        "delete_object": 0x00010000,
        "read_control": 0x00020000,
        "write_dac": 0x00040000,
        "write_owner": 0x00080000,
    }
    measured: dict[str, bool] = {}
    error = None
    try:
        for name, mask in rights.items():
            privilege_buffer = ctypes.create_string_buffer(4096)
            privilege_size = dword(len(privilege_buffer))
            granted = dword(0)
            allowed = wintypes.BOOL(False)
            ok = access_check(descriptor, impersonation_token, mask, ctypes.byref(mapping), privilege_buffer,
                              ctypes.byref(privilege_size), ctypes.byref(granted), ctypes.byref(allowed))
            if not ok:
                error = ctypes.get_last_error()
                break
            measured[name] = bool(allowed.value and (granted.value & mask) == mask)
    finally:
        kernel.CloseHandle(impersonation_token)
        kernel.CloseHandle(handle)
    if error is not None:
        return {"status": "UNKNOWN_ACCESS_CHECK_FAILED", "path": str(target),
                "winerror": error, "effective_rights": None, "permission_mutated": False}
    return {"status": "OBSERVED_EFFECTIVE_RIGHTS_CURRENT_PROCESS_TOKEN", "path": str(target),
            "effective_rights": measured, "independent_attestation": False,
            "token_scope": "CURRENT_PROCESS_TOKEN_ONLY", "permission_mutated": False}


def _norm_win(p: str | Path) -> str:
    return os.path.normcase(os.path.normpath(os.path.abspath(str(p))))


def _is_reparse(p: Path) -> bool:
    try:
        if p.is_symlink():
            return True
        st = os.lstat(p)
        if getattr(st, "st_file_attributes", 0) & 0x0400:
            return True
        if stat.S_ISLNK(st.st_mode):
            return True
    except FileNotFoundError:
        return False
    except OSError:
        return True
    return False


_SOVEREIGN_GOVERNED_ROOT = r"C:\ProgramData\Obsidia\GovernedWriter"
EXPECTED_GOVERNED_ROOT = _SOVEREIGN_GOVERNED_ROOT
EXPECTED_GOVERNED_SUBDIRS = frozenset(CANDIDATE_ROOT_SUBDIRS)


def _is_in_expected_allowlist(norm_canon: str) -> bool:
    norm_exp = _norm_win(_SOVEREIGN_GOVERNED_ROOT)
    if norm_canon == norm_exp:
        return True
    for sub in EXPECTED_GOVERNED_SUBDIRS:
        if norm_canon == _norm_win(os.path.join(norm_exp, sub)):
            return True
    return False


def validate_acl_target_scope(
    target_path: str | Path,
    *,
    repo_root: str | Path = r"C:\Users\User\obsidia-convergence",
    expected_volume: str = "C:",
    acl_snapshot: Optional[dict[str, Any]] = None,
    require_absent_or_dedicated: bool = True,
) -> dict[str, Any]:
    """
    Exécute les 10 vérifications obligatoires de confinement d'une cible ACL :
    1. Chemin canonique (pas de traversal '..' ni UNC)
    2. Volume fixe attendu (ex: C:)
    3. Absence de jonction NTFS sur la cible
    4. Absence de lien symbolique sur la cible
    5. Absence de reparse point sur les parents + hors racines interdites et hors dépôt Git
    6. Vérification d'héritage ACL (aucun ACE permissif hérité pour Everyone/Users)
    7. Droits de remplacement vérifiés (si acl_snapshot fourni)
    8. Droits de suppression vérifiés (si acl_snapshot fourni)
    9. Droits de création vérifiés (si acl_snapshot fourni)
    10. Absence de cible protégée préexistante (.git, sigma, kx108, obsidia_build.py)
    """
    raw = str(target_path or "").strip()
    checks: dict[str, str] = {}

    if not raw:
        return {"ok": False, "reason": "TARGET_EMPTY", "checks": checks, "implicit_authority": False}

    # 1. Canonical path & no UNC / traversal
    if raw.startswith("\\\\") or ".." in raw.replace("\\", "/").split("/"):
        return {"ok": False, "reason": "TARGET_UNC_OR_TRAVERSAL_FORBIDDEN", "checks": checks, "implicit_authority": False}

    p = Path(raw)
    try:
        canon = p.resolve(strict=False)
    except OSError as exc:
        return {"ok": False, "reason": f"TARGET_CANONICAL_ERROR:{exc}", "checks": checks, "implicit_authority": False}

    norm_canon = _norm_win(canon)
    norm_raw = _norm_win(raw)
    if norm_canon != norm_raw and p.exists():
        return {"ok": False, "reason": "TARGET_CANONICAL_DIVERGENCE", "checks": checks, "implicit_authority": False}
    checks["1_canonical_path"] = "PASS"

    # 2. Volume check
    drive, _ = os.path.splitdrive(str(canon))
    if not drive or drive.upper() != expected_volume.upper():
        return {"ok": False, "reason": f"TARGET_VOLUME_FORBIDDEN:{drive}", "checks": checks, "implicit_authority": False}
    checks["2_volume"] = "PASS"

    # Reject broad roots and anything inside the Git dev repository
    norm_repo = _norm_win(repo_root)
    for fb in FORBIDDEN_BROAD_ROOTS:
        nfb = _norm_win(fb)
        if norm_canon == nfb:
            return {"ok": False, "reason": f"TARGET_FORBIDDEN_BROAD_ROOT:{fb}", "checks": checks, "implicit_authority": False}
    if norm_canon == norm_repo or norm_canon.startswith(norm_repo + os.sep):
        return {"ok": False, "reason": "TARGET_INSIDE_GIT_REPOSITORY_FORBIDDEN", "checks": checks, "implicit_authority": False}
    # Also forbid direct system roots and any subtree of C:\Windows, C:\Program Files*, C:\Users\*
    for sys_prefix in (r"C:\Windows", r"C:\Program Files", r"C:\Program Files (x86)", r"C:\Users"):
        nsp = _norm_win(sys_prefix)
        if norm_canon == nsp or norm_canon.startswith(nsp + os.sep):
            return {"ok": False, "reason": f"TARGET_FORBIDDEN_SYSTEM_OR_PROFILE_SUBTREE:{sys_prefix}", "checks": checks, "implicit_authority": False}
    if norm_canon == _norm_win(r"C:\ProgramData"):
        return {"ok": False, "reason": r"TARGET_FORBIDDEN_SYSTEM_ROOT:C:\ProgramData", "checks": checks, "implicit_authority": False}

    # Strict ALLOWLIST against sovereign constant (never caller-overridable!)
    if not _is_in_expected_allowlist(norm_canon):
        return {
            "ok": False,
            "reason": f"TARGET_NOT_IN_GOVERNED_ALLOWLIST:{canon}",
            "checks": checks,
            "implicit_authority": False,
        }
    checks["allowlist_exact"] = "PASS"

    # 3 & 4. Junction & Symlink on target
    if _is_reparse(p):
        if p.is_symlink():
            return {"ok": False, "reason": "TARGET_SYMLINK_FORBIDDEN", "checks": checks, "implicit_authority": False}
        return {"ok": False, "reason": "TARGET_JUNCTION_OR_REPARSE_FORBIDDEN", "checks": checks, "implicit_authority": False}
    checks["3_junction"] = "PASS"
    checks["4_symlink"] = "PASS"

    # 5. Parent directories check
    for parent in p.parents:
        if _is_reparse(parent):
            return {"ok": False, "reason": f"PARENT_REPARSE_FORBIDDEN:{parent}", "checks": checks, "implicit_authority": False}
    checks["5_parent_dirs"] = "PASS"

    # 10. Protected target check
    parts_lower = {seg.lower() for seg in canon.parts}
    if parts_lower & _PROTECTED_NAMES:
        return {"ok": False, "reason": "TARGET_PROTECTED_SEGMENT_FORBIDDEN", "checks": checks, "implicit_authority": False}
    if require_absent_or_dedicated and p.exists():
        # Refuse reusing an existing non-Obsidia directory silently unless marked dedicated
        marker = p / ".obsidia_governed_root.json"
        if any(p.iterdir()) and not marker.exists():
            return {"ok": False, "reason": "TARGET_PREEXISTING_NON_EMPTY_REFUSED", "checks": checks, "implicit_authority": False}
    checks["10_no_protected_or_silent_reuse"] = "PASS"

    # 6, 7, 8, 9. ACL inheritance & rights check (when acl_snapshot is provided)
    if acl_snapshot is not None:
        if acl_snapshot.get("inheritance_enabled", True):
            for ace in acl_snapshot.get("inherited_aces", []):
                principal = str(ace.get("principal", "")).upper()
                rights = set(ace.get("rights", []))
                if principal in _DANGEROUS_INHERITED_PRINCIPALS and (rights & {"WRITE", "MODIFY", "FULL_CONTROL", "DELETE"}):
                    return {
                        "ok": False,
                        "reason": f"DANGEROUS_ACL_INHERITANCE:{principal}",
                        "checks": checks,
                        "implicit_authority": False,
                    }
        checks["6_acl_inheritance"] = "PASS"

        req_rights = set(acl_snapshot.get("requester_rights", []))
        wri_rights = set(acl_snapshot.get("writer_rights", []))
        if not ({"WRITE_DATA", "REPLACE"} <= wri_rights or "MODIFY" in wri_rights):
            return {"ok": False, "reason": "WRITER_MISSING_REPLACE_RIGHT", "checks": checks, "implicit_authority": False}
        if req_rights & {"WRITE_DATA", "REPLACE", "MODIFY", "FULL_CONTROL"}:
            return {"ok": False, "reason": "REQUESTER_HAS_FORBIDDEN_WRITE_OR_REPLACE_RIGHT", "checks": checks, "implicit_authority": False}
        checks["7_replace_rights"] = "PASS"

        if req_rights & {"DELETE", "DELETE_CHILD", "MODIFY", "FULL_CONTROL"}:
            return {"ok": False, "reason": "REQUESTER_HAS_FORBIDDEN_DELETE_RIGHT", "checks": checks, "implicit_authority": False}
        checks["8_delete_rights"] = "PASS"

        if not ({"ADD_FILE", "WRITE_DATA"} <= wri_rights or "MODIFY" in wri_rights):
            return {"ok": False, "reason": "WRITER_MISSING_CREATE_RIGHT", "checks": checks, "implicit_authority": False}
        if req_rights & {"ADD_FILE", "CREATE", "MODIFY", "FULL_CONTROL"}:
            return {"ok": False, "reason": "REQUESTER_HAS_FORBIDDEN_CREATE_RIGHT", "checks": checks, "implicit_authority": False}
        checks["9_create_rights"] = "PASS"
    else:
        checks["6_acl_inheritance"] = "DEFERRED_TO_PREFLIGHT_OR_DEPLOY"
        checks["7_replace_rights"] = "DEFERRED_TO_PREFLIGHT_OR_DEPLOY"
        checks["8_delete_rights"] = "DEFERRED_TO_PREFLIGHT_OR_DEPLOY"
        checks["9_create_rights"] = "DEFERRED_TO_PREFLIGHT_OR_DEPLOY"

    return {
        "ok": True,
        "reason": "SCOPE_VALIDATED_NO_IMPLICIT_AUTHORITY",
        "canonical_path": str(canon),
        "checks": checks,
        "implicit_authority": False,
    }


def verify_acl_backup_manifest(manifest: dict[str, Any], backup_bytes: bytes, *, expected_target_root: str) -> tuple[bool, str]:
    """Vérifie l'intégrité SHA-256 et la correspondance cible d'un manifeste de sauvegarde ACL."""
    req = ("deployment_id", "backup_id", "target_root", "icacls_backup_sha256", "created_resources")
    for f in req:
        if f not in manifest or manifest[f] in (None, ""):
            return False, f"BACKUP_MANIFEST_MISSING:{f}"
    if _norm_win(manifest["target_root"]) != _norm_win(expected_target_root):
        return False, "BACKUP_TARGET_MISMATCH"
    actual_sha = hashlib.sha256(backup_bytes).hexdigest()
    if actual_sha != manifest["icacls_backup_sha256"]:
        return False, "BACKUP_SHA256_MISMATCH"
    return True, "OK"


def compare_acl_snapshots(initial: dict[str, Any], restored: dict[str, Any]) -> tuple[bool, str]:
    """Compare deux instantanés ACL (SDDL + portée + héritage) pour prouver la restauration exacte."""
    if _norm_win(initial.get("target_root", "")) != _norm_win(restored.get("target_root", "")):
        return False, "RESTORE_TARGET_SCOPE_MISMATCH"
    if initial.get("sddl") != restored.get("sddl"):
        return False, "RESTORE_SDDL_MISMATCH"
    if initial.get("inheritance_enabled") != restored.get("inheritance_enabled"):
        return False, "RESTORE_INHERITANCE_MISMATCH"
    if sorted(initial.get("aces", []), key=str) != sorted(restored.get("aces", []), key=str):
        return False, "RESTORE_ACES_MISMATCH"
    return True, "EXACT_ACL_RESTORATION_MATCH"


UNIFIED_ACL_SPEC_V1: dict[str, Any] = {
    "spec_id": "OBSIDIA_UNIFIED_ACL_SPEC_V1",
    "expected_governed_root": _SOVEREIGN_GOVERNED_ROOT,
    "inheritance": "DISABLED (/inheritance:r)",
    "paths": {
        ".": {
            "writer_grant": "(RX)",
            "writer_deny": "(W,D,DC,WDAC,WO)",
            "requester_grant": "(RX)",
            "requester_deny": "(W,D,DC,WDAC,WO)",
        },
        "targets": {
            "writer_grant": "(OI)(CI)(M,DC)",
            "writer_deny": "(OI)(CI)(WDAC,WO)",
            "requester_grant": "(OI)(CI)(RX)",
            "requester_deny": "(OI)(CI)(W,D,DC,WDAC,WO)",
        },
        "capability_journal": {
            "writer_grant": "(OI)(CI)(RX,W,AD)",
            "writer_deny": "(OI)(CI)(D,DC,WDAC,WO)",
            "requester_grant": "(OI)(CI)(RX)",
            "requester_deny": "(OI)(CI)(W,D,DC,WDAC,WO)",
        },
        "service_config": {
            "writer_grant": "(OI)(CI)(RX)",
            "writer_deny": "(OI)(CI)(W,D,DC,WDAC,WO)",
            "requester_grant": "",
            "requester_deny": "(OI)(CI)(R,W,D,M,WDAC,WO)",
        },
        "acl_backups": {
            "writer_grant": "(OI)(CI)(RX)",
            "writer_deny": "(OI)(CI)(W,D,DC,WDAC,WO)",
            "requester_grant": "(OI)(CI)(RX)",
            "requester_deny": "(OI)(CI)(W,D,DC,WDAC,WO)",
        },
        "deploy_logs": {
            "writer_grant": "(OI)(CI)(RX,AD)",
            "writer_deny": "(OI)(CI)(D,DC,WDAC,WO)",
            "requester_grant": "(OI)(CI)(RX)",
            "requester_deny": "(OI)(CI)(W,D,DC,WDAC,WO)",
        },
    },
}

TRANSACTION_STATES = (
    "INIT",
    "VERIFIED",
    "INVENTORIED",
    "BACKUP_READY",
    "TX_RECORDED",
    "DIRS_CREATED",
    "ACL_APPLIED",
    "POST_VERIFIED",
    "COMMITTED",
    "ROLLED_BACK_VERIFIED",
    "UNCERTAIN_ROLLBACK_HOLD",
)


def verify_service_ownership_proof(
    *,
    service_exists: bool,
    service_name: str,
    expected_service_name: str,
    transaction_id: str,
    target_root: str,
    expected_service_state: str,
    actual_service_state: str,
    manifest: Optional[dict[str, Any]],
    manifest_authenticated: bool,
    observed_binary_path: Optional[str] = None,
) -> tuple[bool, str]:
    """
    Exige une preuve complète de propriété rattachée au déploiement avant toute
    opération sur un service Windows. Une simple déclaration service_created=true
    ne suffit jamais. Vérifie aussi la correspondance avec le chemin binaire
    réel observé dans la configuration Windows.
    """
    if not service_exists:
        return False, "SERVICE_ABSENT_NO_ACTION"
    if not manifest or not manifest_authenticated:
        return False, "HOLD_SERVICE_OWNERSHIP_NOT_PROVEN:MANIFEST_NOT_AUTHENTICATED"
    if not transaction_id or manifest.get("deployment_id") != transaction_id:
        return False, "HOLD_SERVICE_OWNERSHIP_NOT_PROVEN:TRANSACTION_ID_MISMATCH"
    if _norm_win(manifest.get("target_root", "")) != _norm_win(target_root):
        return False, "HOLD_SERVICE_OWNERSHIP_NOT_PROVEN:SCOPE_MISMATCH"
    svc_proof = manifest.get("service_ownership_proof")
    if not isinstance(svc_proof, dict):
        return False, "HOLD_SERVICE_OWNERSHIP_NOT_PROVEN:MISSING_PROOF_RECORD"
    if svc_proof.get("service_name") != expected_service_name or service_name != expected_service_name:
        return False, "HOLD_SERVICE_OWNERSHIP_NOT_PROVEN:SERVICE_IDENTITY_MISMATCH"
    if svc_proof.get("preexisting_before_tx") is not False or svc_proof.get("created_by_transaction") is not True:
        return False, "HOLD_SERVICE_OWNERSHIP_NOT_PROVEN:PREEXISTING_OR_NOT_CREATED_BY_TX"
    if svc_proof.get("transaction_id") != transaction_id:
        return False, "HOLD_SERVICE_OWNERSHIP_NOT_PROVEN:PROOF_TX_MISMATCH"
    declared_bin = svc_proof.get("binary_path")
    if not declared_bin:
        return False, "HOLD_SERVICE_OWNERSHIP_NOT_PROVEN:MISSING_BINARY_IDENTITY"
    if not observed_binary_path or _norm_win(observed_binary_path) != _norm_win(declared_bin):
        return False, "HOLD_SERVICE_OWNERSHIP_NOT_PROVEN:OBSERVED_BINARY_MISMATCH"
    if expected_service_state and actual_service_state != expected_service_state:
        return False, f"HOLD_SERVICE_OWNERSHIP_NOT_PROVEN:UNEXPECTED_STATE:{actual_service_state}"
    return True, "SERVICE_OWNERSHIP_PROVEN"


def verify_post_restore_sddl_map(initial_map: dict[str, str], restored_map: dict[str, str]) -> tuple[bool, list[str]]:
    """Vérifie que chaque SDDL post-restauration correspond exactement à l'état initial."""
    mismatches: list[str] = []
    for path, exp_sddl in initial_map.items():
        if path not in restored_map:
            mismatches.append(f"MISSING_PATH:{path}")
        elif restored_map[path] != exp_sddl:
            mismatches.append(f"SDDL_MISMATCH:{path}")
    return len(mismatches) == 0, mismatches


def classify_transaction_failure_state(
    *,
    acl_mutated: bool,
    residual_created_dirs: int,
    residual_staging: bool,
    preexisting_unchanged: bool,
    backup_valid: bool,
    restore_executed: bool,
    sddl_verified_exact: bool,
) -> str:
    """
    Sépare strictement :
      - NO_MUTATION_VERIFIED
      - ROLLBACK_VERIFIED
      - UNCERTAIN_ROLLBACK_HOLD
    Une absence de sauvegarde ne permet JAMAIS de déclarer ROLLBACK_VERIFIED.
    """
    if not acl_mutated and residual_created_dirs == 0 and not residual_staging and preexisting_unchanged:
        return "NO_MUTATION_VERIFIED"
    if acl_mutated and backup_valid and restore_executed and sddl_verified_exact and residual_created_dirs == 0 and preexisting_unchanged:
        return "ROLLBACK_VERIFIED"
    return "UNCERTAIN_ROLLBACK_HOLD"


def validate_acl_spec_integrity(spec: Any) -> tuple[bool, str]:
    """
    Vérifie l'intégrité complète d'une spécification ACL contre la référence souveraine.
    Refuse toute clé inconnue, chemin manquant/supplémentaire, traversée, UNC,
    chemin absolu, ou divergence de permission writer/requester.
    """
    if not isinstance(spec, dict):
        return False, "HOLD_ACL_SPEC_NOT_DICT"
    expected_top = {"spec_id", "expected_governed_root", "inheritance", "paths"}
    if set(spec.keys()) != expected_top:
        return False, f"HOLD_ACL_SPEC_UNKNOWN_OR_MISSING_KEYS:{sorted(set(spec.keys()) ^ expected_top)}"
    if spec.get("spec_id") != UNIFIED_ACL_SPEC_V1["spec_id"]:
        return False, "HOLD_ACL_SPEC_ID_MISMATCH"
    if _norm_win(str(spec.get("expected_governed_root", ""))) != _norm_win(_SOVEREIGN_GOVERNED_ROOT):
        return False, "HOLD_ACL_SPEC_ROOT_SUBSTITUTION"
    if spec.get("inheritance") != UNIFIED_ACL_SPEC_V1["inheritance"]:
        return False, "HOLD_ACL_SPEC_INHERITANCE_MISMATCH"

    paths = spec.get("paths")
    if not isinstance(paths, dict):
        return False, "HOLD_ACL_SPEC_PATHS_NOT_DICT"
    expected_paths = set(UNIFIED_ACL_SPEC_V1["paths"].keys())
    for k in paths.keys():
        ks = str(k)
        if ".." in ks or ks.startswith("\\\\") or ":" in ks or ks.startswith("/"):
            return False, f"HOLD_ACL_SPEC_INJECTED_PATH:{ks}"
    if set(paths.keys()) != expected_paths:
        return False, f"HOLD_ACL_SPEC_PATHS_MISMATCH:{sorted(set(paths.keys()) ^ expected_paths)}"

    expected_rule_keys = {"writer_grant", "writer_deny", "requester_grant", "requester_deny"}
    for pkey, ref_rule in UNIFIED_ACL_SPEC_V1["paths"].items():
        rule = paths.get(pkey)
        if not isinstance(rule, dict):
            return False, f"HOLD_ACL_SPEC_RULE_NOT_DICT:{pkey}"
        if set(rule.keys()) != expected_rule_keys:
            return False, f"HOLD_ACL_SPEC_RULE_KEYS_MISMATCH:{pkey}"
        for rk in expected_rule_keys:
            if rule.get(rk) != ref_rule[rk]:
                return False, f"HOLD_ACL_SPEC_RULE_SUBSTITUTION:{pkey}.{rk}"
    return True, "ACL_SPEC_INTEGRITY_VERIFIED"
