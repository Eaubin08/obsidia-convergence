
"""Native repair feedback and experience continuity.

Repair observations are retained without converting
reported results into authenticated behavioral proofs.

Environment failures are not method failures.
No automatic promotion or candidate application.
"""

from pathlib import Path
from copy import deepcopy
import hashlib
import json

from .generic_native_obsidure import (
    construct_native_repair_candidate,
)

from .structural_semantic_diagnosis import (
    construct_reference_bound_repair,
)

from .native_verifier_runtime import (
    run_native_static_verification,
)

from .independent_verification_contract import (
    reconcile_independent_verification_receipt,
)

from .isolated_behavioral_verification import (
    run_isolated_behavioral_verification,
)

from ..live_learning import (
    persistent_learning_lifecycle as lifecycle,
)

from ..live_learning.governed_learning_execution import (
    invoke_native_learning,
)


MAX_FEEDBACK_BYTES = 2 * 1024 * 1024


def _encode(value):

    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")


def _digest(value):

    return hashlib.sha256(
        _encode(value)
    ).hexdigest()


def _hold(reason, **details):

    return {
        "status": "HOLD",
        "reason": reason,
        **details,
        "decision_authority": "KX108_ONLY",
        "execution_authorized": False,
        "candidate_source_applied": False,
        "canonical_write": False,
        "memory_write": False,
        "method_promotion": False,
    }


# ==================================================
# 4. EXTRACT SOURCE-BOUND CONSTRUCTION OBSERVATIONS
# ==================================================

def extract_construction_observation(construction):

    if not isinstance(construction, dict):
        raise TypeError("CONSTRUCTION_MAPPING_REQUIRED")

    native = construction

    if construction.get("status") == (
        "STRUCTURALLY_CONFORMING_REPAIR_CANDIDATE"
    ):
        native = construction["native_construction"]

    candidates = []

    for row in native.get("candidate_files", []):

        content = row["full_content"]

        actual_hash = hashlib.sha256(
            content.encode("utf-8")
        ).hexdigest()

        if actual_hash != row["candidate_sha256"]:
            raise ValueError("CANDIDATE_CONTENT_HASH_INVALID")

        candidates.append({

            "path": row["path"],

            "change_kind": row.get("change_kind"),

            "baseline_sha256":
                row["canonical_base_bytes_sha256"],

            "candidate_sha256":
                actual_hash,
        })

    compiled = native.get("compiled_plan", {})

    return {

        "construction_sha256":
            _digest(construction),

        "construction_status":
            construction.get("status"),

        "construction_reason":
            construction.get("reason"),

        "native_status":
            native.get("native_status"),

        "native_plan_sha256":
            compiled.get("native_plan_sha256"),

        "semantic_operations":
            deepcopy(
                compiled.get("semantic_operations", [])
            ),

        "candidate_inventory":
            candidates,

        "selected_symbols_exact_ast_match":
            construction.get(
                "selected_symbols_exact_ast_match"
            ),

        "untargeted_source_ast_preserved":
            construction.get(
                "untargeted_source_ast_preserved"
            ),

        "independent_behavior_verified":
            False,
    }


# ==================================================
# 5. CLASSIFY VERIFICATION OBSERVATIONS
# ==================================================

