
from copy import deepcopy
from pathlib import Path
import ast
import hashlib
import json
import math

from .. import construction

from . import x115_x117_routing_runtime as routing
from . import x117_cognitive_organs_runtime as organs
from . import x109_x117_advanced_runtime as advanced

from .x117_native_thermo_ranking import (
    score_with_native_thermo,
)

from ..x100_x108_learning import (
    x107_x108_internalization_runtime as relative,
)

from ..x100_x108_learning import (
    x102_x104_learning_runtime as negative,
)


TARGETS = {
    "fr": "brody/linguistic/french_grammar.py",
    "en": "brody/linguistic/english_grammar.py",
}

MAX_SOURCE = 500000

TRAJECTORY_METHODS = {

    "M_FAST_BASELINE": {
        "fr": [],
        "en": [],
    },

    "M_NAIVE_LIT": {
        "fr": ["X116_H_A1"],
    },

    "M_HIST_REUSE_E4_H2": {
        "fr": ["X109_H2"],
    },

    "M_ADAPTED_COMPOSED_D4": {
        "fr": ["X116_H_A2_D4"],
        "en": ["X115_G1"],
    },

    "M_QWEN_DONT_TEACHER": {},
}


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


def _sha(source):
    return hashlib.sha256(
        source.encode("utf-8")
    ).hexdigest()


def _text(value, limit=65536):

    if (
        not isinstance(value, str)
        or not value
        or len(value) > limit
    ):
        raise ValueError("TEXT_FIELD_INVALID")

    return value


def _hash(value):

    if (
        not isinstance(value, str)
        or len(value) != 64
        or any(
            c not in "0123456789abcdef"
            for c in value
        )
    ):
        raise ValueError("SHA256_REQUIRED")

    return value


def _source(source):

    if (
        not isinstance(source, str)
        or not 1 <= len(source) <= MAX_SOURCE
    ):
        raise ValueError("SOURCE_SIZE_INVALID")

    ast.parse(source)

    return source


def _strings(values, limit=256):

    if (
        not isinstance(values, list)
        or len(values) > limit
        or any(
            not isinstance(item, str)
            or not item
            or len(item) > 8192
            for item in values
        )
    ):
        raise ValueError("STRING_INVENTORY_INVALID")

    return deepcopy(values)


def _result(envelope):

    if not isinstance(envelope, dict):
        raise TypeError("NATIVE_ENVELOPE_INVALID")

    if envelope.get("status") == "HOLD":

        return {
            "status": "HOLD",
            "reason": envelope.get(
                "reason", "NATIVE_HOLD"
            ),
        }

    if (
        envelope.get("schema")
        != "F10_NATIVE_CONSTRUCTION_V1"
        or envelope.get("decision_authority")
            != "KX108_ONLY"
        or envelope.get("verified_fact")
            is not False
        or envelope.get("memory_write")
            is not False
        or envelope.get("execution_authorized")
            is not False
    ):
        raise ValueError(
            "NATIVE_ENVELOPE_BOUNDARY_INVALID"
        )

    result = envelope.get("result")

    if not isinstance(result, dict):
        raise TypeError("NATIVE_RESULT_INVALID")

    return deepcopy(result)


# ==================================================
# X117 - ORIGINAL TWELVE-STEP GOVERNANCE REVIEW
# ==================================================

