
"""Source-bound execution of native learning producers.

Preserve original native outputs and status.
Persist technical evidence only.
Never apply candidate source or promote a method.
"""

from pathlib import Path
from copy import deepcopy
from importlib import import_module

import hashlib
import inspect
import json

from . import persistent_learning_lifecycle as lifecycle


HERE = Path(__file__).resolve().parent

CONTRACT_HASH = "efc38dd01d3b348ff3d394c38c25afca5eb1c18f4cfd4bee9071e9a8d7d64f0a"

MAX_INPUT_BYTES = 2 * 1024 * 1024
MAX_OUTPUT_BYTES = 2 * 1024 * 1024
MAX_CANDIDATES = 16


BOUNDARY_FIELDS = {
    "execution_authorized",
    "memory_write",
    "method_promotion",
    "canonical_write",
    "kernel_mutation",
    "repository_write",
    "auto_apply",
    "emits_act",
    "allowed_to_act",
    "external_engine_called",
}


EXECUTABLE_PRODUCERS = {

    "x117_governed_learning_cycle":
        "GOVERNED_LEARNING_CYCLE",

    "x117_governance_review":
        "STABILIZATION_EVIDENCE",

    "x117_method_lifecycle_record":
        "LIFECYCLE_RECORD",

    "x117_native_trajectory_construction":
        "METHOD_CANDIDATE",

    "x117_thermo_trajectory_ranking":
        "TRAJECTORY",

    "x105_supervisor_initialize":
        "SUPERVISION_CHECKPOINT",

    "x105_checkpoint_seal":
        "SUPERVISION_CHECKPOINT",

    "x105_checkpoint_restore":
        "SUPERVISION_CHECKPOINT",

    "x106_learning_wave":
        "GOVERNED_LEARNING_CYCLE",

    "x106_strategy_rotation":
        "TRAJECTORY",

    "x102_negative_experience":
        "NEGATIVE_EXPERIENCE",

    "x108_method_internalization":
        "INTERNALIZATION_EVIDENCE",

    "x108_delayed_reload_contract":
        "TRANSFER_EVIDENCE",

    "x108_transfer_metrics":
        "TRANSFER_EVIDENCE",
}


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
        "memory_write": False,
        "method_promotion": False,
    }


def load_execution_bindings():

    raw = (
        HERE / "GOVERNED_LEARNING_EXECUTION_BINDINGS.json"
    ).read_bytes()

    if hashlib.sha256(raw).hexdigest() != CONTRACT_HASH:
        raise ValueError("EXECUTION_BINDING_HASH_FAILURE")

    return json.loads(raw)["producers"]


def resolve_native_producer(name):

    if name not in EXECUTABLE_PRODUCERS:
        raise ValueError("PRODUCER_NOT_EXECUTION_ALLOWLISTED")

    binding = load_execution_bindings()[name]

    function = lifecycle.resolve_learning_producer(
        binding["path"],
        name,
    )

    actual = Path(
        inspect.getsourcefile(function)
    ).resolve()

    expected = (
        lifecycle._root() / binding["path"]
    ).resolve()

    if actual != expected:
        raise ValueError("LEARNING_PRODUCER_ORIGIN_INVALID")

    if hashlib.sha256(actual.read_bytes()).hexdigest() != (
        binding["sha256"]
    ):
        raise ValueError("LEARNING_PRODUCER_SOURCE_CHANGED")

    return function, binding


# ==================================================
# 4. ADAPT ACTUAL NATIVE RESULT ENVELOPE
# ==================================================

