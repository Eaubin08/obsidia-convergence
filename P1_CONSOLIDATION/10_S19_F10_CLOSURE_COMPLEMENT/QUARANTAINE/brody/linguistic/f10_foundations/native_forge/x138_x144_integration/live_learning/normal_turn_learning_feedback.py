
"""Normal conversational turn learning feedback.

Observed structural difficulties can trigger
consultative learning memory retrieval.

Conversation text is never interpreted as an
authorized repository modification.
"""

from collections import Counter
from copy import deepcopy
import hashlib
import json

from .active_procedural_experience import (
    build_executable_experience_context,
    select_procedural_experience,
    construct_from_procedural_experience,
    run_experience_conditioned_learning,
)

from .historical_learning_import import (
    import_historical_learning,
)


MAX_TEXT_LENGTH = 16384
MAX_SCAN_NODES = 4096
MAX_SCAN_DEPTH = 10
MAX_DIFFICULTIES = 32
MAX_HISTORICAL_MATCHES = 16


STRUCTURAL_FAILURE_STATES = {
    "HOLD",
    "MULTI",
    "AMBIGUOUS",
    "UNDERDETERMINED",
    "INSUFFICIENT_EVIDENCE",
    "STRUCTURAL_CONTRADICTION",
    "NEEDS_SEMANTIC_DECOMPOSITION",
    "NO_COMPATIBLE_METHOD",
}