def x117_governance_review(
    candidate,
    source,
    sigma_signal=None,
):

    operation = "X117_GOVERNANCE_REVIEW"

    source = _source(source)

    if not isinstance(candidate, dict):
        raise TypeError("CANDIDATE_REQUIRED")

    candidate = deepcopy(candidate)

    _text(candidate.get("method_id"), 256)

    if _sha(source) != candidate.get(
        "source_sha256"
    ):
        raise ValueError(
            "CANDIDATE_SOURCE_HASH_DIVERGENCE"
        )

    domain = _strings(
        candidate.get("applicability_domain")
    )

    preconditions = _strings(
        candidate.get("preconditions")
    )

    provenance = candidate.get(
        "teacher_provenance"
    )

    if provenance not in {
        "NONE",
        "TEACHER_SUPPLIED_E4",
        "TEACHER_SUPPLIED_QWEN",
    }:
        raise ValueError(
            "TEACHER_PROVENANCE_INVALID"
        )

    try:

        from .x117_historical_governance import (
            run_12_step_gate,
        )

        from apps.obsidia_api.brody_memory_promotion_guard import (
            build_memory_promotion_guard_packet,
        )

    except ImportError as exc:

        return _envelope(
            operation,
            {
                "status": "HOLD",
                "reason":
                    "CANONICAL_GOVERNANCE_DEPENDENCY_UNAVAILABLE",
                "detail": str(exc)[:2048],
                "historical_gate_invoked": False,
            }
        )

    sigma_review = None

    if sigma_signal is not None:

        if not isinstance(sigma_signal, dict):
            raise TypeError("SIGMA_SIGNAL_INVALID")

        sigma_review = _result(
            organs.x117_sigma_guard_review(
                sigma_signal,
                _digest(sigma_signal),
            )
        )

    guard = build_memory_promotion_guard_packet(
        request_text="F10 readonly governance review"
    )

    # Caller declarations never become certified
    # red-green or independent exam evidence.

    normalized = {
        "method_id": candidate["method_id"],
        "teacher_provenance": provenance,
        "applicability_domain": domain,
        "preconditions": preconditions,

        "sigma_consistency_status":
            "UNVERIFIED",

        "red_green_passed": False,

        "independent_exam_passed": False,

        "historical_regressions": None,

        "ambiguities_preserved": False,

        "false_attachments": None,

        "source_sha256": _sha(source),

        "target_lifecycle": "METHOD_HOLD",
    }

    historic = run_12_step_gate(
        normalized,
        False,
        guard,
    )

    # The original gate treats absent evidence
    # as a negative result. Preserve the distinction
    # between demonstrated failure and unknown.

    steps = {}

    for name, value in historic["steps"].items():

        if name in {
            "3_sigma_consistency",
            "6_red_green",
            "7_independent_exam",
            "8_no_historical_regression",
            "9_ambiguities_preserved",
            "10_no_false_attachments",
        }:

            steps[name] = "UNVERIFIED"

        else:

            steps[name] = (
                "PASS" if value else "FAIL"
            )

    return _envelope(
        operation,
        {
            "status": "GOVERNANCE_REVIEW_AVAILABLE",

            "method_id": candidate["method_id"],

            "source_sha256": _sha(source),

            "steps": steps,

            "step_count": len(steps),

            "historical_gate_invoked": True,

            "historical_raw_result":
                historic,

            "sigma_review":
                sigma_review,

            "declared_preconditions_satisfied":
                False,

            "actual_candidate_execution_verified":
                False,

            "independent_exam_verified":
                False,

            "method_lifecycle":
                "METHOD_HOLD",

            "permanent_rejection":
                False,

            "sandbox_authorized":
                False,

            "memory_promotion_authorized":
                False,

            "effective_gate":
                "HOLD",
        }
    )


# ==================================================
# X117 - NATIVE THERMO TRAJECTORY RANKING
# ==================================================