def validate_native_result(result):

    if not isinstance(result, dict):
        raise TypeError("NATIVE_RESULT_MAPPING_REQUIRED")

    if result.get("decision_authority") != "KX108_ONLY":
        raise ValueError("NATIVE_RESULT_AUTHORITY_INVALID")

    if not isinstance(result.get("status"), str):
        raise ValueError("NATIVE_RESULT_STATUS_REQUIRED")

    # Inspect the complete nested result, not only
    # the outer native construction envelope.

    pending = [result]

    visited = 0

    while pending:

        value = pending.pop()
        visited += 1

        if visited > 100000:
            raise ValueError("NATIVE_RESULT_STRUCTURE_BUDGET")

        if isinstance(value, dict):

            for field in BOUNDARY_FIELDS:

                if field in value and value[field] is not False:
                    raise ValueError(
                        "NATIVE_RESULT_BOUNDARY_CONFLICT:"
                        + field
                    )

            if (
                "decision_authority" in value
                and value["decision_authority"] != "KX108_ONLY"
            ):
                raise ValueError(
                    "NESTED_NATIVE_AUTHORITY_DIVERGENCE"
                )

            pending.extend(
                child
                for child in value.values()
                if isinstance(child, (dict, list))
            )

        elif isinstance(value, list):

            pending.extend(
                child
                for child in value
                if isinstance(child, (dict, list))
            )

    if len(_encode(result)) > MAX_OUTPUT_BYTES:
        raise ValueError("NATIVE_RESULT_BUDGET_EXCEEDED")

    return deepcopy(result)


# ==================================================
# 5. EXECUTION RECORD WITH REAL INPUTS AND OUTPUTS
# ==================================================

