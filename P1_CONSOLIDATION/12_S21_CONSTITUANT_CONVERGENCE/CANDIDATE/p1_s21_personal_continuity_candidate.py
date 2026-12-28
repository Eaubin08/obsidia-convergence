"""Article 65 lab connector over S19 F10 and the S20 memory gate.

It binds a synthetic checkpoint to a personal continuity request. It does not
release checkpoint data or transfer rights across jurisdictions.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sys
from typing import Any


def _load_memory_gate():
    repo_root = Path(__file__).resolve().parents[3]
    runtime_root = repo_root / "assembly" / "g1_g2_runtime_v1"
    if str(runtime_root) not in sys.path:
        sys.path.insert(0, str(runtime_root))
    gate_path = (repo_root / "P1_CONSOLIDATION" / "11_S20_MEMORY_CONSTITUTIONAL_CLOSURE"
                 / "CANDIDATE" / "p1_memory_constitutional_gate_v1.py")
    spec = importlib.util.spec_from_file_location("p1_s20_memory_gate_for_s21", gate_path)
    if spec is None or spec.loader is None:
        raise RuntimeError("S20_MEMORY_GATE_UNAVAILABLE")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _consume_source_recognition(context: dict[str, Any] | None) -> dict[str, Any]:
    """Reconsume the authenticated S19-S20 source recognition at this seam."""
    if type(context) is not dict:
        return {"status": "HOLD", "reason": "SOURCE_RECOGNITION_CONTEXT_REQUIRED"}
    repo_root = Path(__file__).resolve().parents[3]
    root = Path(context.get("project_root", repo_root)).resolve()
    evidence_dir = Path(context.get("genesis_evidence_dir", "")).resolve()
    expected_receipt_sha256 = context.get("expected_receipt_sha256")
    if (root != repo_root or not evidence_dir.is_dir()
            or not isinstance(expected_receipt_sha256, str)
            or len(expected_receipt_sha256) != 64):
        return {"status": "HOLD", "reason": "SOURCE_RECOGNITION_CONTEXT_INVALID"}
    candidate_dir = (root / "P1_CONSOLIDATION" / "12_S21_CONSTITUANT_CONVERGENCE" /
                     "CANDIDATE")
    request_path = candidate_dir / "SOURCE_RECOGNITION_REQUEST_S19_S20.json"
    dossier_path = evidence_dir / "source_recognition_signature_dossier.json"
    resolver_path = candidate_dir / "p1_s21_source_recognition_candidate.py"
    try:
        request = json.loads(request_path.read_text(encoding="utf-8"))
        dossier = json.loads(dossier_path.read_text(encoding="utf-8"))
        payload = dossier["signed_payload"]
        spec = importlib.util.spec_from_file_location("p1_s21_source_recognition_consumer", resolver_path)
        if spec is None or spec.loader is None:
            raise ImportError("SOURCE_RECOGNITION_RESOLVER_UNAVAILABLE")
        resolver = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(resolver)
        attestation = {
            "scope_sha256": request["scope_sha256"],
            "authority_competence_basis_ref": "ARTICLES_31_33_35_36_D1_D2",
            "recognition_decision": "RECOGNIZE",
            "effective_utc": payload["issued_at_utc"],
        }
        return resolver.validate_recognition_attestation(
            request, attestation, root=root, genesis_evidence_dir=evidence_dir,
            expected_receipt_sha256=expected_receipt_sha256)
    except Exception as exc:
        return {"status": "HOLD", "reason": "SOURCE_RECOGNITION_RECONSUMPTION_FAILED",
                "detail": type(exc).__name__}


def _materialize_native_c655_request(request: dict[str, Any] | None) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """Read current mandate records from the native C655 registry, fail-closed.

    Article 65 used to forward caller-provided ``mandate_records`` directly.
    An omitted registry was therefore represented as an empty list and C875
    reported ``C655_MANDATE_RECORDS_MISSING`` even when a native registry was
    available.  The connector now requires an explicit registry path and
    obtains every record through C655's read-only list/read interfaces.
    Caller-supplied record arrays are deliberately ignored.
    """
    if type(request) is not dict:
        return None, {"status": "HOLD", "reason": "C655_REGISTRY_SOURCE_NOT_CONFIGURED",
                      "c655_records_loaded": False, "authorizing": False}
    db_path = request.get("c655_db_path")
    if not isinstance(db_path, str) or not db_path.strip():
        return None, {"status": "HOLD", "reason": "C655_REGISTRY_SOURCE_NOT_CONFIGURED",
                      "c655_records_loaded": False, "authorizing": False}
    try:
        repo_root = Path(__file__).resolve().parents[3]
        runtime_root = repo_root / "assembly" / "g1_g2_runtime_v1"
        if str(runtime_root) not in sys.path:
            sys.path.insert(0, str(runtime_root))
        from scripts.obsidia_p1_authority_registry_extension_v1 import (
            list_candidate_mandates, read_candidate_mandate,
        )
        listed = list_candidate_mandates(db_path)
        if listed.get("status") != "CANDIDATES_READ_UNANCHORED":
            reason = ("C655_MANDATE_RECORDS_MISSING" if listed.get("status") == "NO_CANDIDATE_EXTENSION"
                      else str(listed.get("status") or "C655_REGISTRY_READ_FAILED"))
            return None, {"status": "HOLD", "reason": reason,
                          "c655_list_status": listed.get("status"),
                          "c655_records_loaded": False, "authorizing": False}
        items = listed.get("mandates")
        if type(items) is not list or not items:
            return None, {"status": "HOLD", "reason": "C655_MANDATE_RECORDS_MISSING",
                          "c655_list_status": listed.get("status"),
                          "c655_records_loaded": False, "authorizing": False}
        records: list[dict[str, Any]] = []
        seen: set[str] = set()
        for item in items:
            mandate_id = item.get("mandate_id") if isinstance(item, dict) else None
            if not isinstance(mandate_id, str) or not mandate_id or mandate_id in seen:
                return None, {"status": "HOLD", "reason": "C655_LISTED_MANDATE_ID_INVALID_OR_DUPLICATED",
                              "c655_records_loaded": False, "authorizing": False}
            seen.add(mandate_id)
            record = read_candidate_mandate(db_path, mandate_id)
            if (record.get("status") != "CANDIDATE_STORED_UNANCHORED"
                    or record.get("mandate", {}).get("mandate_id") != mandate_id
                    or record.get("extension_state_sha256") != listed.get("extension_state_sha256")
                    or record.get("extension_version") != listed.get("extension_version")):
                return None, {"status": "HOLD", "reason": "C655_RECORD_READ_DIVERGES_FROM_LISTED_SNAPSHOT",
                              "mandate_id": mandate_id,
                              "c655_list_status": listed.get("status"),
                              "c655_records_loaded": False, "authorizing": False}
            records.append(record)
        resolved = {key: value for key, value in request.items()
                    if key not in {"c655_db_path", "mandate_records"}}
        resolved["mandate_records"] = records
        return resolved, {"status": "C655_NATIVE_RECORDS_READ_UNANCHORED",
                          "c655_list_status": listed.get("status"),
                          "c655_record_count": len(records),
                          "c655_extension_version": listed.get("extension_version"),
                          "c655_extension_state_sha256": listed.get("extension_state_sha256"),
                          "c655_records_loaded": True, "permission_active": False,
                          "authorizing": False}
    except Exception as exc:
        return None, {"status": "HOLD", "reason": "C655_NATIVE_READ_FAILED",
                      "detail": type(exc).__name__, "c655_records_loaded": False,
                      "authorizing": False}


def prepare_personal_continuity_candidate(*, checkpoint: dict[str, Any],
                                          source_context: dict[str, str],
                                          destination_context: dict[str, str],
                                          memory_record: dict[str, Any],
                                          source_recognition_context: dict[str, Any] | None = None) -> dict[str, Any]:
    required = ("context_ref", "purpose_ref", "jurisdiction_ref")
    if not isinstance(checkpoint, dict) or not checkpoint.get("checkpoint_id"):
        return {"status": "HOLD", "reason": "CHECKPOINT_REFERENCE_REQUIRED",
                "payload_released": False, "data_transferred": False}
    if (any(not isinstance(ctx, dict) or any(not ctx.get(k) for k in required)
            for ctx in (source_context, destination_context))
            or source_context.get("memory_domain") != "INDIVIDUAL"
            or destination_context.get("memory_domain") != "INDIVIDUAL"):
        return {"status": "HOLD", "reason": "PERSONAL_JURISDICTION_CONTEXT_REQUIRED",
                "payload_released": False, "data_transferred": False}
    recognition = (_consume_source_recognition(source_recognition_context)
                   if source_recognition_context is not None else None)
    if source_recognition_context is not None and (
            recognition is None or recognition.get("status") !=
            "TECHNICAL_SOURCE_RECOGNITION_AUTHENTICATED_FOR_NON_EXECUTING_CONSTRUCTION_REFERENCE"):
        return {"status": "HOLD", "reason": recognition.get("reason", "SOURCE_RECOGNITION_NOT_AUTHENTICATED"),
                "payload_released": False, "data_transferred": False,
                "knowledge_admitted": False, "execution_authorized": False}
    if recognition is not None and memory_record.get("source_recognition_scope_sha256") != recognition.get("scope_sha256"):
        return {"status": "HOLD", "reason": "MEMORY_RECORD_SOURCE_RECOGNITION_SCOPE_MISMATCH",
                "payload_released": False, "data_transferred": False,
                "knowledge_admitted": False, "execution_authorized": False}
    gate = _load_memory_gate()
    binding = gate.validate_memory_binding(memory_record)
    if binding.get("status") != "MEMORY_BINDING_CANDIDATE_VALID":
        return {"status": "HOLD", "reason": binding.get("reason", "MEMORY_BINDING_INVALID"),
                "payload_released": False, "data_transferred": False}
    if (memory_record.get("checkpoint_id") != checkpoint["checkpoint_id"]
            or memory_record.get("context_ref") != source_context["context_ref"]
            or memory_record.get("purpose_ref") != source_context["purpose_ref"]
            or memory_record.get("jurisdiction_ref") != source_context["jurisdiction_ref"]
            or memory_record.get("memory_domain") != source_context["memory_domain"]):
        return {"status": "HOLD", "reason": "SOURCE_MEMORY_BINDING_MISMATCH",
                "payload_released": False, "data_transferred": False}
    return {
        "schema": "P1_ARTICLE_65_CONTINUITY_CANDIDATE_V1",
        "status": "CONTINUITY_ASSOCIATION_CANDIDATE",
        "checkpoint_id": checkpoint["checkpoint_id"],
        "identity_data_ref": memory_record["identity_data_ref"],
        "source_context": dict(source_context),
        "destination_context": dict(destination_context),
        "same_personal_jurisdiction": source_context["jurisdiction_ref"] == destination_context["jurisdiction_ref"],
        "cross_jurisdiction": source_context["jurisdiction_ref"] != destination_context["jurisdiction_ref"],
        "provenance": binding["provenance"],
        "source_recognition": ({"status": recognition["status"],
                                "scope_sha256": recognition["scope_sha256"],
                                "receipt_sha256": recognition["genesis_signature_evidence"]["receipt_sha256"],
                                "authority_qualification": recognition["authority_qualification"]}
                               if recognition is not None else None),
        "article_18_data_separation": {
            "identity_separate": binding.get("identity_data_separate") is True,
            "cognitive_separate": binding.get("cognitive_data_separate") is True,
            "learning_contribution_separate": binding.get("learning_contribution_separate") is True,
        },
        "article_60_memory_domain": memory_record.get("memory_domain"),
        "memory_binding_validated_by_s20": True,
        "payload_released": False,
        "data_transferred": False,
        "current_rights_must_be_rechecked": True,
        "knowledge_admitted": False,
        "execution_authorized": False,
        "authorizing": False,
    }


def evaluate_recognized_memory_operation(
    *, record: dict[str, Any], operation: str, requested_context: dict[str, str],
    source_recognition_context: dict[str, Any],
    current_rights_request: dict[str, Any] | None = None,
    reciprocal_rights_request: dict[str, Any] | None = None,
    policy_review: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Pass an actually reverified source recognition into the S20 memory gate."""
    recognition = _consume_source_recognition(source_recognition_context)
    if recognition.get("status") != (
            "TECHNICAL_SOURCE_RECOGNITION_AUTHENTICATED_FOR_NON_EXECUTING_CONSTRUCTION_REFERENCE"):
        return {"status": "HOLD", "reason": recognition.get("reason", "SOURCE_RECOGNITION_NOT_AUTHENTICATED"),
                "payload_released": False, "data_transferred": False,
                "knowledge_admitted": False, "execution_authorized": False,
                "decision_authority": "KX108_ONLY"}
    if record.get("source_recognition_scope_sha256") != recognition.get("scope_sha256"):
        return {"status": "HOLD", "reason": "MEMORY_RECORD_SOURCE_RECOGNITION_SCOPE_MISMATCH",
                "payload_released": False, "data_transferred": False,
                "knowledge_admitted": False, "execution_authorized": False,
                "decision_authority": "KX108_ONLY"}
    gate = _load_memory_gate()
    binding = gate.validate_memory_binding(record)
    native_rights_request = current_rights_request
    c655_read = None
    if current_rights_request is not None:
        native_rights_request, c655_read = _materialize_native_c655_request(current_rights_request)
        if native_rights_request is None:
            return {**c655_read, "payload_released": False, "data_transferred": False,
                    "knowledge_admitted": False, "execution_authorized": False,
                    "decision_authority": "KX108_ONLY"}
    result = gate.evaluate_memory_operation(
        record=record, operation=operation, requested_context=requested_context,
        current_rights_request=native_rights_request,
        reciprocal_rights_request=reciprocal_rights_request,
        policy_review=policy_review)
    if c655_read is not None:
        result["c655_registry_read"] = c655_read
    result["source_recognition"] = {
        "status": recognition.get("status"),
        "scope_sha256": recognition.get("scope_sha256"),
        "receipt_sha256": recognition.get("genesis_signature_evidence", {}).get("receipt_sha256"),
        "authority_qualification": recognition.get("authority_qualification"),
        "historical_git_provenance": recognition.get("historical_git_provenance"),
        "integration_authorized": False,
        "activation_authorized": False,
        "execution_authorized": False,
    }
    result["article_18_data_separation"] = {
        "binding_status": binding.get("status"),
        "identity_separate": binding.get("identity_data_separate") is True,
        "cognitive_separate": binding.get("cognitive_data_separate") is True,
        "learning_contribution_separate": binding.get("learning_contribution_separate") is True,
    }
    result["article_60_memory_domain"] = record.get("memory_domain")
    return result