def x117_thermo_trajectory_ranking(
    state,
    case,
):

    operation = "X117_THERMO_TRAJECTORY_RANKING"

    state, router, _ = routing._restore(state)

    case = routing._case(case)

    baseline = router.rank_candidates(case)

    router.use_thermo = True

    def callback(**kwargs):

        # The historical scorer passes has_proof=True
        # on historical priors. Do not retain that
        # unsupported proof claim.

        kwargs.pop("has_proof", None)

        return organs.thermo_observation(
            **kwargs
        )

    rows = []

    for method_id in router.candidates:

        try:

            row = score_with_native_thermo(
                router,
                method_id,
                case,
                _thermo_callback=callback,
            )

        except Exception as exc:

            return _envelope(
                operation,
                {
                    "status": "HOLD",

                    "reason":
                        "NATIVE_THERMO_RANKING_BLOCKED",

                    "detail": str(exc)[:2048],

                    "error_type":
                        type(exc).__name__,

                    "baseline_ranking": baseline,

                    "thermo_ranking": [],

                    "thermo_feedback_complete": False,

                    "silent_fallback_used": False,

                    "method_selected": False,
                }
            )

        rows.append(row)

    rows.sort(
        key=lambda row: row["score"],
        reverse=True,
    )

    partial = [row["method_id"] for row in rows if isinstance(row.get("thermo"), dict)
               and (row["thermo"].get("ranking_input_status") != "ALL_PROJECTION_INPUTS_AVAILABLE"
                    or row["thermo"].get("ranking_dissipation_fallback") is True)]
    return _envelope(
        operation,
        {
            "status": "THERMO_RANKING_PARTIAL_PRIOR_FALLBACK" if partial else "THERMO_RANKING_AVAILABLE",
            "partial_thermo_method_ids": partial,
            "historical_fallback_used": bool(partial),

            "baseline_ranking": baseline,

            "thermo_ranking": rows,

            "case_sha256": _digest(case),

            "state_sha256": _digest(state),

            "historical_scoring_formula_reused":
                True,

            "thermo_feedback_complete": not partial,

            "historical_prior_origin_preserved":
                True,

            "current_truth_independently_verified":
                False,

            "physical_energy_measured":
                False,

            "thermo_can_override_kx108":
                False,

            "method_selected":
                False,

            "native_memory_written":
                False,
        }
    )


# ==================================================
# X117 - SOURCE-BOUND TRAJECTORY CONSTRUCTION
# ==================================================

def _build_trajectory(
    source,
    method_id,
    language,
):

    source = _source(source)

    if language not in TARGETS:
        raise ValueError("LANGUAGE_UNSUPPORTED")

    if method_id not in TRAJECTORY_METHODS:
        raise ValueError("TRAJECTORY_UNKNOWN")

    if method_id == "M_QWEN_DONT_TEACHER":

        return {
            "status": "HOLD",
            "reason": "TEACHER_DISABLED",
            "method_id": method_id,
            "candidate_source": None,
        }

    if method_id == "M_NAIVE_LIT":

        return {
            "status": "HOLD",
            "reason": "HISTORICAL_NEGATIVE_CONTROL_ONLY",
            "method_id": method_id,
            "candidate_source": None,
        }

    bindings = TRAJECTORY_METHODS[
        method_id
    ].get(language)

    if bindings is None:

        return {
            "status": "HOLD",
            "reason": "NO_NATIVE_LANGUAGE_BINDING",
            "method_id": method_id,
            "candidate_source": None,
        }

    if not bindings:

        return {
            "status": "BASELINE_AVAILABLE",
            "method_id": method_id,
            "source_sha256": _sha(source),
            "candidate_source": None,
            "baseline_unchanged": True,
        }

    current = source

    trace = []

    for binding in bindings:

        result = _result(
            advanced.x109_x116_method_transformation(
                current,
                binding,
            )
        )

        trace.append({
            "historical_binding": binding,

            "status": result.get("status"),

            "reason": result.get("reason"),

            "before_sha256": _sha(current),

            "result_sha256": _digest(result),
        })

        if result.get("status") != (
            "TRANSFORMATION_CANDIDATE_AVAILABLE"
        ):

            return {
                "status": "HOLD",

                "reason":
                    "NATIVE_TRANSFORMATION_UNAVAILABLE",

                "method_id": method_id,

                "blocked_binding": binding,

                "trace": trace,

                "candidate_source": None,

                "partial_candidate_applied":
                    False,
            }

        candidate = _source(
            result["candidate_source"]
        )

        if _sha(candidate) != result["after_sha256"]:
            raise ValueError(
                "CANDIDATE_HASH_DIVERGENCE"
            )

        current = candidate

    compile(
        current,
        "<f10_native_trajectory>",
        "exec",
    )

    return {
        "status":
            "TRAJECTORY_CANDIDATE_AVAILABLE",

        "method_id": method_id,

        "target": TARGETS[language],

        "language": language,

        "before_sha256": _sha(source),

        "after_sha256": _sha(current),

        "candidate_source": current,

        "historical_bindings": bindings,

        "trace": trace,

        "syntax_valid": True,

        "full_historical_trajectory_reproduced":
            False,

        "functional_improvement_verified":
            False,

        "source_file_written":
            False,

        "candidate_executed":
            False,

        "new_method_discovered":
            False,
    }


