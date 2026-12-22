"""S21 source-scope recognition candidate; never activates or authorizes integration."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
from typing import Any


def canonical_sha256(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True,
                     separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def verify_source_scope(scope: dict[str, Any], root: Path) -> dict[str, Any]:
    """Recheck pinned local bytes. A match proves current integrity only."""
    if type(scope) is not dict or scope.get("schema") != "P1_SOURCE_SCOPE_V1":
        return {"status": "HOLD", "reason": "SOURCE_SCOPE_SCHEMA_INVALID"}
    results = []
    for item in scope.get("files", []):
        rel = item.get("path") if isinstance(item, dict) else None
        expected = item.get("sha256") if isinstance(item, dict) else None
        if not isinstance(rel, str) or not isinstance(expected, str) or len(expected) != 64:
            return {"status": "HOLD", "reason": "SOURCE_SCOPE_ENTRY_INVALID"}
        path = (root / rel).resolve()
        try:
            path.relative_to(root.resolve())
        except ValueError:
            return {"status": "HOLD", "reason": "SOURCE_SCOPE_PATH_ESCAPES_ROOT"}
        if not path.is_file():
            results.append({"path": rel, "status": "MISSING", "expected_sha256": expected})
            continue
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        results.append({"path": rel, "status": "MATCH" if actual == expected else "MISMATCH",
                        "expected_sha256": expected, "actual_sha256": actual})
    integrity = bool(results) and all(row["status"] == "MATCH" for row in results)
    return {
        "status": "CURRENT_INTEGRITY_MATCH" if integrity else "HOLD",
        "files_checked": len(results), "files_matching": sum(r["status"] == "MATCH" for r in results),
        "results": results,
        "historical_authenticity": "NOT_ESTABLISHED",
        "functional_demonstration": "REFERENCED_EVIDENCE_ONLY",
        "constituent_source_recognition": "NOT_ESTABLISHED",
        "integration_authorized": False,
        "sources_activated": False,
    }


def assess_existing_source_recognition_path(scope: dict[str, Any], root: Path) -> dict[str, Any]:
    """Separate construction-scope admissibility from actor proof and execution.

    Articles 31, 33, 35 and 36 and the existing D1/D2 arbitration support a
    current, non-executing technical-source reference as a construction act.
    They do not authenticate the actor, the archive's Git history, or any
    future execution. Those are resolved on their own existing evidence paths.
    """
    integrity = verify_source_scope(scope, root)
    base = {
        "schema": "P1_SOURCE_RECOGNITION_ASSESSMENT_V1",
        "scope_sha256": canonical_sha256(scope),
        "scope_integrity": integrity.get("status"),
        "construction_reference_rule_basis": {
            "articles": [31, 33, 35, 36],
            "founder_decisions": ["D1", "D2"],
            "scope": "CURRENT_NON_EXECUTING_TECHNICAL_SOURCE_REFERENCE",
            "constitution_ratified": False,
        },
        "construction_scope_status": ("IN_SCOPE_NON_EXECUTING_CONSTRUCTION_REFERENCE"
                                       if integrity.get("status") == "CURRENT_INTEGRITY_MATCH"
                                       else "HOLD_SCOPE_INTEGRITY"),
        "founder_recognition_status": "PENDING_EXACT_SCOPE_RECOGNITION_ATTESTATION",
        "architect_or_maintainer_recognition_status": "PENDING_CURRENT_ARTICLE_33_MANDATE_PROOF",
        "historical_git_provenance": "NOT_ESTABLISHED",
        "integration_authorized": False,
        "execution_admissibility": "KX108_ONLY",
        "sources_activated": False,
        "G4Q_CIVIL_ADMISSION": "HOLD",
        "FREEZE": "HOLD",
        "RELEASE": "HOLD",
        "authorizing": False,
    }
    if integrity.get("status") != "CURRENT_INTEGRITY_MATCH":
        return {**base, "status": "HOLD_SCOPE_INTEGRITY", "authority_qualification": "NOT_EVALUATED",
                "blockers": [integrity.get("status", "SOURCE_SCOPE_NOT_VERIFIED")]}

    runtime_module = root / "assembly" / "g1_g2_runtime_v1" / "scripts" / "obsidia_p1_genesis_g4q_v1.py"
    try:
        spec = importlib.util.spec_from_file_location("p1_source_recognition_genesis_g4q", runtime_module)
        if spec is None or spec.loader is None:
            raise ImportError("GENESIS_G4Q_MODULE_UNAVAILABLE")
        genesis_g4q = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(genesis_g4q)
        genesis_status = genesis_g4q.native_convergence_status()
        g4p = genesis_g4q.inspect_g4p_evidence()
        g4q_signed = json.loads((root / "P1_CONSOLIDATION" / "03_AUTORITES" /
                                 "G4Q_CONSTITUENT_ROOT_SIGNED_POLICY_CANDIDATE.json").read_text(encoding="utf-8"))
        g4q_config = json.loads((root / "P1_CONSOLIDATION" / "03_AUTORITES" /
                                 "CONFIGURATION_CONFIANCE_G4Q_C132_CANDIDATE.json").read_text(encoding="utf-8"))
        # Consume the native pinned-root verifier. The unpinned candidate
        # verifier only checks signature validity and necessarily reports
        # root_recognized=False. The issuer candidate scaffold is not the
        # source of the native constituent-root pin.
        policy_review = genesis_g4q.verify_pinned_constituent_policy(g4q_signed.get("policy"))
        config_review = genesis_g4q.validate_g4q_trust_policy_configuration(g4q_config.get("g4q"))
    except Exception as exc:
        return {**base, "status": "HOLD_NATIVE_AUTHORITY_EVIDENCE_UNAVAILABLE",
                "authority_qualification": "NOT_ESTABLISHED",
                "blockers": [f"GENESIS_G4P_G4Q_REVIEW_UNAVAILABLE:{type(exc).__name__}"]}

    blockers: list[str] = []
    # Civil identity and current identity-key binding remain separate G4P/G4Q
    # holds. They are not confused with the pinned constituent-root policy
    # used to authenticate this non-executing source-reference act.
    if policy_review.get("cryptographic_signature_valid") is not True:
        blockers.append("G4Q_CONSTITUENT_POLICY_SIGNATURE_NOT_VALID")
    if policy_review.get("root_recognized") is not True:
        blockers.append("G4Q_NATIVE_PINNED_ROOT_POLICY_VERIFICATION_FAILED")
    policy_body = g4q_signed.get("policy")
    if (not isinstance(policy_body, dict)
            or policy_body.get("schema") != "OBSIDIA_G4Q_BOOTSTRAP_POLICY_V1"
            or policy_body.get("policy_id") != "G4Q-CONSTITUENT-ROOT-POLICY-INITIAL"
            or policy_body.get("status") != "CONSTITUENTLY_RECOGNIZED"
            or policy_body.get("founder_decision_ids") != [f"D{i}" for i in range(1, 9)]
            or policy_body.get("sovereign_activation") is not False):
        blockers.append("G4Q_PINNED_POLICY_SCOPE_OR_D1_D8_BINDING_MISMATCH")
    return {
        **base,
        "status": "HOLD_G4Q_PINNED_POLICY" if blockers else "PENDING_EXPLICIT_SCOPE_RECOGNITION",
        "authority_qualification": ("PINNED_CONSTITUENT_POLICY_NOT_VERIFIED" if blockers
                                    else "CONSTITUENT_ROOT_PINNED_AND_D1_D8_POLICY_AUTHENTICATED"),
        "blockers": blockers,
        "recognition_recorded": False,
        "native_evidence": {
            "native_module": {
                "origin": str(runtime_module.resolve()),
                "sha256": hashlib.sha256(runtime_module.read_bytes()).hexdigest(),
                "pinned_root_sha256": genesis_g4q.PINNED_G4Q_CONSTITUENT_ROOT_SHA256,
            },
            "signed_policy_artifact": {
                "path": str(root / "P1_CONSOLIDATION" / "03_AUTORITES" /
                             "G4Q_CONSTITUENT_ROOT_SIGNED_POLICY_CANDIDATE.json"),
                "sha256": hashlib.sha256((root / "P1_CONSOLIDATION" / "03_AUTORITES" /
                                          "G4Q_CONSTITUENT_ROOT_SIGNED_POLICY_CANDIDATE.json").read_bytes()).hexdigest(),
                "imported_status_label": g4q_signed.get("status"),
                "policy_id": policy_body.get("policy_id") if isinstance(policy_body, dict) else None,
            },
            "genesis_g4q_convergence": {
                "readiness": genesis_status.get("readiness"),
                "c655_status": genesis_status.get("c655", {}).get("status"),
                "c675_status": genesis_status.get("c675", {}).get("status"),
                "c875_status": genesis_status.get("c875", {}).get("status"),
                "kx108": genesis_status.get("consumers", {}).get("kx108"),
                "sovereign_activation": genesis_status.get("sovereign_activation"),
                "authorizing": genesis_status.get("authorizing"),
            },
            "g4p": {key: g4p.get(key) for key in (
                "status", "cryptographic_validity", "fresh_possession", "identity_key_binding",
                "revocation_state", "trust_anchor_registered", "authorizing")},
            "g4q_policy": {key: policy_review.get(key) for key in (
                "status", "cryptographic_signature_valid", "root_recognized", "authorizing",
                "sovereign_activation", "root_sha256", "policy_sha256")},
            "native_pin_consumed": bool(policy_review.get("root_recognized") is True
                and policy_review.get("root_sha256") == genesis_g4q.PINNED_G4Q_CONSTITUENT_ROOT_SHA256),
            "g4q_configuration": {
                **{key: config_review.get(key) for key in (
                    "status", "root_recognized", "issuer_recognized", "authorizing")},
                "native_pin_configured_in_scaffold": g4q_config.get("g4q", {}).get("native_root_pin_configured"),
                "used_as_native_pin_source": False,
                "G4Q_CIVIL_ADMISSION": "HOLD"},
        },
    }


def prepare_recognition_request(scope: dict[str, Any], *, competent_authority_ref: str | None = None) -> dict[str, Any]:
    """Prepare a hash-bound, non-executing request under existing construction powers."""
    digest = canonical_sha256(scope)
    return {
        "schema": "P1_SOURCE_RECOGNITION_REQUEST_V1",
        "status": "PENDING_EXPLICIT_SCOPE_RECOGNITION",
        "scope_sha256": digest,
        "competent_authority_ref": competent_authority_ref.strip() if isinstance(competent_authority_ref, str) and competent_authority_ref.strip() else None,
        "requested_effect": "CURRENT_NON_EXECUTING_TECHNICAL_SOURCE_REFERENCE_FOR_CONSTRUCTION_ONLY",
        "construction_reference_rule_basis": {
            "articles": [31, 33, 35, 36],
            "founder_decisions": ["D1", "D2"],
            "authority_role": "FOUNDER_INITIAL_CONSTRUCTION_POWER_OR_CURRENTLY_MANDATED_ARCHITECT",
            "authentication_ref": "G4Q-CONSTITUENT-ROOT-POLICY-INITIAL",
        },
        "historical_git_provenance": "NOT_ASSERTED_OR_CREATED",
        "execution_admissibility": "KX108_ONLY",
        "historical_git_provenance_created": False,
        "integration_authorized": False,
        "activation_authorized": False,
        "required_human_attestation": {
            "scope_sha256": digest,
            "authority_competence_basis_ref": "ARTICLES_31_33_35_36_D1_D2",
            "recognition_decision": "RECOGNIZE_OR_REFUSE",
            "effective_utc": "REQUIRED",
        },
    }


def _verify_genesis_recognition_evidence(*, evidence_dir: Path, root: Path,
                                         expected_receipt_sha256: str,
                                         scope_sha256: str,
                                         authority_assessment: dict[str, Any]) -> dict[str, Any]:
    """Cryptographically recheck an already-consumed Genesis signature receipt.

    This deliberately calls the existing native verifier in read-only replay
    mode. It neither consumes the nonce again nor trusts receipt booleans.
    """
    names = {
        "declaration": "source_recognition_declaration.json",
        "dossier": "source_recognition_signature_dossier.json",
        "response": "source_recognition_signature_response.json",
        "package": "source_recognition_signed_package.json",
        "replay_ledger": "source_recognition_nonce_ledger.sqlite",
        "receipt": "source_recognition_verification_receipt.json",
    }
    hashes: dict[str, dict[str, Any]] = {}
    paths = {key: (evidence_dir / name).resolve() for key, name in names.items()}
    try:
        base = evidence_dir.resolve()
        for key, path in paths.items():
            path.relative_to(base)
            if not path.is_file():
                raise FileNotFoundError(names[key])
            data = path.read_bytes()
            hashes[key] = {"path": names[key], "size_bytes": len(data),
                            "sha256": hashlib.sha256(data).hexdigest()}
        declaration = json.loads(paths["declaration"].read_text(encoding="utf-8"))
        dossier = json.loads(paths["dossier"].read_text(encoding="utf-8"))
        response = json.loads(paths["response"].read_text(encoding="utf-8"))
        package = json.loads(paths["package"].read_text(encoding="utf-8"))
        receipt = json.loads(paths["receipt"].read_text(encoding="utf-8"))
    except Exception as exc:
        return {"status": "HOLD", "reason": "GENESIS_RECOGNITION_ARTIFACT_UNAVAILABLE_OR_INVALID",
                "detail": type(exc).__name__, "artifact_hashes": hashes}

    # Bind the six files together; no package or receipt status flag is trusted.
    if (package.get("schema") != "OBSIDIA_FOUNDER_CONSTITUENT_SIGNATURE_PACKAGE_V1"
            or canonical_sha256(package.get("dossier")) != canonical_sha256(dossier)
            or canonical_sha256(package.get("response")) != canonical_sha256(response)):
        return {"status": "HOLD", "reason": "GENESIS_PACKAGE_COMPONENT_MISMATCH",
                "artifact_hashes": hashes}
    if (receipt.get("schema") != "OBSIDIA_FOUNDER_CONSTITUENT_SIGNATURE_VERIFICATION_RECEIPT_V1"
            or receipt.get("receipt_sha256") != expected_receipt_sha256):
        return {"status": "HOLD", "reason": "GENESIS_RECEIPT_REFERENCE_MISMATCH",
                "artifact_hashes": hashes}
    receipt_body = dict(receipt)
    receipt_body.pop("receipt_sha256", None)
    if canonical_sha256(receipt_body) != receipt.get("receipt_sha256"):
        return {"status": "HOLD", "reason": "GENESIS_RECEIPT_CANONICAL_HASH_INVALID",
                "artifact_hashes": hashes}

    content = declaration.get("declaration") if type(declaration) is dict else None
    payload = dossier.get("signed_payload") if type(dossier) is dict else None
    native = authority_assessment.get("native_evidence", {})
    native_policy = native.get("g4q_policy", {})
    native_pin = native.get("native_module", {}).get("pinned_root_sha256")
    expected_scope = (
        f"P1_SOURCE_RECOGNITION:S19_S20:SOURCE_SCOPE_SHA256={scope_sha256};"
        "DECISION=RECOGNIZE;"
        "EFFECT=CURRENT_NON_EXECUTING_TECHNICAL_SOURCE_REFERENCE_FOR_CONSTRUCTION_ONLY;"
        "BASIS=ARTICLES_31_33_35_36_D1_D2;EXECUTION=KX108_ONLY"
    )
    expected_source_ref = (
        "P1_S21:SOURCE_SCOPE_S19_S20_CANDIDATE.json#canonical_sha256=" + scope_sha256
    )
    if (type(content) is not dict or type(payload) is not dict
            or content.get("declared_identity_id") != "FOUNDER-ETIENNE"
            or content.get("constituent_scope") != expected_scope
            or declaration.get("provenance", {}).get("source_ref") != expected_source_ref
            or content.get("contract_version") != "FOUNDER_CONSTITUENT_DECLARATION_V1"
            or content.get("g4p_public_key_id") != native_pin
            or payload.get("constituent_scope") != expected_scope
            or payload.get("certificate_der_sha256") != native_pin
            or native.get("native_pin_consumed") is not True
            or native_policy.get("root_recognized") is not True
            or native_policy.get("root_sha256") != native_pin
            or authority_assessment.get("scope_sha256") != scope_sha256):
        return {"status": "HOLD", "reason": "GENESIS_SCOPE_OR_PIN_BINDING_MISMATCH",
                "artifact_hashes": hashes}

    constitution_path = (root / "P1_CONSOLIDATION" / "01_CONSTITUTION" /
                         "SOURCES_REFERENCE_V03" / "OBSIDIA_01_Constitution_P1_V0.3.docx").resolve()
    expected_constitution_ref = (
        f"{constitution_path}:SHA256:{hashlib.sha256(constitution_path.read_bytes()).hexdigest()}"
    )
    if (content.get("constitution_ref") != expected_constitution_ref
            or payload.get("constitution_ref") != expected_constitution_ref
            or payload.get("issued_at_utc") is None):
        return {"status": "HOLD", "reason": "GENESIS_CONSTITUTION_OR_EFFECTIVE_TIME_MISMATCH",
                "artifact_hashes": hashes}

    signature_module_path = (root / "assembly" / "g1_g2_runtime_v1" / "scripts" /
                             "obsidia_founder_constituent_signature_v1.py")
    try:
        spec = importlib.util.spec_from_file_location("p1_genesis_signature_readonly", signature_module_path)
        if spec is None or spec.loader is None:
            raise ImportError("GENESIS_SIGNATURE_MODULE_UNAVAILABLE")
        signature_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(signature_module)
        # Re-read the exact response signature and consumed nonce row. The
        # native verifier checks RSA, canonical payloads, cert, declaration,
        # constitution digest, replay context and the pre-existing receipt.
        checked = signature_module.verify_constituent_signature(
            declaration=declaration,
            constitution_path=constitution_path,
            dossier=dossier,
            response=response,
            replay_db=paths["replay_ledger"],
            consume_nonce=False,
            expected_receipt=receipt,
        )
    except Exception as exc:
        return {"status": "HOLD", "reason": "GENESIS_NATIVE_REVERIFICATION_FAILED",
                "detail": type(exc).__name__, "artifact_hashes": hashes}

    if (checked.get("status") != "CONSTITUENT_SIGNATURE_CRYPTOGRAPHICALLY_VALID"
            or checked.get("cryptographic_signature_valid") is not True
            or checked.get("nonce_state") != "PREVIOUSLY_CONSUMED_EXACT_CONTEXT"
            or checked.get("certificate_der_sha256") != native_pin
            or checked.get("constituent_scope") != expected_scope
            or checked.get("declaration_payload_sha256") != receipt.get("declaration_payload_sha256")
            or checked.get("dossier_sha256") != receipt.get("dossier_sha256")
            or checked.get("response_sha256") != receipt.get("response_sha256")
            or checked.get("signature_sha256") != receipt.get("signature_sha256")):
        return {"status": "HOLD", "reason": "GENESIS_NATIVE_REVERIFICATION_BINDING_MISMATCH",
                "artifact_hashes": hashes, "native_check": checked}

    return {
        "status": "GENESIS_SIGNATURE_AND_EXISTING_RECEIPT_REVERIFIED",
        "receipt_sha256": expected_receipt_sha256,
        "scope_sha256": scope_sha256,
        "certificate_der_sha256": native_pin,
        "certificate_thumbprint_sha1": checked.get("certificate_thumbprint_sha1"),
        "declaration_payload_sha256": checked.get("declaration_payload_sha256"),
        "dossier_sha256": checked.get("dossier_sha256"),
        "response_sha256": checked.get("response_sha256"),
        "signature_sha256": checked.get("signature_sha256"),
        "effective_utc": payload.get("issued_at_utc"),
        "nonce_state": checked.get("nonce_state"),
        "artifact_hashes": hashes,
        "native_check": {key: checked.get(key) for key in (
            "status", "cryptographic_signature_valid", "nonce_state",
            "certificate_der_sha256", "certificate_thumbprint_sha1",
            "declaration_payload_sha256", "dossier_sha256", "response_sha256",
            "signature_sha256", "declaration_matches",
            "certificate_matches_declared_g4p_key_reference",
            "constitution_integrity_verified", "identity_civilly_verified",
            "identity_key_binding_verified", "constituent_authority_qualified",
            "authority_registered", "authority_activated", "execution_authorized",
            "authorizing", "decision_authority", "verified_at_utc",
        )},
    }


def validate_recognition_attestation(request: dict[str, Any], attestation: dict[str, Any],
                                     *, source_admissibility: str | None = None,
                                     root: Path | None = None,
                                     genesis_evidence_dir: Path | None = None,
                                     expected_receipt_sha256: str | None = None) -> dict[str, Any]:
    """Validate the existing rule-based scope and current authority gates separately.

    ``source_admissibility`` is retained for old callers but is deliberately
    not trusted: a caller-supplied string cannot qualify an authority.
    """
    if (type(request) is not dict or request.get("schema") != "P1_SOURCE_RECOGNITION_REQUEST_V1"
            or request.get("requested_effect") != "CURRENT_NON_EXECUTING_TECHNICAL_SOURCE_REFERENCE_FOR_CONSTRUCTION_ONLY"
            or not isinstance(request.get("scope_sha256"), str) or len(request["scope_sha256"]) != 64):
        return {"status": "HOLD", "reason": "SOURCE_RECOGNITION_REQUEST_INVALID",
                "integration_authorized": False, "historical_git_provenance_created": False,
                "execution_authorized": False, "decision_authority": "KX108_ONLY"}
    if root is None:
        return {"status": "HOLD", "reason": "CURRENT_SOURCE_SCOPE_ASSESSMENT_REQUIRED",
                "integration_authorized": False, "historical_git_provenance_created": False,
                "execution_authorized": False, "decision_authority": "KX108_ONLY"}
    try:
        scope_path = (root / "P1_CONSOLIDATION" / "12_S21_CONSTITUANT_CONVERGENCE" /
                      "SOURCE_SCOPE_S19_S20_CANDIDATE.json")
        scope = json.loads(scope_path.read_text(encoding="utf-8"))
    except Exception:
        return {"status": "HOLD", "reason": "PINNED_SOURCE_SCOPE_UNAVAILABLE",
                "integration_authorized": False, "historical_git_provenance_created": False,
                "execution_authorized": False, "decision_authority": "KX108_ONLY"}
    if canonical_sha256(scope) != request.get("scope_sha256"):
        return {"status": "HOLD", "reason": "SOURCE_SCOPE_REQUEST_DIGEST_MISMATCH",
                "integration_authorized": False, "historical_git_provenance_created": False,
                "execution_authorized": False, "decision_authority": "KX108_ONLY"}
    authority_assessment = assess_existing_source_recognition_path(scope, root)
    if authority_assessment.get("status") != "PENDING_EXPLICIT_SCOPE_RECOGNITION":
        return {"status": "HOLD", "reason": "CURRENT_AUTHORITY_QUALIFICATION_NOT_ESTABLISHED",
                "blockers": list(authority_assessment.get("blockers", [])),
                "integration_authorized": False, "historical_git_provenance_created": False,
                "execution_authorized": False, "decision_authority": "KX108_ONLY"}
    if (request.get("status") != "PENDING_EXPLICIT_SCOPE_RECOGNITION"
            or not isinstance(attestation, dict)
            or attestation.get("scope_sha256") != request.get("scope_sha256")
            or attestation.get("recognition_decision") != "RECOGNIZE"
            or not attestation.get("authority_competence_basis_ref")
            or not attestation.get("effective_utc")):
        return {"status": "HOLD", "reason": "RECOGNITION_ATTESTATION_INCOMPLETE_OR_MISMATCHED",
                "integration_authorized": False, "historical_git_provenance_created": False,
                "execution_authorized": False, "decision_authority": "KX108_ONLY"}
    if genesis_evidence_dir is None or expected_receipt_sha256 is None:
        return {
            "status": "RECOGNITION_ATTESTATION_COMPLETE_PENDING_NATIVE_AUTHENTICATION",
            "scope_sha256": request["scope_sha256"],
            "historical_git_provenance_created": False,
            "integration_authorized": False,
            "activation_authorized": False,
            "execution_authorized": False,
            "decision_authority": "KX108_ONLY",
        }
    if (attestation.get("authority_competence_basis_ref") != "ARTICLES_31_33_35_36_D1_D2"
            or attestation.get("effective_utc") is None):
        return {"status": "HOLD", "reason": "RECOGNITION_ATTESTATION_BASIS_OR_TIME_INVALID",
                "integration_authorized": False, "historical_git_provenance_created": False,
                "execution_authorized": False, "decision_authority": "KX108_ONLY"}
    signature_evidence = _verify_genesis_recognition_evidence(
        evidence_dir=Path(genesis_evidence_dir), root=root,
        expected_receipt_sha256=expected_receipt_sha256,
        scope_sha256=request["scope_sha256"], authority_assessment=authority_assessment)
    if signature_evidence.get("status") != "GENESIS_SIGNATURE_AND_EXISTING_RECEIPT_REVERIFIED":
        return {"status": "HOLD", "reason": signature_evidence.get("reason", "GENESIS_SIGNATURE_EVIDENCE_INVALID"),
                "genesis_signature_evidence": signature_evidence,
                "integration_authorized": False, "historical_git_provenance_created": False,
                "execution_authorized": False, "decision_authority": "KX108_ONLY"}
    if (attestation.get("effective_utc") != signature_evidence.get("effective_utc")
            or attestation.get("scope_sha256") != signature_evidence.get("scope_sha256")):
        return {"status": "HOLD", "reason": "ATTESTATION_NOT_BOUND_TO_GENESIS_SIGNATURE_TIME_OR_SCOPE",
                "genesis_signature_evidence": signature_evidence,
                "integration_authorized": False, "historical_git_provenance_created": False,
                "execution_authorized": False, "decision_authority": "KX108_ONLY"}
    return {
        "status": "TECHNICAL_SOURCE_RECOGNITION_AUTHENTICATED_FOR_NON_EXECUTING_CONSTRUCTION_REFERENCE",
        "scope_sha256": request["scope_sha256"],
        "scope_files": len(scope.get("files", [])),
        "scope_integrity": authority_assessment.get("scope_integrity"),
        "founder_recognition_status": "RECOGNIZED_BY_HOLDER_OF_PINNED_CONSTITUENT_KEY_FOR_CONSTRUCTION_REFERENCE",
        "authority_qualification": "CIVIL_IDENTITY_AND_IDENTITY_KEY_BINDING_NOT_ESTABLISHED",
        "genesis_signature_evidence": signature_evidence,
        "historical_git_provenance": "NOT_ESTABLISHED",
        "historical_git_provenance_created": False,
        "integration_authorized": False,
        "activation_authorized": False,
        "execution_authorized": False,
        "G4Q_CIVIL_ADMISSION": "HOLD",
        "FREEZE": "HOLD",
        "RELEASE": "HOLD",
        "decision_authority": "KX108_ONLY",
    }
