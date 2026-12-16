"""Read-only inventory and non-sovereign bindings for OS0--OS4 in P1.

This maps only interfaces found in the candidate runtime or imported historical
sources. Missing interfaces remain explicit; no OS layer is synthesized.
"""
from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

CONTRACT_ID = "OBSIDIA_OS_AUTHORITY_BINDINGS_CANDIDATE_V1"
DECISION_AUTHORITY = "KX108_ONLY"


def _effective_qualification(authority: dict[str, Any] | None) -> dict[str, Any] | None:
    """Project the resolved C655 qualification, including on HOLD paths.

    This is informational candidate state only. It never authenticates the
    issuer, extends a mandate, or authorizes an operation.
    """
    if not isinstance(authority, dict):
        return None
    return {
        "state": authority.get("qualification_state", "UNQUALIFIED"),
        "record_sha256": authority.get("qualification_record_sha256"),
        "rights": list(authority.get("qualification_rights", [])),
        "operation_refs": list(authority.get("qualification_operation_refs", [])),
        "expires_utc": authority.get("qualification_expires_utc"),
        "evidence_refs": list(authority.get("qualification_evidence_refs", [])),
        "missing_evidence": list(authority.get("qualification_missing_evidence", [])),
        "policy_ref": authority.get("qualification_policy_ref"),
        "anti_rollback": authority.get("qualification_anti_rollback", "NOT_APPLICABLE"),
        "required": authority.get("qualification_required", False),
        "authorizing": False,
    }

BINDINGS: dict[str, dict[str, Any]] = {
    "OS0": {"responsibility": "ENGINE", "source": "scripts/obsidia_build.py",
            "symbols": ["cmd_plan", "cmd_execute"], "consumer": "KX108 gated build pipeline",
            "jurisdiction": "engine/runtime operation preparation and execution contract",
            "output_class": "plan_or_gated_result", "status": "RUNTIME_INTERFACE_CANDIDATE"},
    "OS1": {"responsibility": "COGNITION", "source": "scripts/obsidia_cognitive_runtime_bridge_v1.py",
            "symbols": ["run_isolated_cognitive_p1_pipeline"], "consumer": "read-only Sigma and candidate memory bridge",
            "jurisdiction": "reasoning, context, proposal", "output_class": "advisory_signal",
            "status": "RUNTIME_INTERFACE_CANDIDATE"},
    "OS2": {"responsibility": "MCP_INTERFACES_AND_CAPABILITIES",
            "source": "scripts/obsidia_os_authority_bindings_v1.py",
            "historical_source": "G575_OBSIDURE_PC2_VERIFY/periphery/mcp/mcp_permission_matrix.py",
            "historical_symbol": "evaluate_tool_access",
            "historical_contract": "MCPToolAccess(tool_name,risk_level,access_granted,permission_required,reason)",
            "historical_consumer": "G575_OBSIDURE_PC2_VERIFY/apps/obsidia_api/routes/periphery_ops.py::periphery_mcp_access",
            "historical_route": "POST /interface/mcp-access",
            "historical_request": "MCPPayload(tool_name,has_permission)",
            "historical_semantics": "access evaluation endpoint only; no tool invocation or dispatch",
            "symbols": ["bind_mcp_capability_observation"],
            "consumer": "P1 capability observation adapter; KX108 remains permission decision authority",
            "jurisdiction": "tool capability and access surface only",
            "output_class": "capability_observation_not_permission",
            "status": "IMPORTED_CONTRACT_ADAPTER_CANDIDATE"},
    "OS3": {"responsibility": "REVERSE", "source": "periphery/agents/agent_obsidure.py",
            "historical_producer": "G575_OBSIDURE_PC2_VERIFY/apps/obsidia_api/routes/os_trad_ir_reverse.py",
            "historical_producer_sha256": "D2F1239E694921C9C6470E7EE407A54718B20CA547E89AA9B1BFE26832E90B0D",
            "routes": ["POST /api/os-trad/translate", "POST /api/ir/candidate"],
            "output_contract": "translation/risk flags and IR candidate; readonly/advisory; no act/verdict/memory write",
            "symbols": ["OSTradClient"], "consumer": "Obsidure proposal path",
            "jurisdiction": "reverse/translation service response as untrusted input",
            "output_class": "untrusted_observation",
            "status": "CLIENT_CONTEXT_BOUND_REMOTE_ENDPOINT_UNRECOGNIZED"},
    "OS4": {"responsibility": "TRANSLATION", "source": "obsidia_domain_translator_v0.py",
            "symbols": ["translate_domain_observation"],
            "consumer": "obsidia_os4_registry_sigma_bridge_v1.py:evaluate_os4_registry_sigma_readonly",
            "jurisdiction": "structural domain observation translation",
            "output_class": "unverified_candidate_observation", "status": "READONLY_SIGMA_BRIDGE_CANDIDATE"},
}

