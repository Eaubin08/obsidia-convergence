"""Tests locaux du premier merge contractuel : aucune exécution/egress.

Ce test est volontairement indépendant des services et des clés K1.
Il ne prouve PAS l'intégration fonctionnelle avec le moteur complet.
"""
from __future__ import annotations

import ast
import copy
import dataclasses
import importlib.util
from pathlib import Path

import pytest


MODULE_PATH = Path(__file__).resolve().parents[2] / "scripts" / "obsidia_kx108_decision_store.py"
spec = importlib.util.spec_from_file_location("kx108_candidate", MODULE_PATH)
assert spec and spec.loader
DS = importlib.util.module_from_spec(spec)
spec.loader.exec_module(DS)


@dataclasses.dataclass
class CallerConstructedEnvelope:
    decision_id: str = "world-decision-001"
    trace_id: str = "world-trace-001"
    domain: str = "administration"
    x108_gate: str = "ALLOW"
    reason_code: str = "caller-supplied-value"
    severity: str = "low"
    market_verdict: str = "PROOF_ONLY"
    contradictions: tuple = ()
    unknowns: tuple = ()
    risk_flags: tuple = ()


@pytest.fixture
def binding():
    return {field: "fixed-" + field for field in DS._WORLD_ACTION_PRE_BINDING_CONTEXT_FIELDS}


def test_world_action_is_additive_and_not_ticket_eligible():
    assert DS.PRE_DECISION_PHASE == "PRE_EXECUTION"
    assert DS.POST_DECISION_PHASE == "POST_EXECUTION"
    assert DS.WORLD_ACTION_PRE_DECISION_PHASE == "WORLD_ACTION_PRE_EXECUTION"
    assert "persist_kx108_world_action_pre_execution_decision" not in DS.TICKET_ELIGIBLE_PRODUCERS
    assert "run_and_persist_kx108_pre_execution_decision" in DS.TICKET_ELIGIBLE_PRODUCERS
    assert callable(DS.verify_kx108_decision_record_authenticity)
    assert callable(DS.run_and_persist_kx108_pre_execution_decision)


def test_even_caller_constructed_allow_is_evidence_only(tmp_path, binding):
    result = DS.persist_kx108_world_action_pre_execution_decision(
        CallerConstructedEnvelope(), binding, tmp_path
    )
    assert result["status"] == "EVIDENCE_ONLY"
    assert result["x108_gate"] == "ALLOW"
    assert result["execution_authorized"] is False
    assert result["decision_phase"] == DS.WORLD_ACTION_PRE_DECISION_PHASE
    assert result["verify_ok"] is True
    ok, reason = DS.verify_kx108_decision_record_authenticity(result["record"])
    assert not ok
    assert reason == "DECISION_RECORD_NOT_AUTHENTICATED"


@pytest.mark.parametrize("missing_field", [
    "human_approval_hash",
    "world_action_request_hash",
    "target_prestate_hash",
    "required_scope",
    "connector_call_hash",
    "idempotency_key",
])
def test_required_world_binding_missing_fail_closed(tmp_path, binding, missing_field):
    binding.pop(missing_field)
    result = DS.persist_kx108_world_action_pre_execution_decision(
        CallerConstructedEnvelope(), binding, tmp_path
    )
    assert result["status"] == "REJECTED"
    assert missing_field in result["reason"]
    assert list(tmp_path.iterdir()) == []


def test_plain_dict_cannot_claim_kernel_envelope(tmp_path, binding):
    result = DS.persist_kx108_world_action_pre_execution_decision(
        dataclasses.asdict(CallerConstructedEnvelope()), binding, tmp_path
    )
    assert result["status"] == "REJECTED"
    assert result["reason"] == "DECISION_ENVELOPE_NOT_A_KERNEL_DATACLASS"
    assert list(tmp_path.iterdir()) == []


def test_invalid_gate_cannot_persist(tmp_path, binding):
    result = DS.persist_kx108_world_action_pre_execution_decision(
        CallerConstructedEnvelope(x108_gate="UNKNOWN"), binding, tmp_path
    )
    assert result["status"] == "REJECTED"
    assert result["reason"] == "X108_GATE_INVALID"


