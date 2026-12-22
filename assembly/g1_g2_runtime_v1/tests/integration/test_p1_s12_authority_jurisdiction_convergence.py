from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from cryptography.hazmat.primitives.asymmetric import ed25519

from scripts import obsidia_p1_authority_registry_extension_v1 as extension
from scripts.obsidia_founder_genesis_candidate_v1 import prepare_authority_mandate
from scripts.obsidia_p1_vertical_convergence_v1 import (
    prepare_constitutional_context_handoff,
    resolve_c655_candidate_hat,
    verify_constitutional_context_handoff,
)


def _native(tmp_path, monkeypatch):
    monkeypatch.setattr(extension, "G4Q_LAB_ROOT", tmp_path)
    from scripts.obsidia_p1_genesis_g4q_v1 import C675_ROOT

    c655 = extension._native_module("s12_c655_registry", C675_ROOT / "src" / "g4q_lab_registry.py")
    issuer = ed25519.Ed25519PrivateKey.generate()
    admin = ed25519.Ed25519PrivateKey.generate()
    receipt = ed25519.Ed25519PrivateKey.generate()
    trust = c655.LabTrustContext("S12-LAB-ISSUER", issuer.public_key(),
        "S12-LAB-ADMIN", admin.public_key(), receipt, lab_only=True)
    db = tmp_path / "s12-c655-lab.sqlite"
    registry = c655.G4QLabRegistry(db, trust)
    return c655, registry, db, admin