def classify_repair_verification(construction, verification=None):
    try:
        observation = extract_construction_observation(construction)
        if verification is None:
            return {'status': 'REPAIR_CONSTRUCTION_OBSERVED', 'classification': 'CONSTRUCTION_ONLY', 'construction': observation, 'method_success_established': False, 'method_failure_established': False, 'negative_experience_admissible': False, 'decision_authority': 'KX108_ONLY'}
        if not isinstance(verification, dict):
            return _hold('VERIFICATION_MAPPING_REQUIRED')
        if verification.get('status') == 'NATIVE_STATIC_VERIFICATION_AVAILABLE':
            return {'status': 'REPAIR_STATIC_VERIFICATION_OBSERVED', 'classification': 'STATIC_VERIFICATION_REPORTED', 'construction': observation, 'verification_sha256': _digest(verification), 'native_static_checks_reported': verification.get('native_static_checks_complete'), 'method_success_established': False, 'method_failure_established': False, 'negative_experience_admissible': False, 'decision_authority': 'KX108_ONLY'}
        if verification.get('status') != 'LOCAL_BEHAVIORAL_EXECUTION_RECORDED':
            return {'status': 'REPAIR_VERIFICATION_UNRESOLVED', 'classification': 'VERIFICATION_NOT_COMPLETED', 'construction': observation, 'verification_status': verification.get('status'), 'verification_reason': verification.get('reason'), 'verification_sha256': _digest(verification), 'method_success_established': False, 'method_failure_established': False, 'negative_experience_admissible': False, 'decision_authority': 'KX108_ONLY'}
        request = verification['verification_request']
        receipt = verification['execution_receipt']
        body = request['body']
        if body.get('construction_sha256') != observation['construction_sha256']:
            return _hold('VERIFICATION_CONSTRUCTION_DIVERGENCE')
        if _digest(receipt) != verification['execution_receipt_sha256']:
            return _hold('VERIFICATION_RECEIPT_HASH_INVALID')
        comparison = reconcile_independent_verification_receipt(request, receipt)
        evidence = comparison.get('evidence')
        if not isinstance(evidence, dict):
            return _hold('VERIFICATION_EVIDENCE_UNAVAILABLE', reconciliation=comparison)
        baseline = receipt['baseline_cases']
        candidate = receipt['candidate_cases']
        case_ids = body['oracle_contract']['case_ids']
        if not isinstance(baseline, dict) or not isinstance(candidate, dict) or set(baseline) != set(case_ids) or (set(candidate) != set(case_ids)):
            return _hold('REPAIR_FEEDBACK_CASE_COVERAGE_INVALID')
        statuses = {'PASS', 'FAIL', 'HOLD', 'ERROR'}
        if any((value not in statuses for value in list(baseline.values()) + list(candidate.values()))):
            return _hold('REPAIR_FEEDBACK_CASE_STATUS_INVALID')
        regressions = deepcopy(evidence['regression_case_ids'])
        corrected = deepcopy(evidence['corrected_case_ids'])
        remaining = deepcopy(evidence['remaining_failure_case_ids'])
        unresolved = deepcopy(evidence['unresolved_case_ids'])
        if comparison.get('status') == 'REPORTED_RED_GREEN_CONSISTENT_UNAUTHENTICATED' and (not corrected or regressions or remaining or unresolved):
            return _hold('REPAIR_FEEDBACK_RECONCILIATION_DIVERGENCE')
        if unresolved:
            category = 'REPORTED_EXECUTION_UNRESOLVED'
        elif regressions:
            category = 'REPORTED_REGRESSION'
        elif remaining:
            category = 'REPORTED_REPAIR_INCOMPLETE'
        elif corrected:
            category = 'REPORTED_RED_GREEN_CORRECTION'
        else:
            category = 'NO_REPORTED_CORRECTION'
        return {'status': 'REPAIR_BEHAVIORAL_OBSERVATION_AVAILABLE', 'classification': category, 'construction': observation, 'verification_request_sha256': request['request_sha256'], 'verification_receipt_sha256': _digest(receipt), 'oracle_contract_sha256': body['oracle_contract_sha256'], 'reference_sha256': body['oracle_contract']['reference_sha256'], 'baseline_cases': deepcopy(receipt['baseline_cases']), 'candidate_cases': deepcopy(receipt['candidate_cases']), 'corrected_case_ids': corrected, 'regression_case_ids': regressions, 'remaining_failure_case_ids': remaining, 'unresolved_case_ids': unresolved, 'receipt_execution_authenticated': False, 'reference_independence_certified': False, 'method_success_established': False, 'method_failure_established': False, 'negative_experience_admissible': False, 'decision_authority': 'KX108_ONLY'}
    except Exception as exc:
        return _hold(type(exc).__name__, detail=str(exc)[:2048])


# ==================================================
# 6. BUILD IMMUTABLE FEEDBACK LIFECYCLE RECORDS
# ==================================================

