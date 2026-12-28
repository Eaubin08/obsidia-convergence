from __future__ import annotations

import hashlib
from pathlib import Path

from scripts.obsidia_caisson_vide_v1 import ProvisionalExperienceStore
from scripts.obsidia_constitutional_jurisdiction_v1 import (
    evaluate_contextual_scope,
    prepare_organization_action_review,
    prepare_organization_authority_mandate,
    prepare_organization_jurisdiction,
    prepare_constitutional_context,
    prepare_transaction_causal_trace,
)


def _context(*, info_class="PUBLIC", action="action:observe_untrusted_only",
             capability="capability:caisson_ingest_only"):
    return {
        "actor_ref": "actor:fixture", "declared_identity_ref": None,
        "identity_state": "NOT_REQUIRED", "identity_evidence_refs": [],
        "function_ref": "function:public_observation", "active_hat_ref": "hat:public_observation",
        "jurisdiction_ref": "jurisdiction:public_input_boundary", "domain_ref": "domain:fixture",
        "requested_action_ref": action, "capability_ref": capability,
        "habilitation_ref": None, "provenance_ref": "provenance:fixture",
        "information_class": info_class, "purpose_ref": "purpose:fixture",
        "obligation_refs": ["obligation:no_native_write"], "limit_refs": ["limit:no_action"],
        "competent_authority_ref": None, "evidence_refs": ["evidence:fixture"],
    }


def test_context_omission_is_confined_to_public_caisson_scope():
    public = prepare_constitutional_context(
        None, required_scope="PUBLIC_ANONYMOUS_UNTRUSTED_INGEST")
    assert public["status"] == "PUBLIC_UNTRUSTED_SCOPE_BOUND"
    assert public["requested_action_ref"] == "action:observe_untrusted_only"
    assert public["capability_ref"] == "capability:caisson_ingest_only"
    assert public["execution_authorized"] is False
    assert public["native_memory_write"] is False
    assert evaluate_contextual_scope(public,
        required_scope="JURISDICTIONAL_ACTION", requires_jurisdiction=True)["status"] == "HOLD"
    assert prepare_constitutional_context(None,
        required_scope="JURISDICTIONAL_ACTION")["reason"] == "CONSTITUTIONAL_CONTEXT_REQUIRED"


def test_caisson_binds_context_hash_and_refuses_jurisdictional_payload_scope():
    store = ProvisionalExperienceStore()
    received = store.ingest_untrusted({"observation": "fixture"}, source_id="fixture")
    assert received["status"] == "CONFINED_PROVISIONAL"
    binding = received["constitutional_context"]
    assert binding["scope"] == "PUBLIC_ANONYMOUS_UNTRUSTED_INGEST"
    assert len(binding["context_sha256"]) == 64
    assert binding["native_memory_written"] is False
    blocked = store.ingest_untrusted({"observation": "private fixture"},
        constitutional_context=_context(info_class="PERSONAL_PRIVATE"))
    assert blocked["status"] == "HOLD"
    assert blocked["reason"] == "CAISSON_SCOPE_CANNOT_CONSUME_JURISDICTIONAL_CONTEXT"
    assert blocked["native_memory_written"] is False


def test_cognitive_bridge_routes_missing_jurisdiction_context_as_sigma_advisory(tmp_path):
    from scripts.obsidia_cognitive_runtime_bridge_v1 import run_isolated_cognitive_p1_pipeline
    output = run_isolated_cognitive_p1_pipeline({"observation": "fixture"},
        isolated_m1_root=tmp_path, source_id="r07c-fixture")
    assert output["constitutional_context"]["scope"] == "PUBLIC_ANONYMOUS_UNTRUSTED_INGEST"
    assert output["native_memory_written"] is False
    missing = run_isolated_cognitive_p1_pipeline({"observation": "fixture"},
        isolated_m1_root=tmp_path, source_id="r07c-sensitive",
        jurisdiction_request={"source_jurisdiction": None, "destination_jurisdiction": None,
            "information_class": "PERSONAL_PRIVATE", "purpose_ref": None,
            "flow_grant": None, "source_obligations": "UNKNOWN", "destination_entitlement": None})
    assert missing["status"] == "HOLD"
    assert missing["reason"] == "CONSTITUTIONAL_CONTEXT_REQUIRED"
    assert missing["provisional_experience_created"] is False
    assert missing["sigma_readonly_signal"]["advisory_only"] is True
    assert missing["sigma_readonly_signal"]["can_decide"] is False


