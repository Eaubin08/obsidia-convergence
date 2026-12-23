
from copy import deepcopy
from pathlib import Path
from collections import Counter
import json
import math

from .. import construction

from .x116_procedural_memory import (
    enrich_method_memory,
)

from .x117_autonomous_router import (
    AutonomousTrajectoryRouter,
    build_initial_candidates,
)


STATE_SCHEMA = "F10_X117_ROUTER_STATE_V1"

MAX_UPDATES = 4096

QWEN_METHOD = "M_QWEN_DONT_TEACHER"

REQUIRED_NATIVE_STAGES = (
    "BRODY_DIAGNOSIS",
    "MEMORY_REUSE",
    "NATIVE_ADAPTATION",
    "NATIVE_COMPOSITION",
    "OBSIDURE_PROPOSAL",
    "SIGMA_REVIEW",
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


def _generalized():

    path = (
        Path(__file__).parent
        / "X115_GENERALIZED_METHOD_MEMORY.json"
    )

    records = json.loads(
        path.read_text(encoding="utf-8")
    )

    if len(records) != 6:

        raise ValueError(
            "GENERALIZED_MEMORY_COUNT_INVALID"
        )

    return records


# ==================================================
# X115 - GENERALIZED METHOD MEMORY
# ==================================================

def x115_generalized_method_memory(
    method_id=None,
):

    records = _generalized()

    if method_id is not None:

        _text(method_id, 256)

        records = [
            row for row in records
            if row["method_id"] == method_id
        ]

    return _envelope(
        "X115_GENERALIZED_METHOD_MEMORY",
        {
            "status":
                "METHODS_AVAILABLE"
                if records else "HOLD",

            "methods": records,

            "method_count": len(records),

            "memory_sha256": _digest(records),

            "historical_provenance_preserved": True,

            "historical_proof_claims_replayed": False,

            "all_methods_native_discoveries": False,

            "current_applicability_verified": False,

            "native_memory_written": False,
        }
    )


# ==================================================
# X116 - ORIGINAL PROCEDURAL MEMORY ENRICHMENT
# ==================================================

def _procedural():

    return enrich_method_memory(
        _generalized()
    )


def x116_procedural_method_memory(
    method_id=None,
):

    records = _procedural()

    if method_id is not None:

        _text(method_id, 256)

        records = [
            row for row in records
            if row["method_id"] == method_id
        ]

    return _envelope(
        "X116_PROCEDURAL_METHOD_MEMORY",
        {
            "status":
                "PROCEDURAL_METHODS_AVAILABLE"
                if records else "HOLD",

            "methods": records,

            "method_count": len(records),

            "memory_sha256": _digest(records),

            "historical_enrichment_invoked": True,

            "counterexamples_preserved": True,

            "prior_composition_failures_preserved": True,

            "executable_binding_verified": False,

            "native_memory_written": False,
        }
    )


# ==================================================
# X116 - COMPOSITION COMPATIBILITY
# ==================================================

def x116_method_compatibility(method_ids):

    if (
        not isinstance(method_ids, list)
        or not 1 <= len(method_ids) <= 6
        or any(
            not isinstance(mid, str)
            for mid in method_ids
        )
        or len(set(method_ids)) != len(method_ids)
    ):

        raise ValueError("METHOD_SET_INVALID")

    records = {
        row["method_id"]: row
        for row in _procedural()
    }

    if not set(method_ids) <= records.keys():

        raise ValueError("METHOD_UNKNOWN")

    def resolves(reference, identity):

        return (
            reference == identity
            or identity.startswith(reference + "-")
        )

    pairs = []

    for index, left in enumerate(method_ids):

        for right in method_ids[index + 1:]:

            a = records[left]
            b = records[right]

            forward = any(
                resolves(ref, right)
                for ref in a["compatible_methods"]
            )

            reverse = any(
                resolves(ref, left)
                for ref in b["compatible_methods"]
            )

            pairs.append({
                "left": left,
                "right": right,
                "declared_forward": forward,
                "declared_reverse": reverse,
                "declared_compatible":
                    forward or reverse,
                "actual_conflict_check": "PENDING",
            })

    selected = [
        records[mid]
        for mid in method_ids
    ]

    return _envelope(
        "X116_METHOD_COMPATIBILITY",
        {
            "methods": selected,

            "pairwise_compatibility": pairs,

            "all_pairs_declared_compatible":
                all(
                    pair["declared_compatible"]
                    for pair in pairs
                ),

            "preconditions": {
                row["method_id"]:
                    row["preconditions"]
                for row in selected
            },

            "counterexamples": {
                row["method_id"]:
                    row["counterexamples"]
                for row in selected
            },

            "known_limits": {
                row["method_id"]:
                    row["known_limits"]
                for row in selected
            },

            "source_level_compatibility_verified": False,

            "composition_executed": False,

            "composition_certified": False,
        }
    )


# ==================================================
# X117 - SERIALIZABLE ROUTER STATE
# ==================================================

def x117_trajectory_initialize(
    session_id,
    use_memory=True,
    use_cost_memory=True,
):

    _text(session_id, 256)

    if (
        type(use_memory) is not bool
        or type(use_cost_memory) is not bool
    ):

        raise ValueError("ROUTER_FLAGS_INVALID")

    state = {
        "schema": STATE_SCHEMA,

        "session_id": session_id,

        "candidate_catalog_sha256":
            _digest(build_initial_candidates()),

        "use_memory": use_memory,

        "use_cost_memory": use_cost_memory,

        "use_thermo": False,

        "allow_teacher": False,

        "updates": [],

        "decision_authority": "KX108_ONLY",

        "origin": "HISTORICAL_ROUTER_PRIORS",

        "native_memory_written": False,
    }

    return _envelope(
        "X117_TRAJECTORY_INITIALIZE",
        {
            "state": state,

            "state_sha256": _digest(state),

            "candidate_count":
                len(build_initial_candidates()),

            "historical_priors_recovered": True,

            "current_performance_measured": False,

            "thermo_connected": False,

            "qwen_enabled": False,

            "router_started": False,
        }
    )


def _case(case):

    if not isinstance(case, dict):

        raise TypeError("CASE_REQUIRED")

    case = deepcopy(case)

    for field in (
        "case_id",
        "surface",
        "family",
    ):

        _text(case.get(field))

    if case.get("language") not in {"en", "fr"}:

        raise ValueError("LANGUAGE_UNSUPPORTED")

    return case


def _update(row):

    if not isinstance(row, dict):

        raise TypeError("UPDATE_REQUIRED")

    row = deepcopy(row)

    _text(row.get("method_id"), 256)

    row["case"] = _case(row.get("case"))

    if type(row.get("passed")) is not bool:

        raise ValueError("OUTCOME_INVALID")

    cost = row.get("cost_ms")

    if (
        type(cost) not in {int, float}
        or not math.isfinite(cost)
        or not 0 <= cost <= 1000000000
    ):

        raise ValueError("COST_INVALID")

    _text(row.get("note"), 8192)

    _hash(row.get("reference_sha256"))
    _hash(row.get("observation_sha256"))

    if row["reference_sha256"] != _digest(row["case"]):

        raise ValueError(
            "UPDATE_REFERENCE_HASH_DIVERGENCE"
        )

    if row.get("evidence_origin") != "CALLER_SUPPLIED":

        raise ValueError(
            "UNVERIFIED_EVIDENCE_ORIGIN"
        )

    return row


def _restore(state):

    if not isinstance(state, dict):

        raise TypeError("ROUTER_STATE_REQUIRED")

    state = deepcopy(state)

    if state.get("schema") != STATE_SCHEMA:

        raise ValueError("ROUTER_SCHEMA_INVALID")

    _text(state.get("session_id"), 256)

    if (
        state.get("decision_authority") != "KX108_ONLY"
        or state.get("native_memory_written") is not False
        or state.get("allow_teacher") is not False
        or state.get("use_thermo") is not False
        or state.get("origin") != "HISTORICAL_ROUTER_PRIORS"
    ):

        raise ValueError("ROUTER_BOUNDARY_INVALID")

    if (
        type(state.get("use_memory")) is not bool
        or type(state.get("use_cost_memory")) is not bool
    ):

        raise ValueError("ROUTER_FLAGS_INVALID")

    if state.get("candidate_catalog_sha256") != (
        _digest(build_initial_candidates())
    ):

        raise ValueError(
            "ROUTER_CATALOG_DIVERGENCE"
        )

    updates = state.get("updates")

    if (
        not isinstance(updates, list)
        or len(updates) > MAX_UPDATES
    ):

        raise ValueError("UPDATE_INVENTORY_INVALID")

    router = AutonomousTrajectoryRouter(
        use_memory=state["use_memory"],
        use_cost_memory=state["use_cost_memory"],
        use_thermo=False,
        placebo_thermo=False,
        allow_teacher=False,
    )

    seen = set()

    for item in updates:

        row = _update(item)

        identity = (
            row["method_id"],
            row["reference_sha256"],
            row["observation_sha256"],
        )

        if identity in seen:

            raise ValueError(
                "DUPLICATE_EXPERIENCE_UPDATE"
            )

        seen.add(identity)

        mid = row["method_id"]

        if (
            mid not in router.candidates
            or mid == QWEN_METHOD
        ):

            raise ValueError(
                "UPDATE_METHOD_UNAVAILABLE"
            )

        router.record_outcome(
            mid,
            row["case"],
            row["passed"],
            row["cost_ms"],
            row["note"],
        )

    return state, router, seen


# ==================================================
# X117 - CONTEXTUAL TRAJECTORY RANKING
# ==================================================

def x117_trajectory_ranking(
    state,
    case,
):

    state, router, _ = _restore(state)

    case = _case(case)

    ranking = router.rank_candidates(case)

    for row in ranking:

        row["historical_prior"] = True

        row["selected_for_execution"] = False

        row["candidate_status"] = (
            "HOLD"
            if row["score"] <= -999.0
            else "ADVISORY_CANDIDATE"
        )

    eligible = [
        row for row in ranking
        if row["candidate_status"] == "ADVISORY_CANDIDATE"
    ]

    return _envelope(
        "X117_TRAJECTORY_RANKING",
        {
            "status":
                "RANKING_AVAILABLE"
                if eligible else "HOLD",

            "case_sha256": _digest(case),

            "state_sha256": _digest(state),

            "context": router.context_key(case),

            "ranking": ranking,

            "eligible_count": len(eligible),

            "highest_ranked_candidate": (
                eligible[0]["method_id"]
                if eligible else None
            ),

            "historical_router_invoked": True,

            "actual_method_execution": False,

            "current_validity_domain_verified": False,

            "current_cost_independently_measured": False,

            "selected_method": None,

            "sovereign_decision": False,

            "teacher_enabled": False,

            "thermo_invoked": False,
        }
    )


# ==================================================
# X117 - EXPERIENCE-DRIVEN CONTEXTUAL REVISION
# ==================================================

def x117_experience_revision(
    state,
    method_id,
    case,
    passed,
    cost_ms,
    note,
    reference_sha256,
    observation_sha256,
):

    state, router, seen = _restore(state)

    if len(state["updates"]) >= MAX_UPDATES:

        raise ValueError(
            "WORKING_MEMORY_LIMIT_REACHED"
        )

    row = _update({
        "method_id": method_id,

        "case": case,

        "passed": passed,

        "cost_ms": cost_ms,

        "note": note,

        "reference_sha256": reference_sha256,

        "observation_sha256": observation_sha256,

        "evidence_origin": "CALLER_SUPPLIED",
    })

    identity = (
        method_id,
        reference_sha256,
        observation_sha256,
    )

    if identity in seen:

        raise ValueError(
            "DUPLICATE_EXPERIENCE_UPDATE"
        )

    if (
        method_id not in router.candidates
        or method_id == QWEN_METHOD
    ):

        raise ValueError(
            "METHOD_NOT_AVAILABLE"
        )

    update = router.record_outcome(
        method_id,
        row["case"],
        passed,
        cost_ms,
        note,
    )

    state["updates"].append(row)

    contextual_exclusions = [
        {
            "method_id": mid,
            "context": context,
        }
        for mid, context in sorted(
            router.abandoned
        )
    ]

    return _envelope(
        "X117_EXPERIENCE_REVISION",
        {
            "status": "WORKING_TRAJECTORY_REVISED",

            "state": state,

            "state_sha256": _digest(state),

            "historical_revision_result": update,

            "contextual_exclusions":
                contextual_exclusions,

            "method_catalog_preserved": True,

            "global_method_deleted": False,

            "historical_revision_body_invoked": True,

            "evidence_origin": "CALLER_SUPPLIED",

            "observation_content_verified": False,

            "outcome_independently_verified": False,

            "working_state_updated": True,

            "native_experience_admitted": False,

            "native_memory_written": False,

            "learning_completed": False,
        }
    )


# ==================================================
# X112 - BRODY NATIVE BEFORE QWEN
# ==================================================

def x112_native_before_qwen(
    case,
    native_attempts,
    allow_teacher=False,
):

    case = _case(case)

    if type(allow_teacher) is not bool:

        raise ValueError("TEACHER_FLAG_INVALID")

    if case.get("split") != "DISCOVERY":

        return _envelope(
            "X112_NATIVE_BEFORE_QWEN",
            {
                "status": "HOLD",

                "reason": "NON_DISCOVERY_POPULATION",

                "qwen_called": False,

                "teacher_context_constructed": False,
            }
        )

    if (
        not isinstance(native_attempts, list)
        or len(native_attempts) > 256
    ):

        raise ValueError("ATTEMPT_INVENTORY_INVALID")

    reference = _digest(case)

    stages = {}

    for attempt in native_attempts:

        if not isinstance(attempt, dict):

            raise TypeError("ATTEMPT_INVALID")

        stage = attempt.get("stage")

        if stage not in REQUIRED_NATIVE_STAGES:

            raise ValueError("STAGE_UNKNOWN")

        if stage in stages:

            raise ValueError("STAGE_DUPLICATE")

        if attempt.get("reference_sha256") != reference:

            raise ValueError(
                "ATTEMPT_REFERENCE_DIVERGENCE"
            )

        _hash(attempt.get("result_sha256"))

        if attempt.get("status") not in {
            "HOLD",
            "FAIL",
            "NO_CANDIDATE",
            "CANDIDATE_AVAILABLE",
        }:

            raise ValueError("STAGE_STATUS_INVALID")

        stages[stage] = deepcopy(attempt)

    missing = [
        stage
        for stage in REQUIRED_NATIVE_STAGES
        if stage not in stages
    ]

    pending_candidates = [
        stage
        for stage, attempt in stages.items()
        if attempt["status"] == "CANDIDATE_AVAILABLE"
    ]

    if missing:

        reason = "NATIVE_STAGES_INCOMPLETE"

    elif pending_candidates:

        reason = "NATIVE_CANDIDATES_REMAIN"

    elif not allow_teacher:

        reason = "TEACHER_DISABLED"

    else:

        reason = "INDEPENDENT_NATIVE_EXHAUSTION_PROOF_REQUIRED"

    # Declared attempts alone never authorize Qwen.
    # The canonical fallback is bound in a later pass.

    return _envelope(
        "X112_NATIVE_BEFORE_QWEN",
        {
            "status": "HOLD",

            "reason": reason,

            "reference_sha256": reference,

            "required_native_stages":
                list(REQUIRED_NATIVE_STAGES),

            "declared_attempts": stages,

            "missing_native_stages": missing,

            "pending_native_candidates":
                pending_candidates,

            "declared_native_sequence_complete":
                not missing,

            "native_execution_independently_verified":
                False,

            "native_exhaustion_verified": False,

            "teacher_requested": allow_teacher,

            "teacher_authorized": False,

            "qwen_called": False,

            "fallback_binding": "PENDING",

            "certification_population_exposed": False,

            "decision_authority": "KX108_ONLY",
        }
    )
