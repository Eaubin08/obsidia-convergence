from __future__ import annotations

import json
import hashlib
from types import SimpleNamespace

import scripts.obsidure_cli as cli
from scripts.obsidia_governed_build_convergence_v1 import verify_proposal_governance_binding


def _write_inputs(tmp_path):
    context = {"schema": "CONTEXT_CANDIDATE", "scope": "OS3_REVERSE_READONLY_CANDIDATE"}
    request = {"mandate_id": "lab-mandate", "identity": "lab-actor"}
    context_path = tmp_path / "context.json"
    request_path = tmp_path / "c655-request.json"
    context_path.write_text(json.dumps(context), encoding="utf-8")
    request_path.write_text(json.dumps(request), encoding="utf-8")
    return context, request, context_path, request_path


def test_obsidure_cli_dry_run_forwards_context_to_native_audit(tmp_path, monkeypatch):
    context, request, context_path, request_path = _write_inputs(tmp_path)
    seen = {}

    class FakeAgent:
        _max_cycles = None
        _cycle = 0
        proposals = []

        def __init__(self, **kwargs):
            pass

        def phase_a_audit(self, objective, **kwargs):
            seen.update(kwargs)
            return SimpleNamespace(intent="inspect", source="offline", risk_flags=[])

    monkeypatch.setattr(cli, "_IMPORT_OK", True)
    monkeypatch.setattr(cli, "AgentObsidure", FakeAgent)
    monkeypatch.setattr("sys.argv", ["obsidure", "--objective", "review", "--dry-run", "--quiet",
                                     "--constitutional-context", str(context_path),
                                     "--c655-authority-request", str(request_path)])

    assert cli.main() == 0
    assert seen == {"constitutional_context": context, "c655_authority_request": request}


def test_obsidure_cli_candidate_cycle_forwards_context(tmp_path, monkeypatch):
    context, request, context_path, request_path = _write_inputs(tmp_path)
    seen = {}

    class FakeAgent:
        _max_cycles = None
        _cycle = 0
        proposals = []

        def __init__(self, **kwargs):
            pass

        def run_cycle(self, objective, **kwargs):
            seen.update(kwargs)
            return SimpleNamespace(proposal_id="lab-proposal", patches=[])

    monkeypatch.setattr(cli, "_IMPORT_OK", True)
    monkeypatch.setattr(cli, "AgentObsidure", FakeAgent)
    monkeypatch.setattr("sys.argv", ["obsidure", "--objective", "review", "--quiet",
                                     "--constitutional-context", str(context_path),
                                     "--c655-authority-request", str(request_path)])

    assert cli.main() == 0
    assert seen == {"constitutional_context": context, "c655_authority_request": request}


def test_obsidure_cli_rejects_unpaired_context_input(tmp_path, monkeypatch):
    _, _, context_path, _ = _write_inputs(tmp_path)

    class NoConstruction:
        def __init__(self, **kwargs):
            raise AssertionError("must reject before creating the agent")

    monkeypatch.setattr(cli, "_IMPORT_OK", True)
    monkeypatch.setattr(cli, "AgentObsidure", NoConstruction)
    monkeypatch.setattr("sys.argv", ["obsidure", "--objective", "review", "--quiet",
                                     "--constitutional-context", str(context_path)])

    assert cli.main() == 2


def test_brody_proposal_governance_binding_is_integrity_linked_not_authorizing():
    body = {
        "schema": "OBSIDIA_BRODY_PROPOSAL_GOVERNANCE_BINDING_CANDIDATE_V1",
        "proposal_id": "proposal-lab",
        "proposal_sha256": "a" * 64,
        "candidate_patch_sha256": "b" * 64,
        "candidate_only": True,
        "issuer_authenticated_by_binding": False,
        "qualification_is_execution_permission": False,
        "consumed_by_sigma": False,
        "consumed_by_kx108": False,
        "execution_authorized": False,
    }
    binding = {**body, "binding_sha256": hashlib.sha256(json.dumps(
        body, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")).hexdigest()}

    review = verify_proposal_governance_binding(binding, proposal_id="proposal-lab",
        proposal_sha256="a" * 64, candidate_patch_sha256="b" * 64)
    assert review["status"] == "LOCAL_INTEGRITY_VERIFIED_CANDIDATE"
    assert review["execution_authorized"] is False
    assert review["consumed_by_kx108"] is False

    altered = {**binding, "qualification_is_execution_permission": True}
    rejected = verify_proposal_governance_binding(altered, proposal_id="proposal-lab",
        proposal_sha256="a" * 64, candidate_patch_sha256="b" * 64)
    assert rejected["status"] == "HOLD"