@pytest.mark.parametrize("field", [
    "connector_call_hash", "human_approval_hash", "source_domain",
    "action_id", "idempotency_key", "x108_gate",
])
def test_world_action_hash_binds_every_critical_field(tmp_path, binding, field):
    result = DS.persist_kx108_world_action_pre_execution_decision(
        CallerConstructedEnvelope(), binding, tmp_path
    )
    assert result["verify_ok"] is True
    tampered = copy.deepcopy(result["record"])
    tampered[field] = "tampered"
    ok, reason = DS.verify_kx108_decision_record(tampered)
    assert not ok
    if field == "x108_gate":
        assert reason == "X108_GATE_INVALID"
    else:
        assert reason == "DECISION_RECORD_HASH_MISMATCH"


def test_legacy_post_and_pre_hash_field_sets_are_preserved():
    original = {"decision_phase": DS.PRE_DECISION_PHASE}
    assert DS._record_bound_fields_for(original) == DS._PRE_RECORD_BOUND_FIELDS
    assert DS._record_bound_fields_for({}) == DS._RECORD_BOUND_FIELDS
    assert DS._record_bound_fields_for({"decision_phase": DS.WORLD_ACTION_PRE_DECISION_PHASE}) == DS._WORLD_ACTION_PRE_RECORD_BOUND_FIELDS