def assess_personal_continuity(candidate: dict[str, Any], *, current_rights_status: str,
                               context_binding_status: str,
                               memory_record: dict[str, Any]) -> dict[str, Any]:
    if candidate.get("schema") != "P1_ARTICLE_65_CONTINUITY_CANDIDATE_V1":
        return {"status": "HOLD", "reason": "CONTINUITY_CANDIDATE_INVALID",
                "payload_released": False, "data_transferred": False}
    if candidate.get("cross_jurisdiction"):
        return {"status": "HOLD", "reason": "CROSS_JURISDICTION_TRANSFER_POLICY_NOT_ESTABLISHED",
                "payload_released": False, "data_transferred": False,
                "provenance_preserved": candidate.get("provenance")}
    gate = _load_memory_gate()
    context = candidate["destination_context"]
    gate_result = gate.evaluate_memory_operation(
        record=memory_record, operation="CONSULT", requested_context={
            key: context[key] for key in ("context_ref", "purpose_ref", "jurisdiction_ref", "memory_domain")
        },
    )
    if gate_result.get("status") == "HOLD":
        return {"status": "HOLD", "reason": gate_result.get("reason", "S20_MEMORY_GATE_HOLD"),
                "payload_released": False, "data_transferred": False,
                "provenance_preserved": gate_result.get("provenance_preserved", candidate.get("provenance")),
                "s20_gate_status": gate_result.get("status")}
    if current_rights_status != "ACTIVE_VERIFIED" or context_binding_status != "CURRENT_CONTEXT_VERIFIED":
        return {"status": "HOLD", "reason": "CURRENT_RIGHTS_OR_CONTEXT_NOT_VERIFIED",
                "payload_released": False, "data_transferred": False,
                "provenance_preserved": candidate.get("provenance")}
    return {"status": "ASSOCIATION_ELIGIBLE_FOR_GOVERNED_CONSUMER_REVIEW",
            "payload_released": False, "data_transferred": False,
            "knowledge_admitted": False, "execution_authorized": False,
            "provenance_preserved": candidate.get("provenance")}