def build_repair_feedback_record(
    observation,
    *,
    session_id,
    method_id=None,
    parent_record_ids=None,
):

    try:

        if not isinstance(observation, dict):
            return _hold("REPAIR_OBSERVATION_REQUIRED")

        if observation.get("decision_authority") != (
            "KX108_ONLY"
        ):
            return _hold("OBSERVATION_AUTHORITY_INVALID")

        category = observation.get("classification")

        kinds = {

            "CONSTRUCTION_ONLY":
                "REPAIR_CONSTRUCTION_OBSERVATION",

            "STATIC_VERIFICATION_REPORTED":
                "REPAIR_VERIFICATION_OBSERVATION",

            "VERIFICATION_NOT_COMPLETED":
                "REPAIR_ENVIRONMENT_OBSERVATION",

            "REPORTED_EXECUTION_UNRESOLVED":
                "REPAIR_VERIFICATION_OBSERVATION",

            "REPORTED_REGRESSION":
                "REPAIR_VERIFICATION_OBSERVATION",

            "REPORTED_REPAIR_INCOMPLETE":
                "REPAIR_VERIFICATION_OBSERVATION",

            "REPORTED_RED_GREEN_CORRECTION":
                "REPAIR_VERIFICATION_OBSERVATION",

            "NO_REPORTED_CORRECTION":
                "REPAIR_VERIFICATION_OBSERVATION",
        }

        if category not in kinds:
            return _hold("REPAIR_OBSERVATION_KIND_INVALID")

        parents = (
            []
            if parent_record_ids is None
            else sorted(set(parent_record_ids))
        )

        payload = {

            "status":
                observation["status"],

            "observation":
                deepcopy(observation),

            "observation_sha256":
                _digest(observation),

            "evidence_level":
                "UNAUTHENTICATED_OBSERVATION",

            "method_failure_established":
                False,

            "method_success_established":
                False,

            "negative_memory_admission":
                False,

            "independent_behavior_verified":
                False,

            "candidate_source_applied":
                False,

            "decision_authority":
                "KX108_ONLY",

            "execution_authorized":
                False,

            "memory_write":
                False,

            "method_promotion":
                False,
        }

        body = {

            "schema":
                "F10_LEARNING_LIFECYCLE_RECORD_V1",

            "artifact_kind":
                kinds[category],

            "method_id":
                method_id,

            "session_id":
                session_id,

            "parent_record_ids":
                parents,

            "producer": {

                "path": Path(__file__).resolve().relative_to(
                    lifecycle._root()
                ).as_posix(),

                "function":
                    "build_repair_feedback_record",

                "source_sha256":
                    hashlib.sha256(
                        Path(__file__).read_bytes()
                    ).hexdigest(),
            },

            "native_status":
                payload["status"],

            "native_payload":
                payload,

            "native_payload_sha256":
                _digest(payload),

            "producer_execution_authenticated":
                False,

            "native_status_preserved":
                True,

            "knowledge_admission":
                False,

            "method_promotion":
                False,

            "automatic_reuse_authorization":
                False,

            "decision_authority":
                "KX108_ONLY",

            "execution_authorized":
                False,
        }

        if len(_encode(body)) > MAX_FEEDBACK_BYTES:
            return _hold("REPAIR_FEEDBACK_BUDGET_EXCEEDED")

        record = {

            "status":
                "LEARNING_LIFECYCLE_RECORD_AVAILABLE",

            "record_id":
                _digest(body),

            "body":
                body,

            "disk_write_performed":
                False,

            "method_promotion":
                False,

            "decision_authority":
                "KX108_ONLY",
        }

        lifecycle.validate_learning_record(record)

        return record

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 7. PERSIST ACTUAL REPAIR FEEDBACK
# ==================================================