STRUCTURAL_CONFLICT_FIELDS = {
    "contradictions",
    "structural_conflicts",
    "unresolved_relations",
    "unresolved_references",
    "unresolved_dependencies",
    "ambiguities",
    "unresolved_ambiguities",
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


# ==================================================
# 3. DETECT ACTUAL OBSERVED STRUCTURAL DIFFICULTIES
# ==================================================

def extract_turn_learning_difficulties(
    linguistic_evidence,
    semantic_context,
):

    roots = {
        "linguistic": linguistic_evidence,
        "semantic": semantic_context,
    }

    difficulties = []
    visited = 0
    truncated = False

    def append(record):

        nonlocal truncated

        if len(difficulties) >= MAX_DIFFICULTIES:
            truncated = True
            return

        record["observation_sha256"] = _digest(record)

        difficulties.append(record)

    def visit(value, path, depth):

        nonlocal visited, truncated

        visited += 1

        if (
            visited > MAX_SCAN_NODES
            or depth > MAX_SCAN_DEPTH
        ):

            truncated = True
            return

        if isinstance(value, dict):

            status = value.get("status")
            reason = value.get("reason")

            if (
                isinstance(status, str)
                and status in STRUCTURAL_FAILURE_STATES
            ):

                append({
                    "source_path": list(path),
                    "observed_status": status,
                    "observed_reason": (
                        reason
                        if isinstance(reason, str)
                        else None
                    ),
                    "observation_kind":
                        "NATIVE_STRUCTURAL_STATUS",
                    "causal_diagnosis_proven": False,
                })

            for key, child in value.items():

                if not isinstance(key, str):
                    continue

                if key in STRUCTURAL_CONFLICT_FIELDS:

                    if isinstance(child, list) and child:

                        append({
                            "source_path":
                                list(path) + [key],
                            "observation_kind":
                                "REPORTED_STRUCTURAL_CONFLICT",
                            "observed_field": key,
                            "reported_item_count":
                                len(child),
                            "reported_items":
                                deepcopy(child[:8]),
                            "causal_diagnosis_proven":
                                False,
                        })

                if isinstance(child, (dict, list)):

                    visit(
                        child,
                        path + (key,),
                        depth + 1,
                    )

                if visited > MAX_SCAN_NODES:
                    return

        elif isinstance(value, list):

            for index, child in enumerate(value[:128]):

                if isinstance(child, (dict, list)):

                    visit(
                        child,
                        path + (str(index),),
                        depth + 1,
                    )

                if visited > MAX_SCAN_NODES:
                    return

    for name, value in roots.items():

        if isinstance(value, (dict, list)):

            visit(value, (name,), 0)

    unique = {}

    for record in difficulties:

        unique[
            record["observation_sha256"]
        ] = record

    return {
        "status": (
            "STRUCTURAL_DIFFICULTIES_OBSERVED"
            if unique
            else "NO_STRUCTURAL_DIFFICULTY_OBSERVED"
        ),
        "difficulties": list(unique.values()),
        "difficulty_count": len(unique),
        "visited_structure_count": visited,
        "scan_truncated": truncated,
        "causal_diagnosis_proven": False,
        "absence_of_observation_means_correctness": False,
        "decision_authority": "KX108_ONLY",
    }


# ==================================================
# 4. HISTORICAL EXPERIENCE CONSULTATION
# ==================================================

def consult_turn_historical_experiences(
    difficulties,
    language,
    *,
    include_teacher=True,
):

    if language not in {"fr", "en"}:
        return _hold("UNSUPPORTED_LEARNING_LANGUAGE")

    if type(include_teacher) is not bool:
        return _hold("TEACHER_POLICY_INVALID")

    if not isinstance(difficulties, list):
        return _hold("DIFFICULTY_LIST_REQUIRED")

    if len(difficulties) > MAX_DIFFICULTIES:
        return _hold("DIFFICULTY_BUDGET_EXCEEDED")

    inventory = import_historical_learning(
        explicit_local_save=False,
    )

    if inventory.get("status") != (
        "HISTORICAL_IMPORT_CANDIDATES_AVAILABLE"
    ):
        return inventory

    observed_labels = set()

    for item in difficulties:

        for key in (
            "observed_status",
            "observed_reason",
            "observed_field",
        ):

            value = item.get(key)

            if isinstance(value, str) and value:

                observed_labels.add(
                    value.casefold()
                )

    matches = []
    unaligned = 0

    fields = (
        "failure_kind",
        "symptom",
        "observed_symptom",
        "observed_error",
        "reason",
        "status",
        "verdict",
        "cluster_key",
        "failure_reason",
    )

    for record in inventory["records"]:

        body = record["body"]

        payload = body["native_payload"]

        row = payload["historical_payload"]

        origin = payload[
            "declared_origin_class"
        ]

        if include_teacher is not True:

            if origin not in {
                "DECLARED_NATIVE_REUSED",
                "DECLARED_NATIVE_DISCOVERED",
                "DECLARED_NATIVE_CONSTRUCTED",
            }:
                continue

        if row.get("language") != language:

            unaligned += 1
            continue

        exact = []

        for field in fields:

            value = row.get(field)

            if (
                isinstance(value, str)
                and value.casefold() in observed_labels
            ):

                exact.append({
                    "field": field,
                    "value": value,
                })

        if not exact:
            continue

        matches.append({
            "record_id": record["record_id"],
            "artifact_kind": body["artifact_kind"],
            "method_id": body.get("method_id"),
            "historical_source":
                payload["historical_source"],
            "historical_status_fields":
                payload["historical_status_fields"],
            "historical_provenance":
                payload["historical_provenance"],
            "declared_origin_class": origin,
            "exact_label_matches": exact,
            "historical_payload_sha256":
                payload["historical_payload_sha256"],
            "preconditions_satisfied": None,
            "compatible_method_certified": False,
        })

    matches.sort(
        key=lambda row: (
            -len(row["exact_label_matches"]),
            row["record_id"],
        )
    )

    return {
        "status": (
            "HISTORICAL_CONSULTATION_CANDIDATES_AVAILABLE"
            if matches
            else "NO_EXACT_HISTORICAL_LABEL_MATCH"
        ),
        "historical_record_count":
            inventory["historical_record_count"],
        "matches":
            matches[:MAX_HISTORICAL_MATCHES],
        "total_match_count":
            len(matches),
        "unaligned_language_record_count":
            unaligned,
        "observed_labels":
            sorted(observed_labels),
        "retrieval_basis":
            "EXACT_DECLARED_LANGUAGE_AND_STATUS_LABEL",
        "semantic_equivalence_inferred": False,
        "historical_record_as_executable_method": False,
        "automatic_reuse_authorization": False,
        "decision_authority": "KX108_ONLY",
        "memory_write": False,
        "method_promotion": False,
    }


# ==================================================
# 5. BUILD LEARNING CONTEXT FROM NORMAL TURN
# ==================================================

def build_normal_turn_learning_context(
    text,
    language,
    session_id,
    *,
    linguistic_evidence=None,
    semantic_context=None,
    memory_context=None,
    include_teacher=True,
):

    try:

        if not isinstance(text, str) or not text:
            return _hold("TURN_TEXT_REQUIRED")

        if len(text) > MAX_TEXT_LENGTH:
            return _hold("TURN_LEARNING_TEXT_BUDGET")

        if language not in {"fr", "en"}:
            return _hold("TURN_LEARNING_LANGUAGE_INVALID")

        if not isinstance(session_id, str) or not session_id:
            return _hold("TURN_SESSION_ID_REQUIRED")

        observations = extract_turn_learning_difficulties(
            linguistic_evidence,
            semantic_context,
        )

        if observations["status"] == (
            "NO_STRUCTURAL_DIFFICULTY_OBSERVED"
        ):

            return {
                "status": "LEARNING_NOT_TRIGGERED",
                "reason":
                    "NO_OBSERVED_STRUCTURAL_DIFFICULTY",
                "observations": observations,
                "native_learning_cycle_invoked": False,
                "automatic_source_repair": False,
                "decision_authority": "KX108_ONLY",
                "execution_authorized": False,
                "memory_write": False,
                "method_promotion": False,
            }

        historical = consult_turn_historical_experiences(

            observations["difficulties"],

            language,

            include_teacher=include_teacher,
        )

        executable = build_executable_experience_context(
            include_teacher=include_teacher,
        )

        methods = []

        for item in historical.get("matches", []):

            method_id = item.get("method_id")

            if (
                isinstance(method_id, str)
                and method_id not in methods
            ):

                methods.append(method_id)

        memory_reference = None

        if isinstance(memory_context, dict):

            memory_reference = memory_context.get(
                "context_sha256"
            )

        candidate = {

            "schema":
                "F10_TURN_LEARNING_REQUEST_CANDIDATE_V1",

            "session_id":
                session_id,

            "language":
                language,

            "source_text":
                text,

            "source_text_sha256":
                hashlib.sha256(
                    text.encode("utf-8")
                ).hexdigest(),

            "observations":
                observations["difficulties"],

            "historical_record_ids": [

                row["record_id"]

                for row in historical.get("matches", [])
            ],

            "historically_referenced_method_ids":
                methods,

            "memory_context_ref":
                memory_reference,

            "typed_repair_domain":
                None,

            "target_source":
                None,

            "independent_reference":
                None,

            "native_learning_state":
                None,

            "missing_execution_inputs": [

                "TYPED_DOMAIN",

                "TARGET_SOURCE_IF_REQUIRED",

                "INDEPENDENT_REFERENCE",

                "NATIVE_LEARNING_STATE",

                "VALIDATED_CASE_CONTRACT",
            ],

            "automatic_repair_authorized":
                False,

            "execution_authorized":
                False,

            "decision_authority":
                "KX108_ONLY",
        }

        candidate["candidate_sha256"] = _digest(
            candidate
        )

        return {

            "schema":
                "F10_NORMAL_TURN_LEARNING_CONTEXT_V1",

            "status":
                "TURN_LEARNING_CONTEXT_AVAILABLE",

            "observations":
                observations,

            "historical_consultation":
                historical,

            "native_executable_experience_context":
                executable,

            "learning_request_candidate":
                candidate,

            "structural_difficulty_triggered":
                True,

            "native_experience_inventory_consulted":
                True,

            "historical_method_selected":
                False,

            "native_learning_cycle_invoked":
                False,

            "native_repair_request_completed":
                False,

            "automatic_repair_authorized":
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
# 6. CONSUME AN EXPLICIT TYPED LEARNING REQUEST
# ==================================================

def consume_typed_turn_learning_request(
    *,
    operation,
    arguments,
):

    if not isinstance(arguments, dict):
        return _hold("TYPED_ARGUMENTS_REQUIRED")

    operations = {

        "SELECT_PROCEDURAL_EXPERIENCE":
            select_procedural_experience,

        "CONSTRUCT_FROM_PROCEDURAL_EXPERIENCE":
            construct_from_procedural_experience,

        "RUN_EXPERIENCE_CONDITIONED_LEARNING":
            run_experience_conditioned_learning,
    }

    if operation not in operations:
        return _hold("TYPED_LEARNING_OPERATION_UNKNOWN")

    try:

        result = operations[operation](
            **deepcopy(arguments)
        )

        return {

            "status":
                "TYPED_LEARNING_REQUEST_CONSUMED",

            "operation":
                operation,

            "native_result":
                result,

            "native_result_sha256":
                _digest(result),

            "native_success_inferred":
                False,

            "candidate_source_applied":
                False,

            "automatic_reuse_authorization":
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
