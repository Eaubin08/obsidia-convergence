from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
RUNTIME = ROOT / "assembly" / "g1_g2_runtime_v1"
DATA_PATH = ROOT / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_PRODUCT_BUILD05" / "BUILD05_DEMO_INPUT.json"
CLI = RUNTIME / "obsidia_product_authenticated_admin_v1.py"
AT = "2026-12-15T10:00:00Z"
sys.path.insert(0, str(RUNTIME))
from obsidia_product_client_identity_v1 import (  # noqa: E402
    InMemoryLabSessionStore, SyntheticLabIdentityProvider, verify_lab_identity,
)
from obsidia_product_authenticated_admin_v1 import (  # noqa: E402
    bind_identity_to_organization, make_synthetic_multi_org_envelope,
    native_candidate_submission, open_authenticated_lab_session,
    replay_authenticated_session, run_synthetic_demo, consult_authenticated_session,
)


def data():
    return json.loads(DATA_PATH.read_text(encoding="utf-8"))


def issue(provider, *, org="org:synthetic", actor="actor:ada", principal="principal:identity:ada", expires="2027-01-01T00:00:00Z", challenge=None, issued="2026-12-15T09:59:00Z"):
    return provider.issue(
        principal_ref=principal, principal_kind="NATURAL_PERSON", organization_refs=[org],
        actor_bindings=[{"organization_ref": org, "actor_ref": actor, "identity_ref": principal.removeprefix("principal:")}],
        audience="P1_BUILD06_LOCAL_ADMIN", issued_utc=issued, expires_utc=expires,
        challenge=challenge, proof_organization_ref=org,
    )


def crypto_context(provider, revoked=None):
    trust = provider.trust_context()
    revocation = provider.revocation_snapshot(
        revoked_principal_refs=revoked or [], issued_utc="2026-12-15T00:00:00Z", expires_utc="2030-01-01T00:00:00Z")
    return trust, revocation


def opened(envelope, provider, *, org="org:synthetic", actor="actor:ada", proof=None, at=AT, store=None):
    trust, revocation = crypto_context(provider)
    store = store or InMemoryLabSessionStore()
    result = open_authenticated_lab_session(envelope, proof=proof or issue(provider, org=org, actor=actor),
        trust_context=trust, revocation_snapshot=revocation, organization_ref=org, actor_ref=actor,
        reference_time_utc=at, qualification_mode=True, session_store=store)
    return result, store


def test_issuer_proof_yields_lab_only_identity_and_no_authority():
    provider = SyntheticLabIdentityProvider(); trust, rev = crypto_context(provider)
    result = verify_lab_identity(issue(provider), trust, rev, reference_time_utc=AT, qualification_mode=True)
    assert result["identity_status"] == "VERIFIED_LAB_IDENTITY"
    assert result["externally_verified_identity"] is False
    assert result["authority_granted"] is result["permission_granted"] is False


def test_missing_invalid_expired_and_untrusted_identity_are_distinct():
    provider = SyntheticLabIdentityProvider(); trust, rev = crypto_context(provider)
    assert verify_lab_identity(None, trust, rev, reference_time_utc=AT, qualification_mode=True)["identity_status"] == "UNKNOWN_IDENTITY"
    p = issue(provider); p["credential"] = {**p["credential"], "principal_ref": "principal:edited"}
    assert verify_lab_identity(p, trust, rev, reference_time_utc=AT, qualification_mode=True)["identity_status"] == "INVALID_IDENTITY"
    p = issue(provider, principal="principal:identity:expired", expires="2026-12-15T09:00:00Z", issued="2026-12-15T08:00:00Z")
    assert verify_lab_identity(p, trust, rev, reference_time_utc=AT, qualification_mode=True)["identity_status"] == "EXPIRED_IDENTITY"
    assert verify_lab_identity(issue(provider), {**trust, "issuer_ref": "lab:other"}, rev, reference_time_utc=AT, qualification_mode=True)["identity_status"] == "UNTRUSTED_ISSUER"