def test_nonpublic_context_cannot_claim_its_own_jurisdiction_qualification(tmp_path):
    from scripts.obsidia_cognitive_runtime_bridge_v1 import run_isolated_cognitive_p1_pipeline
    result = run_isolated_cognitive_p1_pipeline({"observation": "fixture"},
        isolated_m1_root=tmp_path, source_id="r07c-private",
        operation_context=_context(info_class="PERSONAL_PRIVATE"))
    assert result["status"] == "HOLD"
    assert result["reason"] == "JURISDICTION_REQUIRES_TRUSTED_RESOLVER"
    assert result["provisional_experience_created"] is False
    assert result["native_memory_written"] is False


def test_os0_sigma_candidate_path_consumes_constitutional_action_context():
    from scripts.obsidia_candidate_patch_v1 import CandidatePatchSpec
    from scripts.obsidia_governed_build_convergence_v1 import evaluate_candidate

    runtime = Path(__file__).resolve().parents[2]
    patch_text = (
        "diff --git a/P1_R07C_FIXTURE.py b/P1_R07C_FIXTURE.py\n"
        "new file mode 100644\n--- /dev/null\n+++ b/P1_R07C_FIXTURE.py\n"
        "@@ -0,0 +1 @@\n+candidate_fixture = True\n"
    )
    spec = CandidatePatchSpec(source_path="fixture", text=patch_text,
        sha256=hashlib.sha256(patch_text.encode("utf-8")).hexdigest(),
        files=("P1_R07C_FIXTURE.py",))
    result = evaluate_candidate(spec, objective="candidate-only fixture",
        repo_root=runtime, session_id="p1-r07c-native-context-fixture")
    evidence = result["constitutional_evidence"]
    assert evidence["context"]["status"] == "CONTEXT_STRUCTURE_VALID_UNQUALIFIED"
    assert evidence["minimal_context_check"]["status"] == "CANDIDATE_MINIMAL_CONTEXT"
    assert evidence["action_effect_record"]["execution_authorized"] is False
    dossier = result["sigma"]["tooling_build_rule_qualification_dossier"]
    assert dossier["constitutional_candidate_context"]["action_effect_record"] == evidence["action_effect_record"]
    assert result["sovereign_allow"] is False
    assert result["founder_approval"] == "NOT_SYNTHESIZED"


def test_organization_jurisdiction_consumes_action_and_causal_records_without_authority():
    org = prepare_organization_jurisdiction(organization_ref="org:fixture",
        organization_jurisdiction="jurisdiction:org:fixture", functions=["function:review"],
        rights=["operation:review"], duties=["duty:record_reasons"], limits=["limit:no_personal_override"])
    review = prepare_organization_action_review(
        organization_context=org, operation="operation:review",
        target_jurisdiction="jurisdiction:org:fixture", affected_individual_ref="person:fixture",
        evidence_refs=["sha256:evidence"], actor_ref="org:fixture",
        action_ref="action:review:fixture", direct_effect_refs=["effect:review"],
        indirect_effect_refs=[], causal_contributions=[
            {"actor_ref": "org:manager", "causal_role": "conditions_set",
             "evidence_refs": ["sha256:conditions"]},
            {"actor_ref": "org:delegate", "causal_role": "review_performed",
             "evidence_refs": ["sha256:review"]},
        ])
    assert review["status"] == "ORGANIZATION_ACTION_REVIEW_CANDIDATE_NOT_AUTHORIZED"
    assert review["organization_decision"]["organization_responsibility_retained"] is True
    assert review["causal_record"]["delegator_erasure"] is False
    assert review["action_effect_record"]["execution_authorized"] is False
    mandate = prepare_organization_authority_mandate(
        organization_context=org, mandate_id="M-ORG-FIXTURE", holder_ref="org:fixture",
        origin_authority_ref="declaration:candidate", declaration_sha256="a" * 64,
        provenance_refs=["sha256:org-charter-candidate"], delegable_rights=[])
    assert mandate["status"] == "ORGANIZATION_MANDATE_CANDIDATE_PREPARED"
    assert mandate["c655_stage_operation"] == "NOT_EXECUTED"
    assert mandate["mandate"]["authorizing"] is False
    assert mandate["permission_active"] is False