def test_all_existing_k1_function_bodies_unchanged_except_phase_dispatch():
    root = MODULE_PATH.parents[3]
    base = root / "imports" / "k1-zero-vote-guard" / "scripts" / "obsidia_kx108_decision_store.py"
    if not base.is_file():
        base = root / "reference" / "k1" / "obsidia_kx108_decision_store.py"
    assert base.is_file(), "K1 baseline required to verify non-regression"
    old = ast.parse(base.read_text(encoding="utf-8"))
    new = ast.parse(MODULE_PATH.read_text(encoding="utf-8"))
    funcs = lambda tree: {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
    original, merged = funcs(old), funcs(new)
    assert set(original).issubset(set(merged))
    baseline_source = base.read_text(encoding="utf-8")

    for name, function in original.items():
        if name == "_record_bound_fields_for":
            continue

        expected_function = function

        if name == "run_and_persist_kx108_post_execution_decision":
            baseline_body = ast.get_source_segment(
                baseline_source, function
            )
            assert baseline_body is not None

            allowed_changes = (
                (
                    "ok_pre, reason_pre = verify_kx108_decision_record(pre)",
                    "ok_pre, reason_pre = verify_kx108_decision_record_authenticity(pre)",
                ),
                (
                    'record["decision_record_hash"] = compute_kx108_decision_record_hash(record)',
                    'record["decision_record_hash"] = compute_kx108_decision_record_hash(record)\n'
                    '    _authenticate_decision_record(record, "run_and_persist_kx108_post_execution_decision")',
                ),
                (
                    "verify_ok, verify_reason = verify_kx108_decision_record(reloaded)",
                    "verify_ok, verify_reason = verify_kx108_decision_record_authenticity(reloaded)",
                ),
            )

            # S35-B2B: exact audited POST-only delta, not a wildcard exemption.
            allowed_changes += (
                ('    sealed_evidence_link: Optional[dict] = None,\n) -> dict:',
                 '    sealed_evidence_link: Optional[dict] = None,\n    *, rule_measurements=None, expected_measurement_bindings=None,\n    c132_replay_store=None, c132_expected_policy_sha256=None,\n    c132_policy_predecessors=None,\n) -> dict:'),
                ("    # Hash PRE dérivé du record RECHARGÉ — jamais de l'appelant.",
                 '    # Bind the same PRE action and test obligation, not just its envelope.\n    for field, reason in (\n        ("batch_execution_id", "KX108_PRE_BATCH_ID_MISMATCH"),\n        ("child_execution_id", "KX108_PRE_CHILD_ID_MISMATCH"),\n        ("test_contract_hash", "KX108_PRE_TEST_CONTRACT_HASH_MISMATCH"),\n    ):\n        if pre.get(field) != binding_context.get(field):\n            return {"status": "REJECTED", "reason": reason,\n                    "kx108_kernel_call_count": 0}\n    if envelope.get("test_contract_hash") != binding_context.get("test_contract_hash"):\n        return {"status": "REJECTED", "reason": "POST_BINDING_TEST_CONTRACT_HASH_MISMATCH",\n                "kx108_kernel_call_count": 0}\n\n    # Hash PRE dérivé du record RECHARGÉ — jamais de l\'appelant.'),
                ('    decision = run_tooling_build_pipeline(state)  # EXACTEMENT UNE FOIS',
                 '    # Optional evidence transport only: the native Guard retains all authority.\n    # No detached qualification profile, no default trust root or replay store.\n    evidence = (rule_measurements, expected_measurement_bindings,\n                c132_replay_store, c132_expected_policy_sha256, c132_policy_predecessors)\n    if all(value is None for value in evidence):\n        decision = run_tooling_build_pipeline(state)  # EXACTEMENT UNE FOIS\n    else:\n        if (not isinstance(rule_measurements, (list, tuple)) or not rule_measurements\n                or not isinstance(expected_measurement_bindings, dict)\n                or expected_measurement_bindings.get("batch_execution_id") != binding_context["batch_execution_id"]\n                or c132_replay_store is None\n                or not isinstance(c132_expected_policy_sha256, str)\n                or not re.fullmatch(r"[0-9a-f]{64}", c132_expected_policy_sha256)\n                or not isinstance(c132_policy_predecessors, (list, tuple))):\n            return {"status": "REJECTED", "reason": "POST_C132_CONTEXT_INCOMPLETE_OR_MISMATCHED",\n                    "kx108_kernel_call_count": 0}\n        decision = run_tooling_build_pipeline(\n            state, rule_measurements=rule_measurements,\n            expected_measurement_bindings=expected_measurement_bindings,\n            c132_replay_store=c132_replay_store,\n            c132_expected_policy_sha256=c132_expected_policy_sha256,\n            c132_policy_predecessors=c132_policy_predecessors,\n        )  # EXACTEMENT UNE FOIS'),
            )

            allowed_changes += (
                ('    *, rule_measurements=None, expected_measurement_bindings=None,\n    c132_replay_store=None, c132_expected_policy_sha256=None,\n    c132_policy_predecessors=None,\n) -> dict:', '    *, rule_measurements=None, expected_measurement_bindings=None,\n    c132_replay_store=None, c132_expected_policy_sha256=None,\n    c132_policy_predecessors=None, phase_result_dir: Optional[Path] = None,\n) -> dict:'),
                ('        decision = run_tooling_build_pipeline(\n            state, rule_measurements=rule_measurements,\n            expected_measurement_bindings=expected_measurement_bindings,\n            c132_replay_store=c132_replay_store,', '        from scripts.obsidia_tooling_build_phase_contract_v2 import review_measured_post\n        phase_review = review_measured_post(envelope, binding_context, pre,\n                                             tooling_build_state_kwargs, phase_result_dir)\n        if phase_review.get("structural_valid") is not True:\n            return {"status": "REJECTED", "reason": "POST_PHASE_CONTRACT:" + phase_review["reason"],\n                    "kx108_kernel_call_count": 0}\n        decision = run_tooling_build_pipeline(\n            state, rule_measurements=rule_measurements,\n            expected_measurement_bindings=expected_measurement_bindings,\n            c132_replay_store=c132_replay_store,'),
            )

            allowed_changes += (('        decision = run_tooling_build_pipeline(\n            state, rule_measurements=rule_measurements,\n            expected_measurement_bindings=expected_measurement_bindings,\n            c132_replay_store=c132_replay_store,\n            c132_expected_policy_sha256=c132_expected_policy_sha256,\n            c132_policy_predecessors=c132_policy_predecessors,\n        )  # EXACTEMENT UNE FOIS', '        from scripts.obsidia_tooling_build_phase_rules_v2 import uses_phase_version, expected_observation, build_context\n        phase_kwargs = {}\n        if uses_phase_version(rule_measurements):\n            try:\n                from scripts.obsidia_tooling_build_phase_rules_v2 import freeze_lot\n                rule_measurements = freeze_lot(rule_measurements)\n                observed = expected_observation(tooling_build_state_kwargs, binding_context,\n                                                phase_review, phase=POST_DECISION_PHASE,\n                                                pre=pre, sealed_link=sealed_link)\n                phase_kwargs["phase_rule_context"] = build_context(observed, rule_measurements)\n            except (TypeError, ValueError, KeyError, AttributeError, OverflowError, RecursionError):\n                return {"status":"REJECTED", "reason":"POST_PHASE_RULE_CONTEXT_INVALID",\n                        "kx108_kernel_call_count":0}\n        decision = run_tooling_build_pipeline(\n            state, rule_measurements=rule_measurements,\n            expected_measurement_bindings=expected_measurement_bindings,\n            c132_replay_store=c132_replay_store,\n            c132_expected_policy_sha256=c132_expected_policy_sha256,\n            c132_policy_predecessors=c132_policy_predecessors,\n            **phase_kwargs,\n        )  # EXACTEMENT UNE FOIS'),)

            expected_body = baseline_body

            for before, after in allowed_changes:
                assert expected_body.count(before) == 1, (
                    f"K1 baseline exception mismatch: {before}"
                )
                expected_body = expected_body.replace(
                    before, after, 1
                )

            expected_function = ast.parse(expected_body).body[0]

        if name in (
            "run_and_persist_kx108_decision",
            "run_and_persist_kx108_pre_execution_decision",
        ):
            baseline_body = ast.get_source_segment(
                baseline_source, function
            )
            assert baseline_body is not None

            before = (
                "verify_ok, verify_reason = "
                "verify_kx108_decision_record(reloaded)"
            )
            after = (
                "verify_ok, verify_reason = "
                "verify_kx108_decision_record_authenticity(reloaded)"
            )

            assert baseline_body.count(before) == 1, (
                f"K1 C368 baseline exception mismatch: {name}"
            )

            expected_body = baseline_body.replace(before, after, 1)

            if name == "run_and_persist_kx108_pre_execution_decision":
                # P1-S adds a separate, non-authorizing candidate evidence channel.
                # Keep the historical K1 body check exact while admitting only
                # the two explicit C132 measurement inputs and their propagation
                # into the existing canonical Sigma pipeline.
                signature_before = "    derived_authority_context=None,\n) -> dict:"
                signature_after = (
                    "    derived_authority_context=None,\n"
                    "    rule_measurements=None,\n"
                    "    expected_measurement_bindings=None,\n"
                    "    c132_replay_store=None,\n"
                    "    c132_expected_policy_sha256=None,\n"
                    "    c132_policy_predecessors=None,\n"
                    ") -> dict:"
                )
                assert expected_body.count(signature_before) == 1, (
                    "P1 C132 propagation signature baseline mismatch"
                )
                expected_body = expected_body.replace(
                    signature_before, signature_after, 1
                )
                adapter_before = "            derived_authority_context=derived_authority_context,\n        )"
                adapter_after = (
                    "            derived_authority_context=derived_authority_context,\n"
                    "            rule_measurements=rule_measurements,\n"
                    "            expected_measurement_bindings=expected_measurement_bindings,\n"
                    "        )"
                )
                assert expected_body.count(adapter_before) == 1, (
                    "P1 C132 adapter propagation baseline mismatch"
                )
                expected_body = expected_body.replace(adapter_before, adapter_after, 1)
                binding_reject_before = 'return {"status": "REJECTED", "reason": binding_error}'
                binding_reject_after = (
                    'return {"status": "REJECTED", '
                    '"classification": "REFUSED_BEFORE_KERNEL", '
                    '"reason": binding_error, "kx108_kernel_call_count": 0, '
                    '"native_authenticated_verdict": False, '
                    '"decision_record_persisted": False}'
                )
                assert expected_body.count(binding_reject_before) == 1, (
                    "P1 PRE initial refusal response baseline mismatch"
                )
                expected_body = expected_body.replace(binding_reject_before, binding_reject_after, 1)
                rejected_status = '            "status": "REJECTED",\n'
                assert expected_body.count(rejected_status) == 4, (
                    "P1 PRE refusal classification baseline mismatch"
                )
                expected_body = expected_body.replace(
                    rejected_status,
                    rejected_status
                    + '            "classification": "REFUSED_BEFORE_KERNEL",\n'
                    + '            "kx108_kernel_call_count": 0,\n'
                    + '            "native_authenticated_verdict": False,\n'
                    + '            "decision_record_persisted": False,\n',
                )
                pipeline_before = "decision = run_tooling_build_pipeline(state)"
                pipeline_after = (
                    "c132_kwargs = {}\n"
                    "    if any(v is not None for v in (c132_replay_store, c132_expected_policy_sha256, c132_policy_predecessors)):\n"
                    "        c132_kwargs = dict(c132_replay_store=c132_replay_store,\n"
                    "            c132_expected_policy_sha256=c132_expected_policy_sha256,\n"
                    "            c132_policy_predecessors=c132_policy_predecessors)\n"
                    "    decision = run_tooling_build_pipeline(\n"
                    "        state, rule_measurements=rule_measurements,\n"
                    "        expected_measurement_bindings=expected_measurement_bindings,\n"
                    "        **c132_kwargs,\n"
                    "    )"
                )
                assert expected_body.count(pipeline_before) == 1, (
                    "P1 C132 propagation call baseline mismatch"
                )
                expected_body = expected_body.replace(
                    pipeline_before, pipeline_after, 1
                )
                final_verify = (
                    "    verify_ok, verify_reason = "
                    "verify_kx108_decision_record_authenticity(reloaded)\n\n"
                    "    return {\n"
                    '        "decision_record_id": record["decision_record_id"],'
                )
                final_verify_after = (
                    "    verify_ok, verify_reason = "
                    "verify_kx108_decision_record_authenticity(reloaded)\n"
                    "    native_authenticated_verdict = bool(verify_ok)\n\n"
                    "    return {\n"
                    '        "classification": "AUTHENTICATED_NATIVE_VERDICT" '
                    "if native_authenticated_verdict else "
                    '"NATIVE_RESULT_NOT_AUTHENTICATED",\n'
                    '        "kx108_kernel_call_count": 1,\n'
                    '        "native_authenticated_verdict": native_authenticated_verdict,\n'
                    '        "decision_record_persisted": bool(reloaded),\n'
                    '        "decision_record_id": record["decision_record_id"],'
                )
                assert expected_body.count(final_verify) == 1, (
                    "P1 authenticated PRE result classification baseline mismatch"
                )
                expected_body = expected_body.replace(final_verify, final_verify_after, 1)
                # S35-B2C: exact evidence persistence delta in the native PRE producer.
                for before, after in (
                    ('    # P0: only canonical, reloaded and verified PRE evidence is admissible.', '    # Freeze the supplied C132 translation inputs before any native evaluation.\n    # The receipt binds this exact JSON value in addition to the translation hash.\n    pre_c132_evidence = None\n    if rule_measurements:\n        try:\n            if not isinstance(rule_measurements, (list, tuple)) or not isinstance(expected_measurement_bindings, dict):\n                raise ValueError("C132_INPUT_SHAPE")\n            rows = [dataclasses.asdict(v) if dataclasses.is_dataclass(v) else v for v in rule_measurements]\n            if not all(isinstance(v, dict) for v in rows):\n                raise ValueError("C132_ROW_SHAPE")\n            encoded = json.dumps({"measurements": rows, "bindings": expected_measurement_bindings},\n                                 sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"))\n            if len(encoded.encode("utf-8")) > 2 * 1024 * 1024:\n                raise ValueError("C132_EVIDENCE_SIZE")\n            pre_c132_evidence = json.loads(encoded)\n            pipeline_inputs = json.loads(encoded)\n            rule_measurements = pipeline_inputs["measurements"]\n            expected_measurement_bindings = pipeline_inputs["bindings"]\n        except (TypeError, ValueError, OverflowError, RecursionError):\n            return {"status": "REJECTED", "classification": "REFUSED_BEFORE_KERNEL",\n                    "reason": "PRE_C132_EVIDENCE_NOT_SERIALIZABLE", "kx108_kernel_call_count": 0,\n                    "native_authenticated_verdict": False, "decision_record_persisted": False}\n\n    # P0: only canonical, reloaded and verified PRE evidence is admissible.'),
                    ('    identity_seed = {k: record[k] for k in _PRE_BINDING_CONTEXT_FIELDS}', '    if pre_c132_evidence is not None:\n        record["pre_c132_evidence"] = pre_c132_evidence\n\n    identity_seed = {k: record[k] for k in _PRE_BINDING_CONTEXT_FIELDS}'),
                ):
                    assert expected_body.count(before) == 1, "B2C PRE baseline delta mismatch"
                    expected_body = expected_body.replace(before, after, 1)
                before, after = ('    from sigma.contracts import ToolingBuildState\n    from sigma.protocols import run_tooling_build_pipeline\n\n    state = ToolingBuildState(**pre_tooling_build_state_kwargs)', '    if pre_c132_evidence is not None:\n        from scripts.obsidia_tooling_build_phase_contract_v2 import review_pre_definition\n        E = _batch_execution_module()\n        phase_review = review_pre_definition(E._load_execution(pre_binding_context["batch_execution_id"], execution_dir),\n                                             pre_binding_context, pre_tooling_build_state_kwargs)\n        if phase_review.get("status") != "CANDIDATE_REVIEW_READY":\n            return {"status": "REJECTED", "classification": "REFUSED_BEFORE_KERNEL",\n                    "reason": "PRE_PHASE_CONTRACT:" + phase_review["reason"], "kx108_kernel_call_count": 0,\n                    "native_authenticated_verdict": False, "decision_record_persisted": False}\n\n    from sigma.contracts import ToolingBuildState\n    from sigma.protocols import run_tooling_build_pipeline\n\n    state = ToolingBuildState(**pre_tooling_build_state_kwargs)')
                assert expected_body.count(before) == 1, "B2D PRE phase delta mismatch"
                expected_body = expected_body.replace(before, after, 1)
                before, after = ('    decision = run_tooling_build_pipeline(\n        state, rule_measurements=rule_measurements,\n        expected_measurement_bindings=expected_measurement_bindings,\n        **c132_kwargs,\n    )  # EXACTEMENT UNE FOIS', '    if pre_c132_evidence is not None:\n        from scripts.obsidia_tooling_build_phase_rules_v2 import uses_phase_version, expected_observation, build_context\n        if uses_phase_version(rule_measurements):\n            try:\n                observed = expected_observation(pre_tooling_build_state_kwargs, pre_binding_context,\n                                                phase_review, phase=PRE_DECISION_PHASE)\n                c132_kwargs["phase_rule_context"] = build_context(observed, rule_measurements)\n            except (TypeError, ValueError, KeyError, AttributeError, OverflowError, RecursionError):\n                return {"status":"REJECTED", "classification":"REFUSED_BEFORE_KERNEL",\n                        "reason":"PRE_PHASE_RULE_CONTEXT_INVALID", "kx108_kernel_call_count":0,\n                        "native_authenticated_verdict":False, "decision_record_persisted":False}\n    decision = run_tooling_build_pipeline(\n        state, rule_measurements=rule_measurements,\n        expected_measurement_bindings=expected_measurement_bindings,\n        **c132_kwargs,\n    )  # EXACTEMENT UNE FOIS')
                assert expected_body.count(before) == 1, "B2E PRE rule delta mismatch"
                expected_body = expected_body.replace(before, after, 1)
                expected_function = ast.parse(expected_body).body[0]
                for function_node in (expected_function, merged[name]):
                    for node in ast.walk(function_node):
                        if not isinstance(node, ast.Return) or not isinstance(node.value, ast.Dict):
                            continue
                        keys = {
                            key.value: value
                            for key, value in zip(node.value.keys, node.value.values)
                            if isinstance(key, ast.Constant) and isinstance(key.value, str)
                        }
                        if keys.get("status") is None or not (
                            isinstance(keys["status"], ast.Constant)
                            and keys["status"].value == "REJECTED"
                        ):
                            continue
                        refusal_contract = (
                            "status", "classification", "reason", "kx108_kernel_call_count",
                            "native_authenticated_verdict", "decision_record_persisted",
                        )
                        assert set(keys) == set(refusal_contract), (
                            "P1 PRE refusal response contract mismatch"
                        )
                        node.value.keys = [ast.Constant(value=key) for key in refusal_contract]
                        node.value.values = [keys[key] for key in refusal_contract]
            elif name == "run_and_persist_kx108_decision":
                # The existing C368 authenticity reload applies to the generic
                # K1 PRE producer as well as the phase-specific PRE producer.
                expected_function = ast.parse(expected_body).body[0]

        assert ast.dump(
            expected_function, include_attributes=False
        ) == ast.dump(
            merged[name], include_attributes=False
        ), f"K1 existing function modified beyond approved C354/C368 scope: {name}"


def test_duplicate_world_evidence_is_idempotent_and_never_authorizing(tmp_path, binding):
    first = DS.persist_kx108_world_action_pre_execution_decision(
        CallerConstructedEnvelope(), binding, tmp_path
    )
    second = DS.persist_kx108_world_action_pre_execution_decision(
        CallerConstructedEnvelope(), binding, tmp_path
    )
    assert first["status"] == second["status"] == "EVIDENCE_ONLY"
    assert first["decision_record_id"] == second["decision_record_id"]
    assert second["store_result"]["status"] == DS.STATUS_IDEMPOTENT_EXISTING_IDENTICAL
    assert second["execution_authorized"] is False
    assert len(list(tmp_path.glob("*.json"))) == 1


def test_same_action_id_with_invalid_existing_evidence_is_rejected(tmp_path, binding):
    first = DS.persist_kx108_world_action_pre_execution_decision(
        CallerConstructedEnvelope(), binding, tmp_path
    )
    path = tmp_path / (first["decision_record_id"] + ".json")
    path.write_text("not-json", encoding="utf-8")
    second = DS.persist_kx108_world_action_pre_execution_decision(
        CallerConstructedEnvelope(), binding, tmp_path
    )
    assert second["status"] == "REJECTED"
    assert second["reason"] == DS.STATUS_IMMUTABILITY_VIOLATION
    assert second["execution_authorized"] is False

