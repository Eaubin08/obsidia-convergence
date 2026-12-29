"""Unified, non-sovereign administration surface for P1.

Read/review/preparation functions are usable. G4Q registry operations are
available only against the explicit C655 laboratory registry and signed lab
proofs. This CLI never writes RULE_CONTRACT_REGISTRY, creates
Windows accounts/services/ACLs, starts IPC, invokes the governed writer, or
emits a KX108 decision.
"""
from __future__ import annotations

import argparse
import base64
from dataclasses import asdict, is_dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.util
import inspect
import json
import os
from pathlib import Path
import secrets
import sqlite3
import sys
from typing import Any
from urllib.parse import quote


RUNTIME_ROOT = Path(__file__).resolve().parents[1]
if str(RUNTIME_ROOT) not in sys.path:
    sys.path.insert(0, str(RUNTIME_ROOT))
DOWNLOADS = Path.home() / "Downloads"
G4Q_C655_SRC = DOWNLOADS / "P1_C655001_C665000_G4Q_SOVEREIGN_PROMOTION_GATES" / "src"
G4Q_C675_SRC = DOWNLOADS / "P1_C665001_C675000_G4Q_EXTERNAL_STATE_ANCHOR" / "src"
G4Q_C875_SRC = DOWNLOADS / "P1_C865001_C875000_G4Q_PERSISTENT_TRUST_CANDIDATE" / "reference" / "C715000" / "src"
G4Q_LAB_ROOT = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))) / "Obsidia" / "g4q_lab"
P1_EXECUTION_ROOT = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))) / "Obsidia" / "p1_native_pre" / "2cc400452cc04eb1b183cef2f50e9f9f"
P1_APPROVAL_ID = "appr-build-ee7baeafe487407c9e86a667e8eb4198"
P1_PRE_DECISION_ID = "kxpre-37ca3e8f8137f0d0ce3508f8f420c361"
PHYSICAL_WITNESS_CLAIM = {
    "physical_lab_witness": "PASS",
    "remote_witness_consistent": True,
    "witness_chain_valid": True,
    "receipt_sha256": "2dc7b3e7eb15f4f9e3bdbcc24e05575ae3f45cc015eba79eae6d84c76a4f2a9c",
    "lan_listener": "STOPPED",
    "temporary_firewall_rule": "ABSENT",
    "provenance": "USER_SUPPLIED_CORRECTION_2026-12-02",
    "evidence_class": "USER_SUPPLIED_DECLARATION_NOT_REVALIDATED_IN_THIS_TURN",
    "sovereign_authority": False,
}


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False, default=str).encode("utf-8")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _load_json(path: str | Path) -> dict[str, Any]:
    value = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(value, dict):
        raise ValueError("JSON_OBJECT_REQUIRED")
    return value


def _load_json_list(path: str | Path) -> list[Any]:
    value = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(value, list):
        raise ValueError("JSON_LIST_REQUIRED")
    return value


def _source_record(path: Path, symbols: tuple[str, ...] = ()) -> dict[str, Any]:
    if not path.is_file():
        return {"path": str(path), "status": "MISSING", "sha256": None}
    data = path.read_bytes()
    text = data.decode("utf-8", errors="replace")
    return {"path": str(path), "status": "SOURCE_BYTES_OBSERVED", "sha256": _sha(data),
            "symbols_present": {symbol: symbol in text for symbol in symbols}}


def _write_candidate_json(path: str | Path, value: dict[str, Any]) -> Path:
    target = Path(path).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    target.write_text(payload, encoding="utf-8")
    return target


def _write_new_candidate_json(path: str | Path, value: dict[str, Any]) -> Path:
    """Create a new candidate artifact and refuse to overwrite any evidence."""
    target = Path(path).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    with target.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(payload)
    return target


def status_snapshot() -> dict[str, Any]:
    from sigma.contracts import RULE_CONTRACT_REGISTRY
    tooling = sorted(k for k in RULE_CONTRACT_REGISTRY if "TOOLING_BUILD" in k.upper())
    return {
        "schema": "P1_ADMIN_STATUS_V1",
        "physical_witness": dict(PHYSICAL_WITNESS_CLAIM),
        "governance": {
            "active_tooling_build_registry_rules": tooling,
            "sigma_registry_mutated": False,
            "kx108_authority": "UNCHANGED",
            "founder_approval_synthesized": False,
            "governed_writer_invoked": False,
            "sovereign_allow": False,
            "freeze": "HOLD",
            "release": "HOLD",
        },
        "available_commands": [
            "status", "founder review|genesis|prepare|g4p-prepare|g4p-verify|g4q-prepare|g4q-verify|g4q-policy-prepare|g4q-policy-import|g4q-policy-verify-candidate|g4q-challenge-prepare|g4q-admit",
            "trust review|inspect|prepare|validate|lab-init|lab-prepare|register|read|suspend|revoke|verify",
            "verifier review|prepare|measurement-challenge|measurement-review|register|suspend|revoke",
            "sigma review|prepare|qualification-dossiers|collect|validate|register|revoke",
            "pre status|submit", "contextual-rule declare|consume|lifecycle",
            "constitution evaluate --operation <native-operation> --request <json> --output <new-json>",
            "writer preflight|isolation-candidate|account-plan|deploy-plan|ipc-plan|acl-verify|restore-plan",
            "build review", "pre status", "post status", "create prepare|review",
        ],
    }


def founder_review(g4p_dir: str | Path | None = None,
                   reconciliation_dir: str | Path | None = None) -> dict[str, Any]:
    g4p = Path(g4p_dir) if g4p_dir else DOWNLOADS / "G4Q_Q3_RECOVERED_G4P_PUBLIC"
    recon = Path(reconciliation_dir) if reconciliation_dir else DOWNLOADS / "G4Q_Q_P1_FOUNDER_TRUST_RECONCILIATION"
    response = _load_json(g4p / "OBSIDURE_G4P_FOUNDER_CHALLENGE_RESPONSE.json")
    possession = _load_json(g4p / "OBSIDURE_G4P_FOUNDER_POSSESSION_RECEIPT.json")
    state = _load_json(recon / "G4Q_Q_RECONCILIATION.json")
    cert_b64 = response.get("public_certificate_der_base64")
    cert_der = base64.b64decode(cert_b64, validate=True) if isinstance(cert_b64, str) else b""
    cert_observation = _sha(cert_der) if cert_der else None
    expected_cert = response.get("public_certificate_sha256") or response.get("founder_certificate_sha256")
    spki_observation = None
    if cert_der:
        try:
            from cryptography import x509
            from cryptography.hazmat.primitives import serialization
            cert_obj = x509.load_der_x509_certificate(cert_der)
            spki = cert_obj.public_key().public_bytes(serialization.Encoding.DER,
                                                       serialization.PublicFormat.SubjectPublicKeyInfo)
            spki_observation = _sha(spki)
        except Exception:
            pass
    return {
        "schema": "P1_FOUNDER_REVIEW_V1",
        "evidence_class": "HISTORICAL_OBSERVATION",
        "founder_id": response.get("founder_admin_id"),
        "existing_key_certificate_sha256": expected_cert,
        "certificate_file_sha256_observed_now": cert_observation,
        "certificate_hash_matches_now": bool(cert_observation and expected_cert and cert_observation == expected_cert),
        "public_key_spki_sha256_observed_now": spki_observation,
        "historical_possession_signature_present": bool(response.get("signature_base64") and possession.get("signature_base64")),
        "historical_possession_scope": "HISTORICAL_CHALLENGE_ONLY",
        "founder_approved": response.get("founder_approved") is True,
        "human_identity_authenticated": state.get("g4qm", {}).get("founder_human_identity_authenticated") is True,
        "identity_to_key_attestation": state.get("founder_key_binding", "MISSING_IDP_SIGNED_ASSERTION"),
        "trust_anchor_registered_historical_claim": state.get("trust_anchor_registered") is True,
        "trust_anchor_current_state": "NOT_REVALIDATED",
        "revocation_current_trusted": False,
        "decision_authority": "KX108_ONLY",
        "status": "HOLD",
        "sovereign_authority": False,
    }


def genesis_review() -> dict[str, Any]:
    bootstrap = DOWNLOADS / "P1_C645001_C655000_G4Q_AUTHORITY_BOOTSTRAP"
    external = DOWNLOADS / "P1_C665001_C675000_G4Q_EXTERNAL_STATE_ANCHOR"
    contract = _load_json(external / "G4Q_INITIAL_AUTHORITY_CONTRACT.json")
    policy = _load_json(bootstrap / "G4Q_BOOTSTRAP_POLICY_CANDIDATE.json")
    native_gap = _load_json(bootstrap / "MISSING_NATIVE_AUTHORITY_CONTRACT.json")
    binding = _load_json(external / "FOUNDER_KEY_BINDING_CONTRACT.json")
    g4p_response = _load_json(DOWNLOADS / "G4Q_Q3_RECOVERED_G4P_PUBLIC" / "OBSIDURE_G4P_FOUNDER_CHALLENGE_RESPONSE.json")
    founder = founder_review()
    return {
        "schema": "P1_G4Q_GENESIS_REVIEW_V1",
        "evidence_class": "HISTORICAL_CONTRACTS_PLUS_CURRENT_PUBLIC_KEY_RECOMPUTATION",
        "initial_authority_contract": contract,
        "bootstrap_policy_candidate": policy,
        "missing_native_authority_contract": native_gap,
        "founder_binding_contract": binding,
        "genesis_candidate_states": {
            "declaration": "PREPARATION_AVAILABLE_UNSIGNED; founder prepare writes a candidate artifact",
            "identity_verified": founder.get("human_identity_authenticated") is True,
            "key_possession_verified": False,
            "key_possession_evidence_present": founder.get("historical_possession_signature_present") is True,
            "key_possession_evidence_scope": "HISTORICAL_CHALLENGE_ONLY",
            "identity_key_binding": "VERIFIED" if founder.get("identity_to_key_attestation") not in {
                "MISSING_IDP_SIGNED_ASSERTION", None, ""
            } else "MISSING_OR_UNVERIFIED",
            "mandate": "CANDIDATE_NOT_REGISTERED",
            "mandate_registered": False,
            "mandate_active": False,
            "blocking_reason": "POLICY_RECOGNIZED_IDENTITY_BINDING_AND_NATIVE_G4Q_REGISTRAR_MISSING",
            "founder_approval_synthesized": False,
            "sovereign_activation": False,
        },
        "founder_existing_key": {
            "founder_id": g4p_response.get("founder_admin_id"),
            "certificate_der_sha256_recomputed": founder.get("certificate_file_sha256_observed_now"),
            "certificate_matches_contract": founder.get("certificate_hash_matches_now"),
            "spki_sha256_recomputed": founder.get("public_key_spki_sha256_observed_now"),
        },
        "recognized_issuer_count_in_candidate_contract": len(contract.get("issuer_registry", {}).get("recognized_issuers", [])),
        "genesis_cycle": {
            "establishment_authority": "FOUNDER_CONSTITUENT_DECLARATION_CANDIDATE; authority is not active until a ratified constitution and required registration",
            "policy_owner": "MUST_BE_CONSTITUTED_BY_THE_INTERNAL_CONSTITUENT_ACT; candidate only",
            "identity_issuer": "MUST_ALREADY_BE_POLICY_RECOGNIZED_FOR_IDENTITY_KEY_BINDING_ONLY",
            "registrar": "MISSING_NATIVE_SOVEREIGN_WRITE_ENDPOINT; C655 IS LAB ONLY",
            "first_anchor": "NO_SELF_ENROLLMENT; requires explicit establishment decision and independent evidence",
            "assessment": "GENESIS_NOT_COMPLETE_IN_HISTORICAL_CONTRACTS",
            "requirement_reconciliation": {
                "old_wording": "identify an independently recognized establishment authority",
                "candidate_wording": "record the founder's explicit constituent declaration as the proposed origin of internal authority; independently recognize an external issuer only for civil identity-to-key claims",
                "identity_issuer_requirement_retained": True,
                "key_possession_requirement_retained": True,
                "fresh_revocation_requirement_retained": True,
                "authority_registration_requirement_retained": True,
                "founder_execution_authority": False,
                "kx108_final_admissibility_unchanged": True,
                "candidate_only": True,
            },
            "functional_authorities": {
                "constituent_declaration": "FOUNDER",
                "civil_identity_certification": "EXTERNAL_CERTIFIER_WITHIN_ITS_SCOPE",
                "cryptographic_possession": "G4P_EXISTING_KEY_CHALLENGE",
                "identity_key_binding": "VERIFIABLE_ATTESTATION_FROM_POLICY_RECOGNIZED_ISSUER",
                "mandate_constitution": "FOUNDER_CONSTITUENT_AUTHORITY_CANDIDATE",
                "mandate_registration": "AUTHORIZED_REGISTRAR; NATIVE_ENDPOINT_MISSING",
                "proof_verification": "DESIGNATED_COMPETENT_VERIFIER",
                "qualification": "DESIGNATED_NATIVE_COMPONENTS",
                "execution_admissibility": "KX108_EXCLUSIVE",
            },
            "adapter_only_requirements": [
                "local registry path and private receipt signer config are implementation parameters, not Genesis authority",
                "C655 lab-only key map is test context and cannot satisfy policy issuer recognition",
                "CLI-held configuration never establishes policy owner, issuer, or registrar authority",
            ],
        },
        "identity_attestation_expected": {
            "native_types": binding.get("native_g4q_contract"),
            "required_scopes": binding.get("required_g4q_scopes"),
            "must_bind": ["FOUNDER-ETIENNE", "G4P certificate DER SHA-256", "G4P SPKI SHA-256", "challenge_nonce", "audience", "issued_utc", "expires_utc"],
            "must_include": "issuer signature plus fresh signed revocation snapshot from a policy-recognized issuer",
            "issuer_already_named_by_policy": False,
            "la_poste_attestation_assumed": False,
        },
        "lab_registrar_interface": {
            "schema": "OBSIDIA_G4Q_LAB_REGISTRAR_CONFIG_V1",
            "required_config_fields": [
                "lab_only=true", "identity_issuer_id", "identity_issuer_public_key_path",
                "admin_id", "admin_public_key_path", "receipt_private_key_path",
                "c675_anchor_signer_id", "c675_anchor_private_key_path", "registry_id",
            ],
            "registry_path_root": str(G4Q_LAB_ROOT),
            "operations": ["lab-init", "lab-prepare", "register", "read", "verify", "suspend", "revoke"],
            "writes": "C655/C675 laboratory SQLite only; signed proofs validated by historical C655; C675 receipt is same-host logical separation",
            "suspension": "signed candidate overlay; C655 and C875 do not consume it; revocation is the native C655 terminal state",
            "c875": "consumer only; its own TLS CA/CRL/peer evidence is not configured in this founder Genesis path",
            "no_private_key_files_in_historical_c645_scan": True,
            "sovereign_registry_endpoint": "ABSENT",
        },
        "minimum_external_act": [
            "A competent independent issuer must issue and sign the exact G4Q FounderKeyBinding and fresh RevocationSnapshot for the existing G4P certificate.",
            "A separately authorized policy owner must approve the issuer key, Genesis bootstrap policy, scope, and administrative quorum; no issuer is currently named.",
            "A separately authorized administrator must approve the exact enrollment request; the future native registrar must return a signed read-back receipt.",
        ],
        "sovereign_authority": False,
        "release": "HOLD",
    }