def test_revocation_snapshot_blocks_revoked_synthetic_principal():
    provider = SyntheticLabIdentityProvider(); p = issue(provider); trust, rev = crypto_context(provider, ["principal:identity:ada"])
    result = verify_lab_identity(p, trust, rev, reference_time_utc=AT, qualification_mode=True)
    assert result["identity_status"] == "REVOKED_IDENTITY"


def test_user_supplied_verified_flag_is_rejected_as_an_unrecognized_field():
    provider = SyntheticLabIdentityProvider(); trust, rev = crypto_context(provider)
    p = issue(provider); p["verified"] = True
    assert verify_lab_identity(p, trust, rev, reference_time_utc=AT, qualification_mode=True)["identity_status"] == "INVALID_IDENTITY"


def test_lab_proof_is_rejected_outside_qualification_mode():
    provider = SyntheticLabIdentityProvider(); trust, rev = crypto_context(provider)
    result = verify_lab_identity(issue(provider), trust, rev, reference_time_utc=AT, qualification_mode=False)
    assert result["identity_status"] == "LAB_PROOF_OUTSIDE_QUALIFICATION_CONTEXT"


def test_wrong_organization_cannot_open_another_tenant_session():
    envelope = make_synthetic_multi_org_envelope(data()); provider = SyntheticLabIdentityProvider()
    result, _ = opened(envelope, provider, org="org:synthetic-b", actor="actor:ada",
                       proof=issue(provider, org="org:synthetic", actor="actor:ada"))
    assert result["status"] == "ORGANIZATION_BINDING_HOLD"


def test_actor_assignment_binding_is_declarative_and_time_scoped():
    envelope = make_synthetic_multi_org_envelope(data()); provider = SyntheticLabIdentityProvider()
    proof = issue(provider, actor="actor:missing")
    trust, rev = crypto_context(provider)
    identity = verify_lab_identity(proof, trust, rev, reference_time_utc=AT, qualification_mode=True)
    binding = bind_identity_to_organization(identity, data=envelope["organization_contexts"]["org:synthetic"]["data"], organization_ref="org:synthetic", actor_ref="actor:missing", reference_time_utc=AT)
    assert binding["status"] == "AFFILIATION_UNKNOWN"
    result, _ = opened(envelope, provider, at="2028-01-02T00:00:00Z", proof=issue(provider, expires="2029-01-01T00:00:00Z"))
    assert result["organization_binding"]["status"] == "AFFILIATION_EXPIRED"


def test_session_expires_invalidates_and_is_snapshot_bound():
    envelope = make_synthetic_multi_org_envelope(data()); provider = SyntheticLabIdentityProvider()
    result, store = opened(envelope, provider); ref = result["session_reference_for_in_process_use"]
    snap = envelope["organization_contexts"]["org:synthetic"]["data"]["company_model_snapshot"]["snapshot_hash"]
    assert store.inspect_session(ref, organization_ref="org:synthetic", snapshot_reference="different", reference_time_utc=AT)["status"] == "SESSION_OBSOLETE"
    assert store.inspect_session(ref, organization_ref="org:synthetic", snapshot_reference=snap, reference_time_utc="2026-12-15T10:16:00Z")["status"] == "SESSION_EXPIRED"
    assert store.invalidate(ref)
    assert store.inspect_session(ref, organization_ref="org:synthetic", snapshot_reference=snap, reference_time_utc=AT)["status"] == "SESSION_INVALID"


