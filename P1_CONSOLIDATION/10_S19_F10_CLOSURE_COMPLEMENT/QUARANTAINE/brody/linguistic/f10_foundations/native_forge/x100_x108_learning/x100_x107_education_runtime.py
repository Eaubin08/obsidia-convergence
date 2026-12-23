
from copy import deepcopy
from collections import Counter
import json

from .. import construction

from .x100_signature import (
    canonical_signature,
)

from .x101_native_lessons import (
    build_16_lessons,
)

from .x107_probe_scorer import (
    score_probe,
)


def _envelope(operation, payload):

    return construction._envelope(
        operation,
        {
            **payload,
            "global_certification": "HOLD",
            "method_promoted": False,
            "memory_write": False,
            "execution_authorized": False,
        }
    )


def _digest(value):

    return construction._digest(value)


def _lessons():

    lessons = build_16_lessons()

    if len(lessons) != 16:
        raise ValueError(
            "HISTORICAL_LESSON_COUNT_DIVERGENCE"
        )

    identities = [
        lesson["lesson_id"]
        for lesson in lessons
    ]

    if len(set(identities)) != len(identities):
        raise ValueError(
            "DUPLICATE_HISTORICAL_LESSON"
        )

    return lessons


# ==================================================
# X100 - CANONICAL METHOD IDENTITY
# ==================================================

def x100_method_signature(transformation):

    if not isinstance(transformation, dict):
        raise TypeError(
            "TRANSFORMATION_REQUIRED"
        )

    transformation = deepcopy(transformation)

    payload = json.dumps(
        transformation,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
    )

    if len(payload) > 65536:
        raise ValueError(
            "TRANSFORMATION_SIZE_LIMIT"
        )

    return _envelope(
        "X100_METHOD_SIGNATURE",
        {
            "transformation": transformation,

            "canonical_signature":
                canonical_signature(transformation),

            "historical_signature_body":
                True,

            "semantic_equivalence_verified":
                False,

            "method_novelty_verified":
                False,
        }
    )


# ==================================================
# X100 - FIRST FAULT LOCALIZATION
# ==================================================

def x100_first_fault(case, observation):

    if not isinstance(case, dict):
        raise TypeError("CASE_REQUIRED")

    if not isinstance(observation, dict):
        raise TypeError("OBSERVATION_REQUIRED")

    case = deepcopy(case)
    observation = deepcopy(observation)

    identity = case.get("case_id")

    if (
        not isinstance(identity, str)
        or not identity
        or observation.get("case_id") != identity
    ):
        raise ValueError(
            "CASE_IDENTITY_DIVERGENCE"
        )

    if case.get("expected_status") not in {
        "VALID",
        "AMBIGUOUS",
        "INVALID",
        "INSUFFICIENT_EVIDENCE",
    }:
        raise ValueError(
            "EXPECTED_STATUS_INVALID"
        )

    for field in (
        "expected_subject",
        "expected_object",
        "expected_agent",
    ):

        if (
            type(case.get(field)) is not int
            or not 0 <= case[field] <= 4096
        ):
            raise ValueError(
                "REFERENCE_COUNT_INVALID:" + field
            )

    for field in (
        "subject",
        "direct_object",
        "agent",
        "alts_count",
    ):

        if (
            type(observation.get(field)) is not int
            or not 0 <= observation[field] <= 4096
        ):
            raise ValueError(
                "OBSERVATION_COUNT_INVALID:" + field
            )

    for field in (
        "unresolved",
        "missing",
        "group_kinds",
    ):

        values = observation.get(field, [])

        if (
            not isinstance(values, list)
            or len(values) > 4096
            or any(
                not isinstance(value, str)
                for value in values
            )
        ):
            raise ValueError(
                "OBSERVATION_LIST_INVALID:" + field
            )

        observation[field] = values

    if type(observation.get("unselected_alts")) not in {
        int, bool
    }:
        raise ValueError(
            "ALTERNATIVE_EVIDENCE_INVALID"
        )

    if not isinstance(observation.get("status"), str):
        raise ValueError(
            "OBSERVATION_STATUS_INVALID"
        )

    if (
        observation.get("authority") != "KX108_ONLY"
        or observation.get("readonly") is not True
        or observation.get("verified_fact") is True
    ):
        return _envelope(
            "X100_FIRST_FAULT",
            {
                "status": "HOLD",
                "reason": "OBSERVATION_BOUNDARY_INVALID",
                "sigma_invoked": False,
            }
        )

    reference_hash = _digest(case)
    observation_hash = _digest(observation)

    try:

        from .x100_historical_diagnosis import (
            diagnose_first_fault,
        )

    except ImportError as exc:

        return _envelope(
            "X100_FIRST_FAULT",
            {
                "status": "HOLD",
                "reason": "SIGMA_DEPENDENCY_UNAVAILABLE",
                "detail": str(exc)[:2048],
                "sigma_invoked": False,
            }
        )

    result = diagnose_first_fault(
        case,
        observation,
    )

    if (
        _digest(case) != reference_hash
        or _digest(observation) != observation_hash
    ):
        raise ValueError(
            "DIAGNOSTIC_INPUT_MUTATION"
        )

    return _envelope(
        "X100_FIRST_FAULT",
        {
            "status": "DIAGNOSTIC_CANDIDATE_AVAILABLE",

            "diagnostic": result,

            "reference_sha256": reference_hash,

            "observation_sha256": observation_hash,

            "historical_diagnosis_reused": True,

            "sigma_invoked": True,

            "effective_gate": "HOLD",

            "diagnostic_origin": "CALLER_SUPPLIED_OBSERVATION",

            "first_cause_independently_proven": False,

            "new_method_discovered": False,
        }
    )