def record_repair_feedback(construction, verification=None, *, session_id, method_id=None, parent_record_ids=None, explicit_local_save=False):
    observation = classify_repair_verification(construction, verification)
    if observation.get('status') == 'HOLD':
        return observation
    record = build_repair_feedback_record(observation, session_id=session_id, method_id=method_id, parent_record_ids=parent_record_ids)
    if record.get('status') != 'LEARNING_LIFECYCLE_RECORD_AVAILABLE':
        return record
    persistence = {'status': 'TECHNICAL_SAVE_NOT_REQUESTED'}
    if explicit_local_save is True:
        persistence = lifecycle.persist_learning_record(record, explicit_local_save=True)
        if persistence.get('status') not in {'LEARNING_RECORD_PERSISTED', 'LEARNING_RECORD_ALREADY_PRESENT'}:
            return _hold('REPAIR_FEEDBACK_PERSISTENCE_HELD', persistence=persistence)
    return {'status': 'REPAIR_FEEDBACK_RECORDED', 'classification': observation['classification'], 'observation': observation, 'lifecycle_record': record, 'record_id': record['record_id'], 'persistence': persistence, 'negative_experience_admitted': False, 'method_stabilized': False, 'method_promotion': False, 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'memory_write': False, 'technical_disk_write_performed': persistence.get('technical_disk_write_performed') is True, 'technical_record_persisted': persistence.get('status') in {'LEARNING_RECORD_PERSISTED', 'LEARNING_RECORD_ALREADY_PRESENT'}, 'knowledge_admission': False}


# ==================================================
# 8. PREPARE NATIVE X102 NEGATIVE EXPERIENCE INPUT
# ==================================================