def test_same_lab_proof_challenge_cannot_open_two_sessions_in_one_store():
    envelope = make_synthetic_multi_org_envelope(data()); provider = SyntheticLabIdentityProvider()
    proof = issue(provider, challenge="one-time-build06-challenge")
    first, store = opened(envelope, provider, proof=proof)
    assert first["status"] == "LAB_SESSION_OPEN"
    trust, rev = crypto_context(provider)
    second = open_authenticated_lab_session(envelope, proof=proof, trust_context=trust,
        revocation_snapshot=rev, organization_ref="org:synthetic", actor_ref="actor:ada",
        reference_time_utc=AT, qualification_mode=True, session_store=store)
    assert second["status"] == "SESSION_HOLD"
    assert second["session"]["reason"] == "IDENTITY_PROOF_REPLAYED"


def test_consultation_calls_build05_and_replay_is_documentarily_deterministic():
    envelope = make_synthetic_multi_org_envelope(data()); provider = SyntheticLabIdentityProvider()
    result, store = opened(envelope, provider); ref = result["session_reference_for_in_process_use"]
    request = {"operation": "mission", "mission_ref": "mission:admin-review", "actor_ref": "actor:ada"}
    first = consult_authenticated_session(envelope, session_store=store, session_ref=ref, organization_ref="org:synthetic", raw_request=request, reference_time_utc=AT)
    replay = replay_authenticated_session(envelope, session_store=store, session_ref=ref, organization_ref="org:synthetic", raw_request=request, reference_time_utc=AT)
    assert first["status"] == "LAB_FIXTURE_READ_ONLY_RESULT"
    assert first["client_receipt"]["request_reference"].startswith("request:build06:")
    assert replay["deterministic"] is True
    assert first["authority_granted"] is first["permission_granted"] is first["execution_authorized"] is False


def test_tenant_mission_resources_and_exports_stay_in_selected_context():
    result = run_synthetic_demo(data())
    case = next(x for x in result["scenarios"] if x["scenario"] == "H_duplicate_local_ids_isolated_by_tenant")
    assert case["selected_mission_present"] and case["foreign_mission_absent"]
    assert case["selected_resource_owner"] == "org:synthetic-b"


def test_native_parent_refusal_is_preserved_and_candidate_check_stays_hold():
    result = run_synthetic_demo(data())
    no_parent = next(x for x in result["scenarios"] if x["scenario"] == "K_missing_parent_native_refusal")
    with_parent = next(x for x in result["scenarios"] if x["scenario"] == "L_native_parent_candidate_and_C655_readonly_review")
    assert no_parent["observed_status"] == "EXPLICIT_PARENT_MANDATE_REQUIRED"
    assert with_parent["observed_status"] == "CANDIDATE_PREPARED"
    assert with_parent["c655_called"] and with_parent["c655_status"] == "UNQUALIFIED_HOLD"
    assert with_parent["candidate_only"] and not with_parent["permission_active"] and not with_parent["registry_mutated"]


def test_unsupported_operation_is_denied_before_build05():
    envelope = make_synthetic_multi_org_envelope(data()); provider = SyntheticLabIdentityProvider()
    result, store = opened(envelope, provider); ref = result["session_reference_for_in_process_use"]
    denied = consult_authenticated_session(envelope, session_store=store, session_ref=ref, organization_ref="org:synthetic", raw_request={"operation":"execute", "actor_ref":"actor:ada"}, reference_time_utc=AT)
    assert denied["status"] == "REVIEW_REQUIRED"
    assert denied["reason"] == "LAB_FIXTURE_OPERATION_NOT_IN_ALLOWLIST"


def test_input_is_not_mutated_and_outputs_are_json_serializable():
    source = data(); before = copy.deepcopy(source); report = run_synthetic_demo(source)
    assert source == before
    json.dumps(report, ensure_ascii=False, sort_keys=True, allow_nan=False)
    assert report["scenario_count"] == 18