# ==================================================
# X101 - HISTORICAL EDUCATIONAL INVENTORY
# ==================================================

def x101_education_inventory():

    lessons = _lessons()

    records = []

    for lesson in lessons:

        method = lesson["method"]

        operations = method.get(
            "operations", []
        )

        records.append({
            **lesson,

            "current_origin": "HISTORICAL_EDUCATION",

            "historical_lesson_sha256":
                _digest(lesson),

            "operation_signatures": [
                canonical_signature(op)
                for op in operations
            ],

            "historical_validation_replayed":
                False,

            "current_execution_authorized":
                False,

            "native_learning_verified":
                False,
        })

    return _envelope(
        "X101_EDUCATION_INVENTORY",
        {
            "lessons": records,

            "lesson_count": len(records),

            "historically_executable_count":
                sum(
                    row["executable_in_x101"] is True
                    for row in records
                ),

            "historical_invariant_count":
                sum(
                    row["executable_in_x101"] is False
                    for row in records
                ),

            "source_registry_sha256":
                _digest(lessons),

            "provenance_counts":
                dict(
                    Counter(
                        row["provenance"]
                        for row in records
                    )
                ),

            "all_lessons_native_discoveries":
                False,

            "education_completed":
                False,
        }
    )


# ==================================================
# X101 - EDUCATIONAL METHOD CONSULTATION
# ==================================================

def x101_lesson_consultation(
    language,
    family=None,
    lesson_id=None,
    executable_only=False,
):

    if language not in {"en", "fr"}:
        raise ValueError(
            "LANGUAGE_UNSUPPORTED"
        )

    if type(executable_only) is not bool:
        raise TypeError(
            "EXECUTABLE_FILTER_INVALID"
        )

    for value in (family, lesson_id):

        if value is not None and (
            not isinstance(value, str)
            or not value
            or len(value) > 1024
        ):
            raise ValueError(
                "LESSON_FILTER_INVALID"
            )

    selected = []

    for lesson in _lessons():

        if lesson["language"] not in {
            language, "any"
        }:
            continue

        if (
            family is not None
            and lesson["f10_family"] != family
        ):
            continue

        if (
            lesson_id is not None
            and lesson["lesson_id"] != lesson_id
        ):
            continue

        if (
            executable_only
            and not lesson["executable_in_x101"]
        ):
            continue

        selected.append({
            **lesson,

            "lesson_sha256":
                _digest(lesson),

            "method_sha256":
                _digest(lesson["method"]),

            "operation_signatures": [
                canonical_signature(op)
                for op in lesson["method"].get(
                    "operations", []
                )
            ],

            "current_applicability_verified":
                False,

            "selected_for_execution":
                False,

            "learning_origin":
                "HISTORICAL_TEACHER_PROVENANCE",
        })

    return _envelope(
        "X101_LESSON_CONSULTATION",
        {
            "status":
                "LESSONS_AVAILABLE"
                if selected
                else "HOLD",

            "lessons": selected,

            "lesson_count": len(selected),

            "language": language,

            "family": family,

            "historical_executable_filter":
                executable_only,

            "method_executed": False,

            "native_memory_written": False,

            "education_completed": False,
        }
    )