def _read_only_registry_snapshot(db_path: str | Path) -> dict[str, Any]:
    path = Path(db_path).resolve()
    if not path.is_file():
        return {"status": "REGISTRY_NOT_FOUND", "path": str(path), "read_only": True}
    uri = f"file:{quote(str(path).replace('\\', '/'))}?mode=ro"
    try:
        with sqlite3.connect(uri, uri=True, timeout=5) as con:
            con.row_factory = sqlite3.Row
            names = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            tables = sorted(names)
            meta = {}
            for table, columns in (("registry_meta", ("version", "state_sha256", "schema_name")),
                                   ("anchor_meta", ("schema_name",))):
                if table in names:
                    row = con.execute(f"SELECT * FROM {table} LIMIT 1").fetchone()
                    if row:
                        meta = {k: row[k] for k in columns if k in row.keys()}
                        break
            counts = {}
            for table in ("anchors", "events", "used_nonces", "anchor_receipts"):
                if table in names:
                    counts[table] = int(con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
    except sqlite3.Error as exc:
        return {"status": "REGISTRY_READ_FAILED", "reason": type(exc).__name__, "path": str(path), "read_only": True}
    return {"status": "STRUCTURE_OBSERVED_UNTRUSTED", "path": str(path), "tables": tables,
            "metadata": meta, "counts": counts, "anti_replay_table_present": "used_nonces" in names,
            "signature_trust": "NOT_VERIFIED_NO_POLICY_TRUST_ROOT", "read_only": True,
            "sovereign_registry": False}


def trust_review(*, db_path: str | Path | None = None,
                 compatibility_path: str | Path | None = None) -> dict[str, Any]:
    comp_path = Path(compatibility_path) if compatibility_path else (
        DOWNLOADS / "P1_C655001_C665000_G4Q_SOVEREIGN_PROMOTION_GATES" / "G4Q_NATIVE_COMPATIBILITY.json")
    compatibility = _load_json(comp_path) if comp_path.is_file() else {}
    snapshot = _read_only_registry_snapshot(db_path) if db_path else {
        "status": "NATIVE_REGISTRY_PATH_NOT_CONFIGURED", "read_only": True}
    c655_root, c675_root, c875_root = G4Q_C655_SRC, G4Q_C675_SRC, G4Q_C875_SRC
    return {
        "schema": "P1_TRUST_REVIEW_V1",
        "historical_compatibility_evidence_class": "HISTORICAL_CANDIDATE_ARTIFACT",
        "historical_compatibility": compatibility,
        "registry_snapshot_evidence_class": "CURRENT_LOCAL_STRUCTURE_ONLY_UNTRUSTED" if db_path else "NOT_CONFIGURED",
        "registry": snapshot,
        "historical_mechanisms": {
            "C655_registry": _source_record(c655_root / "g4q_lab_registry.py",
                ("prepare_enrollment", "validate_enrollment", "commit_enrollment", "read_anchor", "revoke_anchor", "verify_history")),
            "C675_external_anchor": _source_record(c675_root / "g4q_external_state_anchor.py",
                ("publish_anchor", "read_latest_anchor", "verify_anchor_chain")),
            "C875_persistent_trust": _source_record(c875_root / "persistent_g4q_trust.py",
                ("PersistentG4QTrustAdapter", "PersistentPeerTrustAdapter", "resolve")),
            "write_scope": "C655/C675 implementations are laboratory candidates; native sovereign registrar remains unavailable.",
        },
        "candidate_lifecycle": ["prepare", "validate", "register", "read", "verify", "suspend", "revoke"],
        "registration_backend": "C655_LAB_REGISTRY_AVAILABLE; SOVEREIGN_REGISTRY_UNAVAILABLE",
        "mutation_status": "LAB_ONLY_WITH_EXPLICIT_CONFIG_AND_NATIVE_C655_PROOF_VALIDATION",
        "policy_changed": False,
        "sovereign_anchor_auto_registered": False,
    }


def read_registered_anchor(db_path: str | Path, anchor_id: str) -> dict[str, Any]:
    snapshot = _read_only_registry_snapshot(db_path)
    if snapshot.get("status") != "STRUCTURE_OBSERVED_UNTRUSTED" or "anchors" not in snapshot.get("tables", []):
        return {"status": "HOLD", "reason": "C655_ANCHOR_TABLE_UNAVAILABLE", "read_only": True}
    uri = f"file:{quote(str(Path(db_path).resolve()).replace('\\', '/'))}?mode=ro"
    try:
        with sqlite3.connect(uri, uri=True, timeout=5) as con:
            con.row_factory = sqlite3.Row
            row = con.execute("SELECT * FROM anchors WHERE anchor_id=?", (anchor_id,)).fetchone()
            if not row:
                return {"status": "NOT_FOUND", "anchor_id": anchor_id, "read_only": True}
            value = dict(row)
            value["scopes"] = json.loads(value.pop("scopes_json"))
    except (sqlite3.Error, json.JSONDecodeError) as exc:
        return {"status": "HOLD", "reason": type(exc).__name__, "read_only": True}
    return {"status": value.get("status", "UNKNOWN"), "anchor": value,
            "signature_trust": "NOT_VERIFIED_NO_POLICY_TRUST_ROOT", "read_only": True,
            "sovereign_registration": False}


def read_registry_history(db_path: str | Path) -> dict[str, Any]:
    """Read event/nonce journal without writing or claiming trusted signatures."""
    snapshot = _read_only_registry_snapshot(db_path)
    if snapshot.get("status") != "STRUCTURE_OBSERVED_UNTRUSTED" or "events" not in snapshot.get("tables", []):
        return {"status": "HOLD", "reason": "C655_EVENT_JOURNAL_UNAVAILABLE", "read_only": True}
    uri = f"file:{quote(str(Path(db_path).resolve()).replace('\\', '/'))}?mode=ro"
    try:
        with sqlite3.connect(uri, uri=True, timeout=5) as con:
            con.row_factory = sqlite3.Row
            rows = con.execute("SELECT sequence,operation,anchor_id,registry_version_before,registry_version_after,state_sha256_before,state_sha256_after,nonce_sha256,occurred_utc,receipt_json FROM events ORDER BY sequence").fetchall()
            events = []
            structurally_chained = True
            previous_version = 0
            previous_state = None
            for row in rows:
                receipt = json.loads(row["receipt_json"])
                contiguous = (row["registry_version_before"] == previous_version
                             and row["registry_version_after"] == previous_version + 1
                             and (previous_state is None or row["state_sha256_before"] == previous_state))
                structurally_chained = structurally_chained and contiguous
                events.append({"sequence": row["sequence"], "operation": row["operation"],
                               "anchor_id": row["anchor_id"], "occurred_utc": row["occurred_utc"],
                               "receipt": receipt, "structural_link_valid": contiguous})
                previous_version = row["registry_version_after"]
                previous_state = row["state_sha256_after"]
            nonce_count = snapshot.get("counts", {}).get("used_nonces", 0)
    except (sqlite3.Error, json.JSONDecodeError) as exc:
        return {"status": "HOLD", "reason": type(exc).__name__, "read_only": True}
    return {"status": "STRUCTURE_CHAIN_VALID_UNTRUSTED" if structurally_chained else "HOLD",
            "events": events, "nonce_entries": nonce_count,
            "signature_trust": "NOT_VERIFIED_NO_POLICY_TRUST_ROOT", "read_only": True,
            "sovereign_history": False}


def prepare_authority_request(*, kind: str, request_path: str | Path,
                              output_path: str | Path) -> dict[str, Any]:
    source = _load_json(request_path)
    request_hash = _sha(_canonical(source))
    envelope = {
        "schema": "P1_ADMIN_CANDIDATE_REQUEST_V1",
        "request_kind": kind,
        "request_id": f"p1req-{secrets.token_hex(12)}",
        "nonce": secrets.token_urlsafe(24),
        "source_request_path": str(Path(request_path).resolve()),
        "source_request_sha256": request_hash,
        "source_request": source,
        "prepared_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "UNSIGNED_AWAITING_AUTHORITY_REVIEW",
        "signatures": [],
        "native_registration": False,
        "sovereign_authority": False,
    }
    target = _write_candidate_json(output_path, envelope)
    return {"status": envelope["status"], "request_path": str(target),
            "request_sha256": _sha(_canonical(envelope)), "authority_created": False,
            "registry_mutated": False, "sovereign_authority": False}


def validate_authority_request(path: str | Path, *, required_signers: tuple[str, ...] = ()) -> dict[str, Any]:
    value = _load_json(path)
    missing = [k for k in ("request_kind", "request_id", "nonce", "source_request_sha256", "source_request")
               if not value.get(k)]
    observed = _sha(_canonical(value.get("source_request"))) if isinstance(value.get("source_request"), dict) else None
    if observed != value.get("source_request_sha256"):
        missing.append("source_request_hash_match")
    signers = value.get("signatures") if isinstance(value.get("signatures"), list) else []
    ids = {x.get("signer_id") for x in signers if isinstance(x, dict)}
    missing.extend(f"signature:{s}" for s in required_signers if s not in ids)
    return {"status": "STRUCTURE_VALID_UNTRUSTED" if not missing else "HOLD",
            "missing_or_invalid": missing,
            "signature_authenticity": "NOT_VERIFIED_NO_POLICY_TRUST_ROOT",
            "native_registration": False, "sovereign_authority": False}


def authority_mutation_gate(operation: str) -> dict[str, Any]:
    """Fail-closed surface until a policy-recognized native authority API exists."""
    return {"status": "HOLD", "reason": "NATIVE_AUTHORITY_REGISTRAR_UNAVAILABLE",
            "operation": operation, "registry_mutated": False, "policy_mutated": False,
            "sovereign_allow": False}


def _load_module_from_path(name: str, path: Path, import_root: Path):
    if not path.is_file():
        raise FileNotFoundError(f"HISTORICAL_SOURCE_MISSING:{path}")
    if str(import_root) not in sys.path:
        sys.path.insert(0, str(import_root))
    spec = importlib.util.spec_from_file_location(name, path)
    if not spec or not spec.loader:
        raise ImportError(f"HISTORICAL_SOURCE_UNLOADABLE:{path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _lab_store_path(path: str | Path) -> Path:
    root = G4Q_LAB_ROOT.resolve()
    candidate = Path(path).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise ValueError("LAB_REGISTRY_PATH_MUST_REMAIN_UNDER_LOCAL_G4Q_LAB_ROOT") from exc
    if candidate == root or candidate.suffix.lower() not in {".sqlite", ".sqlite3", ".db"}:
        raise ValueError("LAB_REGISTRY_FILE_REQUIRED")
    return candidate


def _read_pem_key(path: str | Path, *, private: bool):
    from cryptography.hazmat.primitives import serialization
    raw = Path(path).resolve(strict=True).read_bytes()
    key = (serialization.load_pem_private_key(raw, password=None) if private
           else serialization.load_pem_public_key(raw))
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
    expected = Ed25519PrivateKey if private else Ed25519PublicKey
    if not isinstance(key, expected):
        raise ValueError("G4Q_LAB_KEYS_MUST_BE_ED25519")
    return key


def _load_lab_components(config_path: str | Path, db_path: str | Path, *, initialize: bool = False):
    config = _load_json(config_path)
    if config.get("schema") != "OBSIDIA_G4Q_LAB_REGISTRAR_CONFIG_V1" or config.get("lab_only") is not True:
        raise ValueError("EXPLICIT_G4Q_LAB_CONFIG_REQUIRED")
    db = _lab_store_path(db_path)
    anchor_db = db.with_name(db.stem + ".c675-anchor.sqlite")
    if not initialize and (not db.is_file() or not anchor_db.is_file()):
        raise FileNotFoundError("LAB_REGISTRY_NOT_INITIALIZED; run trust lab-init explicitly")
    required = ("identity_issuer_id", "identity_issuer_public_key_path", "admin_id",
                "admin_public_key_path", "receipt_private_key_path", "c675_anchor_signer_id",
                "c675_anchor_private_key_path", "registry_id")
    missing = [key for key in required if not config.get(key)]
    if missing:
        raise ValueError("LAB_REGISTRAR_CONFIG_FIELDS_MISSING:" + ",".join(missing))
    c655 = _load_module_from_path("p1_historical_g4q_lab_registry", G4Q_C655_SRC / "g4q_lab_registry.py", G4Q_C655_SRC)
    c675 = _load_module_from_path("p1_historical_g4q_external_anchor", G4Q_C675_SRC / "g4q_external_state_anchor.py", G4Q_C675_SRC)
    identity_key = _read_pem_key(config["identity_issuer_public_key_path"], private=False)
    admin_key = _read_pem_key(config["admin_public_key_path"], private=False)
    receipt_key = _read_pem_key(config["receipt_private_key_path"], private=True)
    anchor_key = _read_pem_key(config["c675_anchor_private_key_path"], private=True)
    from cryptography.hazmat.primitives import serialization
    identity_raw = identity_key.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    admin_raw = admin_key.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    receipt_raw = receipt_key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    anchor_raw = anchor_key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    if str(config["identity_issuer_id"]) == str(config["admin_id"]) or identity_raw == admin_raw:
        raise ValueError("LAB_IDENTITY_ISSUER_AND_ADMIN_MUST_BE_DISTINCT_ROLES_AND_KEYS")
    if receipt_raw == anchor_raw:
        raise ValueError("LAB_C655_RECEIPT_AND_C675_ANCHOR_KEYS_MUST_BE_DISTINCT")
    trust = c655.LabTrustContext(
        identity_issuer_id=str(config["identity_issuer_id"]),
        identity_issuer_key=identity_key,
        admin_id=str(config["admin_id"]),
        admin_key=admin_key,
        receipt_key=receipt_key,
        lab_only=True,
    )
    registry = c655.G4QLabRegistry(db, trust)
    anchor = c675.G4QExternalStateAnchorCandidate(
        anchor_db, str(config["c675_anchor_signer_id"]), anchor_key)
    return config, db, registry, c655, c675, anchor


def lab_registry_initialize(config_path: str | Path, db_path: str | Path) -> dict[str, Any]:
    _config, db, registry, _c655, _c675, _anchor = _load_lab_components(config_path, db_path, initialize=True)
    result = registry.verify_history()
    return {"status": "EMPTY_LAB_REGISTRY_READY" if result.get("valid") else "HOLD",
            "registry_path": str(db), "initial_version": result.get("registry_version"),
            "no_anchor_enrolled": True, "policy_registry_changed": False,
            "sovereign_authority": False}


def _publish_lab_state_anchor(config: dict[str, Any], registry: Any, c675: Any,
                              anchor: Any, *, nonce: str) -> dict[str, Any]:
    snapshot = c675.G4QExternalStateAnchorCandidate.registry_snapshot(registry, str(config["registry_id"]))
    from scripts.obsidia_p1_authority_registry_extension_v1 import (
        prepare_c675_anchor_request, verify_c675_registry_merkle_seal,
    )
    mandate_request = prepare_c675_anchor_request(registry.path, str(config["registry_id"]))
    merkle_review = verify_c675_registry_merkle_seal(mandate_request)
    if merkle_review.get("status") != "LOCAL_INTEGRITY_VERIFIED":
        return {"status": "HOLD", "reason": merkle_review.get("reason") or "C675_MERKLE_SEAL_INVALID",
                "merkle_seal_review": merkle_review, "published": False,
                "sovereign_authority": False}
    native_context = mandate_request.get("native_publisher_input", {}).get("execution_context")
    if not isinstance(native_context, dict):
        return {"status": "HOLD", "reason": "C675_MANDATE_CONTEXT_PREPARATION_FAILED",
                "published": False, "sovereign_authority": False}
    result = anchor.publish_anchor(snapshot, nonce=nonce,
        execution_context=native_context)
    result["sovereign_authority"] = False
    result["logical_independence_only"] = True
    result["mandate_extension_bound_in_signed_context"] = bool(
        result.get("anchor", {}).get("execution_context", {}).get("p1_authority_mandate_snapshot")
        == native_context.get("p1_authority_mandate_snapshot"))
    result["merkle_seal_review"] = merkle_review
    result["merkle_root_sha256"] = merkle_review["merkle_root_sha256"]
    return result


def lab_registry_verify(config_path: str | Path, db_path: str | Path) -> dict[str, Any]:
    config, _db, registry, _c655, c675, anchor = _load_lab_components(config_path, db_path)
    history = registry.verify_history()
    chain = anchor.verify_anchor_chain(trusted_signer_ids={str(config["c675_anchor_signer_id"])})
    snapshot = c675.G4QExternalStateAnchorCandidate.registry_snapshot(registry, str(config["registry_id"]))
    state_match = (anchor.verify_registry_against_anchor(snapshot,
        trusted_signer_ids={str(config["c675_anchor_signer_id"])}) if chain.get("valid") else
        {"valid": False, "reason": "C675_ANCHOR_CHAIN_NOT_VALID"})
    return {"status": "VERIFIED_LAB_ONLY" if history.get("valid") and state_match.get("valid") else "HOLD",
            "c655_history": history, "c675_chain": chain, "c675_registry_state_match": state_match,
            "c875_role": "PERSISTENT_TRUST_RUNTIME_CONSUMER; requires TLS/CRL/peer evidence and is not a registrar",
            "policy_registry_changed": False, "sovereign_authority": False}


def lab_registry_prepare(config_path: str | Path, db_path: str | Path,
                         request_path: str | Path, certificate_path: str | Path) -> dict[str, Any]:
    _config, _db, registry, _c655, _c675, _anchor = _load_lab_components(config_path, db_path)
    request = _load_json(request_path)
    cert = Path(certificate_path).resolve(strict=True).read_bytes()
    return {**registry.prepare_enrollment(request),
            "validation": registry.validate_enrollment(request, cert),
            "register_call_performed": False, "policy_registry_changed": False,
            "sovereign_authority": False}


def lab_registry_register(config_path: str | Path, db_path: str | Path,
                          request_path: str | Path, certificate_path: str | Path) -> dict[str, Any]:
    config, _db, registry, _c655, c675, anchor = _load_lab_components(config_path, db_path)
    request = _load_json(request_path)
    cert = Path(certificate_path).resolve(strict=True).read_bytes()
    validation = registry.validate_enrollment(request, cert)
    if not validation.get("valid"):
        return {"status": "REJECTED", "phase": "C655_NATIVE_PROOF_VALIDATION",
                "validation": validation, "registry_mutated": False, "sovereign_authority": False}
    committed = registry.commit_enrollment(request, cert)
    anchor_result = None
    if committed.get("status") == "COMMITTED_LAB_ONLY":
        try:
            anchor_result = _publish_lab_state_anchor(config, registry, c675, anchor,
                nonce=secrets.token_urlsafe(24))
        except Exception as exc:
            anchor_result = {"status": "HOLD", "reason": f"{type(exc).__name__}:{exc}",
                             "sovereign_authority": False}
    final_status = committed.get("status")
    if final_status == "COMMITTED_LAB_ONLY" and (not anchor_result or anchor_result.get("status") != "PUBLISHED_LAB_ONLY"):
        final_status = "PARTIAL_COMMIT_LAB_ONLY_C675_ANCHOR_HOLD"
    return {"status": final_status, "registration": committed,
            "c675_state_anchor": anchor_result, "registry_mutated": bool(committed.get("registry_write")),
            "sovereign_write": False, "policy_registry_changed": False,
            "sovereign_authority": False}


def lab_registry_read(config_path: str | Path, db_path: str | Path, anchor_id: str) -> dict[str, Any]:
    _config, db, registry, _c655, _c675, _anchor = _load_lab_components(config_path, db_path)
    result = registry.read_anchor(anchor_id)
    suspension_path = db.with_name(db.stem + ".suspensions.sqlite")
    suspended = False
    if suspension_path.is_file():
        with sqlite3.connect(f"file:{quote(str(suspension_path).replace('\\', '/'))}?mode=ro", uri=True) as con:
            try:
                suspended = con.execute("SELECT 1 FROM suspensions WHERE anchor_id=?", (anchor_id,)).fetchone() is not None
            except sqlite3.Error:
                return {"status": "HOLD", "reason": "LAB_SUSPENSION_OVERLAY_UNREADABLE", "sovereign_registration": False}
    observed_status = "SUSPENDED_LAB_CLI_VIEW" if suspended and result.get("status") == "ACTIVE" else result.get("status", "UNKNOWN")
    return {"status": observed_status, "anchor": result.get("anchor"),
            "evidence_class": "CURRENT_LAB_REGISTRY_READ", "lab_only": True,
            "suspension_overlay_enforced_by_c875": False,
            "sovereign_registration": False}


def lab_registry_revoke(config_path: str | Path, db_path: str | Path,
                        anchor_id: str, approval_path: str) -> dict[str, Any]:
    config, _db, registry, _c655, c675, anchor = _load_lab_components(config_path, db_path)
    approval = _load_json(approval_path)
    nonce = approval.get("nonce")
    if not isinstance(nonce, str) or len(nonce) < 16:
        raise ValueError("SIGNED_LAB_ADMIN_NONCE_REQUIRED")
    result = registry.revoke_anchor(anchor_id, nonce=nonce, approval=approval)
    anchor_result = None
    if result.get("status") == "COMMITTED_LAB_ONLY":
        try:
            anchor_result = _publish_lab_state_anchor(config, registry, c675, anchor,
                nonce=secrets.token_urlsafe(24))
        except Exception as exc:
            anchor_result = {"status": "HOLD", "reason": f"{type(exc).__name__}:{exc}",
                             "sovereign_authority": False}
    final_status = result.get("status")
    if final_status == "COMMITTED_LAB_ONLY" and (not anchor_result or anchor_result.get("status") != "PUBLISHED_LAB_ONLY"):
        final_status = "PARTIAL_COMMIT_LAB_ONLY_C675_ANCHOR_HOLD"
    return {"status": final_status, "revocation": result,
            "c675_state_anchor": anchor_result, "registry_mutated": bool(result.get("registry_write")),
            "sovereign_write": False, "sovereign_authority": False}


def lab_registry_suspend(config_path: str | Path, db_path: str | Path,
                         anchor_id: str, approval_path: str) -> dict[str, Any]:
    # C655 has no SUSPENDED state; preserve its contract and mark this candidate
    # overlay as CLI-local, never as a C875-enforced revocation.
    config, db, registry, c655, _c675, _anchor = _load_lab_components(config_path, db_path)
    approval = _load_json(approval_path)
    signed = {k: v for k, v in approval.items() if k != "signature_base64"}
    required = {"admin_id", "operation", "anchor_id", "nonce", "reason", "scope", "expires_utc", "signature_base64"}
    if (set(approval) != required or approval.get("operation") != "SUSPEND" or approval.get("anchor_id") != anchor_id
            or approval.get("admin_id") != config["admin_id"]
            or approval.get("scope") != "OBSIDURE_MACHINE_ENROLLMENT_REVIEW_ONLY"
            or not isinstance(approval.get("nonce"), str) or len(approval["nonce"]) < 16
            or not approval.get("reason")):
        return {"status": "REJECTED", "reason": "SIGNED_LAB_SUSPENSION_APPROVAL_BINDING_INVALID",
                "registry_mutated": False, "sovereign_authority": False}
    try:
        if datetime.fromisoformat(str(approval["expires_utc"]).replace("Z", "+00:00")) <= datetime.now(timezone.utc):
            raise ValueError("expired")
    except Exception:
        return {"status": "REJECTED", "reason": "LAB_SUSPENSION_APPROVAL_EXPIRED_OR_INVALID",
                "registry_mutated": False, "sovereign_authority": False}
    valid = c655.verify_object(_read_pem_key(config["admin_public_key_path"], private=False),
                               signed, approval.get("signature_base64", ""))
    if not valid:
        return {"status": "REJECTED", "reason": "LAB_SUSPENSION_SIGNATURE_INVALID",
                "registry_mutated": False, "sovereign_authority": False}
    current = registry.read_anchor(anchor_id)
    if current.get("status") != "ACTIVE":
        return {"status": "REJECTED", "reason": "LAB_ANCHOR_NOT_ACTIVE",
                "registry_mutated": False, "sovereign_authority": False}
    overlay_path = db.with_name(db.stem + ".suspensions.sqlite")
    with sqlite3.connect(overlay_path) as con:
        con.execute("CREATE TABLE IF NOT EXISTS suspensions(anchor_id TEXT PRIMARY KEY, approval_json TEXT NOT NULL, recorded_utc TEXT NOT NULL)")
        con.execute("CREATE TABLE IF NOT EXISTS suspension_nonces(nonce TEXT PRIMARY KEY)")
        try:
            con.execute("INSERT INTO suspension_nonces VALUES(?)", (approval["nonce"],))
            con.execute("INSERT INTO suspensions VALUES(?,?,?)", (anchor_id, json.dumps(approval, sort_keys=True), datetime.now(timezone.utc).isoformat()))
        except sqlite3.IntegrityError:
            con.rollback()
            return {"status": "REJECTED", "reason": "LAB_SUSPENSION_REPLAY_OR_DUPLICATE",
                    "registry_mutated": False, "sovereign_authority": False}
    return {"status": "SUSPENDED_LAB_CLI_VIEW",
            "reason": "C655_SCHEMA_HAS_NO_SUSPENDED_STATE; LAB_OVERLAY_IS_NOT_CONSUMED_BY_C875",
            "registry_mutated": False, "lab_overlay_written": True,
            "effective_for_cli_only": True, "sovereign_authority": False}


def _verify_bundle_signature(bundle: dict[str, Any]) -> tuple[bool, str]:
    """Check cryptographic possession only; embedded certificates are not trust roots."""
    try:
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import padding, rsa, ed25519
        cert_der = base64.b64decode(bundle["certificate_der_base64"], validate=True)
        signature = base64.b64decode(bundle["signature_base64"], validate=True)
        cert_hash = _sha(cert_der)
        if cert_hash != bundle.get("certificate_der_sha256"):
            return False, "CERTIFICATE_FINGERPRINT_MISMATCH"
        certificate = x509.load_der_x509_certificate(cert_der)
        payload = bundle.get("signed_payload")
        if not isinstance(payload, dict):
            return False, "SIGNED_PAYLOAD_MISSING"
        expected = {"verifier_id": bundle.get("verifier_id"), "machine_id": bundle.get("machine_id"),
                    "scope": bundle.get("scope"), "nonce": bundle.get("nonce"),
                    "issued_at_utc": bundle.get("issued_at_utc"), "expires_at_utc": bundle.get("expires_at_utc")}
        if any(payload.get(k) != v for k, v in expected.items()):
            return False, "SIGNED_PAYLOAD_BINDING_MISMATCH"
        public = certificate.public_key()
        if isinstance(public, rsa.RSAPublicKey):
            public.verify(signature, _canonical(payload), padding.PKCS1v15(), hashes.SHA256())
        elif isinstance(public, ed25519.Ed25519PublicKey):
            public.verify(signature, _canonical(payload))
        else:
            return False, "SIGNATURE_KEY_ALGORITHM_UNSUPPORTED"
        return True, "CRYPTOGRAPHIC_SIGNATURE_VALID_IDENTITY_UNTRUSTED"
    except Exception as exc:
        return False, f"SIGNATURE_INVALID:{type(exc).__name__}"


def verifier_review(bundle_path: str | Path) -> dict[str, Any]:
    bundle = _load_json(bundle_path)
    required = ("verifier_id", "machine_id", "issuer_id", "public_key_fingerprint_sha256",
                "certificate_der_sha256", "certificate_der_base64", "scope", "nonce",
                "issued_at_utc", "expires_at_utc", "signature_base64", "signed_payload",
                "revocation_snapshot", "independence_evidence")
    missing = [field for field in required if bundle.get(field) in (None, "", {})]
    independence = bundle.get("independence_evidence") if isinstance(bundle.get("independence_evidence"), dict) else {}
    for level in ("physical", "cryptographic", "administrative"):
        evidence = independence.get(level)
        if not isinstance(evidence, dict) or not evidence.get("evidence_ref") or not evidence.get("sha256"):
            missing.append(f"independence_evidence.{level}")
    signature_ok, signature_reason = _verify_bundle_signature(bundle)
    now = datetime.now(timezone.utc)
    freshness = False
    try:
        issued = datetime.fromisoformat(str(bundle.get("issued_at_utc")).replace("Z", "+00:00"))
        expires = datetime.fromisoformat(str(bundle.get("expires_at_utc")).replace("Z", "+00:00"))
        freshness = bool(issued.tzinfo and expires.tzinfo and issued <= now < expires)
    except (TypeError, ValueError):
        pass
    return {
        "schema": "P1_C132_VERIFIER_REVIEW_V1",
        "verifier_id": bundle.get("verifier_id"),
        "status": "HOLD",
        "missing_or_unverified": missing,
        "cryptographic_signature_valid": signature_ok,
        "signature_result": signature_reason,
        "fresh_at_review": freshness,
        "issuer_trusted": False,
        "revocation_fresh_and_trusted": False,
        "independence_claims_are_authenticated": False,
        "pc2_auto_qualified": False,
        "required_measurement_scope": "TOOLING_BUILD_RULE_MEASUREMENTS",
        "registration": authority_mutation_gate("C132_VERIFIER_ENROLL"),
    }


def prepare_verifier_request(*, verifier_id: str, machine_id: str, scope: str,
                             output_path: str | Path) -> dict[str, Any]:
    request = {
        "schema": "P1_C132_VERIFIER_ENROLLMENT_REQUEST_V1",
        "verifier_id": verifier_id,
        "machine_id": machine_id,
        "scope": scope,
        "nonce": secrets.token_urlsafe(24),
        "issued_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "UNSIGNED_AWAITING_INDEPENDENT_AUTHORITY_REVIEW",
        "required_evidence": ["identity_binding", "key_possession", "physical_independence",
                              "cryptographic_trust_chain", "administrative_separation",
                              "signed_measurement_scope", "fresh_revocation_snapshot"],
        "signatures": [],
        "registry_mutated": False,
    }
    target = _write_candidate_json(output_path, request)
    return {"status": request["status"], "request_path": str(target),
            "request_sha256": _sha(_canonical(request)), "pc2_qualified": False}


def prepare_measurement_attestation_challenge(*, measurement_path: str | Path,
                                              execution_authority_hash: str,
                                              pre_context_id: str,
                                              pre_context_record_hash: str,
                                              output_path: str | Path) -> dict[str, Any]:
    """Prepare a context-bound, unsigned C132 challenge in candidate storage."""
    from scripts.obsidia_sigma_rule_measurements_v1 import prepare_c132_measurement_challenge
    measurement = _load_json(measurement_path)
    challenge = prepare_c132_measurement_challenge(
        measurement, execution_authority_hash=execution_authority_hash,
        pre_context_id=pre_context_id, pre_context_record_hash=pre_context_record_hash)
    path = _write_candidate_json(output_path, challenge)
    return {**challenge, "candidate_artifact_path": str(path),
            "source_measurement_path": str(Path(measurement_path).resolve()),
            "source_measurement_sha256": _sha(Path(measurement_path).read_bytes())}


def review_measurement_attestation(*, measurement_path: str | Path,
                                   challenge_path: str | Path,
                                   bundle_path: str | Path,
                                   replay_db_path: str | Path | None = None,
                                   trust_policy: dict[str, Any] | None = None) -> dict[str, Any]:
    """Review a received C132 bundle; no registration or trust mutation."""
    from scripts.obsidia_sigma_rule_measurements_v1 import verify_c132_measurement_attestation
    measurement = _load_json(measurement_path)
    challenge = _load_json(challenge_path)
    bundle = _load_json(bundle_path)
    if trust_policy is not None and (
            type(trust_policy) is not dict
            or trust_policy.get("schema") != "P1_C132_SYNTHETIC_LAB_POLICY_V1"
            or trust_policy.get("lab_only") is not True):
        return {"status": "HOLD_C132_CLI_POLICY_INPUT_NOT_LAB_ONLY",
                "verified": False, "registry_mutated": False,
                "anti_replay_ledger_updated": False,
                "reason": "CLI_ACCEPTS_ONLY_EXPLICIT_SYNTHETIC_LAB_POLICY; production policy requires native pinned-root resolver",
                "decision_authority": "KX108_ONLY"}
    replay_store = None
    if replay_db_path and trust_policy is not None:
        from scripts.obsidia_sigma_rule_measurements_v1 import CandidateSQLiteNonceStore
        replay_root = G4Q_LAB_ROOT / "c132_candidate"
        replay_store = CandidateSQLiteNonceStore(replay_db_path, allowed_root=replay_root)
    result = verify_c132_measurement_attestation(
        measurement, challenge=challenge, bundle=bundle, replay_store=replay_store,
        trust_policy=trust_policy)
    result.update({
        "measurement_sha256": _sha(Path(measurement_path).read_bytes()),
        "challenge_file_sha256": _sha(Path(challenge_path).read_bytes()),
        "bundle_sha256": _sha(Path(bundle_path).read_bytes()),
        "registry_mutated": False,
        "anti_replay_ledger_updated": bool(replay_db_path and result.get("nonce_consumed_once")),
        "anti_replay_ledger_class": ("ATOMIC_C132_CANDIDATE_SQLITE_NO_ROLLBACK_RESISTANCE"
            if replay_store is not None and result.get("nonce_consumed_once") else "NOT_UPDATED_NO_RECOGNIZED_POLICY"),
        "decision_authority": "KX108_ONLY",
    })
    return result


def _c132_lab_replay_store(db_path: str | Path):
    """Resolve only the isolated C132 candidate replay ledger for CLI operations."""
    from scripts.obsidia_sigma_rule_measurements_v1 import CandidateSQLiteNonceStore
    root = (G4Q_LAB_ROOT / "c132_candidate").resolve()
    target = Path(db_path).resolve()
    try:
        target.relative_to(root)
    except ValueError as exc:
        raise ValueError("C132_CLI_REPLAY_STORE_MUST_BE_INSIDE_LAB_ROOT") from exc
    if target == root or target.suffix.lower() not in {".sqlite", ".sqlite3", ".db"}:
        raise ValueError("C132_CLI_REPLAY_DATABASE_REQUIRED")
    return CandidateSQLiteNonceStore(target, allowed_root=root)


def export_c132_candidate_checkpoint(*, db_path: str | Path,
                                     output_path: str | Path) -> dict[str, Any]:
    """Export the local candidate ledger checkpoint; this is not an anchor."""
    store = _c132_lab_replay_store(db_path)
    checkpoint = store.checkpoint()
    target = _write_new_candidate_json(output_path, checkpoint)
    return {
        "schema": "P1_C132_CHECKPOINT_EXPORT_REVIEW_V1",
        "status": checkpoint.get("local_integrity_status", "LOCAL_INTEGRITY_HOLD"),
        "checkpoint_path": str(target),
        "checkpoint_sha256": checkpoint.get("checkpoint_sha256"),
        "external_anchor_status": "EXTERNAL_ANCHOR_PENDING",
        "anti_rollback_status": "ANTI_ROLLBACK_NOT_PROVEN",
        "authorizing": False,
    }


def prepare_c132_candidate_external_checkpoint_request(*, db_path: str | Path,
                                                       output_path: str | Path,
                                                       previous_receipt_path: str | Path | None = None,
                                                       c675_request_path: str | Path | None = None,
                                                       c675_receipt_path: str | Path | None = None) -> dict[str, Any]:
    """Prepare an unsigned witness request from candidate C132 state."""
    store = _c132_lab_replay_store(db_path)
    previous_hash = None
    if previous_receipt_path is not None:
        previous = _load_json(previous_receipt_path)
        previous_hash = hashlib.sha256(_canonical(previous)).hexdigest()
    if bool(c675_request_path) != bool(c675_receipt_path):
        return {"schema": "OBSIDIA_C132_EXTERNAL_CHECKPOINT_REQUEST_V1", "status": "HOLD",
            "reason": "C675_REQUEST_AND_RECEIPT_MUST_BE_SUPPLIED_TOGETHER",
            "published": False, "authorizing": False}
    consumer_binding = None
    if c675_request_path and c675_receipt_path:
        from scripts.obsidia_sigma_rule_measurements_v1 import c132_c675_consumer_binding
        consumer_binding = c132_c675_consumer_binding(
            _load_json(c675_request_path), _load_json(c675_receipt_path))
    request = store.prepare_external_checkpoint_request(
        previous_receipt_sha256=previous_hash, consumer_binding=consumer_binding)
    target = _write_new_candidate_json(output_path, request)
    return {**request, "candidate_artifact_path": str(target),
            "external_call_performed": False, "authorizing": False,
            "local_integrity_status": request.get("checkpoint", {}).get("local_integrity_status", "LOCAL_INTEGRITY_HOLD"),
            "external_anchor_status": "EXTERNAL_ANCHOR_PENDING",
            "anti_rollback_status": "ANTI_ROLLBACK_NOT_PROVEN"}


def review_c132_external_checkpoint(*, checkpoint_path: str | Path,
                                    receipt_path: str | Path,
                                    witness_public_key_path: str | Path,
                                    previous_receipt_path: str | Path | None = None) -> dict[str, Any]:
    """Verify a supplied witness signature without recognizing or admitting it."""
    from scripts.obsidia_sigma_rule_measurements_v1 import verify_c132_external_checkpoint_receipt
    checkpoint = _load_json(checkpoint_path)
    receipt = _load_json(receipt_path)
    previous = _load_json(previous_receipt_path) if previous_receipt_path else None
    result = verify_c132_external_checkpoint_receipt(
        checkpoint, receipt, witness_public_key_path=witness_public_key_path,
        previous_receipt=previous)
    result.update({
        "checkpoint_file_sha256": _sha(Path(checkpoint_path).read_bytes()),
        "receipt_file_sha256": _sha(Path(receipt_path).read_bytes()),
        "witness_key_file_sha256": _sha(Path(witness_public_key_path).read_bytes()),
        "witness_recognized": False,
        "external_anchor_status": "EXTERNAL_ANCHOR_PENDING",
        "anti_rollback_status": "ANTI_ROLLBACK_NOT_PROVEN",
        "anti_rollback_proven": False,
        "authorizing": False,
        "decision_authority": "KX108_ONLY",
    })
    return result


def collect_sigma_native_measurements(*, context_id: str, context_record_hash: str,
                                      batch_execution_id: str, child_execution_id: str,
                                      approval_id: str | None, test_result_id: str | None,
                                      proposal_id: str, proposal_hash: str,
                                      approved_scope: list[str], execution_dir: str | Path,
                                      pre_context_dir: str | Path, test_results_dir: str | Path,
                                      approval_request_path: str | Path | None,
                                      output_path: str | Path) -> dict[str, Any]:
    """Collect authentic local observations and run the existing Sigma Guard channel."""
    from dataclasses import asdict
    from scripts.obsidia_sigma_rule_measurements_v1 import (
        build_measurement_set_from_native_observations, collect_native_protection_observations,
    )
    from sigma.guard import GuardX108
    observations = collect_native_protection_observations(
        context_id=context_id, context_record_hash=context_record_hash,
        batch_execution_id=batch_execution_id, child_execution_id=child_execution_id,
        approval_id=approval_id, test_result_id=test_result_id, proposal_id=proposal_id,
        proposal_hash=proposal_hash, approved_scope=approved_scope,
        execution_dir=execution_dir, pre_context_dir=pre_context_dir,
        test_results_dir=test_results_dir, approval_request_path=approval_request_path,
    )
    measurements = build_measurement_set_from_native_observations(
        observations, proposal_id=proposal_id, proposal_hash=proposal_hash,
        batch_execution_id=batch_execution_id, approved_scope=approved_scope,
    )
    binding = observations.get("binding") or {}
    expected = {key: binding.get(key) for key in (
        "proposal_id", "batch_execution_id", "proposal_hash", "candidate_patch_hash", "scope_hash")}
    validation = GuardX108.validate_candidate_rule_measurements(measurements, expected_bindings=expected)
    output = {
        "schema": "P1_SIGMA_NATIVE_MEASUREMENT_COLLECTION_V1",
        "observations": observations,
        "measurements": [asdict(item) for item in measurements],
        "expected_measurement_bindings": expected,
        "sigma_guard_candidate_validation": validation,
        "measurement_count": len(measurements),
        "agent_votes_mutated": False, "aggregate4_denominator_changed": False,
        "sigma_registry_mutated": False, "kx108_decision_emitted": False,
        "writer_invoked": False, "network_used": False,
        "candidate_only": True, "decision_authority": "KX108_ONLY",
    }
    path = _write_candidate_json(output_path, output)
    output["candidate_artifact_path"] = str(path)
    return output


def sigma_review() -> dict[str, Any]:
    from scripts.obsidia_tooling_build_rule_candidates_v1 import build_tooling_build_qualification_dossier
    dossier = build_tooling_build_qualification_dossier()
    return {
        "schema": "P1_SIGMA_POLICY_REVIEW_V1",
        "candidate_dossier": dossier,
        "exact_promotion_diff": {
            "registry_additions": [{k: row.get(k) for k in
                                    ("rule_id", "version", "domain", "applicable_scope", "predicate", "obligation",
                                     "required_evidence_fields", "provenance", "max_allowed_age_s_candidate")}
                                   for row in dossier.get("atomic_rules", [])],
            "channel": "Add DomainAggregate.rule_measurements separate from agent_votes; Guard validates via C132; not counted in aggregate4.",
            "preserve": ["aggregate4 exactly 4 business votes", "10 META checks", "RULELESS_VOTE_CANNOT_AUTHORIZE",
                         "P1-C132 HOLD absent authenticated independent attestation"],
            "active_registry_mutated": False,
        },
        "approval_requirements": ["policy-owner identity from approved trust registry",
                                  "signature over exact diff SHA-256 and nonce",
                                  "independent attester enrollment and fresh revocation proof"],
        "promotion": authority_mutation_gate("SIGMA_RULE_PROMOTION"),
    }


def prepare_sigma_request(output_path: str | Path) -> dict[str, Any]:
    review = sigma_review()
    unsigned = {"schema": "P1_SIGMA_POLICY_APPROVAL_REQUEST_V1",
                "status": "UNSIGNED_AWAITING_POLICY_OWNER_REVIEW",
                "diff": review["exact_promotion_diff"],
                "diff_sha256": _sha(_canonical(review["exact_promotion_diff"])),
                "nonce": secrets.token_urlsafe(24),
                "issued_at_utc": datetime.now(timezone.utc).isoformat(),
                "signatures": [], "active_registry_mutated": False}
    target = _write_candidate_json(output_path, unsigned)
    return {"status": unsigned["status"], "request_path": str(target),
            "diff_sha256": unsigned["diff_sha256"], "registry_mutated": False}


def validate_sigma_approval(approval_path: str | Path) -> dict[str, Any]:
    approval = _load_json(approval_path)
    missing = [field for field in ("diff_sha256", "policy_owner_id", "nonce", "issued_at_utc", "expires_at_utc", "signature")
               if not approval.get(field)]
    return {"status": "HOLD" if missing else "STRUCTURE_COMPLETE_UNTRUSTED",
            "missing": missing, "signature_verified": False,
            "policy_owner_trusted": False, "registry_mutated": False,
            "promotion": authority_mutation_gate("SIGMA_RULE_PROMOTION")}


def writer_preflight(target: str | None = None, repo_root: str | None = None,
                     *, system_observation: bool = False) -> dict[str, Any]:
    from scripts.obsidia_windows_acl_scope_v1 import validate_acl_target_scope, observe_effective_file_rights
    target = target or r"C:\ProgramData\Obsidia\GovernedWriter"
    repo_root = repo_root or str(RUNTIME_ROOT.parents[1])
    scope = validate_acl_target_scope(target, repo_root=repo_root, acl_snapshot=None)
    requested_target = Path(target)
    observed_acl_path = requested_target if requested_target.exists() else next(
        (parent for parent in requested_target.parents if parent.exists()), None
    )
    acl_observation = (observe_effective_file_rights(observed_acl_path) if observed_acl_path else
                       {"status": "UNKNOWN_NO_EXISTING_ANCESTOR", "path": str(requested_target),
                        "effective_rights": None, "permission_mutated": False})
    scripts = DOWNLOADS / "C85001_C87500_DOSSIER"
    native_readonly = None
    if system_observation:
        import subprocess
        script = scripts / "WINDOWS_PREFLIGHT.ps1"
        if not script.is_file():
            native_readonly = {"status": "HOLD_PREFLIGHT_SCRIPT_MISSING", "mutation_performed": False}
        else:
            cmd = ["powershell.exe", "-NoProfile", "-NonInteractive", "-File", str(script),
                   "-TargetRoot", target, "-RepoRoot", repo_root,
                   "-ServiceAccount", "ObsidiaWriterSvc", "-ServiceName", "ObsidiaWriterSvc"]
            try:
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=False)
                native_readonly = {"status": "READ_ONLY_PREFLIGHT_COMPLETED" if proc.returncode == 0 else "READ_ONLY_PREFLIGHT_HOLD",
                                   "returncode": proc.returncode, "stdout": proc.stdout,
                                   "stderr": proc.stderr, "mutation_performed": False}
            except (OSError, subprocess.TimeoutExpired) as exc:
                native_readonly = {"status": "READ_ONLY_PREFLIGHT_UNAVAILABLE", "reason": type(exc).__name__,
                                   "mutation_performed": False}
    return {
        "schema": "P1_WRITER_PREFLIGHT_CANDIDATE_V1",
        "scope": scope,
        "prepared_scripts_present": all((scripts / n).is_file() for n in
            ("WINDOWS_PREFLIGHT.ps1", "WINDOWS_DEPLOY_PREPARED.ps1", "WINDOWS_ROLLBACK_PREPARED.ps1")),
        "native_read_only_system_observation": native_readonly,
        "service_account_created": False,
        "service_installed": False,
        "ipc_started": False,
        "acl_observed": "EXACT_TARGET" if requested_target.exists() else "NEAREST_EXISTING_ANCESTOR_ONLY",
        "acl_observation": acl_observation,
        "permission_observation_scope": "CURRENT_PROCESS_TOKEN_ONLY; DOES NOT ESTABLISH FUTURE SERVICE RIGHTS",
        "independent_acl_attestation": False,
        "os_isolation_verified": False,
        "activation": authority_mutation_gate("WINDOWS_VOIE_B"),
    }


def writer_plan(kind: str) -> dict[str, Any]:
    pack = DOWNLOADS / "C85001_C87500_DOSSIER"
    target = r"%ProgramData%\Obsidia\GovernedWriter"
    repo = str(RUNTIME_ROOT.parents[1])
    deploy = str(pack / "WINDOWS_DEPLOY_PREPARED.ps1")
    rollback = str(pack / "WINDOWS_ROLLBACK_PREPARED.ps1")
    mapping = {
        "account-plan": {"available": False, "account": "ObsidiaWriterSvc",
                          "required_manual_provisioning": "Use an approved Windows identity process; no password or account-creation command is supplied.",
                          "reason": "NO_AUTHORIZED_ACCOUNT_PROVISIONING_CONTRACT"},
        "deploy-plan": {"available": True, "mode": "DRY_RUN_SUPPORTED; DEPLOY_REQUIRES_HUMAN_ADMIN",
                        "target": target, "repo_root": repo,
                        "dry_run_command": f"& '{deploy}' -Mode DRY_RUN -TargetRoot $target -RepoRoot '{repo}' -ServiceAccount 'ObsidiaWriterSvc' -RequesterAccount 'desktop-q5md7j7\\user' -ServiceName 'ObsidiaWriterSvc'",
                        "authorized_deploy_command_template": f"& '{deploy}' -Mode DEPLOY -HumanConfirmed $true -TargetRoot $target -RepoRoot '{repo}' -ServiceAccount 'ObsidiaWriterSvc' -RequesterAccount 'desktop-q5md7j7\\user' -ServiceName 'ObsidiaWriterSvc' -Confirm"},
        "ipc-plan": {"available": False, "reason": "NO_NATIVE_SERVICE_OR_IPC_INSTALLER", "listener_started": False},
        "acl-verify": {"available": True, "mode": "COMPARE_SIGNED/OBSERVED_SNAPSHOTS_ONLY; live ACL producer absent"},
        "restore-plan": {"available": True, "mode": "PREPARE_ONLY; requires deployment id and verified manifest",
                         "rollback_command_template": f"& '{rollback}' -Mode ROLLBACK -HumanConfirmed $true -TargetRoot $target -RepoRoot '{repo}' -ManifestPath (Join-Path $target 'acl_backups\\<deployment-id>.manifest.json') -Confirm"},
    }
    return {"schema": "P1_WRITER_PLAN_V1", "operation": kind,
            "plan": mapping[kind], "mutation_performed": False,
            "governed_writer_invoked": False, "authority": authority_mutation_gate(kind)}


def build_review(request_path: str | Path, execution_dir: str | Path) -> dict[str, Any]:
    from scripts.obsidia_build_pre_approval_cli_v1 import validate_request
    from scripts import obsidia_batch_execution as execution
    # The approved request may now be beyond its review expiry. Revalidate its
    # immutable bindings without issuing or renewing any approval.
    request, envelope, child = validate_request(request_path, execution_dir, enforce_expiry=False)
    from obsidia_p1_trust_location_v1 import relocaliser
    patch_path = relocaliser(request["candidate_patch_path"])
    patch = patch_path.read_text(encoding="utf-8")
    stored = None
    stored_valid = False
    stored_binding_valid = False
    stored_reason = "APPROVAL_RECORD_NOT_FOUND"
    try:
        stored = execution.load_approval_artifact(P1_APPROVAL_ID, execution_dir=Path(execution_dir))
        stored_valid, stored_reason = execution.verify_approval_artifact(stored)
        stored_binding_valid, binding_reason = execution._validate_approval(stored, envelope)
        if not stored_binding_valid:
            stored_reason = binding_reason
    except Exception as exc:
        stored_reason = f"{type(exc).__name__}:{exc}"
    request_matches = bool(stored and stored_valid and stored_binding_valid
        and stored.get("approval_id") == P1_APPROVAL_ID
        and stored.get("batch_execution_id") == request.get("batch_execution_id")
        and stored.get("execution_authority_hash") == request.get("execution_authority_hash"))
    return {"schema": "P1_BUILD_REVIEW_V1", "status": "APPROVAL_REVALIDATED" if request_matches else "VALID_REQUEST_APPROVAL_NOT_BOUND",
            "evidence_class": "PERSISTED_RECORD_REVALIDATED_NOW" if request_matches else "CURRENT_REQUEST_VALIDATION",
            "proposal_id": request.get("proposal_id"), "proposal_sha256": request.get("proposal_sha256"),
            "candidate_patch_sha256": request.get("candidate_patch_sha256"),
            "batch_execution_id": request.get("batch_execution_id"),
            "child_execution_id": request.get("child_execution_id"),
            "candidate_scope": request.get("candidate_scope"), "target_path": request.get("target_path"),
            "pre_context_id": request.get("pre_execution_context_id"),
            "nonce": request.get("nonce"), "patch": patch,
            "approval": {"approval_id": P1_APPROVAL_ID if request_matches else None,
                         "stored_record_valid": stored_valid,
                         "native_envelope_binding_valid": stored_binding_valid,
                         "reason": stored_reason,
                         "cryptographic_human_signature_present": False,
                         "human_identity_cryptographically_authenticated": False,
                         "decision_authority": "KX108_ONLY"},
            "approval_created": False, "envelope_loaded": bool(envelope), "child_loaded": bool(child),
            "sovereign_authority": False}


def _decision_status(phase: str, store_path: str | Path | None = None) -> dict[str, Any]:
    from scripts.obsidia_kx108_decision_store import (
        decision_phase_of, verify_kx108_decision_record,
        verify_kx108_decision_record_authenticity,
    )
    local = Path(os.environ.get("LOCALAPPDATA", "")) / "Obsidia"
    roots = [Path(store_path)] if store_path else [local / "kx108_decisions", P1_EXECUTION_ROOT / "decisions"]
    rows = []
    observed_paths: set[str] = set()
    for root in roots:
      if root.is_dir():
        for p in sorted(root.glob("*.json")):
            try:
                if str(p.resolve()) in observed_paths:
                    continue
                observed_paths.add(str(p.resolve()))
                record = _load_json(p)
                observed = decision_phase_of(record)
                if observed != phase:
                    continue
                structural, reason = verify_kx108_decision_record(record)
                authentic, auth_reason = verify_kx108_decision_record_authenticity(record)
                approval_binding = None
                if phase == "PRE_EXECUTION" and record.get("approval_id") == P1_APPROVAL_ID:
                    approval_path = P1_EXECUTION_ROOT / "execution" / "approvals" / P1_APPROVAL_ID / "approval.json"
                    if approval_path.is_file():
                        from scripts import obsidia_batch_execution as execution
                        approval = _load_json(approval_path)
                        approved, approved_reason = execution.verify_approval_artifact(approval)
                        approval_binding = {
                            "approval_record_present": True,
                            "approval_record_valid": approved,
                            "approval_record_reason": approved_reason,
                            "same_batch": approval.get("batch_execution_id") == record.get("batch_execution_id"),
                            "same_execution_authority": approval.get("execution_authority_hash") == record.get("execution_authority_hash"),
                            "same_approval_id": approval.get("approval_id") == record.get("approval_id"),
                        }
                        approval_binding["matches_decision"] = all(approval_binding[k] for k in ("approval_record_valid", "same_batch", "same_execution_authority", "same_approval_id"))
                    else:
                        approval_binding = {"approval_record_present": False, "matches_decision": False}
                rows.append({"evidence_class": "PERSISTED_RECORD_REVALIDATED_NOW",
                             "decision_record_id": record.get("decision_record_id"),
                             "decision_phase": observed, "x108_gate": record.get("x108_gate"),
                             "reason_code": record.get("reason_code"),
                             "structural_valid": structural, "structural_reason": reason,
                             "authenticity_valid": authentic, "authenticity_reason": auth_reason,
                             "approval_binding": approval_binding,
                             "sovereign_allow": bool(authentic and structural and record.get("x108_gate") == "ALLOW" and
                                                       (approval_binding is None or approval_binding.get("matches_decision")))})
            except Exception as exc:
                rows.append({"path": str(p), "status": "UNREADABLE", "reason": type(exc).__name__})
    return {"schema": f"P1_KX108_{phase}_STATUS_V1", "phase": phase,
            "stores": [str(root) for root in roots], "records": rows,
            "status": "NO_RECORDS_FOUND" if not rows else "READ_ONLY_RECORD_SNAPSHOT",
            "decision_created": False, "sovereign_authority": False}


def _load_historical_create_module():
    candidates = (
        DOWNLOADS / "P1_C565001_C575000_CREATE_PRE_AUTHORITY_READINESS" / "lab" / "create_target_pre_contract.py",
        DOWNLOADS / "P1_C545001_C555000_CREATE_TARGET_PRE_CONTRACT" / "lab" / "create_target_pre_contract.py",
    )
    for source in candidates:
        if source.is_file():
            spec = importlib.util.spec_from_file_location("p1_historical_create_target_pre_contract", source)
            if spec and spec.loader:
                module = importlib.util.module_from_spec(spec)
                sys.modules[spec.name] = module
                spec.loader.exec_module(module)
                return module, source
    raise FileNotFoundError("HISTORICAL_CREATE_PRE_CONTRACT_NOT_FOUND")


def prepare_create_absence_candidate(*, root: str | Path, target_path: str,
                                     proposed_content_path: str | Path,
                                     candidate_patch_path: str | Path, proposal_file: str | Path,
                                     proposal_id: str, proposal_sha256: str,
                                     batch_execution_id: str, child_execution_id: str,
                                     execution_dir: str | Path, pre_context_dir: str | Path,
                                     policy_id: str, output_path: str | Path | None = None) -> dict[str, Any]:
    """Join C545-C575 absence proof to current envelope/context in candidate mode."""
    from scripts import obsidia_batch_execution as execution
    from scripts import obsidia_pre_execution_context as pre_context
    from scripts.obsidia_create_pre_contract_v0 import prepare_create_target_pre_evidence

    root = Path(root).resolve(strict=True)
    proposed = Path(proposed_content_path).read_bytes()
    patch_bytes = Path(candidate_patch_path).read_bytes()
    if len(proposal_sha256) != 64 or _sha(Path(proposal_file).read_bytes()) != proposal_sha256:
        return {"status": "HOLD", "reason": "PROPOSAL_HASH_UNVERIFIED", "target_mutated": False}
    patch_sha = _sha(patch_bytes)
    content_sha = _sha(proposed)
    envelope = execution._load_execution(batch_execution_id, Path(execution_dir))
    child = next((x for x in (envelope or {}).get("children", [])
                  if x.get("child_execution_id") == child_execution_id), None)
    if not envelope or not envelope.get("integrity_verified") or not child:
        return {"status": "HOLD", "reason": "EXECUTION_OR_CHILD_UNVERIFIED", "target_mutated": False}
    if envelope.get("execution_authority_hash") != execution.compute_execution_authority_hash(envelope):
        return {"status": "HOLD", "reason": "EXECUTION_AUTHORITY_HASH_MISMATCH", "target_mutated": False}
    if child.get("target_path") != target_path or child.get("target_pre_sha256") is not None:
        return {"status": "HOLD", "reason": "CREATE_TARGET_BINDING_OR_ABSENCE_MISMATCH", "target_mutated": False}
    if child.get("operation_type") not in {"CREATE_TARGET_FROM_SOURCE", "CREATE"}:
        return {"status": "HOLD", "reason": "NATIVE_OPERATION_NOT_CREATE", "target_mutated": False}
    child_source_hash = child.get("source_content_sha256")
    if child_source_hash and child_source_hash != content_sha:
        return {"status": "HOLD", "reason": "CREATE_SOURCE_CONTENT_HASH_MISMATCH", "target_mutated": False}
    ctx_id = envelope.get("pre_execution_context_id")
    ctx = pre_context.load_pre_execution_context_record(ctx_id, Path(pre_context_dir)) if ctx_id else None
    ctx_valid, ctx_reason = pre_context.verify_pre_execution_context_record(ctx)
    if not ctx_valid or Path(ctx["execution_worktree_path"]).resolve() != root:
        return {"status": "HOLD", "reason": f"PRE_CONTEXT_OR_ROOT_MISMATCH:{ctx_reason}", "target_mutated": False}
    scope = child.get("approved_scope") or ctx.get("approved_scope") or []
    if target_path not in scope:
        return {"status": "HOLD", "reason": "CREATE_TARGET_OUTSIDE_APPROVED_SCOPE", "target_mutated": False}
    patch_text = patch_bytes.decode("utf-8", errors="strict")
    if f"+++ b/{target_path}" not in patch_text or "new file mode" not in patch_text:
        return {"status": "HOLD", "reason": "CANDIDATE_PATCH_DOES_NOT_DECLARE_EXACT_CREATE", "target_mutated": False}
    historical, historical_source = _load_historical_create_module()
    proof = historical.make_absence_proof(
        root=root, relative_path=target_path, proposal_id=proposal_id,
        batch_execution_id=batch_execution_id, proposed_content=proposed,
        policy_id=policy_id, pre_context_id=ctx_id,
    )
    historical.verify_absence_proof(
        proof, root=root, relative_path=target_path, proposal_id=proposal_id,
        batch_execution_id=batch_execution_id, proposed_content=proposed,
        policy_id=policy_id, pre_context_id=ctx_id,
    )
    native = prepare_create_target_pre_evidence(
        worktree_root=root, operation_type="CREATE_TARGET_FROM_SOURCE",
        target_path=target_path, source_content_sha256=content_sha,
        is_protected=execution._is_protected,
    )
    result = {
        "schema": "P1_CREATE_ABSENCE_CANDIDATE_V1",
        "status": "CANDIDATE_PREPARED_NOT_AUTHORIZED" if native.get("status") == "READY_FOR_CANONICAL_PRE_EVIDENCE" else "HOLD",
        "proposal_id": proposal_id, "proposal_sha256": proposal_sha256,
        "candidate_patch_sha256": patch_sha, "batch_execution_id": batch_execution_id,
        "child_execution_id": child_execution_id,
        "execution_authority_hash": envelope.get("execution_authority_hash"),
        "pre_execution_context_id": ctx_id,
        "pre_execution_context_record_hash": ctx.get("context_record_hash"),
        "target_path": target_path, "approved_scope": scope,
        "source_content_sha256": content_sha,
        "target_pre_sha256": None,
        "candidate_absence_proof": asdict(proof) if is_dataclass(proof) else dict(proof),
        "historical_contract_source": str(historical_source),
        "historical_proof_is_signature": False,
        "native_create_contract": native,
        "active_create_policy_mutated": False,
        "target_mutated": False,
        "next_gate": "NATIVE_PRE_CONTRACT_ADMISSION_AND_AUTHENTIC_APPROVAL_REQUIRED",
        "sovereign_allow": False,
    }
    if output_path:
        result["candidate_artifact_path"] = str(_write_candidate_json(output_path, result))
    return result


def _emit(value: Any) -> None:
    print(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, default=str))


