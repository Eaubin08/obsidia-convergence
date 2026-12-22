"""Contrats du premier terminal unifié OBSIDIA Gouvernance : zéro APPLY."""
from __future__ import annotations

import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
_ROOT_STR = str(ROOT)
_SCRIPTS_STR = str(ROOT / "scripts")
for _p in (_SCRIPTS_STR, _ROOT_STR):
    if _p in sys.path:
        sys.path.remove(_p)
    sys.path.insert(0, _p)

# Évite qu'un module `scripts` chargé depuis un autre dépôt (ex: obsidia-x108-proofs)
# dans le même processus unittest ne masque les scripts canoniques du runtime P1.
for _mod_name in list(sys.modules):
    if _mod_name == "scripts" or _mod_name.startswith("scripts."):
        _mod = sys.modules.get(_mod_name)
        _mod_file = getattr(_mod, "__file__", None) or ""
        if _mod_file and not str(Path(_mod_file).resolve()).startswith(str(ROOT.resolve())):
            del sys.modules[_mod_name]
        elif not _mod_file and _mod_name == "scripts":
            del sys.modules[_mod_name]

import obsidia_governance_cli_v1 as cli
import sigma_registry_descriptor_v1 as descriptors


def payload(count: int = 4):
    return {
        "schema": "OBSIDIA_SIGMA_TOOLING_ADVISORY_INPUT_V1",
        "votes": [{
            "agent_id": f"agent-{i}", "domain": "tooling_build",
            "proposed_verdict": "ACT", "claim": "test synthetic caller observation",
            "confidence": 0.95,
        } for i in range(count)],
    }


