"""Interactive human confirmation for one persisted P1 BUILD PRE request.

This command uses the existing HumanApproval schema and append-only store. The
active contract verifies a bound structural hash; it has no cryptographic
human-signature field or configured trusted human signer. This CLI therefore
records terminal confirmation honestly and never claims a cryptographic
identity or sovereign authorization.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

RUNTIME_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_ROOT = RUNTIME_ROOT / "scripts"
for _root in (RUNTIME_ROOT, SCRIPTS_ROOT):
    if str(_root) not in sys.path:
        sys.path.insert(0, str(_root))

from scripts import obsidia_batch_execution as execution  # noqa: E402


def _canonical_sha(value: dict[str, Any]) -> str:
    payload = {key: item for key, item in value.items() if key != "request_sha256"}
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ).hexdigest()


def validate_request(
    request_path: str | Path, execution_dir: str | Path, *, enforce_expiry: bool = True,
) -> tuple[dict, dict, dict]:
    path = Path(request_path).resolve(strict=True)
    request = json.loads(path.read_text(encoding="utf-8"))
    if request.get("schema") != "OBSIDIA_BUILD_PRE_APPROVAL_REQUEST_V1":
        raise ValueError("APPROVAL_REQUEST_SCHEMA_UNSUPPORTED")
    if request.get("status") != "UNSIGNED_AWAITING_HUMAN_REVIEW":
        raise ValueError("APPROVAL_REQUEST_NOT_PENDING")
    if request.get("request_sha256") != _canonical_sha(request):
        raise ValueError("APPROVAL_REQUEST_HASH_MISMATCH")
    expiry = datetime.fromisoformat(str(request.get("expires_at", "")))
    if expiry.tzinfo is None or (enforce_expiry and expiry <= datetime.now(timezone.utc)):
        raise ValueError("APPROVAL_REQUEST_EXPIRED_OR_TIMEZONE_MISSING")
    for field in ("approval_request_id", "proposal_id", "proposal_sha256", "batch_execution_id",
                  "child_execution_id", "candidate_patch_sha256", "candidate_scope",
                  "candidate_scope_hash", "execution_authority_hash", "pre_execution_context_id",
                  "pre_execution_context_record_hash", "target_path", "target_pre_sha256",
                  "candidate_source_sha256", "requester_identity", "nonce"):
        if request.get(field) in (None, "", []):
            raise ValueError(f"APPROVAL_REQUEST_FIELD_MISSING:{field}")
    for path_field, hash_field in (("candidate_patch_path", "candidate_patch_sha256"),
                                   ("proposal_path", "proposal_sha256")):
        source = Path(request[path_field])
        if not enforce_expiry:                                                # relecture seulement, jamais pour approuver ; l'empreinte exigée reste la même
            from obsidia_p1_trust_location_v1 import relocaliser
            source = relocaliser(source)
        artifact = source.resolve(strict=True)
        if not artifact.is_file() or hashlib.sha256(artifact.read_bytes()).hexdigest() != request[hash_field]:
            raise ValueError(f"APPROVAL_REQUEST_ARTIFACT_HASH_MISMATCH:{path_field}")

    envelope = execution._load_execution(str(request["batch_execution_id"]), Path(execution_dir))
    if not isinstance(envelope, dict) or not envelope.get("integrity_verified"):
        raise ValueError("EXECUTION_ENVELOPE_MISSING_OR_UNVERIFIED")
    for request_field, envelope_field in (
        ("batch_execution_id", "batch_execution_id"),
        ("candidate_scope_hash", "candidate_scope_hash"),
        ("execution_authority_hash", "execution_authority_hash"),
        ("pre_execution_context_id", "pre_execution_context_id"),
        ("pre_execution_context_record_hash", "pre_execution_context_record_hash"),
    ):
        if request.get(request_field) != envelope.get(envelope_field):
            raise ValueError(f"APPROVAL_REQUEST_ENVELOPE_MISMATCH:{request_field}")
    children = envelope.get("children") or []
    child = next((item for item in children if item.get("child_execution_id") == request["child_execution_id"]), None)
    if child is None:
        raise ValueError("APPROVAL_REQUEST_CHILD_NOT_FOUND")
    for request_field, child_field in (
        ("target_path", "target_path"),
        ("target_pre_sha256", "target_pre_sha256"),
        ("candidate_source_sha256", "source_content_sha256"),
    ):
        if request.get(request_field) != child.get(child_field):
            raise ValueError(f"APPROVAL_REQUEST_CHILD_MISMATCH:{request_field}")
    scope = sorted(str(item) for item in request["candidate_scope"])
    if scope != sorted([str(child.get("target_path"))]):
        raise ValueError("APPROVAL_REQUEST_SCOPE_MISMATCH")
    return request, envelope, child


def issue_fresh_unsigned_review_request(
    prior_request_path: str | Path, execution_dir: str | Path, *, ttl_minutes: int = 20,
) -> dict[str, Any]:
    """Issue a new nonce/expiry for the same verified immutable PRE bindings.

    This does not change the proposal, envelope, PRE context, approval store,
    or authority. The prior request remains untouched and is hash-verified;
    the one-time approval-consumption marker prevents repeat approval.
    """
    prior_path = Path(prior_request_path).resolve(strict=True)
    prior = json.loads(prior_path.read_text(encoding="utf-8"))
    request, envelope, _child = validate_request(prior_path, execution_dir, enforce_expiry=False)
    if request.get("status") != "UNSIGNED_AWAITING_HUMAN_REVIEW":
        raise ValueError("APPROVAL_REQUEST_NOT_PENDING")
    consumed = Path(request["candidate_patch_path"]).resolve().parent / "approval_consumed.once"
    if consumed.exists():
        raise ValueError("APPROVAL_NONCE_ALREADY_CONSUMED")
    if ttl_minutes < 1 or ttl_minutes > 60:
        raise ValueError("APPROVAL_REQUEST_TTL_OUT_OF_RANGE")

    now = datetime.now(timezone.utc)
    fresh = dict(prior)
    fresh.pop("request_sha256", None)
    fresh["approval_request_id"] = "apreq-" + uuid.uuid4().hex
    fresh["supersedes_request_id"] = request["approval_request_id"]
    fresh["nonce"] = uuid.uuid4().hex
    fresh["created_at"] = now.isoformat()
    fresh["expires_at"] = (now + timedelta(minutes=ttl_minutes)).isoformat()
    fresh["request_sha256"] = _canonical_sha(fresh)
    fresh_path = prior_path.parent / f"approval_request_{fresh['approval_request_id']}.json"
    fd = os.open(fresh_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(fresh, handle, indent=2, ensure_ascii=False)
        handle.flush()
        os.fsync(handle.fileno())
    validated_request, validated_envelope, _ = validate_request(fresh_path, execution_dir)
    if (validated_request["batch_execution_id"] != envelope["batch_execution_id"]
            or validated_envelope["execution_authority_hash"] != envelope["execution_authority_hash"]):
        raise ValueError("FRESH_REQUEST_BINDING_DRIFT")
    return {
        "status": "UNSIGNED_AWAITING_HUMAN_REVIEW",
        "request_path": str(fresh_path),
        "request_sha256": fresh["request_sha256"],
        "supersedes_request_id": request["approval_request_id"],
        "batch_execution_id": envelope["batch_execution_id"],
        "execution_authority_hash": envelope["execution_authority_hash"],
        "approval_created": False,
        "cryptographic_identity_created": False,
        "decision_authority": "KX108_ONLY",
        "sovereign_allow": False,
    }


def record_interactive_approval(
    request: dict[str, Any], envelope: dict[str, Any], *,
    execution_dir: str | Path, confirmation: str,
) -> dict[str, Any]:
    if confirmation != f"APPROVE {request['nonce']}":
        return {"status": "NOT_APPROVED", "approval_created": False}
    request_file = Path(request["candidate_patch_path"]).resolve().parent / "approval_consumed.once"
    try:
        fd = os.open(request_file, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        return {"status": "HOLD_APPROVAL_NONCE_ALREADY_CONSUMED", "approval_created": False}
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(request["nonce"])
        handle.flush()
        os.fsync(handle.fileno())

    approval_id = "appr-build-" + uuid.uuid4().hex
    record = {
        "approval_id": approval_id,
        "approval_schema_version": execution.SCHEMA_VERSION,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "batch_execution_id": envelope["batch_execution_id"],
        "batch_id": envelope["batch_id"],
        "batch_hash": envelope["batch_hash"],
        "candidate_scope_hash": envelope["candidate_scope_hash"],
        "execution_authority_hash": envelope["execution_authority_hash"],
        "approved_by": execution.APPROVED_BY_HUMAN,
        "approval_status": execution.APPROVED_FOR_BOUNDED_EXECUTION,
        "decision_authority": "KX108_ONLY",
    }
    record["approval_record_hash"] = execution.compute_approval_record_hash(record)
    stored = execution.store_approval_artifact(record, execution_dir=Path(execution_dir))
    if stored.get("status") not in {"STORED", "IDEMPOTENT_ALREADY_EXISTS"}:
        return {"status": "HOLD_APPROVAL_NOT_STORED", "store_result": stored, "approval_created": False}
    loaded = execution.load_approval_artifact(approval_id, execution_dir=Path(execution_dir))
    valid, reason = execution.verify_approval_artifact(loaded)
    context_valid, context_reason = execution._validate_approval(loaded, envelope)
    if not valid or not context_valid:
        return {"status": "HOLD_APPROVAL_VALIDATION_FAILED", "reason": reason or context_reason,
                "approval_created": True, "approval_id": approval_id}
    result = {
        "status": "HUMAN_INTERACTIVE_APPROVAL_STORED_AND_NATIVE_VALIDATED",
        "approval_id": approval_id,
        "approval_record_hash": record["approval_record_hash"],
        "approval_created": True,
        "native_structure_valid": valid,
        "native_envelope_binding_valid": context_valid,
        "cryptographic_human_signature_present": False,
        "human_identity_cryptographically_authenticated": False,
        "decision_authority": "KX108_ONLY",
        "sovereign_allow": False,
    }
    result_path = request_file.parent / "approval_interaction_result.json"
    result_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Review one unsigned P1 BUILD PRE approval request.")
    parser.add_argument("--request", required=True)
    parser.add_argument("--execution-dir", required=True)
    args = parser.parse_args(argv)
    if not sys.stdin.isatty():
        print("HOLD_INTERACTIVE_TERMINAL_REQUIRED")
        return 2
    try:
        request, envelope, _child = validate_request(args.request, args.execution_dir)
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        print(f"HOLD_APPROVAL_REQUEST_INVALID:{exc}")
        return 2
    print("Unsigned P1 BUILD PRE request; inspect exact candidate diff before approval.")
    for field in ("proposal_id", "proposal_sha256", "batch_execution_id", "candidate_patch_sha256",
                  "candidate_scope", "target_path", "target_pre_sha256", "pre_execution_context_id",
                  "pre_execution_context_record_hash", "requester_identity", "nonce", "expires_at"):
        print(f"{field}: {request.get(field)}")
    print("Authentication: native HumanApproval record hash plus this terminal confirmation.")
    print("Cryptographic human identity signature: not part of the active BUILD approval schema.")
    patch = Path(request["candidate_patch_path"]).read_text(encoding="utf-8")
    print("\nCandidatePatchSpec diff:\n" + patch)
    try:
        confirmation = input(f"Type exactly APPROVE {request['nonce']} to store this bounded approval: ")
    except (EOFError, KeyboardInterrupt):
        print("NOT_APPROVED")
        return 1
    result = record_interactive_approval(
        request, envelope, execution_dir=args.execution_dir, confirmation=confirmation
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result.get("approval_created") else 1


if __name__ == "__main__":
    raise SystemExit(main())
