from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import subprocess

from cryptography.hazmat.primitives.asymmetric import ed25519

from scripts import obsidia_p1_authority_registry_extension_v1 as extension
from scripts.obsidia_founder_genesis_candidate_v1 import prepare_authority_mandate


def _c655_lab(tmp_path, monkeypatch):
    monkeypatch.setattr(extension, "G4Q_LAB_ROOT", tmp_path)
    from scripts.obsidia_p1_genesis_g4q_v1 import C675_ROOT

    c655 = extension._native_module("s13_c655_registry", C675_ROOT / "src" / "g4q_lab_registry.py")
    issuer = ed25519.Ed25519PrivateKey.generate()
    admin = ed25519.Ed25519PrivateKey.generate()
    receipt = ed25519.Ed25519PrivateKey.generate()
    trust = c655.LabTrustContext("S13-LAB-ISSUER", issuer.public_key(),
        "S13-LAB-ADMIN", admin.public_key(), receipt, lab_only=True)
    db = tmp_path / "s13-c655-lab.sqlite"
    registry = c655.G4QLabRegistry(db, trust)
    signer = extension._native_module("s13_c655_signer", C675_ROOT / "src" / "g4q_lab_registry.py")
    return c655, signer, registry, db, admin


def _stage(c655, signer, registry, db, admin, mandate, nonce):
    from scripts.obsidia_p1_genesis_g4q_v1 import C675_ROOT

    signer = extension._native_module("s13_c655_signer_reload", C675_ROOT / "src" / "g4q_lab_registry.py")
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


def _mandate(mid, holder, function, jurisdiction, rights):
    return prepare_authority_mandate(
        mandate_id=mid, holder_id=holder, function=function, jurisdiction=jurisdiction,
        rights=rights, duties=["preserve_confidentiality"], limits=["no_execution"],
        origin_authority_ref="authority:lab-root", source_declaration_sha256="d" * 64,
        provenance_refs=["fixture:s13-lab"], delegable_rights=[], delegation_conditions=[],
        valid_from_utc="2026-01-01T00:00:00Z", expires_utc="2030-01-01T00:00:00Z",
        authority_family="FUNCTIONAL", principal_kind="INDIVIDUAL")


def test_s13_cross_jurisdiction_flow_binds_both_c655_mandates_without_transmission(tmp_path, monkeypatch):
    c655, signer, registry, db, admin = _c655_lab(tmp_path, monkeypatch)
    src = _mandate("S13-SRC", "actor:source", "function:sender", "jurisdiction:source",
                   ["information:transmit"])
    dst = _mandate("S13-DST", "actor:destination", "function:receiver", "jurisdiction:destination",
                   ["entitlement:work-product"])
    _stage(c655, signer, registry, db, admin, src, "s13-source-stage")
    _stage(c655, signer, registry, db, admin, dst, "s13-destination-stage")
    from scripts.obsidia_p1_vertical_convergence_v1 import evaluate_c655_linked_information_flow

    result = evaluate_c655_linked_information_flow(
        source_authority_request={"db_path": str(db), "mandate_id": "S13-SRC",
            "identity": "actor:source", "function": "function:sender",
            "jurisdiction": "jurisdiction:source", "operation": "information:transmit"},
        destination_authority_request={"db_path": str(db), "mandate_id": "S13-DST",
            "identity": "actor:destination", "function": "function:receiver",
            "jurisdiction": "jurisdiction:destination", "operation": "entitlement:work-product"},
        information_class="WORK_PRODUCT", purpose_ref="purpose:review",
        source_obligations="SATISFIED", destination_entitlement_ref="entitlement:work-product",
        consent_or_basis_ref="basis:fixture-only", provenance_ref="provenance:s13-lab",
        mode="laboratory")
    assert result["status"] == "LAB_C655_FLOW_SHAPE_MATCH_NOT_TRANSMITTED"
    assert result["data_transferred"] is False
    assert result["persistent_learning_permitted"] is False
    assert result["rights_union_performed"] is False
    assert result["recognized_authority"] is False
    assert result["authorization_admissible"] is False
    assert len(result["flow_binding_sha256"]) == 64

    production = evaluate_c655_linked_information_flow(
        source_authority_request={"db_path": str(db), "mandate_id": "S13-SRC",
            "identity": "actor:source", "function": "function:sender",
            "jurisdiction": "jurisdiction:source", "operation": "information:transmit"},
        destination_authority_request={"db_path": str(db), "mandate_id": "S13-DST",
            "identity": "actor:destination", "function": "function:receiver",
            "jurisdiction": "jurisdiction:destination", "operation": "entitlement:work-product"},
        information_class="WORK_PRODUCT", purpose_ref="purpose:review",
        source_obligations="SATISFIED", destination_entitlement_ref="entitlement:work-product",
        consent_or_basis_ref="basis:fixture-only", provenance_ref="provenance:s13-lab")
    assert production["status"] == "HOLD"
    assert production["reason"] == "C875_SOURCE_AND_DESTINATION_RESOLUTION_REQUIRED"