# ==================================================
# X107 - HISTORICAL STRUCTURAL PROBE SCORING
# ==================================================

def x107_structural_probe_scoring(
    cases,
    observations,
):

    if (
        not isinstance(cases, list)
        or not isinstance(observations, list)
        or not 1 <= len(cases) <= 256
        or len(cases) != len(observations)
    ):
        raise ValueError(
            "PAIRED_PROBE_POPULATION_INVALID"
        )

    cases = deepcopy(cases)
    observations = deepcopy(observations)

    identities = set()

    for case, obs in zip(
        cases, observations
    ):

        if (
            not isinstance(case, dict)
            or not isinstance(obs, dict)
        ):
            raise TypeError(
                "PROBE_RECORD_INVALID"
            )

        identity = case.get("case_id")

        if (
            not isinstance(identity, str)
            or not identity
            or identity in identities
            or obs.get("case_id") != identity
        ):
            raise ValueError(
                "PROBE_CASE_IDENTITY_INVALID"
            )

        identities.add(identity)

        if case.get("expected_status") not in {
            "VALID",
            "AMBIGUOUS",
            "INVALID",
            "INSUFFICIENT_EVIDENCE",
        }:
            raise ValueError(
                "PROBE_CLASS_INVALID"
            )

        for field in (
            "expected_subject",
            "expected_object",
        ):

            value = case.get(field)

            if (
                type(value) is not int
                or not 0 <= value <= 4096
            ):
                raise ValueError(
                    "PROBE_REFERENCE_INVALID:" + field
                )

        for field in (
            "subject", "direct_object"
        ):

            value = obs.get(field)

            if (
                type(value) is not int
                or not 0 <= value <= 4096
            ):
                raise ValueError(
                    "PROBE_OBSERVATION_INVALID:" + field
                )

        if (
            not isinstance(obs.get("missing"), list)
            or any(
                not isinstance(item, str)
                for item in obs["missing"]
            )
        ):
            raise ValueError(
                "PROBE_MISSING_INVENTORY_INVALID"
            )

        if type(obs.get("unselected_alts")) not in {
            bool, int
        }:
            raise ValueError(
                "PROBE_ALTERNATIVES_INVALID"
            )

        if not isinstance(obs.get("status"), str):
            raise ValueError(
                "PROBE_STATUS_INVALID"
            )

        if (
            obs.get("readonly") is not True
            or obs.get("authority") != "KX108_ONLY"
            or obs.get("verified_fact") is True
        ):
            raise ValueError(
                "PROBE_BOUNDARY_INVALID"
            )

    reference_hash = _digest(cases)
    observation_hash = _digest(observations)

    result = score_probe(
        cases,
        observations,
    )

    if (
        _digest(cases) != reference_hash
        or _digest(observations) != observation_hash
    ):
        raise ValueError(
            "PROBE_INPUT_MUTATED"
        )

    return _envelope(
        "X107_STRUCTURAL_PROBE_SCORING",
        {
            "historical_score": result,

            "reference_sha256":
                reference_hash,

            "observation_sha256":
                observation_hash,

            "paired_case_count":
                len(cases),

            "historical_scorer_reused":
                True,

            "complete_dependency_graph_verified":
                False,

            "alternative_inventory_verified":
                False,

            "all_negative_conditions_verified":
                False,

            "independent_execution_verified":
                False,

            "method_admission":
                "HOLD",

            "proof_level":
                "HISTORICAL_PARTIAL_SCORING",
        }
    )
