
from copy import deepcopy
from collections import Counter
import hashlib
import json

from .. import construction

from .x105_historical_waves import (
    build_wave_cases,
)

from .x106_historical_signatures import (
    historical_signature,
)

from .x102_x104_learning_runtime import (
    x104_continuous_learning_step,
)

from ..x90_x99_learning.x92_x95_native_runtime import (
    _source,
    _target,
    _inventory,
    transform,
)


STRATEGIES = (
    "REUSE",
    "ADAPT",
    "COMPOSE",
    "COUNTEREXAMPLE",
    "ALTERNATIVE_DIAGNOSIS",
    "CHANGE_REPRESENTATION",
    "RECIPROCAL_CONTRACT",
    "REVISIT_NEGATIVE_EXPERIENCE",
)

SCHEMA = "F10_X106_SUPERVISOR_STATE_V1"

MAX_RECORDS = 8192
MAX_CLUSTERS = 4096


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


def _text(value, limit=65536):

    if (
        not isinstance(value, str)
        or not value
        or len(value) > limit
    ):

        raise ValueError("TEXT_FIELD_INVALID")

    return value


def _integer(value, maximum=1000000):

    if (
        type(value) is not int
        or not 0 <= value <= maximum
    ):

        raise ValueError("INTEGER_FIELD_INVALID")

    return value


def _new_cluster():

    return {
        "attempts": 0,
        "stagnation": 0,
        "strategy_index": 0,
        "strategy_cycles": 0,
        "attempt_history": [],
        "last_observation_sha256": None,
        "status": "OPEN",
        "globally_excluded": False,
        "causal_resolution_verified": False,
    }


# ==================================================
# X105 - HISTORICAL PROGRESSIVE WAVES
# ==================================================

def x105_progressive_wave(
    phase,
    wave_index,
    excluded_texts=None,
):

    if phase not in {
        "PHASE_A_STABILIZATION",
        "PHASE_B_HARD",
    }:

        raise ValueError("PHASE_UNSUPPORTED")

    if (
        type(wave_index) is not int
        or not 1 <= wave_index <= 1000000
    ):

        raise ValueError("WAVE_INDEX_INVALID")

    if excluded_texts is None:
        excluded_texts = []

    if (
        not isinstance(excluded_texts, list)
        or len(excluded_texts) > MAX_RECORDS
        or any(
            not isinstance(text, str)
            for text in excluded_texts
        )
    ):

        raise ValueError("EXCLUSION_INVENTORY_INVALID")

    rows = build_wave_cases(
        phase,
        wave_index,
    )

    seen = {
        text.casefold()
        for text in excluded_texts
    }

    kept = []
    repeated = []

    for row in rows:

        surface = row["surface"].casefold()

        if surface in seen:

            repeated.append({
                "case_id": row["case_id"],
                "surface": row["surface"],
            })

            continue

        seen.add(surface)

        kept.append(row)

    return _envelope(
        "X105_PROGRESSIVE_WAVE",
        {
            "status":
                "REFERENCE_AVAILABLE"
                if kept else "HOLD",

            "phase": phase,

            "wave_index": wave_index,

            "cases": kept,

            "historical_generated_count":
                len(rows),

            "retained_count": len(kept),

            "repeated_surfaces": repeated,

            "duplicate_count": len(repeated),

            "reference_sha256": _digest(kept),

            "historical_generator_reused": True,

            "declared_exclusions_respected": True,

            "global_novelty_verified": False,

            "oracle_correctness_verified": False,

            "producer_executed": False,
        }
    )


# ==================================================
# X105 - SUPERVISOR INITIALIZATION
# ==================================================