def test_s13_os_layer_context_binds_os_responsibility_and_c655_scope(tmp_path, monkeypatch, capsys):
    c655, signer, registry, db, admin = _c655_lab(tmp_path, monkeypatch)
    mandate = _mandate("S13-OS0", "actor:builder", "function:builder", "jurisdiction:build",
                       ["operation:plan"])
    _stage(c655, signer, registry, db, admin, mandate, "s13-os0-stage-nonce")
    from scripts.obsidia_os_authority_bindings_v1 import bind_native_layer_context

    context = {"actor_ref": "actor:builder", "declared_identity_ref": "actor:builder",
        "identity_state": "DECLARED_UNVERIFIED", "identity_evidence_refs": [],
        "function_ref": "function:builder", "active_hat_ref": "S13-OS0",
        "jurisdiction_ref": "jurisdiction:build", "domain_ref": "domain:runtime",
        "requested_action_ref": "operation:plan", "capability_ref": "capability:build_plan",
        "habilitation_ref": "S13-OS0", "provenance_ref": "provenance:s13-test",
        "information_class": "WORK_PRODUCT", "purpose_ref": "purpose:plan",
        "obligation_refs": ["obligation:preserve_wip"], "limit_refs": ["limit:no_execute"],
        "competent_authority_ref": "authority:lab-root", "evidence_refs": ["fixture:s13"]}
    result = bind_native_layer_context(os_id="OS0", context_input=context,
        required_scope="BUILD_PLAN_CANDIDATE", c655_authority_request={
            "db_path": str(db), "mandate_id": "S13-OS0", "identity": "actor:builder",
            "function": "function:builder", "jurisdiction": "jurisdiction:build",
            "operation": "operation:plan"})
    assert result["status"] == "OS_CONTEXT_BOUND_NOT_AUTHORIZING"
    assert result["layer_responsibility"] == "ENGINE"
    assert result["c655_authority_candidate"]["recognized_authority"] is False
    assert result["execution_authorized"] is False

    context_path = tmp_path / "os0-context.json"
    request_path = tmp_path / "os0-c655-request.json"
    context_path.write_text(json.dumps(context), encoding="utf-8")
    request_path.write_text(json.dumps({"db_path": str(db), "mandate_id": "S13-OS0",
        "identity": "actor:builder", "function": "function:builder",
        "jurisdiction": "jurisdiction:build", "operation": "operation:plan"}), encoding="utf-8")
    from scripts.obsidia_build import main as build_main
    assert build_main(["candidate build plan", "--constitutional-context", str(context_path),
        "--c655-authority-request", str(request_path)]) == 0
    assert "OS_CONTEXT_BOUND_NOT_AUTHORIZING" in capsys.readouterr().out