def x117_native_trajectory_construction(
    source,
    method_id,
    language,
):

    return _envelope(
        "X117_NATIVE_TRAJECTORY_CONSTRUCTION",
        _build_trajectory(
            source,
            method_id,
            language,
        ),
    )


# ==================================================
# X117 - METHOD VERSION AND LIFECYCLE RECORD
# ==================================================

def x117_method_lifecycle_record(
    method_id,
    version,
    source,
    applicability_domain,
    preconditions,
    provenance,
    parent_method_ids=None,
    supersedes_method_id=None,
    rollback_source_sha256=None,
):

    operation = "X117_METHOD_LIFECYCLE_RECORD"

    _text(method_id, 256)
    _text(version, 256)
    _text(provenance, 1024)

    source = _source(source)

    domain = _strings(applicability_domain)
    preconditions = _strings(preconditions)

    parents = _strings(
        parent_method_ids or []
    )

    if method_id in parents:
        raise ValueError(
            "DIRECT_METHOD_LINEAGE_CYCLE"
        )

    if supersedes_method_id is not None:

        _text(supersedes_method_id, 256)

        _hash(rollback_source_sha256)

        if supersedes_method_id == method_id:

            raise ValueError(
                "SELF_SUPERSESSION_INVALID"
            )

    elif rollback_source_sha256 is not None:

        _hash(rollback_source_sha256)

    historical = json.loads(
        (
            Path(__file__).parent
            / "X117_HISTORICAL_LIFECYCLE_REGISTRY.json"
        ).read_text(encoding="utf-8")
    )

    related = [
        record for record in historical
        if record["method_id"] == method_id
        or record["method_id"] in parents
        or record["method_id"] == supersedes_method_id
    ]

    core = {

        "schema":
            "F10_X117_METHOD_LIFECYCLE_V1",

        "method_id": method_id,

        "method_version": version,

        "source_sha256": _sha(source),

        "applicability_domain": domain,

        "preconditions": preconditions,

        "declared_provenance": provenance,

        "parent_method_ids": parents,

        "supersedes_method_id":
            supersedes_method_id,

        "rollback_source_sha256":
            rollback_source_sha256,

        "historical_lineage":
            related,

        "lifecycle":
            "METHOD_CANDIDATE",

        "decision_authority":
            "KX108_ONLY",
    }

    return _envelope(
        operation,
        {
            "record": core,

            "record_sha256": _digest(core),

            "actual_source_hash_bound": True,

            "historical_identifier_hash_distinguished":
                True,

            "historical_registry_preserved": True,

            "supersession_applied": False,

            "rollback_executed": False,

            "prior_method_deleted": False,

            "provenance_independently_verified":
                False,

            "native_memory_written": False,

            "method_admitted": False,
        }
    )


# ==================================================
# X117 - AUTOMATIC GOVERNED COGNITIVE CYCLE
# ==================================================