def invoke_native_learning(

    producer_name,

    arguments,

    *,

    session_id,

    method_id=None,

    parent_record_ids=None,

    explicit_local_save=False,
):

    try:

        if not isinstance(arguments, dict):
            return _hold("LEARNING_ARGUMENTS_REQUIRED")

        inputs = deepcopy(arguments)

        if len(_encode(inputs)) > MAX_INPUT_BYTES:
            return _hold("LEARNING_INPUT_BUDGET_EXCEEDED")

        function, binding = resolve_native_producer(
            producer_name
        )

        inspect.signature(function).bind(**inputs)

        input_sha = _digest(inputs)

        execution_inputs = deepcopy(inputs)

        result = validate_native_result(
            function(**execution_inputs)
        )

        execution_input_sha = _digest(
            execution_inputs
        )

        execution_input_mutated = (
            execution_input_sha != input_sha
        )

        if _digest(inputs) != input_sha:
            return _hold("LEARNING_INPUT_SNAPSHOT_MUTATED")

        payload = {

            "status": result["status"],

            "producer_name": producer_name,

            "producer_source_sha256":
                binding["sha256"],

            "native_arguments": inputs,

            "native_arguments_sha256":
                input_sha,

            "execution_arguments_after_sha256":
                execution_input_sha,

            "execution_arguments_mutated":
                execution_input_mutated,

            "native_result": result,

            "native_result_sha256":
                _digest(result),

            "native_producer_invoked_in_process": True,

            "independent_execution_authentication":
                False,

            "historical_result_reexecuted":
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

        record = lifecycle.build_learning_lifecycle_record(

            artifact_kind=EXECUTABLE_PRODUCERS[
                producer_name
            ],

            native_payload=payload,

            producer_path=binding["path"],

            producer_function=producer_name,

            session_id=session_id,

            method_id=method_id,

            parent_record_ids=parent_record_ids,
        )

        if record.get("status") != (
            "LEARNING_LIFECYCLE_RECORD_AVAILABLE"
        ):
            return _hold(
                "LEARNING_RECORD_CONSTRUCTION_FAILED",
                native_result=result,
                lifecycle_result=record,
            )

        persistence = {
            "status": "TECHNICAL_SAVE_NOT_REQUESTED",
            "technical_disk_write_performed": False,
        }

        if explicit_local_save is True:

            persistence = lifecycle.persist_learning_record(
                record,
                explicit_local_save=True,
            )

            if persistence.get("status") not in {
                "LEARNING_RECORD_PERSISTED",
                "LEARNING_RECORD_ALREADY_PRESENT",
            }:
                return _hold(
                    "LEARNING_RECORD_PERSISTENCE_FAILED",
                    native_result=result,
                    lifecycle_record=record,
                    persistence=persistence,
                )

        return {

            "schema":
                "F10_NATIVE_LEARNING_EXECUTION_V1",

            "status":
                "NATIVE_LEARNING_INVOCATION_RECORDED",

            "producer_name":
                producer_name,

            "native_status":
                result["status"],

            "native_result":
                result,

            "lifecycle_record":
                record,

            "record_id":
                record["record_id"],

            "persistence":
                persistence,

            "native_producer_invoked":
                True,

            "native_result_preserved":
                True,

            "native_method_success_inferred":
                False,

            "independent_execution_authentication":
                False,

            "automatic_reuse_authorization":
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

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 6. EXECUTE EXISTING X117 LEARNING CYCLE
# ==================================================

def run_governed_learning_cycle(state, case, source, *, session_id, method_id=None, negative_experiences=None, use_thermo=False, candidate_budget=4, parent_record_ids=None, explicit_local_save=False, experience_observations=None, expected_target_hashes=None, oracle_contracts=None, behavioral_execution=False, timeout_per_case=60, previous_feedback_projection=None, accepted_feedback_observations=None):
    if type(behavioral_execution) is not bool:
        return _hold('BEHAVIORAL_FLAG_INVALID')
    if behavioral_execution and expected_target_hashes is None:
        return _hold('BEHAVIORAL_TARGET_HASHES_REQUIRED')
    if type(explicit_local_save) is not bool:
        return _hold('EXPLICIT_LOCAL_SAVE_FLAG_INVALID')
    if type(timeout_per_case) is not int or timeout_per_case < 1:
        return _hold('BEHAVIORAL_TIMEOUT_INVALID')
    if not isinstance(state, dict):
        return _hold('LEARNING_STATE_REQUIRED')
    if not isinstance(case, dict):
        return _hold('LEARNING_CASE_REQUIRED')
    if not isinstance(source, str) or not source:
        return _hold('LEARNING_SOURCE_REQUIRED')
    if type(use_thermo) is not bool:
        return _hold('THERMO_SWITCH_INVALID')
    if type(candidate_budget) is not int or not 1 <= candidate_budget <= MAX_CANDIDATES:
        return _hold('LEARNING_CANDIDATE_BUDGET_INVALID')
    if negative_experiences is not None and (not isinstance(negative_experiences, list)):
        return _hold('NEGATIVE_EXPERIENCE_LIST_INVALID')
    previous_repair_revision = None
    if (previous_feedback_projection is None) != (accepted_feedback_observations is None):
        return _hold('PREVIOUS_FEEDBACK_CONTRACT_INCOMPLETE')
    if previous_feedback_projection is not None:
        if experience_observations:
            return _hold('DUPLICATE_EXPERIENCE_REVISION_CHANNELS')
        previous_repair_revision = revise_state_from_obsidure_feedback(state, previous_feedback_projection, accepted_feedback_observations)
        if previous_repair_revision.get('status') != 'OBSIDURE_FEEDBACK_WORKING_STATE_REVISED':
            return previous_repair_revision
        state = previous_repair_revision['working_state']
    procedural_revision = None
    if experience_observations is not None:
        if not isinstance(experience_observations, list):
            return _hold('EXPERIENCE_OBSERVATION_LIST_REQUIRED')
        if experience_observations:
            procedural_revision = revise_learning_state_from_observations(state, experience_observations)
            if procedural_revision.get('status') != 'PROCEDURAL_WORKING_STATE_REVISED':
                return _hold('PROCEDURAL_STATE_REVISION_UNRESOLVED', procedural_revision=procedural_revision)
            if procedural_revision['body'].get('rejected_observations'):
                return _hold('PROCEDURAL_OBSERVATION_COVERAGE_INCOMPLETE', procedural_revision=procedural_revision)
            state = procedural_revision['body']['working_state']
    arguments = {'state': state, 'case': case, 'source': source, 'use_thermo': use_thermo, 'candidate_budget': candidate_budget, 'negative_experiences': negative_experiences}
    execution = invoke_native_learning('x117_governed_learning_cycle', arguments, session_id=session_id, method_id=method_id, parent_record_ids=parent_record_ids, explicit_local_save=explicit_local_save)
    if execution.get('status') != 'NATIVE_LEARNING_INVOCATION_RECORDED':
        return execution
    repair_feedback_batch = None
    if expected_target_hashes is not None:
        from ..live_repair.unified_brody_obsidure_runtime import execute_x117_obsidure_feedback_batch
        repair_feedback_batch = execute_x117_obsidure_feedback_batch(execution, session_id=session_id, expected_target_hashes=expected_target_hashes, oracle_contracts=oracle_contracts, behavioral_execution=behavioral_execution, candidate_budget=candidate_budget, timeout_per_case=timeout_per_case, explicit_local_save=explicit_local_save)
    repair_experience_projection = None
    if isinstance(repair_feedback_batch, dict):
        from ..live_repair.unified_brody_obsidure_runtime import project_x117_repair_experience_candidates
        repair_experience_projection = project_x117_repair_experience_candidates(repair_feedback_batch, case)
    return {'schema': 'F10_GOVERNED_LEARNING_CYCLE_EXECUTION_V1', 'status': 'GOVERNED_LEARNING_CYCLE_RECORDED', 'native_execution': execution, 'record_id': execution['record_id'], 'native_status': execution['native_status'], 'negative_experiences_supplied': len(negative_experiences or []), 'candidate_budget': candidate_budget, 'thermo_requested': use_thermo, 'historical_experiences_auto_injected': False, 'method_promotion': False, 'candidate_source_applied': False, 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'memory_write': False, 'procedural_state_revision': procedural_revision, 'revised_procedural_state_consumed': procedural_revision is not None, 'new_ranking_formula_introduced': False, 'historical_outcome_certified': False, 'native_inner_cycle_status': execution['native_result'].get('result', {}).get('status'), 'native_trajectory_candidate_count': execution['native_result'].get('result', {}).get('candidate_count', 0), 'learning_completed': False, 'invocation_recorded_equals_learning_success': False, 'obsidure_feedback_batch': repair_feedback_batch, 'obsidure_dispatch_requested': expected_target_hashes is not None, 'obsidure_feedback_batch_recorded': isinstance(repair_feedback_batch, dict) and repair_feedback_batch.get('status') == 'X117_OBSIDURE_FEEDBACK_BATCH_RECORDED', 'behavioral_execution_requested': behavioral_execution, 'native_repair_router_revision_completed': False, 'obsidure_experience_projection': repair_experience_projection, 'obsidure_revision_candidates_available': isinstance(repair_experience_projection, dict) and repair_experience_projection.get('status') == 'X117_REPAIR_EXPERIENCE_CANDIDATES_AVAILABLE', 'automatic_experience_admission': False, 'automatic_router_revision': False, 'previous_obsidure_feedback_revision': previous_repair_revision, 'previous_feedback_state_consumed': previous_repair_revision is not None}


# ==================================================
# 7. RELOAD PREVIOUS CYCLE WITHOUT REEXECUTING IT
# ==================================================

def reload_governed_cycle(record_id):

    try:

        loaded = lifecycle.reload_learning_record(
            record_id
        )

        if loaded.get("status") != "LEARNING_RECORD_RELOADED":
            return loaded

        record = loaded["record"]

        body = record["body"]

        if body.get("artifact_kind") != (
            "GOVERNED_LEARNING_CYCLE"
        ):
            return _hold("RECORD_IS_NOT_LEARNING_CYCLE")

        payload = body["native_payload"]

        if payload.get("producer_name") != (
            "x117_governed_learning_cycle"
        ):
            return _hold("RECORD_IS_NOT_X117_CYCLE")

        result = validate_native_result(
            payload["native_result"]
        )

        if _digest(result) != payload["native_result_sha256"]:
            return _hold("CYCLE_RESULT_HASH_DIVERGENCE")

        arguments = payload["native_arguments"]

        if _digest(arguments) != payload[
            "native_arguments_sha256"
        ]:
            return _hold("CYCLE_ARGUMENT_HASH_DIVERGENCE")

        current = load_execution_bindings()[
            "x117_governed_learning_cycle"
        ]

        producer_path = (
            lifecycle._root() / current["path"]
        )

        source_matches = (
            payload["producer_source_sha256"]
            == current["sha256"]
            == hashlib.sha256(
                producer_path.read_bytes()
            ).hexdigest()
        )

        return {

            "status":
                "GOVERNED_LEARNING_CYCLE_RELOADED",

            "record_id":
                record_id,

            "native_arguments":
                arguments,

            "native_result":
                result,

            "native_status":
                result["status"],

            "current_producer_source_matches":
                source_matches,

            "cycle_reexecuted":
                False,

            "automatic_resume_authorized":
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



def revise_learning_state_from_observations(
    state,
    observations,
):

    try:

        if not isinstance(state, dict):
            return _hold("LEARNING_STATE_REQUIRED")

        if not isinstance(observations, list):
            return _hold("EXPERIENCE_OBSERVATION_LIST_REQUIRED")

        if len(observations) > 256:
            return _hold("EXPERIENCE_OBSERVATION_BUDGET")

        required = {
            "method_id",
            "case",
            "passed",
            "cost_ms",
            "note",
            "reference_sha256",
            "observation_sha256",
        }

        # Working-state revision is a registered native producer, not an
        # execution-artifact producer. Keep the existing execution allowlist
        # unchanged; resolve this one historical function via its sealed rail.
        revision_path = "brody/linguistic/f10_foundations/native_forge/x109_x117_learning/x115_x117_routing_runtime.py"
        revision_name = "x117_experience_revision"
        revision = lifecycle.resolve_learning_producer(revision_path, revision_name)
        revision_binding = lifecycle.load_native_learning_bindings()[revision_path]
        actual = Path(inspect.getsourcefile(revision)).resolve()
        if actual != (lifecycle._root() / revision_path).resolve():
            raise ValueError("NATIVE_REVISION_SOURCE_ORIGIN_INVALID")
        if hashlib.sha256(actual.read_bytes()).hexdigest() != revision_binding["sha256"]:
            raise ValueError("NATIVE_REVISION_SOURCE_CHANGED")
        if str(inspect.signature(revision)) != "(" + revision_binding["functions"][revision_name] + ")":
            raise ValueError("NATIVE_REVISION_SIGNATURE_DIVERGENCE")

        working_state = deepcopy(state)

        initial_sha256 = _digest(working_state)

        revisions = []
        rejected = []
        seen = set()

        from ... import construction

        for index, row in enumerate(observations):

            if not isinstance(row, dict):

                rejected.append({
                    "index": index,
                    "reason": "EXPERIENCE_MAPPING_REQUIRED",
                })

                continue

            if not required <= set(row):

                rejected.append({
                    "index": index,
                    "reason": "REVISION_CONTRACT_INCOMPLETE",
                })

                continue

            if type(row["passed"]) is not bool:

                rejected.append({
                    "index": index,
                    "reason": "EXPERIENCE_OUTCOME_INVALID",
                })

                continue

            identity = (
                row["method_id"],
                row["reference_sha256"],
                row["observation_sha256"],
            )

            if not all(
                isinstance(value, str) and value
                for value in identity
            ):
                return _hold("EXPERIENCE_IDENTITY_INVALID")

            if identity in seen:
                continue

            seen.add(identity)

            arguments = {

                key: deepcopy(row[key])

                for key in required
            }

            try:

                result = validate_native_result(
                    revision(
                        state=deepcopy(working_state),
                        **arguments,
                    )
                )

                if result.get("status") != (
                    "STRUCTURAL_RESULT_AVAILABLE"
                ):
                    raise ValueError("NATIVE_REVISION_HELD")

                if result.get("operation") != (
                    "X117_EXPERIENCE_REVISION"
                ):
                    raise ValueError(
                        "NATIVE_REVISION_OPERATION_INVALID"
                    )

                payload = result["result"]

                if construction._digest(payload) != (
                    result.get("result_sha256")
                ):
                    raise ValueError(
                        "NATIVE_REVISION_PAYLOAD_HASH_INVALID"
                    )

                if payload.get("status") != (
                    "WORKING_TRAJECTORY_REVISED"
                ):
                    raise ValueError(
                        "NATIVE_REVISION_STATUS_INVALID"
                    )

                if payload.get("working_state_updated") is not True:
                    raise ValueError(
                        "NATIVE_STATE_NOT_REVISED"
                    )

                updated = payload["state"]

                if not isinstance(updated, dict):
                    raise ValueError(
                        "NATIVE_REVISED_STATE_INVALID"
                    )

                revisions.append({

                    "method_id":
                        row["method_id"],

                    "passed":
                        row["passed"],

                    "observation_sha256":
                        row["observation_sha256"],

                    "reference_sha256":
                        row["reference_sha256"],

                    "previous_state_sha256":
                        _digest(working_state),

                    "revised_state_sha256":
                        _digest(updated),

                    "native_revision":
                        result,

                    "evidence_origin":
                        "CALLER_SUPPLIED",

                    "outcome_independently_verified":
                        False,
                })

                working_state = deepcopy(updated)

            except Exception as exc:

                rejected.append({

                    "index":
                        index,

                    "method_id":
                        row["method_id"],

                    "reason":
                        type(exc).__name__,

                    "detail":
                        str(exc)[:1024],
                })

        body = {

            "initial_state_sha256":
                initial_sha256,

            "working_state":
                working_state,

            "working_state_sha256":
                _digest(working_state),

            "revision_count":
                len(revisions),

            "revisions":
                revisions,

            "rejected_observations":
                rejected,

            "native_router_revision_consumed":
                bool(revisions),

            "canonical_state_mutated":
                False,

            "historical_success_authenticated":
                False,

            "independent_outcome_certified":
                False,
        }

        return {

            "status": (

                "PROCEDURAL_WORKING_STATE_REVISED"

                if revisions

                else "HOLD"
            ),

            "body":
                body,

            "revision_sha256":
                _digest(body),

            "decision_authority":
                "KX108_ONLY",

            "execution_authorized":
                False,

            "memory_write":
                False,

            "method_promotion":
                False,
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )



def revise_state_from_obsidure_feedback(
    state,
    projection,
    accepted_observations,
):

    from ..live_repair.unified_brody_obsidure_runtime import (
        prepare_x117_revision_observations,
    )

    prepared = prepare_x117_revision_observations(

        projection,

        accepted_observations,
    )

    if prepared.get("status") != (
        "X117_REVISION_OBSERVATIONS_AVAILABLE"
    ):

        return prepared

    revision = revise_learning_state_from_observations(

        state,

        prepared["body"]["observations"],
    )

    if revision.get("status") != (
        "PROCEDURAL_WORKING_STATE_REVISED"
    ):

        return _hold(

            "OBSIDURE_FEEDBACK_REVISION_HELD",

            prepared_observations=prepared,

            native_revision=revision,
        )

    body = revision["body"]

    if body.get("rejected_observations"):

        return _hold(

            "OBSIDURE_FEEDBACK_REVISION_INCOMPLETE",

            native_revision=revision,
        )

    return {

        "status":
            "OBSIDURE_FEEDBACK_WORKING_STATE_REVISED",

        "prepared_observations":
            prepared,

        "native_revision":
            revision,

        "working_state":
            body["working_state"],

        "working_state_sha256":
            body["working_state_sha256"],

        "revision_count":
            body["revision_count"],

        "existing_native_router_used":
            True,

        "historical_ranking_formula_modified":
            False,

        "canonical_state_mutated":
            False,

        "independent_learning_success_certified":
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