def _stage(c655, registry, db, admin, mandate, nonce):
    from scripts.obsidia_p1_genesis_g4q_v1 import C675_ROOT

    signer = extension._native_module("s12_c655_signer", C675_ROOT / "src" / "g4q_lab_registry.py")
    digest = extension.validate_candidate_mandate(mandate)["mandate_sha256"]
    with registry._connection() as con:
        version = int(registry._meta(con)["version"])
    body = {"schema": "OBSIDIA_C655_LAB_MANDATE_EVENT_APPROVAL_V1",
        "operation": "MANDATE_CANDIDATE_STAGED", "admin_id": registry.trust.admin_id,
        "mandate_id": mandate["mandate_id"], "mandate_sha256": digest,
        "nonce": nonce, "expected_registry_version": version,
        "scope": "C655_CANDIDATE_STAGING_ONLY",
        "expires_utc": (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()}
    approval = {**body, "signature_base64": signer.sign_object(admin, body)}
    return extension.stage_candidate_mandate_with_native_event_lab(
        db, mandate, registry=registry, nonce=nonce, approval=approval)


def _mandate(mid, *, jurisdiction, rights, family="FUNCTIONAL", principal="INDIVIDUAL"):
    return prepare_authority_mandate(
        mandate_id=mid, holder_id="actor:shared", function="reviewer",
        jurisdiction=jurisdiction, rights=rights, duties=["record_reason"],
        limits=["no_execution"], origin_authority_ref="authority:candidate-root",
        source_declaration_sha256="a" * 64, provenance_refs=["fixture:s12-lab"],
        delegable_rights=[], delegation_conditions=[],
        valid_from_utc="2026-01-01T00:00:00Z", expires_utc="2030-01-01T00:00:00Z",
        authority_family=family, principal_kind=principal)


def _context(jurisdiction, mandate_id):
    return {
        "actor_ref": "actor:shared", "declared_identity_ref": "actor:shared",
        "identity_state": "DECLARED_UNVERIFIED", "identity_evidence_refs": [],
        "function_ref": "reviewer", "active_hat_ref": mandate_id,
        "jurisdiction_ref": jurisdiction, "domain_ref": "domain:review",
        "requested_action_ref": "review_alpha", "capability_ref": "capability:review",
        "habilitation_ref": mandate_id, "provenance_ref": "provenance:s12-fixture",
        "information_class": "WORK_PRODUCT", "purpose_ref": "purpose:review",
        "obligation_refs": ["obligation:confidentiality"], "limit_refs": ["limit:no-export"],
        "competent_authority_ref": "authority:candidate-root", "evidence_refs": ["fixture:s12"],
    }


def test_s12_separate_hats_are_resolved_from_c655_without_rights_union(tmp_path, monkeypatch):
    c655, registry, db, admin = _native(tmp_path, monkeypatch)
    first = _mandate("S12-HAT-A", jurisdiction="jurisdiction:alpha", rights=["review_alpha"])
    second = _mandate("S12-HAT-B", jurisdiction="jurisdiction:beta", rights=["review_beta"])
    _stage(c655, registry, db, admin, first, "s12-stage-alpha-nonce")
    _stage(c655, registry, db, admin, second, "s12-stage-beta-nonce")

    alpha = resolve_c655_candidate_hat(db_path=str(db), mandate_id=first["mandate_id"],
        identity="actor:shared", function="reviewer", jurisdiction="jurisdiction:alpha",
        operation="review_alpha")
    denied = resolve_c655_candidate_hat(db_path=str(db), mandate_id=first["mandate_id"],
        identity="actor:shared", function="reviewer", jurisdiction="jurisdiction:alpha",
        operation="review_beta")
    assert alpha["status"] == "CANDIDATE_CASQUETTE_BOUND_NOT_ACTIVE"
    assert alpha["rights"] == ["review_alpha"]
    assert alpha["recognized_authority"] is False
    assert denied["status"] == "HOLD"
    assert "MANDATE_OPERATION_MISMATCH" in denied["blockers"]
    assert second["rights"] == ["review_beta"]


def test_s12_context_handoff_is_bound_to_one_jurisdiction_and_reverified_from_c655(tmp_path, monkeypatch):
    c655, registry, db, admin = _native(tmp_path, monkeypatch)
    mandate = _mandate("S12-HANDOFF", jurisdiction="jurisdiction:alpha", rights=["review_alpha"])
    _stage(c655, registry, db, admin, mandate, "s12-stage-handoff")
    hat = resolve_c655_candidate_hat(db_path=str(db), mandate_id=mandate["mandate_id"],
        identity="actor:shared", function="reviewer", jurisdiction="jurisdiction:alpha",
        operation="review_alpha")
    handoff = prepare_constitutional_context_handoff(context_input=_context("jurisdiction:alpha", mandate["mandate_id"]),
        required_scope="scope:review", c655_hat_context=hat)
    verified = verify_constitutional_context_handoff(db_path=str(db), handoff=handoff,
        context_input=_context("jurisdiction:alpha", mandate["mandate_id"]), required_scope="scope:review")
    assert handoff["status"] == "CANDIDATE_CONTEXT_BOUND_NOT_AUTHORITY_RECOGNIZED"
    assert verified["status"] == "CANDIDATE_CONTEXT_HANDOFF_REVERIFIED_NOT_AUTHORIZING"
    assert handoff["cognitive_patrimony_merged"] is False
    assert handoff["cross_jurisdiction_flow_permitted"] is False

    divergent = dict(handoff)
    divergent["jurisdiction_ref"] = "jurisdiction:beta"
    result = verify_constitutional_context_handoff(db_path=str(db), handoff=divergent,
        context_input=_context("jurisdiction:alpha", mandate["mandate_id"]), required_scope="scope:review")
    assert result["status"] == "HOLD"
    assert result["reason"] == "CONSTITUTIONAL_CONTEXT_HANDOFF_STALE_OR_DIVERGENT"

    wrong_action = prepare_constitutional_context_handoff(
        context_input={**_context("jurisdiction:alpha", mandate["mandate_id"]),
                       "requested_action_ref": "review_beta"},
        required_scope="scope:review", c655_hat_context=hat)
    assert wrong_action["status"] == "HOLD"
    assert wrong_action["reason"] == "CONSTITUTIONAL_CONTEXT_C655_OPERATION_MISMATCH"


def test_s12_organization_family_is_descriptive_and_keeps_individual_authority_separate():
    organization = _mandate("S12-ORG", jurisdiction="jurisdiction:org", rights=["review_org"],
                            family="ORGANIZATIONAL", principal="ORGANIZATION")
    assert organization["authority_family"] == "ORGANIZATIONAL"
    assert organization["principal_kind"] == "ORGANIZATION"
    assert organization["authorizing"] is False
    invalid = dict(organization, authority_family="SUPREME_UNIVERSAL")
    assert extension.validate_candidate_mandate(invalid)["valid"] is False


def test_s12_passive_signal_cannot_open_active_hold_without_c875_resolution():
    from scripts.obsidia_constitutional_jurisdiction_v1 import (
        prepare_passive_signal, prepare_scoped_active_hold_candidate,
    )

    signal = prepare_passive_signal(signal_id="signal:s12", source_ref="actor:shared",
        jurisdiction_ref="jurisdiction:alpha", subject_ref="action:review",
        evidence_refs=["fixture:signal"], source_kind="INDIVIDUAL")
    c875_inputs = {"mandate_records": [], "c675_request": None,
        "c675_anchor_verification": None, "g4q_evidence": None,
        "genesis_transition": None, "origin_authority": None,
        "identity": "actor:shared", "function": "reviewer",
        "jurisdiction": "jurisdiction:alpha", "operation": "SUSPEND_ACTION"}
    result = prepare_scoped_active_hold_candidate(signal=signal, c875_inputs=c875_inputs,
        mission_id="mission:s12", reason="candidate concern", question_for_human="review",
        native_hold_type="SUSPEND_ACTION", evidence_refs=["fixture:hold"])
    assert signal["instruction_authority"] is False
    assert result["status"] == "HOLD"
    assert result["native_hold_opened"] is False
    assert result["native_write_performed"] is False


def test_s12_cli_emits_candidate_context_without_authority(tmp_path, monkeypatch, capsys):
    c655, registry, db, admin = _native(tmp_path, monkeypatch)
    mandate = _mandate("S12-CLI", jurisdiction="jurisdiction:alpha", rights=["review_alpha"])
    _stage(c655, registry, db, admin, mandate, "s12-stage-cli-nonce")
    context_path = tmp_path / "context.json"
    output_path = tmp_path / "context-handoff.json"
    context_path.write_text(json.dumps(_context("jurisdiction:alpha", mandate["mandate_id"])), encoding="utf-8")
    from scripts.obsidia_p1_admin_cli_v1 import main

    assert main(["founder", "mandate-context-review", "--db", str(db),
        "--mandate-id", mandate["mandate_id"], "--identity", "actor:shared",
        "--function", "reviewer", "--jurisdiction", "jurisdiction:alpha",
        "--operation", "review_alpha", "--context", str(context_path),
        "--required-scope", "scope:review", "--output", str(output_path)]) == 0
    saved = json.loads(output_path.read_text(encoding="utf-8"))
    assert saved["status"] == "CANDIDATE_CONTEXT_BOUND_NOT_AUTHORITY_RECOGNIZED"
    assert saved["execution_authorized"] is False
    assert "candidate_artifact_path" in capsys.readouterr().out


def test_s12_cognitive_bridge_consumes_native_c655_hat_and_holds_before_memory(tmp_path, monkeypatch):
    c655, registry, db, admin = _native(tmp_path, monkeypatch)
    mandate = _mandate("S12-BRIDGE", jurisdiction="jurisdiction:alpha", rights=["review_alpha"])
    _stage(c655, registry, db, admin, mandate, "s12-stage-bridge-nonce")
    from scripts.obsidia_cognitive_runtime_bridge_v1 import run_isolated_cognitive_p1_pipeline

    result = run_isolated_cognitive_p1_pipeline(
        {"observation": "synthetic only"}, isolated_m1_root=tmp_path / "isolated-m1",
        operation_context=_context("jurisdiction:alpha", mandate["mandate_id"]),
        c655_authority_request={"db_path": str(db), "mandate_id": mandate["mandate_id"],
            "identity": "actor:shared", "function": "reviewer",
            "jurisdiction": "jurisdiction:alpha", "operation": "review_alpha"})
    assert result["status"] == "HOLD"
    assert result["native_memory_written"] is False
    assert result["provisional_experience_created"] is False


def test_s12_os2_capability_consumer_rebinds_c655_context_but_keeps_permission_hold(tmp_path, monkeypatch):
    c655, registry, db, admin = _native(tmp_path, monkeypatch)
    mandate = _mandate("S12-OS2", jurisdiction="jurisdiction:alpha", rights=["mcp:weather"])
    _stage(c655, registry, db, admin, mandate, "s12-stage-os2-nonce")
    from scripts.obsidia_os_authority_bindings_v1 import bind_mcp_capability_observation

    context = _context("jurisdiction:alpha", mandate["mandate_id"])
    context["capability_ref"] = "capability:mcp:weather"
    context["requested_action_ref"] = "mcp:weather"
    native = {"tool_name": "weather", "risk_level": "LOW", "access_granted": True,
              "permission_required": False, "reason": "capability_available"}
    result = bind_mcp_capability_observation(native_access_result=native,
        actor_ref="actor:shared", operation_ref="mcp:weather", provenance_ref="provenance:os2",
        constitutional_context=context,
        c655_authority_request={"db_path": str(db), "mandate_id": mandate["mandate_id"],
            "identity": "actor:shared", "function": "reviewer",
            "jurisdiction": "jurisdiction:alpha", "operation": "mcp:weather"})
    assert result["status"] == "HOLD"
    assert result["permission_granted"] is False
    assert result["c655_authority_candidate"]["recognized_authority"] is False
    assert result["c655_authority_candidate"]["c655_registered"] is False


def test_s12_c875_rejects_ambiguous_leaf_for_one_identity_function_and_jurisdiction(tmp_path, monkeypatch):
    c655, registry, db, admin = _native(tmp_path, monkeypatch)
    first = _mandate("S12-AMBIGUOUS-A", jurisdiction="jurisdiction:alpha", rights=["review_alpha"])
    second = _mandate("S12-AMBIGUOUS-B", jurisdiction="jurisdiction:alpha", rights=["review_alpha"])
    _stage(c655, registry, db, admin, first, "s12-stage-ambiguous-a")
    _stage(c655, registry, db, admin, second, "s12-stage-ambiguous-b")
    records = [extension.read_candidate_mandate(db, first["mandate_id"]),
               extension.read_candidate_mandate(db, second["mandate_id"])]
    from scripts.obsidia_p1_vertical_convergence_v1 import resolve_c875_mandate_chain

    result = resolve_c875_mandate_chain(mandate_records=records, c675_request=None,
        c675_anchor_verification=None, g4q_evidence=None, genesis_transition=None,
        origin_authority=None, identity="actor:shared", function="reviewer",
        jurisdiction="jurisdiction:alpha", operation="review_alpha")
    assert result["status"] == "HOLD"
    assert "REQUESTED_MANDATE_AMBIGUOUS_FOR_IDENTITY_FUNCTION_JURISDICTION" in result["blockers"]
    assert result["mandate_id"] is None
    assert result["authority_granted"] is False


def test_s12_context_handoff_reaches_native_sigma_kx108_chain_without_authorizing(tmp_path, monkeypatch):
    c655, registry, db, admin = _native(tmp_path, monkeypatch)
    mandate = _mandate("S12-VERTICAL", jurisdiction="jurisdiction:alpha", rights=["observe"])
    _stage(c655, registry, db, admin, mandate, "s12-stage-vertical-nonce")
    hat = resolve_c655_candidate_hat(db_path=str(db), mandate_id=mandate["mandate_id"],
        identity="actor:shared", function="reviewer", jurisdiction="jurisdiction:alpha",
        operation="observe")
    handoff = prepare_constitutional_context_handoff(
        context_input={**_context("jurisdiction:alpha", mandate["mandate_id"]),
                       "requested_action_ref": "observe"},
        required_scope="scope:review", c655_hat_context=hat)
    from sigma.contracts import AgentVote, DomainAggregate
    from scripts.obsidia_p1_vertical_convergence_v1 import evaluate_contextual_rule_vertical_chain

    rule = {"rule_id": "lab:s12:review", "version": "1.0.0",
        "constitutional_refs": ["article:30", "article:62"],
        "jurisdiction_ref": "jurisdiction:alpha", "applicable_scope": "scope:review",
        "preconditions": [{"field": "actor", "op": "PRESENT"}],
        "rights": ["observe"], "duties": ["review"], "limits": ["no-execution"],
        "origin_authority_ref": "authority:pending", "effect": "REQUIRE_REVIEW"}
    vote = AgentVote(agent_id="s12-synthetic-voter", domain="tooling_build",
        proposed_verdict="AUTHORIZE", confidence=1.0, rule_id=rule["rule_id"],
        rule_version=rule["version"], measure_valid=True, measure_provenance="s12-lab",
        measure_age_s=0.0, observed_value=0.0)
    aggregate = DomainAggregate(domain="tooling_build", agent_votes=[vote],
        market_verdict="AUTHORIZE", confidence=1.0)
    result = evaluate_contextual_rule_vertical_chain(
        rule=rule, rule_context={"actor": "synthetic", "actor_ref": "actor:shared",
            "action_ref": "observe", "jurisdiction_ref": "jurisdiction:alpha",
            "scope_ref": "scope:review"},
        context_input=_context("jurisdiction:alpha", mandate["mandate_id"]),
        required_scope="scope:review", mandate=None, operation="observe",
        sigma_aggregate=aggregate, mode="laboratory",
        constitutional_context_handoff=handoff,
        c875_inputs={"mandate_records": [], "c675_request": None,
            "c675_anchor_verification": None, "g4q_evidence": None,
            "genesis_transition": None, "origin_authority": None,
            "identity": "actor:shared", "function": "reviewer",
            "jurisdiction": "jurisdiction:alpha", "operation": "observe"})
    assert result["constitutional_context_handoff"]["context_handoff_sha256"] == handoff["context_handoff_sha256"]
    assert result["c875_mandate_resolution"]["status"] == "HOLD"
    assert result["sigma_kx108_gate"]["gate"] == "HOLD"
    assert result["writer_invoked"] is False
    assert result["execution_authorized"] is False