def x117_governed_learning_cycle(
    state,
    case,
    source,
    use_thermo=False,
    candidate_budget=4,
    negative_experiences=None,
):

    operation = "X117_GOVERNED_LEARNING_CYCLE"

    state, router, _ = routing._restore(state)

    case = routing._case(case)

    source = _source(source)

    language = case["language"]

    if type(use_thermo) is not bool:
        raise TypeError("THERMO_FLAG_INVALID")

    if (
        type(candidate_budget) is not int
        or not 1 <= candidate_budget <= 8
    ):
        raise ValueError("CANDIDATE_BUDGET_INVALID")

    negatives = negative._negative_inventory(
        negative_experiences or []
    )

    source_hash = _sha(source)

    reference_hash = _digest(case)

    stages = {}

    def stage(name, callback):

        try:

            result = _result(callback())

        except Exception as exc:

            result = {
                "status": "HOLD",
                "reason": type(exc).__name__,
                "detail": str(exc)[:1024],
            }

        stages[name] = {
            "status": result.get(
                "status",
                "RESULT_AVAILABLE",
            ),

            "result_sha256": _digest(result),

            "result": result,
        }

        return result

    # 1. Consult actual recovered procedural memory.

    memory = stage(
        "PROCEDURAL_MEMORY",

        lambda:
            routing.x116_procedural_method_memory()
    )

    # 2. Reconstruct the historical multidimensional
    # memory and query its seven meaning intents.

    multidimensional = stage(
        "MULTIDIMENSIONAL_MEMORY",

        organs.x117_multidimensional_memory,
    )

    # 3. Invoke the canonical native grammar parser.

    def observe():

        if language == "fr":

            from brody.linguistic.french_grammar import (
                parse_utterance,
            )

            frame = parse_utterance(
                case["surface"],
                language="fr",
            )

        elif language == "en":

            from brody.linguistic.english_grammar import (
                parse_english_utterance,
            )

            frame = parse_english_utterance(
                case["surface"],
            )

        else:

            raise ValueError(
                "NATIVE_OBSERVATION_LANGUAGE_UNSUPPORTED"
            )

        # Preserve the actual parser output.
        # Do not manufacture a scoring observation.

        plain = organs._plain(frame)

        return _envelope(
            "X117_NATIVE_OBSERVATION",
            {
                "status": "NATIVE_PARSE_AVAILABLE",
                "frame": plain,
                "reference_sha256": reference_hash,
                "producer_invoked": True,
                "independent_oracle_verified": False,
            }
        )

    observation = stage(
        "BRODY_NATIVE_OBSERVATION",
        observe,
    )

    # 4. Rank native trajectories.

    ranking = stage(
        "NATIVE_TRAJECTORY_RANKING",

        lambda:
            routing.x117_trajectory_ranking(
                state,
                case,
            ),
    )

    chosen_ranking = ranking.get(
        "ranking",
        [],
    )

    if use_thermo:

        thermo = stage(
            "THERMO_TRAJECTORY_RANKING",

            lambda:
                x117_thermo_trajectory_ranking(
                    state,
                    case,
                )
        )

        if thermo.get("status") == (
            "THERMO_RANKING_AVAILABLE"
        ):

            chosen_ranking = thermo[
                "thermo_ranking"
            ]

        else:

            # Explicitly retain the baseline ranking.
            # Do not claim Thermo participation.

            stages["THERMO_CONTINUATION"] = {
                "status":
                    "BASELINE_RANKING_RETAINED",
                "thermo_used": False,
            }

    # 5. Try bounded native trajectories.
    # No canonical code is modified.

    attempts = []
    candidates = []
    attempted = 0

    context = router.context_key(case)

    for row in chosen_ranking:

        if attempted >= candidate_budget:
            break

        method_id = row["method_id"]

        if row["score"] <= -999.0:
            continue

        if method_id == "M_FAST_BASELINE":

            attempts.append({
                "method_id": method_id,
                "status": "BASELINE_REFERENCE",
            })

            continue

        if method_id in {
            "M_QWEN_DONT_TEACHER",
            "M_NAIVE_LIT",
        }:

            attempts.append({
                "method_id": method_id,
                "status": "HOLD",
                "reason": (
                    "TEACHER_DISABLED"
                    if method_id
                        == "M_QWEN_DONT_TEACHER"
                    else "NEGATIVE_CONTROL_ONLY"
                ),
            })

            continue

        # Exact negative records are advisory.
        # They do not delete the global method.

        exact_negative = [

            record["experience_id"]

            for record in negatives

            if (
                record["core"]["mechanism_id"]
                    == method_id

                and record["core"]["source_sha256"]
                    == source_hash

                and record["core"]["reference_sha256"]
                    == reference_hash

                and record["core"]["target"]
                    == TARGETS[language]

                and record["core"]["language"]
                    == language
            )
        ]

        if exact_negative:

            attempts.append({
                "method_id": method_id,
                "status": "CONTEXTUAL_REVIEW_REQUIRED",
                "negative_experience_ids":
                    exact_negative,
                "globally_deleted": False,
            })

            continue

        attempted += 1

        try:

            result = _build_trajectory(
                source,
                method_id,
                language,
            )

        except Exception as exc:

            result = {
                "status": "HOLD",
                "method_id": method_id,
                "reason": type(exc).__name__,
                "detail": str(exc)[:1024],
            }

        attempts.append({
            "method_id": method_id,

            "status": result["status"],

            "reason": result.get("reason"),

            "result_sha256": _digest(result),
        })

        if result["status"] != (
            "TRAJECTORY_CANDIDATE_AVAILABLE"
        ):
            continue

        metadata = router.candidates[method_id]

        governance_candidate = {

            "method_id": method_id,

            "source_sha256":
                result["after_sha256"],

            "teacher_provenance":
                "NONE",

            "applicability_domain":
                metadata["validity_domain"],

            "preconditions": [
                "KX108_ONLY",
                "INDEPENDENT_RETEST_REQUIRED",
                "CANONICAL_SOURCE_UNCHANGED",
            ],
        }

        try:

            review = _result(
                x117_governance_review(
                    governance_candidate,
                    result["candidate_source"],
                )
            )

        except Exception as exc:

            review = {
                "status": "HOLD",
                "reason": type(exc).__name__,
                "detail": str(exc)[:1024],
            }

        candidates.append({

            "trajectory": result,

            "governance_review": review,

            "historical_origin":
                metadata["origin_provenance"],

            "selected": False,

            "sandbox_authorized": False,

            "independent_exam_required": True,

            "admitted": False,
        })

    # 6. Preserve unresolved stages explicitly.
    # The real proposal builder exists from C06.1C,
    # but its X91-specific adapter is not compatible
    # with every advanced trajectory yet.

    next_actions = []

    if candidates:

        next_actions.extend([
            "BIND_CANDIDATE_TO_CANONICAL_OBSIDURE_PLAN",
            "EXECUTE_INDEPENDENT_SANDBOX_EXAM",
            "COMPARE_NEGATIVE_AND_REGRESSION_CONTROLS",
        ])

    else:

        next_actions.extend([
            "CHANGE_NATIVE_HYPOTHESIS",
            "CONSULT_ALTERNATIVE_PROCEDURAL_METHODS",
            "SYNTHESIZE_NEW_BOUNDED_PRIMITIVE",
        ])

    return _envelope(
        operation,
        {
            "status": "GOVERNED_CYCLE_PREPARED",

            "source_sha256": source_hash,

            "reference_sha256": reference_hash,

            "router_state_sha256": _digest(state),

            "context": context,

            "stages": stages,

            "attempts": attempts,

            "candidate_count": len(candidates),

            "candidates": candidates,

            "attempted_count": attempted,

            "remaining_budget":
                candidate_budget - attempted,

            "negative_inventory_preserved": True,

            "next_actions": next_actions,

            "memory_consultation_invoked": True,

            "trajectory_construction_invoked":
                attempted > 0,

            "memory_results_used_to_rank":
                False,

            "multidimensional_results_used_to_rank":
                False,

            "observation_used_for_independent_scoring":
                False,

            "obsidure_generic_binding":
                "PENDING",

            "sigma_bus_binding":
                "PENDING",

            "independent_sandbox_execution":
                False,

            "native_exhaustion_verified":
                False,

            "qwen_called":
                False,

            "problem_abandoned":
                False,

            "new_native_methods_discovered":
                0,

            "learning_completed":
                False,

            "effective_gate":
                "HOLD",
        }
    )
