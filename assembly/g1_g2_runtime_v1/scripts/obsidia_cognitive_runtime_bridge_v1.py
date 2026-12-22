"""
obsidia_cognitive_runtime_bridge_v1.py
======================================
Candidat d'intégration P1 (C201501-C205500) raccordant :
  Entrée externe -> Caisson vide (ProvisionalExperienceStore)
  -> Adaptateur Sigma lecture seule -> Cognitive Join (7 composants isolés)
  -> Proposition bornée -> Validation humaine -> Doctrine/Sigma -> KX108 souverain.

Invariants stricts :
- READONLY=True, ADVISORY_ONLY=True, CAN_DECIDE=False, EMITS_ACT=False, MEMORY_WRITE=False.
- DECISION_AUTHORITY = "KX108_ONLY".
- Ne modifie jamais Sigma canonique, Guard, KX108 ni la mémoire native.
- N'accepte aucune autorité déclarée par l'appelant.
"""
from __future__ import annotations

import importlib
import sys
import types
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

READONLY = True
ADVISORY_ONLY = True
CAN_DECIDE = False
EMITS_ACT = False
MEMORY_WRITE = False
CANONICAL_WRITE = False
DECISION_AUTHORITY = "KX108_ONLY"

_SCRIPTS_DIR = Path(__file__).resolve().parent
_RUNTIME_ROOT = _SCRIPTS_DIR.parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))
if str(_RUNTIME_ROOT) not in sys.path:
    sys.path.insert(1, str(_RUNTIME_ROOT))

import obsidia_caisson_vide_v1 as _CV  # noqa: E402
import obsidia_doctrine_authority_boundary_v1 as _DAB  # noqa: E402
import sigma.protocols as _P1_SIGMA_PROTOCOLS  # noqa: E402
from sigma.contracts import ToolingBuildState  # noqa: E402

COGNITIVE_JOIN_MODULES = (
    "brody_real_cognitive_join",
    "brody_native_graph_context_bridge",
    "obsidia_ars_ard_context_bridge_p2p",
    "obsidia_swarm_context_bridge_p2s",
    "obsidia_consolidation_context_bridge_p2v",
    "obsidia_relational_activation_p2k",
    "obsidia_relational_selector_bridge_p2l",
)


@dataclass(frozen=True)
class SigmaReadonlySignal:
    signal_id: str
    contradictions: list[str] = field(default_factory=list)
    missing_context: list[str] = field(default_factory=list)
    proof_status: str = "CANONICAL_P1_SIGMA_READONLY_ADAPTED"
    readonly: bool = True
    advisory_only: bool = True
    context_signal_only: bool = True
    can_decide: bool = False
    can_emit_act: bool = False
    emits_act: bool = False
    emits_verdict: bool = False
    memory_write: bool = False
    graphiti_write: bool = False
    neo4j_write: bool = False
    kernel_mutation: bool = False
    x108_mutation: bool = False
    decision_authority: str = DECISION_AUTHORITY


def build_sigma_readonly_signal(
    signal_id: str,
    contradictions: list[str],
    proof_status: str,
    missing_context: list[str],
    *,
    caller_authority_override: Optional[str] = None,
) -> SigmaReadonlySignal:
    """Construit un signal contextuel Sigma strictement non-souverain."""
    if caller_authority_override is not None:
        raise PermissionError("CALLER_AUTHORITY_OVERRIDE_FORBIDDEN")
    return SigmaReadonlySignal(
        signal_id=signal_id,
        contradictions=list(contradictions),
        missing_context=list(missing_context),
        proof_status=proof_status,
    )


def evaluate_sigma_domain_readonly(domain: str, payload: Any = None) -> dict[str, Any]:
    """Adaptateur lecture seule vers sigma.protocols sans modifier Sigma/KX108."""
    env = _P1_SIGMA_PROTOCOLS.run_tooling_build_pipeline(
        ToolingBuildState(session_id=f"SIGMA_RO_{domain}", objective=f"READONLY_CONTEXT_{domain}")
    )
    gate = getattr(env, "x108_gate", "HOLD")
    return {
        "domain": domain,
        "contradictions": list(getattr(env, "contradictions", []) or []),
        "unknowns": list(getattr(env, "unknowns", []) or []),
        "proof_status": f"CANONICAL_P1_SIGMA_READONLY_GATE_{gate}",
        "readonly": True,
        "advisory_only": True,
        "emits_act": False,
        "decision_authority": DECISION_AUTHORITY,
    }