def test_demo_cli_executes_real_subprocess_and_refuses_existing_output(tmp_path):
    out = tmp_path / "new-demo"
    p = subprocess.run([sys.executable, str(CLI), "demo", "--input", str(DATA_PATH), "--output-directory", str(out)], cwd=ROOT, text=True, capture_output=True, timeout=60)
    assert p.returncode == 0, p.stderr
    result = json.loads(p.stdout); assert result["scenario_count"] == 18
    assert (out / "BUILD06_DEMO_OBSERVED.json").is_file()
    p2 = subprocess.run([sys.executable, str(CLI), "demo", "--input", str(DATA_PATH), "--output-directory", str(out)], cwd=ROOT, text=True, capture_output=True, timeout=30)
    assert p2.returncode == 2 and "OUTPUT_DIRECTORY_EXISTS" in p2.stderr


def test_help_and_malformed_input_cli_paths_are_real(tmp_path):
    help_run = subprocess.run([sys.executable, str(CLI), "--help"], cwd=ROOT, text=True, capture_output=True, timeout=30)
    assert help_run.returncode == 0 and "consult" in help_run.stdout and "demo" in help_run.stdout
    missing = subprocess.run([sys.executable, str(CLI), "demo", "--input", str(tmp_path / "missing.json"), "--output-directory", str(tmp_path / "out")], cwd=ROOT, text=True, capture_output=True, timeout=30)
    assert missing.returncode == 2 and "INPUT_FILE_MISSING_OR_TOO_LARGE" in missing.stderr


def test_cli_authenticated_consult_subprocess(tmp_path):
    source = data(); envelope = make_synthetic_multi_org_envelope(source); provider = SyntheticLabIdentityProvider()
    proof = issue(provider); trust, rev = crypto_context(provider)
    paths = {"input": tmp_path/"input.json", "proof": tmp_path/"proof.json", "trust": tmp_path/"trust.json", "rev": tmp_path/"rev.json"}
    values = {"input": envelope, "proof": proof, "trust": trust, "rev": rev}
    for key, path in paths.items(): path.write_text(json.dumps(values[key]), encoding="utf-8")
    out = tmp_path/"receipt.json"
    p = subprocess.run([sys.executable, str(CLI), "consult", "--input", str(paths["input"]), "--proof", str(paths["proof"]), "--trust", str(paths["trust"]), "--revocation", str(paths["rev"]), "--organization", "org:synthetic", "--actor", "actor:ada", "--operation", "overview", "--at", AT, "--lab-qualification", "--output", str(out)], cwd=ROOT, text=True, capture_output=True, timeout=60)
    assert p.returncode == 0, p.stderr
    receipt = json.loads(out.read_text(encoding="utf-8"))
    assert receipt["status"] == "LAB_FIXTURE_READ_ONLY_RESULT"
    assert receipt["credential_exported"] is False and receipt["sensitive_session_reference_exported"] is False
    assert "signature_b64" not in out.read_text(encoding="utf-8")


def test_cli_native_candidate_subprocess_preserves_parent_mandate_refusal(tmp_path):
    envelope = make_synthetic_multi_org_envelope(data()); provider = SyntheticLabIdentityProvider()
    proof = issue(provider); trust, rev = crypto_context(provider)
    values = {"input": envelope, "proof": proof, "trust": trust, "rev": rev}
    paths = {key: tmp_path / f"{key}.json" for key in values}
    for key, path in paths.items(): path.write_text(json.dumps(values[key]), encoding="utf-8")
    p = subprocess.run([sys.executable, str(CLI), "candidate", "--input", str(paths["input"]), "--proof", str(paths["proof"]), "--trust", str(paths["trust"]), "--revocation", str(paths["rev"]), "--organization", "org:synthetic", "--actor", "actor:ada", "--assignment", "assignment:ada", "--at", AT, "--lab-qualification"], cwd=ROOT, text=True, capture_output=True, timeout=60)
    assert p.returncode == 3
    result = json.loads(p.stdout)
    assert result["status"] == "HOLD"
    assert result["native_result_preserved"]["reason"] == "EXPLICIT_PARENT_MANDATE_REQUIRED"
    assert result["registry_mutated"] is False
