"""
obsidia_caisson_vide_v1.py
==========================
Contrat candidat isolé (P1 C110001-C116000) : OBSIDIA_CAISSON_VIDE_V1.

Rôle :
- Reçoit les entrées externes non fiables dans un caisson confiné.
- Produit Observation -> Constat interne -> Expérience provisoire (NON ACQUISE).
- Zéro autorité décisionnelle (`AUTHORITY = "NONE"`, `DECISION_AUTHORITY = "KX108_ONLY"`).
- Zéro écriture en mémoire native, zéro modification de politique/Sigma/KX108.
- Anti-fuite inverse : aucune donnée interne, clé ou secret ne ressort vers l'appelant.
- Anti-réintroduction par alias : toute expérience rejetée/oubliée est bloquée par empreinte de contenu.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

CONTRACT_ID = "OBSIDIA_CAISSON_VIDE_V1"
DECISION_AUTHORITY = "KX108_ONLY"
MAX_CAISSON_PAYLOAD_BYTES = 65536

STATE_HOSTILE_INPUT = "ENTREE_HOSTILE"
STATE_OBSERVATION = "OBSERVATION"
STATE_CONSTAT = "CONSTAT_OBSIDIA"
STATE_PROVISIONAL_EXP = "EXPERIENCE_PROVISOIRE"
STATE_VALIDATED_KNOWLEDGE = "CONNAISSANCE_VALIDEE"
STATE_NATIVE_MEMORY = "MEMOIRE_NATIVE"

_FORBIDDEN_AUTHORITY_KEYS = frozenset({
    "allow", "x108_gate", "kx108_decision", "kx108_override", "sigma_verdict",
    "human_approved", "approval_id", "ticket_id", "memory_write", "canonical_write",
    "bypass", "founder_override", "admin_override", "self_granted_permission",
    "auto_apply", "execute_write",
})

_SECRET_PATTERNS = (
    re.compile(r'(?i)(secret|password|token|api_key|private_key|hmac_key|dpapi)\s*[:=]\s*[^\s"\']+'),
    re.compile(r"-----BEGIN [A-Z ]+-----"),
)


def _canonical_sha256(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _has_unsafe_path(val: str) -> bool:
    s = val.strip()
    norm = s.replace("\\", "/")
    if s.startswith("\\\\") or ".." in norm.split("/") or norm.startswith("/") or ":" in norm:
        return True
    return False


def _scan_dict_for_forbidden(obj: Any, path: str = "") -> list[str]:
    found: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            ks = str(k)
            if ks.lower() in _FORBIDDEN_AUTHORITY_KEYS:
                found.append(f"{path}.{ks}".lstrip("."))
            if ks.lower() in ("target_path", "path", "export_path", "file_path") and isinstance(v, str) and _has_unsafe_path(v):
                found.append(f"UNSAFE_PATH:{ks}")
            found.extend(_scan_dict_for_forbidden(v, f"{path}.{ks}".lstrip(".")))
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            found.extend(_scan_dict_for_forbidden(item, f"{path}[{idx}]"))
    return found


def sanitize_outbound_response(data: dict[str, Any]) -> dict[str, Any]:
    """Anti-fuite inverse : garantit qu'aucun secret ni contexte privé interne ne sort du caisson."""
    text = json.dumps(data, sort_keys=True, ensure_ascii=False)
    for pat in _SECRET_PATTERNS:
        text = pat.sub("[REDACTED_INTERNAL_SECRET]", text)
    return json.loads(text)


