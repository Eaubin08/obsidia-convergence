"""Unsigned authority-mandate extension stored beside the existing C655 lab DB.

Rows live in the same SQLite file as C655, but outside its authenticated state
hash, event chain, C675 anchor and C875 trust decision. They remain candidate
records until those native contracts gain an approved, signed extension.
"""
from __future__ import annotations

from contextlib import contextmanager
import hashlib
import importlib.util
import json
import re
import sqlite3
import sys
import subprocess
import shutil
import tempfile
from pathlib import Path
from typing import Any
from urllib.parse import quote
from datetime import datetime, timezone

from scripts.obsidia_p1_genesis_g4q_v1 import C655_ROOT, C675_ROOT, G4Q_REFERENCE, G4Q_SOURCES


G4Q_LAB_ROOT = Path(__import__("os").environ.get(
    "LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))) / "Obsidia" / "g4q_lab"
EXTENSION_SCHEMA = "OBSIDIA_C655_AUTHORITY_MANDATE_CANDIDATE_EXTENSION_V1"
C655_SCHEMA = "OBSIDIA_G4Q_LAB_ENROLLMENT_V1"
C655_REGISTRATION_RECEIPT_SCHEMA = "OBSIDIA_C655_AUTHORITY_MANDATE_REGISTRATION_RECEIPT_V1"
CONTEXTUAL_QUALIFICATION_POLICY_SCHEMA = "OBSIDIA_C655_CONTEXTUAL_QUALIFICATION_POLICY_V1"
CONTEXTUAL_QUALIFICATION_REQUEST_SCHEMA = "OBSIDIA_C655_CONTEXTUAL_QUALIFICATION_REQUEST_V1"
CONTEXTUAL_QUALIFICATION_DOMAIN = b"OBSIDIA-C655-CONTEXTUAL-QUALIFICATION-V1\x00"
CONTEXTUAL_QUALIFICATION_STATES = frozenset({
    "UNQUALIFIED", "PROVISIONAL", "RESTRICTED", "QUALIFIED", "EXPIRED", "SUSPENDED", "REVOKED"})
CONTEXTUAL_EVIDENCE_KINDS = frozenset({
    "EMAIL_VALIDATION", "PHONE_VALIDATION", "CRYPTOGRAPHIC_POSSESSION_CHALLENGE",
    "EMPLOYER_ATTESTATION", "ORGANIZATION_ATTESTATION", "SIGNED_MANDATE",
    "TIMESTAMPED_DOCUMENT", "ELECTRONIC_CERTIFICATE", "CIVIL_CERTIFICATION",
    "ELECTRONIC_SIGNATURE", "MUNICIPAL_ATTESTATION", "INDEPENDENT_ATTESTATION",
    "PHYSICAL_EVIDENCE", "MERKLE_PROOF", "EXTERNAL_ANCHOR", "ADMITTED_HISTORICAL_PROOF"})
# This is a consumption contract map, not a trust list. A producer/reference
# is never accepted merely because a caller names it. Entries without an
# authenticated native consumer stay HOLD until that consumer is configured.
CONTEXTUAL_EVIDENCE_CONTRACTS = {
    "EMAIL_VALIDATION": {"producer_contract": "signed challenge receipt", "consumer": None, "authority": "policy-scoped verifier"},
    "PHONE_VALIDATION": {"producer_contract": "signed challenge receipt", "consumer": None, "authority": "policy-scoped verifier"},
    "CRYPTOGRAPHIC_POSSESSION_CHALLENGE": {"producer_contract": "domain-bound challenge response", "consumer": "G4Q possession verifier", "authority": "recognized challenge policy"},
    "EMPLOYER_ATTESTATION": {"producer_contract": "signed scoped assertion", "consumer": "C875 mandate resolver", "authority": "recognized organizational mandate"},
    "ORGANIZATION_ATTESTATION": {"producer_contract": "signed scoped assertion", "consumer": "C875 mandate resolver", "authority": "recognized organizational mandate"},
    "SIGNED_MANDATE": {"producer_contract": "signed mandate receipt", "consumer": "C655/C675/C875", "authority": "recognized issuing authority"},
    "TIMESTAMPED_DOCUMENT": {"producer_contract": "RFC3161 timestamp token over exact subject bytes", "consumer": "verify_rfc3161_timestamp_candidate", "authority": "recognized timestamp policy"},
    "ELECTRONIC_CERTIFICATE": {"producer_contract": "certificate chain and revocation snapshot", "consumer": "G4Q", "authority": "recognized issuer policy"},
    "CIVIL_CERTIFICATION": {"producer_contract": "civil attestation with issuer chain", "consumer": "G4Q", "authority": "recognized civil issuer policy"},
    "ELECTRONIC_SIGNATURE": {"producer_contract": "signed content and signer binding", "consumer": "G4Q/C655", "authority": "recognized signer and mandate policy"},
    "MUNICIPAL_ATTESTATION": {"producer_contract": "signed municipal attestation", "consumer": "G4Q", "authority": "recognized jurisdictional issuer policy"},
    "INDEPENDENT_ATTESTATION": {"producer_contract": "signed C132 attestation and measures", "consumer": "C132", "authority": "recognized independent verifier mandate"},
    "PHYSICAL_EVIDENCE": {"producer_contract": "physical evidence receipt", "consumer": None, "authority": "independent physical verifier"},
    "MERKLE_PROOF": {"producer_contract": "inclusion and continuity proof", "consumer": "C675/MERKLE_SEAL", "authority": "recognized checkpoint policy"},
    "EXTERNAL_ANCHOR": {"producer_contract": "signed independent checkpoint receipt", "consumer": "C675/C132", "authority": "recognized witness policy"},
    "ADMITTED_HISTORICAL_PROOF": {"producer_contract": "preserved proof plus admission reference", "consumer": "native historical proof resolver", "authority": "applicable recognized policy"},
}
CONTEXTUAL_EVIDENCE_PROFILES = {
    "EMAIL_VALIDATION": ("mailbox holder or selected mail challenge service", "mailbox control only", "mailbox identifier", "challenge delivery/receipt service"),
    "PHONE_VALIDATION": ("phone holder or selected telephony challenge service", "phone endpoint control only", "phone identifier", "challenge delivery/receipt service"),
    "CRYPTOGRAPHIC_POSSESSION_CHALLENGE": ("key holder responding to a domain-bound challenge", "possession of the bound public key at verification time", "public-key binding and operation scope", "fresh challenge transport; no real challenge issued by intake"),
    "EMPLOYER_ATTESTATION": ("employer authorized under its C875 mandate", "organization-scoped employment/function assertion", "issuer mandate jurisdiction and listed assertions", "recognized issuer mandate and signed assertion"),
    "ORGANIZATION_ATTESTATION": ("organization officer or service authorized under C875", "organization-scoped membership/responsibility assertion", "issuer mandate jurisdiction and listed assertions", "recognized issuer mandate and signed assertion"),
    "SIGNED_MANDATE": ("competent mandate-issuing authority", "integrity and origin only after signature and mandate verification", "mandate jurisdiction and delegated rights", "recognized issuer, signature, lifecycle state, C655 receipt"),
    "TIMESTAMPED_DOCUMENT": ("recognized timestamp authority or equivalent native source", "time assertion and document digest only", "timestamp policy and bound digest", "recognized timestamp policy, chain and revocation state"),
    "ELECTRONIC_CERTIFICATE": ("certificate authority named by applicable policy", "certificate chain, key and stated certificate scope", "certificate policy and usage constraints", "recognized issuer chain and current revocation snapshot"),
    "CIVIL_CERTIFICATION": ("civil issuer competent in the relevant jurisdiction", "civil identity claims explicitly covered by the attestation", "issuer jurisdiction and attestation scope", "recognized civil issuer, chain and revocation state"),
    "ELECTRONIC_SIGNATURE": ("signer using the bound private key", "integrity and signer-key possession; not civil identity or authority by itself", "signed object and declared signing purpose", "key binding, signature verification, signer mandate and policy"),
    "MUNICIPAL_ATTESTATION": ("municipal office competent for the attested fact", "fact within issuer jurisdiction and attestation scope", "municipal jurisdiction", "recognized issuer chain and authentic signed attestation"),
    "INDEPENDENT_ATTESTATION": ("independent verifier satisfying C132 policy", "measures and conclusion only for the bound context", "C132 mandate, scope, measurements and exact proposal", "recognized independent verifier and durable anti-replay state"),
    "PHYSICAL_EVIDENCE": ("physical examiner or instrument under the applicable procedure", "observed physical property within the examination method", "method, instrument, sample and custody scope", "qualified independent examination and custody evidence"),
    "MERKLE_PROOF": ("C675 publisher or compatible native Merkle producer", "inclusion in the stated root; not currentness or anti-rollback alone", "leaf, root and snapshot version", "recognized publisher and independently witnessed continuity"),
    "EXTERNAL_ANCHOR": ("independent witness or anchor service", "receipt of the named checkpoint by that witness", "checkpoint digest, namespace and time window", "recognized witness, signature and non-rollback continuity"),
    "ADMITTED_HISTORICAL_PROOF": ("original historical producer, preserved archive or native importer", "historical verification result and provenance; never present freshness", "original proof scope and historical verification time", "preserved original bytes and applicable admission policy"),
}
NON_DEROGABLE_QUALIFICATION_OPERATIONS = frozenset({
    "OVERRIDE_KX108_EXECUTION_ADMISSIBILITY", "RATIFY_CONSTITUTION",
    "BYPASS_G4Q_ROOT_RECOGNITION", "PROMOTE_SIGMA_SOVEREIGN",
    "ENABLE_WRITER_REAL", "MUTATE_HOST_PERMISSIONS", "FABRICATE_OR_ERASE_EVIDENCE"})


def canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def describe_contextual_evidence_contract(kind: str) -> dict[str, Any]:
    """Return the native evidence interface and its unresolved trust boundary."""
    contract = CONTEXTUAL_EVIDENCE_CONTRACTS.get(kind)
    if contract is None:
        return {"status": "HOLD", "reason": "CONTEXTUAL_EVIDENCE_KIND_UNSUPPORTED",
                "evidence_kind": kind, "authenticated": False}
    return {"schema": "OBSIDIA_CONTEXTUAL_EVIDENCE_CONSUMER_CONTRACT_V1",
        "status": "CONSUMER_AVAILABLE" if contract["consumer"] else "CONSUMER_CONFIGURATION_REQUIRED",
        "evidence_kind": kind, **contract,
        "producer": CONTEXTUAL_EVIDENCE_PROFILES[kind][0],
        "demonstrable_guarantee": CONTEXTUAL_EVIDENCE_PROFILES[kind][1],
        "consumption_scope": CONTEXTUAL_EVIDENCE_PROFILES[kind][2],
        "external_dependency": CONTEXTUAL_EVIDENCE_PROFILES[kind][3],
        "caller_assertion_sufficient": False,
        "proof_admitted": False,
        "execution_authorized": False}


def verify_rfc3161_timestamp_candidate(*, token_path: str | Path,
        subject_path: str | Path, subject_sha256: str, tsa_ca_bundle_path: str | Path,
        tsa_chain_path: str | Path, trust_policy_ref: str,
        c675_anchor_ref: str) -> dict[str, Any]:
    """Verify a stored RFC3161 token offline without admitting its issuer.

    `subject_sha256` binds the expected raw subject bytes. OpenSSL receives the
    original file via `-data`; no hex/text re-encoding is permitted. The CA and
    signer chain are required explicitly. This helper reports cryptographic
    validity under those supplied certificates only: G4Q issuer recognition,
    current revocation, freshness, and anti-rollback remain separate HOLDs.
    It never contacts a TSA and never writes or mutates evidence.
    """
    def hold(reason: str, **extra: Any) -> dict[str, Any]:
        return {"schema": "OBSIDIA_RFC3161_TIMESTAMP_REVIEW_V1", "status": "HOLD",
            "reason": reason, "proof_admitted": False, "issuer_recognized": False,
            "policy_recognized": False, "current_freshness": "NOT_ESTABLISHED",
            "anti_rollback": "NOT_PROVEN", "c132_attestation": False,
            "c675_anchor_resolution": "REFERENCE_ONLY_NOT_VERIFIED",
            "d9_evidence_state": "CANDIDATE_REFERENCE_ONLY_NOT_ADMITTED",
            "execution_authorized": False, "decision_authority": "KX108_ONLY", **extra}

    def ref_ok(value: str) -> bool:
        return type(value) is str and 0 < len(value) <= 512 and not any(ord(c) < 32 for c in value)

    if (not isinstance(token_path, (str, Path))
            or not isinstance(subject_path, (str, Path))
            or not isinstance(tsa_ca_bundle_path, (str, Path))
            or not isinstance(tsa_chain_path, (str, Path))
            or not re.fullmatch(r"[0-9a-f]{64}", subject_sha256 or "")
            or not ref_ok(trust_policy_ref) or not ref_ok(c675_anchor_ref)):
        return hold("RFC3161_EXPECTED_DIGEST_OR_POLICY_REFERENCES_INVALID")
    paths = [Path(token_path), Path(subject_path), Path(tsa_ca_bundle_path), Path(tsa_chain_path)]
    if any(not p.is_file() for p in paths):
        return hold("RFC3161_TOKEN_SUBJECT_OR_EXPLICIT_TRUST_CHAIN_MISSING")
    try:
        token_bytes = paths[0].read_bytes()
        subject_bytes = paths[1].read_bytes()
        ca_bytes = paths[2].read_bytes()
        chain_bytes = paths[3].read_bytes()
    except OSError:
        return hold("RFC3161_INPUT_READ_FAILED")
    subject_observed = sha256(subject_bytes)
    if subject_observed != subject_sha256:
        return hold("RFC3161_SUBJECT_BYTES_DIGEST_MISMATCH",
            subject_sha256_expected=subject_sha256, subject_sha256_observed=subject_observed)
    if not token_bytes or not ca_bytes or not chain_bytes:
        return hold("RFC3161_TOKEN_OR_EXPLICIT_TRUST_CHAIN_EMPTY")
    executable = shutil.which("openssl")
    if not executable:
        return hold("RFC3161_OPENSSL_NOT_AVAILABLE")
    try:
        details = subprocess.run([executable, "ts", "-reply", "-in", str(paths[0]), "-text"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20)
        match = re.search(r"(?m)^\s*Time stamp:\s*(.+?)\s*$", details.stdout)
        if details.returncode != 0 or match is None:
            return hold("RFC3161_CERTIFIED_GEN_TIME_UNAVAILABLE",
                token_sha256=sha256(token_bytes), subject_sha256=subject_observed,
                openssl_returncode=details.returncode)
        from email.utils import parsedate_to_datetime
        certified_time = parsedate_to_datetime(match.group(1))
        if certified_time.tzinfo is None:
            return hold("RFC3161_CERTIFIED_GEN_TIME_HAS_NO_ZONE")
        verify_cmd = [executable, "ts", "-verify", "-in", str(paths[0]),
            "-data", str(paths[1]), "-CAfile", str(paths[2]), "-untrusted", str(paths[3]),
            "-attime", str(int(certified_time.timestamp()))]
        verified = subprocess.run(verify_cmd, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=30)
    except (OSError, subprocess.SubprocessError, ValueError):
        return hold("RFC3161_OFFLINE_OPENSSL_VERIFICATION_UNAVAILABLE")
    common = {"token_sha256": sha256(token_bytes), "subject_sha256": subject_observed,
        "tsa_ca_bundle_sha256": sha256(ca_bytes), "tsa_chain_sha256": sha256(chain_bytes),
        "trust_policy_ref": trust_policy_ref, "c675_anchor_ref": c675_anchor_ref,
        "certified_gen_time_utc": certified_time.astimezone(timezone.utc).isoformat(),
        "time_source": "RFC3161_SIGNED_TOKEN_GEN_TIME",
        "certificate_chain_validation_time": "RFC3161_SIGNED_TOKEN_GEN_TIME",
        "cryptographic_chain_and_imprint_valid": verified.returncode == 0,
        "openssl_returncode": verified.returncode,
        "issuer_recognition": "NOT_PERFORMED_BY_CRYPTOGRAPHIC_VERIFIER",
        "revocation_status": "NOT_CHECKED",
        "current_freshness": "NOT_ESTABLISHED",
        "anti_rollback": "NOT_PROVEN", "proof_admitted": False,
        "c675_anchor_resolution": "REFERENCE_ONLY_NOT_VERIFIED",
        "d9_evidence_state": "CANDIDATE_REFERENCE_ONLY_NOT_ADMITTED",
        "c132_attestation": False, "execution_authorized": False,
        "decision_authority": "KX108_ONLY"}
    if verified.returncode != 0:
        return {"schema": "OBSIDIA_RFC3161_TIMESTAMP_REVIEW_V1", "status": "HOLD",
            "reason": "RFC3161_SIGNATURE_CHAIN_OR_IMPRINT_INVALID", **common}
    return {"schema": "OBSIDIA_RFC3161_TIMESTAMP_REVIEW_V1",
        "status": "CRYPTOGRAPHICALLY_VALID_POLICY_HOLD",
        "reason": "TIMESTAMP_ISSUER_POLICY_RECOGNITION_AND_CURRENT_REVOCATION_REQUIRED",
        **common}


def prepare_rfc3161_timestamp_request_candidate(*, subject_path: str | Path,
        subject_sha256: str, trust_policy_ref: str, c675_anchor_ref: str) -> dict[str, Any]:
    """Prepare an unsigned RFC3161 query over exact bytes; never contact a TSA.

    The query is a candidate artifact for later delivery by an authorized
    process. Its OpenSSL nonce is local to this query and is not submitted,
    consumed in an active registry, or treated as a freshness proof.
    """
    def hold(reason: str, **extra: Any) -> dict[str, Any]:
        return {"schema": "OBSIDIA_RFC3161_QUERY_CANDIDATE_V1", "status": "HOLD",
            "reason": reason, "query_prepared": False, "tsa_contacted": False,
            "nonce_consumed": False, "proof_admitted": False,
            "execution_authorized": False, **extra}

    if (not isinstance(subject_path, (str, Path))
            or not re.fullmatch(r"[0-9a-f]{64}", subject_sha256 or "")
            or not isinstance(trust_policy_ref, str) or not trust_policy_ref.strip()
            or not isinstance(c675_anchor_ref, str) or not c675_anchor_ref.strip()):
        return hold("RFC3161_QUERY_BINDING_FIELDS_INVALID")
    try:
        subject = Path(subject_path).read_bytes()
    except OSError:
        return hold("RFC3161_QUERY_SUBJECT_UNREADABLE")
    observed = sha256(subject)
    if observed != subject_sha256:
        return hold("RFC3161_QUERY_SUBJECT_DIGEST_MISMATCH",
                    subject_sha256_expected=subject_sha256,
                    subject_sha256_observed=observed)
    executable = shutil.which("openssl")
    if not executable:
        return hold("RFC3161_OPENSSL_NOT_AVAILABLE")
    try:
        import base64
        with tempfile.TemporaryDirectory(prefix="obsidia-rfc3161-query-") as temp:
            temp_root = Path(temp)
            exact_subject = temp_root / "subject.bin"
            query_path = temp_root / "request.tsq"
            exact_subject.write_bytes(subject)
            prepared = subprocess.run([executable, "ts", "-query", "-data",
                str(exact_subject), "-sha256", "-cert", "-out", str(query_path)],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20)
            if prepared.returncode != 0 or not query_path.is_file():
                return hold("RFC3161_QUERY_PREPARATION_FAILED",
                            openssl_returncode=prepared.returncode)
            query_bytes = query_path.read_bytes()
            inspected = subprocess.run([executable, "ts", "-query", "-in",
                str(query_path), "-text"], capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=20)
            if inspected.returncode != 0:
                return hold("RFC3161_QUERY_POSTCHECK_FAILED",
                            openssl_returncode=inspected.returncode)
            query_text = inspected.stdout
            nonce_present = bool(re.search(r"(?im)^\s*Nonce\s*:", query_text))
            if (not query_bytes or "sha256" not in query_text.lower()
                    or not nonce_present):
                return hold("RFC3161_QUERY_ALGORITHM_OR_NONCE_POSTCHECK_FAILED",
                            query_sha256=sha256(query_bytes),
                            query_nonce_present=nonce_present)
    except (OSError, subprocess.SubprocessError, ValueError):
        return hold("RFC3161_QUERY_PREPARATION_UNAVAILABLE")
    return {"schema": "OBSIDIA_RFC3161_QUERY_CANDIDATE_V1",
        "status": "UNSIGNED_QUERY_PREPARED_NOT_SUBMITTED", "query_prepared": True,
        "request_der_base64": base64.b64encode(query_bytes).decode("ascii"),
        "request_sha256": sha256(query_bytes), "subject_sha256": observed,
        "hash_algorithm": "sha256", "query_nonce_present": True,
        "nonce_scope": "ONE_UNSIGNED_CANDIDATE_REQUEST; NOT_SUBMITTED_OR_CONSUMED",
        "trust_policy_ref": trust_policy_ref, "c675_anchor_ref": c675_anchor_ref,
        "tsa_contacted": False, "nonce_consumed": False,
        "proof_admitted": False, "current_freshness": "NOT_ESTABLISHED",
        "anti_rollback": "NOT_PROVEN", "execution_authorized": False,
        "decision_authority": "KX108_ONLY"}


def prepare_rfc3161_c675_seal_request_candidate(*, c675_request: dict[str, Any],
        trust_policy_ref: str) -> dict[str, Any]:
    """Prepare a TSA query whose exact subject is the native C675 Merkle seal."""
    review = verify_c675_registry_merkle_seal(c675_request)
    if review.get("status") != "LOCAL_INTEGRITY_VERIFIED":
        return {"schema": "OBSIDIA_RFC3161_C675_QUERY_CANDIDATE_V1", "status": "HOLD",
            "reason": review.get("reason") or "C675_LOCAL_SEAL_NOT_VERIFIED",
            "c675_review": review, "tsa_contacted": False,
            "proof_admitted": False, "execution_authorized": False}
    seal = c675_request["merkle_seal"]
    subject_bytes = canonical(seal)
    digest = sha256(subject_bytes)
    try:
        with tempfile.TemporaryDirectory(prefix="obsidia-c675-seal-query-") as temp:
            subject_path = Path(temp) / "c675-merkle-seal.json"
            subject_path.write_bytes(subject_bytes)
            prepared = prepare_rfc3161_timestamp_request_candidate(
                subject_path=subject_path, subject_sha256=digest,
                trust_policy_ref=trust_policy_ref,
                c675_anchor_ref=str(c675_request.get("request_sha256", "")))
    except OSError:
        return {"schema": "OBSIDIA_RFC3161_C675_QUERY_CANDIDATE_V1", "status": "HOLD",
            "reason": "C675_SEAL_TEMPORARY_SUBJECT_WRITE_FAILED",
            "tsa_contacted": False, "proof_admitted": False,
            "execution_authorized": False}
    return {"schema": "OBSIDIA_RFC3161_C675_QUERY_CANDIDATE_V1",
        "status": prepared.get("status"), "c675_local_integrity": review,
        "c675_request_sha256": c675_request.get("request_sha256"),
        "c675_merkle_root_sha256": review.get("merkle_root_sha256"),
        "c675_commitment_sha256": review.get("commitment_sha256"),
        "subject_kind": "CANONICAL_C675_MERKLE_SEAL_BYTES",
        "subject_sha256": digest, "query": prepared,
        "tsa_contacted": False, "external_anchor_status": "PENDING",
        "anti_rollback": "NOT_PROVEN", "authorizing": False,
        "execution_authorized": False}


def verify_rfc3161_c675_seal_candidate(*, token_path: str | Path,
        subject_path: str | Path, subject_sha256: str, tsa_ca_bundle_path: str | Path,
        tsa_chain_path: str | Path, trust_policy_ref: str, c675_request: dict[str, Any],
        c675_anchor_ref: str, c655_db_path: str | Path | None = None,
        mandate_ids: list[str] | None = None) -> dict[str, Any]:
    """Bind an offline RFC3161 review to the exact, locally verified C675 seal.

    This composes C675 local integrity with RFC3161 signature/imprint review.
    It deliberately does not recognize the TSA, establish current freshness,
    prove rollback resistance, admit evidence to C132/D9, or authorize action.
    """
    c675_review = verify_c675_registry_merkle_seal(c675_request)
    if c675_review.get("status") != "LOCAL_INTEGRITY_VERIFIED":
        return {"schema": "OBSIDIA_RFC3161_C675_SEAL_REVIEW_V1", "status": "HOLD",
            "reason": c675_review.get("reason") or "C675_LOCAL_SEAL_NOT_VERIFIED",
            "c675_review": c675_review, "proof_admitted": False,
            "c132_attestation": False, "d9_evidence_state": "NOT_ADMITTED",
            "execution_authorized": False}
    expected_ref = str(c675_request.get("request_sha256", ""))
    if (c675_anchor_ref != expected_ref
            or subject_sha256 != sha256(canonical(c675_request.get("merkle_seal")))):
        return {"schema": "OBSIDIA_RFC3161_C675_SEAL_REVIEW_V1", "status": "HOLD",
            "reason": "RFC3161_C675_REFERENCE_OR_EXPECTED_SUBJECT_MISMATCH",
            "c675_review": c675_review, "proof_admitted": False,
            "c132_attestation": False, "d9_evidence_state": "NOT_ADMITTED",
            "execution_authorized": False}
    try:
        supplied_subject = Path(subject_path).read_bytes()
    except OSError:
        return {"schema": "OBSIDIA_RFC3161_C675_SEAL_REVIEW_V1", "status": "HOLD",
            "reason": "RFC3161_C675_SUBJECT_UNREADABLE", "c675_review": c675_review,
            "proof_admitted": False, "execution_authorized": False}
    expected_subject = canonical(c675_request["merkle_seal"])
    if supplied_subject != expected_subject:
        return {"schema": "OBSIDIA_RFC3161_C675_SEAL_REVIEW_V1", "status": "HOLD",
            "reason": "RFC3161_TOKEN_SUBJECT_IS_NOT_EXACT_C675_SEAL_BYTES",
            "subject_sha256_observed": sha256(supplied_subject),
            "subject_sha256_expected": sha256(expected_subject),
            "c675_review": c675_review, "proof_admitted": False,
            "execution_authorized": False}
    timestamp_review = verify_rfc3161_timestamp_candidate(
        token_path=token_path, subject_path=subject_path,
        subject_sha256=subject_sha256, tsa_ca_bundle_path=tsa_ca_bundle_path,
        tsa_chain_path=tsa_chain_path, trust_policy_ref=trust_policy_ref,
        c675_anchor_ref=c675_anchor_ref)
    cryptographic = timestamp_review.get("cryptographic_chain_and_imprint_valid") is True
    c655_temporal_reviews: list[dict[str, Any]] = []
    c655_temporal_status = "NOT_REQUESTED"
    certified_gen_time = timestamp_review.get("certified_gen_time_utc") if cryptographic else None
    if c655_db_path is not None or mandate_ids is not None:
        if (c655_db_path is None or type(mandate_ids) is not list or not mandate_ids
                or any(not isinstance(item, str) or not item for item in mandate_ids)):
            c655_temporal_status = "HOLD_C655_TEMPORAL_QUERY_FIELDS_INVALID"
        elif certified_gen_time is None:
            c655_temporal_status = "HOLD_NO_CRYPTOGRAPHICALLY_VERIFIED_SIGNED_GEN_TIME"
        else:
            try:
                historical_clock = datetime.fromisoformat(certified_gen_time.replace("Z", "+00:00"))
                if historical_clock.tzinfo is None:
                    raise ValueError("RFC3161_GEN_TIME_TIMEZONE_REQUIRED")
                current_clock = datetime.now(timezone.utc)
                for mandate_id in sorted(set(mandate_ids)):
                    historical = read_candidate_mandate(c655_db_path, mandate_id,
                        now=historical_clock.astimezone(timezone.utc))
                    current = read_candidate_mandate(c655_db_path, mandate_id,
                        now=current_clock)
                    c655_temporal_reviews.append({
                        "mandate_id": mandate_id,
                        "at_signed_gen_time": {
                            "record_status": historical.get("status"),
                            "effective_status": historical.get("effective_status"),
                            "qualification_state": historical.get("qualification_state"),
                            "qualification_expired_at_read": historical.get("qualification_expired_at_read"),
                            "mandate_sha256": historical.get("mandate_sha256"),
                            "signature_trust": historical.get("signature_trust"),
                        },
                        "at_local_review_time": {
                            "record_status": current.get("status"),
                            "effective_status": current.get("effective_status"),
                            "qualification_state": current.get("qualification_state"),
                            "qualification_expired_at_read": current.get("qualification_expired_at_read"),
                            "mandate_sha256": current.get("mandate_sha256"),
                            "signature_trust": current.get("signature_trust"),
                        },
                        "comparison_is_authorizing": False,
                    })
                c655_temporal_status = "CANDIDATE_STATE_REVIEWED_AT_SIGNED_AND_LOCAL_TIMES"
            except Exception as exc:
                c655_temporal_status = f"HOLD_C655_TEMPORAL_READ_FAILED:{type(exc).__name__}"
    return {"schema": "OBSIDIA_RFC3161_C675_SEAL_REVIEW_V1",
        "status": ("C675_SEAL_TIMESTAMP_CRYPTOGRAPHICALLY_BOUND_POLICY_HOLD"
            if cryptographic else "HOLD"),
        "reason": ("TSA_ISSUER_POLICY_REVOCATION_AND_CURRENT_STATE_RECOGNITION_REQUIRED"
            if cryptographic else timestamp_review.get("reason", "RFC3161_REVIEW_HOLD")),
        "c675_review": c675_review, "timestamp_review": timestamp_review,
        "c675_request_sha256": expected_ref,
        "c675_merkle_root_sha256": c675_review.get("merkle_root_sha256"),
        "c675_commitment_sha256": c675_review.get("commitment_sha256"),
        "subject_is_exact_c675_seal": True,
        "local_integrity_status": "LOCAL_INTEGRITY_VERIFIED",
        "external_anchor_status": "POLICY_RECOGNITION_PENDING",
        "current_freshness": "NOT_ESTABLISHED", "anti_rollback": "NOT_PROVEN",
        "c655_current_qualification": "NOT_RESOLVED_BY_TIMESTAMP",
        "c655_temporal_candidate_status": c655_temporal_status,
        "c655_temporal_reviews": c655_temporal_reviews,
        "c655_temporal_limit": "CANDIDATE_REGISTRY_READ_ONLY; timestamp proves only that exact seal bytes were timestamped, not current mandate validity",
        "c875_authority_resolution": "NOT_PERFORMED",
        "c132_attestation": False, "d9_evidence_state": "CANDIDATE_NOT_ADMITTED",
        "proof_admitted": False, "authorizing": False,
        "execution_authorized": False, "decision_authority": "KX108_ONLY"}


def prepare_contextual_evidence_intake(*, evidence_ref: str, kind: str,
        subject_anchor_sha256: str, scope_ref: str, source_ref: str,
        content_sha256: str, issued_utc: str, expires_utc: str | None = None,
        issuer_authority_ref: str | None = None,
        provenance_refs: list[str] | None = None) -> dict[str, Any]:
    """Prepare a supplier-neutral, unverified evidence intake envelope.

    This binds the submitted bytes/reference to a subject and scope. It does
    not establish that the bytes are genuine, the source is truthful, or the
    issuer is trusted. Only the native consumer named by the evidence
    contract may produce an authenticated review.
    """
    contract = CONTEXTUAL_EVIDENCE_CONTRACTS.get(kind)
    if contract is None:
        return {"schema": "OBSIDIA_CONTEXTUAL_EVIDENCE_INTAKE_V1", "status": "HOLD",
            "reason": "CONTEXTUAL_EVIDENCE_KIND_UNSUPPORTED", "authenticated": False,
            "admitted": False, "execution_authorized": False}
    issued = _qualification_time(issued_utc)
    expires = _qualification_time(expires_utc) if expires_utc is not None else None
    if (not all(isinstance(value, str) and value.strip()
                for value in (evidence_ref, scope_ref, source_ref))
            or not _valid_sha256(subject_anchor_sha256)
            or not _valid_sha256(content_sha256)
            or issued is None or (expires_utc is not None and (expires is None or expires <= issued))
            or (issuer_authority_ref is not None and
                (not isinstance(issuer_authority_ref, str) or not issuer_authority_ref.strip()))
            or not isinstance(provenance_refs or [], list)
            or any(not isinstance(ref, str) or not ref.strip() for ref in (provenance_refs or []))):
        return {"schema": "OBSIDIA_CONTEXTUAL_EVIDENCE_INTAKE_V1", "status": "HOLD",
            "reason": "CONTEXTUAL_EVIDENCE_INTAKE_FIELDS_INVALID", "authenticated": False,
            "admitted": False, "execution_authorized": False}
    body = {"schema": "OBSIDIA_CONTEXTUAL_EVIDENCE_INTAKE_V1", "evidence_ref": evidence_ref,
        "kind": kind, "subject_anchor_sha256": subject_anchor_sha256,
        "scope_ref": scope_ref, "source_ref": source_ref,
        "issuer_authority_ref": issuer_authority_ref, "content_sha256": content_sha256,
        "issued_utc": issued.isoformat().replace("+00:00", "Z"),
        "expires_utc": expires.isoformat().replace("+00:00", "Z") if expires else None,
        "provenance_refs": list(provenance_refs or []),
        "consumer_contract": contract}
    return {**body, "status": "UNVERIFIED_INTAKE_CANDIDATE",
        "intake_sha256": sha256(canonical(body)),
        "verification_status": "PENDING_NATIVE_CONSUMER",
        "issuer_recognized": False, "authenticated": False, "admitted": False,
        "authorizing": False, "execution_authorized": False,
        "decision_authority": "KX108_ONLY"}


def _checked_db(path: str | Path) -> Path:
    root = G4Q_LAB_ROOT.resolve()
    candidate = Path(path).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise ValueError("C655_CANDIDATE_DB_OUTSIDE_G4Q_LAB_ROOT") from exc
    if candidate == root or not candidate.is_file() or candidate.suffix.lower() not in {".sqlite", ".sqlite3", ".db"}:
        raise ValueError("EXISTING_C655_LAB_REGISTRY_FILE_REQUIRED")
    return candidate


def _connect(path: Path, *, readonly: bool):
    uri = f"file:{quote(str(path).replace('\\', '/'))}?mode={'ro' if readonly else 'rw'}"
    con = sqlite3.connect(uri, uri=True, timeout=10)
    con.row_factory = sqlite3.Row
    return con


def _native_module(name: str, path: Path):
    for root in (path.parent, G4Q_REFERENCE, G4Q_SOURCES, C675_ROOT / "src"):
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError("NATIVE_C655_C675_MODULE_UNAVAILABLE")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _registry_meta(con: sqlite3.Connection) -> sqlite3.Row:
    names = {row[0] for row in con.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")}
    if not {"registry_meta", "anchors", "used_nonces", "events"}.issubset(names):
        raise ValueError("C655_NATIVE_REGISTRY_SCHEMA_MISSING")
    meta = con.execute("SELECT version,state_sha256,schema_name FROM registry_meta WHERE id=1").fetchone()
    if not meta or meta["schema_name"] != C655_SCHEMA:
        raise ValueError("C655_NATIVE_REGISTRY_SCHEMA_INVALID")
    return meta


def _initialize_extension(con: sqlite3.Connection) -> None:
    _registry_meta(con)
    con.execute("""CREATE TABLE IF NOT EXISTS authority_mandate_candidates (
        mandate_id TEXT PRIMARY KEY,
        mandate_sha256 TEXT NOT NULL,
        mandate_json TEXT NOT NULL,
        stored_utc TEXT NOT NULL,
        extension_schema TEXT NOT NULL
      )""")
    con.execute("""CREATE TABLE IF NOT EXISTS authority_candidate_extension_meta (
        id INTEGER PRIMARY KEY CHECK(id=1),
        schema_name TEXT NOT NULL,
        version INTEGER NOT NULL,
        state_sha256 TEXT NOT NULL
      )""")
    con.execute("""CREATE TABLE IF NOT EXISTS authority_mandate_lifecycle_events (
        sequence INTEGER PRIMARY KEY AUTOINCREMENT,
        event_id TEXT NOT NULL UNIQUE,
        mandate_id TEXT NOT NULL,
        operation TEXT NOT NULL,
        previous_event_sha256 TEXT,
        event_sha256 TEXT NOT NULL,
        event_json TEXT NOT NULL,
        native_receipt_json TEXT NOT NULL,
        native_receipt_sha256 TEXT NOT NULL,
        stored_utc TEXT NOT NULL
      )""")
    con.execute("""CREATE TABLE IF NOT EXISTS authority_mandate_registration_receipts (
        mandate_id TEXT PRIMARY KEY,
        mandate_sha256 TEXT NOT NULL,
        receipt_json TEXT NOT NULL,
        receipt_sha256 TEXT NOT NULL,
        native_event_id TEXT NOT NULL UNIQUE,
        stored_utc TEXT NOT NULL
      )""")
    row = con.execute("SELECT id,schema_name FROM authority_candidate_extension_meta WHERE id=1").fetchone()
    if row and row["schema_name"] != EXTENSION_SCHEMA:
        raise ValueError("C655_CANDIDATE_EXTENSION_SCHEMA_MISMATCH")
    if row is None:
        state = _extension_state_hash(con)
        con.execute("INSERT INTO authority_candidate_extension_meta VALUES(1,?,?,?)",
                    (EXTENSION_SCHEMA, 0, state))


def _extension_state_hash(con: sqlite3.Connection) -> str:
    rows = [dict(row) for row in con.execute(
        "SELECT mandate_id,mandate_sha256,mandate_json,stored_utc,extension_schema "
        "FROM authority_mandate_candidates ORDER BY mandate_id")]
    base = {"schema": EXTENSION_SCHEMA, "mandates": rows}
    tables = {row[0] for row in con.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")}
    if "authority_mandate_lifecycle_events" not in tables:
        return sha256(canonical(base))
    events = [dict(row) for row in con.execute(
        "SELECT event_id,mandate_id,operation,previous_event_sha256,event_sha256,event_json,"
        "native_receipt_json,native_receipt_sha256,stored_utc "
        "FROM authority_mandate_lifecycle_events ORDER BY sequence")]
    # Keep the pre-S11 hash stable for databases with no lifecycle events.
    # Once the first native event exists, the C655 extension hash commits to
    # the complete append-only transition history and its native receipts.
    committed = base if not events else {**base, "lifecycle_events": events}
    if "authority_mandate_registration_receipts" in tables:
        receipts = [dict(row) for row in con.execute(
            "SELECT mandate_id,mandate_sha256,receipt_json,receipt_sha256,native_event_id,stored_utc "
            "FROM authority_mandate_registration_receipts ORDER BY mandate_id")]
        if receipts:
            committed = {**committed, "registration_receipts": receipts}
    return sha256(canonical(committed))


def _c675_registry_merkle_inputs(base_snapshot: dict[str, Any],
                                 authority_extension: dict[str, Any]) -> list[dict[str, str]]:
    """Build privacy-minimal Merkle leaves for the complete C655/C675 state.

    The existing read-only 4A1 Merkle primitive supplies the tree rule. Leaves
    commit to the complete base and extension snapshots, plus opaque per-mandate
    membership commitments. Mandate identifiers and rights are not published in
    the Merkle index; they remain covered by the extension snapshot digest.
    """
    if type(base_snapshot) is not dict or type(authority_extension) is not dict:
        raise ValueError("C675_MERKLE_SNAPSHOT_OBJECTS_REQUIRED")
    hashes = authority_extension.get("mandate_sha256_by_id")
    statuses = authority_extension.get("effective_status_by_mandate_id")
    rights = authority_extension.get("effective_rights_by_mandate_id")
    if not isinstance(hashes, dict) or not isinstance(statuses, dict) or not isinstance(rights, dict):
        raise ValueError("C675_MERKLE_MANDATE_MAPS_REQUIRED")
    if set(hashes) != set(statuses) or set(hashes) != set(rights):
        raise ValueError("C675_MERKLE_MANDATE_MAPS_DIVERGE")
    raw: list[dict[str, Any]] = [
        {"leaf_ref": "c655/base-snapshot",
         "payload_sha256": sha256(canonical(base_snapshot))},
        {"leaf_ref": "c655/authority-extension",
         "payload_sha256": sha256(canonical(authority_extension))},
    ]
    for mandate_id in sorted(hashes):
        mandate_hash = hashes[mandate_id]
        effective_rights = rights[mandate_id]
        if (not _valid_sha256(mandate_hash) or not isinstance(statuses[mandate_id], str)
                or not isinstance(effective_rights, list)
                or any(not isinstance(value, str) for value in effective_rights)):
            raise ValueError("C675_MERKLE_MANDATE_STATE_INVALID")
        opaque_id = sha256(mandate_id.encode("utf-8"))
        state = {"mandate_sha256": mandate_hash,
                 "effective_status": statuses[mandate_id],
                 "effective_rights_sha256": sha256(canonical(sorted(set(effective_rights)))),
                 "extension_state_sha256": authority_extension.get("state_sha256"),
                 "lifecycle_head_sha256": authority_extension.get("lifecycle_head_sha256")}
        raw.append({"leaf_ref": f"c655/mandate/{opaque_id}",
                    "payload_sha256": sha256(canonical(state))})
    raw.sort(key=lambda item: item["leaf_ref"])
    return [{"leaf_ref": item["leaf_ref"], "payload_sha256": item["payload_sha256"],
             "leaf_sha256": sha256(canonical({"schema": "OBSIDIA_C675_MERKLE_LEAF_V1",
                 "leaf_ref": item["leaf_ref"], "payload_sha256": item["payload_sha256"]}))}
            for item in raw]


def _c675_merkle_commitment(base_snapshot: dict[str, Any],
                            authority_extension: dict[str, Any]) -> dict[str, Any]:
    from proofs.audit_merkle_readonly_4a1 import build_merkle_root
    leaves = _c675_registry_merkle_inputs(base_snapshot, authority_extension)
    binding = {"schema": "OBSIDIA_C675_REGISTRY_MERKLE_COMMITMENT_V1",
        "algorithm": "OBSIDIA_MERKLE_PAIRWISE_DUPLICATE_LAST_V1",
        "registry_id": base_snapshot.get("registry_id"),
        "registry_version": base_snapshot.get("registry_version"),
        "base_snapshot_sha256": sha256(canonical(base_snapshot)),
        "authority_extension_sha256": sha256(canonical(authority_extension)),
        "extension_state_sha256": authority_extension.get("state_sha256"),
        "extension_version": authority_extension.get("version"),
        "leaf_count": len(leaves),
        "leaf_refs_sha256": sha256(canonical([row["leaf_ref"] for row in leaves])),
        "merkle_root_sha256": build_merkle_root([row["leaf_sha256"] for row in leaves]),
        "local_integrity_status": "LOCAL_INTEGRITY_VERIFIED",
        "external_anchor_status": "EXTERNAL_ANCHOR_PENDING",
        "anti_rollback_status": "ANTI_ROLLBACK_NOT_PROVEN",
        "witness_recognized": False,
        "authorizing": False}
    result = {**binding, "leaf_index": {row["leaf_ref"]: index
            for index, row in enumerate(leaves)}, "leaf_sha256_by_ref": {
                row["leaf_ref"]: row["leaf_sha256"] for row in leaves}}
    result["commitment_sha256"] = sha256(canonical(result))
    return result


def verify_c675_registry_merkle_seal(request: dict[str, Any]) -> dict[str, Any]:
    """Recompute the complete local Merkle commitment; this is not a witness."""
    if type(request) is not dict or request.get("schema") != "OBSIDIA_C675_AUTHORITY_EXTENSION_ANCHOR_REQUEST_CANDIDATE_V1":
        return {"status": "HOLD", "reason": "C675_MERKLE_REQUEST_SCHEMA_INVALID",
                "local_integrity_status": "LOCAL_INTEGRITY_HOLD",
                "external_anchor_status": "EXTERNAL_ANCHOR_PENDING",
                "anti_rollback_status": "ANTI_ROLLBACK_NOT_PROVEN", "authorizing": False}
    payload = request.get("candidate_anchor_payload")
    base = payload.get("c655_base_snapshot") if isinstance(payload, dict) else None
    extension = payload.get("authority_extension") if isinstance(payload, dict) else None
    supplied = request.get("merkle_seal")
    try:
        expected = _c675_merkle_commitment(base, extension)
    except (TypeError, ValueError, KeyError) as exc:
        return {"status": "HOLD", "reason": f"C675_MERKLE_INPUT_INVALID:{exc}",
                "local_integrity_status": "LOCAL_INTEGRITY_HOLD",
                "external_anchor_status": "EXTERNAL_ANCHOR_PENDING",
                "anti_rollback_status": "ANTI_ROLLBACK_NOT_PROVEN", "authorizing": False}
    if (type(supplied) is not dict
            or {k: v for k, v in supplied.items() if k in expected} != expected
            or supplied.get("commitment_sha256") != expected["commitment_sha256"]
            or payload.get("merkle_seal") != supplied
            or request.get("candidate_anchor_payload_sha256") != sha256(canonical(payload))
            or request.get("native_publisher_input", {}).get("execution_context", {})
                .get("p1_authority_mandate_snapshot", {}).get("merkle_seal") != supplied):
        return {"status": "HOLD", "reason": "C675_MERKLE_COMMITMENT_DIVERGENCE",
                "local_integrity_status": "LOCAL_INTEGRITY_HOLD",
                "external_anchor_status": "EXTERNAL_ANCHOR_PENDING",
                "anti_rollback_status": "ANTI_ROLLBACK_NOT_PROVEN", "authorizing": False}
    unsigned = {k: v for k, v in supplied.items() if k != "commitment_sha256"}
    if supplied.get("commitment_sha256") != sha256(canonical(unsigned)):
        return {"status": "HOLD", "reason": "C675_MERKLE_COMMITMENT_HASH_INVALID",
                "local_integrity_status": "LOCAL_INTEGRITY_HOLD",
                "external_anchor_status": "EXTERNAL_ANCHOR_PENDING",
                "anti_rollback_status": "ANTI_ROLLBACK_NOT_PROVEN", "authorizing": False}
    return {"status": "LOCAL_INTEGRITY_VERIFIED", "reason": None,
        "merkle_root_sha256": supplied["merkle_root_sha256"],
        "leaf_count": supplied["leaf_count"],
        "commitment_sha256": supplied["commitment_sha256"],
        "local_integrity_status": "LOCAL_INTEGRITY_VERIFIED",
        "external_anchor_status": "EXTERNAL_ANCHOR_PENDING",
        "anti_rollback_status": "ANTI_ROLLBACK_NOT_PROVEN",
        "witness_recognized": False, "authorizing": False}


def prepare_c675_mandate_inclusion_proof(request: dict[str, Any],
                                         mandate_id: str) -> dict[str, Any]:
    """Prepare a privacy-minimal, non-authorizing proof for one mandate leaf."""
    from proofs.audit_merkle_readonly_4a1 import build_merkle_inclusion_proof
    review = verify_c675_registry_merkle_seal(request)
    if review.get("status") != "LOCAL_INTEGRITY_VERIFIED":
        return {"status": "HOLD", "reason": review.get("reason"), "authorizing": False}
    payload = request["candidate_anchor_payload"]
    leaves = _c675_registry_merkle_inputs(payload["c655_base_snapshot"], payload["authority_extension"])
    leaf_ref = "c655/mandate/" + sha256(mandate_id.encode("utf-8"))
    index = next((i for i, leaf in enumerate(leaves) if leaf["leaf_ref"] == leaf_ref), None)
    if index is None:
        return {"status": "HOLD", "reason": "C675_MANDATE_LEAF_NOT_IN_SNAPSHOT", "authorizing": False}
    proof = build_merkle_inclusion_proof([leaf["leaf_sha256"] for leaf in leaves], index)
    return {"schema": "OBSIDIA_C675_MANDATE_INCLUSION_PROOF_CANDIDATE_V1",
        "status": "INCLUSION_PROOF_PREPARED_NOT_ANCHORED",
        "registry_id": payload["c655_base_snapshot"].get("registry_id"),
        "mandate_ref_sha256": sha256(mandate_id.encode("utf-8")),
        "mandate_sha256": payload["authority_extension"]["mandate_sha256_by_id"][mandate_id],
        "merkle_commitment_sha256": review["commitment_sha256"],
        "merkle_root_sha256": review["merkle_root_sha256"],
        "proof": proof, "authorizing": False}


def verify_c675_mandate_inclusion_proof(request: dict[str, Any],
                                        proof_envelope: dict[str, Any]) -> dict[str, Any]:
    from proofs.audit_merkle_readonly_4a1 import verify_merkle_inclusion_proof
    review = verify_c675_registry_merkle_seal(request)
    proof = proof_envelope.get("proof") if isinstance(proof_envelope, dict) else None
    seal = request.get("merkle_seal") if isinstance(request, dict) else None
    payload = request.get("candidate_anchor_payload", {}) if isinstance(request, dict) else {}
    extension = payload.get("authority_extension", {}) if isinstance(payload, dict) else {}
    mandate_ref = proof_envelope.get("mandate_ref_sha256") if isinstance(proof_envelope, dict) else None
    mandate_id = next((mid for mid in extension.get("mandate_sha256_by_id", {})
                       if sha256(mid.encode("utf-8")) == mandate_ref), None)
    expected_hash = extension.get("mandate_sha256_by_id", {}).get(mandate_id) if mandate_id else None
    valid = bool(review.get("status") == "LOCAL_INTEGRITY_VERIFIED"
        and isinstance(seal, dict)
        and proof_envelope.get("schema") == "OBSIDIA_C675_MANDATE_INCLUSION_PROOF_CANDIDATE_V1"
        and proof_envelope.get("merkle_commitment_sha256") == review.get("commitment_sha256")
        and proof_envelope.get("merkle_root_sha256") == review.get("merkle_root_sha256")
        and proof_envelope.get("mandate_sha256") == expected_hash
        and isinstance(proof, dict) and proof.get("root_sha256") == review.get("merkle_root_sha256")
        and verify_merkle_inclusion_proof(proof))
    return {"status": "INCLUSION_PROOF_VERIFIED_LOCAL_CANDIDATE" if valid else "HOLD",
        "reason": None if valid else "C675_MANDATE_INCLUSION_PROOF_INVALID_OR_DIVERGENT",
        "local_integrity_status": "LOCAL_INTEGRITY_VERIFIED" if valid else "LOCAL_INTEGRITY_HOLD",
        "external_anchor_status": "EXTERNAL_ANCHOR_PENDING",
        "anti_rollback_status": "ANTI_ROLLBACK_NOT_PROVEN",
        "witness_recognized": False, "authorizing": False}


def _read_mandate_lifecycle(con: sqlite3.Connection, mandate_id: str) -> dict[str, Any]:
    rows = con.execute(
        "SELECT sequence,event_id,operation,previous_event_sha256,event_sha256,event_json,"
        "native_receipt_json,native_receipt_sha256,stored_utc "
        "FROM authority_mandate_lifecycle_events WHERE mandate_id=? ORDER BY sequence",
        (mandate_id,)).fetchall()
    current = {"status": "CANDIDATE", "effective_rights": None, "restricted_rights": None,
               "revocation_status": "NOT_ACTIVE_CANDIDATE", "qualification_state": "UNQUALIFIED",
               "qualification_record": None, "qualification_record_sha256": None,
               "qualification_review": None, "qualification_policy": None,
               "qualification_evidence_reviews": {},
               "effective_qualification_rights": [], "qualification_operation_refs": [],
               "authorizing": False}
    mandate_row = con.execute(
        "SELECT mandate_sha256,mandate_json FROM authority_mandate_candidates WHERE mandate_id=?",
        (mandate_id,)).fetchone()
    if mandate_row is None:
        return {**current, "event_count": 0, "event_ids": [], "lifecycle_head_sha256": None,
                "lifecycle_chain_valid": False, "native_receipt_sha256s": [], "authorizing": False}
    mandate = json.loads(mandate_row["mandate_json"])
    previous = None
    verified = True
    event_ids: list[str] = []
    for row in rows:
        try:
            event = json.loads(row["event_json"])
            receipt = json.loads(row["native_receipt_json"])
        except (json.JSONDecodeError, TypeError):
            verified = False
            break
        actual_digest = sha256(canonical(event))
        if (row["previous_event_sha256"] != previous
                or row["event_sha256"] != actual_digest
                or row["event_id"] != event.get("event_id")
                or event.get("mandate_id") != mandate_id
                or event.get("mandate_sha256") != mandate_row["mandate_sha256"]
                or event.get("prior_lifecycle_head_sha256") != previous
                or event.get("operation") not in {"MANDATE_SUSPEND", "MANDATE_RESTRICT", "MANDATE_REVOKE",
                    "MANDATE_QUALIFICATION_UPDATED", "MANDATE_CONDITIONAL_RESTORE"}
                or event.get("lab_only") is not True
                or event.get("authorizing") is not False
                or receipt.get("anchor_id") != actual_digest
                or receipt.get("operation") != event.get("operation")
                or row["native_receipt_sha256"] != sha256(canonical(receipt))):
            verified = False
            break
        expected_status = {"MANDATE_SUSPEND": "SUSPENDED", "MANDATE_RESTRICT": "RESTRICTED",
                           "MANDATE_REVOKE": "REVOKED",
                           "MANDATE_CONDITIONAL_RESTORE": "CANDIDATE"}.get(event["operation"], current["status"])
        expected_revocation = (current.get("revocation_status")
            if event["operation"] == "MANDATE_QUALIFICATION_UPDATED" else
            ("RESTORATION_CANDIDATE_AFTER_REVOCATION" if current.get("status") == "REVOKED" else
             "RESTORATION_CANDIDATE_AFTER_SUSPENSION") if event["operation"] == "MANDATE_CONDITIONAL_RESTORE" else
            expected_status)
        rights = event.get("effective_rights")
        if (event.get("effective_status") != expected_status
                or event.get("revocation_status") != expected_revocation
                or not isinstance(rights, list)
                or any(not isinstance(value, str) for value in rights)
                or (expected_status == "RESTRICTED" and not set(rights).issubset(set(mandate.get("rights", []))))
                or (expected_status in {"SUSPENDED", "REVOKED"} and rights)):
            verified = False
            break
        if event["operation"] == "MANDATE_CONDITIONAL_RESTORE":
            review = event.get("restoration_review")
            prior_lifecycle = {**current, "event_count": len(event_ids), "event_ids": list(event_ids),
                "lifecycle_head_sha256": previous, "lifecycle_chain_valid": verified}
            valid_review = _validate_conditional_restoration_review(
                mandate, prior_lifecycle, review, now=_qualification_time(event.get("occurred_utc")),
                expected_rights=rights, restorer_ref=(review or {}).get("restorer_ref") if isinstance(review, dict) else None)
            if not valid_review.get("valid"):
                verified = False
                break
        qualification = current.get("qualification_record")
        qualification_hash = current.get("qualification_record_sha256")
        qualification_review = current.get("qualification_review")
        qualification_policy = current.get("qualification_policy")
        qualification_evidence_reviews = current.get("qualification_evidence_reviews", {})
        qualified_rights = current.get("effective_qualification_rights", [])
        operation_refs = current.get("qualification_operation_refs", [])
        qualification_state = current.get("qualification_state", "UNQUALIFIED")
        if event["operation"] == "MANDATE_QUALIFICATION_UPDATED":
            snapshot = event.get("qualification_snapshot")
            if (type(snapshot) is not dict
                    or set(snapshot) != {"qualification", "policy", "evidence_reviews", "review", "evaluated_at_utc"}
                    or type(snapshot.get("qualification")) is not dict
                    or type(snapshot.get("policy")) is not dict
                    or type(snapshot.get("evidence_reviews")) is not dict
                    or type(snapshot.get("review")) is not dict):
                verified = False
                break
            qualification = snapshot["qualification"]
            qualification_hash = sha256(canonical(qualification))
            review = snapshot["review"]
            qualification_review = review
            qualification_policy = snapshot["policy"]
            qualification_evidence_reviews = snapshot["evidence_reviews"]
            qualification_state = review.get("qualification_state")
            qualified_rights = review.get("effective_rights", [])
            operation_refs = review.get("permitted_operation_refs", [])
            expected_qualification_rights = current.get("effective_rights")
            if expected_qualification_rights is None:
                expected_qualification_rights = list(mandate.get("rights", []))
            if (qualification.get("schema") != CONTEXTUAL_QUALIFICATION_REQUEST_SCHEMA
                    or qualification.get("mandate_id") != mandate_id
                    or qualification.get("mandate_sha256") != mandate_row["mandate_sha256"]
                    or event.get("effective_status") != current.get("status")
                    or event.get("revocation_status") != current.get("revocation_status")
                    or event.get("effective_rights") != expected_qualification_rights
                    or qualification_state not in CONTEXTUAL_QUALIFICATION_STATES
                    or review.get("authorizing") is not False
                    or review.get("effective") is not False
                    or not isinstance(qualified_rights, list)
                    or not set(qualified_rights).issubset(set(mandate.get("rights", [])))
                    or not isinstance(operation_refs, list)):
                verified = False
                break
        elif event["operation"] == "MANDATE_SUSPEND":
            qualification_state, qualified_rights = "SUSPENDED", []
        elif event["operation"] == "MANDATE_REVOKE":
            qualification_state, qualified_rights = "REVOKED", []
        elif event["operation"] == "MANDATE_RESTRICT":
            qualified_rights = sorted(set(qualified_rights).intersection(set(rights)))
        elif event["operation"] == "MANDATE_CONDITIONAL_RESTORE":
            restoration = event.get("restoration_review", {})
            qualification_snapshot = restoration.get("qualification_snapshot")
            if isinstance(qualification_snapshot, dict):
                qualification = qualification_snapshot.get("qualification")
                qualification_hash = sha256(canonical(qualification)) if isinstance(qualification, dict) else None
                qualification_review = qualification_snapshot.get("review")
                qualification_policy = qualification_snapshot.get("policy")
                qualification_evidence_reviews = qualification_snapshot.get("evidence_reviews", {})
            restored_qualification = restoration.get("qualification_review")
            if restored_qualification is None and isinstance(qualification_snapshot, dict):
                restored_qualification = qualification_snapshot.get("review")
            if isinstance(restored_qualification, dict):
                qualification_state = restored_qualification.get("qualification_state", "UNQUALIFIED")
                qualified_rights = list(restored_qualification.get("effective_rights", []))
                operation_refs = list(restored_qualification.get("permitted_operation_refs", []))
        current = {"status": event.get("effective_status"),
                   "effective_rights": event.get("effective_rights"),
                   "restricted_rights": event.get("effective_rights") if event.get("operation") == "MANDATE_RESTRICT" else current.get("restricted_rights"),
                   "revocation_status": event.get("revocation_status"),
                   "qualification_state": qualification_state,
                   "qualification_record": qualification,
                   "qualification_record_sha256": qualification_hash,
                   "qualification_review": qualification_review,
                   "qualification_policy": qualification_policy,
                   "qualification_evidence_reviews": qualification_evidence_reviews,
                   "effective_qualification_rights": qualified_rights,
                   "qualification_operation_refs": operation_refs,
                   "authorizing": False}
        previous = actual_digest
        event_ids.append(row["event_id"])
    return {**current, "event_count": len(event_ids), "event_ids": event_ids,
            "lifecycle_head_sha256": previous, "lifecycle_chain_valid": verified,
            "native_receipt_sha256s": [row["native_receipt_sha256"] for row in rows] if verified else [],
            "authorizing": False}


def _valid_sha256(value: Any) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _qualification_time(value: Any) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return parsed.astimezone(timezone.utc) if parsed.tzinfo is not None else None
    except (TypeError, ValueError):
        return None


def _validate_conditional_restoration_review(mandate: dict[str, Any], lifecycle: dict[str, Any],
        review: Any, *, now: datetime | None, expected_rights: Any,
        restorer_ref: str | None) -> dict[str, Any]:
    """Validate an explicit, evidence-referenced restoration review.

    The review is usable only inside the temporary C655 laboratory. Its evidence
    references and signed lab approval exercise the native contract; they do not
    authenticate a real authority or activate a mandate.
    """
    required = {"schema", "mandate_id", "mandate_sha256", "prior_lifecycle_head_sha256",
        "prior_lifecycle_event_ids", "prior_effective_status", "competent_authority_ref",
        "competent_authority_mandate_ref", "competent_authority_mandate_sha256",
        "restorer_ref", "subject_ref", "function_ref", "jurisdiction_ref",
        "reviewed_at_utc", "requested_rights", "condition_reviews", "qualification_snapshot",
        "organization_relation_evidence_reviews", "review_status", "laboratory_only", "authorizing"}
    if type(review) is not dict or set(review) != required:
        return {"valid": False, "reason": "RESTORATION_REVIEW_SCHEMA_INVALID"}
    if (review.get("schema") != "OBSIDIA_C655_CONDITIONAL_RESTORATION_REVIEW_V1"
            or review.get("mandate_id") != mandate.get("mandate_id")
            or review.get("mandate_sha256") != sha256(canonical(mandate))
            or review.get("prior_lifecycle_head_sha256") != lifecycle.get("lifecycle_head_sha256")
            or review.get("prior_lifecycle_event_ids") != lifecycle.get("event_ids", [])
            or review.get("prior_effective_status") != lifecycle.get("status")
            or lifecycle.get("status") not in {"SUSPENDED", "REVOKED"}
            or review.get("competent_authority_ref") != mandate.get("origin_authority_ref")
            or review.get("competent_authority_mandate_ref") != mandate.get("origin_authority_ref")
            or not _valid_sha256(review.get("competent_authority_mandate_sha256"))
            or review.get("restorer_ref") != restorer_ref
            or not isinstance(restorer_ref, str) or not restorer_ref.strip()
            or review.get("subject_ref") != mandate.get("holder")
            or review.get("function_ref") != mandate.get("function")
            or review.get("jurisdiction_ref") != mandate.get("jurisdiction")
            or review.get("review_status") != "CONDITIONS_REVIEWED_SYNTHETIC_LAB"
            or review.get("laboratory_only") is not True or review.get("authorizing") is not False):
        return {"valid": False, "reason": "RESTORATION_REVIEW_BINDING_OR_AUTHORITY_MISMATCH"}
    review_at = _qualification_time(review.get("reviewed_at_utc"))
    event_at = now.astimezone(timezone.utc) if isinstance(now, datetime) and now.tzinfo else None
    # validate_candidate_mandate deliberately checks structural bounds with
    # check_current=False. Restoration is a current-status transition, so use
    # the native temporal contract with its current-window check at both the
    # review instant and the event instant.
    from scripts.obsidia_founder_genesis_candidate_v1 import review_mandate_temporal_scope
    review_window = (review_mandate_temporal_scope(mandate, now=review_at)
                     if review_at is not None else {"valid": False})
    event_window = (review_mandate_temporal_scope(mandate, now=event_at)
                    if event_at is not None else {"valid": False})
    if (review_at is None or event_at is None or review_at > event_at
            or not validate_candidate_mandate(mandate).get("valid")
            or review_window.get("valid") is not True
            or event_window.get("valid") is not True):
        return {"valid": False, "reason": "RESTORATION_MANDATE_TEMPORAL_SCOPE_INVALID"}
    allowed_rights = lifecycle.get("restricted_rights")
    if allowed_rights is None:
        allowed_rights = mandate.get("rights", [])
    rights = review.get("requested_rights")
    if (not isinstance(rights, list) or not rights
            or any(not isinstance(item, str) or not item.strip() for item in rights)
            or rights != expected_rights
            or not set(rights).issubset(set(allowed_rights))):
        return {"valid": False, "reason": "RESTORATION_RIGHTS_EXCEED_CURRENT_RESTRICTIONS"}
    history_ids = lifecycle.get("event_ids", [])
    if (type(history_ids) is not list or any(not isinstance(item, str) for item in history_ids)
            or review.get("prior_lifecycle_head_sha256") != lifecycle.get("lifecycle_head_sha256")):
        return {"valid": False, "reason": "RESTORATION_HISTORY_BINDING_INVALID"}
    required_reviews = {"assignment_conditions", "facts_and_gravity", "corrections",
        "current_evidence", "applicable_restrictions", "historical_events"}
    if lifecycle.get("status") == "REVOKED":
        required_reviews.add("revocation_disposition")
    condition_reviews = review.get("condition_reviews")
    if type(condition_reviews) is not dict or set(condition_reviews) != required_reviews:
        return {"valid": False, "reason": "RESTORATION_CONDITION_REVIEW_SET_INCOMPLETE"}
    for kind, item in condition_reviews.items():
        if (type(item) is not dict or set(item) != {"status", "evidence_refs"}
                or item.get("status") != "SUPPORTED_SYNTHETIC_LAB"
                or type(item.get("evidence_refs")) is not list or not item["evidence_refs"]):
            return {"valid": False, "reason": "RESTORATION_CONDITION_REVIEW_UNSUPPORTED:" + kind}
        for evidence in item["evidence_refs"]:
            if (type(evidence) is not dict
                    or set(evidence) != {"evidence_ref", "source_ref", "sha256", "provenance_ref", "observed_at_utc"}
                    or any(not isinstance(evidence.get(key), str) or not evidence[key].strip()
                           for key in ("evidence_ref", "source_ref", "provenance_ref"))
                    or not _valid_sha256(evidence.get("sha256"))
                    or _qualification_time(evidence.get("observed_at_utc")) is None
                    or _qualification_time(evidence.get("observed_at_utc")) > review_at):
                return {"valid": False, "reason": "RESTORATION_EVIDENCE_REFERENCE_INVALID:" + kind}
    qualification_review = None
    snapshot = review.get("qualification_snapshot")
    if mandate.get("qualification_required") is True:
        if (type(snapshot) is not dict
                or set(snapshot) != {"qualification", "policy", "evidence_reviews", "review", "evaluated_at_utc"}
                or type(snapshot.get("qualification")) is not dict
                or type(snapshot.get("policy")) is not dict
                or type(snapshot.get("evidence_reviews")) is not dict):
            return {"valid": False, "reason": "RESTORATION_REQUIRED_QUALIFICATION_MISSING"}
        q = snapshot["qualification"]
        qualification_at = _qualification_time(snapshot.get("evaluated_at_utc"))
        if qualification_at is None or qualification_at > review_at:
            return {"valid": False, "reason": "RESTORATION_QUALIFICATION_TIME_INVALID"}
        qualification_review = evaluate_contextual_qualification_request(q, snapshot["policy"],
            snapshot["evidence_reviews"], now=qualification_at, laboratory=True, mandate_rights=rights)
        if (q.get("mandate_id") != mandate.get("mandate_id")
                or q.get("mandate_sha256") != sha256(canonical(mandate))
                or q.get("beneficiary_ref") != mandate.get("holder")
                or q.get("function_ref") != mandate.get("function")
                or q.get("jurisdiction_ref") != mandate.get("jurisdiction")
                or q.get("authority_origin_ref") != mandate.get("origin_authority_ref")
                or qualification_review != snapshot.get("review")
                or qualification_review.get("qualification_state") not in {"QUALIFIED", "RESTRICTED"}
                or not set(qualification_review.get("effective_rights", [])).issubset(set(rights))):
            return {"valid": False, "reason": "RESTORATION_QUALIFICATION_NOT_CURRENTLY_VALID"}
        if isinstance(mandate.get("organization_binding"), dict):
            relation_review = review_mandate_organization_relationship(mandate,
                lifecycle={"qualification_record": q, "qualification_policy": snapshot["policy"],
                    "effective_rights": rights},
                current_evidence_reviews=review.get("organization_relation_evidence_reviews"), now=review_at)
            if relation_review.get("verified") is not True:
                return {"valid": False, "reason": "RESTORATION_ORGANIZATION_RELATION_NOT_CURRENT"}
    elif snapshot is not None:
        return {"valid": False, "reason": "RESTORATION_UNEXPECTED_QUALIFICATION_SNAPSHOT"}
    elif review.get("organization_relation_evidence_reviews") not in (None, {}):
        return {"valid": False, "reason": "RESTORATION_UNEXPECTED_ORGANIZATION_RELATION_EVIDENCE"}
    return {"valid": True, "reason": None, "qualification_review": qualification_review}


def contextual_qualification_policy_body(policy: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in policy.items() if key != "policy_authentication"}


def _validate_relationship_context(context: Any, *, function_ref: str,
                                  jurisdiction_ref: str) -> dict[str, Any]:
    fields = {"organization_ref", "relationship_ref", "relationship_kind",
              "function_ref", "jurisdiction_ref", "contract_ref", "mission_ref"}
    if type(context) is not dict or set(context) != fields:
        return {"valid": False, "reason": "ORGANIZATION_RELATION_CONTEXT_SCHEMA_INVALID"}
    for field in ("organization_ref", "relationship_ref", "relationship_kind"):
        if not isinstance(context.get(field), str) or not context[field].strip():
            return {"valid": False, "reason": "ORGANIZATION_RELATION_CONTEXT_REFERENCE_INVALID"}
    if context.get("relationship_kind") not in {
            "EMPLOYMENT", "ORGANIZATIONAL_ROLE", "CONTRACTOR", "SERVICE_PROVIDER"}:
        return {"valid": False, "reason": "ORGANIZATION_RELATION_KIND_UNSUPPORTED"}
    if context.get("function_ref") != function_ref or context.get("jurisdiction_ref") != jurisdiction_ref:
        return {"valid": False, "reason": "ORGANIZATION_RELATION_FUNCTION_OR_JURISDICTION_MISMATCH"}
    for field in ("contract_ref", "mission_ref"):
        value = context.get(field)
        if value is not None and (not isinstance(value, str) or not value.strip()):
            return {"valid": False, "reason": f"ORGANIZATION_RELATION_{field.upper()}_INVALID"}
    return {"valid": True, "reason": None}


def _required_relationship_assertions(context: dict[str, Any]) -> set[str]:
    required = {"organization_membership", f"function:{context['function_ref']}",
                f"relationship:{context['relationship_ref']}"}
    if context.get("contract_ref"):
        required.add(f"contract:{context['contract_ref']}")
    if context.get("mission_ref"):
        required.add(f"mission:{context['mission_ref']}")
    return required


def validate_contextual_qualification_policy(policy: dict[str, Any] | None, *,
        now: datetime | None = None, laboratory: bool = False) -> dict[str, Any]:
    """Validate the shape and scope of one qualification policy.

    Production recognition is deliberately not inferred from a valid JSON
    object. A lab policy is accepted only in an explicitly isolated caller
    mode; candidate and recognized policy cryptography/authority stay separate.
    """
    base = {"schema": "OBSIDIA_C655_CONTEXTUAL_QUALIFICATION_POLICY_REVIEW_V1",
        "policy_valid": False, "policy_recognized": False, "authorizing": False}
    if type(policy) is not dict or policy.get("schema") != CONTEXTUAL_QUALIFICATION_POLICY_SCHEMA:
        return {**base, "status": "HOLD", "reason": "QUALIFICATION_POLICY_SCHEMA_INVALID"}
    required = {"schema", "policy_id", "policy_version", "status", "jurisdiction_refs",
        "function_refs", "principal_kinds", "valid_from_utc", "expires_utc",
        "evidence_expression", "provisional", "restricted_rules",
        "non_derogable_operation_refs", "authority_mandate_ref", "authority_mandate_sha256",
        "policy_authentication"}
    if not required.issubset(policy):
        return {**base, "status": "HOLD", "reason": "QUALIFICATION_POLICY_FIELDS_MISSING",
            "missing": sorted(required - set(policy))}
    if (not isinstance(policy.get("policy_id"), str) or not policy["policy_id"].strip()
            or not isinstance(policy.get("policy_version"), str) or not policy["policy_version"].strip()
            or policy.get("status") not in {"CANDIDATE_NOT_RECOGNIZED", "RECOGNIZED", "LAB_ONLY"}):
        return {**base, "status": "HOLD", "reason": "QUALIFICATION_POLICY_ID_VERSION_OR_STATUS_INVALID"}
    for key in ("jurisdiction_refs", "function_refs", "principal_kinds",
                "non_derogable_operation_refs"):
        values = policy.get(key)
        if not isinstance(values, list) or not values or any(not isinstance(v, str) or not v.strip() for v in values):
            return {**base, "status": "HOLD", "reason": f"QUALIFICATION_POLICY_{key.upper()}_INVALID"}
    if not NON_DEROGABLE_QUALIFICATION_OPERATIONS.issubset(set(policy["non_derogable_operation_refs"])):
        return {**base, "status": "HOLD", "reason": "QUALIFICATION_POLICY_OMITS_NON_DEROGABLE_INVARIANTS"}
    issued, expires = _qualification_time(policy.get("valid_from_utc")), _qualification_time(policy.get("expires_utc"))
    clock = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    if issued is None or expires is None or expires <= issued or not issued <= clock < expires:
        return {**base, "status": "HOLD", "reason": "QUALIFICATION_POLICY_EXPIRED_OR_TIME_INVALID"}
    expression = policy.get("evidence_expression")
    if (type(expression) is not dict or set(expression) != {"all_of", "any_of"}
            or not isinstance(expression.get("all_of"), list)
            or not isinstance(expression.get("any_of"), list)):
        return {**base, "status": "HOLD", "reason": "QUALIFICATION_EVIDENCE_EXPRESSION_INVALID"}
    all_kinds = expression["all_of"]
    groups = expression["any_of"]
    if (any(kind not in CONTEXTUAL_EVIDENCE_KINDS for kind in all_kinds)
            or any(not isinstance(group, list) or not group
                or any(kind not in CONTEXTUAL_EVIDENCE_KINDS for kind in group) for group in groups)):
        return {**base, "status": "HOLD", "reason": "QUALIFICATION_EVIDENCE_KIND_UNSUPPORTED"}
    provisional = policy.get("provisional")
    provisional_fields = {"enabled", "max_duration_seconds", "max_cumulative_duration_seconds",
        "max_renewals", "allowed_operation_refs", "allowed_rights", "forbidden_operation_refs",
        "requires_reason", "requires_missing_evidence"}
    if type(provisional) is not dict or set(provisional) != provisional_fields:
        return {**base, "status": "HOLD", "reason": "QUALIFICATION_PROVISIONAL_POLICY_INVALID"}
    if type(provisional.get("enabled")) is not bool:
        return {**base, "status": "HOLD", "reason": "QUALIFICATION_PROVISIONAL_POLICY_INVALID"}
    if provisional["enabled"]:
        if (type(provisional.get("max_duration_seconds")) is not int or provisional["max_duration_seconds"] <= 0
                or type(provisional.get("max_cumulative_duration_seconds")) is not int
                or provisional["max_cumulative_duration_seconds"] <= 0
                or type(provisional.get("max_renewals")) is not int or provisional["max_renewals"] < 0
                or type(provisional.get("requires_reason")) is not bool
                or type(provisional.get("requires_missing_evidence")) is not bool):
            return {**base, "status": "HOLD", "reason": "QUALIFICATION_PROVISIONAL_LIMITS_MUST_BE_EXPLICIT"}
        for key in ("allowed_operation_refs", "allowed_rights", "forbidden_operation_refs"):
            vals = provisional.get(key)
            if not isinstance(vals, list) or any(not isinstance(v, str) or not v.strip() for v in vals):
                return {**base, "status": "HOLD", "reason": f"QUALIFICATION_PROVISIONAL_{key.upper()}_INVALID"}
        if NON_DEROGABLE_QUALIFICATION_OPERATIONS.intersection(provisional["allowed_operation_refs"]):
            return {**base, "status": "HOLD", "reason": "QUALIFICATION_PROVISIONAL_POLICY_OVERRIDES_INVARIANT"}
    if not isinstance(policy.get("restricted_rules"), list):
        return {**base, "status": "HOLD", "reason": "QUALIFICATION_RESTRICTED_RULES_INVALID"}
    for rule in policy["restricted_rules"]:
        if (type(rule) is not dict or set(rule) != {"missing_kinds", "allowed_operation_refs", "allowed_rights"}
                or not isinstance(rule["missing_kinds"], list)
                or any(k not in CONTEXTUAL_EVIDENCE_KINDS for k in rule["missing_kinds"])
                or not isinstance(rule["allowed_operation_refs"], list)
                or not isinstance(rule["allowed_rights"], list)):
            return {**base, "status": "HOLD", "reason": "QUALIFICATION_RESTRICTED_RULE_INVALID"}
        if NON_DEROGABLE_QUALIFICATION_OPERATIONS.intersection(rule["allowed_operation_refs"]):
            return {**base, "status": "HOLD", "reason": "QUALIFICATION_RESTRICTED_RULE_OVERRIDES_INVARIANT"}
    body = contextual_qualification_policy_body(policy)
    policy_hash = sha256(canonical(body))
    auth = policy.get("policy_authentication")
    if (laboratory and policy.get("status") == "LAB_ONLY" and isinstance(auth, dict)
            and auth.get("laboratory_only") is True and auth.get("authorizing") is False):
        return {**base, "status": "VALID_LAB_POLICY", "reason": "SYNTHETIC_LAB_POLICY_ONLY",
            "policy_valid": True, "policy_recognized": False, "policy_sha256": policy_hash,
            "laboratory_only": True}
    if policy.get("status") == "CANDIDATE_NOT_RECOGNIZED":
        return {**base, "status": "HOLD", "reason": "QUALIFICATION_POLICY_NOT_RECOGNIZED",
            "policy_valid": True, "policy_sha256": policy_hash}
    return {**base, "status": "HOLD", "reason": "NATIVE_QUALIFICATION_POLICY_AUTHORITY_RESOLVER_NOT_CONFIGURED",
        "policy_valid": True, "policy_sha256": policy_hash}


def prepare_contextual_qualification_request(*, qualification_id: str,
        beneficiary_ref: str, stable_subject_anchor_sha256: str, principal_kind: str,
        function_ref: str, jurisdiction_ref: str, authority_origin_ref: str,
        mandate_id: str, mandate_sha256: str, requested_operation_ref: str,
        requested_rights: list[str], responsibilities: list[str], duties: list[str],
        limits: list[str], qualification_reason: str, evidence: list[dict[str, Any]],
        missing_evidence: list[str], provisional_level: str, risk_context_ref: str,
        policy: dict[str, Any], starts_utc: str, expires_utc: str,
        obligations: list[str], prohibited_operations: list[str],
        suspension_conditions: list[str], revocation_conditions: list[str],
        reevaluation_conditions: list[str], authority_signature_ref: str | None = None,
        evidence_refs: list[str] | None = None, previous_qualification_ref: str | None = None,
        renewal_number: int = 0, cumulative_provisional_seconds: int = 0,
        relationship_context: dict[str, Any] | None = None) -> dict[str, Any]:
    """Prepare an immutable, unsigned contextual qualification act envelope."""
    body = contextual_qualification_policy_body(policy)
    start, end = _qualification_time(starts_utc), _qualification_time(expires_utc)
    if (not isinstance(policy, dict) or policy.get("schema") != CONTEXTUAL_QUALIFICATION_POLICY_SCHEMA
            or start is None or end is None or end <= start):
        raise ValueError("QUALIFICATION_REQUEST_POLICY_OR_WINDOW_INVALID")
    arrays = {"requested_rights": requested_rights, "responsibilities": responsibilities,
        "duties": duties, "limits": limits, "evidence": evidence,
        "missing_evidence": missing_evidence, "obligations": obligations,
        "prohibited_operations": prohibited_operations, "suspension_conditions": suspension_conditions,
        "revocation_conditions": revocation_conditions, "reevaluation_conditions": reevaluation_conditions}
    for name, value in arrays.items():
        if not isinstance(value, list) or any(not isinstance(item, (dict if name == "evidence" else str)) for item in value):
            raise ValueError(f"QUALIFICATION_REQUEST_{name.upper()}_INVALID")
    if (not all(isinstance(v, str) and v.strip() for v in (qualification_id, beneficiary_ref,
            function_ref, jurisdiction_ref, authority_origin_ref, mandate_id,
            requested_operation_ref, qualification_reason, risk_context_ref, provisional_level))
            or not _valid_sha256(stable_subject_anchor_sha256)
            or not _valid_sha256(mandate_sha256)
            or not isinstance(principal_kind, str) or not principal_kind.strip()
            or type(renewal_number) is not int or renewal_number < 0
            or type(cumulative_provisional_seconds) is not int or cumulative_provisional_seconds < 0):
        raise ValueError("QUALIFICATION_REQUEST_IDENTITY_OR_BINDING_INVALID")
    relationship_review = None
    if relationship_context is not None:
        relationship_review = _validate_relationship_context(
            relationship_context, function_ref=function_ref, jurisdiction_ref=jurisdiction_ref)
        if relationship_review.get("valid") is not True:
            raise ValueError(relationship_review.get("reason", "ORGANIZATION_RELATION_CONTEXT_INVALID"))
    record = {"schema": CONTEXTUAL_QUALIFICATION_REQUEST_SCHEMA,
        "qualification_id": qualification_id, "beneficiary_ref": beneficiary_ref,
        "stable_subject_anchor_sha256": stable_subject_anchor_sha256,
        "principal_kind": principal_kind, "function_ref": function_ref,
        "jurisdiction_ref": jurisdiction_ref, "authority_origin_ref": authority_origin_ref,
        "mandate_id": mandate_id, "mandate_sha256": mandate_sha256,
        "requested_operation_ref": requested_operation_ref, "requested_rights": requested_rights,
        "responsibilities": responsibilities, "duties": duties, "limits": limits,
        "qualification_reason": qualification_reason, "evidence": evidence,
        "missing_evidence": missing_evidence, "provisional_level": provisional_level,
        "policy_ref": policy.get("policy_id"), "policy_version": policy.get("policy_version"),
        "policy_sha256": sha256(canonical(body)), "risk_context_ref": risk_context_ref,
        "starts_utc": start.isoformat().replace("+00:00", "Z"),
        "expires_utc": end.isoformat().replace("+00:00", "Z"),
        "obligations": obligations, "prohibited_operations": prohibited_operations,
        "suspension_conditions": suspension_conditions,
        "revocation_conditions": revocation_conditions,
        "reevaluation_conditions": reevaluation_conditions,
        "authority_signature_ref": authority_signature_ref,
        "evidence_refs": evidence_refs or [item.get("evidence_ref") for item in evidence],
        "previous_qualification_ref": previous_qualification_ref,
        "renewal_number": renewal_number,
        "cumulative_provisional_seconds": cumulative_provisional_seconds,
        "signature_created": False, "authorizing": False}
    if relationship_context is not None:
        record["relationship_context"] = dict(relationship_context)
    return {"schema": "OBSIDIA_C655_CONTEXTUAL_QUALIFICATION_UNSIGNED_CANDIDATE_V1",
        "status": "PREPARED_UNSIGNED_CANDIDATE", "qualification": record,
        "qualification_sha256": sha256(canonical(record)),
        "signing_domain": CONTEXTUAL_QUALIFICATION_DOMAIN.decode("ascii").rstrip("\x00"),
        "signing_input_base64": __import__("base64").b64encode(
            CONTEXTUAL_QUALIFICATION_DOMAIN + canonical(record)).decode("ascii"),
        "signing_input_sha256": sha256(CONTEXTUAL_QUALIFICATION_DOMAIN + canonical(record)),
        "signature_created": False, "registry_mutated": False, "authorizing": False}


def evaluate_contextual_qualification_request(qualification: dict[str, Any] | None,
        policy: dict[str, Any] | None, evidence_reviews: dict[str, dict[str, Any]], *,
        now: datetime | None = None, laboratory: bool = False,
        mandate_rights: list[str] | None = None) -> dict[str, Any]:
    """Resolve proportionate evidence rules; result never grants an authority."""
    from hashlib import sha256 as _sha256
    base = {"schema": "OBSIDIA_C655_CONTEXTUAL_QUALIFICATION_REVIEW_V1",
        "authorizing": False, "permission_active": False, "execution_authorized": False,
        "decision_authority": "KX108_ONLY"}
    policy_review = validate_contextual_qualification_policy(policy, now=now, laboratory=laboratory)
    if policy_review.get("policy_valid") is not True:
        return {**base, "status": "HOLD", "qualification_state": "UNQUALIFIED",
            "reason": policy_review.get("reason", "QUALIFICATION_POLICY_HOLD"),
            "policy_review": policy_review, "effective_rights": []}
    lab_policy = policy_review.get("status") == "VALID_LAB_POLICY"
    if not lab_policy:
        return {**base, "status": "HOLD", "qualification_state": "UNQUALIFIED",
            "reason": "QUALIFICATION_POLICY_RECOGNITION_REQUIRED",
            "policy_review": policy_review, "effective_rights": []}
    if (type(qualification) is not dict
            or qualification.get("schema") != CONTEXTUAL_QUALIFICATION_REQUEST_SCHEMA):
        return {**base, "status": "HOLD", "qualification_state": "UNQUALIFIED",
            "reason": "QUALIFICATION_REQUEST_SCHEMA_INVALID", "effective_rights": []}
    if (qualification.get("policy_ref") != policy.get("policy_id")
            or qualification.get("policy_version") != policy.get("policy_version")
            or qualification.get("policy_sha256") != policy_review.get("policy_sha256")):
        return {**base, "status": "HOLD", "qualification_state": "UNQUALIFIED",
            "reason": "QUALIFICATION_POLICY_REFERENCE_OR_HASH_MISMATCH", "effective_rights": []}
    current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    start, end = _qualification_time(qualification.get("starts_utc")), _qualification_time(qualification.get("expires_utc"))
    if start is None or end is None or end <= start:
        return {**base, "status": "HOLD", "qualification_state": "UNQUALIFIED",
            "reason": "QUALIFICATION_VALIDITY_WINDOW_INVALID", "effective_rights": []}
    if current >= end:
        return {**base, "status": "QUALIFICATION_EXPIRED", "qualification_state": "EXPIRED",
            "reason": "QUALIFICATION_DEADLINE_REACHED", "effective_rights": [],
            "expired_at_utc": end.isoformat(), "automatic_rights_withdrawal": True}
    if current < start:
        return {**base, "status": "HOLD", "qualification_state": "UNQUALIFIED",
            "reason": "QUALIFICATION_NOT_YET_VALID", "effective_rights": []}
    required_fields = ("beneficiary_ref", "stable_subject_anchor_sha256", "principal_kind",
        "function_ref", "jurisdiction_ref", "authority_origin_ref", "mandate_id",
        "mandate_sha256", "requested_operation_ref", "risk_context_ref", "qualification_reason",
        "responsibilities", "duties", "limits", "evidence", "missing_evidence", "obligations",
        "prohibited_operations", "suspension_conditions", "revocation_conditions",
        "reevaluation_conditions", "evidence_refs")
    missing_fields = [key for key in required_fields if key not in qualification or qualification[key] is None]
    if missing_fields:
        return {**base, "status": "HOLD", "qualification_state": "UNQUALIFIED",
            "reason": "QUALIFICATION_REQUEST_INCOMPLETE", "missing_fields": missing_fields,
            "effective_rights": []}
    if (not _valid_sha256(qualification.get("stable_subject_anchor_sha256"))
            or not _valid_sha256(qualification.get("mandate_sha256"))
            or qualification.get("jurisdiction_ref") not in policy.get("jurisdiction_refs", [])
            or qualification.get("function_ref") not in policy.get("function_refs", [])
            or qualification.get("principal_kind") not in policy.get("principal_kinds", [])):
        return {**base, "status": "HOLD", "qualification_state": "UNQUALIFIED",
            "reason": "QUALIFICATION_SUBJECT_OR_POLICY_SCOPE_MISMATCH", "effective_rights": []}
    rights = qualification.get("requested_rights")
    if (not isinstance(rights, list) or not rights
            or any(not isinstance(value, str) or not value.strip() for value in rights)
            or (mandate_rights is not None and not set(rights).issubset(set(mandate_rights)))):
        return {**base, "status": "BLOCK", "qualification_state": "UNQUALIFIED",
            "reason": "QUALIFICATION_RIGHTS_EXCEED_MANDATE_OR_INVALID", "effective_rights": []}
    operation = qualification.get("requested_operation_ref")
    prohibited = set(qualification.get("prohibited_operations", []))
    if (operation in NON_DEROGABLE_QUALIFICATION_OPERATIONS
            or operation in set(policy.get("non_derogable_operation_refs", []))
            or operation in prohibited):
        return {**base, "status": "BLOCK", "qualification_state": "UNQUALIFIED",
            "reason": "QUALIFICATION_OPERATION_NON_DEROGABLE_OR_PROHIBITED", "effective_rights": []}
    evidence = qualification.get("evidence")
    if not isinstance(evidence, list):
        return {**base, "status": "HOLD", "qualification_state": "UNQUALIFIED",
            "reason": "QUALIFICATION_EVIDENCE_LIST_INVALID", "effective_rights": []}
    relationship_context = qualification.get("relationship_context")
    expected_relationship_kind = None
    relationship_assertions: set[str] = set()
    if relationship_context is not None:
        relationship_review = _validate_relationship_context(
            relationship_context, function_ref=qualification.get("function_ref"),
            jurisdiction_ref=qualification.get("jurisdiction_ref"))
        if relationship_review.get("valid") is not True:
            return {**base, "status": "HOLD", "qualification_state": "UNQUALIFIED",
                "reason": relationship_review.get("reason"), "effective_rights": []}
        expected_relationship_kind = ("EMPLOYER_ATTESTATION"
            if relationship_context.get("relationship_kind") == "EMPLOYMENT"
            else "ORGANIZATION_ATTESTATION")
        relationship_assertions = _required_relationship_assertions(relationship_context)
        declared_kinds = set((policy.get("evidence_expression") or {}).get("all_of", []))
        for group in (policy.get("evidence_expression") or {}).get("any_of", []):
            declared_kinds.update(group)
        if expected_relationship_kind not in declared_kinds:
            return {**base, "status": "HOLD", "qualification_state": "UNQUALIFIED",
                "reason": "ORGANIZATION_RELATION_EVIDENCE_NOT_REQUIRED_BY_POLICY", "effective_rights": []}
    observed_kinds: set[str] = set()
    verified_refs: list[str] = []
    missing_kinds: list[str] = []
    for item in evidence:
        evidence_fields = {"evidence_ref", "kind", "sha256", "source_ref", "scope_ref", "issued_utc", "expires_utc"}
        organizational_kind = isinstance(item, dict) and item.get("kind") in {"EMPLOYER_ATTESTATION", "ORGANIZATION_ATTESTATION"}
        expected_fields = evidence_fields | ({"issuer_authority_ref", "assertion_refs"} if organizational_kind else set())
        if (type(item) is not dict or set(item) != expected_fields
                or item.get("kind") not in CONTEXTUAL_EVIDENCE_KINDS
                or not _valid_sha256(item.get("sha256"))
                or item.get("scope_ref") not in {qualification.get("function_ref"), qualification.get("jurisdiction_ref")}):
            return {**base, "status": "HOLD", "qualification_state": "UNQUALIFIED",
                "reason": "QUALIFICATION_EVIDENCE_OBJECT_INVALID", "effective_rights": []}
        if organizational_kind and (not isinstance(item.get("issuer_authority_ref"), str)
                or not item["issuer_authority_ref"].strip()
                or not isinstance(item.get("assertion_refs"), list) or not item["assertion_refs"]
                or any(not isinstance(value, str) or not value.strip() for value in item["assertion_refs"])):
            return {**base, "status": "HOLD", "qualification_state": "UNQUALIFIED",
                "reason": "ORGANIZATIONAL_ATTESTATION_SCOPE_INVALID", "effective_rights": []}
        ref = item["evidence_ref"]
        review = evidence_reviews.get(ref) if isinstance(evidence_reviews, dict) else None
        if type(review) is not dict:
            missing_kinds.append(item["kind"])
            continue
        organization_review_valid = True
        if organizational_kind:
            organization_review_valid = bool(type(review) is dict
                and review.get("issuer_authority_ref") == item.get("issuer_authority_ref") == item.get("source_ref")
                and review.get("issuer_jurisdiction_ref") == qualification.get("jurisdiction_ref")
                and review.get("issuer_mandate_chain_verified") is True
                and _valid_sha256(review.get("issuer_mandate_sha256"))
                and set(item.get("assertion_refs", [])).issubset(set(review.get("assertion_refs", [])))
                and item.get("scope_ref") in review.get("issuer_scope_refs", []))
            if relationship_context is not None:
                proof_start = _qualification_time(item.get("issued_utc"))
                proof_end = (_qualification_time(item.get("expires_utc"))
                             if item.get("expires_utc") is not None else None)
                reviewed_at = _qualification_time(review.get("reviewed_at_utc"))
                organization_review_valid = bool(organization_review_valid
                    and item.get("kind") == expected_relationship_kind
                    and item.get("source_ref") == relationship_context.get("organization_ref")
                    and item.get("issuer_authority_ref") == relationship_context.get("organization_ref")
                    and relationship_assertions.issubset(set(item.get("assertion_refs", [])))
                    and review.get("relationship_context") == relationship_context
                    and review.get("relationship_status") == "ACTIVE"
                    and review.get("revocation_current") is True
                    and reviewed_at is not None and reviewed_at <= current
                    and proof_start is not None and proof_start <= reviewed_at
                    and (proof_end is None or (proof_end > reviewed_at and current < proof_end)))
        if (type(review) is dict and review.get("status") == "VERIFIED_LAB_ONLY"
                and review.get("laboratory_only") is True and laboratory
                and organization_review_valid
                and review.get("evidence_ref") == ref and review.get("sha256") == item["sha256"]
                and review.get("subject_anchor_sha256") == qualification["stable_subject_anchor_sha256"]
                and review.get("scope_ref") == item["scope_ref"]):
            observed_kinds.add(item["kind"]); verified_refs.append(ref)
        # Production reviews cannot be accepted from caller-provided status
        # booleans. A recognized native verifier receipt contract must be
        # connected here before non-lab evidence can satisfy a policy.
        else:
            missing_kinds.append(item["kind"])
    expression = policy["evidence_expression"]
    absent_all = [kind for kind in expression["all_of"] if kind not in observed_kinds]
    any_groups = expression["any_of"]
    absent_groups = [group for group in any_groups if not observed_kinds.intersection(group)]
    required_missing = list(dict.fromkeys(absent_all + [kind for group in absent_groups for kind in group]))
    required_missing.extend(kind for kind in qualification["missing_evidence"]
        if kind not in required_missing and kind not in observed_kinds)
    if not required_missing:
        return {**base, "status": "QUALIFIED_CANDIDATE_LAB_ONLY", "qualification_state": "QUALIFIED",
            "effective_rights": sorted(set(rights)), "verified_evidence_refs": sorted(set(verified_refs)),
            "permitted_operation_refs": [operation],
            "missing_evidence": [], "policy_review": policy_review,
            "provisional": False, "effective": False}
    # A partial assurance chain can grant only the operation/right subset
    # explicitly enumerated by the applicable policy. Evidence is not scored
    # or combined by count; the policy's all/any expression is evaluated as written.
    provisional = policy["provisional"]
    duration = int((end - start).total_seconds())
    if (provisional.get("enabled") is True
            and operation in provisional.get("allowed_operation_refs", [])
            and operation not in provisional.get("forbidden_operation_refs", [])
            and set(rights).issubset(set(provisional.get("allowed_rights", [])))
            and duration <= provisional["max_duration_seconds"]
            and qualification.get("qualification_reason", "").strip()
            and qualification.get("missing_evidence")):
        cumulative = qualification.get("cumulative_provisional_seconds")
        renewal = qualification.get("renewal_number")
        if type(cumulative) is not int or type(renewal) is not int or cumulative + duration > provisional["max_cumulative_duration_seconds"] or renewal > provisional["max_renewals"]:
            return {**base, "status": "BLOCK", "qualification_state": "UNQUALIFIED",
                "reason": "PROVISIONAL_CUMULATIVE_LIMIT_OR_RENEWAL_LIMIT_EXCEEDED", "effective_rights": [],
                "missing_evidence": required_missing}
        previous_ref = qualification.get("previous_qualification_ref")
        if renewal > 0 and (not isinstance(previous_ref, str) or not previous_ref):
            return {**base, "status": "HOLD", "qualification_state": "UNQUALIFIED",
                "reason": "PROVISIONAL_RENEWAL_HISTORY_REQUIRED", "effective_rights": [],
                "missing_evidence": required_missing}
        return {**base, "status": "PROVISIONAL_CANDIDATE_LAB_ONLY", "qualification_state": "PROVISIONAL",
            "effective_rights": sorted(set(rights)), "verified_evidence_refs": sorted(set(verified_refs)),
            "permitted_operation_refs": [operation],
            "missing_evidence": sorted(set(required_missing)), "provisional": True,
            "provisional_duration_seconds": duration, "cumulative_provisional_seconds": cumulative + duration,
            "renewal_number": renewal, "policy_review": policy_review,
            "effective": False, "signature_required_from_competent_authority": True}
    for rule in policy["restricted_rules"]:
        if (set(rule["missing_kinds"]).issubset(set(required_missing))
                and operation in rule["allowed_operation_refs"]
                and set(rights).issubset(set(rule["allowed_rights"]))):
            return {**base, "status": "RESTRICTED_CANDIDATE_LAB_ONLY", "qualification_state": "RESTRICTED",
                "effective_rights": sorted(set(rights)), "verified_evidence_refs": sorted(set(verified_refs)),
                "permitted_operation_refs": [operation],
                "missing_evidence": sorted(set(required_missing)), "provisional": False,
                "effective": False, "policy_review": policy_review}
    return {**base, "status": "UNQUALIFIED_HOLD", "qualification_state": "UNQUALIFIED",
        "reason": "REQUIRED_EVIDENCE_OR_POLICY_PERMISSION_MISSING",
        "missing_evidence": sorted(set(required_missing)), "effective_rights": [],
        "verified_evidence_refs": sorted(set(verified_refs)), "policy_review": policy_review}


def build_mandate_qualification_snapshot(db_path: str | Path, mandate_id: str, *,
        qualification: dict[str, Any], policy: dict[str, Any],
        evidence_reviews: dict[str, dict[str, Any]], evaluated_at_utc: str,
        laboratory: bool = True) -> dict[str, Any]:
    """Bind a qualification review to the current native C655 candidate mandate.

    This prepares a lifecycle-event payload only. It never writes the registry,
    recognizes a policy, or activates a permission.
    """
    path = _checked_db(db_path)
    evaluated_at = _qualification_time(evaluated_at_utc)
    if evaluated_at is None or type(qualification) is not dict or type(policy) is not dict:
        raise ValueError("C655_QUALIFICATION_SNAPSHOT_INPUT_INVALID")
    with _connect(path, readonly=True) as con:
        row = con.execute("SELECT mandate_sha256,mandate_json FROM authority_mandate_candidates WHERE mandate_id=?",
                          (mandate_id,)).fetchone()
        if row is None:
            raise ValueError("C655_MANDATE_CANDIDATE_NOT_FOUND")
        mandate = json.loads(row["mandate_json"])
        lifecycle = _read_mandate_lifecycle(con, mandate_id)
        if not lifecycle.get("lifecycle_chain_valid"):
            raise ValueError("C655_MANDATE_LIFECYCLE_CHAIN_INVALID")
    if (qualification.get("mandate_id") != mandate_id
            or qualification.get("mandate_sha256") != row["mandate_sha256"]
            or qualification.get("beneficiary_ref") != mandate.get("holder")
            or qualification.get("function_ref") != mandate.get("function")
            or qualification.get("jurisdiction_ref") != mandate.get("jurisdiction")
            or qualification.get("authority_origin_ref") != mandate.get("origin_authority_ref")
            or qualification.get("relationship_context") != mandate.get("organization_binding")):
        raise ValueError("C655_QUALIFICATION_MANDATE_BINDING_MISMATCH")
    from scripts.obsidia_founder_genesis_candidate_v1 import review_mandate_temporal_scope
    mandate_time = review_mandate_temporal_scope(mandate, now=evaluated_at, check_current=False)
    qualification_start = _qualification_time(qualification.get("starts_utc"))
    qualification_end = _qualification_time(qualification.get("expires_utc"))
    mandate_start = _qualification_time(mandate_time.get("valid_from_utc"))
    mandate_end = _qualification_time(mandate_time.get("expires_utc"))
    if (not mandate_time.get("valid") or qualification_start is None or qualification_end is None
            or mandate_start is None or qualification_start < mandate_start
            or (mandate_end is not None and qualification_end > mandate_end)):
        raise ValueError("C655_QUALIFICATION_TEMPORAL_SCOPE_EXCEEDS_MANDATE")
    review = evaluate_contextual_qualification_request(qualification, policy, evidence_reviews,
        now=evaluated_at, laboratory=laboratory,
        mandate_rights=lifecycle.get("effective_rights") or mandate.get("rights", []))
    if review.get("qualification_state") not in {"PROVISIONAL", "RESTRICTED", "QUALIFIED", "EXPIRED"}:
        raise ValueError("C655_QUALIFICATION_REVIEW_NOT_ADMISSIBLE_FOR_LIFECYCLE_EVENT")
    snapshot = {"qualification": qualification, "policy": policy,
        "evidence_reviews": evidence_reviews, "review": review,
        "evaluated_at_utc": evaluated_at.isoformat().replace("+00:00", "Z")}
    return {"schema": "OBSIDIA_C655_MANDATE_QUALIFICATION_EVENT_PAYLOAD_V1",
        "qualification_snapshot": snapshot,
        "qualification_sha256": sha256(canonical(qualification)),
        "policy_sha256": sha256(canonical(contextual_qualification_policy_body(policy))),
        "authorizing": False, "laboratory_only": laboratory}


def prepare_contextual_qualification_reevaluation(db_path: str | Path, mandate_id: str, *,
        qualification_id: str, new_evidence: list[dict[str, Any]],
        evidence_reviews: dict[str, dict[str, Any]], now: datetime | None = None,
        laboratory: bool = True) -> dict[str, Any]:
    """Re-evaluate against newly received evidence without extending its deadline.

    A fresh C655 lifecycle event is still required to preserve the decision in
    the native event chain. This preparation cannot promote or authorize.
    """
    if not isinstance(qualification_id, str) or not qualification_id.strip() or not isinstance(new_evidence, list):
        raise ValueError("C655_QUALIFICATION_REEVALUATION_INPUT_INVALID")
    path = _checked_db(db_path)
    with _connect(path, readonly=True) as con:
        lifecycle = _read_mandate_lifecycle(con, mandate_id)
    prior = lifecycle.get("qualification_record")
    policy_snapshot = lifecycle.get("qualification_policy")
    review_snapshot = lifecycle.get("qualification_review")
    if not lifecycle.get("lifecycle_chain_valid") or type(prior) is not dict or type(policy_snapshot) is not dict:
        raise ValueError("C655_QUALIFICATION_HISTORY_REQUIRED_FOR_REEVALUATION")
    if not isinstance(review_snapshot, dict) or review_snapshot.get("qualification_state") not in {"PROVISIONAL", "RESTRICTED", "QUALIFIED"}:
        raise ValueError("C655_QUALIFICATION_NOT_CURRENTLY_REEVALUABLE")
    merged = dict(prior)
    prior_refs = {item.get("evidence_ref") for item in prior.get("evidence", []) if isinstance(item, dict)}
    for item in new_evidence:
        if type(item) is not dict or item.get("evidence_ref") in prior_refs:
            raise ValueError("C655_QUALIFICATION_NEW_EVIDENCE_INVALID_OR_DUPLICATED")
    merged["qualification_id"] = qualification_id
    merged["previous_qualification_ref"] = prior.get("qualification_id")
    merged["evidence"] = list(prior.get("evidence", [])) + new_evidence
    merged["evidence_refs"] = list(dict.fromkeys(list(prior.get("evidence_refs", []))
        + [item.get("evidence_ref") for item in new_evidence if isinstance(item, dict)]))
    merged["missing_evidence"] = [kind for kind in prior.get("missing_evidence", [])
        if kind not in {item.get("kind") for item in new_evidence if isinstance(item, dict)}]
    prior_provisional_records: list[dict[str, Any]] = []
    with _connect(path, readonly=True) as con:
        for history_row in con.execute("SELECT event_json FROM authority_mandate_lifecycle_events ORDER BY sequence"):
            try:
                event = json.loads(history_row["event_json"])
                snapshot = event.get("qualification_snapshot")
                q = snapshot.get("qualification") if isinstance(snapshot, dict) else None
                review = snapshot.get("review") if isinstance(snapshot, dict) else None
                if (event.get("operation") == "MANDATE_QUALIFICATION_UPDATED"
                        and isinstance(q, dict) and isinstance(review, dict)
                        and q.get("stable_subject_anchor_sha256") == prior.get("stable_subject_anchor_sha256")
                        and q.get("policy_ref") == prior.get("policy_ref")
                        and review.get("qualification_state") == "PROVISIONAL"):
                    prior_provisional_records.append(q)
            except (TypeError, json.JSONDecodeError) as exc:
                raise ValueError("C655_QUALIFICATION_HISTORY_INVALID") from exc
    cumulative = 0
    for item in prior_provisional_records:
        begin, finish = _qualification_time(item.get("starts_utc")), _qualification_time(item.get("expires_utc"))
        if begin is None or finish is None or finish <= begin:
            raise ValueError("C655_QUALIFICATION_HISTORY_INVALID")
        cumulative += int((finish - begin).total_seconds())
    merged["renewal_number"] = len(prior_provisional_records)
    merged["cumulative_provisional_seconds"] = cumulative
    # Keep the original starts/expiry and cumulative counters; new evidence
    # cannot restart a provisional period or erase its recorded history.
    current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    with _connect(path, readonly=True) as con:
        row = con.execute("SELECT mandate_json FROM authority_mandate_candidates WHERE mandate_id=?", (mandate_id,)).fetchone()
        if row is None:
            raise ValueError("C655_MANDATE_CANDIDATE_NOT_FOUND")
        mandate = json.loads(row["mandate_json"])
    evaluation = evaluate_contextual_qualification_request(merged, policy_snapshot,
        evidence_reviews, now=current, laboratory=laboratory,
        mandate_rights=lifecycle.get("effective_rights") or mandate.get("rights", []))
    return {"schema": "OBSIDIA_C655_CONTEXTUAL_QUALIFICATION_REEVALUATION_V1",
        "status": evaluation.get("status"), "qualification": merged,
        "policy": policy_snapshot, "evidence_reviews": evidence_reviews,
        "review": evaluation, "evaluated_at_utc": current.isoformat().replace("+00:00", "Z"),
        "deadline_preserved": merged.get("expires_utc") == prior.get("expires_utc"),
        "renewal_history_preserved": merged.get("renewal_number") == len(prior_provisional_records),
        "cumulative_provisional_seconds": cumulative,
        "previous_qualification_ref": prior.get("qualification_id"),
        "authorizing": False, "requires_c655_lifecycle_event": True}


def validate_candidate_mandate(mandate: dict[str, Any], *, now: datetime | None = None) -> dict[str, Any]:
    """Validate the existing Genesis candidate contract without activating it."""
    if type(mandate) is not dict or mandate.get("schema") != "OBSIDIA_INTERNAL_AUTHORITY_MANDATE_CANDIDATE_V1":
        return {"status": "HOLD", "reason": "MANDATE_SCHEMA_INVALID", "valid": False}
    missing: list[str] = []
    for key in ("mandate_id", "holder", "function", "jurisdiction", "origin_authority_ref"):
        if not isinstance(mandate.get(key), str) or not mandate[key].strip():
            missing.append(key)
    # Older preserved candidates may predate these descriptive fields. New
    # values are validated when present and never imply additional rights.
    if "authority_family" in mandate:
        from scripts.obsidia_founder_genesis_candidate_v1 import AUTHORITY_FAMILIES
        if mandate.get("authority_family") not in AUTHORITY_FAMILIES:
            missing.append("authority_family_invalid")
    if "principal_kind" in mandate:
        from scripts.obsidia_founder_genesis_candidate_v1 import PRINCIPAL_KINDS
        if mandate.get("principal_kind") not in PRINCIPAL_KINDS:
            missing.append("principal_kind_invalid")
    for field in ("rights", "duties", "limits"):
        values = mandate.get(field)
        if not isinstance(values, list) or not values or any(not isinstance(v, str) or not v.strip() for v in values):
            missing.append(field)
    for field in ("delegable_rights", "delegable_functions", "delegated_relationship_kinds"):
        if field in mandate:
            values = mandate.get(field)
            if not isinstance(values, list) or any(not isinstance(v, str) or not v.strip() for v in values):
                missing.append(f"{field}_invalid")
    if "delegated_relationship_required" in mandate and type(mandate.get("delegated_relationship_required")) is not bool:
        missing.append("delegated_relationship_required_invalid")
    if "organization_binding" in mandate:
        binding_review = _validate_relationship_context(
            mandate.get("organization_binding"), function_ref=mandate.get("function"),
            jurisdiction_ref=mandate.get("jurisdiction"))
        if binding_review.get("valid") is not True:
            missing.append(binding_review.get("reason", "organization_binding_invalid"))
        if mandate.get("qualification_required") is not True:
            missing.append("organization_binding_requires_contextual_qualification")
    provenance = mandate.get("provenance") if isinstance(mandate.get("provenance"), dict) else {}
    if not _valid_sha256(provenance.get("source_constituent_declaration_sha256")):
        missing.append("provenance.source_constituent_declaration_sha256")
    refs = provenance.get("evidence_refs")
    if not isinstance(refs, list) or any(not isinstance(v, str) or not v.strip() for v in refs):
        missing.append("provenance.evidence_refs")
    if mandate.get("status") != "CANDIDATE":
        missing.append("status_must_remain_CANDIDATE")
    if mandate.get("authorizing") is not False:
        missing.append("authorizing_must_be_false")
    registration = mandate.get("registration")
    if not isinstance(registration, dict) or any(registration.get(k) is not False
            for k in ("registered", "c675_anchored", "c875_consumed")):
        missing.append("registration_must_remain_unregistered_unanchored_unconsumed")
    from scripts.obsidia_founder_genesis_candidate_v1 import review_mandate_temporal_scope
    temporal_review = review_mandate_temporal_scope(mandate, now=now, check_current=False)
    missing.extend(temporal_review.get("blockers", []))
    temporal_end = _qualification_time(temporal_review.get("expires_utc"))
    current_time = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    if temporal_end is not None and temporal_end <= current_time:
        missing.append("mandate_expired")
    rights, delegable = mandate.get("rights"), mandate.get("delegable_rights")
    if not isinstance(delegable, list) or (isinstance(rights, list) and not set(delegable).issubset(set(rights))):
        missing.append("delegable_rights_exceed_mandate_rights")
    if mandate.get("parent_mandate_ref") is not None and not isinstance(mandate.get("parent_mandate_ref"), str):
        missing.append("parent_mandate_ref_invalid")
    return {"status": "CANDIDATE_MANDATE_SCHEMA_VALID" if not missing else "HOLD",
            "valid": not missing, "missing_or_invalid": missing,
            "mandate_sha256": sha256(canonical(mandate)),
            "temporal_scope_review": temporal_review,
            "registered": False, "c675_anchored": False, "c875_consumed": False,
            "authorizing": False}


def review_mandate_organization_relationship(mandate: dict[str, Any], *,
        lifecycle: dict[str, Any], current_evidence_reviews: dict[str, dict[str, Any]] | None,
        now: datetime | None = None) -> dict[str, Any]:
    """Re-evaluate an organization-bound mandate against current C655 evidence.

    This reuses the contextual qualification contract and never accepts a
    caller-declared authorization result. The currently available employer
    proof verifier is laboratory-only, so this review cannot authorize use.
    """
    base = {"schema": "OBSIDIA_C655_ORGANIZATION_RELATION_REVIEW_V1",
            "authorizing": False, "permission_active": False}
    binding = mandate.get("organization_binding") if type(mandate) is dict else None
    if binding is None:
        return {**base, "status": "NOT_REQUIRED", "verified": True,
                "laboratory_only": False}
    shape = _validate_relationship_context(
        binding, function_ref=mandate.get("function"),
        jurisdiction_ref=mandate.get("jurisdiction"))
    if shape.get("valid") is not True:
        return {**base, "status": "HOLD", "reason": shape.get("reason"),
                "verified": False, "laboratory_only": False}
    if mandate.get("qualification_required") is not True:
        return {**base, "status": "HOLD", "reason": "ORGANIZATION_RELATION_QUALIFICATION_NOT_REQUIRED",
                "verified": False, "laboratory_only": False}
    qualification = lifecycle.get("qualification_record") if isinstance(lifecycle, dict) else None
    policy = lifecycle.get("qualification_policy") if isinstance(lifecycle, dict) else None
    if type(qualification) is not dict or type(policy) is not dict:
        return {**base, "status": "HOLD", "reason": "ORGANIZATION_RELATION_C655_QUALIFICATION_MISSING",
                "verified": False, "laboratory_only": False}
    if (qualification.get("relationship_context") != binding
            or qualification.get("mandate_id") != mandate.get("mandate_id")
            or qualification.get("mandate_sha256") != sha256(canonical(mandate))
            or qualification.get("beneficiary_ref") != mandate.get("holder")
            or qualification.get("function_ref") != mandate.get("function")
            or qualification.get("jurisdiction_ref") != mandate.get("jurisdiction")):
        return {**base, "status": "HOLD", "reason": "ORGANIZATION_RELATION_QUALIFICATION_BINDING_MISMATCH",
                "verified": False, "laboratory_only": False}
    if type(current_evidence_reviews) is not dict or not current_evidence_reviews:
        return {**base, "status": "HOLD", "reason": "ORGANIZATION_RELATION_CURRENT_EVIDENCE_REQUIRED",
                "verified": False, "laboratory_only": False}
    evaluation = evaluate_contextual_qualification_request(
        qualification, policy, current_evidence_reviews, now=now,
        laboratory=all(isinstance(review, dict) and review.get("laboratory_only") is True
                       for review in current_evidence_reviews.values()),
        mandate_rights=lifecycle.get("effective_rights") or mandate.get("rights", []))
    qualified = (evaluation.get("qualification_state") == "QUALIFIED"
                 and evaluation.get("status") == "QUALIFIED_CANDIDATE_LAB_ONLY"
                 and evaluation.get("authorizing") is False
                 and evaluation.get("effective") is False)
    return {**base, "status": "CURRENT_RELATION_LAB_ONLY" if qualified else "HOLD",
            "reason": None if qualified else evaluation.get("reason", "ORGANIZATION_RELATION_NOT_CURRENTLY_QUALIFIED"),
            "verified": qualified, "laboratory_only": qualified,
            "relationship_ref": binding.get("relationship_ref"),
            "organization_ref": binding.get("organization_ref"),
            "qualification_state": evaluation.get("qualification_state"),
            "qualification_review": evaluation}


def prepare_c655_genesis_origin_grant_declaration(
        mandate: dict[str, Any], *, constitution_ref: str,
        g4p_public_key_id: str) -> dict[str, Any]:
    """Prepare the existing Genesis signature contract for one exact mandate.

    This only prepares an unsigned declaration. Its scope binds the complete
    canonical mandate digest; it creates no authority, key, signature or
    registration. The human signer remains the founder.
    """
    from scripts.obsidia_founder_genesis_candidate_v1 import prepare_constituent_declaration

    check = validate_candidate_mandate(mandate)
    if check.get("valid") is not True:
        raise ValueError("C655_MANDATE_CANDIDATE_INVALID:" + ",".join(
            check.get("missing_or_invalid", [])))
    if (mandate.get("origin_authority_ref") != "FOUNDER_AS_INITIAL_CONSTITUENT_UNDER_ARTICLE_31"
            or mandate.get("parent_mandate_ref") is not None):
        raise ValueError("C655_GENESIS_ROOT_GRANT_REQUIRES_EXACT_ROOT_ORIGIN_AND_NO_PARENT")
    return prepare_constituent_declaration(
        declared_identity_id="FOUNDER-ETIENNE", constitution_ref=constitution_ref,
        g4p_public_key_id=g4p_public_key_id,
        constituent_scope="C655_MANDATE_ASSIGNMENT_V1|" + str(check["mandate_sha256"]),
        contract_version="1", source_ref="C655_D4_ORIGIN_AUTHORITY_GRANT_CANDIDATE")


def verify_c655_genesis_origin_authority_proof(
        mandate: dict[str, Any], proof: dict[str, Any] | None, *,
        g4q_replay_store: Any | None = None,
        now: datetime | None = None) -> dict[str, Any]:
    """Reverify a Genesis-rooted grant using existing Genesis and G4Q consumers.

    The signed declaration must bind the exact C655 mandate digest. D1/D2 are
    consumed from the pinned, signed G4Q constituent policy. G4Q evidence is
    re-evaluated from its package bytes; caller review booleans are ignored.
    This root path is limited to founder-originated, parentless internal
    mandates. Delegated origins continue through their own registered C655
    chain and must not be relabelled as Genesis root authority.
    """
    current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    result: dict[str, Any] = {"schema": "OBSIDIA_C655_GENESIS_ORIGIN_AUTHORITY_REVIEW_V1",
        "status": "HOLD", "blockers": [], "cryptographic_origin_signature_valid": False,
        "pinned_constituent_policy_valid": False, "g4q_identity_key_bound": False,
        "g4q_current_revocation_verified": False, "authority_qualified_for_scope": False,
        "mandate_scope_bound": False, "laboratory_only": False,
        "authority_granted": False, "authorizing": False}
    def hold(reason: str, **extra: Any) -> dict[str, Any]:
        result["blockers"] = list(dict.fromkeys([*result["blockers"], reason]))
        result.update(extra)
        return result

    check = validate_candidate_mandate(mandate, now=current) if isinstance(mandate, dict) else {
        "valid": False, "missing_or_invalid": ["mandate_missing"]}
    if check.get("valid") is not True:
        return hold("C655_ORIGIN_TARGET_MANDATE_INVALID",
                    mandate_validation=check)
    required = {"schema", "environment", "authority_ref", "constituent_policy",
        "declaration", "signature_dossier", "signature_response", "signature_receipt",
        "constitution_path", "constituent_replay_db", "g4q_evidence_package",
        "g4q_expected_nonce", "g4q_replay_db_path"}
    allowed = required | {"constituent_policy_predecessors"}
    if (type(proof) is not dict or not required.issubset(proof)
            or set(proof) - allowed):
        return hold("C655_ORIGIN_AUTHORITY_PROOF_PACKAGE_MISSING_OR_INVALID",
                    proof_schema_valid=False)
    if (proof.get("schema") != "OBSIDIA_C655_GENESIS_ORIGIN_AUTHORITY_PROOF_V1"
            or proof.get("environment") not in {"SOVEREIGN", "LAB_ONLY"}):
        return hold("C655_ORIGIN_AUTHORITY_PROOF_SCHEMA_INVALID", proof_schema_valid=False)
    result["laboratory_only"] = proof["environment"] == "LAB_ONLY"
    if (proof.get("authority_ref") != "FOUNDER_AS_INITIAL_CONSTITUENT_UNDER_ARTICLE_31"
            or mandate.get("origin_authority_ref") != proof.get("authority_ref")
            or mandate.get("parent_mandate_ref") is not None):
        return hold("C655_GENESIS_ROOT_ORIGIN_OR_DELEGATION_CHAIN_MISMATCH")

    try:
        from scripts.obsidia_p1_genesis_g4q_v1 import (
            verify_g4q_evidence_candidate, verify_constituent_policy_for_consumption,
        )
        policy_review = verify_constituent_policy_for_consumption(
            policy=proof["constituent_policy"],
            predecessor_envelopes=proof.get("constituent_policy_predecessors"), now=current)
        policy_envelope = proof["constituent_policy"]
        policy = policy_envelope.get("policy") if isinstance(policy_envelope, dict) else None
        policy_valid = bool(policy_review.get("cryptographic_signature_valid") is True
            and policy_review.get("root_recognized") is True
            and policy_review.get("policy_consumption_valid") is True
            and isinstance(policy, dict)
            and policy.get("status") == "CONSTITUENTLY_RECOGNIZED"
            and policy.get("sovereign_activation") is False
            and policy.get("constituent_authority", {}).get("holder") == proof["authority_ref"])
        if not policy_valid:
            return hold("C655_ORIGIN_PINNED_CONSTITUENT_POLICY_NOT_VERIFIED",
                        policy_review=policy_review)
        principles = policy.get("decision_principles", {})
        d1, d2 = principles.get("D1", ""), principles.get("D2", "")
        d1_ok = ("initial constituent power under Article 31" in d1
            and "civil certifier does not constitute" in d1
            and "KX108 retains exclusive execution admissibility" in d1)
        d2_ok = ("assign mandates within competent jurisdictions" in d2
            and "may not bypass KX108" in d2)
        if not (d1_ok and d2_ok):
            return hold("C655_ORIGIN_POLICY_DOES_NOT_COVER_D1_D2_AUTHORITY_SCOPE",
                        policy_review=policy_review)
        result["pinned_constituent_policy_valid"] = True

        declaration = proof["declaration"]
        declaration_body = declaration.get("declaration", {}) if isinstance(declaration, dict) else {}
        expected_scope = "C655_MANDATE_ASSIGNMENT_V1|" + str(check["mandate_sha256"])
        if (declaration_body.get("declared_identity_id") != "FOUNDER-ETIENNE"
                or declaration_body.get("constituent_scope") != expected_scope
                or declaration_body.get("g4p_public_key_id") != policy_review.get("root_sha256")
                or not _valid_sha256(mandate.get("provenance", {}).get(
                    "source_constituent_declaration_sha256"))):
            return hold("C655_ORIGIN_SIGNED_DECLARATION_DOES_NOT_BIND_EXACT_MANDATE")
        from scripts.obsidia_founder_constituent_signature_v1 import verify_constituent_signature
        signature_review = verify_constituent_signature(
            declaration=declaration, constitution_path=proof["constitution_path"],
            dossier=proof["signature_dossier"], response=proof["signature_response"],
            replay_db=proof["constituent_replay_db"], now=current,
            consume_nonce=False, expected_receipt=proof["signature_receipt"])
        signature_valid = bool(signature_review.get("cryptographic_signature_valid") is True
            and signature_review.get("status") == "CONSTITUENT_SIGNATURE_CRYPTOGRAPHICALLY_VALID")
        if not signature_valid:
            return hold("C655_ORIGIN_CONSTITUENT_SIGNATURE_NOT_VALID_FOR_EXACT_GRANT",
                        signature_review=signature_review)
        result["cryptographic_origin_signature_valid"] = True
        result["mandate_scope_bound"] = True

        g4q_evidence = proof["g4q_evidence_package"]
        binding = g4q_evidence.get("founder_key_binding", {}) if isinstance(g4q_evidence, dict) else {}
        if (binding.get("public_certificate_sha256") != policy_review.get("root_sha256")
                or binding.get("challenge_nonce") != proof.get("g4q_expected_nonce")):
            return hold("C655_ORIGIN_G4Q_BINDING_DOES_NOT_MATCH_PINNED_ORIGIN_KEY")
        replay_store = g4q_replay_store
        if replay_store is None:
            if proof["environment"] != "LAB_ONLY":
                return hold("C655_ORIGIN_G4Q_NATIVE_REPLAY_STORE_REQUIRED")
            replay_path = Path(proof["g4q_replay_db_path"]).resolve()
            if (replay_path.suffix.lower() not in {".sqlite", ".sqlite3", ".db"}
                    or replay_path == replay_path.parent):
                return hold("C655_ORIGIN_G4Q_LAB_REPLAY_STORE_PATH_INVALID")
            confined = False
            for root in (Path(tempfile.gettempdir()).resolve(), G4Q_LAB_ROOT.resolve()):
                try:
                    replay_path.relative_to(root)
                    confined = True
                    break
                except ValueError:
                    pass
            if not confined:
                return hold("C655_ORIGIN_G4Q_LAB_REPLAY_STORE_OUTSIDE_LAB_ROOT")
            from scripts.obsidia_p1_genesis_g4q_v1 import G4QCandidateNonceStore
            replay_store = G4QCandidateNonceStore(
                replay_path, allowed_root=replay_path.parent)
        g4q_review = verify_g4q_evidence_candidate(
            g4q_evidence, expected_nonce=proof["g4q_expected_nonce"],
            policy=policy,
            policy_predecessor_envelopes=proof.get("constituent_policy_predecessors"),
            trusted_constituent_root_sha256=policy_review.get("root_sha256"),
            now=current, replay_store=replay_store)
        g4q_valid = bool(g4q_review.get("status") == "G4Q_EVIDENCE_ADMITTED_CANDIDATE"
            and g4q_review.get("cryptographic_validity") is True
            and g4q_review.get("issuer_policy_recognized") is True
            and g4q_review.get("identity_key_bound") is True
            and g4q_review.get("cryptographic_components", {}).get("revocation_snapshot") is True)
        if not g4q_valid:
            return hold("C655_ORIGIN_G4Q_QUALIFICATION_BINDING_OR_REVOCATION_HOLD",
                        g4q_review=g4q_review)
        result["g4q_identity_key_bound"] = True
        result["g4q_current_revocation_verified"] = True
        result["authority_qualified_for_scope"] = True
        result.update({"status": "ORIGIN_AUTHORITY_GRANT_VERIFIED_NON_AUTHORIZING",
            "blockers": [], "authority_ref": proof["authority_ref"],
            "mandate_sha256": check["mandate_sha256"],
            "declaration_payload_sha256": declaration.get("provenance", {}).get("payload_sha256"),
            "policy_sha256": policy_review.get("policy_sha256"),
            "signature_receipt_sha256": signature_review.get("receipt_sha256"),
            "g4q_status": g4q_review.get("status"),
            "authority_granted": False, "authorizing": False})
        if result["laboratory_only"]:
            result["status"] = "LAB_ONLY_ORIGIN_AUTHORITY_GRANT_VERIFIED"
            result["blockers"] = ["C655_ORIGIN_AUTHORITY_PROOF_LAB_ONLY"]
            result["authority_qualified_for_scope"] = False
        return result
    except Exception as exc:
        return hold("C655_ORIGIN_AUTHORITY_NATIVE_VERIFICATION_ERROR:" + type(exc).__name__)


def prepare_mandate_registration_request(mandate: dict[str, Any], *,
                                         g4q_evidence: dict[str, Any] | None = None,
                                         genesis_transition: dict[str, Any] | None = None,
                                         origin_authority: dict[str, Any] | None = None,
                                         origin_g4q_replay_store: Any | None = None) -> dict[str, Any]:
    """Bind the candidate mandate to native source-proof consumers; create no registration."""
    check = validate_candidate_mandate(mandate)
    blockers = list(check.get("missing_or_invalid", []))
    origin_review = verify_c655_genesis_origin_authority_proof(
        mandate, origin_authority, g4q_replay_store=origin_g4q_replay_store)
    origin_ok = bool(origin_review.get("status") == "ORIGIN_AUTHORITY_GRANT_VERIFIED_NON_AUTHORIZING"
        and origin_review.get("authority_qualified_for_scope") is True
        and origin_review.get("authorizing") is False)
    # Derive the origin-side Genesis/G4Q preconditions only from the native
    # verifier result. Legacy caller-supplied review dictionaries are retained
    # as references below, never as proof.
    genesis_ok = bool(origin_review.get("cryptographic_origin_signature_valid") is True
        and origin_review.get("pinned_constituent_policy_valid") is True and not origin_review.get("laboratory_only"))
    g4q_ok = bool(origin_review.get("g4q_identity_key_bound") is True
        and origin_review.get("g4q_current_revocation_verified") is True
        and origin_review.get("authority_qualified_for_scope") is True
        and not origin_review.get("laboratory_only"))
    if not g4q_ok: blockers.append("G4Q_POLICY_RECOGNIZED_IDENTITY_BINDING_AND_CURRENT_REVOCATION_REQUIRED")
    if not genesis_ok: blockers.append("GENESIS_PRESERVED_EVIDENCE_VERIFICATION_RECEIPT_REQUIRED")
    if not origin_ok:
        blockers.extend(origin_review.get("blockers") or ["ORIGIN_AUTHORITY_PROOF_NOT_VERIFIED"])
    request = {"schema": "OBSIDIA_C655_AUTHORITY_MANDATE_REGISTRATION_REQUEST_V1",
        "mandate": mandate, "mandate_sha256": check.get("mandate_sha256"),
        "g4q_evidence_sha256": (sha256(canonical(origin_authority["g4q_evidence_package"]))
            if isinstance(origin_authority, dict) and isinstance(origin_authority.get("g4q_evidence_package"), dict)
            else sha256(canonical(g4q_evidence)) if isinstance(g4q_evidence, dict) else None),
        "genesis_transition_sha256": (sha256(canonical(origin_authority["signature_receipt"]))
            if isinstance(origin_authority, dict) and isinstance(origin_authority.get("signature_receipt"), dict)
            else sha256(canonical(genesis_transition)) if isinstance(genesis_transition, dict) else None),
        "origin_authority_sha256": sha256(canonical(origin_authority)) if isinstance(origin_authority, dict) else None,
        "registration_preconditions": {"g4q_identity_key_binding": g4q_ok,
            "genesis_declaration_and_signature": genesis_ok, "origin_authority_recognized": origin_ok},
        "origin_authority_review": origin_review,
        "status": "READY_FOR_NATIVE_REGISTRAR_REVIEW" if not blockers else "HOLD_REGISTRATION_PRECONDITIONS",
        "required_registration_receipt_contract": {
            "schema": C655_REGISTRATION_RECEIPT_SCHEMA,
            "required_fields": ["schema", "environment", "registrar_id", "registry_id",
                "mandate_id", "mandate_sha256", "registration_status", "revocation_status",
                "registry_version", "state_sha256", "event_receipt", "issued_utc",
                "expires_utc", "signature_algorithm", "signature_base64"],
            "registration_status_values": ["REGISTERED", "SUSPENDED", "RESTRICTED", "REVOKED", "EXPIRED"],
            "revocation_status_values": ["NOT_REVOKED", "SUSPENDED", "REVOKED", "EXPIRED"],
            "signature_algorithm": "Ed25519",
            "must_bind_exact_mandate_and_registry_state": True,
            "registrar_policy_recognition_separate_from_signature_validity": True,
            "consumer": "verify_c655_mandate_registration_receipt",
            "authorizing": False,
        },
        "blockers": blockers, "signed": False, "registry_mutated": False, "authorizing": False}
    request["request_sha256"] = sha256(canonical(request))
    return request


def verify_c655_mandate_registration_receipt(
        receipt: dict[str, Any], mandate: dict[str, Any], *, expected_registry_id: str,
        signer_public_key_path: str | Path, registrar_policy_resolver: Any | None = None,
        jurisdiction_ref: str | None = None,
        now: datetime | None = None) -> dict[str, Any]:
    """Verify a registrar receipt while keeping signer recognition separate.

    The resolver must be the configured native trust-policy consumer. With no
    such consumer, a valid signature remains cryptographic evidence only and
    the result is HOLD. This verifier never grants authority or mutates C655.
    """
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    import base64

    required = {"schema", "environment", "registrar_id", "registry_id", "mandate_id",
        "mandate_sha256", "registration_status", "revocation_status", "registry_version",
        "state_sha256", "event_receipt", "issued_utc", "expires_utc",
        "signature_algorithm", "signature_base64"}
    blockers: list[str] = []
    if type(receipt) is not dict or set(receipt) != required:
        return {"schema": "OBSIDIA_C655_REGISTRATION_RECEIPT_REVIEW_V1",
            "status": "HOLD", "blockers": ["C655_REGISTRATION_RECEIPT_SCHEMA_INVALID"],
            "cryptographic_signature_valid": False, "registrar_recognized": False,
            "authorizing": False}
    if type(mandate) is not dict or validate_candidate_mandate(mandate).get("valid") is not True:
        blockers.append("C655_MANDATE_CONTRACT_INVALID")
    mandate_hash = sha256(canonical(mandate)) if isinstance(mandate, dict) else None
    if (receipt.get("schema") != C655_REGISTRATION_RECEIPT_SCHEMA
            or receipt.get("environment") != "SOVEREIGN"):
        blockers.append("C655_RECEIPT_NOT_SOVEREIGN_REGISTRATION_CONTRACT")
    if (receipt.get("registry_id") != expected_registry_id
            or receipt.get("mandate_id") != (mandate or {}).get("mandate_id")
            or receipt.get("mandate_sha256") != mandate_hash):
        blockers.append("C655_REGISTRATION_RECEIPT_MANDATE_OR_REGISTRY_BINDING_MISMATCH")
    if receipt.get("registration_status") not in {"REGISTERED", "SUSPENDED", "RESTRICTED", "REVOKED", "EXPIRED"}:
        blockers.append("C655_REGISTRATION_STATUS_INVALID")
    if receipt.get("revocation_status") not in {"NOT_REVOKED", "SUSPENDED", "REVOKED", "EXPIRED"}:
        blockers.append("C655_REVOCATION_STATUS_INVALID")
    expected_revocation = {"REGISTERED": "NOT_REVOKED", "RESTRICTED": "NOT_REVOKED",
        "SUSPENDED": "SUSPENDED", "REVOKED": "REVOKED", "EXPIRED": "EXPIRED"}.get(
            receipt.get("registration_status"))
    if expected_revocation and receipt.get("revocation_status") != expected_revocation:
        blockers.append("C655_REGISTRATION_AND_REVOCATION_STATUS_CONTRADICT")
    if (type(receipt.get("registry_version")) is not int or receipt["registry_version"] < 1
            or not _valid_sha256(receipt.get("state_sha256"))):
        blockers.append("C655_REGISTRY_STATE_REFERENCE_INVALID")
    event = receipt.get("event_receipt")
    event_required = {"schema", "event_id", "operation", "registry_id", "mandate_id",
        "mandate_sha256", "registry_version_before", "registry_version_after",
        "state_sha256_before", "state_sha256", "nonce_sha256", "occurred_utc",
        "signature_algorithm", "signature_base64"}
    if (type(event) is not dict or set(event) != event_required
            or event.get("schema") != "OBSIDIA_C655_NATIVE_MANDATE_EVENT_RECEIPT_V1"
            or event.get("mandate_id") != (mandate or {}).get("mandate_id")
            or event.get("mandate_sha256") != mandate_hash
            or event.get("registry_id") != expected_registry_id
            or type(event.get("event_id")) is not str or not event["event_id"].strip()
            or event.get("state_sha256") != receipt.get("state_sha256")
            or type(event.get("registry_version_before")) is not int
            or event.get("registry_version_after") != event.get("registry_version_before") + 1
            or event.get("registry_version_after") != receipt.get("registry_version")
            or not _valid_sha256(event.get("state_sha256_before"))
            or not _valid_sha256(event.get("nonce_sha256"))
            or not _valid_sha256(receipt.get("state_sha256"))
            or event.get("operation") not in {"MANDATE_REGISTERED", "MANDATE_SUSPENDED",
                "MANDATE_RESTRICTED", "MANDATE_REVOKED", "MANDATE_EXPIRED"}):
        blockers.append("C655_EVENT_RECEIPT_DOES_NOT_BIND_REGISTRATION_STATE")
    try:
        issued = datetime.fromisoformat(str(receipt["issued_utc"]).replace("Z", "+00:00"))
        expires = datetime.fromisoformat(str(receipt["expires_utc"]).replace("Z", "+00:00"))
        current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        if not issued.tzinfo or not expires.tzinfo or not issued <= current < expires:
            blockers.append("C655_REGISTRATION_RECEIPT_STALE_OR_TIME_INVALID")
    except (TypeError, ValueError):
        blockers.append("C655_REGISTRATION_RECEIPT_TIME_INVALID")
    signature_valid = False
    signer_key_sha256 = None
    try:
        key_bytes = Path(signer_public_key_path).resolve(strict=True).read_bytes()
        key = serialization.load_pem_public_key(key_bytes)
        if not isinstance(key, Ed25519PublicKey) or receipt.get("signature_algorithm") != "Ed25519":
            raise ValueError("C655_REGISTRAR_KEY_OR_ALGORITHM_INVALID")
        body = {k: v for k, v in receipt.items() if k != "signature_base64"}
        key.verify(base64.b64decode(receipt["signature_base64"], validate=True), canonical(body))
        signature_valid = True
        signer_key_sha256 = sha256(key_bytes)
    except Exception:
        blockers.append("C655_REGISTRATION_RECEIPT_SIGNATURE_INVALID")
    if signature_valid and isinstance(event, dict) and set(event) == event_required:
        try:
            event_body = {k: v for k, v in event.items() if k != "signature_base64"}
            key.verify(base64.b64decode(event["signature_base64"], validate=True), canonical(event_body))
        except Exception:
            blockers.append("C655_NATIVE_EVENT_RECEIPT_SIGNATURE_INVALID")
    policy_review = {"status": "NOT_CONFIGURED", "recognized": False}
    if signature_valid and registrar_policy_resolver is not None:
        try:
            policy_review = registrar_policy_resolver.resolve_registrar(
                registrar_id=receipt.get("registrar_id"),
                public_key_sha256=signer_key_sha256,
                scope="C655_MANDATE_REGISTRATION_AND_LIFECYCLE",
                jurisdiction_ref=jurisdiction_ref or (mandate or {}).get("jurisdiction"),
                reviewed_at_utc=(now or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat())
        except Exception as exc:
            policy_review = {"status": "HOLD_POLICY_REVIEW_ERROR", "recognized": False,
                             "error_type": type(exc).__name__}
    recognized = bool(isinstance(policy_review, dict)
        and policy_review.get("schema") == "OBSIDIA_C655_REGISTRAR_POLICY_REVIEW_V1"
        and policy_review.get("recognized") is True
        and _valid_sha256(policy_review.get("policy_sha256")))
    if signature_valid and not recognized:
        blockers.append("C655_REGISTRAR_POLICY_NOT_RECOGNIZED")
    if not signature_valid:
        status = "HOLD"
    elif blockers:
        status = "HOLD_REGISTRAR_UNRECOGNIZED_OR_RECEIPT_INVALID"
    else:
        status = "VERIFIED_RECOGNIZED_NON_AUTHORIZING"
    return {"schema": "OBSIDIA_C655_REGISTRATION_RECEIPT_REVIEW_V1",
        "status": status, "blockers": list(dict.fromkeys(blockers)),
        "cryptographic_signature_valid": signature_valid,
        "registrar_policy_review": policy_review,
        "registrar_recognized": recognized,
        "receipt_sha256": sha256(canonical(receipt)),
        "mandate_sha256": mandate_hash,
        "registry_id": receipt.get("registry_id"),
        "registry_version": receipt.get("registry_version"),
        "state_sha256": receipt.get("state_sha256"),
        "registration_status": receipt.get("registration_status"),
        "revocation_status": receipt.get("revocation_status"),
        "permission_active": False, "authority_granted": False,
        "authorizing": False}


def emit_c655_mandate_registration_receipt_lab(
        db_path: str | Path, mandate_id: str, *, registration_request: dict[str, Any],
        registry: Any, registry_id: str, nonce: str, approval: dict[str, Any],
        registrar_id: str, now: datetime | None = None,
        receipt_ttl_seconds: int = 300) -> dict[str, Any]:
    """Emit and persist a contract-shaped C655 registration receipt in lab only.

    This exercises the missing emitter-to-registrar seam against the existing
    native G4Q lab event journal. The result is explicitly LAB_ONLY and cannot
    establish registrar recognition, mandate authority, or execution rights.
    The caller must supply a synthetic admin approval; no keys or authority are
    created or recognized here.
    """
    from datetime import timedelta
    import base64
    from cryptography.hazmat.primitives import serialization

    path = _checked_db(db_path)
    try:
        path.relative_to(Path(tempfile.gettempdir()).resolve())
    except ValueError as exc:
        try:
            path.relative_to(G4Q_LAB_ROOT.resolve())
        except ValueError:
            raise ValueError("C655_REGISTRATION_RECEIPT_EMISSION_LAB_ROOT_ONLY") from exc
    if (getattr(getattr(registry, "trust", None), "lab_only", False) is not True
            or Path(getattr(registry, "path", "")).resolve() != path):
        raise ValueError("C655_NATIVE_LAB_REGISTRY_CONTEXT_MISMATCH")
    if (not isinstance(nonce, str) or len(nonce) < 16
            or not isinstance(registry_id, str) or not registry_id.strip()
            or not isinstance(registrar_id, str) or not registrar_id.strip()):
        raise ValueError("C655_LAB_REGISTRATION_BINDING_FIELDS_REQUIRED")
    if type(receipt_ttl_seconds) is not int or not 1 <= receipt_ttl_seconds <= 900:
        raise ValueError("C655_LAB_RECEIPT_TTL_OUT_OF_RANGE")
    if (type(registration_request) is not dict
            or registration_request.get("schema") != "OBSIDIA_C655_AUTHORITY_MANDATE_REGISTRATION_REQUEST_V1"):
        raise ValueError("C655_REGISTRATION_REQUEST_CONTRACT_REQUIRED")
    request_body = {k: v for k, v in registration_request.items() if k != "request_sha256"}
    if (registration_request.get("request_sha256") != sha256(canonical(request_body))
            or registration_request.get("mandate", {}).get("mandate_id") != mandate_id):
        raise ValueError("C655_REGISTRATION_REQUEST_DIGEST_OR_MANDATE_MISMATCH")

    current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    required_approval = {"schema", "operation", "admin_id", "registrar_id", "registry_id",
        "mandate_id", "mandate_sha256", "registration_request_sha256", "nonce",
        "expected_registry_version", "expected_extension_version",
        "expected_extension_state_sha256", "scope", "expires_utc", "signature_base64"}
    if type(approval) is not dict or set(approval) != required_approval:
        raise ValueError("C655_LAB_REGISTRATION_APPROVAL_SCHEMA_INVALID")
    signed_approval = {k: v for k, v in approval.items() if k != "signature_base64"}
    try:
        approval_expires = datetime.fromisoformat(str(approval["expires_utc"]).replace("Z", "+00:00"))
    except (TypeError, ValueError) as exc:
        raise ValueError("C655_LAB_REGISTRATION_APPROVAL_TIME_INVALID") from exc

    with _connect(path, readonly=False) as con:
        con.execute("BEGIN IMMEDIATE")
        _initialize_extension(con)
        base_before = registry._meta(con)
        extension_meta = con.execute(
            "SELECT version,state_sha256 FROM authority_candidate_extension_meta WHERE id=1").fetchone()
        candidate_row = con.execute(
            "SELECT mandate_sha256,mandate_json FROM authority_mandate_candidates WHERE mandate_id=?",
            (mandate_id,)).fetchone()
        if candidate_row is None:
            con.rollback()
            raise ValueError("C655_MANDATE_CANDIDATE_NOT_FOUND")
        mandate = json.loads(candidate_row["mandate_json"])
        mandate_check = validate_candidate_mandate(mandate, now=current)
        if (mandate_check.get("valid") is not True
                or mandate_check.get("mandate_sha256") != candidate_row["mandate_sha256"]
                or registration_request.get("mandate_sha256") != candidate_row["mandate_sha256"]
                or registration_request.get("mandate") != mandate):
            con.rollback()
            raise ValueError("C655_REGISTERED_CANDIDATE_BINDING_INVALID")
        lifecycle = _read_mandate_lifecycle(con, mandate_id)
        if (lifecycle.get("lifecycle_chain_valid") is not True
                or lifecycle.get("status") != "CANDIDATE"
                or lifecycle.get("revocation_status") != "NOT_ACTIVE_CANDIDATE"):
            con.rollback()
            raise ValueError("C655_REGISTRATION_CANDIDATE_NOT_CURRENT")
        if con.execute(
                "SELECT 1 FROM authority_mandate_registration_receipts WHERE mandate_id=?",
                (mandate_id,)).fetchone():
            con.rollback()
            raise ValueError("C655_REGISTRATION_RECEIPT_ALREADY_EMITTED")
        if con.execute("SELECT 1 FROM used_nonces WHERE nonce=?", (nonce,)).fetchone():
            con.rollback()
            raise ValueError("C655_NATIVE_NONCE_REPLAYED")
        if (approval.get("schema") != "OBSIDIA_C655_LAB_REGISTRATION_APPROVAL_V1"
                or approval.get("operation") != "MANDATE_REGISTERED"
                or approval.get("admin_id") != registry.trust.admin_id
                or approval.get("registrar_id") != registrar_id
                or approval.get("registry_id") != registry_id
                or approval.get("mandate_id") != mandate_id
                or approval.get("mandate_sha256") != candidate_row["mandate_sha256"]
                or approval.get("registration_request_sha256") != registration_request["request_sha256"]
                or approval.get("nonce") != nonce
                or approval.get("expected_registry_version") != int(base_before["version"])
                or approval.get("expected_extension_version") != int(extension_meta["version"])
                or approval.get("expected_extension_state_sha256") != _extension_state_hash(con)
                or approval.get("scope") != "C655_LAB_REGISTRATION_SIMULATION_ONLY"
                or approval_expires.tzinfo is None or approval_expires <= current
                or not registry._signed_admin_operation(
                    signed_approval, approval["signature_base64"], current)):
            con.rollback()
            raise ValueError("C655_LAB_REGISTRATION_APPROVAL_INVALID_OR_MISMATCHED")

        operation_id = "mandate-registration-lab-" + sha256(canonical(
            [mandate_id, candidate_row["mandate_sha256"], registration_request["request_sha256"], nonce]))[:32]
        try:
            native_receipt = registry._commit_event(
                con, "MANDATE_REGISTERED", candidate_row["mandate_sha256"], nonce,
                operation_id, int(base_before["version"]), str(base_before["state_sha256"]), current)
        except sqlite3.IntegrityError as exc:
            con.rollback()
            raise ValueError("C655_NATIVE_NONCE_OR_EVENT_REPLAY") from exc

        signer = registry.trust.receipt_key
        event_receipt = {"schema": "OBSIDIA_C655_NATIVE_MANDATE_EVENT_RECEIPT_V1",
            "event_id": native_receipt["event_id"], "operation": "MANDATE_REGISTERED",
            "registry_id": registry_id, "mandate_id": mandate_id,
            "mandate_sha256": candidate_row["mandate_sha256"],
            "registry_version_before": native_receipt["registry_version_before"],
            "registry_version_after": native_receipt["registry_version_after"],
            "state_sha256_before": native_receipt["state_sha256_before"],
            "state_sha256": native_receipt["state_sha256_after"],
            "nonce_sha256": native_receipt["nonce_sha256"],
            "occurred_utc": native_receipt["occurred_utc"], "signature_algorithm": "Ed25519"}
        event_receipt["signature_base64"] = base64.b64encode(
            signer.sign(canonical(event_receipt))).decode("ascii")
        receipt = {"schema": C655_REGISTRATION_RECEIPT_SCHEMA,
            "environment": "LAB_ONLY", "registrar_id": registrar_id,
            "registry_id": registry_id, "mandate_id": mandate_id,
            "mandate_sha256": candidate_row["mandate_sha256"],
            "registration_status": "REGISTERED", "revocation_status": "NOT_REVOKED",
            "registry_version": native_receipt["registry_version_after"],
            "state_sha256": native_receipt["state_sha256_after"],
            "event_receipt": event_receipt, "issued_utc": current.isoformat(),
            "expires_utc": (current + timedelta(seconds=receipt_ttl_seconds)).isoformat(),
            "signature_algorithm": "Ed25519"}
        receipt["signature_base64"] = base64.b64encode(
            signer.sign(canonical(receipt))).decode("ascii")
        receipt_raw = canonical(receipt)
        con.execute("INSERT INTO authority_mandate_registration_receipts VALUES(?,?,?,?,?,?)",
            (mandate_id, candidate_row["mandate_sha256"], receipt_raw.decode("utf-8"),
             sha256(receipt_raw), native_receipt["event_id"], current.isoformat()))
        extension_version = int(extension_meta["version"]) + 1
        extension_hash = _extension_state_hash(con)
        con.execute("UPDATE authority_candidate_extension_meta SET version=?,state_sha256=? WHERE id=1",
                    (extension_version, extension_hash))
        con.commit()

    history = registry.verify_history()
    native_receipt_review = registry.verify_receipt(native_receipt)
    public_key_pem = signer.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    return {"schema": "OBSIDIA_C655_LAB_REGISTRATION_EMISSION_REVIEW_V1",
        "status": "LAB_ONLY_RECEIPT_EMITTED" if history.get("valid") is True
            and native_receipt_review.get("valid") is True else "HOLD_NATIVE_EVENT_VERIFICATION",
        "receipt": receipt, "receipt_sha256": sha256(receipt_raw),
        "native_event_receipt": native_receipt,
        "native_event_receipt_sha256": sha256(canonical(native_receipt)),
        "native_receipt_verification": native_receipt_review,
        "native_history_verification": history,
        "extension_version": extension_version,
        "extension_state_sha256": extension_hash,
        "registration_request_sha256": registration_request["request_sha256"],
        "registrar_public_key_pem": public_key_pem.decode("ascii"),
        "laboratory_only": True, "registrar_recognized": False,
        "registered_authority": False, "permission_active": False,
        "sovereign_registration": False, "authorizing": False}


def stage_candidate_mandate(db_path: str | Path, mandate: dict[str, Any], *,
                            stored_utc: str) -> dict[str, Any]:
    """Append an unsigned mandate record in the existing C655 SQLite file."""
    path = _checked_db(db_path)
    validation = validate_candidate_mandate(mandate)
    if not validation.get("valid"):
        raise ValueError("C655_MANDATE_CANDIDATE_INVALID:" + ",".join(validation.get("missing_or_invalid", [])))
    if (mandate.get("schema") != "OBSIDIA_INTERNAL_AUTHORITY_MANDATE_CANDIDATE_V1"
            or mandate.get("status") != "CANDIDATE"
            or mandate.get("authorizing") is not False):
        raise ValueError("UNSIGNED_AUTHORITY_MANDATE_CANDIDATE_REQUIRED")
    mandate_id = mandate.get("mandate_id")
    if not isinstance(mandate_id, str) or not mandate_id:
        raise ValueError("MANDATE_ID_REQUIRED")
    raw = canonical(mandate)
    digest = sha256(raw)
    with _connect(path, readonly=False) as con:
        con.execute("BEGIN IMMEDIATE")
        _initialize_extension(con)
        base_before = _registry_meta(con)
        try:
            con.execute("INSERT INTO authority_mandate_candidates VALUES(?,?,?,?,?)",
                        (mandate_id, digest, raw.decode("utf-8"), stored_utc, EXTENSION_SCHEMA))
        except sqlite3.IntegrityError as exc:
            con.rollback()
            raise ValueError("MANDATE_CANDIDATE_ALREADY_STAGED") from exc
        extension_version = int(con.execute(
            "SELECT version FROM authority_candidate_extension_meta WHERE id=1").fetchone()[0]) + 1
        extension_hash = _extension_state_hash(con)
        con.execute("UPDATE authority_candidate_extension_meta SET version=?,state_sha256=? WHERE id=1",
                    (extension_version, extension_hash))
        base_after = _registry_meta(con)
        if (int(base_before["version"]) != int(base_after["version"])
                or base_before["state_sha256"] != base_after["state_sha256"]):
            con.rollback()
            raise RuntimeError("C655_BASE_REGISTRY_STATE_CHANGED_BY_CANDIDATE_EXTENSION")
    return {
        "status": "CANDIDATE_STORED_UNANCHORED",
        "mandate_id": mandate_id,
        "mandate_sha256": digest,
        "c655_database": str(path),
        "same_c655_sqlite_file": True,
        "c655_base_registry_version": int(base_after["version"]),
        "c655_base_state_sha256": base_after["state_sha256"],
        "candidate_extension_version": extension_version,
        "candidate_extension_state_sha256": extension_hash,
        "mandate_validation": validation,
        "c655_event_chain_includes_candidate": False,
        "c675_anchored": False,
        "c875_consumed": False,
        "registered_authority": False,
        "permission_active": False,
        "authorizing": False,
    }


def stage_candidate_mandate_with_native_event_lab(
        db_path: str | Path, mandate: dict[str, Any], *, registry: Any,
        nonce: str, approval: dict[str, Any], now: datetime | None = None) -> dict[str, Any]:
    """Atomically stage a lab mandate and append a native C655 lab event.

    This adapter is deliberately restricted to temporary lab databases and
    ``G4QLabRegistry``'s explicit ``lab_only`` context. It records a candidate
    staging event, never a sovereign registration. The synthetic nonce and
    approval are provided by the caller; this function creates neither.
    """
    path = _checked_db(db_path)
    try:
        path.relative_to(Path(tempfile.gettempdir()).resolve())
    except ValueError as exc:
        raise ValueError("C655_NATIVE_EVENT_EXERCISE_TEMPORARY_LAB_ONLY") from exc
    if (getattr(getattr(registry, "trust", None), "lab_only", False) is not True
            or Path(getattr(registry, "path", "")).resolve() != path):
        raise ValueError("C655_NATIVE_LAB_REGISTRY_CONTEXT_MISMATCH")
    if not isinstance(nonce, str) or len(nonce) < 16:
        raise ValueError("SYNTHETIC_LAB_NONCE_REQUIRED")
    validation = validate_candidate_mandate(mandate, now=now)
    if validation.get("valid") is not True:
        raise ValueError("C655_MANDATE_CANDIDATE_INVALID:" + ",".join(validation.get("missing_or_invalid", [])))
    digest = str(validation["mandate_sha256"])
    required = {"schema", "operation", "admin_id", "mandate_id", "mandate_sha256",
        "nonce", "expected_registry_version", "scope", "expires_utc", "signature_base64"}
    if type(approval) is not dict or set(approval) != required:
        raise ValueError("C655_LAB_MANDATE_EVENT_APPROVAL_SCHEMA_INVALID")
    signed = {k: v for k, v in approval.items() if k != "signature_base64"}
    current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    try:
        expires = datetime.fromisoformat(str(approval["expires_utc"]).replace("Z", "+00:00"))
    except (TypeError, ValueError) as exc:
        raise ValueError("C655_LAB_MANDATE_EVENT_APPROVAL_TIME_INVALID") from exc
    if (approval.get("schema") != "OBSIDIA_C655_LAB_MANDATE_EVENT_APPROVAL_V1"
            or approval.get("operation") != "MANDATE_CANDIDATE_STAGED"
            or approval.get("admin_id") != registry.trust.admin_id
            or approval.get("mandate_id") != mandate.get("mandate_id")
            or approval.get("mandate_sha256") != digest
            or approval.get("nonce") != nonce
            or approval.get("scope") != "C655_CANDIDATE_STAGING_ONLY"
            or expires.tzinfo is None or expires <= current
            or not registry._signed_admin_operation(signed, approval["signature_base64"], current)):
        raise ValueError("C655_LAB_MANDATE_EVENT_APPROVAL_INVALID_OR_MISMATCHED")
    operation_id = "candidate-mandate-" + sha256(canonical([mandate["mandate_id"], digest]))[:32]
    with registry._connection() as con:
        con.execute("BEGIN IMMEDIATE")
        meta = registry._meta(con)
        if int(meta["version"]) != approval.get("expected_registry_version"):
            con.rollback()
            raise ValueError("C655_REGISTRY_VERSION_CONFLICT")
        if con.execute("SELECT 1 FROM used_nonces WHERE nonce=?", (nonce,)).fetchone():
            con.rollback()
            raise ValueError("C655_NATIVE_NONCE_REPLAYED")
        _initialize_extension(con)
        raw = canonical(mandate)
        try:
            con.execute("INSERT INTO authority_mandate_candidates VALUES(?,?,?,?,?)",
                (mandate["mandate_id"], digest, raw.decode("utf-8"), current.isoformat(), EXTENSION_SCHEMA))
        except sqlite3.IntegrityError as exc:
            con.rollback()
            raise ValueError("MANDATE_CANDIDATE_ALREADY_STAGED") from exc
        extension_version = int(con.execute(
            "SELECT version FROM authority_candidate_extension_meta WHERE id=1").fetchone()[0]) + 1
        extension_hash = _extension_state_hash(con)
        con.execute("UPDATE authority_candidate_extension_meta SET version=?,state_sha256=? WHERE id=1",
            (extension_version, extension_hash))
        receipt = registry._commit_event(con, "MANDATE_CANDIDATE_STAGED", digest, nonce,
            operation_id, int(meta["version"]), str(meta["state_sha256"]), current)
        con.commit()
    history = registry.verify_history()
    if history.get("valid") is not True:
        return {"status": "HOLD_C655_NATIVE_EVENT_HISTORY_INVALID", "native_history": history,
            "mandate_sha256": digest, "registry_mutated": True, "sovereign_registration": False}
    verified_receipt = registry.verify_receipt(receipt)
    return {"schema": "OBSIDIA_C655_MANDATE_CANDIDATE_EVENT_REVIEW_V1",
        "status": "CANDIDATE_NATIVE_EVENT_APPENDED_LAB_ONLY" if verified_receipt.get("valid") else "HOLD",
        "operation": receipt.get("operation"), "native_event_id": receipt.get("event_id"),
        "native_event_receipt": receipt, "native_event_receipt_sha256": sha256(canonical(receipt)),
        "mandate_id": mandate.get("mandate_id"), "mandate_sha256": digest,
        "extension_state_sha256": extension_hash, "extension_version": extension_version,
        "native_history": history, "receipt_verification": verified_receipt,
        "nonce_consumed_once": True, "replay_resistance": "LOCAL_LAB_ONLY_NO_ROLLBACK_RESISTANCE",
        "registered": False, "c675_anchored": False, "c875_consumed": False,
        "sovereign_registration": False, "authorizing": False}


def prepare_mandate_lifecycle_approval_request_lab(
        db_path: str | Path, mandate_id: str, *, operation: str, nonce: str,
        admin_id: str, payload: dict[str, Any] | None = None, expires_utc: str) -> dict[str, Any]:
    """Prepare the exact unsigned admin envelope for an isolated C655 lab event."""
    path = _checked_db(db_path)
    try:
        path.relative_to(Path(tempfile.gettempdir()).resolve())
    except ValueError as exc:
        raise ValueError("C655_MANDATE_LIFECYCLE_EVENT_TEMPORARY_LAB_ONLY") from exc
    if not isinstance(admin_id, str) or not admin_id.strip():
        raise ValueError("C655_LAB_ADMIN_ID_REQUIRED_FOR_UNSIGNED_REQUEST")
    if operation not in {"SUSPEND", "RESTRICT", "REVOKE", "QUALIFICATION_UPDATE", "RESTORE"}:
        raise ValueError("C655_MANDATE_LIFECYCLE_OPERATION_NOT_ALLOWED")
    if not isinstance(nonce, str) or len(nonce) < 16:
        raise ValueError("SYNTHETIC_LAB_NONCE_REQUIRED")
    payload = payload if isinstance(payload, dict) else {}
    try:
        expires = datetime.fromisoformat(str(expires_utc).replace("Z", "+00:00"))
    except (TypeError, ValueError) as exc:
        raise ValueError("C655_LAB_MANDATE_LIFECYCLE_APPROVAL_TIME_INVALID") from exc
    now = datetime.now(timezone.utc)
    if expires.tzinfo is None or expires <= now:
        raise ValueError("C655_LAB_MANDATE_LIFECYCLE_APPROVAL_TIME_INVALID")
    with _connect(path, readonly=True) as con:
        _registry_meta(con)
        tables = {row[0] for row in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        if not {"authority_mandate_candidates", "authority_candidate_extension_meta",
                "authority_mandate_lifecycle_events"}.issubset(tables):
            raise ValueError("C655_CANDIDATE_MANDATE_REQUIRED_BEFORE_LIFECYCLE_REQUEST")
        row = con.execute(
            "SELECT mandate_sha256 FROM authority_mandate_candidates WHERE mandate_id=?",
            (mandate_id,)).fetchone()
        if row is None:
            raise ValueError("C655_MANDATE_CANDIDATE_NOT_FOUND")
        lifecycle = _read_mandate_lifecycle(con, mandate_id)
        if lifecycle.get("lifecycle_chain_valid") is not True:
            raise ValueError("C655_MANDATE_LIFECYCLE_CHAIN_INVALID")
        if lifecycle.get("status") == "EXPIRED":
            raise ValueError("C655_MANDATE_LIFECYCLE_TERMINAL_STATE")
        if lifecycle.get("status") == "REVOKED" and operation != "RESTORE":
            raise ValueError("C655_MANDATE_LIFECYCLE_TERMINAL_STATE")
        if lifecycle.get("status") == "SUSPENDED" and operation not in {"REVOKE", "RESTORE"}:
            raise ValueError("C655_SUSPENDED_MANDATE_CANNOT_BE_RESTORED_OR_RESTRICTED")
        if operation == "RESTORE":
            mandate = json.loads(con.execute(
                "SELECT mandate_json FROM authority_mandate_candidates WHERE mandate_id=?",
                (mandate_id,)).fetchone()[0])
            review = payload.get("restoration_review")
            requested_rights = review.get("requested_rights") if isinstance(review, dict) else None
            checked = _validate_conditional_restoration_review(
                mandate, lifecycle, review, now=now, expected_rights=requested_rights,
                restorer_ref=admin_id)
            if not checked.get("valid"):
                raise ValueError("C655_CONDITIONAL_RESTORATION_REVIEW_INVALID:" + str(checked.get("reason")))
        if operation == "QUALIFICATION_UPDATE":
            snapshot = payload.get("qualification_snapshot")
            if (payload.get("schema") != "OBSIDIA_C655_MANDATE_QUALIFICATION_EVENT_PAYLOAD_V1"
                    or type(snapshot) is not dict
                    or set(snapshot) != {"qualification", "policy", "evidence_reviews", "review", "evaluated_at_utc"}):
                raise ValueError("C655_QUALIFICATION_EVENT_PAYLOAD_INVALID")
            q = snapshot["qualification"]
            review_at = _qualification_time(snapshot["evaluated_at_utc"])
            if review_at is None:
                raise ValueError("C655_QUALIFICATION_EVENT_TIME_INVALID")
            recomputed = evaluate_contextual_qualification_request(q, snapshot["policy"],
                snapshot["evidence_reviews"], now=review_at, laboratory=True,
                mandate_rights=lifecycle.get("effective_rights") or json.loads(
                    con.execute("SELECT mandate_json FROM authority_mandate_candidates WHERE mandate_id=?",
                                (mandate_id,)).fetchone()[0]).get("rights", []))
            if (recomputed != snapshot["review"]
                    or payload.get("qualification_sha256") != sha256(canonical(q))
                    or payload.get("policy_sha256") != sha256(canonical(contextual_qualification_policy_body(snapshot["policy"])))
                    or payload.get("authorizing") is not False
                    or payload.get("laboratory_only") is not True):
                raise ValueError("C655_QUALIFICATION_EVENT_REVIEW_MISMATCH")
        if operation == "RESTRICT":
            mandate_row = con.execute(
                "SELECT mandate_json FROM authority_mandate_candidates WHERE mandate_id=?",
                (mandate_id,)).fetchone()
            mandate = json.loads(mandate_row["mandate_json"])
            rights = payload.get("effective_rights")
            prior_rights = lifecycle.get("effective_rights") or mandate.get("rights", [])
            if (not isinstance(rights, list) or not rights
                    or any(not isinstance(value, str) or not value.strip() for value in rights)
                    or not set(rights).issubset(set(prior_rights))
                    or set(rights) == set(prior_rights)):
                raise ValueError("C655_RESTRICTION_MUST_NARROW_EXISTING_RIGHTS")
        meta = _registry_meta(con)
        ext_meta = con.execute(
            "SELECT version FROM authority_candidate_extension_meta WHERE id=1").fetchone()
        body = {"schema": "OBSIDIA_C655_LAB_MANDATE_LIFECYCLE_APPROVAL_V1",
            "operation": operation, "admin_id": admin_id,
            "mandate_id": mandate_id, "mandate_sha256": row["mandate_sha256"],
            "nonce": nonce, "expected_registry_version": int(meta["version"]),
            "expected_extension_version": int(ext_meta["version"]),
            "expected_extension_state_sha256": _extension_state_hash(con),
            "scope": "C655_CANDIDATE_LIFECYCLE_ONLY",
            "expires_utc": expires.isoformat(), "payload": payload}
    return {"schema": "OBSIDIA_C655_LAB_MANDATE_LIFECYCLE_REQUEST_V1",
        "status": "PREPARED_UNSIGNED_LAB_ONLY", "approval_body": body,
        "approval_signature_required": True, "native_c655_admin_signer": admin_id,
        "nonce_source": "CALLER_SUPPLIED_SYNTHETIC_LAB_NONCE_ONLY",
        "registry_mutated": False, "permission_active": False,
        "sovereign_registration": False, "authorizing": False}


def record_mandate_lifecycle_event_lab(
        db_path: str | Path, mandate_id: str, *, registry: Any, operation: str,
        nonce: str, approval: dict[str, Any], payload: dict[str, Any] | None = None,
        now: datetime | None = None) -> dict[str, Any]:
    """Append a lab-only mandate lifecycle receipt through native C655 events.

    The operation is deliberately incapable of activating or registering a
    mandate. Conditional restoration can only return a lab record to the
    non-authorizing CANDIDATE state after an explicit signed review; the
    revocation/suspension history remains in the append-only event chain. All
    approvals, identities, keys and receipts must belong to the isolated lab.
    """
    path = _checked_db(db_path)
    try:
        path.relative_to(Path(tempfile.gettempdir()).resolve())
    except ValueError as exc:
        raise ValueError("C655_MANDATE_LIFECYCLE_EVENT_TEMPORARY_LAB_ONLY") from exc
    if (getattr(getattr(registry, "trust", None), "lab_only", False) is not True
            or Path(getattr(registry, "path", "")).resolve() != path):
        raise ValueError("C655_NATIVE_LAB_REGISTRY_CONTEXT_MISMATCH")
    if operation not in {"SUSPEND", "RESTRICT", "REVOKE", "QUALIFICATION_UPDATE", "RESTORE"}:
        raise ValueError("C655_MANDATE_LIFECYCLE_OPERATION_NOT_ALLOWED")
    if not isinstance(nonce, str) or len(nonce) < 16:
        raise ValueError("SYNTHETIC_LAB_NONCE_REQUIRED")
    if type(payload) is not dict:
        payload = {}
    required = {"schema", "operation", "admin_id", "mandate_id", "mandate_sha256",
                "nonce", "expected_registry_version", "expected_extension_version",
                "expected_extension_state_sha256", "scope", "expires_utc", "payload",
                "signature_base64"}
    if type(approval) is not dict or set(approval) != required:
        raise ValueError("C655_LAB_MANDATE_LIFECYCLE_APPROVAL_SCHEMA_INVALID")
    signed = {k: v for k, v in approval.items() if k != "signature_base64"}
    current_time = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    try:
        approval_expires = datetime.fromisoformat(str(approval["expires_utc"]).replace("Z", "+00:00"))
    except (TypeError, ValueError) as exc:
        raise ValueError("C655_LAB_MANDATE_LIFECYCLE_APPROVAL_TIME_INVALID") from exc
    with _connect(path, readonly=False) as con:
        con.execute("BEGIN IMMEDIATE")
        _initialize_extension(con)
        meta = registry._meta(con)
        mandate_row = con.execute(
            "SELECT mandate_sha256,mandate_json FROM authority_mandate_candidates WHERE mandate_id=?",
            (mandate_id,)).fetchone()
        if mandate_row is None:
            con.rollback()
            raise ValueError("C655_MANDATE_CANDIDATE_NOT_FOUND")
        mandate = json.loads(mandate_row["mandate_json"])
        prior = _read_mandate_lifecycle(con, mandate_id)
        ext_meta = con.execute(
            "SELECT version,state_sha256 FROM authority_candidate_extension_meta WHERE id=1").fetchone()
        if not prior.get("lifecycle_chain_valid"):
            con.rollback()
            raise ValueError("C655_MANDATE_LIFECYCLE_CHAIN_INVALID")
        if prior.get("status") == "EXPIRED":
            con.rollback()
            raise ValueError("C655_MANDATE_LIFECYCLE_TERMINAL_STATE")
        if prior.get("status") == "REVOKED" and operation != "RESTORE":
            con.rollback()
            raise ValueError("C655_MANDATE_LIFECYCLE_TERMINAL_STATE")
        if prior.get("status") == "SUSPENDED" and operation not in {"REVOKE", "RESTORE"}:
            con.rollback()
            raise ValueError("C655_SUSPENDED_MANDATE_CANNOT_BE_RESTORED_OR_RESTRICTED")
        restoration_review = None
        if operation == "RESTORE":
            restoration_review = payload.get("restoration_review")
            restored_rights = restoration_review.get("requested_rights") if isinstance(restoration_review, dict) else None
            checked = _validate_conditional_restoration_review(
                mandate, prior, restoration_review, now=current_time,
                expected_rights=restored_rights, restorer_ref=registry.trust.admin_id)
            if not checked.get("valid"):
                con.rollback()
                raise ValueError("C655_CONDITIONAL_RESTORATION_REVIEW_INVALID:" + str(checked.get("reason")))
        qualification_snapshot = None
        if operation == "QUALIFICATION_UPDATE":
            qualification_snapshot = payload.get("qualification_snapshot")
            if (payload.get("schema") != "OBSIDIA_C655_MANDATE_QUALIFICATION_EVENT_PAYLOAD_V1"
                    or type(qualification_snapshot) is not dict
                    or set(qualification_snapshot) != {"qualification", "policy", "evidence_reviews", "review", "evaluated_at_utc"}):
                con.rollback()
                raise ValueError("C655_QUALIFICATION_EVENT_PAYLOAD_INVALID")
            q = qualification_snapshot["qualification"]
            review_at = _qualification_time(qualification_snapshot["evaluated_at_utc"])
            recomputed = evaluate_contextual_qualification_request(q, qualification_snapshot["policy"],
                qualification_snapshot["evidence_reviews"], now=review_at, laboratory=True,
                mandate_rights=prior.get("effective_rights") or mandate.get("rights", [])) if review_at else None
            prior_subject_records: list[tuple[dict[str, Any], dict[str, Any]]] = []
            for history_row in con.execute(
                    "SELECT event_json FROM authority_mandate_lifecycle_events ORDER BY sequence"):
                try:
                    history_event = json.loads(history_row["event_json"])
                    history_snapshot = history_event.get("qualification_snapshot")
                    history_q = history_snapshot.get("qualification") if isinstance(history_snapshot, dict) else None
                    if (history_event.get("operation") == "MANDATE_QUALIFICATION_UPDATED"
                            and isinstance(history_q, dict)
                            and history_q.get("stable_subject_anchor_sha256") == q.get("stable_subject_anchor_sha256")
                            and history_q.get("policy_ref") == q.get("policy_ref")):
                        history_review = history_snapshot.get("review")
                        if type(history_review) is not dict:
                            raise ValueError("C655_QUALIFICATION_HISTORY_INVALID")
                        prior_subject_records.append((history_q, history_review))
                except (TypeError, json.JSONDecodeError):
                    con.rollback()
                    raise ValueError("C655_QUALIFICATION_HISTORY_INVALID")
            if any(item.get("qualification_id") == q.get("qualification_id") for item, _ in prior_subject_records):
                con.rollback()
                raise ValueError("C655_QUALIFICATION_ID_REUSE")
            prior_latest = prior_subject_records[-1][0] if prior_subject_records else None
            prior_provisionals = [(item, review) for item, review in prior_subject_records
                if review.get("qualification_state") == "PROVISIONAL"]
            prior_cumulative = 0
            for item, _review in prior_provisionals:
                prior_start, prior_end = _qualification_time(item.get("starts_utc")), _qualification_time(item.get("expires_utc"))
                if prior_start is None or prior_end is None or prior_end <= prior_start:
                    con.rollback()
                    raise ValueError("C655_QUALIFICATION_HISTORY_INVALID")
                prior_cumulative += int((prior_end - prior_start).total_seconds())
            expected_renewals = len(prior_provisionals)
            if (q.get("mandate_id") != mandate_id or q.get("mandate_sha256") != mandate_row["mandate_sha256"]
                    or q.get("beneficiary_ref") != mandate.get("holder")
                    or q.get("function_ref") != mandate.get("function")
                    or q.get("jurisdiction_ref") != mandate.get("jurisdiction")
                    or q.get("authority_origin_ref") != mandate.get("origin_authority_ref")
                    or payload.get("qualification_sha256") != sha256(canonical(q))
                    or payload.get("policy_sha256") != sha256(canonical(contextual_qualification_policy_body(qualification_snapshot["policy"])))
                    or payload.get("authorizing") is not False or payload.get("laboratory_only") is not True
                    or recomputed != qualification_snapshot["review"]
                    or q.get("renewal_number") != expected_renewals
                    or q.get("cumulative_provisional_seconds") != prior_cumulative
                    or q.get("previous_qualification_ref") != (prior_latest.get("qualification_id") if prior_latest else None)
                    or recomputed.get("qualification_state") not in {"PROVISIONAL", "RESTRICTED", "QUALIFIED", "EXPIRED"}):
                con.rollback()
                raise ValueError("C655_QUALIFICATION_EVENT_REVIEW_MISMATCH")
            effective_rights = list(prior.get("effective_rights") or mandate.get("rights", []))
            effective_status = prior.get("status", "CANDIDATE")
            native_event_op = "MANDATE_QUALIFICATION_UPDATED"
        elif operation == "RESTRICT":
            rights = payload.get("effective_rights")
            source_rights = prior.get("effective_rights") or mandate.get("rights", [])
            if (not isinstance(rights, list) or not rights
                    or any(not isinstance(right, str) or not right.strip() for right in rights)
                    or not set(rights).issubset(set(source_rights))
                    or set(rights) == set(source_rights)):
                con.rollback()
                raise ValueError("C655_RESTRICTION_MUST_NARROW_EXISTING_RIGHTS")
            effective_rights = sorted(set(rights))
            effective_status = "RESTRICTED"
        elif operation == "SUSPEND":
            effective_rights = []
            effective_status = "SUSPENDED"
        else:
            effective_rights = []
            effective_status = "REVOKED"
        if (approval.get("schema") != "OBSIDIA_C655_LAB_MANDATE_LIFECYCLE_APPROVAL_V1"
                or approval.get("operation") != operation
                or approval.get("admin_id") != registry.trust.admin_id
                or approval.get("mandate_id") != mandate_id
                or approval.get("mandate_sha256") != mandate_row["mandate_sha256"]
                or approval.get("nonce") != nonce
                or approval.get("expected_registry_version") != int(meta["version"])
                or approval.get("expected_extension_version") != int(ext_meta["version"])
                or approval.get("expected_extension_state_sha256") != _extension_state_hash(con)
                or approval.get("scope") != "C655_CANDIDATE_LIFECYCLE_ONLY"
                or approval.get("payload") != payload
                or approval_expires.tzinfo is None or approval_expires <= current_time
                or not registry._signed_admin_operation(signed, approval["signature_base64"], current_time)):
            con.rollback()
            raise ValueError("C655_LAB_MANDATE_LIFECYCLE_APPROVAL_INVALID_OR_MISMATCHED")
        if operation == "RESTORE":
            effective_rights = list(restoration_review["requested_rights"])
            effective_status = "CANDIDATE"
            native_event_op = "MANDATE_CONDITIONAL_RESTORE"
        elif operation != "QUALIFICATION_UPDATE":
            native_event_op = f"MANDATE_{operation}"
        event_body = {"schema": "OBSIDIA_C655_MANDATE_LIFECYCLE_EVENT_LAB_V1",
            "operation": native_event_op, "mandate_id": mandate_id,
            "mandate_sha256": mandate_row["mandate_sha256"],
            "prior_lifecycle_head_sha256": prior.get("lifecycle_head_sha256"),
            "effective_status": effective_status,
            "effective_rights": effective_rights,
            "revocation_status": (prior.get("revocation_status") if operation == "QUALIFICATION_UPDATE" else
                ("RESTORATION_CANDIDATE_AFTER_REVOCATION" if prior.get("status") == "REVOKED" else
                 "RESTORATION_CANDIDATE_AFTER_SUSPENSION") if operation == "RESTORE" else effective_status),
            "payload": payload, "occurred_utc": current_time.isoformat(),
            "lab_only": True, "sovereign_registration": False,
            "authorizing": False}
        if qualification_snapshot is not None:
            event_body["qualification_snapshot"] = qualification_snapshot
        if restoration_review is not None:
            event_body["restoration_review"] = restoration_review
        event_id = "mandate-lifecycle-" + sha256(canonical(event_body))[:32]
        event_body["event_id"] = event_id
        event_sha = sha256(canonical(event_body))
        operation_id = "mandate-lifecycle-op-" + sha256(canonical([mandate_id, operation, nonce]))[:32]
        try:
            native_receipt = registry._commit_event(
                con, native_event_op, event_sha, nonce, operation_id,
                int(meta["version"]), str(meta["state_sha256"]), current_time)
        except sqlite3.IntegrityError as exc:
            con.rollback()
            raise ValueError("C655_NATIVE_NONCE_OR_EVENT_REPLAY") from exc
        con.execute("INSERT INTO authority_mandate_lifecycle_events VALUES(?,?,?,?,?,?,?,?,?,?)",
            (None, event_body["event_id"], mandate_id,
             native_event_op, prior.get("lifecycle_head_sha256"), event_sha,
             canonical(event_body).decode("utf-8"), canonical(native_receipt).decode("utf-8"),
             sha256(canonical(native_receipt)), current_time.isoformat()))
        new_version = int(ext_meta["version"]) + 1
        new_hash = _extension_state_hash(con)
        con.execute("UPDATE authority_candidate_extension_meta SET version=?,state_sha256=? WHERE id=1",
                    (new_version, new_hash))
        con.commit()
    native_history = registry.verify_history()
    receipt_verification = registry.verify_receipt(native_receipt)
    return {"schema": "OBSIDIA_C655_MANDATE_LIFECYCLE_REVIEW_LAB_V1",
        "status": "LIFECYCLE_EVENT_APPENDED_LAB_ONLY" if native_history.get("valid") is True
            and receipt_verification.get("valid") is True else "HOLD_NATIVE_EVENT_VERIFICATION",
        "operation": native_event_op, "mandate_id": mandate_id,
        "mandate_sha256": mandate_row["mandate_sha256"],
        "effective_status": effective_status, "effective_rights": effective_rights,
        "native_event_receipt": native_receipt,
        "native_receipt_verification": receipt_verification,
        "native_history_verification": native_history,
        "restoration_review_sha256": (sha256(canonical(restoration_review))
            if restoration_review is not None else None),
        "revocation_history_preserved": bool(operation == "RESTORE" and prior.get("status") == "REVOKED"),
        "extension_version": new_version, "extension_state_sha256": new_hash,
        "nonce_consumed_once": True, "registered": False,
        "permission_active": False, "sovereign_registration": False,
        "authorizing": False}


def read_candidate_mandate(db_path: str | Path, mandate_id: str, *, now: datetime | None = None) -> dict[str, Any]:
    path = _checked_db(db_path)
    with _connect(path, readonly=True) as con:
        _registry_meta(con)
        tables = {row[0] for row in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        if "authority_mandate_candidates" not in tables:
            return {"status": "NOT_FOUND", "reason": "CANDIDATE_EXTENSION_NOT_INITIALIZED",
                    "authorizing": False}
        row = con.execute("SELECT * FROM authority_mandate_candidates WHERE mandate_id=?",
                          (mandate_id,)).fetchone()
        if row is None:
            return {"status": "NOT_FOUND", "mandate_id": mandate_id, "authorizing": False}
        try:
            mandate = json.loads(row["mandate_json"])
        except (json.JSONDecodeError, TypeError):
            return {"status": "HOLD_EXTENSION_ROW_INVALID", "mandate_id": mandate_id,
                "reason": "C655_MANDATE_JSON_INVALID", "authorizing": False,
                "permission_active": False, "c655_registered": False,
                "c675_anchored": False, "c875_consumed": False}
        meta = con.execute("SELECT schema_name,version,state_sha256 FROM authority_candidate_extension_meta WHERE id=1").fetchone()
        observed_extension_hash = _extension_state_hash(con)
        lifecycle = _read_mandate_lifecycle(con, mandate_id)
        valid = (sha256(canonical(mandate)) == row["mandate_sha256"]
                 and row["extension_schema"] == EXTENSION_SCHEMA
                 and meta is not None and meta["schema_name"] == EXTENSION_SCHEMA
                 and meta["state_sha256"] == observed_extension_hash
                 and lifecycle.get("lifecycle_chain_valid") is True)
        effective_status = lifecycle.get("status", "CANDIDATE")
        read_clock = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        try:
            expires = datetime.fromisoformat(str(mandate["expires_utc"]).replace("Z", "+00:00"))
            if effective_status == "CANDIDATE" and expires <= read_clock:
                effective_status = "EXPIRED"
        except (KeyError, TypeError, ValueError):
            effective_status = "HOLD_INVALID_EXPIRY"
        effective_rights = lifecycle.get("effective_rights")
        if effective_rights is None:
            effective_rights = list(mandate.get("rights", [])) if effective_status == "CANDIDATE" else []
        qualification_state = lifecycle.get("qualification_state", "UNQUALIFIED")
        effective_qualification_rights = list(lifecycle.get("effective_qualification_rights", []))
        qualification_operation_refs = list(lifecycle.get("qualification_operation_refs", []))
        qualification_record = lifecycle.get("qualification_record")
        qualification_expires = _qualification_time(qualification_record.get("expires_utc")) if isinstance(qualification_record, dict) else None
        qualification_expired = bool(qualification_expires and read_clock >= qualification_expires)
        if qualification_expired:
            qualification_state, effective_qualification_rights, qualification_operation_refs = "EXPIRED", [], []
        lifecycle_tables = {item[0] for item in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        if "authority_mandate_lifecycle_events" in lifecycle_tables:
            global_event_count = int(con.execute(
                "SELECT COUNT(*) FROM authority_mandate_lifecycle_events").fetchone()[0])
            global_head_row = con.execute(
                "SELECT event_sha256 FROM authority_mandate_lifecycle_events ORDER BY sequence DESC LIMIT 1").fetchone()
            global_lifecycle_head = global_head_row["event_sha256"] if global_head_row else None
        else:
            global_event_count, global_lifecycle_head = 0, None
        return {"status": "CANDIDATE_STORED_UNANCHORED" if valid else "HOLD_EXTENSION_ROW_INVALID",
                "mandate": mandate, "mandate_sha256": row["mandate_sha256"],
                "mandate_validation": validate_candidate_mandate(mandate),
                "extension_version": meta["version"] if meta else None,
                "extension_state_sha256": observed_extension_hash,
                "lifecycle": lifecycle, "effective_status": effective_status,
                "effective_rights": effective_rights,
                "qualification_state": qualification_state,
                "laboratory_only_store": bool(path.resolve().is_relative_to(Path(tempfile.gettempdir()).resolve())),
                "qualification_record": qualification_record,
                "qualification_record_sha256": lifecycle.get("qualification_record_sha256"),
                "qualification_review": lifecycle.get("qualification_review"),
                "effective_qualification_rights": effective_qualification_rights,
                "qualification_operation_refs": qualification_operation_refs,
                "qualification_expired_at_read": qualification_expired,
                "lifecycle_event_count": global_event_count,
                "lifecycle_head_sha256": global_lifecycle_head,
                "revocation_status": lifecycle.get("revocation_status") if effective_status != "EXPIRED"
                    else "EXPIRED",
                "native_lifecycle_event_count": lifecycle.get("event_count", 0),
                "stored_utc": row["stored_utc"], "signature_trust": "UNSIGNED_CANDIDATE",
                "c655_registered": False, "c675_anchored": False,
                "c875_consumed": False, "permission_active": False,
                "authorizing": False}


def list_candidate_mandates(db_path: str | Path) -> dict[str, Any]:
    """Read and validate staged extension records for exit/lifecycle consumers."""
    path = _checked_db(db_path)
    with _connect(path, readonly=True) as con:
        _registry_meta(con)
        tables = {row[0] for row in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        if "authority_mandate_candidates" not in tables:
            return {"status": "NO_CANDIDATE_EXTENSION", "mandates": [],
                    "permission_active": False, "authorizing": False}
        ids = [row[0] for row in con.execute(
            "SELECT mandate_id FROM authority_mandate_candidates ORDER BY mandate_id")]
        meta = con.execute(
            "SELECT schema_name,version,state_sha256 FROM authority_candidate_extension_meta WHERE id=1"
        ).fetchone()
        state_hash = _extension_state_hash(con)
        if (meta is None or meta["schema_name"] != EXTENSION_SCHEMA
                or meta["state_sha256"] != state_hash):
            return {"status": "HOLD_CANDIDATE_EXTENSION_INTEGRITY", "mandates": [],
                    "permission_active": False, "authorizing": False}
        rows = [dict(con.execute(
            "SELECT mandate_id,mandate_sha256,mandate_json,stored_utc,extension_schema "
            "FROM authority_mandate_candidates WHERE mandate_id=?", (mandate_id,)
        ).fetchone()) for mandate_id in ids]
        verified = all(
            row["extension_schema"] == EXTENSION_SCHEMA
            and sha256(canonical(json.loads(row["mandate_json"]))) == row["mandate_sha256"]
            for row in rows
        )
        lifecycle_by_id = {mandate_id: _read_mandate_lifecycle(con, mandate_id)
                           for mandate_id in ids}
        verified = verified and all(value.get("lifecycle_chain_valid") is True
                                     for value in lifecycle_by_id.values())
        if not verified:
            return {"status": "HOLD_CANDIDATE_EXTENSION_ROW_INVALID", "mandates": [],
                    "permission_active": False, "authorizing": False}
        return {"status": "CANDIDATES_READ_UNANCHORED", "mandates":[
            json.loads(row["mandate_json"]) for row in rows
        ], "mandate_lifecycle_by_id": lifecycle_by_id,
                "extension_version": int(meta["version"]), "extension_state_sha256": state_hash,
                "permission_active": False, "authorizing": False}


class _SnapshotView:
    def __init__(self, path: Path, native_c655):
        self.path, self.native_c655 = path, native_c655

    @contextmanager
    def _connection(self):
        con = _connect(self.path, readonly=True)
        try:
            yield con
        finally:
            con.close()

    def _meta(self, con):
        row = con.execute(
            "SELECT version,state_sha256,schema_name FROM registry_meta WHERE id=1").fetchone()
        if row is None or row["schema_name"] != C655_SCHEMA:
            raise ValueError("C655_NATIVE_REGISTRY_SCHEMA_INVALID")
        return row

    def _state_hash(self, con):
        return self.native_c655.G4QLabRegistry._state_hash(con)


def prepare_c675_anchor_request(db_path: str | Path, registry_id: str, *, now: datetime | None = None) -> dict[str, Any]:
    """Create an unsigned request including the extension digest; never publish."""
    path = _checked_db(db_path)
    c655 = _native_module("p1_c655_native_registry_for_snapshot", C655_ROOT / "src" / "g4q_lab_registry.py")
    c675 = _native_module("p1_c675_native_anchor_for_snapshot", C675_ROOT / "src" / "g4q_external_state_anchor.py")
    view = _SnapshotView(path, c655)
    base_snapshot = c675.G4QExternalStateAnchorCandidate.registry_snapshot(view, registry_id)
    with _connect(path, readonly=True) as con:
        _registry_meta(con)
        tables = {row[0] for row in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        if "authority_mandate_candidates" in tables:
            ext_row = con.execute("SELECT version,state_sha256 FROM authority_candidate_extension_meta WHERE id=1").fetchone()
            candidate_count = int(con.execute("SELECT COUNT(*) FROM authority_mandate_candidates").fetchone()[0])
            extension_version = int(ext_row["version"])
            extension_hash = str(ext_row["state_sha256"])
            observed_extension_hash = _extension_state_hash(con)
            mandate_hashes = {row["mandate_id"]: row["mandate_sha256"] for row in con.execute(
                "SELECT mandate_id,mandate_sha256 FROM authority_mandate_candidates ORDER BY mandate_id")}
            effective_states = {}
            for mandate_id in mandate_hashes:
                lifecycle = _read_mandate_lifecycle(con, mandate_id)
                mandate_row = con.execute(
                    "SELECT mandate_json FROM authority_mandate_candidates WHERE mandate_id=?",
                    (mandate_id,)).fetchone()
                mandate = json.loads(mandate_row["mandate_json"])
                if lifecycle.get("effective_rights") is None:
                    lifecycle["effective_rights"] = list(mandate.get("rights", []))
                qualification_record = lifecycle.get("qualification_record")
                qualification_expiry = (_qualification_time(qualification_record.get("expires_utc"))
                    if isinstance(qualification_record, dict) else None)
                anchor_clock = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
                if qualification_expiry and anchor_clock >= qualification_expiry:
                    lifecycle["qualification_state"] = "EXPIRED"
                    lifecycle["effective_qualification_rights"] = []
                    lifecycle["qualification_operation_refs"] = []
                effective_states[mandate_id] = lifecycle
            if "authority_mandate_lifecycle_events" in tables:
                lifecycle_rows = con.execute(
                    "SELECT event_sha256 FROM authority_mandate_lifecycle_events ORDER BY sequence").fetchall()
                lifecycle_event_count = len(lifecycle_rows)
                lifecycle_head_sha256 = lifecycle_rows[-1]["event_sha256"] if lifecycle_rows else None
            else:
                lifecycle_event_count, lifecycle_head_sha256 = 0, None
        else:
            extension_version, candidate_count = 0, 0
            observed_extension_hash = _extension_state_hash_empty()
            extension_hash = observed_extension_hash
            mandate_hashes = {}
            effective_states = {}
            lifecycle_event_count, lifecycle_head_sha256 = 0, None
    binding = {
        "schema": "OBSIDIA_C675_AUTHORITY_MANDATE_SNAPSHOT_V1",
        "registry_id": registry_id,
        "c655_base_snapshot": base_snapshot,
        "authority_extension": {"schema": EXTENSION_SCHEMA,
            "version": extension_version, "candidate_count": candidate_count,
            "state_sha256": extension_hash, "observed_state_sha256": observed_extension_hash,
            "mandate_sha256_by_id": mandate_hashes,
            "effective_status_by_mandate_id": {key: value.get("status") for key, value in effective_states.items()},
            "effective_rights_by_mandate_id": {key: value.get("effective_rights") for key, value in effective_states.items()},
            "qualification_state_by_mandate_id": {key: value.get("qualification_state", "UNQUALIFIED") for key, value in effective_states.items()},
            "qualification_record_sha256_by_mandate_id": {key: value.get("qualification_record_sha256") for key, value in effective_states.items()},
            "effective_qualification_rights_by_mandate_id": {key: value.get("effective_qualification_rights", []) for key, value in effective_states.items()},
            "qualification_operation_refs_by_mandate_id": {key: value.get("qualification_operation_refs", []) for key, value in effective_states.items()},
            "lifecycle_event_count": lifecycle_event_count,
            "lifecycle_head_sha256": lifecycle_head_sha256},
    }
    merkle_seal = _c675_merkle_commitment(base_snapshot, binding["authority_extension"])
    binding["merkle_seal"] = merkle_seal
    binding_hash = sha256(canonical(binding))
    native_context = {
        "schema": "OBSIDIA_C675_C655_MANDATE_EXTENSION_CONTEXT_V1",
        "contract": "G4Q_LAB_REGISTRY_STATE_WITNESS_ONLY",
        "registry_id": registry_id,
        "authority_extension": binding["authority_extension"],
        "authority_extension_sha256": sha256(canonical(binding["authority_extension"])),
        "merkle_seal": merkle_seal,
        "combined_registry_state_sha256": binding_hash,
        "sovereign_authority": False,
    }
    native_publisher_input = {
        "snapshot": base_snapshot,
        # Native C675 signs execution_context as part of the anchor body. This
        # preserves its historical six-field registry_snapshot contract while
        # binding the full mandate extension in the signed anchor.
        "execution_context": {"producer": "P1_C675_MANDATE_EXTENSION_ADAPTER",
            "environment": "LAB_ONLY", "p1_authority_mandate_snapshot": native_context},
        "scope": "G4Q_LAB_REGISTRY_STATE_WITNESS_ONLY",
    }
    request = {
        "schema": "OBSIDIA_C675_AUTHORITY_EXTENSION_ANCHOR_REQUEST_CANDIDATE_V1",
        "status": "PREPARED_UNSIGNED_NATIVE_C675_SIGNED_CONTEXT_EXTENSION_LAB_ONLY",
        "registry_id": registry_id,
        "native_c675_base_snapshot": base_snapshot,
        "candidate_anchor_payload": binding,
        "merkle_seal": merkle_seal,
        "candidate_anchor_payload_sha256": binding_hash,
        "combined_registry_state_sha256": binding_hash,
        "native_publisher_input": native_publisher_input,
        "native_publisher_contract": {"module": str(C675_ROOT / "src" / "g4q_external_state_anchor.py"),
            "method": "G4QExternalStateAnchorCandidate.publish_anchor",
            "extension_binding": "signed execution_context.p1_authority_mandate_snapshot",
            "historical_base_snapshot_compatible": True,
            "merkle_commitment": "complete base snapshot, extension digest, mandate and lifecycle leaves",
            "published": False},
        "c655_history_cryptographically_verified": False,
        "authority_extension": {
            "schema": EXTENSION_SCHEMA,
            "version": extension_version,
            "candidate_count": candidate_count,
            "state_sha256": extension_hash,
            "observed_state_sha256": observed_extension_hash,
            "state_hash_valid": extension_hash == observed_extension_hash,
        },
        "candidate_payload_includes_authority_extension": True,
        "native_c675_payload_includes_authority_extension": True,
        "native_publisher_supports_authority_extension": True,
        "anchor_signature": None,
        "published": False,
        "authorizing": False,
        "request_sha256": None,
        "required_native_change": None,
        "publication_effective": False,
        "publication_authorization": "LAB_ONLY_NON_SOVEREIGN; no external signer or real nonce supplied",
    }
    request.pop("request_sha256")
    request["request_sha256"] = sha256(canonical(request))
    return request


def verify_c675_mandate_anchor(request: dict[str, Any], receipt: dict[str, Any], *,
                               signer_public_key_path: str | Path,
                               recognized_signer_ids: set[str] | None = None,
                               now: datetime | None = None,
                               c655_registry: Any | None = None,
                               c675_anchor_service: Any | None = None,
                               c132_external_checkpoint_evidence: dict[str, Any] | None = None) -> dict[str, Any]:
    """Verify native C675 signed context; distinguish signature from trust.

    The native publisher's historical six-field C655 snapshot is unchanged.
    The full mandate extension is bound inside its signed execution_context.
    Optional native registry/service objects add current-state and append-only
    chain verification; without them the result is a cryptographic receipt
    review only and cannot satisfy C875 resolution.
    """
    recognized_signer_ids = recognized_signer_ids or set()
    if (type(request) is not dict
            or request.get("schema") != "OBSIDIA_C675_AUTHORITY_EXTENSION_ANCHOR_REQUEST_CANDIDATE_V1"
            or request.get("candidate_payload_includes_authority_extension") is not True):
        return {"status": "HOLD", "reason": "C675_AUTHORITY_ANCHOR_REQUEST_INVALID",
                "cryptographic_signature_valid": False, "authorizing": False}
    unsigned = {k: v for k, v in request.items() if k != "request_sha256"}
    if request.get("request_sha256") != sha256(canonical(unsigned)):
        return {"status": "HOLD", "reason": "C675_REQUEST_INTEGRITY_MISMATCH",
                "cryptographic_signature_valid": False, "authorizing": False}
    merkle_review = (verify_c675_registry_merkle_seal(request)
                     if request.get("merkle_seal") is not None else
                     {"status": "LEGACY_C675_ANCHOR_WITHOUT_MERKLE", "authorizing": False})
    if merkle_review.get("status") not in {
            "LOCAL_INTEGRITY_VERIFIED", "LEGACY_C675_ANCHOR_WITHOUT_MERKLE"}:
        return {"status": "HOLD", "reason": merkle_review.get("reason"),
                "merkle_seal_review": merkle_review,
                "cryptographic_signature_valid": False, "authorizing": False}
    anchor = receipt.get("anchor") if isinstance(receipt, dict) else None
    signature = receipt.get("signature_base64") if isinstance(receipt, dict) else None
    if not isinstance(anchor, dict) or not isinstance(signature, str):
        return {"status": "HOLD", "reason": "C675_SIGNED_RECEIPT_REQUIRED",
                "cryptographic_signature_valid": False, "authorizing": False}
    native_input = request.get("native_publisher_input")
    snapshot = native_input.get("snapshot") if isinstance(native_input, dict) else None
    execution_context = native_input.get("execution_context") if isinstance(native_input, dict) else None
    expected_context = execution_context.get("p1_authority_mandate_snapshot") if isinstance(execution_context, dict) else None
    actual_context = anchor.get("execution_context", {}).get("p1_authority_mandate_snapshot") if isinstance(anchor.get("execution_context"), dict) else None
    if (anchor.get("schema") != "OBSIDIA_G4Q_EXTERNAL_STATE_ANCHOR_CANDIDATE_V1"
            or anchor.get("scope") != "G4Q_LAB_REGISTRY_STATE_WITNESS_ONLY"
            or anchor.get("registry_id") != request.get("registry_id")
            or type(snapshot) is not dict or set(snapshot) != {"registry_id", "registry_version", "state_sha256", "latest_receipt_sha256", "history_sha256", "schema_name"}
            or any(anchor.get(k) != snapshot.get(k) for k in ("registry_id", "registry_version", "state_sha256", "latest_receipt_sha256", "history_sha256"))
            or actual_context != expected_context
            or not isinstance(expected_context, dict)
            or expected_context.get("schema") != "OBSIDIA_C675_C655_MANDATE_EXTENSION_CONTEXT_V1"
            or expected_context.get("contract") != "G4Q_LAB_REGISTRY_STATE_WITNESS_ONLY"
            or expected_context.get("authority_extension") != request.get("candidate_anchor_payload", {}).get("authority_extension")
            or (request.get("merkle_seal") is not None
                and expected_context.get("merkle_seal") != request.get("merkle_seal"))
            or expected_context.get("authority_extension_sha256") != sha256(canonical(expected_context.get("authority_extension")))
            or expected_context.get("combined_registry_state_sha256") != request.get("candidate_anchor_payload_sha256")):
        return {"status": "HOLD", "reason": "C675_ANCHOR_DOES_NOT_BIND_COMPLETE_C655_MANDATE_EXTENSION",
                "cryptographic_signature_valid": False,
                "candidate_request_sha256": request.get("request_sha256"), "authorizing": False}
    body = {k: v for k, v in anchor.items() if k != "anchor_id"}
    if anchor.get("anchor_id") != sha256(canonical(body)):
        return {"status": "HOLD", "reason": "C675_ANCHOR_CONTENT_HASH_INVALID",
                "cryptographic_signature_valid": False, "authorizing": False}
    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        key = serialization.load_pem_public_key(Path(signer_public_key_path).resolve(strict=True).read_bytes())
        if not isinstance(key, Ed25519PublicKey):
            raise ValueError("C675_SIGNER_KEY_MUST_BE_ED25519")
        import base64
        key.verify(base64.b64decode(signature, validate=True), canonical(anchor))
    except Exception as exc:
        return {"status": "HOLD", "reason": f"C675_ANCHOR_SIGNATURE_INVALID:{type(exc).__name__}",
                "cryptographic_signature_valid": False, "authorizing": False}
    current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    try:
        issued = datetime.fromisoformat(str(anchor["issued_utc"]).replace("Z", "+00:00"))
        expires = datetime.fromisoformat(str(anchor["expires_utc"]).replace("Z", "+00:00"))
        fresh = bool(issued.tzinfo and expires.tzinfo and issued <= current < expires)
    except (KeyError, TypeError, ValueError):
        fresh = False
    signer_id = anchor.get("signer_id")
    trusted = signer_id in recognized_signer_ids
    c655_history = c655_registry.verify_history() if c655_registry is not None else None
    c655_current_snapshot = None
    c655_extension_current = None
    c655_snapshot_mismatch_fields: list[str] = []
    c655_extension_live_sha256 = None
    c655_extension_requested_sha256 = None
    c655_snapshot_review_error = None
    if c655_registry is not None:
        try:
            native_c675 = _native_module("p1_c675_native_anchor_verify",
                C675_ROOT / "src" / "g4q_external_state_anchor.py")
            live_snapshot = native_c675.G4QExternalStateAnchorCandidate.registry_snapshot(
                c655_registry, str(request.get("registry_id")))
            c655_current_snapshot = live_snapshot == snapshot
            c655_snapshot_mismatch_fields = sorted(k for k in set(live_snapshot) | set(snapshot)
                if live_snapshot.get(k) != snapshot.get(k))
            live_request = prepare_c675_anchor_request(c655_registry.path, str(request.get("registry_id")))
            live_extension = live_request.get("candidate_anchor_payload", {}).get("authority_extension")
            requested_extension = request.get("candidate_anchor_payload", {}).get("authority_extension")
            c655_extension_live_sha256 = sha256(canonical(live_extension))
            c655_extension_requested_sha256 = sha256(canonical(requested_extension))
            c655_extension_current = live_extension == requested_extension
        except Exception as exc:
            c655_current_snapshot = False
            c655_extension_current = False
            c655_snapshot_review_error = f"{type(exc).__name__}:{exc}"
    c675_chain = None
    c675_latest_matches = False
    if c675_anchor_service is not None:
        try:
            c675_chain = c675_anchor_service.verify_anchor_chain(
                expected_public_key=key, trusted_signer_ids=recognized_signer_ids)
            latest = c675_anchor_service.read_latest_anchor()
            c675_latest_matches = bool(c675_chain.get("cryptographic_chain_valid")
                and latest and latest.get("anchor", {}).get("anchor_id") == anchor.get("anchor_id"))
        except Exception:
            c675_latest_matches = False
    native_chain_verified = bool(c655_history and c655_history.get("valid") is True
        and c655_history.get("lab_only") is True and c655_current_snapshot is True
        and c655_extension_current is True
        and c675_chain and c675_chain.get("cryptographic_chain_valid") is True
        and c675_latest_matches)
    result = {"status": "CANDIDATE_ANCHOR_VERIFIED" if fresh and trusted and native_chain_verified else
            "ANCHOR_CRYPTOGRAPHICALLY_VALID_UNTRUSTED" if fresh else "HOLD_C675_ANCHOR_STALE",
        "reason": "C675_MANDATE_EXTENSION_BOUND" if fresh else "C675_ANCHOR_TIME_INVALID_OR_STALE",
        "cryptographic_signature_valid": True, "candidate_request_sha256": request["request_sha256"],
        "anchor_sha256": sha256(canonical(receipt)), "anchor_id": anchor.get("anchor_id"),
        "signer_id": signer_id, "signer_policy_recognized": trusted, "fresh_at_review": fresh,
        "native_c655_history": c655_history,
        "native_c655_snapshot_current": c655_current_snapshot,
        "native_c655_snapshot_mismatch_fields": c655_snapshot_mismatch_fields,
        "native_c655_extension_current": c655_extension_current,
        "native_c655_extension_live_sha256": c655_extension_live_sha256,
        "native_c655_extension_requested_sha256": c655_extension_requested_sha256,
        "native_c655_snapshot_review_error": c655_snapshot_review_error,
        "native_c675_chain": c675_chain,
        "native_anchor_is_latest": c675_latest_matches,
        "native_chain_verified": native_chain_verified,
        "merkle_seal_review": merkle_review,
        "merkle_root_sha256": merkle_review.get("merkle_root_sha256"),
        "native_publisher_scope": anchor.get("scope"),
        "mandate_sha256_by_id": request.get("candidate_anchor_payload", {}).get("authority_extension", {}).get("mandate_sha256_by_id", {}),
        "authorizing": False, "sovereign_anchor": False}
    if c132_external_checkpoint_evidence is not None:
        evidence = c132_external_checkpoint_evidence
        if (type(evidence) is not dict or set(evidence) not in (
                {"request", "local_checkpoint", "receipt", "witness_public_key_path"},
                {"request", "local_checkpoint", "receipt", "witness_public_key_path", "previous_receipt"})):
            result["c132_external_checkpoint_review"] = {
                "status": "HOLD_C132_EXTERNAL_EVIDENCE_SCHEMA_INVALID",
                "c675_binding_verified": False, "witness_recognized": False,
                "anti_rollback_proven": False, "authorizing": False}
        else:
            from scripts.obsidia_sigma_rule_measurements_v1 import verify_c132_external_checkpoint_for_c675
            result["c132_external_checkpoint_review"] = verify_c132_external_checkpoint_for_c675(
                local_checkpoint=evidence["local_checkpoint"],
                external_request=evidence["request"], receipt=evidence["receipt"],
                witness_public_key_path=evidence["witness_public_key_path"],
                c675_request=request, c675_receipt=receipt,
                previous_receipt=evidence.get("previous_receipt"), now=now)
    return result


def publish_c675_mandate_anchor_candidate(request: dict[str, Any], *,
                                          anchor_service: Any, nonce: str) -> dict[str, Any]:
    """Use the genuine C675 publisher for a non-sovereign lab candidate anchor.

    No nonce is created here. Native C675 writes only to the caller's lab
    anchor store and returns PUBLISHED_LAB_ONLY; the adapter rejects any
    publisher whose public contract does not explicitly report lab-only state.
    """
    if type(request) is not dict or request.get("schema") != "OBSIDIA_C675_AUTHORITY_EXTENSION_ANCHOR_REQUEST_CANDIDATE_V1":
        return {"status": "HOLD", "reason": "C675_CANDIDATE_REQUEST_REQUIRED", "published": False}
    if request.get("request_sha256") != sha256(canonical({k: v for k, v in request.items() if k != "request_sha256"})):
        return {"status": "HOLD", "reason": "C675_REQUEST_INTEGRITY_MISMATCH", "published": False}
    if request.get("authority_extension", {}).get("state_hash_valid") is not True:
        return {"status": "HOLD", "reason": "C655_MANDATE_EXTENSION_HASH_MISMATCH", "published": False}
    merkle_review = verify_c675_registry_merkle_seal(request)
    if merkle_review.get("status") != "LOCAL_INTEGRITY_VERIFIED":
        return {"status": "HOLD", "reason": merkle_review.get("reason") or "C675_MERKLE_SEAL_REQUIRED",
                "merkle_seal_review": merkle_review, "published": False, "authorizing": False}
    if not isinstance(nonce, str) or len(nonce) < 16:
        return {"status": "HOLD", "reason": "C675_PREPARED_NONCE_REQUIRED", "published": False}
    native_input = request.get("native_publisher_input", {})
    snapshot = native_input.get("snapshot")
    execution_context = native_input.get("execution_context")
    if (type(snapshot) is not dict or type(execution_context) is not dict
            or native_input.get("scope") != "G4Q_LAB_REGISTRY_STATE_WITNESS_ONLY"):
        return {"status": "HOLD", "reason": "C675_NATIVE_PUBLISHER_CONTRACT_INVALID", "published": False}
    try:
        receipt = anchor_service.publish_anchor(snapshot, nonce=nonce,
            scope="G4Q_LAB_REGISTRY_STATE_WITNESS_ONLY", execution_context=execution_context)
    except Exception as exc:
        return {"status": "HOLD", "reason": f"C675_NATIVE_PUBLISHER_ERROR:{type(exc).__name__}", "published": False}
    if receipt.get("status") != "PUBLISHED_LAB_ONLY" or receipt.get("sovereign_anchor") is not False:
        return {"status": "HOLD", "reason": receipt.get("reason", "C675_LAB_PUBLICATION_NOT_CONFIRMED"),
            "native_publisher_result": receipt, "published": False, "authorizing": False}
    anchor = receipt.get("anchor", {})
    context = anchor.get("execution_context", {}).get("p1_authority_mandate_snapshot")
    if (context != execution_context.get("p1_authority_mandate_snapshot")
            or anchor.get("registry_id") != request.get("registry_id")
            or anchor.get("state_sha256") != snapshot.get("state_sha256")):
        return {"status": "HOLD_C675_PUBLISHED_ANCHOR_BINDING_MISMATCH",
            "native_publisher_result": receipt, "published": True, "authorizing": False}
    return {"schema": "OBSIDIA_C675_MANDATE_ANCHOR_PUBLICATION_CANDIDATE_V1",
        "status": "PUBLISHED_LAB_ONLY", "native_publisher": "G4QExternalStateAnchorCandidate.publish_anchor",
        "request_sha256": request["request_sha256"], "native_publisher_result": receipt,
        "anchor_sha256": sha256(canonical(receipt)), "published": True,
        "merkle_seal_review": merkle_review,
        "merkle_root_sha256": merkle_review["merkle_root_sha256"],
        "sovereign_anchor": False, "authorizing": False}


def _extension_state_hash_empty() -> str:
    return sha256(canonical({"schema": EXTENSION_SCHEMA, "mandates": []}))