def test_s14_governance_cli_transmits_os4_context_to_native_consumer(tmp_path, monkeypatch):
    c655, signer, registry, db, admin = _c655_lab(tmp_path, monkeypatch)
    mandate = _mandate("S14-OS4", "actor:translator", "function:os4_translation",
        "jurisdiction:translation", ["action:translate_untrusted_observation"])
    _stage(c655, signer, registry, db, admin, mandate, "s14-os4-stage-nonce")
    observation = {"domain": "agriculture_irrigation", "metric": "soil_moisture",
        "dimension": "relative_humidity", "value": 12, "unit": "percent",
        "evidence_ref": "fixture:s14-os4"}
    context = {"actor_ref": "actor:translator", "declared_identity_ref": "actor:translator",
        "identity_state": "DECLARED_UNVERIFIED", "identity_evidence_refs": [],
        "function_ref": "function:os4_translation", "active_hat_ref": "S14-OS4",
        "jurisdiction_ref": "jurisdiction:translation",
        "domain_ref": "domain:agriculture_irrigation",
        "requested_action_ref": "action:translate_untrusted_observation",
        "capability_ref": "capability:os4_translate_only", "habilitation_ref": "S14-OS4",
        "provenance_ref": "fixture:s14-os4", "information_class": "UNKNOWN_UNTRUSTED",
        "purpose_ref": "purpose:canonical_measure_candidate",
        "obligation_refs": ["obligation:preserve_source_value"],
        "limit_refs": ["limit:no_measure_qualification", "limit:no_execution"],
        "competent_authority_ref": "authority:lab-root", "evidence_refs": ["fixture:s14-os4"]}
    registry_payload = {"schema": "OBSIDIA_OS4_MAPPING_REGISTRY_V1", "registry_version": "1",
        "decision_authority": "KX108_ONLY", "mappings": [{
            "domain": "agriculture_irrigation", "metric": "soil_moisture",
            "dimension": "relative_humidity", "source_unit": "percent",
            "canonical_unit": "ratio", "scale": "0.01", "mapping_ref": "candidate:s14",
            "version": "1", "issuer_ref": None, "qualification_ref": None,
            "revocation_ref": None}]}
    payload = {"observation": observation, "registry": registry_payload,
        "constitutional_context": context,
        "c655_authority_request": {"db_path": str(db), "mandate_id": "S14-OS4",
            "identity": "actor:translator", "function": "function:os4_translation",
            "jurisdiction": "jurisdiction:translation",
            "operation": "action:translate_untrusted_observation"}}
    from obsidia_governance_cli_v1 import dispatch_command
    result = dispatch_command("os4-registry-evaluate", payload=payload)
    assert result["status"] == "HOLD"
    context_result = result["os4_result"]["constitutional_jurisdiction_context"]
    assert context_result["native_context_supplied"] is True
    assert context_result["c655_authority_candidate_consumed"] is True
    assert context_result["canonical_translation_authorized"] is False
    assert result["os4_result"]["trust_verified"] is False
    assert result["execution_authorized"] is False


def test_s13_transaction_spine_names_guard_flow_and_recovery_stages():
    from scripts.obsidia_p1_vertical_convergence_v1 import build_transaction_evidence_spine

    result = build_transaction_evidence_spine([])
    assert result["status"] == "STRUCTURE_VALID_CANDIDATE"
    assert {"C655_REGISTRAR_EVENT", "C675_ANCHOR", "C875_AUTHORITY_RESOLUTION",
            "JURISDICTION_FLOW", "GUARD_DECISION", "BINDER_PREPARATION",
            "WRITER_WAL", "ROLLBACK_OR_RECOVERY"}.issubset(set(result["missing_stages"]))
    assert result["evidence_fabricated"] is False
    assert result["execution_authorized"] is False