def x105_supervisor_initialize(
    session_id,
    source_sha256,
    method_inventory_sha256,
    reference_inventory_sha256,
    stagnation_limit=2,
    wave_budget=128,
):

    _text(session_id, 256)
    _hash(source_sha256)
    _hash(method_inventory_sha256)
    _hash(reference_inventory_sha256)

    if (
        type(stagnation_limit) is not int
        or not 1 <= stagnation_limit <= 32
    ):

        raise ValueError("STAGNATION_LIMIT_INVALID")

    if (
        type(wave_budget) is not int
        or not 1 <= wave_budget <= 1000000
    ):

        raise ValueError("WAVE_BUDGET_INVALID")

    state = {
        "schema": SCHEMA,

        "session_id": session_id,

        "source_sha256": source_sha256,

        "method_inventory_sha256":
            method_inventory_sha256,

        "reference_inventory_sha256":
            reference_inventory_sha256,

        "wave_index": 0,

        "wave_budget": wave_budget,

        "stagnation_limit": stagnation_limit,

        "seen_surfaces": [],

        "seen_ast_signatures": [],

        "seen_graph_signatures": [],

        "seen_case_ids": [],

        "clusters": {},

        "wave_history": [],

        "candidate_method_ids": [],

        "teacher_method_ids": [],

        "independent_proof_ids": [],

        "status": "READY",

        "learning_completed": False,

        "native_memory_written": False,

        "decision_authority": "KX108_ONLY",
    }

    return _envelope(
        "X105_SUPERVISOR_INITIALIZE",
        {
            "state": state,

            "state_sha256": _digest(state),

            "checkpoint_written": False,

            "supervisor_started": False,

            "worker_started": False,
        }
    )


# ==================================================
# VALIDATE SUPERVISOR STATE
# ==================================================

def _state(state):

    if not isinstance(state, dict):

        raise TypeError("SUPERVISOR_STATE_REQUIRED")

    state = deepcopy(state)

    if state.get("schema") != SCHEMA:

        raise ValueError("SUPERVISOR_SCHEMA_INVALID")

    _text(state.get("session_id"), 256)

    for name in (
        "source_sha256",
        "method_inventory_sha256",
        "reference_inventory_sha256",
    ):

        _hash(state.get(name))

    if (
        state.get("decision_authority") != "KX108_ONLY"
        or state.get("learning_completed") is not False
        or state.get("native_memory_written") is not False
    ):

        raise ValueError("SUPERVISOR_AUTHORITY_INVALID")

    for name in (
        "wave_index",
        "wave_budget",
        "stagnation_limit",
    ):

        _integer(state.get(name))

    if (
        not 1 <= state["stagnation_limit"] <= 32
        or not state["wave_budget"]
        or state["wave_index"] > state["wave_budget"]
    ):

        raise ValueError("SUPERVISOR_BUDGET_INVALID")

    for name in (
        "seen_surfaces",
        "seen_ast_signatures",
        "seen_graph_signatures",
        "seen_case_ids",
        "candidate_method_ids",
        "teacher_method_ids",
        "independent_proof_ids",
    ):

        values = state.get(name)

        if (
            not isinstance(values, list)
            or len(values) > MAX_RECORDS
            or any(
                not isinstance(value, str)
                or not value
                for value in values
            )
            or len(set(values)) != len(values)
        ):

            raise ValueError(
                "SUPERVISOR_INVENTORY_INVALID:" + name
            )

    if state["independent_proof_ids"]:

        raise ValueError(
            "UNVERIFIED_INDEPENDENT_PROOF_CLAIM"
        )

    clusters = state.get("clusters")

    if (
        not isinstance(clusters, dict)
        or len(clusters) > MAX_CLUSTERS
    ):

        raise ValueError("CLUSTER_INVENTORY_INVALID")

    for cluster_key, cluster in clusters.items():

        _text(cluster_key, 4096)

        if not isinstance(cluster, dict):

            raise ValueError("CLUSTER_INVALID")

        for key in (
            "attempts",
            "stagnation",
            "strategy_cycles",
            "strategy_index",
        ):

            _integer(cluster.get(key))

        if (
            cluster["strategy_index"] >= len(STRATEGIES)
            or cluster.get("globally_excluded") is not False
            or cluster.get(
                "causal_resolution_verified"
            ) is not False
        ):

            raise ValueError("CLUSTER_BOUNDARY_INVALID")

        records = cluster.get("attempt_history")

        if (
            not isinstance(records, list)
            or len(records) > MAX_RECORDS
        ):

            raise ValueError("CLUSTER_HISTORY_INVALID")

    history = state.get("wave_history")

    if (
        not isinstance(history, list)
        or len(history) != state["wave_index"]
        or len(history) > MAX_RECORDS
    ):

        raise ValueError("WAVE_HISTORY_INVALID")

    return state


# ==================================================
# X105 - CONTENT-ADDRESSED CHECKPOINT
# ==================================================