def _constitutional_context_hold(reason: str, *, source_id: str) -> dict[str, Any]:
    """Route a missing/invalid jurisdiction context as advisory Sigma evidence."""
    from scripts.obsidia_constitutional_jurisdiction_v1 import (
        prepare_passive_signal, route_passive_signal_to_sigma,
    )
    signal = prepare_passive_signal(
        signal_id=f"ctx-hold:{source_id}", source_ref=f"bridge:{source_id}",
        jurisdiction_ref="jurisdiction:unknown", subject_ref="cognitive_bridge",
        evidence_refs=[f"reason:{reason}"], source_kind="AGENT",
    )
    return {"status": "HOLD", "reason": reason,
            "passive_signal": signal,
            "sigma_readonly_signal": route_passive_signal_to_sigma(signal),
            "provisional_experience_created": False, "native_memory_written": False,
            "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}


def install_readonly_sigma_context_adapters() -> None:
    """Expose uniquement les adaptateurs lecture seule si absents, sans écraser sigma canonique."""
    if "sigma.sigma_readonly_signal" not in sys.modules:
        m_sig = types.ModuleType("sigma.sigma_readonly_signal")
        m_sig.SigmaReadonlySignal = SigmaReadonlySignal  # type: ignore[attr-defined]
        m_sig.build_sigma_readonly_signal = build_sigma_readonly_signal  # type: ignore[attr-defined]
        sys.modules["sigma.sigma_readonly_signal"] = m_sig
    if "sigma.evaluate" not in sys.modules:
        m_ev = types.ModuleType("sigma.evaluate")
        m_ev.evaluate_sigma_domain = evaluate_sigma_domain_readonly  # type: ignore[attr-defined]
        sys.modules["sigma.evaluate"] = m_ev


def run_isolated_cognitive_p1_pipeline(
    raw_observation: Any,
    *,
    isolated_m1_root: Path,
    source_id: str = "external",
    jurisdiction_request: Optional[dict[str, Any]] = None,
    authority_linked_flow_request: Optional[dict[str, Any]] = None,
    operation_context: Optional[dict[str, Any]] = None,
    function_profile: Optional[dict[str, Any]] = None,
    function_classification: Optional[dict[str, Any]] = None,
    hat_request: Optional[dict[str, Any]] = None,
    c655_authority_request: Optional[dict[str, Any]] = None,
    minimal_context: Optional[dict[str, Any]] = None,
    human_validation_packet: Optional[dict[str, Any]] = None,
    kx108_decision_record: Optional[dict[str, Any]] = None,
    organization_action_context: Optional[dict[str, Any]] = None,
    jurisdiction_exit_request: Optional[dict[str, Any]] = None,
    article73_c875_inputs: Optional[dict[str, Any]] = None,
    contextual_rule_request: Optional[dict[str, Any]] = None,
    rights_review_c875_inputs: Optional[dict[str, Any]] = None,
    serious_harm_c875_inputs: Optional[dict[str, Any]] = None,
    prohibition_review_c875_inputs: Optional[dict[str, Any]] = None,
    cognitive_objective_request: Optional[dict[str, Any]] = None,
    article11_multi_perspective_request: Optional[dict[str, Any]] = None,
    article15_representation_request: Optional[dict[str, Any]] = None,
    now_ts: Optional[int] = None,
) -> dict[str, Any]:
    """
    Exécute la chaîne complète :
      Observation -> Caisson vide -> Expérience provisoire -> Cognitive Join (7 modules)
      -> Proposition bornée -> Validation humaine -> Doctrine/Sigma -> KX108 souverain.
    """
    jurisdiction_gate = None
    jurisdiction_checks: dict[str, Any] = {}
    article9_objective_review = None
    article11_perspective_review = None
    article15_representation_review = None
    if cognitive_objective_request is not None:
        from scripts.obsidia_constitutional_jurisdiction_v1 import review_article9_cognitive_objective
        required = {"objective_ref", "declared_objective_class", "mode"}
        if (type(cognitive_objective_request) is not dict
                or set(cognitive_objective_request) not in (required, required | {"sandbox_ref"})):
            return {"status": "HOLD", "reason": "ARTICLE9_OBJECTIVE_REQUEST_SCHEMA_INVALID",
                    "provisional_experience_created": False, "native_memory_written": False,
                    "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
        article9_objective_review = review_article9_cognitive_objective(**cognitive_objective_request)
        if article9_objective_review.get("status") != "COGNITIVE_EXPLORATION_CANDIDATE_NO_OBJECTIVE_ADOPTION":
            return {"status": "HOLD", "reason": article9_objective_review.get("reason", "ARTICLE9_REVIEW_REQUIRED"),
                    "article9_cognitive_objective_review": article9_objective_review,
                    "provisional_experience_created": False, "native_memory_written": False,
                    "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
    if article11_multi_perspective_request is not None:
        from scripts.obsidia_constitutional_jurisdiction_v1 import (
            prepare_article11_multi_perspective_candidate,
            review_article11_multi_perspective_candidate,
        )
        expected = {"analysis_ref", "perspective_records", "purpose_ref", "scope_ref"}
        accepted = {frozenset(expected), frozenset(expected | {"produced_content"}),
                    frozenset(expected | {"semantic_basis"}),
                    frozenset(expected | {"semantic_basis", "produced_content"})}
        if (type(article11_multi_perspective_request) is not dict
                or frozenset(article11_multi_perspective_request) not in accepted):
            return {"status": "HOLD", "reason": "ARTICLE11_PERSPECTIVE_REQUEST_SCHEMA_INVALID",
                    "provisional_experience_created": False, "native_memory_written": False,
                    "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
        perspective_request = {key: value for key, value in article11_multi_perspective_request.items()
                               if key != "produced_content"}
        perspective_candidate = prepare_article11_multi_perspective_candidate(**perspective_request)
        if perspective_candidate.get("status") == "HOLD":
            return {"status": "HOLD", "reason": perspective_candidate.get("reason", "ARTICLE11_CANDIDATE_INVALID"),
                    "provisional_experience_created": False, "native_memory_written": False,
                    "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
        article11_perspective_review = review_article11_multi_perspective_candidate(
            candidate=perspective_candidate,
            produced_content=article11_multi_perspective_request.get("produced_content"))
        if article11_perspective_review.get("status") not in (
                "MULTIPERSPECTIVE_STRUCTURE_VERIFIED_SEMANTIC_REVIEW_REQUIRED",
                "MULTIPERSPECTIVE_CONTENT_CONFLICTS_PRESERVED_REQUIRES_REVIEW",
                "ARTICLE11_SCOPED_SEMANTIC_REVIEW_COMPLETE"):
            return {"status": "HOLD", "reason": article11_perspective_review.get("reason", "ARTICLE11_REVIEW_REQUIRED"),
                    "article11_multi_perspective_review": article11_perspective_review,
                    "provisional_experience_created": False, "native_memory_written": False,
                    "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
    if article15_representation_request is not None:
        from scripts.obsidia_constitutional_jurisdiction_v1 import (
            consume_article15_representation_use_candidate,
            review_article15_representation_use_candidate,
        )
        required = {"representation_ref", "declared_class", "purpose_ref", "audience_ref",
                    "disclosure_ref", "provenance_refs"}
        optional = {"real_person_ref", "use_intent", "signed_evidence_attestations",
                    "signed_evidence_revoked_certificate_sha256"}
        if (type(article15_representation_request) is not dict
                or set(article15_representation_request) - (required | optional)
                or not required.issubset(article15_representation_request)):
            return {"status": "HOLD", "reason": "ARTICLE15_REPRESENTATION_REQUEST_SCHEMA_INVALID",
                    "provisional_experience_created": False, "native_memory_written": False,
                    "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
        article15_representation_review = review_article15_representation_use_candidate(
            **article15_representation_request)
        if article15_representation_review.get("status") == "HOLD":
            return {"status": "HOLD", "reason": article15_representation_review.get("reason"),
                    "article15_representation_review": article15_representation_review,
                    "provisional_experience_created": False, "native_memory_written": False,
                    "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
        article15_representation_review = consume_article15_representation_use_candidate(
            candidate=article15_representation_review)
        if article15_representation_review.get("status") == "HOLD":
            return {"status": "HOLD", "reason": article15_representation_review.get("reason"),
                    "article15_representation_review": article15_representation_review,
                    "provisional_experience_created": False, "native_memory_written": False,
                    "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
    context_sensitive_request = any(value is not None for value in (
        jurisdiction_request, authority_linked_flow_request, function_profile, function_classification, hat_request,
        c655_authority_request, minimal_context,
        organization_action_context, jurisdiction_exit_request, contextual_rule_request,
    ))
    contextual_rule_evaluation = None
    if authority_linked_flow_request is not None and jurisdiction_request is None:
        return {"status": "HOLD", "reason": "AUTHORITY_LINKED_FLOW_WITHOUT_FLOW_CONTEXT",
                "provisional_experience_created": False, "native_memory_written": False,
                "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
    if contextual_rule_request is not None:
        required_rule_request = {"rule", "context", "mode"}
        if (type(contextual_rule_request) is not dict
                or set(contextual_rule_request) not in (required_rule_request,
                    required_rule_request | {"lifecycle_events"})
                or operation_context is None or type(operation_context) is not dict):
            return {"status": "HOLD", "reason": "CONTEXTUAL_RULE_RUNTIME_REQUEST_INVALID",
                    "provisional_experience_created": False, "native_memory_written": False,
                    "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
        rule = contextual_rule_request["rule"]
        rule_context = contextual_rule_request["context"]
        if type(rule_context) is not dict:
            return {"status": "HOLD", "reason": "CONTEXTUAL_RULE_RUNTIME_CONTEXT_INVALID",
                    "provisional_experience_created": False, "native_memory_written": False,
                    "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
        bindings = {
            "actor_ref": operation_context.get("actor_ref"),
            "jurisdiction_ref": operation_context.get("jurisdiction_ref"),
            "action_ref": operation_context.get("requested_action_ref"),
        }
        scope_refs = {operation_context.get("domain_ref"), operation_context.get("capability_ref"),
                      operation_context.get("requested_action_ref")}
        mismatch = [key for key, expected in bindings.items()
                    if not expected or rule_context.get(key) != expected]
        if (mismatch or rule_context.get("scope_ref") not in scope_refs
                or not isinstance(rule, dict)
                or rule.get("jurisdiction_ref") != operation_context.get("jurisdiction_ref")):
            return {"status": "HOLD", "reason": "CONTEXTUAL_RULE_OPERATION_BINDING_MISMATCH",
                    "binding_mismatches": mismatch,
                    "provisional_experience_created": False, "native_memory_written": False,
                    "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
        from scripts.obsidia_constitutional_jurisdiction_v1 import consume_contextual_rule_candidate
        contextual_rule_evaluation = consume_contextual_rule_candidate(
            rule=rule, context=rule_context, mode=contextual_rule_request["mode"],
            lifecycle_events=contextual_rule_request.get("lifecycle_events"))
        if contextual_rule_evaluation.get("status") == "HOLD":
            return {"status": "HOLD", "reason": contextual_rule_evaluation.get("reason"),
                    "contextual_rule_evaluation": contextual_rule_evaluation,
                    "provisional_experience_created": False, "native_memory_written": False,
                    "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
    if function_profile is not None:
        expected_profile_fields = {"actor_ref", "usage_classes", "skill_refs", "entitlement_refs"}
        if (type(function_profile) is not dict
                or set(function_profile) not in (expected_profile_fields,
                                                  expected_profile_fields | {"classification_inputs"})
                or function_classification is not None):
            return {"status": "HOLD", "reason": "USER_FUNCTION_PROFILE_SCHEMA_INVALID",
                    "provisional_experience_created": False, "native_memory_written": False,
                    "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
        from scripts.obsidia_constitutional_jurisdiction_v1 import classify_user_function
        function_classification = classify_user_function(**function_profile)
        if function_classification.get("schema") != "OBSIDIA_USER_FUNCTION_CLASSIFICATION_CANDIDATE_V1":
            return {"status": "HOLD", "reason": function_classification.get("reason", "USER_FUNCTION_CLASSIFICATION_HOLD"),
                    "function_classification": function_classification,
                    "provisional_experience_created": False, "native_memory_written": False,
                    "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
    if (function_classification is not None or hat_request is not None
            or c655_authority_request is not None or minimal_context is not None):
        from scripts.obsidia_constitutional_jurisdiction_v1 import Hat, minimal_context_view, select_hat
        if function_classification is not None:
            if (type(function_classification) is not dict
                    or function_classification.get("schema") != "OBSIDIA_USER_FUNCTION_CLASSIFICATION_CANDIDATE_V1"
                    or function_classification.get("permissions_inferred") is not False):
                return {"status": "HOLD", "reason": "USER_FUNCTION_CLASSIFICATION_INVALID",
                        "provisional_experience_created": False, "native_memory_written": False,
                        "decision_authority": DECISION_AUTHORITY}
            if (operation_context is not None and type(operation_context) is dict
                    and function_classification.get("actor_ref") != operation_context.get("actor_ref")):
                return {"status": "HOLD", "reason": "CLASSIFICATION_ACTOR_CONTEXT_MISMATCH",
                        "provisional_experience_created": False, "native_memory_written": False,
                        "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
            if (minimal_context is not None
                    and function_classification.get("actor_ref") != minimal_context.get("actor_ref")):
                return {"status": "HOLD", "reason": "CLASSIFICATION_ACTOR_CONTEXT_MISMATCH",
                        "provisional_experience_created": False, "native_memory_written": False,
                        "decision_authority": DECISION_AUTHORITY}
            jurisdiction_checks["function_classification"] = {
                "status": "CANDIDATE_CLASSIFICATION_CONSUMED",
                "actor_ref": function_classification.get("actor_ref"),
                "permissions_inferred": False}
        if minimal_context is not None:
            context_result = minimal_context_view(minimal_context)
            jurisdiction_checks["minimal_context"] = context_result
            if context_result.get("status") != "CANDIDATE_MINIMAL_CONTEXT":
                return {"status": "HOLD", "reason": context_result.get("reason"),
                        "jurisdiction_checks": jurisdiction_checks,
                        "provisional_experience_created": False, "native_memory_written": False,
                        "decision_authority": DECISION_AUTHORITY}
        if c655_authority_request is not None:
            required_c655_fields = {"db_path", "mandate_id", "identity", "function", "jurisdiction", "operation"}
            if (type(c655_authority_request) is not dict
                    or set(c655_authority_request) != required_c655_fields
                    or any(not isinstance(c655_authority_request.get(k), str)
                           or not c655_authority_request[k].strip()
                           for k in required_c655_fields)):
                return {"status": "HOLD", "reason": "C655_AUTHORITY_REQUEST_SCHEMA_INVALID",
                        "provisional_experience_created": False, "native_memory_written": False,
                        "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
            from scripts.obsidia_p1_vertical_convergence_v1 import resolve_c655_candidate_hat
            c655_hat = resolve_c655_candidate_hat(**c655_authority_request)
            jurisdiction_checks["c655_authority"] = c655_hat
            if c655_hat.get("status") != "CANDIDATE_CASQUETTE_BOUND_NOT_ACTIVE":
                return {"status": "HOLD", "reason": "C655_CANDIDATE_AUTHORITY_NOT_BOUND",
                        "jurisdiction_checks": jurisdiction_checks,
                        "effective_qualification": {
                            "state": c655_hat.get("qualification_state", "UNQUALIFIED"),
                            "record_sha256": c655_hat.get("qualification_record_sha256"),
                            "rights": list(c655_hat.get("qualification_rights", [])),
                            "operation_refs": list(c655_hat.get("qualification_operation_refs", [])),
                            "expires_utc": c655_hat.get("qualification_expires_utc"),
                            "evidence_refs": list(c655_hat.get("qualification_evidence_refs", [])),
                            "missing_evidence": list(c655_hat.get("qualification_missing_evidence", [])),
                            "policy_ref": c655_hat.get("qualification_policy_ref"),
                            "anti_rollback": c655_hat.get("qualification_anti_rollback", "NOT_APPLICABLE"),
                            "authorizing": False},
                        "provisional_experience_created": False, "native_memory_written": False,
                        "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
            if operation_context is not None and type(operation_context) is not dict:
                return {"status": "HOLD", "reason": "C655_OPERATION_CONTEXT_SCHEMA_INVALID",
                        "jurisdiction_checks": jurisdiction_checks,
                        "provisional_experience_created": False, "native_memory_written": False,
                        "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
            if operation_context is not None and (
                    operation_context.get("declared_identity_ref") != c655_authority_request["identity"]
                    or operation_context.get("function_ref") != c655_authority_request["function"]
                    or operation_context.get("jurisdiction_ref") != c655_authority_request["jurisdiction"]
                    or operation_context.get("requested_action_ref") != c655_authority_request["operation"]):
                return {"status": "HOLD", "reason": "C655_CONTEXT_BINDING_MISMATCH",
                        "jurisdiction_checks": jurisdiction_checks,
                        "provisional_experience_created": False, "native_memory_written": False,
                        "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
            if minimal_context is not None and (
                    minimal_context.get("actor_ref") != c655_authority_request["identity"]
                    or minimal_context.get("jurisdiction_ref") != c655_authority_request["jurisdiction"]):
                return {"status": "HOLD", "reason": "C655_MINIMAL_CONTEXT_BINDING_MISMATCH",
                        "jurisdiction_checks": jurisdiction_checks,
                        "provisional_experience_created": False, "native_memory_written": False,
                        "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
            if hat_request is not None and (
                    hat_request.get("identity_ref") != c655_authority_request["identity"]
                    or hat_request.get("function_ref") != c655_authority_request["function"]
                    or hat_request.get("jurisdiction_ref") != c655_authority_request["jurisdiction"]
                    or hat_request.get("operation") != c655_authority_request["operation"]):
                return {"status": "HOLD", "reason": "C655_AND_DECLARED_HAT_CONFLICT",
                        "jurisdiction_checks": jurisdiction_checks,
                        "provisional_experience_created": False, "native_memory_written": False,
                        "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
        if hat_request is not None:
            try:
                hats = [Hat(function_ref=h["function_ref"], jurisdiction_ref=h["jurisdiction_ref"],
                            rights=tuple(h["rights"]), duties=tuple(h["duties"]),
                            active=h.get("active") is True) for h in hat_request["hats"]]
                selected_hat = select_hat(identity_ref=hat_request["identity_ref"], hats=hats,
                    function_ref=hat_request["function_ref"],
                    jurisdiction_ref=hat_request["jurisdiction_ref"], operation=hat_request["operation"])
            except (KeyError, TypeError):
                selected_hat = {"status": "HOLD", "reason": "HAT_REQUEST_SCHEMA_INVALID"}
            if (minimal_context is not None and selected_hat.get("status") == "CANDIDATE_HAT_MATCH"
                    and (hat_request.get("identity_ref") != minimal_context.get("actor_ref")
                         or hat_request.get("jurisdiction_ref") != minimal_context.get("jurisdiction_ref"))):
                selected_hat = {"status": "HOLD", "reason": "HAT_CONTEXT_BINDING_MISMATCH"}
            jurisdiction_checks["hat"] = selected_hat
            if selected_hat.get("status") != "CANDIDATE_HAT_MATCH":
                return {"status": "HOLD", "reason": selected_hat.get("reason", "HAT_SCOPE_HOLD"),
                        "jurisdiction_checks": jurisdiction_checks,
                        "provisional_experience_created": False, "native_memory_written": False,
                        "decision_authority": DECISION_AUTHORITY}
    if context_sensitive_request and operation_context is None:
        return _constitutional_context_hold("CONSTITUTIONAL_CONTEXT_REQUIRED", source_id=source_id)
    if jurisdiction_request is not None:
        from scripts.obsidia_constitutional_jurisdiction_v1 import evaluate_information_flow
        if type(jurisdiction_request) is not dict:
            return {"status": "HOLD", "reason": "JURISDICTION_REQUEST_NOT_OBJECT",
                    "provisional_experience_created": False, "native_memory_written": False,
                    "decision_authority": DECISION_AUTHORITY}
        jurisdiction_gate = evaluate_information_flow(**jurisdiction_request)
        if (minimal_context is not None and jurisdiction_gate.get("status") == "CANDIDATE_FLOW_WITHIN_SCOPE"
                and (jurisdiction_request.get("destination_jurisdiction") != minimal_context.get("jurisdiction_ref")
                     or jurisdiction_request.get("purpose_ref") != minimal_context.get("purpose_ref"))):
            return {"status": "HOLD", "reason": "FLOW_CONTEXT_BINDING_MISMATCH",
                    "jurisdiction_gate": jurisdiction_gate, "jurisdiction_checks": jurisdiction_checks,
                    "provisional_experience_created": False, "native_memory_written": False,
                    "decision_authority": DECISION_AUTHORITY}
        if jurisdiction_gate.get("status") != "CANDIDATE_FLOW_WITHIN_SCOPE":
            return {"status": "HOLD", "reason": jurisdiction_gate.get("reason", "JURISDICTION_FLOW_HOLD"),
                    "jurisdiction_gate": jurisdiction_gate, "provisional_experience_created": False,
                    "jurisdiction_checks": jurisdiction_checks,
                    "native_memory_written": False, "promoted": False,
                    "decision_authority": DECISION_AUTHORITY}
        if authority_linked_flow_request is None:
            return {"status": "HOLD", "reason": "C655_SOURCE_AND_DESTINATION_RESOLUTION_REQUIRED",
                    "jurisdiction_gate": jurisdiction_gate,
                    "provisional_experience_created": False, "native_memory_written": False,
                    "promoted": False, "execution_authorized": False,
                    "decision_authority": DECISION_AUTHORITY}
        if type(authority_linked_flow_request) is not dict:
            return {"status": "HOLD", "reason": "AUTHORITY_LINKED_FLOW_REQUEST_NOT_OBJECT",
                    "provisional_experience_created": False, "native_memory_written": False,
                    "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
        from scripts.obsidia_p1_vertical_convergence_v1 import evaluate_c655_linked_information_flow
        authority_flow = evaluate_c655_linked_information_flow(**authority_linked_flow_request)
        if authority_flow.get("status") != "FLOW_TRANSMISSION_READY":
            return {"status": "HOLD", "reason": authority_flow.get(
                        "reason", "AUTHORITY_LINKED_FLOW_NOT_ADMISSIBLE"),
                    "jurisdiction_gate": jurisdiction_gate,
                    "authority_linked_flow": authority_flow,
                    "provisional_experience_created": False, "native_memory_written": False,
                    "promoted": False, "execution_authorized": False,
                    "decision_authority": DECISION_AUTHORITY}
    from scripts.obsidia_constitutional_jurisdiction_v1 import (
        evaluate_contextual_scope, prepare_constitutional_context,
    )
    if operation_context is None:
        constitutional_context = prepare_constitutional_context(
            None, required_scope="PUBLIC_ANONYMOUS_UNTRUSTED_INGEST")
        context_gate = evaluate_contextual_scope(
            constitutional_context, required_scope="PUBLIC_ANONYMOUS_UNTRUSTED_INGEST",
            requires_jurisdiction=False)
    else:
        constitutional_context = prepare_constitutional_context(
            operation_context, required_scope="COGNITIVE_CONTEXT_CANDIDATE")
        if constitutional_context.get("status") != "CONTEXT_STRUCTURE_VALID_UNQUALIFIED":
            return {**_constitutional_context_hold(
                str(constitutional_context.get("reason") or "CONSTITUTIONAL_CONTEXT_INVALID"),
                source_id=source_id), "constitutional_context": constitutional_context}
        public_observation_only = (
            constitutional_context.get("requested_action_ref") == "action:observe_untrusted_only"
            and constitutional_context.get("capability_ref") == "capability:caisson_ingest_only"
            and constitutional_context.get("information_class") in {"PUBLIC", "UNKNOWN_UNTRUSTED"}
        )
        if not public_observation_only:
            context_gate = evaluate_contextual_scope(
                constitutional_context, required_scope="COGNITIVE_CONTEXT_CANDIDATE",
                requires_jurisdiction=True,
                requires_verified_identity=constitutional_context.get("identity_state") == "INDEPENDENTLY_VERIFIED",
                requires_active_mandate=True)
        else:
            context_gate = {"status": "STRUCTURE_ONLY_CANDIDATE", "execution_authorized": False,
                            "native_memory_write": False, "candidate_only": True,
                            "decision_authority": DECISION_AUTHORITY}
    organization_review = None
    organization_mandate_candidate = None
    if organization_action_context is not None:
        expected = {"organization", "review"}
        if type(organization_action_context) is not dict or set(organization_action_context) not in (
                expected, expected | {"mandate_candidate"}):
            return {"status": "HOLD", "reason": "ORGANIZATION_ACTION_CONTEXT_SCHEMA_INVALID",
                    "provisional_experience_created": False, "native_memory_written": False,
                    "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
        from scripts.obsidia_constitutional_jurisdiction_v1 import (
            prepare_organization_action_review, prepare_organization_authority_mandate,
            prepare_organization_jurisdiction,
        )
        org_spec = organization_action_context["organization"]
        review_spec = organization_action_context["review"]
        org_fields = {"organization_ref", "organization_jurisdiction", "functions", "rights", "duties", "limits"}
        review_fields = {"operation", "target_jurisdiction", "affected_individual_ref", "evidence_refs",
                         "actor_ref", "action_ref", "direct_effect_refs", "indirect_effect_refs",
                         "causal_contributions"}
        if (type(org_spec) is not dict or set(org_spec) != org_fields
                or type(review_spec) is not dict or set(review_spec) != review_fields):
            return {"status": "HOLD", "reason": "ORGANIZATION_ACTION_CONTEXT_FIELDS_INVALID",
                    "provisional_experience_created": False, "native_memory_written": False,
                    "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
        org_candidate = prepare_organization_jurisdiction(**org_spec)
        organization_review = prepare_organization_action_review(
            organization_context=org_candidate, **review_spec)
        if organization_review.get("status") != "ORGANIZATION_ACTION_REVIEW_CANDIDATE_NOT_AUTHORIZED":
            return {"status": "HOLD", "reason": organization_review.get("reason", "ORGANIZATION_REVIEW_REFUSED"),
                    "organization_review_candidate": organization_review,
                    "provisional_experience_created": False, "native_memory_written": False,
                    "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
        if "mandate_candidate" in organization_action_context:
            organization_mandate_candidate = prepare_organization_authority_mandate(
                organization_context=org_candidate, **organization_action_context["mandate_candidate"])
    exit_candidate = None
    if jurisdiction_exit_request is not None:
        if type(jurisdiction_exit_request) is not dict or set(jurisdiction_exit_request) != {
                "db_path", "exit_inputs", "now_utc"}:
            return {"status": "HOLD", "reason": "JURISDICTION_EXIT_REQUEST_SCHEMA_INVALID",
                    "provisional_experience_created": False, "native_memory_written": False,
                    "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
        from scripts.obsidia_constitutional_jurisdiction_v1 import prepare_jurisdiction_exit_from_registry
        exit_candidate = prepare_jurisdiction_exit_from_registry(**jurisdiction_exit_request)
        if exit_candidate.get("status") != "JURISDICTION_EXIT_LIFECYCLE_CANDIDATE":
            return {"status": "HOLD", "reason": exit_candidate.get("reason", "JURISDICTION_EXIT_CANDIDATE_HOLD"),
                    "jurisdiction_exit_candidate": exit_candidate,
                    "provisional_experience_created": False, "native_memory_written": False,
                    "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
    if organization_action_context is not None or jurisdiction_exit_request is not None:
        context_gate = evaluate_contextual_scope(
            constitutional_context, required_scope="JURISDICTIONAL_ACTION",
            requires_jurisdiction=True, requires_active_mandate=True)
    if context_gate.get("status") not in {"PUBLIC_UNTRUSTED_INGEST_ONLY", "STRUCTURE_ONLY_CANDIDATE"}:
        return {**_constitutional_context_hold(
            str(context_gate.get("reason", "CONSTITUTIONAL_CONTEXT_UNQUALIFIED")), source_id=source_id),
            "constitutional_context": constitutional_context, "context_gate": context_gate,
            "organization_review_candidate": organization_review,
            "organization_mandate_candidate": organization_mandate_candidate,
            "jurisdiction_exit_candidate": exit_candidate}
    store = _CV.ProvisionalExperienceStore()
    ingested = store.ingest_untrusted(raw_observation, source_id=source_id,
                                      constitutional_context=constitutional_context)
    if ingested.get("status") not in ("CONFINED_PROVISIONAL",):
        return {
            "status": "HOLD",
            "reason": f"CAISSON_STOPPED:{ingested.get('reason')}",
            "caisson": ingested,
            "native_memory_written": False,
            "promoted": False,
        }

    # Return only disposition-relevant control states from the caisson. The
    # raw observation and private referents stay inside the provisional store.
    representation = ingested.get("representation_classification") or {}
    referents = ingested.get("referent_boundary") or {}
    correction = ingested.get("error_correction_candidate") or {}
    contextual_review = ingested.get("contextual_review_candidate") or {}
    charter_acceptance = ingested.get("charter_acceptance_candidate") or {}
    charter_compatibility = ingested.get("charter_compatibility_candidate") or {}
    individual_rights_request = ingested.get("individual_rights_request_candidate") or {}
    serious_harm_response = ingested.get("serious_harm_response_candidate") or {}
    article5_review = ingested.get("article5_prohibition_review_candidate") or {}
    article19_vector = ingested.get("article19_dimension_vector_candidate") or {}
    article44_economic_right = ingested.get("article44_economic_right_candidate") or {}
    enhanced_traceability = ingested.get("enhanced_traceability_candidate") or {}
    action_effect = ingested.get("action_effect_candidate") or {}
    individual_rights_review_route = {"status": "NOT_REQUESTED"}
    if individual_rights_request.get("schema") == "OBSIDIA_INDIVIDUAL_RIGHTS_REQUEST_CANDIDATE_V1":
        if rights_review_c875_inputs is None:
            individual_rights_review_route = {"status": "REVIEW_ROUTE_HOLD",
                "reason": "C875_RIGHTS_REVIEW_INPUTS_MISSING", "request_retained": True,
                "request_executed": False, "execution_authorized": False}
        else:
            from scripts.obsidia_constitutional_jurisdiction_v1 import route_constitutional_review_to_c875
            individual_rights_review_route = route_constitutional_review_to_c875(
                review_candidate=individual_rights_request, c875_inputs=rights_review_c875_inputs)
    serious_harm_review_route = {"status": "NOT_REQUESTED"}
    if serious_harm_response.get("schema") == "OBSIDIA_SERIOUS_HARM_RESPONSE_CANDIDATE_V1":
        if serious_harm_c875_inputs is None:
            serious_harm_review_route = {"status": "REVIEW_ROUTE_HOLD",
                "reason": "C875_SERIOUS_HARM_REVIEW_INPUTS_MISSING", "report_sent": False,
                "execution_authorized": False}
        else:
            from scripts.obsidia_constitutional_jurisdiction_v1 import route_constitutional_review_to_c875
            serious_harm_review_route = route_constitutional_review_to_c875(
                review_candidate=serious_harm_response, c875_inputs=serious_harm_c875_inputs)
    article5_review_route = {"status": "NOT_REQUESTED"}
    if article5_review.get("schema") == "OBSIDIA_ARTICLE5_PROHIBITION_REVIEW_CANDIDATE_V1":
        if prohibition_review_c875_inputs is None:
            article5_review_route = {"status": "REVIEW_ROUTE_HOLD",
                "reason": "C875_PROHIBITION_REVIEW_INPUTS_MISSING",
                "prohibition_breach_determined": False, "execution_authorized": False}
        else:
            from scripts.obsidia_constitutional_jurisdiction_v1 import route_constitutional_review_to_c875
            article5_review_route = route_constitutional_review_to_c875(
                review_candidate=article5_review, c875_inputs=prohibition_review_c875_inputs)
    caisson_governance_summary = {
        "representation": {
            "status": representation.get("status"),
            "declared_class": representation.get("declared_class"),
            "input_claimed_class": representation.get("input_claimed_class"),
            "truth_inferred_from_label": representation.get("truth_inferred_from_label", False),
            "independent_verification_consumed": representation.get("independent_verification_consumed", False),
        },
        "referent_boundary": {
            "status": referents.get("status"),
            "cross_type_equivalence_inferred": referents.get("cross_type_equivalence_inferred", False),
            "universal_reference_imposed": referents.get("universal_reference_imposed", False),
        },
        "error_correction": {
            "status": correction.get("status"),
            "fault_assigned": correction.get("fault_assigned", False),
            "historical_record_erased": correction.get("historical_record_erased", False),
            "sanction_selected": correction.get("sanction_selected", False),
        },
        "contextual_review": {
            "status": contextual_review.get("status"),
            "authority_verified": contextual_review.get("authority_verified", False),
            "policy_activated": contextual_review.get("policy_activated", False),
            "execution_authorized": contextual_review.get("execution_authorized", False),
        },
        "charter_acceptance": {
            "status": charter_acceptance.get("status"),
            "charter_ref": charter_acceptance.get("charter_ref"),
            "charter_version": charter_acceptance.get("charter_version"),
            "charter_sha256": charter_acceptance.get("charter_sha256"),
            "acceptance_authenticated": charter_acceptance.get("acceptance_authenticated", False),
            "prior_version_acceptance_inherited": charter_acceptance.get("prior_version_acceptance_inherited", False),
            "access_granted": charter_acceptance.get("access_granted", False),
        },
        "charter_compatibility": {
            "status": charter_compatibility.get("status"),
            "excluded_fundamental_right_refs": charter_compatibility.get("excluded_fundamental_right_refs", []),
            "potential_invariant_derogation_refs": charter_compatibility.get("potential_invariant_derogation_refs", []),
            "complete_charter_scope_verified": charter_compatibility.get("complete_charter_scope_verified", False),
            "constitutional_compatibility_established": charter_compatibility.get("constitutional_compatibility_established", False),
            "legal_determination_made": charter_compatibility.get("legal_determination_made", False),
        },
        "individual_rights_request": {
            "status": individual_rights_request.get("status"),
            "request_kind": individual_rights_request.get("request_kind"),
            "treatment_state": individual_rights_request.get("treatment_state"),
            "entitlement_determined": individual_rights_request.get("entitlement_determined", False),
            "request_executed": individual_rights_request.get("request_executed", False),
            "data_changed": individual_rights_request.get("data_changed", False),
        },
        "serious_harm_response": {
            "status": serious_harm_response.get("status"),
            "references_verified": serious_harm_response.get("references_verified", False),
            "external_report_sent": serious_harm_response.get("external_report_sent", False),
            "evidence_preserved": serious_harm_response.get("evidence_preserved", False),
            "criminal_responsibility_determined": serious_harm_response.get("criminal_responsibility_determined", False),
            "surveillance_enabled": serious_harm_response.get("surveillance_enabled", False),
            "pursuit_started": serious_harm_response.get("pursuit_started", False),
            "sanction_selected": serious_harm_response.get("sanction_selected", False),
        },
        "article5_prohibition_review": {
            "status": article5_review.get("status"),
            "prohibition_id": article5_review.get("prohibition_id"),
            "prohibition_breach_determined": article5_review.get("prohibition_breach_determined", False),
            "contextual_policy_authenticated": article5_review.get("contextual_policy_authenticated", False),
            "hold_opened": article5_review.get("hold_opened", False),
        },
        "article19_dimension_vector": {
            "status": article19_vector.get("status"),
            "dimensions": article19_vector.get("dimensions", []),
            "dimensions_aggregated": article19_vector.get("dimensions_aggregated", False),
            "social_general_score_created": article19_vector.get("social_general_score_created", False),
            "confers_authority_or_derogation": article19_vector.get("confers_authority_or_derogation", False),
        },
        "article44_economic_right": {
            "status": article44_economic_right.get("status"),
            "interest_kind": article44_economic_right.get("interest_kind"),
            "amount_or_percentage_assigned": article44_economic_right.get("amount_or_percentage_assigned", False),
            "authority_created": article44_economic_right.get("authority_created", False),
            "usable_as_c655_or_c875_authority": article44_economic_right.get("usable_as_c655_or_c875_authority", False),
        },
        "enhanced_traceability": {
            "status": enhanced_traceability.get("status"),
            "references_verified": enhanced_traceability.get("references_verified", False),
            "traceability_enabled": enhanced_traceability.get("traceability_enabled", False),
            "identity_disclosed": enhanced_traceability.get("identity_disclosed", False),
            "privacy_rights_removed": enhanced_traceability.get("privacy_rights_removed", False),
        },
        "action_effect": {
            "status": action_effect.get("status"),
            "evidence_state": action_effect.get("evidence_state"),
            "evidence_sufficient": action_effect.get("evidence_sufficient", False),
            "effects_state": action_effect.get("effects_state"),
            "fault_assigned": action_effect.get("fault_assigned", False),
            "sanction_selected": action_effect.get("sanction_selected", False),
            "execution_authorized": action_effect.get("execution_authorized", False),
        },
        "candidate_only": True,
        "raw_observation_exported": False,
        "native_memory_written": False,
        "execution_authorized": False,
        "decision_authority": DECISION_AUTHORITY,
    }

    exp_id = ingested["experience_id"]
    incident_signal = None
    observed_flags = ((ingested.get("observation") or {}).get("forbidden_signals") or [])
    if observed_flags:
        from scripts.obsidia_constitutional_jurisdiction_v1 import route_incident_review_to_sigma
        incident_signal = route_incident_review_to_sigma(
            incident_ref=f"incident:{exp_id}", subject_ref=f"experience:{exp_id}",
            evidence_refs=[f"sha256:{ingested.get('content_sha256')}",
                           f"sha256:{(ingested.get('constat') or {}).get('provenance_hash')}"],
            evidence_state="UNVERIFIED",
            article73_c875_inputs=article73_c875_inputs,
        )
    install_readonly_sigma_context_adapters()
    m1_str = str(isolated_m1_root)
    if m1_str not in sys.path:
        sys.path.append(m1_str)  # jamais avant _RUNTIME_ROOT/_SCRIPTS_DIR

    cog_status: dict[str, bool] = {}
    for mod_name in COGNITIVE_JOIN_MODULES:
        try:
            importlib.import_module(f"apps.obsidia_api.{mod_name}")
            cog_status[mod_name] = True
        except Exception:
            cog_status[mod_name] = False

    sigma_sig = build_sigma_readonly_signal(
        signal_id=f"{exp_id}:sigma",
        contradictions=[],
        proof_status="CANONICAL_P1_SIGMA_READONLY_ADAPTED",
        missing_context=[],
    )
    doctrine = _DAB.evaluate_doctrine_boundary(
        _DAB.ActorRequest(
            actor_id="p1_cognitive_bridge",
            actor_role=_DAB.ACTOR_AGENT,
            requested_action="CAN_PROPOSE",
            target_domain="MEMORY_PROMOTION",
        )
    )
    bridge_res = _CV.bridge_caisson_to_memory_promotion_readonly(
        store,
        exp_id,
        human_validation_packet=human_validation_packet,
        # A HOLD is not a positive doctrine result. Treating every non-BLOCK
        # result as valid silently converted missing founder authentication or
        # another unresolved prerequisite into a positive Sigma input.
        sigma_valid=_DAB.doctrine_candidate_is_admissible(doctrine),
        kx108_decision_record=kx108_decision_record,
        now_ts=now_ts,
    )
    kernel_env = _P1_SIGMA_PROTOCOLS.run_tooling_build_pipeline(
        ToolingBuildState(session_id=f"P1_COG_{exp_id}", objective="COGNITIVE_RUNTIME_BRIDGE_PROBE")
    )
    kx108_gate = getattr(kernel_env, "x108_gate", "HOLD")

    return _CV.sanitize_outbound_response({
        "status": "HOLD" if kx108_gate in ("HOLD", "BLOCK") or not bridge_res.get("promoted") else "BOUNDED_ELIGIBLE",
        "jurisdiction_gate": jurisdiction_gate,
        "jurisdiction_checks": jurisdiction_checks,
        "constitutional_context": {
            "schema": constitutional_context.get("schema"),
            "status": constitutional_context.get("status"),
            "scope": constitutional_context.get("scope"),
            "qualification_state": constitutional_context.get("qualification_state"),
            "identity_verified": constitutional_context.get("identity_verified", False),
            "mandate_registered": constitutional_context.get("mandate_registered", False),
            "execution_authorized": False,
            "native_memory_write": False,
        },
        "experience_id": exp_id,
        "caisson_status": ingested["status"],
        "caisson_governance_summary": caisson_governance_summary,
        "incident_review_signal": incident_signal,
        "organization_review_candidate": organization_review,
        "organization_mandate_candidate": organization_mandate_candidate,
        "jurisdiction_exit_candidate": exit_candidate,
        "contextual_rule_evaluation": contextual_rule_evaluation,
        "article9_cognitive_objective_review": article9_objective_review,
        "article11_multi_perspective_review": article11_perspective_review,
        "article15_representation_review": article15_representation_review,
        "individual_rights_review_route": individual_rights_review_route,
        "serious_harm_review_route": serious_harm_review_route,
        "article5_prohibition_review_route": article5_review_route,
        "provisional_state": ingested["state"],
        "cognitive_modules_loaded": cog_status,
        "cognitive_7_of_7": all(cog_status.values()),
        "sigma_readonly_signal": {
            "readonly": sigma_sig.readonly,
            "can_decide": sigma_sig.can_decide,
            "emits_act": sigma_sig.emits_act,
            "memory_write": sigma_sig.memory_write,
            "decision_authority": sigma_sig.decision_authority,
        },
        "doctrine_verdict": doctrine.get("verdict"),
        "human_bridge_result": bridge_res,
        "kx108_real_gate": kx108_gate,
        "native_memory_written": False,
        "promoted": False,
        "execution_authorized": False,
        "decision_authority": DECISION_AUTHORITY,
    })