def test_s13_native_active_hold_storage_runs_only_in_temporary_lab(tmp_path):
    from scripts import obsidia_bounded_mission_v0 as mission
    work_unit = mission._WU

    repo = tmp_path / "lab-repo"
    repo.mkdir()
    subprocess.run(["git", "init", str(repo)], check=True, capture_output=True, text=True)
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=Lab", "-c",
                    "user.email=lab@example.invalid", "commit", "--allow-empty", "-m", "lab"],
                   check=True, capture_output=True, text=True)
    base = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], check=True,
                          capture_output=True, text=True).stdout.strip()
    wt_path = tmp_path / "lab-worktree"
    created = work_unit.create_isolated_work_unit(repo_root=repo, base_sha=base,
        branch_name="p1-s13-hold-lab", worktree_path=wt_path,
        work_unit_id="p1-s13-hold-lab", main_worktree_path=repo)
    assert created["status"] == work_unit.WORK_UNIT_CREATED
    mission_root = tmp_path / "mission-store"
    created_mission = mission.create_bounded_mission(
        objective="isolated native HOLD-path exercise", repository_identity="temporary-lab-repo",
        canonical_base_sha=base, branch_name="p1-s13-hold-lab", worktree_path=wt_path,
        main_worktree_path=repo,
        scope={"allowed_operation_shapes": ["APPLY_CANDIDATE_PATCH"],
               "allowed_target_paths": ["fixture.txt"], "max_actions": 1,
               "max_retries_per_action": 0},
        human_mandate_reference="fixture:s13-non-authorizing-lab",
        mission_store_dir=mission_root, created_by="LAB_FIXTURE")
    assert created_mission["status"] == mission.STATUS_MISSION_CREATED
    bound = mission.bind_work_unit(mission_id=created_mission["mission_id"],
        work_unit=created["work_unit"], mission_store_dir=mission_root)
    assert bound["status"] == mission.STATUS_WORKTREE_BOUND, bound
    opened = mission.open_mission_hold(mission_id=created_mission["mission_id"],
        hold_type="SECURITY_OR_PROTECTED_BOUNDARY", reason="lab hold reason",
        question_for_human="lab review question", evidence_refs=["fixture:s13-hold"],
        bounded_options=["MAINTAIN_HOLD", "REQUEST_MORE_EVIDENCE"],
        action_ref={"source": "fixture:s13"}, mission_store_dir=mission_root,
        hold_store_dir=tmp_path / "hold-store")
    assert opened["status"] == mission.STATUS_HOLD_OPENED
    projection = mission.project_mission(mission_id=created_mission["mission_id"],
        mission_store_dir=mission_root, hold_store_dir=tmp_path / "hold-store")
    assert projection["current_state"] == mission.S_HELD
    assert opened["hold_resolution_cannot_mutate_target"] is True
    assert (tmp_path / "hold-store" / f"{opened['hold_id']}.json").is_file()
    assert str(tmp_path).lower() in str(wt_path).lower()


def test_s13_os4_binds_supplied_context_to_exact_observation():
    from obsidia_os4_registry_sigma_bridge_v1 import evaluate_os4_registry_sigma_readonly

    observation = {"domain": "agriculture_irrigation", "metric": "soil_moisture",
        "dimension": "relative_humidity", "value": 12, "unit": "percent",
        "evidence_ref": "local:unattested"}
    registry = {"schema": "OBSIDIA_OS4_MAPPING_REGISTRY_V1", "registry_version": "1",
        "decision_authority": "KX108_ONLY", "mappings": [{
            "domain": "agriculture_irrigation", "metric": "soil_moisture",
            "dimension": "relative_humidity", "source_unit": "percent",
            "canonical_unit": "ratio", "scale": "0.01", "mapping_ref": "candidate:001",
            "version": "1", "issuer_ref": None, "qualification_ref": None,
            "revocation_ref": None}]}
    context = {"actor_ref": "actor:unknown_external_measurement_source",
        "declared_identity_ref": None, "identity_state": "NOT_PROVIDED",
        "identity_evidence_refs": [], "function_ref": "function:os4_translation",
        "active_hat_ref": "hat:os4_translate_readonly",
        "jurisdiction_ref": "jurisdiction:unknown_external_source",
        "domain_ref": "domain:agriculture_irrigation",
        "requested_action_ref": "action:translate_untrusted_observation",
        "capability_ref": "capability:os4_translate_only", "habilitation_ref": None,
        "provenance_ref": "local:unattested", "information_class": "UNKNOWN_UNTRUSTED",
        "purpose_ref": "purpose:canonical_measure_candidate",
        "obligation_refs": ["obligation:preserve_source_value", "obligation:no_authority_inference"],
        "limit_refs": ["limit:no_measure_qualification", "limit:no_execution"],
        "competent_authority_ref": None, "evidence_refs": ["local:unattested"]}
    result = evaluate_os4_registry_sigma_readonly(observation, registry,
        constitutional_context=context)
    assert result["status"] == "CANDIDATE_ONLY"
    assert result["constitutional_jurisdiction_context"]["native_context_supplied"] is True
    assert result["constitutional_jurisdiction_context"]["information_flow_qualified"] is False
    assert result["kx108_gate"] == "HOLD"
    assert result["execution_authorized"] is False

    mismatch = evaluate_os4_registry_sigma_readonly(observation, registry,
        constitutional_context={**context, "provenance_ref": "other:source"})
    assert mismatch["status"] == "HOLD"
    assert mismatch["reason"] == "OS4_CONTEXT_OBSERVATION_BINDING_MISMATCH"