def x105_checkpoint_seal(state):

    state = _state(state)

    core = {
        "schema": "F10_X105_CHECKPOINT_V1",
        "session_id": state["session_id"],
        "wave_index": state["wave_index"],
        "state": state,
        "state_sha256": _digest(state),
        "checkpoint_kind": "WORKING_STATE",
    }

    digest = _digest(core)

    checkpoint = {
        "core": core,
        "checkpoint_id": "X105-" + digest[:24],
        "integrity_sha256": digest,
    }

    return _envelope(
        "X105_CHECKPOINT_SEAL",
        {
            "checkpoint": checkpoint,
            "checkpoint_sha256": digest,
            "state_preserved": True,
            "checkpoint_file_written": False,
            "cryptographic_authenticity_verified": False,
            "native_memory_admitted": False,
        }
    )


def x105_checkpoint_restore(
    checkpoint,
    expected_source_sha256,
    expected_method_inventory_sha256,
    expected_reference_inventory_sha256,
):

    for value in (
        expected_source_sha256,
        expected_method_inventory_sha256,
        expected_reference_inventory_sha256,
    ):

        _hash(value)

    if not isinstance(checkpoint, dict):

        raise TypeError("CHECKPOINT_REQUIRED")

    core = checkpoint.get("core")

    if not isinstance(core, dict):

        raise ValueError("CHECKPOINT_CORE_INVALID")

    digest = _digest(core)

    if (
        checkpoint.get("integrity_sha256") != digest
        or checkpoint.get("checkpoint_id")
            != "X105-" + digest[:24]
        or core.get("schema")
            != "F10_X105_CHECKPOINT_V1"
        or core.get("checkpoint_kind")
            != "WORKING_STATE"
    ):

        raise ValueError("CHECKPOINT_INTEGRITY_FAILURE")

    state = _state(core.get("state"))

    if (
        _digest(state) != core["state_sha256"]
        or state["session_id"] != core["session_id"]
        or state["wave_index"] != core["wave_index"]
    ):

        raise ValueError("CHECKPOINT_STATE_DIVERGENCE")

    bindings = {
        "source_sha256":
            expected_source_sha256,

        "method_inventory_sha256":
            expected_method_inventory_sha256,

        "reference_inventory_sha256":
            expected_reference_inventory_sha256,
    }

    mismatches = [

        field

        for field, expected in bindings.items()

        if state[field] != expected
    ]

    if mismatches:

        return _envelope(
            "X105_CHECKPOINT_RESTORE",
            {
                "status": "HOLD",

                "reason": "CHECKPOINT_CONTEXT_CHANGED",

                "divergent_bindings": mismatches,

                "checkpoint_preserved": True,

                "state_restored": False,
            }
        )

    return _envelope(
        "X105_CHECKPOINT_RESTORE",
        {
            "status": "WORKING_STATE_RESTORED",

            "state": state,

            "state_sha256": _digest(state),

            "next_wave_index": state["wave_index"] + 1,

            "context_bindings_verified": True,

            "checkpoint_integrity_verified": True,

            "authenticity_verified": False,

            "worker_started": False,

            "state_restored": True,

            "native_memory_admitted": False,
        }
    )


# ==================================================
# X106 - HISTORICAL STRUCTURAL SIGNATURES
# ==================================================

def _observation(observation):

    if not isinstance(observation, dict):

        raise TypeError("OBSERVATION_REQUIRED")

    observation = deepcopy(observation)

    _text(observation.get("case_id"), 1024)
    _text(observation.get("status"), 256)

    for field in (
        "subject",
        "direct_object",
        "agent",
    ):

        _integer(observation.get(field), 4096)

    for field in ("group_kinds", "spans"):

        values = observation.get(field, [])

        if (
            not isinstance(values, list)
            or len(values) > 4096
        ):

            raise ValueError(
                "STRUCTURAL_INVENTORY_INVALID:" + field
            )

    if (
        observation.get("readonly") is not True
        or observation.get("authority") != "KX108_ONLY"
        or observation.get("verified_fact") is True
    ):

        raise ValueError("OBSERVATION_BOUNDARY_INVALID")

    return observation


def x106_structural_novelty(
    surface,
    observation,
    state,
):

    _text(surface)

    state = _state(state)

    observation = _observation(observation)

    ast_sig, graph_sig = historical_signature(
        observation
    )

    surface_sig = _sha(surface.casefold())

    return _envelope(
        "X106_STRUCTURAL_NOVELTY",
        {
            "surface_sha256": surface_sig,

            "historical_ast_signature": ast_sig,

            "historical_graph_signature": graph_sig,

            "surface_unseen":
                surface_sig not in state["seen_surfaces"],

            "ast_signature_unseen":
                ast_sig not in state["seen_ast_signatures"],

            "graph_signature_unseen":
                graph_sig not in state["seen_graph_signatures"],

            "historical_signature_reused": True,

            "complete_ast_equivalence_verified": False,

            "complete_graph_isomorphism_verified": False,

            "semantic_novelty_verified": False,

            "state_mutated": False,
        }
    )