def _load_c132_host_binding(config_path, config_sha256, *, excluded_roots):
    """Explicit host-owned configuration; no initialization or witness promotion."""
    from scripts.obsidia_sigma_rule_measurements_v1 import (
        CandidateSQLiteNonceStore, resolve_c132_consumption_policy,
    )
    if config_path is None and config_sha256 is None:
        return {}
    if (not isinstance(config_sha256, str) or len(config_sha256) != 64
            or any(c not in "0123456789abcdef" for c in config_sha256)
            or config_path is None):
        raise ValueError("C132_HOST_CONFIG_AND_PIN_REQUIRED")
    path = Path(config_path)
    if not path.is_absolute() or path.resolve(strict=True) != path or not path.is_file():
        raise ValueError("C132_HOST_CONFIG_CANONICAL_PATH_REQUIRED")
    root = path.parent
    for item in excluded_roots:
        other = Path(item).resolve()
        if root == other or root.is_relative_to(other) or other.is_relative_to(root):
            raise ValueError("C132_HOST_CONFIG_MUST_BE_OUTSIDE_TRANSACTION_AND_REPO")
    raw = path.read_bytes()
    if _sha(raw) != config_sha256:
        raise ValueError("C132_HOST_CONFIG_PIN_MISMATCH")
    def no_duplicates(pairs):
        result = {}
        for k, v in pairs:
            if k in result:
                raise ValueError("C132_HOST_CONFIG_DUPLICATE_KEY")
            result[k] = v
        return result
    cfg = json.loads(raw, object_pairs_hook=no_duplicates)
    if (type(cfg) is not dict or set(cfg) != {"schema", "policy_file", "policy_sha256", "predecessor_files", "replay_db"}
            or cfg["schema"] != "OBSIDIA_C132_HOST_BINDING_CANDIDATE_V1"
            or cfg["replay_db"] != "replay.sqlite"
            or type(cfg["predecessor_files"]) is not list or not cfg["predecessor_files"]):
        raise ValueError("C132_HOST_CONFIG_CONTRACT_INVALID")
    def local_file(name, suffix):
        if (type(name) is not str or Path(name).name != name or Path(name).suffix != suffix
                or any(c in name for c in ("/", "\\", ":"))):
            raise ValueError("C132_HOST_CONFIG_FILE_NAME_INVALID")
        candidate = root / name
        if candidate.resolve(strict=True) != candidate or not candidate.is_file():
            raise ValueError("C132_HOST_CONFIG_FILE_NOT_CANONICAL")
        return candidate
    policy = _load_json(local_file(cfg["policy_file"], ".json"))
    # Native C132 consumes the signed body, not an outer transport envelope.
    policy = policy.get("policy", policy)
    history = [_load_json(local_file(name, ".json")) for name in cfg["predecessor_files"]]
    if (type(policy) is not dict or policy.get("schema") not in {
                "P1_C132_RECOGNIZED_TRUST_POLICY_V1", "OBSIDIA_G4Q_BOOTSTRAP_POLICY_V1"}
            or policy.get("status") != "CONSTITUENTLY_RECOGNIZED"
            or policy.get("sovereign_activation") is not False
            or policy.get("lab_only") is True or not policy.get("verifiers")):
        raise ValueError("C132_HOST_POLICY_WITH_VERIFIERS_REQUIRED")
    review = resolve_c132_consumption_policy(policy,
        expected_policy_sha256=cfg["policy_sha256"], predecessor_envelopes=history)
    if review.get("policy_consumption_valid") is not True:
        raise ValueError("C132_HOST_POLICY_NOT_CONSUMABLE:" + str(review.get("reason")))
    ledger_path = local_file(cfg["replay_db"], ".sqlite")
    ledger = CandidateSQLiteNonceStore(ledger_path, allowed_root=root, existing_only=True)
    return {"c132_replay_store": ledger, "c132_expected_policy_sha256": cfg["policy_sha256"],
            "c132_policy_predecessors": history}