def test_s13_os3_does_not_send_text_to_unrecognized_remote_domain():
    from periphery.agents.agent_obsidure import OSTradClient

    result = OSTradClient(api_base="https://translation.example.invalid").translate_and_build_ir(
        "synthetic public test phrase", session_id="s13-no-remote")
    assert result.source.startswith("OFFLINE")
    assert result.constitutional_binding_error == "OS3_REMOTE_FLOW_AUTHORITY_NOT_RECOGNIZED"


def test_s13_os3_consumes_candidate_authority_and_keeps_remote_transfer_held(tmp_path, monkeypatch):
    c655, signer, registry, db, admin = _c655_lab(tmp_path, monkeypatch)
    mandate = _mandate("S13-OS3", "actor:reviewer", "function:reverse",
                       "jurisdiction:local", ["action:translate_reverse"])
    _stage(c655, signer, registry, db, admin, mandate, "s13-os3-stage-nonce")
    from periphery.agents.agent_obsidure import OSTradClient

    context = {"actor_ref": "actor:reviewer", "declared_identity_ref": "actor:reviewer",
        "identity_state": "DECLARED_UNVERIFIED", "identity_evidence_refs": [],
        "function_ref": "function:reverse", "active_hat_ref": "S13-OS3",
        "jurisdiction_ref": "jurisdiction:local", "domain_ref": "domain:translation",
        "requested_action_ref": "action:translate_reverse", "capability_ref": "capability:os3",
        "habilitation_ref": "S13-OS3", "provenance_ref": "provenance:s13-os3",
        "information_class": "PUBLIC", "purpose_ref": "purpose:translation",
        "obligation_refs": ["obligation:preserve-provenance"],
        "limit_refs": ["limit:advisory-only"], "competent_authority_ref": None,
        "evidence_refs": ["fixture:s13-os3"]}
    result = OSTradClient(api_base="https://translation.example.invalid").translate_and_build_ir(
        "synthetic public test phrase", session_id="s13-bound-os3",
        constitutional_context=context, c655_authority_request={
            "db_path": str(db), "mandate_id": "S13-OS3", "identity": "actor:reviewer",
            "function": "function:reverse", "jurisdiction": "jurisdiction:local",
            "operation": "action:translate_reverse"})
    assert result.constitutional_binding["status"] == "OS_CONTEXT_BOUND_NOT_AUTHORIZING"
    assert result.constitutional_binding["c655_authority_candidate"]["recognized_authority"] is False
    assert result.constitutional_binding_error == "OS3_REMOTE_FLOW_AUTHORITY_NOT_RECOGNIZED"
    # An explicit constitutional binding that is not recognized keeps this
    # dependent translation on HOLD; it must not fall through to local
    # translation after the remote authority check fails.
    assert result.source == "HOLD"
    assert result.intent == ""
    assert result.risk_flags == []