# ==================================================
# X106 - CHANGE STRATEGY WITHOUT ABANDONING CLUSTER
# ==================================================

def _rotate(cluster, reason):

    previous = STRATEGIES[
        cluster["strategy_index"]
    ]

    cluster["strategy_index"] += 1

    if cluster["strategy_index"] >= len(STRATEGIES):

        cluster["strategy_index"] = 0

        cluster["strategy_cycles"] += 1

        cluster["status"] = (
            "METHOD_EXPANSION_REQUIRED"
        )

    else:

        cluster["status"] = "OPEN"

    cluster["stagnation"] = 0

    current = STRATEGIES[
        cluster["strategy_index"]
    ]

    cluster["attempt_history"].append({
        "event": "STRATEGY_ROTATION",
        "from": previous,
        "to": current,
        "reason": reason,
        "cycle": cluster["strategy_cycles"],
    })

    return {
        "previous_strategy": previous,
        "next_strategy": current,
        "strategy_cycles": cluster["strategy_cycles"],
        "status": cluster["status"],
    }


def x106_strategy_rotation(
    state,
    cluster_key,
    reason,
):

    state = _state(state)

    _text(cluster_key, 4096)
    _text(reason, 4096)

    cluster = state["clusters"].setdefault(
        cluster_key,
        _new_cluster(),
    )

    result = _rotate(
        cluster,
        reason,
    )

    state = _state(state)

    return _envelope(
        "X106_STRATEGY_ROTATION",
        {
            **result,

            "state": state,

            "state_sha256": _digest(state),

            "cluster_key": cluster_key,

            "problem_abandoned": False,

            "method_inventory_deleted": False,

            "new_strategy_executed": False,

            "strategy_rotation_is_new_adaptation": True,
        }
    )


# ==================================================
# X106 - PROCESS ONE LEARNING WAVE
# ==================================================