_FORBIDDEN_OUTPUTS = frozenset({"EXECUTE", "AUTHORIZE", "PROMOTE", "GRANT_PERMISSION", "OVERRIDE_KX108"})


def inspect_native_bindings(runtime_root: str | Path) -> dict[str, Any]:
    """Check source files and declared symbols without importing/executing them."""
    root = Path(runtime_root).resolve(strict=True)
    results = []
    for os_id, spec in BINDINGS.items():
        row = dict(spec)
        source = spec.get("source")
        if source is None:
            row["file_present"] = False
            row["symbols_present"] = False
            row["status"] = "INTERFACE_NOT_IDENTIFIED_IN_RUNTIME"
        else:
            path = root / source
            row["file_present"] = path.is_file()
            names: set[str] = set()
            if path.is_file():
                try:
                    tree = ast.parse(path.read_text(encoding="utf-8-sig"))
                    names = {node.name for node in ast.walk(tree)
                             if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
                except (OSError, SyntaxError, UnicodeError):
                    names = set()
            row["symbols_present"] = all(s in names for s in spec["symbols"])
            if not row["file_present"] or not row["symbols_present"]:
                row["status"] = "HOLD_NATIVE_INTERFACE_INCOMPLETE"
            elif os_id == "OS2":
                row["status"] = "IMPORTED_CONTRACT_ADAPTER_CANDIDATE"
            elif os_id == "OS3":
                row["status"] = "CLIENT_CONTEXT_BOUND_REMOTE_ENDPOINT_UNRECOGNIZED"
            else:
                row["status"] = spec["status"]
        row.update({"decision_authority": DECISION_AUTHORITY, "sovereign_authority": False,
                    "execution_authorized": False})
        results.append({"os_id": os_id, **row})
    return {"schema": CONTRACT_ID, "status": "CANDIDATE_INVENTORY",
            "bindings": results, "unknowns_preserved": True,
            "no_os_layer_created": True, "decision_authority": DECISION_AUTHORITY,
            "execution_authorized": False}


def bind_candidate_artifact(*, os_id: str, operation_class: str,
                            artifact_ref: str, source_jurisdiction: str,
                            destination_jurisdiction: str) -> dict[str, Any]:
    """Bind provenance and jurisdiction metadata without granting an operation."""
    if os_id not in BINDINGS:
        return {"status": "HOLD", "reason": "OS_ID_NOT_IN_ARCHITECTURE_REFERENCE",
                "candidate_only": True, "decision_authority": DECISION_AUTHORITY}
    if operation_class in _FORBIDDEN_OUTPUTS:
        return {"status": "BLOCK", "reason": "OS_BINDING_CANNOT_AUTHORIZE_OR_EXECUTE",
                "candidate_only": True, "decision_authority": DECISION_AUTHORITY,
                "execution_authorized": False}
    required = (artifact_ref, source_jurisdiction, destination_jurisdiction)
    if any(not isinstance(v, str) or not v.strip() for v in required):
        return {"status": "HOLD", "reason": "ARTIFACT_PROVENANCE_OR_JURISDICTION_MISSING",
                "candidate_only": True, "decision_authority": DECISION_AUTHORITY}
    spec = BINDINGS[os_id]
    if spec.get("source") is None:
        return {"status": "HOLD", "reason": "NATIVE_INTERFACE_NOT_IDENTIFIED",
                "candidate_only": True, "decision_authority": DECISION_AUTHORITY}
    if os_id == "OS3":
        return {"status": "HOLD", "reason": "OS3_REMOTE_PRODUCER_RECOGNITION_REQUIRED",
                "source": spec["source"], "candidate_only": True,
                "endpoint_context_support": True,
                "producer_recognition_required": True,
                "decision_authority": DECISION_AUTHORITY}
    return {"schema": "OBSIDIA_OS_ARTIFACT_BINDING_CANDIDATE_V1",
            "status": "PROVENANCE_BOUND_CANDIDATE", "os_id": os_id,
            "operation_class": operation_class, "artifact_ref": artifact_ref,
            "source_jurisdiction": source_jurisdiction,
            "destination_jurisdiction": destination_jurisdiction,
            "source_interface": spec["source"], "consumer": spec["consumer"],
            "authority_transferred": False, "execution_authorized": False,
            "candidate_only": True, "decision_authority": DECISION_AUTHORITY}


def bind_native_layer_context(*, os_id: str, context_input: dict[str, Any] | None,
                              required_scope: str,
                              c655_authority_request: dict[str, Any] | None = None) -> dict[str, Any]:
    """Prepare the minimum constitutional envelope for an existing OS consumer.

    OS responsibilities remain distinct. The envelope is descriptive and
    candidate-only; a caller-provided context is checked against a fresh C655
    candidate read when a mandate request is present. It never authenticates
    the issuer or grants execution.
    """
    if os_id not in {"OS0", "OS1", "OS2", "OS3", "OS4"}:
        return {"status": "HOLD", "reason": "OS_ID_NOT_IN_ARCHITECTURE_REFERENCE",
                "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
    if not isinstance(required_scope, str) or not required_scope.strip():
        return {"status": "HOLD", "reason": "OS_CONTEXT_SCOPE_REQUIRED",
                "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
    from scripts.obsidia_constitutional_jurisdiction_v1 import (
        evaluate_contextual_scope, prepare_constitutional_context,
    )
    context = prepare_constitutional_context(context_input, required_scope=required_scope)
    if context.get("status") != "CONTEXT_STRUCTURE_VALID_UNQUALIFIED":
        return {"status": "HOLD", "reason": context.get("reason", "OS_CONTEXT_INVALID"),
                "constitutional_context": context, "execution_authorized": False,
                "decision_authority": DECISION_AUTHORITY}
    authority = None
    if c655_authority_request is not None:
        required = {"db_path", "mandate_id", "identity", "function", "jurisdiction", "operation"}
        if (type(c655_authority_request) is not dict or set(c655_authority_request) != required
                or any(not isinstance(value, str) or not value.strip()
                       for value in c655_authority_request.values())):
            return {"status": "HOLD", "reason": "OS_C655_AUTHORITY_REQUEST_INVALID",
                    "constitutional_context": context, "execution_authorized": False,
                    "decision_authority": DECISION_AUTHORITY}
        from scripts.obsidia_p1_vertical_convergence_v1 import resolve_c655_candidate_hat
        authority = resolve_c655_candidate_hat(**c655_authority_request)
        if authority.get("status") != "CANDIDATE_CASQUETTE_BOUND_NOT_ACTIVE":
            return {"status": "HOLD", "reason": "OS_C655_CANDIDATE_AUTHORITY_UNRESOLVED",
                    "constitutional_context": context, "c655_authority_candidate": authority,
                    "effective_qualification": _effective_qualification(authority),
                    "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
        expected = (context.get("declared_identity_ref"), context.get("function_ref"),
                    context.get("jurisdiction_ref"), context.get("requested_action_ref"))
        actual = (authority.get("identity_ref"), authority.get("function_ref"),
                  authority.get("jurisdiction_ref"), authority.get("operation_ref"))
        if expected != actual:
            return {"status": "HOLD", "reason": "OS_CONTEXT_C655_SCOPE_MISMATCH",
                    "constitutional_context": context, "c655_authority_candidate": authority,
                    "effective_qualification": _effective_qualification(authority),
                    "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
    scope = evaluate_contextual_scope(context, required_scope=required_scope,
        requires_jurisdiction=False, requires_verified_identity=False,
        requires_active_mandate=False)
    return {"schema": "OBSIDIA_OS_CONTEXT_BINDING_CANDIDATE_V1",
            "status": "OS_CONTEXT_BOUND_NOT_AUTHORIZING", "os_id": os_id,
            "layer_responsibility": BINDINGS[os_id]["responsibility"],
            "constitutional_context": context, "context_scope_review": scope,
            "c655_authority_candidate": authority,
            "effective_qualification": _effective_qualification(authority),
            "authority_recognized": False, "authority_transferred": False,
            "execution_authorized": False, "candidate_only": True,
            "decision_authority": DECISION_AUTHORITY}


def bind_mcp_capability_observation(*, native_access_result: dict[str, Any],
                                    actor_ref: str, operation_ref: str,
                                    provenance_ref: str,
                                    constitutional_context: dict[str, Any] | None = None,
                                    c655_authority_request: dict[str, Any] | None = None) -> dict[str, Any]:
    """Adapt the existing MCP access-matrix result without treating access as permission.

    The producer remains the existing ``evaluate_tool_access`` contract from the
    imported Obsidia tree. This adapter validates its closed output shape and
    records capability only; it cannot grant an operation or bypass KX108.
    """
    fields = {"tool_name", "risk_level", "access_granted", "permission_required", "reason"}
    if type(native_access_result) is not dict or set(native_access_result) != fields:
        return {"status": "HOLD", "reason": "OS2_ACCESS_RESULT_SCHEMA_INVALID",
                "candidate_only": True, "execution_authorized": False,
                "decision_authority": DECISION_AUTHORITY}
    if (not all(isinstance(native_access_result.get(k), str) and native_access_result[k]
                for k in ("tool_name", "risk_level", "reason"))
            or type(native_access_result.get("access_granted")) is not bool
            or type(native_access_result.get("permission_required")) is not bool
            or not all(isinstance(v, str) and v.strip()
                       for v in (actor_ref, operation_ref, provenance_ref))):
        return {"status": "HOLD", "reason": "OS2_ACCESS_RESULT_FIELDS_INVALID",
                "candidate_only": True, "execution_authorized": False,
                "decision_authority": DECISION_AUTHORITY}
    from scripts.obsidia_constitutional_jurisdiction_v1 import (
        evaluate_contextual_scope, prepare_constitutional_context,
    )
    context = prepare_constitutional_context(
        constitutional_context, required_scope="MCP_CAPABILITY_CALL_CANDIDATE")
    if context.get("status") != "CONTEXT_STRUCTURE_VALID_UNQUALIFIED":
        return {"status": "HOLD", "reason": context.get("reason", "MCP_CONTEXT_INVALID"),
                "native_capability_result": dict(native_access_result),
                "permission_granted": False, "execution_authorized": False,
                "candidate_only": True, "decision_authority": DECISION_AUTHORITY}
    c655_authority = None
    if c655_authority_request is not None:
        required_c655_fields = {"db_path", "mandate_id", "identity", "function", "jurisdiction", "operation"}
        if (type(c655_authority_request) is not dict
                or set(c655_authority_request) != required_c655_fields
                or any(not isinstance(c655_authority_request.get(k), str)
                       or not c655_authority_request[k].strip() for k in required_c655_fields)):
            return {"status": "HOLD", "reason": "OS2_C655_AUTHORITY_REQUEST_SCHEMA_INVALID",
                    "native_capability_result": dict(native_access_result),
                    "permission_granted": False, "execution_authorized": False,
                    "candidate_only": True, "decision_authority": DECISION_AUTHORITY}
        from scripts.obsidia_p1_vertical_convergence_v1 import resolve_c655_candidate_hat
        c655_authority = resolve_c655_candidate_hat(**c655_authority_request)
        if c655_authority.get("status") != "CANDIDATE_CASQUETTE_BOUND_NOT_ACTIVE":
            return {"status": "HOLD", "reason": "OS2_C655_AUTHORITY_NOT_BOUND",
                    "c655_authority_candidate": c655_authority,
                    "effective_qualification": _effective_qualification(c655_authority),
                    "native_capability_result": dict(native_access_result),
                    "permission_granted": False, "execution_authorized": False,
                    "candidate_only": True, "decision_authority": DECISION_AUTHORITY}
        if (c655_authority.get("identity_ref") != context.get("declared_identity_ref")
                or c655_authority.get("function_ref") != context.get("function_ref")
                or c655_authority.get("jurisdiction_ref") != context.get("jurisdiction_ref")
                or context.get("requested_action_ref") != operation_ref
                or c655_authority.get("operation_ref") != operation_ref):
            return {"status": "HOLD", "reason": "OS2_C655_CONTEXT_BINDING_MISMATCH",
                    "c655_authority_candidate": c655_authority,
                    "native_capability_result": dict(native_access_result),
                    "permission_granted": False, "execution_authorized": False,
                    "candidate_only": True, "decision_authority": DECISION_AUTHORITY}
    if context.get("capability_ref") != f"capability:mcp:{native_access_result['tool_name']}":
        return {"status": "HOLD", "reason": "MCP_TOOL_CONTEXT_BINDING_MISMATCH",
                "native_capability_result": dict(native_access_result),
                "permission_granted": False, "execution_authorized": False,
                "candidate_only": True, "decision_authority": DECISION_AUTHORITY}
    context_gate = evaluate_contextual_scope(
        context, required_scope="MCP_CAPABILITY_CALL_CANDIDATE",
        requires_jurisdiction=True, requires_active_mandate=True)
    if context_gate.get("status") != "STRUCTURE_ONLY_CANDIDATE":
        return {"status": "HOLD", "reason": context_gate.get("reason", "MCP_JURISDICTION_HOLD"),
                "native_capability_result": dict(native_access_result),
                "context_gate": context_gate, "permission_granted": False,
                "c655_authority_candidate": c655_authority,
                "execution_authorized": False, "candidate_only": True,
                "decision_authority": DECISION_AUTHORITY}
    return {
        "schema": "OBSIDIA_OS2_MCP_CAPABILITY_OBSERVATION_CANDIDATE_V1",
        "status": "CAPABILITY_OBSERVATION_BOUND_NOT_AUTHORIZED",
        "tool_name": native_access_result["tool_name"],
        "risk_level": native_access_result["risk_level"],
        "capability_available": native_access_result["access_granted"],
        "native_matrix_reason": native_access_result["reason"],
        "permission_required": native_access_result["permission_required"],
        "permission_granted": False,
        "actor_ref": actor_ref,
        "operation_ref": operation_ref,
        "provenance_ref": provenance_ref,
        "constitutional_context": context,
        "context_gate": context_gate,
        "c655_authority_candidate": c655_authority,
        "permission_decision_delegated_to": DECISION_AUTHORITY,
        "execution_authorized": False,
        "candidate_only": True,
        "decision_authority": DECISION_AUTHORITY,
    }