def submit_pre_from_transaction(*, request_path: str | Path, execution_dir: str | Path,
                                pre_context_dir: str | Path, repo_root: str | Path,
                                approval_id: str, sigma_bundle_path: str | Path,
                                decision_store_dir: str | Path,
                                c132_host_config=None, c132_host_config_sha256=None) -> dict[str, Any]:
    """Submit exact evidence to native PRE after read-only binding checks."""
    from scripts.obsidia_build_pre_approval_cli_v1 import validate_request
    from scripts import obsidia_batch_execution as execution
    from scripts import obsidia_kx108_decision_store as decision_store
    from scripts.obsidia_kx108_pre_execution_evidence_adapter_v0 import (
        translate_pre_execution_evidence_to_tooling_build_state,
    )
    request, envelope, _child = validate_request(request_path, execution_dir, enforce_expiry=True)
    request_root = Path(request_path).resolve().parent
    consumed = request_root / "approval_consumed.once"
    interaction_path = request_root / "approval_interaction_result.json"
    interaction = _load_json(interaction_path) if interaction_path.is_file() else {}
    approval = execution.load_approval_artifact(approval_id, Path(execution_dir))
    approval_ok, approval_reason = execution.verify_approval_artifact(approval)
    approval_bound, binding_reason = execution._validate_approval(approval, envelope)
    request_linked = bool(
        consumed.is_file() and consumed.read_text(encoding="utf-8") == request.get("nonce")
        and interaction.get("status") == "HUMAN_INTERACTIVE_APPROVAL_STORED_AND_NATIVE_VALIDATED"
        and interaction.get("approval_id") == approval_id
        and interaction.get("approval_record_hash") == (approval or {}).get("approval_record_hash")
        and interaction.get("native_structure_valid") is True
        and interaction.get("native_envelope_binding_valid") is True
    )
    if not approval_ok or not approval_bound or not request_linked:
        return {"status": "REFUSED_BEFORE_KERNEL", "kernel_invoked": False,
                "native_authenticated_verdict": False,
                "reason": "APPROVAL_NOT_VALIDLY_LINKED_TO_EXACT_REQUEST",
                "approval_reason": approval_reason or binding_reason,
                "approval_request_linked": request_linked,
                "decision_record_persisted": False, "writer_invoked": False}

    sigma = _load_json(sigma_bundle_path)
    observations = sigma.get("observations") or {}
    observed_binding = observations.get("binding") or {}
    expected_transaction = {
        "proposal_id": request.get("proposal_id"),
        "proposal_hash": request.get("proposal_sha256"),
        "candidate_patch_hash": request.get("candidate_patch_sha256"),
        "batch_execution_id": request.get("batch_execution_id"),
        "child_execution_id": request.get("child_execution_id"),
        "approval_id": approval_id,
        "context_id": request.get("pre_execution_context_id"),
        "context_record_hash": request.get("pre_execution_context_record_hash"),
    }
    mismatches = [key for key, value in expected_transaction.items()
                  if observed_binding.get(key) != value]
    if mismatches or observations.get("status") != "OBSERVED_WITH_UNKNOWN_PROTECTIONS":
        return {"status": "REFUSED_BEFORE_KERNEL", "kernel_invoked": False,
                "native_authenticated_verdict": False,
                "reason": "SIGMA_OBSERVATIONS_NOT_BOUND_OR_NOT_READY",
                "mismatched_fields": mismatches,
                "observation_status": observations.get("status"),
                "decision_record_persisted": False, "writer_invoked": False}

    measurements = sigma.get("measurements") or []
    expected_measurement_bindings = sigma.get("expected_measurement_bindings") or {}
    native_records = observations.get("native_records") or {}
    if (len(measurements) != 9 or not native_records.get("execution_envelope_verified")
            or not native_records.get("approval_verified")
            or not native_records.get("approval_request_verified")
            or not native_records.get("test_result_verified")):
        return {"status": "REFUSED_BEFORE_KERNEL", "kernel_invoked": False,
                "native_authenticated_verdict": False,
                "reason": "REQUIRED_NATIVE_MEASUREMENTS_OR_EVIDENCE_MISSING",
                "measurement_count": len(measurements), "native_records": native_records,
                "decision_record_persisted": False, "writer_invoked": False}

    translated = translate_pre_execution_evidence_to_tooling_build_state(
        batch_execution_id=request["batch_execution_id"],
        child_execution_id=request["child_execution_id"], approval_id=approval_id,
        execution_dir=Path(execution_dir), pre_execution_context_dir=Path(pre_context_dir),
        repo_root=Path(repo_root), rule_measurements=measurements,
        expected_measurement_bindings=expected_measurement_bindings,
    )
    if translated.get("status") != "READY_FOR_KX108_PRE_SUBMISSION":
        return {"status": "REFUSED_BEFORE_KERNEL", "kernel_invoked": False,
                "native_authenticated_verdict": False,
                "reason": "PRE_EVIDENCE_NOT_READY:" + str(translated.get("reason")),
                "translation": translated, "decision_record_persisted": False,
                "writer_invoked": False}
    binding = translated["pre_binding_context"]
    if any((binding.get("execution_authority_hash") != request.get("execution_authority_hash"),
            binding.get("approval_id") != approval_id,
            binding.get("pre_execution_context_id") != request.get("pre_execution_context_id"),
            binding.get("pre_execution_context_record_hash") != request.get("pre_execution_context_record_hash"))):
        return {"status": "REFUSED_BEFORE_KERNEL", "kernel_invoked": False,
                "native_authenticated_verdict": False, "reason": "PRE_BINDING_TRANSACTION_MISMATCH",
                "decision_record_persisted": False, "writer_invoked": False}

    try:
        c132_binding = _load_c132_host_binding(c132_host_config, c132_host_config_sha256,
            excluded_roots=(repo_root, request_root, execution_dir, pre_context_dir, decision_store_dir))
    except (OSError, ValueError, sqlite3.Error) as exc:
        return {"status": "REFUSED_BEFORE_KERNEL", "kernel_invoked": False,
                "native_authenticated_verdict": False,
                "reason": "C132_HOST_BINDING_INVALID:" + str(exc),
                "decision_record_persisted": False, "writer_invoked": False}
    result = decision_store.run_and_persist_kx108_pre_execution_decision(
        translated["pre_tooling_build_state_kwargs"], binding,
        store_dir=Path(decision_store_dir), execution_dir=Path(execution_dir),
        pre_execution_context_dir=Path(pre_context_dir), repo_root=Path(repo_root),
        rule_measurements=measurements,
        expected_measurement_bindings=expected_measurement_bindings,
        **c132_binding,
    )
    record = result.get("record") or {}
    structural, structural_reason = decision_store.verify_kx108_decision_record(record) if record else (False, "NO_RECORD")
    authenticated = bool(result.get("verify_ok") and structural and result.get("decision_record_id"))
    return {
        "status": "AUTHENTICATED_NATIVE_VERDICT" if authenticated else "NATIVE_PRE_RESULT_NOT_AUTHENTICATED",
        "kernel_invoked": bool(result.get("decision_record_id")),
        "kernel_call_count": 1 if result.get("decision_record_id") else 0,
        "native_authenticated_verdict": authenticated,
        "decision_record_id": result.get("decision_record_id"),
        "decision_record_hash": record.get("decision_record_hash"),
        "x108_gate": result.get("x108_gate"), "reason_code": record.get("reason_code"),
        "structural_valid": structural, "structural_reason": structural_reason,
        "authenticity_valid": bool(result.get("verify_ok")),
        "authenticity_reason": result.get("verify_reason"),
        "sigma_measurements_sha256": translated["translation_report"].get("sigma_measurements_sha256"),
        "writer_invoked": False, "target_mutated": False,
        "decision_authority": "KX108_ONLY", "sovereign_allow": False,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="obsidia-p1-admin", description="P1 non-sovereign admin console")
    sub = parser.add_subparsers(dest="area", required=True)
    sub.add_parser("status")

    founder = sub.add_parser("founder").add_subparsers(dest="action", required=True)
    founder.add_parser("review")
    p = founder.add_parser("genesis"); p.add_argument("--registry-db")
    p = founder.add_parser("prepare")
    p.add_argument("--identity", required=True)
    p.add_argument("--constitution-ref", required=True)
    p.add_argument("--key-id", required=True)
    p.add_argument("--scope", required=True)
    p.add_argument("--contract-version", required=True)
    p.add_argument("--source-ref", default="USER_INPUT")
    p.add_argument("--output", required=True)
    p = founder.add_parser("g4p-prepare")
    p.add_argument("--output", required=True)
    p.add_argument("--ttl-seconds", type=int, default=300)
    p = founder.add_parser("g4p-verify")
    p.add_argument("--challenge", required=True); p.add_argument("--response", required=True)
    p.add_argument("--replay-db", required=True)
    p = founder.add_parser("g4p-import")
    p.add_argument("--receipt", required=True); p.add_argument("--receipt-sha256", required=True)
    p.add_argument("--output", required=True)
    p = founder.add_parser("g4q-prepare")
    p.add_argument("--declaration", required=True); p.add_argument("--mandate")
    p.add_argument("--g4p-dir"); p.add_argument("--output", required=True)
    p.add_argument("--fresh-challenge"); p.add_argument("--fresh-response"); p.add_argument("--replay-db")
    p.add_argument("--g4p-receipt"); p.add_argument("--g4p-receipt-sha256")
    p = founder.add_parser("signature-prepare")
    p.add_argument("--declaration", required=True); p.add_argument("--constitution", required=True)
    p.add_argument("--output", required=True); p.add_argument("--lifetime-seconds", type=int, default=3600)
    p = founder.add_parser("signature-import")
    p.add_argument("--dossier", required=True); p.add_argument("--response", required=True); p.add_argument("--output", required=True)
    p = founder.add_parser("signature-verify")
    p.add_argument("--declaration", required=True); p.add_argument("--constitution", required=True)
    p.add_argument("--package", required=True); p.add_argument("--replay-db", required=True); p.add_argument("--output", required=True)
    p = founder.add_parser("signature-consume-g4q")
    p.add_argument("--declaration", required=True); p.add_argument("--package", required=True)
    p.add_argument("--receipt", required=True); p.add_argument("--constitution", required=True)
    p.add_argument("--replay-db", required=True); p.add_argument("--g4p-dir")
    p.add_argument("--output", required=True)
    p = founder.add_parser("g4q-policy-prepare")
    p.add_argument("--policy-body", required=True); p.add_argument("--root-certificate-der", required=True)
    p.add_argument("--output", required=True)
    p = founder.add_parser("g4q-policy-import")
    p.add_argument("--dossier", required=True); p.add_argument("--response", required=True)
    p.add_argument("--output", required=True)
    p = founder.add_parser("g4q-policy-verify-candidate")
    p.add_argument("--policy", required=True)
    p = founder.add_parser("g4q-challenge-prepare")
    p.add_argument("--issuer-id", required=True)
    p.add_argument("--issuer-jurisdiction-ref", required=True)
    p.add_argument("--issuer-certificate-chain", required=True)
    p.add_argument("--policy", required=True)
    p.add_argument("--policy-predecessors", required=True)
    p.add_argument("--replay-db", required=True)
    p.add_argument("--ttl-seconds", type=int, default=300)
    p.add_argument("--output", required=True)
    p = founder.add_parser("g4q-verify")
    p.add_argument("--binding"); p.add_argument("--revocation")
    p.add_argument("--issuer-public-key"); p.add_argument("--expected-nonce")
    p = founder.add_parser("g4q-admit")
    p.add_argument("--evidence-package", required=True); p.add_argument("--policy", required=True)
    p.add_argument("--policy-predecessors", required=True)
    p.add_argument("--challenge", required=True)
    p.add_argument("--expected-nonce", required=True); p.add_argument("--replay-db", required=True)
    p.add_argument("--output", required=True)
    p = founder.add_parser("c875-review")
    p.add_argument("--config", required=True); p.add_argument("--machine-id", required=True)
    p = founder.add_parser("mandate-prepare")
    p.add_argument("--mandate-id", required=True); p.add_argument("--holder", required=True)
    p.add_argument("--function", required=True); p.add_argument("--jurisdiction", required=True)
    p.add_argument("--origin-authority-ref", required=True); p.add_argument("--declaration", required=True)
    p.add_argument("--right", action="append", required=True); p.add_argument("--duty", action="append", required=True)
    p.add_argument("--limit", action="append", required=True); p.add_argument("--delegable-right", action="append", default=[])
    p.add_argument("--delegation-condition", action="append", default=[])
    p.add_argument("--delegable-function", action="append", default=[])
    p.add_argument("--require-delegated-organization-relationship", action="store_true")
    p.add_argument("--delegated-relationship-kind", action="append", default=[])
    p.add_argument("--delegated-organization-ref")
    p.add_argument("--authority-family", default="FUNCTIONAL")
    p.add_argument("--principal-kind", default="INDIVIDUAL")
    p.add_argument("--parent-mandate"); p.add_argument("--valid-from-utc"); p.add_argument("--expires-utc")
    p.add_argument("--validity-kind", choices=["FIXED_TERM", "INDEFINITE"])
    p.add_argument("--organization-binding")
    p.add_argument("--temporal-basis-ref", action="append", default=[])
    p.add_argument("--evidence-ref", action="append", default=[]); p.add_argument("--output", required=True)
    p = founder.add_parser("mandate-resolve")
    p.add_argument("--mandate", required=True); p.add_argument("--identity", required=True)
    p.add_argument("--function", required=True); p.add_argument("--jurisdiction", required=True)
    p.add_argument("--operation", required=True); p.add_argument("--parent-mandate"); p.add_argument("--proof-state")
    p = founder.add_parser("mandate-stage"); p.add_argument("--db", required=True); p.add_argument("--mandate", required=True)
    p = founder.add_parser("mandate-registration-request")
    p.add_argument("--mandate", required=True); p.add_argument("--genesis-transition")
    p.add_argument("--g4q-evidence"); p.add_argument("--origin-authority"); p.add_argument("--output", required=True)
    p = founder.add_parser("mandate-origin-grant-prepare")
    p.add_argument("--mandate", required=True); p.add_argument("--constitution-ref", required=True)
    p.add_argument("--g4p-public-key-id", required=True); p.add_argument("--output", required=True)
    p = founder.add_parser("mandate-registration-receipt-review")
    p.add_argument("--receipt", required=True); p.add_argument("--mandate", required=True)
    p.add_argument("--registry-id", required=True); p.add_argument("--signer-public-key", required=True)
    p.add_argument("--output", required=True)
    p = founder.add_parser("mandate-registration-receipt-lab-emit")
    p.add_argument("--config", required=True); p.add_argument("--db", required=True)
    p.add_argument("--mandate-id", required=True); p.add_argument("--registration-request", required=True)
    p.add_argument("--approval", required=True); p.add_argument("--nonce", required=True)
    p.add_argument("--output", required=True); p.add_argument("--signer-public-key-output", required=True)
    p = founder.add_parser("mandate-inspect"); p.add_argument("--db", required=True); p.add_argument("--mandate-id", required=True)
    p = founder.add_parser("mandate-context-review")
    p.add_argument("--db", required=True); p.add_argument("--mandate-id", required=True)
    p.add_argument("--identity", required=True); p.add_argument("--function", required=True)
    p.add_argument("--jurisdiction", required=True); p.add_argument("--operation", required=True)
    p.add_argument("--context", required=True); p.add_argument("--required-scope", required=True)
    p.add_argument("--output", required=True)
    p = founder.add_parser("mandate-lifecycle-request")
    p.add_argument("--db", required=True); p.add_argument("--mandate-id", required=True)
    p.add_argument("--admin-id", required=True); p.add_argument("--operation", required=True,
        choices=("SUSPEND", "RESTRICT", "REVOKE"))
    p.add_argument("--nonce", required=True); p.add_argument("--payload")
    p.add_argument("--expires-utc"); p.add_argument("--output", required=True)
    p = founder.add_parser("mandate-qualification-request")
    p.add_argument("--db", required=True); p.add_argument("--mandate-id", required=True)
    p.add_argument("--admin-id", required=True); p.add_argument("--bundle", required=True)
    p.add_argument("--nonce", required=True); p.add_argument("--expires-utc")
    p.add_argument("--output", required=True)
    p = founder.add_parser("mandate-anchor-request")
    p.add_argument("--db", required=True); p.add_argument("--registry-id", required=True); p.add_argument("--output", required=True)
    p = founder.add_parser("mandate-anchor-verify")
    p.add_argument("--request", required=True); p.add_argument("--receipt", required=True)
    p.add_argument("--signer-public-key", required=True); p.add_argument("--output", required=True)
    p.add_argument("--config"); p.add_argument("--db")
    p = founder.add_parser("mandate-chain-resolve")
    p.add_argument("--db", required=True); p.add_argument("--mandate-id", required=True)
    p.add_argument("--anchor-request", required=True); p.add_argument("--anchor-verification", required=True)
    p.add_argument("--c655-registration-receipt-review")
    p.add_argument("--g4q-evidence", required=True); p.add_argument("--genesis-transition", required=True)
    p.add_argument("--origin-authority", required=True); p.add_argument("--identity", required=True)
    p.add_argument("--function", required=True); p.add_argument("--jurisdiction", required=True)
    p.add_argument("--operation", required=True); p.add_argument("--output", required=True)
    p = founder.add_parser("mandate-consume")
    p.add_argument("--c875-config", required=True); p.add_argument("--machine-id", required=True)
    p.add_argument("--db", required=True); p.add_argument("--mandate-id", required=True)
    p.add_argument("--identity", required=True)
    p.add_argument("--function", required=True); p.add_argument("--jurisdiction", required=True)
    p.add_argument("--operation", required=True); p.add_argument("--parent-mandate"); p.add_argument("--proof-state")

    trust = sub.add_parser("trust").add_subparsers(dest="action", required=True)
    trust.add_parser("review")
    p = trust.add_parser("inspect"); p.add_argument("--db")
    p = trust.add_parser("history"); p.add_argument("--db", required=True)
    p = trust.add_parser("prepare"); p.add_argument("--request", required=True); p.add_argument("--output", required=True)
    p = trust.add_parser("validate"); p.add_argument("--request", required=True)
    p = trust.add_parser("lab-init"); p.add_argument("--config", required=True); p.add_argument("--db", required=True)
    p = trust.add_parser("lab-prepare"); p.add_argument("--config", required=True); p.add_argument("--db", required=True); p.add_argument("--request", required=True); p.add_argument("--certificate", required=True)
    p = trust.add_parser("register"); p.add_argument("--config", required=True); p.add_argument("--db", required=True); p.add_argument("--request", required=True); p.add_argument("--certificate", required=True)
    p = trust.add_parser("read"); p.add_argument("--config", required=True); p.add_argument("--db", required=True); p.add_argument("--anchor-id", required=True)
    for name in ("suspend", "revoke"):
        p = trust.add_parser(name); p.add_argument("--config", required=True); p.add_argument("--db", required=True); p.add_argument("--anchor-id", required=True); p.add_argument("--approval", required=True)
    p = trust.add_parser("verify"); p.add_argument("--config", required=True); p.add_argument("--db", required=True)

    verifier = sub.add_parser("verifier").add_subparsers(dest="action", required=True)
    p = verifier.add_parser("review"); p.add_argument("--bundle", required=True)
    p = verifier.add_parser("prepare"); p.add_argument("--verifier-id", required=True); p.add_argument("--machine-id", required=True); p.add_argument("--scope", default="TOOLING_BUILD_RULE_MEASUREMENTS"); p.add_argument("--output", required=True)
    p = verifier.add_parser("measurement-challenge")
    p.add_argument("--measurement", required=True); p.add_argument("--execution-authority-hash", required=True)
    p.add_argument("--pre-context-id", required=True); p.add_argument("--pre-context-record-hash", required=True)
    p.add_argument("--output", required=True)
    p = verifier.add_parser("measurement-review")
    p.add_argument("--measurement", required=True); p.add_argument("--challenge", required=True)
    p.add_argument("--bundle", required=True)
    p.add_argument("--replay-db")
    p.add_argument("--lab-policy", help="Synthetic lab-only policy; cannot establish production trust")
    for name in ("register", "suspend", "revoke"):
        p = verifier.add_parser(name); p.add_argument("--request-id", required=True)

    sigma = sub.add_parser("sigma").add_subparsers(dest="action", required=True)
    sigma.add_parser("review")
    p = sigma.add_parser("prepare"); p.add_argument("--output", required=True)
    p = sigma.add_parser("qualification-dossiers"); p.add_argument("--output-dir", required=True)
    p = sigma.add_parser("validate"); p.add_argument("--approval", required=True)
    p = sigma.add_parser("collect")
    for name in ("context-id", "context-record-hash", "batch-execution-id", "child-execution-id",
                 "proposal-id", "proposal-hash",
                 "execution-dir", "pre-context-dir", "test-results-dir", "output"):
        p.add_argument("--" + name, required=True)
    p.add_argument("--approval-id")
    p.add_argument("--test-result-id")
    p.add_argument("--approved-scope", action="append", required=True)
    p.add_argument("--approval-request")
    for name in ("register", "revoke"):
        p = sigma.add_parser(name); p.add_argument("--request-id", required=True)

    writer = sub.add_parser("writer").add_subparsers(dest="action", required=True)
    p = writer.add_parser("preflight"); p.add_argument("--target"); p.add_argument("--repo-root"); p.add_argument("--system-observation", action="store_true")
    p = writer.add_parser("isolation-candidate"); p.add_argument("--output", required=True)
    for name in ("account-plan", "deploy-plan", "ipc-plan", "acl-verify", "restore-plan"):
        p = writer.add_parser(name)
        if name == "acl-verify":
            p.add_argument("--initial")
            p.add_argument("--observed")
        if name == "restore-plan":
            p.add_argument("--manifest")
            p.add_argument("--backup-file")

    build = sub.add_parser("build").add_subparsers(dest="action", required=True)
    p = build.add_parser("review"); p.add_argument("--request", required=True); p.add_argument("--execution-dir", required=True)
    pre = sub.add_parser("pre"); pre.add_argument("action", choices=["status", "submit"]); pre.add_argument("--store")
    pre.add_argument("--request"); pre.add_argument("--execution-dir"); pre.add_argument("--pre-context-dir")
    pre.add_argument("--repo-root"); pre.add_argument("--approval-id"); pre.add_argument("--sigma-bundle")
    pre.add_argument("--c132-host-config"); pre.add_argument("--c132-host-config-sha256")
    post = sub.add_parser("post"); post.add_argument("action", choices=["status"]); post.add_argument("--store")

    transaction = sub.add_parser("transaction").add_subparsers(dest="action", required=True)
    p = transaction.add_parser("spine")
    p.add_argument("--events", required=True, help="JSON array of authentic events; absent stages remain absent")
    p.add_argument("--output", required=True)

    c132 = sub.add_parser("c132", help="Candidate C132 checkpoint and external witness evidence")
    c132_actions = c132.add_subparsers(dest="action", required=True)
    p = c132_actions.add_parser("checkpoint-export")
    p.add_argument("--db", required=True); p.add_argument("--output", required=True)
    p = c132_actions.add_parser("witness-request")
    p.add_argument("--db", required=True); p.add_argument("--output", required=True)
    p.add_argument("--previous-receipt")
    p.add_argument("--c675-request"); p.add_argument("--c675-receipt")
    p = c132_actions.add_parser("witness-review")
    p.add_argument("--checkpoint", required=True); p.add_argument("--receipt", required=True)
    p.add_argument("--witness-public-key", required=True); p.add_argument("--previous-receipt")
    p.add_argument("--output", required=True)

    contextual_rule = sub.add_parser("contextual-rule").add_subparsers(dest="action", required=True)
    p = contextual_rule.add_parser("declare")
    p.add_argument("--rule", required=True, help="Closed-schema contextual rule JSON")
    p.add_argument("--output", required=True)
    p = contextual_rule.add_parser("consume")
    p.add_argument("--rule", required=True); p.add_argument("--context", required=True)
    p.add_argument("--mode", choices=["production", "laboratory"], default="production")
    p.add_argument("--output", required=True)
    p = contextual_rule.add_parser("lifecycle")
    p.add_argument("--rule", required=True); p.add_argument("--event-action", choices=["SUSPEND", "REVOKE", "CONTEST"], required=True)
    p.add_argument("--event-ref", required=True); p.add_argument("--authority-ref", required=True)
    p.add_argument("--evidence", required=True, help="JSON array of evidence references")
    p.add_argument("--output", required=True)

    constitution = sub.add_parser(
        "constitution",
        help="Invoke a fixed native P1 constitutional producer/consumer in candidate mode",
    ).add_subparsers(dest="action", required=True)
    p = constitution.add_parser("evaluate")
    p.add_argument("--operation", required=True, choices=[
        "information-flow", "charter-acceptance", "individual-rights",
        "charter-compatibility", "serious-harm", "c875-review-route",
        "enhanced-traceability", "minimal-context", "contextual-scope",
        "jurisdiction-exit", "jurisdiction-exit-lifecycle", "organization-jurisdiction",
        "organization-decision", "organization-mandate", "organization-role-mandate",
        "organization-action-review",
        "causal-responsibility", "transaction-causal-trace", "action-effect-build",
        "action-effect-verify", "passive-signal", "active-hold-request",
        "scoped-active-hold", "external-report-receive", "external-report-qualify",
        "external-report-route", "external-report-dispose", "external-report-verify",
        "error-correction", "contextual-review", "representation-classify",
        "context-envelope", "preserve-referent-boundaries", "typed-indicator",
        "article5-prohibition-review", "article19-dimension-vector", "article44-economic-right",
        "timestamped-document", "timestamp-request-prepare",
        "c675-timestamp-request-prepare",
        "timestamped-c675-seal",
        "doctrine-boundary",
        "governance-transition-prepare", "governance-transition-verify",
    ])
    p.add_argument("--request", required=True, help="JSON object passed to the selected native contract")
    p.add_argument("--output", required=True, help="New output path; existing files are never overwritten")

    create = sub.add_parser("create").add_subparsers(dest="action", required=True)
    p = create.add_parser("prepare")
    for name in ("root", "target", "content", "patch", "proposal-file", "proposal-id", "proposal-sha256", "batch-id", "child-id", "execution-dir", "pre-context-dir", "policy-id"):
        p.add_argument("--" + name, required=True)
    p.add_argument("--output")
    p = create.add_parser("review"); p.add_argument("--bundle", required=True)

    args = parser.parse_args(argv)
    try:
        if args.area == "status": out = status_snapshot()
        elif args.area == "founder":
            if args.action == "genesis":
                from scripts.obsidia_p1_genesis_g4q_v1 import native_convergence_status
                out = genesis_review()
                out["native_convergence"] = native_convergence_status(
                    registry_db=args.registry_db, physical_witness_claim=PHYSICAL_WITNESS_CLAIM)
            elif args.action == "prepare":
                from scripts.obsidia_founder_genesis_candidate_v1 import prepare_constituent_declaration
                candidate = prepare_constituent_declaration(
                    declared_identity_id=args.identity,
                    constitution_ref=args.constitution_ref,
                    g4p_public_key_id=args.key_id,
                    constituent_scope=args.scope,
                    contract_version=args.contract_version,
                    source_ref=args.source_ref,
                )
                candidate["candidate_artifact_path"] = str(_write_candidate_json(args.output, candidate))
                out = candidate
            elif args.action == "g4p-prepare":
                from scripts.obsidia_p1_genesis_g4q_v1 import prepare_fresh_g4p_challenge
                out = prepare_fresh_g4p_challenge(output_path=args.output, ttl_seconds=args.ttl_seconds)
            elif args.action == "g4p-verify":
                from scripts.obsidia_p1_genesis_g4q_v1 import verify_fresh_g4p_response
                out = verify_fresh_g4p_response(challenge_path=args.challenge,
                    response_path=args.response, replay_db=args.replay_db)
            elif args.action == "g4p-import":
                from scripts.obsidia_p1_genesis_g4q_v1 import import_g4p_possession_receipt
                out = import_g4p_possession_receipt(
                    receipt_path=args.receipt, expected_sha256=args.receipt_sha256)
                out["candidate_artifact_path"] = str(_write_candidate_json(args.output, out))
            elif args.action == "signature-prepare":
                from scripts.obsidia_founder_constituent_signature_v1 import prepare_constituent_signature_dossier
                g4p_response_path = DOWNLOADS / "G4Q_Q3_RECOVERED_G4P_PUBLIC" / "OBSIDURE_G4P_FOUNDER_CHALLENGE_RESPONSE.json"
                g4p_response = _load_json(g4p_response_path)
                if g4p_response.get("schema") != "OBSIDIA_G4P_FOUNDER_CHALLENGE_RESPONSE_V1":
                    raise ValueError("NATIVE_G4P_PUBLIC_CERTIFICATE_SOURCE_INVALID")
                der = base64.b64decode(g4p_response.get("public_certificate_der_base64", ""), validate=True)
                out = prepare_constituent_signature_dossier(
                    declaration=_load_json(args.declaration), constitution_path=args.constitution,
                    public_certificate_der=der, lifetime_seconds=args.lifetime_seconds)
                out["candidate_artifact_path"] = str(_write_new_candidate_json(args.output, out))
            elif args.action == "signature-import":
                from scripts.obsidia_founder_constituent_signature_v1 import import_constituent_signature
                out = import_constituent_signature(
                    dossier=_load_json(args.dossier), response=_load_json(args.response))
                out["candidate_artifact_path"] = str(_write_new_candidate_json(args.output, out))
            elif args.action == "signature-verify":
                from scripts.obsidia_founder_constituent_signature_v1 import verify_constituent_signature
                package = _load_json(args.package)
                if package.get("schema") != "OBSIDIA_FOUNDER_CONSTITUENT_SIGNATURE_PACKAGE_V1":
                    raise ValueError("CONSTITUENT_SIGNATURE_PACKAGE_REQUIRED")
                out = verify_constituent_signature(
                    declaration=_load_json(args.declaration), constitution_path=args.constitution,
                    dossier=package.get("dossier"), response=package.get("response"),
                    replay_db=args.replay_db, consume_nonce=True)
                out["candidate_artifact_path"] = str(_write_new_candidate_json(args.output, out))
            elif args.action == "signature-consume-g4q":
                from scripts.obsidia_p1_genesis_g4q_v1 import prepare_genesis_g4q_transition
                declaration = _load_json(args.declaration)
                package = _load_json(args.package)
                if package.get("schema") != "OBSIDIA_FOUNDER_CONSTITUENT_SIGNATURE_PACKAGE_V1":
                    raise ValueError("CONSTITUENT_SIGNATURE_PACKAGE_REQUIRED")
                out = prepare_genesis_g4q_transition(
                    declaration=declaration,
                    g4p_dir=args.g4p_dir or (DOWNLOADS / "G4Q_Q3_RECOVERED_G4P_PUBLIC"),
                    constituent_signature_dossier=package.get("dossier"),
                    constituent_signature_response=package.get("response"),
                    constituent_signature_receipt=_load_json(args.receipt),
                    constitution_path=args.constitution,
                    constituent_signature_replay_db=args.replay_db)
                out["candidate_artifact_path"] = str(_write_new_candidate_json(args.output, out))
            elif args.action == "g4q-policy-prepare":
                from scripts.obsidia_p1_genesis_g4q_v1 import prepare_g4q_constituent_policy_signature_dossier
                out = prepare_g4q_constituent_policy_signature_dossier(
                    policy_body=_load_json(args.policy_body),
                    root_certificate_der=Path(args.root_certificate_der).read_bytes())
                out["candidate_artifact_path"] = str(_write_new_candidate_json(args.output, out))
            elif args.action == "g4q-policy-import":
                from scripts.obsidia_p1_genesis_g4q_v1 import import_g4q_constituent_policy_signature
                out = import_g4q_constituent_policy_signature(
                    dossier=_load_json(args.dossier), response=_load_json(args.response))
                out["candidate_artifact_path"] = str(_write_new_candidate_json(args.output, out))
            elif args.action == "g4q-policy-verify-candidate":
                from scripts.obsidia_p1_genesis_g4q_v1 import verify_constituent_policy_candidate
                wrapper = _load_json(args.policy)
                policy = wrapper.get("policy") if wrapper.get("schema") == "OBSIDIA_G4Q_SIGNED_CONSTITUENT_POLICY_CANDIDATE_V1" else wrapper
                out = verify_constituent_policy_candidate(policy)
            elif args.action == "g4q-prepare":
                from scripts.obsidia_p1_genesis_g4q_v1 import prepare_genesis_g4q_transition
                declaration = _load_json(args.declaration)
                mandate = _load_json(args.mandate) if args.mandate else None
                if bool(args.g4p_receipt) != bool(args.g4p_receipt_sha256):
                    raise ValueError("G4P_RECEIPT_PATH_AND_EXPECTED_HASH_REQUIRED")
                out = prepare_genesis_g4q_transition(declaration=declaration, mandate=mandate,
                    g4p_dir=args.g4p_dir or (Path.home() / "Downloads" / "G4Q_Q3_RECOVERED_G4P_PUBLIC"),
                    fresh_challenge_path=args.fresh_challenge,
                    fresh_response_path=args.fresh_response,
                    replay_db=args.replay_db,
                    g4p_receipt_path=args.g4p_receipt,
                    g4p_receipt_sha256=args.g4p_receipt_sha256)
                out["candidate_artifact_path"] = str(_write_candidate_json(args.output, out))
            elif args.action == "g4q-verify":
                from scripts.obsidia_p1_genesis_g4q_v1 import inspect_g4q_proofs
                out = inspect_g4q_proofs(binding_path=args.binding, revocation_path=args.revocation,
                    issuer_public_key_path=args.issuer_public_key, expected_nonce=args.expected_nonce)
            elif args.action == "g4q-challenge-prepare":
                from scripts.obsidia_p1_genesis_g4q_v1 import (
                    G4QCandidateNonceStore, prepare_g4q_identity_key_challenge,
                )
                policy_wrapper = _load_json(args.policy)
                policy = (policy_wrapper.get("policy")
                    if policy_wrapper.get("schema") == "OBSIDIA_G4Q_SIGNED_CONSTITUENT_POLICY_CANDIDATE_V1"
                    else policy_wrapper)
                issuer_chain = _load_json(args.issuer_certificate_chain)
                chain = issuer_chain.get("issuer_certificate_chain_der_base64")
                if type(chain) is not list:
                    raise ValueError("G4Q_ISSUER_CERTIFICATE_CHAIN_LIST_REQUIRED")
                predecessors = _load_json_list(args.policy_predecessors)
                store = G4QCandidateNonceStore(args.replay_db,
                    allowed_root=G4Q_LAB_ROOT / "g4q_candidate_replay")
                out = prepare_g4q_identity_key_challenge(
                    issuer_id=args.issuer_id,
                    issuer_jurisdiction_ref=args.issuer_jurisdiction_ref,
                    issuer_certificate_chain_der_base64=chain,
                    policy=policy, policy_predecessor_envelopes=predecessors,
                    replay_store=store, ttl_seconds=args.ttl_seconds)
                out["candidate_artifact_path"] = str(_write_candidate_json(args.output, out))
            elif args.action == "g4q-admit":
                from scripts.obsidia_p1_genesis_g4q_v1 import (
                    G4QCandidateNonceStore, verify_g4q_evidence_candidate,
                )
                package = _load_json(args.evidence_package)
                policy_wrapper = _load_json(args.policy)
                policy = (policy_wrapper.get("policy")
                    if policy_wrapper.get("schema") == "OBSIDIA_G4Q_SIGNED_CONSTITUENT_POLICY_CANDIDATE_V1"
                    else policy_wrapper)
                policy_predecessors = _load_json_list(args.policy_predecessors)
                challenge_wrapper = _load_json(args.challenge)
                challenge = (challenge_wrapper.get("challenge")
                    if challenge_wrapper.get("schema") == "OBSIDIA_G4Q_CHALLENGE_PREPARATION_RESULT_V1"
                    else challenge_wrapper)
                store = G4QCandidateNonceStore(args.replay_db,
                    allowed_root=G4Q_LAB_ROOT / "g4q_candidate_replay")
                out = verify_g4q_evidence_candidate(package, expected_nonce=args.expected_nonce,
                    policy=policy, policy_predecessor_envelopes=policy_predecessors,
                    trusted_constituent_root_sha256=None, challenge=challenge,
                    challenge_store=store)
                if out.get("cryptographic_validity") is True and out.get("issuer_policy_recognized") is True:
                    out = verify_g4q_evidence_candidate(package, expected_nonce=args.expected_nonce,
                        policy=policy, policy_predecessor_envelopes=policy_predecessors,
                        trusted_constituent_root_sha256=None,
                        replay_store=store, challenge=challenge,
                        challenge_store=store)
                out["evidence_package_path"] = str(Path(args.evidence_package).resolve())
                out["evidence_package_file_sha256"] = _sha(Path(args.evidence_package).read_bytes())
                out["policy_path"] = str(Path(args.policy).resolve())
                out["policy_file_sha256"] = _sha(Path(args.policy).read_bytes())
                out["candidate_artifact_path"] = str(_write_candidate_json(args.output, out))
            elif args.action == "c875-review":
                from scripts.obsidia_p1_genesis_g4q_v1 import review_c875_peer
                out = review_c875_peer(args.config, args.machine_id)
            elif args.action == "mandate-prepare":
                from scripts.obsidia_founder_genesis_candidate_v1 import prepare_authority_mandate
                declaration = _load_json(args.declaration)
                parent = _load_json(args.parent_mandate) if args.parent_mandate else None
                candidate = prepare_authority_mandate(
                    mandate_id=args.mandate_id, holder_id=args.holder, function=args.function,
                    jurisdiction=args.jurisdiction, rights=args.right, duties=args.duty,
                    limits=args.limit, origin_authority_ref=args.origin_authority_ref,
                    source_declaration_sha256=str(declaration.get("provenance", {}).get("payload_sha256") or ""),
                    provenance_refs=args.evidence_ref, parent_mandate=parent,
                    delegable_rights=args.delegable_right,
                    delegable_functions=args.delegable_function,
                    delegation_conditions=args.delegation_condition,
                    valid_from_utc=args.valid_from_utc, expires_utc=args.expires_utc,
                    validity_kind=args.validity_kind,
                    temporal_basis_refs=args.temporal_basis_ref,
                    organization_binding=_load_json(args.organization_binding) if args.organization_binding else None,
                    delegated_relationship_required=args.require_delegated_organization_relationship,
                    delegated_relationship_kinds=args.delegated_relationship_kind,
                    delegated_organization_ref=args.delegated_organization_ref,
                    authority_family=args.authority_family, principal_kind=args.principal_kind)
                candidate["candidate_artifact_path"] = str(_write_candidate_json(args.output, candidate))
                out = candidate
            elif args.action == "mandate-registration-request":
                from scripts.obsidia_p1_authority_registry_extension_v1 import prepare_mandate_registration_request
                out = prepare_mandate_registration_request(
                    _load_json(args.mandate),
                    g4q_evidence=_load_json(args.g4q_evidence) if args.g4q_evidence else None,
                    genesis_transition=_load_json(args.genesis_transition) if args.genesis_transition else None,
                    origin_authority=_load_json(args.origin_authority) if args.origin_authority else None)
                out["candidate_artifact_path"] = str(_write_candidate_json(args.output, out))
            elif args.action == "mandate-origin-grant-prepare":
                from scripts.obsidia_p1_authority_registry_extension_v1 import (
                    prepare_c655_genesis_origin_grant_declaration,
                )
                out = prepare_c655_genesis_origin_grant_declaration(
                    _load_json(args.mandate), constitution_ref=args.constitution_ref,
                    g4p_public_key_id=args.g4p_public_key_id)
                out["candidate_artifact_path"] = str(_write_candidate_json(args.output, out))
            elif args.action == "mandate-registration-receipt-review":
                from scripts.obsidia_p1_authority_registry_extension_v1 import verify_c655_mandate_registration_receipt
                out = verify_c655_mandate_registration_receipt(
                    _load_json(args.receipt), _load_json(args.mandate),
                    expected_registry_id=args.registry_id,
                    signer_public_key_path=args.signer_public_key)
                out["verification_artifact_path"] = str(_write_candidate_json(args.output, out))
            elif args.action == "mandate-registration-receipt-lab-emit":
                from scripts.obsidia_p1_authority_registry_extension_v1 import (
                    emit_c655_mandate_registration_receipt_lab, read_candidate_mandate,
                )
                config, db, registry, _c655, _c675, _anchor = _load_lab_components(args.config, args.db)
                stored = read_candidate_mandate(db, args.mandate_id)
                mandate = stored.get("mandate") if stored.get("status") == "CANDIDATE_STORED_UNANCHORED" else None
                if type(mandate) is not dict:
                    raise ValueError("C655_LAB_REGISTRATION_REQUIRES_STAGED_CANDIDATE")
                emission = emit_c655_mandate_registration_receipt_lab(
                    db, args.mandate_id, registration_request=_load_json(args.registration_request),
                    registry=registry, registry_id=str(config["registry_id"]), nonce=args.nonce,
                    approval=_load_json(args.approval), registrar_id="LAB_ONLY:" + str(registry.trust.admin_id))
                receipt_path = Path(args.signer_public_key_output).resolve()
                receipt_path.parent.mkdir(parents=True, exist_ok=True)
                receipt_path.write_text(emission["registrar_public_key_pem"], encoding="ascii")
                emission["registrar_public_key_path"] = str(receipt_path)
                emission["candidate_artifact_path"] = str(_write_candidate_json(args.output, emission))
                out = emission
            elif args.action == "mandate-resolve":
                from scripts.obsidia_founder_genesis_candidate_v1 import resolve_authority_mandate
                mandate = _load_json(args.mandate)
                parent = _load_json(args.parent_mandate) if args.parent_mandate else None
                proofs = _load_json(args.proof_state) if args.proof_state else {}
                out = resolve_authority_mandate(mandate, identity=args.identity,
                    function=args.function, jurisdiction=args.jurisdiction,
                    operation=args.operation, proof_state=proofs, parent_mandate=parent,
                    c655_lifecycle=proofs.get("c655_lifecycle"),
                    organization_relation_evidence_reviews=proofs.get(
                        "organization_relation_evidence_reviews"))
            elif args.action == "mandate-stage":
                from scripts.obsidia_p1_authority_registry_extension_v1 import stage_candidate_mandate
                out = stage_candidate_mandate(args.db, _load_json(args.mandate),
                    stored_utc=datetime.now(timezone.utc).isoformat())
            elif args.action == "mandate-inspect":
                from scripts.obsidia_p1_authority_registry_extension_v1 import read_candidate_mandate
                out = read_candidate_mandate(args.db, args.mandate_id)
            elif args.action == "mandate-context-review":
                from scripts.obsidia_p1_vertical_convergence_v1 import (
                    prepare_constitutional_context_handoff, resolve_c655_candidate_hat,
                )
                hat = resolve_c655_candidate_hat(db_path=args.db, mandate_id=args.mandate_id,
                    identity=args.identity, function=args.function,
                    jurisdiction=args.jurisdiction, operation=args.operation)
                out = prepare_constitutional_context_handoff(
                    context_input=_load_json(args.context), required_scope=args.required_scope,
                    c655_hat_context=hat)
                out["candidate_artifact_path"] = str(_write_candidate_json(args.output, out))
            elif args.action == "mandate-lifecycle-request":
                from scripts.obsidia_p1_authority_registry_extension_v1 import prepare_mandate_lifecycle_approval_request_lab
                expires_utc = args.expires_utc or (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()
                out = prepare_mandate_lifecycle_approval_request_lab(
                    args.db, args.mandate_id, operation=args.operation, nonce=args.nonce,
                    admin_id=args.admin_id,
                    payload=_load_json(args.payload) if args.payload else {},
                    expires_utc=expires_utc)
                out["candidate_artifact_path"] = str(_write_candidate_json(args.output, out))
            elif args.action == "mandate-qualification-request":
                from scripts.obsidia_p1_authority_registry_extension_v1 import (
                    build_mandate_qualification_snapshot,
                    prepare_mandate_lifecycle_approval_request_lab,
                )
                bundle = _load_json(args.bundle)
                if type(bundle) is not dict or set(bundle) != {
                        "qualification", "policy", "evidence_reviews", "evaluated_at_utc"}:
                    raise ValueError("C655_QUALIFICATION_BUNDLE_SCHEMA_INVALID")
                payload = build_mandate_qualification_snapshot(args.db, args.mandate_id,
                    qualification=bundle["qualification"], policy=bundle["policy"],
                    evidence_reviews=bundle["evidence_reviews"],
                    evaluated_at_utc=bundle["evaluated_at_utc"], laboratory=True)
                expires_utc = args.expires_utc or (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()
                out = prepare_mandate_lifecycle_approval_request_lab(args.db, args.mandate_id,
                    operation="QUALIFICATION_UPDATE", nonce=args.nonce,
                    admin_id=args.admin_id, payload=payload, expires_utc=expires_utc)
                out["candidate_artifact_path"] = str(_write_candidate_json(args.output, out))
            elif args.action == "mandate-anchor-request":
                from scripts.obsidia_p1_authority_registry_extension_v1 import prepare_c675_anchor_request
                out = prepare_c675_anchor_request(args.db, args.registry_id)
                out["candidate_artifact_path"] = str(_write_candidate_json(args.output, out))
            elif args.action == "mandate-anchor-verify":
                from scripts.obsidia_p1_authority_registry_extension_v1 import verify_c675_mandate_anchor
                if bool(args.config) != bool(args.db):
                    raise ValueError("C675_NATIVE_CHAIN_REVIEW_REQUIRES_BOTH_CONFIG_AND_C655_DB")
                c655_registry = c675_service = None
                if args.config and args.db:
                    _config, _db, c655_registry, _c655, _c675, c675_service = _load_lab_components(args.config, args.db)
                out = verify_c675_mandate_anchor(_load_json(args.request), _load_json(args.receipt),
                    signer_public_key_path=args.signer_public_key,
                    c655_registry=c655_registry, c675_anchor_service=c675_service)
                out["verification_artifact_path"] = str(_write_candidate_json(args.output, out))
            elif args.action == "mandate-chain-resolve":
                from scripts.obsidia_p1_authority_registry_extension_v1 import list_candidate_mandates, read_candidate_mandate
                from scripts.obsidia_p1_vertical_convergence_v1 import resolve_c875_mandate_chain
                listed = list_candidate_mandates(args.db)
                records = [read_candidate_mandate(args.db, item.get("mandate_id"))
                           for item in listed.get("mandates", [])]
                out = resolve_c875_mandate_chain(mandate_records=records,
                    c675_request=_load_json(args.anchor_request),
                    c675_anchor_verification=_load_json(args.anchor_verification),
                    c655_registration_receipt_review=_load_json(args.c655_registration_receipt_review)
                        if args.c655_registration_receipt_review else None,
                    g4q_evidence=_load_json(args.g4q_evidence),
                    genesis_transition=_load_json(args.genesis_transition),
                    origin_authority=_load_json(args.origin_authority),
                    identity=args.identity, function=args.function,
                    jurisdiction=args.jurisdiction, operation=args.operation)
                out["c655_candidate_list_status"] = listed.get("status")
                out["verification_artifact_path"] = str(_write_candidate_json(args.output, out))
            elif args.action == "mandate-consume":
                from scripts.obsidia_p1_genesis_g4q_v1 import consume_mandate_candidate, review_c875_peer
                from scripts.obsidia_p1_authority_registry_extension_v1 import read_candidate_mandate
                stored = read_candidate_mandate(args.db, args.mandate_id)
                mandate = stored.get("mandate")
                parent = _load_json(args.parent_mandate) if args.parent_mandate else None
                proofs = _load_json(args.proof_state) if args.proof_state else {}
                c875_state = review_c875_peer(args.c875_config, args.machine_id)
                out = consume_mandate_candidate(c875_state, mandate,
                    identity=args.identity, function=args.function,
                    jurisdiction=args.jurisdiction, operation=args.operation,
                    proof_state=proofs, parent_mandate=parent)
                out["c655_candidate_record_status"] = stored.get("status")
            else: out = founder_review()
        elif args.area == "trust":
            if args.action in {"review", "inspect"}: out = trust_review(db_path=getattr(args, "db", None))
            elif args.action == "history": out = read_registry_history(args.db)
            elif args.action == "prepare": out = prepare_authority_request(kind="G4Q_ENROLLMENT", request_path=args.request, output_path=args.output)
            elif args.action == "validate": out = validate_authority_request(args.request)
            elif args.action == "lab-init": out = lab_registry_initialize(args.config, args.db)
            elif args.action == "lab-prepare": out = lab_registry_prepare(args.config, args.db, args.request, args.certificate)
            elif args.action == "register": out = lab_registry_register(args.config, args.db, args.request, args.certificate)
            elif args.action == "read": out = lab_registry_read(args.config, args.db, args.anchor_id)
            elif args.action == "suspend": out = lab_registry_suspend(args.config, args.db, args.anchor_id, args.approval)
            elif args.action == "revoke": out = lab_registry_revoke(args.config, args.db, args.anchor_id, args.approval)
            elif args.action == "verify": out = lab_registry_verify(args.config, args.db)
        elif args.area == "verifier":
            if args.action == "review": out = verifier_review(args.bundle)
            elif args.action == "prepare": out = prepare_verifier_request(verifier_id=args.verifier_id, machine_id=args.machine_id, scope=args.scope, output_path=args.output)
            elif args.action == "measurement-challenge":
                out = prepare_measurement_attestation_challenge(measurement_path=args.measurement,
                    execution_authority_hash=args.execution_authority_hash, pre_context_id=args.pre_context_id,
                    pre_context_record_hash=args.pre_context_record_hash, output_path=args.output)
            elif args.action == "measurement-review":
                out = review_measurement_attestation(measurement_path=args.measurement,
                    challenge_path=args.challenge, bundle_path=args.bundle, replay_db_path=args.replay_db,
                    trust_policy=_load_json(args.lab_policy) if args.lab_policy else None)
            else: out = authority_mutation_gate("C132_VERIFIER_" + args.action.upper())
        elif args.area == "sigma":
            if args.action == "review": out = sigma_review()
            elif args.action == "prepare": out = prepare_sigma_request(args.output)
            elif args.action == "qualification-dossiers":
                from scripts.obsidia_tooling_build_rule_candidates_v1 import build_tooling_build_atomic_qualification_packets
                packets = build_tooling_build_atomic_qualification_packets()
                root = Path(args.output_dir).resolve()
                written = []
                for packet in packets:
                    target = root / (packet["rule_id"].lower() + ".json")
                    written.append(str(_write_candidate_json(target, packet)))
                out = {"schema": "P1_TOOLING_BUILD_ATOMIC_QUALIFICATION_SET_V1",
                       "status": "CANDIDATE_REVIEW_REQUIRED", "packet_count": len(written),
                       "packet_paths": written, "registry_mutated": False,
                       "sovereign_authority": False, "decision_authority": "KX108_ONLY"}
            elif args.action == "validate": out = validate_sigma_approval(args.approval)
            elif args.action == "collect":
                out = collect_sigma_native_measurements(
                    context_id=args.context_id, context_record_hash=args.context_record_hash,
                    batch_execution_id=args.batch_execution_id, child_execution_id=args.child_execution_id,
                    approval_id=args.approval_id, test_result_id=args.test_result_id,
                    proposal_id=args.proposal_id, proposal_hash=args.proposal_hash,
                    approved_scope=args.approved_scope, execution_dir=args.execution_dir,
                    pre_context_dir=args.pre_context_dir, test_results_dir=args.test_results_dir,
                    approval_request_path=args.approval_request, output_path=args.output)
            else: out = authority_mutation_gate("SIGMA_" + args.action.upper())
        elif args.area == "writer":
            if args.action == "preflight": out = writer_preflight(args.target, args.repo_root, system_observation=args.system_observation)
            elif args.action == "isolation-candidate":
                from scripts.obsidia_windows_acl_scope_v1 import EXPECTED_GOVERNED_ROOT, EXPECTED_GOVERNED_SUBDIRS
                candidate = {
                    "schema": "OBSIDIA_GOVERNED_WRITER_ISOLATION_CANDIDATE_V1",
                    "status": "CANDIDATE_CONFIGURATION_ONLY",
                    "target_root": EXPECTED_GOVERNED_ROOT,
                    "allowed_subdirectories": sorted(EXPECTED_GOVERNED_SUBDIRS),
                    "service_identity": "UNASSIGNED_REQUIRES_AUTHORIZED_PROVISIONING",
                    "effective_acl_snapshot": None,
                    "writer_enabled": False,
                    "service_provisioned": False,
                    "ipc_enabled": False,
                    "host_permissions_changed": False,
                    "repository_root_write_allowed": False,
                    "direct_write_fallback": False,
                    "requires_pre_authentic_allow": True,
                    "requires_same_transaction_binding": True,
                    "requires_sealed_rollback_evidence": True,
                    "requires_post_allow_or_rollback": True,
                    "os_isolation_verified": False,
                    "sovereign_activation": False,
                    "decision_authority": "KX108_ONLY",
                }
                candidate["candidate_artifact_path"] = str(_write_candidate_json(args.output, candidate))
                out = candidate
            elif args.action == "acl-verify" and args.initial and args.observed:
                from scripts.obsidia_windows_acl_scope_v1 import compare_acl_snapshots
                before, after = _load_json(args.initial), _load_json(args.observed)
                ok, reason = compare_acl_snapshots(before, after)
                out = {"status": "EXACT_MATCH" if ok else "HOLD", "reason": reason,
                       "mutation_performed": False, "os_isolation_authorized": False}
            elif args.action == "restore-plan" and args.manifest and args.backup_file:
                manifest = _load_json(args.manifest)
                backup = Path(args.backup_file).read_bytes()
                expected = str(Path(os.environ.get("ProgramData", r"C:\ProgramData")) / "Obsidia" / "GovernedWriter")
                ok = bool(manifest.get("deployment_id") and manifest.get("icacls_backup_sha256")
                          and manifest.get("initial_sddl_map")
                          and Path(str(manifest.get("target_root", ""))).resolve() == Path(expected).resolve()
                          and _sha(backup) == str(manifest.get("icacls_backup_sha256", "")).lower())
                reason = "C850_BACKUP_MANIFEST_AND_SHA256_VALID" if ok else "C850_BACKUP_MANIFEST_TARGET_OR_SHA256_INVALID"
                out = {"status": "BACKUP_VERIFIED" if ok else "HOLD", "reason": reason,
                       "rollback": writer_plan(args.action)["plan"], "mutation_performed": False}
            else: out = writer_plan(args.action)
        elif args.area == "build": out = build_review(args.request, args.execution_dir)
        elif args.area == "pre":
            if args.action == "status": out = _decision_status("PRE_EXECUTION", args.store)
            else:
                required = (args.request, args.execution_dir, args.pre_context_dir,
                            args.repo_root, args.approval_id, args.sigma_bundle, args.store)
                if any(value is None for value in required):
                    raise ValueError("PRE_SUBMIT_REQUIRES_REQUEST_EXECUTION_CONTEXT_REPO_APPROVAL_SIGMA_AND_STORE")
                out = submit_pre_from_transaction(
                    request_path=args.request, execution_dir=args.execution_dir,
                    pre_context_dir=args.pre_context_dir, repo_root=args.repo_root,
                    approval_id=args.approval_id, sigma_bundle_path=args.sigma_bundle,
                    decision_store_dir=args.store, c132_host_config=args.c132_host_config,
                    c132_host_config_sha256=args.c132_host_config_sha256)
        elif args.area == "post": out = _decision_status("POST_EXECUTION", args.store)
        elif args.area == "transaction":
            if args.action == "spine":
                with Path(args.events).open("r", encoding="utf-8") as handle:
                    events = json.load(handle)
                if type(events) is not list:
                    raise ValueError("TRANSACTION_EVENTS_MUST_BE_JSON_ARRAY")
                from scripts.obsidia_p1_vertical_convergence_v1 import build_transaction_evidence_spine
                out = build_transaction_evidence_spine(events)
                out["candidate_artifact_path"] = str(_write_candidate_json(args.output, out))
        elif args.area == "c132":
            if args.action == "checkpoint-export":
                out = export_c132_candidate_checkpoint(db_path=args.db, output_path=args.output)
            elif args.action == "witness-request":
                out = prepare_c132_candidate_external_checkpoint_request(
                    db_path=args.db, output_path=args.output,
                    previous_receipt_path=args.previous_receipt,
                    c675_request_path=args.c675_request,
                    c675_receipt_path=args.c675_receipt)
            elif args.action == "witness-review":
                out = review_c132_external_checkpoint(
                    checkpoint_path=args.checkpoint, receipt_path=args.receipt,
                    witness_public_key_path=args.witness_public_key,
                    previous_receipt_path=args.previous_receipt)
                out["candidate_artifact_path"] = str(_write_new_candidate_json(args.output, out))
        elif args.area == "contextual-rule":
            from scripts.obsidia_constitutional_jurisdiction_v1 import (
                consume_contextual_rule_candidate,
                prepare_contextual_rule_candidate,
                prepare_contextual_rule_lifecycle_event,
            )
            rule = _load_json(args.rule)
            if args.action == "declare":
                out = prepare_contextual_rule_candidate(rule)
            elif args.action == "consume":
                out = consume_contextual_rule_candidate(
                    rule=rule, context=_load_json(args.context), mode=args.mode)
            else:
                evidence = json.loads(Path(args.evidence).read_text(encoding="utf-8-sig"))
                out = prepare_contextual_rule_lifecycle_event(
                    rule=rule, action=args.event_action, event_ref=args.event_ref,
                    authority_ref=args.authority_ref, evidence_refs=evidence)
            out["candidate_artifact_path"] = str(_write_new_candidate_json(args.output, out))
        elif args.area == "constitution":
            from scripts import obsidia_constitutional_jurisdiction_v1 as native
            from scripts.obsidia_p1_authority_registry_extension_v1 import (
                prepare_rfc3161_c675_seal_request_candidate,
                prepare_rfc3161_timestamp_request_candidate,
                verify_rfc3161_timestamp_candidate,
                verify_rfc3161_c675_seal_candidate,
            )
            native_operations = {
                "information-flow": native.evaluate_information_flow,
                "charter-acceptance": native.prepare_charter_acceptance_candidate,
                "individual-rights": native.prepare_individual_rights_request,
                "charter-compatibility": native.prepare_charter_compatibility_candidate,
                "serious-harm": native.prepare_serious_harm_response_candidate,
                "c875-review-route": native.route_constitutional_review_to_c875,
                "enhanced-traceability": native.prepare_enhanced_traceability_candidate,
                "minimal-context": native.minimal_context_view,
                "contextual-scope": native.evaluate_contextual_scope,
                "jurisdiction-exit": native.prepare_jurisdiction_exit,
                "jurisdiction-exit-lifecycle": native.prepare_jurisdiction_exit_lifecycle,
                "organization-jurisdiction": native.prepare_organization_jurisdiction,
                "organization-decision": native.evaluate_organization_decision,
                "organization-mandate": native.prepare_organization_authority_mandate,
                "organization-role-mandate": native.prepare_company_role_mandate_candidate,
                "organization-action-review": native.prepare_organization_action_review,
                "causal-responsibility": native.evaluate_causal_responsibility,
                "transaction-causal-trace": native.prepare_transaction_causal_trace,
                "action-effect-build": native.build_action_effect_record,
                "action-effect-verify": native.verify_action_effect_record,
                "passive-signal": native.prepare_passive_signal,
                "active-hold-request": native.prepare_active_hold_request_from_signal,
                "scoped-active-hold": native.prepare_scoped_active_hold_candidate,
                "external-report-receive": native.receive_external_report,
                "external-report-qualify": native.qualify_external_report,
                "external-report-route": native.route_external_report_for_review,
                "external-report-dispose": native.dispose_external_report,
                "external-report-verify": native.verify_external_report_history,
                "error-correction": native.prepare_error_correction_record,
                "contextual-review": native.prepare_contextual_review,
                "representation-classify": native.classify_representation,
                "context-envelope": native.build_context_envelope,
                "preserve-referent-boundaries": native.preserve_referent_boundaries,
                "typed-indicator": native.prepare_typed_indicator_candidate,
                "article5-prohibition-review": native.prepare_article5_prohibition_review_candidate,
                "article19-dimension-vector": native.prepare_article19_dimension_vector_candidate,
                "article44-economic-right": native.prepare_article44_economic_right_candidate,
                "timestamped-document": verify_rfc3161_timestamp_candidate,
                "timestamp-request-prepare": prepare_rfc3161_timestamp_request_candidate,
                "c675-timestamp-request-prepare": prepare_rfc3161_c675_seal_request_candidate,
                "timestamped-c675-seal": verify_rfc3161_c675_seal_candidate,
                "governance-transition-prepare": native.prepare_governance_transition,
                "governance-transition-verify": native.verify_governance_transition_candidate,
            }
            request = _load_json(args.request)
            if args.operation == "doctrine-boundary":
                from dataclasses import fields
                from scripts.obsidia_doctrine_authority_boundary_v1 import (
                    ActorRequest, evaluate_doctrine_boundary)
                allowed = {field.name for field in fields(ActorRequest)}
                extra = sorted(set(request) - allowed)
                if extra:
                    raise ValueError(f"NATIVE_CONTRACT_INPUT_MISMATCH:unexpected_fields={extra}")
                for field in ("delegated_mandate_actions", "mandate_scope"):
                    if field in request:
                        if type(request[field]) is not list or any(type(value) is not str for value in request[field]):
                            raise ValueError(f"NATIVE_CONTRACT_INPUT_MISMATCH:{field}_must_be_string_array")
                        request[field] = frozenset(request[field])
                operation_result = evaluate_doctrine_boundary(ActorRequest(**request))
                out = {**operation_result, "candidate_only": True,
                       "status": operation_result.get("verdict", "HOLD"),
                       "execution_authorized": False, "decision_authority": "KX108_ONLY",
                       "caller_claims_are_proof": False}
            else:
                operation = native_operations[args.operation]
                try:
                    inspect.signature(operation).bind(**request)
                except TypeError as exc:
                    raise ValueError(f"NATIVE_CONTRACT_INPUT_MISMATCH:{exc}") from exc
                out = operation(**request)
            if type(out) is bool:
                out = {"status": "PASS" if out else "HOLD", "verified": out,
                       "candidate_only": True, "execution_authorized": False}
            elif not isinstance(out, dict):
                out = {"status": "NATIVE_RESULT", "result": out,
                       "candidate_only": True, "execution_authorized": False}
            if out.get("execution_authorized") is True or out.get("sovereign_allow") is True:
                raise ValueError("NON_AUTHORIZING_CONSUMER_RETURNED_AUTHORIZING_RESULT")
            out["candidate_artifact_path"] = str(_write_new_candidate_json(args.output, out))
        elif args.area == "create":
            if args.action == "review":
                bundle = _load_json(args.bundle)
                out = {"status": "CANDIDATE_ONLY", "target_mutated": False,
                       "native_policy_active": False, "bundle": bundle}
            else:
                out = prepare_create_absence_candidate(
                    root=args.root, target_path=args.target, proposed_content_path=args.content,
                    candidate_patch_path=args.patch, proposal_file=args.proposal_file, proposal_id=args.proposal_id,
                    proposal_sha256=args.proposal_sha256, batch_execution_id=args.batch_id,
                    child_execution_id=args.child_id, execution_dir=args.execution_dir,
                    pre_context_dir=args.pre_context_dir, policy_id=args.policy_id, output_path=args.output)
        else: out = {"status": "HOLD", "reason": "UNHANDLED_COMMAND"}
        _emit(out)
        return 0 if out.get("status") not in {"HOLD", "REJECTED", "BLOCK"} else 2
    except Exception as exc:
        _emit({"status": "HOLD", "reason": f"{type(exc).__name__}:{exc}",
               "mutation_performed": False, "registry_mutated": False,
               "policy_mutated": False, "sovereign_allow": False,
               "sovereign_authority": False})
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