def x106_learning_wave(
    state,
    cases,
    observations,
    scores,
):

    state = _state(state)

    if state["wave_index"] >= state["wave_budget"]:

        return _envelope(
            "X106_LEARNING_WAVE",
            {
                "status": "HOLD",

                "reason": "SESSION_WAVE_BUDGET_REACHED",

                "state": state,

                "state_preserved": True,

                "resume_possible": True,

                "learning_completed": False,
            }
        )

    if (
        not isinstance(cases, list)
        or not isinstance(observations, list)
        or not isinstance(scores, list)
        or not 1 <= len(cases) <= 256
        or len(cases) != len(observations)
        or len(cases) != len(scores)
    ):

        raise ValueError("WAVE_POPULATION_INVALID")

    cases = deepcopy(cases)
    observations = deepcopy(observations)
    scores = deepcopy(scores)

    # Reference population remains bound to
    # the current working session.

    if _digest(cases) != state[
        "reference_inventory_sha256"
    ]:

        raise ValueError(
            "WAVE_REFERENCE_INVENTORY_DIVERGENCE"
        )

    surfaces = set(state["seen_surfaces"])
    asts = set(state["seen_ast_signatures"])
    graphs = set(state["seen_graph_signatures"])
    identities = set(state["seen_case_ids"])

    local_ids = set()

    new_surfaces = 0
    new_asts = 0
    new_graphs = 0

    next_actions = []

    statuses = Counter()

    for case, observation, score in zip(
        cases,
        observations,
        scores,
    ):

        if (
            not isinstance(case, dict)
            or not isinstance(score, dict)
        ):

            raise TypeError("CASE_OR_SCORE_INVALID")

        observation = _observation(observation)

        identity = _text(
            case.get("case_id"),
            1024,
        )

        if (
            identity in local_ids
            or observation["case_id"] != identity
            or score.get("case_id") != identity
        ):

            raise ValueError("CASE_IDENTITY_DIVERGENCE")

        local_ids.add(identity)

        language = case.get("language")

        if language not in {"en", "fr"}:

            raise ValueError("LANGUAGE_UNSUPPORTED")

        expected = case.get("expected_status")

        if expected not in {
            "VALID",
            "AMBIGUOUS",
            "INVALID",
            "INSUFFICIENT_EVIDENCE",
        }:

            raise ValueError("CASE_CLASS_INVALID")

        if score.get("reference_sha256") != _digest(case):

            raise ValueError("SCORE_REFERENCE_DIVERGENCE")

        if score.get(
            "observation_sha256"
        ) != _digest(observation):

            raise ValueError("SCORE_OBSERVATION_DIVERGENCE")

        verdict = score.get("verdict")

        if verdict not in {
            "PASS",
            "PARTIAL",
            "FAIL",
            "HOLD",
        }:

            raise ValueError("VERDICT_INVALID")

        statuses[verdict] += 1

        surface = _text(case.get("surface"))

        surface_sig = _sha(surface.casefold())

        ast_sig, graph_sig = historical_signature(
            observation
        )

        if surface_sig not in surfaces:

            new_surfaces += 1
            surfaces.add(surface_sig)

        if ast_sig not in asts:

            new_asts += 1
            asts.add(ast_sig)

        if graph_sig not in graphs:

            new_graphs += 1
            graphs.add(graph_sig)

        identities.add(identity)

        if verdict == "PASS":
            continue

        transition = score.get(
            "first_faulty_transition",
            "UNLOCALIZED",
        )

        _text(transition, 1024)

        profile = _text(
            case.get("base_profile"),
            256,
        )

        cluster_key = (
            language
            + ":"
            + profile
            + ":"
            + transition
        )

        cluster = state["clusters"].setdefault(
            cluster_key,
            _new_cluster(),
        )

        observed_hash = _digest({
            "case": case,
            "observation": observation,
            "score": score,
        })

        repeated = (
            cluster["last_observation_sha256"]
            == observed_hash
        )

        cluster["attempts"] += 1

        # No independent intervention proof exists.
        # Therefore a non-PASS observation is not
        # counted as a demonstrated improvement.

        cluster["stagnation"] += 1

        cluster["last_observation_sha256"] = (
            observed_hash
        )

        cluster["attempt_history"].append({
            "event": "UNRESOLVED_OBSERVATION",
            "case_id": identity,
            "observation_sha256": observed_hash,
            "verdict": verdict,
            "repeated_observation": repeated,
        })

        rotation = None

        if (
            cluster["stagnation"]
            >= state["stagnation_limit"]
        ):

            rotation = _rotate(
                cluster,
                "STAGNATION_THRESHOLD_REACHED",
            )

        next_actions.append({

            "case_id": identity,

            "cluster": cluster_key,

            "expected_status": expected,

            "observed_verdict": verdict,

            "next_strategy": STRATEGIES[
                cluster["strategy_index"]
            ],

            "rotation": rotation,

            "diagnostic_localization_verified": False,

            "independent_intervention_required": True,

            "problem_abandoned": False,

            "strategy_executed": False,
        })

    state["seen_surfaces"] = sorted(surfaces)
    state["seen_ast_signatures"] = sorted(asts)
    state["seen_graph_signatures"] = sorted(graphs)
    state["seen_case_ids"] = sorted(identities)

    state["wave_index"] += 1

    state["status"] = "CONTINUATION_AVAILABLE"

    record = {

        "wave_index": state["wave_index"],

        "case_count": len(cases),

        "reference_sha256": _digest(cases),

        "observation_sha256": _digest(observations),

        "score_sha256": _digest(scores),

        "status_counts": dict(statuses),

        "new_surface_signatures": new_surfaces,

        "new_ast_signatures": new_asts,

        "new_graph_signatures": new_graphs,

        "unresolved_observations": len(next_actions),

        "observation_origin": "CALLER_SUPPLIED",

        "causal_gain_verified": False,
    }

    state["wave_history"].append(record)

    state = _state(state)

    return _envelope(
        "X106_LEARNING_WAVE",
        {
            "status": "WAVE_PROCESSED",

            "state": state,

            "state_sha256": _digest(state),

            "wave_summary": record,

            "next_actions": next_actions,

            "open_cluster_count":
                len(state["clusters"]),

            "strategy_rotations":
                sum(
                    item["rotation"] is not None
                    for item in next_actions
                ),

            "historical_signature_reused": True,

            "independent_parser_execution": False,

            "native_synthesis_executed": False,

            "new_native_methods_discovered": 0,

            "causal_improvement_verified": False,

            "checkpoint_available": True,

            "checkpoint_written": False,

            "learning_completed": False,
        }
    )