def evaluate_personal_continuity_with_current_hat(
    *, candidate: dict[str, Any], memory_record: dict[str, Any],
    current_context: dict[str, str], current_rights_request: dict[str, Any],
    source_rights_request: dict[str, Any] | None = None,
    source_recognition_context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Consume an individual checkpoint under a separately bound current hat.

    The S20 gate sees the stored source binding while C875 is queried using
    the destination hat. This evaluates role continuity inside one personal
    jurisdiction without releasing payload under a non-active candidate mandate.
    """
    if candidate.get("schema") != "P1_ARTICLE_65_CONTINUITY_CANDIDATE_V1":
        return {"status": "HOLD", "reason": "CONTINUITY_CANDIDATE_INVALID",
                "payload_released": False, "data_transferred": False}
    candidate_recognition = candidate.get("source_recognition")
    recognition = None
    if candidate_recognition is not None or source_recognition_context is not None:
        recognition = _consume_source_recognition(source_recognition_context)
        if (recognition.get("status") !=
                "TECHNICAL_SOURCE_RECOGNITION_AUTHENTICATED_FOR_NON_EXECUTING_CONSTRUCTION_REFERENCE"
                or not isinstance(candidate_recognition, dict)
                or candidate_recognition.get("scope_sha256") != recognition.get("scope_sha256")
                or memory_record.get("source_recognition_scope_sha256") != recognition.get("scope_sha256")):
            return {"status": "HOLD", "reason": recognition.get("reason", "SOURCE_RECOGNITION_LINK_MISMATCH"),
                    "payload_released": False, "data_transferred": False,
                    "knowledge_admitted": False, "execution_authorized": False}
    gate = _load_memory_gate()
    binding = gate.validate_memory_binding(memory_record)
    if binding.get("status") != "MEMORY_BINDING_CANDIDATE_VALID":
        return {"status": "HOLD", "reason": binding.get("reason", "MEMORY_BINDING_INVALID"),
                "payload_released": False, "data_transferred": False}
    destination = candidate.get("destination_context", {})
    required = ("context_ref", "purpose_ref", "jurisdiction_ref", "memory_domain",
                "identity_data_ref", "function_ref", "operation_ref")
    if (type(current_context) is not dict or any(not current_context.get(k) for k in required)
            or any(current_context.get(k) != destination.get(k) for k in required)
            or current_context.get("identity_data_ref") != memory_record.get("identity_data_ref")
            or current_context.get("memory_domain") != "INDIVIDUAL"):
        return {"status": "HOLD", "reason": "CURRENT_HAT_CONTEXT_BINDING_INVALID",
                "payload_released": False, "data_transferred": False,
                "provenance_preserved": binding.get("provenance")}
    if current_context.get("jurisdiction_ref") != memory_record.get("jurisdiction_ref"):
        reciprocal = None
        if isinstance(source_rights_request, dict):
            native_source_request, source_c655_read = _materialize_native_c655_request(source_rights_request)
            if native_source_request is None:
                return {**source_c655_read, "payload_released": False,
                        "data_transferred": False,
                        "provenance_preserved": binding.get("provenance")}
            native_destination_request, destination_c655_read = _materialize_native_c655_request(current_rights_request)
            if native_destination_request is None:
                return {**destination_c655_read, "payload_released": False,
                        "data_transferred": False,
                        "provenance_preserved": binding.get("provenance")}
            reciprocal = gate.review_memory_jurisdiction_pair(
                source_rights_request=native_source_request,
                destination_rights_request=native_destination_request)
        return {"status": "HOLD", "reason": "CROSS_JURISDICTION_TRANSFER_POLICY_NOT_ESTABLISHED",
                "reciprocal_review": reciprocal,
                "payload_released": False, "data_transferred": False,
                "provenance_preserved": binding.get("provenance")}
    if (type(current_rights_request) is not dict
            or current_rights_request.get("identity") != memory_record.get("identity_data_ref")
            or current_rights_request.get("function") != current_context.get("function_ref")
            or current_rights_request.get("jurisdiction") != current_context.get("jurisdiction_ref")
            or current_rights_request.get("operation") != current_context.get("operation_ref")):
        return {"status": "HOLD", "reason": "CURRENT_C875_REQUEST_NOT_BOUND_TO_DESTINATION_HAT",
                "payload_released": False, "data_transferred": False,
                "provenance_preserved": binding.get("provenance")}
    source_context = {key: memory_record[key] for key in
                      ("context_ref", "purpose_ref", "jurisdiction_ref", "memory_domain")}
    native_rights_request, c655_read = _materialize_native_c655_request(current_rights_request)
    if native_rights_request is None:
        return {**c655_read, "payload_released": False, "data_transferred": False,
                "provenance_preserved": binding.get("provenance"),
                "knowledge_admitted": False, "execution_authorized": False,
                "authorizing": False, "destination_hat_context_bound": True,
                "rights_rechecked_at_restore": False}
    gate_result = gate.evaluate_memory_operation(
        record=memory_record, operation="CONSULT", requested_context=source_context,
        current_rights_request=native_rights_request)
    return {
        "status": "HOLD",
        "reason": gate_result.get("reason", "CURRENT_RIGHTS_NOT_ACTIVE"),
        "s20_memory_gate_status": gate_result.get("status"),
        "source_recognition": ({
            "status": recognition.get("status"),
            "scope_sha256": recognition.get("scope_sha256"),
            "receipt_sha256": recognition.get("genesis_signature_evidence", {}).get("receipt_sha256"),
        } if recognition is not None else None),
        "article_18_data_separation": binding.get("identity_data_separate") is True
            and binding.get("cognitive_data_separate") is True
            and binding.get("learning_contribution_separate") is True,
        "article_60_memory_domain": memory_record.get("memory_domain"),
        "current_rights_status": gate_result.get("rights_status"),
        "current_rights_blockers": gate_result.get("rights_blockers", []),
        "c655_registry_read": c655_read,
        "rights_rechecked_at_restore": gate_result.get("rights_rechecked_at_restore", False),
        "destination_hat_context_bound": True,
        "provenance_preserved": gate_result.get("provenance_preserved", binding.get("provenance")),
        "payload_released": False,
        "data_transferred": False,
        "knowledge_admitted": False,
        "execution_authorized": False,
        "authorizing": False,
    }
