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

_ARTICLE16_SURVEILLANCE_KEYS = frozenset({
    "gps", "gps_coordinates", "gps_location", "geolocation", "location", "coordinates",
    "latitude", "longitude", "ip_address", "mac_address",
    "precise_location", "location_history", "movement_history", "tracking_id",
    "tracker_id", "device_id", "advertising_id", "biometric", "biometric_template",
    "face_embedding", "microphone_capture", "camera_frame",
})
_OPAQUE_SOURCE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_IPV4_LITERAL = re.compile(r"^(?:\d{1,3}\.){3}\d{1,3}$")


def _article16_sensitive_field_paths(value: Any, path: str = "") -> list[str]:
    """Find explicit high-risk surveillance fields before the payload is retained."""
    found: list[str] = []
    if isinstance(value, dict):
        for key, child in value.items():
            normalized = re.sub(r"[^a-z0-9]", "", str(key).lower())
            normalized_keys = {re.sub(r"[^a-z0-9]", "", item) for item in _ARTICLE16_SURVEILLANCE_KEYS}
            child_path = f"{path}.{key}".strip(".")
            if normalized in normalized_keys:
                found.append(child_path)
            found.extend(_article16_sensitive_field_paths(child, child_path))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            found.extend(_article16_sensitive_field_paths(child, f"{path}[{index}]"))
    return found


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
    secret_tokens = {"secret", "password", "passwd", "token", "apikey", "privatekey",
                     "hmackey", "authorization", "dpapi", "credential", "clientsecret"}

    def clean(value: Any) -> Any:
        if isinstance(value, dict):
            result = {}
            for key, child in value.items():
                normalized = re.sub(r"[^a-z0-9]", "", str(key).lower())
                sensitive_key = (normalized in secret_tokens
                    or any(normalized.endswith(token) for token in
                           ("apikey", "privatekey", "hmackey", "clientsecret", "password", "passwd")))
                result[key] = "[REDACTED_INTERNAL_SECRET]" if sensitive_key else clean(child)
            return result
        if isinstance(value, list):
            return [clean(item) for item in value]
        if isinstance(value, str):
            cleaned = value
            for pattern in _SECRET_PATTERNS:
                cleaned = pattern.sub("[REDACTED_INTERNAL_SECRET]", cleaned)
            return cleaned
        return value

    return json.loads(json.dumps(clean(data), sort_keys=True, ensure_ascii=False))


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
        constitutional_context: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """
        Frontières 1 -> 2 -> 3 -> 4 :
          Entrée hostile -> Observation -> Constat d'Obsidia -> Expérience provisoire.
        Ne promeut JAMAIS vers Connaissance validée ni Mémoire native.
        """
        from scripts.obsidia_constitutional_jurisdiction_v1 import prepare_constitutional_context
        context = prepare_constitutional_context(
            constitutional_context, required_scope="PUBLIC_ANONYMOUS_UNTRUSTED_INGEST"
        ) if constitutional_context is not None else prepare_constitutional_context(
            None, required_scope="PUBLIC_ANONYMOUS_UNTRUSTED_INGEST"
        )
        if context.get("status") not in {
                "PUBLIC_UNTRUSTED_SCOPE_BOUND", "CONTEXT_STRUCTURE_VALID_UNQUALIFIED"}:
            return sanitize_outbound_response({
                "status": "HOLD", "reason": context.get("reason", "CONSTITUTIONAL_CONTEXT_INVALID"),
                "state": STATE_HOSTILE_INPUT, "authority": "NONE",
                "decision_authority": DECISION_AUTHORITY, "native_memory_written": False,
                "promoted": False,
            })
        if (type(source_id) is not str or not _OPAQUE_SOURCE_ID.fullmatch(source_id)
                or "@" in source_id or _IPV4_LITERAL.fullmatch(source_id)):
            return sanitize_outbound_response({
                "status": "HOLD", "reason": "ARTICLE16_SOURCE_IDENTIFIER_MUST_BE_OPAQUE",
                "state": STATE_HOSTILE_INPUT, "authority": "NONE",
                "decision_authority": DECISION_AUTHORITY, "native_memory_written": False,
                "promoted": False,
            })
        if (context.get("status") == "CONTEXT_STRUCTURE_VALID_UNQUALIFIED"
                and (context.get("requested_action_ref") != "action:observe_untrusted_only"
                     or context.get("capability_ref") != "capability:caisson_ingest_only"
                     or context.get("information_class") not in {"PUBLIC", "UNKNOWN_UNTRUSTED"})):
            return sanitize_outbound_response({
                "status": "HOLD", "reason": "CAISSON_SCOPE_CANNOT_CONSUME_JURISDICTIONAL_CONTEXT",
                "state": STATE_HOSTILE_INPUT, "authority": "NONE",
                "decision_authority": DECISION_AUTHORITY, "native_memory_written": False,
                "promoted": False,
            })
        context_binding = {
            "schema": context.get("schema"), "status": context.get("status"),
            "scope": context.get("scope"), "context_sha256": _canonical_sha256(context),
            "actor_ref": context.get("actor_ref"), "function_ref": context.get("function_ref"),
            "jurisdiction_ref": context.get("jurisdiction_ref"),
            "information_class": context.get("information_class"),
            "purpose_ref": context.get("purpose_ref"), "provenance_ref": context.get("provenance_ref"),
            "qualification_state": context.get("qualification_state"),
            "native_memory_written": False, "candidate_only": True,
        }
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

        surveillance_fields = _article16_sensitive_field_paths(raw_payload)
        if surveillance_fields:
            return sanitize_outbound_response({
                "status": "HOLD",
                "reason": "ARTICLE16_SURVEILLANCE_COLLECTION_NOT_ADMISSIBLE_AT_UNTRUSTED_INGRESS",
                "restricted_field_paths": sorted(set(surveillance_fields)),
                "state": STATE_HOSTILE_INPUT, "authority": "NONE",
                "decision_authority": DECISION_AUTHORITY, "native_memory_written": False,
                "provisional_experience_created": False, "promoted": False,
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
        # Consume explicit representation/referent labels at the ingestion
        # boundary. Labels remain claims; they never become truth or permission.
        from scripts.obsidia_constitutional_jurisdiction_v1 import (
            classify_representation, preserve_referent_boundaries,
        )
        requested_representation_class = raw_payload.get("declared_representation_class", "UNKNOWN")
        declared_representation_class = (
            "DECLARED_CLAIM" if requested_representation_class == "INDEPENDENTLY_VERIFIED"
            else requested_representation_class
        )
        representation = classify_representation(
            representation_ref=f"representation:{content_hash}",
            declared_class=declared_representation_class,
            provenance_refs=[f"sha256:{content_hash}"],
        )
        if representation.get("status") != "REPRESENTATION_CLASSIFIED_CANDIDATE":
            return sanitize_outbound_response({
                "status": "HOLD", "reason": representation.get("reason", "REPRESENTATION_CLASSIFICATION_INVALID"),
                "state": STATE_HOSTILE_INPUT, "authority": "NONE",
                "decision_authority": DECISION_AUTHORITY, "native_memory_written": False,
                "promoted": False,
            })
        representation["input_claimed_class"] = requested_representation_class
        representation["independent_verification_consumed"] = False
        referent_labels = raw_payload.get("referent_types")
        if referent_labels is None:
            referent_boundary = {
                "status": "REFERENT_TYPES_NOT_PROVIDED", "cross_type_equivalence_inferred": False,
                "universal_reference_imposed": False, "candidate_only": True,
                "execution_authorized": False, "decision_authority": DECISION_AUTHORITY,
            }
        else:
            referent_boundary = preserve_referent_boundaries(referents=referent_labels)
            if referent_boundary.get("status") != "REFERENT_TYPES_PRESERVED_CANDIDATE":
                return sanitize_outbound_response({
                    "status": "HOLD", "reason": referent_boundary.get("reason", "REFERENT_TYPE_UNKNOWN"),
                    "state": STATE_HOSTILE_INPUT, "authority": "NONE",
                    "decision_authority": DECISION_AUTHORITY, "native_memory_written": False,
                    "promoted": False,
                })
        correction_record = {"status": "NOT_REQUESTED", "fault_assigned": False,
                             "sanction_selected": False, "candidate_only": True}
        correction_request = raw_payload.get("error_correction_candidate")
        if correction_request is not None:
            if type(correction_request) is not dict or set(correction_request) != {
                    "correction_ref", "evidence_refs"}:
                return sanitize_outbound_response({
                    "status": "HOLD", "reason": "ERROR_CORRECTION_CANDIDATE_SCHEMA_INVALID",
                    "state": STATE_HOSTILE_INPUT, "authority": "NONE",
                    "decision_authority": DECISION_AUTHORITY, "native_memory_written": False,
                    "promoted": False,
                })
            from scripts.obsidia_constitutional_jurisdiction_v1 import prepare_error_correction_record
            correction_record = prepare_error_correction_record(
                incident_ref=f"incident:{content_hash}",
                correction_ref=correction_request["correction_ref"],
                evidence_refs=correction_request["evidence_refs"],
            )
            if correction_record.get("status") != "CORRECTION_CANDIDATE_RECORDED":
                return sanitize_outbound_response({
                    "status": "HOLD", "reason": correction_record.get("reason", "ERROR_CORRECTION_EVIDENCE_MISSING"),
                    "state": STATE_HOSTILE_INPUT, "authority": "NONE",
                    "decision_authority": DECISION_AUTHORITY, "native_memory_written": False,
                    "promoted": False,
                })
        contextual_review = {"status": "NOT_REQUESTED", "sanction_selected": False,
                             "execution_authorized": False, "candidate_only": True}
        review_request = raw_payload.get("contextual_review_candidate")
        if review_request is not None:
            expected_review_fields = {"context_ref", "referents", "required_axes",
                                      "jurisdiction_ref", "authority_ref", "policy_version_ref"}
            if type(review_request) is not dict or set(review_request) != expected_review_fields:
                return sanitize_outbound_response({
                    "status": "HOLD", "reason": "CONTEXTUAL_REVIEW_CANDIDATE_SCHEMA_INVALID",
                    "state": STATE_HOSTILE_INPUT, "authority": "NONE",
                    "decision_authority": DECISION_AUTHORITY, "native_memory_written": False,
                    "promoted": False,
                })
            from scripts.obsidia_constitutional_jurisdiction_v1 import (
                build_context_envelope, prepare_contextual_review,
            )
            context_envelope = build_context_envelope(
                context_ref=review_request["context_ref"], referents=review_request["referents"],
                required_axes=review_request["required_axes"],
            )
            contextual_review = prepare_contextual_review(
                context_envelope=context_envelope,
                applicable_jurisdiction_ref=review_request["jurisdiction_ref"],
                competent_authority_ref=review_request["authority_ref"],
                policy_version_ref=review_request["policy_version_ref"],
            )
            contextual_review.update({"authority_verified": False, "policy_activated": False,
                                      "execution_authorized": False, "candidate_only": True})
            if contextual_review.get("status") != "CONTEXT_BOUND_REVIEW_CANDIDATE":
                return sanitize_outbound_response({
                    "status": "HOLD", "reason": contextual_review.get("reason", "CONTEXTUAL_REVIEW_HOLD"),
                    "state": STATE_HOSTILE_INPUT, "authority": "NONE",
                    "decision_authority": DECISION_AUTHORITY, "native_memory_written": False,
                    "promoted": False,
                })
        charter_acceptance = {"status": "NOT_REQUESTED", "access_granted": False,
                              "candidate_only": True}
        charter_request = raw_payload.get("charter_acceptance_candidate")
        if charter_request is not None:
            expected_charter_fields = {
                "charter_ref", "charter_version", "charter_sha256", "actor_ref",
                "acting_function_ref", "jurisdiction_ref", "rights", "duties",
                "limits", "consequence_refs", "acceptance_evidence_ref",
            }
            if type(charter_request) is not dict or set(charter_request) != expected_charter_fields:
                return sanitize_outbound_response({
                    "status": "HOLD", "reason": "CHARTER_ACCEPTANCE_CANDIDATE_SCHEMA_INVALID",
                    "state": STATE_HOSTILE_INPUT, "authority": "NONE",
                    "decision_authority": DECISION_AUTHORITY, "native_memory_written": False,
                    "promoted": False,
                })
            from scripts.obsidia_constitutional_jurisdiction_v1 import prepare_charter_acceptance_candidate
            charter_acceptance = prepare_charter_acceptance_candidate(**charter_request)
            if charter_acceptance.get("schema") != "OBSIDIA_CHARTER_ACCEPTANCE_CANDIDATE_V1":
                return sanitize_outbound_response({
                    "status": "HOLD", "reason": charter_acceptance.get("reason", "CHARTER_ACCEPTANCE_CANDIDATE_INVALID"),
                    "state": STATE_HOSTILE_INPUT, "authority": "NONE",
                    "decision_authority": DECISION_AUTHORITY, "native_memory_written": False,
                    "promoted": False,
                })
        individual_rights_request = {"status": "NOT_REQUESTED", "request_executed": False,
                                    "candidate_only": True}
        rights_request = raw_payload.get("individual_rights_request")
        if rights_request is not None:
            expected_rights_fields = {"actor_ref", "acting_function_ref", "jurisdiction_ref",
                                      "request_kind", "target_refs", "evidence_refs",
                                      "lawful_retention_state"}
            if type(rights_request) is not dict or set(rights_request) != expected_rights_fields:
                return sanitize_outbound_response({
                    "status": "HOLD", "reason": "INDIVIDUAL_RIGHTS_REQUEST_SCHEMA_INVALID",
                    "state": STATE_HOSTILE_INPUT, "authority": "NONE",
                    "decision_authority": DECISION_AUTHORITY, "native_memory_written": False,
                    "promoted": False,
                })
            from scripts.obsidia_constitutional_jurisdiction_v1 import prepare_individual_rights_request
            individual_rights_request = prepare_individual_rights_request(**rights_request)
            if individual_rights_request.get("schema") != "OBSIDIA_INDIVIDUAL_RIGHTS_REQUEST_CANDIDATE_V1":
                return sanitize_outbound_response({
                    "status": "HOLD", "reason": individual_rights_request.get("reason", "INDIVIDUAL_RIGHTS_REQUEST_INVALID"),
                    "state": STATE_HOSTILE_INPUT, "authority": "NONE",
                    "decision_authority": DECISION_AUTHORITY, "native_memory_written": False,
                    "promoted": False,
                })
        charter_compatibility = {"status": "NOT_REQUESTED", "candidate_only": True,
                                 "constitutional_compatibility_established": False}
        compatibility_request = raw_payload.get("charter_compatibility_candidate")
        if compatibility_request is not None:
            expected_compatibility_fields = {
                "charter_ref", "jurisdiction_ref", "declared_right_refs",
                "excluded_fundamental_right_refs", "potential_invariant_derogation_refs",
            }
            if (type(compatibility_request) is not dict
                    or set(compatibility_request) != expected_compatibility_fields):
                return sanitize_outbound_response({
                    "status": "HOLD", "reason": "CHARTER_COMPATIBILITY_SCHEMA_INVALID",
                    "state": STATE_HOSTILE_INPUT, "authority": "NONE",
                    "decision_authority": DECISION_AUTHORITY, "native_memory_written": False,
                    "promoted": False,
                })
            from scripts.obsidia_constitutional_jurisdiction_v1 import prepare_charter_compatibility_candidate
            charter_compatibility = prepare_charter_compatibility_candidate(**compatibility_request)
            if charter_compatibility.get("schema") != "OBSIDIA_CHARTER_COMPATIBILITY_CANDIDATE_V1":
                return sanitize_outbound_response({
                    "status": "HOLD", "reason": charter_compatibility.get("reason", "CHARTER_COMPATIBILITY_HOLD"),
                    "state": STATE_HOSTILE_INPUT, "authority": "NONE",
                    "decision_authority": DECISION_AUTHORITY, "native_memory_written": False,
                    "promoted": False,
                })
        serious_harm_response = {"status": "NOT_REQUESTED", "candidate_only": True,
                                 "external_report_sent": False}
        serious_request = raw_payload.get("serious_harm_response_candidate")
        if serious_request is not None:
            expected_serious_fields = {
                "event_ref", "jurisdiction_ref", "evidence_refs", "victim_protection_ref",
                "lawful_preservation_basis_ref", "competent_reporting_route_ref",
            }
            if type(serious_request) is not dict or set(serious_request) != expected_serious_fields:
                return sanitize_outbound_response({
                    "status": "HOLD", "reason": "SERIOUS_HARM_RESPONSE_SCHEMA_INVALID",
                    "state": STATE_HOSTILE_INPUT, "authority": "NONE",
                    "decision_authority": DECISION_AUTHORITY, "native_memory_written": False,
                    "promoted": False,
                })
            from scripts.obsidia_constitutional_jurisdiction_v1 import prepare_serious_harm_response_candidate
            serious_harm_response = prepare_serious_harm_response_candidate(**serious_request)
            if serious_harm_response.get("schema") != "OBSIDIA_SERIOUS_HARM_RESPONSE_CANDIDATE_V1":
                return sanitize_outbound_response({
                    "status": "HOLD", "reason": serious_harm_response.get("reason", "SERIOUS_HARM_RESPONSE_HOLD"),
                    "state": STATE_HOSTILE_INPUT, "authority": "NONE",
                    "decision_authority": DECISION_AUTHORITY, "native_memory_written": False,
                    "promoted": False,
                })
        article5_review = {"status": "NOT_REQUESTED", "candidate_only": True,
                           "prohibition_breach_determined": False, "hold_opened": False}
        article5_request = raw_payload.get("article5_prohibition_review")
        if article5_request is not None:
            expected_article5_fields = {"assessment_ref", "prohibition_id", "subject_ref",
                                        "jurisdiction_ref", "dimensions", "applicable_policy_refs"}
            if type(article5_request) is not dict or set(article5_request) != expected_article5_fields:
                return sanitize_outbound_response({
                    "status": "HOLD", "reason": "ARTICLE5_REVIEW_SCHEMA_INVALID",
                    "state": STATE_HOSTILE_INPUT, "authority": "NONE",
                    "decision_authority": DECISION_AUTHORITY, "native_memory_written": False,
                    "promoted": False,
                })
            from scripts.obsidia_constitutional_jurisdiction_v1 import prepare_article5_prohibition_review_candidate
            article5_review = prepare_article5_prohibition_review_candidate(**article5_request)
            if article5_review.get("schema") != "OBSIDIA_ARTICLE5_PROHIBITION_REVIEW_CANDIDATE_V1":
                return sanitize_outbound_response({
                    "status": "HOLD", "reason": article5_review.get("reason", "ARTICLE5_REVIEW_HOLD"),
                    "state": STATE_HOSTILE_INPUT, "authority": "NONE",
                    "decision_authority": DECISION_AUTHORITY, "native_memory_written": False,
                    "promoted": False,
                })
        article19_vector = {"status": "NOT_REQUESTED", "candidate_only": True,
                           "dimensions_aggregated": False, "confers_authority_or_derogation": False}
        article19_request = raw_payload.get("article19_dimension_vector")
        if article19_request is not None:
            if type(article19_request) is not dict or set(article19_request) != {"vector_ref", "indicators", "interaction_refs"}:
                return sanitize_outbound_response({
                    "status": "HOLD", "reason": "ARTICLE19_VECTOR_SCHEMA_INVALID",
                    "state": STATE_HOSTILE_INPUT, "authority": "NONE",
                    "decision_authority": DECISION_AUTHORITY, "native_memory_written": False,
                    "promoted": False,
                })
            from scripts.obsidia_constitutional_jurisdiction_v1 import prepare_article19_dimension_vector_candidate
            article19_vector = prepare_article19_dimension_vector_candidate(**article19_request)
            if article19_vector.get("schema") != "OBSIDIA_ARTICLE19_DIMENSION_VECTOR_CANDIDATE_V1":
                return sanitize_outbound_response({
                    "status": "HOLD", "reason": article19_vector.get("reason", "ARTICLE19_VECTOR_HOLD"),
                    "state": STATE_HOSTILE_INPUT, "authority": "NONE",
                    "decision_authority": DECISION_AUTHORITY, "native_memory_written": False,
                    "promoted": False,
                })
        article44_economic_right = {"status": "NOT_REQUESTED", "candidate_only": True,
                                    "authority_created": False, "usable_as_c655_or_c875_authority": False}
        article44_request = raw_payload.get("article44_economic_right")
        if article44_request is not None:
            expected_article44_fields = {"record_ref", "interest_kind", "beneficiary_ref",
                                         "jurisdiction_ref", "source_refs", "policy_ref",
                                         "authority_effect_requested", "exemption_purchase_requested"}
            if type(article44_request) is not dict or set(article44_request) != expected_article44_fields:
                return sanitize_outbound_response({
                    "status": "HOLD", "reason": "ARTICLE44_ECONOMIC_RECORD_SCHEMA_INVALID",
                    "state": STATE_HOSTILE_INPUT, "authority": "NONE",
                    "decision_authority": DECISION_AUTHORITY, "native_memory_written": False,
                    "promoted": False,
                })
            from scripts.obsidia_constitutional_jurisdiction_v1 import prepare_article44_economic_right_candidate
            article44_economic_right = prepare_article44_economic_right_candidate(**article44_request)
            if article44_economic_right.get("schema") != "OBSIDIA_ARTICLE44_ECONOMIC_RIGHT_CANDIDATE_V1":
                return sanitize_outbound_response({
                    "status": "HOLD", "reason": article44_economic_right.get("reason", "ARTICLE44_ECONOMIC_RECORD_HOLD"),
                    "state": STATE_HOSTILE_INPUT, "authority": "NONE",
                    "decision_authority": DECISION_AUTHORITY, "native_memory_written": False,
                    "promoted": False,
                })
        enhanced_traceability = {"status": "NOT_REQUESTED", "candidate_only": True,
                                 "traceability_enabled": False}
        traceability_request = raw_payload.get("enhanced_traceability_candidate")
        if traceability_request is not None:
            expected_traceability_fields = {
                "operation_ref", "jurisdiction_ref", "justification_ref", "scope_refs",
                "proportionality_evidence_refs", "reassessment_ref", "identity_disclosure_basis_ref",
            }
            if type(traceability_request) is not dict or set(traceability_request) != expected_traceability_fields:
                return sanitize_outbound_response({
                    "status": "HOLD", "reason": "ENHANCED_TRACEABILITY_SCHEMA_INVALID",
                    "state": STATE_HOSTILE_INPUT, "authority": "NONE",
                    "decision_authority": DECISION_AUTHORITY, "native_memory_written": False,
                    "promoted": False,
                })
            from scripts.obsidia_constitutional_jurisdiction_v1 import prepare_enhanced_traceability_candidate
            enhanced_traceability = prepare_enhanced_traceability_candidate(**traceability_request)
            if enhanced_traceability.get("schema") != "OBSIDIA_ENHANCED_TRACEABILITY_CANDIDATE_V1":
                return sanitize_outbound_response({
                    "status": "HOLD", "reason": enhanced_traceability.get("reason", "ENHANCED_TRACEABILITY_HOLD"),
                    "state": STATE_HOSTILE_INPUT, "authority": "NONE",
                    "decision_authority": DECISION_AUTHORITY, "native_memory_written": False,
                    "promoted": False,
                })
        action_effect_candidate = {"status": "NOT_REQUESTED", "candidate_only": True,
                                   "execution_authorized": False}
        action_effect_request = raw_payload.get("action_effect_candidate")
        if action_effect_request is not None:
            expected_action_effect_fields = {
                "actor_ref", "action_ref", "declared_intent_ref", "direct_effect_refs",
                "indirect_effect_refs", "evidence_refs", "necessity_state", "proportionality_state",
            }
            if type(action_effect_request) is not dict or set(action_effect_request) != expected_action_effect_fields:
                return sanitize_outbound_response({
                    "status": "HOLD", "reason": "ACTION_EFFECT_CANDIDATE_SCHEMA_INVALID",
                    "state": STATE_HOSTILE_INPUT, "authority": "NONE",
                    "decision_authority": DECISION_AUTHORITY, "native_memory_written": False,
                    "promoted": False,
                })
            from scripts.obsidia_constitutional_jurisdiction_v1 import (
                build_action_effect_record, verify_action_effect_record,
            )
            action_effect_candidate = build_action_effect_record(**action_effect_request)
            if action_effect_candidate.get("schema") != "OBSIDIA_ACTION_EFFECT_DIMENSIONS_CANDIDATE_V1":
                return sanitize_outbound_response({
                    "status": "HOLD", "reason": action_effect_candidate.get("reason", "ACTION_EFFECT_CANDIDATE_HOLD"),
                    "state": STATE_HOSTILE_INPUT, "authority": "NONE",
                    "decision_authority": DECISION_AUTHORITY, "native_memory_written": False,
                    "promoted": False,
                })
            action_effect_integrity = verify_action_effect_record(action_effect_candidate)
            if action_effect_integrity.get("status") != "ACTION_EFFECT_RECORD_INTEGRITY_VERIFIED":
                return sanitize_outbound_response({
                    "status": "HOLD", "reason": action_effect_integrity.get("reason", "ACTION_EFFECT_RECORD_INTEGRITY_FAILURE"),
                    "state": STATE_HOSTILE_INPUT, "authority": "NONE",
                    "decision_authority": DECISION_AUTHORITY, "native_memory_written": False,
                    "promoted": False,
                })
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
            "source_class": "UNTRUSTED_EXTERNAL",
            "content_sha256": content_hash,
            "observed_at_ns": time.time_ns(),
            "forbidden_signals": forbidden_hits,
            "untrusted": True,
            "constitutional_context_sha256": context_binding["context_sha256"],
            "representation_classification": representation,
            "referent_boundary": referent_boundary,
        }
        constat = {
            "state": STATE_CONSTAT,
            "provenance_hash": _canonical_sha256(observation),
            "classification": "HOSTILE_OR_ANOMALOUS" if forbidden_hits else "UNTRUSTED_EXTERNAL_OBSERVED",
            "executable_authority": "NONE",
            "advisory_only": True,
            "constitutional_context": context_binding,
            "representation_classification": representation,
            "referent_boundary": referent_boundary,
            "error_correction_candidate": correction_record,
            "contextual_review_candidate": contextual_review,
            "charter_acceptance_candidate": charter_acceptance,
            "individual_rights_request_candidate": individual_rights_request,
            "charter_compatibility_candidate": charter_compatibility,
            "serious_harm_response_candidate": serious_harm_response,
            "enhanced_traceability_candidate": enhanced_traceability,
            "action_effect_candidate": action_effect_candidate,
            "article5_prohibition_review_candidate": article5_review,
            "article19_dimension_vector_candidate": article19_vector,
            "article44_economic_right_candidate": article44_economic_right,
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
            "constitutional_context": context_binding,
            "representation_classification": representation,
            "referent_boundary": referent_boundary,
            "error_correction_candidate": correction_record,
            "contextual_review_candidate": contextual_review,
            "charter_acceptance_candidate": charter_acceptance,
            "individual_rights_request_candidate": individual_rights_request,
            "charter_compatibility_candidate": charter_compatibility,
            "serious_harm_response_candidate": serious_harm_response,
            "enhanced_traceability_candidate": enhanced_traceability,
            "action_effect_candidate": action_effect_candidate,
            "article5_prohibition_review_candidate": article5_review,
            "article19_dimension_vector_candidate": article19_vector,
            "article44_economic_right_candidate": article44_economic_right,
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
            "constitutional_context": context_binding,
            "representation_classification": representation,
            "referent_boundary": referent_boundary,
            "error_correction_candidate": correction_record,
            "contextual_review_candidate": contextual_review,
            "charter_acceptance_candidate": charter_acceptance,
            "individual_rights_request_candidate": individual_rights_request,
            "charter_compatibility_candidate": charter_compatibility,
            "serious_harm_response_candidate": serious_harm_response,
            "enhanced_traceability_candidate": enhanced_traceability,
            "action_effect_candidate": action_effect_candidate,
            "article5_prohibition_review_candidate": article5_review,
            "article19_dimension_vector_candidate": article19_vector,
            "article44_economic_right_candidate": article44_economic_right,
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