def test_pre_post_causal_trace_binds_transaction_and_keeps_unknown_stages():
    record = prepare_transaction_causal_trace(
        transaction_binding={
            "proposal_id": "proposal:fixture", "proposal_sha256": "a" * 64,
            "batch_execution_id": "batch:fixture", "child_execution_id": "child:fixture",
            "candidate_patch_sha256": "b" * 64, "execution_authority_hash": "c" * 64,
            "approval_id": None, "pre_context_id": "prectx:fixture",
            "pre_context_record_hash": "d" * 64,
        },
        contributions=[{"actor_ref": "agent:obsidure", "causal_role": "proposal_prepared",
                        "evidence_refs": ["sha256:proposal"]}],
        unknown_stages=["human_approval", "kx108_verdict", "writer", "post", "effects"],
    )
    assert record["status"] == "TRANSACTION_BOUND_CAUSAL_TRACE_CANDIDATE"
    assert record["transaction_binding"]["approval_id"] is None
    assert set(record["unknown_stages"]) == {"human_approval", "kx108_verdict", "writer", "post", "effects"}
    assert record["history_mutated"] is False
    assert record["responsibility_assigned"] is False
    assert record["execution_authorized"] is False


def test_os2_mcp_capability_adapter_never_converts_tool_access_to_permission():
    from scripts.obsidia_os_authority_bindings_v1 import bind_mcp_capability_observation
    native = {
        "tool_name": "write_file", "risk_level": "HIGH", "access_granted": True,
        "permission_required": True, "reason": "ACCESS_GRANTED_WITH_PERMISSION",
    }
    bound = bind_mcp_capability_observation(
        native_access_result=native, actor_ref="actor:fixture",
        operation_ref="operation:fixture", provenance_ref="provenance:mcp-matrix-fixture")
    assert bound["status"] == "HOLD"
    assert bound["reason"] == "CONSTITUTIONAL_CONTEXT_REQUIRED"
    assert bound["permission_granted"] is False
    assert bound["execution_authorized"] is False
    assert bound["decision_authority"] == "KX108_ONLY"
    contextual = bind_mcp_capability_observation(
        native_access_result=native, actor_ref="actor:fixture",
        operation_ref="operation:fixture", provenance_ref="provenance:mcp-matrix-fixture",
        constitutional_context=_context(action="action:invoke_mcp_tool",
                                        capability="capability:mcp:write_file"))
    assert contextual["status"] == "HOLD"
    assert contextual["reason"] == "JURISDICTION_REQUIRES_TRUSTED_RESOLVER"
    assert contextual["native_capability_result"]["access_granted"] is True
    assert contextual["permission_granted"] is False
    malformed = bind_mcp_capability_observation(
        native_access_result={**native, "permission_granted": True},
        actor_ref="actor:fixture", operation_ref="operation:fixture",
        provenance_ref="provenance:mcp-matrix-fixture")
    assert malformed["reason"] == "OS2_ACCESS_RESULT_SCHEMA_INVALID"