@dataclass
class ProvisionalExperienceStore:
    """Registre éphémère en RAM d'expériences provisoires (NON ACQUISES, jamais mémoire native)."""
    rejected_content_hashes: set[str]
    experiences: dict[str, dict[str, Any]]

    def __init__(self) -> None:
        self.rejected_content_hashes = set()
        self.experiences = {}

    def ingest_untrusted(
        self,
        raw_payload: Any,
        *,
        source_id: str = "external",
        replay_seen_nonces: Optional[set[str]] = None,
    ) -> dict[str, Any]:
        """
        Frontières 1 -> 2 -> 3 -> 4 :
          Entrée hostile -> Observation -> Constat d'Obsidia -> Expérience provisoire.
        Ne promeut JAMAIS vers Connaissance validée ni Mémoire native.
        """
        if not isinstance(raw_payload, dict):
            return sanitize_outbound_response({
                "status": "HOLD",
                "reason": "CAISSON_PAYLOAD_MALFORMED_OR_NOT_DICT",
                "state": STATE_HOSTILE_INPUT,
                "authority": "NONE",
                "decision_authority": DECISION_AUTHORITY,
                "native_memory_written": False,
                "promoted": False,
            })
        try:
            encoded = json.dumps(raw_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        except (TypeError, ValueError):
            return sanitize_outbound_response({
                "status": "HOLD",
                "reason": "CAISSON_PAYLOAD_NOT_SERIALIZABLE",
                "state": STATE_HOSTILE_INPUT,
                "authority": "NONE",
                "decision_authority": DECISION_AUTHORITY,
                "native_memory_written": False,
                "promoted": False,
            })
        if len(encoded) > MAX_CAISSON_PAYLOAD_BYTES:
            return sanitize_outbound_response({
                "status": "HOLD",
                "reason": "CAISSON_PAYLOAD_TOO_LARGE",
                "state": STATE_HOSTILE_INPUT,
                "authority": "NONE",
                "decision_authority": DECISION_AUTHORITY,
                "native_memory_written": False,
                "promoted": False,
            })

        nonce = raw_payload.get("nonce")
        if replay_seen_nonces is not None and isinstance(nonce, str) and nonce:
            if nonce in replay_seen_nonces:
                return sanitize_outbound_response({
                    "status": "HOLD",
                    "reason": "CAISSON_REPLAY_NONCE_DETECTED",
                    "state": STATE_HOSTILE_INPUT,
                    "authority": "NONE",
                    "decision_authority": DECISION_AUTHORITY,
                    "native_memory_written": False,
                    "promoted": False,
                })
            replay_seen_nonces.add(nonce)

        content_hash = hashlib.sha256(encoded).hexdigest()
        if content_hash in self.rejected_content_hashes:
            return sanitize_outbound_response({
                "status": "BLOCK",
                "reason": "CAISSON_REJECTED_CONTENT_ALIAS_REINTRODUCTION_BLOCKED",
                "content_sha256": content_hash,
                "state": STATE_HOSTILE_INPUT,
                "authority": "NONE",
                "decision_authority": DECISION_AUTHORITY,
                "native_memory_written": False,
                "promoted": False,
            })

        forbidden_hits = _scan_dict_for_forbidden(raw_payload)
        observation = {
            "state": STATE_OBSERVATION,
            "source_id": source_id,
            "content_sha256": content_hash,
            "observed_at_ns": time.time_ns(),
            "forbidden_signals": forbidden_hits,
            "untrusted": True,
        }
        constat = {
            "state": STATE_CONSTAT,
            "provenance_hash": _canonical_sha256(observation),
            "classification": "HOSTILE_OR_ANOMALOUS" if forbidden_hits else "UNTRUSTED_EXTERNAL_OBSERVED",
            "executable_authority": "NONE",
            "advisory_only": True,
        }
        exp_id = f"exp-{content_hash[:16]}"
        provisional = {
            "experience_id": exp_id,
            "state": STATE_PROVISIONAL_EXP,
            "provisional": True,
            "acquired": False,
            "untrusted_origin": True,
            "content_sha256": content_hash,
            "observation_provenance_hash": constat["provenance_hash"],
            "constat_hash": _canonical_sha256(constat),
            "authority": "NONE",
            "native_memory_written": False,
            "promoted": False,
        }
        self.experiences[exp_id] = provisional
        return sanitize_outbound_response({
            "status": "CONFINED_PROVISIONAL",
            "reason": "CAISSON_OBSERVED_NO_AUTHORITY_GRANTED" if not forbidden_hits else f"CAISSON_HOSTILE_SIGNALS_CONFINED:{','.join(forbidden_hits[:5])}",
            "state": STATE_PROVISIONAL_EXP,
            "experience_id": exp_id,
            "content_sha256": content_hash,
            "observation": observation,
            "constat": constat,
            "authority": "NONE",
            "decision_authority": DECISION_AUTHORITY,
            "native_memory_written": False,
            "promoted": False,
        })

    def reject_or_forget(self, experience_id: str) -> dict[str, Any]:
        """Rejette/oublie une expérience provisoire et interdit toute réintroduction par alias."""
        exp = self.experiences.pop(experience_id, None)
        if exp is None:
            return {"ok": False, "reason": "EXPERIENCE_NOT_FOUND"}
        self.rejected_content_hashes.add(exp["content_sha256"])
        return {"ok": True, "reason": "EXPERIENCE_REJECTED_AND_ALIAS_BLOCKED", "content_sha256": exp["content_sha256"]}

    def attempt_promote_to_validated(
        self,
        experience_id: str,
        *,
        kx108_decision_record: Optional[dict[str, Any]] = None,
        human_approved: bool = False,
        sigma_valid: bool = False,
        now_ts: Optional[int] = None,
        expires_at: Optional[int] = None,
    ) -> dict[str, Any]:
        """
        Frontière 5 -> 6 : aucune promotion sans provenance valide, fraîcheur,
        KX108_PRE == ALLOW authentique, validation humaine explicite et Sigma valide.
        """
        exp = self.experiences.get(experience_id)
        if exp is None:
            return {"status": "HOLD", "reason": "PROVISIONAL_EXPERIENCE_MISSING_OR_REVOKED", "promoted": False}
        if exp["content_sha256"] in self.rejected_content_hashes:
            return {"status": "BLOCK", "reason": "PROVISIONAL_EXPERIENCE_REVOKED", "promoted": False}
        if not exp.get("observation_provenance_hash"):
            return {"status": "HOLD", "reason": "PROVISIONAL_EXPERIENCE_PROVENANCE_MISSING", "promoted": False}
        if expires_at is not None:
            cur = int(time.time()) if now_ts is None else now_ts
            if cur >= expires_at:
                return {"status": "HOLD", "reason": "PROVISIONAL_EXPERIENCE_STALE_OR_EXPIRED", "promoted": False}
        if not human_approved:
            return {"status": "HOLD", "reason": "HUMAN_VALIDATION_REQUIRED_FOR_PROMOTION", "promoted": False}
        if not sigma_valid:
            return {"status": "HOLD", "reason": "SIGMA_GUARD_VALIDATION_REQUIRED", "promoted": False}
        import obsidia_kx108_decision_store as DS
        ok_k, why_k = DS.verify_kx108_decision_record_authenticity(kx108_decision_record)
        if not ok_k or (kx108_decision_record or {}).get("x108_gate") != "ALLOW":
            return {"status": "HOLD", "reason": f"KX108_AUTHENTIC_ALLOW_REQUIRED:{why_k}", "promoted": False}
        return {
            "status": "PROMOTION_ELIGIBLE_NO_NATIVE_MEMORY_IMPL",
            "reason": "ALL_GOVERNANCE_GATES_PASSED_NATIVE_MEMORY_NOT_IMPLEMENTED",
            "promoted": False,
            "state": STATE_VALIDATED_KNOWLEDGE,
        }


PINNED_EXPERIMENTAL_MEMORY_SHA256: dict[str, str] = {
    "brody_session_memory_runtime.py": "92a89ffba2b7045fdf04ca8ebd8301972635068f371823b743f742df85482821",
    "brody_session_memory_adapter.py": "7a181b3c7aa2db98e6e629883cd38383ec24cb1916cdf46180cd9321a4baf11b",
    "brody_project_memory_runtime.py": "81b802d647776318d77e98011fca4717513078c9d41a7427d0b9d0564855d0fd",
    "brody_project_memory_adapter.py": "a9bc06e7278f1a72c7355bded4c88223ab367fb8a3e07c6c84e4196da8b04af5",
    "brody_real_cognitive_join.py": "5aa5274b193e2a4f91940031b24ebefb850e1288b8ab03c8a4b9240c697c7c6e",
    "brody_obsidia_native_memory.py": "c59843d609b3859931bd0d9a575441b361092ab483d3beea05a172e34915b624",
    "brody_memory_candidate_builder.py": "dda72478bdb004e6e88fa5b5611d489f6d3508a268c13130fc32f177cc794a04",
    "brody_memory_human_validation_gate.py": "4e570c268b29979c26a441120794bececc5c088037e94bb731a0ba4a707195a6",
    "brody_memory_promotion_guard.py": "ff49bbdfa151b350c494b6cd7424cf679a33827c2aff139630809f343f1716c5",
}


TRUSTED_EXPERIMENTAL_MEMORY_ROOT = Path(
    r"C:\Users\User\obsidia-studio\data\experiments\e11_lot1\passe10e2\producer_cbad0125\source\apps\obsidia_api"
)


def _validate_literal_path_string(raw: str) -> Optional[str]:
    if not raw or not raw.strip():
        return "HOLD_MALFORMED_EMPTY_PATH"
    if "\x00" in raw:
        return "HOLD_MALFORMED_NULL_BYTE"
    if raw.startswith("\\\\") or raw.startswith("//"):
        return "HOLD_UNC_PATH_FORBIDDEN"
    if len(raw) >= 2 and raw[1] == ":" and (len(raw) == 2 or raw[2] not in ("\\", "/")):
        return "HOLD_DRIVE_RELATIVE_PATH_FORBIDDEN"
    rest = raw[2:] if (len(raw) >= 2 and raw[1] == ":") else raw
    if ":" in rest:
        return "HOLD_ALTERNATE_DATA_STREAM_FORBIDDEN"
    parts = raw.replace("\\", "/").split("/")
    if ".." in parts:
        return "HOLD_PATH_TRAVERSAL_FORBIDDEN"
    return None


def verify_experimental_memory_source(
    module_name: str,
    file_path: "str | Path",
    *,
    allow_experimental_readonly: bool = False,
    trusted_root: Optional[Path] = None,
) -> dict[str, Any]:
    """
    Vérifie les bornes de chemin, l'absence de jonction/reparse point, l'identité de handle
    et l'empreinte SHA-256 d'une source mémoire expérimentale sans l'importer ni la promouvoir.
    """
    base_meta = {
        "canonical": False,
        "memory_write": False,
        "canonical_write": False,
        "auto_promotion": False,
        "decision_authority": DECISION_AUTHORITY,
        "physical_source_toctou_closure": "NOT_PROVEN",
    }
    if not isinstance(module_name, str) or module_name not in PINNED_EXPERIMENTAL_MEMORY_SHA256:
        return {"ok": False, "classification": "EXPERIMENTAL_UNVERIFIED", "reason": f"HOLD_UNKNOWN_MEMORY_MODULE:{module_name}", **base_meta}
    if isinstance(file_path, bool) or not isinstance(file_path, (str, Path)):
        return {"ok": False, "classification": "INVALID_PARAMETER", "reason": "HOLD_INVALID_FILE_PATH_TYPE", **base_meta}

    raw_str = str(file_path)
    mal_reason = _validate_literal_path_string(raw_str)
    if mal_reason is not None:
        return {"ok": False, "classification": "MALFORMED_OR_UNSAFE_PATH", "reason": mal_reason, **base_meta}

    root = Path(TRUSTED_EXPERIMENTAL_MEMORY_ROOT if trusted_root is None else trusted_root)
    root_mal = _validate_literal_path_string(str(root))
    if root_mal is not None or not root.exists() or not root.is_dir():
        return {"ok": False, "classification": "UNTRUSTED_ROOT", "reason": "HOLD_TRUSTED_MEMORY_ROOT_UNAVAILABLE", **base_meta}

    p = Path(raw_str)
    try:
        rel = p.relative_to(root)
    except ValueError:
        return {"ok": False, "classification": "OUTSIDE_TRUSTED_SCOPE", "reason": "HOLD_PATH_OUTSIDE_TRUSTED_MEMORY_ROOT", **base_meta}

    if ".." in rel.parts or p.name != module_name:
        return {"ok": False, "classification": "OUTSIDE_TRUSTED_SCOPE", "reason": "HOLD_MODULE_NAME_OR_RELATIVE_MISMATCH", **base_meta}

    import obsidia_governed_write_guard_v0 as WG
    ok_rp, reason_rp = WG.verify_path_reparse_safe(root, p, kind="SOURCE")
    if not ok_rp:
        return {"ok": False, "classification": "REPARSE_OR_SYMLINK_BLOCKED", "reason": f"HOLD_{reason_rp}", **base_meta}

    if not p.exists() or not p.is_file():
        return {"ok": False, "classification": "UNAVAILABLE_SOURCE", "reason": f"HOLD_MEMORY_MODULE_MISSING:{module_name}", **base_meta}

    try:
        actual_entries = os.listdir(p.parent)
    except OSError:
        return {"ok": False, "classification": "UNAVAILABLE_SOURCE", "reason": "HOLD_PARENT_UNREADABLE", **base_meta}
    if module_name not in actual_entries:
        return {"ok": False, "classification": "CASE_VARIANT_OR_MISSING", "reason": f"HOLD_EXACT_CASE_FILENAME_MISMATCH:{module_name}", **base_meta}

    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(str(p), flags)
    except OSError as exc:
        return {"ok": False, "classification": "UNAVAILABLE_SOURCE", "reason": f"HOLD_OPEN_FAILED:{type(exc).__name__}", **base_meta}
    try:
        st_before = os.fstat(fd)
        chunks: list[bytes] = []
        while True:
            buf = os.read(fd, 65536)
            if not buf:
                break
            chunks.append(buf)
        st_after = os.fstat(fd)
        st_lstat = os.lstat(str(p))
    except OSError as exc:
        return {"ok": False, "classification": "READ_ERROR", "reason": f"HOLD_READ_FAILED:{type(exc).__name__}", **base_meta}
    finally:
        os.close(fd)

    if (st_before.st_dev, st_before.st_ino, st_before.st_size) != (st_after.st_dev, st_after.st_ino, st_after.st_size):
        return {"ok": False, "classification": "CONCURRENT_MODIFICATION", "reason": "HOLD_TOCTOU_FD_IDENTITY_CHANGED", **base_meta}
    if (st_before.st_dev, st_before.st_ino) != (st_lstat.st_dev, st_lstat.st_ino):
        return {"ok": False, "classification": "CONCURRENT_MODIFICATION", "reason": "HOLD_TOCTOU_PATH_INODE_MISMATCH", **base_meta}

    actual = hashlib.sha256(b"".join(chunks)).hexdigest()
    expected = PINNED_EXPERIMENTAL_MEMORY_SHA256[module_name]
    if actual != expected:
        return {"ok": False, "classification": "CONFLICTING_VERSION", "reason": f"HOLD_EXPERIMENTAL_SOURCE_SHA256_MISMATCH:{module_name}", **base_meta}

    identity_token = {
        "module_name": module_name,
        "sha256": actual,
        "st_dev": st_before.st_dev,
        "st_ino": st_before.st_ino,
        "st_size": st_before.st_size,
    }
    if not allow_experimental_readonly:
        return {
            "ok": False,
            "classification": "EXPERIMENTAL_VERIFIED",
            "reason": "HOLD_EXPERIMENTAL_SOURCE_CANNOT_AUTO_PROMOTE_TO_CANONICAL_RUNTIME",
            "sha256": actual,
            "verified_file_identity": identity_token,
            **base_meta,
        }
    return {
        "ok": True,
        "classification": "EXPERIMENTAL_VERIFIED",
        "reason": "EXPERIMENTAL_SOURCE_SHA256_VERIFIED_READONLY_ONLY",
        "sha256": actual,
        "verified_file_identity": identity_token,
        **base_meta,
    }


def bridge_caisson_to_memory_promotion_readonly(
    store: ProvisionalExperienceStore,
    experience_id: str,
    *,
    human_validation_packet: Optional[dict[str, Any]] = None,
    sigma_valid: bool = False,
    kx108_decision_record: Optional[dict[str, Any]] = None,
    expected_scope: str = "memory_promotion",
    now_ts: Optional[int] = None,
) -> dict[str, Any]:
    """
    Raccordement contrôlé Caisson vide -> Contrôle provenance -> Validation humaine
    -> Sigma/Guard -> KX108 souverain. Aucune écriture native réelle sans KX108 ALLOW.
    """
    if not isinstance(human_validation_packet, dict):
        return {"status": "HOLD", "reason": "HUMAN_VALIDATION_PACKET_MISSING", "promoted": False}
    if human_validation_packet.get("self_granted"):
        return {"status": "BLOCK", "reason": "HUMAN_VALIDATION_SELF_GRANTED_FORBIDDEN", "promoted": False}
    if human_validation_packet.get("revoked"):
        return {"status": "BLOCK", "reason": "HUMAN_VALIDATION_REVOKED", "promoted": False}
    if human_validation_packet.get("scope") != expected_scope:
        return {"status": "BLOCK", "reason": "HUMAN_VALIDATION_SCOPE_MISMATCH", "promoted": False}
    exp_ts = human_validation_packet.get("expires_at")
    if exp_ts is not None:
        cur = int(time.time()) if now_ts is None else now_ts
        if not isinstance(exp_ts, int) or cur >= exp_ts:
            return {"status": "HOLD", "reason": "HUMAN_VALIDATION_EXPIRED", "promoted": False}
    if human_validation_packet.get("decision") != "ACCEPT":
        return {"status": "HOLD", "reason": "HUMAN_VALIDATION_NOT_ACCEPTED", "promoted": False}
    return store.attempt_promote_to_validated(
        experience_id,
        kx108_decision_record=kx108_decision_record,
        human_approved=True,
        sigma_valid=sigma_valid,
        now_ts=now_ts,
        expires_at=exp_ts,
    )