def test_s13_native_update_binds_context_into_unsigned_pre_request_without_authorizing(tmp_path, monkeypatch):
    c655, signer, registry, db, admin = _c655_lab(tmp_path / "authority-store", monkeypatch)
    mandate = _mandate("S13-PRE", "actor:builder", "function:builder", "jurisdiction:build",
                       ["UPDATE_TARGET_FROM_SOURCE"])
    _stage(c655, signer, registry, db, admin, mandate, "s13-pre-stage-nonce")
    from apps.obsidia_api.brody_desired_state_planner import DesiredTargetState
    from periphery.agents.obsidure_repair_contract import RepairRequest
    from scripts.obsidia_governed_build_convergence_v1 import evaluate_native_update

    target_path = "periphery/existing_native_probe.py"
    target = tmp_path / "repo" / target_path
    target.parent.mkdir(parents=True)
    target.write_text('class Calibrator:\n    def calibrate(self, value: str) -> str:\n        return "OLD"\n', encoding="utf-8")
    repo = tmp_path / "repo"
    subprocess.run(["git", "init", "-b", "s13-native-update"], cwd=repo,
        check=True, capture_output=True, text=True)
    subprocess.run(["git", "-c", "user.name=Lab", "-c", "user.email=lab@example.invalid",
        "add", target_path], cwd=repo, check=True, capture_output=True, text=True)
    subprocess.run(["git", "-c", "user.name=Lab", "-c", "user.email=lab@example.invalid",
        "commit", "-m", "s13 lab fixture"], cwd=repo, check=True, capture_output=True, text=True)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local-app-data"))
    request = RepairRequest(origin="BRODY", objective="update one isolated candidate fixture",
        failure_mode="SEMANTIC_REPAIR_REQUIRED", repo_targets=[target_path],
        summary="Synthetic S13 PRE context binding")
    desired = DesiredTargetState(path=target_path, classes=[{"name": "Calibrator", "methods": [{
        "name": "calibrate", "args": [{"name": "self", "annotation": ""},
        {"name": "value", "annotation": "str"}], "returns": "str",
        "body": [{"kind": "RETURN", "expr": {"kind": "CONSTANT", "value": "NEW"}}]}]}])
    context = {"actor_ref": "actor:builder", "declared_identity_ref": "actor:builder",
        "identity_state": "DECLARED_UNVERIFIED", "identity_evidence_refs": [],
        "function_ref": "function:builder", "active_hat_ref": "S13-PRE",
        "jurisdiction_ref": "jurisdiction:build", "domain_ref": "domain:runtime",
        "requested_action_ref": "UPDATE_TARGET_FROM_SOURCE", "capability_ref": "capability:build-update",
        "habilitation_ref": "S13-PRE", "provenance_ref": "provenance:s13-pre",
        "information_class": "WORK_PRODUCT", "purpose_ref": "purpose:prepare-update",
        "obligation_refs": ["obligation:preserve-target"], "limit_refs": ["limit:no-real-write"],
        "competent_authority_ref": "authority:lab-root", "evidence_refs": ["fixture:s13-pre"]}
    result = evaluate_native_update(repair_request=request, desired_state=desired,
        repo_root=repo, session_id="s13-native-update-context",
        constitutional_context=context, c655_authority_request={
            "db_path": str(db), "mandate_id": "S13-PRE", "identity": "actor:builder",
            "function": "function:builder", "jurisdiction": "jurisdiction:build",
            "operation": "UPDATE_TARGET_FROM_SOURCE"})
    linked = result["constitutional_context_binding"]
    pre = result["kx108_pre"]
    assert linked["status"] == "OS_CONTEXT_BOUND_NOT_AUTHORIZING"
    assert linked["authority_recognized"] is False
    persisted_request = json.loads(Path(pre["approval_request"]["path"]).read_text(encoding="utf-8"))
    assert persisted_request["constitutional_context_binding"]["context_binding_sha256"] == linked["context_binding_sha256"]
    assert persisted_request["constitutional_context_consumed_by_kx108"] is False
    assert linked["effective_qualification"]["state"] == "UNQUALIFIED"
    qualification_sidecar = Path(pre["constitutional_qualification_binding_path"])
    persisted_qualification = json.loads(qualification_sidecar.read_text(encoding="utf-8"))
    assert persisted_qualification["binding"]["effective_qualification"]["state"] == "UNQUALIFIED"
    assert persisted_qualification["consumed_by_kx108"] is False
    assert result["obsidure_native"]["execution_authorized"] is False
    assert result["writer_post"]["governed_writer_invoked"] is False
    assert target.read_text(encoding="utf-8").endswith('return "OLD"\n')