class GovernanceCLIContract(unittest.TestCase):
    def assert_non_authorizing(self, result):
        self.assertEqual(result["decision_authority"], "KX108_ONLY")
        self.assertFalse(result["execution_authorized"])
        self.assertFalse(result["release_authorized"])
        self.assertFalse(result["target_mutated"])

    def test_status_is_one_runtime_not_release(self):
        result = cli.dispatch_command("status")
        self.assertEqual(result["capabilities"]["engine"], "OBSIDIA_GOUVERNANCE_UNIFIED")
        self.assertEqual(result["capabilities"]["apply"], "HOLD")
        self.assertEqual(result["full_functional_regression"], "HOLD")
        self.assert_non_authorizing(result)

    def test_sigma_domains_is_static_without_agent_runtime_claim(self):
        registry_imported_before = "sigma.registry" in sys.modules
        result = cli.dispatch_command("sigma-domains")
        self.assertEqual("sigma.registry" in sys.modules, registry_imported_before)
        self.assertEqual(result["status"], "SIGMA_DOMAINS_DESCRIBED_NOT_EXECUTED")
        self.assertEqual(len(result["registry"]["domains"]), 4)
        self.assertFalse(result["registry"]["agent_runtime_imported"])
        self.assertEqual(result["registry"]["dependency_closure"], "HOLD_NOT_CLAIMED")
        self.assert_non_authorizing(result)

    def test_zero_votes_goes_through_guard_with_blocked_gate(self):
        result = cli.dispatch_command("sigma-tooling", payload=payload(0))
        self.assertEqual(result["status"], "SIGMA_ADVISORY_ONLY")
        self.assertEqual(result["advisory"]["market_verdict"], "BUILD_BLOCK")
        self.assertNotEqual(result["advisory"]["guard_gate_observed"], "ALLOW")
        self.assert_non_authorizing(result)

    def test_four_positive_votes_are_advice_not_kx108_ticket(self):
        result = cli.dispatch_command("sigma-tooling", payload=payload())
        self.assertEqual(result["status"], "SIGMA_ADVISORY_ONLY")
        self.assertEqual(result["advisory"]["guard_gate_observed"], "HOLD")
        self.assertFalse(result["source_attested"])
        self.assertEqual(result["input_provenance"], "CALLER_SUPPLIED_UNATTESTED")
        self.assertFalse(result["action_ticket_issued"])
        self.assertNotIn("ticket_id", str(result))
        self.assert_non_authorizing(result)

    def test_product_client_intake_canonicalizes_without_claiming_authority(self):
        request = {
            "schema": "OBSIDIA_PRODUCT_REQUEST_V1",
            "request_id": "customer-demo-001",
            "domain": "unknown_facilities_domain",
            "intent": "schedule inspection",
            "operation": "create_work_item",
            "actor_ref": "client:user:17",
            "organization_ref": "client:org:4",
            "mandate_ref": "client:mandate:9",
            "connector_ref": "client:connector:erp-1",
            "capability_ref": "client:capability:read-inventory",
            "workflow_ref": "client:workflow:cycle-count",
            "operation_payload": {"asset_ref": "asset-8", "window": "next-week"},
            "evidence_refs": ["client:evidence:inspection-brief"],
            "purpose": "maintenance planning",
            "jurisdiction_ref": "client:site:paris-1",
        }
        first = cli.dispatch_command("product-intake", payload=request)
        second = cli.dispatch_command("product-intake", payload=request)
        self.assertEqual(first["status"], "PRODUCT_REQUEST_CANDIDATE")
        self.assertEqual(first["canonical_sha256"], second["canonical_sha256"])
        self.assertEqual(first["canonical_operation"]["domain_ref"], "unknown_facilities_domain")
        self.assertEqual(first["canonical_operation"]["input_provenance"],
                         "CLIENT_DECLARED_UNAUTHENTICATED")
        self.assertEqual(first["canonical_operation"]["caller_refs"]["mandate_ref"],
                         "client:mandate:9")
        self.assertIn("DOMAIN_PACK_AND_RULES_NOT_AUTHENTICATED", first["unresolved"])
        self.assertIn("AUTHORITY_AND_MANDATE_NOT_RESOLVED", first["unresolved"])
        self.assert_non_authorizing(first)

    def test_product_client_intake_rejects_authority_claims_and_unknown_root_fields(self):
        request = {
            "schema": "OBSIDIA_PRODUCT_REQUEST_V1",
            "request_id": "demo",
            "domain": "customer_domain",
            "intent": "review",
            "operation": "review_record",
            "operation_payload": {"permission": "ALLOW"},
        }
        self.assertEqual(
            cli.dispatch_command("product-intake", payload=request)["reason"],
            "PRODUCT_REQUEST_AUTHORITY_FIELD_FORBIDDEN",
        )
        request["operation_payload"] = {"nested": {"kx108_verdict": "ALLOW"}}
        self.assertEqual(
            cli.dispatch_command("product-intake", payload=request)["reason"],
            "PRODUCT_REQUEST_AUTHORITY_FIELD_FORBIDDEN",
        )
        request["operation_payload"] = {}
        request["kx108_verdict"] = "ALLOW"
        self.assertEqual(
            cli.dispatch_command("product-intake", payload=request)["reason"],
            "PRODUCT_REQUEST_FIELDS_INVALID",
        )

    def test_subprocess_product_client_intake(self):
        request = {
            "schema": "OBSIDIA_PRODUCT_REQUEST_V1",
            "request_id": "cli-demo",
            "domain": "client_domain",
            "intent": "inspect inventory",
            "operation": "read_inventory",
        }
        target = ROOT / "obsidia_governance_cli_v1.py"
        proc = subprocess.run(
            [sys.executable, "-B", str(target), "product-intake", "--stdin"],
            input=json.dumps(request), capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        result = json.loads(proc.stdout)
        self.assertEqual(result["status"], "PRODUCT_REQUEST_CANDIDATE")
        self.assert_non_authorizing(result)

    def test_unknown_and_contradictions_are_propagated(self):
        raw = payload()
        raw["votes"][0]["unknowns"] = ["NO_REAL_SOURCE"]
        self.assertEqual(cli.dispatch_command("sigma-tooling", payload=raw)["advisory"]["market_verdict"], "BUILD_HOLD")
        raw["votes"][1]["contradictions"] = ["UNRESOLVED"]
        self.assertEqual(cli.dispatch_command("sigma-tooling", payload=raw)["advisory"]["market_verdict"], "BUILD_BLOCK")

    def test_quorum_and_duplicate_agent_denied(self):
        for count in (1, 2, 3, 5):
            with self.subTest(count=count):
                self.assertEqual(cli.dispatch_command("sigma-tooling", payload=payload(count))["status"], "HOLD")
        raw = payload()
        raw["votes"][0]["agent_id"] = raw["votes"][1]["agent_id"]
        self.assertEqual(cli.dispatch_command("sigma-tooling", payload=raw)["status"], "HOLD")

    def test_unknown_authority_human_approval_and_ticket_fields_denied(self):
        for forbidden in ("authority_level", "rule_id", "human_approval", "ticket_id", "decision_authority"):
            with self.subTest(field=forbidden):
                raw = payload()
                raw["votes"][0][forbidden] = "ALLOW"
                self.assertEqual(cli.dispatch_command("sigma-tooling", payload=raw)["status"], "HOLD")

    def test_type_confidence_nonfinite_and_unknown_signals_denied(self):
        for value in (True, "0.8", -0.1, 1.01, float("nan"), float("inf"), 10 ** 10000):
            with self.subTest(confidence=value):
                raw = payload()
                raw["votes"][0]["confidence"] = value
                self.assertEqual(cli.dispatch_command("sigma-tooling", payload=raw)["status"], "HOLD")
        raw = payload()
        raw["votes"][0]["proposed_verdict"] = {"ACT": True}
        self.assertEqual(cli.dispatch_command("sigma-tooling", payload=raw)["status"], "HOLD")
        raw = payload()
        raw["votes"][0]["unknowns"] = "hidden"
        self.assertEqual(cli.dispatch_command("sigma-tooling", payload=raw)["status"], "HOLD")

    def test_unknown_wrapper_fields_denied(self):
        raw = payload()
        raw["x108_gate"] = "ALLOW"
        self.assertEqual(cli.dispatch_command("sigma-tooling", payload=raw)["status"], "HOLD")

    def test_all_execute_commands_hold_including_forged_allow(self):
        for operation in (*cli._EXECUTION_OPERATIONS, "DANGEROUS_UNKNOWN"):
            with self.subTest(operation=operation):
                result = cli.dispatch_command("execute", operation=operation)
                self.assertEqual(result["status"], "HOLD")
                self.assert_non_authorizing(result)

    def test_merkle_pure_compute_and_invalid_input(self):
        with tempfile.TemporaryDirectory(prefix="obsidia-cli-") as d:
            result = cli.dispatch_command("merkle", sha256_digests=["a" * 64, "b" * 64])
            self.assertEqual(result["status"], "MERKLE_ROOT_COMPUTED_READ_ONLY")
            self.assertEqual(len(result["root"]), 64)
            self.assertFalse((Path(d) / "merkle_seal.json").exists())
            self.assert_non_authorizing(result)
            for bad in ([], ["x"], ["a" * 64] * 513):
                self.assertEqual(cli.dispatch_command("merkle", sha256_digests=bad)["status"], "HOLD")

    def test_duplicate_stdin_keys_and_nan_are_denied(self):
        for raw in (b'{"schema":"x","schema":"x","votes":[]}', b'{"schema":"x","votes":[NaN]}'):
            inp = io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8")
            with patch("sys.stdin", inp):
                _, error = cli._read_stdin_json()
                self.assertEqual(error, "SIGMA_STDIN_JSON_INVALID")

    def test_stdin_size_bounded(self):
        inp = io.TextIOWrapper(io.BytesIO(b"a" * (cli._MAX_STDIN_BYTES + 1)), encoding="utf-8")
        with patch("sys.stdin", inp):
            _, error = cli._read_stdin_json()
            self.assertEqual(error, "SIGMA_STDIN_MISSING_OR_OVERSIZED")

    def test_subprocess_cli_status_and_execution_hold(self):
        target = ROOT / "obsidia_governance_cli_v1.py"
        proc = subprocess.run([sys.executable, "-B", str(target), "status"],
                              capture_output=True, text=True, timeout=10)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assert_non_authorizing(json.loads(proc.stdout))
        denied = subprocess.run([sys.executable, "-B", str(target), "execute", "--operation", "WORLD_ACTION"],
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(denied.returncode, 2)
        self.assertEqual(json.loads(denied.stdout)["status"], "HOLD")

    def test_subprocess_sigma_advisory(self):
        target = ROOT / "obsidia_governance_cli_v1.py"
        proc = subprocess.run([sys.executable, "-B", str(target), "sigma-tooling", "--stdin"],
                              input=json.dumps(payload()), capture_output=True, text=True, timeout=10)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assert_non_authorizing(json.loads(proc.stdout))

    def test_r8_inspect_cli_and_runtime_readonly(self):
        import hashlib
        import obsidia_canonical_receipt_envelope_v1 as cre

        self.assertEqual(
            cli.dispatch_command("r8-inspect")["reason"],
            "R8_INSPECT_ARGS_REQUIRED",
        )
        with tempfile.TemporaryDirectory(prefix="obsidia-cli-r8-") as d:
            base = Path(d)
            for sub in ("v2exec", "approval", "kxpre", "receipts"):
                (base / sub).mkdir()
            self.assertEqual(
                cli.dispatch_command("r8-inspect", action_evidence_id="bad", stores_dir=d)["reason"],
                "R8_ACTION_EVIDENCE_ID_INVALID",
            )
            missing_id = "aev-" + "0" * 32
            self.assertEqual(
                cli.dispatch_command("r8-inspect", action_evidence_id=missing_id, stores_dir=d)["reason"],
                "R8_CANONICAL_RECEIPT_MISSING_OR_INVALID",
            )
            desc = {"patch_sha256": "a" * 64, "target_paths": ["scripts/tool.py"], "before_digests": {"scripts/tool.py": "b" * 64}}
            eah = hashlib.sha256(
                json.dumps({"v2_schema": "PC_CAPABILITIES_V2_EAH_V0", "operation_type": "V2_APPLY_PATCH", "action_descriptor": desc}, sort_keys=True).encode("utf-8")
            ).hexdigest()
            v2id = "v2x-" + "1" * 32
            rec = {"v2_exec_id": v2id, "operation_type": "V2_APPLY_PATCH", "eah": eah, "descriptor": desc, "decision_authority": "KX108_ONLY"}
            raw_rec = json.dumps(rec, sort_keys=True, ensure_ascii=False)
            (base / "v2exec" / f"{v2id}.json").write_text(raw_rec, encoding="utf-8")
            desc_hash = hashlib.sha256(raw_rec.encode("utf-8")).hexdigest()
            exec_in = {"v2_exec_id": v2id}
            env = cre.build_canonical_receipt_envelope(
                capability="G1_G2_PATCH", operation_type="V2_APPLY_PATCH",
                request_ref={"public_action": "APPLY_PATCH"}, session_ref={"v2_exec_id": v2id},
                prepare={"descriptor_ref": v2id, "descriptor_hash": desc_hash},
                authorization={"execution_authority_hash": eah, "approval_id": "NOT_REACHED", "kx108_pre_decision_record_id": "NOT_REACHED", "kx108_verdict": "HOLD", "binder_verdict_status": "NOT_REACHED"},
                execution={"executor_kind": "GOVERNED_PATCH", "executor_operation": "V2_APPLY_PATCH", "executor_status": "NOT_REACHED", "executor_input_ref": exec_in, "executor_input_hash": cre.compute_ref_hash(exec_in), "physical_effect_dispatched": False, "mutation_performed": False},
                realized_state={"outcome": cre.OUTCOME_KX108_HOLD, "physical_effect_dispatched": False, "mutation_performed": False, "realized_state_verified": False, "proof_strength": "NONE", "post_state_ref": {"status": "NOT_REACHED"}, "post_state_hash": cre.compute_ref_hash({"status": "NOT_REACHED"})},
                receipt={"source": "SYNTHETIC_CLI_R8"},
            )
            self.assertEqual(cre.store_canonical_receipt_envelope(env, base / "receipts")["status"], cre.STATUS_STORED)
            aev = env["action_evidence_id"]

            res = cli.dispatch_command("r8-inspect", action_evidence_id=aev, stores_dir=d)
            self.assertEqual(res["status"], "R8_RECEIPT_INSPECTED_READONLY")
            self.assertEqual(res["replay_verdict"], "VERIFIED")
            self.assertEqual(res["reconciliation_status"], "NOT_REALIZED")
            self.assertFalse(res["action_ticket_issued"])
            self.assert_non_authorizing(res)

            # Subprocess CLI
            target = ROOT / "obsidia_governance_cli_v1.py"
            proc = subprocess.run(
                [sys.executable, "-B", str(target), "r8-inspect", "--action-evidence-id", aev, "--stores-dir", d],
                capture_output=True, text=True, timeout=10,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assert_non_authorizing(json.loads(proc.stdout))

            # Tampered receipt -> HOLD
            rpath = base / "receipts" / f"{aev}.json"
            tampered = json.loads(rpath.read_text(encoding="utf-8"))
            tampered["envelope_hash"] = "0" * 64
            rpath.write_text(json.dumps(tampered), encoding="utf-8")
            bad = cli.dispatch_command("r8-inspect", action_evidence_id=aev, stores_dir=d)
            self.assertEqual(bad["status"], "HOLD")
            self.assertIn("ENVELOPE_HASH_MISMATCH", bad["reason"])
            self.assert_non_authorizing(bad)

    def test_registry_ast_source_mutation_is_hold(self):
        with tempfile.TemporaryDirectory(prefix="obsidia-sigma-registry-") as d:
            f = Path(d) / "registry.py"
            f.write_text('_CANONICAL_DOMAINS = ("bank", "trading")', encoding="utf-8")
            self.assertEqual(descriptors.inspect_sigma_registry_descriptor(f)["status"], "HOLD")
            f.write_text('_CANONICAL_DOMAINS = ("bank",', encoding="utf-8")
            self.assertEqual(descriptors.inspect_sigma_registry_descriptor(f)["status"], "HOLD")
            original = (ROOT / "sigma" / "registry.py").read_text(encoding="utf-8")
            f.write_text(original + "\n# injected\n", encoding="utf-8")
            self.assertEqual(descriptors.inspect_sigma_registry_descriptor(f)["reason"],
                             "SIGMA_REGISTRY_SOURCE_SHA_MISMATCH")


if __name__ == "__main__":
    unittest.main()