def prepare_negative_repair_experience(
    feedback_record_id,
    *,
    mechanism_id,
    language,
    target,
    symptom,
):

    try:

        values = (
            mechanism_id,
            language,
            target,
            symptom,
        )

        if any(
            not isinstance(value, str) or not value
            for value in values
        ):
            return _hold("NEGATIVE_CONTEXT_INCOMPLETE")

        loaded = lifecycle.reload_learning_record(
            feedback_record_id
        )

        if loaded.get("status") != (
            "LEARNING_RECORD_RELOADED"
        ):
            return loaded

        body = loaded["record"]["body"]

        if body["artifact_kind"] != (
            "REPAIR_VERIFICATION_OBSERVATION"
        ):
            return _hold(
                "NON_BEHAVIORAL_RECORD_NOT_NEGATIVE_EXPERIENCE"
            )

        if body.get("method_id") != mechanism_id:
            return _hold("MECHANISM_CONTEXT_DIVERGENCE")

        payload = body["native_payload"]

        observation = payload["observation"]

        if _digest(observation) != (
            payload["observation_sha256"]
        ):
            return _hold("OBSERVATION_HASH_DIVERGENCE")

        category = observation.get("classification")

        failure_kinds = {

            "REPORTED_REGRESSION":
                "REGRESSION",

            "REPORTED_REPAIR_INCOMPLETE":
                "REPAIR_INCOMPLETE",
        }

        if category not in failure_kinds:
            return _hold("NO_REPORTED_METHOD_FAILURE")

        if observation.get("unresolved_case_ids"):
            return _hold("EXECUTION_FAILURE_NOT_METHOD_FAILURE")

        targets = [

            row

            for row in observation[
                "construction"
            ]["candidate_inventory"]

            if row["path"] == target
        ]

        if len(targets) != 1:
            return _hold("NEGATIVE_TARGET_NOT_UNIQUELY_BOUND")

        candidate = targets[0]

        if not candidate["baseline_sha256"]:
            return _hold("NEGATIVE_BASELINE_SOURCE_REQUIRED")

        arguments = {

            "mechanism_id":
                mechanism_id,

            "language":
                language,

            "target":
                target,

            "source_sha256":
                candidate["baseline_sha256"],

            "candidate_sha256":
                candidate["candidate_sha256"],

            "reference_sha256":
                observation["reference_sha256"],

            "failure_kind":
                failure_kinds[category],

            "symptom":
                symptom,

            "evidence": {

                "feedback_record_id":
                    feedback_record_id,

                "verification_receipt_sha256":
                    observation[
                        "verification_receipt_sha256"
                    ],

                "reported_regressions":
                    observation["regression_case_ids"],

                "reported_remaining_failures":
                    observation[
                        "remaining_failure_case_ids"
                    ],

                "execution_authenticated":
                    False,
            },
        }

        return {

            "status":
                "NEGATIVE_EXPERIENCE_CANDIDATE_PREPARED",

            "native_producer":
                "x102_negative_experience",

            "native_arguments":
                arguments,

            "native_arguments_sha256":
                _digest(arguments),

            "parent_record_id":
                feedback_record_id,

            "native_producer_invoked":
                False,

            "execution_authentication_required":
                True,

            "causal_attribution_required":
                True,

            "negative_experience_admitted":
                False,

            "method_promotion":
                False,

            "decision_authority":
                "KX108_ONLY",

            "execution_authorized":
                False,

            "memory_write":
                False,
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 9. END-TO-END REPAIR OBSERVATION CYCLE
# ==================================================

def run_native_repair_feedback_cycle(construction, *, session_id, method_id=None, oracle_contract=None, behavioral_execution=False, timeout_per_case=60, parent_record_ids=None, explicit_local_save=False):
    try:
        if type(behavioral_execution) is not bool:
            return _hold('BEHAVIORAL_SWITCH_INVALID')
        if type(explicit_local_save) is not bool:
            return _hold('LOCAL_SAVE_SWITCH_INVALID')
        initial = record_repair_feedback(construction, session_id=session_id, method_id=method_id, parent_record_ids=parent_record_ids, explicit_local_save=explicit_local_save)
        if initial.get('status') != 'REPAIR_FEEDBACK_RECORDED':
            return initial
        if behavioral_execution:
            if oracle_contract is None:
                return _hold('ORACLE_CONTRACT_REQUIRED', construction_feedback=initial)
            verification = run_isolated_behavioral_verification(construction, oracle_contract, timeout_per_case=timeout_per_case)
        else:
            verification = run_native_static_verification(construction)
        next_parents = [initial['record_id']] if explicit_local_save else []
        final = record_repair_feedback(construction, verification, session_id=session_id, method_id=method_id, parent_record_ids=next_parents, explicit_local_save=explicit_local_save)
        return {'status': 'REPAIR_FEEDBACK_CYCLE_RECORDED' if final.get('status') == 'REPAIR_FEEDBACK_RECORDED' else 'HOLD', 'construction_feedback': initial, 'verification': verification, 'verification_feedback': final, 'behavioral_execution_requested': behavioral_execution, 'learning_record_lineage_persisted': explicit_local_save and final.get('status') == 'REPAIR_FEEDBACK_RECORDED', 'native_x102_admission_performed': False, 'native_x117_cycle_invoked': False, 'method_promotion': False, 'candidate_source_applied': False, 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'canonical_write': False, 'memory_write': False, 'transient_experience_lineage': {'construction_record_id': initial.get('record_id'), 'verification_record_id': final.get('record_id'), 'persisted_parent_edge': explicit_local_save is True and final.get('status') == 'REPAIR_FEEDBACK_RECORDED'}}
    except Exception as exc:
        return _hold(type(exc).__name__, detail=str(exc)[:2048])


# ==================================================
# 10. RELOAD REPAIR EXPERIENCE CONTINUITY
# ==================================================

def reload_repair_feedback(
    method_id,
    limit=128,
):

    try:

        inventory = lifecycle.reload_method_experiences(
            method_id,
            limit=limit,
        )

        records = [

            record

            for record in inventory.get("records", [])

            if record["body"]["artifact_kind"].startswith(
                "REPAIR_"
            )
        ]

        counts = {}

        for record in records:

            category = record["body"][
                "native_payload"
            ]["observation"]["classification"]

            counts[category] = (
                counts.get(category, 0) + 1
            )

        return {

            "status": (

                "REPAIR_EXPERIENCE_CONTEXT_AVAILABLE"

                if records

                else "REPAIR_EXPERIENCE_CONTEXT_EMPTY"
            ),

            "method_id":
                method_id,

            "records":
                records,

            "classification_counts":
                counts,

            "record_count":
                len(records),

            "inventory_truncated":
                inventory.get("truncated"),

            "historical_records_as_verified_methods":
                False,

            "negative_memory_automatically_modified":
                False,

            "automatic_reuse_authorization":
                False,

            "method_promotion":
                False,

            "decision_authority":
                "KX108_ONLY",

            "memory_write":
                False,
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )
